# ABOUTME: Build pipeline orchestrator wiring all components together.
# Loads config, discovers content, renders, and writes the site/ output.

from __future__ import annotations

import datetime
import logging
import os
import re
import shutil
import tempfile
import time
import tomllib
import warnings
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal, overload

from jinja2 import TemplateError, TemplateNotFound
from markwright import ConfigWarning

import bartleby
from bartleby.agent_surface import (
    CONTENT_INDEX_PATH,
    SCHEMA_JSON_PATH,
    AgentSurfaceError,
    write_agent_surface,
)
from bartleby.assets import (
    AssetCollisionError,
    colocated_destinations,
    copy_colocated_assets,
    copy_static_files,
    copy_theme_static,
    drop_draft_only_assets,
)
from bartleby.authors import AuthorError, load_authors
from bartleby.config import ConfigError, load_config, markwright_config
from bartleby.content import ContentError, discover_content, front_matter_lines
from bartleby.content_query import drop_hidden, select_listed, select_published
from bartleby.crossrefs import resolve_all_crossrefs
from bartleby.errors import format_error
from bartleby.feeds import (
    aggregate_feed_path,
    feed_path,
    generate_feeds,
    writes_aggregate_feed,
)
from bartleby.icons import enabled_packs, tree_shake_icons
from bartleby.listings import (
    LISTING_KIND_KEY,
    ListingIntro,
    ListingKind,
    generate_listing_pages,
    read_listing_intros,
)
from bartleby.llm import (
    generate_llms_full_txt,
    generate_llms_txt,
    markdown_variant_url,
    write_markdown_variant,
)
from bartleby.markdown_pipeline import (
    SnippetError,
    create_markdown_renderer,
    describe_diagnostic,
    html_to_plain_text,
    render_markdown,
)
from bartleby.metadata import ValidationError, validate_all_metadata
from bartleby.navigation import Navigation, build_navigation, link_pages
from bartleby.pagination import PaginatorPage
from bartleby.plugins import PluginCollection, PluginError, discover_hooks, discover_plugins
from bartleby.search import build_search_index, write_search_index
from bartleby.shortcodes import ShortcodeError, process_shortcodes
from bartleby.sitemap import write_robots_txt, write_sitemap
from bartleby.taxonomies import (
    TAXONOMY_KIND_KEY,
    AllTaxonomies,
    TaxonomyKind,
    build_taxonomies,
    generate_taxonomy_pages,
)
from bartleby.templates import (
    BuildInfo,
    build_page_context,
    create_jinja_env,
    load_data_files,
    missing_override_hint,
    resolve_template_name,
    template_error_hint,
    template_errors,
)
from bartleby.theme_compile import ThemeCompileError, active_theme_css
from bartleby.theme_loader import ThemeError, select_theme
from bartleby.urls import URLGenerationError, generate_all_urls, generate_url, normalise_url

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

    from jinja2 import Environment
    from markwright import Diagnostic

    from bartleby.authors import Author
    from bartleby.config import BartlebyConfig
    from bartleby.content import ColocatedAsset, Page
    from bartleby.crossrefs import CrossRefError
    from bartleby.theme_loader import ResolvedTheme


@dataclass(slots=True)
class PageDiagnostic:
    """One markwright render problem on a page, in Bartleby's words.

    :ivar file_path: The page's file, relative to ``content/``.
    :ivar line: The line in that file, or ``None`` when it cannot be known.
    :ivar message: What is wrong.
    :ivar hint: How to fix it.
    """

    file_path: str
    line: int | None
    message: str
    hint: str


@dataclass(slots=True)
class _BuildState:
    """Mutable workspace threaded through the build's phase helpers.

    Each phase (load inputs, filter/validate, render, emit) reads and extends
    this one object instead of passing a dozen positional arguments around. It
    is an internal implementation detail of :func:`build`, not a public type.
    """

    plugins: PluginCollection
    config: BartlebyConfig
    config_path: Path
    project_dir: Path
    content_dir: Path
    authors: dict[str, Author]
    pages: list[Page]
    assets: list[ColocatedAsset]
    theme: ResolvedTheme
    all_pages: list[Page] = field(default_factory=list)
    #: The published content pages, computed once so variants, llms.txt, feeds, and the
    #: sitemap all agree on which pages exist.
    published: list[Page] = field(default_factory=list)
    #: Output URLs that have a Markdown variant; the alternate link renders only for these.
    markdown_variant_urls: frozenset[str] = frozenset()
    taxonomy_data: AllTaxonomies | None = None
    #: The intro file of each listing that has one, by content type name.
    intros: dict[str, ListingIntro] = field(default_factory=dict)
    nav: Any = None
    env: Environment | None = None
    md_renderer: Any = None
    data: dict[str, object] = field(default_factory=dict)
    build_info: BuildInfo | None = None
    output_dir: Path | None = None
    final_output_dir: Path | None = None
    static_file_count: int = 0
    #: The drafts a normal build would leave out, set when a command renders them only to
    #: read them; a published page's link to one stays unresolved, as in that build.
    draft_sources: frozenset[Path] = frozenset()
    #: What the body render found, for the commands that report on it; see
    #: :class:`RenderedContent`.
    page_markdown: dict[Path, str] = field(default_factory=dict)
    diagnostics: list[PageDiagnostic] = field(default_factory=list)
    crossref_errors: list[CrossRefError] = field(default_factory=list)
    draft_collisions: list[PageError] = field(default_factory=list)


@dataclass(slots=True)
class BuildResult:
    """Summary returned from :func:`build`.

    :ivar page_count: Number of pages written (content + generated pages).
    :ivar duration_seconds: Wall-clock build time.
    :ivar static_file_count: Static files and co-located assets copied into the
        output tree (theme static, project ``static/``, and co-located
        assets). Excludes generated artifacts (search index, feeds, markdown
        variants, llms.txt files, sitemap, agent-surface JSON, robots.txt,
        tree-shaken icon SVGs).
    :ivar output_dir: The directory the finished site was written to.
    :ivar config: The configuration the build ran with, after ``on_config`` plugins.
    :ivar warnings: Every warning the build logged, as its message, in the order logged.
    """

    page_count: int
    duration_seconds: float
    config: BartlebyConfig
    static_file_count: int = 0
    output_dir: str = "site"
    warnings: list[str] = field(default_factory=list)


@dataclass(slots=True)
class DryRunResult:
    """What a ``--dry-run`` build would change, relative to the current ``site/``.

    :ivar added: Output paths that would be newly created.
    :ivar modified: Output paths whose bytes would change.
    :ivar unchanged: Output paths that would be written identically.
    :ivar deleted: Existing output paths that would no longer be produced.
    """

    added: list[str]
    modified: list[str]
    unchanged: list[str]
    deleted: list[str]


@dataclass(slots=True)
class PageError:
    """A single page-level failure collected during the render pass.

    :ivar file_path: Path to the offending content file.
    :ivar message: Human-readable description of what went wrong.
    """

    file_path: str
    message: str


class BuildError(Exception):
    """Raised at the end of a render pass that produced one or more errors.

    The render pass collects every page-level failure instead of stopping on
    the first, so :attr:`errors` carries the full list. The pre-existing
    ``site/`` output is left untouched when this is raised.

    Message contract: each error prints as ``<file>: <message>``, where the message
    follows :func:`bartleby.errors.format_error` (``<detail> (fix: <hint>)``) when a
    concrete fix exists. Metadata errors name the schema entry
    (``content_types.<type>.metadata.<field>``), an unreadable ``content/`` directory
    names its path, and a shortcode error names the template to create.

    :ivar errors: Every :class:`PageError` collected during the build, at least one.
    :raises ValueError: When ``errors`` is empty, since the failure would print nothing.
    """

    def __init__(self, errors: list[PageError]) -> None:
        if not errors:
            raise ValueError("BuildError needs at least one PageError")
        self.errors = errors
        summary = "; ".join(format_page_error(error) for error in errors)
        super().__init__(f"build failed with {len(errors)} error(s): {summary}")


class PagePlacementError(BuildError):
    """Raised before any page body renders when a page cannot be given its place.

    The pages are the ones ``on_files`` plugins left, so ``validate`` reports each problem
    against the page as the build saw it.

    :ivar metadata_errors: Every metadata problem, each with the field it names.
    :ivar url_errors: Every page that has no output URL, or shares one.
    :ivar pages: The content pages as the ``on_files`` plugins left them.
    :ivar env: The Jinja environment after ``on_env`` plugins ran, when the caller of
        :func:`render_content` asked for it with ``env_on_failure``; otherwise ``None``.
    """

    def __init__(
        self,
        metadata_errors: list[ValidationError],
        url_errors: list[PageError],
        pages: list[Page],
    ) -> None:
        metadata_page_errors = [
            PageError(file_path=error.file_path, message=error.message)
            for error in metadata_errors
        ]
        super().__init__(metadata_page_errors + url_errors)
        self.metadata_errors = metadata_errors
        self.url_errors = url_errors
        self.pages = pages
        self.env: Environment | None = None


class PageRenderError(BuildError):
    """Raised once every page has its place, when one or more page bodies fail to render.

    :ivar pages: The content pages as the ``on_files`` plugins left them.
    :ivar env: The Jinja environment after ``on_env`` plugins ran.
    """

    def __init__(self, errors: list[PageError], pages: list[Page], env: Environment) -> None:
        super().__init__(errors)
        self.pages = pages
        self.env = env


class UrlCollisionError(PagePlacementError):
    """Raised before any page body renders when two or more pages have one output URL."""

    def __init__(self, errors: list[PageError], pages: list[Page]) -> None:
        super().__init__([], errors, pages)


#: The author-facing error types, each reported as one labeled line. The CLI maps each to
#: its error code, the dev server reports them as rebuild errors, and a hook may raise one
#: on purpose.
LABELED_ERRORS: tuple[type[Exception], ...] = (
    BuildError,
    ConfigError,
    AuthorError,
    ThemeCompileError,
    ThemeError,
    ContentError,
    AgentSurfaceError,
    PluginError,
)

_LOGGER = logging.getLogger("bartleby")

_WORDS_PER_MINUTE = 265
_HTML_TAG_RE = re.compile(r"<[^>]+>")


class _WarningCollector(logging.Handler):
    """Keeps the message of every record at ``WARNING`` or above, in order."""

    def __init__(self) -> None:
        super().__init__(level=logging.WARNING)
        self.messages: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        """Keep one record's message; one that cannot be formatted is reported on stderr."""
        try:
            self.messages.append(record.getMessage())
        except Exception:
            # A hook's malformed log call must not end the build, whatever its arguments
            # raise. As in logging's own handlers, stderr gets the failure's traceback.
            self.handleError(record)


@contextmanager
def collect_warnings() -> Iterator[list[str]]:
    """Collect the warnings logged under ``bartleby`` while the block runs.

    One handler on the package's logger sees every module's warnings and a plugin's
    ``bartleby.*`` loggers too, so no warning site has to report twice. It is removed on
    every exit from the block.

    :returns: The list the messages are added to, in the order they are logged.
    """
    collector = _WarningCollector()
    _LOGGER.addHandler(collector)
    try:
        yield collector.messages
    finally:
        _LOGGER.removeHandler(collector)


def format_page_error(error: PageError) -> str:
    """Render a :class:`PageError` as a single stable ``path: message`` line.

    Both the text CLI output and the JSON formatter route page-level failures
    through this helper so the wording stays identical across output modes.

    :param error: The collected page failure to format.
    :returns: ``"<file_path>: <message>"``.
    """
    return f"{error.file_path}: {error.message}"


@overload
def build(
    config_path: Path,
    *,
    include_drafts: bool = False,
    strict: bool = False,
    dry_run: Literal[False] = False,
    theme: ResolvedTheme | None = None,
    overrides: list[str] | None = None,
) -> BuildResult: ...


@overload
def build(
    config_path: Path,
    *,
    include_drafts: bool = False,
    strict: bool = False,
    dry_run: Literal[True],
    theme: ResolvedTheme | None = None,
    overrides: list[str] | None = None,
) -> DryRunResult: ...


@overload
def build(
    config_path: Path,
    *,
    include_drafts: bool = False,
    strict: bool = False,
    dry_run: bool,
    theme: ResolvedTheme | None = None,
    overrides: list[str] | None = None,
) -> BuildResult | DryRunResult: ...


def build(
    config_path: Path,
    *,
    include_drafts: bool = False,
    strict: bool = False,
    dry_run: bool = False,
    theme: ResolvedTheme | None = None,
    overrides: list[str] | None = None,
) -> BuildResult | DryRunResult:
    """Run the full Bartleby build pipeline against ``config_path``.

    :param config_path: Path to ``bartleby.yml``.
    :param include_drafts: When ``True``, draft pages are written to the
        output. Defaults to ``False`` for production builds.
    :param strict: When ``True``, broken cross-references abort the build.
        Cross-reference errors are always printed to stderr; ``strict`` only
        controls whether they are fatal.
    :param dry_run: When ``True``, the freshly rendered output is compared to
        the existing ``site/`` and a :class:`DryRunResult` is returned; nothing
        is written to disk and the previous ``site/`` is left untouched.
    :param theme: The resolved theme chain to render with. Defaults to the
        default theme until config selects one.
    :param overrides: ``key.path=value`` config overrides from ``--set``; see
        :func:`bartleby.config.load_config`.
    :returns: A :class:`BuildResult` for a normal build, carrying the warnings logged on
        the way, or a :class:`DryRunResult` when ``dry_run`` is set.
    :raises BuildError: When metadata validation fails, or when ``strict``
        is on and any cross-reference cannot be resolved.
    :raises PluginError: When a hook fails.

    The temp build directory created partway through this pipeline is removed
    on every exit path that does not swap it into place, regardless of which
    phase raises; see the ``finally`` block below.
    """
    started = time.perf_counter()

    with collect_warnings() as logged_warnings:
        state = _load_inputs(config_path, theme, overrides=overrides)
        _LOGGER.debug("loaded %s with theme %r", config_path, state.theme.chain[0].name)
        try:
            with _pair_failure_hooks(state.plugins):
                _filter_and_validate(state, include_drafts=include_drafts)
                _create_staging_dir(state)
                rendered_html = _render_all_pages(state, strict=strict)
                _emit_outputs(state, rendered_html)
                result = _finish_build(state, started=started, dry_run=dry_run)

            # Outside the block: a failure in on_shutdown must not fire the hooks again.
            state.plugins.run_lifecycle("on_shutdown")
        finally:
            # Backstop for every exit path that did not swap or discard the temp
            # dir itself (a raised BuildError, or any other exception out of the
            # pipeline). On the success and dry-run paths the temp dir is already
            # gone by this point (renamed away or explicitly removed), so this is
            # a no-op; the existence check makes the double-removal safe.
            if state.output_dir is not None and state.output_dir.exists():
                shutil.rmtree(state.output_dir, ignore_errors=True)

    if isinstance(result, BuildResult):
        result.warnings = logged_warnings
    return result


@dataclass(slots=True)
class RenderedContent:
    """Content pages with their Markdown bodies rendered to HTML.

    :ivar config: The configuration after ``on_config`` plugins ran.
    :ivar pages: The content pages, each with ``rendered_content`` filled: the published
        ones, and the drafts too when they were asked for.
    :ivar intros: The listing intro files, rendered as the listings show them. They are not
        pages, so ``pages`` leaves them out.
    :ivar nav: The navigation the build resolved, after ``on_nav`` plugins ran.
    :ivar markdown: Each page's Markdown as the renderer received it, after shortcodes and
        ``on_page_markdown`` plugins, by the page's ``source_path``.
    :ivar diagnostics: Every markwright problem, empty under ``markwright.warn: false``.
    :ivar crossref_errors: Every unresolved cross-reference, once per file and target.
    :ivar draft_collisions: Each output URL that pages share only because drafts were read
        too, so a normal build passes and one with drafts fails.
    :ivar env: The Jinja environment after ``on_env`` plugins ran.
    """

    config: BartlebyConfig
    pages: list[Page]
    intros: list[Page]
    nav: Navigation
    markdown: dict[Path, str]
    diagnostics: list[PageDiagnostic]
    crossref_errors: list[CrossRefError]
    draft_collisions: list[PageError]
    env: Environment


def render_content(
    config_path: Path,
    *,
    command: str = "export",
    include_drafts: bool = False,
    overrides: list[str] | None = None,
    env_on_failure: bool = False,
) -> RenderedContent:
    """Render the content pages' bodies through the build's own render phase.

    Runs the build's load, filter, and body-render phases (shortcodes, plugin hooks,
    Markdown, cross-references) and stops before any template renders or output is
    written. This is the smallest context the render path needs: the Jinja environment,
    navigation, and taxonomies that shortcodes and cross-references read.
    Fires ``on_shutdown`` on success, pairing the ``on_startup`` that loading fired,
    and never ``on_post_build``, since nothing is written.

    :param config_path: Path to ``bartleby.yml``.
    :param command: The command name ``on_startup`` receives (``export``, ``lint``,
        ``render``, or ``validate``).
    :param include_drafts: When ``True``, drafts are checked, rendered, and returned too. A
        published page's body is still the one a normal build embeds: only a draft's links
        reach drafts.
    :param overrides: ``key.path=value`` config overrides; see
        :func:`bartleby.config.load_config`.
    :param env_on_failure: When ``True``, a :class:`PagePlacementError` still creates the
        Jinja environment and fires ``on_env`` before it leaves, and carries the environment,
        so ``validate`` can check ``template:`` overrides against what the hooks added.
    :returns: The final config, the pages with ``rendered_content`` set, and what the render
        found.
    :raises PagePlacementError: When metadata validation fails or a page has no URL of its
        own; :class:`UrlCollisionError` when pages share one.
    :raises PageRenderError: When a page's render fails.
    :raises PluginError: When a hook fails.
    """
    state = _load_inputs(config_path, None, command=command, overrides=overrides)
    state.draft_sources = frozenset(page.source_path for page in state.pages if page.draft)
    with _pair_failure_hooks(state.plugins):
        try:
            _filter_and_validate(state, include_drafts=include_drafts)
        except PagePlacementError as exc:
            if env_on_failure:
                exc.env = _plugin_env(state)
            raise
        _render_page_bodies(state, strict=False)
    # A failed render already fired on_build_error and on_shutdown in _pair_failure_hooks, and
    # a failure in on_shutdown must not fire them again.
    state.plugins.run_lifecycle("on_shutdown")

    # _filter_and_validate always sets the environment; narrow for the type checker.
    assert state.env is not None
    # A page may hold the same broken link more than once.
    crossref_errors: list[CrossRefError] = []
    for error in state.crossref_errors:
        if error not in crossref_errors:
            crossref_errors.append(error)
    return RenderedContent(
        config=state.config,
        pages=state.pages if include_drafts else state.published,
        intros=[intro.page for intro in state.intros.values()],
        nav=state.nav,
        markdown=state.page_markdown,
        diagnostics=state.diagnostics,
        crossref_errors=crossref_errors,
        draft_collisions=state.draft_collisions,
        env=state.env,
    )


def _load_inputs(
    config_path: Path,
    theme: ResolvedTheme | None,
    *,
    command: str = "build",
    overrides: list[str] | None = None,
) -> _BuildState:
    """Phase 1: load config, discover plugins/hooks, and read authors + content.

    Fires the early lifecycle hooks (``on_startup``, ``on_config``,
    ``on_pre_build``) and returns a populated :class:`_BuildState` carrying the
    config, plugin collection, authors, and the discovered pages/assets.
    """
    config = load_config(config_path, overrides)
    project_dir = config.config_dir
    plugins = load_plugins(config)
    with _pair_failure_hooks(plugins):
        plugins.run_event("on_startup", command)
        config = plugins.run_event("on_config", config)
        plugins.run_event("on_pre_build", config)
        authors = load_authors(project_dir / config.authors_file)
        active_theme = select_theme(config.theme, project_dir) if theme is None else theme
        _warn_unimplemented_features(config, active_theme)
        _warn_ignored_markwright_config(project_dir, config_path.name)

        content_dir = project_dir / "content"
        if not content_dir.is_dir():
            raise BuildError(
                [
                    PageError(
                        file_path=str(content_dir),
                        message=format_error(
                            "content directory does not exist",
                            hint=(
                                "create it and add Markdown files, or run "
                                "`bartleby new site <name>` to scaffold a project (builds run "
                                "from the directory holding bartleby.yml, or pass --config)"
                            ),
                        ),
                    )
                ]
            )
        pages, assets = discover_content(config, content_dir)
        _LOGGER.debug(
            "discovered %d content pages and %d co-located assets in %s",
            len(pages),
            len(assets),
            content_dir,
        )

        return _BuildState(
            plugins=plugins,
            config=config,
            config_path=config_path,
            project_dir=project_dir,
            content_dir=content_dir,
            authors=authors,
            pages=pages,
            assets=assets,
            theme=active_theme,
        )


def load_plugins(config: BartlebyConfig) -> PluginCollection:
    """Load every handler the site registers, ready to dispatch.

    :param config: The parsed Bartleby config.
    :returns: Installed plugins (alphabetical), then the project's ``hooks/*.py``, which is
        the order they run in at equal priority.
    :raises PluginError: When a plugin or a hook file fails to load.
    """
    plugins = PluginCollection()
    plugins.passthrough = LABELED_ERRORS
    plugins.project_dir = config.config_dir
    plugins.merge(discover_plugins(config.disabled_plugins))
    plugins.merge(discover_hooks(config.config_dir))
    return plugins


def _warn_unimplemented_features(config: BartlebyConfig, theme: ResolvedTheme) -> None:
    """Warn once per enabled feature that no manifest in the theme chain declares."""
    implemented = theme.implemented_features()
    for feature_name in config.theme.features:
        if feature_name not in implemented:
            _LOGGER.warning(
                "theme %r does not implement the enabled feature %r",
                theme.chain[0].name,
                feature_name,
            )


def _warn_ignored_markwright_config(project_dir: Path, config_name: str) -> None:
    """Warn once when a markwright config file sits beside ``bartleby.yml`` and is ignored.

    Only the ``markwright:`` section of the Bartleby config applies. A ``markwright.toml`` or a
    ``[tool.markwright]`` table in ``pyproject.toml`` is never read, so say so instead of
    leaving the author to wonder why it has no effect.

    :param project_dir: The directory holding the Bartleby config.
    :param config_name: The Bartleby config's file name, as named in the warning.
    """
    ignored: list[str] = []
    if (project_dir / "markwright.toml").is_file():
        ignored.append("markwright.toml")

    pyproject = project_dir / "pyproject.toml"
    if pyproject.is_file():
        try:
            tool_table = tomllib.loads(pyproject.read_text(encoding="utf-8")).get("tool")
        except tomllib.TOMLDecodeError, UnicodeDecodeError:
            # Not Bartleby's file to validate; it cannot hold a markwright table we can read.
            tool_table = None
        if isinstance(tool_table, dict) and "markwright" in tool_table:
            ignored.append("pyproject.toml [tool.markwright]")

    if ignored:
        _LOGGER.warning(
            "ignored %s: only the `markwright:` section of %s applies",
            " and ".join(ignored),
            config_name,
        )


def assign_urls(
    pages: list[Page], config: BartlebyConfig, metadata_errors: list[ValidationError]
) -> list[PageError]:
    """Set every page's output URL and report each page that cannot have one.

    :param pages: The pages to place.
    :param config: The parsed Bartleby config.
    :param metadata_errors: What metadata validation already reported for ``pages``. A page
        whose ``date`` it reported is left out here, since fixing that value fixes the URL.
    :returns: One :class:`PageError` per page without a URL.
    """
    try:
        generate_all_urls(pages, config)
    except URLGenerationError as exc:
        reported = {error.file_path for error in metadata_errors if error.field == "date"}
        return [
            PageError(file_path=path, message=str(error))
            for path, error in exc.errors.items()
            if path not in reported
        ]
    return []


def find_url_collisions(
    pages: list[Page], config: BartlebyConfig, config_name: str
) -> list[PageError]:
    """Report each output URL that more than one page would be written to.

    Pages are compared by the file they are written to, so ``/tags//`` and ``/tags/`` are one
    URL. A page whose file would sit inside a file the build writes, such as
    ``/index.html/index.html`` inside the home page's ``index.html``, is reported too.

    :param pages: Every page of the build, generated ones included, each with its URL.
    :param config: The parsed Bartleby config.
    :param config_name: The config file's name, which an error between two generated pages
        carries as its file.
    :returns: One error per shared URL, naming every page on it.
    """
    pages_by_file: dict[Path, list[Page]] = {}
    for page in pages:
        pages_by_file.setdefault(_page_file(page.output_url), []).append(page)

    errors: list[PageError] = []
    for sharing in pages_by_file.values():
        if len(sharing) == 1:
            continue
        names = [_page_label(page) for page in sharing]
        listed = " and ".join(names)
        if len(names) > 2:
            listed = f"{', '.join(names[:-1])}, and {names[-1]}"
        content = [page for page in sharing if not page.generated]
        errors.append(
            PageError(
                file_path=str(content[0].source_path) if content else config_name,
                message=format_error(
                    f"{listed} have the same output URL, {sharing[0].output_url}",
                    hint=_collision_hint(sharing, content, config),
                ),
            )
        )
    return errors + _pages_inside_written_files(pages, set(pages_by_file), config, config_name)


_NOT_FOUND_FILE = Path("404.html")
_ROBOTS_FILE = Path("robots.txt")


#: The agent files. A published page at one of their URLs is the :class:`AgentSurfaceError`
#: :mod:`bartleby.agent_surface` raises, so here only a draft at one, or a page below one, is
#: reported.
_AGENT_FILES = frozenset({Path(SCHEMA_JSON_PATH), Path(CONTENT_INDEX_PATH)})


def _generated_files(config: BartlebyConfig, variant_pages: list[Page]) -> set[Path]:
    """The files the build writes beside the pages, each only when the config turns it on.

    That is ``404.html``, ``robots.txt``, the search index, the sitemap files, the site and
    per-type feeds, the Markdown variants, ``llms.txt``, ``llms-full.txt``, and the agent files.

    :param config: The parsed Bartleby config.
    :param variant_pages: The pages whose Markdown variants the build writes.
    :returns: Each file's path relative to the output directory.
    """
    generated = {
        _NOT_FOUND_FILE,
        _ROBOTS_FILE,
        Path("search/search_index.json"),
        Path("sitemap.xml"),
        Path("sitemap.xml.gz"),
    }
    for content_type_name, content_type in config.enabled_content_types().items():
        generated |= {
            Path(feed_path(content_type_name, name).lstrip("/")) for name in content_type.feeds
        }
    if writes_aggregate_feed(config):
        generated |= {
            Path(aggregate_feed_path(name).lstrip("/")) for name in config.site.feed.formats
        }
    if config.ai.markdown_variants:
        generated |= {
            Path(markdown_variant_url(page.output_url).lstrip("/")) for page in variant_pages
        }
    if config.ai.llms_txt:
        generated.add(Path("llms.txt"))
    if config.ai.llms_full_txt:
        generated.add(Path("llms-full.txt"))
    if config.ai.agent_surface:
        generated |= _AGENT_FILES
    return generated


def _pages_inside_written_files(
    pages: list[Page], page_files: set[Path], config: BartlebyConfig, config_name: str
) -> list[PageError]:
    """Report each page whose output file would have another written file as a directory.

    :param pages: Every page of the build, each with its URL.
    :param page_files: The file each page is written to.
    :param config: The parsed Bartleby config, which names the feed and variant files.
    :param config_name: The config file's name, the file of an error on a generated page.
    """
    # A page at an agent file is reported below, or by the AgentSurfaceError.
    written = page_files | (_generated_files(config, pages) - _AGENT_FILES)
    errors: list[PageError] = []
    for page in pages:
        page_file = _page_file(page.output_url)
        inside = next((parent for parent in page_file.parents if parent in written), None)
        if inside is None and config.ai.agent_surface:
            # A published page at the agent file itself is the AgentSurfaceError; that
            # guard skips a draft, so a draft at the file is reported here.
            below = page_file.parents if page.draft else page_file.parents[1:]
            inside = next((parent for parent in below if parent in _AGENT_FILES), None)
        if inside is None:
            continue
        hint = _collision_hint([page], [], config)
        if not page.generated:
            hint = (
                f"set a `url` in the front matter of {page.source_path.as_posix()} "
                f"that does not name the file {inside.as_posix()}"
            )
        errors.append(
            PageError(
                file_path=config_name if page.generated else str(page.source_path),
                message=format_error(
                    f"{_page_label(page)} would be written inside {inside.as_posix()}, "
                    "a file the build writes",
                    hint=hint,
                ),
            )
        )
    return errors


def _page_label(page: Page) -> str:
    """Name a page in an error: its source path, or what Bartleby generated it for."""
    if not page.generated:
        return page.source_path.as_posix()
    if LISTING_KIND_KEY not in page.custom_metadata:
        return f"the generated taxonomy page {page.title!r}"
    paginator = page.custom_metadata.get("paginator")
    number = paginator.page_number if isinstance(paginator, PaginatorPage) else 1
    return f"the generated listing {page.title!r}" + (f" (page {number})" if number > 1 else "")


def _collision_hint(sharing: list[Page], content: list[Page], config: BartlebyConfig) -> str:
    """The change that gives each page on one URL a URL of its own.

    :param sharing: Every page on the URL.
    :param content: The ones read from ``content/``. The fix is in their front matter; with
        none, it is in a term or in the config.
    :param config: The parsed Bartleby config.
    """
    if content:
        fields = "`url`"
        if all(_slug_moves_page(page, config) for page in content):
            fields = "`slug` or `url`"
        if len(content) < len(sharing):
            # The generated page keeps the URL, so every page the author wrote has to move.
            which = " and ".join(page.source_path.as_posix() for page in content)
        else:
            which = "one of them" if len(content) == 2 else "all but one of them"
        return f"set a different {fields} in the front matter of {which}"

    terms = [page.custom_metadata for page in sharing if "taxonomy_term" in page.custom_metadata]
    if terms:
        taxonomy_name = str(terms[-1]["taxonomy_name"])
        slug_format = config.taxonomies[taxonomy_name].slug_format
        if ".." in slug_format:
            return f"remove the `..` from `taxonomies.{taxonomy_name}.slug_format`"
        if "{slug}" not in slug_format:
            return f"put `{{slug}}` in `taxonomies.{taxonomy_name}.slug_format`"
        return f"rename the term {terms[-1]['taxonomy_term']!r} in the pages that use it"
    content_type_name = sharing[-1].content_type_name
    if len([page for page in sharing if LISTING_KIND_KEY in page.custom_metadata]) > 1:
        return f"put `{{page}}` in `content_types.{content_type_name}.pagination.url_format`"
    return f"rename the content type `{content_type_name}` or the taxonomy of that name"


def _slug_moves_page(page: Page, config: BartlebyConfig) -> bool:
    """Whether a different front matter ``slug`` would give the page a different URL."""
    content_type = config.content_types.get(page.content_type_name or "")
    renamed = replace(page, slug_override=f"{page.slug_override or page.source_path.stem}-2")
    return generate_url(renamed, content_type) != page.output_url


def _filter_and_validate(state: _BuildState, *, include_drafts: bool) -> None:
    """Phase 2: drop drafts, validate metadata, and build the page/nav graph.

    Populates ``state`` with the full page list (content + taxonomy + listing
    pages), navigation, the Jinja environment, the markdown renderer, data
    files, and build info.

    :raises PagePlacementError: When metadata validation fails, or a page cannot be given a
        URL; :class:`UrlCollisionError` when two or more pages share an output URL.
    """
    config = state.config
    plugins = state.plugins
    pages = state.pages

    if not include_drafts:
        published_pages = select_published(pages)
        state.assets = drop_draft_only_assets(state.assets, pages, published_pages)
        pages = published_pages

    # Dispatch on_files only after drafts are filtered out so plugins never
    # operate on pages that the build is about to discard.
    pages = list(plugins.run_event("on_files", pages, config=config))
    state.pages = pages

    metadata_errors = validate_all_metadata(pages, config, state.authors)
    url_errors = assign_urls(pages, config, metadata_errors)
    if metadata_errors or url_errors:
        raise PagePlacementError(metadata_errors, url_errors, pages)

    # A hidden page adds no term, so a term only hidden pages carry gets no page.
    state.taxonomy_data = build_taxonomies(drop_hidden(pages), config)
    taxonomy_pages = generate_taxonomy_pages(state.taxonomy_data, config)
    # Built before the listing intros are read so they render through the same renderer
    # instance the page render loop uses below.
    state.md_renderer = create_markdown_renderer(config, state.theme.icons_dirs())
    state.intros = read_listing_intros(
        config, state.content_dir, state.md_renderer, include_drafts=include_drafts
    )
    listing_pages = generate_listing_pages(pages, config, state.intros)
    state.all_pages = pages + taxonomy_pages + listing_pages
    _check_url_collisions(state, listing_pages)
    state.published = select_published(pages)
    if config.ai.markdown_variants:
        state.markdown_variant_urls = frozenset(page.output_url for page in state.published)

    nav = build_navigation(config, pages)
    link_pages(nav)
    state.nav = plugins.run_event("on_nav", nav, config=config)

    state.env = _plugin_env(state)

    state.data = load_data_files(state.project_dir)
    state.build_info = BuildInfo(date=datetime.date.today(), bartleby_version=bartleby.__version__)


def _plugin_env(state: _BuildState) -> Environment:
    """Create the site's Jinja environment and pass it through the ``on_env`` plugins."""
    env = create_jinja_env(state.config, state.project_dir, state.theme)
    environment: Environment = state.plugins.run_event("on_env", env, config=state.config)
    return environment


def _check_url_collisions(state: _BuildState, listing_pages: list[Page]) -> None:
    """Fail when pages share an output URL, and keep apart what only a draft causes.

    A command that reads drafts to report on them must still pass a site a normal build
    passes, so a URL shared only because of ``state.draft_sources`` goes to
    ``state.draft_collisions``. Their terms are left out of that check too, since a term only
    a draft carries has no page in a normal build.

    :raises UrlCollisionError: When pages of the build being made share a URL.
    """
    config = state.config
    config_name = state.config_path.name
    collisions = find_url_collisions(state.all_pages, config, config_name)
    if collisions and state.draft_sources:
        built = [page for page in state.pages if page.source_path not in state.draft_sources]
        built_terms = generate_taxonomy_pages(build_taxonomies(drop_hidden(built), config), config)
        state.draft_collisions = collisions
        collisions = find_url_collisions(built + built_terms + listing_pages, config, config_name)
    if collisions:
        raise UrlCollisionError(collisions, state.pages)


def _create_staging_dir(state: _BuildState) -> None:
    """Create the temp directory the build writes in, and name the one it will replace.

    Only a build calls this, so a command that stops after the page bodies writes nothing.

    :raises BuildError: When the project directory is not writable.
    """
    state.final_output_dir = state.project_dir / state.config.output_dir
    # Render into a sibling temp directory and swap it into place only on full
    # success, so a failed build never touches the previous good output dir.
    try:
        state.output_dir = Path(tempfile.mkdtemp(prefix=".bartleby-build-", dir=state.project_dir))
    except PermissionError as exc:
        raise _unwritable_output(
            state.project_dir,
            "write the build in",
            f"make {state.project_dir} writable (chmod u+w); the build is staged inside it",
            exc,
        ) from exc
    # mkdtemp creates the directory 0700 and the swap keeps that mode, so give
    # the output the mode a plain mkdir would under the current umask.
    state.output_dir.chmod(0o777 & ~_current_umask())


#: Matches an ``<a>`` opening tag that carries its own ``title`` attribute. The lookbehind
#: refuses a ``-`` or word character before ``title`` so ``data-title`` does not count: a
#: ``data-title`` the author sets through ``attr_list`` is not a tooltip trigger, so it must
#: not load the script. A titled link in a code block is serialized as escaped text
#: (``&lt;a ``) and split across spans, so this pattern never matches inside one.
_TITLED_LINK_RE = re.compile(r"<a\s[^>]*(?<![-\w])title=")

#: Matches the opening tag ``pymdownx.arithmatex`` writes around inline math (a ``span``) and
#: display math (a ``div``). Prose or a code span that only names ``arithmatex`` holds no
#: such tag, so it does not load KaTeX.
_ARITHMATEX_RE = re.compile(r'<(?:span|div) class="arithmatex">')


def _opening_tag_re(tag: str, attribute: str) -> re.Pattern[str]:
    """Match an opening ``tag`` whose attributes include the literal ``attribute`` text.

    The match stays inside one tag (no ``<`` or ``>`` between the tag name and the
    attribute), so a code span or a highlighted sample that spells the attribute out,
    which Python-Markdown writes as text after ``<code>``, never matches.
    """
    return re.compile(rf"<{tag}\s[^<>]*(?<![-\w]){re.escape(attribute)}")


_FOOTNOTE_REF_RE = _opening_tag_re("a", 'class="footnote-ref"')
_LINENOS_RE = _opening_tag_re("span", "data-linenos=")
_TABBED_SET_RE = _opening_tag_re("div", 'class="tabbed-set')
_ANNOTATIONS_RE = _opening_tag_re("ol", 'class="mw-annotations"')
_LIGHTBOX_RE = _opening_tag_re("a", 'class="mw-lightbox"')

#: Maps each per-page asset-usage flag to a predicate over the rendered body HTML
#: that is True when the page uses that feature. Steps 4 through 14 each add one
#: entry so a bundled script or stylesheet loads only where it is needed. Each flag
#: matches the element itself, never the bare class or attribute name, so prose, a code
#: span, or a highlighted sample that spells the markup out loads nothing (a code span
#: escapes ``<`` but keeps the quotes, so a bare ``class="..."`` string is not enough).
#: ``uses_math`` matches the arithmatex element; ``uses_tables`` excludes a numbered code
#: block's layout table, which is a ``<table class="highlighttable">``, and
#: ``uses_tooltips`` fires on the three stock markups the tooltip script handles: an
#: abbreviation, a footnote reference, and a link with a title. ``uses_code_lines`` fires
#: on a numbered code block, whose inline line numbers carry ``data-linenos``, which an
#: unnumbered block has none of.
#: ``uses_tabs`` fires on a ``pymdownx.tabbed`` set, whose wrapper carries ``tabbed-set``.
#: ``uses_mermaid`` fires on markwright's bare ``<pre class="mermaid">`` diagram block (a
#: mermaid fence shown as code is a highlighted block without that class), and
#: ``uses_lightbox`` on a markwright ``a.mw-lightbox`` image link.
_ASSET_USAGE_DETECTORS: dict[str, Callable[[str], bool]] = {
    "uses_math": lambda html: _ARITHMATEX_RE.search(html) is not None,
    "uses_tables": lambda html: html.count("<table") > html.count('<table class="highlighttable"'),
    "uses_tooltips": lambda html: (
        "<abbr " in html
        or _FOOTNOTE_REF_RE.search(html) is not None
        or _TITLED_LINK_RE.search(html) is not None
    ),
    "uses_code_lines": lambda html: _LINENOS_RE.search(html) is not None,
    "uses_tabs": lambda html: _TABBED_SET_RE.search(html) is not None,
    "uses_annotations": lambda html: _ANNOTATIONS_RE.search(html) is not None,
    "uses_mermaid": lambda html: '<pre class="mermaid">' in html,
    "uses_lightbox": lambda html: _LIGHTBOX_RE.search(html) is not None,
}


def asset_usage_flags(html: str) -> dict[str, bool]:
    """Decide which bundled assets a page needs from its rendered body HTML.

    A flag is True when its predicate matches the page's already-rendered HTML,
    so a theme template gates a bundled script or stylesheet on the matching flag
    and loads it only on a page that uses the feature. The flags are computed in
    one scan here; later build steps extend them by adding a detector rather than
    adding a parallel scan.

    :param html: The page's rendered body HTML.
    :returns: A mapping of flag name (``uses_math``, ``uses_tables``, and the flags
        later steps add) to whether the page uses that feature.
    """
    return {flag: detector(html) for flag, detector in _ASSET_USAGE_DETECTORS.items()}


def _log_diagnostics(
    page: Page, diagnostics: list[Diagnostic], *, offset: int | None
) -> list[PageDiagnostic]:
    """Log each markwright diagnostic on a page as one labeled warning with a fix.

    A diagnostic stays a warning in every mode, ``--strict`` included.

    :param page: The page the diagnostics came from.
    :param diagnostics: The page body's :attr:`RenderedContent.diagnostics`.
    :param offset: The front matter's line count, added to each diagnostic's line to give
        the file line; ``None`` when the rendered source's lines are not the file's, so the
        label is the file alone.
    :returns: The same diagnostics as data.
    """
    page_diagnostics: list[PageDiagnostic] = []
    for diagnostic in diagnostics:
        message, hint = describe_diagnostic(diagnostic)
        label = file_path = str(page.source_path)
        line: int | None = None
        if offset is not None and diagnostic.line is not None:
            line = diagnostic.line + offset
            label = f"{file_path}:{line}"
        _LOGGER.warning("%s", format_error(message, source=label, hint=hint))
        page_diagnostics.append(PageDiagnostic(file_path, line, message, hint))
    return page_diagnostics


def _render_page_bodies(state: _BuildState, *, strict: bool) -> None:
    """Phase 3a: render every page's Markdown body to HTML and resolve cross-references.

    Fills ``rendered_content``, ``toc``, ``readtime``, and the excerpt fields on each page
    in ``state.all_pages``, and ``page_markdown``, ``diagnostics``, and ``crossref_errors`` on
    ``state``. The build and :func:`render_content` both call this, so the body a command
    reads is the HTML the built page embeds.

    :raises PageRenderError: When a page fails to render.
    :raises BuildError: When ``strict`` is set and a cross-reference is broken.
    """
    config = state.config
    plugins = state.plugins
    assert state.env is not None
    assert state.build_info is not None
    env = state.env
    build_info = state.build_info
    with warnings.catch_warnings():
        # The section's ConfigWarnings are logged once, when the renderer is built.
        warnings.simplefilter("ignore", ConfigWarning)
        report_diagnostics = markwright_config(config.markwright).warn

    if report_diagnostics:
        for intro in state.intros.values():
            state.diagnostics += _log_diagnostics(
                intro.page, intro.diagnostics, offset=front_matter_lines(intro.page)
            )

    page_errors: list[PageError] = []
    for page in state.all_pages:
        plugins.run_event("on_pre_page", page, config=config)
        # on_page_read_source may return a replacement source string; None falls
        # back to the page's own raw content read at discovery time.
        overridden_source = plugins.run_query("on_page_read_source", page=page, config=config)
        raw_source = overridden_source if overridden_source is not None else page.raw_content
        try:
            source = process_shortcodes(raw_source, {"build": build_info, "page": page}, env)
            source = plugins.run_event("on_page_markdown", source, page=page, config=config)
            state.page_markdown[page.source_path] = source
            rendered = render_markdown(source, state.md_renderer)
            if report_diagnostics and rendered.diagnostics:
                # A diagnostic's line counts lines of `source`; it maps to a file line only
                # when that source is the file's body with its line count unchanged.
                maps_lines = overridden_source is None and source.count("\n") == (
                    page.raw_content.count("\n")
                )
                offset = front_matter_lines(page) if maps_lines else None
                state.diagnostics += _log_diagnostics(page, rendered.diagnostics, offset=offset)
            html_content = plugins.run_event(
                "on_page_content", rendered.html, page=page, config=config
            )
            page.rendered_content = html_content
            page.toc = rendered.toc_tokens
            page.asset_usage = asset_usage_flags(html_content)
        except (ShortcodeError, SnippetError) as exc:
            page_errors.append(PageError(file_path=str(page.source_path), message=str(exc)))
            continue

        content_type = (
            config.content_types.get(page.content_type_name) if page.content_type_name else None
        )
        if content_type is not None and content_type.readtime and page.raw_content:
            page.readtime = calculate_readtime(page.raw_content)
        if content_type is not None and content_type.excerpt_separator and page.raw_content:
            # Listings show the rendered excerpt; feeds and llms.txt get its plain text.
            excerpt_markdown = extract_excerpt(source, content_type.excerpt_separator)
            page.excerpt_html = render_markdown(excerpt_markdown, state.md_renderer).html
            page.excerpt = html_to_plain_text(page.excerpt_html)

    if page_errors:
        raise PageRenderError(page_errors, state.pages, state.env)

    # Cross-reference resolution needs every page rendered before any rewriting,
    # so it lives between the markdown loop above and the template loop below.
    crossref_errors = resolve_all_crossrefs(
        state.all_pages,
        state.content_dir,
        draft_sources=state.draft_sources,
        intros=[intro.page for intro in state.intros.values()],
    )
    state.crossref_errors = crossref_errors
    if crossref_errors:
        for error in crossref_errors:
            _LOGGER.warning(
                "crossref: %s -> %s: %s",
                error.source_path,
                error.target_path,
                error.message,
            )
        if strict:
            raise BuildError(
                [
                    PageError(
                        file_path=error.source_path,
                        message=format_error(
                            f"strict mode: unresolved cross-reference to "
                            f"{error.target_path!r}: {error.message}",
                            hint=error.hint,
                        ),
                    )
                    for error in crossref_errors
                ]
            )


def _render_all_pages(state: _BuildState, *, strict: bool) -> list[str]:
    """Phase 3: render page bodies, then the page templates and the 404.

    Both the markdown render loop and the template render loop collect every
    page-level failure and abort the build (discarding the temp dir) if any
    occurred, instead of stopping on the first error.

    :raises BuildError: When ``strict`` is set and a cross-reference is broken.
    :returns: Every rendered HTML document, including ``404.html``, for icon
        tree-shaking downstream.
    """
    config = state.config
    plugins = state.plugins
    assert state.env is not None
    assert state.build_info is not None
    assert state.output_dir is not None
    assert state.taxonomy_data is not None
    env = state.env
    build_info = state.build_info
    output_dir = state.output_dir
    taxonomy_context = _taxonomy_context(state.taxonomy_data)

    _render_page_bodies(state, strict=strict)

    page_errors: list[PageError] = []
    rendered_html: list[str] = []
    for page in state.all_pages:
        content_type = (
            config.content_types.get(page.content_type_name) if page.content_type_name else None
        )
        template_type = _template_type_for(page, content_type)
        try:
            template_name = resolve_template_name(
                page, template_type, state.project_dir, state.theme
            )
            with template_errors():
                template = env.get_template(template_name)
            context = build_page_context(
                page=page,
                site_config=config.site,
                nav=state.nav.items,
                all_pages=state.all_pages,
                taxonomy_data=taxonomy_context,
                config=config,
                build_info=build_info,
                data=state.data,
                authors=state.authors,
                markdown_variant_urls=state.markdown_variant_urls,
            )
            context = plugins.run_event("on_page_context", context, page=page, config=config)
            with template_errors():
                html = template.render(**context)
            html = plugins.run_event("on_post_page", html, page=page, config=config)
            _write_page(output_dir, page, html)
            rendered_html.append(html)
        except TemplateError as exc:
            page_errors.append(_template_page_error(exc, page, template_name))

    if page_errors:
        raise BuildError(page_errors)

    not_found_html = _render_404(
        env=env,
        config=config,
        nav=state.nav.items,
        all_pages=state.all_pages,
        taxonomy_data=taxonomy_context,
        build_info=build_info,
        data=state.data,
        authors=state.authors,
        project_dir=state.project_dir,
    )
    (output_dir / "404.html").write_text(not_found_html, encoding="utf-8")
    rendered_html.append(not_found_html)
    return rendered_html


def _template_page_error(exc: TemplateError, page: Page, template_name: str) -> PageError:
    """Build the page error for a template that Jinja2 could not load or render.

    :param exc: What Jinja2 raised.
    :param page: The page being rendered.
    :param template_name: The template chosen for the page, which may extend or include the
        one that failed.
    """
    override = page.template_override
    if isinstance(exc, TemplateNotFound) and override is not None and exc.name == override:
        hint = missing_override_hint(override)
    else:
        hint = template_error_hint(exc, template_name)
    return PageError(file_path=str(page.source_path), message=format_error(str(exc), hint=hint))


def _emit_outputs(state: _BuildState, rendered_html: list[str]) -> None:
    """Phase 4: copy assets and write search, feeds, sitemap, robots, AI surfaces.

    Everything written here lands in the temp output dir; the swap into the
    final location happens later in :func:`_finish_build`.

    :raises BuildError: When two pages share a source directory that holds a
        co-located asset (see :class:`bartleby.assets.AssetCollisionError`).
    """
    config = state.config
    assert state.output_dir is not None
    output_dir = state.output_dir
    project_dir = state.project_dir

    try:
        colocated = colocated_destinations(state.assets, state.pages)
    except AssetCollisionError as exc:
        raise BuildError(
            [
                PageError(
                    file_path=page_path,
                    message=format_error(
                        f"co-located asset in shared directory {exc.directory!r} cannot "
                        "be assigned to one page",
                        hint="split it into one bundle directory per page",
                    ),
                )
                for page_path in exc.page_paths
            ]
        ) from exc
    _warn_on_shared_output_paths(state, colocated)
    static_file_count = copy_theme_static(state.theme.static_dirs(), output_dir)
    static_file_count += copy_static_files(project_dir / "static", output_dir)
    _apply_compiled_theme_css(project_dir, output_dir, state.theme)
    static_file_count += copy_colocated_assets(
        state.assets, state.pages, state.content_dir, output_dir
    )
    tree_shake_icons(
        rendered_html + _template_sources(project_dir, state.theme),
        enabled_packs(config.theme.icon_packs),
        output_dir,
        state.theme.icons_dirs(),
    )
    write_search_index(build_search_index(state.pages, config), output_dir)
    generate_feeds(state.published, config, output_dir)
    if config.ai.markdown_variants:
        for page in state.published:
            write_markdown_variant(page, output_dir)
    if config.ai.llms_txt:
        (output_dir / "llms.txt").write_text(
            generate_llms_txt(state.published, config), encoding="utf-8"
        )
    if config.ai.llms_full_txt:
        (output_dir / "llms-full.txt").write_text(
            generate_llms_full_txt(state.published, config), encoding="utf-8"
        )
    # The sitemap lists the listed content plus the generated pages.
    write_sitemap(
        select_listed(state.published) + state.all_pages[len(state.pages) :],
        config.site,
        output_dir,
    )
    if config.ai.agent_surface:
        write_agent_surface(state.published, config, state.authors, state.theme, output_dir)
    static_robots_exists = (project_dir / "static" / "robots.txt").exists()
    write_robots_txt(
        config.site, config.ai, output_dir, static_override_exists=static_robots_exists
    )
    state.static_file_count = static_file_count


def _warn_on_shared_output_paths(
    state: _BuildState, colocated: list[tuple[ColocatedAsset, Path]]
) -> None:
    """Log one warning for each copied file that lands on a path the build also writes.

    A file from ``static/`` or a co-located file is copied over the pages and ``404.html``,
    so the last copy at a path wins there (co-located files are copied after ``static/``),
    and the generated files are written after the copies, so they win over it.
    ``static/robots.txt`` is the documented override: the build then writes no
    ``robots.txt``, so it is never reported.

    :param state: The build state, with every page and its URL.
    :param colocated: Each co-located asset with the path it is copied to.
    """
    static_dir = state.project_dir / "static"
    copies = [
        (f"static/{source.relative_to(static_dir).as_posix()}", source.relative_to(static_dir))
        for source in sorted(static_dir.rglob("*"))
        if source.is_file()
    ]
    copies += [(f"content/{asset.source_path.as_posix()}", target) for asset, target in colocated]
    last_copy = {target: label for label, target in copies}
    pages_by_file = {_page_file(page.output_url): page for page in state.all_pages}
    generated = _generated_files(state.config, state.published) - {_NOT_FOUND_FILE}
    if (static_dir / _ROBOTS_FILE).exists():
        generated.discard(_ROBOTS_FILE)
    for label, target in copies:
        if target in pages_by_file or target == _NOT_FOUND_FILE:
            winner = last_copy[target]
            page = pages_by_file.get(target)
            if winner != label:
                other = winner
            elif page is not None:
                other = _page_label(page)
            else:
                other = "the 404 page"
            message = f"{label} and {other} are both written to {target.as_posix()}; {winner} wins"
        elif target in generated:
            message = (
                f"{label} and the generated {target.as_posix()} are both written to "
                f"{target.as_posix()}; the generated {target.as_posix()} wins"
            )
        else:
            continue
        hint = f"move {label} to a path the build does not write, or delete it"
        _LOGGER.warning("%s", format_error(message, hint=hint))


def _finish_build(
    state: _BuildState, *, started: float, dry_run: bool
) -> BuildResult | DryRunResult:
    """Phase 5: swap the temp output into place (or diff it) and fire ``on_post_build``.

    On ``dry_run`` the temp tree is diffed against the existing output and
    discarded; otherwise it atomically replaces the previous output directory.
    Either path fires ``on_post_build`` before returning.
    """
    plugins = state.plugins
    config = state.config
    assert state.output_dir is not None
    assert state.final_output_dir is not None
    build_dir = state.output_dir
    final_output_dir = state.final_output_dir

    if dry_run:
        diff = _diff_output_trees(build_dir, final_output_dir)
        shutil.rmtree(build_dir, ignore_errors=True)
        plugins.run_event("on_post_build", config)
        return diff

    _swap_output_into_place(
        build_dir, final_output_dir, must_keep=(state.config_path, state.content_dir)
    )
    plugins.run_event("on_post_build", config)

    duration = time.perf_counter() - started
    _LOGGER.debug(
        "wrote %d pages to %s in %.0f ms", len(state.all_pages), final_output_dir, duration * 1000
    )
    return BuildResult(
        page_count=len(state.all_pages),
        duration_seconds=duration,
        config=config,
        static_file_count=state.static_file_count,
        output_dir=f"{display_output_dir(final_output_dir, state.project_dir)}/",
    )


def display_output_dir(output_dir: Path, project_dir: Path) -> str:
    """Name the output directory the way the build reports it.

    :param output_dir: The directory the site was written to.
    :param project_dir: The directory holding ``bartleby.yml``.
    :returns: The path relative to the project when it sits under the project,
        otherwise the absolute path.
    """
    resolved = output_dir.resolve()
    project = project_dir.resolve()
    if resolved.is_relative_to(project) and resolved != project:
        return resolved.relative_to(project).as_posix()
    return str(resolved)


def _current_umask() -> int:
    """Read the process umask, which the standard library only exposes by setting it."""
    umask = os.umask(0)
    os.umask(umask)
    return umask


def _apply_compiled_theme_css(project_dir: Path, output_dir: Path, theme: ResolvedTheme) -> None:
    """Override the shipped CSS with the project's compiled ``.bartleby/theme.css``.

    The compiled CSS wins only when it exists and is at least as new as the
    template tree (see :func:`bartleby.theme_compile.active_theme_css`). The
    build never downloads the Tailwind binary; it only consumes an already
    compiled stylesheet produced by ``bartleby theme compile``.
    """
    compiled = active_theme_css(project_dir, theme)
    if compiled is None:
        return
    destination = output_dir / "css" / "main.css"
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(compiled, destination)


@contextmanager
def _pair_failure_hooks(plugins: PluginCollection) -> Iterator[None]:
    """Fire ``on_build_error`` then ``on_shutdown`` when any exception leaves the block.

    Wrap ``on_startup`` and every phase after it. This is the single place that turns a
    failure (a :class:`BuildError`, another labeled error, or a bug) into the
    ``on_build_error`` hook (which receives the error, so a plugin can inspect every
    :class:`PageError` a :class:`BuildError` collected in one call) and the
    ``on_shutdown`` that pairs ``on_startup``. A future raise cannot skip the hooks.
    Nothing is handled here: the error is re-raised as it came.
    The two events are dispatched outside the guarded block, so a failure in one of them
    propagates and fires neither again.
    The block's own cleanup removes the temp build directory: :func:`build`'s
    ``finally`` block is the single removal site, so a failed build never leaves
    output behind.

    :param plugins: The active plugin collection to dispatch the hooks through.
    :raises PluginError: When a handler of either event fails.
    """
    try:
        yield
    except Exception as error:
        plugins.run_event("on_build_error", error)
        plugins.run_lifecycle("on_shutdown")
        raise


def _template_type_for(page: Page, content_type: object) -> str:
    """Pick the template type bucket: taxonomy and listing pages bypass post/page logic."""
    taxonomy_kind = page.custom_metadata.get(TAXONOMY_KIND_KEY)
    if taxonomy_kind == TaxonomyKind.TERM:
        return "taxonomy"
    if taxonomy_kind == TaxonomyKind.INDEX:
        return "taxonomy_index"
    if page.custom_metadata.get(LISTING_KIND_KEY) == ListingKind.CONTENT_TYPE:
        return "list"
    return "post" if content_type is not None else "page"


def _taxonomy_context(taxonomy_data: AllTaxonomies) -> dict[str, object]:
    """Adapt :class:`AllTaxonomies` into a template-friendly dict."""
    return {
        "global": taxonomy_data.global_taxonomies,
        "by_content_type": taxonomy_data.content_type_taxonomies,
    }


def _render_404(
    *,
    env: Environment,
    config: BartlebyConfig,
    nav: list[Any],
    all_pages: list[Page],
    taxonomy_data: dict[str, Any],
    build_info: BuildInfo,
    data: dict[str, object],
    authors: dict[str, Author],
    project_dir: Path,
) -> str:
    """Render the standalone ``404.html`` from the theme's 404 template.

    The 404 page is not a content page, so it carries a synthetic
    :class:`~bartleby.content.Page` that supplies the title and URL the base
    template expects. The project may override ``404.html`` in its own
    templates directory; resolution goes through Jinja's loader so the 5-level
    cascade still applies.

    :returns: The fully rendered 404 HTML.
    :raises BuildError: When the 404 template fails to load or render.
    """
    from bartleby.content import Page

    not_found_source = project_dir / "content" / "404.md"
    not_found_page = Page(
        source_path=Path("404.md"),
        abs_source_path=not_found_source,
        title="404 - Not Found",
        description="The requested page could not be found.",
    )
    not_found_page.output_url = "/404.html"
    context = build_page_context(
        page=not_found_page,
        site_config=config.site,
        nav=nav,
        all_pages=all_pages,
        taxonomy_data=taxonomy_data,
        config=config,
        build_info=build_info,
        data=data,
        authors=authors,
    )
    try:
        with template_errors():
            return env.get_template("404.html").render(**context)
    except TemplateError as exc:
        raise BuildError([_template_page_error(exc, not_found_page, "404.html")]) from exc


def _template_sources(project_dir: Path, theme: ResolvedTheme) -> list[str]:
    """Return the raw text of every theme and project template.

    Tree-shaking scans rendered HTML for icon references, but icons can also be
    referenced directly in template markup that never appears verbatim in any
    single rendered page (e.g. a partial included only on some pages). Reading
    the template sources ensures those references are retained too. An icon
    name is ASCII, so bytes that are not UTF-8 are replaced and do not matter.
    """
    sources: list[str] = []
    template_roots = [*theme.templates_dirs(), project_dir / "templates"]
    for root in template_roots:
        if not root.is_dir():
            continue
        for template_file in root.rglob("*.html"):
            sources.append(template_file.read_text(encoding="utf-8", errors="replace"))
    return sources


async def async_build(
    config_path: Path,
    *,
    include_drafts: bool = False,
    strict: bool = False,
    overrides: list[str] | None = None,
) -> BuildResult:
    """Async wrapper around :func:`build` for use with ``asyncio.run``.

    The sync build does the heavy lifting; this coroutine offloads it to a
    worker thread (so the surrounding async program, e.g. the dev server's
    HTTP loop, can keep running) and returns the same :class:`BuildResult`.
    Plugin hooks always execute in the calling process: by running the build
    in a thread (not a child process) the hook registration, dispatch, and
    Jinja2 environment never cross a process boundary.
    """
    import asyncio

    return await asyncio.to_thread(
        build, config_path, include_drafts=include_drafts, strict=strict, overrides=overrides
    )


def extract_excerpt(markdown_source: str, separator: str | None) -> str:
    """Return the excerpt portion of ``markdown_source``.

    :param markdown_source: Raw markdown content.
    :param separator: The configured excerpt separator (e.g. ``<!-- more -->``)
        or ``None`` to fall back to the first paragraph.
    :returns: The excerpt as raw markdown (caller decides whether to render).
    """
    if separator and separator in markdown_source:
        return markdown_source.split(separator, 1)[0].strip()
    paragraphs = [block.strip() for block in markdown_source.split("\n\n") if block.strip()]
    return paragraphs[0] if paragraphs else ""


def calculate_readtime(text: str) -> int:
    """Estimate read time in minutes assuming ~265 words per minute.

    :param text: Page text (markdown or HTML; tags are stripped first).
    :returns: Integer number of minutes, always at least ``1``.
    """
    plain = _HTML_TAG_RE.sub(" ", text)
    word_count = len(plain.split())
    if word_count == 0:
        return 1
    minutes = max(1, round(word_count / _WORDS_PER_MINUTE))
    return minutes


def build_dry_run(
    config_path: Path,
    *,
    include_drafts: bool = False,
    strict: bool = False,
    overrides: list[str] | None = None,
) -> DryRunResult:
    """Run the build pipeline in dry-run mode and return what would change.

    Convenience wrapper around :func:`build` with ``dry_run=True``; the return
    type is narrowed to :class:`DryRunResult` for callers that only want a diff.

    :param config_path: Path to ``bartleby.yml``.
    :param include_drafts: Forwarded to :func:`build`.
    :param strict: Forwarded to :func:`build`.
    :param overrides: Forwarded to :func:`build`.
    :returns: The :class:`DryRunResult` describing added/modified/unchanged/deleted output.
    """
    return build(
        config_path,
        include_drafts=include_drafts,
        strict=strict,
        dry_run=True,
        overrides=overrides,
    )


def _diff_output_trees(new_dir: Path, current_dir: Path) -> DryRunResult:
    """Compare a freshly rendered output tree against the existing ``site/``.

    Files are compared by relative path and byte content. A path present only in
    the new tree is *added*; present in both with differing bytes is *modified*;
    identical in both is *unchanged*; present only in the current tree is *deleted*.

    :param new_dir: The freshly rendered (temp) output tree.
    :param current_dir: The existing ``site/`` directory (may not exist).
    :returns: A :class:`DryRunResult` with sorted path lists.
    """
    new_files = _relative_files(new_dir)
    current_files = _relative_files(current_dir) if current_dir.exists() else set()

    added: list[str] = []
    modified: list[str] = []
    unchanged: list[str] = []
    for relative in sorted(new_files):
        display = f"{current_dir.name}/{relative}"
        if relative not in current_files:
            added.append(display)
        elif (new_dir / relative).read_bytes() == (current_dir / relative).read_bytes():
            unchanged.append(display)
        else:
            modified.append(display)
    deleted = sorted(f"{current_dir.name}/{relative}" for relative in current_files - new_files)
    return DryRunResult(added=added, modified=modified, unchanged=unchanged, deleted=deleted)


def _relative_files(root: Path) -> set[str]:
    """Return every file under ``root`` as a POSIX path relative to ``root``."""
    return {path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file()}


def _swap_output_into_place(
    build_dir: Path, final_output_dir: Path, *, must_keep: tuple[Path, ...]
) -> None:
    """Replace ``final_output_dir`` with the freshly built ``build_dir``.

    The previous output is moved aside into a sibling holding directory, the
    new tree is moved into place, and only then is the old one deleted, so
    there is no moment with no output to serve. When the second move fails
    (another filesystem that ran out of space, say), the old output is moved
    back and the error is raised. A symlinked output directory keeps the link
    and swaps its target.

    :param build_dir: The temp directory holding the completed build output.
    :param final_output_dir: The destination ``site/`` directory to swap in.
    :param must_keep: Paths the build reads (the config file and ``content/``);
        an output directory holding any of them is refused rather than deleted.
    :raises BuildError: If the output directory holds a path in ``must_keep``, or
        the operating system refuses to replace it.
    """
    target = final_output_dir.resolve()
    for kept in must_keep:
        if kept.resolve().is_relative_to(target):
            message = format_error(
                f"refusing to replace {final_output_dir.name}: it holds {kept.name}",
                hint="set output_dir in bartleby.yml to a directory the build does not read",
            )
            raise BuildError([PageError(file_path=str(final_output_dir), message=message)])

    hint = (
        f"make {final_output_dir} writable (chmod u+w), "
        "or set output_dir in bartleby.yml elsewhere"
    )
    retired: Path | None = None
    try:
        if target.exists():
            holding = Path(tempfile.mkdtemp(prefix=".bartleby-old-", dir=target.parent))
            retired = holding / target.name
            shutil.move(target, retired)
    except PermissionError as exc:
        raise _unwritable_output(final_output_dir, "replace", hint, exc) from exc

    try:
        shutil.move(build_dir, target)
    except OSError as exc:
        # A cross-filesystem move copies first, so drop any partial copy before
        # the old output goes back where it was.
        if target.exists():
            shutil.rmtree(target, ignore_errors=True)
        if retired is not None:
            shutil.move(retired, target)
            retired.parent.rmdir()
        if isinstance(exc, PermissionError):
            raise _unwritable_output(final_output_dir, "replace", hint, exc) from exc
        raise

    if retired is not None:
        try:
            shutil.rmtree(retired.parent)
        except PermissionError as exc:
            raise _unwritable_output(retired, "remove the previous", hint, exc) from exc


def _unwritable_output(path: Path, action: str, hint: str, exc: PermissionError) -> BuildError:
    """Build the labeled error for an output location the build is not allowed to change.

    :param path: The directory the build could not write to.
    :param action: What the build was doing, completing "cannot ... <path>".
    :param hint: The concrete fix, which differs by what the build was doing.
    :param exc: The operating-system error, whose reason is quoted.
    """
    message = format_error(
        f"cannot {action} {path.name}: {exc.strerror}",
        hint=hint,
    )
    return BuildError([PageError(file_path=str(path), message=message)])


def _page_file(output_url: str) -> Path:
    """The file a page at ``output_url`` is written to, relative to the output directory."""
    return Path(normalise_url(output_url).strip("/")) / "index.html"


def _write_page(output_dir: Path, page: Page, html: str) -> None:
    """Write the rendered HTML for ``page`` to its output URL location."""
    destination = output_dir / _page_file(page.output_url)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(html, encoding="utf-8")
