# ABOUTME: Pins per-page asset loading: usage flags read from rendered HTML and the KaTeX include.
# ABOUTME: A bundled asset loads only on a page that uses it and references no external host.

from __future__ import annotations

import logging
import re
import shutil
import warnings
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from bartleby.build import _ASSET_USAGE_DETECTORS, asset_usage_flags, build
from bartleby.cli import main
from bartleby.config_edit import set_key
from bartleby.themes import bundled_theme_root
from tests.acceptance_helpers import (
    ASSET_SCRIPTS,
    flags_seen,
    gating_mismatches,
    loaded_flags,
    parse_page,
    site_off_site_requests,
)

if TYPE_CHECKING:
    from collections.abc import Iterator

# The scaffold tour shows every Markdown feature, math among them; the home page has none.
TOUR = "tour/index.html"
HOME = "index.html"

# The vendored KaTeX assets load root-absolute from the theme's own static path.
KATEX_CSS = "/css/katex.min.css"
KATEX_JS = "/js/katex.min.js"

# The vendored table sorter and its init script load from the theme's own static path.
TABLESORT_JS = "/js/tablesort.min.js"
TABLES_INIT_JS = "/js/tables.js"

# The tooltip script loads from the theme's own static path.
TOOLTIPS_JS = "/js/tooltips.js"

# The code line-selection script loads from the theme's own static path.
CODE_LINES_JS = "/js/code_lines.js"

# The linked content tabs script loads from the theme's own static path.
LINKED_TABS_JS = "/js/linked_tabs.js"

# The annotation popover script and the floating-element positioner it shares with the
# tooltip script load from the theme's own static path.
ANNOTATIONS_JS = "/js/annotations.js"
FLOATING_JS = "/js/floating.js"

# The vendored Mermaid build, its init script, and the lightbox script load from the
# theme's own static path; the lightbox dialog markup is the base partial's.
MERMAID_JS = "/js/mermaid.min.js"
MERMAID_INIT_JS = "/js/mermaid_init.js"
LIGHTBOX_JS = "/js/lightbox.js"
LIGHTBOX_DIALOG = '<dialog class="lightbox"'

# A markwright mermaid fence after rendering: the escaped diagram text in a bare pre.
MERMAID_HTML = '<pre class="mermaid">graph LR\n  A --&gt; B\n</pre>'

# A markwright lightbox: an image wrapped in a link to the same file.
LIGHTBOX_HTML = (
    '<p><a class="mw-lightbox" href="shot.png"><img src="shot.png" alt="A screenshot" /></a></p>'
)

# A markwright ``[tab NAME]`` set: the ``pymdownx.tabbed`` classes plus ``mw-tabs``.
MW_TABS_HTML = (
    '<div class="tabbed-set tabbed-alternate mw-tabs" data-tabs="1:2">'
    '<input checked="checked" type="radio" id="mw-tab-1-1" name="mw-tab-1" />'
    '<input type="radio" id="mw-tab-1-2" name="mw-tab-1" />'
    '<div class="tabbed-labels"><label for="mw-tab-1-1">Python</label>'
    '<label for="mw-tab-1-2">CLI</label></div></div>'
)

# A markwright annotated paragraph: the marker links to its item in the list after it.
ANNOTATED_HTML = (
    '<p class="mw-annotated">A note <a class="mw-annotation" href="#mw-annotation-1-1">1</a>.</p>'
    '<ol class="mw-annotations" data-mw-version="1">'
    '<li id="mw-annotation-1-1">The note.</li></ol>'
)

# A tab set as ``pymdownx.tabbed`` (alternate style) renders it: radio inputs with labels.
TABBED_HTML = (
    '<div class="tabbed-set tabbed-alternate" data-tabs="1:2">'
    '<input checked="checked" id="__tabbed_1_1" name="__tabbed_1" type="radio" />'
    '<input id="__tabbed_1_2" name="__tabbed_1" type="radio" />'
    '<div class="tabbed-labels"><label for="__tabbed_1_1">Python</label>'
    '<label for="__tabbed_1_2">Shell</label></div></div>'
)

# A numbered code block after rendering carries a ``data-linenos`` number per line; an
# unnumbered block carries only the anchor spans with none.
NUMBERED_CODE_HTML = (
    '<div class="highlight"><pre><span></span><code>'
    '<span id="__span-0-1"><a id="__codelineno-0-1" name="__codelineno-0-1"></a>'
    '<a href="#__codelineno-0-1"><span class="linenos" data-linenos="1 "></span></a>'
    "print</code></pre></div>"
)
UNNUMBERED_CODE_HTML = (
    '<div class="highlight"><pre><span></span><code>'
    '<span id="__span-0-1"><a id="__codelineno-0-1" name="__codelineno-0-1"></a>'
    "print</code></pre></div>"
)

# The three serializations that carry a tooltip, as the pipeline emits them.
ABBR_HTML = '<p>The <abbr title="HyperText Markup Language">HTML</abbr> spec.</p>'
FOOTNOTE_HTML = '<sup id="fnref:1"><a class="footnote-ref" href="#fn:1">1</a></sup>'
TITLED_LINK_HTML = '<p>See <a href="https://example.com" title="The example site">here</a>.</p>'

# A data table after the accessibility pass; a numbered code block's layout table.
DATA_TABLE_HTML = '<table tabindex="0"><thead><tr><th>Name</th></tr></thead></table>'
HIGHLIGHT_TABLE_HTML = '<table class="highlighttable"><tbody><tr><td>1</td></tr></tbody></table>'


def test_arithmatex_element_sets_uses_math() -> None:
    """A page whose rendered body holds an arithmatex element uses math."""
    html = '<p>The value <span class="arithmatex">\\(x^2\\)</span> is small.</p>'
    assert asset_usage_flags(html)["uses_math"] is True


def test_no_arithmatex_leaves_uses_math_false() -> None:
    """A page with no arithmatex element does not use math."""
    html = "<p>No math here, only prose and a <code>code span</code>.</p>"
    assert asset_usage_flags(html)["uses_math"] is False


def test_arithmatex_block_sets_uses_math() -> None:
    """A display math block, a div rather than a span, also uses math."""
    html = '<div class="arithmatex">\\[\nE = mc^2\n\\]</div>'
    assert asset_usage_flags(html)["uses_math"] is True


def test_arithmatex_named_in_prose_leaves_uses_math_false() -> None:
    """A page that only names the extension or the class in a code span does not use math."""
    html = (
        "<p>The extension is <code>pymdownx.arithmatex</code>, and a theme styles "
        "<code>div.arithmatex</code>.</p>"
    )
    assert asset_usage_flags(html)["uses_math"] is False


def test_markdown_table_sets_uses_tables() -> None:
    """A page whose rendered body holds a data table uses tables."""
    assert asset_usage_flags(DATA_TABLE_HTML)["uses_tables"] is True


def test_no_table_leaves_uses_tables_false() -> None:
    """A page with no table does not use tables."""
    html = "<p>Prose only, with a <code>code span</code> and no table.</p>"
    assert asset_usage_flags(html)["uses_tables"] is False


def test_highlighttable_alone_leaves_uses_tables_false() -> None:
    """A numbered code block's layout table is not a data table, so the flag stays False."""
    assert asset_usage_flags(HIGHLIGHT_TABLE_HTML)["uses_tables"] is False


def test_abbreviation_sets_uses_tooltips() -> None:
    """A page whose rendered body holds an abbreviation uses tooltips."""
    assert asset_usage_flags(ABBR_HTML)["uses_tooltips"] is True


def test_footnote_reference_sets_uses_tooltips() -> None:
    """A page whose rendered body holds a footnote reference uses tooltips."""
    assert asset_usage_flags(FOOTNOTE_HTML)["uses_tooltips"] is True


def test_titled_link_sets_uses_tooltips() -> None:
    """A page whose rendered body holds a link with a title uses tooltips."""
    assert asset_usage_flags(TITLED_LINK_HTML)["uses_tooltips"] is True


def test_no_tooltip_trigger_leaves_uses_tooltips_false() -> None:
    """A page with no abbreviation, footnote, or titled link does not use tooltips."""
    html = '<p>Prose with a plain <a href="https://example.com">link</a> and no title.</p>'
    assert asset_usage_flags(html)["uses_tooltips"] is False


def test_tooltip_markup_inside_a_code_block_leaves_uses_tooltips_false() -> None:
    """An ``<abbr`` or titled ``<a`` shown in a code block is escaped, so the flag stays False."""
    html = (
        "<pre><code>&lt;abbr title=&quot;x&quot;&gt; "
        "and &lt;a title=&quot;y&quot;&gt;</code></pre>"
    )
    assert asset_usage_flags(html)["uses_tooltips"] is False


def test_link_with_only_a_data_title_leaves_uses_tooltips_false() -> None:
    """A ``data-title`` is not a title attribute, so a link that has only one does not count."""
    html = '<p>A <a href="https://example.com" data-title="not a tooltip">link</a>.</p>'
    assert asset_usage_flags(html)["uses_tooltips"] is False


def test_data_table_beside_a_code_block_still_sets_uses_tables() -> None:
    """A page that also holds a numbered code block counts its data table as a data table."""
    assert asset_usage_flags(DATA_TABLE_HTML + HIGHLIGHT_TABLE_HTML)["uses_tables"] is True


def test_vendored_tablesort_references_no_external_host() -> None:
    """The bundled table sorter fetches nothing off-site; its one off-site string is the credit."""
    script = (bundled_theme_root("base") / "static" / "js" / "tablesort.min.js").read_text(
        encoding="utf-8"
    )
    assert "https://" not in script
    for host in ("cdn", "jsdelivr", "unpkg", "cdnjs", "googleapis"):
        assert host not in script
    # The only off-site string is the license comment's attribution URL, not a fetch.
    assert script.count("http://") == 1


def test_numbered_code_block_sets_uses_code_lines() -> None:
    """A page whose rendered body holds a numbered code block uses code line selection."""
    assert asset_usage_flags(NUMBERED_CODE_HTML)["uses_code_lines"] is True


def test_unnumbered_code_block_leaves_uses_code_lines_false() -> None:
    """A page with only unnumbered code blocks has no line numbers to select."""
    assert asset_usage_flags(UNNUMBERED_CODE_HTML)["uses_code_lines"] is False


@pytest.fixture(scope="module")
def built_with_numbered_block(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A scaffold site with one extra page that holds a numbered code block."""
    root = tmp_path_factory.mktemp("code_lines")
    main(["new", "site", str(root / "site"), "--quiet"])
    page = root / "site" / "content" / "snippet.md"
    page.write_text(
        '# Snippet\n\n```python linenums="1"\nprint("hi")\nvalue = 1\n```\n',
        encoding="utf-8",
    )
    build(root / "site" / "bartleby.yml")
    return root / "site" / "site"


def test_numbered_block_page_includes_the_code_lines_script(
    built_with_numbered_block: Path,
) -> None:
    """The page with a numbered block loads code_lines.js from the theme's own static path."""
    numbered = next(
        path
        for path in built_with_numbered_block.rglob("*.html")
        if "data-linenos" in path.read_text(encoding="utf-8")
    )
    assert CODE_LINES_JS in numbered.read_text(encoding="utf-8")


def test_prose_page_includes_no_code_lines_script(built_with_numbered_block: Path) -> None:
    """The home page, with no numbered block, loads no code line-selection script."""
    html = (built_with_numbered_block / HOME).read_text(encoding="utf-8")
    assert "data-linenos" not in html
    assert CODE_LINES_JS not in html


@pytest.fixture(scope="module")
def built_scaffold(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The plain scaffold built once; the tour carries math, the home does not."""
    root = tmp_path_factory.mktemp("asset_loading")
    main(["new", "site", str(root / "site"), "--quiet"])
    build(root / "site" / "bartleby.yml")
    return root / "site" / "site"


def test_math_page_includes_the_vendored_katex_assets(built_scaffold: Path) -> None:
    """The tour, which contains math, loads KaTeX from the theme's own static path."""
    html = (built_scaffold / TOUR).read_text(encoding="utf-8")
    assert KATEX_CSS in html
    assert KATEX_JS in html


def test_non_math_page_includes_no_katex_assets(built_scaffold: Path) -> None:
    """The home page, which has no math, loads neither the KaTeX script nor its stylesheet."""
    html = (built_scaffold / HOME).read_text(encoding="utf-8")
    assert KATEX_CSS not in html
    assert KATEX_JS not in html


def test_vendored_katex_css_references_no_external_host() -> None:
    """The bundled KaTeX stylesheet points at no CDN; its fonts stay on the local static path."""
    css = (bundled_theme_root("base") / "static" / "css" / "katex.min.css").read_text(
        encoding="utf-8"
    )
    assert "http://" not in css
    assert "https://" not in css
    assert "url(fonts/" in css


def test_vendored_katex_fonts_ship_beside_the_stylesheet() -> None:
    """The woff2 fonts the stylesheet names sit under the base theme's static css path."""
    fonts = bundled_theme_root("base") / "static" / "css" / "fonts"
    woff2 = list(fonts.glob("*.woff2"))
    assert woff2, "no KaTeX woff2 fonts vendored beside katex.min.css"
    assert (fonts / "KaTeX_Main-Regular.woff2").is_file()


def test_tour_loads_katex_and_the_home_page_does_not(built_scaffold: Path) -> None:
    """Integration: the scaffold tour carries the math assets and the home page carries none."""
    tour_html = (built_scaffold / TOUR).read_text(encoding="utf-8")
    home_html = (built_scaffold / HOME).read_text(encoding="utf-8")
    assert KATEX_CSS in tour_html and KATEX_JS in tour_html
    assert KATEX_CSS not in home_html and KATEX_JS not in home_html
    # The KaTeX references in the built page are local, not a CDN.
    assert "https://cdn" not in tour_html
    assert "katex" not in home_html


def test_table_page_includes_the_vendored_tablesort(built_scaffold: Path) -> None:
    """The tour, which holds a data table, loads tablesort and its init from the local path."""
    html = (built_scaffold / TOUR).read_text(encoding="utf-8")
    assert TABLESORT_JS in html
    assert TABLES_INIT_JS in html


def test_prose_page_includes_no_tablesort(built_scaffold: Path) -> None:
    """The home page, which has no table, loads neither tablesort nor its init script."""
    html = (built_scaffold / HOME).read_text(encoding="utf-8")
    assert TABLESORT_JS not in html
    assert TABLES_INIT_JS not in html


def test_tour_carries_uses_tables_and_the_home_page_does_not(built_scaffold: Path) -> None:
    """Integration: the scaffold tour sorts its data table and the home page loads no sorter."""
    tour_html = (built_scaffold / TOUR).read_text(encoding="utf-8")
    home_html = (built_scaffold / HOME).read_text(encoding="utf-8")
    assert TABLESORT_JS in tour_html and TABLES_INIT_JS in tour_html
    assert TABLESORT_JS not in home_html and TABLES_INIT_JS not in home_html


def test_tooltip_page_includes_the_tooltip_script(built_scaffold: Path) -> None:
    """The tour, which holds an abbreviation and a footnote, loads the tooltip script locally."""
    html = (built_scaffold / TOUR).read_text(encoding="utf-8")
    assert TOOLTIPS_JS in html


def test_prose_page_includes_no_tooltip_script(built_scaffold: Path) -> None:
    """The home page, with no abbreviation, footnote, or titled link, loads no tooltip script."""
    html = (built_scaffold / HOME).read_text(encoding="utf-8")
    assert TOOLTIPS_JS not in html


def test_tabbed_block_sets_uses_tabs() -> None:
    """A page whose rendered body holds a tab set uses linked tabs."""
    assert asset_usage_flags(TABBED_HTML)["uses_tabs"] is True


def test_no_tabbed_block_leaves_uses_tabs_false() -> None:
    """A page with no tab set does not use linked tabs."""
    html = "<p>Prose only, with a <code>code span</code> and no tabs.</p>"
    assert asset_usage_flags(html)["uses_tabs"] is False


def test_tabbed_page_includes_the_linked_tabs_script(built_scaffold: Path) -> None:
    """The tour, which holds tab sets, loads linked_tabs.js from the theme's own static path."""
    html = (built_scaffold / TOUR).read_text(encoding="utf-8")
    assert "tabbed-set" in html
    assert f'<script defer src="{LINKED_TABS_JS}"></script>' in html


def test_prose_page_includes_no_linked_tabs_script(built_scaffold: Path) -> None:
    """The home page, with no tab set, loads no linked tabs script."""
    html = (built_scaffold / HOME).read_text(encoding="utf-8")
    assert "tabbed-set" not in html
    assert LINKED_TABS_JS not in html


def test_linked_tabs_script_ships_in_the_base_theme() -> None:
    """The linked tabs script is bundled in base and references no external host."""
    script = (bundled_theme_root("base") / "static" / "js" / "linked_tabs.js").read_text(
        encoding="utf-8"
    )
    assert script.startswith("// ABOUTME: ")
    assert "http://" not in script
    assert "https://" not in script


def test_mw_tabs_set_alone_sets_uses_tabs() -> None:
    """A page whose only tabs are a markwright ``[tab NAME]`` set still uses linked tabs."""
    assert asset_usage_flags(MW_TABS_HTML)["uses_tabs"] is True


def test_annotation_list_sets_uses_annotations() -> None:
    """A page whose rendered body holds a markwright annotation list uses annotations."""
    assert asset_usage_flags(ANNOTATED_HTML)["uses_annotations"] is True


def test_no_annotation_list_leaves_uses_annotations_false() -> None:
    """Prose that names the class in a code span is not an annotation list."""
    html = "<p>The <code>mw-annotations</code> list holds the notes.</p>"
    assert asset_usage_flags(html)["uses_annotations"] is False


@pytest.fixture(scope="module")
def built_with_annotations(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A scaffold site with one extra page that holds an annotated paragraph."""
    root = tmp_path_factory.mktemp("annotations")
    main(["new", "site", str(root / "site"), "--quiet"])
    page = root / "site" / "content" / "notes.md"
    page.write_text(
        "# Notes\n\n[annotate]\nA paragraph with a note (1).\n\n1. The note.\n",
        encoding="utf-8",
    )
    build(root / "site" / "bartleby.yml")
    return root / "site" / "site"


def test_annotated_page_includes_the_annotation_scripts(built_with_annotations: Path) -> None:
    """The annotated page loads the positioner and then annotations.js, both locally."""
    html = (built_with_annotations / "notes" / "index.html").read_text(encoding="utf-8")
    assert 'class="mw-annotations"' in html
    floating = html.index(f'<script defer src="{FLOATING_JS}"></script>')
    annotations = html.index(f'<script defer src="{ANNOTATIONS_JS}"></script>')
    assert floating < annotations


def test_prose_page_includes_no_annotation_scripts(built_with_annotations: Path) -> None:
    """The home page, with no annotation and no tooltip trigger, loads neither script."""
    html = (built_with_annotations / HOME).read_text(encoding="utf-8")
    assert ANNOTATIONS_JS not in html
    assert FLOATING_JS not in html


def test_tooltip_page_loads_the_positioner_before_the_tooltip_script(
    built_scaffold: Path,
) -> None:
    """The tooltip script calls the shared positioner, so floating.js loads first."""
    html = (built_scaffold / TOUR).read_text(encoding="utf-8")
    assert html.index(FLOATING_JS) < html.index(TOOLTIPS_JS)


@pytest.mark.parametrize("script", ["annotations.js", "floating.js"])
def test_annotation_scripts_ship_in_the_base_theme(script: str) -> None:
    """Both scripts are bundled in base and reference no external host."""
    text = (bundled_theme_root("base") / "static" / "js" / script).read_text(encoding="utf-8")
    assert text.startswith("// ABOUTME: ")
    assert "http://" not in text
    assert "https://" not in text


def test_mermaid_block_sets_uses_mermaid() -> None:
    """A page whose rendered body holds a markwright diagram block uses Mermaid."""
    assert asset_usage_flags(MERMAID_HTML)["uses_mermaid"] is True


def test_highlighted_mermaid_source_leaves_uses_mermaid_false() -> None:
    """A mermaid fence shown as a code block (in a quote, say) is not a diagram."""
    html = '<div class="highlight"><pre><span></span><code>graph LR</code></pre></div>'
    assert asset_usage_flags(html)["uses_mermaid"] is False


def test_lightbox_link_sets_uses_lightbox() -> None:
    """A page whose rendered body holds a markwright lightbox link uses the lightbox."""
    assert asset_usage_flags(LIGHTBOX_HTML)["uses_lightbox"] is True


def test_no_lightbox_link_leaves_uses_lightbox_false() -> None:
    """Prose that names the class in a code span is not a lightbox."""
    html = "<p>The <code>mw-lightbox</code> link opens the dialog.</p>"
    assert asset_usage_flags(html)["uses_lightbox"] is False


@pytest.fixture(scope="module")
def built_with_diagram_and_lightbox(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A scaffold site with a diagram page, a list-item diagram page, and a lightbox page."""
    root = tmp_path_factory.mktemp("mermaid_lightbox")
    main(["new", "site", str(root / "site"), "--quiet"])
    content = root / "site" / "content"
    (content / "diagram.md").write_text(
        "# Diagram\n\n```mermaid\ngraph LR\n  accTitle: Flow\n  accDescr: A to B.\n"
        "  A --> B\n```\n",
        encoding="utf-8",
    )
    (content / "steps.md").write_text(
        "# Steps\n\n1. The step.\n\n    ```mermaid\n    graph LR\n      A --> B\n    ```\n",
        encoding="utf-8",
    )
    gallery = content / "gallery"
    gallery.mkdir()
    (gallery / "index.md").write_text(
        "# Gallery\n\n[lightbox shot.png A screenshot]\n", encoding="utf-8"
    )
    (gallery / "shot.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    build(root / "site" / "bartleby.yml")
    return root / "site" / "site"


@pytest.mark.parametrize("page", ["diagram/index.html", "steps/index.html"])
def test_diagram_page_includes_mermaid_then_its_init_script(
    built_with_diagram_and_lightbox: Path, page: str
) -> None:
    """A diagram at column 0 or under a list item loads Mermaid before mermaid_init.js."""
    html = (built_with_diagram_and_lightbox / page).read_text(encoding="utf-8")
    assert '<pre class="mermaid">' in html
    mermaid = html.index(f'<script defer src="{MERMAID_JS}"></script>')
    init = html.index(f'<script defer src="{MERMAID_INIT_JS}"></script>')
    assert mermaid < init


def test_lightbox_page_includes_the_script_and_the_dialog(
    built_with_diagram_and_lightbox: Path,
) -> None:
    """The lightbox page loads lightbox.js and holds the one dialog inside main."""
    html = (built_with_diagram_and_lightbox / "gallery" / "index.html").read_text(encoding="utf-8")
    assert f'<script defer src="{LIGHTBOX_JS}"></script>' in html
    assert html.count(LIGHTBOX_DIALOG) == 1
    main_body = html[html.index('<main id="main-content"') : html.index("</main>")]
    assert LIGHTBOX_DIALOG in main_body
    assert MERMAID_JS not in html


def test_lightbox_link_and_image_resolve_to_the_colocated_file(
    built_with_diagram_and_lightbox: Path,
) -> None:
    """The link and the image both point at the image copied beside the page."""
    gallery = built_with_diagram_and_lightbox / "gallery"
    html = (gallery / "index.html").read_text(encoding="utf-8")
    assert '<a class="mw-lightbox" href="shot.png"><img src="shot.png"' in html
    assert (gallery / "shot.png").is_file()


def test_prose_page_includes_no_mermaid_and_no_lightbox(
    built_with_diagram_and_lightbox: Path,
) -> None:
    """The home page, with no diagram and no lightbox, loads neither feature."""
    html = (built_with_diagram_and_lightbox / HOME).read_text(encoding="utf-8")
    for marker in (MERMAID_JS, MERMAID_INIT_JS, LIGHTBOX_JS, LIGHTBOX_DIALOG):
        assert marker not in html


@pytest.mark.parametrize("page", ["diagram/index.html", "gallery/index.html"])
def test_feature_pages_load_scripts_only_from_the_site(
    built_with_diagram_and_lightbox: Path, page: str
) -> None:
    """Every script and stylesheet the diagram and lightbox pages load is site-relative."""
    html = (built_with_diagram_and_lightbox / page).read_text(encoding="utf-8")
    sources = re.findall(r'<script[^>]*\ssrc="([^"]+)"', html)
    sources += re.findall(r'<link rel="stylesheet" href="([^"]+)"', html)
    assert sources
    for source in sources:
        assert source.startswith("/"), source
        assert not source.startswith("//"), source


@pytest.mark.parametrize("script", ["mermaid_init.js", "lightbox.js"])
def test_mermaid_and_lightbox_scripts_ship_in_the_base_theme(script: str) -> None:
    """Both scripts are bundled in base and reference no external host."""
    text = (bundled_theme_root("base") / "static" / "js" / script).read_text(encoding="utf-8")
    assert text.startswith("// ABOUTME: ")
    assert "http://" not in text
    assert "https://" not in text


def test_vendored_mermaid_loads_nothing_on_demand() -> None:
    """The single-file Mermaid build imports no chunk and names no CDN host."""
    script = (bundled_theme_root("base") / "static" / "js" / "mermaid.min.js").read_text(
        encoding="utf-8"
    )
    assert "import(" not in script
    for host in ("jsdelivr", "unpkg", "cdnjs", "googleapis"):
        assert host not in script
    assert "globalThis.mermaid" in script


# Each usage flag's markup named in a code span: the HTML Python-Markdown writes for a
# backticked class name or tag. A code span escapes ``<`` but keeps the quotes, so a
# detector that matches a bare ``class="..."`` string would fire on it.
NAMED_IN_CODE_SPAN = {
    "uses_math": '<p><code>&lt;span class="arithmatex"&gt;</code></p>',
    "uses_tables": "<p><code>&lt;table&gt;</code></p>",
    "uses_tooltips": (
        '<p><code>class="footnote-ref"</code> and <code>&lt;abbr title="x"&gt;</code></p>'
    ),
    "uses_code_lines": '<p><code>data-linenos</code> and <code>data-linenos="1"</code></p>',
    "uses_tabs": '<p><code>tabbed-set</code> and <code>class="tabbed-set"</code></p>',
    "uses_annotations": '<p><code>class="mw-annotations"</code></p>',
    "uses_mermaid": '<p><code>&lt;pre class="mermaid"&gt;</code></p>',
    "uses_lightbox": '<p><code>class="mw-lightbox"</code></p>',
}


def test_every_usage_flag_has_a_code_span_case_and_a_script() -> None:
    """A flag added to the detectors needs a row in both acceptance tables."""
    assert set(NAMED_IN_CODE_SPAN) == set(_ASSET_USAGE_DETECTORS)
    assert set(ASSET_SCRIPTS) == set(_ASSET_USAGE_DETECTORS)


@pytest.mark.parametrize(
    ("flag", "html"), NAMED_IN_CODE_SPAN.items(), ids=list(NAMED_IN_CODE_SPAN)
)
def test_markup_named_in_a_code_span_leaves_the_flag_false(flag: str, html: str) -> None:
    assert asset_usage_flags(html)[flag] is False


# Prose that names every flag's markup without using any of it: code spans, and a fenced
# HTML sample that the highlighter splits into token spans.
_NAMES_ONLY_PAGE = """---
title: Names Only
description: A page that names each feature's markup without using it.
---

The markup is `<span class="arithmatex">`, `<table>`, `class="footnote-ref"`,
`data-linenos="1"`, `class="tabbed-set"`, `class="mw-annotations"`,
`<pre class="mermaid">`, and `class="mw-lightbox"`.

```html
<a class="footnote-ref" href="#fn:1">1</a>
<div class="tabbed-set"></div>
<ol class="mw-annotations"></ol>
<a class="mw-lightbox" href="a.png"></a>
<span class="linenos" data-linenos="1 "></span>
```
"""


def test_page_that_only_names_the_markup_loads_no_bundle(tmp_path: Path) -> None:
    main(["new", "site", str(tmp_path / "site"), "--quiet"])
    (tmp_path / "site" / "content" / "names.md").write_text(_NAMES_ONLY_PAGE, encoding="utf-8")
    build(tmp_path / "site" / "bartleby.yml")
    page = parse_page(tmp_path / "site" / "site" / "names" / "index.html")
    assert [flag for flag, on in loaded_flags(page).items() if on] == []


_REPO_ROOT = Path(__file__).resolve().parent.parent


class _Collected(logging.Handler):
    """Keeps every record logged at WARNING or above while it is attached."""

    def __init__(self) -> None:
        super().__init__(level=logging.WARNING)
        self.messages: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.messages.append(record.getMessage())


def _build_collecting_warnings(config: Path) -> list[str]:
    """Build a site and return every warning it logged or raised.

    The ``bartleby`` logger is held at WARNING for the build whatever an earlier command
    set (``--quiet`` sets it to ERROR), then put back.
    """
    handler = _Collected()
    logger = logging.getLogger("bartleby")
    level = logger.level
    logger.setLevel(logging.WARNING)
    logger.addHandler(handler)
    try:
        with warnings.catch_warnings(record=True) as raised:
            warnings.simplefilter("always")
            build(config)
    finally:
        logger.removeHandler(handler)
        logger.setLevel(level)
    return handler.messages + [str(warning.message) for warning in raised]


def test_warning_collection_sees_a_build_warning_after_a_quiet_scaffold(tmp_path: Path) -> None:
    """A broken cross-reference warns, so the no-warning check below can fail."""
    main(["new", "site", str(tmp_path / "site"), "--quiet"])
    page = tmp_path / "site" / "content" / "broken.md"
    page.write_text("# Broken\n\nSee [the page](nope-missing.md).\n", encoding="utf-8")
    messages = _build_collecting_warnings(tmp_path / "site" / "bartleby.yml")
    assert any("nope-missing.md" in message for message in messages), messages


@pytest.fixture(
    scope="module",
    params=[
        (shape, theme)
        for shape in ("scaffold", "scaffold-blog", "docs")
        for theme in ("scrivener", "material")
    ],
    ids=lambda param: "-".join(param),
)
def reference_site(
    request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory
) -> Iterator[tuple[Path, list[str]]]:
    """A shipped site built in one theme, with every warning the build logged or raised.

    The three shipped sites are the plain scaffold, the ``--blog`` scaffold, and the docs.
    """
    shape, theme = request.param
    root = tmp_path_factory.mktemp(f"{shape}-{theme}")
    project = root / "site"
    if shape == "docs":
        shutil.copytree(_REPO_ROOT / "docs", project, ignore=shutil.ignore_patterns("site"))
    else:
        blog = ["--blog"] if shape == "scaffold-blog" else []
        main(["new", "site", str(project), *blog, "--quiet"])
    config = project / "bartleby.yml"
    config.write_text(
        set_key(config.read_text(encoding="utf-8"), "theme.name", theme), encoding="utf-8"
    )
    yield project / "site", _build_collecting_warnings(config)


def test_shipped_sites_build_with_no_warning(reference_site: tuple[Path, list[str]]) -> None:
    """No warning, a markwright diagnostic included, comes out of a shipped site's build."""
    _, messages = reference_site
    assert messages == []


def test_shipped_sites_reference_no_external_host(reference_site: tuple[Path, list[str]]) -> None:
    """No built page or stylesheet fetches from another host, except an author's embed."""
    site, _ = reference_site
    assert site_off_site_requests(site) == {}


def test_each_bundle_loads_exactly_on_the_pages_that_use_it(
    reference_site: tuple[Path, list[str]],
) -> None:
    """Every page loads a flag's bundle when its content holds the markup, and only then."""
    site, _ = reference_site
    assert gating_mismatches(site) == []
    # Each shipped site uses every bundled feature somewhere, so the check is never vacuous.
    assert flags_seen(site) == set(_ASSET_USAGE_DETECTORS)
