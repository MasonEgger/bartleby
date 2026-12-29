# ABOUTME: Tests for static file copying and co-located asset handling.
# Covers static/ tree, co-located asset URL following, and missing-static edge case.

from __future__ import annotations

from pathlib import Path

import pytest

from bartleby.assets import (
    AssetCollisionError,
    copy_colocated_assets,
    copy_static_files,
    copy_theme_static,
)
from bartleby.build import BuildError, build
from bartleby.content import ColocatedAsset, Page


def test_copy_static_to_root(tmp_path: Path) -> None:
    """A file at ``static/logo.png`` is copied to ``site/logo.png``."""
    static = tmp_path / "static"
    static.mkdir()
    (static / "logo.png").write_bytes(b"stub-png")
    output = tmp_path / "site"
    output.mkdir()
    copy_static_files(static, output)
    assert (output / "logo.png").read_bytes() == b"stub-png"


def test_copy_static_preserves_subdirs(tmp_path: Path) -> None:
    """Subdirectories under ``static/`` are preserved verbatim."""
    static = tmp_path / "static"
    (static / "css").mkdir(parents=True)
    (static / "css" / "custom.css").write_text("body{}")
    output = tmp_path / "site"
    output.mkdir()
    copy_static_files(static, output)
    assert (output / "css" / "custom.css").read_text() == "body{}"


def test_colocated_asset_path_based(tmp_path: Path) -> None:
    """When the associated page's URL matches its source, the asset stays in place."""
    content_dir = tmp_path / "content"
    (content_dir / "blog" / "posts").mkdir(parents=True)
    asset_src = content_dir / "blog" / "posts" / "diagram.png"
    asset_src.write_bytes(b"png-bytes")

    page = Page(
        source_path=Path("blog/posts/my-post.md"),
        abs_source_path=content_dir / "blog/posts/my-post.md",
        title="My Post",
    )
    page.output_url = "/blog/posts/my-post/"
    asset = ColocatedAsset(
        source_path=Path("blog/posts/diagram.png"),
        abs_source_path=asset_src,
    )
    output = tmp_path / "site"
    output.mkdir()

    copy_colocated_assets([asset], [page], content_dir, output)
    assert (output / "blog" / "posts" / "my-post" / "diagram.png").read_bytes() == b"png-bytes"


def test_colocated_asset_follows_url_format(tmp_path: Path) -> None:
    """When a content type's url_format relocates the page, the asset follows."""
    content_dir = tmp_path / "content"
    (content_dir / "blog" / "posts").mkdir(parents=True)
    asset_src = content_dir / "blog" / "posts" / "diagram.png"
    asset_src.write_bytes(b"png")

    page = Page(
        source_path=Path("blog/posts/my-post.md"),
        abs_source_path=content_dir / "blog/posts/my-post.md",
        title="My Post",
    )
    page.output_url = "/blog/2026/03/01/my-post/"
    asset = ColocatedAsset(
        source_path=Path("blog/posts/diagram.png"),
        abs_source_path=asset_src,
    )
    output = tmp_path / "site"
    output.mkdir()

    copy_colocated_assets([asset], [page], content_dir, output)
    assert (output / "blog" / "2026" / "03" / "01" / "my-post" / "diagram.png").exists()


def test_binary_files_copied_unchanged(tmp_path: Path) -> None:
    """Binary file contents are preserved byte-for-byte across the copy."""
    static = tmp_path / "static"
    static.mkdir()
    payload = bytes(range(256))
    (static / "blob.bin").write_bytes(payload)
    output = tmp_path / "site"
    output.mkdir()
    copy_static_files(static, output)
    assert (output / "blob.bin").read_bytes() == payload


def test_empty_static_dir_ok(tmp_path: Path) -> None:
    """A missing ``static/`` directory is not an error."""
    output = tmp_path / "site"
    output.mkdir()
    copy_static_files(tmp_path / "missing", output)
    assert list(output.iterdir()) == []


def test_two_pages_sharing_directory_with_asset_raises(tmp_path: Path) -> None:
    """Two published pages sharing a directory that holds an asset are a build error.

    The error must name the shared directory and both pages so the user can
    restructure into one bundle directory per page.
    """
    content_dir = tmp_path / "content"
    (content_dir / "blog" / "shared").mkdir(parents=True)
    asset_src = content_dir / "blog" / "shared" / "diagram.png"
    asset_src.write_bytes(b"png-bytes")

    page_a = Page(
        source_path=Path("blog/shared/page-a.md"),
        abs_source_path=content_dir / "blog/shared/page-a.md",
        title="Page A",
    )
    page_a.output_url = "/blog/shared/page-a/"
    page_b = Page(
        source_path=Path("blog/shared/page-b.md"),
        abs_source_path=content_dir / "blog/shared/page-b.md",
        title="Page B",
    )
    page_b.output_url = "/blog/shared/page-b/"
    asset = ColocatedAsset(
        source_path=Path("blog/shared/diagram.png"),
        abs_source_path=asset_src,
    )
    output = tmp_path / "site"
    output.mkdir()

    with pytest.raises(AssetCollisionError) as excinfo:
        copy_colocated_assets([asset], [page_a, page_b], content_dir, output)

    message = str(excinfo.value)
    assert "blog/shared" in message
    assert "blog/shared/page-a.md" in message
    assert "blog/shared/page-b.md" in message


def test_two_pages_sharing_directory_without_asset_is_legal(tmp_path: Path) -> None:
    """Two pages in one directory with no co-located assets build fine.

    Nothing needs an association when there is no asset to mis-route.
    """
    content_dir = tmp_path / "content"
    (content_dir / "blog" / "shared").mkdir(parents=True)
    page_a = Page(
        source_path=Path("blog/shared/page-a.md"),
        abs_source_path=content_dir / "blog/shared/page-a.md",
        title="Page A",
    )
    page_a.output_url = "/blog/shared/page-a/"
    page_b = Page(
        source_path=Path("blog/shared/page-b.md"),
        abs_source_path=content_dir / "blog/shared/page-b.md",
        title="Page B",
    )
    page_b.output_url = "/blog/shared/page-b/"
    output = tmp_path / "site"
    output.mkdir()

    copy_colocated_assets([], [page_a, page_b], content_dir, output)
    assert list(output.rglob("*")) == []


def test_orphan_asset_lands_at_source_path(tmp_path: Path) -> None:
    """An asset with no associated page is copied to its source-relative path."""
    content_dir = tmp_path / "content"
    (content_dir / "loose").mkdir(parents=True)
    asset_src = content_dir / "loose" / "unused.png"
    asset_src.write_bytes(b"x")
    asset = ColocatedAsset(
        source_path=Path("loose/unused.png"),
        abs_source_path=asset_src,
    )
    output = tmp_path / "site"
    output.mkdir()
    copy_colocated_assets([asset], [], content_dir, output)
    assert (output / "loose" / "unused.png").exists()


def test_copy_theme_static_child_wins_over_parent(tmp_path: Path) -> None:
    """A leaf-first chain yields both layers' unique files and the child's shared file."""
    themes = Path(__file__).parent / "fixtures" / "themes"
    output = tmp_path / "site"
    output.mkdir()

    count = copy_theme_static([themes / "child" / "static", themes / "parent" / "static"], output)

    assert (output / "parent.txt").read_text(encoding="utf-8") == "parent only\n"
    assert (output / "child.txt").read_text(encoding="utf-8") == "child only\n"
    assert (output / "shared.txt").read_text(encoding="utf-8") == "child version\n"
    assert count == 3


def test_shared_asset_directory_error_puts_its_advice_in_the_hint(tmp_path: Path) -> None:
    """Each page sharing the directory gets the problem, then the fix in the hint part."""
    shared = tmp_path / "content" / "shared"
    shared.mkdir(parents=True)
    for name in ("a.md", "b.md", "diagram.png"):
        (shared / name).write_text("x\n", encoding="utf-8")
    config_path = tmp_path / "bartleby.yml"
    config_path.write_text("site: {title: T, url: https://example.com}\n", encoding="utf-8")

    with pytest.raises(BuildError) as exc:
        build(config_path)

    assert {(error.file_path, error.message) for error in exc.value.errors} == {
        (
            page,
            "co-located asset in shared directory 'shared' cannot be assigned to one page "
            "(fix: split it into one bundle directory per page)",
        )
        for page in ("shared/a.md", "shared/b.md")
    }


def test_bundle_asset_lands_beside_the_page_at_its_directory_url(tmp_path: Path) -> None:
    """A bundle under ``url_base`` keeps its image beside the page at ``/<base>/<directory>/``."""
    bundle = tmp_path / "content" / "blog" / "posts" / "my-trip"
    bundle.mkdir(parents=True)
    (tmp_path / "bartleby.yml").write_text(
        "site: {title: T, url: https://example.com}\n"
        "content_types: {blog: {path: blog/posts, url_base: blog}}\n",
        encoding="utf-8",
    )
    (bundle / "index.md").write_text("---\ntitle: Trip\n---\n![Map](map.png)\n", encoding="utf-8")
    (bundle / "map.png").write_bytes(b"png")

    build(tmp_path / "bartleby.yml")
    page_dir = tmp_path / "site" / "blog" / "my-trip"
    assert (page_dir / "index.html").is_file()
    assert (page_dir / "map.png").read_bytes() == b"png"


def _listing_dir_with(tmp_path: Path, post_names: list[str]) -> tuple[Path, list[Page], Path]:
    """Write ``content/blog/pic.png`` and the named posts; return content dir, posts, output."""
    content_dir = tmp_path / "content"
    (content_dir / "blog").mkdir(parents=True)
    (content_dir / "blog" / "pic.png").write_bytes(b"png")
    posts = []
    for name in post_names:
        post = Page(
            source_path=Path(f"blog/{name}.md"),
            abs_source_path=content_dir / f"blog/{name}.md",
            title=name,
        )
        post.output_url = f"/blog/{name}/"
        posts.append(post)
    output = tmp_path / "site"
    output.mkdir()
    return content_dir, posts, output


@pytest.mark.parametrize("post_names", [["welcome"], ["welcome", "second"]])
def test_file_beside_a_listing_intro_belongs_to_the_listing(
    tmp_path: Path, post_names: list[str]
) -> None:
    """The posts beside the intro do not share the file: it is served at the listing's URL."""
    content_dir, posts, output = _listing_dir_with(tmp_path, post_names)
    asset = ColocatedAsset(
        source_path=Path("blog/pic.png"),
        abs_source_path=content_dir / "blog" / "pic.png",
        associated_page_source=Path("blog/index.md"),
    )
    copy_colocated_assets([asset], posts, content_dir, output)
    assert (output / "blog" / "pic.png").read_bytes() == b"png"


def test_file_beside_two_posts_and_no_intro_still_collides(tmp_path: Path) -> None:
    content_dir, posts, output = _listing_dir_with(tmp_path, ["welcome", "second"])
    asset = ColocatedAsset(
        source_path=Path("blog/pic.png"), abs_source_path=content_dir / "blog" / "pic.png"
    )
    with pytest.raises(AssetCollisionError) as excinfo:
        copy_colocated_assets([asset], posts, content_dir, output)
    assert set(excinfo.value.page_paths) == {"blog/welcome.md", "blog/second.md"}


def test_bundle_below_a_listing_directory_follows_its_post(tmp_path: Path) -> None:
    """A file in a post's own directory under the listing directory goes with that post."""
    content_dir, _posts, output = _listing_dir_with(tmp_path, [])
    (content_dir / "blog" / "trip").mkdir()
    (content_dir / "blog" / "trip" / "map.png").write_bytes(b"map")
    post = Page(
        source_path=Path("blog/trip/index.md"),
        abs_source_path=content_dir / "blog/trip/index.md",
        title="Trip",
    )
    post.output_url = "/blog/2026/trip/"
    asset = ColocatedAsset(
        source_path=Path("blog/trip/map.png"),
        abs_source_path=content_dir / "blog" / "trip" / "map.png",
    )
    copy_colocated_assets([asset], [post], content_dir, output)
    assert (output / "blog" / "2026" / "trip" / "map.png").read_bytes() == b"map"
