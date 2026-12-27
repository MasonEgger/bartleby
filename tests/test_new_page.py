# ABOUTME: Tests for `bartleby new page`: the page file, its nav entry, and the rerun contract.
# Covers --dir, comment preservation in bartleby.yml, --output json, slug clashes, and a build.

from __future__ import annotations

import json
from typing import TYPE_CHECKING

import pytest
import yaml

from bartleby.build import build
from bartleby.cli import main
from bartleby.content import parse_front_matter
from bartleby.output import NewPageOutput, render

if TYPE_CHECKING:
    from pathlib import Path

SAMPLE = """\
site:
  title: Sample
  url: https://example.com

# The pages in the sidebar.
nav:
  - Home: index.md
"""

HOME = '---\ntitle: "Home"\ndescription: "The home page."\n---\n\nWelcome.\n'


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A tmp_path project with an explicit nav and a home page; the cwd is moved into it."""
    (tmp_path / "bartleby.yml").write_text(SAMPLE, encoding="utf-8")
    content = tmp_path / "content"
    content.mkdir()
    (content / "index.md").write_text(HOME, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _nav(project: Path) -> list[dict[str, str]]:
    parsed = yaml.safe_load((project / "bartleby.yml").read_text(encoding="utf-8"))
    nav: list[dict[str, str]] = parsed["nav"]
    return nav


def _last_json(capsys: pytest.CaptureFixture[str]) -> dict[str, object]:
    payload: dict[str, object] = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    return payload


def test_new_page_writes_the_page_and_appends_its_nav_entry(project: Path) -> None:
    """The page lands under content/ with its title, and nav gains a link to it."""
    main(["new", "page", "My Page"])

    page = project / "content" / "my-page.md"
    metadata, _ = parse_front_matter(page.read_text(encoding="utf-8"))
    assert metadata["title"] == "My Page"
    assert _nav(project) == [{"Home": "index.md"}, {"My Page": "my-page.md"}]
    assert "# The pages in the sidebar." in (project / "bartleby.yml").read_text(encoding="utf-8")


def test_new_page_dir_writes_under_that_directory(project: Path) -> None:
    """--dir puts the page in content/<DIR>/ and the nav entry points at that path."""
    main(["new", "page", "My Page", "--dir", "guides"])

    assert (project / "content" / "guides" / "my-page.md").is_file()
    assert _nav(project)[-1] == {"My Page": "guides/my-page.md"}


def test_new_page_title_with_yaml_characters_round_trips(project: Path) -> None:
    """A quote or colon in the title reaches the front matter and nav unchanged."""
    main(["new", "page", 'Setup: the "fast" way'])

    page = project / "content" / "setup-the-fast-way.md"
    metadata, _ = parse_front_matter(page.read_text(encoding="utf-8"))
    assert metadata["title"] == 'Setup: the "fast" way'
    assert _nav(project)[-1] == {'Setup: the "fast" way': "setup-the-fast-way.md"}


def test_new_page_rerun_keeps_the_edited_page_and_adds_no_second_entry(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A second run with the same title leaves an edited page alone and says so."""
    main(["new", "page", "My Page"])
    page = project / "content" / "my-page.md"
    edited = '---\ntitle: "My Page"\n---\n\nMy own words.\n'
    page.write_text(edited, encoding="utf-8")
    config_before = (project / "bartleby.yml").read_text(encoding="utf-8")
    capsys.readouterr()

    main(["new", "page", "My Page"])

    assert page.read_text(encoding="utf-8") == edited
    assert (project / "bartleby.yml").read_text(encoding="utf-8") == config_before
    out = capsys.readouterr().out
    assert "already exists" in out
    assert "left unchanged" in out


def test_new_page_rerun_restores_a_removed_nav_entry(project: Path) -> None:
    """A rerun after the nav entry was removed appends it again and keeps the page."""
    main(["new", "page", "My Page"])
    (project / "bartleby.yml").write_text(SAMPLE, encoding="utf-8")

    main(["new", "page", "My Page"])

    assert _nav(project) == [{"Home": "index.md"}, {"My Page": "my-page.md"}]


def test_new_page_finds_an_entry_inside_a_nav_section(project: Path) -> None:
    """A page already linked from a nav section gets no second, top-level entry."""
    sectioned = SAMPLE + "  - Guides:\n      - My Page: guides/my-page.md\n"
    (project / "bartleby.yml").write_text(sectioned, encoding="utf-8")

    main(["new", "page", "My Page", "--dir", "guides"])

    assert (project / "bartleby.yml").read_text(encoding="utf-8") == sectioned


@pytest.mark.parametrize(
    ("directory_target", "subdir"),
    [("guides/", "guides"), ("guides/", "guides/setup"), ("/guides/", "guides")],
)
def test_new_page_under_a_nav_directory_target_adds_no_entry(
    project: Path, directory_target: str, subdir: str
) -> None:
    """A `dir/` nav target expands into a section that already lists the page."""
    with_directory = SAMPLE + f"  - Guides: {directory_target}\n"
    (project / "bartleby.yml").write_text(with_directory, encoding="utf-8")

    main(["new", "page", "My Page", "--dir", subdir])

    assert (project / "bartleby.yml").read_text(encoding="utf-8") == with_directory


@pytest.mark.parametrize(
    ("blog_path", "subdir"), [("docs/blog", "docs"), ("guides/a/blog", "guides/a")]
)
def test_new_page_under_a_listing_directory_gets_its_own_entry(
    project: Path, blog_path: str, subdir: str
) -> None:
    """A directory that is or holds a content-type path is a plain link, so the page needs one."""
    nav_target = subdir.split("/")[0] + "/"
    (project / "bartleby.yml").write_text(
        SAMPLE + f"  - Docs: {nav_target}\n" + f"content_types:\n  blog:\n    path: {blog_path}\n",
        encoding="utf-8",
    )

    main(["new", "page", "Setup", "--dir", subdir])

    assert _nav(project)[-1] == {"Setup": f"{subdir}/setup.md"}
    build(project / "bartleby.yml")
    home_html = (project / "site" / "index.html").read_text(encoding="utf-8")
    assert home_html.count(f'<a href="/{subdir}/setup/" class="nav-link"') == 1


def test_new_page_nav_entry_is_a_target_the_build_accepts(project: Path) -> None:
    """The appended entry names the file just written, so the nav links it."""
    main(["new", "page", "My Page"])

    main(["validate"])
    build(project / "bartleby.yml")
    html = (project / "site" / "index.html").read_text(encoding="utf-8")
    assert '<a href="/my-page/" class="nav-link"' in html


def test_new_page_under_a_nav_directory_target_builds_one_link(project: Path) -> None:
    """The built nav links a page under a `dir/` target once."""
    (project / "bartleby.yml").write_text(SAMPLE + "  - Guides: guides/\n", encoding="utf-8")
    main(["new", "page", "Intro", "--dir", "guides"])
    main(["new", "page", "Setup", "--dir", "guides"])

    build(project / "bartleby.yml")

    html = (project / "site" / "guides" / "intro" / "index.html").read_text(encoding="utf-8")
    assert html.count('href="/guides/setup/"') == 1


def test_new_page_dir_naming_a_file_is_a_usage_error(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A --dir that is an existing file is a labeled usage error with a fix, not a traceback."""
    (project / "content" / "notes.md").write_text(HOME, encoding="utf-8")
    config_before = (project / "bartleby.yml").read_text(encoding="utf-8")
    capsys.readouterr()

    with pytest.raises(SystemExit) as excinfo:
        main(["new", "page", "My Page", "--dir", "notes.md", "--output", "json"])

    assert excinfo.value.code == 2
    error = _last_json(capsys)
    assert error["code"] == "usage_error"
    assert "fix:" in str(error["error"])
    assert (project / "bartleby.yml").read_text(encoding="utf-8") == config_before


@pytest.mark.parametrize("unreadable", ["directory", "non-utf8"])
def test_new_page_unreadable_existing_path_is_a_usage_error(
    project: Path, capsys: pytest.CaptureFixture[str], unreadable: str
) -> None:
    """A slug path that cannot be read as text is a labeled usage error, not a traceback."""
    destination = project / "content" / "my-page.md"
    if unreadable == "directory":
        destination.mkdir()
    else:
        destination.write_bytes(b"\xff\xfe")
    config_before = (project / "bartleby.yml").read_text(encoding="utf-8")
    capsys.readouterr()

    with pytest.raises(SystemExit) as excinfo:
        main(["new", "page", "My Page", "--output", "json"])

    assert excinfo.value.code == 2
    error = _last_json(capsys)
    assert error["code"] == "usage_error"
    assert str(error["error"]).startswith("content/my-page.md: ")
    assert "fix:" in str(error["error"])
    assert (project / "bartleby.yml").read_text(encoding="utf-8") == config_before


def test_new_page_clash_with_an_untitled_page_says_it_has_no_title(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """An existing page without a title is named as untitled, never as `None`."""
    (project / "content" / "my-page.md").write_text("Just a body.\n", encoding="utf-8")

    with pytest.raises(SystemExit) as excinfo:
        main(["new", "page", "My Page", "--output", "json"])

    assert excinfo.value.code == 2
    message = str(_last_json(capsys)["error"])
    assert "None" not in message
    assert "no title" in message


@pytest.mark.parametrize(
    "extra_nav",
    [
        "  - Sec:\n      - index.md\n",
        "  - Sec:\n      - null\n      - 3\n",
        "  - Sec:\n      - - index.md\n",
        "  - index.md\n",
        "  - null\n",
        "  - - index.md\n",
        "  - Empty: null\n",
        "  - Count: 3\n",
        "  - Mapping:\n      key: value\n",
    ],
    ids=[
        "section-bare-string",
        "section-null-and-int",
        "section-nested-list",
        "top-bare-string",
        "top-null",
        "top-list",
        "value-null",
        "value-int",
        "value-mapping",
    ],
)
def test_new_page_tolerates_every_nav_entry_shape(project: Path, extra_nav: str) -> None:
    """Nav shapes the build skips or renders as a bare title never stop new page."""
    (project / "bartleby.yml").write_text(SAMPLE + extra_nav, encoding="utf-8")

    main(["new", "page", "Setup"])

    assert _nav(project)[-1] == {"Setup": "setup.md"}


def test_new_page_json_reports_the_file_and_the_nav_change(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """--output json carries the created path and the nav entry as structured fields."""
    main(["new", "page", "My Page", "--dir", "guides", "--output", "json"])

    assert _last_json(capsys) == {
        "status": "success",
        "path": "content/guides/my-page.md",
        "created": True,
        "config": "bartleby.yml",
        "nav": {"title": "My Page", "target": "guides/my-page.md", "status": "appended"},
    }

    main(["new", "page", "My Page", "--dir", "guides", "--output", "json"])

    payload = _last_json(capsys)
    assert payload["created"] is False
    assert payload["nav"] == {
        "title": "My Page",
        "target": "guides/my-page.md",
        "status": "present",
    }


def test_new_page_slug_clash_with_a_different_page_is_an_error(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A title that slugifies onto another page's file is refused, and nothing is written."""
    main(["new", "page", "My Page"])
    config_before = (project / "bartleby.yml").read_text(encoding="utf-8")
    page_before = (project / "content" / "my-page.md").read_text(encoding="utf-8")
    capsys.readouterr()

    with pytest.raises(SystemExit) as excinfo:
        main(["new", "page", "My Page!", "--output", "json"])

    assert excinfo.value.code == 2
    error = _last_json(capsys)
    assert "my-page.md" in str(error["error"])
    assert "My Page" in str(error["error"])
    assert (project / "bartleby.yml").read_text(encoding="utf-8") == config_before
    assert (project / "content" / "my-page.md").read_text(encoding="utf-8") == page_before


def test_new_page_without_explicit_nav_leaves_the_config_alone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A site whose nav comes from the content tree gets the page and no nav key."""
    config_text = "site:\n  title: Sample\n  url: https://example.com\n"
    (tmp_path / "bartleby.yml").write_text(config_text, encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    main(["new", "page", "My Page", "--output", "json"])

    assert (tmp_path / "content" / "my-page.md").is_file()
    assert (tmp_path / "bartleby.yml").read_text(encoding="utf-8") == config_text
    nav = _last_json(capsys)["nav"]
    assert isinstance(nav, dict)
    assert nav["status"] == "automatic"


@pytest.mark.parametrize("bad_dir", ["../outside", "/abs/path", "guides/../.."])
def test_new_page_dir_outside_content_is_refused(project: Path, bad_dir: str) -> None:
    """--dir must stay inside content/."""
    with pytest.raises(SystemExit) as excinfo:
        main(["new", "page", "My Page", "--dir", bad_dir])

    assert excinfo.value.code == 2
    assert not list(project.glob("**/my-page.md"))


def test_new_page_title_with_no_slug_is_refused(project: Path) -> None:
    """A title with no letters or digits has no slug, so no file name."""
    with pytest.raises(SystemExit) as excinfo:
        main(["new", "page", "!!!"])

    assert excinfo.value.code == 2


def test_new_page_text_output_names_each_change() -> None:
    """The text form names the file and the nav change on separate lines."""
    result = NewPageOutput(
        path="content/my-page.md",
        created=True,
        config="bartleby.yml",
        nav_title="My Page",
        nav_target="my-page.md",
        nav_status="appended",
    )
    assert render(result, "text").splitlines() == [
        "Created page content/my-page.md",
        "Added nav entry 'My Page: my-page.md' to bartleby.yml",
    ]


def test_new_page_then_build_shows_the_page_in_the_nav(project: Path) -> None:
    """A page made by new page renders and appears in the built navigation."""
    main(["new", "page", "Getting Started", "--dir", "guides"])

    build(project / "bartleby.yml")

    page_html = (project / "site" / "guides" / "getting-started" / "index.html").read_text(
        encoding="utf-8"
    )
    assert "Getting Started" in page_html
    home_html = (project / "site" / "index.html").read_text(encoding="utf-8")
    assert 'href="/guides/getting-started/"' in home_html


def test_new_listing_intro_adds_the_listing_to_nav_once(
    project: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """``blog/index.md`` is the ``/blog/`` intro, so the entry the build keeps is ``blog/``."""
    config_path = project / "bartleby.yml"
    text = config_path.read_text(encoding="utf-8")
    config_path.write_text(text + "content_types:\n  blog:\n    path: blog/posts\n", "utf-8")
    for _run in range(2):
        main(["new", "page", "Index", "--dir", "blog"])
    assert (project / "content" / "blog" / "index.md").is_file()
    assert _nav(project) == [{"Home": "index.md"}, {"Index": "blog/"}]
    build(config_path)
    assert caplog.messages == []
