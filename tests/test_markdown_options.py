# ABOUTME: One grid over every way a site's Markdown extensions can fail, and who is named.
# Bad options are config errors, bad snippets are page errors, and bugs keep their traceback.

from __future__ import annotations

import sys
from dataclasses import dataclass
from typing import TYPE_CHECKING

import pytest

from bartleby.cli import main

if TYPE_CHECKING:
    from pathlib import Path

_PAGE = '## Hi there\n\nText.[^1]\n\n[^1]: Note.\n\n$x$\n\n=== "One"\n\n    Tab.\n'

# An extension with one option per way to fail: `switch` and `depth` are read while the
# renderer is built, `mark`, `table`, and `render_mode` while a page renders.
_STRICT = """\
from pathlib import Path

from markdown.extensions import Extension
from markdown.preprocessors import Preprocessor


class _Use(Preprocessor):
    def __init__(self, md, options):
        super().__init__(md)
        self.options = options

    def run(self, lines):
        {"a": 1, "b": 2}[self.options["mark"]]
        if self.options["table"]:
            Path(self.options["table"]).read_text()
        if self.options["render_mode"] == "bad":
            raise RuntimeError("no such mode")
        return lines


class _Strict(Extension):
    def __init__(self, **options):
        self.config = {
            "switch": [False, ""],
            "depth": [1, ""],
            "build_mode": ["good", ""],
            "mark": ["a", ""],
            "table": ["", ""],
            "render_mode": ["good", ""],
        }
        super().__init__(**options)
        int(self.getConfig("depth"))
        if self.getConfig("build_mode") == "missing":
            raise ModuleNotFoundError("no such mode")
        if self.getConfig("build_mode") == "bad":
            raise RuntimeError("no such mode")

    def extendMarkdown(self, md):
        md.preprocessors.register(_Use(md, self.getConfigs()), "strict", 5)


def makeExtension(**options):
    return _Strict(**options)
"""

_NO_OPTIONS = """\
from markdown.extensions import Extension


class _Plain(Extension):
    def extendMarkdown(self, md):
        pass


def makeExtension(**options):
    return _Plain(**options)
"""


def _buggy(error: str, *, priority: int | None) -> str:
    """The source of an extension that raises ``error``, whatever its options.

    :param priority: Where among the preprocessors it fails; ``None`` fails while loading.
        The snippets extension runs at 32.
    """
    return f"""\
from markdown.extensions import Extension
from markdown.preprocessors import Preprocessor


class _Boom(Preprocessor):
    def run(self, lines):
        raise {error}


class _Buggy(Extension):
    def __init__(self, **options):
        self.config = {{"level": [1, ""]}}
        super().__init__(**options)
        if {priority is None}:
            raise {error}

    def extendMarkdown(self, md):
        md.preprocessors.register(_Boom(md), __name__, {priority or 0})


def makeExtension(**options):
    return _Buggy(**options)
"""


_SHOUT = """\
from markdown.extensions import Extension
from markdown.treeprocessors import Treeprocessor


class _Shout(Treeprocessor):
    def run(self, root):
        for link in root.iter("a"):
            link.set("data-shout", link.attrib["data-kind"])


class _ShoutExtension(Extension):
    def extendMarkdown(self, md):
        md.treeprocessors.register(_Shout(md), "shout", 1)


def makeExtension(**options):
    return _ShoutExtension(**options)
"""

_MODULES = {
    "tp_strict": _STRICT,
    "tp_plain": _NO_OPTIONS,
    "tp_bug_loading": _buggy('ValueError("own bug")', priority=None),
    "tp_bug_early": _buggy('ValueError("own bug")', priority=50),
    "tp_bug_late": _buggy('ValueError("own bug")', priority=1),
    "tp_bug_runtime": _buggy('RuntimeError("other bug")', priority=0),
    "tp_shout": _SHOUT,
}


@dataclass(frozen=True, slots=True)
class _Cell:
    """One site and the error it must end in.

    :ivar name: The test id.
    :ivar entries: The items of ``markdown_extensions``, in YAML flow style.
    :ivar code: ``config_error``, ``build_error``, ``internal_error``, or empty for success.
    :ivar text: What the error line holds: the key path and problem for an option, the
        problem for a snippet, and the headline for a bug.
    :ivar page: The page body.
    """

    name: str
    entries: str
    code: str = ""
    text: str = ""
    page: str = _PAGE


def _option(name: str, extension: str, options: str, problem: str, page: str = _PAGE) -> _Cell:
    """A cell whose one entry carries options its extension cannot use."""
    return _Cell(
        f"option-{name}",
        f"{{name: {extension}, config: {{{options}}}}}",
        "config_error",
        f"markdown_extensions.{extension}.config: {problem}",
        page,
    )


def _refused(error: str) -> str:
    """The problem text for a value the extension raised ``error`` on."""
    return f"the extension refuses these options ({error}"


_NO_OPTIONS_HINT = "unknown option 'foo' (fix: delete `config`; this extension takes no options)"
_SNIPPETS = "pymdownx.snippets"
_NOT_BOOLEAN = _refused("ValueError: Cannot parse bool value: 'ture'")
_SNIPPET_PAGE = '# Hi\n\n--8<-- "part.md"\n'

_OPTION_CELLS = [
    # Refused while the renderer is built.
    _option("misspelled-bundled", "toc", "permalnk: 1", "unknown option 'permalnk' (fix: did you"),
    _option("unknown-bundled", "toc", "zzz: 1", "unknown option 'zzz' (fix: use one of: marker, "),
    _option("none-bundled", "sane_lists", "foo: 1", _NO_OPTIONS_HINT),
    _option("switch-bundled", "pymdownx.tabbed", "alternate_style: ture", _NOT_BOOLEAN),
    _option("value-bundled", "toc", "toc_depth: abc", _refused("ValueError: ")),
    _option("infinite-bundled", "toc", "toc_depth: .inf", _refused("OverflowError: ")),
    _option("misspelled-snippets", _SNIPPETS, "check_pths: true", "unknown option 'check_pths'"),
    _option("check_paths", _SNIPPETS, "check_paths: ture", _NOT_BOOLEAN),
    _option("url_download", _SNIPPETS, "url_download: ture", _NOT_BOOLEAN),
    _option("restrict_base_path", _SNIPPETS, "restrict_base_path: ture", _NOT_BOOLEAN),
    _option("check_paths-used", _SNIPPETS, "check_paths: ture", _NOT_BOOLEAN, _SNIPPET_PAGE),
    _option("misspelled-third-party", "tp_strict", "dpth: 1", "unknown option 'dpth' (fix: did"),
    _option("none-third-party", "tp_plain", "foo: 1", _NO_OPTIONS_HINT),
    _option("switch-third-party", "tp_strict", "switch: ture", _NOT_BOOLEAN),
    _option("value-third-party", "tp_strict", "depth: abc", _refused("ValueError: ")),
    _option("type-third-party", "tp_strict", "depth: [1]", _refused("TypeError: ")),
    _option("runtime-third-party", "tp_strict", "build_mode: bad", _refused("RuntimeError: ")),
    _option(
        "import-third-party", "tp_strict", "build_mode: missing", _refused("ModuleNotFoundError: ")
    ),
    # Refused only by a page that uses the option.
    _option("callable", "toc", "slugify: pymdownx.slugs.slugify", _refused("TypeError: ")),
    _option("type-bundled", "toc", "separator: 5", _refused("TypeError: ")),
    _option("footnote-text", "footnotes", "BACKLINK_TEXT: 5", _refused("")),
    _option(
        "tab-callable",
        "pymdownx.tabbed",
        "slugify: pymdownx.slugs.slugify",
        _refused("TypeError: "),
    ),
    _option("short-text", "pymdownx.arithmatex", 'tex_inline_wrap: "$"', _refused("IndexError: ")),
    _option(
        "short-list", "pymdownx.arithmatex", 'tex_inline_wrap: ["$"]', _refused("IndexError: ")
    ),
    _option("encoding", _SNIPPETS, "encoding: nope", _refused("LookupError: "), _SNIPPET_PAGE),
    _option("base_path-type", _SNIPPETS, "base_path: 5", _refused("TypeError: "), _SNIPPET_PAGE),
    _option("lookup-third-party", "tp_strict", "mark: z", _refused("KeyError: 'z'")),
    _option("file-third-party", "tp_strict", "table: no.csv", _refused("FileNotFoundError: ")),
    _option("mode-third-party", "tp_strict", "render_mode: bad", _refused("RuntimeError: ")),
    _Cell(
        "option-two-bad-entries",
        "{name: toc, config: {separator: 5}}, {name: footnotes, config: {nope: 1}}",
        "config_error",
        "markdown_extensions.",
    ),
    _Cell(
        "option-beside-a-correct-one",
        "{name: footnotes, config: {BACKLINK_TITLE: Back}}, {name: toc, config: {separator: 5}}",
        "config_error",
        "markdown_extensions.toc.config: ",
    ),
]

_READING = "{name: pymdownx.snippets, config: {check_paths: true, url_download: true}}"
_BAD_SNIPPETS = {
    "missing-file": ("nope.md", "Snippet at path 'nope.md' could not be found"),
    "missing-section": ("part.md:nope", "Snippet section 'nope' could not be located"),
    "not-utf8": ("latin.md", "codec can't decode"),
    "url-space": ("http://localhost:9/my file.md", "URL can't contain control characters"),
    "url-port": ("http://localhost:port/x.md", "nonnumeric port: 'port'"),
    "url-not-ascii": ("http://localhost:9/caf\xe9.md", "codec can't encode"),
    "url-malformed": ("http://[bad/x.md", "Invalid IPv6 URL"),
}
_BESIDE_A_SNIPPET = {
    "alone": ("", ""),
    "correct-option": (", {name: toc, config: {permalink: true}}", ""),
    # The page never reaches the heading ids, so the snippet is what stopped it.
    "option-bad-in-use": (", {name: toc, config: {separator: 5}}", ""),
    # No page is read when the renderer cannot be built.
    "option-bad-at-build": (
        ", {name: toc, config: {toc_depth: abc}}",
        "markdown_extensions.toc.config: ",
    ),
}
_SNIPPET_CELLS = [
    _Cell(
        f"snippet-{kind}-{beside}",
        f"{_READING}{entry}",
        "config_error" if option_error else "build_error",
        option_error or problem,
        f'# Hi\n\n--8<-- "{snippet}"\n',
    )
    for kind, (snippet, problem) in _BAD_SNIPPETS.items()
    for beside, (entry, option_error) in _BESIDE_A_SNIPPET.items()
]

_SNIPPET_CELLS.append(
    # The page has no `--8<--` line, so the hint has to name the option that holds the path.
    _Cell(
        "snippet-auto-append",
        "{name: pymdownx.snippets, config: {check_paths: true, auto_append: [no.md]}}",
        "build_error",
        "Snippet at path 'no.md' could not be found",
        "# Hi\n",
    )
)

_OWN_BUG = "ValueError: own bug (fix: "
_BUG_CELLS = [
    _Cell(f"bug-{when}-{beside}", entries.format(f"tp_bug_{when}"), "internal_error", _OWN_BUG)
    for when in ("loading", "early", "late")
    for beside, entries in {
        "alone": "{}",
        "own-option": "{{name: {}, config: {{level: 2}}}}",
        "correct-option": "{}, {{name: toc, config: {{permalink: true}}}}",
        "correct-snippets": f"{{}}, {_READING.replace('{', '{{').replace('}', '}}')}",
        "another-bug": "{}, {{name: tp_bug_runtime, config: {{level: 2}}}}",
    }.items()
]
_BUG_CELLS += [
    _Cell(
        f"bug-{when}-beside-{kind}",
        f"tp_bug_{when}, {_READING}",
        "internal_error",
        _OWN_BUG,
        f'# Hi\n\n--8<-- "{snippet}"\n',
    )
    for when in ("loading", "early")
    for kind, (snippet, _problem) in _BAD_SNIPPETS.items()
]
_BUG_CELLS += [
    _Cell("bug-runtime-alone", "tp_bug_runtime", "internal_error", "RuntimeError: other bug "),
    _Cell(
        "bug-exposed-by-another-entry",
        "tp_shout, {name: toc, config: {permalink: true}}",
        "internal_error",
        "KeyError: 'data-kind' (fix: ",
        "# Hi\n",
    ),
]

_CORRECT_CELLS = [
    _Cell("correct-none", ""),
    _Cell("correct-bundled", "{name: toc, config: {permalink: true, toc_depth: 3}}"),
    _Cell("correct-snippets", _READING, page=_SNIPPET_PAGE),
    _Cell("correct-third-party", "tp_plain, {name: tp_strict, config: {switch: true, mark: b}}"),
]


@pytest.mark.parametrize("command", ["build", "validate"])
@pytest.mark.parametrize(
    "cell",
    [*_OPTION_CELLS, *_SNIPPET_CELLS, *_BUG_CELLS, *_CORRECT_CELLS],
    ids=lambda cell: cell.name,
)
def test_markdown_failure_names_its_cause(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    cell: _Cell,
    command: str,
) -> None:
    """Each failure is the option's, the page's, or the code's, and is reported as that."""
    (tmp_path / "content").mkdir()
    config = (
        f"site: {{title: T, url: https://example.com}}\nmarkdown_extensions: [{cell.entries}]\n"
    )
    (tmp_path / "bartleby.yml").write_text(config, encoding="utf-8")
    pages = ["a.md", "b.md"]
    for name in pages:
        (tmp_path / "content" / name).write_text(cell.page, encoding="utf-8")
    (tmp_path / "part.md").write_text("Part.\n", encoding="utf-8")
    (tmp_path / "latin.md").write_bytes("Ren\xe9\n".encode("latin-1"))
    for name, source in _MODULES.items():
        (tmp_path / f"{name}.py").write_text(source, encoding="utf-8")
        monkeypatch.delitem(sys.modules, name, raising=False)
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.chdir(tmp_path)

    if not cell.code:
        main([command])
        return
    with pytest.raises(SystemExit) as exit_info:
        main([command])
    assert exit_info.value.code == 1
    captured = capsys.readouterr()

    assert ("Traceback (most recent call last):" in captured.err) == (
        cell.code == "internal_error"
    )
    if cell.code != "build_error":
        assert captured.err.startswith(f"error [{cell.code}] {cell.text}")
        assert "(fix: " in captured.err.splitlines()[0]
        return
    # A page error: one line for each page, on stdout under `validate`.
    shown = [line for line in (captured.out + captured.err).splitlines() if "snippet" in line]
    assert len(shown) == len(pages)
    for line, name in zip(shown, pages, strict=True):
        assert f"{name} [E005]" in line or line.startswith(f"error [build_error] {name}: ")
        assert cell.text in line
        assert "(fix: correct the path, section, or URL in the `--8<--` line" in line
        assert "`auto_append`" in line
