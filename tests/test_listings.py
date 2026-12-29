# ABOUTME: Tests for content type listing page generation.
# Covers listing creation, sort order, intro content from index.md, and pagination.

from __future__ import annotations

import datetime
import json
import logging
import re
from pathlib import Path

import jinja2
import pytest

from bartleby.build import build, render_content
from bartleby.config import (
    AIConfig,
    BartlebyConfig,
    ContentTypeConfig,
    DevServerConfig,
    PaginationConfig,
    SiteConfig,
    TaxonomyConfig,
    ThemeConfig,
)
from bartleby.content import ContentError, Page
from bartleby.linting import lint_site
from bartleby.listings import generate_listing_pages, read_listing_intros
from bartleby.markdown_pipeline import create_markdown_renderer
from tests.theme_helpers import material_theme


def _render(page: Page, template_name: str) -> str:
    """Render a generated listing/taxonomy page through the real theme template.

    Builds a minimal but valid base context so the template's chrome renders, then
    returns the HTML so tests can grep the actual output rather than only checking
    the virtual :class:`Page` dataclass shape.
    """
    from bartleby.templates import make_feature_checker
    from bartleby.theme_loader import THEME_FEATURES

    env = jinja2.Environment(
        loader=jinja2.FileSystemLoader([str(path) for path in material_theme().templates_dirs()]),
        autoescape=True,
    )
    env.globals["feature"] = make_feature_checker(list(THEME_FEATURES))
    context: dict[str, object] = {
        "site": {"title": "Site", "url": "https://example.com", "description": "Desc"},
        "page": page,
        "nav": [],
        "pages": [],
        "build": {"date": "2026-05-23", "bartleby_version": "0.1.0"},
        "config": {"theme": {"color_mode": {}}},
        "extra_css": [],
        "extra_js": [],
        "seo": None,
    }
    return env.get_template(template_name).render(**context)


def _post(*, source: str, title: str, date: datetime.date, draft: bool = False) -> Page:
    return Page(
        source_path=Path(source),
        abs_source_path=Path("/abs") / source,
        title=title,
        date=date,
        draft=draft,
        content_type_name="blog",
    )


def _config(*, paginated: bool = False, per_page: int = 10) -> BartlebyConfig:
    return BartlebyConfig(
        site=SiteConfig(title="t", url="u"),
        nav=None,
        theme=ThemeConfig(),
        authors_file=".authors.yml",
        content_types={
            "blog": ContentTypeConfig(
                name="blog",
                path="blog/posts",
                pagination=PaginationConfig(enabled=paginated, per_page=per_page),
            ),
        },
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


def _listings(pages: list[Page], config: BartlebyConfig, content_dir: Path) -> list[Page]:
    """Generate the listings as the build does, with the intros under ``content_dir``."""
    intros = read_listing_intros(
        config, content_dir, create_markdown_renderer(config), include_drafts=False
    )
    return generate_listing_pages(pages, config, intros)


def _intro_names(content_dir: Path, front_matter: str, *, include_drafts: bool) -> list[str]:
    """Write ``blog/index.md`` with ``front_matter`` and return the intros read back."""
    (content_dir / "blog").mkdir(exist_ok=True)
    (content_dir / "blog" / "index.md").write_text(
        f"---\n{front_matter}---\nWelcome.\n", encoding="utf-8"
    )
    config = _config()
    renderer = create_markdown_renderer(config)
    return list(read_listing_intros(config, content_dir, renderer, include_drafts=include_drafts))


@pytest.fixture
def content_dir(tmp_path: Path) -> Path:
    """A bare ``content/`` directory the tests can populate per-case."""
    target = tmp_path / "content"
    target.mkdir()
    return target


def test_listing_page_generated(content_dir: Path) -> None:
    """Each content type gets at least one listing page at its base URL."""
    posts = [_post(source="blog/posts/a.md", title="A", date=datetime.date(2026, 3, 1))]
    listings = _listings(posts, _config(), content_dir)
    urls = {page.output_url for page in listings}
    assert "/blog/" in urls


def test_listing_posts_reverse_chronological(content_dir: Path) -> None:
    """``intro_content`` aside, the listed posts are newest first."""
    older = _post(source="blog/posts/o.md", title="Older", date=datetime.date(2026, 1, 1))
    newer = _post(source="blog/posts/n.md", title="Newer", date=datetime.date(2026, 4, 1))
    listings = _listings([older, newer], _config(), content_dir)
    listing = next(page for page in listings if page.output_url == "/blog/")
    posts_in_context = listing.custom_metadata["posts"]
    assert isinstance(posts_in_context, list)
    assert posts_in_context[0] is newer
    assert posts_in_context[1] is older


def test_listing_includes_index_md_content(content_dir: Path) -> None:
    """A ``content/{type}/index.md`` provides the listing's intro content, rendered as HTML."""
    (content_dir / "blog").mkdir()
    (content_dir / "blog" / "index.md").write_text(
        "---\ntitle: Blog\n---\n## Welcome\n\nThis is **bold** text.\n"
    )
    posts = [_post(source="blog/posts/a.md", title="A", date=datetime.date(2026, 3, 1))]
    listings = _listings(posts, _config(), content_dir)
    listing = next(page for page in listings if page.output_url == "/blog/")
    intro_content = str(listing.custom_metadata.get("intro_content", ""))
    # The toc extension adds an id attribute to headings, so check the tag and
    # text rather than the exact opening tag (matches test_markdown_pipeline.py's
    # convention for asserting rendered heading output).
    assert "<h2" in intro_content
    assert "Welcome</h2>" in intro_content
    assert "<strong>bold</strong>" in intro_content
    assert "## Welcome" not in intro_content


def test_listing_without_index_md(content_dir: Path) -> None:
    """Without a content/{type}/index.md the intro content is empty."""
    posts = [_post(source="blog/posts/a.md", title="A", date=datetime.date(2026, 3, 1))]
    listings = _listings(posts, _config(), content_dir)
    listing = next(page for page in listings if page.output_url == "/blog/")
    assert listing.custom_metadata.get("intro_content", "") == ""


def test_listing_with_pagination(content_dir: Path) -> None:
    """Pagination splits the listing into /blog/, /blog/page/2/, /blog/page/3/."""
    posts = [
        _post(
            source=f"blog/posts/post-{i}.md", title=f"Post {i}", date=datetime.date(2026, 1, i + 1)
        )
        for i in range(25)
    ]
    listings = _listings(posts, _config(paginated=True, per_page=10), content_dir)
    urls = {page.output_url for page in listings}
    assert "/blog/" in urls
    assert "/blog/page/2/" in urls
    assert "/blog/page/3/" in urls


def test_listing_pagination_disabled(content_dir: Path) -> None:
    """Without pagination, a single listing page contains every post."""
    posts = [
        _post(
            source=f"blog/posts/post-{i}.md", title=f"Post {i}", date=datetime.date(2026, 1, i + 1)
        )
        for i in range(25)
    ]
    listings = _listings(posts, _config(paginated=False), content_dir)
    blog_listings = [page for page in listings if page.output_url == "/blog/"]
    assert len(blog_listings) == 1
    posts_in_context = blog_listings[0].custom_metadata["posts"]
    assert isinstance(posts_in_context, list)
    assert len(posts_in_context) == 25


def test_listing_excludes_drafts(content_dir: Path) -> None:
    """Draft posts are not included in listing pages."""
    posts = [
        _post(source="blog/posts/published.md", title="Published", date=datetime.date(2026, 3, 1)),
        _post(
            source="blog/posts/draft.md",
            title="Draft",
            date=datetime.date(2026, 3, 2),
            draft=True,
        ),
    ]
    listings = _listings(posts, _config(), content_dir)
    listing = next(page for page in listings if page.output_url == "/blog/")
    posts_value = listing.custom_metadata["posts"]
    assert isinstance(posts_value, list)
    titles = {post.title for post in posts_value if isinstance(post, Page)}
    assert "Published" in titles
    assert "Draft" not in titles


def test_rendered_listing_html_links_each_post(content_dir: Path) -> None:
    """Rendering the list template emits a link and title for every listed post.

    This is the regression guard the audit was missing: the dataclass can carry
    the right ``posts`` while the template still fails to render them. Grep the
    actual HTML.
    """
    older = _post(source="blog/posts/o.md", title="Older Post", date=datetime.date(2026, 1, 1))
    newer = _post(source="blog/posts/n.md", title="Newer Post", date=datetime.date(2026, 4, 1))
    older.output_url = "/blog/posts/o/"
    newer.output_url = "/blog/posts/n/"
    listings = _listings([older, newer], _config(), content_dir)
    listing = next(page for page in listings if page.output_url == "/blog/")

    html = _render(listing, "defaults/list.html")
    assert 'href="/blog/posts/n/"' in html
    assert 'href="/blog/posts/o/"' in html
    assert "Newer Post" in html
    assert "Older Post" in html
    # Newest-first order is preserved in the rendered markup, not just the data.
    assert html.index("Newer Post") < html.index("Older Post")


def test_rendered_listing_html_omits_drafts(content_dir: Path) -> None:
    """A draft post never appears in the rendered listing HTML."""
    published = _post(
        source="blog/posts/pub.md", title="Published Post", date=datetime.date(2026, 3, 1)
    )
    published.output_url = "/blog/posts/pub/"
    draft = _post(
        source="blog/posts/draft.md",
        title="Draft Post",
        date=datetime.date(2026, 3, 2),
        draft=True,
    )
    draft.output_url = "/blog/posts/draft/"
    listings = _listings([published, draft], _config(), content_dir)
    listing = next(page for page in listings if page.output_url == "/blog/")

    html = _render(listing, "defaults/list.html")
    assert "Published Post" in html
    assert "Draft Post" not in html


_INTRO_SITE = (
    "site: {title: T, url: https://example.com}\n"
    "content_types: {blog: {path: blog/posts, taxonomies: [tags]}}\n"
    "taxonomies: {tags: {}}\n"
)
_INTRO = "---\ntitle: The Blog\n---\nWelcome to **my blog**. See [about](../about.md).\n"


def _site(root: Path, files: dict[str, str]) -> Path:
    """Write a site with a listing intro and one post, plus ``files``; return its config path."""
    defaults = {
        "bartleby.yml": _INTRO_SITE,
        "content/index.md": "---\ntitle: Home\n---\n[The blog](blog/index.md#posts)\n",
        "content/about.md": "---\ntitle: About\n---\nAbout.\n",
        "content/blog/index.md": _INTRO,
        "content/blog/posts/first.md": "---\ntitle: First\ntags: [a]\n---\nFirst.\n",
    }
    for name, text in {**defaults, **files}.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return root / "bartleby.yml"


def test_intro_file_is_the_listing_and_never_a_static_page(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """``/blog/`` is the listing with the intro on it, once on every surface."""
    config_path = _site(tmp_path, {})
    build(config_path)
    site = tmp_path / "site"

    listing = (site / "blog" / "index.html").read_text(encoding="utf-8")
    assert "<strong>my blog</strong>" in listing
    assert 'href="/about/"' in listing
    assert ">First<" in listing
    sitemap = (site / "sitemap.xml").read_text(encoding="utf-8")
    assert re.findall(r"<loc>https://example\.com/blog/</loc>", sitemap) == [
        "<loc>https://example.com/blog/</loc>"
    ]
    search = json.loads((site / "search" / "search_index.json").read_text(encoding="utf-8"))
    assert "/blog/" not in {document["location"].split("#")[0] for document in search["docs"]}
    assert "(https://example.com/blog/index.md)" not in (site / "llms.txt").read_text("utf-8")
    assert not (site / "blog" / "index.md").exists()
    assert caplog.messages == []


def test_link_to_the_intro_file_reaches_the_listing(tmp_path: Path) -> None:
    """A Markdown link to ``blog/index.md`` is a link to ``/blog/``, anchor kept."""
    config_path = _site(tmp_path, {})
    build(config_path, strict=True)
    home = (tmp_path / "site" / "index.html").read_text(encoding="utf-8")
    assert 'href="/blog/#posts"' in home
    rendered = render_content(config_path)
    assert [page.source_path.as_posix() for page in rendered.pages] == [
        "about.md",
        "blog/posts/first.md",
        "index.md",
    ]


@pytest.mark.parametrize(
    "config",
    [
        _INTRO_SITE.replace("path: blog/posts", "path: blog/posts, enabled: false"),
        _INTRO_SITE.replace("blog:", "news:"),
    ],
    ids=["disabled-type", "no-type-of-that-name"],
)
def test_index_file_without_a_listing_is_a_static_page(tmp_path: Path, config: str) -> None:
    """With no enabled type named ``blog``, ``content/blog/index.md`` is an ordinary page."""
    build(_site(tmp_path, {"bartleby.yml": config}))
    page = (tmp_path / "site" / "blog" / "index.html").read_text(encoding="utf-8")
    assert "<strong>my blog</strong>" in page
    assert "The Blog" in page
    assert (tmp_path / "site" / "blog" / "index.md").is_file()


@pytest.mark.parametrize("path", ["blog/posts", "blog"])
def test_file_beside_the_intro_lands_beside_the_listing(tmp_path: Path, path: str) -> None:
    """An image the intro uses is copied to ``/blog/``, also when the only post is a draft."""
    post = "content/blog/first.md" if path == "blog" else "content/blog/posts/first.md"
    config_path = _site(
        tmp_path,
        {
            "bartleby.yml": _INTRO_SITE.replace("blog/posts", path),
            "content/blog/hero.svg": "<svg/>",
            post: "---\ndraft: true\n---\nFirst.\n",
        },
    )
    build(config_path)
    assert (tmp_path / "site" / "blog" / "hero.svg").is_file()


def test_file_beside_the_intro_and_a_post_belongs_to_the_listing(tmp_path: Path) -> None:
    """A post beside the intro does not share the image: the listing owns it."""
    config_path = _site(
        tmp_path,
        {
            "bartleby.yml": _INTRO_SITE.replace("blog/posts", "blog"),
            "content/blog/hero.svg": "<svg/>",
            "content/blog/first.md": "First.\n",
        },
    )
    build(config_path)
    assert (tmp_path / "site" / "blog" / "hero.svg").read_text(encoding="utf-8") == "<svg/>"


def test_intro_problems_are_still_reported(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A render problem or a finding in the intro names the intro file and its line."""
    intro = "---\ntitle: Blog\n---\n<img src='hero.svg'>\n\n[x](gone.md)\n\n[tab A]\n\nText.\n"
    config_path = _site(
        tmp_path, {"content/blog/index.md": intro, "content/blog/hero.svg": "<svg/>"}
    )
    with caplog.at_level(logging.WARNING):
        rendered = render_content(config_path)
    assert [(item.file_path, item.line) for item in rendered.diagnostics] == [("blog/index.md", 8)]
    assert any(message.startswith("blog/index.md:8: ") for message in caplog.messages)
    findings = lint_site(
        rendered.pages,
        rendered.config,
        tmp_path / "content",
        nav=rendered.nav,
        intros=rendered.intros,
    )
    assert [
        (finding.rule, finding.line) for finding in findings if finding.file == "blog/index.md"
    ] == [("broken-crossref", 0), ("image-missing-alt", 4)]


def test_page_linked_only_from_an_intro_is_not_an_orphan(tmp_path: Path) -> None:
    """A link in the intro is a link on ``/blog/``, so it reaches the page it names."""
    config = _INTRO_SITE + "nav: [{Home: index.md}, {Blog: blog/}]\n"
    rendered = render_content(_site(tmp_path, {"bartleby.yml": config}))
    findings = lint_site(
        rendered.pages,
        rendered.config,
        tmp_path / "content",
        nav=rendered.nav,
        intros=rendered.intros,
        rules=["orphaned-page"],
    )
    assert findings == []


def test_hidden_post_is_off_its_listing_and_out_of_the_page_count(content_dir: Path) -> None:
    """A hidden post is neither listed nor counted when the listing paginates."""
    posts = [
        _post(
            source=f"blog/posts/p{number}.md",
            title=f"P{number}",
            date=datetime.date(2026, 1, number),
        )
        for number in range(1, 3)
    ]
    hidden = _post(source="blog/posts/h.md", title="Hidden", date=datetime.date(2026, 1, 9))
    hidden.hidden = True
    listings = _listings([*posts, hidden], _config(paginated=True, per_page=2), content_dir)
    assert [page.output_url for page in listings] == ["/blog/"]
    posts_value = listings[0].custom_metadata["posts"]
    assert isinstance(posts_value, list)
    assert {post.title for post in posts_value if isinstance(post, Page)} == {"P1", "P2"}


@pytest.mark.parametrize(("include_drafts", "expected"), [(False, []), (True, ["blog"])])
def test_draft_intro_is_read_only_when_drafts_are_included(
    content_dir: Path, include_drafts: bool, expected: list[str]
) -> None:
    """``draft: true`` leaves the intro out unless drafts are included."""
    names = _intro_names(content_dir, "draft: true\n", include_drafts=include_drafts)
    assert names == expected


@pytest.mark.parametrize("front_matter", ["title: Blog\n", "draft: false\n"])
@pytest.mark.parametrize("include_drafts", [False, True])
def test_intro_that_is_not_a_draft_is_always_read(
    content_dir: Path, front_matter: str, include_drafts: bool
) -> None:
    """An intro with no ``draft`` key, or ``draft: false``, is read in both modes."""
    assert _intro_names(content_dir, front_matter, include_drafts=include_drafts) == ["blog"]


def test_hidden_intro_is_read_and_warns_once(
    content_dir: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """``hidden`` has no effect on an intro, and the one warning names the file."""
    with caplog.at_level(logging.WARNING):
        names = _intro_names(content_dir, "hidden: true\n", include_drafts=False)
    assert names == ["blog"]
    assert caplog.messages == [
        "blog/index.md: hidden: has no effect on a listing intro "
        "(fix: remove `hidden` from the intro, or set `draft: true` to leave it off the listing)"
    ]


@pytest.mark.parametrize("flag", ["draft", "hidden"])
def test_intro_flag_that_is_not_a_boolean_is_a_content_error(content_dir: Path, flag: str) -> None:
    """A quoted ``draft`` or ``hidden`` value stops the read with the file and the fix."""
    with pytest.raises(ContentError) as caught:
        _intro_names(content_dir, f'{flag}: "yes"\n', include_drafts=True)
    assert caught.value.source_path == "blog/index.md"
    assert str(caught.value) == (
        f"{flag}: 'yes' is not a boolean (fix: use true or false without quotes)"
    )
