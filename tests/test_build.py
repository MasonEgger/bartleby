# ABOUTME: Integration tests for the build pipeline orchestrator.
# Drives the sample fixture site through build() and inspects the output.

from __future__ import annotations

import json
import logging
import shutil
from pathlib import Path

import pytest

from bartleby.assets import AssetCollisionError
from bartleby.build import (
    BuildError,
    BuildResult,
    DryRunResult,
    build,
    build_dry_run,
    calculate_readtime,
    extract_excerpt,
    format_page_error,
    render_content,
)
from bartleby.cli import main
from bartleby.config import ConfigError
from bartleby.theme_loader import DEFAULT_THEME_NAME, resolve_theme
from bartleby.urls import slugify
from tests.config_helpers import replace_top_level_keys
from tests.theme_helpers import material_theme


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """Copy the sample fixture site into a temp dir so build can mutate ``site/``."""
    source = Path(__file__).parent / "fixtures" / "site"
    destination = tmp_path / "site_project"
    shutil.copytree(source, destination)
    # The sample site exercises material's templates; name it so the default theme can change.
    replace_top_level_keys(destination / "bartleby.yml", "theme:\n  name: material\n")
    return destination


def test_build_produces_output_directory(project: Path) -> None:
    """``build`` writes a ``site/`` directory next to ``bartleby.yml``."""
    build(project / "bartleby.yml")
    assert (project / "site").is_dir()


def test_build_honors_configured_output_dir(project: Path) -> None:
    """A non-default ``output_dir`` in config is where the site is written (Design 10).

    The output directory must not be hardcoded to ``site/``; setting
    ``output_dir: public`` makes the build write there instead.
    """
    config_path = project / "bartleby.yml"
    config_path.write_text(
        config_path.read_text(encoding="utf-8") + "\noutput_dir: public\n",
        encoding="utf-8",
    )
    result = build(config_path)
    assert (project / "public" / "index.html").exists()
    assert not (project / "site").exists()
    assert isinstance(result, BuildResult)
    assert result.output_dir == "public/"


def test_build_renders_index_page(project: Path) -> None:
    """The top-level ``index.md`` becomes ``site/index.html``."""
    build(project / "bartleby.yml")
    rendered = (project / "site" / "index.html").read_text(encoding="utf-8")
    assert "Welcome" in rendered


def test_build_renders_blog_post(project: Path) -> None:
    """Blog posts land at their generated URL path under ``site/``."""
    build(project / "bartleby.yml")
    rendered_dir = project / "site" / "blog" / "posts" / "first-post"
    assert (rendered_dir / "index.html").exists()


def test_build_post_renders_author_byline(project: Path) -> None:
    """Blog post HTML includes the resolved author name from ``.authors.yml``."""
    build(project / "bartleby.yml")
    rendered = (project / "site" / "blog" / "posts" / "first-post" / "index.html").read_text(
        encoding="utf-8"
    )
    # first-post.md front matter has `authors: [mason]`;
    # .authors.yml maps `mason` to `Mason Egger`.
    assert "Mason Egger" in rendered


def test_build_listing_page_lists_published_posts(project: Path) -> None:
    """The blog listing HTML contains a link to every published post."""
    build(project / "bartleby.yml")
    rendered = (project / "site" / "blog" / "index.html").read_text(encoding="utf-8")
    # Two published posts in the fixture: first-post and second-post.
    assert 'href="/blog/posts/first-post/"' in rendered
    assert 'href="/blog/posts/second-post/"' in rendered
    # Draft post must not appear.
    assert 'href="/blog/posts/draft-post/"' not in rendered


def test_build_renders_standalone_404(project: Path) -> None:
    """``build`` renders a standalone ``site/404.html`` from the 404 template."""
    build(project / "bartleby.yml")
    not_found = project / "site" / "404.html"
    assert not_found.exists()
    rendered = not_found.read_text(encoding="utf-8")
    assert "404" in rendered
    # The 404 template extends base.html, so the site chrome must be present.
    assert "<html" in rendered.lower()


def test_tree_shake_retains_icon_referenced_only_in_template(project: Path) -> None:
    """An icon referenced only in a project template is copied to the output.

    The page bodies never mention ``icon-material-home``; only an overriding
    template does. Tree-shaking must scan template sources, not just rendered
    page bodies, to retain it.
    """
    templates_dir = project / "templates"
    templates_dir.mkdir()
    (templates_dir / "page.html").write_text(
        '{% extends "base.html" %}\n'
        "{% block content %}\n"
        '<span class="icon icon-material-home"></span>\n'
        "<article><h1>{{ page.title }}</h1>{{ page.content | safe }}</article>\n"
        "{% endblock %}\n",
        encoding="utf-8",
    )
    build(project / "bartleby.yml")
    assert (project / "site" / "icons" / "material" / "home.svg").exists()


def _write_template_with_icon_spans(project: Path, icon_names: list[str]) -> None:
    """Write a project template referencing each icon name in ``icon_names``.

    Used to prove which icon packs a build resolved as enabled: tree-shaking
    only copies an icon whose pack is enabled, so an icon's presence (or
    absence) in the output tree is the observable signal.
    """
    templates_dir = project / "templates"
    templates_dir.mkdir(exist_ok=True)
    spans = "\n".join(f'<span class="icon icon-{name}"></span>' for name in icon_names)
    (templates_dir / "page.html").write_text(
        '{% extends "base.html" %}\n'
        "{% block content %}\n"
        f"{spans}\n"
        "<article><h1>{{ page.title }}</h1>{{ page.content | safe }}</article>\n"
        "{% endblock %}\n",
        encoding="utf-8",
    )


def test_icon_packs_single_false_entry_leaves_other_packs_enabled(project: Path) -> None:
    """``icon_packs: {simple: false}`` disables only ``simple``, per R10.

    The merge must start from all-four-True and overlay the config on top;
    naming one pack must not silently drop the other three defaults.
    """
    config_path = project / "bartleby.yml"
    replace_top_level_keys(config_path, "theme:\n  icon_packs:\n    simple: false\n")
    _write_template_with_icon_spans(
        project,
        ["material-home", "fontawesome-github", "octicons-star-16", "simple-github"],
    )
    build(config_path)
    site = project / "site" / "icons"
    assert (site / "material" / "home.svg").exists()
    assert (site / "fontawesome-brands" / "github.svg").exists()
    assert (site / "octicons" / "star-16.svg").exists()
    assert not (site / "simple" / "github.svg").exists()


def test_icon_packs_unset_resolves_all_four_packs_enabled(project: Path) -> None:
    """An unset ``icon_packs`` config resolves all four packs to ``True``."""
    _write_template_with_icon_spans(project, ["simple-github"])
    build(project / "bartleby.yml")
    assert (project / "site" / "icons" / "simple" / "github.svg").exists()


def test_icon_packs_two_false_entries_disable_exactly_those_two(project: Path) -> None:
    """``icon_packs: {fontawesome: false, simple: false}`` disables exactly those two.

    Icons from the two packs left enabled (``material``, ``octicons``) must
    still land in the output.
    """
    config_path = project / "bartleby.yml"
    replace_top_level_keys(
        config_path, "theme:\n  icon_packs:\n    fontawesome: false\n    simple: false\n"
    )
    _write_template_with_icon_spans(
        project,
        ["material-home", "fontawesome-github", "octicons-star-16", "simple-github"],
    )
    build(config_path)
    site = project / "site" / "icons"
    assert (site / "material" / "home.svg").exists()
    assert (site / "octicons" / "star-16.svg").exists()
    assert not (site / "fontawesome-brands" / "github.svg").exists()
    assert not (site / "simple" / "github.svg").exists()


def test_on_files_runs_after_draft_filter(project: Path) -> None:
    """The ``on_files`` hook sees only published pages, never drafts.

    A hook registered in the project's ``hooks/`` directory records the titles
    of every page it receives. Because the draft filter runs before the hook, a
    draft post must be absent from what the hook observed.
    """
    hooks_dir = project / "hooks"
    hooks_dir.mkdir()
    record_path = project / "seen_pages.txt"
    (hooks_dir / "record.py").write_text(
        "# ABOUTME: Test hook that records the titles on_files receives.\n"
        "# Writes them to seen_pages.txt for the draft-filter ordering assertion.\n"
        "from __future__ import annotations\n"
        "from pathlib import Path\n"
        "\n"
        "RECORD = Path(__file__).parent.parent / 'seen_pages.txt'\n"
        "\n"
        "def on_files(pages, config):\n"
        "    RECORD.write_text('\\n'.join(page.title for page in pages), encoding='utf-8')\n"
        "    return pages\n",
        encoding="utf-8",
    )
    build(project / "bartleby.yml")
    seen = record_path.read_text(encoding="utf-8")
    assert "Draft Post" not in seen
    # Sanity: the published posts the hook should see are present.
    assert "First Post" in seen


def test_build_sitemap_includes_listing_url(project: Path) -> None:
    """``sitemap.xml`` lists the navigable ``/blog/`` listing URL."""
    build(project / "bartleby.yml")
    sitemap = (project / "site" / "sitemap.xml").read_text(encoding="utf-8")
    assert "https://sample.example.com/blog/" in sitemap


def test_build_taxonomy_term_page_lists_tagged_posts(project: Path) -> None:
    """A ``/tags/python/`` term page links to every post tagged ``python``."""
    build(project / "bartleby.yml")
    target = project / "site" / "tags" / "python" / "index.html"
    assert target.exists(), "taxonomy term page should be generated for `python`"
    rendered = target.read_text(encoding="utf-8")
    assert 'href="/blog/posts/first-post/"' in rendered
    assert 'href="/blog/posts/second-post/"' in rendered


def test_build_html_is_valid_structure(project: Path) -> None:
    """Rendered pages include the standard HTML5 scaffolding."""
    build(project / "bartleby.yml")
    rendered = (project / "site" / "index.html").read_text(encoding="utf-8")
    assert "<!DOCTYPE html>" in rendered
    assert "<html" in rendered
    assert "<head>" in rendered
    assert "<body>" in rendered


def test_build_page_title_in_output(project: Path) -> None:
    """The page's front-matter title appears inside ``<title>``."""
    build(project / "bartleby.yml")
    rendered = (project / "site" / "index.html").read_text(encoding="utf-8")
    assert "<title>Home" in rendered


def test_build_excludes_drafts(project: Path) -> None:
    """Draft posts are not written to ``site/`` by default."""
    build(project / "bartleby.yml")
    draft_dir = project / "site" / "blog" / "posts" / "draft-post"
    assert not draft_dir.exists()


def test_build_includes_drafts_when_requested(project: Path) -> None:
    """``include_drafts=True`` writes draft posts alongside published ones."""
    build(project / "bartleby.yml", include_drafts=True)
    draft_dir = project / "site" / "blog" / "posts" / "draft-post"
    assert draft_dir.exists()


def test_build_excludes_draft_colocated_asset(project: Path) -> None:
    """A draft's co-located asset is dropped from the output along with the page.

    ``draft-with-asset/`` is a bundle occupied solely by a draft page, so a
    production build must write neither the page nor ``photo.png`` next to it.
    """
    build(project / "bartleby.yml")
    draft_dir = project / "site" / "blog" / "posts" / "draft-with-asset"
    assert not draft_dir.exists()
    assert not (draft_dir / "photo.png").exists()


def test_build_includes_draft_colocated_asset_when_requested(project: Path) -> None:
    """``include_drafts=True`` writes a draft's co-located asset alongside the page."""
    build(project / "bartleby.yml", include_drafts=True)
    draft_dir = project / "site" / "blog" / "posts" / "draft-with-asset"
    assert draft_dir.exists()
    assert (draft_dir / "photo.png").exists()


def test_build_still_copies_a_published_pages_colocated_asset(project: Path) -> None:
    """Regression guard: a published page's co-located asset still copies."""
    build(project / "bartleby.yml")
    published_dir = project / "site" / "blog" / "posts" / "published-with-asset"
    assert published_dir.exists()
    assert (published_dir / "photo.png").exists()


def test_build_reports_shared_directory_asset_collision(project: Path) -> None:
    """Two pages sharing a directory with a co-located asset raise BuildError.

    A full build must surface the collision as a clean BuildError (routed
    through the R3 error contract) rather than a traceback or a silent
    last-writer-wins asset placement.
    """
    shared_dir = project / "content" / "blog" / "posts" / "shared-bundle"
    shared_dir.mkdir()
    (shared_dir / "page-a.md").write_text(
        '---\ntitle: "Page A"\ndraft: false\n---\n\nPage A body.\n', encoding="utf-8"
    )
    (shared_dir / "page-b.md").write_text(
        '---\ntitle: "Page B"\ndraft: false\n---\n\nPage B body.\n', encoding="utf-8"
    )
    (shared_dir / "diagram.png").write_bytes(b"stub-png")

    with pytest.raises(BuildError) as excinfo:
        build(project / "bartleby.yml")

    message = str(excinfo.value)
    assert "shared-bundle" in message
    assert "page-a.md" in message
    assert "page-b.md" in message


def test_build_cleans_output_dir(project: Path) -> None:
    """``site/`` is cleaned at the start of each build; stale files vanish."""
    site_dir = project / "site"
    site_dir.mkdir()
    (site_dir / "stale.html").write_text("stale")
    build(project / "bartleby.yml")
    assert not (site_dir / "stale.html").exists()


def test_build_returns_result(project: Path) -> None:
    """``build`` returns a :class:`BuildResult` with positive page count and duration."""
    result = build(project / "bartleby.yml")
    assert isinstance(result, BuildResult)
    assert result.page_count > 0
    assert result.duration_seconds >= 0.0


def test_static_file_count_excludes_generated_artifacts(project: Path) -> None:
    """``static_file_count`` counts only copied static files and co-located assets.

    The expected count is every file under the built-in theme's static
    directory, plus every file under the project's ``static/`` (``logo.png``,
    ``css/custom.css``), plus the two co-located assets that survive draft
    filtering (``published-with-asset/photo.png`` and the orphaned
    ``media/diagram.png``).
    The build also emits a search index, feeds, a sitemap, a
    ``robots.txt``, ``llms.txt`` files, markdown variants, and agent-surface
    JSON; those generated artifacts must not inflate the count. This test
    asserts each of those artifacts actually exists in the tree, so it proves
    they are excluded rather than merely absent.
    """
    # The combined feed needs a content type with feeds, and the fixture declares none.
    config_path = project / "bartleby.yml"
    config_text = config_path.read_text(encoding="utf-8")
    config_path.write_text(
        config_text.replace(
            "    path: blog/posts\n", "    path: blog/posts\n    feeds: [rss, atom]\n"
        ),
        encoding="utf-8",
    )
    result = build(config_path)
    site_dir = project / "site"

    # Prove the generated artifacts are present, so their exclusion is real.
    assert (site_dir / "search" / "search_index.json").exists()
    assert (site_dir / "feed.xml").exists()
    assert (site_dir / "atom.xml").exists()
    assert (site_dir / "sitemap.xml").exists()
    assert (site_dir / "robots.txt").exists()
    assert (site_dir / "llms.txt").exists()
    assert (site_dir / "llms-full.txt").exists()
    assert (site_dir / "index.md").exists()  # markdown variant of the homepage
    assert (site_dir / "schema.json").exists()
    assert (site_dir / "content-index.json").exists()

    theme_static_count = sum(
        1
        for static_dir in material_theme().static_dirs()
        for path in static_dir.rglob("*")
        if path.is_file()
    )
    project_static_count = sum(1 for path in (project / "static").rglob("*") if path.is_file())
    colocated_asset_count = 2  # published-with-asset/photo.png + orphaned media/diagram.png
    expected_count = theme_static_count + project_static_count + colocated_asset_count

    assert isinstance(result, BuildResult)
    assert result.static_file_count == expected_count


def test_static_file_count_unaffected_by_llms_txt_toggle(project: Path) -> None:
    """Toggling a generated artifact (``ai.llms_txt``) does not change the count."""
    config_path = project / "bartleby.yml"
    baseline = config_path.read_text(encoding="utf-8")

    result_with_llms_txt = build(config_path)
    shutil.rmtree(project / "site")

    config_path.write_text(baseline + "\nai:\n  llms_txt: false\n", encoding="utf-8")
    result_without_llms_txt = build(config_path)
    assert not (project / "site" / "llms.txt").exists()

    assert result_with_llms_txt.static_file_count == result_without_llms_txt.static_file_count


def test_dry_run_reports_all_added_on_fresh_build(project: Path) -> None:
    """With no existing ``site/``, every rendered file is reported as added."""
    result = build_dry_run(project / "bartleby.yml")
    assert isinstance(result, DryRunResult)
    assert result.added  # at least the index and a blog post
    assert result.modified == []
    assert result.deleted == []
    assert result.unchanged == []


def test_dry_run_does_not_write_to_disk(project: Path) -> None:
    """A dry run never creates the ``site/`` directory."""
    build_dry_run(project / "bartleby.yml")
    assert not (project / "site").exists()


def test_dry_run_reports_unchanged_after_real_build(project: Path) -> None:
    """After a real build, a dry run with no source changes reports everything unchanged."""
    build(project / "bartleby.yml")
    result = build_dry_run(project / "bartleby.yml")
    assert result.added == []
    assert result.modified == []
    assert result.deleted == []
    assert result.unchanged  # the previously built files are unchanged


def test_dry_run_reports_modified_when_content_changes(project: Path) -> None:
    """Editing a page's body shows that page's output as modified, not added."""
    build(project / "bartleby.yml")
    index = project / "content" / "index.md"
    index.write_text(
        index.read_text(encoding="utf-8") + "\n\nA brand new paragraph.\n", encoding="utf-8"
    )
    result = build_dry_run(project / "bartleby.yml")
    modified_paths = " ".join(result.modified)
    assert "index.html" in modified_paths
    # The existing site/ is left untouched by the dry run.
    assert (project / "site" / "index.html").exists()


def test_dry_run_reports_deleted_when_source_removed(project: Path) -> None:
    """Removing a content file marks its previously built output as deleted."""
    build(project / "bartleby.yml")
    (project / "content" / "blog" / "posts" / "first-post.md").unlink()
    result = build_dry_run(project / "bartleby.yml")
    deleted_paths = " ".join(result.deleted)
    assert "first-post" in deleted_paths


def test_dry_run_result_renders_dry_run_status() -> None:
    """The dry-run output object reports the ``dry_run`` status in its JSON shape."""
    from bartleby.output import DryRunOutput

    output = DryRunOutput(added=["site/a/index.html"], modified=[], unchanged=5, deleted=[])
    payload = output.to_dict()
    assert payload["status"] == "dry_run"
    assert payload["added"] == ["site/a/index.html"]
    assert payload["unchanged"] == 5


def test_extract_excerpt_with_separator() -> None:
    """When a separator is present, the excerpt is the content above it rendered to HTML."""
    source = "Intro paragraph.\n\n<!-- more -->\n\nRest of post.\n"
    excerpt = extract_excerpt(source, "<!-- more -->")
    assert "Intro paragraph" in excerpt
    assert "Rest of post" not in excerpt


def test_extract_excerpt_first_paragraph() -> None:
    """Without a separator, the first paragraph of source is returned."""
    source = "First paragraph.\n\nSecond paragraph.\n"
    excerpt = extract_excerpt(source, None)
    assert "First paragraph" in excerpt
    assert "Second paragraph" not in excerpt


def test_calculate_readtime() -> None:
    """``calculate_readtime`` returns ~1 minute per 265 words (rounded up)."""
    text = "word " * 1000
    assert calculate_readtime(text) in {3, 4, 5}


def test_calculate_readtime_short_text() -> None:
    """Very short text still returns at least 1 minute."""
    assert calculate_readtime("hello world") == 1


def test_build_strict_fails_on_broken_crossref(
    project: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """In strict mode, an unresolved ``.md`` link raises BuildError.

    The failure routes through the same error contract as every other
    build-time failure: one PageError per broken crossref, carrying the
    offending file's path.
    """
    post_path = project / "content" / "blog" / "posts" / "first-post.md"
    text = post_path.read_text(encoding="utf-8")
    post_path.write_text(text + "\nSee [missing page](missing-target.md).\n", encoding="utf-8")
    with caplog.at_level("WARNING", logger="bartleby"), pytest.raises(BuildError) as exc:
        build(project / "bartleby.yml", strict=True)
    collected = exc.value.errors
    assert len(collected) == 1
    assert "strict" in collected[0].message.lower()
    reported = "\n".join(str(error.file_path) for error in collected)
    assert "first-post.md" in reported
    assert "missing-target.md" in caplog.text


def test_build_fails_on_metadata_validation_errors(project: Path) -> None:
    """A page with invalid metadata raises BuildError carrying one PageError per failure."""
    post_path = project / "content" / "blog" / "posts" / "first-post.md"
    text = post_path.read_text(encoding="utf-8")
    post_path.write_text(
        text.replace("authors:\n  - mason", "authors:\n  - nobody-such-author"),
        encoding="utf-8",
    )

    with pytest.raises(BuildError) as exc:
        build(project / "bartleby.yml")

    collected = exc.value.errors
    assert len(collected) == 1
    assert "nobody-such-author" in collected[0].message
    assert "first-post.md" in collected[0].file_path


def _install_lifecycle_recorder(project: Path) -> Path:
    """Add a project hook that logs on_startup, on_build_error, and on_shutdown calls.

    :returns: The log file the hook appends one event name per line to.
    """
    hooks_dir = project / "hooks"
    hooks_dir.mkdir()
    record_path = project / "fired.log"
    (hooks_dir / "recorder.py").write_text(
        "# ABOUTME: Test hook that records lifecycle events.\n"
        "# Appends one line per on_startup, on_build_error, and on_shutdown call.\n"
        "from pathlib import Path\n"
        "\n"
        "LOG = Path(__file__).parent.parent / 'fired.log'\n"
        "\n"
        "def _record(name):\n"
        "    with LOG.open('a', encoding='utf-8') as handle:\n"
        "        handle.write(name + '\\n')\n"
        "\n"
        "def on_startup(*args, **kwargs):\n"
        "    _record('on_startup')\n"
        "\n"
        "def on_build_error(*args, **kwargs):\n"
        "    _record('on_build_error')\n"
        "\n"
        "def on_shutdown(*args, **kwargs):\n"
        "    _record('on_shutdown')\n",
        encoding="utf-8",
    )
    return record_path


def test_metadata_failure_fires_build_error_then_shutdown_once(project: Path) -> None:
    """A metadata BuildError fires ``on_build_error`` then ``on_shutdown``, once each.

    ``on_startup`` already fired while loading, so ``on_shutdown`` must pair it
    even when the build dies in the validation phase.
    """
    record_path = _install_lifecycle_recorder(project)
    post_path = project / "content" / "blog" / "posts" / "first-post.md"
    post_path.write_text(
        post_path.read_text(encoding="utf-8").replace(
            "authors:\n  - mason", "authors:\n  - nobody-such-author"
        ),
        encoding="utf-8",
    )

    with pytest.raises(BuildError):
        build(project / "bartleby.yml")

    fired = record_path.read_text(encoding="utf-8").splitlines()
    assert fired == ["on_startup", "on_build_error", "on_shutdown"]


def test_missing_content_dir_fires_build_error_then_shutdown_once(project: Path) -> None:
    """A missing ``content/`` fires ``on_build_error`` then ``on_shutdown``, once each."""
    record_path = _install_lifecycle_recorder(project)
    shutil.rmtree(project / "content")

    with pytest.raises(BuildError):
        build(project / "bartleby.yml")

    fired = record_path.read_text(encoding="utf-8").splitlines()
    assert fired == ["on_startup", "on_build_error", "on_shutdown"]


def test_strict_crossref_failure_fires_build_error_then_shutdown_once(project: Path) -> None:
    """A strict-mode crossref failure fires ``on_build_error`` then ``on_shutdown``, once each."""
    record_path = _install_lifecycle_recorder(project)
    post_path = project / "content" / "blog" / "posts" / "first-post.md"
    post_path.write_text(
        post_path.read_text(encoding="utf-8") + "\nSee [missing page](missing-target.md).\n",
        encoding="utf-8",
    )

    with pytest.raises(BuildError):
        build(project / "bartleby.yml", strict=True)

    fired = record_path.read_text(encoding="utf-8").splitlines()
    assert fired == ["on_startup", "on_build_error", "on_shutdown"]


def test_asset_collision_fires_build_error_then_shutdown_once(project: Path) -> None:
    """An asset collision fires ``on_build_error`` then ``on_shutdown``, once each."""
    record_path = _install_lifecycle_recorder(project)
    shared_dir = project / "content" / "blog" / "posts" / "shared-bundle"
    shared_dir.mkdir()
    for name in ("page-a", "page-b"):
        (shared_dir / f"{name}.md").write_text(
            f'---\ntitle: "{name}"\ndraft: false\n---\n\nBody.\n', encoding="utf-8"
        )
    (shared_dir / "diagram.png").write_bytes(b"stub-png")

    with pytest.raises(BuildError) as excinfo:
        build(project / "bartleby.yml")

    assert isinstance(excinfo.value.__cause__, AssetCollisionError)
    fired = record_path.read_text(encoding="utf-8").splitlines()
    assert fired == ["on_startup", "on_build_error", "on_shutdown"]


def test_build_non_strict_warns_on_broken_crossref(
    project: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Without strict mode, broken cross-references log a warning but do not abort."""
    post_path = project / "content" / "blog" / "posts" / "first-post.md"
    text = post_path.read_text(encoding="utf-8")
    post_path.write_text(text + "\nSee [missing page](missing-target.md).\n", encoding="utf-8")
    with caplog.at_level("WARNING", logger="bartleby"):
        result = build(project / "bartleby.yml")
    assert result.page_count > 0
    assert "missing-target.md" in caplog.text


def _inject_unknown_shortcode(post_path: Path, shortcode_name: str) -> None:
    """Append an unknown shortcode invocation to a content file so render fails."""
    text = post_path.read_text(encoding="utf-8")
    post_path.write_text(f"{text}\n[% {shortcode_name} %]\n", encoding="utf-8")


def test_build_collects_all_page_errors_into_one_build_error(project: Path) -> None:
    """Two pages with render errors raise a single BuildError carrying both.

    The render pass must not stop on the first failure. Both offending pages'
    paths appear in the collected error list.
    """
    first = project / "content" / "blog" / "posts" / "first-post.md"
    second = project / "content" / "blog" / "posts" / "second-post.md"
    _inject_unknown_shortcode(first, "totally_unknown_one")
    _inject_unknown_shortcode(second, "totally_unknown_two")

    with pytest.raises(BuildError) as exc:
        build(project / "bartleby.yml")

    collected = exc.value.errors
    assert len(collected) == 2, "render pass must collect both errors, not stop on the first"
    reported = "\n".join(str(error.file_path) for error in collected)
    assert "first-post.md" in reported
    assert "second-post.md" in reported


def test_build_collects_broken_shortcode_fragments(project: Path) -> None:
    """Two pages that call a fragment with a Jinja error give two page errors in one report."""
    (project / "shortcodes").mkdir()
    (project / "shortcodes" / "broken.html").write_text("{{ missing.attr }}", encoding="utf-8")
    posts = project / "content" / "blog" / "posts"
    for name in ("first-post.md", "second-post.md"):
        text = (posts / name).read_text(encoding="utf-8")
        (posts / name).write_text(f"{text}\n[% broken %]\n", encoding="utf-8")

    with pytest.raises(BuildError) as exc:
        build(project / "bartleby.yml")

    assert [error.file_path for error in exc.value.errors] == [
        "blog/posts/first-post.md",
        "blog/posts/second-post.md",
    ]
    assert all("shortcode 'broken' failed" in error.message for error in exc.value.errors)


def test_failed_build_leaves_existing_site_untouched(project: Path) -> None:
    """A failing build never deletes or partially overwrites a pre-existing site/."""
    site_dir = project / "site"
    site_dir.mkdir()
    sentinel = site_dir / "sentinel.html"
    sentinel.write_text("previous good build", encoding="utf-8")

    first = project / "content" / "blog" / "posts" / "first-post.md"
    _inject_unknown_shortcode(first, "totally_unknown_one")

    with pytest.raises(BuildError):
        build(project / "bartleby.yml")

    assert sentinel.exists(), "failed build must not delete the existing site/"
    assert sentinel.read_text(encoding="utf-8") == "previous good build"
    # No partial output for the (would-be) new build leaked into site/.
    assert not (site_dir / "blog" / "posts" / "first-post" / "index.html").exists()


def test_successful_build_swaps_output_atomically(project: Path) -> None:
    """On success the new output replaces site/ wholesale and no temp dir lingers.

    A stale sentinel from a prior build must be gone (the directory is swapped,
    not merged into), and no sibling temp build directory is left behind.
    """
    site_dir = project / "site"
    site_dir.mkdir()
    (site_dir / "stale-from-old-build.html").write_text("old", encoding="utf-8")

    build(project / "bartleby.yml")

    assert (site_dir / "index.html").exists()
    assert not (site_dir / "stale-from-old-build.html").exists()
    leftover_temp = [
        child
        for child in project.iterdir()
        if child.is_dir() and child.name != "site" and child.name.startswith(".bartleby")
    ]
    assert leftover_temp == [], f"build left a temp directory behind: {leftover_temp}"


def _leftover_temp_dirs(project: Path) -> list[Path]:
    """Return any ``.bartleby-build-*`` temp directories left directly under ``project``."""
    return [
        child
        for child in project.iterdir()
        if child.is_dir() and child.name.startswith(".bartleby-build-")
    ]


def test_strict_mode_failure_leaves_no_temp_dir(
    project: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A strict-mode crossref failure (BuildError) leaves no ``.bartleby-build-*`` dir behind.

    Strict-crossref failures raise directly from ``_render_all_pages`` without
    routing through ``_pair_failure_hooks``, so this exercises the failure path a
    per-helper cleanup would miss.
    """
    post_path = project / "content" / "blog" / "posts" / "first-post.md"
    text = post_path.read_text(encoding="utf-8")
    post_path.write_text(text + "\nSee [missing page](missing-target.md).\n", encoding="utf-8")

    with caplog.at_level("WARNING", logger="bartleby"), pytest.raises(BuildError):
        build(project / "bartleby.yml", strict=True)

    leftover = _leftover_temp_dirs(project)
    assert leftover == [], f"strict-mode failure left a temp directory behind: {leftover}"


def test_exception_in_emit_outputs_leaves_no_temp_dir(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An exception raised deep in the emit phase still cleans up the temp build dir.

    ``_emit_outputs`` has no error handling of its own, so any exception raised
    inside it (a plugin, a write, anything) must still be cleaned up by the
    pipeline's cleanup, not by a helper local to a known failure mode.
    """
    site_dir = project / "site"
    site_dir.mkdir()
    sentinel = site_dir / "sentinel.html"
    sentinel.write_text("previous good build", encoding="utf-8")

    def _boom(*args: object, **kwargs: object) -> None:
        raise RuntimeError("emit failure")

    monkeypatch.setattr("bartleby.build.write_sitemap", _boom)

    with pytest.raises(RuntimeError):
        build(project / "bartleby.yml")

    assert sentinel.exists(), "an emit-phase failure must not touch the existing site/"
    assert sentinel.read_text(encoding="utf-8") == "previous good build"
    leftover = _leftover_temp_dirs(project)
    assert leftover == [], f"emit-phase exception left a temp directory behind: {leftover}"


def test_invalid_config_fails_before_render(project: Path) -> None:
    """An invalid config raises ConfigError immediately, before any render pass."""
    site_dir = project / "site"
    site_dir.mkdir()
    sentinel = site_dir / "sentinel.html"
    sentinel.write_text("previous good build", encoding="utf-8")

    config_path = project / "bartleby.yml"
    config_path.write_text("site:\n  title: only a title, no url\n", encoding="utf-8")

    with pytest.raises(ConfigError):
        build(config_path)

    # Pre-render failure leaves the existing site/ completely untouched.
    assert sentinel.exists()
    assert sentinel.read_text(encoding="utf-8") == "previous good build"


def test_on_build_error_fires_once_with_collected_errors(project: Path) -> None:
    """A failing build dispatches ``on_build_error`` exactly once with the full error list.

    The hook receives the same :class:`BuildError` that is raised, so a plugin
    can inspect every collected :class:`PageError` in a single call rather than
    once per failure.
    """
    hooks_dir = project / "hooks"
    hooks_dir.mkdir()
    record_path = project / "build_errors.txt"
    (hooks_dir / "record_errors.py").write_text(
        "# ABOUTME: Test hook that records on_build_error invocations.\n"
        "# Appends one line per call carrying the count of collected errors.\n"
        "from __future__ import annotations\n"
        "from pathlib import Path\n"
        "\n"
        "RECORD = Path(__file__).parent.parent / 'build_errors.txt'\n"
        "\n"
        "def on_build_error(error):\n"
        "    paths = ','.join(str(page_error.file_path) for page_error in error.errors)\n"
        "    with RECORD.open('a', encoding='utf-8') as handle:\n"
        "        handle.write(f'{len(error.errors)}|{paths}\\n')\n",
        encoding="utf-8",
    )

    first = project / "content" / "blog" / "posts" / "first-post.md"
    second = project / "content" / "blog" / "posts" / "second-post.md"
    _inject_unknown_shortcode(first, "totally_unknown_one")
    _inject_unknown_shortcode(second, "totally_unknown_two")

    with pytest.raises(BuildError):
        build(project / "bartleby.yml")

    lines = record_path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1, "on_build_error must fire exactly once, not per page error"
    count, paths = lines[0].split("|", 1)
    assert count == "2", "the hook must receive every collected error in one call"
    assert "first-post.md" in paths
    assert "second-post.md" in paths


def test_successful_build_does_not_fire_on_build_error(project: Path) -> None:
    """A clean build never dispatches ``on_build_error``."""
    hooks_dir = project / "hooks"
    hooks_dir.mkdir()
    record_path = project / "build_errors.txt"
    (hooks_dir / "record_errors.py").write_text(
        "# ABOUTME: Test hook that records on_build_error invocations.\n"
        "# Writes a marker file if the hook ever fires.\n"
        "from __future__ import annotations\n"
        "from pathlib import Path\n"
        "\n"
        "RECORD = Path(__file__).parent.parent / 'build_errors.txt'\n"
        "\n"
        "def on_build_error(error):\n"
        "    RECORD.write_text('fired', encoding='utf-8')\n",
        encoding="utf-8",
    )

    build(project / "bartleby.yml")

    assert not record_path.exists(), "on_build_error must not fire on a successful build"


def test_build_prefers_compiled_theme_css(project: Path) -> None:
    """A current ``.bartleby/theme.css`` overrides the shipped ``css/main.css``."""
    compiled = project / ".bartleby" / "theme.css"
    compiled.parent.mkdir(parents=True)
    compiled.write_text("/* compiled-by-tailwind */", encoding="utf-8")

    build(project / "bartleby.yml")

    rendered_css = (project / "site" / "css" / "main.css").read_text(encoding="utf-8")
    assert rendered_css == "/* compiled-by-tailwind */"


def test_build_ignores_stale_compiled_theme_css(project: Path) -> None:
    """A stale compiled CSS (older than a template) is not preferred."""
    import os
    import time

    templates_dir = project / "templates"
    templates_dir.mkdir(exist_ok=True)
    override = templates_dir / "custom-partial.html"
    override.write_text("<p>override</p>", encoding="utf-8")

    compiled = project / ".bartleby" / "theme.css"
    compiled.parent.mkdir(parents=True)
    compiled.write_text("/* compiled-but-stale */", encoding="utf-8")
    later = time.time() + 100
    os.utime(override, (later, later))

    build(project / "bartleby.yml")

    rendered_css = (project / "site" / "css" / "main.css").read_text(encoding="utf-8")
    assert "compiled-but-stale" not in rendered_css


def test_build_renders_with_path_theme_chain(tmp_path: Path) -> None:
    """A child path theme supplies page.html; the parent supplies 404.html and static files."""
    themes = Path(__file__).parent / "fixtures" / "themes"
    (tmp_path / "content").mkdir()
    (tmp_path / "content" / "index.md").write_text("---\ntitle: Home\n---\n\nHello.\n")
    (tmp_path / "bartleby.yml").write_text(
        'site:\n  title: "Themed"\n  url: "https://themed.example.com"\n', encoding="utf-8"
    )
    theme = resolve_theme(project_dir=tmp_path, path=str(themes / "child"))

    build(tmp_path / "bartleby.yml", theme=theme)

    site_dir = tmp_path / "site"
    assert "CHILD-PAGE-TEMPLATE Home" in (site_dir / "index.html").read_text(encoding="utf-8")
    assert "Parent 404" in (site_dir / "404.html").read_text(encoding="utf-8")
    assert (site_dir / "parent.txt").exists()
    assert (site_dir / "shared.txt").read_text(encoding="utf-8") == "child version\n"


def _write_themed_project(tmp_path: Path, theme_body: str) -> Path:
    """Create a one-page project whose ``theme:`` section is ``theme_body``."""
    (tmp_path / "content").mkdir()
    (tmp_path / "content" / "index.md").write_text("---\ntitle: Home\n---\n\nHello.\n")
    config_path = tmp_path / "bartleby.yml"
    config_path.write_text(
        'site:\n  title: "Themed"\n  url: "https://themed.example.com"\ntheme:\n' + theme_body,
        encoding="utf-8",
    )
    return config_path


def _write_bare_theme(directory: Path) -> Path:
    """Create a path theme that extends base and declares no features."""
    directory.mkdir()
    (directory / "theme.yml").write_text(
        "name: bare\nextends: base\nfeatures: []\n", encoding="utf-8"
    )
    return directory


def _unimplemented_warnings(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        record.getMessage()
        for record in caplog.records
        if record.levelname == "WARNING" and "does not implement" in record.getMessage()
    ]


def test_unimplemented_feature_warns_once_and_build_succeeds(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """An enabled feature the active theme lacks warns once, naming feature and theme."""
    bare_theme = _write_bare_theme(tmp_path / "bare-theme")
    config_path = _write_themed_project(
        tmp_path, f"  path: {bare_theme}\n  features:\n    - nav.tabs\n"
    )

    with caplog.at_level("WARNING", logger="bartleby"):
        result = build(config_path)

    assert isinstance(result, BuildResult)
    assert (tmp_path / "site" / "index.html").exists()
    warnings = _unimplemented_warnings(caplog)
    assert len(warnings) == 1
    assert "nav.tabs" in warnings[0]
    assert "bare" in warnings[0]


def test_implemented_features_emit_no_warning(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """Features the default theme implements produce no warning."""
    features = "  features:\n    - search\n    - nav.back-to-top\n    - content.code.copy\n"
    config_path = _write_themed_project(tmp_path, features + "    - color-mode.toggle\n")

    with caplog.at_level("WARNING", logger="bartleby"):
        build(config_path)

    assert _unimplemented_warnings(caplog) == []


def test_configured_path_theme_is_resolved_and_checked(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """``theme.path`` selects the theme, and its chain's manifests define what is implemented."""
    themes = Path(__file__).parent / "fixtures" / "themes"
    body = f"  path: {themes / 'child'}\n  features:\n    - search\n    - nav.tabs\n"
    config_path = _write_themed_project(tmp_path, body)

    with caplog.at_level("WARNING", logger="bartleby"):
        build(config_path)

    warnings = _unimplemented_warnings(caplog)
    assert len(warnings) == 1
    assert "nav.tabs" in warnings[0]
    assert "child" in warnings[0]


def test_build_docs_page_renders_toc_and_sidebar(project: Path) -> None:
    """A material docs page carries a TOC of its headings, a tab bar, and a marked sidebar."""
    config_path = project / "bartleby.yml"
    replace_top_level_keys(
        config_path,
        "nav:\n  - Home: index.md\n  - About:\n      - Overview: about.md\n"
        "theme:\n  name: material\n  features:\n    - nav.tabs\n    - nav.sidebar\n",
    )
    (project / "content" / "about.md").write_text(
        "---\ntitle: About\n---\n\n## First Heading\n\nText.\n\n### Nested Heading\n\nMore.\n",
        encoding="utf-8",
    )
    build(config_path)
    rendered = (project / "site" / "about" / "index.html").read_text(encoding="utf-8")
    assert 'class="toc-nav"' in rendered
    assert 'href="#first-heading"' in rendered
    assert 'href="#nested-heading"' in rendered
    assert 'class="nav-tabs"' in rendered
    assert 'class="sidebar-nav"' in rendered
    assert 'aria-current="page"' in rendered


@pytest.mark.parametrize("theme_name", ["material", "scrivener"])
def test_build_docs_layout_opens_current_group_and_marks_current_link(
    project: Path, theme_name: str
) -> None:
    """The sidebar opens only the group holding the current page; listings stay single-column."""
    config_path = project / "bartleby.yml"
    replace_top_level_keys(
        config_path,
        "nav:\n"
        + "  - Home: index.md\n"
        + "  - Guide:\n"
        + "      - Overview: guide/index.md\n"
        + "      - Setup:\n"
        + "          - Install: guide/setup/install.md\n"
        + "          - Configure: guide/setup/configure.md\n"
        + "      - Advanced:\n"
        + "          - Tuning: guide/advanced/tuning.md\n"
        + "  - Blog: blog/\n"
        + f"theme:\n  name: {theme_name}\n  features:\n"
        + "    - nav.tabs\n    - nav.sidebar\n    - nav.section-index\n",
    )
    guide = project / "content" / "guide"
    for relative in ("index.md", "setup/install.md", "setup/configure.md", "advanced/tuning.md"):
        page_path = guide / relative
        page_path.parent.mkdir(parents=True, exist_ok=True)
        page_path.write_text(
            f"---\ntitle: {page_path.stem.title()}\n---\n\n"
            f"## Heading In {page_path.stem}\n\nText.\n",
            encoding="utf-8",
        )
    build(config_path)

    rendered = (project / "site" / "guide" / "setup" / "install" / "index.html").read_text(
        encoding="utf-8"
    )
    assert "<details open" in rendered
    assert rendered.count("<details open") == 1
    assert "<details>" in rendered
    assert 'aria-current="page"' in rendered
    assert 'href="/guide/setup/install/" class="active" aria-current="page"' in rendered
    assert 'class="toc-nav"' in rendered
    assert 'href="#heading-in-install"' in rendered

    listing = (project / "site" / "blog" / "index.html").read_text(encoding="utf-8")
    assert "layout-prose" in listing
    assert "sidebar-nav" not in listing
    assert "layout-docs" not in listing


def test_build_rewrites_md_links_in_listing_intro(project: Path) -> None:
    """A relative ``.md`` link in ``content/{type}/index.md`` renders as the target's URL."""
    (project / "content" / "blog" / "index.md").write_text(
        "---\ntitle: Blog\n---\nStart with [the first post](posts/first-post.md).\n",
        encoding="utf-8",
    )
    build(project / "bartleby.yml")
    rendered = (project / "site" / "blog" / "index.html").read_text(encoding="utf-8")
    assert 'href="/blog/posts/first-post/"' in rendered
    assert "first-post.md" not in rendered


def _write_code_excerpt_post(project: Path) -> None:
    """Add a blog post whose excerpt holds inline code and a link."""
    (project / "content" / "blog" / "posts" / "code-post.md").write_text(
        "---\ntitle: Code Post\ndate: 2026-05-01\n---\n\n"
        "Run `bartleby build` and read [the first post](first-post.md).\n\n"
        "<!-- more -->\n\nBody text.\n",
        encoding="utf-8",
    )


def test_build_listing_renders_excerpt_inline_code(project: Path) -> None:
    """The HTML listing shows an excerpt's inline code as code, with no literal backticks."""
    _write_code_excerpt_post(project)
    build(project / "bartleby.yml")
    rendered = (project / "site" / "blog" / "index.html").read_text(encoding="utf-8")
    assert "<code>bartleby build</code>" in rendered
    assert "`bartleby build`" not in rendered
    assert 'href="/blog/posts/first-post/"' in rendered


def test_build_agent_outputs_use_plain_text_excerpts(project: Path) -> None:
    """The excerpt that reaches llms.txt and feeds is plain text without Markdown syntax."""
    _write_code_excerpt_post(project)
    build(project / "bartleby.yml")
    llms_txt = (project / "site" / "llms.txt").read_text(encoding="utf-8")
    assert "Run bartleby build and read the first post." in llms_txt
    assert "`" not in llms_txt.split("Code Post", 1)[1].splitlines()[0]


def test_missing_content_directory_names_the_path_and_a_fix(project: Path) -> None:
    """A project without ``content/`` fails with the path and how to create it."""
    shutil.rmtree(project / "content")
    with pytest.raises(BuildError) as excinfo:
        build(project / "bartleby.yml")
    message = str(excinfo.value)
    assert str(project / "content") in message
    assert "fix:" in message
    assert "bartleby new site" in message


# --- Output directory handling: guards, symlinks, modes, and the swap --------


def test_build_refuses_to_replace_an_output_dir_holding_the_project(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The swap refuses an output directory that holds bartleby.yml, and the project survives.

    The config layer rejects such a value first; this is the last guard for a
    config that reached the build another way (a plugin's ``on_config``, say).
    """
    import dataclasses

    import bartleby.build as build_module
    from bartleby.config import BartlebyConfig, load_config

    real_load_config = load_config

    def load_with_project_output(
        config_path: Path, overrides: list[str] | None = None
    ) -> BartlebyConfig:
        return dataclasses.replace(real_load_config(config_path, overrides), output_dir=".")

    monkeypatch.setattr(build_module, "load_config", load_with_project_output)
    with pytest.raises(BuildError) as excinfo:
        build(project / "bartleby.yml")

    assert "bartleby.yml" in str(excinfo.value)
    assert (project / "bartleby.yml").is_file()
    assert (project / "content" / "index.md").is_file()
    assert _leftover_temp_dirs(project) == []


def test_build_follows_a_symlinked_output_dir(project: Path, tmp_path: Path) -> None:
    """A ``site/`` symlink keeps pointing at its target, and the target gets the new build."""
    target = tmp_path / "served-from-elsewhere"
    target.mkdir()
    (target / "stale.html").write_text("old", encoding="utf-8")
    (project / "site").symlink_to(target, target_is_directory=True)

    build(project / "bartleby.yml")

    assert (project / "site").is_symlink()
    assert (project / "site").resolve() == target.resolve()
    assert (target / "index.html").is_file()
    assert not (target / "stale.html").exists()


def test_output_dir_mode_matches_a_plain_mkdir(project: Path) -> None:
    """The output directory gets the umask's mode, not mkdtemp's private 0700."""
    build(project / "bartleby.yml")
    sibling = project / "mode-probe"
    sibling.mkdir()

    assert (project / "site").stat().st_mode & 0o777 == sibling.stat().st_mode & 0o777


def test_failed_swap_restores_the_previous_output(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """When the new tree cannot move into place, the old output is back and intact."""
    site_dir = project / "site"
    site_dir.mkdir()
    sentinel = site_dir / "sentinel.html"
    sentinel.write_text("previous good build", encoding="utf-8")
    real_move = shutil.move

    def move_refusing_the_build_tree(src: Path, dst: Path) -> Path | str:
        if src.name.startswith(".bartleby-build-"):
            raise OSError("disk full")
        return real_move(src, dst)

    monkeypatch.setattr(shutil, "move", move_refusing_the_build_tree)
    with pytest.raises(OSError, match="disk full"):
        build(project / "bartleby.yml")

    assert sentinel.read_text(encoding="utf-8") == "previous good build"
    assert not (site_dir / "index.html").exists()
    assert [child.name for child in project.iterdir() if child.name.startswith(".bartleby")] == []


def test_build_result_reports_the_output_dir_as_written(project: Path, tmp_path: Path) -> None:
    """``output_dir`` is project-relative when under the project and absolute otherwise."""
    config_path = project / "bartleby.yml"
    outside = tmp_path / "elsewhere" / "out"
    replace_top_level_keys(config_path, f"output_dir: {str(outside)!r}\n")
    assert build(config_path).output_dir == f"{outside}/"

    replace_top_level_keys(config_path, "output_dir: build/site\n")
    assert build(config_path).output_dir == "build/site/"


def test_build_accepts_a_runtime_dry_run_flag(project: Path) -> None:
    """``dry_run`` typed as a plain ``bool`` returns either result without a narrowing assert."""
    flag: bool = True
    assert isinstance(build(project / "bartleby.yml", dry_run=flag), DryRunResult)
    flag = False
    assert isinstance(build(project / "bartleby.yml", dry_run=flag), BuildResult)
    assert isinstance(build_dry_run(project / "bartleby.yml"), DryRunResult)


# Four front matter lines, then the unclosed [tab One] on body line 3 (file line 7).
_UNCLOSED_TAB_PAGE = "---\ntitle: Tabs\ndescription: d\n---\nIntro.\n\n[tab One]\n\nText.\n"


def _diagnostic_warnings(caplog: pytest.LogCaptureFixture) -> list[str]:
    """The bartleby WARNING lines that come from a markwright diagnostic (they carry a fix)."""
    return [
        record.getMessage()
        for record in caplog.records
        if record.levelname == "WARNING" and "(fix: " in record.getMessage()
    ]


def test_markwright_diagnostic_logs_one_warning_with_the_file_line(
    project: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """An unclosed ``[tab]`` is one warning at the file line: body line plus front matter."""
    (project / "content" / "tabs.md").write_text(_UNCLOSED_TAB_PAGE, encoding="utf-8")
    with caplog.at_level("WARNING", logger="bartleby"):
        build(project / "bartleby.yml")

    warnings = _diagnostic_warnings(caplog)
    assert len(warnings) == 1
    assert warnings[0].startswith("tabs.md:7: ")
    assert "[tab]" in warnings[0]
    assert warnings[0].endswith(")")


def test_markwright_no_target_diagnostic_has_no_line(
    project: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A ``[grid]`` with nothing after it has no line or directive, so the label is the file."""
    (project / "content" / "grid.md").write_text(
        "---\ntitle: Grid\n---\n\n[grid]\n\nJust prose.\n", encoding="utf-8"
    )
    with caplog.at_level("WARNING", logger="bartleby"):
        build(project / "bartleby.yml")

    warnings = _diagnostic_warnings(caplog)
    assert len(warnings) == 1
    assert warnings[0].startswith("grid.md: ")
    assert "(fix: " in warnings[0]
    assert warnings[0].endswith(")")


def test_disallowed_environment_is_reported_once_from_markwright(
    project: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A disallowed environment is one warning (markwright's), with the allow-list fix."""
    replace_top_level_keys(
        project / "bartleby.yml", "markwright:\n  fence:\n    allowed_environments: [a]\n"
    )
    (project / "content" / "envs.md").write_text(
        "---\ntitle: Envs\n---\n\n```\n[environment zed]\nssh host\n```\n", encoding="utf-8"
    )
    with caplog.at_level("WARNING", logger="bartleby"):
        build(project / "bartleby.yml")

    warnings = [line for line in _diagnostic_warnings(caplog) if "zed" in line]
    assert len(warnings) == 1
    assert warnings[0].startswith("envs.md:6: ")
    assert "markwright.fence.allowed_environments" in warnings[0]
    assert "markwright.warn" in warnings[0]


def test_markwright_warn_false_silences_diagnostics(
    project: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """``markwright.warn: false`` logs no diagnostic and the site still builds."""
    replace_top_level_keys(project / "bartleby.yml", "markwright:\n  warn: false\n")
    (project / "content" / "tabs.md").write_text(_UNCLOSED_TAB_PAGE, encoding="utf-8")
    with caplog.at_level("WARNING", logger="bartleby"):
        result = build(project / "bartleby.yml")

    assert _diagnostic_warnings(caplog) == []
    assert (project / "site" / "tabs" / "index.html").is_file()
    assert result.page_count > 0


def test_markwright_diagnostic_from_a_replaced_source_has_no_line(
    project: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A source from ``on_page_read_source`` has no file lines to map, so the label is the file."""
    (project / "content" / "tabs.md").write_text(
        "---\ntitle: Tabs\n---\nClean.\n", encoding="utf-8"
    )
    hooks_dir = project / "hooks"
    hooks_dir.mkdir()
    (hooks_dir / "replace.py").write_text(
        "# ABOUTME: Test hook that swaps one page's source for an unclosed tab.\n"
        "# The build then cannot map the diagnostic's line back to the file.\n"
        "def on_page_read_source(page, config):\n"
        "    if page.title == 'Tabs':\n"
        "        return 'Intro.\\n\\n[tab One]\\n\\nText.\\n'\n"
        "    return None\n",
        encoding="utf-8",
    )
    with caplog.at_level("WARNING", logger="bartleby"):
        build(project / "bartleby.yml")

    warnings = _diagnostic_warnings(caplog)
    assert len(warnings) == 1
    assert warnings[0].startswith("tabs.md: ")


def test_markwright_diagnostic_after_a_line_changing_shortcode_has_no_line(
    project: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A shortcode that expands to more lines shifts the body, so the label is the file."""
    shortcodes = project / "templates" / "shortcodes"
    shortcodes.mkdir(parents=True)
    (shortcodes / "three.html").write_text("one\n\ntwo\n\nthree\n", encoding="utf-8")
    (project / "content" / "tabs.md").write_text(
        "---\ntitle: Tabs\n---\n[% three %]\n\n[tab One]\n\nText.\n", encoding="utf-8"
    )
    with caplog.at_level("WARNING", logger="bartleby"):
        build(project / "bartleby.yml")

    warnings = _diagnostic_warnings(caplog)
    assert len(warnings) == 1
    assert warnings[0].startswith("tabs.md: ")


def test_markwright_diagnostic_after_a_line_changing_markdown_hook_has_no_line(
    project: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """An ``on_page_markdown`` hook that adds a line shifts the body; the label is the file."""
    (project / "content" / "tabs.md").write_text(_UNCLOSED_TAB_PAGE, encoding="utf-8")
    hooks_dir = project / "hooks"
    hooks_dir.mkdir()
    (hooks_dir / "prepend.py").write_text(
        "# ABOUTME: Test hook that prepends a line to one page's Markdown.\n"
        "# The build then cannot map the diagnostic's line back to the file.\n"
        "def on_page_markdown(markdown, page, config):\n"
        "    if page.title == 'Tabs':\n"
        "        return 'Added.\\n' + markdown\n"
        "    return markdown\n",
        encoding="utf-8",
    )
    with caplog.at_level("WARNING", logger="bartleby"):
        build(project / "bartleby.yml")

    warnings = _diagnostic_warnings(caplog)
    assert len(warnings) == 1
    assert warnings[0].startswith("tabs.md: ")


@pytest.mark.parametrize("strict", [False, True])
def test_markwright_diagnostic_never_fails_the_build(
    project: Path, monkeypatch: pytest.MonkeyPatch, strict: bool
) -> None:
    """A diagnostic stays a warning: ``bartleby build`` exits 0 with and without ``--strict``."""
    from bartleby.cli import main

    (project / "content" / "tabs.md").write_text(_UNCLOSED_TAB_PAGE, encoding="utf-8")
    monkeypatch.chdir(project)
    main(["build", "--strict"] if strict else ["build"])
    assert (project / "site" / "tabs" / "index.html").is_file()


_ICON_PAGE = "---\ntitle: Icons\n---\n\nAlert :octicons-alert-16: and check :lucide-check: here.\n"


@pytest.mark.parametrize("theme_name", [DEFAULT_THEME_NAME, material_theme().chain[0].name])
def test_icon_shortcodes_build_to_inline_svg_in_each_theme(
    tmp_path: Path, theme_name: str
) -> None:
    """Both bundled packs inline their SVG in the built page, with no image or remote URL."""
    config_path = _write_themed_project(tmp_path, f"  name: {theme_name}\n")
    (tmp_path / "content" / "icons.md").write_text(_ICON_PAGE, encoding="utf-8")

    build(config_path)

    html = (tmp_path / "site" / "icons" / "index.html").read_text(encoding="utf-8")
    body = html[html.index("Alert") : html.index("here.")]
    assert body.count('<span aria-hidden="true" class="mw-icon"><svg') == 2
    assert "<img" not in body
    assert "http" not in body.replace('xmlns="http://www.w3.org/2000/svg"', "")


def test_page_without_icon_shortcodes_is_unchanged_by_the_icons_extension(
    tmp_path: Path,
) -> None:
    """The icons extension is a no-op on a page that holds no shortcode."""
    outputs: list[str] = []
    for markwright_body in ("", "markwright:\n  disable: [icons]\n"):
        project = tmp_path / f"project-{len(outputs)}"
        project.mkdir()
        config_path = _write_themed_project(project, f"  name: {DEFAULT_THEME_NAME}\n")
        config_path.write_text(
            config_path.read_text(encoding="utf-8") + markwright_body, encoding="utf-8"
        )
        build(config_path)
        outputs.append((project / "site" / "index.html").read_text(encoding="utf-8"))
    assert outputs[0] == outputs[1]


def test_template_prints_a_float_custom_field(project: Path) -> None:
    """A float in the front matter reaches the template as the number the author wrote."""
    templates = project / "templates"
    templates.mkdir(exist_ok=True)
    (templates / "release.html").write_text(
        "<p>v{{ page.custom_metadata.version }}</p>", encoding="utf-8"
    )
    (project / "content" / "release.md").write_text(
        "---\ntitle: Release\ntemplate: release.html\nversion: 1.2\n---\n", encoding="utf-8"
    )
    build(project / "bartleby.yml")
    rendered = (project / "site" / "release" / "index.html").read_text(encoding="utf-8")
    assert "<p>v1.2</p>" in rendered


# --- warnings on BuildResult -------------------------------------------------


def test_build_result_carries_the_warnings_in_logged_order(
    project: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """``BuildResult.warnings`` is what the build logged, a hook's own warnings included."""
    (project / "content" / "tabs.md").write_text(
        _UNCLOSED_TAB_PAGE + "\n[x](gone.md)\n", encoding="utf-8"
    )
    (project / "hooks").mkdir(exist_ok=True)
    (project / "hooks" / "late.py").write_text(
        "import logging\n"
        "def on_shutdown():\n"
        "    logging.getLogger('bartleby.late').warning('done after %d', 2)\n",
        encoding="utf-8",
    )
    with caplog.at_level("WARNING", logger="bartleby"):
        result = build(project / "bartleby.yml")

    assert result.warnings == [
        record.getMessage() for record in caplog.records if record.levelname == "WARNING"
    ]
    assert any("[tab]" in message for message in result.warnings)
    assert any("gone.md" in message for message in result.warnings)
    assert result.warnings[-1] == "done after 2"

    # Each build starts from none.
    (project / "content" / "tabs.md").unlink()
    (project / "hooks" / "late.py").unlink()
    assert build(project / "bartleby.yml").warnings == []


def test_no_handler_is_left_after_a_build(project: Path) -> None:
    """The collector is attached for one build only, whether the build finishes or fails."""
    logger = logging.getLogger("bartleby")
    before = list(logger.handlers)
    build(project / "bartleby.yml")
    assert logger.handlers == before

    (project / "content" / "bad.md").write_text("[% no_such_card %]\n", encoding="utf-8")
    with pytest.raises(BuildError):
        build(project / "bartleby.yml")
    assert logger.handlers == before


@pytest.mark.parametrize(
    "arguments",
    ["'%d pages', 'many'", "'%c', 99999999", "'%s', Unprintable()"],
    ids=["type", "overflow", "str-raises"],
)
def test_malformed_log_call_in_a_hook_does_not_end_the_build(
    project: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    arguments: str,
) -> None:
    """A message that cannot be formatted is reported the way ``logging`` reports it."""
    # pytest's own handler on the root logger raises for such a message.
    monkeypatch.setattr(logging.getLogger("bartleby"), "propagate", False)
    (project / "hooks").mkdir(exist_ok=True)
    (project / "hooks" / "bad_log.py").write_text(
        "import logging\n"
        "class Unprintable:\n"
        "    def __str__(self):\n"
        "        raise AttributeError('no name')\n"
        "def on_startup(command):\n"
        f"    logging.getLogger('bartleby').warning({arguments})\n",
        encoding="utf-8",
    )
    result = build(project / "bartleby.yml")
    assert result.warnings == []
    stderr = capsys.readouterr().err
    assert "--- Logging error ---" in stderr
    assert "Traceback (most recent call last):" in stderr


_COLLISION_SITE = (
    "site: {title: T, url: https://example.com}\n"
    "content_types: {blog: {path: blog/posts, url_base: blog, taxonomies: [tags]}}\n"
    "taxonomies: {tags: {}}\n"
)


def _colliding_site(root: Path, files: dict[str, str]) -> Path:
    """Write a small site with a ``blog`` type, plus ``files``; return its config path."""
    for name, text in {"bartleby.yml": _COLLISION_SITE, **files}.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return root / "bartleby.yml"


def _collision_lines(config_path: Path, *, include_drafts: bool = False) -> list[str]:
    """Build a site that must fail and return its page errors as printed."""
    with pytest.raises(BuildError) as exc:
        build(config_path, include_drafts=include_drafts)
    return [format_page_error(error) for error in exc.value.errors]


_SAME = "---\nurl: /same/\n---\nText.\n"


def test_two_pages_on_one_url_fail_and_keep_the_previous_output(tmp_path: Path) -> None:
    """One error names both files and the fix, and the last good site stays as it was."""
    config_path = _colliding_site(tmp_path, {"content/a.md": "A.\n"})
    build(config_path)
    before = {path: path.read_bytes() for path in (tmp_path / "site").rglob("*") if path.is_file()}

    _colliding_site(tmp_path, {"content/a.md": _SAME, "content/b.md": _SAME})
    assert _collision_lines(config_path) == [
        "a.md: a.md and b.md have the same output URL, /same/ "
        "(fix: set a different `url` in the front matter of one of them)"
    ]
    after = {path: path.read_bytes() for path in (tmp_path / "site").rglob("*") if path.is_file()}
    assert after == before
    assert not list(tmp_path.glob(".bartleby-*"))


def test_three_pages_on_one_url_are_one_error(tmp_path: Path) -> None:
    """The error names all three, however each one spells the URL."""
    same = {f"content/{name}.md": _SAME for name in "ab"}
    config_path = _colliding_site(tmp_path, {**same, "content/same.md": "Text.\n"})
    assert _collision_lines(config_path) == [
        "a.md: a.md, b.md, and same.md have the same output URL, /same/ "
        "(fix: set a different `url` in the front matter of all but one of them)"
    ]


def test_collision_hint_offers_slug_only_where_a_slug_moves_the_page(tmp_path: Path) -> None:
    """Two posts with one file name can set ``slug``, and following the hint fixes the build."""
    config_path = _colliding_site(
        tmp_path,
        {
            "content/blog/posts/2025/trip.md": "One.\n",
            "content/blog/posts/2026/trip.md": "Two.\n",
        },
    )
    assert _collision_lines(config_path) == [
        "blog/posts/2025/trip.md: blog/posts/2025/trip.md and blog/posts/2026/trip.md have the "
        "same output URL, /blog/trip/ "
        "(fix: set a different `slug` or `url` in the front matter of one of them)"
    ]
    _colliding_site(tmp_path, {"content/blog/posts/2026/trip.md": "---\nslug: rome\n---\nTwo.\n"})
    build(config_path)
    assert (tmp_path / "site" / "blog" / "rome" / "index.html").is_file()


def test_file_beside_a_listing_intro_and_a_post_is_served_at_the_listing(
    tmp_path: Path,
) -> None:
    """The intro's directory holds a post too, and the build still copies the file."""
    files = {
        "bartleby.yml": "site: {title: T, url: https://example.com}\n"
        "content_types: {blog: {path: blog}}\n",
        "content/blog/index.md": "Welcome to the blog.\n",
        "content/blog/welcome.md": "---\ntitle: Welcome\n---\nHello.\n",
    }
    for name, text in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    (tmp_path / "content" / "blog" / "pic.png").write_bytes(b"png")
    build(tmp_path / "bartleby.yml")
    assert (tmp_path / "site" / "blog" / "pic.png").read_bytes() == b"png"


def test_slug_moves_a_page_on_the_path_based_default(tmp_path: Path) -> None:
    """A page outside every content type is written at its slugged URL and not at its file's."""
    config_path = _colliding_site(
        tmp_path, {"content/docs/setup.md": "---\nslug: install\n---\nSetup.\n"}
    )
    build(config_path)
    assert (tmp_path / "site" / "docs" / "install" / "index.html").is_file()
    assert not (tmp_path / "site" / "docs" / "setup").exists()


@pytest.mark.parametrize(
    "site_url", ["http://127.0.0.1:8000/", "https://example.com/", "https://example.com/sub/"]
)
def test_slugged_path_does_not_depend_on_the_site_address(tmp_path: Path, site_url: str) -> None:
    """``serve`` builds the same paths as ``build``: the site's address never moves a page."""
    config_path = _colliding_site(
        tmp_path,
        {
            "content/docs/setup.md": "---\nslug: install\n---\nSetup.\n",
            "content/blog/posts/first.md": "---\ntitle: First\nslug: hello\n---\nFirst.\n",
        },
    )
    build(config_path, overrides=[f"site.url={site_url}"])
    assert (tmp_path / "site" / "docs" / "install" / "index.html").is_file()
    assert (tmp_path / "site" / "blog" / "hello" / "index.html").is_file()


def test_two_pages_with_one_slug_in_a_directory_collide(tmp_path: Path) -> None:
    """The collision hint offers ``slug``, since a slug moves a page on the path-based default."""
    slugged = "---\nslug: install\n---\nText.\n"
    config_path = _colliding_site(
        tmp_path, {"content/docs/a.md": slugged, "content/docs/b.md": slugged}
    )
    assert _collision_lines(config_path) == [
        "docs/a.md: docs/a.md and docs/b.md have the same output URL, /docs/install/ "
        "(fix: set a different `slug` or `url` in the front matter of one of them)"
    ]


@pytest.mark.parametrize(
    ("files", "expected"),
    [
        (
            {"content/tags/index.md": "My tags.\n"},
            "tags/index.md: tags/index.md and the generated taxonomy page 'Tags' have the same "
            "output URL, /tags/ (fix: set a different `slug` or `url` in the front matter of "
            "tags/index.md)",
        ),
        (
            {"content/a.md": "---\nurl: /blog/\n---\n"},
            "a.md: a.md and the generated listing 'Blog' have the same output URL, /blog/ "
            "(fix: set a different `url` in the front matter of a.md)",
        ),
        (
            {"bartleby.yml": _COLLISION_SITE.replace("blog: {path", "tags: {path")},
            "bartleby.yml: the generated taxonomy page 'Tags' and the generated listing 'Tags' "
            "have the same output URL, /tags/ "
            "(fix: rename the content type `tags` or the taxonomy of that name)",
        ),
        (
            {"content/blog/posts/a.md": "---\ntags: ['!!!']\n---\n"},
            "bartleby.yml: the generated taxonomy page 'Tags' and the generated taxonomy page "
            "'Tags: !!!' have the same output URL, /tags/ "
            "(fix: rename the term '!!!' in the pages that use it)",
        ),
        (
            {
                "bartleby.yml": _COLLISION_SITE.replace("tags: {}", "tags: {slug_format: x}"),
                "content/blog/posts/a.md": "---\ntags: [a, b]\n---\n",
            },
            "bartleby.yml: the generated taxonomy page 'Tags: a' and the generated taxonomy page "
            "'Tags: b' have the same output URL, /tags/x/ "
            "(fix: put `{slug}` in `taxonomies.tags.slug_format`)",
        ),
        (
            {
                "bartleby.yml": _COLLISION_SITE.replace(
                    "url_base: blog",
                    "url_base: blog, pagination: {enabled: true, per_page: 1, url_format: more}",
                ),
                **{f"content/blog/posts/{name}.md": "Text.\n" for name in "abc"},
            },
            "bartleby.yml: the generated listing 'Blog' (page 2) and the generated listing 'Blog' "
            "(page 3) have the same output URL, /blog/more/ "
            "(fix: put `{page}` in `content_types.blog.pagination.url_format`)",
        ),
    ],
    ids=["taxonomy-index", "listing", "type-and-taxonomy", "empty-slug", "slug-format", "page"],
)
def test_collision_with_a_generated_page_names_it(
    tmp_path: Path, files: dict[str, str], expected: str
) -> None:
    """A page Bartleby generates counts, and the fix is one the author can make."""
    lines = _collision_lines(_colliding_site(tmp_path, {"content/index.md": "Home.\n", **files}))
    assert lines[0] == expected


def test_colliding_draft_counts_only_when_drafts_are_built(tmp_path: Path) -> None:
    """A draft may hold a published page's URL until it is built beside it."""
    draft = "---\nurl: /a/\ndraft: true\n---\nB.\n"
    config_path = _colliding_site(tmp_path, {"content/a.md": "A.\n", "content/b.md": draft})
    build(config_path)
    assert _collision_lines(config_path, include_drafts=True) == [
        "a.md: a.md and b.md have the same output URL, /a/ "
        "(fix: set a different `url` in the front matter of one of them)"
    ]


@pytest.mark.parametrize("shape", ["blog", "docs"])
def test_shipped_sites_build_with_no_warning_and_no_collision(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, shape: str
) -> None:
    """Paginated listings, scoped and global terms, and ``404.html`` each have their own URL."""
    if shape == "docs":
        source = Path(__file__).parent.parent / "docs"
        shutil.copytree(source, tmp_path / shape, ignore=shutil.ignore_patterns("site"))
    else:
        monkeypatch.chdir(tmp_path)
        main(["new", "site", shape, "--blog"])
        (tmp_path / shape / "content" / "blog" / "index.md").write_text("Hello.\n", "utf-8")
        replace_top_level_keys(
            tmp_path / shape / "bartleby.yml",
            "content_types:\n  blog:\n    path: blog/posts\n    taxonomies: [tags]\n"
            "    pagination: {enabled: true, per_page: 1}\n",
        )
        for name in ("one", "two"):
            post = f"---\ntitle: {name}\ndate: 2026-01-01\ntags: [{name}]\n---\nText.\n"
            (tmp_path / shape / "content" / "blog" / "posts" / f"{name}.md").write_text(post)
    config_path = tmp_path / shape / "bartleby.yml"
    result = build(config_path)
    assert result.warnings == []

    pages = render_content(config_path).pages
    slugs = {
        slugify(value)
        for page in pages
        if page.content_type_name
        for value in page.taxonomy_values.get("tags", [])
    }
    term_pages = {
        path.parent.name for path in (config_path.parent / "site" / "tags").glob("*/index.html")
    }
    assert term_pages == slugs


@pytest.mark.parametrize("url", ["/x/../about/", "/./about/", "/../about/", "../../about"])
def test_dot_segments_in_a_url_do_not_hide_a_collision(tmp_path: Path, url: str) -> None:
    """``.`` and ``..`` resolve as a browser resolves them, so the pages share ``/about/``."""
    config_path = _colliding_site(
        tmp_path,
        {"content/about.md": "About.\n", "content/b.md": f"---\nurl: {url}\n---\nOther.\n"},
    )
    assert _collision_lines(config_path) == [
        "about.md: about.md and b.md have the same output URL, /about/ "
        "(fix: set a different `url` in the front matter of one of them)"
    ]


@pytest.mark.parametrize(
    "front_matter",
    [
        "url: ../../escaped",
        "url: /../../escaped/",
        "slug: ../../escaped",
        "url_base: ../../escaped",
    ],
)
def test_no_front_matter_field_writes_outside_the_output(
    tmp_path: Path, front_matter: str
) -> None:
    """A leading ``..`` stops at the site root: the page, its variant, and its image stay in."""
    project = tmp_path / "outer" / "project"
    post = "content/blog/posts/trip/index.md"
    config_path = _colliding_site(
        project,
        {post: f"---\n{front_matter}\n---\nText.\n", "content/blog/posts/trip/map.svg": ""},
    )
    before = {path for path in tmp_path.rglob("*") if path.is_file()}
    build(config_path)
    written = {path for path in tmp_path.rglob("*") if path.is_file()} - before
    assert all(path.is_relative_to(project / "site") for path in written)
    (image,) = (project / "site").rglob("map.svg")
    assert "escaped" in image.as_posix()
    assert (image.parent / "index.html").is_file()
    assert (image.parent / "index.md").is_file()


def test_slug_format_that_climbs_out_of_its_taxonomy_is_a_collision(tmp_path: Path) -> None:
    """Both scopes' term pages stop at the site root, and nothing is written."""
    project = tmp_path / "outer" / "project"
    config = _COLLISION_SITE.replace("tags: {}", "tags: {slug_format: '../../../../{slug}'}")
    post = "---\ntags: [escaped]\n---\nText.\n"
    files = {"bartleby.yml": config, "content/blog/posts/a.md": post}
    (line,) = _collision_lines(_colliding_site(project, files))
    assert line.endswith("(fix: remove the `..` from `taxonomies.tags.slug_format`)")
    assert not list(tmp_path.rglob("escaped"))


_FEED_SITE = _COLLISION_SITE.replace("taxonomies: [tags]}", "taxonomies: [tags], feeds: [rss]}")


def _shared_path_warnings(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    files: dict[str, str],
    *,
    strict: bool = False,
) -> list[str]:
    """Build a site with an about page plus ``files``; return the shared path warnings."""
    config_path = _colliding_site(
        tmp_path, {"bartleby.yml": _FEED_SITE, "content/about.md": "About.\n", **files}
    )
    with caplog.at_level("WARNING", logger="bartleby"):
        build(config_path, strict=strict)
    return [
        record.getMessage()
        for record in caplog.records
        if "are both written" in record.getMessage()
    ]


def _static_wins(label: str, other: str, target: str) -> str:
    return (
        f"{label} and {other} are both written to {target}; {label} wins "
        f"(fix: move {label} to a path the build does not write, or delete it)"
    )


def _generated_wins(label: str, target: str) -> str:
    return (
        f"{label} and the generated {target} are both written to {target}; the generated "
        f"{target} wins (fix: move {label} to a path the build does not write, or delete it)"
    )


def test_static_file_on_a_page_path_warns_and_wins(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    warnings = _shared_path_warnings(
        tmp_path, caplog, {"static/about/index.html": "<p>static about</p>"}
    )
    assert warnings == [_static_wins("static/about/index.html", "about.md", "about/index.html")]
    written = (tmp_path / "site" / "about" / "index.html").read_text(encoding="utf-8")
    assert written == "<p>static about</p>"


def test_colocated_file_on_a_page_path_warns_and_wins(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """A co-located ``index.html`` lands on its page's own file."""
    warnings = _shared_path_warnings(
        tmp_path,
        caplog,
        {"content/guide/index.md": "Guide.\n", "content/guide/index.html": "<p>raw</p>"},
    )
    assert warnings == [
        _static_wins("content/guide/index.html", "guide/index.md", "guide/index.html")
    ]
    assert (tmp_path / "site" / "guide" / "index.html").read_text(encoding="utf-8") == "<p>raw</p>"


def test_static_404_warns_and_wins(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    warnings = _shared_path_warnings(tmp_path, caplog, {"static/404.html": "<p>lost</p>"})
    assert warnings == [_static_wins("static/404.html", "the 404 page", "404.html")]
    assert (tmp_path / "site" / "404.html").read_text(encoding="utf-8") == "<p>lost</p>"


@pytest.mark.parametrize(
    "target",
    [
        "sitemap.xml",
        "llms.txt",
        "feed.xml",
        "schema.json",
        "search/search_index.json",
        "about/index.md",
    ],
)
def test_static_file_on_a_generated_path_warns_and_loses(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, target: str
) -> None:
    warnings = _shared_path_warnings(tmp_path, caplog, {f"static/{target}": "static text"})
    assert warnings == [_generated_wins(f"static/{target}", target)]
    assert (tmp_path / "site" / target).read_text(encoding="utf-8") != "static text"


def test_static_llms_txt_is_quiet_when_the_build_writes_none(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    site = _FEED_SITE + "ai: {llms_txt: false}\n"
    config_path = _colliding_site(
        tmp_path, {"bartleby.yml": site, "static/llms.txt": "mine", "content/about.md": "A.\n"}
    )
    with caplog.at_level("WARNING", logger="bartleby"):
        build(config_path)
    assert "are both written" not in caplog.text
    assert (tmp_path / "site" / "llms.txt").read_text(encoding="utf-8") == "mine"


@pytest.mark.parametrize("name", ["robots.txt", "files/report.pdf"])
def test_static_file_nothing_else_writes_is_quiet(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, name: str
) -> None:
    """``static/robots.txt`` is the documented override, and a free path clashes with nothing."""
    assert _shared_path_warnings(tmp_path, caplog, {f"static/{name}": "mine"}) == []
    assert (tmp_path / "site" / name).read_text(encoding="utf-8") == "mine"


def test_static_and_colocated_file_on_one_page_path_name_the_colocated_winner(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """The co-located file is copied after the static one, so both warnings name it."""
    warnings = _shared_path_warnings(
        tmp_path,
        caplog,
        {
            "content/guide/index.md": "Guide.\n",
            "content/guide/index.html": "<p>bundle</p>",
            "static/guide/index.html": "<p>static</p>",
        },
    )
    assert warnings == [
        "static/guide/index.html and content/guide/index.html are both written to "
        "guide/index.html; content/guide/index.html wins (fix: move static/guide/index.html "
        "to a path the build does not write, or delete it)",
        _static_wins("content/guide/index.html", "guide/index.md", "guide/index.html"),
    ]
    written = (tmp_path / "site" / "guide" / "index.html").read_text(encoding="utf-8")
    assert written == "<p>bundle</p>"


def _root_bundle_site(tmp_path: Path, files: dict[str, str]) -> Path:
    """Write a site whose one root page is ``content/index.md``, plus ``files``."""
    return _colliding_site(
        tmp_path, {"bartleby.yml": _FEED_SITE, "content/index.md": "Home.\n", **files}
    )


def test_colocated_robots_txt_warns_that_the_generated_one_wins(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    config_path = _root_bundle_site(tmp_path, {"content/robots.txt": "mine"})
    with caplog.at_level("WARNING", logger="bartleby"):
        build(config_path)
    assert _generated_wins("content/robots.txt", "robots.txt") in caplog.messages
    assert (tmp_path / "site" / "robots.txt").read_text(encoding="utf-8") != "mine"


def test_colocated_robots_txt_beside_a_static_one_is_quiet(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """With ``static/robots.txt`` the build writes no robots.txt, so nothing is replaced."""
    config_path = _root_bundle_site(
        tmp_path, {"content/robots.txt": "bundle", "static/robots.txt": "static"}
    )
    with caplog.at_level("WARNING", logger="bartleby"):
        build(config_path)
    assert "are both written" not in caplog.text


def test_shared_path_warning_does_not_fail_a_strict_build(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    warnings = _shared_path_warnings(
        tmp_path, caplog, {"static/sitemap.xml": "static"}, strict=True
    )
    assert len(warnings) == 1


_HIDDEN_POST = (
    "---\n"
    'title: "Secret Post"\n'
    "date: 2026-03-05\n"
    "hidden: true\n"
    "tags:\n  - secret-tag\n  - python\n"
    "---\n\nThe hidden body.\n"
)


def _add_hidden_post(project: Path, text: str = _HIDDEN_POST) -> Path:
    """Write ``blog/posts/secret.md`` into the sample project and return its path."""
    post = project / "content" / "blog" / "posts" / "secret.md"
    post.write_text(text, encoding="utf-8")
    return post


def test_build_fails_on_a_hidden_value_that_is_not_a_boolean(project: Path) -> None:
    """``hidden: maybe`` is a metadata error that names the file and the hint."""
    _add_hidden_post(project, "---\ntitle: S\nhidden: maybe\n---\n")
    with pytest.raises(BuildError) as exc:
        build(project / "bartleby.yml")
    (error,) = exc.value.errors
    assert error.file_path == "blog/posts/secret.md"
    assert error.message == (
        "hidden: 'maybe' is not a boolean (fix: use true or false without quotes)"
    )


def test_hidden_page_is_written_to_its_url(project: Path) -> None:
    """A hidden page is built like any published page."""
    _add_hidden_post(project)
    build(project / "bartleby.yml")
    page = project / "site" / "blog" / "posts" / "secret" / "index.html"
    assert "The hidden body." in page.read_text(encoding="utf-8")


def test_hidden_page_keeps_its_json_ld_and_markdown_variant(project: Path) -> None:
    """A hidden page is published: its HTML carries JSON-LD and its ``.md`` variant is written."""
    _add_hidden_post(project)
    build(project / "bartleby.yml")
    page_dir = project / "site" / "blog" / "posts" / "secret"
    assert '"headline": "Secret Post"' in (page_dir / "index.html").read_text(encoding="utf-8")
    assert "The hidden body." in (page_dir / "index.md").read_text(encoding="utf-8")


def test_link_to_a_hidden_page_resolves(project: Path, caplog: pytest.LogCaptureFixture) -> None:
    """A ``.md`` link to a hidden page resolves to its URL, even under ``strict``."""
    _add_hidden_post(project)
    post = project / "content" / "blog" / "posts" / "first-post.md"
    post.write_text(
        post.read_text(encoding="utf-8") + "\nSee [the secret](secret.md).\n", encoding="utf-8"
    )
    with caplog.at_level("WARNING", logger="bartleby"):
        build(project / "bartleby.yml", strict=True)
    rendered = (project / "site" / "blog" / "posts" / "first-post" / "index.html").read_text(
        encoding="utf-8"
    )
    assert 'href="/blog/posts/secret/"' in rendered
    assert "secret.md" not in caplog.text


def test_page_that_is_both_draft_and_hidden_is_not_built(project: Path) -> None:
    """The draft rule wins: a draft that is also hidden is not written."""
    _add_hidden_post(
        project, _HIDDEN_POST.replace("hidden: true\n", "hidden: true\ndraft: true\n")
    )
    build(project / "bartleby.yml")
    assert not (project / "site" / "blog" / "posts" / "secret").exists()


@pytest.mark.parametrize("theme", ["material", DEFAULT_THEME_NAME])
def test_rendered_nav_holds_no_link_to_a_hidden_page(project: Path, theme: str) -> None:
    """Automatic navigation in either bundled theme leaves the hidden page out."""
    replace_top_level_keys(project / "bartleby.yml", f"theme:\n  name: {theme}\n")
    (project / "content" / "secret.md").write_text(
        "---\ntitle: Secret Page\nhidden: true\n---\n\nHidden.\n", encoding="utf-8"
    )
    build(project / "bartleby.yml")
    site = project / "site"
    assert (site / "secret" / "index.html").exists()
    for page in (site / "index.html", site / "about" / "index.html"):
        assert 'href="/secret/"' not in page.read_text(encoding="utf-8"), page
    assert 'href="/about/"' in (site / "index.html").read_text(encoding="utf-8")


def test_build_json_carries_the_hidden_nav_target_warning(
    project: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """An explicit nav entry naming a hidden page is a warning in the ``build`` JSON."""
    (project / "content" / "secret.md").write_text(
        "---\ntitle: Secret Page\nhidden: true\n---\n\nHidden.\n", encoding="utf-8"
    )
    replace_top_level_keys(
        project / "bartleby.yml", "nav:\n  - Home: index.md\n  - Secret: secret.md\n"
    )
    monkeypatch.chdir(project)
    main(["--output", "json", "build"])
    payload = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert payload["status"] == "success"
    assert {
        "message": "nav entry 'Secret' is left out: content/secret.md is hidden; "
        "remove `hidden` from the page or remove the entry"
    } in payload["warnings"]


_DRAFT_INTRO = "---\ndraft: true\n---\nThe draft intro text.\n"
_FIRST_POST = "---\ntitle: First\n---\nFirst.\n"


def _draft_intro_site(root: Path, files: dict[str, str] | None = None) -> Path:
    """Write a ``blog`` site whose intro is a draft, plus ``files``; return its config path.

    With no ``files`` the one post is ``blog/posts/first.md``.
    """
    return _colliding_site(
        root,
        {"content/blog/index.md": _DRAFT_INTRO}
        | (files or {"content/blog/posts/first.md": _FIRST_POST}),
    )


@pytest.mark.parametrize(("include_drafts", "shown"), [(False, False), (True, True)])
def test_draft_intro_is_on_the_listing_only_with_drafts(
    tmp_path: Path, include_drafts: bool, shown: bool
) -> None:
    """The listing is built either way, and carries the draft intro only with drafts."""
    build(_draft_intro_site(tmp_path), include_drafts=include_drafts)
    listing = (tmp_path / "site" / "blog" / "index.html").read_text(encoding="utf-8")
    assert ">First<" in listing
    assert ("The draft intro text." in listing) is shown


@pytest.mark.parametrize("include_drafts", [False, True])
def test_file_beside_a_draft_intro_is_at_the_listing_url(
    tmp_path: Path, include_drafts: bool
) -> None:
    """A draft intro, a post, and an image in one directory build, image at ``/blog/``."""
    config_path = _draft_intro_site(
        tmp_path,
        {
            "bartleby.yml": _COLLISION_SITE.replace("blog/posts", "blog"),
            "content/blog/first.md": _FIRST_POST,
            "content/blog/hero.svg": "<svg/>",
        },
    )
    build(config_path, include_drafts=include_drafts)
    assert (tmp_path / "site" / "blog" / "hero.svg").read_text(encoding="utf-8") == "<svg/>"
    assert (tmp_path / "site" / "blog" / "first" / "index.html").is_file()


@pytest.mark.parametrize(("include_drafts", "reported"), [(False, False), (True, True)])
def test_broken_link_in_a_draft_intro_is_reported_only_with_drafts(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, include_drafts: bool, reported: bool
) -> None:
    """A normal build never reads the draft intro, so its broken link is not reported."""
    config_path = _draft_intro_site(
        tmp_path,
        {
            "content/blog/index.md": _DRAFT_INTRO + "\n[gone](gone.md)\n",
            "content/blog/posts/first.md": _FIRST_POST,
        },
    )
    with caplog.at_level(logging.WARNING, logger="bartleby"):
        build(config_path, include_drafts=include_drafts)
    assert ("gone.md" in caplog.text) is reported
