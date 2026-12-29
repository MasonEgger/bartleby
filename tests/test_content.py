# ABOUTME: Tests for content discovery, front matter parsing, and file exclusion.
# Covers parse_front_matter, should_exclude, and discover_content end-to-end.

from __future__ import annotations

import datetime
from typing import TYPE_CHECKING

import pytest

from bartleby.config import load_config
from bartleby.content import (
    ColocatedAsset,
    ContentError,
    Page,
    discover_content,
    parse_front_matter,
    should_exclude,
)

if TYPE_CHECKING:
    from pathlib import Path

    from bartleby.config import BartlebyConfig


def test_parse_front_matter_basic() -> None:
    """A document with YAML front matter splits into metadata and body."""
    text = "---\ntitle: Hello\ndraft: false\n---\nBody text here.\n"
    metadata, body = parse_front_matter(text)
    assert metadata == {"title": "Hello", "draft": False}
    assert body.strip() == "Body text here."


def test_parse_front_matter_no_front_matter() -> None:
    """A document without front matter returns an empty dict and full body."""
    text = "Just body, no front matter.\n"
    metadata, body = parse_front_matter(text)
    assert metadata == {}
    assert body == text


def test_parse_front_matter_empty_front_matter() -> None:
    """An empty ``--- / ---`` block returns an empty dict and empty body."""
    text = "---\n---\n"
    metadata, body = parse_front_matter(text)
    assert metadata == {}
    assert body.strip() == ""


def test_parse_front_matter_requires_newline_after_opening_delimiter() -> None:
    """An opening ``---`` not followed by a newline is body text, not front matter.

    A document like ``---draft---`` (a horizontal rule or emphasis run) must not
    be misread as an unterminated front matter block (Design 1).
    """
    text = "---draft outline---\nReal body content.\n"
    metadata, body = parse_front_matter(text)
    assert metadata == {}
    assert body == text


def test_parse_front_matter_non_dict_yaml_raises() -> None:
    """Front matter whose YAML is a non-mapping raises a clear error (Design 2).

    A scalar or list between the delimiters is almost always an authoring
    mistake; swallowing it silently hides the bug.
    """
    text = "---\n- just\n- a\n- list\n---\nBody.\n"
    with pytest.raises(ContentError, match="front matter"):
        parse_front_matter(text)


def test_discover_content_finds_markdown_files(
    sample_site_path: Path, sample_config: BartlebyConfig
) -> None:
    """All markdown files under content/ are discovered as Page objects."""
    pages, _ = discover_content(sample_config, sample_site_path / "content")
    source_paths = {str(page.source_path) for page in pages}
    assert "index.md" in source_paths
    assert "about.md" in source_paths
    assert "blog/index.md" not in source_paths  # the /blog/ listing's intro, not a page
    assert "blog/posts/first-post.md" in source_paths
    assert "blog/posts/second-post.md" in source_paths


def test_discover_content_associates_content_type(
    sample_site_path: Path, sample_config: BartlebyConfig
) -> None:
    """Pages under a content type's path get ``content_type_name`` set."""
    pages, _ = discover_content(sample_config, sample_site_path / "content")
    by_source = {str(page.source_path): page for page in pages}
    assert by_source["blog/posts/first-post.md"].content_type_name == "blog"
    assert by_source["about.md"].content_type_name is None
    assert by_source["index.md"].content_type_name is None


def test_discover_content_excludes_patterns(
    sample_site_path: Path, sample_config: BartlebyConfig
) -> None:
    """Files matching ``exclude_patterns`` are skipped entirely."""
    pages, _ = discover_content(sample_config, sample_site_path / "content")
    source_paths = {str(page.source_path) for page in pages}
    assert "_drafts/wip.md" not in source_paths


def test_discover_content_identifies_colocated_assets(
    sample_site_path: Path, sample_config: BartlebyConfig
) -> None:
    """Non-markdown files are returned as :class:`ColocatedAsset` objects."""
    pages, assets = discover_content(sample_config, sample_site_path / "content")
    asset_sources = {str(asset.source_path) for asset in assets}
    page_sources = {str(page.source_path) for page in pages}
    assert "blog/posts/media/diagram.png" in asset_sources
    assert "blog/posts/media/diagram.png" not in page_sources


def test_discover_drafts_found_but_marked(
    sample_site_path: Path, sample_config: BartlebyConfig
) -> None:
    """Drafts are discovered but flagged via ``Page.draft``."""
    pages, _ = discover_content(sample_config, sample_site_path / "content")
    drafts = [page for page in pages if str(page.source_path) == "blog/posts/draft-post.md"]
    assert len(drafts) == 1
    assert drafts[0].draft is True


def test_page_fields_from_front_matter(
    sample_site_path: Path, sample_config: BartlebyConfig
) -> None:
    """Standard front matter fields map onto the :class:`Page` dataclass."""
    pages, _ = discover_content(sample_config, sample_site_path / "content")
    first = next(page for page in pages if str(page.source_path) == "blog/posts/first-post.md")
    assert first.title == "First Post"
    assert first.description == "The first sample blog post"
    assert first.date == datetime.date(2026, 3, 1)
    assert first.draft is False
    assert first.author_keys == ["mason"]
    assert first.taxonomy_values["tags"] == ["python", "temporal"]
    assert first.taxonomy_values["categories"] == ["devops"]


def test_should_exclude_matches_patterns() -> None:
    """``should_exclude`` matches each documented default pattern."""
    patterns = ["_drafts/**", "_*.md", ".git/**"]
    assert should_exclude("_drafts/wip.md", patterns) is True
    assert should_exclude("_secret.md", patterns) is True
    assert should_exclude(".git/config", patterns) is True


def test_should_exclude_no_match() -> None:
    """Regular content paths are not excluded by the defaults."""
    patterns = ["_drafts/**", "_*.md", ".git/**"]
    assert should_exclude("blog/posts/good.md", patterns) is False
    assert should_exclude("about.md", patterns) is False


def test_discover_content_returns_colocated_assets_list(
    sample_site_path: Path, sample_config: BartlebyConfig
) -> None:
    """``discover_content`` always returns both pages and an assets list."""
    pages, assets = discover_content(sample_config, sample_site_path / "content")
    assert isinstance(pages, list)
    assert isinstance(assets, list)
    assert all(isinstance(page, Page) for page in pages)
    assert all(isinstance(asset, ColocatedAsset) for asset in assets)


def test_invalid_front_matter_yaml_is_a_content_error_naming_the_file(tmp_path: Path) -> None:
    """A YAML syntax error in front matter becomes a ContentError naming the file."""
    from bartleby.config import load_config
    from bartleby.content import ContentError, discover_content

    (tmp_path / "bartleby.yml").write_text(
        "site:\n  title: S\n  url: https://example.com\n", encoding="utf-8"
    )
    content_dir = tmp_path / "content"
    content_dir.mkdir()
    (content_dir / "broken.md").write_text(
        "---\ntitle: [unclosed\n---\n\nBody\n", encoding="utf-8"
    )
    with pytest.raises(ContentError) as excinfo:
        discover_content(load_config(tmp_path / "bartleby.yml"), content_dir)
    assert excinfo.value.source_path == "broken.md"
    assert "fix:" in str(excinfo.value)


def _custom_metadata(tmp_path: Path, front_matter: str) -> dict[str, object]:
    """Discover one page with this front matter and return its custom metadata."""
    (tmp_path / "bartleby.yml").write_text(
        "site:\n  title: T\n  url: https://example.com\n", encoding="utf-8"
    )
    content = tmp_path / "content"
    content.mkdir()
    (content / "page.md").write_text(f"---\n{front_matter}\n---\n\nBody.\n", encoding="utf-8")
    pages, _assets = discover_content(load_config(tmp_path / "bartleby.yml"), content)
    return pages[0].custom_metadata


@pytest.mark.parametrize(
    ("front_matter", "expected"),
    [
        ("version: 1.2", {"version": 1.2}),
        (
            'links: {repo: "https://x", docs: "https://y"}',
            {"links": {"repo": "https://x", "docs": "https://y"}},
        ),
        ("sizes: {1: small, 2.5: large}", {"sizes": {"1": "small", "2.5": "large"}}),
        (
            "build: {made: 2026-01-02, by: {name: Ada, score: 0.5}, tags: [1, a]}",
            {
                "build": {
                    "made": datetime.date(2026, 1, 2),
                    "by": {"name": "Ada", "score": 0.5},
                    "tags": ["1", "a"],
                }
            },
        ),
        ("letters: !!set {b, a}", {"letters": ["a", "b"]}),
    ],
    ids=["float", "mapping", "mapping-keys", "nested", "set"],
)
def test_custom_metadata_keeps_the_yaml_value(
    tmp_path: Path, front_matter: str, expected: dict[str, object]
) -> None:
    """A float and a mapping reach the page, with mapping keys as strings at any depth."""
    assert _custom_metadata(tmp_path, front_matter) == expected


@pytest.mark.parametrize("front_matter", ["subtitle: null", "subtitle:"])
def test_null_custom_metadata_reads_as_an_absent_key(tmp_path: Path, front_matter: str) -> None:
    """A null value, written out or left bare, puts no key on the page."""
    assert _custom_metadata(tmp_path, front_matter) == {}


def test_null_inside_a_mapping_reads_as_an_absent_key(tmp_path: Path) -> None:
    """The null rule holds inside a mapping too."""
    assert _custom_metadata(tmp_path, "links: {repo: a, docs: null}") == {"links": {"repo": "a"}}


@pytest.mark.parametrize(
    "value",
    ["2026-03-01", "2026-03-01 10:30:00", '"2026-03-01"'],
    ids=["yaml-date", "yaml-datetime", "iso-string"],
)
def test_usable_dates_reach_the_page(tmp_path: Path, value: str) -> None:
    """A YAML date, a YAML datetime, and an ISO string give the same ``page.date``."""
    (tmp_path / "bartleby.yml").write_text(
        "site:\n  title: T\n  url: https://example.com\n", encoding="utf-8"
    )
    content = tmp_path / "content"
    content.mkdir()
    (content / "page.md").write_text(f"---\ndate: {value}\n---\n", encoding="utf-8")
    pages, _assets = discover_content(load_config(tmp_path / "bartleby.yml"), content)
    assert pages[0].date == datetime.date(2026, 3, 1)
    assert pages[0].rejected_fields == {}


def _only_page(tmp_path: Path, front_matter: str) -> Page:
    """Discover one page with this front matter and return it."""
    (tmp_path / "bartleby.yml").write_text(
        "site:\n  title: T\n  url: https://example.com\n", encoding="utf-8"
    )
    content = tmp_path / "content"
    content.mkdir()
    (content / "page.md").write_text(f"---\n{front_matter}\n---\n\nBody.\n", encoding="utf-8")
    pages, _assets = discover_content(load_config(tmp_path / "bartleby.yml"), content)
    return pages[0]


def test_hidden_true_marks_the_page_and_is_not_custom_metadata(tmp_path: Path) -> None:
    """``hidden`` is a standard field, so it never lands in ``custom_metadata``."""
    page = _only_page(tmp_path, "hidden: true")
    assert page.hidden is True
    assert "hidden" not in page.custom_metadata


@pytest.mark.parametrize(
    "front_matter",
    ["title: P", "hidden: false", "hidden: null", "hidden:"],
    ids=["absent", "false", "null", "bare"],
)
def test_page_without_a_true_hidden_is_not_hidden(tmp_path: Path, front_matter: str) -> None:
    """No key, ``false``, and a null all leave the page unhidden and record nothing."""
    page = _only_page(tmp_path, front_matter)
    assert page.hidden is False
    assert page.rejected_fields == {}


def test_quoted_hidden_is_rejected(tmp_path: Path) -> None:
    """A string ``hidden`` keeps the default and is kept for metadata validation."""
    page = _only_page(tmp_path, 'hidden: "true"')
    assert page.hidden is False
    assert page.rejected_fields == {"hidden": "true"}
