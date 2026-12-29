# ABOUTME: LLM-friendly output: llms.txt, llms-full.txt, markdown variants, JSON-LD.
# Produces the agent-readable artifacts that make Bartleby sites navigable by LLMs.
"""Agent-readable page output.

Per-page guarantee: every published page discovered from ``content/`` has a Markdown
variant at ``<output_url>/index.md`` (when ``ai.markdown_variants`` is on), and every
rendered HTML page carries exactly one JSON-LD block that parses as JSON with
``@context``, ``@type``, ``name``, ``headline``, and ``url``.
Drafts and ``exclude_patterns`` matches are never rendered, so they get neither.
Pages the build synthesizes (listings, taxonomy pages) and the 404 page have no
Markdown source, so they get JSON-LD but no variant, and their HTML never links to one.
The ``<link rel="alternate" type="text/markdown">`` tag is emitted only when the variant
exists: the build passes the set of variant URLs to the template context, and the
theme reads ``markdown_url``.

``llms.txt`` format (UTF-8, Markdown, ends with one newline):

* ``# <site.title>``, then ``site.description`` on its own paragraph.
* When ``ai.agent_surface`` is on, a ``## Machine-readable`` section with absolute links to
  ``schema.json`` and ``content-index.json``.
* One ``## <Type>`` section per content type that has listed pages (published and not
  hidden), in ``content_types`` order, then ``## Pages`` for pages with no content type.
  Entries inside a section keep discovery order (sorted by source path).
* Each entry is one line: ``- [<title>](<absolute .md variant URL>): <summary>``.
  With ``ai.markdown_variants`` off, the link is the page's absolute HTML URL.
  The summary is the page description, else its excerpt, else its title, with runs of
  whitespace collapsed so an entry never spans lines.

``llms-full.txt`` format: the same title and description header, then one block per
published page in discovery order.
A block is ``---``, ``# <title>``, ``URL: <absolute page URL>``, ``Date: <ISO date>`` when
the page has one, a blank line, and the page's raw Markdown body (front matter removed).

Both files list published pages that are not hidden, and carry no build timestamp, so the
same input yields byte-identical output.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

from bartleby.content_query import select_listed
from bartleby.urls import absolute_url

if TYPE_CHECKING:
    from pathlib import Path

    from bartleby.config import BartlebyConfig, SiteConfig
    from bartleby.content import Page


def generate_llms_txt(pages: list[Page], config: BartlebyConfig) -> str:
    """Render the structured ``llms.txt`` overview with one link per page.

    An entry links to the page's Markdown variant, or to its HTML when the site writes no
    variants.

    :param pages: All published pages (drafts already filtered upstream).
    :param config: The parsed config (used for site title, description, and
        content type grouping).
    :returns: The full ``llms.txt`` body as a UTF-8 string.
    """
    lines: list[str] = [f"# {config.site.title}", "", config.site.description or "", ""]
    # llms.txt is the discovery root for the whole machine-readable surface, so it
    # opens with absolute links to the static manifests an agent would otherwise
    # have no convention for finding.
    if config.ai.agent_surface:
        from bartleby.agent_surface import content_index_url, schema_json_url

        lines.append("## Machine-readable")
        lines.append("")
        lines.append(f"- [schema.json]({schema_json_url(config.site)}): site manifest")
        lines.append(
            f"- [content-index.json]({content_index_url(config.site)}): published content index"
        )
        lines.append("")
    grouped = _group_by_content_type(pages, config)
    for type_name, group in grouped.items():
        if not group:
            continue
        lines.append(f"## {type_name.title()}")
        lines.append("")
        for page in group:
            page_url = absolute_variant_url(page, config) or absolute_url(
                config.site.url, page.output_url
            )
            summary = " ".join((page.description or page.excerpt or page.title).split())
            lines.append(f"- [{page.title}]({page_url}): {summary}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def generate_llms_full_txt(pages: list[Page], config: BartlebyConfig) -> str:
    """Render ``llms-full.txt`` with the raw body of every listed page inlined.

    A listed page is published and not hidden.
    """
    sections: list[str] = [f"# {config.site.title}", "", config.site.description or "", ""]
    for page in select_listed(pages):
        sections.append("---")
        sections.append(f"# {page.title}")
        sections.append(f"URL: {absolute_url(config.site.url, page.output_url)}")
        if page.date is not None:
            sections.append(f"Date: {page.date.isoformat()}")
        sections.append("")
        sections.append(page.raw_content.strip())
        sections.append("")
    return "\n".join(sections).rstrip() + "\n"


def markdown_variant_url(output_url: str) -> str:
    """Return the root-relative URL of the Markdown variant for a page at ``output_url``."""
    return output_url.rstrip("/") + "/index.md"


def absolute_variant_url(page: Page, config: BartlebyConfig) -> str | None:
    """Return the absolute URL of the page's Markdown variant.

    :param page: A published page with its ``output_url`` set.
    :param config: The loaded site configuration.
    :returns: The URL, or ``None`` when ``ai.markdown_variants`` is off and no variant exists.
    """
    if not config.ai.markdown_variants:
        return None
    return absolute_url(config.site.url, markdown_variant_url(page.output_url))


def write_markdown_variant(page: Page, output_dir: Path) -> None:
    """Write the page's raw markdown body to ``<output_url>/index.md``."""
    destination = output_dir / markdown_variant_url(page.output_url).lstrip("/")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(page.raw_content, encoding="utf-8")


def generate_jsonld(page: Page, site: SiteConfig) -> str:
    """Render the JSON-LD structured data block for ``page``."""
    if page.generated:
        jsonld_type = "CollectionPage"
    elif page.content_type_name is not None:
        jsonld_type = "Article"
    else:
        jsonld_type = "WebPage"
    payload: dict[str, object] = {
        "@context": "https://schema.org",
        "@type": jsonld_type,
        "name": page.title,
        "headline": page.title,
        "description": page.description or site.description or "",
        "url": absolute_url(site.url, page.output_url),
    }
    if jsonld_type == "Article" and page.date is not None:
        payload["datePublished"] = page.date.isoformat()
    # Escape characters that could close an inline <script> tag when this
    # value is emitted through `| safe` in the ld+json partial. The escapes
    # are valid JSON string content and round trip through json.loads back
    # to the original characters, so callers see the unescaped text again.
    return (
        json.dumps(payload, ensure_ascii=False, indent=2)
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )


def _group_by_content_type(pages: list[Page], config: BartlebyConfig) -> dict[str, list[Page]]:
    """Group ``pages`` by content type, keeping the config's content_types order."""
    groups: dict[str, list[Page]] = {name: [] for name in config.content_types}
    groups["pages"] = []
    for page in select_listed(pages):
        key = page.content_type_name or "pages"
        if key not in groups:
            groups[key] = []
        groups[key].append(page)
    return groups
