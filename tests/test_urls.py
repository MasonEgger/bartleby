# ABOUTME: Tests for URL generation from page data and content type config.
# Covers path-based defaults, url_format placeholders, overrides, and batch generation.

from __future__ import annotations

import contextlib
import datetime
import re
from pathlib import Path

import pytest

from bartleby.build import BuildError, build
from bartleby.config import (
    AIConfig,
    BartlebyConfig,
    ConfigError,
    ContentTypeConfig,
    DevServerConfig,
    PaginationConfig,
    SiteConfig,
    TaxonomyConfig,
    ThemeConfig,
    load_config,
)
from bartleby.content import ContentError, Page
from bartleby.urls import URL_PLACEHOLDERS, generate_all_urls, generate_url


def _page(
    *,
    source: str,
    title: str = "Sample",
    date: datetime.date | None = None,
    slug_override: str | None = None,
    url_override: str | None = None,
    url_base_override: str | None = None,
    content_type_name: str | None = None,
    taxonomy_values: dict[str, list[str]] | None = None,
) -> Page:
    return Page(
        source_path=Path(source),
        abs_source_path=Path("/abs") / source,
        title=title,
        date=date,
        slug_override=slug_override,
        url_override=url_override,
        url_base_override=url_base_override,
        content_type_name=content_type_name,
        taxonomy_values=taxonomy_values or {},
    )


def _content_type(
    *,
    name: str = "blog",
    path: str = "blog/posts",
    url_base: str | None = None,
    url_format: str | None = None,
) -> ContentTypeConfig:
    return ContentTypeConfig(
        name=name,
        path=path,
        url_base=url_base,
        url_format=url_format,
        pagination=PaginationConfig(),
    )


def test_path_based_default() -> None:
    """Top-level pages mirror their source path under content/."""
    page = _page(source="about.md")
    assert generate_url(page, None) == "/about/"


def test_path_based_nested() -> None:
    """Nested pages without a content type keep the directory structure."""
    page = _page(source="blog/posts/my-post.md")
    assert generate_url(page, None) == "/blog/posts/my-post/"


def test_path_based_index() -> None:
    """``index.md`` inside a section becomes the section's URL."""
    page = _page(source="blog/index.md")
    assert generate_url(page, None) == "/blog/"


def test_root_index() -> None:
    """The top-level ``index.md`` is the site root."""
    page = _page(source="index.md")
    assert generate_url(page, None) == "/"


def test_url_format_date_slug() -> None:
    """``url_format`` substitutes ``{slug}`` and a strftime-style ``{date:...}`` placeholder."""
    page = _page(
        source="blog/posts/my-post.md",
        date=datetime.date(2026, 3, 1),
        content_type_name="blog",
    )
    ctype = _content_type(url_format="{date:%Y/%m/%d}/{slug}")
    url = generate_url(page, ctype)
    assert "2026/03/01/my-post" in url


def test_url_base_overrides_path() -> None:
    """``url_base`` replaces the content type path when building the URL."""
    page = _page(
        source="blog/posts/my-post.md",
        date=datetime.date(2026, 3, 1),
        content_type_name="blog",
    )
    ctype = _content_type(url_base="blog", url_format="{date:%Y/%m/%d}/{slug}")
    assert generate_url(page, ctype) == "/blog/2026/03/01/my-post/"


def test_url_base_without_format() -> None:
    """``url_base`` without ``url_format`` falls back to ``{url_base}/{slug}``."""
    page = _page(source="blog/posts/my-post.md", content_type_name="blog")
    ctype = _content_type(url_base="blog")
    assert generate_url(page, ctype) == "/blog/my-post/"


def test_per_page_url_override() -> None:
    """Front-matter ``url`` short-circuits all other URL logic."""
    page = _page(source="blog/posts/my-post.md", url_override="custom/path")
    assert generate_url(page, _content_type()) == "/custom/path/"


def test_per_page_url_base_override() -> None:
    """Front-matter ``url_base`` swaps the prefix but keeps ``url_format``."""
    page = _page(
        source="blog/posts/my-post.md",
        date=datetime.date(2026, 3, 1),
        url_base_override="articles",
        content_type_name="blog",
    )
    ctype = _content_type(url_base="blog", url_format="{date:%Y/%m/%d}/{slug}")
    assert generate_url(page, ctype) == "/articles/2026/03/01/my-post/"


def test_slug_from_filename() -> None:
    """Without a front-matter slug, the URL slug derives from the filename stem."""
    page = _page(source="blog/posts/My Cool Post.md", content_type_name="blog")
    ctype = _content_type(url_format="{slug}")
    assert generate_url(page, ctype) == "/my-cool-post/"


@pytest.mark.parametrize(
    ("url_format", "expected"),
    [(None, "/blog/my-trip/"), ("{date:%Y}/{slug}", "/blog/2026/my-trip/")],
    ids=["url-base", "url-format"],
)
def test_bundle_index_takes_its_directory_name_as_slug(
    url_format: str | None, expected: str
) -> None:
    """A page bundle's ``index.md`` is named by its directory, not by the word ``index``."""
    content_type = _content_type(url_base="blog", url_format=url_format)
    page = _page(
        source="blog/posts/my-trip/index.md",
        date=datetime.date(2026, 5, 1),
        content_type_name="blog",
    )
    assert generate_url(page, content_type) == expected


def test_bundle_slug_without_a_url_base() -> None:
    """``url_format`` alone places the bundle at the site root under its directory name."""
    content_type = _content_type(url_format="{date:%Y}/{slug}")
    page = _page(
        source="blog/posts/my-trip/index.md",
        date=datetime.date(2026, 5, 1),
        content_type_name="blog",
    )
    assert generate_url(page, content_type) == "/2026/my-trip/"


def test_two_bundles_get_two_urls() -> None:
    """Each bundle in a type has its own URL, however deep it sits."""
    content_type = _content_type(url_base="blog")
    sources = ("blog/posts/rome/index.md", "blog/posts/2026/oslo/index.md")
    urls = [generate_url(_page(source=source), content_type) for source in sources]
    assert urls == ["/blog/rome/", "/blog/oslo/"]


@pytest.mark.parametrize(
    ("source", "slug_override", "expected"),
    [
        ("blog/posts/my-trip/index.md", "rome", "/blog/rome/"),
        ("blog/posts/my-trip/notes.md", None, "/blog/notes/"),
        ("blog/posts/index.md", None, "/blog/index/"),
    ],
    ids=["front-matter-slug", "other-file", "not-a-bundle"],
)
def test_bundle_rule_leaves_other_slugs_alone(
    source: str, slug_override: str | None, expected: str
) -> None:
    """A set ``slug`` wins, and only an ``index.md`` below the type's ``path`` is a bundle."""
    page = _page(source=source, slug_override=slug_override, content_type_name="blog")
    assert generate_url(page, _content_type(url_base="blog", path="blog/posts/")) == expected


def test_slug_from_front_matter() -> None:
    """Front-matter ``slug`` overrides the filename-derived slug."""
    page = _page(
        source="blog/posts/whatever.md",
        slug_override="custom-slug",
        content_type_name="blog",
    )
    ctype = _content_type(url_format="{slug}")
    assert generate_url(page, ctype) == "/custom-slug/"


def test_slug_replaces_the_last_segment_with_no_content_type() -> None:
    """On the path-based default, ``slug`` replaces the file's own name."""
    page = _page(source="docs/setup.md", slug_override="install")
    assert generate_url(page, None) == "/docs/install/"


def test_slug_replaces_the_last_segment_in_a_type_with_no_url_keys() -> None:
    """A content type with neither ``url_base`` nor ``url_format`` uses the same rule."""
    page = _page(source="docs/setup.md", slug_override="install", content_type_name="docs")
    assert generate_url(page, _content_type(name="docs", path="docs")) == "/docs/install/"


def test_slug_on_an_index_replaces_the_directory_name() -> None:
    """An ``index.md`` slug renames its directory; the pages beside it keep their URLs."""
    index = _page(source="docs/index.md", slug_override="manual")
    sibling = _page(source="docs/setup.md")
    assert generate_url(index, None) == "/manual/"
    assert generate_url(sibling, None) == "/docs/setup/"


def test_slug_on_a_nested_index_keeps_the_parent_directories() -> None:
    page = _page(source="guides/api/index.md", slug_override="reference")
    assert generate_url(page, None) == "/guides/reference/"


def test_slug_on_the_root_index() -> None:
    page = _page(source="index.md", slug_override="home")
    assert generate_url(page, None) == "/home/"


def test_path_based_slug_passes_through_slugify() -> None:
    page = _page(source="docs/setup.md", slug_override="Tools & Tips")
    assert generate_url(page, None) == "/docs/tools-and-tips/"


@pytest.mark.parametrize(
    ("source", "expected"),
    [("docs/setup.md", "/docs/setup/"), ("docs/index.md", "/docs/"), ("index.md", "/")],
)
def test_path_based_url_without_a_slug_is_unchanged(source: str, expected: str) -> None:
    assert generate_url(_page(source=source), None) == expected


def test_url_wins_over_slug_on_the_path_based_default() -> None:
    page = _page(source="docs/setup.md", slug_override="install", url_override="elsewhere")
    assert generate_url(page, None) == "/elsewhere/"


def test_categories_placeholder() -> None:
    """``{categories}`` substitutes the first category slug from taxonomy_values."""
    page = _page(
        source="blog/posts/my-post.md",
        content_type_name="blog",
        taxonomy_values={"categories": ["Tools & Tips"]},
    )
    ctype = _content_type(url_format="{categories}/{slug}")
    assert generate_url(page, ctype) == "/tools-and-tips/my-post/"


def test_title_placeholder() -> None:
    """``{title}`` substitutes the slugified page title."""
    page = _page(
        source="blog/posts/whatever.md",
        title="My Great Title",
        content_type_name="blog",
    )
    ctype = _content_type(url_format="{title}")
    assert generate_url(page, ctype) == "/my-great-title/"


def test_trailing_slash_always_added() -> None:
    """Every generated URL ends with a single ``/``."""
    page = _page(source="blog/posts/my-post.md", url_override="custom/path")
    assert generate_url(page, None).endswith("/")
    page2 = _page(source="about.md")
    assert generate_url(page2, None).endswith("/")


def test_generate_urls_for_all_pages() -> None:
    """``generate_all_urls`` populates ``output_url`` on every page in place."""
    pages = [
        _page(source="about.md"),
        _page(source="blog/posts/post.md", content_type_name="blog"),
    ]
    config = BartlebyConfig(
        site=SiteConfig(title="t", url="u"),
        nav=None,
        theme=ThemeConfig(),
        authors_file=".authors.yml",
        content_types={"blog": _content_type()},
        taxonomies={"tags": TaxonomyConfig(name="tags", slug_format="{slug}")},
        exclude_patterns=[],
        markdown_extensions=[],
        plugins=[],
        extra_css=[],
        extra_js=[],
        ai=AIConfig(),
        dev_server=DevServerConfig(),
        config_dir=Path("/tmp"),
    )
    generate_all_urls(pages, config)
    assert pages[0].output_url == "/about/"
    assert pages[1].output_url == "/blog/posts/post/"


def test_missing_date_with_date_format_raises() -> None:
    """A ``url_format`` referencing ``{date}`` raises when the page has no date."""
    page = _page(source="blog/posts/my-post.md", content_type_name="blog")
    ctype = _content_type(url_format="{date:%Y/%m/%d}/{slug}")
    with pytest.raises(ContentError) as exc:
        generate_url(page, ctype)
    assert exc.value.source_path == "blog/posts/my-post.md"
    assert "`content_types.blog.url_format` uses `{date}`" in str(exc.value)


def _dated_site(tmp_path: Path, posts: dict[str, str]) -> Path:
    """Write a site whose ``blog`` URLs use ``{date}``; ``posts`` maps a name to front matter."""
    config_path = tmp_path / "bartleby.yml"
    config_path.write_text(
        "site: {title: T, url: https://example.com}\n"
        "content_types: {blog: {path: blog, url_format: '{date}/{slug}'}}\n",
        encoding="utf-8",
    )
    blog = tmp_path / "content" / "blog"
    blog.mkdir(parents=True)
    for name, front_matter in posts.items():
        (blog / name).write_text(f"---\n{front_matter}\n---\n\nBody.\n", encoding="utf-8")
    return config_path


def test_dateless_page_is_a_page_error_with_both_fixes(tmp_path: Path) -> None:
    """The build names the page and says to add a date or drop the placeholder."""
    config_path = _dated_site(tmp_path, {"a.md": "title: A", "b.md": "date: 2026-03-01"})
    with pytest.raises(BuildError) as exc:
        build(config_path)
    assert [error.file_path for error in exc.value.errors] == ["blog/a.md"]
    hint = exc.value.errors[0].message.split("(fix: ")[1]
    assert "add a `date`" in hint
    assert "remove `{date}` from `content_types.blog.url_format`" in hint


def test_every_dateless_page_is_reported_beside_the_metadata_errors(tmp_path: Path) -> None:
    """One ``BuildError`` holds three dateless pages and an unrelated metadata error.

    A page whose ``date`` was rejected is reported for that value alone.
    """
    config_path = _dated_site(
        tmp_path,
        {
            "a.md": "title: A",
            "b.md": "title: B",
            "c.md": "title: C",
            "d.md": "date: 12/24/2026",
            "e.md": "date: 2026-03-01\nauthors: [nobody]",
        },
    )
    with pytest.raises(BuildError) as exc:
        build(config_path)
    reported = {error.file_path: error.message for error in exc.value.errors}
    assert len(exc.value.errors) == 5
    assert all("uses `{date}`" in reported[f"blog/{name}.md"] for name in "abc")
    assert "is not a calendar date" in reported["blog/d.md"]
    assert "unknown author key" in reported["blog/e.md"]


def test_dateless_page_with_its_own_url_is_not_reported(tmp_path: Path) -> None:
    """Front matter ``url`` replaces the format, so the missing date does not matter."""
    config_path = _dated_site(tmp_path, {"a.md": "url: /here/"})
    build(config_path)
    assert (tmp_path / "site" / "here" / "index.html").is_file()


def test_every_placeholder_config_accepts_resolves(tmp_path: Path) -> None:
    """The names ``load_config`` lets through are exactly the ones ``generate_url`` fills."""
    config_path = tmp_path / "bartleby.yml"
    page = _page(
        source="blog/my-post.md",
        date=datetime.date(2026, 3, 1),
        taxonomy_values={"categories": ["Tools"]},
    )
    accepted: dict[str, ContentTypeConfig] = {}
    for name in ("slug", "title", "categories", "date", "year", "author"):
        config_path.write_text(
            "site: {title: T, url: https://example.com}\n"
            f"content_types: {{blog: {{path: blog, url_format: 'x-{{{name}}}'}}}}\n",
            encoding="utf-8",
        )
        with contextlib.suppress(ConfigError):
            accepted[name] = load_config(config_path).content_types["blog"]

    assert set(accepted) == set(URL_PLACEHOLDERS)
    for content_type in accepted.values():
        assert re.fullmatch(r"/x-[a-z0-9-]+/", generate_url(page, content_type))


@pytest.mark.parametrize(
    ("url_format", "expected"),
    [("{date}/{slug}", "/2026-03-01/my-post/"), ("{{date}}/{slug}", "/{date}/my-post/")],
)
def test_date_placeholder_without_a_spec_and_escaped(url_format: str, expected: str) -> None:
    """A bare ``{date}`` is the ISO date, and doubled braces are literal text."""
    page = _page(source="blog/my-post.md", date=datetime.date(2026, 3, 1))
    assert generate_url(page, _content_type(url_format=url_format)) == expected
