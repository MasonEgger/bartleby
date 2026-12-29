# ABOUTME: Content type listing page generation.
# Builds virtual Page objects for content type listings with optional intro content.

from __future__ import annotations

import logging
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import TYPE_CHECKING

from bartleby.content import (
    ContentError,
    Page,
    listing_intro_source,
    read_boolean_field,
    read_page_file,
)
from bartleby.content_query import select_listed, select_published
from bartleby.errors import format_error
from bartleby.markdown_pipeline import SnippetError, render_markdown
from bartleby.metadata import validate_standard_fields
from bartleby.pagination import paginate

if TYPE_CHECKING:
    import markdown
    from markwright import Diagnostic

    from bartleby.config import BartlebyConfig

_LOGGER = logging.getLogger("bartleby")

#: ``custom_metadata`` key carrying the listing page kind.
LISTING_KIND_KEY = "listing_kind"


class ListingKind(StrEnum):
    """The kind of generated listing page.

    Stored under :data:`LISTING_KIND_KEY` in a page's ``custom_metadata`` and
    read back by the build's template-type dispatch. ``StrEnum`` compares equal
    to its string value, so templates reading the raw string are unaffected.
    """

    CONTENT_TYPE = "content_type"


@dataclass(slots=True)
class ListingIntro:
    """The rendered intro file of one content type's listing.

    :ivar page: The file as a :class:`Page` with ``rendered_content`` set and the listing's
        URL as ``output_url``, so links to the file reach the listing and a finding in it can
        name its line. It is never written, listed, or indexed as a page.
    :ivar diagnostics: What markwright could not render in it.
    """

    page: Page
    diagnostics: list[Diagnostic]


def read_listing_intros(
    config: BartlebyConfig,
    content_dir: Path,
    renderer: markdown.Markdown,
    *,
    include_drafts: bool,
) -> dict[str, ListingIntro]:
    """Read and render the intro file of each enabled content type that has one.

    An intro with ``draft: true`` is left out unless drafts are included, and ``hidden``
    on an intro has no effect beyond one warning that names the file.

    :param config: Parsed Bartleby config.
    :param content_dir: The site's ``content/`` directory.
    :param renderer: The build's shared markdown renderer.
    :param include_drafts: Whether a draft intro is read too.
    :returns: The intros by content type name.
    :raises ContentError: When an intro file is not UTF-8, its front matter is malformed, its
        ``draft`` or ``hidden`` value is not a boolean, or it names a snippet that cannot be read.
    """
    intros: dict[str, ListingIntro] = {}
    for content_type_name in config.enabled_content_types():
        source = listing_intro_source(content_type_name)
        intro_path = content_dir / source
        if not intro_path.exists():
            continue
        metadata, body = read_page_file(intro_path, source)
        rejected_fields: dict[str, object] = {}
        hidden = read_boolean_field(metadata, "hidden", rejected_fields)
        page = Page(
            source_path=source,
            abs_source_path=intro_path,
            title=content_type_name.title(),
            draft=read_boolean_field(metadata, "draft", rejected_fields),
            raw_content=body,
            content_type_name=content_type_name,
            output_url=_listing_url(content_type_name),
            rejected_fields=rejected_fields,
        )
        if errors := validate_standard_fields(page):
            raise ContentError(errors[0].message, source_path=source.as_posix())
        if not (include_drafts or select_published([page])):
            continue
        if hidden:
            _LOGGER.warning(
                format_error(
                    "has no effect on a listing intro",
                    source=source.as_posix(),
                    key_path="hidden",
                    hint="remove `hidden` from the intro, "
                    "or set `draft: true` to leave it off the listing",
                )
            )
        try:
            rendered = render_markdown(body, renderer)
        except SnippetError as exc:
            raise ContentError(str(exc), source_path=source.as_posix()) from exc
        page.rendered_content = rendered.html
        intros[content_type_name] = ListingIntro(page=page, diagnostics=rendered.diagnostics)
    return intros


def generate_listing_pages(
    pages: list[Page], config: BartlebyConfig, intros: dict[str, ListingIntro]
) -> list[Page]:
    """Produce listing :class:`Page` objects for each content type.

    :param pages: All discovered content pages.
    :param config: Parsed Bartleby config.
    :param intros: Each content type's rendered intro, from :func:`read_listing_intros`.
    :returns: List of virtual listing pages, one per listing URL (multiple
        when pagination is enabled).
    """
    listings: list[Page] = []
    pages_by_content_type: dict[str, list[Page]] = {}
    for page in select_listed(pages):
        if page.content_type_name is None:
            continue
        pages_by_content_type.setdefault(page.content_type_name, []).append(page)

    for content_type_name, content_type in config.enabled_content_types().items():
        ordered = _sort_posts_newest_first(pages_by_content_type.get(content_type_name, []))
        intro = intros.get(content_type_name)
        intro_content = intro.page.rendered_content if intro is not None else ""
        base_url = _listing_url(content_type_name)

        if content_type.pagination.enabled:
            paginated_pages = paginate(
                ordered,
                per_page=content_type.pagination.per_page,
                base_url=base_url,
                url_format=content_type.pagination.url_format,
            )
            for paginator_page in paginated_pages:
                listings.append(
                    _build_listing_page(
                        content_type_name=content_type_name,
                        url=_url_for_paginator(
                            paginator_page.page_number,
                            base_url,
                            content_type.pagination.url_format,
                        ),
                        posts=paginator_page.items,
                        intro_content=intro_content if paginator_page.page_number == 1 else "",
                        paginator=paginator_page,
                    )
                )
        else:
            listings.append(
                _build_listing_page(
                    content_type_name=content_type_name,
                    url=base_url,
                    posts=ordered,
                    intro_content=intro_content,
                )
            )
    return listings


def _sort_posts_newest_first(posts: list[Page]) -> list[Page]:
    """Return posts in reverse-chronological order, undated last."""
    dated = sorted(
        (post for post in posts if post.date is not None),
        key=lambda post: post.date,  # type: ignore[arg-type, return-value]
        reverse=True,
    )
    undated = [post for post in posts if post.date is None]
    return dated + undated


def _listing_url(content_type_name: str) -> str:
    """The URL of a content type's listing, page 1 when it is paginated."""
    return f"/{content_type_name}/"


def _build_listing_page(
    *,
    content_type_name: str,
    url: str,
    posts: list[Page],
    intro_content: str,
    paginator: object | None = None,
) -> Page:
    """Construct one virtual listing :class:`Page`."""
    sentinel = Path("__generated__") / "listings" / content_type_name / url.strip("/")
    page = Page(
        source_path=sentinel,
        abs_source_path=Path("/__generated__/listings") / sentinel.relative_to("__generated__"),
        title=content_type_name.title(),
        content_type_name=content_type_name,
        custom_metadata={
            LISTING_KIND_KEY: ListingKind.CONTENT_TYPE,
            "posts": posts,
            "intro_content": intro_content,
        },
    )
    if paginator is not None:
        page.custom_metadata["paginator"] = paginator
    page.output_url = url
    return page


def _url_for_paginator(page_number: int, base_url: str, url_format: str) -> str:
    """Mirror the URL formula used inside :func:`paginate`."""
    if page_number == 1:
        return base_url
    suffix = url_format.replace("{page}", str(page_number))
    return base_url.rstrip("/") + "/" + suffix.strip("/") + "/"
