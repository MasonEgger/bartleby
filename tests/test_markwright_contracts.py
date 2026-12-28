# ABOUTME: Pins the markwright 0.5.0 HTML hooks the bundled themes style or script.
# Each test renders through Bartleby's pipeline and asserts only the hook, not the parsing.

from __future__ import annotations

from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from typing import TYPE_CHECKING

from bartleby.config import (
    AIConfig,
    BartlebyConfig,
    DevServerConfig,
    SiteConfig,
    ThemeConfig,
)
from bartleby.markdown_pipeline import create_markdown_renderer, render_markdown

if TYPE_CHECKING:
    from collections.abc import Iterator

_VOID_TAGS = frozenset({"img", "input", "br", "hr", "meta", "link", "source"})


@dataclass(slots=True, eq=False)
class _Element:
    """One parsed HTML element with its attributes, children, and direct text."""

    tag: str
    attrs: dict[str, str]
    children: list[_Element] = field(default_factory=list)
    text: str = ""

    @property
    def classes(self) -> list[str]:
        """The element's class names, in source order."""
        return self.attrs.get("class", "").split()

    def walk(self) -> Iterator[_Element]:
        """Yield this element and every descendant, depth first."""
        yield self
        for child in self.children:
            yield from child.walk()

    def find_all(self, tag: str) -> list[_Element]:
        """Every descendant (or self) with the given tag name."""
        return [element for element in self.walk() if element.tag == tag]


class _TreeBuilder(HTMLParser):
    """Build an :class:`_Element` tree from an HTML fragment."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = _Element(tag="#root", attrs={})
        self._stack = [self.root]

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        element = _Element(tag=tag, attrs={name: value or "" for name, value in attrs})
        self._stack[-1].children.append(element)
        if tag not in _VOID_TAGS:
            self._stack.append(element)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        element = _Element(tag=tag, attrs={name: value or "" for name, value in attrs})
        self._stack[-1].children.append(element)

    def handle_endtag(self, tag: str) -> None:
        if tag in _VOID_TAGS:
            return
        while len(self._stack) > 1:
            if self._stack.pop().tag == tag:
                break

    def handle_data(self, data: str) -> None:
        self._stack[-1].text += data


def _config(markwright: dict[str, object] | None = None) -> BartlebyConfig:
    """A minimal BartlebyConfig with an optional ``markwright`` section."""
    return BartlebyConfig(
        site=SiteConfig(title="t", url="u"),
        nav=None,
        theme=ThemeConfig(),
        authors_file=".authors.yml",
        content_types={},
        taxonomies={},
        exclude_patterns=[],
        markdown_extensions=[],
        plugins=[],
        extra_css=[],
        extra_js=[],
        ai=AIConfig(),
        dev_server=DevServerConfig(),
        config_dir=Path("/tmp"),
        markwright=markwright or {},
    )


def _render(source: str, markwright: dict[str, object] | None = None) -> tuple[str, _Element]:
    """Render ``source`` through Bartleby's renderer; return the HTML and its parsed tree."""
    html = render_markdown(source, create_markdown_renderer(_config(markwright))).html
    builder = _TreeBuilder()
    builder.feed(html)
    builder.close()
    return html, builder.root


def _with_class(root: _Element, tag: str, class_name: str) -> list[_Element]:
    """Every ``tag`` element under ``root`` carrying ``class_name``."""
    return [element for element in root.find_all(tag) if class_name in element.classes]


class TestButton:
    """``[button ...]`` gives an ``a.mw-button``, with ``mw-button-primary`` when asked."""

    def test_primary_button_carries_both_classes_and_the_href(self) -> None:
        _, root = _render("[button primary /start/ Get started]\n")
        (link,) = root.find_all("a")
        assert link.classes == ["mw-button", "mw-button-primary"]
        assert link.attrs["href"] == "/start/"

    def test_plain_button_carries_mw_button_alone(self) -> None:
        _, root = _render("[button /docs/ Docs]\n")
        (link,) = root.find_all("a")
        assert link.classes == ["mw-button"]
        assert link.attrs["href"] == "/docs/"


class TestLightbox:
    """``[lightbox ...]`` wraps the image in an ``a.mw-lightbox`` linking to it."""

    def test_link_wraps_the_image(self) -> None:
        _, root = _render("[lightbox shot.png A screenshot]\n")
        (link,) = _with_class(root, "a", "mw-lightbox")
        assert link.attrs["href"] == "shot.png"
        (image,) = link.find_all("img")
        assert image.attrs["src"] == "shot.png"
        assert image.attrs["alt"] == "A screenshot"


class TestMermaid:
    """A ``mermaid`` fence is a bare ``pre.mermaid``, ahead of superfences."""

    def test_fence_is_pre_mermaid_with_escaped_text_and_no_code(self) -> None:
        html, root = _render("Text.\n\n```mermaid\ngraph LR\n  A --> B\n```\n\nMore.\n")
        (block,) = _with_class(root, "pre", "mermaid")
        assert block.find_all("code") == []
        assert "A --&gt; B" in html
        assert block.text == "graph LR\n  A --> B\n"


class TestGrid:
    """``[grid ...]`` classes a list in place or wraps cards in a ``div``."""

    def test_list_shortcut_classes_the_list(self) -> None:
        _, root = _render("[grid cards]\n- One\n- Two\n")
        (grid,) = root.find_all("ul")
        assert grid.classes[:2] == ["mw-grid", "mw-grid-cards"]

    def test_block_grid_wraps_cards(self) -> None:
        source = "[grid 3]\n\n[card]\n\n### Title\n\nBody.\n\n[/card]\n\n[/grid]\n"
        _, root = _render(source)
        (grid,) = _with_class(root, "div", "mw-grid")
        assert "mw-grid-cols-3" in grid.classes
        assert len(_with_class(grid, "div", "mw-card")) == 1


class TestAnnotate:
    """``[annotate]`` links each marker to an item of a ``ol.mw-annotations``."""

    @staticmethod
    def _assert_annotated(root: _Element) -> None:
        (paragraph,) = _with_class(root, "p", "mw-annotated")
        (notes,) = _with_class(root, "ol", "mw-annotations")
        assert notes.attrs["data-mw-version"] == "1"
        (item,) = notes.find_all("li")
        assert item.attrs["id"].startswith("mw-annotation-")
        (marker,) = _with_class(paragraph, "a", "mw-annotation")
        assert marker.attrs["href"] == f"#{item.attrs['id']}"

    def test_paragraph_marker_links_to_its_note(self) -> None:
        _, root = _render("[annotate]\nSome text (1) here.\n\n1. The note.\n")
        self._assert_annotated(root)

    def test_annotates_inside_a_markdown_div(self) -> None:
        source = "<div markdown>\n\n[annotate]\nSome text (1) here.\n\n1. The note.\n\n</div>\n"
        _, root = _render(source)
        self._assert_annotated(root)


class TestTabs:
    """Consecutive ``[tab NAME]`` blocks give one ``pymdownx.tabbed`` alternate set."""

    def test_two_tabs_give_one_alternate_set(self) -> None:
        source = "[tab Python]\nFirst body.\n[/tab]\n\n[tab CLI]\nSecond body.\n[/tab]\n"
        _, root = _render(source)
        (tab_set,) = _with_class(root, "div", "tabbed-set")
        assert tab_set.classes == ["tabbed-set", "tabbed-alternate", "mw-tabs"]

        radios = tab_set.find_all("input")
        assert len(radios) == 2
        assert all(radio.attrs["type"] == "radio" for radio in radios)
        assert all(radio.attrs["id"].startswith("mw-tab-") for radio in radios)

        (labels,) = _with_class(tab_set, "div", "tabbed-labels")
        assert [label.attrs["for"] for label in labels.find_all("label")] == [
            radio.attrs["id"] for radio in radios
        ]

        (content,) = _with_class(tab_set, "div", "tabbed-content")
        assert len(_with_class(content, "div", "tabbed-block")) == 2


class TestIcons:
    """A ``:pack-name:`` shortcode inlines the pack's SVG in a decorative ``span.mw-icon``."""

    def test_shortcode_inlines_the_svg(self, tmp_path: Path) -> None:
        svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="M1 1"/></svg>'
        (tmp_path / "check.svg").write_text(svg + "\n", encoding="utf-8")

        html, root = _render(
            "An :demo-check: icon.\n", {"icons": {"packs": {"demo": str(tmp_path)}}}
        )
        (icon,) = _with_class(root, "span", "mw-icon")
        assert icon.attrs["aria-hidden"] == "true"
        assert len(icon.find_all("svg")) == 1
        assert svg in html
