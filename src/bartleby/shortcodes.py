# ABOUTME: Shortcode preprocessing: parse [% %] syntax and render as Jinja2 fragments.
# Resolves shortcodes/{name}.html templates before markdown rendering runs.

"""Shortcode preprocessing.

Error-message contract: a :class:`ShortcodeError` names the shortcode and the template
file that would define it, as ``unknown shortcode 'x' (fix: create shortcodes/x.html ...)``,
and a Jinja error inside that file as ``shortcode 'x' failed: <error> (fix: ...)``
(see :func:`bartleby.errors.format_error`). The build prefixes the page file, so the
reader sees which page used it and which template to add.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

import jinja2

from bartleby.errors import format_error
from bartleby.templates import TemplateCodeError, template_error_hint, template_errors

if TYPE_CHECKING:
    from collections.abc import Mapping


class ShortcodeError(Exception):
    """Raised when a shortcode's template is missing or fails to parse or render."""


_OPEN_TAG_RE = re.compile(r"\[%\s*([a-zA-Z_][\w-]*)((?:\s+[^%]*?)?)\s*%\]")
_CLOSE_TAG_RE = re.compile(r"\[%\s*/([a-zA-Z_][\w-]*)\s*%\]")
_ARG_RE = re.compile(r'(\w+)\s*=\s*"([^"]*)"')
_FENCED_BLOCK_RE = re.compile(r"(^|\n)(```|~~~)[^\n]*\n.*?\n\2(?=\n|$)", re.DOTALL)
_BACKTICK_RUN_RE = re.compile(r"`+")


def process_shortcodes(
    markdown_source: str,
    context: Mapping[str, object],
    jinja_env: jinja2.Environment,
) -> str:
    """Render every ``[% ... %]`` block/inline shortcode in ``markdown_source``.

    Fenced code blocks (triple-backtick or triple-tilde) and inline ``code``
    spans are left untouched; shortcode syntax shown inside them is
    treated as literal text, not as an invocation.

    :param markdown_source: Raw markdown content (pre-render).
    :param context: Template context shared with shortcode templates.
    :param jinja_env: Bartleby's Jinja2 environment (used to load
        ``shortcodes/{name}.html`` templates).
    :returns: The source with every shortcode replaced by its rendered output.
    :raises ShortcodeError: When a shortcode's template cannot be loaded or rendered.
    """
    protected_spans = _collect_protected_spans(markdown_source)
    result_chars: list[str] = []
    cursor = 0
    while cursor < len(markdown_source):
        match = _OPEN_TAG_RE.search(markdown_source, cursor)
        if match is None:
            result_chars.append(markdown_source[cursor:])
            break

        if _span_is_protected(match.start(), match.end(), protected_spans):
            # Step over the protected region in one go so we don't keep
            # re-matching the same protected token.
            protected_end = _enclosing_protected_end(match.start(), protected_spans)
            result_chars.append(markdown_source[cursor:protected_end])
            cursor = protected_end
            continue

        result_chars.append(markdown_source[cursor : match.start()])
        name = match.group(1)
        args_text = match.group(2) or ""
        arguments = dict(_ARG_RE.findall(args_text))

        close_pattern = re.compile(rf"\[%\s*/{re.escape(name)}\s*%\]")
        close_match = close_pattern.search(markdown_source, match.end())
        if close_match is not None:
            content = markdown_source[match.end() : close_match.start()].strip()
            cursor = close_match.end()
        else:
            content = ""
            cursor = match.end()

        rendered = _render_shortcode(name, arguments, content, context, jinja_env)
        result_chars.append(rendered)

    return "".join(result_chars)


def _collect_protected_spans(source: str) -> list[tuple[int, int]]:
    """Return (start, end) spans of fenced code blocks and inline code spans."""
    spans: list[tuple[int, int]] = []
    for match in _FENCED_BLOCK_RE.finditer(source):
        spans.append((match.start(), match.end()))
    line_start = 0
    for line in source.split("\n"):
        for local_start, local_end in _find_inline_code_spans(line):
            spans.append((line_start + local_start, line_start + local_end))
        line_start += len(line) + 1
    spans.sort()
    return spans


def _find_inline_code_spans(line: str) -> list[tuple[int, int]]:
    """Return (start, end) spans of CommonMark-style inline code within one line.

    A code span opens on a run of N backticks and closes at the next run of
    exactly N backticks. A run with no matching closer of equal length is not
    a code span (its backticks stay literal, and shortcode syntax after it
    still expands).
    """
    runs = [(match.start(), match.end()) for match in _BACKTICK_RUN_RE.finditer(line)]
    spans: list[tuple[int, int]] = []
    open_index = 0
    while open_index < len(runs):
        open_start, open_end = runs[open_index]
        open_length = open_end - open_start
        close_index = open_index + 1
        while close_index < len(runs):
            close_start, close_end = runs[close_index]
            if close_end - close_start == open_length:
                spans.append((open_start, close_end))
                break
            close_index += 1
        else:
            open_index += 1
            continue
        open_index = close_index + 1
    return spans


def _span_is_protected(start: int, end: int, protected: list[tuple[int, int]]) -> bool:
    """True when ``[start, end)`` overlaps any protected span."""
    for protected_start, protected_end in protected:
        if protected_end <= start:
            continue
        if protected_start >= end:
            break
        return True
    return False


def _enclosing_protected_end(position: int, protected: list[tuple[int, int]]) -> int:
    """Return the end of the protected span containing ``position`` (or ``position + 1``)."""
    for protected_start, protected_end in protected:
        if protected_start <= position < protected_end:
            return protected_end
    return position + 1


def _render_shortcode(
    name: str,
    arguments: dict[str, str],
    content: str,
    context: Mapping[str, object],
    jinja_env: jinja2.Environment,
) -> str:
    """Load and render one shortcode template fragment.

    :raises ShortcodeError: When the fragment is missing, or Jinja cannot parse or render it.
    """
    try:
        with template_errors():
            template = jinja_env.get_template(f"shortcodes/{name}.html")
    except jinja2.TemplateNotFound as exc:
        raise ShortcodeError(
            format_error(
                f"unknown shortcode {name!r}",
                hint=(
                    f"create shortcodes/{name}.html under your project's templates/ "
                    "directory, or fix the name in the page"
                ),
            )
        ) from exc
    except jinja2.TemplateError as exc:
        raise _fragment_error(name, exc) from exc

    render_context: dict[str, object] = dict(context)
    render_context.update(arguments)
    render_context["content"] = content
    try:
        with template_errors():
            return template.render(**render_context)
    except jinja2.TemplateError as exc:
        raise _fragment_error(name, exc) from exc


def _fragment_error(name: str, error: jinja2.TemplateError) -> ShortcodeError:
    """Describe a Jinja error raised while parsing or rendering the fragment for ``name``.

    A syntax error is located at its line, in an included template when that is where it is.
    """
    # A TemplateCodeError's message already leads with the Python exception's type.
    detail = str(error.message)
    if not isinstance(error, TemplateCodeError):
        detail = f"{type(error).__name__}: {detail}"
    return ShortcodeError(
        format_error(
            f"shortcode {name!r} failed: {detail}",
            hint=template_error_hint(error, f"shortcodes/{name}.html"),
        )
    )
