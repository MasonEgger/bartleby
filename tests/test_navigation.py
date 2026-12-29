# ABOUTME: Tests for navigation building, auto-generation, and prev/next linking.
# Covers explicit config nav, auto-generated nav from pages, and page linking.

from __future__ import annotations

import logging
from pathlib import Path

import pytest
import yaml

from bartleby.build import render_content
from bartleby.config import (
    AIConfig,
    BartlebyConfig,
    ConfigError,
    ContentTypeConfig,
    DevServerConfig,
    SiteConfig,
    ThemeConfig,
)
from bartleby.content import Page
from bartleby.navigation import (
    Navigation,
    NavItem,
    build_navigation,
    link_pages,
)


def _page(source: str, title: str, output_url: str) -> Page:
    page = Page(
        source_path=Path(source),
        abs_source_path=Path("/abs") / source,
        title=title,
    )
    page.output_url = output_url
    return page


def _config(
    *,
    nav: list[dict[str, object]] | None = None,
    content_type_paths: tuple[str, ...] = (),
    config_dir: Path = Path("/tmp"),
) -> BartlebyConfig:
    return BartlebyConfig(
        site=SiteConfig(title="t", url="u"),
        nav=nav,
        theme=ThemeConfig(),
        authors_file=".authors.yml",
        content_types={
            f"type{position}": ContentTypeConfig(name=f"type{position}", path=path)
            for position, path in enumerate(content_type_paths)
        },
        taxonomies={},
        exclude_patterns=[],
        markdown_extensions=[],
        plugins=[],
        extra_css=[],
        extra_js=[],
        ai=AIConfig(),
        dev_server=DevServerConfig(),
        config_dir=config_dir,
    )


def test_explicit_nav_from_config() -> None:
    """An explicit nav config builds NavItems with title/URL from the listed pages."""
    pages = [
        _page("index.md", "Home", "/"),
        _page("blog/index.md", "Blog", "/blog/"),
        _page("about.md", "About", "/about/"),
    ]
    nav_config: list[dict[str, object]] = [
        {"Home": "index.md"},
        {"Blog": "blog/"},
        {"About": "about.md"},
    ]
    nav = build_navigation(_config(nav=nav_config), pages)
    assert [item.title for item in nav.items] == ["Home", "Blog", "About"]
    assert nav.items[0].url == "/"
    assert nav.items[1].url == "/blog/"


def test_explicit_nav_nested() -> None:
    """Nested ``children`` lists in nav config produce nested NavItems."""
    pages = [
        _page("docs/intro.md", "Intro", "/docs/intro/"),
        _page("docs/guide.md", "Guide", "/docs/guide/"),
    ]
    nav_config: list[dict[str, object]] = [
        {"Docs": [{"Intro": "docs/intro.md"}, {"Guide": "docs/guide.md"}]},
    ]
    nav = build_navigation(_config(nav=nav_config), pages)
    assert len(nav.items) == 1
    docs = nav.items[0]
    assert docs.title == "Docs"
    assert docs.is_section is True
    assert len(docs.children) == 2
    assert [child.title for child in docs.children] == ["Intro", "Guide"]


def test_auto_generate_nav() -> None:
    """Without a nav config, top-level pages and directories become nav items."""
    pages = [
        _page("index.md", "Home", "/"),
        _page("about.md", "About", "/about/"),
        _page("blog/index.md", "Blog", "/blog/"),
        _page("blog/posts/first.md", "First", "/blog/posts/first/"),
    ]
    nav = build_navigation(_config(), pages)
    titles = [item.title for item in nav.items]
    assert "Home" in titles
    assert "About" in titles
    assert "Blog" in titles


def test_auto_nav_alphabetical() -> None:
    """Auto-generated items appear in alphabetical order by title."""
    pages = [
        _page("zebra.md", "Zebra", "/zebra/"),
        _page("apple.md", "Apple", "/apple/"),
        _page("mango.md", "Mango", "/mango/"),
    ]
    nav = build_navigation(_config(), pages)
    titles = [item.title for item in nav.items]
    assert titles == sorted(titles)


def test_auto_nav_directory_names_as_sections() -> None:
    """A directory without an ``index.md`` still becomes a title-cased section."""
    pages = [
        _page("blog/posts/first.md", "First", "/blog/posts/first/"),
    ]
    nav = build_navigation(_config(), pages)
    titles = [item.title for item in nav.items]
    assert "Blog" in titles


def test_auto_nav_uses_page_title() -> None:
    """Auto-generated nav titles come from front matter, not filenames."""
    pages = [
        _page("about-us.md", "About Our Company", "/about-us/"),
    ]
    nav = build_navigation(_config(), pages)
    assert nav.items[0].title == "About Our Company"


def test_prev_next_linking() -> None:
    """``link_pages`` walks ``pages_flat`` and wires previous/next on each Page."""
    pages = [
        _page("a.md", "A", "/a/"),
        _page("b.md", "B", "/b/"),
        _page("c.md", "C", "/c/"),
    ]
    nav = Navigation(
        items=[
            NavItem(title="A", url="/a/", page=pages[0]),
            NavItem(title="B", url="/b/", page=pages[1]),
            NavItem(title="C", url="/c/", page=pages[2]),
        ],
        pages_flat=pages,
    )
    link_pages(nav)
    assert pages[0].next is pages[1]
    assert pages[1].previous is pages[0]
    assert pages[1].next is pages[2]


def test_prev_next_none_at_edges() -> None:
    """The first page's ``previous`` and the last page's ``next`` are ``None``."""
    pages = [_page("a.md", "A", "/a/"), _page("b.md", "B", "/b/")]
    nav = Navigation(
        items=[
            NavItem(title="A", url="/a/", page=pages[0]),
            NavItem(title="B", url="/b/", page=pages[1]),
        ],
        pages_flat=pages,
    )
    link_pages(nav)
    assert pages[0].previous is None
    assert pages[1].next is None


def test_pages_not_in_nav_no_prev_next() -> None:
    """Pages absent from ``pages_flat`` keep ``previous``/``next`` as ``None``."""
    in_nav = _page("a.md", "A", "/a/")
    outside = _page("hidden.md", "Hidden", "/hidden/")
    nav = Navigation(
        items=[NavItem(title="A", url="/a/", page=in_nav)],
        pages_flat=[in_nav],
    )
    link_pages(nav)
    assert outside.previous is None
    assert outside.next is None


def test_section_index_url_points_at_the_sections_index_page() -> None:
    """A section whose children include an ``index.md`` exposes that page's URL."""
    pages = [
        _page("concepts/index.md", "Overview", "/concepts/"),
        _page("concepts/urls.md", "URLs", "/concepts/urls/"),
    ]
    nav_config: list[dict[str, object]] = [
        {"Concepts": [{"Overview": "concepts/index.md"}, {"URLs": "concepts/urls.md"}]},
    ]
    nav = build_navigation(_config(nav=nav_config), pages)
    assert nav.items[0].index_url == "/concepts/"


def test_section_index_url_is_none_without_an_index_page() -> None:
    """A section with no ``index.md`` child has no index URL, and a plain page has none."""
    pages = [
        _page("docs/intro.md", "Intro", "/docs/intro/"),
        _page("about.md", "About", "/about/"),
    ]
    nav_config: list[dict[str, object]] = [
        {"Docs": [{"Intro": "docs/intro.md"}]},
        {"About": "about.md"},
    ]
    nav = build_navigation(_config(nav=nav_config), pages)
    assert [item.index_url for item in nav.items] == [None, None]


def _concepts_pages() -> list[Page]:
    return [
        _page("concepts/index.md", "Overview", "/concepts/"),
        _page("concepts/urls.md", "URLs", "/concepts/urls/"),
        _page("concepts/front-matter.md", "front matter", "/concepts/front-matter/"),
        _page("concepts/advanced/tuning.md", "Tuning", "/concepts/advanced/tuning/"),
        _page("concepts/advanced/index.md", "Advanced", "/concepts/advanced/"),
        _page("about.md", "About", "/about/"),
    ]


def test_directory_target_expands_into_a_section_with_children() -> None:
    """A ``dir/`` nav target becomes a section holding the pages in that directory."""
    nav = build_navigation(_config(nav=[{"Concepts": "concepts/"}]), _concepts_pages())
    concepts = nav.items[0]
    assert concepts.is_section
    assert concepts.index_url == "/concepts/"
    assert concepts.url == "/concepts/"
    assert [child.title for child in concepts.children] == [
        "Overview",
        "Advanced",
        "front matter",
        "URLs",
    ]


def test_directory_target_nests_subdirectories_as_sections() -> None:
    """A subdirectory becomes a nested section with its own index_url and children."""
    nav = build_navigation(_config(nav=[{"Concepts": "concepts/"}]), _concepts_pages())
    advanced = next(child for child in nav.items[0].children if child.title == "Advanced")
    assert advanced.is_section
    assert advanced.index_url == "/concepts/advanced/"
    assert [child.title for child in advanced.children] == ["Advanced", "Tuning"]


def test_directory_target_children_order_is_deterministic() -> None:
    """Input page order does not change the expanded children order."""
    pages = _concepts_pages()
    forward = build_navigation(_config(nav=[{"Concepts": "concepts/"}]), pages)
    backward = build_navigation(_config(nav=[{"Concepts": "concepts/"}]), pages[::-1])
    assert [c.title for c in forward.items[0].children] == [
        c.title for c in backward.items[0].children
    ]
    assert [p.title for p in forward.pages_flat] == [p.title for p in backward.pages_flat]


def test_directory_target_flattens_index_first_then_children() -> None:
    """Prev/next order walks the section index, then its children."""
    nav = build_navigation(_config(nav=[{"Concepts": "concepts/"}]), _concepts_pages())
    assert [page.title for page in nav.pages_flat] == [
        "Overview",
        "Advanced",
        "Tuning",
        "front matter",
        "URLs",
    ]


def test_directory_without_index_has_no_index_url() -> None:
    """A directory with no index.md expands but carries no index_url or url."""
    pages = [_page("docs/a.md", "A", "/docs/a/")]
    nav = build_navigation(_config(nav=[{"Docs": "docs/"}]), pages)
    assert nav.items[0].index_url is None
    assert nav.items[0].url is None
    assert [child.title for child in nav.items[0].children] == ["A"]


def test_content_type_directory_target_stays_a_listing_link() -> None:
    """A content-type directory is a link to its generated listing, not a tree."""
    pages = [
        _page("guides/index.md", "Guides", "/guides/"),
        _page("guides/posts/one.md", "One", "/guides/posts/one/"),
    ]
    config = _config(nav=[{"Posts": "guides/posts/"}], content_type_paths=("guides/posts",))
    item = build_navigation(config, pages).items[0]
    assert item.children == []
    assert item.url == "/guides/posts/"


def test_directory_containing_a_content_type_stays_a_listing_link() -> None:
    """A parent of a content-type directory is not expanded either."""
    pages = [
        _page("guides/index.md", "Guides", "/guides/"),
        _page("guides/posts/one.md", "One", "/guides/posts/one/"),
    ]
    config = _config(nav=[{"Guides": "guides/"}], content_type_paths=("guides/posts",))
    item = build_navigation(config, pages).items[0]
    assert item.children == []
    assert item.url == "/guides/"


def test_auto_nav_sections_carry_children() -> None:
    """Auto-generated top-level sections expand their directory like explicit nav."""
    nav = build_navigation(_config(), _concepts_pages())
    concepts = next(item for item in nav.items if item.title == "Concepts")
    assert concepts.is_section
    assert concepts.index_url == "/concepts/"
    assert [child.title for child in concepts.children][0] == "Overview"
    assert "Advanced" in [child.title for child in concepts.children]


def _write_content(root: Path, *sources: str) -> None:
    """Create an empty Markdown file under ``root/content`` for each source path."""
    for source in sources:
        path = root / "content" / source
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()


@pytest.mark.parametrize(
    "nav",
    [
        [{"Guide": "guide/instal.md"}],
        [{"Docs": [{"Guide": "guide/instal.md"}]}],
        [{"Docs": [{"Deep": [{"Guide": "guide/instal.md"}]}]}],
    ],
    ids=["top", "section", "nested-section"],
)
def test_missing_markdown_target_is_a_config_error(
    tmp_path: Path, nav: list[dict[str, object]]
) -> None:
    """A ``.md`` target with no file names its entry and the closest file, at any depth."""
    _write_content(tmp_path, "guide/install.md", "about.md")
    pages = [_page("guide/install.md", "Install", "/guide/install/")]
    with pytest.raises(ConfigError) as excinfo:
        build_navigation(_config(nav=nav, config_dir=tmp_path), pages)
    error = excinfo.value
    assert error.key_path == "nav"
    assert "'Guide'" in error.message
    assert "'guide/instal.md'" in error.message
    assert error.hint == "did you mean 'guide/install.md'?"


@pytest.mark.parametrize("target", ["./about.md", "/about.md", "guide/../about.md", "About.md"])
def test_target_spelled_unlike_its_content_path_suggests_the_path(
    tmp_path: Path, target: str
) -> None:
    """Only the path under ``content/`` names a page; another spelling gets that path as a fix."""
    _write_content(tmp_path, "about.md", "guide/install.md")
    pages = [_page("about.md", "About", "/about/")]
    with pytest.raises(ConfigError) as excinfo:
        build_navigation(_config(nav=[{"About": target}], config_dir=tmp_path), pages)
    assert excinfo.value.hint == "did you mean 'about.md'?"


def test_missing_target_unlike_any_file_says_what_a_target_is(tmp_path: Path) -> None:
    """With no close file, the hint says what to point the entry at."""
    _write_content(tmp_path, "about.md")
    with pytest.raises(ConfigError) as excinfo:
        build_navigation(_config(nav=[{"X": "zzzzzzzzzz/qqqq.md"}], config_dir=tmp_path), [])
    assert "content/" in str(excinfo.value.hint)


def test_target_not_in_the_build_is_dropped_with_one_warning(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A file with no page in the build (a draft, an excluded file) leaves its entry out."""
    _write_content(tmp_path, "index.md", "secret.md", "guide/wip.md")
    nav: list[dict[str, object]] = [
        {"Home": "index.md"},
        {"Secret": "secret.md"},
        {"Guide": [{"Start": "index.md"}, {"WIP": "guide/wip.md"}]},
    ]
    with caplog.at_level(logging.WARNING, logger="bartleby"):
        built = build_navigation(
            _config(nav=nav, config_dir=tmp_path), [_page("index.md", "Home", "/")]
        )
    assert [item.title for item in built.items] == ["Home", "Guide"]
    assert [child.title for child in built.items[1].children] == ["Start"]
    messages = [record.getMessage() for record in caplog.records]
    assert len(messages) == 2
    assert "'Secret'" in messages[0]
    assert "secret.md" in messages[0]
    assert "'WIP'" in messages[1]


def test_entry_that_is_not_a_mapping_is_skipped_with_a_warning(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A bare ``- index.md`` has no title; the warning shows the shape to write."""
    nav = yaml.safe_load("[index.md, {Section: [index.md, {Home: index.md}]}, {Home: index.md}]")
    with caplog.at_level(logging.WARNING, logger="bartleby"):
        built = build_navigation(_config(nav=nav), [_page("index.md", "Home", "/")])
    assert [item.title for item in built.items] == ["Section", "Home"]
    assert [child.title for child in built.items[0].children] == ["Home"]
    messages = [record.getMessage() for record in caplog.records]
    assert len(messages) == 2
    assert all("'index.md'" in message for message in messages)


@pytest.mark.parametrize(
    "target",
    ["https://example.org/x", "https://example.org/docs/", "mailto:me@example.org"],
)
def test_target_with_a_url_scheme_is_an_external_link(target: str) -> None:
    """A URL passes through exactly as written, and the item says it is external."""
    item = build_navigation(_config(nav=[{"Source": target}]), []).items[0]
    assert item.url == target
    assert item.external is True
    assert item.children == []


def test_url_ending_in_md_is_external_and_never_a_missing_file(tmp_path: Path) -> None:
    """The scheme decides, so a remote README is a link and not a content file."""
    url = "https://example.org/README.md"
    config = _config(nav=[{"Readme": url}], config_dir=tmp_path)
    assert build_navigation(config, []).items[0].url == url


def test_malformed_url_target_is_a_config_error() -> None:
    """A URL that cannot be parsed names its entry instead of raising ``ValueError``."""
    with pytest.raises(ConfigError) as excinfo:
        build_navigation(_config(nav=[{"Source": "https://[example.org"}]), [])
    assert excinfo.value.key_path == "nav"
    assert "'Source'" in excinfo.value.message
    assert excinfo.value.hint is not None


def test_internal_targets_are_not_external() -> None:
    """Pages, listings, directories, and sections all report ``external`` as false."""
    config = _config(
        nav=[
            {"About": "about.md"},
            {"Concepts": "concepts/"},
            {"Posts": "posts/"},
            {"More": [{"About": "about.md"}]},
        ],
        content_type_paths=("posts",),
    )
    nav = build_navigation(config, _concepts_pages())
    assert [item.external for item in nav.items] == [False] * 4


def test_external_item_is_outside_the_previous_and_next_chain() -> None:
    """Pages on either side of an external link are each other's neighbors."""
    pages = [_page("a.md", "A", "/a/"), _page("b.md", "B", "/b/")]
    nav = build_navigation(
        _config(nav=[{"A": "a.md"}, {"Source": "https://example.org/x"}, {"B": "b.md"}]), pages
    )
    link_pages(nav)
    assert nav.pages_flat == pages
    assert pages[0].next is pages[1]
    assert pages[1].previous is pages[0]


def _intro_site(root: Path, *, nav: str = "", path: str = "blog/posts", post: bool = True) -> Path:
    """Write a site whose ``blog`` listing has an intro file; return its config path."""
    config = (
        "site: {title: T, url: https://example.com}\n"
        f"content_types: {{blog: {{path: {path}}}}}\n{nav}"
    )
    (root / "bartleby.yml").write_text(config, encoding="utf-8")
    sources = ["index.md", "blog/index.md"] + ([f"{path}/a.md"] if post else [])
    _write_content(root, *sources)
    return root / "bartleby.yml"


@pytest.mark.parametrize("path", ["blog/posts", "articles"])
def test_directory_target_with_an_intro_file_links_the_listing(tmp_path: Path, path: str) -> None:
    """``blog/`` opens ``/blog/`` wherever the type keeps its pages."""
    config_path = _intro_site(tmp_path, nav="nav: [{Blog: blog/}]\n", path=path)
    (item,) = render_content(config_path).nav.items
    assert (item.title, item.url) == ("Blog", "/blog/")


def test_intro_file_target_is_dropped_with_a_warning_naming_the_directory(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """``blog/index.md`` is not a page, and the warning says to write ``blog/``."""
    config_path = _intro_site(tmp_path, nav="nav: [{Home: index.md}, {Blog: blog/index.md}]\n")
    assert [item.title for item in render_content(config_path).nav.items] == ["Home"]
    assert caplog.messages == [
        "nav entry 'Blog' is left out: content/blog/index.md is the intro of the /blog/ "
        "listing, not a page; write the target as 'blog/'"
    ]


@pytest.mark.parametrize("path", ["blog/posts", "articles"])
def test_auto_nav_keeps_a_listing_that_has_only_an_intro(tmp_path: Path, path: str) -> None:
    """A listing with an intro is in the automatic nav before its first post is published."""
    nav = render_content(_intro_site(tmp_path, path=path, post=False)).nav
    assert "/blog/" in [item.url for item in nav.items]


@pytest.mark.parametrize("nav", ["nav: [{Docs: docs/}]\n", ""], ids=["directory", "automatic"])
def test_listing_of_a_type_named_with_a_slash_stays_in_its_section(
    tmp_path: Path, nav: str
) -> None:
    """A ``docs/blog`` listing with an intro is the Blog entry inside the Docs section."""
    (tmp_path / "bartleby.yml").write_text(
        "site: {title: T, url: https://example.com}\n"
        f"content_types: {{docs/blog: {{path: articles}}}}\n{nav}",
        encoding="utf-8",
    )
    _write_content(tmp_path, "docs/blog/index.md", "docs/setup.md", "articles/a.md")
    items = render_content(tmp_path / "bartleby.yml").nav.items
    (docs,) = [item for item in items if item.title.startswith("Docs")]
    assert [(child.title, child.url) for child in docs.children] == [
        ("Blog", "/docs/blog/"),
        ("setup", "/docs/setup/"),
    ]


def _hidden(source: str, title: str, output_url: str) -> Page:
    page = _page(source, title, output_url)
    page.hidden = True
    return page


def test_automatic_nav_leaves_out_hidden_pages() -> None:
    """A hidden page gets no entry, and a directory holding only one gets no section."""
    pages = [
        _page("index.md", "Home", "/"),
        _hidden("secret.md", "Secret", "/secret/"),
        _page("guide/start.md", "Start", "/guide/start/"),
        _hidden("guide/wip.md", "WIP", "/guide/wip/"),
        _hidden("vault/only.md", "Only", "/vault/only/"),
    ]
    built = build_navigation(_config(), pages)
    assert [item.title for item in built.items] == ["Guide", "Home"]
    assert [child.title for child in built.items[0].children] == ["Start"]
    assert [page.title for page in built.pages_flat] == ["Start", "Home"]


def test_explicit_entry_naming_a_hidden_page_is_left_out_with_one_warning(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The warning names the entry, says the page is hidden, and gives the fix."""
    _write_content(tmp_path, "index.md", "secret.md")
    nav: list[dict[str, object]] = [{"Home": "index.md"}, {"Secret": "secret.md"}]
    pages = [_page("index.md", "Home", "/"), _hidden("secret.md", "Secret", "/secret/")]
    with caplog.at_level(logging.WARNING, logger="bartleby"):
        built = build_navigation(_config(nav=nav, config_dir=tmp_path), pages)
    assert [item.title for item in built.items] == ["Home"]
    assert [record.getMessage() for record in caplog.records] == [
        "nav entry 'Secret' is left out: content/secret.md is hidden; "
        "remove `hidden` from the page or remove the entry"
    ]


def test_directory_target_leaves_out_a_hidden_page(tmp_path: Path) -> None:
    """A ``dir/`` target expands to the directory's pages that are not hidden."""
    pages = [
        _page("guide/start.md", "Start", "/guide/start/"),
        _hidden("guide/wip.md", "WIP", "/guide/wip/"),
    ]
    built = build_navigation(_config(nav=[{"Guide": "guide/"}], config_dir=tmp_path), pages)
    assert [child.title for child in built.items[0].children] == ["Start"]


def test_draft_target_warning_text_is_unchanged(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A target with no page in the build keeps the draft-or-excluded warning."""
    _write_content(tmp_path, "wip.md")
    with caplog.at_level(logging.WARNING, logger="bartleby"):
        build_navigation(_config(nav=[{"WIP": "wip.md"}], config_dir=tmp_path), [])
    assert [record.getMessage() for record in caplog.records] == [
        "nav entry 'WIP' is left out: content/wip.md is not in this build "
        "(it is a draft or excluded); publish the page or remove the entry"
    ]


def test_no_page_links_to_a_hidden_page_as_previous_or_next() -> None:
    """Previous and next follow the nav, so a hidden page is neither and has neither."""
    hidden = _hidden("b.md", "B", "/b/")
    pages = [_page("a.md", "A", "/a/"), hidden, _page("c.md", "C", "/c/")]
    link_pages(build_navigation(_config(), pages))
    assert pages[0].next is pages[2]
    assert pages[2].previous is pages[0]
    assert hidden.previous is None
    assert hidden.next is None
