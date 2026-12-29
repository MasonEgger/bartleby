# ABOUTME: Content discovery, front matter parsing, and page data objects.
# Walks content/ and produces Page and ColocatedAsset objects for the build pipeline.

from __future__ import annotations

import datetime
import fnmatch
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

import yaml

from bartleby.errors import VALUE_ERRORS, describe_value_error, format_error

if TYPE_CHECKING:
    from bartleby.authors import Author
    from bartleby.config import BartlebyConfig


FRONT_MATTER_DELIMITER = "---"

PageMetadataValue = str | int | bool | list[str] | datetime.date | object


class ContentError(Exception):
    """Raised when a content file's front matter is malformed or the file is not UTF-8.

    Message contract: ``<problem> (fix: <hint>)``. The file travels in
    :attr:`source_path`, and the CLI prints it ahead of the message.

    :ivar source_path: The offending file path, when known.
    """

    def __init__(self, message: str, source_path: str | None = None) -> None:
        super().__init__(message)
        self.source_path = source_path


@dataclass(slots=True)
class TermLink:
    """One taxonomy value on a page, with the URL of its term page when one exists."""

    term: str
    url: str | None


@dataclass(slots=True)
class Page:
    """A single content page discovered under ``content/``.

    Fields set during discovery describe the source; fields set later in the
    pipeline (``output_url``, ``rendered_content``, ``excerpt``, ``excerpt_html``, ``readtime``)
    default to empty values and are populated by subsequent build steps.
    """

    source_path: Path
    abs_source_path: Path
    title: str
    description: str | None = None
    date: datetime.date | None = None
    draft: bool = False
    hidden: bool = False
    template_override: str | None = None
    url_override: str | None = None
    url_base_override: str | None = None
    slug_override: str | None = None
    author_keys: list[str] = field(default_factory=list)
    taxonomy_values: dict[str, list[str]] = field(default_factory=dict)
    custom_metadata: dict[str, PageMetadataValue] = field(default_factory=dict)
    #: Standard fields whose front matter value could not be used, with the value as YAML
    #: read it. The field itself keeps its default, and metadata validation reports each one.
    rejected_fields: dict[str, object] = field(default_factory=dict)
    raw_content: str = ""
    content_type_name: str | None = None
    output_url: str = ""
    rendered_content: str = ""
    #: The excerpt as plain text, for feeds, ``llms.txt``, and other machine readers.
    excerpt: str = ""
    #: The excerpt rendered to HTML, for listing pages.
    excerpt_html: str = ""
    readtime: int | None = None
    previous: Page | None = None
    next: Page | None = None
    # Populated at template-context build time: author_keys resolved to Author
    # objects (unknown keys fall back to the bare key string), and the table of
    # contents extracted during markdown rendering.
    authors: list[Author | str] = field(default_factory=list)
    toc: list[Any] = field(default_factory=list)
    #: Taxonomy name to the page's terms as links, filled at template-context build time.
    taxonomy_links: dict[str, list[TermLink]] = field(default_factory=dict)
    #: Per-page bundled-asset usage flags (``uses_math`` and the flags later steps add),
    #: computed from the rendered body so a theme template loads an asset only where used.
    asset_usage: dict[str, bool] = field(default_factory=dict)

    @property
    def content(self) -> str:
        """Template-facing alias for :attr:`rendered_content`."""
        return self.rendered_content

    @property
    def url(self) -> str:
        """Template-facing alias for :attr:`output_url`."""
        return self.output_url

    @property
    def generated(self) -> bool:
        """Whether the build synthesized this page (listing or taxonomy) rather than read it."""
        return self.source_path.parts[:1] == ("__generated__",)

    @property
    def taxonomies(self) -> dict[str, list[str]]:
        """Template-facing alias for :attr:`taxonomy_values`."""
        return self.taxonomy_values


def front_matter_lines(page: Page) -> int:
    """How many lines of the page's file sit above its body.

    Adding this to a 1-based line of ``page.raw_content`` gives the file's line, so a lint
    finding or a render warning can point at the line an author opens.

    :param page: A page read from a file.
    :returns: The front matter's line count, delimiters included; 0 when the page has no
        body, its file is gone, or the file no longer ends with the body read at discovery.
    """
    if page.raw_content and page.abs_source_path.is_file():
        text = page.abs_source_path.read_text(encoding="utf-8")
        if text.endswith(page.raw_content):
            return text[: len(text) - len(page.raw_content)].count("\n")
    return 0


def source_line(page: Page, *needles: str | re.Pattern[str]) -> int | None:
    """The file line where the body first holds a needle.

    :param page: A page read from a file.
    :param needles: What to look for, the most telling first: a text within one line (an
        empty one is skipped), or a pattern, whose match may span lines.
    :returns: The 1-based line where the first needle the body holds ends, counted from the
        top of the file, or ``None`` when it holds none of them.
    """
    body = page.raw_content
    for needle in needles:
        if isinstance(needle, str):
            if not needle or "\n" in needle:
                continue
            pattern = re.compile(re.escape(needle))
        else:
            pattern = needle
        if match := pattern.search(body):
            return body.count("\n", 0, match.end()) + 1 + front_matter_lines(page)
    return None


def front_matter_key_line(page: Page, key: str) -> int | None:
    """The file line of a top-level front matter key.

    :param page: A page whose front matter discovery already read.
    :param key: The key's name.
    :returns: The key's 1-based line, or ``None`` when the front matter does not set it.
    """
    block, _body = _split_front_matter(page.abs_source_path.read_text(encoding="utf-8"))
    root = yaml.compose(block or "", Loader=_FrontMatterLoader)
    if not isinstance(root, yaml.MappingNode):
        return None
    # The block starts at the newline that ends the opening delimiter, so its line 0 is the
    # file's line 1. YAML keeps the last value of a repeated key.
    return next(
        (
            key_node.start_mark.line + 1
            for key_node, _value_node in reversed(root.value)
            if key_node.value == key
        ),
        None,
    )


@dataclass(slots=True)
class ColocatedAsset:
    """A non-markdown file living next to content; copied as-is at build time.

    :ivar associated_page_source: The listing intro beside the file, when there is one. The
        intro is not a page, so nothing else ties the file to the listing that shows it.
    """

    source_path: Path
    abs_source_path: Path
    associated_page_source: Path | None = None


# Front matter fields handled by their own dataclass attributes, each with a
# one-line meaning (the generated write skill renders these). Anything else in
# the YAML block is treated as a taxonomy value (if it matches a configured
# taxonomy name) or custom metadata.
STANDARD_FRONT_MATTER_FIELDS: dict[str, str] = {
    "title": "page title; defaults to the filename without its extension",
    "description": "meta description, Open Graph description, and Twitter card text",
    "date": "publication date; drives feeds, taxonomy sort order, and JSON-LD datePublished",
    "draft": "when true, builds skip the page unless --include-drafts is passed",
    "hidden": "when true, the page is built at its URL and left off every list",
    "template": "template to render this page with",
    "url": "replaces the generated URL with a custom path",
    "url_base": "replaces only the URL base prefix; url_format still applies",
    "authors": "author ids from the authors list",
    "slug": "the last segment of the page's URL; also fills {slug} in url_format",
}


class _FrontMatterLoader(yaml.SafeLoader):
    """A SafeLoader that reads a date no calendar holds, such as ``2026-02-30``, as its text."""


def _construct_timestamp(loader: _FrontMatterLoader, node: yaml.ScalarNode) -> object:
    """Build the date or datetime, or keep the text so metadata validation can report it."""
    try:
        return loader.construct_yaml_timestamp(node)
    except ValueError:
        return loader.construct_scalar(node)


_FrontMatterLoader.add_constructor("tag:yaml.org,2002:timestamp", _construct_timestamp)


def _split_front_matter(text: str) -> tuple[str | None, str]:
    """Split a document into its front matter's YAML text and its body.

    :returns: ``(block, body)``. ``block`` starts with the newline that ends the opening
        delimiter, and is ``None`` when the document has no front matter.
    """
    # The opening delimiter must be a line on its own: `---` followed by a
    # newline. A run like `---draft---` is body text (a horizontal rule or
    # emphasis), not an unterminated front matter block (Design 1).
    opening_marker = f"{FRONT_MATTER_DELIMITER}\n"
    if not text.startswith(opening_marker):
        return None, text

    after_opening = text[len(FRONT_MATTER_DELIMITER) :]
    closing_marker = f"\n{FRONT_MATTER_DELIMITER}"
    closing = after_opening.find(closing_marker)
    if closing == -1:
        # First line was `---` but no closing delimiter; treat as no front matter.
        return None, text

    body = after_opening[closing + len(closing_marker) :]
    return after_opening[:closing], body.removeprefix("\n")


def parse_front_matter(text: str) -> tuple[dict[str, Any], str]:
    """Split a markdown document into (front matter dict, body).

    :param text: Full text of a markdown file.
    :returns: A ``(metadata, body)`` tuple. When no front matter is present the
        metadata dict is empty and the body is the input text unchanged.
    :raises ContentError: When the front matter block parses to a non-mapping
        YAML value (e.g. a scalar or list), which is almost always an authoring
        mistake.
    """
    front_matter_block, body = _split_front_matter(text)
    if front_matter_block is None or not front_matter_block.strip():
        return {}, body

    try:
        parsed: Any = yaml.load(front_matter_block, Loader=_FrontMatterLoader)
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        where = f" at front matter line {mark.line + 1}" if mark is not None else ""
        raise ContentError(
            format_error(
                f"invalid YAML{where}",
                hint="fix the syntax (check indentation, quotes, and brackets)",
            )
        ) from exc
    except VALUE_ERRORS as exc:
        problem, hint = describe_value_error(exc)
        raise ContentError(format_error(problem, hint=hint)) from exc
    if parsed is None:
        return {}, body
    if not isinstance(parsed, dict):
        raise ContentError(
            format_error(
                f"front matter must be a YAML mapping, got {type(parsed).__name__}",
                hint="write `key: value` lines between the two `---` markers",
            )
        )
    return parsed, body


def read_page_file(path: Path, relative: Path) -> tuple[dict[str, Any], str]:
    """Read one Markdown file and split it into front matter and body.

    :param path: The file to read.
    :param relative: The file's path under ``content/``, named in an error.
    :raises ContentError: When the file is not UTF-8 or its front matter is malformed.
    """
    try:
        return parse_front_matter(path.read_text(encoding="utf-8"))
    except UnicodeDecodeError as exc:
        problem, hint = describe_value_error(exc)
        raise ContentError(
            format_error(problem, hint=hint), source_path=relative.as_posix()
        ) from exc
    except ContentError as exc:
        raise ContentError(str(exc), source_path=relative.as_posix()) from exc


def should_exclude(path_str: str, patterns: list[str]) -> bool:
    """Return ``True`` when ``path_str`` matches any gitignore-style pattern.

    :param path_str: Path relative to ``content/``, using forward slashes.
    :param patterns: Patterns from ``BartlebyConfig.exclude_patterns``.
    """
    normalised = path_str.replace("\\", "/")
    parts = normalised.split("/")
    return any(_pattern_matches(normalised, parts, pattern) for pattern in patterns)


def _pattern_matches(path: str, parts: list[str], pattern: str) -> bool:
    """Match ``path`` against one gitignore-style ``pattern``."""
    if pattern.endswith("/**"):
        prefix = pattern[: -len("/**")]
        return path == prefix or path.startswith(prefix + "/")
    if "/" not in pattern:
        return any(fnmatch.fnmatchcase(part, pattern) for part in parts)
    return fnmatch.fnmatchcase(path, pattern)


def listing_intro_source(content_type_name: str) -> Path:
    """The path under ``content/`` of the file that holds a content type's listing intro.

    For an enabled content type the file is only an intro, shown on the generated listing at
    ``/<name>/``. It is never a page of its own.
    """
    return Path(content_type_name) / "index.md"


def discover_content(
    config: BartlebyConfig, content_dir: Path
) -> tuple[list[Page], list[ColocatedAsset]]:
    """Walk ``content_dir`` and produce Page and ColocatedAsset objects.

    :param config: Parsed Bartleby config (used for content type paths,
        taxonomies, and exclude patterns).
    :param content_dir: The site's ``content/`` directory.
    :returns: ``(pages, assets)``: every discovered markdown file becomes a
        :class:`Page`, except a listing intro (:func:`listing_intro_source`); every other
        file becomes a :class:`ColocatedAsset`.
    """
    pages: list[Page] = []
    assets: list[ColocatedAsset] = []
    taxonomy_names = set(config.taxonomies.keys())

    # A disabled content type contributes no pages or assets: its whole path is excluded.
    excluded = [
        *config.exclude_patterns,
        *(
            f"{content_type.path.rstrip('/')}/**"
            for content_type in config.content_types.values()
            if not content_type.enabled
        ),
    ]

    intro_sources = {listing_intro_source(name) for name in config.enabled_content_types()}

    for abs_path in sorted(content_dir.rglob("*")):
        if not abs_path.is_file():
            continue
        relative = abs_path.relative_to(content_dir)
        rel_posix = relative.as_posix()
        if should_exclude(rel_posix, excluded) or relative in intro_sources:
            continue

        if abs_path.suffix == ".md":
            pages.append(
                _build_page(
                    abs_path=abs_path,
                    relative=relative,
                    config=config,
                    taxonomy_names=taxonomy_names,
                )
            )
        else:
            beside = relative.parent / "index.md"
            is_beside_intro = beside in intro_sources and (content_dir / beside).is_file()
            assets.append(
                ColocatedAsset(
                    source_path=relative,
                    abs_source_path=abs_path,
                    associated_page_source=beside if is_beside_intro else None,
                )
            )

    return pages, assets


def _build_page(
    *,
    abs_path: Path,
    relative: Path,
    config: BartlebyConfig,
    taxonomy_names: set[str],
) -> Page:
    """Parse one markdown file into a :class:`Page` with front matter applied."""
    metadata, body = read_page_file(abs_path, relative)

    content_type_name = _content_type_for(relative.as_posix(), config)
    title = str(metadata.get("title", abs_path.stem))
    taxonomy_values, custom_metadata = _split_metadata(metadata, taxonomy_names)

    # A null reads as an absent key; any other value the field cannot hold is kept for
    # metadata validation to report.
    raw_date = metadata.get("date")
    date = _coerce_date(raw_date)
    rejected_fields: dict[str, object] = {}
    if raw_date is not None and date is None:
        rejected_fields["date"] = raw_date
    draft = read_boolean_field(metadata, "draft", rejected_fields)
    hidden = read_boolean_field(metadata, "hidden", rejected_fields)

    return Page(
        source_path=relative,
        abs_source_path=abs_path,
        title=title,
        description=_optional_str(metadata.get("description")),
        date=date,
        draft=draft,
        hidden=hidden,
        template_override=_optional_str(metadata.get("template")),
        url_override=_optional_str(metadata.get("url")),
        url_base_override=_optional_str(metadata.get("url_base")),
        slug_override=_optional_str(metadata.get("slug")),
        author_keys=_coerce_str_list(metadata.get("authors")),
        taxonomy_values=taxonomy_values,
        custom_metadata=custom_metadata,
        rejected_fields=rejected_fields,
        raw_content=body,
        content_type_name=content_type_name,
    )


def read_boolean_field(
    metadata: dict[str, Any], name: str, rejected_fields: dict[str, object]
) -> bool:
    """Read a boolean flag: true only for YAML ``true``; any other non-null value is rejected.

    :param metadata: A file's parsed front matter.
    :param name: The flag's key.
    :param rejected_fields: Receives the value under ``name`` when it is neither null nor a
        boolean, for :func:`bartleby.metadata.validate_standard_fields` to report.
    :returns: Whether the flag is set.
    """
    value = metadata.get(name)
    if value is not None and not isinstance(value, bool):
        rejected_fields[name] = value
    return value is True


def _content_type_for(rel_posix: str, config: BartlebyConfig) -> str | None:
    """Return the content type name whose ``path`` prefixes ``rel_posix``."""
    for type_name, content_type in config.content_types.items():
        prefix = content_type.path.rstrip("/") + "/"
        if rel_posix.startswith(prefix):
            return type_name
    return None


def _split_metadata(
    metadata: dict[str, Any], taxonomy_names: set[str]
) -> tuple[dict[str, list[str]], dict[str, PageMetadataValue]]:
    """Separate metadata into taxonomy values vs. custom field map."""
    taxonomy_values: dict[str, list[str]] = {}
    custom: dict[str, PageMetadataValue] = {}
    for key, value in metadata.items():
        if key in STANDARD_FRONT_MATTER_FIELDS:
            continue
        if key in taxonomy_names:
            taxonomy_values[key] = _coerce_str_list(value)
        else:
            coerced = _coerce_custom_metadata(value)
            if coerced is not None:
                # YAML reads a key like ``2026`` as an int; every key is text from here on.
                custom[str(key)] = coerced
    return taxonomy_values, custom


def _coerce_str_list(value: Any) -> list[str]:
    """Coerce a YAML value into ``list[str]``; missing/non-list values yield ``[]``."""
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item) for item in value]
    return [str(value)]


def _coerce_date(value: Any) -> datetime.date | None:
    """Coerce a YAML value into a :class:`datetime.date`, or ``None`` when it is not one."""
    if isinstance(value, datetime.datetime):
        return value.date()
    if isinstance(value, datetime.date):
        return value
    if isinstance(value, str):
        try:
            return datetime.date.fromisoformat(value)
        except ValueError:
            return None
    return None


def _coerce_custom_metadata(value: Any) -> PageMetadataValue | None:
    """Narrow an arbitrary YAML value into the :data:`PageMetadataValue` union.

    :returns: The value with list items and mapping keys as strings, or ``None`` for a
        null, which reads as an absent key at the top level and inside a mapping alike.
    """
    if value is None or isinstance(value, bool | int | float | str):
        return value
    if isinstance(value, datetime.datetime):
        return value.date()
    if isinstance(value, datetime.date):
        return value
    if isinstance(value, list):
        return [str(item) for item in value]
    if isinstance(value, set):
        # A YAML set has no order of its own; sorting keeps two builds identical.
        return sorted(str(item) for item in value)
    if isinstance(value, dict):
        coerced = {str(key): _coerce_custom_metadata(item) for key, item in value.items()}
        return {key: item for key, item in coerced.items() if item is not None}
    return str(value)


def _optional_str(value: Any) -> str | None:
    """Return ``str(value)`` when ``value`` is not ``None``, else ``None``."""
    return None if value is None else str(value)
