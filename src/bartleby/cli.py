# ABOUTME: CLI commands using argparse: new, build, validate, serve.
# Top-level entry point for the bartleby executable.

from __future__ import annotations

import argparse
import asyncio
import datetime
import difflib
import html
import json
import logging
import os
import re
import shlex
import shutil
import sys
import traceback
from pathlib import Path, PurePosixPath
from string import Template
from typing import TYPE_CHECKING, NoReturn

from jinja2 import TemplateError, TemplateNotFound
from slugify import slugify

from bartleby.agent_surface import AgentSurfaceError
from bartleby.authors import AuthorError, load_authors
from bartleby.build import (
    LABELED_ERRORS,
    BuildError,
    PageError,
    PagePlacementError,
    PageRenderError,
    async_build,
    build_dry_run,
    calculate_readtime,
    collect_warnings,
    format_page_error,
    render_content,
)
from bartleby.config import (
    ConfigError,
    load_config,
    read_config_text,
    resolve_parsed_with_sources,
    validate_config_text,
)
from bartleby.config_edit import append_to_list, render_full_config, set_key, write_config_text
from bartleby.config_schema import CONFIG_SCHEMA, override_value
from bartleby.content import (
    ContentError,
    discover_content,
    front_matter_key_line,
    listing_intro_source,
    parse_front_matter,
    source_line,
)
from bartleby.content_query import (
    ContentGet,
    ContentList,
    ContentQueryError,
    get_content,
    list_content,
    normalise_source_path,
    page_front_matter,
)
from bartleby.content_shapes import CONTENT_SHAPES
from bartleby.errors import describe_value_error, format_error
from bartleby.export import export_content
from bartleby.linting import RULES, RULES_BY_ID, lint_site
from bartleby.metadata import validate_standard_fields
from bartleby.navigation import content_type_dirs, nav_lists_source
from bartleby.output import (
    BuildOutput,
    ConfigGetOutput,
    ConfigSchemaOutput,
    ConfigSetOutput,
    ConfigShowOutput,
    ConfigValue,
    ContentTypeToggleOutput,
    DryRunOutput,
    ErrorOutput,
    GenerateSkillOutput,
    LintOutput,
    LintRulesOutput,
    NewPageOutput,
    NewPostOutput,
    NewSiteOutput,
    RawOutput,
    RenderOutput,
    Result,
    ValidateOutput,
    ValidationError,
    Warning,
    render,
)
from bartleby.plugins import PluginError
from bartleby.schema_introspection import (
    SchemaError,
    derive_authors_schema,
    derive_content_type_schema,
    derive_taxonomies_schema,
)
from bartleby.skills import generate_skills
from bartleby.theme_compile import ThemeCompileError, ThemeCompileResult, compile_theme_css
from bartleby.theme_loader import (
    EjectResult,
    InspectResult,
    ThemeError,
    flatten_chain,
    inspect_chain,
    select_theme,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from jinja2 import Environment

    from bartleby.config import BartlebyConfig
    from bartleby.content import Page
    from bartleby.content_shapes import ContentShape

# Stable, machine-recognizable error codes per failure type. These strings are
# part of the CLI error contract (text and JSON output) and must not change
# without a versioning bump. The keys are the types in LABELED_ERRORS.
_ERROR_CODES: dict[type[Exception], str] = {
    BuildError: "build_error",
    ConfigError: "config_error",
    AuthorError: "author_error",
    ThemeCompileError: "theme_compile_error",
    ThemeError: "theme_error",
    ContentError: "content_error",
    AgentSurfaceError: "agent_surface_error",
    PluginError: "plugin_error",
}

# The code of an exception outside every labeled type, and where to report one.
_INTERNAL_ERROR_CODE = "internal_error"
_ISSUES_URL = "https://github.com/MasonEgger/bartleby/issues"


class UsageError(Exception):
    """A non-recoverable usage problem (missing/invalid params, no config).

    Carries a stable error code so the JSON contract is consistent; always
    surfaces as exit code 2.
    """

    def __init__(self, message: str, *, code: str = "usage_error") -> None:
        super().__init__(message)
        self.code = code


class ArgumentUsageError(UsageError):
    """A command line that argparse refused.

    :ivar parser: The parser that refused it, whose usage block text mode prints.
    """

    def __init__(self, message: str, parser: argparse.ArgumentParser) -> None:
        super().__init__(message)
        self.parser = parser


class _CommandParser(argparse.ArgumentParser):
    """An argument parser that raises its errors, so ``main`` can print them as JSON.

    argparse builds each subparser with its parent's class, so one top-level parser of
    this class covers every subcommand.
    """

    def error(self, message: str) -> NoReturn:
        """Raise ``message`` instead of printing it and exiting.

        :raises ArgumentUsageError: Always.
        """
        raise ArgumentUsageError(message, self)


def _requested_format(arguments: list[str]) -> str:
    """Read ``--output`` from a command line that has not been parsed.

    An argument error has no parsed namespace to read the format from. This follows
    argparse: the last value wins, ``--output=json`` and an abbreviation such as ``--out``
    count, and nothing after ``--`` is a flag.

    :param arguments: The command line, without the program name.
    :returns: ``"json"`` or ``"text"``; ``"text"`` when no valid format was given.
    """
    fmt = "text"
    for index, argument in enumerate(arguments):
        if argument == "--":
            break
        flag, separator, value = argument.partition("=")
        if len(flag) <= len("--") or not "--output".startswith(flag):
            continue
        if not separator:
            value = next(iter(arguments[index + 1 :]), "")
        if value in ("text", "json"):
            fmt = value
    return fmt


def main(argv: list[str] | None = None) -> None:
    """Top-level CLI entry point."""
    arguments = sys.argv[1:] if argv is None else argv
    parser = _build_parser()
    try:
        args = parser.parse_args(arguments)
    except ArgumentUsageError as exc:
        if _requested_format(arguments) == "json":
            _emit_error(ErrorOutput(message=str(exc), code=exc.code, usage=True), "json")
        argparse.ArgumentParser.error(exc.parser, str(exc))
    _configure_logging(
        quiet=getattr(args, "quiet", False), verbose=getattr(args, "verbose", False)
    )
    handler = getattr(args, "_handler", None)
    fmt: str = args.output
    if handler is None:
        if fmt == "json":
            parser.print_help(sys.stderr)
            command = "bartleby" if args.command is None else f"bartleby {args.command}"
            message = format_error(
                f"{command} needs a command", hint=f"run `{command} --help` to list them"
            )
            _emit_error(ErrorOutput(message=message, code="usage_error"), fmt)
        parser.print_help()
        raise SystemExit(1)
    try:
        # A byte that is not UTF-8 arrives as a lone surrogate, which no file written here
        # can hold. One check on the whole command line covers every command.
        for argument in arguments:
            if argument.encode("utf-8", errors="replace").decode("utf-8") != argument:
                raise UsageError(
                    format_error(
                        f"{argument!r} is not valid UTF-8 text",
                        hint="retype it as UTF-8, or rename the file or directory it names",
                    )
                )
        result = handler(args)
        if result is not None:
            _emit_result(result, fmt, quiet=getattr(args, "quiet", False))
    except UsageError as exc:
        _emit_error(ErrorOutput(message=str(exc), code=exc.code, usage=True), fmt)
    except LABELED_ERRORS as exc:
        _report_error(exc, fmt)
    except Exception as exc:
        if os.environ.get("BARTLEBY_DEBUG"):
            raise
        message = format_error(
            f"{type(exc).__name__}: {exc}",
            hint="this is a bug in Bartleby, unless your own files, permissions, or network "
            f"caused it; report it with the traceback at {_ISSUES_URL}",
        )
        _emit_error_with_traceback(
            exc, ErrorOutput(message=message, code=_INTERNAL_ERROR_CODE), fmt
        )


# Results that only confirm a command ran. ``--quiet`` drops their text form; every
# other result (a report, a query payload, a failure) is the command's product.
_STATUS_RESULTS = (
    BuildOutput,
    NewSiteOutput,
    NewPostOutput,
    NewPageOutput,
    GenerateSkillOutput,
)


def _emit_result(result: Result, fmt: str, *, quiet: bool = False) -> None:
    """Print a successful command result in the requested format and exit non-zero on error.

    Successful results print to stdout. A result whose ``exit_code`` is non-zero
    (e.g. a failed validation) still prints, then raises ``SystemExit``. With
    ``quiet``, a text-mode confirmation (:data:`_STATUS_RESULTS`) with exit code 0
    is not printed; JSON output is a machine contract and always prints.
    """
    confirmation_only = (
        quiet and fmt == "text" and result.exit_code == 0 and isinstance(result, _STATUS_RESULTS)
    )
    if not confirmation_only:
        print(render(result, fmt))
    if result.exit_code != 0:
        raise SystemExit(result.exit_code)


def _emit_error(error: ErrorOutput, fmt: str) -> NoReturn:
    """Surface an error: JSON object on stdout, or clean text on stderr; then exit."""
    if fmt == "json":
        print(render(error, fmt))
    else:
        print(render(error, fmt), file=sys.stderr)
    raise SystemExit(error.exit_code)


def _emit_error_with_traceback(exc: Exception, error: ErrorOutput, fmt: str) -> NoReturn:
    """Surface a failure in code, a hook's or Bartleby's own, and exit.

    Stderr gets the labeled line and then the full traceback in both formats; JSON mode
    also prints the error object on stdout.
    """
    print(render(error, "text"), file=sys.stderr)
    traceback.print_exception(exc)
    if fmt == "json":
        print(render(error, fmt))
    raise SystemExit(error.exit_code)


# Names the CLI's own log handler, so a repeat ``main()`` call finds it again.
_STDERR_HANDLER = "bartleby-cli-stderr"


def _configure_logging(*, quiet: bool = False, verbose: bool = False) -> None:
    """Route the ``bartleby`` logger's non-essential output to stderr.

    Build results stay on stdout (printed directly); warnings such as broken
    cross-references go through ``logging`` to stderr. ``--verbose`` or
    ``BARTLEBY_DEBUG`` lowers the threshold to ``DEBUG``; ``--quiet`` raises it to
    ``ERROR`` so only failures reach stderr. The ``--quiet`` threshold sits on the stderr
    handler and not on the logger, so a build still collects the warnings its JSON carries.

    The handler is attached once; repeat ``main()`` calls (e.g. in tests) do not
    stack duplicate handlers.
    """
    logger = logging.getLogger("bartleby")
    debug = verbose or bool(os.environ.get("BARTLEBY_DEBUG"))
    logger.setLevel(logging.DEBUG if debug else logging.INFO)

    handler = next((item for item in logger.handlers if item.name == _STDERR_HANDLER), None)
    if handler is None:
        handler = logging.StreamHandler(sys.stderr)
        handler.name = _STDERR_HANDLER
        handler.setFormatter(logging.Formatter("%(levelname)s: %(message)s"))
        logger.addHandler(handler)
    handler.setLevel(logging.ERROR if quiet and not debug else logging.NOTSET)


def _report_error(exc: Exception, fmt: str) -> None:
    """Surface a labeled failure in the requested format and exit 1.

    Honors ``BARTLEBY_DEBUG``: when set to a truthy value, the exception is
    re-raised so Python prints the full traceback for development. In text mode
    each collected page error prints to stderr; in JSON mode a single error
    object (carrying the first page error, and every one under ``errors``) prints
    to stdout. A hook failure also prints its traceback.

    :param exc: The failure to surface, one of :data:`bartleby.build.LABELED_ERRORS`.
    :param fmt: ``"text"`` or ``"json"``.
    :raises SystemExit: Always, with code 1, in non-debug mode.
    """
    if os.environ.get("BARTLEBY_DEBUG"):
        raise exc
    # A hook may raise its own subclass of a labeled type.
    code = next(code for kind, code in _ERROR_CODES.items() if isinstance(exc, kind))
    if isinstance(exc, BuildError):
        if fmt == "json":
            first = exc.errors[0]
            _emit_error(
                ErrorOutput(
                    message=first.message, code=code, file=first.file_path, errors=exc.errors
                ),
                fmt,
            )
        for page_error in exc.errors:
            print(f"error [{code}] {format_page_error(page_error)}", file=sys.stderr)
    elif isinstance(exc, ContentError):
        _emit_error(ErrorOutput(message=str(exc), code=code, file=exc.source_path), fmt)
    elif isinstance(exc, PluginError):
        _emit_error_with_traceback(exc, ErrorOutput(message=str(exc), code=code), fmt)
    else:
        _emit_error(ErrorOutput(message=str(exc), code=code), fmt)
    raise SystemExit(1)


def _global_flags(*, on_subcommand: bool = False) -> _CommandParser:
    """A parent parser carrying the global flags shared by every subcommand.

    The top-level parser attaches the copy that holds the real defaults. Each
    subparser attaches a copy with ``on_subcommand`` set, whose defaults are
    ``argparse.SUPPRESS``: the flags then parse after the subcommand name
    (``bartleby build --output json``) without resetting a value given before it
    (``bartleby --output json build``), and a flag given after still wins.
    """
    defaults: dict[str, object] = {
        "output": "text",
        "config": None,
        "quiet": False,
        "verbose": False,
    }
    if on_subcommand:
        defaults = dict.fromkeys(defaults, argparse.SUPPRESS)
    parent = _CommandParser(add_help=False)
    parent.add_argument(
        "--output",
        choices=("text", "json"),
        default=defaults["output"],
        help="Output format: text (default) or json (machine-readable)",
    )
    parent.add_argument(
        "--config",
        default=defaults["config"],
        help="Path to bartleby.yml (default: ./bartleby.yml)",
    )
    verbosity = parent.add_mutually_exclusive_group()
    verbosity.add_argument(
        "--quiet",
        action="store_true",
        default=defaults["quiet"],
        help="Suppress warnings and success confirmations (errors and data still print)",
    )
    verbosity.add_argument(
        "--verbose",
        action="store_true",
        default=defaults["verbose"],
        help="Log detailed progress to stderr",
    )
    return parent


def _add_set_flag(parser: argparse.ArgumentParser) -> None:
    """Add the repeatable ``--set key.path=value`` config override to ``parser``."""
    parser.add_argument(
        "--set",
        action="append",
        default=[],
        metavar="KEY.PATH=VALUE",
        help="Override a config value for this run (typed by the key's schema, repeatable)",
    )


def _add_base_url_flag(parser: argparse.ArgumentParser) -> None:
    """Add ``--base-url``, a one-run override of ``site.url``, to ``parser``."""
    parser.add_argument(
        "--base-url",
        default=None,
        metavar="URL",
        help="Override site.url for this run (canonical and absolute URLs use it)",
    )


def _config_overrides(args: argparse.Namespace) -> list[str]:
    """Return the ``--set`` overrides plus ``--base-url`` as a ``site.url`` override.

    ``--base-url`` is appended last, so it wins over a ``--set site.url=...``.
    """
    overrides: list[str] = list(args.set)
    if args.base_url is not None:
        overrides.append(f"site.url={args.base_url}")
    return overrides


def _build_parser() -> argparse.ArgumentParser:
    """Construct the argparse tree for every ``bartleby`` subcommand."""
    parser = _CommandParser(
        prog="bartleby",
        description="Bartleby static site generator",
        parents=[_global_flags()],
    )
    flags = _global_flags(on_subcommand=True)
    subparsers = parser.add_subparsers(dest="command")

    new_parser = subparsers.add_parser("new", help="Scaffold sites or content")
    new_sub = new_parser.add_subparsers(dest="new_command")

    new_site = new_sub.add_parser("site", help="Create a new site directory", parents=[flags])
    new_site.add_argument("name", help="Directory name for the new site")
    new_site.add_argument(
        "--full-config",
        action="store_true",
        help="Write a bartleby.yml listing every option with its description as a comment",
    )
    new_site.add_argument(
        "--blog",
        action="store_true",
        help="Also add a blog content type, the tags taxonomy, a nav entry, and a sample post",
    )
    new_site.set_defaults(_handler=_cmd_new_site)

    new_post = new_sub.add_parser("post", help="Create a new content file", parents=[flags])
    new_post.add_argument("title", help="Post title (used as front matter and slug source)")
    new_post.add_argument("--type", default="blog", help="Content type (default: blog)")
    new_post.set_defaults(_handler=_cmd_new_post)

    new_page = new_sub.add_parser(
        "page",
        help="Create a page under content/ and link it from nav (safe to rerun)",
        parents=[flags],
    )
    new_page.add_argument("title", help="Page title (used as front matter and slug source)")
    new_page.add_argument(
        "--dir",
        type=_content_subdir,
        default=PurePosixPath(),
        help="Directory under content/ to write the page in (default: content/ itself)",
    )
    new_page.set_defaults(_handler=_cmd_new_page)

    build_parser = subparsers.add_parser("build", help="Render the site", parents=[flags])
    build_parser.add_argument(
        "--strict", action="store_true", help="Fail the build on unresolved cross-references"
    )
    build_parser.add_argument("--include-drafts", action="store_true", help="Include drafts")
    build_parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report what would change without writing to disk",
    )
    _add_set_flag(build_parser)
    _add_base_url_flag(build_parser)
    build_parser.set_defaults(_handler=_cmd_build)

    validate_parser = subparsers.add_parser(
        "validate", help="Check the config and every page without writing output", parents=[flags]
    )
    _add_set_flag(validate_parser)
    _add_base_url_flag(validate_parser)
    validate_parser.set_defaults(_handler=_cmd_validate)

    serve_parser = subparsers.add_parser(
        "serve", help="Run the development server", parents=[flags]
    )
    serve_parser.add_argument("--host", default=None, help="Bind host (default from config)")
    serve_parser.add_argument(
        "--port",
        type=_port_number,
        default=None,
        help="Bind port, 0 to 65535, where 0 picks a free one (default from config)",
    )
    serve_parser.add_argument(
        "--events",
        action="store_true",
        help="Print one JSON object per line for the start, each change, and each rebuild, "
        "as --output json does",
    )
    _add_set_flag(serve_parser)
    _add_base_url_flag(serve_parser)
    serve_parser.set_defaults(_handler=_cmd_serve)

    schema_parser = subparsers.add_parser(
        "schema",
        help="Introspect content-type, author, and taxonomy schemas for agents",
        parents=[flags],
    )
    schema_parser.add_argument(
        "target",
        help="A content type name, or 'authors', or 'taxonomies'",
    )
    schema_parser.set_defaults(_handler=_cmd_schema)

    content_parser = subparsers.add_parser("content", help="Query site content")
    content_sub = content_parser.add_subparsers(dest="content_command")
    content_list = content_sub.add_parser(
        "list", help="List published content with metadata", parents=[flags]
    )
    content_list.add_argument("--type", default=None, help="Filter by content type")
    content_list.add_argument(
        "--sort",
        default="date",
        choices=["date", "title", "path"],
        help="Sort field (default: date)",
    )
    content_list.add_argument("--limit", type=int, default=None, help="Limit number of results")
    content_list.set_defaults(_handler=_cmd_content_list)

    content_get = content_sub.add_parser(
        "get", help="Get one page's metadata and content", parents=[flags]
    )
    content_get.add_argument("path", help="Source path of the page (as shown in content list)")
    content_get.set_defaults(_handler=_cmd_content_get)

    render_parser = subparsers.add_parser(
        "render", help="Print one page's body as the build renders it", parents=[flags]
    )
    render_parser.add_argument("path", help="Source path of the page to render")
    render_parser.add_argument(
        "--format",
        dest="render_format",
        default="html",
        choices=["html", "markdown", "metadata"],
        help="Render format: html (default), markdown, or metadata",
    )
    render_parser.set_defaults(_handler=_cmd_render)

    lint_parser = subparsers.add_parser(
        "lint",
        help="Check content quality and accessibility (links, descriptions, orphans, alt text)",
        parents=[flags],
    )
    lint_parser.add_argument(
        "--check-external",
        action="store_true",
        help="Also verify external URLs (slow, disabled by default)",
    )
    lint_parser.add_argument(
        "--rules",
        type=_rule_ids,
        default=None,
        metavar="IDS",
        help="Run only these rules, comma-separated (see --list-rules)",
    )
    lint_parser.add_argument(
        "--skip",
        type=_rule_ids,
        default=[],
        metavar="IDS",
        help="Leave out these rules, comma-separated (see --list-rules)",
    )
    lint_parser.add_argument(
        "--list-rules",
        action="store_true",
        help="Print every rule with its severity, meaning, and fix, then exit",
    )
    lint_parser.set_defaults(_handler=_cmd_lint)

    export_parser = subparsers.add_parser(
        "export", help="Export site content as JSONL/JSON/CSV", parents=[flags]
    )
    export_parser.add_argument(
        "--format",
        dest="export_format",
        default="jsonl",
        choices=["jsonl", "json", "csv"],
        help="Export format: jsonl (default), json, or csv",
    )
    export_parser.add_argument("--type", default=None, help="Filter by content type")
    export_parser.add_argument(
        "--include-content", action="store_true", help="Include the markdown body"
    )
    export_parser.add_argument(
        "--include-html", action="store_true", help="Include the rendered HTML"
    )
    export_parser.add_argument("--file", default=None, help="Write to this file instead of stdout")
    export_parser.set_defaults(_handler=_cmd_export)

    skill_parser = subparsers.add_parser(
        "generate-skill", help="Generate agent skills from site content", parents=[flags]
    )
    skill_parser.add_argument(
        "--force", action="store_true", help="Overwrite skills even if unchanged"
    )
    skill_parser.set_defaults(_handler=_cmd_generate_skill)

    theme_parser = subparsers.add_parser("theme", help="Theme asset commands")
    theme_sub = theme_parser.add_subparsers(dest="theme_command")
    theme_compile = theme_sub.add_parser(
        "compile", help="Recompile theme CSS including project overrides", parents=[flags]
    )
    theme_compile.add_argument(
        "--refresh", action="store_true", help="Force re-download of the Tailwind binary"
    )
    theme_compile.set_defaults(_handler=_cmd_theme_compile)
    theme_eject = theme_sub.add_parser(
        "eject",
        help="Copy the active theme, flattened, into one editable directory",
        parents=[flags],
    )
    theme_eject.add_argument(
        "--to", help="Destination directory (default: themes/<theme-name> in the project)"
    )
    theme_eject.add_argument(
        "--force", action="store_true", help="Overwrite files in an existing destination"
    )
    theme_eject.set_defaults(_handler=_cmd_theme_eject)
    theme_inspect = theme_sub.add_parser(
        "inspect",
        help="List every theme file with the layer that provides it",
        parents=[flags],
    )
    theme_inspect.set_defaults(_handler=_cmd_theme_inspect)

    config_parser = subparsers.add_parser("config", help="Inspect and edit bartleby.yml")
    config_sub = config_parser.add_subparsers(dest="config_command")
    config_show = config_sub.add_parser(
        "show", help="Print every resolved config value with its source", parents=[flags]
    )
    _add_set_flag(config_show)
    _add_base_url_flag(config_show)
    config_show.set_defaults(_handler=_cmd_config_show)
    config_get = config_sub.add_parser(
        "get", help="Print one resolved config value", parents=[flags]
    )
    config_get.add_argument("key", help="Dotted key path, such as site.title")
    _add_set_flag(config_get)
    _add_base_url_flag(config_get)
    config_get.set_defaults(_handler=_cmd_config_get)
    config_set = config_sub.add_parser(
        "set", help="Validate a value and write it to bartleby.yml", parents=[flags]
    )
    config_set.add_argument("key", help="Dotted key path, such as site.title")
    config_set.add_argument(
        "value", help="New value: text for a string key, YAML otherwise (42 is an integer)"
    )
    config_set.set_defaults(_handler=_cmd_config_set)
    config_schema = config_sub.add_parser(
        "schema", help="List every accepted config key with its type and default", parents=[flags]
    )
    config_schema.set_defaults(_handler=_cmd_config_schema)

    enable_summary = "Add a content type of a given shape to bartleby.yml"
    enable_parser = subparsers.add_parser(
        "enable", help=enable_summary, description=enable_summary, parents=[flags]
    )
    enable_parser.add_argument(
        "shape", choices=sorted(CONTENT_SHAPES), help="The shape of the content type"
    )
    enable_parser.add_argument(
        "name",
        type=_instance_name,
        help="The content type's name, such as tutorials; one shape may be used many times",
    )
    enable_parser.set_defaults(_handler=_cmd_enable)

    disable_summary = "Stop building a content type, keeping its config"
    disable_parser = subparsers.add_parser(
        "disable", help=disable_summary, description=disable_summary, parents=[flags]
    )
    disable_parser.add_argument(
        "name", type=_instance_name, help="The name of a content type in bartleby.yml"
    )
    disable_parser.set_defaults(_handler=_cmd_disable)

    return parser


def _resolve_config_path(args: argparse.Namespace) -> Path:
    """Resolve ``bartleby.yml`` from ``--config`` or the current directory.

    :raises UsageError: When no config file exists at the resolved location.
    """
    config_path = Path(args.config) if args.config else Path.cwd() / "bartleby.yml"
    if not config_path.exists():
        raise UsageError(
            format_error(
                f"no bartleby.yml at {config_path}",
                hint="run from the directory holding bartleby.yml, pass --config PATH, "
                "or create a project with `bartleby new site <name>`",
            ),
            code="usage_error",
        )
    return config_path


def _rule_ids(value: str) -> list[str]:
    """Argparse type for ``--rules`` and ``--skip``: comma-separated ids from the rule table."""
    ids = [name.strip() for name in value.split(",") if name.strip()]
    unknown = [name for name in ids if name not in RULES_BY_ID]
    if unknown:
        raise argparse.ArgumentTypeError(
            format_error(
                f"unknown lint rule {', '.join(unknown)}",
                hint="run `bartleby lint --list-rules` for the rule ids",
            )
        )
    return ids


def _instance_name(value: str) -> str:
    """Argparse type for a content-type instance name: letters, digits, ``-`` and ``_``."""
    if not value or not value.isascii() or not value.replace("-", "").replace("_", "").isalnum():
        raise argparse.ArgumentTypeError(
            f"invalid content type name {value!r} (use letters, digits, '-' and '_')"
        )
    return value


def _content_subdir(value: str) -> PurePosixPath:
    """Argparse type for ``new page --dir``: a relative path that stays inside ``content/``."""
    subdir = PurePosixPath(value)
    if subdir.is_absolute() or ".." in subdir.parts:
        raise argparse.ArgumentTypeError(
            f"--dir {value!r} leaves content/ (use a relative path such as guides or guides/setup)"
        )
    return subdir


def _unknown_content_type(
    name: str, config: BartlebyConfig, *, other_targets: Sequence[str] = ()
) -> UsageError:
    """Build the usage error for a content type that bartleby.yml does not define.

    :param name: The name as typed.
    :param config: The loaded site configuration, whose content types the hint lists.
    :param other_targets: Names the command accepts besides a content type.
    """
    if config.content_types:
        hint = f"use one of the content types in bartleby.yml ({', '.join(config.content_types)})"
    else:
        hint = "bartleby.yml defines no content types; run `bartleby enable blog blog` to add one"
    if other_targets:
        hint += f", or use {' or '.join(other_targets)}"
    return UsageError(format_error(f"unknown content type {name!r}", hint=hint))


def _missing_page(path: str, pages: list[Page]) -> UsageError:
    """Build the usage error for a page path that names no page.

    :param path: The path as typed.
    :param pages: Every page the command could have returned, drafts included.
    """
    sources = [page.source_path.as_posix() for page in pages]
    listing = "run `bartleby content list` for every published path"
    if not sources:
        hint = "add a Markdown file under content/"
    elif close := difflib.get_close_matches(normalise_source_path(path), sources, n=1):
        hint = f"did you mean {close[0]!r}? {listing}"
    else:
        hint = f"{listing}; one page here is {sources[0]!r}"
    return UsageError(format_error(f"no content page at {path!r}", hint=hint))


# The starter files `new site` copies, laid out as they land in the new project.
# ${name}, ${title} (the name as a quoted YAML scalar), and ${today} are filled in with
# string.Template.
_SCAFFOLD_ROOT = Path(__file__).parent / "scaffold"
# The files `new site --blog` adds on top of the docs-shaped starter.
_SCAFFOLD_BLOG_ROOT = Path(__file__).parent / "scaffold_blog"
# Copied byte for byte: the tour shows `$` math, which string.Template would reject.
_VERBATIM_STARTER_DIRS = (Path("content") / "tour",)


def _copy_starter_tree(root: Path, target: Path, values: dict[str, str]) -> None:
    """Copy every file under ``root`` into ``target``, filling in ``values`` as it goes."""
    for source in root.rglob("*"):
        if source.is_dir():
            continue
        relative = source.relative_to(root)
        destination = target / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        text = source.read_text(encoding="utf-8")
        if not any(relative.is_relative_to(verbatim) for verbatim in _VERBATIM_STARTER_DIRS):
            text = Template(text).substitute(values)
        destination.write_text(text, encoding="utf-8")


def _merge_content_shape(
    text: str, shape: ContentShape, name: str, config: BartlebyConfig, *, source: Path
) -> str:
    """Return config ``text`` with a content type of ``shape`` named ``name`` merged in.

    Taxonomies the shape refers to are added unless the site already has them. When the
    site has an explicit ``nav`` with no entry for the type, ``- <Title>: <name>/`` is
    appended, so the new listing is reachable; a site without ``nav`` builds its
    navigation from the content tree. The result is not validated or written; the
    caller does both. Shared by ``enable`` and ``new site --blog`` so the two paths
    cannot drift.

    :param text: The current ``bartleby.yml`` text.
    :param shape: The shape to instantiate.
    :param name: The content type's name.
    :param config: ``text`` as loaded, for the taxonomies and nav it already holds.
    :param source: The file ``text`` came from, named in a YAML error.
    """
    edited = set_key(text, f"content_types.{name}", shape.content_type(name), source=source)
    for taxonomy, block in shape.taxonomies.items():
        if taxonomy not in config.taxonomies:
            edited = set_key(edited, f"taxonomies.{taxonomy}", dict(block), source=source)

    target = f"{name}/"
    if config.nav is not None and not _nav_links_to(config.nav, target):
        title = name.replace("-", " ").replace("_", " ").title()
        edited = append_to_list(edited, "nav", {title: target}, source=source)
    return edited


def _nav_links_to(entries: Sequence[object], target: str) -> bool:
    """Whether any entry in a ``nav`` tree, sections included, points at ``target``."""
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        for value in entry.values():
            if value == target or (isinstance(value, list) and _nav_links_to(value, target)):
                return True
    return False


# What JSON leaves raw in a string but YAML rejects (DEL, C1 controls, U+FFFE, U+FFFF) or
# folds to a space as a line break (U+0085, U+2028, U+2029).
_YAML_UNSAFE = re.compile(r"[\x7f-\x9f\u2028\u2029\ufffe\uffff]")


def _yaml_quoted(text: str) -> str:
    """Return ``text`` as a double-quoted YAML scalar that reads back as the same text.

    A JSON string is a valid double-quoted YAML scalar once the characters YAML does
    not take raw are escaped. Accents and emoji stay readable.

    :param text: The title or site name to quote.
    """
    quoted = json.dumps(text, ensure_ascii=False)
    return _YAML_UNSAFE.sub(lambda match: f"\\u{ord(match[0]):04x}", quoted)


def _cmd_new_site(args: argparse.Namespace) -> NewSiteOutput:
    """Scaffold a docs-shaped project under ``./{args.name}/`` from the files in ``scaffold/``.

    With ``--full-config`` the complete annotated config replaces the minimal one. With
    ``--blog`` the blog files from ``scaffold_blog/`` are added and the blog block is merged
    into whichever config was written, so the two flags combine.
    """
    name = args.name.rstrip("/") or args.name
    target = Path.cwd() / name
    if target.exists():
        raise UsageError(
            format_error(
                f"{target} already exists", hint="choose another name or delete the directory"
            )
        )

    try:
        target.mkdir(parents=True)
    except OSError as exc:
        raise _unwritable_path_error(
            target, exc, "choose a shorter name, or run it in a directory you can write to"
        ) from exc
    # The quoted title carries any name to site.title intact. A failure past this point
    # removes the directory, so a retry does not stop at "already exists".
    values = {
        "name": name,
        "title": _yaml_quoted(name),
        "today": datetime.date.today().isoformat(),
    }
    try:
        (target / "templates").mkdir()
        (target / "static").mkdir()
        (target / "hooks").mkdir()
        _copy_starter_tree(_SCAFFOLD_ROOT, target, values)
        config_path = target / "bartleby.yml"

        if args.full_config:
            full = render_full_config(CONFIG_SCHEMA, base=read_config_text(config_path))
            write_config_text(config_path, full)

        if args.blog:
            _copy_starter_tree(_SCAFFOLD_BLOG_ROOT, target, values)
            edited = _merge_content_shape(
                read_config_text(config_path),
                CONTENT_SHAPES["blog"],
                "blog",
                load_config(config_path),
                source=config_path,
            )
            validate_config_text(edited, config_path)
            write_config_text(config_path, edited)
    except Exception:
        shutil.rmtree(target)
        raise

    created = sorted(
        f"{entry.name}/" if entry.is_dir() else entry.name for entry in target.iterdir()
    )
    return NewSiteOutput(
        path=f"{name}/",
        config=f"{name}/bartleby.yml",
        created=created,
        next_command=f"cd {shlex.quote(name)} && bartleby serve",
        blog=args.blog,
        full_config=args.full_config,
    )


def _cmd_new_post(args: argparse.Namespace) -> NewPostOutput:
    """Create a new post under ``content/{type}/posts/<slug>.md``."""
    config_path = _resolve_config_path(args)
    project_dir = config_path.parent
    config = load_config(config_path)
    if args.type not in config.content_types:
        raise _unknown_content_type(args.type, config)
    content_type = config.content_types[args.type]
    if not content_type.enabled:
        raise UsageError(
            format_error(
                f"content type {args.type!r} is disabled, so nothing would build the post",
                hint=f"run bartleby enable blog {args.type}",
            )
        )
    posts_dir = project_dir / "content" / content_type.path
    slug = slugify(args.title)
    destination = posts_dir / f"{slug}.md"
    if destination.exists():
        raise UsageError(
            format_error(
                f"{destination} already exists", hint="choose a different title or edit that file"
            )
        )
    today = datetime.date.today().isoformat()
    title = _yaml_quoted(args.title)
    front_matter = (
        f"---\ntitle: {title}\ndate: {today}\ndraft: true\n---\n\nWrite something here.\n"
    )
    try:
        posts_dir.mkdir(parents=True, exist_ok=True)
        destination.write_text(front_matter, encoding="utf-8")
    except OSError as exc:
        raise _unwritable_path_error(
            destination, exc, f"choose a shorter title, and check that {posts_dir} is writable"
        ) from exc
    return NewPostOutput(path=str(destination))


def _unwritable_path_error(path: Path, exc: OSError, hint: str) -> UsageError:
    """Build the usage error for a path the user named that cannot be created or written."""
    return UsageError(format_error(f"cannot write {path}: {exc.strerror or exc}", hint=hint))


def _unreadable_page_error(relative_path: str, reason: str) -> UsageError:
    """Build the usage error for a page path that exists but cannot be read as text."""
    return UsageError(
        format_error(
            f"cannot read the existing page: {reason}",
            source=relative_path,
            hint="remove or rename that path, or choose a title with a different slug",
        )
    )


def _cmd_new_page(args: argparse.Namespace) -> NewPageOutput:
    """Write ``content/[DIR/]<slug>.md`` and link it from ``nav`` in ``bartleby.yml``.

    The slug comes from the title. A rerun with the same title leaves a page that exists
    with that title alone (edits included), and ``nav`` gains no second entry; when
    ``nav`` lost the entry, the rerun appends it again. A directory target in ``nav``
    (``guides/``) that navigation expands into a section already lists a page under it,
    so no entry is appended for one; a directory that is or holds a content-type path
    is a plain listing link, so a page under it gets its own entry. A page that is a
    listing's intro file gets an entry for the listing (``blog/``). The entry is
    appended through the comment-preserving ``config_edit`` writer, and only when the
    site has an explicit ``nav``; without one the navigation is built from the content
    tree, which picks the page up.

    :raises UsageError: When the title has no slug, the slug names an existing page
        whose title differs (so two titles would share one file), the existing path
        cannot be read as UTF-8 text (a directory, for one), or the page cannot be
        written (a ``--dir`` that names a file, for one).
    """
    config_path = _resolve_config_path(args)
    project_dir = config_path.parent
    config = load_config(config_path)
    slug = slugify(args.title)
    if not slug:
        raise UsageError(
            format_error(
                f"title {args.title!r} has no letters or digits to make a file name from",
                hint="give the page a title with at least one letter or digit",
            )
        )
    target = (args.dir / f"{slug}.md").as_posix()
    destination = project_dir / "content" / target
    relative_path = f"content/{target}"

    created = not destination.exists()
    if not created:
        try:
            existing_text = destination.read_text(encoding="utf-8")
        except OSError as exc:
            raise _unreadable_page_error(relative_path, exc.strerror or str(exc)) from exc
        except UnicodeDecodeError as exc:
            raise _unreadable_page_error(relative_path, "it is not UTF-8 text") from exc
        metadata, _ = parse_front_matter(existing_text)
        existing_title = metadata.get("title")
        if existing_title != args.title:
            existing = "no title" if existing_title is None else f"title {existing_title!r}"
            raise UsageError(
                format_error(
                    f"{relative_path} already exists with {existing}, "
                    f"and {args.title!r} would reuse its file name",
                    hint="choose a title with a different slug, or pass --dir for "
                    "another directory",
                )
            )

    # A listing's intro file is not a page, so the entry links the listing it belongs to.
    nav_target = target
    for content_type_name in config.enabled_content_types():
        if target == listing_intro_source(content_type_name).as_posix():
            nav_target = f"{content_type_name}/"

    if config.nav is None:
        nav_status = "automatic"
    elif nav_lists_source(config.nav, nav_target, content_type_dirs(config)):
        nav_status = "present"
    else:
        nav_status = "appended"
        edited = append_to_list(
            read_config_text(config_path), "nav", {args.title: nav_target}, source=config_path
        )
        validate_config_text(edited, config_path)

    if created:
        title = _yaml_quoted(args.title)
        try:
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(f"---\ntitle: {title}\n---\n\nWrite something here.\n", "utf-8")
        except OSError as exc:
            raise UsageError(
                format_error(
                    f"cannot write the page: {exc.strerror or exc}",
                    source=relative_path,
                    hint="pass a --dir that is a directory (or a new name) under content/, "
                    "and check that content/ is writable",
                )
            ) from exc
    if nav_status == "appended":
        write_config_text(config_path, edited)

    return NewPageOutput(
        path=relative_path,
        created=created,
        config=config_path.name,
        nav_title=args.title,
        nav_target=nav_target,
        nav_status=nav_status,
    )


def _cmd_build(args: argparse.Namespace) -> BuildOutput | DryRunOutput:
    """Run a full site build from ``./bartleby.yml`` via the async pipeline.

    With ``--dry-run`` the build renders into a temp tree, diffs it against the
    existing ``site/``, and reports the change set without writing to disk.
    When ``ai.skills.regenerate_on_build`` is set, a real build also rewrites the
    agent skills (as ``generate-skill`` does); a dry run never does.
    """
    config_path = _resolve_config_path(args)
    if args.dry_run:
        diff = build_dry_run(
            config_path,
            include_drafts=args.include_drafts,
            strict=args.strict,
            overrides=_config_overrides(args),
        )
        return DryRunOutput(
            added=diff.added,
            modified=diff.modified,
            unchanged=len(diff.unchanged),
            deleted=diff.deleted,
        )
    result = asyncio.run(
        async_build(
            config_path,
            include_drafts=args.include_drafts,
            strict=args.strict,
            overrides=_config_overrides(args),
        )
    )
    if result.config.ai.skills.regenerate_on_build:
        with collect_warnings() as skill_warnings:
            _write_skills(config_path, result.config)
        result.warnings += skill_warnings
    return BuildOutput.from_result(result)


def _cmd_validate(args: argparse.Namespace) -> ValidateOutput:
    """Check the config and every page, drafts included, without writing output.

    The pages go through the build's own phases, plugin hooks included, so metadata and
    output URLs are checked after ``on_files`` and ``template:`` overrides after ``on_env``.
    Once metadata and URLs are valid, the page bodies render, which finds broken
    cross-references, pages that fail to render, and markwright's render problems
    (Design 17).
    """
    config_path = _resolve_config_path(args)
    unrendered_note = "cross-references are checked once every page renders"
    try:
        rendered = render_content(
            config_path,
            command="validate",
            include_drafts=True,
            overrides=_config_overrides(args),
            env_on_failure=True,
        )
    except PagePlacementError as exc:
        # env_on_failure fires on_env before the error leaves, so the environment is set.
        assert exc.env is not None
        pages_by_path = {page.source_path: page for page in exc.pages}
        errors: list[ValidationError] = [
            ValidationError(
                file=error.file_path,
                line=_front_matter_line(pages_by_path.get(Path(error.file_path)), error.field),
                field=error.field,
                # The line prints the field itself, so a message that opens with it drops that.
                message=error.message.removeprefix(f"{error.field}: "),
                code="E001",
            )
            for error in exc.metadata_errors
        ]
        errors += _url_errors(exc.url_errors)
        errors += _validate_template_overrides(exc.pages, exc.env)
        return ValidateOutput(
            valid=False,
            files_checked=len(exc.pages),
            errors=errors,
            warnings=[],
            note="page bodies and cross-references are checked once metadata and URLs are valid",
        )
    except PageRenderError as exc:
        errors = _validate_template_overrides(exc.pages, exc.env) + _render_errors(exc.errors)
        return ValidateOutput(
            valid=False,
            files_checked=len(exc.pages),
            errors=errors,
            warnings=[],
            note=unrendered_note,
        )
    except BuildError as exc:
        # The content/ directory is missing, so no page was read.
        return ValidateOutput(
            valid=False,
            files_checked=0,
            errors=_render_errors(exc.errors),
            warnings=[],
            note=unrendered_note,
        )

    pages_by_path = {page.source_path: page for page in rendered.pages}
    errors = _url_errors(rendered.draft_collisions)
    errors += _validate_template_overrides(rendered.pages, rendered.env)
    pages_by_path |= {intro.source_path: intro for intro in rendered.intros}
    errors += [
        ValidationError(
            file=error.source_path,
            line=_link_line(pages_by_path.get(Path(error.source_path)), error.target_path),
            field="",
            message=format_error(error.message, hint=error.hint),
            code="E004",
        )
        for error in rendered.crossref_errors
    ]
    warnings = [
        ValidationError(
            file=diagnostic.file_path,
            line=diagnostic.line,
            field="",
            message=format_error(diagnostic.message, hint=diagnostic.hint),
            code="W001",
        )
        for diagnostic in rendered.diagnostics
    ]
    return ValidateOutput(
        valid=not errors,
        files_checked=len(rendered.pages),
        errors=errors,
        warnings=warnings,
        note=None,
    )


def _front_matter_line(page: Page | None, key: str) -> int | None:
    """The line of ``key`` in a page's file, or ``None`` when no file on disk holds the page.

    :param page: The page as the hooks left it, or ``None`` when no page has that path.
    :param key: The front matter key.
    """
    if page is None or not page.abs_source_path.is_file():
        return None
    return front_matter_key_line(page, key)


def _render_errors(errors: list[PageError]) -> list[ValidationError]:
    """The ``E005`` form of each page that failed before its body could be checked."""
    return [
        ValidationError(
            file=error.file_path, line=None, field="", message=error.message, code="E005"
        )
        for error in errors
    ]


def _url_errors(errors: list[PageError]) -> list[ValidationError]:
    """The ``E002`` form of each problem with a page's output URL."""
    return [
        ValidationError(
            file=error.file_path, line=None, field="url", message=error.message, code="E002"
        )
        for error in errors
    ]


#: What sits before a link's target, most telling first: an inline link or a reference
#: definition, with optional whitespace and angle bracket, then the quote of an HTML or
#: shortcode attribute, which a fence title or prose may hold too.
_LINK_OPENERS = (r"\](?:\(|:)\s*<?", "[\"']")


def _link_line(page: Page | None, target: str) -> int | None:
    """The line of the first link to ``target`` in a page's file.

    :param page: The page as discovery read it, or ``None`` when a hook added the file.
    :param target: The path part of the link, as the rendered HTML holds it.
    :returns: The line, or ``None`` when the file holds no such link, as when a hook or a
        shortcode wrote it.
    """
    if page is None:
        return None
    written = re.escape(html.unescape(target))
    return source_line(page, *(re.compile(opener + written) for opener in _LINK_OPENERS))


def _validate_template_overrides(pages: list[Page], env: Environment) -> list[ValidationError]:
    """Report pages whose ``template:`` override is missing or does not load.

    :param pages: The pages as the hooks left them.
    :param env: The site's Jinja environment after ``on_env`` plugins ran.
    """
    from bartleby.templates import missing_override_hint, template_error_hint, template_errors

    errors: list[ValidationError] = []
    for page in pages:
        if page.template_override is None:
            continue
        try:
            with template_errors():
                env.get_template(page.template_override)
            continue
        except TemplateNotFound:
            problem = f"template override not found: {page.template_override}"
            hint = missing_override_hint(page.template_override)
        except TemplateError as exc:
            problem = f"template override {page.template_override} does not load: {exc.message}"
            hint = template_error_hint(exc, page.template_override)
        errors.append(
            ValidationError(
                file=str(page.source_path),
                line=_front_matter_line(page, "template"),
                field="template",
                message=format_error(problem, hint=hint),
                code="E003",
            )
        )
    return errors


def _discover_pages(config: BartlebyConfig) -> list[Page]:
    """Read the site's pages for a command that does not validate their metadata.

    Each front matter value a page cannot use, such as a ``date`` that is not a date, is
    logged as a warning, since the command goes on without it. A page whose ``draft`` value
    cannot be read counts as a draft here, so it is never published by a command that would
    not report the value as an error, and one whose ``hidden`` value cannot be read counts as
    hidden, so it is never listed.
    """
    pages, _assets = discover_content(config, config.config_dir / "content")
    for page in pages:
        for error in validate_standard_fields(page):
            logging.getLogger("bartleby").warning("%s: %s", error.file_path, error.message)
        if "draft" in page.rejected_fields:
            page.draft = True
        if "hidden" in page.rejected_fields:
            page.hidden = True
    return pages


def _cmd_schema(args: argparse.Namespace) -> Result:
    """Introspect a schema: ``schema <content-type|authors|taxonomies>``.

    The positional ``target`` selects the schema. ``authors`` and ``taxonomies``
    are reserved names; anything else is treated as a content type name.

    :raises UsageError: When ``target`` names an undefined content type.
    """
    config_path = _resolve_config_path(args)
    config = load_config(config_path)
    target: str = args.target
    if target == "authors":
        authors = load_authors(config.config_dir / config.authors_file)
        return derive_authors_schema(authors)
    if target == "taxonomies":
        pages = _discover_pages(config)
        return derive_taxonomies_schema(pages, config)
    try:
        return derive_content_type_schema(target, config)
    except SchemaError as exc:
        raise _unknown_content_type(
            target, config, other_targets=("authors", "taxonomies")
        ) from exc


def _cmd_content_list(args: argparse.Namespace) -> ContentList:
    """List published content (``content list``) with curated fields.

    :raises UsageError: When ``--type`` names an undefined content type.
    """
    config_path = _resolve_config_path(args)
    config = load_config(config_path)
    if args.type is not None and args.type not in config.content_types:
        raise _unknown_content_type(args.type, config)
    pages = _discover_pages(config)
    return list_content(
        pages,
        config,
        content_type=args.type,
        sort=args.sort,
        limit=args.limit,
    )


def _cmd_content_get(args: argparse.Namespace) -> ContentGet:
    """Return one page's metadata and body (``content get <path>``).

    :raises UsageError: When ``path`` names a page that does not exist.
    """
    config_path = _resolve_config_path(args)
    config = load_config(config_path)
    pages = _discover_pages(config)
    try:
        return get_content(args.path, pages, config)
    except ContentQueryError as exc:
        raise _missing_page(args.path, pages) from exc


def _cmd_render(args: argparse.Namespace) -> RenderOutput:
    """Print one page's body as the build renders it (``render <path>``).

    Every page body, drafts included, renders through the build's own phases, plugin hooks
    included, and nothing is written. ``--format`` selects HTML (default), the processed
    Markdown, or just the parsed metadata.

    :raises UsageError: When ``path`` names a page that does not exist.
    """
    rendered = render_content(_resolve_config_path(args), command="render", include_drafts=True)
    page = _find_page(args.path, rendered.pages)
    if page is None:
        raise _missing_page(args.path, rendered.pages)

    result = RenderOutput(
        path=args.path,
        url=page.output_url,
        metadata=page_front_matter(page),
        word_count=len(page.raw_content.split()),
        read_time_minutes=calculate_readtime(page.raw_content),
    )
    if args.render_format == "markdown":
        result.markdown = rendered.markdown[page.source_path]
    elif args.render_format == "html":
        result.html = page.rendered_content
        result.warnings = [
            Warning(file=error.source_path, message=error.message, code="broken-crossref")
            for error in rendered.crossref_errors
            if error.source_path == page.source_path.as_posix()
        ]
    return result


def _cmd_lint(args: argparse.Namespace) -> LintOutput | LintRulesOutput:
    """Check content quality and accessibility (``lint``).

    Renders every published page through the build's own render phase (no
    ``site/`` output), so the cross-reference, inbound-link, and accessibility
    rules read the HTML the built page embeds. ``--check-external`` opts into
    (slow) external URL probing; ``--rules`` and ``--skip`` pick the rules;
    ``--list-rules`` prints the rule table instead of linting.
    """
    if args.list_rules:
        return LintRulesOutput(rules=[rule.to_dict() for rule in RULES])
    config_path = _resolve_config_path(args)
    rendered = render_content(config_path, command="lint")
    config, pages = rendered.config, rendered.pages
    findings = lint_site(
        pages,
        config,
        config_path.parent / "content",
        nav=rendered.nav,
        intros=rendered.intros,
        check_external=args.check_external,
        rules=args.rules,
        skip=args.skip,
    )
    issues = [finding.to_dict() for finding in findings]
    errors = sum(1 for finding in findings if finding.severity == "error")
    warnings = sum(1 for finding in findings if finding.severity == "warning")
    info = sum(1 for finding in findings if finding.severity == "info")
    return LintOutput(issues=issues, errors=errors, warnings=warnings, info=info)


def _cmd_export(args: argparse.Namespace) -> RawOutput:
    """Export published content (``export``) as JSONL/JSON/CSV.

    The payload is written to ``--file`` when given (and an empty result is
    returned so nothing is echoed), otherwise it is emitted on stdout verbatim.
    """
    config_path = _resolve_config_path(args)
    if args.include_html:
        # Rendering HTML needs the build's render phase, so the export runs it.
        rendered = render_content(config_path)
        config, pages = rendered.config, rendered.pages
    else:
        config = load_config(config_path)
        pages = _discover_pages(config)
    if args.type is not None and args.type not in config.content_types:
        raise _unknown_content_type(args.type, config)
    payload = export_content(
        pages,
        config,
        fmt=args.export_format,
        content_type=args.type,
        include_content=args.include_content,
        include_html=args.include_html,
    )
    if args.file is not None:
        try:
            Path(args.file).write_text(payload + "\n", encoding="utf-8")
        except OSError as exc:
            raise UsageError(
                format_error(
                    f"cannot write {args.file}: {exc.strerror or exc}",
                    hint="pass --file a file path whose directory exists and is writable",
                )
            ) from exc
        return RawOutput(text=f"wrote {args.file}")
    return RawOutput(text=payload)


def _cmd_generate_skill(args: argparse.Namespace) -> GenerateSkillOutput:
    """Generate the agent skills (``generate-skill``) and write them to disk.

    Skills are rendered deterministically from the site's shape and written to
    ``ai.skills.output_dir``. ``--force`` is accepted for parity with the spec;
    generation is deterministic, so writes are always idempotent.
    """
    config_path = _resolve_config_path(args)
    return _write_skills(config_path, load_config(config_path))


def _write_skills(config_path: Path, config: BartlebyConfig) -> GenerateSkillOutput:
    """Render the agent skills for the site at ``config_path`` and write them to disk."""
    project_dir = config_path.parent
    authors = load_authors(project_dir / config.authors_file)
    pages = _discover_pages(config)

    shortcodes = _discover_shortcode_names(project_dir)
    style_guide_text = _load_style_guide(project_dir, config.ai.skills.style_guide)
    skills = generate_skills(
        pages,
        config,
        authors,
        select_theme(config.theme, project_dir),
        shortcodes=shortcodes,
        style_guide_text=style_guide_text,
    )

    output_dir = project_dir / config.ai.skills.output_dir
    generated: list[dict[str, object]] = []
    try:
        output_dir.mkdir(parents=True, exist_ok=True)
        for skill in skills:
            destination = output_dir / skill.filename
            destination.write_text(skill.content, encoding="utf-8")
            generated.append(
                {"type": skill.name.removeprefix("bartleby-"), "path": str(destination)}
            )
    except OSError as exc:
        raise _unwritable_path_error(
            output_dir,
            exc,
            "set ai.skills.output_dir in bartleby.yml to a directory you can write to",
        ) from exc
    return GenerateSkillOutput(skills_generated=generated, output_dir=config.ai.skills.output_dir)


def _discover_shortcode_names(project_dir: Path) -> list[str]:
    """Return the names of the project's shortcode templates, sorted.

    Scans every location ``shortcode_search_roots`` mirrors from the Jinja
    loader's cascade (``overrides/shortcodes``, ``templates/shortcodes``,
    project root, then the built-in theme) and de-duplicates by stem.
    """
    from bartleby.templates import shortcode_search_roots

    names: set[str] = set()
    for directory in shortcode_search_roots(project_dir):
        if directory.is_dir():
            names.update(path.stem for path in directory.glob("*.html"))
    return sorted(names)


def _load_style_guide(project_dir: Path, style_guide: str | None) -> str | None:
    """Read the configured style-guide markdown, if any.

    :raises UsageError: When ``style_guide`` points to a missing file or one that is not UTF-8.
    """
    if style_guide is None:
        return None
    path = project_dir / style_guide
    if not path.exists():
        raise UsageError(
            format_error(
                f"style guide not found at {path}",
                hint="fix ai.skills.style_guide in bartleby.yml, which is relative to the project",
            )
        )
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        problem, hint = describe_value_error(exc)
        raise UsageError(format_error(problem, source=path, hint=hint)) from exc


def _find_page(path: str, pages: list[Page]) -> Page | None:
    """Return the page whose source path matches ``path`` (content-relative ok)."""
    target = normalise_source_path(path)
    for page in pages:
        if normalise_source_path(page.source_path.as_posix()) == target:
            return page
    return None


def _cmd_theme_compile(args: argparse.Namespace) -> ThemeCompileResult:
    """Recompile the theme CSS including project overrides via the Tailwind CLI."""
    config_path = _resolve_config_path(args)
    project_dir = config_path.parent
    config = load_config(config_path)
    theme = select_theme(config.theme, project_dir)
    return compile_theme_css(project_dir, theme, config.theme.tokens, refresh=args.refresh)


def _cmd_theme_eject(args: argparse.Namespace) -> EjectResult:
    """Flatten the active theme chain into one directory a person or agent can read."""
    config_path = _resolve_config_path(args)
    project_dir = config_path.parent
    config = load_config(config_path)
    theme = select_theme(config.theme, project_dir)
    if args.to:
        destination = Path(args.to)
        if not destination.is_absolute():
            destination = project_dir / destination
    else:
        destination = project_dir / "themes" / theme.chain[0].name
    try:
        return flatten_chain(theme, destination, project_dir=project_dir, force=args.force)
    except OSError as exc:
        raise _unwritable_path_error(
            destination, exc, "pass --to a shorter path in a directory you can write to"
        ) from exc


def _cmd_theme_inspect(args: argparse.Namespace) -> InspectResult:
    """List each theme file, its providing layer, and any project overrides/ shadowing."""
    config_path = _resolve_config_path(args)
    project_dir = config_path.parent
    config = load_config(config_path)
    theme = select_theme(config.theme, project_dir)
    return inspect_chain(theme, project_dir)


def _cmd_config_show(args: argparse.Namespace) -> ConfigShowOutput:
    """Print the resolved config, each value tagged ``default``, ``file``, or ``--set``.

    Values are the parsed ones the build uses, not the raw YAML text, so a quoted
    ``"25"`` for an integer key shows as ``25``.
    """
    resolved = resolve_parsed_with_sources(_resolve_config_path(args), _config_overrides(args))
    return ConfigShowOutput(
        [ConfigValue(path, value, source) for path, (value, source) in resolved.items()]
    )


def _cmd_config_get(args: argparse.Namespace) -> ConfigGetOutput:
    """Print one resolved value: a string bare, anything else as JSON.

    :raises UsageError: When ``key`` is not a resolved leaf; the hint points at ``config show``.
    """
    resolved = resolve_parsed_with_sources(_resolve_config_path(args), _config_overrides(args))
    if args.key not in resolved:
        raise UsageError(
            format_error(
                f"no config value at {args.key!r}",
                key_path=args.key,
                hint="run `bartleby config show` for every value, or "
                "`bartleby config schema` for every accepted key",
            )
        )
    value, source = resolved[args.key]
    return ConfigGetOutput(args.key, value, source)


def _cmd_config_set(args: argparse.Namespace) -> ConfigSetOutput:
    """Write one value into ``bartleby.yml``, keeping its comments, after validating it.

    The key must be one the schema knows, and the value is typed by it: text for a
    string key, YAML for the rest. The edited text is validated in memory first, so a
    rejected value leaves the file untouched; a value the file already holds is not
    rewritten.
    """
    config_path = _resolve_config_path(args)
    value = override_value(args.key, args.value)

    current = read_config_text(config_path)
    edited = set_key(current, args.key, value, source=config_path)
    validate_config_text(edited, config_path)

    changed = edited != current
    if changed:
        write_config_text(config_path, edited)
    return ConfigSetOutput(args.key, value, config_path.name, changed)


def _cmd_enable(args: argparse.Namespace) -> ContentTypeToggleOutput:
    """Add a content type of shape ``args.shape`` named ``args.name`` to ``bartleby.yml``.

    The block merges in only when the name is absent, so a type the site already
    customized keeps every key. An existing disabled type is turned back on by setting
    its ``enabled`` flag; an enabled one is left alone. Taxonomies the shape refers to
    and the site lacks are added too, as is a ``nav`` entry when ``nav`` is explicit
    and has none. The edited text is validated in memory before it is written.
    """
    config_path = _resolve_config_path(args)
    config = load_config(config_path)
    existing = config.content_types.get(args.name)
    if existing is not None:
        if existing.enabled:
            return ContentTypeToggleOutput(
                "enable", args.shape, args.name, True, config_path.name, False
            )
        reenabled = set_key(
            read_config_text(config_path),
            f"content_types.{args.name}.enabled",
            True,
            source=config_path,
        )
        validate_config_text(reenabled, config_path)
        write_config_text(config_path, reenabled)
        return ContentTypeToggleOutput(
            "enable", args.shape, args.name, True, config_path.name, True, reenabled=True
        )

    edited = _merge_content_shape(
        read_config_text(config_path),
        CONTENT_SHAPES[args.shape],
        args.name,
        config,
        source=config_path,
    )
    validate_config_text(edited, config_path)

    write_config_text(config_path, edited)
    return ContentTypeToggleOutput("enable", args.shape, args.name, True, config_path.name, True)


def _cmd_disable(args: argparse.Namespace) -> ContentTypeToggleOutput:
    """Set ``enabled: false`` on the content type ``args.name``, keeping its config.

    ``nav`` is left alone; a build warns about an entry that links to a disabled type.

    :raises UsageError: When ``bartleby.yml`` defines no content type with that name.
    """
    config_path = _resolve_config_path(args)
    config = load_config(config_path)
    if args.name not in config.content_types:
        raise _unknown_content_type(args.name, config)

    current = read_config_text(config_path)
    edited = set_key(current, f"content_types.{args.name}.enabled", False, source=config_path)
    validate_config_text(edited, config_path)

    changed = edited != current
    if changed:
        write_config_text(config_path, edited)
    return ContentTypeToggleOutput("disable", None, args.name, False, config_path.name, changed)


def _cmd_config_schema(args: argparse.Namespace) -> ConfigSchemaOutput:
    """List every key ``bartleby.yml`` accepts; reads no project file."""
    return ConfigSchemaOutput(list(CONFIG_SCHEMA))


def _port_number(text: str) -> int:
    """Parse a ``--port`` value: an integer from 0 to 65535.

    :raises argparse.ArgumentTypeError: For anything else, which argparse reports
        as a usage error.
    """
    try:
        port = int(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"{text!r} is not a port number (0 to 65535)") from exc
    if not 0 <= port <= 65535:
        raise argparse.ArgumentTypeError(f"{port} is outside the port range 0 to 65535")
    return port


def _cmd_serve(args: argparse.Namespace) -> None:
    """Start the development server (HTTP + initial build + change-driven rebuilds).

    ``DevServer.run`` binds its socket before the initial build, so a busy port
    fails here at once rather than after a full build. ``--output json`` prints the same
    event lines as ``--events``.

    :raises UsageError: When the host and port cannot be bound.
    """
    config_path = _resolve_config_path(args)
    from bartleby.server import DevServer, ServeBindError, url_host

    config = load_config(config_path, _config_overrides(args))
    host = args.host or config.dev_server.host
    port = args.port if args.port is not None else config.dev_server.port
    server = DevServer(
        config_path,
        host=host,
        port=port,
        events=args.events or args.output == "json",
        quiet=args.quiet,
        overrides=_config_overrides(args),
    )
    try:
        server.run()
    except ServeBindError as exc:
        hint = "pass --port with a free port, or --port 0 to pick one"
        if exc.bad_host:
            hint = "pass --host with an address of this machine, such as 127.0.0.1"
        elif exc.port_denied:
            hint = (
                "pass --port with a port this user may bind, such as 8000, or --port 0 to pick one"
            )
        raise UsageError(
            format_error(f"cannot serve on {url_host(host)}:{port} ({exc.reason})", hint=hint)
        ) from exc
