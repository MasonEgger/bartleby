# ABOUTME: Tests for CLI command parsing and execution.
# Covers new site, new post, build, validate, serve placeholder.

from __future__ import annotations

import argparse
import datetime
import errno
import io
import json
import os
import re
import shutil
import socket
from pathlib import Path
from typing import Any, ClassVar

import pytest

from bartleby import cli
from bartleby.build import LABELED_ERRORS
from bartleby.cli import _build_parser, _discover_shortcode_names, main
from bartleby.config import load_config
from bartleby.content import parse_front_matter
from bartleby.linting_a11y import ACCESSIBILITY_RULES
from bartleby.plugins import KNOWN_EVENTS
from bartleby.theme_loader import ResolvedTheme, ThemeLayer, ThemeManifest
from tests.config_helpers import replace_top_level_keys


def _last_json(stdout: str) -> dict[str, Any]:
    """Parse the last non-empty stdout line as JSON.

    Scaffolding helpers print their own result line before the command under
    test runs, so the JSON we care about is the final line.
    """
    line = [ln for ln in stdout.splitlines() if ln.strip()][-1]
    parsed: dict[str, Any] = json.loads(line)
    return parsed


def test_new_site_creates_structure(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """``bartleby new site mysite`` creates the docs-shaped project skeleton."""
    monkeypatch.chdir(tmp_path)
    main(["new", "site", "mysite"])
    site = tmp_path / "mysite"
    assert (site / "bartleby.yml").exists()
    assert (site / "content" / "index.md").exists()
    assert (site / "content" / "tour" / "index.md").exists()
    assert (site / "templates").is_dir()
    assert (site / "static").is_dir()
    assert (site / "hooks").is_dir()


def test_new_site_writes_readme(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The scaffold ships a README titled with the site name that lists the everyday commands."""
    monkeypatch.chdir(tmp_path)
    main(["new", "site", "mysite"])
    readme = (tmp_path / "mysite" / "README.md").read_text(encoding="utf-8")
    assert readme.startswith("# mysite\n")
    for command in ("bartleby serve", "bartleby build", "bartleby validate", "bartleby lint"):
        assert command in readme


def test_new_site_valid_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The scaffolded bartleby.yml loads cleanly through the config system."""
    monkeypatch.chdir(tmp_path)
    main(["new", "site", "mysite"])
    config = load_config(tmp_path / "mysite" / "bartleby.yml")
    assert config.site.title


def test_new_site_directory_exists_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Re-scaffolding into an existing site directory errors out."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "mysite").mkdir()
    with pytest.raises(SystemExit):
        main(["new", "site", "mysite", "--blog"])


def test_new_post_creates_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """``bartleby new post 'Title' --type blog`` writes a slugified .md file."""
    monkeypatch.chdir(tmp_path)
    main(["new", "site", "mysite", "--blog"])
    monkeypatch.chdir(tmp_path / "mysite")
    main(["new", "post", "My Cool Post", "--type", "blog"])
    target = tmp_path / "mysite" / "content" / "blog" / "posts" / "my-cool-post.md"
    assert target.exists()


def test_new_post_front_matter(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A new post has title and date front matter at minimum."""
    monkeypatch.chdir(tmp_path)
    main(["new", "site", "mysite", "--blog"])
    monkeypatch.chdir(tmp_path / "mysite")
    main(["new", "post", "Hello World", "--type", "blog"])
    body = (tmp_path / "mysite" / "content" / "blog" / "posts" / "hello-world.md").read_text()
    assert "title:" in body
    assert "date:" in body


def test_new_post_plain_title_content(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A plain title is written between double quotes, above the date and the draft flag."""
    monkeypatch.chdir(tmp_path)
    main(["new", "site", "mysite", "--blog"])
    monkeypatch.chdir(tmp_path / "mysite")
    main(["new", "post", "Hello World", "--type", "blog"])
    post = tmp_path / "mysite" / "content" / "blog" / "posts" / "hello-world.md"
    today = datetime.date.today().isoformat()
    assert post.read_text(encoding="utf-8") == (
        f'---\ntitle: "Hello World"\ndate: {today}\ndraft: true\n---\n\nWrite something here.\n'
    )


@pytest.mark.parametrize(
    "title",
    [
        'She said "hi"',
        r"Paths like C:\new\table",
        "Part 1: the start",
        "# is a comment marker",
        "Caf\u00e9 notes",
    ],
)
def test_new_post_title_round_trips_and_builds(
    title: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The title reads back from the front matter exactly as typed, and the post builds."""
    monkeypatch.chdir(tmp_path)
    main(["new", "site", "mysite", "--blog"])
    monkeypatch.chdir(tmp_path / "mysite")
    posts_dir = tmp_path / "mysite" / "content" / "blog" / "posts"
    scaffolded = set(posts_dir.iterdir())
    main(["new", "post", title, "--type", "blog"])
    (post,) = set(posts_dir.iterdir()) - scaffolded
    text = post.read_text(encoding="utf-8")
    metadata, _body = parse_front_matter(text)
    assert metadata["title"] == title

    post.write_text(text.replace("draft: true\n", ""), encoding="utf-8")
    main(["build"])
    built = tmp_path / "mysite" / "site" / "blog" / "posts" / post.stem / "index.html"
    assert built.is_file()


def test_build_command_invokes_pipeline(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """``bartleby build`` runs the full build and produces ``site/``."""
    monkeypatch.chdir(tmp_path)
    main(["new", "site", "mysite", "--blog"])
    monkeypatch.chdir(tmp_path / "mysite")
    main(["build"])
    assert (tmp_path / "mysite" / "site" / "index.html").exists()


def test_validate_command_zero_exit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``bartleby validate`` exits 0 on a clean config and reports it valid."""
    monkeypatch.chdir(tmp_path)
    main(["new", "site", "mysite", "--blog"])
    monkeypatch.chdir(tmp_path / "mysite")
    main(["validate", "--output", "json"])
    report = _last_json(capsys.readouterr().out)
    assert report["valid"] is True
    assert report["errors"] == []


def test_validate_flags_missing_template_override(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``validate`` reports a page whose ``template:`` override does not exist (Design 17)."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    page = tmp_path / "mysite" / "content" / "index.md"
    page.write_text(
        "---\ntitle: Home\ntemplate: nonexistent.html\n---\nWelcome.\n",
        encoding="utf-8",
    )

    with pytest.raises(SystemExit) as exc:
        main(["validate", "--output", "json"])
    assert exc.value.code == 1

    payload = _last_json(capsys.readouterr().out)
    assert payload["valid"] is False
    errors = payload["errors"]
    assert isinstance(errors, list)
    assert any("nonexistent.html" in str(error["message"]) for error in errors)


def test_validate_flags_broken_crossref(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``validate`` reports a markdown link to a non-existent page (Design 17)."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    page = tmp_path / "mysite" / "content" / "index.md"
    page.write_text(
        "---\ntitle: Home\n---\nSee [the void](does-not-exist.md).\n",
        encoding="utf-8",
    )

    with pytest.raises(SystemExit) as exc:
        main(["validate", "--output", "json"])
    assert exc.value.code == 1

    payload = _last_json(capsys.readouterr().out)
    assert payload["valid"] is False
    errors = payload["errors"]
    assert isinstance(errors, list)
    assert any("does-not-exist.md" in str(error["message"]) for error in errors)


def test_validate_clean_site_still_passes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A freshly scaffolded site with no broken refs validates clean (Design 17 regression)."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    main(["validate", "--output", "json"])
    payload = _last_json(capsys.readouterr().out)
    assert payload["valid"] is True


def test_parse_args_help_exits_zero(monkeypatch: pytest.MonkeyPatch) -> None:
    """``bartleby --help`` exits with SystemExit code 0."""
    with pytest.raises(SystemExit) as exc:
        main(["--help"])
    assert exc.value.code == 0


def test_build_help_says_strict_fails_on_unresolved_cross_references(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The ``--strict`` help names the one thing the flag checks."""
    monkeypatch.setenv("COLUMNS", "200")  # Wide enough that argparse does not wrap the line.
    with pytest.raises(SystemExit):
        main(["build", "--help"])
    help_text = capsys.readouterr().out
    assert "unresolved cross-references" in help_text
    assert "validation errors" not in help_text


def test_theme_compile_command_emits_json_shape(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``bartleby theme compile --output json`` emits the documented shape."""
    from bartleby.theme_compile import ThemeCompileResult

    _scaffold_and_enter(tmp_path, monkeypatch)

    def fake_compile(*args: object, **kwargs: object) -> ThemeCompileResult:
        return ThemeCompileResult(
            css_path=".bartleby/theme.css",
            binary="cached",
            duration_ms=410,
            classes_scanned=1842,
        )

    monkeypatch.setattr("bartleby.cli.compile_theme_css", fake_compile)
    main(["theme", "compile", "--output", "json"])

    payload = _last_json(capsys.readouterr().out)
    assert payload == {
        "status": "success",
        "css_path": ".bartleby/theme.css",
        "binary": "cached",
        "duration_ms": 410,
        "classes_scanned": 1842,
    }


def test_theme_compile_clean_error_when_binary_unavailable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A binary-resolution failure prints a clean coded error and exits 1."""
    from bartleby.theme_compile import ThemeCompileError

    _scaffold_and_enter(tmp_path, monkeypatch)

    def boom(*args: object, **kwargs: object) -> object:
        raise ThemeCompileError("checksum mismatch", hint="download it again")

    monkeypatch.setattr("bartleby.cli.compile_theme_css", boom)

    with pytest.raises(SystemExit) as exc:
        main(["theme", "compile"])
    assert exc.value.code == 1

    captured = capsys.readouterr()
    assert "Traceback" not in captured.err
    assert "theme_compile_error" in captured.err
    assert "checksum mismatch" in captured.err


def test_serve_command_constructs_devserver(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``bartleby serve`` instantiates a DevServer with config-derived host/port."""
    monkeypatch.chdir(tmp_path)
    main(["new", "site", "mysite", "--blog"])
    monkeypatch.chdir(tmp_path / "mysite")

    captured: dict[str, object] = {}

    class FakeDevServer:
        def __init__(self, *args: object, **kwargs: object) -> None:
            captured["args"] = args
            captured["kwargs"] = kwargs

        def run(self) -> None:
            captured["ran"] = True

    monkeypatch.setattr("bartleby.server.DevServer", FakeDevServer)
    main(["serve"])
    assert captured["ran"] is True


@pytest.mark.parametrize(
    ("flags", "events", "quiet"),
    [
        ([], False, False),
        (["--events"], True, False),
        (["--output", "json"], True, False),
        (["--quiet"], False, True),
        (["--quiet", "--output", "json"], True, True),
    ],
)
def test_serve_maps_the_output_flags_to_the_server(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    flags: list[str],
    events: bool,
    quiet: bool,
) -> None:
    """``--output json`` is the server's events mode, and ``--quiet`` reaches the server."""
    _enter_site(tmp_path, monkeypatch, {})
    captured: dict[str, object] = {}

    class FakeDevServer:
        def __init__(self, _config_path: Path, **kwargs: object) -> None:
            captured.update(kwargs)

        def run(self) -> None:
            """Return at once: only the constructor's arguments matter here."""

    monkeypatch.setattr("bartleby.server.DevServer", FakeDevServer)
    main(["serve", *flags])
    assert captured["events"] is events
    assert captured["quiet"] is quiet


@pytest.mark.parametrize("quiet", [(), ("--quiet",)], ids=["default", "quiet"])
def test_failed_first_build_ends_serve_with_the_normal_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    quiet: tuple[str, ...],
) -> None:
    """A site that does not build exits 1 with the error object, or the error line in text."""
    _enter_site(tmp_path, monkeypatch, {"content/index.md": "[% nope %]\n"})

    out, err = _run_failing(capsys, "serve", "--port", "0", "--output", "json", *quiet)
    payload = json.loads(out)
    assert payload["code"] == "build_error"
    assert payload["file"] == "index.md"
    assert err == ""

    out, err = _run_failing(capsys, "serve", "--port", "0", *quiet)
    assert out == ""
    assert err.startswith("error [build_error] index.md: ")


@pytest.mark.parametrize(
    "flags", [[], ["--quiet"], ["--output", "json"], ["--quiet", "--output", "json"]]
)
@pytest.mark.parametrize("event", ["on_env(env, config)", "on_serve(server, config)"])
def test_hook_failure_as_serve_starts_prints_its_traceback(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    flags: list[str],
    event: str,
) -> None:
    """No output flag hides the labeled line or the traceback of a hook that raises."""
    hook = f"def {event}:\n    raise KeyError('x')\n"
    _enter_site(tmp_path, monkeypatch, {"hooks/seo.py": hook})
    capsys.readouterr()
    with pytest.raises(SystemExit) as exc:
        main(["serve", "--port", "0", *flags])
    assert exc.value.code == 1
    captured = capsys.readouterr()
    line, _newline, rest = captured.err.partition("\n")
    assert line.startswith("error [plugin_error] hooks/seo.py: ")
    assert rest.startswith("Traceback (most recent call last):")
    if "json" in flags:
        assert json.loads(captured.out)["code"] == "plugin_error"
    else:
        assert captured.out == ""


def test_serve_on_a_busy_port_fails_fast_with_a_labeled_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A busy port exits non-zero with a fix hint, no traceback, and before any build."""
    monkeypatch.chdir(tmp_path)
    main(["new", "site", "mysite", "--blog"])
    project = tmp_path / "mysite"
    monkeypatch.chdir(project)
    capsys.readouterr()

    with socket.create_server(("127.0.0.1", 0)) as occupied:
        port = occupied.getsockname()[1]
        with pytest.raises(SystemExit) as exit_info:
            main(["serve", "--host", "127.0.0.1", "--port", str(port)])

    stderr = capsys.readouterr().err
    assert exit_info.value.code == 2, "a busy port is a usage error"
    assert f"127.0.0.1:{port}" in stderr
    assert "fix: pass --port with a free port, or --port 0 to pick one" in stderr
    assert "Traceback" not in stderr
    assert not (project / "site").exists(), "the port check must run before the build"


@pytest.mark.parametrize(
    "host", ["nohost.invalid", "192.0.2.1", "2001:db8::1", "fe80::1", "::ffff:192.0.2.1"]
)
def test_serve_on_a_host_that_is_not_this_machine_hints_the_host(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], host: str
) -> None:
    """A host with no address, or none of this machine's, gets a hint that names ``--host``.

    ``192.0.2.1`` is TEST-NET-1 (RFC 5737) and ``2001:db8::1`` the IPv6 documentation
    prefix (RFC 3849), never addresses of a local interface. A link-local address with
    no scope id (``fe80::1``) and an IPv4-mapped address fail with ``EINVAL`` rather
    than ``EADDRNOTAVAIL``, and get the same hint.
    """
    monkeypatch.chdir(tmp_path)
    main(["new", "site", "mysite"])
    monkeypatch.chdir(tmp_path / "mysite")
    capsys.readouterr()

    with pytest.raises(SystemExit) as exit_info:
        main(["serve", "--host", host, "--port", "0"])

    stderr = capsys.readouterr().err
    assert exit_info.value.code == 2
    assert "fix: pass --host with an address of this machine, such as 127.0.0.1" in stderr
    assert "--port" not in stderr
    assert "Traceback" not in stderr


def test_serve_on_a_port_this_user_may_not_bind_hints_an_unprivileged_port(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A port refused with ``EACCES`` (below 1024 for a normal user) gets a port hint that
    says so, since the port may well be free."""
    monkeypatch.chdir(tmp_path)
    main(["new", "site", "mysite"])
    monkeypatch.chdir(tmp_path / "mysite")
    capsys.readouterr()

    def refuse(*_args: object, **_kwargs: object) -> socket.socket:
        raise PermissionError(errno.EACCES, "Permission denied")

    monkeypatch.setattr(socket, "create_server", refuse)
    with pytest.raises(SystemExit) as exit_info:
        main(["serve", "--host", "127.0.0.1", "--port", "80"])

    stderr = capsys.readouterr().err
    assert exit_info.value.code == 2
    assert "127.0.0.1:80 (Permission denied)" in stderr
    assert (
        "fix: pass --port with a port this user may bind, such as 8000, or --port 0 to pick one"
        in stderr
    )
    assert "--host" not in stderr
    assert "Traceback" not in stderr


@pytest.mark.parametrize("port", ["70000", "-1", "eighty"])
def test_serve_rejects_a_port_outside_the_range_as_a_usage_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], port: str
) -> None:
    """``--port`` must be 0 to 65535; anything else is an argparse usage error, exit 2."""
    monkeypatch.chdir(tmp_path)
    main(["new", "site", "mysite"])
    monkeypatch.chdir(tmp_path / "mysite")
    capsys.readouterr()

    with pytest.raises(SystemExit) as exit_info:
        main(["serve", "--port", port])

    stderr = capsys.readouterr().err
    assert exit_info.value.code == 2
    assert "0 to 65535" in stderr
    assert "Traceback" not in stderr


def test_serve_build_time_oserror_is_not_labeled_a_port_problem(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A write failure in the initial build reports as a build error, not as a bind error."""
    monkeypatch.chdir(tmp_path)
    main(["new", "site", "mysite", "--blog"])
    project = tmp_path / "mysite"
    monkeypatch.chdir(project)
    capsys.readouterr()
    site = project / "site"
    site.mkdir()
    site.chmod(0o000)
    try:
        with pytest.raises(SystemExit) as exc_info:
            main(["serve", "--host", "127.0.0.1", "--port", "0"])
    finally:
        site.chmod(0o755)

    assert exc_info.value.code == 1
    stderr = capsys.readouterr().err
    assert "cannot replace" in stderr
    assert "--port" not in stderr
    assert "cannot serve on" not in stderr


def _scaffold_and_enter(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Create a fresh site and chdir into it so build/validate can run."""
    monkeypatch.chdir(tmp_path)
    main(["new", "site", "mysite", "--blog"])
    monkeypatch.chdir(tmp_path / "mysite")


def test_build_error_prints_clean_message_and_exits_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A build failure prints a clean stderr message with file path and a stable
    error code, exits 1, and never leaks a raw Python traceback."""
    from bartleby.build import BuildError, PageError

    _scaffold_and_enter(tmp_path, monkeypatch)

    def boom(*args: object, **kwargs: object) -> object:
        raise BuildError([PageError(file_path="content/blog/posts/bad.md", message="boom")])

    monkeypatch.setattr("bartleby.cli.async_build", boom)

    with pytest.raises(SystemExit) as exc:
        main(["build"])
    assert exc.value.code == 1

    captured = capsys.readouterr()
    assert "Traceback" not in captured.err
    assert "Traceback" not in captured.out
    # The clean message carries the offending file path and the cause.
    assert "content/blog/posts/bad.md" in captured.err
    assert "boom" in captured.err
    # A stable, machine-recognizable error code is present.
    assert "build_error" in captured.err


def test_build_error_traceback_reenabled_by_debug_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``BARTLEBY_DEBUG=1`` re-enables the raw traceback for development."""
    from bartleby.build import BuildError, PageError

    _scaffold_and_enter(tmp_path, monkeypatch)
    monkeypatch.setenv("BARTLEBY_DEBUG", "1")

    def boom(*args: object, **kwargs: object) -> object:
        raise BuildError([PageError(file_path="content/blog/posts/bad.md", message="boom")])

    monkeypatch.setattr("bartleby.cli.async_build", boom)

    # With debug on, the boundary re-raises so Python prints the full traceback.
    with pytest.raises(BuildError):
        main(["build"])


def test_config_error_prints_clean_message_and_exits_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A config failure during build surfaces cleanly with its stable code."""
    from bartleby.config import ConfigError

    _scaffold_and_enter(tmp_path, monkeypatch)

    def boom(*args: object, **kwargs: object) -> object:
        raise ConfigError("site section is required", key_path="site")

    monkeypatch.setattr("bartleby.cli.async_build", boom)

    with pytest.raises(SystemExit) as exc:
        main(["build"])
    assert exc.value.code == 1

    captured = capsys.readouterr()
    assert "Traceback" not in captured.err
    assert "config_error" in captured.err
    assert "site section is required" in captured.err


def test_build_output_json_is_valid_and_parseable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``bartleby build --output json`` emits a single parseable JSON object on stdout."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    main(["build", "--output", "json"])
    captured = capsys.readouterr()
    payload = _last_json(captured.out)
    assert payload["status"] == "success"
    assert payload["pages"] >= 1
    assert payload["output_dir"]
    assert isinstance(payload["errors"], list)
    assert isinstance(payload["warnings"], list)


def test_build_json_carries_the_shared_path_warning(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A static file on the sitemap's path is a warning in the ``build`` JSON."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    (tmp_path / "mysite" / "static").mkdir(exist_ok=True)
    (tmp_path / "mysite" / "static" / "sitemap.xml").write_text("mine", encoding="utf-8")
    main(["--output", "json", "build"])
    payload = _last_json(capsys.readouterr().out)
    assert payload["status"] == "success"
    assert {
        "message": "static/sitemap.xml and the generated sitemap.xml are both written to "
        "sitemap.xml; the generated sitemap.xml wins (fix: move static/sitemap.xml to a path "
        "the build does not write, or delete it)"
    } in payload["warnings"]


def test_validate_output_json_is_valid_and_parseable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``bartleby validate --output json`` emits a parseable JSON object on stdout."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    main(["validate", "--output", "json"])
    captured = capsys.readouterr()
    payload = _last_json(captured.out)
    assert payload["valid"] is True
    assert payload["files_checked"] >= 1


def test_build_error_json_mode_emits_error_object(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """In JSON mode a build failure is a parseable error object on stdout, exit 1."""
    from bartleby.build import BuildError, PageError

    _scaffold_and_enter(tmp_path, monkeypatch)

    def boom(*args: object, **kwargs: object) -> object:
        raise BuildError([PageError(file_path="content/blog/posts/bad.md", message="boom")])

    monkeypatch.setattr("bartleby.cli.async_build", boom)

    with pytest.raises(SystemExit) as exc:
        main(["build", "--output", "json"])
    assert exc.value.code == 1

    captured = capsys.readouterr()
    payload = _last_json(captured.out)
    assert payload["error"]
    assert payload["code"] == "build_error"
    assert payload["file"] == "content/blog/posts/bad.md"


def test_new_site_output_json(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``bartleby new site --output json`` emits the documented path/config object."""
    monkeypatch.chdir(tmp_path)
    main(["new", "site", "mysite", "--output", "json"])
    captured = capsys.readouterr()
    payload = _last_json(captured.out)
    assert payload["path"]
    assert payload["config"]


def test_new_post_missing_type_json_is_usage_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """An unknown content type in JSON mode is a usage error (exit 2), never a prompt."""
    monkeypatch.chdir(tmp_path)
    main(["new", "site", "mysite", "--blog"])
    monkeypatch.chdir(tmp_path / "mysite")

    with pytest.raises(SystemExit) as exc:
        main(["new", "post", "Hi", "--type", "nope", "--output", "json"])
    assert exc.value.code == 2

    captured = capsys.readouterr()
    payload = _last_json(captured.out)
    assert payload["code"] == "usage_error"


def test_new_post_on_a_disabled_type_is_a_usage_error_with_the_enable_hint(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A post for a disabled type would never build, so the command refuses and names the fix."""
    monkeypatch.chdir(tmp_path)
    main(["new", "site", "mysite", "--blog"])
    monkeypatch.chdir(tmp_path / "mysite")
    main(["disable", "blog"])
    capsys.readouterr()

    with pytest.raises(SystemExit) as exc:
        main(["new", "post", "Hi", "--type", "blog"])

    assert exc.value.code == 2
    error = capsys.readouterr().err
    assert "'blog' is disabled" in error
    assert "run bartleby enable blog blog" in error
    assert not list((tmp_path / "mysite" / "content" / "blog" / "posts").glob("hi.md"))


def test_schema_reports_a_disabled_type_in_text_and_json(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``schema <type>`` says the type is off instead of printing it as a live schema."""
    monkeypatch.chdir(tmp_path)
    main(["new", "site", "mysite", "--blog"])
    monkeypatch.chdir(tmp_path / "mysite")
    main(["disable", "blog"])
    capsys.readouterr()

    main(["schema", "blog"])
    assert "enabled: false" in capsys.readouterr().out.splitlines()

    main(["schema", "blog", "--output", "json"])
    assert _last_json(capsys.readouterr().out)["enabled"] is False


def test_schema_content_type_json(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``bartleby schema blog --output json`` emits the content type's field schema."""
    monkeypatch.chdir(tmp_path)
    main(["new", "site", "mysite", "--blog"])
    monkeypatch.chdir(tmp_path / "mysite")

    main(["schema", "blog", "--output", "json"])
    payload = _last_json(capsys.readouterr().out)
    assert payload["content_type"] == "blog"
    assert "required_fields" in payload
    assert "optional_fields" in payload


def test_schema_authors_json(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``bartleby schema authors --output json`` lists configured authors."""
    monkeypatch.chdir(tmp_path)
    main(["new", "site", "mysite", "--blog"])
    monkeypatch.chdir(tmp_path / "mysite")

    main(["schema", "authors", "--output", "json"])
    payload = _last_json(capsys.readouterr().out)
    listed = payload["authors"]
    assert isinstance(listed, list)
    assert any(entry["name"] for entry in listed)


def test_schema_taxonomies_json(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``bartleby schema taxonomies --output json`` lists taxonomies and in-use terms."""
    monkeypatch.chdir(tmp_path)
    main(["new", "site", "mysite", "--blog"])
    monkeypatch.chdir(tmp_path / "mysite")

    main(["schema", "taxonomies", "--output", "json"])
    payload = _last_json(capsys.readouterr().out)
    taxonomies = payload["taxonomies"]
    assert isinstance(taxonomies, list)
    assert any(tax["name"] == "tags" for tax in taxonomies)


def test_schema_taxonomies_json_omits_draft_only_terms(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``bartleby schema taxonomies`` never lists a term contributed only by a draft."""
    monkeypatch.chdir(tmp_path)
    main(["new", "site", "mysite", "--blog"])
    project = tmp_path / "mysite"
    monkeypatch.chdir(project)

    published = project / "content" / "blog" / "posts" / "published.md"
    published.write_text(
        '---\ntitle: "Published"\ndate: 2026-05-01\ndraft: false\ntags: [python]\n---\n\nBody.\n',
        encoding="utf-8",
    )
    draft = project / "content" / "blog" / "posts" / "draft.md"
    draft.write_text(
        '---\ntitle: "Draft"\ndate: 2026-05-02\ndraft: true\ntags: [python, draft-only]\n---\n\n'
        "Body.\n",
        encoding="utf-8",
    )

    main(["schema", "taxonomies", "--output", "json"])
    payload = _last_json(capsys.readouterr().out)
    taxonomies = payload["taxonomies"]
    assert isinstance(taxonomies, list)
    tags = next(tax for tax in taxonomies if tax["name"] == "tags")
    terms = {term["term"]: term["count"] for term in tags["terms"]}
    assert "draft-only" not in terms
    assert terms["python"] == 1


def test_schema_unknown_content_type_is_usage_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``bartleby schema nope`` for an undefined content type fails as a usage error."""
    monkeypatch.chdir(tmp_path)
    main(["new", "site", "mysite", "--blog"])
    monkeypatch.chdir(tmp_path / "mysite")

    with pytest.raises(SystemExit) as exc:
        main(["schema", "nope", "--output", "json"])
    assert exc.value.code == 2
    payload = _last_json(capsys.readouterr().out)
    assert payload["code"] == "usage_error"


def _write_published_post(project_dir: Path) -> None:
    """Write a non-draft blog post into the scaffolded site for content-query tests."""
    post = project_dir / "content" / "blog" / "posts" / "hello-world.md"
    post.write_text(
        '---\ntitle: "Hello World"\ndate: 2026-05-01\ndraft: false\n---\n\nA short body.\n',
        encoding="utf-8",
    )


def test_content_list_json(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``bartleby content list --output json`` lists published pages with curated fields."""
    monkeypatch.chdir(tmp_path)
    main(["new", "site", "mysite", "--blog"])
    _write_published_post(tmp_path / "mysite")
    monkeypatch.chdir(tmp_path / "mysite")

    main(["content", "list", "--output", "json"])
    payload = _last_json(capsys.readouterr().out)
    assert payload["count"] >= 1
    content = payload["content"]
    assert isinstance(content, list)
    titles = {entry["title"] for entry in content}
    assert "Hello World" in titles


def test_content_list_excludes_drafts_json(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``bartleby content list`` omits draft posts by default."""
    monkeypatch.chdir(tmp_path)
    main(["new", "site", "mysite", "--blog"])
    monkeypatch.chdir(tmp_path / "mysite")
    main(["new", "post", "Secret Draft", "--type", "blog"])

    main(["content", "list", "--output", "json"])
    payload = _last_json(capsys.readouterr().out)
    content = payload["content"]
    assert isinstance(content, list)
    titles = {entry["title"] for entry in content}
    assert "Secret Draft" not in titles


def test_content_get_json(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``bartleby content get <path> --output json`` returns one page's metadata and body."""
    monkeypatch.chdir(tmp_path)
    main(["new", "site", "mysite", "--blog"])
    _write_published_post(tmp_path / "mysite")
    monkeypatch.chdir(tmp_path / "mysite")

    main(["content", "get", "content/blog/posts/hello-world.md", "--output", "json"])
    payload = _last_json(capsys.readouterr().out)
    assert payload["content_type"] == "blog"
    metadata = payload["metadata"]
    assert isinstance(metadata, dict)
    assert metadata["title"] == "Hello World"
    assert "word_count" in payload


def test_content_get_unknown_path_is_usage_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``bartleby content get`` for a missing page fails as a usage error."""
    monkeypatch.chdir(tmp_path)
    main(["new", "site", "mysite", "--blog"])
    monkeypatch.chdir(tmp_path / "mysite")

    with pytest.raises(SystemExit) as exc:
        main(["content", "get", "content/blog/posts/nope.md", "--output", "json"])
    assert exc.value.code == 2
    payload = _last_json(capsys.readouterr().out)
    assert payload["code"] == "usage_error"


def test_render_command_html_json(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``bartleby render <path> --output json`` renders one page to HTML without a build."""
    monkeypatch.chdir(tmp_path)
    main(["new", "site", "mysite", "--blog"])
    _write_published_post(tmp_path / "mysite")
    monkeypatch.chdir(tmp_path / "mysite")

    main(["render", "content/blog/posts/hello-world.md", "--output", "json"])
    payload = _last_json(capsys.readouterr().out)
    assert payload["path"] == "content/blog/posts/hello-world.md"
    assert payload["url"]
    assert "A short body" in str(payload["html"])
    metadata = payload["metadata"]
    assert isinstance(metadata, dict)
    assert metadata["title"] == "Hello World"
    assert payload["word_count"] >= 1
    assert isinstance(payload["warnings"], list)
    assert "site" not in [p.name for p in (tmp_path / "mysite").iterdir()]


def test_render_command_no_full_build(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """``bartleby render`` does not write the ``site/`` output tree."""
    monkeypatch.chdir(tmp_path)
    main(["new", "site", "mysite", "--blog"])
    _write_published_post(tmp_path / "mysite")
    monkeypatch.chdir(tmp_path / "mysite")

    main(["render", "content/blog/posts/hello-world.md"])
    assert not (tmp_path / "mysite" / "site").exists()


def test_render_command_markdown_format(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``--format markdown`` returns processed markdown without HTML conversion."""
    monkeypatch.chdir(tmp_path)
    main(["new", "site", "mysite", "--blog"])
    _write_published_post(tmp_path / "mysite")
    monkeypatch.chdir(tmp_path / "mysite")

    main(
        [
            "render",
            "content/blog/posts/hello-world.md",
            "--format",
            "markdown",
            "--output",
            "json",
        ]
    )
    payload = _last_json(capsys.readouterr().out)
    assert "A short body" in str(payload["markdown"])
    assert "<p>" not in str(payload["markdown"])


def test_render_unknown_path_is_usage_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``bartleby render`` for a missing page fails as a usage error."""
    monkeypatch.chdir(tmp_path)
    main(["new", "site", "mysite", "--blog"])
    monkeypatch.chdir(tmp_path / "mysite")

    with pytest.raises(SystemExit) as exc:
        main(["render", "content/blog/posts/nope.md", "--output", "json"])
    assert exc.value.code == 2
    payload = _last_json(capsys.readouterr().out)
    assert payload["code"] == "usage_error"


def test_lint_command_json_shape(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``bartleby lint --output json`` emits issues plus a severity summary."""
    monkeypatch.chdir(tmp_path)
    main(["new", "site", "mysite", "--blog"])
    monkeypatch.chdir(tmp_path / "mysite")
    # A post that links to a real page, so the fixture also exercises the
    # orphan check: linked.md must not be reported orphaned.
    linked = tmp_path / "mysite" / "content" / "blog" / "posts" / "linked.md"
    linked.write_text(
        '---\ntitle: "Linked"\ndate: 2026-05-01\ndraft: false\ndescription: "d"\n---\n\nBody.\n',
        encoding="utf-8",
    )
    # A post with a broken cross-reference produces an error-level issue.
    post = tmp_path / "mysite" / "content" / "blog" / "posts" / "broken.md"
    post.write_text(
        '---\ntitle: "Broken"\ndate: 2026-05-01\ndraft: false\n---\n\n'
        "[gone](missing.md) and [linked](linked.md)\n",
        encoding="utf-8",
    )

    with pytest.raises(SystemExit) as exc:
        main(["lint", "--output", "json"])
    assert exc.value.code == 1

    payload = _last_json(capsys.readouterr().out)
    assert "issues" in payload
    assert "summary" in payload
    summary = payload["summary"]
    assert isinstance(summary, dict)
    assert summary["errors"] >= 1
    issues = payload["issues"]
    assert isinstance(issues, list)
    rules = {issue["rule"] for issue in issues}
    assert "broken-crossref" in rules
    orphans = {issue["file"] for issue in issues if issue["rule"] == "orphaned-page"}
    assert "blog/posts/linked.md" not in orphans


def test_lint_relative_md_link_resolves_before_orphan_check(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A page linked via a relative ``.md`` path is never reported orphaned.

    Regression guard for the missing crossref-resolution pre-pass in
    ``_cmd_lint``: without it, ``.md`` hrefs never get rewritten to output
    URLs, so ``_lint_orphans`` never matches an inbound link and reports
    every page orphaned.
    """
    monkeypatch.chdir(tmp_path)
    main(["new", "site", "mysite", "--blog"])
    site = tmp_path / "mysite"
    (site / "content" / "blog" / "posts" / "linked.md").write_text(
        '---\ntitle: "Linked"\ndate: 2026-05-01\ndraft: false\ndescription: "d"\n---\n\nBody.\n',
        encoding="utf-8",
    )
    (site / "content" / "blog" / "posts" / "hub.md").write_text(
        '---\ntitle: "Hub"\ndate: 2026-05-01\ndraft: false\ndescription: "d"\n---\n\n'
        "[go](linked.md)\n",
        encoding="utf-8",
    )
    monkeypatch.chdir(site)

    main(["lint", "--output", "json"])
    payload = _last_json(capsys.readouterr().out)
    issues = payload["issues"]
    assert isinstance(issues, list)
    orphans = {issue["file"] for issue in issues if issue["rule"] == "orphaned-page"}
    assert "blog/posts/linked.md" not in orphans


def test_lint_nav_page_never_reported_orphaned(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A page present in navigation is never reported orphaned, inbound links or not."""
    monkeypatch.chdir(tmp_path)
    main(["new", "site", "mysite", "--blog"])
    site = tmp_path / "mysite"
    (site / "content" / "blog" / "posts" / "lonely.md").write_text(
        '---\ntitle: "Lonely"\ndate: 2026-05-01\ndraft: false\ndescription: "d"\n---\n\nBody.\n',
        encoding="utf-8",
    )
    monkeypatch.chdir(site)
    _append_to_config('nav:\n  - "Lonely": blog/posts/lonely.md\n')

    main(["lint", "--output", "json"])
    payload = _last_json(capsys.readouterr().out)
    issues = payload["issues"]
    assert isinstance(issues, list)
    orphans = {issue["file"] for issue in issues if issue["rule"] == "orphaned-page"}
    assert "blog/posts/lonely.md" not in orphans


def test_lint_check_external_off_by_default(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``bartleby lint`` does not check external URLs unless --check-external is given."""
    monkeypatch.chdir(tmp_path)
    main(["new", "site", "mysite", "--blog"])
    monkeypatch.chdir(tmp_path / "mysite")
    post = tmp_path / "mysite" / "content" / "blog" / "posts" / "ext.md"
    post.write_text(
        '---\ntitle: "Ext"\ndate: 2026-05-01\ndraft: false\ndescription: "d"\n---\n\n'
        "[x](https://example.invalid/missing)\n",
        encoding="utf-8",
    )

    called: dict[str, bool] = {"checked": False}

    def fake_checker(url: str) -> bool:
        called["checked"] = True
        return False

    monkeypatch.setattr("bartleby.linting.check_external_url", fake_checker)
    main(["lint", "--output", "json"])
    assert called["checked"] is False


def test_lint_runs_accessibility_rules_and_prints_line_and_fix(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A page with an unlabeled image fails lint with the file, line, message, and fix."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    page = tmp_path / "mysite" / "content" / "chart.md"
    page.write_text(
        '---\ntitle: "Chart"\ndescription: "d"\n---\n\nSee the chart.\n\n<img src="chart.png">\n',
        encoding="utf-8",
    )
    _append_to_config("nav:\n  - Home: index.md\n  - Chart: chart.md\n")

    with pytest.raises(SystemExit) as exc:
        main(["lint"])
    assert exc.value.code == 1

    out = capsys.readouterr().out
    assert (
        "error [image-missing-alt] chart.md:8: <img src='chart.png'> has no alt attribute" in out
    )
    assert "(fix: write alt text" in out


def test_lint_rules_and_skip_select_rules(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``--rules`` runs only the named rules and ``--skip`` leaves the named ones out."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    page = tmp_path / "mysite" / "content" / "chart.md"
    page.write_text('---\ntitle: "Chart"\n---\n\n<img src="chart.png">\n', encoding="utf-8")
    _append_to_config("nav:\n  - Home: index.md\n  - Chart: chart.md\n")

    main(["lint", "--rules", "missing-description,orphaned-page", "--output", "json"])
    issues = _last_json(capsys.readouterr().out)["issues"]
    assert isinstance(issues, list)
    rules = {issue["rule"] for issue in issues}
    assert rules == {"missing-description", "orphaned-page"}

    with pytest.raises(SystemExit):
        main(["lint", "--skip", "missing-description", "--output", "json"])
    issues = _last_json(capsys.readouterr().out)["issues"]
    assert isinstance(issues, list)
    rules = {issue["rule"] for issue in issues}
    assert "image-missing-alt" in rules
    assert "missing-description" not in rules


def test_lint_unknown_rule_id_is_a_usage_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _scaffold_and_enter(tmp_path, monkeypatch)
    with pytest.raises(SystemExit) as exc:
        main(["lint", "--rules", "image-missing-alt,no-such-rule"])
    assert exc.value.code == 2
    assert "no-such-rule" in capsys.readouterr().err


def test_lint_list_rules_prints_the_table_without_a_site(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``--list-rules`` needs no bartleby.yml and prints every rule in text and JSON."""
    from bartleby.linting import RULES

    monkeypatch.chdir(tmp_path)
    main(["lint", "--list-rules"])
    text = capsys.readouterr().out
    for rule in RULES:
        assert rule.id in text
        assert rule.hint in text

    main(["lint", "--list-rules", "--output", "json"])
    payload = _last_json(capsys.readouterr().out)
    assert payload["rules"] == [rule.to_dict() for rule in RULES]
    assert [rule["id"] for rule in payload["rules"]][:1] == ["broken-crossref"]


def test_build_dry_run_reports_without_writing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``bartleby build --dry-run --output json`` reports changes and never writes site/."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    main(["build", "--dry-run", "--output", "json"])
    captured = capsys.readouterr()
    payload = _last_json(captured.out)
    assert payload["status"] == "dry_run"
    assert isinstance(payload["added"], list)
    assert payload["added"]  # a fresh site reports everything as added
    assert not (tmp_path / "mysite" / "site").exists()


def test_export_jsonl_emits_one_object_per_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``bartleby export`` defaults to JSONL with one published page per line."""
    monkeypatch.chdir(tmp_path)
    main(["new", "site", "mysite", "--blog"])
    monkeypatch.chdir(tmp_path / "mysite")
    post = tmp_path / "mysite" / "content" / "blog" / "posts" / "p.md"
    post.write_text(
        '---\ntitle: "P"\ndate: 2026-05-01\ndraft: false\ndescription: "d"\n---\n\nBody.\n',
        encoding="utf-8",
    )
    capsys.readouterr()  # drop scaffolding output
    main(["export"])
    captured = capsys.readouterr()
    lines = [line for line in captured.out.splitlines() if line.strip()]
    records = [json.loads(line) for line in lines]
    titles = {record["title"] for record in records}
    assert "P" in titles


def test_export_include_content_embeds_body(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``bartleby export --include-content`` embeds the markdown body."""
    monkeypatch.chdir(tmp_path)
    main(["new", "site", "mysite", "--blog"])
    monkeypatch.chdir(tmp_path / "mysite")
    post = tmp_path / "mysite" / "content" / "blog" / "posts" / "p.md"
    post.write_text(
        '---\ntitle: "P"\ndate: 2026-05-01\ndraft: false\ndescription: "d"\n---\n\n'
        "Unique body text.\n",
        encoding="utf-8",
    )
    capsys.readouterr()
    main(["export", "--include-content"])
    captured = capsys.readouterr()
    assert "Unique body text." in captured.out


def test_export_include_html_returns_the_built_page_body(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``bartleby export --include-html`` embeds the HTML the build puts in the page."""
    monkeypatch.chdir(tmp_path)
    main(["new", "site", "mysite", "--blog"])
    site = tmp_path / "mysite"
    monkeypatch.chdir(site)
    post = site / "content" / "blog" / "posts" / "p.md"
    post.write_text(
        '---\ntitle: "P"\ndate: 2026-05-01\ndraft: false\ndescription: "d"\n---\n\n'
        "## Heading\n\nUnique *body* text.\n",
        encoding="utf-8",
    )
    draft = site / "content" / "blog" / "posts" / "d.md"
    draft.write_text('---\ntitle: "D"\ndate: 2026-05-02\ndraft: true\n---\n\nHidden.\n')
    capsys.readouterr()

    main(["export", "--include-html"])
    records = [
        json.loads(line) for line in capsys.readouterr().out.splitlines() if line.startswith("{")
    ]
    exported = next(record for record in records if record["title"] == "P")
    assert "<em>body</em>" in str(exported["html"])
    assert all(record["title"] != "D" for record in records)
    assert all(record["html"] for record in records)

    # The export and the build share one render path: the built page holds the same HTML.
    main(["build"])
    page_dir = site / "site" / str(exported["url"]).strip("/")
    built = (page_dir / "index.html").read_text(encoding="utf-8")
    assert str(exported["html"]) in built
    assert not [path for path in site.iterdir() if path.name.startswith(".bartleby-build-")]


def _site_with_event_recorder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Scaffold a site whose project hook appends every event it receives to fired.log."""
    monkeypatch.chdir(tmp_path)
    main(["new", "site", "mysite", "--blog"])
    site = tmp_path / "mysite"
    monkeypatch.chdir(site)
    hooks_dir = site / "hooks"
    hooks_dir.mkdir(exist_ok=True)
    handlers = "".join(
        f"def {event}(*args, **kwargs):\n    record({event!r}, args)\n\n\n"
        for event in sorted(KNOWN_EVENTS)
    )
    (hooks_dir / "recorder.py").write_text(
        "# ABOUTME: Test hook that records every event it receives.\n"
        "# Appends one line per event to fired.log in the project root.\n"
        "from pathlib import Path\n\n"
        "LOG = Path(__file__).parent.parent / 'fired.log'\n\n\n"
        "def record(event, args):\n"
        "    argument = args[0] if event == 'on_startup' else ''\n"
        "    with LOG.open('a', encoding='utf-8') as handle:\n"
        "        handle.write(f'{event} {argument}'.strip() + '\\n')\n\n\n" + handlers,
        encoding="utf-8",
    )
    return site


def test_export_include_html_fires_the_documented_hooks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``export --include-html`` fires the load, body-render, and shutdown hooks only.

    ``on_shutdown`` fires exactly once, last, as it does at the end of a build.
    ``docs/content/reference/pages/plugin-hooks.md`` lists these events. Change the set
    here and in that page together.
    """
    site = _site_with_event_recorder(tmp_path, monkeypatch)
    capsys.readouterr()

    main(["export", "--include-html"])

    fired = (site / "fired.log").read_text(encoding="utf-8").splitlines()
    assert fired[0] == "on_startup export"
    assert fired[-1] == "on_shutdown"
    assert fired.count("on_shutdown") == 1
    assert {line.split()[0] for line in fired} == {
        "on_startup",
        "on_config",
        "on_pre_build",
        "on_files",
        "on_nav",
        "on_env",
        "on_pre_page",
        "on_page_read_source",
        "on_page_markdown",
        "on_page_content",
        "on_shutdown",
    }


def test_export_include_html_failure_fires_build_error_then_shutdown_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A page that fails to render fires ``on_build_error`` then ``on_shutdown``, once each."""
    site = _site_with_event_recorder(tmp_path, monkeypatch)
    first_page = next((site / "content").rglob("*.md"))
    first_page.write_text(
        first_page.read_text(encoding="utf-8") + "\n[% totally_unknown_shortcode %]\n",
        encoding="utf-8",
    )
    capsys.readouterr()

    with pytest.raises(SystemExit):
        main(["export", "--include-html"])

    fired = (site / "fired.log").read_text(encoding="utf-8").splitlines()
    assert fired[-2:] == ["on_build_error", "on_shutdown"]
    assert fired.count("on_build_error") == 1
    assert fired.count("on_shutdown") == 1


def test_export_include_html_metadata_failure_fires_build_error_then_shutdown_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Invalid metadata fires ``on_build_error`` then ``on_shutdown``, once each."""
    site = _site_with_event_recorder(tmp_path, monkeypatch)
    welcome = site / "content" / "blog" / "posts" / "welcome.md"
    welcome.write_text(
        welcome.read_text(encoding="utf-8").replace(
            "authors: [default]", "authors: [nobody-such-author]"
        ),
        encoding="utf-8",
    )
    capsys.readouterr()

    with pytest.raises(SystemExit):
        main(["export", "--include-html"])

    fired = (site / "fired.log").read_text(encoding="utf-8").splitlines()
    assert fired[-2:] == ["on_build_error", "on_shutdown"]
    assert fired.count("on_build_error") == 1
    assert fired.count("on_shutdown") == 1


def test_export_include_html_missing_content_dir_fires_build_error_then_shutdown_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A missing ``content/`` fires ``on_build_error`` then ``on_shutdown``, once each."""
    site = _site_with_event_recorder(tmp_path, monkeypatch)
    shutil.rmtree(site / "content")
    capsys.readouterr()

    with pytest.raises(SystemExit):
        main(["export", "--include-html"])

    fired = (site / "fired.log").read_text(encoding="utf-8").splitlines()
    assert fired[-2:] == ["on_build_error", "on_shutdown"]
    assert fired.count("on_build_error") == 1
    assert fired.count("on_shutdown") == 1


def test_export_without_include_html_does_not_render(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Plain ``bartleby export`` carries no ``html`` key."""
    monkeypatch.chdir(tmp_path)
    main(["new", "site", "mysite", "--blog"])
    monkeypatch.chdir(tmp_path / "mysite")
    capsys.readouterr()
    main(["export"])
    records = [
        json.loads(line) for line in capsys.readouterr().out.splitlines() if line.startswith("{")
    ]
    assert records
    assert all("html" not in record for record in records)


def test_generate_skill_writes_three_skills(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``bartleby generate-skill`` writes the three skills under the configured output dir."""
    monkeypatch.chdir(tmp_path)
    main(["new", "site", "mysite", "--blog"])
    site = tmp_path / "mysite"
    (site / "shortcodes").mkdir()
    (site / "shortcodes" / "callout.html").write_text("{{ text }}\n", encoding="utf-8")
    monkeypatch.chdir(site)
    capsys.readouterr()
    main(["generate-skill", "--output", "json"])
    captured = capsys.readouterr()
    payload = _last_json(captured.out)
    generated = payload["skills_generated"]
    assert isinstance(generated, list)
    assert len(generated) == 3
    skills_dir = tmp_path / "mysite" / ".claude" / "skills"
    assert (skills_dir / "bartleby-write.md").exists()
    assert (skills_dir / "bartleby-review.md").exists()
    assert (skills_dir / "bartleby-ops.md").exists()
    write_content = (skills_dir / "bartleby-write.md").read_text(encoding="utf-8")
    assert "callout" in write_content


def _write_malformed_front_matter(project_dir: Path) -> Path:
    """Write a content file whose front matter parses to a list, not a mapping."""
    bad_path = project_dir / "content" / "blog" / "posts" / "bad.md"
    bad_path.write_text(
        "---\n- not\n- a\n- mapping\n---\n\nBody text.\n",
        encoding="utf-8",
    )
    return bad_path


def test_content_error_prints_clean_message_and_exits_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Malformed front matter on a content-discovering command (lint) exits 1
    with a clean stderr message and no raw Python traceback."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    _write_malformed_front_matter(tmp_path / "mysite")

    with pytest.raises(SystemExit) as exc:
        main(["lint"])
    assert exc.value.code == 1

    captured = capsys.readouterr()
    assert "Traceback" not in captured.err
    assert "Traceback" not in captured.out
    assert "content_error" in captured.err
    assert "bad.md" in captured.err


def test_content_error_json_mode_emits_error_object(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """In JSON mode, malformed front matter is a parseable error object on stdout."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    _write_malformed_front_matter(tmp_path / "mysite")

    with pytest.raises(SystemExit) as exc:
        main(["lint", "--output", "json"])
    assert exc.value.code == 1

    captured = capsys.readouterr()
    payload = _last_json(captured.out)
    assert payload["error"]
    assert payload["code"] == "content_error"
    assert "bad.md" in str(payload["file"])


def test_content_error_traceback_reenabled_by_debug_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``BARTLEBY_DEBUG=1`` re-enables the raw traceback for malformed front matter."""
    from bartleby.content import ContentError

    _scaffold_and_enter(tmp_path, monkeypatch)
    _write_malformed_front_matter(tmp_path / "mysite")
    monkeypatch.setenv("BARTLEBY_DEBUG", "1")

    with pytest.raises(ContentError):
        main(["lint"])


def test_discover_shortcode_names_finds_project_root_location(tmp_path: Path) -> None:
    """A shortcode at ``<project>/shortcodes/foo.html`` is discovered."""
    (tmp_path / "shortcodes").mkdir()
    (tmp_path / "shortcodes" / "foo.html").write_text("foo\n", encoding="utf-8")

    assert _discover_shortcode_names(tmp_path) == ["foo"]


def test_discover_shortcode_names_finds_templates_shortcodes_location(tmp_path: Path) -> None:
    """A shortcode at ``<project>/templates/shortcodes/bar.html`` is still discovered."""
    (tmp_path / "templates" / "shortcodes").mkdir(parents=True)
    (tmp_path / "templates" / "shortcodes" / "bar.html").write_text("bar\n", encoding="utf-8")

    assert _discover_shortcode_names(tmp_path) == ["bar"]


def _single_layer_theme(root: Path) -> ResolvedTheme:
    manifest = ThemeManifest(name="stub")
    return ResolvedTheme(chain=[ThemeLayer(name="stub", root=root, manifest=manifest)])


def test_discover_shortcode_names_includes_builtin_theme_shortcodes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Built-in theme shortcodes (``<theme>/templates/shortcodes/*.html``) are included."""
    theme_dir = tmp_path / "theme"
    (theme_dir / "templates" / "shortcodes").mkdir(parents=True)
    (theme_dir / "templates" / "shortcodes" / "baked_in.html").write_text(
        "baked in\n", encoding="utf-8"
    )
    monkeypatch.setattr("bartleby.templates.default_theme", lambda: _single_layer_theme(theme_dir))

    project_dir = tmp_path / "project"
    project_dir.mkdir()

    assert _discover_shortcode_names(project_dir) == ["baked_in"]


def test_discover_shortcode_names_finds_overrides_shortcodes_location(
    tmp_path: Path,
) -> None:
    """A shortcode at ``<project>/overrides/shortcodes/onlyoverride.html`` is discovered.

    Regression test for R13: a shortcode placed only under ``overrides/shortcodes``
    renders fine through the Jinja loader, so discovery must cover it too.
    """
    (tmp_path / "overrides" / "shortcodes").mkdir(parents=True)
    (tmp_path / "overrides" / "shortcodes" / "onlyoverride.html").write_text(
        "only in overrides\n", encoding="utf-8"
    )

    assert _discover_shortcode_names(tmp_path) == ["onlyoverride"]


def test_generate_skill_includes_overrides_only_shortcode(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A shortcode defined only under ``overrides/shortcodes`` reaches the generated skill."""
    monkeypatch.chdir(tmp_path)
    main(["new", "site", "mysite", "--blog"])
    site = tmp_path / "mysite"
    (site / "overrides" / "shortcodes").mkdir(parents=True)
    (site / "overrides" / "shortcodes" / "onlyoverride.html").write_text(
        "{{ text }}\n", encoding="utf-8"
    )
    monkeypatch.chdir(site)
    capsys.readouterr()
    main(["generate-skill", "--output", "json"])
    capsys.readouterr()
    skills_dir = tmp_path / "mysite" / ".claude" / "skills"
    write_content = (skills_dir / "bartleby-write.md").read_text(encoding="utf-8")
    assert "onlyoverride" in write_content


def test_discover_shortcode_names_deduplicates_across_locations(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A name defined in multiple locations appears once, sorted."""
    theme_dir = tmp_path / "theme"
    (theme_dir / "templates" / "shortcodes").mkdir(parents=True)
    (theme_dir / "templates" / "shortcodes" / "note.html").write_text(
        "theme note\n", encoding="utf-8"
    )
    monkeypatch.setattr("bartleby.templates.default_theme", lambda: _single_layer_theme(theme_dir))

    project_dir = tmp_path / "project"
    (project_dir / "shortcodes").mkdir(parents=True)
    (project_dir / "shortcodes" / "note.html").write_text("project note\n", encoding="utf-8")
    (project_dir / "shortcodes" / "warning.html").write_text("warning\n", encoding="utf-8")
    (project_dir / "templates" / "shortcodes").mkdir(parents=True)
    (project_dir / "templates" / "shortcodes" / "note.html").write_text(
        "alt note\n", encoding="utf-8"
    )

    assert _discover_shortcode_names(project_dir) == ["note", "warning"]


def _append_to_config(extra: str) -> None:
    """Merge ``extra`` YAML into ``./bartleby.yml``, replacing any top-level key it repeats."""
    replace_top_level_keys(Path("bartleby.yml"), extra)


def test_build_with_old_material_feature_name_exits_one_with_replacement(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A mkdocs-material feature name fails the build with a message naming the native name."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    _append_to_config("\ntheme:\n  features:\n    - navigation.tabs\n")

    with pytest.raises(SystemExit) as exc:
        main(["build"])
    assert exc.value.code == 1

    captured = capsys.readouterr()
    assert "Traceback" not in captured.err
    assert "config_error" in captured.err
    assert "theme.features" in captured.err
    assert "navigation.tabs" in captured.err
    assert "nav.tabs" in captured.err


def test_build_with_palette_key_exits_one_pointing_to_tokens(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The removed ``palette`` key fails the build with a pointer to ``theme.tokens``."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    _append_to_config("\ntheme:\n  palette:\n    primary: indigo\n")

    with pytest.raises(SystemExit) as exc:
        main(["build"])
    assert exc.value.code == 1

    captured = capsys.readouterr()
    assert "config_error" in captured.err
    assert "theme.tokens" in captured.err


def test_build_warns_when_theme_lacks_enabled_feature_and_still_succeeds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """An enabled feature the theme lacks prints a warning but the build completes."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    bare_theme = tmp_path / "bare-theme"
    bare_theme.mkdir()
    (bare_theme / "theme.yml").write_text(
        "name: bare\nextends: base\nfeatures: []\n", encoding="utf-8"
    )
    _append_to_config(f"\ntheme:\n  path: {bare_theme}\n  features:\n    - nav.tabs\n")

    with caplog.at_level("WARNING", logger="bartleby"):
        main(["build"])

    assert (tmp_path / "mysite" / "site" / "index.html").exists()
    messages = [record.getMessage() for record in caplog.records if record.levelname == "WARNING"]
    assert any("nav.tabs" in message and "does not implement" in message for message in messages)


# --- error-message contract through the CLI --------------------------------


def _run_failing_build(capsys: pytest.CaptureFixture[str], *argv: str) -> str:
    """Run the CLI expecting exit 1 and no traceback; return the stderr text."""
    with pytest.raises(SystemExit) as exc:
        main(list(argv))
    assert exc.value.code == 1
    captured = capsys.readouterr()
    assert "Traceback" not in captured.err
    assert "Traceback" not in captured.out
    return captured.err


def test_build_unknown_top_level_key_surfaces_file_key_and_hint(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A misspelled top-level key exits 1 with the file, the key, and the suggestion."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    _append_to_config("\ncontent_type:\n  docs:\n    path: docs\n")
    err = _run_failing_build(capsys, "build")
    assert "config_error" in err
    assert "bartleby.yml" in err
    assert "content_type" in err
    assert "content_types" in err


def test_validate_unknown_nested_key_is_a_config_error_in_json(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """An unknown key below the top level fails ``validate`` with a labeled JSON error."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    _append_to_config("site:\n  title: T\n  url: https://example.com\n  bogus: 1\n")
    capsys.readouterr()
    with pytest.raises(SystemExit) as exc:
        main(["validate", "--output", "json"])
    assert exc.value.code == 1
    payload = _last_json(capsys.readouterr().out)
    assert payload["code"] == "config_error"
    assert "site.bogus: unknown key" in str(payload["error"])


def test_build_unknown_url_format_placeholder_is_a_config_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """An unknown ``url_format`` placeholder fails the build with a label, not a traceback."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    _append_to_config('content_types:\n  blog:\n    path: blog\n    url_format: "{year}/{slug}"\n')
    err = _run_failing_build(capsys, "build")
    assert "config_error" in err
    assert "content_types.blog.url_format" in err


def test_nav_target_typo_is_a_config_error_in_build_and_validate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A ``nav`` target with no file exits 1 with a label and the closest file."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    _append_to_config("nav:\n  - Home: indx.md\n")
    for command in ("build", "validate"):
        err = _run_failing_build(capsys, command)
        assert "config_error" in err
        assert "nav: entry 'Home'" in err
        assert "did you mean 'index.md'?" in err


_ON_FILES_HOOK = """
from pathlib import Path

from bartleby.content import Page


def on_files(files, config):
    page = Page(source_path=Path("gen.md"), abs_source_path=Path("gen.md"), title="Gen")
    return [*files, page]
"""

_ON_STARTUP_HOOK = """
from pathlib import Path


def on_startup(command):
    Path("content/gen.md").write_text("---\\ntitle: Gen\\n---\\n", encoding="utf-8")
"""

_ON_CONFIG_HOOK = """
def on_config(config):
    config.nav = [{"Home": "index.md"}]
"""

_ON_PRE_BUILD_HOOK = """
def on_pre_build(config):
    config.nav = [{"Home": "index.md"}]
"""


@pytest.mark.parametrize(
    "hook",
    [_ON_STARTUP_HOOK, _ON_CONFIG_HOOK, _ON_PRE_BUILD_HOOK, _ON_FILES_HOOK],
    ids=["on_startup", "on_config", "on_pre_build", "on_files"],
)
def test_validate_accepts_a_nav_that_a_hook_makes_valid(
    hook: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``validate`` passes a nav target the build accepts because a hook supplies the page."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    _append_to_config("nav:\n  - Home: index.md\n  - Gen: gen.md\n")
    hooks = tmp_path / "mysite" / "hooks"
    hooks.mkdir(exist_ok=True)
    (hooks / "gen.py").write_text(hook, encoding="utf-8")
    # validate first, on a checkout where no build has run a hook that writes the page.
    main(["validate"])
    main(["build"])


def test_validate_reports_a_nav_typo_beside_an_unrelated_hook(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A hook that cannot change the pages or the nav does not hide the typo."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    _append_to_config("nav:\n  - Home: indx.md\n")
    hooks = tmp_path / "mysite" / "hooks"
    hooks.mkdir(exist_ok=True)
    (hooks / "quiet.py").write_text("def on_shutdown():\n    pass\n", encoding="utf-8")
    assert "nav: entry 'Home'" in _run_failing_build(capsys, "validate")


def test_nav_target_that_is_a_draft_warns_once_per_command(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """``build`` and ``lint`` each say once that the entry is left out, and still succeed."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    (tmp_path / "mysite" / "content" / "wip.md").write_text(
        "---\ntitle: WIP\ndraft: true\n---\n\nSoon.\n", encoding="utf-8"
    )
    _append_to_config("nav:\n  - Home: index.md\n  - WIP: wip.md\n")
    for command in ("build", "lint"):
        caplog.clear()
        main([command])
        dropped = [
            record.getMessage() for record in caplog.records if "'WIP'" in record.getMessage()
        ]
        assert len(dropped) == 1, command
    assert 'href="/wip/"' not in (tmp_path / "mysite" / "site" / "index.html").read_text(
        encoding="utf-8"
    )


@pytest.mark.parametrize("theme_name", ["scrivener", "material"])
def test_external_nav_entry_builds_and_lints_clean(
    theme_name: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The built header links to the URL as written, with no accessibility finding."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    main(["config", "set", "theme.name", theme_name])
    _append_to_config('nav:\n  - Home: index.md\n  - Source: "https://example.org/x?a=1&b=2"\n')
    main(["build"])
    html = (tmp_path / "mysite" / "site" / "index.html").read_text(encoding="utf-8")
    assert '<a href="https://example.org/x?a=1&amp;b=2"' in html
    capsys.readouterr()

    main(["lint", "--output", "json"])
    issues = _last_json(capsys.readouterr().out)["issues"]
    assert isinstance(issues, list)
    accessibility_ids = {rule.id for rule in ACCESSIBILITY_RULES}
    assert [issue for issue in issues if issue["rule"] in accessibility_ids] == []


def test_build_bad_metadata_schema_type_surfaces_content_type_and_field(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A metadata field with an unknown type names the content type and field."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    config_path = tmp_path / "mysite" / "bartleby.yml"
    config_path.write_text(
        config_path.read_text(encoding="utf-8").replace(
            "    readtime: true\n",
            "    readtime: true\n    metadata:\n      rating:\n        type: number\n",
        ),
        encoding="utf-8",
    )
    err = _run_failing_build(capsys, "build")
    assert "content_types.blog.metadata.rating.type" in err
    assert "string" in err


def test_build_duplicate_author_id_surfaces_file_and_id(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A duplicated author id exits 1 as author_error naming the authors file and the id."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    (tmp_path / "mysite" / ".authors.yml").write_text(
        "authors:\n  default:\n    name: A\n  default:\n    name: B\n", encoding="utf-8"
    )
    err = _run_failing_build(capsys, "build")
    assert "author_error" in err
    assert ".authors.yml" in err
    assert "default" in err
    assert "duplicate" in err


def test_build_unknown_post_author_surfaces_known_ids(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A post naming an unknown author fails the build listing the known author ids."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    post = tmp_path / "mysite" / "content" / "blog" / "posts" / "hello.md"
    post.write_text("---\ntitle: Hello\nauthors: [nobody]\n---\n\nHi\n", encoding="utf-8")
    err = _run_failing_build(capsys, "build")
    assert "build_error" in err
    assert "hello.md" in err
    assert "nobody" in err
    assert "default" in err


def test_build_theme_path_without_manifest_surfaces_what_a_theme_needs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A theme.path directory with no theme.yml exits 1 as theme_error with the fix."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    (tmp_path / "mysite" / "my-theme").mkdir()
    _append_to_config("\ntheme:\n  path: my-theme\n")
    err = _run_failing_build(capsys, "build")
    assert "theme_error" in err
    assert "my-theme" in err
    assert "theme.yml" in err
    assert "fix:" in err


def test_build_missing_content_directory_surfaces_path_and_fix(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A project without content/ exits 1 as build_error naming the directory."""
    import shutil

    _scaffold_and_enter(tmp_path, monkeypatch)
    shutil.rmtree(tmp_path / "mysite" / "content")
    err = _run_failing_build(capsys, "build")
    assert "build_error" in err
    assert str(tmp_path / "mysite" / "content") in err
    assert "fix:" in err


def test_build_page_colliding_with_schema_json_is_a_clean_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A page that would overwrite schema.json exits 1 as agent_surface_error, no traceback."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    page = tmp_path / "mysite" / "content" / "schema.md"
    page.write_text("---\ntitle: Schema\nurl: schema.json\n---\n\nHi\n", encoding="utf-8")
    err = _run_failing_build(capsys, "build")
    assert "agent_surface_error" in err
    assert "schema.md" in err
    assert "schema.json" in err
    assert "fix:" in err


def test_build_page_colliding_with_schema_json_json_mode(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """In JSON mode the collision is one error object with the stable code."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    page = tmp_path / "mysite" / "content" / "schema.md"
    page.write_text("---\ntitle: Schema\nurl: schema.json\n---\n\nHi\n", encoding="utf-8")
    with pytest.raises(SystemExit) as exc:
        main(["build", "--output", "json"])
    assert exc.value.code == 1
    payload = _last_json(capsys.readouterr().out)
    assert payload["code"] == "agent_surface_error"
    assert "schema.json" in str(payload["error"])


def test_build_unknown_shortcode_surfaces_template_to_create(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """An unknown shortcode fails the build naming the page and the template to add."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    page = tmp_path / "mysite" / "content" / "blog" / "posts" / "hello.md"
    page.write_text("---\ntitle: Hello\n---\n\n[% banner %]\n", encoding="utf-8")
    err = _run_failing_build(capsys, "build")
    assert "hello.md" in err
    assert "shortcodes/banner.html" in err


def test_missing_config_names_the_path_and_how_to_create_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Running build outside a project is a usage error (exit 2) with the next step."""
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit) as exc:
        main(["build"])
    assert exc.value.code == 2
    err = capsys.readouterr().err
    assert "bartleby.yml" in err
    assert "bartleby new site" in err
    assert "--config" in err


# --- global flags: --quiet and --verbose ------------------------------------


def test_quiet_build_prints_no_summary(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``--quiet`` suppresses the text summary of a successful build."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    capsys.readouterr()
    main(["build", "--quiet"])
    assert capsys.readouterr().out == ""
    assert (tmp_path / "mysite" / "site" / "index.html").exists()


def test_quiet_does_not_hide_json_or_data_commands(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """JSON output and data-returning commands are the product, so quiet leaves them alone."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    capsys.readouterr()
    main(["build", "--quiet", "--output", "json"])
    assert "pages" in _last_json(capsys.readouterr().out)
    main(["content", "list", "--quiet"])
    assert capsys.readouterr().out.strip() != ""


def test_quiet_still_reports_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``--quiet`` never hides a failure."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    _append_to_config("\nbogus_key: 1\n")
    with pytest.raises(SystemExit) as exc:
        main(["build", "--quiet"])
    assert exc.value.code == 1
    assert "bogus_key" in capsys.readouterr().err


def test_quiet_raises_log_threshold_and_verbose_lowers_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``--quiet`` keeps warnings off stderr; ``--verbose`` adds debug detail."""
    monkeypatch.delenv("BARTLEBY_DEBUG", raising=False)
    _enter_site(tmp_path, monkeypatch, {"content/index.md": "[x](gone.md)\n"})
    capsys.readouterr()
    main(["build", "--quiet"])
    assert capsys.readouterr().err == ""
    main(["build", "--verbose"])
    stderr = capsys.readouterr().err
    assert "DEBUG: " in stderr
    assert "WARNING: crossref: index.md -> gone.md" in stderr
    main(["build"])
    assert "DEBUG: " not in (stderr := capsys.readouterr().err)
    assert stderr.count("WARNING: ") == 1


def test_verbose_build_logs_progress_detail(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """``--verbose`` surfaces per-phase detail that a normal build does not log."""
    monkeypatch.delenv("BARTLEBY_DEBUG", raising=False)
    _scaffold_and_enter(tmp_path, monkeypatch)
    with caplog.at_level("DEBUG", logger="bartleby"):
        main(["build", "--verbose"])
    messages = [record.getMessage() for record in caplog.records if record.levelname == "DEBUG"]
    assert any("discovered" in message for message in messages)
    assert any("wrote" in message for message in messages)


def test_quiet_and_verbose_conflict_is_a_usage_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Asking for both is contradictory; argparse reports it and exits 2."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    with pytest.raises(SystemExit) as exc:
        main(["build", "--quiet", "--verbose"])
    assert exc.value.code == 2
    assert "not allowed with" in capsys.readouterr().err


# --- ai.skills.regenerate_on_build -------------------------------------------


def test_build_regenerates_skills_when_configured(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``ai.skills.regenerate_on_build: true`` writes the three skills after a build."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    _append_to_config("\nai:\n  skills:\n    regenerate_on_build: true\n")
    main(["build"])
    skills_dir = tmp_path / "mysite" / ".claude" / "skills"
    assert sorted(path.name for path in skills_dir.iterdir()) == [
        "bartleby-ops.md",
        "bartleby-review.md",
        "bartleby-write.md",
    ]


def test_build_leaves_skills_alone_by_default_and_on_dry_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Without the setting, or on a dry run, a build writes no skills."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    main(["build"])
    assert not (tmp_path / "mysite" / ".claude").exists()
    _append_to_config("\nai:\n  skills:\n    regenerate_on_build: true\n")
    main(["build", "--dry-run"])
    assert not (tmp_path / "mysite" / ".claude").exists()


# --- serve --dirty -----------------------------------------------------------


def test_serve_dirty_flag_is_gone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Incremental rebuilds are a non-goal, so ``serve --dirty`` is an unknown argument."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    with pytest.raises(SystemExit) as exc:
        main(["serve", "--dirty"])
    assert exc.value.code == 2
    assert "--dirty" in capsys.readouterr().err


def test_build_set_overrides_the_site_title(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``build --set site.title=...`` renders the overridden title."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    main(["build", "--set", "site.title=Overridden Title Zed"])
    html = (tmp_path / "mysite" / "site" / "index.html").read_text(encoding="utf-8")
    assert "Overridden Title Zed" in html


def test_build_set_is_repeatable_and_last_wins(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Repeated ``--set`` flags accumulate and a repeated key keeps the last value."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    main(["build", "--set", "site.title=Stale Name", "--set", "site.title=Second Title"])
    html = (tmp_path / "mysite" / "site" / "index.html").read_text(encoding="utf-8")
    assert "Second Title" in html
    assert "Stale Name" not in html


def test_build_set_without_equals_exits_nonzero_naming_set(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A ``--set`` token with no ``=`` fails with a ``--set``-labeled message."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    with pytest.raises(SystemExit) as exc:
        main(["build", "--set", "site.title"])
    assert exc.value.code != 0
    err = capsys.readouterr().err
    assert "--set" in err
    assert "site.title" in err


def test_validate_set_failure_is_labeled_set(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``validate --set`` runs the override through the validator and labels the failure."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    with pytest.raises(SystemExit) as exc:
        main(["validate", "--set", "dev_server.port=notaport"])
    assert exc.value.code != 0
    assert "--set: dev_server.port" in capsys.readouterr().err


def test_validate_accepts_valid_set(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``validate --set`` with a legal override passes, and the override reaches the validator.

    The file holds a port the validator rejects, so the run can only pass if the
    override replaced it before validation.
    """
    _scaffold_and_enter(tmp_path, monkeypatch)
    _append_to_config("\ndev_server:\n  port: notaport\n")
    with pytest.raises(SystemExit):
        main(["validate"])
    main(["validate", "--set", "dev_server.port=9100", "--output", "json"])
    assert _last_json(capsys.readouterr().out)["valid"] is True


def test_serve_passes_set_overrides_to_devserver(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``serve --set`` applies to the host/port lookup and reaches the DevServer."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    captured: dict[str, object] = {}

    class FakeDevServer:
        def __init__(self, *args: object, **kwargs: object) -> None:
            captured["kwargs"] = kwargs

        def run(self) -> None:
            captured["ran"] = True

    monkeypatch.setattr("bartleby.server.DevServer", FakeDevServer)
    main(["serve", "--set", "dev_server.port=9123"])
    kwargs = captured["kwargs"]
    assert isinstance(kwargs, dict)
    assert kwargs["port"] == 9123
    assert kwargs["overrides"] == ["dev_server.port=9123"]


def test_build_base_url_renders_canonical_urls_against_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``build --base-url`` makes the canonical link absolute against that base."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    main(["build", "--base-url", "https://x.test"])
    html = (tmp_path / "mysite" / "site" / "index.html").read_text(encoding="utf-8")
    assert 'rel="canonical" href="https://x.test/' in html


def test_validate_accepts_base_url(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``validate --base-url`` is accepted and the override reaches the validator.

    The file holds a ``site.url`` the validator rejects, so the run can only pass
    if ``--base-url`` replaced it before validation.
    """
    _scaffold_and_enter(tmp_path, monkeypatch)
    _append_to_config("\nsite:\n  title: Base URL Site\n  url: not-a-url\n")
    with pytest.raises(SystemExit):
        main(["validate"])
    main(["validate", "--base-url", "https://x.test", "--output", "json"])
    assert _last_json(capsys.readouterr().out)["valid"] is True


# --- global flags before the subcommand name ---------------------------------


def test_output_json_before_the_subcommand_prints_json(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``bartleby --output json validate`` prints JSON; the subparser keeps the value."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    main(["--output", "json", "validate"])
    assert _last_json(capsys.readouterr().out)["valid"] is True


def test_quiet_before_the_subcommand_silences_the_confirmation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``bartleby --quiet build`` prints nothing on success."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    capsys.readouterr()
    main(["--quiet", "build"])
    assert capsys.readouterr().out == ""


def test_config_before_the_subcommand_is_honored(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``bartleby --config PATH validate`` finds the config from another directory."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    monkeypatch.chdir(tmp_path)
    main(["--config", str(tmp_path / "mysite" / "bartleby.yml"), "validate", "--output", "json"])
    assert _last_json(capsys.readouterr().out)["valid"] is True


def test_global_flag_after_the_subcommand_wins_over_one_before(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``bartleby --output text validate --output json`` prints JSON."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    main(["--output", "text", "validate", "--output", "json"])
    assert _last_json(capsys.readouterr().out)["valid"] is True


def test_serve_passes_base_url_as_a_site_url_override(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``serve --base-url`` is accepted and reaches the DevServer as a ``site.url`` override."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    captured: dict[str, object] = {}

    class FakeDevServer:
        def __init__(self, *args: object, **kwargs: object) -> None:
            captured["kwargs"] = kwargs

        def run(self) -> None:
            captured["ran"] = True

    monkeypatch.setattr("bartleby.server.DevServer", FakeDevServer)
    main(["serve", "--base-url", "https://x.test"])
    kwargs = captured["kwargs"]
    assert isinstance(kwargs, dict)
    assert kwargs["overrides"] == ["site.url=https://x.test"]


def test_base_url_wins_over_a_set_of_site_url(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``--base-url`` is applied after ``--set``, so it wins on ``site.url``."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    main(["build", "--set", "site.url=https://set.test", "--base-url", "https://x.test"])
    html = (tmp_path / "mysite" / "site" / "index.html").read_text(encoding="utf-8")
    assert 'rel="canonical" href="https://x.test/' in html


def test_new_site_quotes_a_name_with_a_double_quote_and_a_backslash(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The site name lands in ``site.title`` exactly, however it needs quoting in YAML."""
    monkeypatch.chdir(tmp_path)
    name = 'q"uo\\te'
    main(["new", "site", name])
    config = load_config(tmp_path / name / "bartleby.yml")
    assert config.site.title == name
    monkeypatch.chdir(tmp_path / name)
    main(["build"])
    html = (tmp_path / name / "site" / "index.html").read_text(encoding="utf-8")
    assert "q&#34;uo\\te" in html or 'q"uo\\te' in html


# Characters YAML rejects, or folds to a space, when they sit raw inside double quotes.
_YAML_UNSAFE_NAMES = [
    pytest.param("Don\x92t panic", id="c1-control"),
    pytest.param("one\x85two", id="next-line"),
    pytest.param("one\x7ftwo", id="delete"),
    pytest.param("one\u2028two", id="line-separator"),
    pytest.param("one\u2029two", id="paragraph-separator"),
    pytest.param("one\ufffftwo", id="noncharacter"),
]


@pytest.mark.parametrize("name", _YAML_UNSAFE_NAMES)
@pytest.mark.parametrize("flags", [[], ["--blog", "--full-config"]])
def test_new_site_name_with_yaml_unsafe_characters_round_trips(
    name: str, flags: list[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The name reaches ``site.title`` as typed, and the scaffolded site builds."""
    monkeypatch.chdir(tmp_path)
    main(["new", "site", name, *flags])
    config_path = tmp_path / name / "bartleby.yml"
    assert load_config(config_path).site.title == name
    main(["build", "--config", str(config_path)])


@pytest.mark.parametrize("title", _YAML_UNSAFE_NAMES)
def test_new_post_and_page_titles_with_yaml_unsafe_characters_round_trip(
    title: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Both commands write a title that reads back as typed, and the site builds."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    content = tmp_path / "mysite" / "content"
    before = set(content.rglob("*.md"))
    main(["new", "post", title, "--type", "blog"])
    main(["new", "page", title])
    written = set(content.rglob("*.md")) - before
    assert len(written) == 2
    for path in written:
        text = path.read_text(encoding="utf-8")
        assert parse_front_matter(text)[0]["title"] == title
        path.write_text(text.replace("draft: true\n", ""), encoding="utf-8")
    main(["build"])


@pytest.mark.parametrize(
    ("arguments", "refused"),
    [
        pytest.param(["new", "site", "Don\udc92t"], "Don\udc92t", id="new-site"),
        pytest.param(
            ["new", "post", "Don\udc92t", "--type", "notes"], "Don\udc92t", id="new-post"
        ),
        pytest.param(["new", "page", "Don\udc92t"], "Don\udc92t", id="new-page"),
        pytest.param(["new", "page", "Hello", "--dir", "Don\udc92t"], "Don\udc92t", id="page-dir"),
        pytest.param(["config", "set", "site.title", "Don\udc92t"], "Don\udc92t", id="config-set"),
        pytest.param(
            ["build", "--set", "site.title=Don\udc92t"], "site.title=Don\udc92t", id="set-override"
        ),
        pytest.param(
            ["build", "--base-url", "https://x.dev/\udc92"], "https://x.dev/\udc92", id="base-url"
        ),
        pytest.param(["build", "--config", "Don\udc92t.yml"], "Don\udc92t.yml", id="config-path"),
    ],
)
@pytest.mark.parametrize("output", ["text", "json"])
def test_argument_that_is_not_utf8_is_a_usage_error_and_changes_nothing(
    arguments: list[str],
    refused: str,
    output: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A raw cp1252 byte arrives as a lone surrogate, which no file Bartleby writes can hold."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    # A content type with no directory yet, so a directory made before the check shows too.
    main(["enable", "blog", "notes"])
    before = {path: path.is_file() and path.read_bytes() for path in tmp_path.rglob("*")}
    capsys.readouterr()

    with pytest.raises(SystemExit) as exc:
        main([*arguments, "--output", output])

    assert exc.value.code == 2
    captured = capsys.readouterr()
    message = f"{refused!r} is not valid UTF-8 text (fix: "
    if output == "json":
        payload = _last_json(captured.out)
        assert payload["code"] == "usage_error"
        assert message in payload["error"]
    else:
        assert message in captured.err
    after = {path: path.is_file() and path.read_bytes() for path in tmp_path.rglob("*")}
    assert after == before


def test_new_page_title_keeps_printable_unicode_readable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Accents and emoji are written as typed, not as escapes."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    main(["new", "page", "Caf\u00e9 launch \U0001f680"])
    page = tmp_path / "mysite" / "content" / "cafe-launch.md"
    assert '\ntitle: "Caf\u00e9 launch \U0001f680"\n' in page.read_text(encoding="utf-8")


def test_new_site_removes_its_directory_when_scaffolding_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A failure after the directory is made leaves nothing behind, so a retry can run."""
    monkeypatch.chdir(tmp_path)

    def _fail(*_args: object, **_kwargs: object) -> None:
        raise RuntimeError("disk full")

    monkeypatch.setattr(cli, "_copy_starter_tree", _fail)
    _out, err = _run_code_failure(capsys, "new", "site", "mysite")
    assert err.startswith("error [internal_error] RuntimeError: disk full ")
    assert not (tmp_path / "mysite").exists()


def _enter_site(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, files: dict[str, str]) -> None:
    """Write a small site with a ``blog`` type, plus ``files``, and chdir into it."""
    config = (
        "site:\n  title: T\n  url: https://example.com\ncontent_types:\n  blog:\n    path: blog\n"
    )
    for name, text in {"bartleby.yml": config, "content/index.md": "Home.\n", **files}.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    monkeypatch.chdir(tmp_path)


def _run_failing(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[str, str]:
    """Run a command that must exit 1 and return its stdout and stderr."""
    capsys.readouterr()
    with pytest.raises(SystemExit) as exc:
        main(list(argv))
    assert exc.value.code == 1
    captured = capsys.readouterr()
    assert "Traceback" not in captured.err
    return captured.out, captured.err


@pytest.mark.parametrize(
    ("front_matter", "message"),
    [
        ("date: 12/24/2026", "date: '12/24/2026' is not a calendar date (fix: use YYYY-MM-DD)"),
        (
            'draft: "true"',
            "draft: 'true' is not a boolean (fix: use true or false without quotes)",
        ),
        (
            "hidden: maybe",
            "hidden: 'maybe' is not a boolean (fix: use true or false without quotes)",
        ),
    ],
    ids=["date", "draft", "hidden"],
)
def test_unusable_front_matter_fails_build_and_validate(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    front_matter: str,
    message: str,
) -> None:
    """``build`` and ``validate`` each report the value once, naming the page."""
    _enter_site(tmp_path, monkeypatch, {"content/blog/a.md": f"---\n{front_matter}\n---\n"})

    _out, err = _run_failing(capsys, "build")
    assert err.splitlines() == [f"error [build_error] blog/a.md: {message}"]

    out, _err = _run_failing(capsys, "validate")
    assert [line for line in out.splitlines() if "[E0" in line] == [
        f"blog/a.md:2 [E001] {message}"
    ]
    (error,) = _failed_validation(capsys)["errors"]
    field, _separator, field_message = message.partition(": ")
    assert (error["field"], error["message"]) == (field, field_message)


@pytest.mark.parametrize(
    "command",
    [
        ("content", "list"),
        ("content", "get", "blog/a.md"),
        ("export",),
        ("schema", "taxonomies"),
        ("generate-skill",),
    ],
    ids=" ".join,
)
def test_commands_that_skip_validation_warn_about_unusable_front_matter(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    command: tuple[str, ...],
) -> None:
    """A command that reads pages without validating them names the value it cannot use."""
    _enter_site(tmp_path, monkeypatch, {"content/blog/a.md": "---\ndate: 12/24/2026\n---\n"})
    main(list(command))
    assert [record.getMessage() for record in caplog.records] == [
        "blog/a.md: date: '12/24/2026' is not a calendar date (fix: use YYYY-MM-DD)"
    ]


def test_content_list_warns_once_about_an_unusable_hidden_value(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """``content list`` names a ``hidden`` value it cannot use, once."""
    _enter_site(tmp_path, monkeypatch, {"content/blog/a.md": '---\nhidden: "yes"\n---\n'})
    main(["content", "list"])
    assert [record.getMessage() for record in caplog.records] == [
        "blog/a.md: hidden: 'yes' is not a boolean (fix: use true or false without quotes)"
    ]


_DATED_CONFIG = (
    "site: {title: T, url: https://example.com}\n"
    "content_types: {blog: {path: blog, url_format: '{date}/{slug}'}}\n"
)
_DATELESS_MESSAGE = (
    "`content_types.blog.url_format` uses `{date}`, but this page has no date "
    "(fix: add a `date` to the page's front matter, "
    "or remove `{date}` from `content_types.blog.url_format`)"
)


def test_validate_reports_each_dateless_page_with_its_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``E002`` names the page, once per page, and leaves out a page whose date was rejected."""
    _enter_site(
        tmp_path,
        monkeypatch,
        {
            "bartleby.yml": _DATED_CONFIG,
            "content/blog/a.md": "A.\n",
            "content/blog/b.md": "B.\n",
            "content/blog/c.md": "---\ndate: 12/24/2026\n---\n",
        },
    )
    out, _err = _run_failing(capsys, "validate")
    assert [line for line in out.splitlines() if "[E0" in line] == [
        "blog/c.md:2 [E001] date: '12/24/2026' is not a calendar date (fix: use YYYY-MM-DD)",
        f"blog/a.md [E002] url: {_DATELESS_MESSAGE}",
        f"blog/b.md [E002] url: {_DATELESS_MESSAGE}",
    ]


@pytest.mark.parametrize(
    ("command", "code"),
    [
        (("build",), "build_error"),
        (("render", "index.md"), "build_error"),
        (("content", "list"), "content_error"),
        (("content", "get", "blog/a.md"), "content_error"),
        (("export",), "content_error"),
    ],
    ids=["build", "render", "content-list", "content-get", "export"],
)
def test_dateless_page_is_a_labeled_json_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    command: tuple[str, ...],
    code: str,
) -> None:
    """Every command that places pages reports the page in its JSON error object."""
    _enter_site(
        tmp_path, monkeypatch, {"bartleby.yml": _DATED_CONFIG, "content/blog/a.md": "A.\n"}
    )
    out, _err = _run_failing(capsys, *command, "--output", "json")
    assert json.loads(out) == _page_error_object(code, "blog/a.md", _DATELESS_MESSAGE)


def test_build_labels_a_jinja_error_inside_a_shortcode(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Each page that calls a broken fragment prints one labeled line and no traceback."""
    _enter_site(
        tmp_path,
        monkeypatch,
        {
            "shortcodes/broken.html": "{{ missing.attr }}",
            "shortcodes/unclosed.html": "{% if %}",
            "content/a.md": "[% broken %]\n",
            "content/b.md": "[% unclosed %]\n",
        },
    )
    _out, err = _run_failing(capsys, "build")
    first, second = err.splitlines()
    assert first.startswith(
        "error [build_error] a.md: shortcode 'broken' failed: UndefinedError: "
    )
    assert second.startswith("error [build_error] b.md: shortcode 'unclosed' failed: ")
    assert "line 1 of shortcodes/unclosed.html" in second


def test_null_toc_class_builds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``toc_class:`` with no value drops the class, as Python-Markdown allows."""
    config = (
        "site: {title: T, url: https://example.com}\n"
        "markdown_extensions: [{name: toc, config: {toc_class: }}]\n"
    )
    page = "# Hi\n\n[TOC]\n"
    _enter_site(tmp_path, monkeypatch, {"bartleby.yml": config, "content/index.md": page})
    main(["render", "index.md"])
    assert 'href="#hi"' in capsys.readouterr().out


def test_accepted_options_render_without_a_trial(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Options are tried again only after a failure, and a default value changes nothing."""

    def refuse(*_args: object) -> None:
        raise AssertionError("the options were tried without a failure")

    monkeypatch.setattr("bartleby.markdown_pipeline._require_accepted_options", refuse)
    plain = "site: {title: T, url: https://example.com}\n"
    bodies: list[str] = []
    for entry in ("", "markdown_extensions: [{name: toc, config: {toc_depth: 6}}]\n"):
        files = {"bartleby.yml": plain + entry, "content/index.md": "# Hi\n\n## There\n"}
        _enter_site(tmp_path, monkeypatch, files)
        capsys.readouterr()
        main(["render", "index.md"])
        bodies.append(capsys.readouterr().out)
    assert "There" in bodies[0]
    assert bodies[0] == bodies[1]


def test_snippet_url_over_the_size_limit_is_a_page_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A correct ``url_max_size`` is not blamed for a page that asks for a bigger file."""

    class _BigResponse(io.BytesIO):
        status = 200
        headers: ClassVar[dict[str, str]] = {"content-length": "3000"}

    def respond(*_args: object, **_options: object) -> _BigResponse:
        return _BigResponse(b"a" * 3000)

    monkeypatch.setattr("urllib.request.urlopen", respond)
    config = (
        "site: {title: T, url: https://example.com}\n"
        "markdown_extensions:\n"
        "  - {name: pymdownx.snippets, config: {url_download: true, url_max_size: 1000}}\n"
    )
    page = '--8<-- "http://localhost:9/big.md"\n'
    _enter_site(tmp_path, monkeypatch, {"bartleby.yml": config, "content/index.md": page})
    _out, err = _run_failing(capsys, "build")
    assert err.startswith("error [build_error] index.md: cannot read a snippet (refusing to read ")
    assert "`url_*`" in err


def test_bad_snippet_in_a_listing_intro_names_the_intro(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The intro is rendered apart from the pages, and its file is named too."""
    config = (
        "site: {title: T, url: https://example.com}\n"
        "content_types: {blog: {path: blog/posts}}\n"
        "markdown_extensions: [{name: pymdownx.snippets, config: {check_paths: true}}]\n"
    )
    intro = '--8<-- "nope.md"\n'
    _enter_site(tmp_path, monkeypatch, {"bartleby.yml": config, "content/blog/index.md": intro})
    _out, err = _run_failing(capsys, "build")
    assert err.startswith("error [content_error] blog/index.md: ")
    assert "Snippet at path 'nope.md' could not be found" in err
    assert "(fix: " in err


def test_bug_that_an_accepted_option_reaches_in_bartleby_keeps_its_traceback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A failure in Bartleby's own Markdown pass is a bug, whatever options the site sets."""

    def boom(*_args: object) -> None:
        raise ValueError("boom")

    monkeypatch.setattr("bartleby.accessibility.AccessibilityMarkup.extendMarkdown", boom)
    config = (
        "site: {title: T, url: https://example.com}\n"
        "markdown_extensions: [{name: toc, config: {permalink: true}}]\n"
    )
    _enter_site(tmp_path, monkeypatch, {"bartleby.yml": config})
    _out, err = _run_code_failure(capsys, "build")
    assert err.startswith("error [internal_error] ValueError: boom ")


@pytest.mark.parametrize("quiet", [(), ("--quiet",)], ids=["default", "quiet"])
@pytest.mark.parametrize(
    "command",
    [
        ("export", "--include-content"),
        ("content", "list", "--output", "json"),
        ("schema", "taxonomies", "--output", "json"),
        ("generate-skill",),
    ],
    ids=["export", "content-list", "schema-taxonomies", "generate-skill"],
)
def test_page_with_an_unreadable_draft_value_is_never_published(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    command: tuple[str, ...],
    quiet: tuple[str, ...],
) -> None:
    """A ``draft`` that cannot be read counts as a draft wherever nothing validates it."""
    _enter_site(
        tmp_path,
        monkeypatch,
        {
            "bartleby.yml": "site: {title: T, url: https://example.com}\n"
            "taxonomies: {tags: {}}\n"
            "content_types: {blog: {path: blog, taxonomies: [tags]}}\n",
            "content/blog/shown.md": "---\ntags: [visible]\n---\n\nPublic.\n",
            "content/blog/hidden.md": '---\ndraft: "true"\ntags: [leak]\n---\n\nleak body\n',
        },
    )
    main([*command, *quiet])
    output = capsys.readouterr().out
    skills = "".join(
        path.read_text(encoding="utf-8") for path in (tmp_path / ".claude").rglob("*.md")
    )
    assert "visible" in output + skills or "shown.md" in output
    assert "leak" not in output + skills
    assert "hidden.md" not in output + skills


def test_content_get_reports_an_unreadable_draft_value_as_a_draft(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``content get`` still returns the page, marked as a draft."""
    _enter_site(tmp_path, monkeypatch, {"content/blog/a.md": '---\ndraft: "false"\n---\n'})
    main(["content", "get", "blog/a.md", "--output", "json"])
    assert _last_json(capsys.readouterr().out)["metadata"]["draft"] is True


def test_dateless_draft_does_not_stop_skills_after_a_build(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The build drops the draft, and the skills it regenerates need no URL for it."""
    _enter_site(
        tmp_path,
        monkeypatch,
        {
            "bartleby.yml": _DATED_CONFIG + "ai: {skills: {regenerate_on_build: true}}\n",
            "content/blog/a.md": "---\ndate: 2026-03-01\n---\n",
            "content/blog/d.md": "---\ndraft: true\n---\n",
        },
    )
    main(["build"])
    assert list((tmp_path / ".claude" / "skills").rglob("*.md"))


@pytest.mark.parametrize(
    ("command", "code"),
    [
        (("content", "list"), "content_error"),
        (("content", "get", "blog/a.md"), "content_error"),
        (("export",), "content_error"),
        (("render", "index.md"), "build_error"),
    ],
    ids=["content-list", "content-get", "export", "render"],
)
def test_rejected_date_in_a_dated_url_names_the_value(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    command: tuple[str, ...],
    code: str,
) -> None:
    """A page whose ``date`` is not a date is not told that it has none."""
    _enter_site(
        tmp_path,
        monkeypatch,
        {"bartleby.yml": _DATED_CONFIG, "content/blog/a.md": "---\ndate: 12/24/2026\n---\n"},
    )
    out, _err = _run_failing(capsys, *command, "--quiet", "--output", "json")
    message = "date: '12/24/2026' is not a calendar date (fix: use YYYY-MM-DD)"
    assert json.loads(out) == _page_error_object(code, "blog/a.md", message)


_FAILING_HOOK = (
    "def on_page_content(html, page, config):\n    raise KeyError('x')  # the hook line\n"
)


def _page_error_object(code: str, file: str, message: str) -> dict[str, object]:
    """The JSON object for one page's error; only a ``build_error`` lists its errors."""
    payload: dict[str, object] = {"code": code, "error": message, "file": file}
    if code == "build_error":
        payload["errors"] = [{"file": file, "message": message}]
    return payload


def _run_code_failure(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[str, str]:
    """Run a command whose failure must print a traceback; return its stdout and stderr."""
    capsys.readouterr()
    with pytest.raises(SystemExit) as exc:
        main(list(argv))
    assert exc.value.code == 1
    captured = capsys.readouterr()
    assert "Traceback" not in captured.out
    assert "Traceback (most recent call last):" in captured.err
    return captured.out, captured.err


def test_every_labeled_error_has_a_code() -> None:
    """The CLI's code table covers the labeled types and nothing else."""
    assert set(cli._ERROR_CODES) == set(LABELED_ERRORS)


@pytest.mark.parametrize("output", ["text", "json"])
def test_hook_failure_prints_the_labeled_line_then_the_traceback(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    output: str,
) -> None:
    """A failing hook exits 1 as ``plugin_error``, with its own line in the traceback."""
    _enter_site(
        tmp_path, monkeypatch, {"hooks/seo.py": _FAILING_HOOK, "site/index.html": "previous"}
    )
    out, err = _run_code_failure(capsys, "build", "--output", output)

    line, _newline, rest = err.partition("\n")
    assert re.fullmatch(
        r"error \[plugin_error\] hooks/seo\.py: on_page_content: KeyError: 'x' \(fix: .+\)", line
    )
    assert rest.startswith("Traceback (most recent call last):")
    assert "raise KeyError('x')  # the hook line" in rest
    if output == "json":
        message = line.removeprefix("error [plugin_error] ")
        assert json.loads(out) == {"code": "plugin_error", "error": message}
    else:
        assert out == ""

    # The failed build leaves the last output alone and no staging directory behind.
    assert (tmp_path / "site" / "index.html").read_text(encoding="utf-8") == "previous"
    assert not list(tmp_path.glob(".bartleby-*"))


@pytest.mark.parametrize("output", ["text", "json"])
def test_unlabeled_exception_is_an_internal_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    output: str,
) -> None:
    """A bug exits 1 as ``internal_error`` with a hint to report it, then the traceback."""
    _enter_site(tmp_path, monkeypatch, {})

    def boom(args: object) -> None:
        raise RuntimeError("boom")

    monkeypatch.setattr(cli, "_cmd_build", boom)
    out, err = _run_code_failure(capsys, "build", "--output", output)

    line, _newline, rest = err.partition("\n")
    assert line.startswith("error [internal_error] RuntimeError: boom (fix: ")
    assert "this is a bug in Bartleby" in line
    assert "https://github.com/MasonEgger/bartleby/issues" in line
    assert rest.startswith("Traceback (most recent call last):")
    assert rest.rstrip().endswith("RuntimeError: boom")
    if output == "json":
        message = line.removeprefix("error [internal_error] ")
        assert json.loads(out) == {"code": "internal_error", "error": message}
    else:
        assert out == ""


@pytest.mark.parametrize("error", [SystemExit(7), KeyboardInterrupt()], ids=["exit", "interrupt"])
def test_exit_and_interrupt_are_not_internal_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, error: BaseException
) -> None:
    """The last handler takes exceptions only, so an exit or Ctrl+C leaves unchanged."""
    _enter_site(tmp_path, monkeypatch, {})

    def boom(args: object) -> None:
        raise error

    monkeypatch.setattr(cli, "_cmd_build", boom)
    with pytest.raises(type(error)) as exc:
        main(["build"])
    assert exc.value is error


def test_internal_error_propagates_under_debug(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``BARTLEBY_DEBUG=1`` lets the exception leave ``main``."""
    _enter_site(tmp_path, monkeypatch, {})
    monkeypatch.setenv("BARTLEBY_DEBUG", "1")

    def boom(args: object) -> None:
        raise RuntimeError("boom")

    monkeypatch.setattr(cli, "_cmd_build", boom)
    with pytest.raises(RuntimeError, match="boom"):
        main(["build"])


@pytest.mark.skipif(
    not hasattr(os, "geteuid") or os.geteuid() == 0, reason="file modes do not bind this user"
)
def test_unreadable_content_file_is_an_internal_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A page the OS will not open gets the labeled line, not only a traceback."""
    _enter_site(tmp_path, monkeypatch, {"content/secret.md": "S.\n"})
    (tmp_path / "content" / "secret.md").chmod(0)
    _out, err = _run_code_failure(capsys, "content", "list")
    assert err.startswith("error [internal_error] PermissionError: ")
    assert "secret.md" in err.splitlines()[0]


def test_result_that_cannot_be_printed_is_an_internal_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A failure while rendering the result is reported like one in the command."""
    _enter_site(tmp_path, monkeypatch, {})
    monkeypatch.setattr(cli, "_cmd_build", lambda args: object())
    _out, err = _run_code_failure(capsys, "build")
    assert err.startswith("error [internal_error] AttributeError: ")


def test_value_error_in_the_render_is_not_a_page_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A bare ValueError out of the Markdown renderer is a bug and keeps its traceback."""
    _enter_site(tmp_path, monkeypatch, {})

    def boom(*args: object) -> None:
        raise ValueError("boom")

    monkeypatch.setattr("bartleby.build.render_markdown", boom)
    _out, err = _run_code_failure(capsys, "build")
    assert err.startswith("error [internal_error] ValueError: boom ")


def test_hook_may_raise_a_subclass_of_a_labeled_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The code of a labeled error a hook derives its own type from is the base type's."""
    hook = (
        "from bartleby.config import ConfigError\n"
        "class SeoError(ConfigError): ...\n"
        "def on_config(config):\n"
        "    raise SeoError('no seo key', hint='add it')\n"
    )
    _enter_site(tmp_path, monkeypatch, {"hooks/seo.py": hook})
    _out, err = _run_failing(capsys, "build")
    assert err == "error [config_error] no seo key (fix: add it)\n"


def test_usage_and_labeled_errors_keep_their_codes_and_print_no_traceback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The last handler never sees an error an earlier one names."""
    _enter_site(tmp_path, monkeypatch, {"content/index.md": "[% nope %]\n"})
    _out, err = _run_failing(capsys, "build")
    assert err.startswith("error [build_error] index.md: ")

    with pytest.raises(SystemExit) as exc:
        main(["new", "post", "--type", "nope", "Title"])
    assert exc.value.code == 2
    err = capsys.readouterr().err
    assert err.startswith("error [usage_error] ")
    assert "Traceback" not in err


def test_validate_lines_for_a_link_and_a_template_carry_hints(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``E003`` and ``E004`` say how to fix the page."""
    _enter_site(
        tmp_path,
        monkeypatch,
        {"content/index.md": "---\ntemplate: gone.html\n---\n[x](nope.md)\n"},
    )
    out, _err = _run_failing(capsys, "validate")
    template, link = [line for line in out.splitlines() if "[E0" in line]
    assert template.endswith(
        "(fix: create templates/gone.html, or correct `template:` in the page's front matter)"
    )
    assert link.endswith(
        "(fix: correct the path in the link, or create the page content/nope.md "
        "(a draft does not count))"
    )


@pytest.mark.parametrize(
    ("template", "problem"),
    [(b"{% if %}", "line 1 of p.html"), (b"caf\xe9", "UTF-8")],
    ids=["syntax", "encoding"],
)
def test_validate_reports_a_template_override_that_does_not_load(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    template: bytes,
    problem: str,
) -> None:
    """A broken override is an ``E003`` line with a fix, not a traceback."""
    _enter_site(
        tmp_path,
        monkeypatch,
        {"content/index.md": "---\ntemplate: p.html\n---\nHome.\n", "templates/p.html": ""},
    )
    (tmp_path / "templates" / "p.html").write_bytes(template)
    out, _err = _run_failing(capsys, "validate")
    (line,) = [line for line in out.splitlines() if "[E003]" in line]
    assert line.startswith("index.md:")
    assert problem in line.partition("(fix: ")[2]


@pytest.mark.parametrize("output", ["text", "json"])
@pytest.mark.parametrize(
    ("statement", "exception"),
    [
        ("import sys; sys.exit(0)", "SystemExit: 0"),
        ("from bartleby.build import BuildError; raise BuildError([])", "ValueError: "),
    ],
    ids=["exit", "empty-build-error"],
)
def test_hook_cannot_end_the_build_in_silence(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    output: str,
    statement: str,
    exception: str,
) -> None:
    """An exit or an error that lists nothing is a ``plugin_error`` naming the hook."""
    _enter_site(
        tmp_path, monkeypatch, {"hooks/a.py": f"def on_config(config):\n    {statement}\n"}
    )
    out, err = _run_code_failure(capsys, "build", "--output", output)
    assert err.startswith(f"error [plugin_error] hooks/a.py: on_config: {exception}")
    if output == "json":
        assert json.loads(out)["code"] == "plugin_error"


# --- render and validate through the build's render path ----------------------


def _json_result(capsys: pytest.CaptureFixture[str], *argv: str) -> dict[str, Any]:
    """Run a command that must succeed under ``--output json`` and return its payload."""
    capsys.readouterr()
    main([*argv, "--output", "json"])
    return _last_json(capsys.readouterr().out)


def _failed_validation(capsys: pytest.CaptureFixture[str], *argv: str) -> dict[str, Any]:
    """Run ``validate --output json``, which must exit 1, and return its payload."""
    out, _err = _run_failing(capsys, "validate", *argv, "--output", "json")
    return _last_json(out)


def test_render_prints_the_body_the_built_page_embeds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A shortcode's ``build`` value and an ``on_page_content`` hook show as in the build."""
    _enter_site(
        tmp_path,
        monkeypatch,
        {
            "content/index.md": "Home.\n\n[% version %]\n",
            "shortcodes/version.html": "<b>{{ build.bartleby_version }}</b>",
            "hooks/x.py": "def on_page_content(html, page, config):\n"
            "    return html + '<!-- hooked -->'\n",
        },
    )
    capsys.readouterr()
    main(["render", "index.md"])
    body = capsys.readouterr().out.rstrip("\n")
    assert re.search(r"<b>\d+\.\d+", body)
    assert body.endswith("<!-- hooked -->")

    main(["build"])
    assert body in (tmp_path / "site" / "index.html").read_text(encoding="utf-8")


def test_render_uses_the_project_themes_icons(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A theme's own Octicon replaces the admonition icon in ``render`` output."""
    _enter_site(
        tmp_path,
        monkeypatch,
        {
            "bartleby.yml": "site: {title: T, url: https://example.com}\ntheme: {path: mine}\n",
            "content/index.md": '!!! info "Read"\n\n    Text.\n',
            "mine/theme.yml": "name: mine\nextends: scrivener\n",
            "mine/icons/octicons/info-16.svg": '<svg viewBox="0 0 16 16"><path d="M7 7"/></svg>',
        },
    )
    assert "M7 7" in str(_json_result(capsys, "render", "index.md")["html"])


def test_render_formats_of_a_draft(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A draft renders in every format, with the metadata fields and no other body field."""
    _enter_site(
        tmp_path,
        monkeypatch,
        {
            "content/wip.md": "---\ntitle: WIP\ndraft: true\ndate: 2026-05-01\n"
            "description: D\n---\nHi **[% who %]**\n",
            "shortcodes/who.html": "you",
        },
    )
    shared = {
        "path": "wip.md",
        "url": "/wip/",
        "metadata": {
            "title": "WIP",
            "date": "2026-05-01",
            "description": "D",
            "draft": True,
            "hidden": False,
        },
        "word_count": 4,
        "read_time_minutes": 1,
        "warnings": [],
    }
    assert _json_result(capsys, "render", "wip.md") == {
        **shared,
        "html": "<p>Hi <strong>you</strong></p>",
    }
    assert _json_result(capsys, "render", "wip.md", "--format", "markdown") == {
        **shared,
        "markdown": "Hi **you**\n",
    }
    assert _json_result(capsys, "render", "wip.md", "--format", "metadata") == shared


_EVERY_KEY_PAGE = (
    "---\n"
    "title: Every Key\n"
    "date: 2026-05-01\n"
    "description: D\n"
    "authors: [ann]\n"
    "tags: [x]\n"
    "level: 3\n"
    "gear: {tent: 1, stove: [gas]}\n"
    "slug: s\n"
    "---\n"
    "Body.\n"
)


def _enter_every_key_site(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Enter a site whose ``every.md`` sets standard, taxonomy, and custom keys."""
    _enter_site(
        tmp_path,
        monkeypatch,
        {
            "content/every.md": _EVERY_KEY_PAGE,
            ".authors.yml": "authors:\n  ann:\n    name: Ann\n",
        },
    )
    _append_to_config("taxonomies:\n  tags: {}\n")


@pytest.mark.parametrize("render_format", ["metadata", "html", "markdown"])
def test_render_metadata_holds_every_front_matter_key(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    render_format: str,
) -> None:
    """Every key the page sets is in ``metadata``, plus ``draft`` and ``hidden``, in any format."""
    _enter_every_key_site(tmp_path, monkeypatch)
    payload = _json_result(capsys, "render", "every.md", "--format", render_format)
    assert payload["metadata"] == {
        "authors": ["ann"],
        "date": "2026-05-01",
        "description": "D",
        "draft": False,
        "gear": {"stove": ["gas"], "tent": 1},
        "hidden": False,
        "level": 3,
        "slug": "s",
        "tags": ["x"],
        "title": "Every Key",
    }


def test_render_metadata_leaves_out_unset_standard_fields(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A standard field the page does not set is absent; ``draft`` and ``hidden`` never are."""
    _enter_site(tmp_path, monkeypatch, {"content/plain.md": "---\ntitle: Plain\n---\nText.\n"})
    payload = _json_result(capsys, "render", "plain.md", "--format", "metadata")
    metadata = payload["metadata"]
    for name in ("template", "url", "url_base", "slug", "description", "date"):
        assert name not in metadata
    assert metadata == {"draft": False, "hidden": False, "title": "Plain"}


def test_render_metadata_keys_are_sorted_in_json(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The ``metadata`` object prints its keys in sorted order."""
    _enter_every_key_site(tmp_path, monkeypatch)
    metadata = _json_result(capsys, "render", "every.md", "--format", "metadata")["metadata"]
    assert list(metadata) == sorted(metadata)


_NUMBER_KEY_PAGE = "---\ntitle: Number Key\n2026: roadmap\n---\nBody.\n"


@pytest.mark.parametrize(
    "command",
    [["render", "plans.md", "--format", "metadata"], ["content", "get", "plans.md"]],
    ids=["render", "get"],
)
def test_a_front_matter_key_that_is_a_number_reads_as_text(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    command: list[str],
) -> None:
    """A YAML key like ``2026`` is the text ``"2026"``, so the sorted metadata holds it."""
    _enter_site(tmp_path, monkeypatch, {"content/plans.md": _NUMBER_KEY_PAGE})
    payload = _json_result(capsys, *command)
    assert payload["metadata"]["title"] == "Number Key"
    if command[0] == "render":
        assert payload["metadata"]["2026"] == "roadmap"


def test_build_writes_a_number_front_matter_key_into_the_content_index(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _enter_site(tmp_path, monkeypatch, {"content/plans.md": _NUMBER_KEY_PAGE})
    _json_result(capsys, "build")
    index = json.loads((tmp_path / "site" / "content-index.json").read_text(encoding="utf-8"))
    (entry,) = [page for page in index["content"] if page["title"] == "Number Key"]
    assert entry["2026"] == "roadmap"


@pytest.mark.parametrize("command", [["render"], ["content", "get"]], ids=["render", "get"])
@pytest.mark.parametrize(
    ("path", "hint"),
    [
        (
            "content/abuot.md",
            "did you mean 'about.md'? run `bartleby content list` for every published path",
        ),
        (
            "zzz",
            "run `bartleby content list` for every published path; one page here is 'about.md'",
        ),
    ],
    ids=["close", "far"],
)
def test_missing_page_error_carries_a_hint(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    command: list[str],
    path: str,
    hint: str,
) -> None:
    """The usage error names the path as typed, a page that exists, and how to list them."""
    _enter_site(tmp_path, monkeypatch, {"content/about.md": "About.\n"})
    with pytest.raises(SystemExit) as exc:
        main([*command, path])
    assert exc.value.code == 2
    assert capsys.readouterr().err == (
        f"error [usage_error] no content page at {path!r} (fix: {hint})\n"
    )


@pytest.mark.parametrize("command", [["render"], ["content", "get"]], ids=["render", "get"])
def test_missing_page_on_a_site_with_no_pages_says_to_add_one(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    command: list[str],
) -> None:
    """An empty ``content/`` has no path to suggest and nothing to list."""
    _enter_site(tmp_path, monkeypatch, {})
    (tmp_path / "content" / "index.md").unlink()
    payload = _usage_failure(capsys, *command, "a.md", "--output", "json")
    assert payload["error"].endswith("(fix: add a Markdown file under content/)")


def test_render_is_deterministic_and_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Two runs print the same bytes, and the project holds the same files after them."""
    _enter_site(tmp_path, monkeypatch, {"content/index.md": "[x](nope.md)\n"})
    before = sorted(tmp_path.rglob("*"))
    outputs = []
    for _run in range(2):
        capsys.readouterr()
        main(["render", "index.md", "--output", "json"])
        outputs.append(capsys.readouterr().out)
    assert outputs[0] == outputs[1]
    assert [warning["code"] for warning in json.loads(outputs[0])["warnings"]] == [
        "broken-crossref"
    ]
    assert sorted(tmp_path.rglob("*")) == before


@pytest.mark.skipif(os.geteuid() == 0, reason="root can write to a read-only directory")
@pytest.mark.parametrize("command", [("render", "index.md"), ("validate",)], ids=" ".join)
def test_render_and_validate_work_in_a_read_only_project(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, command: tuple[str, ...]
) -> None:
    """Neither command needs to create anything in the project directory."""
    _enter_site(tmp_path, monkeypatch, {})
    tmp_path.chmod(0o555)
    try:
        main(list(command))
    finally:
        tmp_path.chmod(0o755)


def test_render_page_error_is_a_build_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A value ``render`` cannot use, a draft's included, fails with the page that holds it."""
    _enter_site(tmp_path, monkeypatch, {"content/blog/a.md": '---\ndraft: "true"\n---\nsecret\n'})
    out, err = _run_failing(capsys, "render", "blog/a.md")
    assert out == ""
    assert err.startswith("error [build_error] blog/a.md: draft: 'true' is not a boolean")


def test_validate_reports_an_unknown_shortcode_as_e005(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A page whose body fails to render is one ``E005`` error naming the shortcode."""
    _enter_site(
        tmp_path,
        monkeypatch,
        {"content/index.md": "[% nope %]\n", "content/about.md": "[x](gone.md)\n"},
    )
    payload = _failed_validation(capsys)
    (error,) = payload["errors"]
    assert (error["code"], error["file"], error["line"]) == ("E005", "index.md", None)
    assert "unknown shortcode 'nope'" in error["message"]
    assert payload["note"] == "cross-references are checked once every page renders"


def test_validate_reports_a_jinja_error_inside_a_fragment_as_e005(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A fragment that exists but fails is reported, not skipped."""
    _enter_site(
        tmp_path,
        monkeypatch,
        {"content/index.md": "[% broken %]\n", "shortcodes/broken.html": "{{ missing.attr }}"},
    )
    (error,) = _failed_validation(capsys)["errors"]
    assert error["code"] == "E005"
    assert "shortcode 'broken' failed: UndefinedError" in error["message"]


def test_validate_gives_a_shortcode_the_build_value(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A fragment that reads ``build.date.year`` validates as it builds."""
    _enter_site(
        tmp_path,
        monkeypatch,
        {"content/index.md": "[% year %]\n", "shortcodes/year.html": "{{ build.date.year }}"},
    )
    payload = _json_result(capsys, "validate")
    assert payload == {"valid": True, "errors": [], "warnings": [], "files_checked": 1}


def test_validate_reports_a_link_a_hook_introduces_with_no_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``E004`` covers the Markdown the build renders; a link the file lacks has no line."""
    hook = (
        "def on_page_markdown(markdown, page, config):\n    return markdown + '\\n[x](gone.md)'\n"
    )
    config = "site: {title: T, url: https://example.com}\n"
    _enter_site(tmp_path, monkeypatch, {"bartleby.yml": config, "hooks/x.py": hook})
    (error,) = _failed_validation(capsys)["errors"]
    assert (error["code"], error["file"], error["line"]) == ("E004", "index.md", None)

    out, _err = _run_failing(capsys, "validate")
    assert out.splitlines()[1].startswith("index.md [E004] ")


def test_validate_checks_links_once_metadata_and_urls_are_valid(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A metadata error stops the body checks, and the output says so until it is fixed."""
    _enter_site(
        tmp_path,
        monkeypatch,
        {
            "content/index.md": "---\ntitle: Home\n---\n\nText.\n\n[x](gone.md)\n",
            "content/blog/a.md": "---\ntitle: A\ndate: never\n---\n",
        },
    )
    note = "page bodies and cross-references are checked once metadata and URLs are valid"
    payload = _failed_validation(capsys)
    assert [error["code"] for error in payload["errors"]] == ["E001"]
    assert payload["note"] == note
    out, _err = _run_failing(capsys, "validate")
    assert out.splitlines()[-1] == f"note: {note}"

    (tmp_path / "content" / "blog" / "a.md").write_text("A.\n", encoding="utf-8")
    payload = _failed_validation(capsys)
    assert [(error["code"], error["file"], error["line"]) for error in payload["errors"]] == [
        ("E004", "index.md", 7)
    ]
    assert "note" not in payload


def test_validate_checks_and_counts_drafts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A broken link in a draft is an error."""
    _enter_site(tmp_path, monkeypatch, {"content/wip.md": "---\ndraft: true\n---\n[x](gone.md)\n"})
    payload = _failed_validation(capsys)
    assert payload["files_checked"] == 2
    assert [(error["code"], error["file"]) for error in payload["errors"]] == [("E004", "wip.md")]


def test_validate_overrides_reach_the_render_phase(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``--set`` and ``--base-url`` change the config the page bodies render with."""
    hook = (
        "from pathlib import Path\n"
        "def on_page_content(html, page, config):\n"
        "    Path('seen.txt').write_text(f'{config.site.title} {config.site.url}')\n"
    )
    _enter_site(tmp_path, monkeypatch, {"hooks/x.py": hook})
    main(["validate", "--set", "site.title=X", "--base-url", "https://x.test"])
    assert (tmp_path / "seen.txt").read_text(encoding="utf-8") == "X https://x.test"


def test_validate_reports_front_matter_lines(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``E001`` and ``E003`` point at the key's own line, and a missing key has none."""
    config = (
        "site: {title: T, url: https://example.com}\n"
        "content_types:\n  blog:\n    path: blog\n    metadata:\n"
        "      tier: {type: integer}\n      owner: {type: string, required: true}\n"
    )
    page = '---\nfrontier: 1\nnested:\n  tier: 1\n"tier": high\ntemplate: gone.html\n---\n'
    _enter_site(tmp_path, monkeypatch, {"bartleby.yml": config, "content/blog/a.md": page})
    errors = _failed_validation(capsys)["errors"]
    assert [(error["code"], error["line"]) for error in errors] == [
        ("E001", 5),
        ("E001", None),
        ("E003", 6),
    ]
    out, _err = _run_failing(capsys, "validate")
    assert out.splitlines()[2].startswith("blog/a.md [E001] ")


def test_validate_reports_a_repeated_link_once_at_its_first_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Text that only contains the target is not the link, and one target is one error."""
    body = "See `a.md`, [ok](data.md), and prose about a.md.\n\n[x](a.md#top)\n\n[y](a.md)\n"
    _enter_site(tmp_path, monkeypatch, {"content/index.md": body, "content/data.md": "Data.\n"})
    errors = _failed_validation(capsys)["errors"]
    assert [(error["code"], error["line"]) for error in errors] == [("E004", 3)]


@pytest.mark.parametrize(
    ("link", "offset"),
    [
        ("[q]( gone.md )", 0),
        ("[r]\n\n[r]:   gone.md", 2),
        ("[r]\n\n[r]:\n    gone.md", 3),
        ("[q](<gone.md>)", 0),
        ('```yaml title="gone.md"\na: 1\n```\n\n[g](gone.md)', 4),
    ],
    ids=[
        "padded",
        "aligned-reference",
        "reference-on-the-next-line",
        "angle-brackets",
        "below-a-fence-title",
    ],
)
def test_validate_finds_the_line_of_a_link(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    link: str,
    offset: int,
) -> None:
    """Each link form is found, ahead of a quoted mention of the target above it."""
    _enter_site(
        tmp_path, monkeypatch, {"content/index.md": f"---\ntitle: T\n---\nText.\n\n{link}\n"}
    )
    (error,) = _failed_validation(capsys)["errors"]
    assert (error["code"], error["line"]) == ("E004", 6 + offset)


def test_validate_counts_only_newlines_as_lines(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A form feed, NEL, or U+2028 above the link does not raise its line number."""
    _enter_site(
        tmp_path, monkeypatch, {"content/index.md": "a\x0cb\x85c\u2028d\n\n[g](gone.md)\n"}
    )
    (error,) = _failed_validation(capsys)["errors"]
    assert error["line"] == 3


def _site_with_draft_links(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A published page that links to a draft, and a draft that links to another draft."""
    _enter_site(
        tmp_path,
        monkeypatch,
        {
            "content/index.md": "[w](wip.md)\n",
            "content/wip.md": "---\ndraft: true\n---\n[o](other.md) and [home](index.md)\n",
            "content/other.md": "---\ndraft: true\n---\nOther.\n",
        },
    )


def test_link_to_a_draft_renders_as_in_the_build(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``render``, ``export --include-html``, and the built page hold one body, link included."""
    _site_with_draft_links(tmp_path, monkeypatch)
    rendered = _json_result(capsys, "render", "index.md")
    assert 'href="wip.md"' in str(rendered["html"])
    assert [warning["code"] for warning in rendered["warnings"]] == ["broken-crossref"]

    main(["export", "--include-html"])
    records = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert [record["html"] for record in records] == [rendered["html"]]

    main(["build"])
    built = (tmp_path / "site" / "index.html").read_text(encoding="utf-8")
    assert str(rendered["html"]) in built


def test_render_resolves_the_links_a_draft_holds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A draft's own links reach drafts and published pages alike."""
    _site_with_draft_links(tmp_path, monkeypatch)
    rendered = _json_result(capsys, "render", "wip.md")
    assert rendered["html"] == '<p><a href="/other/">o</a> and <a href="/">home</a></p>'
    assert rendered["warnings"] == []


def test_validate_and_strict_build_agree_on_a_link_to_a_draft(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Both refuse a published page's link to a draft; ``--include-drafts`` resolves it."""
    _site_with_draft_links(tmp_path, monkeypatch)
    errors = _failed_validation(capsys)["errors"]
    assert [(error["code"], error["file"], error["line"]) for error in errors] == [
        ("E004", "index.md", 1)
    ]
    _out, err = _run_failing(capsys, "build", "--strict")
    assert "error [build_error] index.md: " in err

    main(["build", "--strict", "--include-drafts"])
    assert 'href="/wip/"' in (tmp_path / "site" / "index.html").read_text(encoding="utf-8")


@pytest.mark.parametrize("warn", [True, False], ids=["warn", "silenced"])
def test_validate_puts_render_diagnostics_in_warnings(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], warn: bool
) -> None:
    """An unclosed directive is a warning with its line and fix; ``warn: false`` drops it."""
    config = "site: {title: T, url: https://example.com}\n"
    if not warn:
        config += "markwright: {warn: false}\n"
    _enter_site(
        tmp_path,
        monkeypatch,
        {
            "bartleby.yml": config,
            "content/index.md": "---\ntitle: Home\n---\nText.\n\n[tab One]\nA\n",
        },
    )
    payload = _json_result(capsys, "validate")
    assert payload["valid"] is True
    if not warn:
        assert payload["warnings"] == []
        return
    (warning,) = payload["warnings"]
    assert (warning["code"], warning["file"], warning["line"]) == ("W001", "index.md", 6)
    assert "has no matching closer" in warning["message"]
    assert "(fix: add the matching closer" in warning["message"]


def test_validate_passes_on_the_docs_site(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The project's own docs hold no broken link, shortcode, or metadata."""
    monkeypatch.chdir(Path(__file__).parent.parent / "docs")
    payload = _json_result(capsys, "validate")
    assert payload["valid"] is True
    assert payload["errors"] == []


def test_cli_builds_no_markdown_renderer() -> None:
    """Every command renders bodies through ``bartleby.build.render_content``."""
    source = Path(cli.__file__).read_text(encoding="utf-8")
    for name in ("create_markdown_renderer", "render_markdown", "process_shortcodes", "line=0"):
        assert name not in source


# --- argument errors under --output json -------------------------------------


def _usage_failure(capsys: pytest.CaptureFixture[str], *argv: str) -> dict[str, Any]:
    """Run a command line argparse refuses; return the one JSON object it printed."""
    capsys.readouterr()
    with pytest.raises(SystemExit) as exc:
        main(list(argv))
    captured = capsys.readouterr()
    assert exc.value.code == 2
    assert captured.err == ""
    payload: dict[str, Any] = json.loads(captured.out)
    assert payload["code"] == "usage_error"
    return payload


@pytest.mark.parametrize(
    "argv",
    [
        ["--output", "json", "build", "--bogus"],
        ["build", "--bogus", "--output", "json"],
        ["--output=json", "build", "--bogus"],
        ["build", "--bogus", "--output=json"],
        ["--out", "json", "build", "--bogus"],
        ["--output", "text", "build", "--bogus", "--output", "json"],
    ],
)
def test_unknown_flag_is_one_json_object(
    argv: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    """The format is honored wherever argparse would have read it."""
    assert _usage_failure(capsys, *argv) == {
        "code": "usage_error",
        "error": "unrecognized arguments: --bogus",
    }


@pytest.mark.parametrize(
    ("argv", "expected"),
    [
        (["render", "x", "--format", "pdf"], "invalid choice: 'pdf'"),
        (["serve", "--port", "99999"], "99999 is outside the port range"),
        (["lint", "--rules", "no-such-rule"], "unknown lint rule no-such-rule"),
        (["enable", "blog", "bad name"], "invalid content type name 'bad name'"),
        (["build", "--quiet", "--verbose"], "not allowed with"),
        (["nonsense"], "nonsense"),
        (["render"], "required: path"),
    ],
)
def test_refused_argument_is_one_json_object(
    argv: list[str], expected: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Every kind of argument error carries argparse's own message."""
    assert expected in _usage_failure(capsys, "--output", "json", *argv)["error"]


@pytest.mark.parametrize(
    "argv",
    [
        ["build", "--bogus"],
        ["--output", "json", "build", "--bogus", "--output", "text"],
        ["build", "--output", "xml"],
        # After `--` nothing is a flag, so this asks for a page named "--output=json".
        ["render", "--format", "pdf", "--", "--output=json"],
    ],
)
def test_argument_error_in_text_mode_prints_usage(
    argv: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    """Text mode keeps argparse's usage block, message, and exit code."""
    with pytest.raises(SystemExit) as exc:
        main(argv)
    captured = capsys.readouterr()
    assert exc.value.code == 2
    assert captured.out == ""
    assert captured.err.startswith("usage: bartleby")
    assert ": error: " in captured.err


def test_argument_error_in_text_mode_shows_the_subcommand_usage(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The usage block is the one of the command that refused the argument."""
    with pytest.raises(SystemExit):
        main(["serve", "--port", "99999"])
    stderr = capsys.readouterr().err
    assert stderr.startswith("usage: bartleby serve ")
    assert "\nbartleby serve: error: argument --port: 99999 is outside" in stderr


def test_help_under_json_prints_help(capsys: pytest.CaptureFixture[str]) -> None:
    """Asking for help is not an error, so the format does not apply."""
    with pytest.raises(SystemExit) as exc:
        main(["--output", "json", "build", "--help"])
    captured = capsys.readouterr()
    assert exc.value.code == 0
    assert captured.out.startswith("usage: bartleby build")


@pytest.mark.parametrize("group", [[], ["new"], ["content"], ["theme"], ["config"]])
def test_missing_command_under_json_is_one_json_object(
    group: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    """With no command to run, stdout holds the error object and the help goes to stderr."""
    with pytest.raises(SystemExit) as exc:
        main(["--output", "json", *group])
    captured = capsys.readouterr()
    assert exc.value.code == 1
    payload = json.loads(captured.out)
    assert payload["code"] == "usage_error"
    assert f"`{' '.join(['bartleby', *group, '--help'])}`" in payload["error"]
    assert captured.err.startswith("usage: bartleby")


def test_missing_command_in_text_mode_prints_help(capsys: pytest.CaptureFixture[str]) -> None:
    """Without ``--output json`` the help goes to stdout."""
    with pytest.raises(SystemExit) as exc:
        main(["new"])
    captured = capsys.readouterr()
    assert exc.value.code == 1
    assert captured.out.startswith("usage: bartleby")
    assert captured.err == ""


def _command_paths(
    parser: argparse.ArgumentParser, prefix: tuple[str, ...] = ()
) -> list[tuple[str, ...]]:
    """Every command and command group in the parser tree, as argument lists."""
    paths = [prefix]
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            for name, child in action.choices.items():
                paths += _command_paths(child, (*prefix, name))
    return paths


def test_every_command_reports_an_unknown_flag_as_json(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """No subcommand keeps a parser that prints usage text in JSON mode."""
    paths = _command_paths(_build_parser())
    assert ("theme", "eject") in paths
    for path in paths:
        payload = _usage_failure(capsys, "--output", "json", *path, "--no-such-flag")
        assert payload["error"], path


# --- the agent commands' own usage errors ------------------------------------

_TYPE_HINT = "use one of the content types in bartleby.yml (blog)"


@pytest.mark.parametrize(
    ("argv", "message", "hint"),
    [
        (["content", "list", "--type", "nope"], "unknown content type 'nope'", _TYPE_HINT),
        (
            ["schema", "nope"],
            "unknown content type 'nope'",
            f"{_TYPE_HINT}, or use authors or taxonomies",
        ),
        (
            ["content", "get", "indx.md"],
            "no content page at 'indx.md'",
            "did you mean 'index.md'?",
        ),
        (["render", "indx.md"], "no content page at 'indx.md'", "did you mean 'index.md'?"),
    ],
    ids=["list", "schema", "get", "render"],
)
def test_agent_command_usage_error_is_one_json_object_with_a_hint(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    argv: list[str],
    message: str,
    hint: str,
) -> None:
    """An agent that misnames a type or a page learns what exists from the error itself."""
    _enter_site(tmp_path, monkeypatch, {})
    error = _usage_failure(capsys, *argv, "--output", "json")["error"]
    assert error.startswith(f"{message} (fix: {hint}")


@pytest.mark.parametrize("argv", [["content", "list", "--type", "nope"], ["schema", "nope"]])
def test_unknown_type_hint_without_content_types_names_a_command_that_works(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    argv: list[str],
) -> None:
    """With no type to list, the hint is the command that adds one."""
    site = "site:\n  title: T\n  url: https://example.com\n"
    _enter_site(tmp_path, monkeypatch, {"bartleby.yml": site})
    error = _usage_failure(capsys, *argv, "--output", "json")["error"]
    command = re.search(r"run `bartleby ([^`]+)`", error)
    assert command is not None
    main(command.group(1).split())
    assert "blog" in load_config(tmp_path / "bartleby.yml").content_types


def test_content_list_with_a_defined_type_or_none_lists_pages(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The type check refuses nothing that bartleby.yml defines."""
    _enter_site(tmp_path, monkeypatch, {"content/blog/post.md": "Post.\n"})
    blog = _json_result(capsys, "content", "list", "--type", "blog")
    assert [entry["path"] for entry in blog["content"]] == ["blog/post.md"]
    assert _json_result(capsys, "content", "list")["count"] == 2


# --- every page error of a failed build in JSON ------------------------------


def _site_with_two_bad_pages(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Enter a site where two pages each call a shortcode that does not exist."""
    pages = {
        f"content/{name}.md": f"---\ntitle: {name}\n---\n\n[% {name}_card %]\n"
        for name in ("alpha", "beta")
    }
    _enter_site(tmp_path, monkeypatch, pages)


@pytest.mark.parametrize("command", [["build"], ["render", "alpha.md"], ["lint"]])
def test_failed_build_lists_every_page_error_in_json(
    command: list[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """``errors`` holds what text mode prints, in the same order, and the first is on top."""
    _site_with_two_bad_pages(tmp_path, monkeypatch)
    _stdout, stderr = _run_failing(capsys, *command)
    stdout, _stderr = _run_failing(capsys, *command, "--output", "json")
    payload = json.loads(stdout)

    errors = payload["errors"]
    assert [error["file"] for error in errors] == ["alpha.md", "beta.md"]
    assert [f"error [build_error] {error['file']}: {error['message']}" for error in errors] == (
        stderr.splitlines()
    )
    assert payload["code"] == "build_error"
    assert {"file": payload["file"], "message": payload["error"]} == errors[0]

    assert _run_failing(capsys, *command, "--output", "json")[0] == stdout


def test_config_error_in_json_has_no_errors_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Only a build collects several errors."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    _append_to_config("\nbogus_key: 1\n")
    stdout, _stderr = _run_failing(capsys, "build", "--output", "json")
    assert set(json.loads(stdout)) == {"error", "code"}


# --- warnings in the build JSON ----------------------------------------------


#: A page with a broken link and an unclosed directive.
_WARNING_PAGE = "---\ntitle: Home\n---\n\n[x](gone.md)\n\n[tab One]\n\nBody.\n"


def _enter_site_with_warnings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Enter a site whose build logs three warnings from three different modules."""
    _enter_site(tmp_path, monkeypatch, {"content/index.md": _WARNING_PAGE})
    _append_to_config("\ntheme:\n  name: base\n  features: [nav.tabs]\n")


@pytest.mark.parametrize("quiet", [(), ("--quiet",)], ids=["default", "quiet"])
def test_build_json_carries_every_warning_the_build_logged(
    quiet: tuple[str, ...],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """``warnings`` holds each logged message in order, and ``--quiet`` hides stderr only."""
    _enter_site_with_warnings(tmp_path, monkeypatch)
    capsys.readouterr()
    main(["build", "--output", "json", *quiet])
    captured = capsys.readouterr()
    payload = json.loads(captured.out)

    messages = [warning["message"] for warning in payload["warnings"]]
    theme, diagnostic, crossref = messages
    assert theme == "theme 'base' does not implement the enabled feature 'nav.tabs'"
    assert diagnostic.startswith("index.md:7: [tab] has no matching closer")
    assert crossref.startswith("crossref: index.md -> gone.md: ")
    assert payload["warnings"] == [{"message": message} for message in messages]
    assert payload["errors"] == []
    assert payload["status"] == "success"
    logged = [] if quiet else [f"WARNING: {message}" for message in messages]
    assert captured.err.splitlines() == logged

    main(["build", "--output", "json", *quiet])
    assert json.loads(capsys.readouterr().out)["warnings"] == payload["warnings"]


def test_build_text_prints_each_warning_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """In text mode a warning is a line on stderr, and stdout holds the summary alone."""
    _enter_site_with_warnings(tmp_path, monkeypatch)
    capsys.readouterr()
    main(["build"])
    captured = capsys.readouterr()
    assert captured.err.count("gone.md: ") == 1
    (summary,) = captured.out.splitlines()
    assert summary.startswith("Built ")


def test_clean_build_json_has_empty_warnings_and_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A build with nothing to report keeps both keys."""
    _scaffold_and_enter(tmp_path, monkeypatch)
    main(["build", "--output", "json"])
    payload = _last_json(capsys.readouterr().out)
    assert payload["warnings"] == []
    assert payload["errors"] == []


def test_build_json_carries_the_warnings_of_the_skill_step(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A draft the build leaves out can still warn when the build rewrites the skills."""
    _enter_site(
        tmp_path, monkeypatch, {"content/wip.md": "---\ndraft: true\ndate: soon\n---\nWIP.\n"}
    )
    _append_to_config("\nai:\n  skills:\n    regenerate_on_build: true\n")
    capsys.readouterr()
    main(["build", "--output", "json"])
    captured = capsys.readouterr()
    (warning,) = json.loads(captured.out)["warnings"]
    assert warning["message"].startswith("wip.md: date: 'soon'")
    assert captured.err == f"WARNING: {warning['message']}\n"


def test_validate_names_the_line_of_a_broken_link_in_a_listing_intro(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The intro is not a page, and its broken link is still one ``E004`` at its own line."""
    intro = "---\ntitle: Blog\n---\nWelcome.\n\n[x](gone.md)\n"
    _enter_site(tmp_path, monkeypatch, {"content/blog/index.md": intro})
    out, _err = _run_failing(capsys, "validate")
    assert [line for line in out.splitlines() if "[E0" in line] == [
        "blog/index.md:6 [E004] : link target not found: gone.md (fix: correct the path in the "
        "link, or create the page content/blog/gone.md (a draft does not count))"
    ]


_SHARED_URL = {
    "content/a.md": "---\nurl: /same/\n---\nA.\n",
    "content/b.md": "---\nurl: /same/\n---\nB.\n",
}


def test_validate_reports_pages_that_share_a_url(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A collision is one ``E002`` naming both files, worded as the build words it."""
    _enter_site(tmp_path, monkeypatch, _SHARED_URL)
    out, _err = _run_failing(capsys, "validate")
    assert [line for line in out.splitlines()[1:] if line] == [
        "a.md [E002] url: a.md and b.md have the same output URL, /same/ "
        "(fix: set a different `url` in the front matter of one of them)",
        "note: page bodies and cross-references are checked once metadata and URLs are valid",
    ]


@pytest.mark.parametrize("artifact", ["schema.json", "content-index.json"])
@pytest.mark.parametrize("front", ["url: /{artifact}/x/", "draft: true\nurl: /{artifact}/"])
def test_validate_reports_a_page_inside_an_agent_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    artifact: str,
    front: str,
) -> None:
    """A page under an agent file's path, or a draft at it, is an ``E002``, as the build says."""
    matter = front.format(artifact=artifact)
    _enter_site(tmp_path, monkeypatch, {"content/a.md": f"---\n{matter}\n---\nA.\n"})
    out, _err = _run_failing(capsys, "validate")
    assert f"a.md [E002] url: a.md would be written inside {artifact}" in out


def test_draft_that_shares_a_url_fails_validate_and_leaves_render_alone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``validate`` checks drafts; ``render`` prints the body a normal build embeds."""
    draft = "---\nurl: /same/\ndraft: true\ntags: [x]\n---\n[gone](gone.md)\n"
    config = (
        "site: {title: T, url: https://example.com}\n"
        "content_types: {blog: {path: blog, taxonomies: [tags]}}\ntaxonomies: {tags: {}}\n"
    )
    files = {
        **_SHARED_URL,
        "bartleby.yml": config,
        "content/b.md": "B.\n",
        "content/blog/c.md": draft,
        # Only the draft carries the term, so a normal build generates no page here.
        "content/tags/x.md": "X.\n",
    }
    _enter_site(tmp_path, monkeypatch, files)
    main(["build"])
    main(["render", "a.md"])
    assert "<p>A.</p>" in capsys.readouterr().out
    out, _err = _run_failing(capsys, "--output", "json", "validate")
    errors = json.loads(out)["errors"]
    assert [(error["code"], error["file"]) for error in errors] == [
        ("E002", "a.md"),
        ("E002", "tags/x.md"),
        ("E004", "blog/c.md"),
    ]
    assert "a.md and blog/c.md have the same output URL, /same/" in errors[0]["message"]


@pytest.mark.parametrize(
    "command",
    [
        ("export", "--include-content"),
        ("schema", "taxonomies", "--output", "json"),
        ("generate-skill",),
    ],
    ids=["export", "schema-taxonomies", "generate-skill"],
)
def test_page_with_an_unreadable_hidden_value_is_never_listed(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    command: tuple[str, ...],
) -> None:
    """A ``hidden`` that cannot be read counts as hidden wherever nothing validates it."""
    _enter_site(
        tmp_path,
        monkeypatch,
        {
            "bartleby.yml": "site: {title: T, url: https://example.com}\n"
            "taxonomies: {tags: {}}\n"
            "content_types: {blog: {path: blog, taxonomies: [tags]}}\n",
            "content/blog/shown.md": "---\ntags: [visible]\n---\n\nPublic.\n",
            "content/blog/odd.md": '---\nhidden: "yes"\ntags: [leak]\n---\n\nleak body\n',
        },
    )
    main(list(command))
    output = capsys.readouterr().out
    skills = "".join(
        path.read_text(encoding="utf-8") for path in (tmp_path / ".claude").rglob("*.md")
    )
    assert "visible" in output + skills or "shown.md" in output
    assert "leak" not in output + skills


_PRINTING_HOOK = (
    "def on_page_markdown(markdown, **kwargs):\n    print('hook says hi')\n    return None\n"
)


@pytest.mark.parametrize(
    "argv",
    [
        ["build"],
        ["validate"],
        ["render", "content/index.md"],
        ["lint"],
    ],
    ids=["build", "validate", "render", "lint"],
)
def test_hook_print_leaves_json_stdout_one_object(
    argv: list[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Under ``--output json`` a hook's ``print`` is on stderr, and stdout is one JSON object."""
    _enter_site(tmp_path, monkeypatch, {"hooks/h.py": _PRINTING_HOOK})
    capsys.readouterr()
    main(["--output", "json", *argv])
    captured = capsys.readouterr()
    assert isinstance(json.loads(captured.out), dict)
    assert "hook says hi" not in captured.out
    assert "hook says hi" in captured.err


def test_hook_print_in_text_build_goes_to_stderr(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A text-mode build prints the hook's text on stderr and its ``Built`` line on stdout."""
    _enter_site(tmp_path, monkeypatch, {"hooks/h.py": _PRINTING_HOOK})
    capsys.readouterr()
    main(["build"])
    captured = capsys.readouterr()
    assert "hook says hi" in captured.err
    assert "hook says hi" not in captured.out
    assert "Built" in captured.out


_OWNER_CONFIG = (
    "site: {title: T, url: https://example.com}\n"
    "content_types:\n  blog:\n    path: blog\n    metadata:\n"
    "      owner: {type: string, required: true}\n"
)


def _validate_codes(payload: dict[str, Any]) -> list[tuple[str, str, int | None, str]]:
    """Each error's code, file, line, and field, in order."""
    return [
        (error["code"], error["file"], error["line"], error["field"])
        for error in payload["errors"]
    ]


def test_validate_passes_a_required_field_an_on_files_hook_sets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A required field an ``on_files`` hook supplies passes ``validate``, as in ``build``."""
    hook = (
        "def on_files(pages, config):\n"
        "    for page in pages:\n"
        "        page.custom_metadata['owner'] = 'hook'\n"
    )
    _enter_site(
        tmp_path,
        monkeypatch,
        {"bartleby.yml": _OWNER_CONFIG, "content/blog/a.md": "A.\n", "hooks/h.py": hook},
    )
    payload = _json_result(capsys, "validate")
    assert payload["valid"] is True
    assert payload["errors"] == []
    assert payload["files_checked"] == 2


def test_validate_reports_a_field_an_on_files_hook_removes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A removed field is ``E001`` with its name; the line is the key's when the file holds it."""
    hook = (
        "def on_files(pages, config):\n"
        "    for page in pages:\n"
        "        page.custom_metadata.pop('owner', None)\n"
    )
    _enter_site(
        tmp_path,
        monkeypatch,
        {
            "bartleby.yml": _OWNER_CONFIG,
            "content/blog/a.md": "---\nowner: me\n---\nA.\n",
            "content/blog/b.md": "---\ntitle: B\n---\nB.\n",
            "hooks/h.py": hook,
        },
    )
    payload = _failed_validation(capsys)
    assert _validate_codes(payload) == [
        ("E001", "blog/a.md", 2, "owner"),
        ("E001", "blog/b.md", None, "owner"),
    ]


def test_validate_reports_an_error_on_a_page_an_on_files_hook_adds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A page with no file behind it is ``E001`` with no line, not a crash."""
    hook = (
        "import dataclasses\n"
        "from pathlib import Path\n\n"
        "def on_files(pages, config):\n"
        "    model = next(page for page in pages if page.content_type_name == 'blog')\n"
        "    extra = dataclasses.replace(\n"
        "        model,\n"
        "        source_path=Path('blog/virtual.md'),\n"
        "        abs_source_path=model.abs_source_path.with_name('virtual.md'),\n"
        "        custom_metadata={},\n"
        "    )\n"
        "    return [*pages, extra]\n"
    )
    _enter_site(
        tmp_path,
        monkeypatch,
        {
            "bartleby.yml": _OWNER_CONFIG,
            "content/blog/a.md": "---\nowner: me\n---\nA.\n",
            "hooks/h.py": hook,
        },
    )
    payload = _failed_validation(capsys)
    assert _validate_codes(payload) == [("E001", "blog/virtual.md", None, "owner")]
    assert payload["files_checked"] == 3


def test_validate_passes_a_template_an_on_env_hook_adds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A ``template:`` override that only an ``on_env`` hook's loader holds passes."""
    hook = (
        "import jinja2\n\n"
        "def on_env(env, config):\n"
        "    env.loader = jinja2.ChoiceLoader(\n"
        "        [jinja2.DictLoader({'extra.html': '{{ page.title }}'}), env.loader]\n"
        "    )\n"
        "    return env\n"
    )
    _enter_site(
        tmp_path,
        monkeypatch,
        {"content/about.md": "---\ntemplate: extra.html\n---\nAbout.\n", "hooks/h.py": hook},
    )
    payload = _json_result(capsys, "validate")
    assert payload["valid"] is True


def test_validate_reports_a_metadata_page_and_a_template_page_in_one_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``E001`` on one page and ``E003`` on another both print, then the note, never ``E005``."""
    _enter_site(
        tmp_path,
        monkeypatch,
        {
            "bartleby.yml": _OWNER_CONFIG,
            "content/blog/a.md": "A.\n",
            "content/about.md": "---\ntitle: About\ntemplate: gone.html\n---\nAbout.\n",
        },
    )
    note = "page bodies and cross-references are checked once metadata and URLs are valid"
    payload = _failed_validation(capsys)
    assert _validate_codes(payload) == [
        ("E001", "blog/a.md", None, "owner"),
        ("E003", "about.md", 3, "template"),
    ]
    assert payload["note"] == note
    assert set(payload) == {"valid", "errors", "warnings", "files_checked", "note"}
    for error in payload["errors"]:
        assert set(error) == {"file", "line", "field", "message", "code"}
    out, _err = _run_failing(capsys, "validate")
    assert out.splitlines()[-1] == f"note: {note}"
    assert "[E005]" not in out


def test_validate_with_a_metadata_error_pairs_startup_and_shutdown(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``on_startup`` gets ``validate`` once and ``on_shutdown`` fires once on an ``E001`` run."""
    site = _site_with_event_recorder(tmp_path, monkeypatch)
    (site / "content" / "blog" / "posts" / "bad.md").write_text(
        "---\ntitle: Bad\ndate: never\n---\nBad.\n", encoding="utf-8"
    )
    payload = _failed_validation(capsys)
    assert "E001" in [error["code"] for error in payload["errors"]]
    fired = (site / "fired.log").read_text(encoding="utf-8").splitlines()
    assert fired.count("on_startup validate") == 1
    assert [event for event in fired if event.startswith("on_startup")] == ["on_startup validate"]
    assert fired.count("on_shutdown") == 1
    assert fired[-1] == "on_shutdown"
    assert fired.index("on_files") < fired.index("on_env")
    assert "on_nav" not in fired


@pytest.mark.parametrize(
    ("files", "first_code"),
    [
        (
            {
                "content/a.md": "---\nurl: /same/\n---\nA.\n",
                "content/b.md": "---\nurl: /same/\n---\n",
            },
            "E002",
        ),
        ({"content/c.md": "[% nope %]\n"}, "E005"),
    ],
    ids=["collision", "render"],
)
def test_validate_checks_templates_beside_a_collision_or_a_render_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    files: dict[str, str],
    first_code: str,
) -> None:
    """A missing ``template:`` is ``E003`` even when another page fails later in the run."""
    page = "---\ntitle: About\ntemplate: gone.html\n---\nAbout.\n"
    _enter_site(tmp_path, monkeypatch, {"content/about.md": page, **files})
    payload = _failed_validation(capsys)
    codes = sorted({error["code"] for error in payload["errors"]})
    assert codes == sorted({first_code, "E003"})
    assert payload["files_checked"] == 2 + len(files)
