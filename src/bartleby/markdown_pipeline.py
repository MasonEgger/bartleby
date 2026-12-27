# ABOUTME: Markdown rendering pipeline with all default extensions configured.
# Wires markwright, pymdownx, and standard extensions into Python-Markdown.

"""The Markdown rendering pipeline.

The markwright extensions and their options come from markwright's public config API,
driven by the ``markwright:`` section of ``bartleby.yml``: the section goes to
``config_from_mapping`` as written, ``selected_extensions`` names what loads, and
``extension_configs`` supplies the options. Bartleby never reimplements markwright's
schema; the one markwright setting it defaults differently is ``warn``, on unless the
section sets it, so the build logs each render problem markwright reports (see
:func:`describe_diagnostic`). Every other markwright default applies (embeds load
eagerly, for one). The pymdownx and standard extensions
below load after markwright's, which keeps ``markwright.fence`` ahead of
``pymdownx.superfences``.
"""

from __future__ import annotations

import difflib
import importlib
import logging
import traceback
import warnings
from dataclasses import dataclass, field
from html.parser import HTMLParser
from http.client import HTTPException
from typing import TYPE_CHECKING, Any

import markdown
from markdown.extensions import Extension
from markwright import (
    ConfigWarning,
    Diagnostic,
    OptionError,
    RenderWarning,
    extension_configs,
    selected_extensions,
)

from bartleby.accessibility import AccessibilityMarkup
from bartleby.config import ConfigError, markwright_config
from bartleby.errors import format_error
from bartleby.icons import enabled_packs, shortcode_packs
from bartleby.theme_loader import default_theme

if TYPE_CHECKING:
    from pathlib import Path

    from bartleby.config import BartlebyConfig

_LOGGER = logging.getLogger("bartleby")

_BUNDLED_EXTENSIONS: tuple[str, ...] = (
    # pymdownx
    "pymdownx.superfences",
    "pymdownx.highlight",
    "pymdownx.inlinehilite",
    "pymdownx.tabbed",
    "pymdownx.details",
    "pymdownx.tasklist",
    "pymdownx.arithmatex",
    "pymdownx.keys",
    "pymdownx.mark",
    "pymdownx.caret",
    "pymdownx.tilde",
    "pymdownx.critic",
    "pymdownx.smartsymbols",
    "pymdownx.emoji",
    "pymdownx.snippets",
    "pymdownx.blocks.caption",
    # Standard Python-Markdown extensions
    "tables",
    "toc",
    "attr_list",
    "def_list",
    "footnotes",
    "admonition",
    "abbr",
    "md_in_html",
)

# Options Bartleby sets on its own bundled pymdownx extensions. A ``markdown_extensions``
# override for one of these merges over its entry, so an unrelated key keeps the rest.
# The alternate tab style emits the .tabbed-labels row both bundled themes style; the
# legacy markup has no row. Generic math emits ``\(...\)`` and ``\[...\]`` inside
# ``.arithmatex`` elements, which MathJax 3 and KaTeX's auto-render script both read; the
# default emits MathJax 2 ``<script type="math/tex">`` blocks that neither one typesets.
# Emoji are the characters themselves (``to_alt`` on the twemoji index), so a page makes
# no request to an emoji CDN; ``to_svg`` or ``to_png`` opts a site into images.
# The highlight options buy per-line anchors and no layout table: ``line_spans`` wraps
# each line in ``<span id="__span-B-N">``, ``anchor_linenums`` makes each number a real
# link to ``#__codelineno-B-N`` (so a reader can tab to it and share it), and
# ``pymdownx-inline`` draws the number from CSS rather than a two-column
# ``<table class="highlighttable">``. A site can set ``linenums_style: table`` to get the
# old layout back; the override keeps ``anchor_linenums`` so the numbers stay links.
_BUNDLED_EXTENSION_CONFIGS: dict[str, dict[str, object]] = {
    "pymdownx.tabbed": {"alternate_style": True},
    "pymdownx.arithmatex": {"generic": True},
    "pymdownx.highlight": {
        "anchor_linenums": True,
        "line_spans": "__span",
        "linenums_style": "pymdownx-inline",
    },
    "pymdownx.emoji": {
        "emoji_index": "pymdownx.emoji.twemoji",
        "emoji_generator": "pymdownx.emoji.to_alt",
    },
}

# pymdownx.emoji takes callables for these two keys; bartleby.yml can only hold a string,
# so a string (the bundled defaults included) is a dotted path resolved to the callable
# before the renderer builds.
_EMOJI_CALLABLE_KEYS = ("emoji_index", "emoji_generator")


# Where the bundled ``--8<--`` syntax lives, and what reading a snippet raises. The module
# has no type stubs, so it is named here rather than imported.
_SNIPPETS_MODULE = "pymdownx.snippets"
_SnippetMissingError: type[Exception] = importlib.import_module(
    _SNIPPETS_MODULE
).SnippetMissingError
_UNREADABLE_SNIPPET = (_SnippetMissingError, HTTPException, ValueError, OSError)


class SnippetError(Exception):
    """Raised when a page's ``--8<--`` line names something that cannot be read.

    Message contract: ``<problem> (fix: <hint>)``. The caller knows the page and names it.
    """


@dataclass(slots=True)
class RenderedContent:
    """The result of rendering markdown to HTML.

    :ivar html: The rendered HTML.
    :ivar toc_tokens: The heading hierarchy from the ``toc`` extension.
    :ivar diagnostics: The render problems markwright reported for this source, in the
        order its post stages found them. Each one's ``line`` counts lines of the source
        passed to :func:`render_markdown`, not of the page file.
    """

    html: str
    toc_tokens: list[dict[str, object]] = field(default_factory=list)
    diagnostics: list[Diagnostic] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class _DiagnosticText:
    """Bartleby's wording for one markwright diagnostic reason.

    :ivar problem: What is wrong, after the directive, such as ``has no matching closer``.
    :ivar hint: The fix, for ``format_error``.
    :ivar subject: The message's subject when the diagnostic carries no directive;
        ``{extension}`` becomes the reporting extension's name.
    """

    problem: str
    hint: str
    subject: str = "a [{extension}] directive"


# Bartleby's message and fix for each reason in markwright's closed vocabulary (markwright
# docs/config.md, "Diagnostics"). The message is composed here rather than taken from
# ``Diagnostic.message``, because markwright's text quotes a line of the rendered body,
# which is not the page file's line once front matter sits above it. The two marker
# reasons concern the ``<!-- mw-...:{JSON} -->`` comments a markwright pre stage leaves for
# its post stage, which a plugin or raw HTML in the page can damage.
_DIAGNOSTIC_TEXT: dict[str, _DiagnosticText] = {
    "unclosed": _DiagnosticText(
        "has no matching closer and stays as text",
        "add the matching closer, such as [/tab] for [tab], on its own line after the block",
    ),
    "stray-closer": _DiagnosticText(
        "has no matching opener and stays as text",
        "remove the closer, or add its opener before the block",
    ),
    "card-outside-grid": _DiagnosticText(
        "is not directly inside a block grid and stays as text",
        "put the [card] ... [/card] inside a [grid] ... [/grid] block",
    ),
    "disallowed-environment": _DiagnosticText(
        "is not in markwright.fence.allowed_environments and stays in the code block",
        "add the name to markwright.fence.allowed_environments, or set markwright.warn to false",
    ),
    "no-target": _DiagnosticText(
        "has no block after it to apply to and is skipped",
        "put the directive directly before the block it applies to",
    ),
    "malformed-marker": _DiagnosticText(
        "has a malformed payload and is skipped",
        "leave markwright's <!-- mw-... --> marker comments as markwright wrote them;"
        " check plugins and raw HTML that edit the page",
        subject="a markwright {extension} marker",
    ),
    "unmatched-marker": _DiagnosticText(
        "has no partner marker and is skipped",
        "leave markwright's <!-- mw-... --> marker comments in pairs;"
        " check plugins and raw HTML that edit the page",
        subject="a markwright {extension} marker",
    ),
}


class _SiteOptions(Extension):
    """Carries what a renderer was built from, so a page that fails can be traced to it.

    Some options, such as the ``slugify`` of ``toc``, are refused only by a page that uses
    them, and :func:`render_markdown` is given the renderer alone.
    """

    def __init__(self, site_config: BartlebyConfig, icons_dirs: list[Path] | None) -> None:
        super().__init__()
        self.site_config = site_config
        self.icons_dirs = icons_dirs

    def extendMarkdown(self, md: markdown.Markdown) -> None:  # noqa: N802
        """Register on ``md``, which keeps the extension reachable from the renderer."""
        md.registerExtension(self)


def create_markdown_renderer(
    config: BartlebyConfig, icons_dirs: list[Path] | None = None
) -> markdown.Markdown:
    """Build a ``markdown.Markdown`` instance with Bartleby's default extensions.

    :param config: Parsed Bartleby config. ``config.markwright`` selects and configures the
        markwright extensions; per-extension overrides from ``config.markdown_extensions``
        are merged with the other defaults: the override's name replaces the
        default-list string entry, and any ``config`` mapping is merged over the bundled
        options for that extension (override keys win) and passed as
        ``extension_configs``. A string ``emoji_index`` or ``emoji_generator`` under
        ``pymdownx.emoji`` is a dotted path to the callable.
    :param icons_dirs: The active theme chain's ``icons/`` directories, leaf-first, for
        the admonition type icons (:mod:`bartleby.accessibility`) and the icon shortcode
        packs (:func:`_icon_options`). ``None`` uses the default theme's.
    :returns: A configured :class:`markdown.Markdown` instance.
    :raises ConfigError: When markwright rejects a ``markwright:`` section built by hand,
        an emoji dotted path names nothing, or an extension refuses the options under its
        ``config``.
    :raises ImportError: When a required extension cannot be loaded; the
        error message names the offending extension.
    """
    # markwright reports no-op or contradictory options as ConfigWarning, from option
    # validation, from selection, and again at extension init; collect them all so each
    # distinct message reaches the bartleby log once instead of a raw Python warning.
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", ConfigWarning)
        overrides = _index_overrides(config.markdown_extensions)
        extensions, configs = _extension_stack(config, overrides, icons_dirs)
        # The accessibility pass goes last: its tree pass follows every block extension above.
        extensions += [AccessibilityMarkup(icons_dirs), _SiteOptions(config, icons_dirs)]

        try:
            renderer = markdown.Markdown(
                extensions=extensions,
                extension_configs=configs,
                output_format="html",
            )
        except Exception as exc:
            # An extension may raise anything for a bad option; what no option causes goes on.
            _require_accepted_options(config, icons_dirs, "")
            if isinstance(exc, ImportError):
                raise ImportError(
                    f"Failed to load a configured markdown extension: {exc}"
                ) from exc
            raise

    logged: set[str] = set()
    for warning in caught:
        if not issubclass(warning.category, ConfigWarning):
            warnings.warn_explicit(
                warning.message, warning.category, warning.filename, warning.lineno
            )
            continue
        message = str(warning.message)
        if message not in logged:
            logged.add(message)
            _LOGGER.warning("%s", message)
    return renderer


def _extension_stack(
    config: BartlebyConfig, overrides: dict[str, dict[str, object]], icons_dirs: list[Path] | None
) -> tuple[list[str | Extension], dict[str, dict[str, object]]]:
    """The extensions a site renders with, Bartleby's own accessibility pass left out.

    :param config: Parsed Bartleby config, for the ``markwright`` section and icon packs.
    :param overrides: The ``markdown_extensions`` entries as name to options.
    :param icons_dirs: The active theme chain's ``icons/`` directories, leaf-first.
    :returns: The extension names in load order, and the ``extension_configs`` mapping.
    :raises ConfigError: As :func:`create_markdown_renderer` does.
    """
    # markwright's extensions go first so markwright.fence precedes pymdownx.superfences
    markwright_names, markwright_configs = _markwright_extensions(config.markwright)
    if "markwright.icons" in markwright_names:
        markwright_configs["markwright.icons"] = _icon_options(
            config, markwright_configs.get("markwright.icons", {}), icons_dirs
        )
    extensions: list[str | Extension] = [*markwright_names, *_BUNDLED_EXTENSIONS]
    configs: dict[str, dict[str, object]] = {
        **_BUNDLED_EXTENSION_CONFIGS,
        **markwright_configs,
    }
    for name, override_config in overrides.items():
        if name not in extensions:
            extensions.append(name)
        if override_config:
            configs[name] = {**configs.get(name, {}), **override_config}
    if "pymdownx.emoji" in configs:
        configs["pymdownx.emoji"] = _resolve_emoji_callables(configs["pymdownx.emoji"])
    return extensions, configs


def _require_accepted_options(
    config: BartlebyConfig, icons_dirs: list[Path] | None, source: str
) -> None:
    """Raise when one entry's options are what stops ``source`` from rendering.

    Each trial holds one site entry beside the bundled extensions, with and without its
    options, and leaves out the site's other extensions and Bartleby's own pass. A bug in
    any of those raises nothing here and is left to the caller to report.

    :param config: Parsed Bartleby config.
    :param icons_dirs: The active theme chain's ``icons/`` directories, leaf-first.
    :param source: The Markdown that failed, empty when building the renderer failed.
    :raises ConfigError: If an extension refuses the options under its ``config``.
    """

    def failure(name: str, options: dict[str, object]) -> Exception | None:
        extensions, configs = _extension_stack(config, {name: options}, icons_dirs)
        try:
            markdown.Markdown(
                extensions=extensions, extension_configs=configs, output_format="html"
            ).convert(source)
        except Exception as exc:
            # A snippet the page names wrongly says nothing about the options on trial.
            return None if _is_unreadable_snippet(exc) else exc
        return None

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for name, options in _index_overrides(config.markdown_extensions).items():
            refusal = failure(name, options)
            if refusal is not None and failure(name, {}) is None:
                accepted = markdown.Markdown().build_extension(name, {}).config
                message, hint = _describe_refusal(refusal, options, list(accepted))
                raise ConfigError(
                    message, key_path=f"markdown_extensions.{name}.config", hint=hint
                ) from refusal


def _describe_refusal(
    refusal: Exception, options: dict[str, object], accepted: list[str]
) -> tuple[str, str]:
    """The message and fix hint for options an extension refused.

    :param refusal: What the extension raised.
    :param options: The entry's ``config`` mapping.
    :param accepted: The option names the extension takes.
    """
    unknown = [str(key) for key in options if key not in accepted]
    if not isinstance(refusal, KeyError) or not unknown:
        return (
            f"the extension refuses these options ({type(refusal).__name__}: {refusal})",
            "give each option a value of the type the extension's documentation shows; "
            "if the values are right, report it to the extension's author",
        )
    if close := difflib.get_close_matches(unknown[0], accepted, n=1):
        hint = f"did you mean {close[0]!r}?"
    elif accepted:
        hint = f"use one of: {', '.join(accepted)}"
    else:
        hint = "delete `config`; this extension takes no options"
    return f"unknown option {unknown[0]!r}", hint


def _markwright_extensions(
    section: dict[str, object],
) -> tuple[list[str], dict[str, dict[str, object]]]:
    """Resolve the ``markwright:`` section through markwright's public config API.

    :param section: The raw section, empty when ``bartleby.yml`` has none.
    :returns: The dotted extension names markwright selects, in its order, and the
        ``extension_configs`` entries for those with options.
    :raises ConfigError: When markwright rejects the section (``load_config`` has
        already checked it, so this fires only for a config built by hand).
    """
    resolved = markwright_config(section)
    names = selected_extensions(resolved)

    return [f"markwright.{name}" for name in names], extension_configs(resolved, names)


def _icon_options(
    config: BartlebyConfig, site_options: dict[str, object], icons_dirs: list[Path] | None
) -> dict[str, object]:
    """The ``markwright.icons`` options: the bundled shortcode packs, then the site's.

    The defaults come from :func:`bartleby.icons.shortcode_packs` over
    ``theme.icon_packs`` (so ``lucide: false`` drops that pack) and the theme chain.
    The site's own ``markwright.icons.packs`` entries are merged over them, and a site
    key wins, so a site can add a pack or point a bundled prefix at its own directory.

    :param config: Parsed Bartleby config, for ``theme.icon_packs``.
    :param site_options: The site's ``markwright.icons`` options, empty when it sets none.
    :param icons_dirs: The theme chain's ``icons/`` directories, leaf-first, or ``None``
        for the default theme's.
    :returns: The options with ``packs`` holding the merged mapping.
    """
    chain = default_theme().icons_dirs() if icons_dirs is None else icons_dirs
    site_packs = site_options.get("packs")
    packs: dict[str, object] = {**shortcode_packs(enabled_packs(config.theme.icon_packs), chain)}
    if isinstance(site_packs, dict):
        packs.update({str(prefix): directory for prefix, directory in site_packs.items()})
    return {**site_options, "packs": packs}


def _resolve_emoji_callables(options: dict[str, object]) -> dict[str, object]:
    """Resolve string ``emoji_index`` and ``emoji_generator`` options to their callables.

    :param options: The ``pymdownx.emoji`` options after overrides are merged.
    :returns: The options with each string under the two keys replaced by the object the
        dotted path names, such as ``pymdownx.emoji.to_svg``.
    :raises ConfigError: When a dotted path has no module part or names nothing.
    """
    resolved = dict(options)
    for key in _EMOJI_CALLABLE_KEYS:
        value = resolved.get(key)
        if not isinstance(value, str):
            continue
        module_name, _, attribute = value.rpartition(".")
        try:
            resolved[key] = getattr(importlib.import_module(module_name), attribute)
        except (ImportError, AttributeError, ValueError) as exc:
            raise ConfigError(
                f"{value!r} does not name a callable",
                key_path=f"markdown_extensions.pymdownx.emoji.{key}",
                hint="use a dotted path such as pymdownx.emoji.to_svg or pymdownx.emoji.twemoji",
            ) from exc
    return resolved


def describe_diagnostic(diagnostic: Diagnostic) -> tuple[str, str]:
    """Bartleby's message and fix hint for one markwright diagnostic.

    The message names the directive, or the extension when the diagnostic has none (a
    ``no-target`` report carries neither a directive nor a line), and never quotes a
    line number; the caller labels the source.

    :param diagnostic: A diagnostic from :attr:`RenderedContent.diagnostics`.
    :returns: The message and the hint, for :func:`bartleby.errors.format_error`. A reason
        the table does not know still names the directive and the reason, and its hint
        points at markwright's docs.
    """
    text = _DIAGNOSTIC_TEXT.get(diagnostic.reason)
    if text is None:
        subject = diagnostic.directive or f"a [{diagnostic.extension}] directive"
        return (
            f"{subject} was reported by markwright as {diagnostic.reason}",
            "see the Diagnostics section of markwright's config docs for this reason",
        )
    subject = diagnostic.directive or text.subject.format(extension=diagnostic.extension)
    return f"{subject} {text.problem}", text.hint


def render_markdown(source: str, renderer: markdown.Markdown) -> RenderedContent:
    """Render ``source`` to HTML and pull the TOC tokens and diagnostics off the renderer.

    markwright emits a ``RenderWarning`` beside each diagnostic it records; the warning is
    silenced here, because the caller reports the recorded list (the build logs it).

    :param source: Raw markdown content.
    :param renderer: Renderer built by :func:`create_markdown_renderer`.
    :returns: A :class:`RenderedContent` carrying the HTML, the TOC tokens, and the
        diagnostics, which are empty when every reporting extension is disabled.
    :raises ConfigError: When an SVG file in an icon pack cannot be read as UTF-8, or an
        extension fails on ``source`` because of the options under its ``config``.
    :raises SnippetError: When a ``--8<--`` line names a snippet that cannot be read.
    """
    # reset() empties markwright_diagnostics too, which a blank source would otherwise keep.
    renderer.reset()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RenderWarning)
        try:
            html = renderer.convert(source)
        except OptionError as exc:
            # The options were checked when the renderer was built, so only a pack's file is left.
            raise ConfigError(
                str(exc),
                key_path="markwright.icons",
                hint="save the icon file the message names as UTF-8 and make it readable",
            ) from exc
        except Exception as exc:
            if _is_unreadable_snippet(exc):
                message = format_error(
                    f"cannot read a snippet ({exc})",
                    hint="correct the path, section, or URL in the `--8<--` line, save the file as"
                    " UTF-8, or correct the `auto_append`, `base_path`, `encoding`, or `url_*`"
                    " options of pymdownx.snippets",
                )
                raise SnippetError(message) from exc
            for extension in renderer.registeredExtensions:
                if isinstance(extension, _SiteOptions):
                    _require_accepted_options(extension.site_config, extension.icons_dirs, source)
            raise
    recorded: object = getattr(renderer, "markwright_diagnostics", [])
    diagnostics = (
        [entry for entry in recorded if isinstance(entry, Diagnostic)]
        if isinstance(recorded, list)
        else []
    )
    toc_tokens_raw: Any = getattr(renderer, "toc_tokens", [])
    toc_tokens: list[dict[str, object]] = (
        [dict(token) for token in toc_tokens_raw] if isinstance(toc_tokens_raw, list) else []
    )
    return RenderedContent(html=html, toc_tokens=toc_tokens, diagnostics=diagnostics)


def _is_unreadable_snippet(exc: Exception) -> bool:
    """Whether ``exc`` is the snippets extension failing to read what a page names.

    The traceback tells it from another extension's own file read, and from an option the
    snippets extension refuses while it is built, before any page is read.
    """
    return isinstance(exc, _UNREADABLE_SNIPPET) and any(
        frame.f_globals.get("__name__") == _SNIPPETS_MODULE and frame.f_code.co_name == "run"
        for frame, _line in traceback.walk_tb(exc.__traceback__)
    )


class _TextCollector(HTMLParser):
    """Collect the text nodes of an HTML fragment."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.chunks: list[str] = []

    def handle_data(self, data: str) -> None:
        self.chunks.append(data)


def html_to_plain_text(html: str) -> str:
    """Return the text of ``html`` with tags removed and whitespace collapsed.

    :param html: An HTML fragment, such as a rendered excerpt.
    :returns: Plain text on a single line, with entities decoded.
    """
    collector = _TextCollector()
    collector.feed(html)
    collector.close()
    # str.split() treats the non-breaking space from &nbsp; as whitespace too.
    return " ".join("".join(collector.chunks).split())


def _index_overrides(
    entries: list[dict[str, object] | str],
) -> dict[str, dict[str, object]]:
    """Normalise ``markdown_extensions`` config into ``{name: config_dict}``."""
    indexed: dict[str, dict[str, object]] = {}
    for entry in entries:
        if isinstance(entry, str):
            indexed[entry] = {}
            continue
        name_raw = entry.get("name")
        if not isinstance(name_raw, str):
            continue
        config_raw = entry.get("config")
        indexed[name_raw] = dict(config_raw) if isinstance(config_raw, dict) else {}
    return indexed
