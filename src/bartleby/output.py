# ABOUTME: Structured output layer: result dataclasses plus a text/json formatter.
# The JSON shapes here are the stable CLI contract every agent consumer depends on.

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from bartleby.build import BuildResult, PageError
    from bartleby.config_schema import ConfigField

# Meaningful exit codes (spec.md "Global Flags"): 0 success, 1 error, 2 usage error.
EXIT_SUCCESS = 0
EXIT_ERROR = 1
EXIT_USAGE = 2


class Result(Protocol):
    """A command result that can render to JSON and report an exit code."""

    @property
    def exit_code(self) -> int:
        """Process exit code this result implies."""
        ...

    def to_dict(self) -> dict[str, object]:
        """The result as a JSON-serializable mapping (the stable contract)."""
        ...

    def to_text(self) -> str:
        """The result as a human-readable single block."""
        ...


@dataclass(slots=True)
class Warning:
    """A non-fatal advisory.

    :ivar file: The content file it is tied to, or ``None`` for a logged message, which
        names its own source. JSON leaves the key out then.
    :ivar code: The kind of advisory, or ``None``, left out the same way.
    """

    message: str
    file: str | None = None
    code: str | None = None

    def to_dict(self) -> dict[str, object]:
        payload: dict[str, object] = {"message": self.message}
        if self.file is not None:
            payload["file"] = self.file
        if self.code is not None:
            payload["code"] = self.code
        return payload


@dataclass(slots=True)
class ValidationError:
    """One ``validate`` finding, an error or a warning, with file/line/field locality.

    :ivar line: The 1-based line in the file, or ``None`` when the file holds no such line.
    """

    file: str
    line: int | None
    field: str
    message: str
    code: str

    def to_dict(self) -> dict[str, object]:
        return {
            "file": self.file,
            "line": self.line,
            "field": self.field,
            "message": self.message,
            "code": self.code,
        }

    def to_text(self) -> str:
        location = self.file if self.line is None else f"{self.file}:{self.line}"
        return f"{location} [{self.code}] {self.field}: {self.message}"


@dataclass(slots=True)
class BuildOutput:
    """Result of ``bartleby build`` (spec.md ``bartleby build`` JSON output).

    :ivar warnings: Every warning the build logged. Text mode leaves them out, since each
        one is already a log line on stderr.
    """

    pages: int
    static_files: int
    duration_ms: int
    output_dir: str
    warnings: list[Warning] = field(default_factory=list)
    errors: list[Warning] = field(default_factory=list)

    @classmethod
    def from_result(cls, result: BuildResult) -> BuildOutput:
        """Summarize a finished build the way ``build`` and ``serve`` both report it."""
        return cls(
            pages=result.page_count,
            static_files=result.static_file_count,
            duration_ms=round(result.duration_seconds * 1000),
            output_dir=result.output_dir,
            warnings=[Warning(message=message) for message in result.warnings],
        )

    @property
    def exit_code(self) -> int:
        return EXIT_ERROR if self.errors else EXIT_SUCCESS

    def to_dict(self) -> dict[str, object]:
        return {
            "status": "error" if self.errors else "success",
            "pages": self.pages,
            "static_files": self.static_files,
            "duration_ms": self.duration_ms,
            "errors": [error.to_dict() for error in self.errors],
            "warnings": [warning.to_dict() for warning in self.warnings],
            "output_dir": self.output_dir,
        }

    def to_text(self) -> str:
        return (
            f"Built {self.pages} pages ({self.static_files} static files) into {self.output_dir}"
        )


@dataclass(slots=True)
class DryRunOutput:
    """Result of ``bartleby build --dry-run`` (spec.md dry-run JSON output)."""

    added: list[str]
    modified: list[str]
    unchanged: int
    deleted: list[str]

    @property
    def exit_code(self) -> int:
        return EXIT_SUCCESS

    def to_dict(self) -> dict[str, object]:
        return {
            "status": "dry_run",
            "added": self.added,
            "modified": self.modified,
            "unchanged": self.unchanged,
            "deleted": self.deleted,
        }

    def to_text(self) -> str:
        lines = [
            f"dry run: {len(self.added)} added, {len(self.modified)} modified, "
            f"{self.unchanged} unchanged, {len(self.deleted)} deleted"
        ]
        lines += [f"  + {path}" for path in self.added]
        lines += [f"  ~ {path}" for path in self.modified]
        lines += [f"  - {path}" for path in self.deleted]
        return "\n".join(lines)


@dataclass(slots=True)
class ValidateOutput:
    """Result of ``bartleby validate`` (spec.md ``bartleby validate`` JSON output).

    :ivar note: Which checks did not run because of the errors, or ``None`` when every check
        ran. JSON leaves the key out then.
    """

    valid: bool
    files_checked: int
    errors: list[ValidationError] = field(default_factory=list)
    warnings: list[ValidationError] = field(default_factory=list)
    note: str | None = None

    @property
    def exit_code(self) -> int:
        return EXIT_SUCCESS if self.valid else EXIT_ERROR

    def to_dict(self) -> dict[str, object]:
        payload: dict[str, object] = {
            "valid": self.valid,
            "errors": [error.to_dict() for error in self.errors],
            "warnings": [warning.to_dict() for warning in self.warnings],
            "files_checked": self.files_checked,
        }
        if self.note is not None:
            payload["note"] = self.note
        return payload

    def to_text(self) -> str:
        if self.valid:
            return f"validation passed ({self.files_checked} files checked)"
        lines = [f"validation failed ({self.files_checked} files checked)"]
        lines += [finding.to_text() for finding in self.errors + self.warnings]
        if self.note is not None:
            lines.append(f"note: {self.note}")
        return "\n".join(lines)


@dataclass(slots=True)
class NewSiteOutput:
    """Result of ``bartleby new site`` (spec.md JSON output).

    :ivar path: The new project directory, with a trailing slash.
    :ivar config: The path of the written ``bartleby.yml``.
    :ivar created: The top-level entries the scaffold wrote, directories with a trailing slash.
    :ivar next_command: The shell command that serves the new site, from the directory the
        author typed.
    :ivar blog: ``True`` when ``--blog`` added the blog content type.
    :ivar full_config: ``True`` when ``--full-config`` wrote the complete annotated config.
    """

    path: str
    config: str
    created: list[str]
    next_command: str
    blog: bool = False
    full_config: bool = False

    @property
    def exit_code(self) -> int:
        return EXIT_SUCCESS

    def to_dict(self) -> dict[str, object]:
        return {
            "path": self.path,
            "config": self.config,
            "created": self.created,
            "next_command": self.next_command,
            "blog": self.blog,
            "full_config": self.full_config,
        }

    def to_text(self) -> str:
        notes = {}
        if self.full_config:
            notes["bartleby.yml"] = "every option, from --full-config"
        if self.blog:
            notes["content/"] = "with a blog in content/blog/"
        lines = [f"Created site at {self.path}"]
        for entry in self.created:
            note = f" ({notes[entry]})" if entry in notes else ""
            lines.append(f"  {entry}{note}")
        lines.append(f"Next: {self.next_command}")
        return "\n".join(lines)


STOP_HINT = "Press Ctrl+C to stop"


@dataclass(slots=True)
class ServeStartOutput:
    """What ``bartleby serve`` prints once it is listening.

    :ivar url: The address the server is bound to, with the real port.
    :ivar build: The initial build's summary, shown in the build command's own words.
    """

    url: str
    build: BuildOutput

    @property
    def exit_code(self) -> int:
        return EXIT_SUCCESS

    def to_dict(self) -> dict[str, object]:
        return {
            "type": "ready",
            "url": self.url,
            "pages": self.build.pages,
            "static_files": self.build.static_files,
            "output_dir": self.build.output_dir,
            "stop_hint": STOP_HINT,
        }

    def to_text(self) -> str:
        return "\n".join([self.build.to_text(), f"Serving at {self.url}", STOP_HINT])


@dataclass(slots=True)
class NewPostOutput:
    """Result of ``bartleby new post``: the created content file path."""

    path: str

    @property
    def exit_code(self) -> int:
        return EXIT_SUCCESS

    def to_dict(self) -> dict[str, object]:
        return {"path": self.path}

    def to_text(self) -> str:
        return f"Created post {self.path}"


@dataclass(slots=True)
class NewPageOutput:
    """Result of ``bartleby new page``: the page file and what happened to its nav entry.

    ``created`` is false when the page already existed with the same title and was left
    alone. ``nav_status`` is ``appended`` when the entry was added to ``nav``, ``present``
    when ``nav`` already linked the page, and ``automatic`` when the site has no explicit
    ``nav``, so the navigation is built from the content tree and the file was not touched.
    """

    path: str
    created: bool
    config: str
    nav_title: str
    nav_target: str
    nav_status: str

    @property
    def exit_code(self) -> int:
        return EXIT_SUCCESS

    def to_dict(self) -> dict[str, object]:
        return {
            "status": "success",
            "path": self.path,
            "created": self.created,
            "config": self.config,
            "nav": {"title": self.nav_title, "target": self.nav_target, "status": self.nav_status},
        }

    def to_text(self) -> str:
        if self.created:
            page_line = f"Created page {self.path}"
        else:
            page_line = f"Page {self.path} already exists; left unchanged"
        entry = f"'{self.nav_title}: {self.nav_target}'"
        nav_lines = {
            "appended": f"Added nav entry {entry} to {self.config}",
            "present": f"nav in {self.config} already links {self.nav_target}; left unchanged",
            "automatic": f"{self.config} has no nav list, so the page joins the automatic nav",
        }
        return "\n".join([page_line, nav_lines[self.nav_status]])


@dataclass(slots=True)
class RawOutput:
    """A pre-serialised text payload (e.g. export output) emitted as-is.

    Export already produces its own JSONL/JSON/CSV string, so the output layer
    passes it through unchanged in both text and JSON modes rather than wrapping
    it in another JSON object.
    """

    text: str

    @property
    def exit_code(self) -> int:
        return EXIT_SUCCESS

    def to_dict(self) -> dict[str, object]:  # pragma: no cover - render() bypasses this
        return {"output": self.text}

    def to_text(self) -> str:
        return self.text


@dataclass(slots=True)
class GenerateSkillOutput:
    """Result of ``bartleby generate-skill`` (spec.md generate-skill JSON output)."""

    skills_generated: list[dict[str, object]]
    output_dir: str

    @property
    def exit_code(self) -> int:
        return EXIT_SUCCESS

    def to_dict(self) -> dict[str, object]:
        return {
            "skills_generated": self.skills_generated,
            "output_dir": self.output_dir,
        }

    def to_text(self) -> str:
        lines = [f"Generated {len(self.skills_generated)} skills into {self.output_dir}"]
        lines += [f"  {entry['path']}" for entry in self.skills_generated]
        return "\n".join(lines)


@dataclass(slots=True)
class ErrorOutput:
    """A failure rendered to stderr (text) or stdout (json) per the error contract.

    :ivar usage: When ``True``, the failure is a usage error and exits 2.
    :ivar errors: Every page error of a failed build, the first included, or ``None`` for
        any other failure. JSON leaves the key out then.
    """

    message: str
    code: str
    file: str | None = None
    usage: bool = False
    errors: list[PageError] | None = None

    @property
    def exit_code(self) -> int:
        return EXIT_USAGE if self.usage else EXIT_ERROR

    def to_dict(self) -> dict[str, object]:
        payload: dict[str, object] = {"error": self.message, "code": self.code}
        if self.file is not None:
            payload["file"] = self.file
        if self.errors is not None:
            payload["errors"] = [
                {"file": error.file_path, "message": error.message} for error in self.errors
            ]
        return payload

    def to_text(self) -> str:
        location = f" {self.file}:" if self.file is not None else ""
        return f"error [{self.code}]{location} {self.message}"


@dataclass(slots=True)
class RenderOutput:
    """Result of ``bartleby render <path>`` (spec.md single-page render output).

    Exactly one of ``html`` or ``markdown`` is populated depending on the
    ``--format`` requested; ``metadata`` mode populates neither. Fields that do
    not apply to the chosen format are omitted from the JSON contract.
    """

    path: str
    url: str
    metadata: dict[str, object]
    word_count: int
    read_time_minutes: int
    warnings: list[Warning] = field(default_factory=list)
    html: str | None = None
    markdown: str | None = None

    @property
    def exit_code(self) -> int:
        return EXIT_SUCCESS

    def to_dict(self) -> dict[str, object]:
        payload: dict[str, object] = {
            "path": self.path,
            "url": self.url,
            "metadata": self.metadata,
            "word_count": self.word_count,
            "read_time_minutes": self.read_time_minutes,
            "warnings": [warning.to_dict() for warning in self.warnings],
        }
        if self.html is not None:
            payload["html"] = self.html
        if self.markdown is not None:
            payload["markdown"] = self.markdown
        return payload

    def to_text(self) -> str:
        if self.html is not None:
            return self.html
        if self.markdown is not None:
            return self.markdown
        lines = [self.path]
        lines += [
            f"{key}: {_metadata_text(value)}" for key, value in sorted(self.metadata.items())
        ]
        return "\n".join(lines)


def _metadata_text(value: object) -> str:
    """Show one front matter value: a list joined with commas, a mapping as compact JSON."""
    if isinstance(value, list):
        return ", ".join(format_config_value(item) for item in value)
    if isinstance(value, dict):
        return json.dumps(value, separators=(",", ":"), sort_keys=True, default=str)
    return format_config_value(value)


@dataclass(slots=True)
class LintOutput:
    """Result of ``bartleby lint`` (spec.md lint JSON output)."""

    issues: list[dict[str, object]]
    errors: int
    warnings: int
    info: int

    @property
    def exit_code(self) -> int:
        return EXIT_ERROR if self.errors else EXIT_SUCCESS

    def to_dict(self) -> dict[str, object]:
        return {
            "issues": self.issues,
            "summary": {"errors": self.errors, "warnings": self.warnings, "info": self.info},
        }

    def to_text(self) -> str:
        if not self.issues:
            return "lint: no issues"
        lines = [_issue_line(issue) for issue in self.issues]
        lines.append(f"{self.errors} error(s), {self.warnings} warning(s), {self.info} info")
        return "\n".join(lines)


def _issue_line(issue: dict[str, object]) -> str:
    """One finding as ``severity [rule] file:line: message (fix: hint)``; absent parts drop."""
    location = f"{issue['file']}:{issue['line']}" if issue.get("line") else str(issue["file"])
    line = f"{issue['severity']} [{issue['rule']}] {location}: {issue['message']}"
    hint = issue.get("hint")
    return f"{line} (fix: {hint})" if hint else line


@dataclass(slots=True)
class LintRulesOutput:
    """Result of ``bartleby lint --list-rules``: every rule with its severity and fix."""

    rules: list[dict[str, str]]

    @property
    def exit_code(self) -> int:
        return EXIT_SUCCESS

    def to_dict(self) -> dict[str, object]:
        return {"rules": self.rules}

    def to_text(self) -> str:
        width = max(len(rule["id"]) for rule in self.rules)
        return "\n".join(
            f"{rule['id']:<{width}}  {rule['severity']:<7}  {rule['description']}"
            f" (fix: {rule['hint']})"
            for rule in self.rules
        )


def format_config_value(value: object) -> str:
    """Show a config value as ``config get`` prints it: strings bare, anything else as JSON.

    A value JSON cannot encode, such as a date from the YAML parser, prints as its ``str``.
    """
    return value if isinstance(value, str) else json.dumps(value, default=str)


@dataclass(slots=True)
class ConfigValue:
    """One resolved config value and where it came from."""

    path: str
    value: object
    source: str

    def to_dict(self) -> dict[str, object]:
        return {"path": self.path, "value": self.value, "source": self.source}


@dataclass(slots=True)
class ConfigShowOutput:
    """Result of ``bartleby config show``: every resolved value with its source."""

    values: list[ConfigValue]

    @property
    def exit_code(self) -> int:
        return EXIT_SUCCESS

    def to_dict(self) -> dict[str, object]:
        return {"status": "success", "values": [entry.to_dict() for entry in self.values]}

    def to_text(self) -> str:
        width = max((len(entry.path) for entry in self.values), default=0)
        return "\n".join(
            f"{entry.path:<{width}} = {json.dumps(entry.value, default=str)}  ({entry.source})"
            for entry in self.values
        )


@dataclass(slots=True)
class ConfigGetOutput:
    """Result of ``bartleby config get KEY``: one resolved value."""

    key: str
    value: object
    source: str

    @property
    def exit_code(self) -> int:
        return EXIT_SUCCESS

    def to_dict(self) -> dict[str, object]:
        return {"status": "success", "key": self.key, "value": self.value, "source": self.source}

    def to_text(self) -> str:
        return format_config_value(self.value)


@dataclass(slots=True)
class ContentTypeToggleOutput:
    """Result of ``bartleby enable SHAPE NAME`` and ``bartleby disable NAME``.

    ``action`` is ``enable`` or ``disable``. ``shape`` is the shape ``enable`` wrote and
    ``None`` for ``disable``, which takes none. ``enabled`` is the state the type is left
    in. ``changed`` is false when the config already held that state, so the file was
    not rewritten. ``reenabled`` is true when ``enable`` flipped an existing disabled type on.
    """

    action: str
    shape: str | None
    name: str
    enabled: bool
    file: str
    changed: bool
    reenabled: bool = False

    @property
    def exit_code(self) -> int:
        return EXIT_SUCCESS

    def to_dict(self) -> dict[str, object]:
        payload: dict[str, object] = {
            "status": "success",
            "action": self.action,
            "name": self.name,
            "enabled": self.enabled,
            "file": self.file,
            "changed": self.changed,
        }
        if self.shape is not None:
            payload["shape"] = self.shape
        return payload

    def to_text(self) -> str:
        if self.action == "enable":
            if self.reenabled:
                return f"Re-enabled content type {self.name!r} in {self.file}"
            if self.changed:
                return f"Added {self.shape} content type {self.name!r} to {self.file}"
            return f"Content type {self.name!r} is already in {self.file}; left unchanged"
        if self.changed:
            return f"Disabled content type {self.name!r} in {self.file}"
        return f"Content type {self.name!r} is already disabled in {self.file}"


@dataclass(slots=True)
class ConfigSetOutput:
    """Result of ``bartleby config set KEY VALUE``.

    ``changed`` is false when the file already held the value, so it was not rewritten.
    """

    key: str
    value: object
    file: str
    changed: bool

    @property
    def exit_code(self) -> int:
        return EXIT_SUCCESS

    def to_dict(self) -> dict[str, object]:
        return {
            "status": "success",
            "key": self.key,
            "value": self.value,
            "file": self.file,
            "changed": self.changed,
        }

    def to_text(self) -> str:
        shown = format_config_value(self.value)
        if self.changed:
            return f"Set {self.key} to {shown} in {self.file}"
        return f"{self.key} is already {shown} in {self.file}"


@dataclass(slots=True)
class ConfigSchemaOutput:
    """Result of ``bartleby config schema``: every accepted key from the config schema."""

    fields: list[ConfigField]

    @property
    def exit_code(self) -> int:
        return EXIT_SUCCESS

    def to_dict(self) -> dict[str, object]:
        return {
            "status": "success",
            "fields": [
                {
                    "path": entry.path,
                    "type": entry.type_name,
                    "default": entry.default,
                    "choices": list(entry.choices) if entry.choices is not None else None,
                    "repeatable": entry.repeatable,
                    "required": entry.required,
                    "description": entry.description,
                }
                for entry in self.fields
            ],
        }

    def to_text(self) -> str:
        lines: list[str] = []
        for entry in self.fields:
            detail = [entry.type_name]
            if entry.required:
                detail.append("required")
            elif entry.default is not None:
                detail.append(f"default {json.dumps(entry.default)}")
            if entry.choices:
                detail.append(f"one of {', '.join(entry.choices)}")
            lines.append(f"{entry.path} ({'; '.join(detail)}): {entry.description}")
        return "\n".join(lines)


def render(result: Result, fmt: str) -> str:
    """Serialize ``result`` to ``"json"`` or ``"text"``.

    One code path drives both formats: every result type supplies ``to_dict``
    (the stable JSON contract) and ``to_text`` (the human form). JSON is emitted
    with sorted keys so output is byte-stable for diffing and golden tests.

    :param result: The command result to render.
    :param fmt: Either ``"json"`` or ``"text"``.
    :returns: The serialized string (no trailing newline).
    """
    # Export already produces its own structured payload (JSONL/JSON/CSV chosen
    # via --format), so it is emitted verbatim regardless of --output.
    if isinstance(result, RawOutput):
        return result.text
    if fmt == "json":
        return json.dumps(result.to_dict(), sort_keys=True, default=str)
    return result.to_text()
