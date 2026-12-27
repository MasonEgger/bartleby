# ABOUTME: Jinja2 template environment, lookup cascade, and context building.
# Implements the 6-level template lookup, data loading, and per-page context dicts.

from __future__ import annotations

import logging
import sys
import tomllib
from contextlib import contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

import jinja2
import yaml

from bartleby.config_model import ConfigError, yaml_location
from bartleby.errors import VALUE_ERRORS, describe_value_error
from bartleby.feeds import feed_links_for_page
from bartleby.llm import generate_jsonld, markdown_variant_url
from bartleby.seo import generate_all_meta_tags
from bartleby.taxonomies import taxonomy_links_for
from bartleby.theme_loader import default_theme

if TYPE_CHECKING:
    import datetime
    from collections.abc import Callable, Iterator
    from pathlib import Path

    from bartleby.authors import Author
    from bartleby.config import BartlebyConfig, SiteConfig
    from bartleby.content import Page
    from bartleby.theme_loader import ResolvedTheme

_LOGGER = logging.getLogger("bartleby")


@dataclass(slots=True)
class BuildInfo:
    """Build-level metadata exposed to every template under ``build``."""

    date: datetime.date
    bartleby_version: str


def make_feature_checker(features: list[str]) -> Callable[[str], bool]:
    """Return a ``feature(name)`` predicate backed by the resolved feature list.

    Templates call the returned callable to gate markup on whether a theme
    feature is enabled. The set of valid names is owned by
    :data:`bartleby.theme_loader.THEME_FEATURES`; this helper only reports membership
    in the *enabled* subset, so a name's validity is enforced earlier, during
    config validation.

    :param features: The enabled ``theme.features`` names for this build.
    :returns: A callable that returns ``True`` when its argument is enabled.
    """
    enabled = frozenset(features)

    def feature(name: str) -> bool:
        return name in enabled

    return feature


def template_search_bases(project_dir: Path, theme: ResolvedTheme | None = None) -> list[Path]:
    """Return the base directories the Jinja loader searches, in cascade order.

    Single source of truth for the template search cascade: both
    :func:`create_jinja_env` (the whole-file template loader) and
    :func:`shortcode_search_roots` (shortcode discovery) build their search
    locations from this one list, so adding or reordering a location here
    updates both automatically and they cannot drift apart.

    :param project_dir: Directory containing the user's site (where
        ``overrides/``, ``templates/``, ``partials/``, ``shortcodes/``, and
        ``data/`` live).
    :param theme: The resolved theme chain. Defaults to the default theme.
    :returns: Candidate base directories, in cascade order: project
        ``overrides/``, ``templates/``, the project root, then each theme
        layer's ``templates/`` directory leaf-first (child before parent).
    """
    active_theme = default_theme() if theme is None else theme
    return [
        project_dir / "overrides",
        project_dir / "templates",
        project_dir,
        *active_theme.templates_dirs(),
    ]


def create_jinja_env(
    config: BartlebyConfig, project_dir: Path, theme: ResolvedTheme | None = None
) -> jinja2.Environment:
    """Build the project's Jinja2 environment with the 6-level search cascade.

    :param config: Parsed Bartleby config.
    :param project_dir: Directory containing the user's site (where
        ``overrides/``, ``templates/``, ``partials/``, ``shortcodes/``, and
        ``data/`` live).
    :param theme: The resolved theme chain. Defaults to the default theme.
    :returns: A configured :class:`jinja2.Environment` with autoescaping on
        for ``.html`` files.
    """
    search_paths = [str(base) for base in template_search_bases(project_dir, theme)]
    loader = jinja2.FileSystemLoader(search_paths)
    env = jinja2.Environment(
        loader=loader,
        autoescape=jinja2.select_autoescape(["html", "htm", "xml"]),
        keep_trailing_newline=True,
    )
    env.globals["feature"] = make_feature_checker(config.theme.features)
    return env


def shortcode_search_roots(project_dir: Path, theme: ResolvedTheme | None = None) -> list[Path]:
    """Return the directories searched for ``shortcodes/{name}.html`` templates.

    Derived from :func:`template_search_bases`, the same base list
    :func:`create_jinja_env` uses to build the Jinja loader's search path.
    This guarantees discovery covers every location the loader can actually
    resolve ``shortcodes/{name}.html`` against, including
    ``overrides/shortcodes``. Template resolution and shortcode discovery
    (``bartleby.cli._discover_shortcode_names``) share this one source, so
    they cannot drift.

    :param project_dir: Directory containing the user's site.
    :param theme: The resolved theme chain. Defaults to the default theme.
    :returns: Candidate shortcode directories, in cascade order. Callers
        should check :meth:`Path.is_dir` before globbing; none of these are
        guaranteed to exist.
    """
    return [base / "shortcodes" for base in template_search_bases(project_dir, theme)]


def resolve_template_name(
    page: Page, template_type: str, project_dir: Path, theme: ResolvedTheme | None = None
) -> str:
    """Return the template name to render for ``page``.

    Implements the 6-level lookup cascade documented in spec.md. Each level is
    checked, in order, against ``overrides/``, then ``templates/``, then each theme
    layer's templates directory leaf-first (first existing file wins, so a child
    theme's copy beats its parent's):

    1. Page front matter ``template`` override (returned immediately)
    2. Content-type taxonomy templates (only when ``template_type`` is
       ``"taxonomy"`` and the page has a content type)
    3. ``{content_type}/{template_type}.html``
    4. ``{content_type}/base.html``
    5. ``defaults/{template_type}.html``
    6. Theme fallback: ``{template_type}.html``, plus an ultimate ``page.html``
       fallback for any non-``page`` template type

    :param page: The page being rendered.
    :param template_type: One of ``"post"``, ``"list"``, ``"page"``,
        ``"taxonomy"``, ``"taxonomy_index"``.
    :param project_dir: The user's project directory.
    :param theme: The resolved theme chain. Defaults to the default theme.
    :returns: A template name resolvable by the Jinja2 environment. When no
        candidate exists on disk the last candidate is returned, so Jinja2's
        ``TemplateNotFound`` surfaces the concrete missing name.
    """
    if page.template_override:
        return page.template_override

    candidates: list[str] = []
    content_type = page.content_type_name
    if template_type == "taxonomy" and content_type:
        taxonomy_name = page.custom_metadata.get("taxonomy_name")
        if isinstance(taxonomy_name, str):
            candidates.append(f"{content_type}/taxonomy/{taxonomy_name}.html")
        candidates.append(f"{content_type}/taxonomy.html")
    if content_type:
        candidates.append(f"{content_type}/{template_type}.html")
        candidates.append(f"{content_type}/base.html")
    candidates.append(f"defaults/{template_type}.html")
    candidates.append(f"{template_type}.html")
    if template_type != "page":
        candidates.append("page.html")

    active_theme = default_theme() if theme is None else theme
    lookup_dirs = [
        project_dir / "overrides",
        project_dir / "templates",
        *active_theme.templates_dirs(),
    ]

    for candidate in candidates:
        if any((lookup_dir / candidate).exists() for lookup_dir in lookup_dirs):
            return candidate
    # Nothing matched on disk. Log the full candidate list so the eventual
    # Jinja2 TemplateNotFound has context, then return the last candidate so
    # that error names a concrete template rather than failing silently here.
    _LOGGER.warning(
        "no template found for %s (type %r); tried: %s",
        page.source_path,
        template_type,
        ", ".join(candidates),
    )
    return candidates[-1]


class TemplateCodeError(jinja2.TemplateError):
    """A template's own code raised a plain Python exception, such as ``{{ "a" + 1 }}``."""


class TemplateEncodingError(TemplateCodeError):
    """A template file is not UTF-8 text."""


# What an expression, a tag, or a built-in filter in a template can raise besides a
# TemplateError. RuntimeError covers a template that includes itself without end.
_TEMPLATE_CODE_EXCEPTIONS = (
    ArithmeticError,
    AttributeError,
    LookupError,
    RuntimeError,
    TypeError,
    ValueError,
)


@contextmanager
def template_errors() -> Iterator[None]:
    """Raise every mistake in a template as a ``jinja2.TemplateError``.

    Wrap only the call that loads or renders a template. An exception from Python code the
    template calls, such as a filter a hook registered, is not the template's mistake and
    leaves the block unchanged.

    :raises TemplateEncodingError: When a template file is not UTF-8 text.
    :raises TemplateCodeError: When the template's own code raised a Python exception.
    """
    try:
        yield
    except jinja2.TemplateError:
        raise
    except _TEMPLATE_CODE_EXCEPTIONS as exc:
        if not _raised_by_template(exc):
            raise
        if isinstance(exc, UnicodeDecodeError):
            raise TemplateEncodingError("the template is not UTF-8 text") from exc
        raise TemplateCodeError(f"{type(exc).__name__}: {exc}") from exc


def _raised_by_template(exc: Exception) -> bool:
    """Whether no Python code outside Jinja2 and the standard library ran below the template."""
    entered = False
    traceback = exc.__traceback__
    while traceback is not None:
        module_globals = traceback.tb_frame.f_globals
        package = str(module_globals.get("__name__")).partition(".")[0]
        if package == "jinja2" or "__jinja_exception__" in module_globals:
            entered = True
        elif entered and package != "markupsafe" and package not in sys.stdlib_module_names:
            return False
        traceback = traceback.tb_next
    return entered


def template_error_hint(exc: jinja2.TemplateError, template_name: str) -> str:
    """Say how to fix a template that Jinja2 could not load or render.

    :param exc: What :func:`template_errors` raised.
    :param template_name: The template asked for, which may extend or include the one at fault.
    """
    if isinstance(exc, jinja2.TemplateNotFound):
        return (
            f"create templates/{exc.name or template_name}, or correct the `extends`, "
            "`include`, or `import` tag that names it"
        )
    if isinstance(exc, jinja2.TemplateSyntaxError):
        return f"correct the template syntax at line {exc.lineno} of {exc.name or template_name}"
    if isinstance(exc, TemplateEncodingError):
        return f"save {template_name}, and any template it uses, as UTF-8"
    return (
        f"correct the expression or tag that raises this in {template_name} or a template it uses"
    )


def missing_override_hint(template_name: str) -> str:
    """Say how to fix a page whose ``template:`` names a template that does not exist."""
    return f"create templates/{template_name}, or correct `template:` in the page's front matter"


def load_data_files(project_dir: Path) -> dict[str, object]:
    """Load every YAML/TOML file under ``project_dir/data/`` keyed by stem.

    :param project_dir: The user's project directory.
    :returns: Mapping of file stem to parsed file contents. Returns ``{}``
        when the ``data/`` directory does not exist.
    :raises ConfigError: When a file is not valid YAML or TOML, or is not UTF-8 text.
    """
    data_dir = project_dir / "data"
    if not data_dir.exists():
        return {}

    result: dict[str, object] = {}
    for path in sorted(data_dir.iterdir()):
        if not path.is_file():
            continue
        try:
            if path.suffix in {".yaml", ".yml"}:
                parsed: Any = yaml.safe_load(path.read_text(encoding="utf-8"))
            elif path.suffix == ".toml":
                parsed = tomllib.loads(path.read_text(encoding="utf-8"))
            else:
                continue
        except tomllib.TOMLDecodeError as exc:
            raise ConfigError(
                f"invalid TOML: {exc}", hint="correct the syntax at that position", source=path
            ) from exc
        except yaml.YAMLError as exc:
            problem = getattr(exc, "problem", None) or "it cannot be parsed"
            raise ConfigError(
                f"invalid YAML{yaml_location(exc)}: {problem}",
                hint="correct the indentation, quotes, or brackets there",
                source=path,
            ) from exc
        except VALUE_ERRORS as exc:
            file_problem, hint = describe_value_error(exc)
            raise ConfigError(file_problem, hint=hint, source=path) from exc
        result[path.stem] = parsed
    return result


def build_page_context(
    *,
    page: Page,
    site_config: SiteConfig,
    nav: list[Any],
    all_pages: list[Page],
    taxonomy_data: dict[str, Any],
    config: BartlebyConfig,
    build_info: BuildInfo,
    data: dict[str, object],
    authors: dict[str, Author] | None = None,
    markdown_variant_urls: frozenset[str] = frozenset(),
) -> dict[str, object]:
    """Build the template context dict for one page.

    :param markdown_variant_urls: Output URLs that have a Markdown variant on disk.
        ``markdown_url`` is the page's variant URL when it is in this set, else ``None``,
        so the alternate link and the variant file cannot disagree.

    :param authors: Optional mapping of author key to :class:`Author` object,
        used to resolve ``page.author_keys`` into rich objects with ``name``,
        ``url``, ``avatar``, etc. for templates. Keys with no matching entry
        are exposed as the raw key string. Also fills ``page.taxonomy_links``
        (taxonomy name to ``TermLink`` objects with ``term`` and ``url``) from
        ``taxonomy_data``, so themes link terms without building URLs by hand.
    :returns: Mapping with the standard Bartleby context keys: ``site``,
        ``page``, ``nav``, ``pages``, ``taxonomies``, ``config``, ``build``,
        ``data``, ``extra_css``, ``extra_js``, ``seo``, ``feed_links``,
        ``jsonld``, ``markdown_url``. The ``page`` value is the :class:`Page` dataclass itself,
        so every page attribute is reachable in templates without this
        builder enumerating it. ``jsonld`` is the pre-serialized JSON-LD
        string from :func:`bartleby.llm.generate_jsonld`, so the template and
        Python paths cannot diverge.
    """
    page.authors = _resolve_author_objects(page.author_keys, authors or {})
    page.taxonomy_links = taxonomy_links_for(
        page, taxonomy_data.get("global", {}), taxonomy_data.get("by_content_type", {})
    )
    return {
        "site": _site_namespace(site_config),
        "page": page,
        "nav": nav,
        "pages": all_pages,
        "taxonomies": taxonomy_data,
        "config": config,
        "build": {
            "date": build_info.date,
            "bartleby_version": build_info.bartleby_version,
        },
        "data": data,
        "extra_css": list(config.extra_css),
        "extra_js": list(config.extra_js),
        "seo": generate_all_meta_tags(page, site_config),
        "feed_links": feed_links_for_page(page, config),
        "jsonld": generate_jsonld(page, site_config),
        "markdown_url": (
            markdown_variant_url(page.output_url)
            if page.output_url in markdown_variant_urls
            else None
        ),
    }


def _site_namespace(site_config: SiteConfig) -> dict[str, object]:
    """Expose :class:`SiteConfig` as a plain dict for templates."""
    return {
        "title": site_config.title,
        "url": site_config.url,
        "description": site_config.description,
        "author": site_config.author,
        "default_image": site_config.default_image,
        "twitter": site_config.twitter,
        "language": site_config.language,
    }


def _resolve_author_objects(
    author_keys: list[str], authors: dict[str, Author]
) -> list[Author | str]:
    """Map ``author_keys`` to :class:`Author` objects, falling back to the key itself.

    Returning the bare key string for unknown authors keeps the build going;
    metadata validation is the right place to fail on unknown keys, not here.
    """
    resolved: list[Author | str] = []
    for key in author_keys:
        author = authors.get(key)
        resolved.append(author if author is not None else key)
    return resolved
