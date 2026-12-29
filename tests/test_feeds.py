# ABOUTME: Tests for RSS and Atom feed generation.
# Covers feed structure, item ordering, absolute URLs, and per-content-type emission.

from __future__ import annotations

import datetime
import xml.etree.ElementTree as ET
from pathlib import Path

from bartleby.build import build
from bartleby.config import (
    AIConfig,
    BartlebyConfig,
    ContentTypeConfig,
    DevServerConfig,
    FeedConfig,
    PaginationConfig,
    SiteConfig,
    TaxonomyConfig,
    ThemeConfig,
)
from bartleby.content import Page
from bartleby.feeds import (
    compute_aggregate_types,
    feed_links_for_page,
    generate_aggregate_atom,
    generate_aggregate_rss,
    generate_atom,
    generate_feeds,
    generate_rss,
)
from tests.feed_helpers import atom_entries, rss_entries


def _post(
    *,
    source: str,
    title: str,
    date: datetime.date,
    html: str = "<p>body</p>",
    content_type: str = "blog",
) -> Page:
    page = Page(
        source_path=Path(source),
        abs_source_path=Path("/abs") / source,
        title=title,
        date=date,
        content_type_name=content_type,
        description=f"{title} description",
    )
    page.output_url = "/" + source.removesuffix(".md") + "/"
    page.rendered_content = html
    page.excerpt = f"{title} excerpt"
    return page


def _config(*, feeds: list[str] | None = None) -> BartlebyConfig:
    return BartlebyConfig(
        site=SiteConfig(title="Site", url="https://example.com", description="Site desc"),
        nav=None,
        theme=ThemeConfig(),
        authors_file=".authors.yml",
        content_types={
            "blog": ContentTypeConfig(
                name="blog",
                path="blog/posts",
                pagination=PaginationConfig(),
                feeds=feeds if feeds is not None else ["rss", "atom"],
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


def test_rss_valid_xml() -> None:
    """The RSS feed parses cleanly as XML."""
    posts = [_post(source="blog/posts/a.md", title="A", date=datetime.date(2026, 3, 1))]
    xml = generate_rss(posts, "blog", _config().site)
    assert ET.fromstring(xml).tag == "rss"


def test_rss_channel_metadata() -> None:
    """``<channel>`` carries title, link, and description."""
    posts = [_post(source="blog/posts/a.md", title="A", date=datetime.date(2026, 3, 1))]
    xml = generate_rss(posts, "blog", _config().site)
    root = ET.fromstring(xml)
    channel = root.find("channel")
    assert channel is not None
    assert channel.findtext("title")
    assert channel.findtext("link", "").startswith("https://example.com")
    assert channel.findtext("description")


def test_rss_item_fields() -> None:
    """Each ``<item>`` has title, link, description, and pubDate."""
    posts = [_post(source="blog/posts/a.md", title="A", date=datetime.date(2026, 3, 1))]
    xml = generate_rss(posts, "blog", _config().site)
    root = ET.fromstring(xml)
    item = root.find("channel/item")
    assert item is not None
    assert item.findtext("title") == "A"
    assert item.findtext("link", "").startswith("https://example.com")
    assert item.findtext("description")
    assert item.findtext("pubDate")


def test_rss_item_count() -> None:
    """The feed emits one item per post passed in."""
    posts = [
        _post(source=f"blog/posts/p{i}.md", title=f"P{i}", date=datetime.date(2026, 1, i + 1))
        for i in range(3)
    ]
    xml = generate_rss(posts, "blog", _config().site)
    items = ET.fromstring(xml).findall("channel/item")
    assert len(items) == 3


def test_rss_absolute_urls() -> None:
    """Every ``<link>`` in the feed is absolute (uses site.url)."""
    posts = [_post(source="blog/posts/a.md", title="A", date=datetime.date(2026, 3, 1))]
    xml = generate_rss(posts, "blog", _config().site)
    root = ET.fromstring(xml)
    for link in root.iter("link"):
        text = link.text or ""
        assert text.startswith("https://example.com")


def test_atom_valid_xml() -> None:
    """The Atom feed parses cleanly as XML."""
    posts = [_post(source="blog/posts/a.md", title="A", date=datetime.date(2026, 3, 1))]
    xml = generate_atom(posts, "blog", _config().site)
    assert ET.fromstring(xml).tag == "{http://www.w3.org/2005/Atom}feed"


def test_atom_entry_fields() -> None:
    """Each ``<entry>`` carries title, link, summary, and updated."""
    posts = [_post(source="blog/posts/a.md", title="A", date=datetime.date(2026, 3, 1))]
    xml = generate_atom(posts, "blog", _config().site)
    root = ET.fromstring(xml)
    namespace = {"atom": "http://www.w3.org/2005/Atom"}
    entry = root.find("atom:entry", namespace)
    assert entry is not None
    assert entry.findtext("atom:title", "", namespace) == "A"
    assert entry.findtext("atom:summary", "", namespace)
    assert entry.findtext("atom:updated", "", namespace)


def test_atom_feed_updated_is_most_recent_entry_date() -> None:
    """The feed-level ``<updated>`` derives from the newest entry date, not the clock.

    Deriving it from content keeps the feed byte-identical across rebuilds with no
    content change, so reproducible and incremental builds do not treat the feed as
    perpetually modified (the source of the old dry-run flake).
    """
    posts = [
        _post(source="blog/posts/a.md", title="A", date=datetime.date(2026, 3, 1)),
        _post(source="blog/posts/b.md", title="B", date=datetime.date(2026, 5, 15)),
    ]
    namespace = {"atom": "http://www.w3.org/2005/Atom"}
    xml_one = generate_atom(posts, "blog", _config().site)
    xml_two = generate_atom(posts, "blog", _config().site)
    feed_updated = ET.fromstring(xml_one).findtext("atom:updated", "", namespace)
    # Newest entry is 2026-05-15, regardless of input order.
    assert feed_updated == "2026-05-15T00:00:00Z"
    # Deterministic: identical content yields identical feeds across rebuilds.
    assert xml_one == xml_two


def test_feed_only_for_configured_types(tmp_path: Path) -> None:
    """A content type without ``feeds`` configured produces no feed files."""
    posts = [_post(source="blog/posts/a.md", title="A", date=datetime.date(2026, 3, 1))]
    generate_feeds(posts, _config(feeds=[]), tmp_path)
    assert not (tmp_path / "blog" / "feed.xml").exists()
    assert not (tmp_path / "blog" / "atom.xml").exists()


def test_rss_feed_path(tmp_path: Path) -> None:
    """RSS feeds land at ``{content_type}/feed.xml``."""
    posts = [_post(source="blog/posts/a.md", title="A", date=datetime.date(2026, 3, 1))]
    generate_feeds(posts, _config(feeds=["rss"]), tmp_path)
    assert (tmp_path / "blog" / "feed.xml").exists()


def test_atom_feed_path(tmp_path: Path) -> None:
    """Atom feeds land at ``{content_type}/atom.xml``."""
    posts = [_post(source="blog/posts/a.md", title="A", date=datetime.date(2026, 3, 1))]
    generate_feeds(posts, _config(feeds=["atom"]), tmp_path)
    assert (tmp_path / "blog" / "atom.xml").exists()


def test_feed_items_reverse_chronological() -> None:
    """Feed items appear newest-first regardless of input order."""
    older = _post(source="blog/posts/old.md", title="Old", date=datetime.date(2026, 1, 1))
    newer = _post(source="blog/posts/new.md", title="New", date=datetime.date(2026, 5, 1))
    xml = generate_rss([older, newer], "blog", _config().site)
    titles = [item.findtext("title") for item in ET.fromstring(xml).findall("channel/item")]
    assert titles == ["New", "Old"]


def _multi_config(
    *,
    blog_feeds: list[str] | None = None,
    news_feeds: list[str] | None = None,
    feed: FeedConfig | None = None,
) -> BartlebyConfig:
    """A config with a ``blog`` and a ``news`` content type plus a ``site.feed``."""
    return BartlebyConfig(
        site=SiteConfig(
            title="Site",
            url="https://example.com",
            description="Site desc",
            feed=feed if feed is not None else FeedConfig(),
        ),
        nav=None,
        theme=ThemeConfig(),
        authors_file=".authors.yml",
        content_types={
            "blog": ContentTypeConfig(
                name="blog",
                path="blog/posts",
                pagination=PaginationConfig(),
                feeds=blog_feeds if blog_feeds is not None else ["rss", "atom"],
            ),
            "news": ContentTypeConfig(
                name="news",
                path="news/posts",
                pagination=PaginationConfig(),
                feeds=news_feeds if news_feeds is not None else ["rss", "atom"],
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


def _mixed_posts() -> list[Page]:
    """A blog post and a news post on different dates."""
    return [
        _post(
            source="blog/posts/b.md",
            title="Blog post",
            date=datetime.date(2026, 3, 1),
            content_type="blog",
        ),
        _post(
            source="news/posts/n.md",
            title="News post",
            date=datetime.date(2026, 4, 1),
            content_type="news",
        ),
    ]


def test_aggregate_scope_empty_include_covers_all_feed_types() -> None:
    """An empty ``include`` aggregates every content type that has feeds enabled."""
    config = _multi_config(feed=FeedConfig(include=[]))
    assert compute_aggregate_types(config) == ["blog", "news"]


def test_aggregate_scope_empty_include_excludes_feedless_types() -> None:
    """A content type with no feeds of its own stays out of the empty-include aggregate."""
    config = _multi_config(news_feeds=[], feed=FeedConfig(include=[]))
    assert compute_aggregate_types(config) == ["blog"]


def test_aggregate_scope_non_empty_include_restricts() -> None:
    """A non-empty ``include`` restricts the aggregate to exactly those types."""
    config = _multi_config(feed=FeedConfig(include=["news"]))
    assert compute_aggregate_types(config) == ["news"]


def test_aggregate_merges_sorts_and_caps() -> None:
    """Items merge across types, sort date-descending, and truncate to ``limit``."""
    older = _post(
        source="blog/posts/old.md",
        title="Old",
        date=datetime.date(2026, 1, 1),
        content_type="blog",
    )
    middle = _post(
        source="news/posts/mid.md",
        title="Mid",
        date=datetime.date(2026, 2, 1),
        content_type="news",
    )
    newer = _post(
        source="blog/posts/new.md",
        title="New",
        date=datetime.date(2026, 3, 1),
        content_type="blog",
    )
    config = _multi_config(feed=FeedConfig(limit=2))
    xml = generate_aggregate_rss([older, newer, middle], config)
    titles = [item.findtext("title") for item in ET.fromstring(xml).findall("channel/item")]
    assert titles == ["New", "Mid"]


def test_aggregate_item_carries_source_category() -> None:
    """Each aggregate item carries a ``<category>`` naming its source content type."""
    config = _multi_config(feed=FeedConfig())
    xml = generate_aggregate_rss(_mixed_posts(), config)
    root = ET.fromstring(xml)
    by_title = {
        item.findtext("title"): item.findtext("category") for item in root.findall("channel/item")
    }
    assert by_title["Blog post"] == "blog"
    assert by_title["News post"] == "news"


def test_aggregate_atom_item_carries_category() -> None:
    """The Atom aggregate tags each entry with its source content type."""
    config = _multi_config(feed=FeedConfig())
    xml = generate_aggregate_atom(_mixed_posts(), config)
    namespace = {"atom": "http://www.w3.org/2005/Atom"}
    root = ET.fromstring(xml)
    terms: set[str | None] = set()
    for entry in root.findall("atom:entry", namespace):
        category = entry.find("atom:category", namespace)
        assert category is not None
        terms.add(category.get("term"))
    assert terms == {"blog", "news"}


def test_aggregate_feeds_written_at_root(tmp_path: Path) -> None:
    """``/feed.xml`` and ``/atom.xml`` land at the output root per ``formats``."""
    config = _multi_config(feed=FeedConfig(formats=["rss", "atom"]))
    generate_feeds(_mixed_posts(), config, tmp_path)
    assert (tmp_path / "feed.xml").exists()
    assert (tmp_path / "atom.xml").exists()


def test_aggregate_formats_respected(tmp_path: Path) -> None:
    """Only the formats listed in ``site.feed.formats`` are written at the root."""
    config = _multi_config(feed=FeedConfig(formats=["rss"]))
    generate_feeds(_mixed_posts(), config, tmp_path)
    assert (tmp_path / "feed.xml").exists()
    assert not (tmp_path / "atom.xml").exists()


def test_aggregate_disabled_writes_nothing(tmp_path: Path) -> None:
    """``site.feed.enabled: false`` writes no root-level aggregate files."""
    config = _multi_config(feed=FeedConfig(enabled=False))
    generate_feeds(_mixed_posts(), config, tmp_path)
    assert not (tmp_path / "feed.xml").exists()
    assert not (tmp_path / "atom.xml").exists()


def test_aggregate_title_defaults_to_site_title() -> None:
    """The aggregate channel title falls back to ``site.title`` when unset."""
    config = _multi_config(feed=FeedConfig())
    xml = generate_aggregate_rss(_mixed_posts(), config)
    assert ET.fromstring(xml).findtext("channel/title") == "Site"


def test_aggregate_title_override() -> None:
    """An explicit ``site.feed.title`` becomes the aggregate channel title."""
    config = _multi_config(feed=FeedConfig(title="Firehose"))
    xml = generate_aggregate_rss(_mixed_posts(), config)
    assert ET.fromstring(xml).findtext("channel/title") == "Firehose"


def test_feed_links_homepage_advertises_aggregate() -> None:
    """The homepage (no content type) advertises only the aggregate feed."""
    config = _multi_config(feed=FeedConfig(formats=["rss", "atom"]))
    home = _post(source="index.md", title="Home", date=datetime.date(2026, 1, 1))
    home.content_type_name = None
    home.output_url = "/"
    links = feed_links_for_page(home, config)
    hrefs = [link["href"] for link in links]
    assert "/feed.xml" in hrefs
    assert "/atom.xml" in hrefs
    assert not any("/blog/" in href for href in hrefs)


def test_feed_links_content_type_page_advertises_type_feed_first() -> None:
    """A content-type page advertises its type feed first, the aggregate second."""
    config = _multi_config(feed=FeedConfig(formats=["rss"]))
    post = _post(source="blog/posts/a.md", title="A", date=datetime.date(2026, 1, 1))
    links = feed_links_for_page(post, config)
    hrefs = [link["href"] for link in links]
    assert hrefs[0] == "/blog/feed.xml"
    assert "/feed.xml" in hrefs[1:]


def test_feed_links_omitted_when_aggregate_disabled() -> None:
    """A disabled aggregate is not advertised on the homepage."""
    config = _multi_config(feed=FeedConfig(enabled=False))
    home = _post(source="index.md", title="Home", date=datetime.date(2026, 1, 1))
    home.content_type_name = None
    assert feed_links_for_page(home, config) == []


def _three_type_config(*, feed: FeedConfig | None = None) -> BartlebyConfig:
    """``blog`` and ``news`` have feeds, ``notes`` opts out, ``old`` is disabled."""
    config = _multi_config(feed=feed)
    config.content_types["notes"] = ContentTypeConfig(
        name="notes", path="notes/posts", pagination=PaginationConfig(), feeds=[]
    )
    config.content_types["old"] = ContentTypeConfig(
        name="old",
        path="old/posts",
        pagination=PaginationConfig(),
        feeds=["rss", "atom"],
        enabled=False,
    )
    return config


def _three_type_pages() -> list[Page]:
    return [
        _post(source="blog/posts/b.md", title="Blog post", date=datetime.date(2026, 3, 1)),
        _post(
            source="news/posts/n.md",
            title="News post",
            date=datetime.date(2026, 4, 1),
            content_type="news",
        ),
        _post(
            source="notes/posts/o.md",
            title="Note post",
            date=datetime.date(2026, 5, 1),
            content_type="notes",
        ),
        _post(
            source="old/posts/d.md",
            title="Old post",
            date=datetime.date(2026, 6, 1),
            content_type="old",
        ),
    ]


def test_type_feeds_carry_exactly_the_published_posts(tmp_path: Path) -> None:
    """RSS and Atom each hold the two published posts and skip the draft."""
    config = _config()
    draft = _post(source="blog/posts/d.md", title="Draft", date=datetime.date(2026, 3, 3))
    draft.draft = True
    pages = [
        _post(source="blog/posts/a.md", title="First", date=datetime.date(2026, 3, 1)),
        _post(source="blog/posts/b.md", title="Second", date=datetime.date(2026, 3, 2)),
        draft,
    ]
    generate_feeds(pages, config, tmp_path)
    expected = [
        ("Second", "https://example.com/blog/posts/b/"),
        ("First", "https://example.com/blog/posts/a/"),
    ]
    assert rss_entries((tmp_path / "blog" / "feed.xml").read_text(encoding="utf-8")) == expected
    assert atom_entries((tmp_path / "blog" / "atom.xml").read_text(encoding="utf-8")) == expected


def test_type_with_no_published_posts_writes_a_valid_empty_feed(tmp_path: Path) -> None:
    """A missing file would 404 from the alternate link, so the feed is empty but valid."""
    generate_feeds([], _config(), tmp_path)
    assert rss_entries((tmp_path / "blog" / "feed.xml").read_text(encoding="utf-8")) == []
    assert atom_entries((tmp_path / "blog" / "atom.xml").read_text(encoding="utf-8")) == []


def test_combined_feed_merges_feed_enabled_types_only(tmp_path: Path) -> None:
    """Opt-out (empty ``feeds``) and disabled types are absent from both combined feeds."""
    generate_feeds(_three_type_pages(), _three_type_config(), tmp_path)
    expected = [
        ("News post", "https://example.com/news/posts/n/"),
        ("Blog post", "https://example.com/blog/posts/b/"),
    ]
    assert rss_entries((tmp_path / "feed.xml").read_text(encoding="utf-8")) == expected
    assert atom_entries((tmp_path / "atom.xml").read_text(encoding="utf-8")) == expected
    assert not (tmp_path / "notes").exists()
    assert not (tmp_path / "old").exists()


def test_combined_feed_off_keeps_type_feeds(tmp_path: Path) -> None:
    """``site.feed.enabled: false`` removes only the root feeds."""
    config = _three_type_config(feed=FeedConfig(enabled=False))
    generate_feeds(_three_type_pages(), config, tmp_path)
    assert not (tmp_path / "feed.xml").exists()
    assert not (tmp_path / "atom.xml").exists()
    assert rss_entries((tmp_path / "blog" / "feed.xml").read_text(encoding="utf-8")) == [
        ("Blog post", "https://example.com/blog/posts/b/")
    ]
    assert atom_entries((tmp_path / "news" / "atom.xml").read_text(encoding="utf-8")) == [
        ("News post", "https://example.com/news/posts/n/")
    ]


def test_site_with_no_content_types_writes_no_combined_feed(tmp_path: Path) -> None:
    """With no content types there is nothing to merge, so no root feed file is written."""
    config = _config()
    config.content_types.clear()
    generate_feeds([], config, tmp_path)
    assert not (tmp_path / "feed.xml").exists()
    assert not (tmp_path / "atom.xml").exists()


def test_site_with_only_a_feedless_type_writes_no_combined_feed(tmp_path: Path) -> None:
    """A lone type with ``feeds: []`` leaves the combined feed with no source."""
    posts = [_post(source="blog/posts/a.md", title="A", date=datetime.date(2026, 3, 1))]
    generate_feeds(posts, _config(feeds=[]), tmp_path)
    assert not (tmp_path / "feed.xml").exists()
    assert not (tmp_path / "atom.xml").exists()


def test_site_whose_only_feed_type_is_disabled_writes_no_combined_feed(tmp_path: Path) -> None:
    """A disabled type does not count as a feed source."""
    config = _config()
    config.content_types["blog"].enabled = False
    generate_feeds([], config, tmp_path)
    assert not (tmp_path / "feed.xml").exists()
    assert not (tmp_path / "atom.xml").exists()


def test_one_feed_bearing_type_writes_the_combined_feed_unless_switched_off(
    tmp_path: Path,
) -> None:
    """One type with feeds is enough, and ``site.feed.enabled: false`` still removes both files."""
    config = _config()
    generate_feeds([], config, tmp_path / "on")
    assert (tmp_path / "on" / "feed.xml").is_file()
    assert (tmp_path / "on" / "atom.xml").is_file()

    config.site.feed = FeedConfig(enabled=False)
    generate_feeds([], config, tmp_path / "off")
    assert not (tmp_path / "off" / "feed.xml").exists()
    assert not (tmp_path / "off" / "atom.xml").exists()


def test_feed_links_omit_the_combined_feed_when_no_type_has_feeds() -> None:
    """No page head links the combined feed when the build writes none."""
    post = _post(source="blog/posts/a.md", title="A", date=datetime.date(2026, 1, 1))
    assert feed_links_for_page(post, _config(feeds=[])) == []


def test_built_site_feeds_carry_entries_for_enabled_types_only(tmp_path: Path) -> None:
    """Two enabled blog-shaped types and one disabled, built end to end."""
    config_text = (
        "site:\n  title: Sample\n  url: https://example.com\n"
        "content_types:\n"
        "  tutorials:\n    path: tutorials/posts\n    feeds: [rss, atom]\n"
        "  speaking:\n    path: speaking/posts\n    feeds: [rss, atom]\n"
        "  archive:\n    path: archive/posts\n    feeds: [rss, atom]\n    enabled: false\n"
    )
    (tmp_path / "bartleby.yml").write_text(config_text, encoding="utf-8")
    posts = {
        "index.md": ("Home", "2026-01-01"),
        "tutorials/posts/one.md": ("Tutorial One", "2026-03-01"),
        "tutorials/posts/two.md": ("Tutorial Two", "2026-03-02"),
        "speaking/posts/talk.md": ("A Talk", "2026-03-03"),
        "archive/posts/gone.md": ("Gone Post", "2026-03-04"),
    }
    for relative, (title, date) in posts.items():
        path = tmp_path / "content" / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"---\ntitle: {title}\ndate: {date}\n---\n\nBody.\n", encoding="utf-8")

    build(tmp_path / "bartleby.yml")

    site = tmp_path / "site"
    base = "https://example.com"
    tutorials = [
        ("Tutorial Two", f"{base}/tutorials/posts/two/"),
        ("Tutorial One", f"{base}/tutorials/posts/one/"),
    ]
    talk = [("A Talk", f"{base}/speaking/posts/talk/")]
    assert rss_entries((site / "tutorials" / "feed.xml").read_text(encoding="utf-8")) == tutorials
    assert atom_entries((site / "tutorials" / "atom.xml").read_text(encoding="utf-8")) == tutorials
    assert rss_entries((site / "speaking" / "feed.xml").read_text(encoding="utf-8")) == talk
    assert atom_entries((site / "speaking" / "atom.xml").read_text(encoding="utf-8")) == talk
    combined = talk + tutorials
    assert rss_entries((site / "feed.xml").read_text(encoding="utf-8")) == combined
    assert atom_entries((site / "atom.xml").read_text(encoding="utf-8")) == combined
    assert not (site / "archive").exists()


def test_type_and_combined_feeds_leave_out_a_hidden_post(tmp_path: Path) -> None:
    """RSS and Atom, per type and combined, hold the published post and not the hidden one."""
    hidden = _post(source="blog/posts/h.md", title="Hidden", date=datetime.date(2026, 3, 9))
    hidden.hidden = True
    pages = [
        _post(source="blog/posts/a.md", title="First", date=datetime.date(2026, 3, 1)),
        hidden,
    ]
    generate_feeds(pages, _config(), tmp_path)
    expected = [("First", "https://example.com/blog/posts/a/")]
    for feed in sorted(tmp_path.rglob("*.xml")):
        text = feed.read_text(encoding="utf-8")
        entries = rss_entries(text) if "<rss" in text else atom_entries(text)
        assert entries == expected, feed
