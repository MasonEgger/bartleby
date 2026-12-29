# ABOUTME: Tests for content quality linting (broken links, missing desc, orphans).
# Covers the structured findings and the opt-in --check-external behaviour.

from __future__ import annotations

import contextlib
from pathlib import Path
from typing import TYPE_CHECKING

from bartleby.cli import main
from bartleby.config import BartlebyConfig, load_config
from bartleby.content import Page
from bartleby.linting import Finding, lint_site

if TYPE_CHECKING:
    import pytest


def _page(
    source: str,
    output_url: str,
    *,
    description: str | None = "A description.",
    rendered_content: str = "",
    content_type_name: str | None = "blog",
) -> Page:
    page = Page(
        source_path=Path(source),
        abs_source_path=Path("/abs") / source,
        title=source,
        description=description,
        content_type_name=content_type_name,
    )
    page.output_url = output_url
    page.rendered_content = rendered_content
    return page


def test_broken_crossref_detected() -> None:
    """A ``.md`` link with no matching page yields a broken-crossref finding."""
    page = _page(
        "blog/posts/foo.md",
        "/blog/posts/foo/",
        rendered_content='<a href="missing.md">missing</a>',
    )
    findings = lint_site([page], _config(), Path("/content"))
    crossref = [f for f in findings if f.rule == "broken-crossref"]
    assert len(crossref) == 1
    assert crossref[0].severity == "error"
    assert crossref[0].file == "blog/posts/foo.md"
    assert "missing.md" in crossref[0].message
    assert crossref[0].fixable is False


def test_valid_crossref_not_flagged() -> None:
    """A resolvable ``.md`` link produces no broken-crossref finding."""
    target = _page("blog/posts/bar.md", "/blog/posts/bar/")
    page = _page(
        "blog/posts/foo.md",
        "/blog/posts/foo/",
        rendered_content='<a href="bar.md">bar</a>',
    )
    findings = lint_site([page, target], _config(), Path("/content"))
    assert [f for f in findings if f.rule == "broken-crossref"] == []


def test_missing_description_detected() -> None:
    """A page with no description yields a missing-description finding."""
    page = _page("blog/posts/foo.md", "/blog/posts/foo/", description=None)
    findings = lint_site([page], _config(), Path("/content"))
    missing = [f for f in findings if f.rule == "missing-description"]
    assert len(missing) == 1
    assert missing[0].severity == "warning"
    assert missing[0].file == "blog/posts/foo.md"


def test_present_description_not_flagged() -> None:
    """A page with a description produces no missing-description finding."""
    page = _page("blog/posts/foo.md", "/blog/posts/foo/", description="Set.")
    findings = lint_site([page], _config(), Path("/content"))
    assert [f for f in findings if f.rule == "missing-description"] == []


def test_orphan_page_detected() -> None:
    """A page with no inbound links and not in nav yields an orphan finding."""
    orphan = _page("guides/lonely.md", "/guides/lonely/", content_type_name=None)
    linker = _page(
        "guides/hub.md",
        "/guides/hub/",
        rendered_content='<a href="/guides/hub/">self</a>',
        content_type_name=None,
    )
    findings = lint_site(
        [orphan, linker], _config(nav=[{"Hub": "guides/hub.md"}]), Path("/content")
    )
    orphans = [f for f in findings if f.rule == "orphaned-page"]
    assert [f.file for f in orphans] == ["guides/lonely.md"]
    assert all(f.severity == "warning" for f in orphans)
    assert "nav" in orphans[0].hint


def test_post_on_a_listing_in_nav_is_not_orphan() -> None:
    """A post shows on its content type's generated listing, so a listing in nav reaches it."""
    post = _page("blog/posts/lonely.md", "/blog/posts/lonely/")
    findings = lint_site([post], _config(nav=[{"Blog": "blog/"}]), Path("/content"))
    assert [f for f in findings if f.rule == "orphaned-page"] == []


def test_post_on_a_listing_linked_from_a_page_is_not_orphan() -> None:
    """A link to the listing page reaches every post on it."""
    post = _page("blog/posts/lonely.md", "/blog/posts/lonely/")
    home = _page(
        "index.md",
        "/",
        rendered_content='<a href="/blog/">the blog</a>',
        content_type_name=None,
    )
    findings = lint_site([post, home], _config(nav=[{"Home": "index.md"}]), Path("/content"))
    assert [f for f in findings if f.rule == "orphaned-page"] == []


def test_post_whose_listing_is_unreachable_names_the_listing() -> None:
    """A post is an orphan when nothing reaches its listing, and the fix names the listing."""
    post = _page("blog/posts/lonely.md", "/blog/posts/lonely/")
    home = _page("index.md", "/", content_type_name=None)
    findings = lint_site([post, home], _config(nav=[{"Home": "index.md"}]), Path("/content"))
    orphans = [f for f in findings if f.rule == "orphaned-page"]
    assert [f.file for f in orphans] == ["blog/posts/lonely.md"]
    assert "/blog/" in orphans[0].message
    assert orphans[0].hint.startswith("add /blog/ under nav:")


def test_linked_page_is_not_orphan() -> None:
    """A page that another page links to is not reported as an orphan."""
    target = _page("blog/posts/target.md", "/blog/posts/target/")
    linker = _page(
        "blog/posts/hub.md",
        "/blog/posts/hub/",
        rendered_content='<a href="/blog/posts/target/">go</a>',
    )
    findings = lint_site(
        [target, linker], _config(nav=[{"Hub": "blog/posts/hub.md"}]), Path("/content")
    )
    orphans = [f.file for f in findings if f.rule == "orphaned-page"]
    assert "blog/posts/target.md" not in orphans


def test_check_external_off_by_default() -> None:
    """External links are not checked unless --check-external is requested.

    The default call must not produce any broken-external findings even when an
    external link is present, and must not attempt any network access.
    """
    page = _page(
        "blog/posts/foo.md",
        "/blog/posts/foo/",
        rendered_content='<a href="https://example.invalid/missing">ext</a>',
    )
    findings = lint_site([page], _config(), Path("/content"))
    assert [f for f in findings if f.rule == "broken-external"] == []


def test_check_external_opt_in_invokes_checker() -> None:
    """With check_external=True, the external checker is consulted per URL."""
    page = _page(
        "blog/posts/foo.md",
        "/blog/posts/foo/",
        rendered_content='<a href="https://example.com/page">ext</a>',
    )
    seen: list[str] = []

    def checker(url: str) -> bool:
        seen.append(url)
        return False

    findings = lint_site(
        [page], _config(), Path("/content"), check_external=True, external_checker=checker
    )
    assert "https://example.com/page" in seen
    external = [f for f in findings if f.rule == "broken-external"]
    assert len(external) == 1
    assert external[0].severity == "error"


def test_finding_is_structured() -> None:
    """A Finding carries severity, rule, file, message, and fixable fields."""
    finding = Finding(
        severity="warning",
        rule="orphaned-page",
        file="blog/posts/old.md",
        message="not linked",
    )
    assert finding.fixable is False
    assert finding.to_dict()["rule"] == "orphaned-page"


def _config(nav: list[dict[str, object]] | None = None) -> BartlebyConfig:
    """The sample site's config; ``nav`` replaces its automatic navigation when given."""
    sample = Path(__file__).parent / "fixtures" / "site" / "bartleby.yml"
    config = load_config(sample)
    config.nav = nav
    return config


def _render_warnings(caplog: pytest.LogCaptureFixture) -> list[str]:
    """The bartleby WARNING lines a markwright diagnostic produced (they carry a fix)."""
    return [
        record.getMessage()
        for record in caplog.records
        if record.levelname == "WARNING" and "(fix: " in record.getMessage()
    ]


def _run(argv: list[str]) -> None:
    """Run the CLI; lint exits 1 when it has findings, which these tests do not inspect."""
    with contextlib.suppress(SystemExit):
        main(argv)


def test_lint_and_export_print_the_build_diagnostic_warning(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """``lint`` and ``export --include-html`` log the same single warning ``build`` does."""
    monkeypatch.chdir(tmp_path)
    main(["new", "site", "mysite"])
    monkeypatch.chdir(tmp_path / "mysite")
    (tmp_path / "mysite" / "content" / "tabs.md").write_text(
        '---\ntitle: "Tabs"\ndescription: "d"\n---\n\nIntro.\n\n[tab One]\n\nText.\n',
        encoding="utf-8",
    )

    printed: list[list[str]] = []
    for argv in (["build"], ["lint"], ["export", "--include-html"]):
        caplog.clear()
        with caplog.at_level("WARNING", logger="bartleby"):
            _run(argv)
        printed.append(_render_warnings(caplog))

    build_lines, lint_lines, export_lines = printed
    assert len(build_lines) == 1
    assert build_lines[0].startswith("tabs.md:8: ")
    assert lint_lines == build_lines
    assert export_lines == build_lines


def _orphans_beside_a_hub(*pages: Page) -> list[str]:
    """Lint ``pages`` with a nav that holds only ``guides/hub.md`` and return the orphans."""
    hub = _page("guides/hub.md", "/guides/hub/", content_type_name=None)
    findings = lint_site([hub, *pages], _config(nav=[{"Hub": "guides/hub.md"}]), Path("/content"))
    return [finding.file for finding in findings if finding.rule == "orphaned-page"]


def test_hidden_page_nothing_links_to_is_not_an_orphan() -> None:
    """A hidden page is off the lists on purpose, so the orphan rule skips it."""
    hidden = _page("guides/secret.md", "/guides/secret/", content_type_name=None)
    hidden.hidden = True
    assert _orphans_beside_a_hub(hidden) == []


def test_page_linked_only_from_a_hidden_page_is_reachable() -> None:
    """A link from a hidden page is a real link, so its target is not an orphan."""
    hidden = _page(
        "guides/secret.md",
        "/guides/secret/",
        rendered_content='<a href="/guides/deep/">deep</a>',
        content_type_name=None,
    )
    hidden.hidden = True
    deep = _page("guides/deep.md", "/guides/deep/", content_type_name=None)
    assert _orphans_beside_a_hub(hidden, deep) == []
