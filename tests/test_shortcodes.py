# ABOUTME: Tests for shortcode parsing and rendering.
# Covers block + inline shortcodes, args, include, unknown shortcodes, and passthrough.

from __future__ import annotations

from pathlib import Path

import jinja2
import pytest

from bartleby.shortcodes import ShortcodeError, process_shortcodes

FIXTURE_ROOT = Path(__file__).parent / "fixtures" / "templates"


@pytest.fixture
def env() -> jinja2.Environment:
    """A Jinja2 environment with the test template fixtures on the search path."""
    loader = jinja2.FileSystemLoader([str(FIXTURE_ROOT)])
    return jinja2.Environment(loader=loader, autoescape=False)


def test_block_shortcode(env: jinja2.Environment) -> None:
    """``[% note %]...[% /note %]`` renders via ``shortcodes/note.html``."""
    source = "[% note %]\nImportant\n[% /note %]\n"
    out = process_shortcodes(source, {"build": {"bartleby_version": "0.1.0"}}, env)
    assert '<div class="shortcode-note">' in out
    assert "Important" in out


def test_inline_shortcode(env: jinja2.Environment) -> None:
    """``[% version %]`` (no closing tag) renders inline."""
    source = "Built with Bartleby [% version %]\n"
    out = process_shortcodes(source, {"build": {"bartleby_version": "0.1.0"}}, env)
    assert "0.1.0" in out


def test_shortcode_with_args(env: jinja2.Environment) -> None:
    """``key="value"`` pairs after the name are exposed in the template context."""
    source = '[% callout type="warning" title="Careful" %]text[% /callout %]'
    out = process_shortcodes(source, {}, env)
    assert 'class="callout callout-warning"' in out
    assert "<h3>Careful</h3>" in out
    assert "text" in out


def test_unknown_shortcode_raises(env: jinja2.Environment) -> None:
    """A shortcode whose template file is missing raises :class:`ShortcodeError`."""
    source = "[% nonexistent %]"
    with pytest.raises(ShortcodeError) as exc:
        process_shortcodes(source, {}, env)
    assert "nonexistent" in str(exc.value)


def test_shortcode_has_page_context(env: jinja2.Environment) -> None:
    """The supplied context is passed straight through to the template."""
    source = "[% version %]"
    out = process_shortcodes(source, {"build": {"bartleby_version": "9.9.9"}}, env)
    assert "9.9.9" in out


def test_no_shortcodes_passthrough(env: jinja2.Environment) -> None:
    """Markdown without any ``[% %]`` markers comes back unchanged."""
    source = "# Heading\n\nJust regular markdown.\n"
    out = process_shortcodes(source, {}, env)
    assert out == source


def test_shortcode_inside_fenced_block_is_literal(env: jinja2.Environment) -> None:
    """Shortcode syntax inside a fenced code block is treated as literal text."""
    source = "Example syntax:\n\n```markdown\n[% nonexistent %]\n```\n"
    out = process_shortcodes(source, {}, env)
    assert "[% nonexistent %]" in out


def test_shortcode_inside_inline_code_is_literal(env: jinja2.Environment) -> None:
    """Shortcode syntax inside an inline `code` span is treated as literal text."""
    source = "Use `[% nonexistent %]` to invoke the shortcode.\n"
    out = process_shortcodes(source, {}, env)
    assert "`[% nonexistent %]`" in out


def test_shortcode_inside_double_backtick_span_is_literal(env: jinja2.Environment) -> None:
    """Shortcode syntax inside a double-backtick span is treated as literal text."""
    source = "Use ``[% nonexistent %]`` to invoke the shortcode.\n"
    out = process_shortcodes(source, {}, env)
    assert "``[% nonexistent %]``" in out


def test_shortcode_inside_double_backtick_span_with_single_backtick_is_literal(
    env: jinja2.Environment,
) -> None:
    """A double-backtick span containing a literal backtick still protects its contents."""
    source = "Use `` ` embedded [% nonexistent %]`` to invoke the shortcode.\n"
    out = process_shortcodes(source, {}, env)
    assert "`` ` embedded [% nonexistent %]``" in out


def test_shortcode_inside_single_backtick_span_with_longer_closer_is_literal(
    env: jinja2.Environment,
) -> None:
    """A single-backtick opener is not closed early by a longer backtick run."""
    source = "Use `a``[% nonexistent %]` to invoke the shortcode.\n"
    out = process_shortcodes(source, {}, env)
    assert "`a``[% nonexistent %]`" in out


def test_shortcode_inside_double_backtick_span_with_longer_run_is_literal(
    env: jinja2.Environment,
) -> None:
    """A double-backtick opener is not closed early by a triple-backtick run."""
    source = "Use ``a```[% nonexistent %]`` to invoke the shortcode.\n"
    out = process_shortcodes(source, {}, env)
    assert "``a```[% nonexistent %]``" in out


def test_shortcode_outside_code_still_renders(env: jinja2.Environment) -> None:
    """A real shortcode invocation still renders when fenced examples appear elsewhere."""
    source = "```markdown\n[% nonexistent %]\n```\n\nBut this one renders: [% version %]\n"
    out = process_shortcodes(source, {"build": {"bartleby_version": "1.2.3"}}, env)
    assert "[% nonexistent %]" in out
    assert "1.2.3" in out


def test_unknown_shortcode_names_the_template_to_create(env: jinja2.Environment) -> None:
    """The error says which shortcode and which template file would define it."""
    with pytest.raises(ShortcodeError) as exc:
        process_shortcodes("[% banner %]", {}, env)
    message = str(exc.value)
    assert "banner" in message
    assert "shortcodes/banner.html" in message
    assert "fix:" in message


def _failing_shortcode(**fragments: str) -> ShortcodeError:
    """Render ``[% broken %]`` with the given ``shortcodes/`` fragments and return the error."""
    loader = jinja2.DictLoader(
        {f"shortcodes/{name}.html": source for name, source in fragments.items()}
    )
    with pytest.raises(ShortcodeError) as exc:
        process_shortcodes("[% broken %]", {}, jinja2.Environment(loader=loader, autoescape=False))
    return exc.value


def test_undefined_value_in_a_fragment_names_the_shortcode_and_its_file() -> None:
    """An undefined name is a ``ShortcodeError`` that holds Jinja's message."""
    error = _failing_shortcode(broken="{{ missing.attr }}")
    message, hint = str(error).split(" (fix: ")
    assert message == "shortcode 'broken' failed: UndefinedError: 'missing' is undefined"
    assert "shortcodes/broken.html" in hint
    assert isinstance(error.__cause__, jinja2.UndefinedError)


def test_syntax_error_in_a_fragment_names_the_line() -> None:
    """A fragment Jinja cannot parse is a ``ShortcodeError`` whose hint has the line."""
    error = _failing_shortcode(broken="<p>\n{% if %}")
    assert isinstance(error.__cause__, jinja2.TemplateSyntaxError)
    message, hint = str(error).split(" (fix: ")
    assert message.startswith("shortcode 'broken' failed: TemplateSyntaxError: ")
    assert str(error.__cause__.message) in message
    assert "line 2 of shortcodes/broken.html" in hint
    assert "\n" not in str(error)


def test_error_in_an_included_fragment_names_the_included_file() -> None:
    """A syntax error is reported at the file that holds it."""
    error = _failing_shortcode(
        broken='{% include "shortcodes/part.html" %}', part="{{ x | no_such_filter }}"
    )
    assert "shortcode 'broken' failed" in str(error)
    assert "line 1 of shortcodes/part.html" in str(error)


def test_missing_include_is_not_an_unknown_shortcode() -> None:
    """The shortcode exists; the error names the template it could not include."""
    error = _failing_shortcode(broken='{% include "gone.html" %}')
    assert "shortcode 'broken' failed: TemplateNotFound: gone.html" in str(error)
    assert "unknown shortcode" not in str(error)


def test_python_error_in_a_fragment_expression_is_the_fragments_error() -> None:
    """An expression Python refuses is the author's mistake, named by its type."""
    error = _failing_shortcode(broken="{{ 1 // 0 }}")
    assert "shortcode 'broken' failed: ZeroDivisionError: " in str(error)
    assert "TemplateCodeError" not in str(error)


def test_error_in_code_a_fragment_calls_is_not_caught() -> None:
    """An exception from a Python function, not the fragment itself, passes through unchanged."""
    loader = jinja2.DictLoader({"shortcodes/broken.html": "{{ divide(1) }}"})

    def divide(number: int) -> float:
        return number / 0

    environment = jinja2.Environment(loader=loader, autoescape=False)
    with pytest.raises(ZeroDivisionError):
        process_shortcodes("[% broken %]", {"divide": divide}, environment)


def test_decode_error_in_a_filter_a_fragment_uses_is_not_caught() -> None:
    """A registered filter that fails to decode is not blamed on the fragment's encoding."""
    loader = jinja2.DictLoader({"shortcodes/broken.html": "{{ 'x' | decode }}"})

    def decode(text: str) -> str:
        return b"caf\xe9".decode("utf-8")

    environment = jinja2.Environment(loader=loader, autoescape=False)
    environment.filters["decode"] = decode
    with pytest.raises(UnicodeDecodeError):
        process_shortcodes("[% broken %]", {}, environment)
