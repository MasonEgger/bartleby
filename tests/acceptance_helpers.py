# ABOUTME: Shared checks for the reference-feature acceptance tests over a built site.
# ABOUTME: Parses built pages for feature hooks, loaded bundled scripts, and off-site requests.

from __future__ import annotations

import re
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

# The hosts markwright's embed shortcodes ([youtube], [codepen], [twitter], [instagram])
# load their player from. An author who writes an embed asks for that host; nothing
# Bartleby adds on its own may request it, so these are allowed only on an iframe or a
# script, the two tags the embed markup uses.
EMBED_HOSTS = frozenset(
    {"www.youtube.com", "static.codepen.io", "platform.twitter.com", "www.instagram.com"}
)
_EMBED_TAGS = frozenset({"iframe", "script"})

# The script each per-page usage flag gates in base.html; the first file of each bundle.
ASSET_SCRIPTS = {
    "uses_math": "/js/katex.min.js",
    "uses_tables": "/js/tablesort.min.js",
    "uses_tooltips": "/js/tooltips.js",
    "uses_code_lines": "/js/code_lines.js",
    "uses_tabs": "/js/linked_tabs.js",
    "uses_annotations": "/js/annotations.js",
    "uses_mermaid": "/js/mermaid.min.js",
    "uses_lightbox": "/js/lightbox.js",
}

# A <link> with one of these rel values makes the browser fetch its href; canonical,
# alternate, and the like only name a URL.
_FETCHED_LINK_RELS = frozenset(
    {"stylesheet", "icon", "preload", "modulepreload", "prefetch", "manifest", "apple-touch-icon"}
)
_SRC_TAGS = frozenset({"script", "img", "iframe", "source", "video", "audio", "track", "embed"})
_CSS_URL_RE = re.compile(r"""url\(\s*["']?([^"')]+)|@import\s+["']([^"']+)""")


@dataclass(slots=True)
class Element:
    """One opening tag of a built page, and whether it sits inside ``main``."""

    tag: str
    attrs: dict[str, str]
    in_main: bool

    @property
    def classes(self) -> list[str]:
        return self.attrs.get("class", "").split()

    def has(self, tag: str, class_name: str | None = None) -> bool:
        return self.tag == tag and (class_name is None or class_name in self.classes)


class _PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.elements: list[Element] = []
        self.style_text: list[str] = []
        self._in_main = False
        self._in_style = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "main":
            self._in_main = True
        self._in_style = tag == "style"
        values = {name: value or "" for name, value in attrs}
        self.elements.append(Element(tag, values, self._in_main))

    def handle_endtag(self, tag: str) -> None:
        if tag == "main":
            self._in_main = False
        if tag == "style":
            self._in_style = False

    def handle_data(self, data: str) -> None:
        if self._in_style:
            self.style_text.append(data)


@dataclass(slots=True)
class BuiltPage:
    """The parsed opening tags and inline CSS of one built HTML page."""

    elements: list[Element]
    style_text: str

    def body_has(self, predicate: Callable[[Element], bool]) -> bool:
        """Whether an element inside ``main`` matches ``predicate``."""
        return any(element.in_main and predicate(element) for element in self.elements)

    @property
    def scripts(self) -> set[str]:
        return {
            element.attrs["src"]
            for element in self.elements
            if element.has("script") and "src" in element.attrs
        }


def parse_page(path: Path) -> BuiltPage:
    """Parse a built HTML page into its opening tags and inline CSS."""
    parser = _PageParser()
    parser.feed(path.read_text(encoding="utf-8"))
    parser.close()
    return BuiltPage(parser.elements, "".join(parser.style_text))


# The markup each usage flag stands for, read from the parsed page structure rather than
# from the build's own regular expressions, so a detector that fires on prose or a code
# span naming the markup shows up as a script loaded on a page with no such element.
_FLAG_MARKUP: dict[str, Callable[[Element], bool]] = {
    "uses_math": lambda element: (
        element.has("span", "arithmatex") or element.has("div", "arithmatex")
    ),
    "uses_tables": lambda element: (
        element.has("table") and "highlighttable" not in element.classes
    ),
    "uses_tooltips": lambda element: (
        element.has("abbr")
        or element.has("a", "footnote-ref")
        or (element.has("a") and "title" in element.attrs)
    ),
    "uses_code_lines": lambda element: element.has("span") and "data-linenos" in element.attrs,
    "uses_tabs": lambda element: element.has("div", "tabbed-set"),
    "uses_annotations": lambda element: element.has("ol", "mw-annotations"),
    "uses_mermaid": lambda element: element.has("pre", "mermaid"),
    "uses_lightbox": lambda element: element.has("a", "mw-lightbox"),
}


def markup_flags(page: BuiltPage) -> dict[str, bool]:
    """Which usage flags a page's ``main`` content calls for, judged from its elements."""
    return {flag: page.body_has(predicate) for flag, predicate in _FLAG_MARKUP.items()}


def loaded_flags(page: BuiltPage) -> dict[str, bool]:
    """Which usage-flag bundles a page loads, judged from its script tags."""
    scripts = page.scripts
    return {flag: script in scripts for flag, script in ASSET_SCRIPTS.items()}


# One or more hooks per reference feature; the tour shows a feature when every hook of it
# is present. The markwright hooks are the ones tests/test_markwright_contracts.py pins.
FEATURE_HOOKS: dict[str, tuple[Callable[[Element], bool], ...]] = {
    "Admonitions": (lambda element: element.has("div", "admonition"),),
    "Annotations": (
        lambda element: element.has("p", "mw-annotated"),
        lambda element: element.has("ol", "mw-annotations"),
    ),
    "Buttons": (lambda element: element.has("a", "mw-button"),),
    "Code Blocks": (
        lambda element: element.has("div", "highlight"),
        lambda element: element.has("span") and "data-linenos" in element.attrs,
    ),
    "Content Tabs": (lambda element: element.has("div", "mw-tabs"),),
    "Data Tables": (_FLAG_MARKUP["uses_tables"],),
    "Diagrams": (lambda element: element.has("pre", "mermaid"),),
    "Footnotes": (lambda element: element.has("a", "footnote-ref"),),
    "Formatting": (
        lambda element: element.has("mark"),
        lambda element: element.has("del"),
        lambda element: element.has("kbd"),
    ),
    "Grids": (lambda element: element.has("div", "mw-grid"),),
    "Icons and Emoji": (lambda element: element.has("span", "mw-icon"),),
    "Images": (
        lambda element: element.has("figure"),
        lambda element: element.has("img") and "align" in element.attrs,
        lambda element: element.has("a", "mw-lightbox"),
    ),
    "Lists": (
        lambda element: element.has("ul", "task-list"),
        lambda element: element.has("dl"),
    ),
    "Math": (_FLAG_MARKUP["uses_math"],),
    "Tooltips": (lambda element: element.has("abbr"),),
}


def missing_features(page: BuiltPage) -> list[str]:
    """The reference features whose hooks a page's ``main`` content lacks."""
    return [
        feature
        for feature, hooks in FEATURE_HOOKS.items()
        if not all(page.body_has(hook) for hook in hooks)
    ]


def _off_site_host(url: str) -> str | None:
    parts = urlsplit(url.strip())
    if parts.scheme in ("http", "https") or (not parts.scheme and url.strip().startswith("//")):
        return parts.hostname
    return None


def css_off_site_hosts(text: str) -> set[str]:
    """The off-site hosts a stylesheet's ``url()`` and ``@import`` references fetch."""
    hosts: set[str] = set()
    for match in _CSS_URL_RE.finditer(text):
        host = _off_site_host(match.group(1) or match.group(2))
        if host is not None:
            hosts.add(host)
    return hosts


def _fetched_urls(element: Element) -> list[str]:
    urls: list[str] = []
    if element.tag in _SRC_TAGS and "src" in element.attrs:
        urls.append(element.attrs["src"])
    if element.tag == "link" and _FETCHED_LINK_RELS & set(element.attrs.get("rel", "").split()):
        urls.append(element.attrs.get("href", ""))
    if "srcset" in element.attrs:
        urls.extend(
            candidate.split()[0]
            for candidate in element.attrs["srcset"].split(",")
            if candidate.strip()
        )
    if element.tag == "video" and "poster" in element.attrs:
        urls.append(element.attrs["poster"])
    if element.tag == "object" and "data" in element.attrs:
        urls.append(element.attrs["data"])
    return urls


def off_site_requests(page: BuiltPage) -> list[str]:
    """Every off-site fetch a page makes, except the embed markup an author wrote.

    Each entry is ``<tag> <host>``. An iframe or script inside ``main`` whose host is one
    of :data:`EMBED_HOSTS` is the author's embed and is left out.
    """
    found: list[str] = []
    for element in page.elements:
        inline_style = element.attrs.get("style", "")
        found.extend(f"{element.tag} {host}" for host in css_off_site_hosts(inline_style))
        for url in _fetched_urls(element):
            url_host = _off_site_host(url)
            if url_host is None:
                continue
            if element.in_main and element.tag in _EMBED_TAGS and url_host in EMBED_HOSTS:
                continue
            found.append(f"{element.tag} {url_host}")
    found.extend(f"style {host}" for host in sorted(css_off_site_hosts(page.style_text)))
    return found


def site_off_site_requests(site: Path) -> dict[str, list[str]]:
    """Every off-site fetch in a built site's HTML and CSS, keyed by site-relative path."""
    found: dict[str, list[str]] = {}
    for path in sorted(site.rglob("*.html")):
        requests = off_site_requests(parse_page(path))
        if requests:
            found[str(path.relative_to(site))] = requests
    for path in sorted(site.rglob("*.css")):
        hosts = css_off_site_hosts(path.read_text(encoding="utf-8"))
        if hosts:
            found[str(path.relative_to(site))] = sorted(hosts)
    return found


def gating_mismatches(site: Path) -> list[str]:
    """Pages whose loaded bundles differ from the markup their ``main`` content holds.

    Each entry is ``<path>: <flag> loaded=<bool> markup=<bool>``.
    """
    mismatches: list[str] = []
    for path in sorted(site.rglob("*.html")):
        page = parse_page(path)
        loaded = loaded_flags(page)
        for flag, wanted in markup_flags(page).items():
            if loaded[flag] != wanted:
                relative = path.relative_to(site)
                mismatches.append(f"{relative}: {flag} loaded={loaded[flag]} markup={wanted}")
    return mismatches


def flags_seen(site: Path) -> set[str]:
    """The usage flags at least one page of a built site loads its bundle for."""
    seen: set[str] = set()
    for path in site.rglob("*.html"):
        seen |= {flag for flag, on in loaded_flags(parse_page(path)).items() if on}
    return seen
