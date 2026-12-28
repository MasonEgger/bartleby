# ABOUTME: Tests for the shared error-message formatter and the hint on every labeled error.
# Pins the "source: key path: message (fix: hint)" contract every structured error follows.

from __future__ import annotations

import ast
import logging
import os
import re
from pathlib import Path

import pytest

import bartleby
from bartleby.build import LABELED_ERRORS
from bartleby.cli import main
from bartleby.errors import format_error


def test_format_error_orders_source_key_path_message_and_hint() -> None:
    """Every part present renders as ``source: key: message (fix: hint)``."""
    text = format_error(
        "required field is missing",
        source=Path("/site/bartleby.yml"),
        key_path="site.url",
        hint="add `url:` under `site:`",
    )
    assert text == (
        "/site/bartleby.yml: site.url: required field is missing (fix: add `url:` under `site:`)"
    )


def test_format_error_message_only() -> None:
    """With no location and no hint the message passes through unchanged."""
    assert format_error("something broke") == "something broke"


def test_format_error_skips_missing_parts() -> None:
    """A source without a key path, or a key path without a hint, drops only that part."""
    assert format_error("bad", source="a.yml") == "a.yml: bad"
    assert format_error("bad", key_path="theme") == "theme: bad"
    assert format_error("bad", hint="fix it") == "bad (fix: fix it)"


_SITE = "site: {title: T, url: https://example.com}\n"
_BLOG = f"{_SITE}content_types: {{blog: {{path: blog}}}}\n"
_PAGE = "content/index.md"
_PATH_THEME = f"{_SITE}theme: {{path: th}}\n"
#: A site whose theme overrides one icon, and a page that draws it.
_ICON_SITE = {
    "bartleby.yml": _PATH_THEME,
    "th/theme.yml": "name: th\nextends: base\n",
    _PAGE: '!!! info "Note"\n    Body.\n',
}

#: One row per kind of labeled error: the code, the site's files, and the command that fails.
#: ``bartleby.yml`` and the home page have defaults, so a row lists only what breaks.
_FAILURES: dict[str, tuple[str, dict[str, str], tuple[str, ...]]] = {
    "config": ("config_error", {"bartleby.yml": f"{_SITE}thme: {{}}\n"}, ("build",)),
    "config-yaml": ("config_error", {"bartleby.yml": "site: [\n"}, ("build",)),
    "config-nav": ("config_error", {"bartleby.yml": f"{_SITE}nav: [{{A: a.md}}]\n"}, ("build",)),
    "author": ("author_error", {".authors.yml": "authors: {me: {}}\n"}, ("build",)),
    "content": ("content_error", {_PAGE: "---\ntitle: [\n---\n"}, ("build",)),
    "theme": ("theme_error", {"bartleby.yml": f"{_SITE}theme: {{name: nope}}\n"}, ("build",)),
    "theme-path": ("theme_error", {"bartleby.yml": f"{_SITE}theme: {{path: nope}}\n"}, ("build",)),
    "theme-compile": (
        "theme_compile_error",
        {"templates/a.html": ""},
        ("theme", "compile"),
    ),
    "agent-surface": (
        "agent_surface_error",
        {"content/a.md": "---\nurl: /schema.json\n---\n"},
        ("build",),
    ),
    "plugin": ("plugin_error", {"hooks/a.py": "def on_env(env, config): 1 / 0\n"}, ("build",)),
    "plugin-import": ("plugin_error", {"hooks/a.py": "import nope_nope\n"}, ("build",)),
    "metadata-title": ("build_error", {_PAGE: "---\ntitle: ''\n---\n"}, ("build",)),
    "metadata-date": ("build_error", {_PAGE: "---\ndate: soon\n---\n"}, ("build",)),
    "metadata-author": ("build_error", {_PAGE: "---\nauthors: [me]\n---\n"}, ("build",)),
    "metadata-schema": (
        "build_error",
        {
            "bartleby.yml": f"{_SITE}content_types: {{blog: {{path: blog, metadata: "
            "{level: {type: string, required: true}}}}\n",
            "content/blog/a.md": "A.\n",
        },
        ("build",),
    ),
    "url": (
        "build_error",
        {
            "bartleby.yml": f"{_SITE}content_types: {{blog: {{path: blog, "
            'url_format: "{date}/{slug}"}}\n',
            "content/blog/a.md": "A.\n",
        },
        ("build",),
    ),
    "shortcode": ("build_error", {_PAGE: "[% nope %]\n"}, ("build",)),
    "shortcode-jinja": (
        "build_error",
        {_PAGE: "[% a %]\n", "shortcodes/a.html": "{{ b.c }}"},
        ("build",),
    ),
    "template-override": ("build_error", {_PAGE: "---\ntemplate: no.html\n---\n"}, ("build",)),
    "template-include": (
        "build_error",
        {"templates/page.html": '{% include "no.html" %}'},
        ("build",),
    ),
    "template-syntax": ("build_error", {"templates/page.html": "{% if %}"}, ("build",)),
    "template-expression": ("build_error", {"templates/page.html": "{{ no.attr }}"}, ("build",)),
    "template-404": ("build_error", {"templates/404.html": "{% if %}"}, ("build",)),
    "template-unpack": (
        "build_error",
        {"templates/page.html": "{% for a, b in [[1, 2, 3]] %}{% endfor %}"},
        ("build",),
    ),
    "template-type": ("build_error", {"templates/page.html": "{{ page.title + 1 }}"}, ("build",)),
    "template-filter": ("build_error", {"templates/page.html": "{{ 'a' | round }}"}, ("build",)),
    "template-encoding": ("build_error", {"templates/page.html": "caf\xe9"}, ("build",)),
    "template-404-type": ("build_error", {"templates/404.html": "{{ 'a' + 1 }}"}, ("build",)),
    "shortcode-type": (
        "build_error",
        {_PAGE: "[% a %]\n", "shortcodes/a.html": "{{ 'a' + 1 }}"},
        ("build",),
    ),
    "shortcode-encoding": (
        "build_error",
        {_PAGE: "[% a %]\n", "shortcodes/a.html": "caf\xe9"},
        ("build",),
    ),
    "template-filter-stdlib": (
        "build_error",
        {"templates/page.html": "{{ nope | tojson }}"},
        ("build",),
    ),
    "template-filter-wordwrap": (
        "build_error",
        {"templates/page.html": "{{ 'abc def' | wordwrap(0) }}"},
        ("build",),
    ),
    "shortcode-filter-stdlib": (
        "build_error",
        {_PAGE: "[% a %]\n", "shortcodes/a.html": "{{ nope | tojson }}"},
        ("build",),
    ),
    "config-encoding": ("config_error", {"bartleby.yml": f"{_SITE}# caf\xe9\n"}, ("build",)),
    "config-date": ("config_error", {"bartleby.yml": f"{_SITE}nav: 2026-02-30\n"}, ("build",)),
    "config-set-flag-date": ("config_error", {}, ("build", "--set", "nav=2026-02-30")),
    "config-set-date": (
        "config_error",
        {"bartleby.yml": f"{_SITE}nav: 2026-02-30\n"},
        ("config", "set", "site.title", "New"),
    ),
    "author-encoding": (
        "author_error",
        {".authors.yml": "authors: {me: {name: Ren\xe9}}\n"},
        ("build",),
    ),
    "author-date": (
        "author_error",
        {".authors.yml": "authors: {me: {name: 2026-02-30}}\n"},
        ("build",),
    ),
    "theme-encoding": (
        "theme_error",
        {"bartleby.yml": _PATH_THEME, "th/theme.yml": "name: caf\xe9\n"},
        ("build",),
    ),
    "theme-date": (
        "theme_error",
        {"bartleby.yml": _PATH_THEME, "th/theme.yml": "name: 2026-02-30\n"},
        ("build",),
    ),
    "theme-icon-encoding": (
        "theme_error",
        {**_ICON_SITE, "th/icons/octicons/info-16.svg": "<svg><title>caf\xe9</title></svg>"},
        ("build",),
    ),
    "theme-icon-xml": (
        "theme_error",
        {**_ICON_SITE, "th/icons/octicons/info-16.svg": "<svg>"},
        ("build",),
    ),
    "icon-pack-encoding": (
        "config_error",
        {
            "bartleby.yml": f"{_SITE}markwright: {{icons: {{packs: {{my: ic}}}}}}\n",
            "ic/a.svg": "<svg>caf\xe9</svg>",
            _PAGE: ":my-a:\n",
        },
        ("build",),
    ),
    "style-guide-encoding": (
        "usage_error",
        {
            "bartleby.yml": f"{_SITE}ai: {{skills: {{style_guide: s.md}}}}\n",
            "s.md": "caf\xe9\n",
        },
        ("generate-skill",),
    ),
    "intro-encoding": (
        "content_error",
        {
            "bartleby.yml": f"{_BLOG}exclude_patterns: [blog/index.md]\n",
            "content/blog/index.md": "caf\xe9\n",
        },
        ("build",),
    ),
    "content-value": ("content_error", {_PAGE: "---\nn: !!int abc\n---\n"}, ("build",)),
    "content-encoding": ("content_error", {_PAGE: "caf\xe9\n"}, ("build",)),
    "data-yaml": ("config_error", {"data/x.yml": "a: [\n"}, ("build",)),
    "data-toml": ("config_error", {"data/x.toml": "a = [\n"}, ("build",)),
    "data-encoding": ("config_error", {"data/x.yml": "a: caf\xe9\n"}, ("build",)),
    "strict-crossref": ("build_error", {_PAGE: "[x](nope.md)\n"}, ("build", "--strict")),
    "shared-url": (
        "build_error",
        {"content/a.md": "---\nurl: /b/\n---\n", "content/b.md": "B.\n"},
        ("build",),
    ),
    "shared-asset": (
        "build_error",
        {"content/s/a.md": "A.\n", "content/s/b.md": "B.\n", "content/s/c.png": ""},
        ("build",),
    ),
    "output-dir": ("config_error", {"bartleby.yml": f"{_SITE}output_dir: content\n"}, ("build",)),
    "port-range": (
        "config_error",
        {"bartleby.yml": f"{_SITE}dev_server: {{port: 70000}}\n"},
        ("serve",),
    ),
    "port-range-set-flag": ("config_error", {}, ("serve", "--set", "dev_server.port=70000")),
    "port-range-config-set": ("config_error", {}, ("config", "set", "dev_server.port", "70000")),
    "per-page-zero": (
        "config_error",
        {
            "bartleby.yml": f"{_SITE}content_types: {{blog: {{path: blog, "
            "pagination: {enabled: true, per_page: 0}}}\n",
            "content/blog/a.md": "A.\n",
        },
        ("build",),
    ),
    "per-page-negative": (
        "config_error",
        {
            "bartleby.yml": f"{_SITE}content_types: {{blog: {{path: blog, "
            "pagination: {enabled: true, per_page: -1}}}\n",
            "content/blog/a.md": "A.\n",
        },
        ("build",),
    ),
    "feed-limit": (
        "config_error",
        {"bartleby.yml": "site: {title: T, url: https://example.com, feed: {limit: -1}}\n"},
        ("build",),
    ),
    "url-is-home-file": (
        "build_error",
        {"content/a.md": "---\nurl: /index.html\n---\n"},
        ("build",),
    ),
    "url-is-llms-file": (
        "build_error",
        {"content/a.md": "---\nurl: /llms.txt\n---\n"},
        ("build",),
    ),
    "url-is-sitemap": (
        "build_error",
        {"content/a.md": "---\nurl: /sitemap.xml\n---\n"},
        ("build",),
    ),
    "url-in-schema-json": (
        "build_error",
        {"content/a.md": "---\nurl: /schema.json/x/\n---\n"},
        ("build",),
    ),
    "url-in-content-index": (
        "build_error",
        {"content/a.md": "---\nurl: /content-index.json/x/\n---\n"},
        ("build",),
    ),
    "url-deep-in-content-index": (
        "build_error",
        {"content/a.md": "---\nurl: /content-index.json/a/b/\n---\n"},
        ("build",),
    ),
    "draft-at-schema-json": (
        "build_error",
        {"content/a.md": "---\ndraft: true\nurl: /schema.json/\n---\n"},
        ("build", "--include-drafts"),
    ),
    "draft-at-content-index": (
        "build_error",
        {"content/a.md": "---\ndraft: true\nurl: /content-index.json/\n---\n"},
        ("build", "--include-drafts"),
    ),
    "export-missing-dir": ("usage_error", {}, ("export", "--file", "nope/out.jsonl")),
    "export-directory": ("usage_error", {}, ("export", "--file", "content")),
    "usage-type": (
        "usage_error",
        {"bartleby.yml": _BLOG},
        ("new", "post", "--type", "nope", "Title"),
    ),
    "usage-list-type": (
        "usage_error",
        {"bartleby.yml": _BLOG},
        ("content", "list", "--type", "nope"),
    ),
    "usage-schema": ("usage_error", {}, ("schema", "nope")),
    "usage-get": ("usage_error", {}, ("content", "get", "nope.md")),
    "usage-render": ("usage_error", {}, ("render", "nope.md")),
}


@pytest.mark.parametrize(("code", "files", "argv"), _FAILURES.values(), ids=_FAILURES.keys())
def test_every_labeled_error_prints_a_fix_hint(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    code: str,
    files: dict[str, str],
    argv: tuple[str, ...],
) -> None:
    """Each kind of labeled error ends its printed line with what to change.

    Only a hook failure prints a traceback; every other row is a mistake in a file.
    """
    for name, text in {"bartleby.yml": _SITE, _PAGE: "Home.\n", **files}.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        # Latin-1 writes the ASCII rows as UTF-8 would, and an accent as a byte UTF-8 rejects.
        path.write_text(text, encoding="latin-1")
    monkeypatch.chdir(tmp_path)
    # main() attaches the log handler once, to the stderr of whichever test ran first.
    monkeypatch.setattr(logging.getLogger("bartleby"), "handlers", [])
    # No Tailwind release exists for this platform, and no binary is on PATH or cached.
    monkeypatch.setattr("bartleby.theme_compile.platform.system", lambda: "Plan9")
    monkeypatch.setenv("PATH", str(tmp_path))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))

    with pytest.raises(SystemExit):
        main(list(argv))

    err = capsys.readouterr().err
    assert ("Traceback" in err) == (code == "plugin_error")
    lines = [line for line in err.splitlines() if line.startswith("error [")]
    assert lines
    for line in lines:
        assert line.startswith(f"error [{code}] ")
        assert re.search(r"\(fix: .+\)$", line), line


_LONG_NAME = "a" * 300

#: Each command that writes to a path the user names: the site's files, the command, and the
#: directory made read-only before it runs, or ``None`` when the 300-byte name is the fault.
_WRITE_SITES: dict[str, tuple[dict[str, str], tuple[str, ...], str | None]] = {
    "new-site-long": ({}, ("new", "site", _LONG_NAME), None),
    "new-site-read-only": ({"ro/.keep": ""}, ("new", "site", "ro/x"), "ro"),
    "new-post-long": ({"bartleby.yml": _BLOG}, ("new", "post", _LONG_NAME), None),
    "new-post-read-only": (
        {"bartleby.yml": _BLOG, "content/blog/a.md": "A.\n"},
        ("new", "post", "Title"),
        "content/blog",
    ),
    "generate-skill-long": (
        {"bartleby.yml": f"{_SITE}ai: {{skills: {{output_dir: {_LONG_NAME}}}}}\n"},
        ("generate-skill",),
        None,
    ),
    "generate-skill-read-only": ({}, ("generate-skill",), "."),
    "theme-eject-long": ({}, ("theme", "eject", "--to", _LONG_NAME), None),
    "theme-eject-read-only": ({"ro/.keep": ""}, ("theme", "eject", "--to", "ro/t"), "ro"),
}


@pytest.mark.skipif(os.geteuid() == 0, reason="root writes through a read-only directory")
@pytest.mark.parametrize(("files", "argv", "read_only"), _WRITE_SITES.values(), ids=_WRITE_SITES)
def test_write_to_a_path_the_user_names_is_a_labeled_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    files: dict[str, str],
    argv: tuple[str, ...],
    read_only: str | None,
) -> None:
    """A path that is too long or not writable is the user's to fix, so it prints no traceback."""
    for name, text in {"bartleby.yml": _SITE, _PAGE: "Home.\n", **files}.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    locked = None if read_only is None else tmp_path / read_only
    if locked is not None:
        locked.chmod(0o555)
    try:
        with pytest.raises(SystemExit) as exc:
            main(list(argv))
    finally:
        if locked is not None:
            locked.chmod(0o755)
    assert exc.value.code == 2
    err = capsys.readouterr().err
    assert "Traceback" not in err
    assert re.fullmatch(r"error \[usage_error\] .+ \(fix: .+\)\n", err), err


#: Each place the package parses YAML: the code, the site's files, and the command, with
#: ``VALUE`` where the value under test goes.
_YAML_SITES: dict[str, tuple[str, dict[str, str], tuple[str, ...]]] = {
    "front-matter": ("content_error", {_PAGE: "---\nn: VALUE\n---\n"}, ("build",)),
    "config": ("config_error", {"bartleby.yml": f"{_SITE}nav: VALUE\n"}, ("build",)),
    "config-set": (
        "config_error",
        {"bartleby.yml": f"{_SITE}nav: VALUE\n"},
        ("config", "set", "site.title", "New"),
    ),
    "set-flag": ("config_error", {}, ("build", "--set", "nav=VALUE")),
    "authors": (
        "author_error",
        {".authors.yml": "authors:\n  me:\n    name: VALUE\n"},
        ("build",),
    ),
    "theme": (
        "theme_error",
        {"bartleby.yml": _PATH_THEME, "th/theme.yml": "name: VALUE\n"},
        ("build",),
    ),
    "data": ("config_error", {"data/x.yml": "n: VALUE\n"}, ("build",)),
}


@pytest.mark.parametrize(
    "value",
    ["!!bool maybe", "!!timestamp soon", "!!int ''", "!!int abc", "!!float ''", "!!set [a]"],
)
@pytest.mark.parametrize(("code", "files", "argv"), _YAML_SITES.values(), ids=_YAML_SITES.keys())
def test_yaml_value_that_does_not_fit_its_tag_is_a_labeled_error(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    code: str,
    files: dict[str, str],
    argv: tuple[str, ...],
    value: str,
) -> None:
    """The YAML libraries raise several exception types for a bad tag; each is the author's."""
    for name, text in {"bartleby.yml": _SITE, _PAGE: "Home.\n", **files}.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text.replace("VALUE", value), encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    with pytest.raises(SystemExit) as exc:
        main([argument.replace("VALUE", value) for argument in argv])
    assert exc.value.code == 1
    err = capsys.readouterr().err
    assert "Traceback" not in err
    assert re.fullmatch(rf"error \[{code}\] .+ \(fix: .+\)\n", err), err


def test_undecodable_file_the_build_only_scans_is_not_an_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A template no page uses, and a pyproject.toml, need not be UTF-8 for the site to build."""
    files = {
        "bartleby.yml": _SITE,
        _PAGE: "Home.\n",
        "templates/unused.html": "caf\xe9 octicons-heart-16",
        "pyproject.toml": "# caf\xe9\n",
    }
    for name, text in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="latin-1")
    monkeypatch.chdir(tmp_path)
    main(["build"])
    assert (tmp_path / "site" / "index.html").is_file()


def test_no_labeled_error_is_built_from_a_message_alone() -> None:
    """No call in the package gives a labeled or page error literal text without a hint.

    An error built from another error's text, or through ``format_error``, passes: the text
    already carries its hint. The dev server's page error for an exception outside the
    labeled types is ``<Type>: <message>`` and prints a traceback instead.
    """
    error_types = {kind.__name__ for kind in LABELED_ERRORS}
    error_types |= {"PageError", "ShortcodeError", "UsageError", "ValidationError"}
    package = Path(bartleby.__file__).parent
    bare: list[str] = []
    for module in sorted(package.glob("*.py")):
        if module.name == "server.py":
            continue
        for call in ast.walk(ast.parse(module.read_text(encoding="utf-8"))):
            if not isinstance(call, ast.Call) or not isinstance(call.func, ast.Name):
                continue
            keywords = {keyword.arg: keyword.value for keyword in call.keywords}
            is_error = call.func.id in error_types or call.func.id == "format_error"
            if not is_error or "hint" in keywords:
                continue
            message = keywords.get("message", call.args[0] if call.args else None)
            if isinstance(message, ast.Constant | ast.JoinedStr):
                bare.append(f"{module.name}:{call.lineno}")
    assert bare == []
