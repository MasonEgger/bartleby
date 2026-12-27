# ABOUTME: Tests for cross-reference link resolution and validation.
# Rewrites .md hrefs, preserves absolute/anchor links, and detects broken targets.

from __future__ import annotations

from pathlib import Path

import pytest

from bartleby.build import BuildError, build
from bartleby.config import (
    AIConfig,
    BartlebyConfig,
    DevServerConfig,
    SiteConfig,
    ThemeConfig,
)
from bartleby.content import Page
from bartleby.crossrefs import (
    CrossRefError,
    resolve_all_crossrefs,
    resolve_page_crossrefs,
)
from bartleby.markdown_pipeline import create_markdown_renderer, render_markdown


def _page(source: str, output_url: str) -> Page:
    page = Page(
        source_path=Path(source),
        abs_source_path=Path("/abs") / source,
        title=source,
    )
    page.output_url = output_url
    return page


def test_md_link_rewritten() -> None:
    """A relative ``.md`` link is rewritten to the target page's output URL."""
    current = _page("blog/posts/my-post.md", "/blog/posts/my-post/")
    target = _page("tutorials/posts/deploy.md", "/tutorials/posts/deploy/")
    html = '<a href="../../tutorials/posts/deploy.md">deploy</a>'
    new_html, errors = resolve_page_crossrefs(html, current, [current, target], Path("/content"))
    assert errors == []
    assert 'href="/tutorials/posts/deploy/"' in new_html


def test_absolute_url_unchanged() -> None:
    """An absolute URL is left untouched."""
    current = _page("blog/posts/my-post.md", "/blog/posts/my-post/")
    html = '<a href="https://example.com">ex</a>'
    new_html, errors = resolve_page_crossrefs(html, current, [current], Path("/content"))
    assert new_html == html
    assert errors == []


def test_anchor_link_unchanged() -> None:
    """A bare anchor (``#section``) is left untouched."""
    current = _page("blog/posts/my-post.md", "/blog/posts/my-post/")
    html = '<a href="#section">jump</a>'
    new_html, errors = resolve_page_crossrefs(html, current, [current], Path("/content"))
    assert new_html == html
    assert errors == []


def test_non_md_link_unchanged() -> None:
    """A relative non-``.md`` link (e.g. PDF) is left untouched."""
    current = _page("blog/posts/my-post.md", "/blog/posts/my-post/")
    html = '<a href="slides.pdf">slides</a>'
    new_html, errors = resolve_page_crossrefs(html, current, [current], Path("/content"))
    assert new_html == html
    assert errors == []


def test_broken_link_detected() -> None:
    """A ``.md`` link with no matching page produces a CrossRefError."""
    current = _page("blog/posts/my-post.md", "/blog/posts/my-post/")
    html = '<a href="missing.md">missing</a>'
    _new, errors = resolve_page_crossrefs(html, current, [current], Path("/content"))
    assert len(errors) == 1
    assert isinstance(errors[0], CrossRefError)
    assert "missing.md" in errors[0].target_path
    assert errors[0].source_path == "blog/posts/my-post.md"


def test_md_link_with_anchor() -> None:
    """``other.md#section`` becomes ``<url>#section`` after rewriting."""
    current = _page("blog/posts/my-post.md", "/blog/posts/my-post/")
    target = _page("about.md", "/about/")
    html = '<a href="../../about.md#mission">about</a>'
    new_html, errors = resolve_page_crossrefs(html, current, [current, target], Path("/content"))
    assert errors == []
    assert 'href="/about/#mission"' in new_html


def test_resolve_all_crossrefs() -> None:
    """``resolve_all_crossrefs`` rewrites HTML on each page and aggregates errors."""
    a = _page("blog/posts/a.md", "/blog/posts/a/")
    b = _page("blog/posts/b.md", "/blog/posts/b/")
    a.rendered_content = '<a href="b.md">b</a>'
    b.rendered_content = '<a href="missing.md">missing</a>'
    errors = resolve_all_crossrefs([a, b], Path("/content"))
    assert 'href="/blog/posts/b/"' in a.rendered_content
    assert len(errors) == 1
    assert errors[0].source_path == "blog/posts/b.md"


def test_index_md_link() -> None:
    """A link to ``../../about.md`` from nested content resolves to the right URL."""
    current = _page("blog/posts/my-post.md", "/blog/posts/my-post/")
    target = _page("about.md", "/about/")
    html = '<a href="../../about.md">about</a>'
    new_html, errors = resolve_page_crossrefs(html, current, [current, target], Path("/content"))
    assert errors == []
    assert 'href="/about/"' in new_html


def test_listing_intro_links_are_rewritten() -> None:
    """A listing intro resolves ``.md`` links relative to its content type's directory."""
    target = _page("blog/posts/a.md", "/blog/posts/a/")
    listing = _page("__generated__/listings/blog", "/blog/")
    listing.content_type_name = "blog"
    listing.custom_metadata["intro_content"] = '<p><a href="posts/a.md">A</a></p>'
    errors = resolve_all_crossrefs([target, listing], Path("/content"))
    assert errors == []
    assert 'href="/blog/posts/a/"' in str(listing.custom_metadata["intro_content"])


def test_listing_intro_broken_link_is_reported() -> None:
    """An unresolved link in a listing intro is reported against the intro's source file."""
    listing = _page("__generated__/listings/blog", "/blog/")
    listing.content_type_name = "blog"
    listing.custom_metadata["intro_content"] = '<a href="posts/missing.md">x</a>'
    errors = resolve_all_crossrefs([listing], Path("/content"))
    assert [error.source_path for error in errors] == ["blog/index.md"]
    assert errors[0].target_path == "posts/missing.md"


def test_excerpt_html_links_are_rewritten() -> None:
    """Links inside a page's rendered excerpt are rewritten like links in its body."""
    current = _page("blog/posts/a.md", "/blog/posts/a/")
    target = _page("blog/posts/b.md", "/blog/posts/b/")
    current.rendered_content = '<p><a href="b.md">b</a></p>'
    current.excerpt_html = '<p><a href="b.md">b</a></p>'
    errors = resolve_all_crossrefs([current, target], Path("/content"))
    assert errors == []
    assert 'href="/blog/posts/b/"' in current.excerpt_html


def _render(source: str) -> str:
    """The body HTML the build's renderer gives ``source``, markwright extensions included."""
    config = BartlebyConfig(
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
        markwright={},
    )
    return render_markdown(source, create_markdown_renderer(config)).html


def test_button_to_md_page_is_rewritten() -> None:
    """A markwright ``[button guide.md ...]`` link gets the target page's output URL."""
    current = _page("index.md", "/")
    target = _page("guide.md", "/guide/")
    html = _render("[button guide.md Read the guide]\n")
    assert 'class="mw-button"' in html
    new_html, errors = resolve_page_crossrefs(html, current, [current, target], Path("/content"))
    assert errors == []
    assert '<a class="mw-button" href="/guide/">Read the guide</a>' in new_html


def test_button_to_missing_md_page_is_broken() -> None:
    """A button whose ``.md`` target has no page is reported as a broken cross-reference."""
    current = _page("index.md", "/")
    html = _render("[button primary missing.md Get started]\n")
    assert "mw-button-primary" in html
    _new, errors = resolve_page_crossrefs(html, current, [current], Path("/content"))
    assert len(errors) == 1
    assert "missing.md" in errors[0].target_path


def test_strict_error_for_a_broken_link_names_both_fixes(tmp_path: Path) -> None:
    """The hint offers the link's path or the page it names, resolved under ``content/``."""
    (tmp_path / "content" / "guides").mkdir(parents=True)
    (tmp_path / "content" / "guides" / "a.md").write_text("[x](nope.md)\n", encoding="utf-8")
    config_path = tmp_path / "bartleby.yml"
    config_path.write_text("site: {title: T, url: https://example.com}\n", encoding="utf-8")

    with pytest.raises(BuildError) as exc:
        build(config_path, strict=True)

    (error,) = exc.value.errors
    assert error.file_path == "guides/a.md"
    assert error.message == (
        "strict mode: unresolved cross-reference to 'nope.md': link target not found: nope.md "
        "(fix: correct the path in the link, or create the page content/guides/nope.md "
        "(a draft does not count))"
    )
