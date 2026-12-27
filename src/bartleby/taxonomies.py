# ABOUTME: Taxonomy system: term collection, page mapping, and page generation.
# Produces site-wide and per-content-type taxonomy index and term listing pages.

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import TYPE_CHECKING

from bartleby.content import Page, TermLink
from bartleby.urls import slugify

if TYPE_CHECKING:
    from bartleby.config import BartlebyConfig

#: ``custom_metadata`` key carrying the taxonomy page kind (index vs. term).
TAXONOMY_KIND_KEY = "taxonomy_kind"


class TaxonomyKind(StrEnum):
    """The two flavours of generated taxonomy page.

    Stored under :data:`TAXONOMY_KIND_KEY` in a page's ``custom_metadata`` and
    read back by the build's template-type dispatch. ``StrEnum`` members compare
    equal to their string value, so existing templates that read the raw string
    keep working unchanged.
    """

    INDEX = "index"
    TERM = "term"


@dataclass(slots=True)
class TaxonomyTerm:
    """One term within a taxonomy (e.g. ``"python"`` under ``"tags"``)."""

    name: str
    slug: str
    pages: list[Page] = field(default_factory=list)
    count: int = 0


@dataclass(slots=True)
class TaxonomyData:
    """A taxonomy's collected terms, optionally scoped to a content type.

    :ivar terms: The terms by slugified value, before ``slug_format`` is applied, so values
        that slugify alike (``Python`` and ``python``) are one term.
    """

    name: str
    terms: dict[str, TaxonomyTerm] = field(default_factory=dict)
    content_type: str | None = None


@dataclass(slots=True)
class AllTaxonomies:
    """Site-wide and per-content-type taxonomy data, ready for page generation."""

    global_taxonomies: dict[str, TaxonomyData] = field(default_factory=dict)
    content_type_taxonomies: dict[str, dict[str, TaxonomyData]] = field(default_factory=dict)


def build_taxonomies(pages: list[Page], config: BartlebyConfig) -> AllTaxonomies:
    """Collect taxonomy terms across pages, honoring per-content-type opt-ins."""
    result = AllTaxonomies()
    opted_in_taxonomies: set[str] = set()
    enabled_types = config.enabled_content_types()
    for content_type in enabled_types.values():
        opted_in_taxonomies.update(content_type.taxonomies)

    for taxonomy_name in opted_in_taxonomies:
        if taxonomy_name not in config.taxonomies:
            continue
        result.global_taxonomies[taxonomy_name] = TaxonomyData(name=taxonomy_name)

    for page in pages:
        content_type_name = page.content_type_name
        if content_type_name is None:
            continue
        content_type_optional = enabled_types.get(content_type_name)
        if content_type_optional is None:
            continue
        content_type = content_type_optional
        for taxonomy_name in content_type.taxonomies:
            taxonomy_config = config.taxonomies.get(taxonomy_name)
            if taxonomy_config is None:
                continue
            values = page.taxonomy_values.get(taxonomy_name, [])
            for value in values:
                _add_term(result.global_taxonomies[taxonomy_name], value, page, taxonomy_config)
                ct_taxonomies = result.content_type_taxonomies.setdefault(content_type_name, {})
                taxonomy_data = ct_taxonomies.setdefault(
                    taxonomy_name, TaxonomyData(name=taxonomy_name, content_type=content_type_name)
                )
                _add_term(taxonomy_data, value, page, taxonomy_config)

    _sort_term_pages(result)
    return result


def generate_taxonomy_pages(taxonomy_data: AllTaxonomies, config: BartlebyConfig) -> list[Page]:
    """Produce virtual :class:`Page` objects for taxonomy index and term URLs."""
    del config  # currently unused, kept for parity with spec and future filtering
    pages: list[Page] = []

    for taxonomy_name, data in taxonomy_data.global_taxonomies.items():
        pages.append(_make_taxonomy_index_page(taxonomy_name, data, content_type=None))
        for term in data.terms.values():
            pages.append(_make_taxonomy_term_page(taxonomy_name, term, content_type=None))

    for content_type_name, taxonomies in taxonomy_data.content_type_taxonomies.items():
        for taxonomy_name, data in taxonomies.items():
            pages.append(
                _make_taxonomy_index_page(taxonomy_name, data, content_type=content_type_name)
            )
            for term in data.terms.values():
                pages.append(
                    _make_taxonomy_term_page(taxonomy_name, term, content_type=content_type_name)
                )
    return pages


def term_url(taxonomy_name: str, term_slug: str, content_type: str | None = None) -> str:
    """Return the URL of a taxonomy term page, global or scoped to a content type.

    The page generator and the template context both call this, so a link can
    never disagree with the page it points at.

    Args:
        taxonomy_name: The taxonomy, such as ``"tags"``.
        term_slug: The term's slug after ``slug_format`` is applied.
        content_type: The content type for a scoped page, or ``None`` for the global one.

    Returns:
        The root-relative URL with a trailing slash.
    """
    if content_type is None:
        return f"/{taxonomy_name}/{term_slug}/"
    return f"/{content_type}/{taxonomy_name}/{term_slug}/"


def taxonomy_links_for(
    page: Page,
    global_taxonomies: dict[str, TaxonomyData],
    content_type_taxonomies: dict[str, dict[str, TaxonomyData]],
) -> dict[str, list[TermLink]]:
    """Resolve a page's taxonomy values to term-page links.

    A page in a content type links to that type's scoped term page, where its
    siblings are listed. A page outside any content type links to the global
    term page. A value with no term page gets ``url=None`` so templates can
    show it as plain text.

    Args:
        page: The page whose ``taxonomy_values`` are resolved.
        global_taxonomies: Site-wide taxonomy data keyed by taxonomy name.
        content_type_taxonomies: Scoped taxonomy data keyed by content type, then taxonomy name.

    Returns:
        Taxonomy name to the page's terms, in front matter order. A link carries the term's
        name, and values that share a term give one link.
    """
    scoped = content_type_taxonomies.get(page.content_type_name or "", {})
    links: dict[str, list[TermLink]] = {}
    for taxonomy_name, values in page.taxonomy_values.items():
        data = scoped.get(taxonomy_name) if page.content_type_name else None
        if data is None:
            data = global_taxonomies.get(taxonomy_name)
        term_links: list[TermLink] = []
        for value in values:
            link = _link_for(value, data)
            if link not in term_links:
                term_links.append(link)
        links[taxonomy_name] = term_links
    return links


def _link_for(value: str, data: TaxonomyData | None) -> TermLink:
    """Link ``value`` to its term page in ``data``, or leave the URL empty."""
    term = data.terms.get(slugify(value)) if data is not None else None
    if data is None or term is None:
        return TermLink(term=value, url=None)
    return TermLink(term=term.name, url=term_url(data.name, term.slug, data.content_type))


def _add_term(
    taxonomy_data: TaxonomyData,
    value: str,
    page: Page,
    taxonomy_config: object,
) -> None:
    """Add ``page`` to the term for ``value``, which the first value with its slug names."""
    value_slug = slugify(value)
    if value_slug not in taxonomy_data.terms:
        slug_format = getattr(taxonomy_config, "slug_format", "{slug}")
        slug = slug_format.replace("{slug}", value_slug)
        taxonomy_data.terms[value_slug] = TaxonomyTerm(name=value, slug=slug)
    term = taxonomy_data.terms[value_slug]
    if page not in term.pages:
        term.pages.append(page)
        term.count = len(term.pages)


def _sort_term_pages(result: AllTaxonomies) -> None:
    """Sort each term's pages newest-first by date (None dates sort last)."""

    def key(page: Page) -> tuple[int, str]:
        # Pages with dates come first (0 vs. 1), then by ISO date string descending.
        return (0 if page.date is not None else 1, page.date.isoformat() if page.date else "")

    for data in result.global_taxonomies.values():
        for term in data.terms.values():
            term.pages.sort(key=key, reverse=False)
            # `reverse=False` with the tuple keeps dateless pages last; we want
            # newest dates first, so reverse the dated-page block in place.
            dated = [page for page in term.pages if page.date is not None]
            dated.sort(key=lambda page: page.date, reverse=True)  # type: ignore[arg-type, return-value]
            undated = [page for page in term.pages if page.date is None]
            term.pages = dated + undated

    for ct_taxonomies in result.content_type_taxonomies.values():
        for data in ct_taxonomies.values():
            for term in data.terms.values():
                dated = [page for page in term.pages if page.date is not None]
                dated.sort(key=lambda page: page.date, reverse=True)  # type: ignore[arg-type, return-value]
                undated = [page for page in term.pages if page.date is None]
                term.pages = dated + undated


def _scoped_title(taxonomy_name: str, content_type: str | None) -> str:
    """Title a taxonomy page, naming the content type when the page is scoped to one.

    One opt-in yields a global page and a per-content-type page at each taxonomy,
    so the scoped title keeps them apart in tabs, search, and feeds.
    """
    if content_type is None:
        return taxonomy_name.title()
    return f"{taxonomy_name.title()} in {content_type.title()}"


def _make_taxonomy_index_page(
    taxonomy_name: str, data: TaxonomyData, *, content_type: str | None
) -> Page:
    """Build a virtual page for the taxonomy's index URL (``/tags/`` etc.)."""
    url = f"/{content_type}/{taxonomy_name}/" if content_type is not None else f"/{taxonomy_name}/"
    page = Page(
        source_path=Path("__generated__")
        / "taxonomy"
        / (content_type or "_global")
        / taxonomy_name,
        abs_source_path=Path("/__generated__/taxonomy")
        / (content_type or "_global")
        / taxonomy_name,
        title=_scoped_title(taxonomy_name, content_type),
        content_type_name=content_type,
        custom_metadata={
            "taxonomy_name": taxonomy_name,
            TAXONOMY_KIND_KEY: TaxonomyKind.INDEX,
        },
    )
    page.output_url = url
    return page


def _make_taxonomy_term_page(
    taxonomy_name: str,
    term: TaxonomyTerm,
    *,
    content_type: str | None,
) -> Page:
    """Build a virtual page for one taxonomy term (``/tags/python/`` etc.)."""
    url = term_url(taxonomy_name, term.slug, content_type)
    page = Page(
        source_path=Path("__generated__")
        / "taxonomy"
        / (content_type or "_global")
        / taxonomy_name
        / term.slug,
        abs_source_path=Path("/__generated__/taxonomy")
        / (content_type or "_global")
        / taxonomy_name
        / term.slug,
        title=f"{_scoped_title(taxonomy_name, content_type)}: {term.name}",
        content_type_name=content_type,
        custom_metadata={
            "taxonomy_name": taxonomy_name,
            TAXONOMY_KIND_KEY: TaxonomyKind.TERM,
            "taxonomy_term": term.name,
            "posts": term.pages,
        },
    )
    page.output_url = url
    return page
