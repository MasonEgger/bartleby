# ABOUTME: URL generation for pages based on content type config and front matter.
# Supports path-based defaults, url_format placeholders, and per-page overrides.

from __future__ import annotations

import posixpath
import string
from pathlib import PurePath
from typing import TYPE_CHECKING

from slugify import slugify as _raw_slugify

from bartleby.content import ContentError
from bartleby.errors import format_error
from bartleby.metadata import validate_standard_fields

if TYPE_CHECKING:
    from collections.abc import Callable

    from bartleby.config import BartlebyConfig, ContentTypeConfig
    from bartleby.content import Page


_SLUG_REPLACEMENTS: list[list[str]] = [["&", " and "]]


class URLGenerationError(Exception):
    """Raised by :func:`generate_all_urls` when one or more pages cannot be given a URL.

    :ivar errors: The :class:`ContentError` for each such page, keyed by its source path.
    """

    def __init__(self, errors: dict[str, ContentError]) -> None:
        super().__init__("; ".join(f"{path}: {error}" for path, error in errors.items()))
        self.errors = errors


def absolute_url(site_url: str, path: str) -> str:
    """Join the site URL and a path with exactly one ``/`` between them.

    :param site_url: The configured ``site.url``, with or without a trailing slash.
    :param path: A root-relative path or output URL, with or without a leading slash.
    :returns: The absolute URL.
    """
    return site_url.rstrip("/") + "/" + path.lstrip("/")


def slugify(text: str) -> str:
    """Bartleby's URL slug helper: python-slugify with ``&`` mapped to ``and``."""
    return _raw_slugify(text, replacements=_SLUG_REPLACEMENTS)


def generate_url(page: Page, content_type: ContentTypeConfig | None) -> str:
    """Generate the output URL for ``page``.

    :param page: The page being placed.
    :param content_type: The page's content type config, or ``None`` for
        pages that do not belong to one.
    :returns: A URL string starting with ``/`` and ending with ``/``.
    :raises ContentError: When ``url_format`` references ``{date}`` but the
        page has no date, or one that is not a date.
    """
    if page.url_override is not None:
        return normalise_url(page.url_override)

    if content_type is None:
        return normalise_url(_path_to_url(page))

    url_base = page.url_base_override or content_type.url_base
    url_format = content_type.url_format

    if url_format is not None:
        formatted = _format_url(url_format, page, content_type)
        prefix = url_base.strip("/") if url_base is not None else ""
        joined = f"{prefix}/{formatted.strip('/')}" if prefix else formatted.strip("/")
        return normalise_url(joined)

    if url_base is not None:
        return normalise_url(f"{url_base.strip('/')}/{_slug_for(page, content_type)}")

    return normalise_url(_path_to_url(page))


def generate_all_urls(pages: list[Page], config: BartlebyConfig) -> None:
    """Populate ``page.output_url`` for every page in ``pages``.

    :param pages: Pages discovered by content discovery.
    :param config: Parsed Bartleby config (used to look up content type
        configs by ``page.content_type_name``).
    :raises URLGenerationError: When any page has no URL, after every page was tried.
    """
    errors: dict[str, ContentError] = {}
    for page in pages:
        content_type = (
            config.content_types.get(page.content_type_name) if page.content_type_name else None
        )
        try:
            page.output_url = generate_url(page, content_type)
        except ContentError as exc:
            errors[str(page.source_path)] = exc
    if errors:
        raise URLGenerationError(errors)


def _format_url(format_str: str, page: Page, content_type: ContentTypeConfig) -> str:
    """Render ``url_format``, filling each placeholder through :data:`URL_PLACEHOLDERS`."""
    parts: list[str] = []
    for literal, field_name, spec, _conversion in string.Formatter().parse(format_str):
        parts.append(literal)
        if field_name is not None:
            parts.append(URL_PLACEHOLDERS[field_name](page, content_type, spec))
    return "".join(parts)


def _format_date(page: Page, _content_type: ContentTypeConfig, spec: str | None) -> str:
    """Format the page's date with ``spec`` (defaults to ISO ``%Y-%m-%d``)."""
    for error in validate_standard_fields(page):
        if error.field == "date":
            raise ContentError(error.message, source_path=error.file_path)
    if page.date is None:
        url_format_key = f"`content_types.{page.content_type_name}.url_format`"
        raise ContentError(
            format_error(
                f"{url_format_key} uses `{{date}}`, but this page has no date",
                hint=(
                    "add a `date` to the page's front matter, "
                    f"or remove `{{date}}` from {url_format_key}"
                ),
            ),
            source_path=str(page.source_path),
        )
    return page.date.strftime(spec or "%Y-%m-%d")


def _first_category_slug(page: Page) -> str:
    """The slug of the page's first category, or an empty string when it has none."""
    values = page.taxonomy_values.get("categories", [])
    return slugify(values[0]) if values else ""


def _slug_for(page: Page, content_type: ContentTypeConfig) -> str:
    """The page's URL slug: the front matter ``slug``, else the name of its file.

    A page bundle (an ``index.md`` in a directory below the content type's ``path``) is named
    by its directory. An ``index.md`` directly in ``path`` is not a bundle and keeps the slug
    ``index``.
    """
    if page.slug_override:
        return slugify(page.slug_override)
    source = page.source_path
    if source.stem == "index" and source.parent != PurePath(content_type.path):
        return slugify(source.parent.name)
    return slugify(source.stem)


URL_PLACEHOLDERS: dict[str, Callable[[Page, ContentTypeConfig, str | None], str]] = {
    "slug": lambda page, content_type, _spec: _slug_for(page, content_type),
    "title": lambda page, _content_type, _spec: slugify(page.title),
    "date": _format_date,
    "categories": lambda page, _content_type, _spec: _first_category_slug(page),
}
"""Every ``url_format`` placeholder, mapped to the function that fills it for a page.

The function also gets the page's content type, which ``slug`` reads, and the text after the
placeholder's colon, which only ``date`` reads.
:func:`bartleby.config.load_config` refuses a ``url_format`` that names anything else.
"""


def _path_to_url(page: Page) -> str:
    """Convert ``content/foo/bar.md`` into ``/foo/bar/`` (or ``/foo/`` for ``index.md``).

    A front matter ``slug`` replaces the last segment: the file's name, the directory name for
    an ``index.md``, and for the root ``index.md`` it is the whole path.
    """
    parts = list(page.source_path.parts)
    if parts[-1] == "index.md":
        parts = parts[:-1]
    else:
        parts[-1] = page.source_path.stem
    if page.slug_override:
        parts[-1:] = [slugify(page.slug_override)]
    return "/" + "/".join(parts) if parts else "/"


def normalise_url(url: str) -> str:
    """Give a root-relative URL its one spelling: ``/``-wrapped, no empty or dot segments.

    ``.`` and ``..`` resolve as a browser resolves them, and a ``..`` above the site root
    stops there, so no URL names a file outside the output directory.
    """
    resolved = posixpath.normpath("/" + url.strip().strip("/"))
    return "/" if resolved == "/" else f"{resolved}/"
