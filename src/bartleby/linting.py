# ABOUTME: Content quality linting: broken links, missing descriptions, orphans, accessibility.
# Backs `bartleby lint`; owns the rule table and reuses the crossref resolver for broken links.

from __future__ import annotations

import re
from typing import TYPE_CHECKING
from urllib.error import URLError
from urllib.request import Request, urlopen

from bartleby.content_query import drop_hidden
from bartleby.crossrefs import resolve_page_crossrefs
from bartleby.lint_rules import Finding, Rule
from bartleby.linting_a11y import ACCESSIBILITY_RULES, lint_accessibility
from bartleby.navigation import build_navigation

if TYPE_CHECKING:
    from collections.abc import Callable, Collection, Sequence
    from pathlib import Path

    from bartleby.config import BartlebyConfig
    from bartleby.content import Page
    from bartleby.navigation import Navigation, NavItem

__all__ = (
    "CONTENT_RULES",
    "Finding",
    "RULES",
    "RULES_BY_ID",
    "Rule",
    "check_external_url",
    "lint_site",
)

# Severity levels used in findings, matching the spec's lint summary buckets.
_SEVERITY_ERROR = "error"
_SEVERITY_WARNING = "warning"

# Pull every href out of rendered HTML so we can map inbound links and external URLs.
_HREF_RE = re.compile(r'href="([^"]+)"')

#: The content-quality rules, in the order their findings print.
CONTENT_RULES: tuple[Rule, ...] = (
    Rule(
        "broken-crossref",
        _SEVERITY_ERROR,
        "A .md link resolves to no page.",
        "point the link at a Markdown file that exists under content/, or remove it",
    ),
    Rule(
        "missing-description",
        _SEVERITY_WARNING,
        "A page has no description in its front matter.",
        "add description: to the front matter; search engines and link previews read it",
    ),
    Rule(
        "orphaned-page",
        _SEVERITY_WARNING,
        "A page is not in the navigation, no other page links to it,"
        " and no reachable listing shows it. A hidden page is never reported.",
        "add the page under nav: in bartleby.yml, or link to it from another page",
    ),
    Rule(
        "broken-external",
        _SEVERITY_ERROR,
        "An external link is unreachable. Only checked with --check-external.",
        "fix the URL, or remove the link",
    ),
)

#: Every rule `bartleby lint` knows, content rules first, then accessibility rules.
RULES: tuple[Rule, ...] = CONTENT_RULES + ACCESSIBILITY_RULES
RULES_BY_ID: dict[str, Rule] = {rule.id: rule for rule in RULES}


def lint_site(
    pages: list[Page],
    config: BartlebyConfig,
    content_dir: Path,
    *,
    nav: Navigation | None = None,
    intros: Sequence[Page] = (),
    check_external: bool = False,
    external_checker: Callable[[str], bool] | None = None,
    rules: Collection[str] | None = None,
    skip: Collection[str] = (),
) -> list[Finding]:
    """Run the content-quality and accessibility rules across ``pages``.

    Checks performed: broken internal cross-references, missing page
    descriptions, orphaned pages (not in navigation and with no inbound
    links), and every rule in :data:`ACCESSIBILITY_RULES`. External-link
    checking is opt-in via ``check_external`` and is off by default so a plain
    ``lint`` never touches the network.

    :param pages: Discovered content pages, with ``rendered_content`` populated.
    :param config: The loaded site configuration (used to resolve navigation).
    :param content_dir: The site's ``content/`` directory.
    :param nav: The navigation the build resolved; ``None`` builds it from ``config``.
    :param intros: The listing intro files, rendered. Their links and accessibility are
        checked, and a link in one reaches its target; a rule about a page of its own
        (a description, a place in the navigation) does not apply to them.
    :param check_external: When ``True``, external links are verified.
    :param external_checker: Predicate returning ``True`` for a reachable URL;
        defaults to :func:`check_external_url`. Only consulted when
        ``check_external`` is ``True``.
    :param rules: Rule ids to run; ``None`` runs every rule.
    :param skip: Rule ids to leave out.
    :returns: Every :class:`Finding` of a selected rule, content rules first.
    """
    selected = (set(RULES_BY_ID) if rules is None else set(rules)) - set(skip)
    bodies = [*pages, *intros]
    findings: list[Finding] = []
    findings.extend(_lint_crossrefs(bodies, content_dir))
    findings.extend(_lint_descriptions(pages))
    findings.extend(
        _lint_orphans(pages, nav or build_navigation(config, pages), _inbound_urls(bodies))
    )
    if check_external and "broken-external" in selected:
        checker = external_checker if external_checker is not None else check_external_url
        findings.extend(_lint_external(bodies, checker))
    findings.extend(lint_accessibility(bodies, config))
    return [finding for finding in findings if finding.rule in selected]


def _lint_crossrefs(pages: list[Page], content_dir: Path) -> list[Finding]:
    """Report unresolved ``.md`` cross-references via the crossref resolver."""
    findings: list[Finding] = []
    for page in pages:
        if not page.rendered_content:
            continue
        _new_html, errors = resolve_page_crossrefs(page.rendered_content, page, pages, content_dir)
        for error in errors:
            findings.append(
                Finding(
                    severity=_SEVERITY_ERROR,
                    rule="broken-crossref",
                    file=error.source_path,
                    message=error.message,
                    hint=RULES_BY_ID["broken-crossref"].hint,
                )
            )
    return findings


def _lint_descriptions(pages: list[Page]) -> list[Finding]:
    """Report content pages whose description front matter is empty or absent."""
    findings: list[Finding] = []
    for page in pages:
        if not page.description:
            findings.append(
                Finding(
                    severity=_SEVERITY_WARNING,
                    rule="missing-description",
                    file=page.source_path.as_posix(),
                    message="Page has no description",
                    hint=RULES_BY_ID["missing-description"].hint,
                )
            )
    return findings


def _lint_orphans(pages: list[Page], nav: Navigation, linked: set[str]) -> list[Finding]:
    """Report pages that nothing reaches.

    A page is reachable when the navigation holds it, another page links to it (``linked``), or
    it belongs to a content type whose generated listing (``/<name>/``) is itself in
    the navigation or linked from a page. The listing pages are generated after the
    lint page set is built, so they are reasoned about by URL rather than searched. A hidden
    page is never reported, since it is off the lists on purpose; its links still count.
    """
    reachable = _nav_urls(nav.items) | linked
    findings: list[Finding] = []
    for page in drop_hidden(pages):
        if page.output_url in reachable:
            continue
        listing_url = f"/{page.content_type_name}/" if page.content_type_name else None
        if listing_url in reachable:
            continue
        message = "Page is not in navigation and has no inbound links"
        hint = RULES_BY_ID["orphaned-page"].hint
        if listing_url is not None:
            message += f", and nothing reaches its listing {listing_url} either"
            hint = (
                f"add {listing_url} under nav: in bartleby.yml,"
                " or link to the page from another page"
            )
        findings.append(
            Finding(
                severity=_SEVERITY_WARNING,
                rule="orphaned-page",
                file=page.source_path.as_posix(),
                message=message,
                hint=hint,
            )
        )
    return findings


def _nav_urls(items: list[NavItem]) -> set[str]:
    """Collect every URL the navigation tree links to, listing links included."""
    urls: set[str] = set()
    for item in items:
        if item.url:
            urls.add(item.url)
        if item.index_url:
            urls.add(item.index_url)
        urls |= _nav_urls(item.children)
    return urls


def _inbound_urls(pages: list[Page]) -> set[str]:
    """Collect the set of output URLs that some page links to.

    A page that links to its own URL does not count as giving itself an inbound
    link, so self-references never rescue a page from the orphan check.
    """
    inbound: set[str] = set()
    for page in pages:
        if not page.rendered_content:
            continue
        for href in _HREF_RE.findall(page.rendered_content):
            target = href.split("#", 1)[0]
            if target and target != page.output_url:
                inbound.add(target)
    return inbound


def _lint_external(pages: list[Page], checker: Callable[[str], bool]) -> list[Finding]:
    """Report external links the ``checker`` predicate marks as unreachable."""
    findings: list[Finding] = []
    seen: set[str] = set()
    for page in pages:
        if not page.rendered_content:
            continue
        for href in _HREF_RE.findall(page.rendered_content):
            if "://" not in href or href in seen:
                continue
            seen.add(href)
            if not checker(href):
                findings.append(
                    Finding(
                        severity=_SEVERITY_ERROR,
                        rule="broken-external",
                        file=page.source_path.as_posix(),
                        message=f"External link is unreachable: {href}",
                        hint=RULES_BY_ID["broken-external"].hint,
                    )
                )
    return findings


def check_external_url(url: str) -> bool:
    """Return ``True`` when ``url`` responds with a 2xx/3xx status.

    Uses a HEAD request with a short timeout. Any network failure (DNS, TLS,
    timeout, non-2xx) returns ``False`` so the link is reported as broken.

    :param url: The absolute external URL to probe.
    :returns: ``True`` if the URL appears reachable, ``False`` otherwise.
    """
    request = Request(url, method="HEAD")
    try:
        with urlopen(request, timeout=5) as response:  # noqa: S310 - external by design
            status = int(response.status)
            return 200 <= status < 400
    except URLError, ValueError, OSError:
        return False
