# ABOUTME: Pins per-page asset loading: usage flags read from rendered HTML and the KaTeX include.
# ABOUTME: A bundled asset loads only on a page that uses it and references no external host.

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from bartleby.build import asset_usage_flags, build
from bartleby.cli import main
from bartleby.themes import bundled_theme_root

if TYPE_CHECKING:
    from pathlib import Path

# The scaffold tour shows every Markdown feature, math among them; the home page has none.
TOUR = "tour/index.html"
HOME = "index.html"

# The vendored KaTeX assets load root-absolute from the theme's own static path.
KATEX_CSS = "/css/katex.min.css"
KATEX_JS = "/js/katex.min.js"


def test_arithmatex_element_sets_uses_math() -> None:
    """A page whose rendered body holds an arithmatex element uses math."""
    html = '<p>The value <span class="arithmatex">\\(x^2\\)</span> is small.</p>'
    assert asset_usage_flags(html)["uses_math"] is True


def test_no_arithmatex_leaves_uses_math_false() -> None:
    """A page with no arithmatex element does not use math."""
    html = "<p>No math here, only prose and a <code>code span</code>.</p>"
    assert asset_usage_flags(html)["uses_math"] is False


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
