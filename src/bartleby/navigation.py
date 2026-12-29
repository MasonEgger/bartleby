# ABOUTME: Navigation building from config or auto-generation from directory structure.
# Produces NavItems for templates and links pages with previous/next references.

from __future__ import annotations

import difflib
import logging
from dataclasses import dataclass, field
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from bartleby.config import ConfigError
from bartleby.content import listing_intro_source
from bartleby.content_query import drop_hidden

if TYPE_CHECKING:
    from collections.abc import Sequence

    from bartleby.config import BartlebyConfig
    from bartleby.content import Page

_LOGGER = logging.getLogger("bartleby")


@dataclass(slots=True)
class NavItem:
    """One entry in the rendered site navigation.

    ``external`` is true for an entry whose target carries a URL scheme; its ``url`` is
    then the target as written.
    """

    title: str
    url: str | None = None
    children: list[NavItem] = field(default_factory=list)
    page: Page | None = None
    is_section: bool = False
    index_url: str | None = None
    external: bool = False


@dataclass(slots=True)
class Navigation:
    """Resolved navigation for a build: tree of NavItems plus a flat page order."""

    items: list[NavItem]
    pages_flat: list[Page]


def build_navigation(config: BartlebyConfig, pages: list[Page]) -> Navigation:
    """Build navigation from explicit config or auto-generate from ``pages``.

    A hidden page is left out of both, and an explicit entry that names one logs a warning.

    :raises ConfigError: When an explicit ``nav`` entry names a ``.md`` file that does not
        exist under ``content/``, or a URL that cannot be parsed.
    """
    listed = drop_hidden(pages)
    if config.nav is not None:
        pages_by_source = {page.source_path.as_posix(): page for page in listed}
        hidden_sources = {page.source_path.as_posix() for page in pages} - pages_by_source.keys()
        items = _build_explicit_nav(config.nav, pages_by_source, hidden_sources, config)
    else:
        items = _auto_generate_nav(listed, config)

    # A disabled type has no listing page, so a nav link to it would be dead.
    stack = list(items)
    while stack:
        item = stack.pop()
        stack.extend(item.children)
        for name, content_type in config.content_types.items():
            if not content_type.enabled and item.url == f"/{name}/":
                _LOGGER.warning(
                    "nav entry %r links to the disabled content type %r; "
                    "remove the entry or set content_types.%s.enabled to true",
                    item.title,
                    name,
                    name,
                )
    return Navigation(items=items, pages_flat=_flatten(items))


def content_type_dirs(config: BartlebyConfig) -> tuple[str, ...]:
    """The content-type paths under ``content/``, without leading or trailing slashes."""
    return tuple(content_type.path.strip("/") for content_type in config.content_types.values())


def nav_lists_source(
    nav_config: Sequence[object], source: str, listing_paths: tuple[str, ...]
) -> bool:
    """Whether the explicit ``nav`` puts the page at ``source`` in the built navigation.

    True for an entry whose target is ``source``, and for a directory target that
    :func:`_directory_section` expands into a section holding the page: the directory and
    every directory between it and the page must not be, or hold, a content-type path,
    since those render as a plain listing link. An entry that is not a mapping is
    skipped, as the build skips it, and a target that is neither a list nor a string
    links nothing.

    :param nav_config: The ``nav`` list from ``bartleby.yml``, or a section's list.
    :param source: The page's path under ``content/``, such as ``guides/setup.md``.
    :param listing_paths: The content-type paths, from :func:`content_type_dirs`.
    """
    for entry in nav_config:
        if not isinstance(entry, dict):
            continue
        for target in entry.values():
            if isinstance(target, list):
                if nav_lists_source(target, source, listing_paths):
                    return True
            elif target == source:
                return True
            elif isinstance(target, str) and target.endswith("/"):
                directory = target.strip("/")
                if not source.startswith(directory + "/"):
                    continue
                between = source[len(directory) + 1 :].split("/")[:-1]
                sections = [directory]
                for name in between:
                    sections.append(f"{sections[-1]}/{name}")
                if not any(_is_listing_dir(section, listing_paths) for section in sections):
                    return True
    return False


def link_pages(nav: Navigation) -> None:
    """Walk ``nav.pages_flat`` and set ``previous``/``next`` on each page."""
    flat = nav.pages_flat
    for index, page in enumerate(flat):
        page.previous = flat[index - 1] if index > 0 else None
        page.next = flat[index + 1] if index < len(flat) - 1 else None


def _build_explicit_nav(
    nav_config: Sequence[object],
    pages_by_source: dict[str, Page],
    hidden_sources: set[str],
    config: BartlebyConfig,
) -> list[NavItem]:
    """Build NavItems from the explicit ``nav`` list, or from one of its section lists.

    An entry whose page is not in the build is left out. So is an entry that is not a
    mapping, since it has no title; a warning says how to write it.
    """
    items: list[NavItem] = []
    for entry in nav_config:
        if not isinstance(entry, dict):
            _LOGGER.warning(
                "nav entry %r is left out: it has no title; write it as `- Title: path.md`", entry
            )
            continue
        for title, target in entry.items():
            item = _build_explicit_item(title, target, pages_by_source, hidden_sources, config)
            if item is not None:
                items.append(item)
    return items


def _build_explicit_item(
    title: str,
    target: object,
    pages_by_source: dict[str, Page],
    hidden_sources: set[str],
    config: BartlebyConfig,
) -> NavItem | None:
    """Resolve a single explicit-nav entry into a NavItem (with children).

    :param title: The entry's title.
    :param target: A content path, a directory, a URL, or a section's list of entries.
    :param pages_by_source: The pages in the build that are not hidden, by their path under
        ``content/``.
    :param hidden_sources: The paths under ``content/`` of the hidden pages in the build.
    :param config: The site config, for its content types and its directory.
    :returns: The item, or ``None`` when the target's file exists but its page is not in
        the build; a warning names the entry.
    :raises ConfigError: When a ``.md`` target is no file under ``content/``, or a URL
        target cannot be parsed.
    """
    if isinstance(target, list):
        children = _build_explicit_nav(target, pages_by_source, hidden_sources, config)
        index_url = next(
            (
                child.url
                for child in children
                if child.page is not None and child.page.source_path.name == "index.md"
            ),
            None,
        )
        return NavItem(title=title, children=children, is_section=True, index_url=index_url)
    if not isinstance(target, str):
        return NavItem(title=title)

    try:
        scheme = urlsplit(target).scheme
    except ValueError as exc:
        raise ConfigError(
            f"entry {title!r} points at {target!r}, which is not a valid URL",
            key_path="nav",
            hint="write the full address, such as `https://example.com/docs`",
        ) from exc
    if scheme:
        return NavItem(title=title, url=target, external=True)

    page = pages_by_source.get(target)
    if page is not None:
        return NavItem(title=title, url=page.output_url, page=page)
    if target in hidden_sources:
        _LOGGER.warning(
            "nav entry %r is left out: content/%s is hidden; "
            "remove `hidden` from the page or remove the entry",
            title,
            target,
        )
        return None
    if target.endswith(".md"):
        # Compared as path text, the way pages are looked up, so `./about.md` and a different
        # letter case are errors on every file system.
        content_dir = config.config_dir / "content"
        sources = sorted(
            path.relative_to(content_dir).as_posix()
            for path in content_dir.rglob("*.md")
            if path.is_file()
        )
        if target not in sources:
            close = difflib.get_close_matches(target, sources, n=1)
            raise ConfigError(
                f"entry {title!r} points at {target!r}, which does not exist under content/",
                key_path="nav",
                hint=(
                    f"did you mean {close[0]!r}?"
                    if close
                    else "write the path of a Markdown file relative to content/, "
                    "or remove the entry"
                ),
            )
        for name in config.enabled_content_types():
            if target == listing_intro_source(name).as_posix():
                _LOGGER.warning(
                    "nav entry %r is left out: content/%s is the intro of the /%s/ listing, "
                    "not a page; write the target as %r",
                    title,
                    target,
                    name,
                    f"{name}/",
                )
                return None
        _LOGGER.warning(
            "nav entry %r is left out: content/%s is not in this build "
            "(it is a draft or excluded); publish the page or remove the entry",
            title,
            target,
        )
        return None
    listing_paths = content_type_dirs(config)
    if target.endswith("/") and not _is_listing_dir(target, listing_paths):
        pages = list(pages_by_source.values())
        return _directory_section(title, target.strip("/"), pages, config)
    return NavItem(title=title, url=_target_to_url(target))


def _auto_generate_nav(pages: list[Page], config: BartlebyConfig) -> list[NavItem]:
    """Synthesize a nav from the page set, expanding each top-level directory.

    A listing with an intro file has its entry even when no page is published under it.
    """
    listing_paths = content_type_dirs(config)
    items: list[NavItem] = []
    section_dirs = {name.split("/")[0] for name in _listings_with_intro(config)}
    for page in pages:
        parts = page.source_path.parts
        if len(parts) == 1:
            items.append(NavItem(title=page.title, url=page.output_url, page=page))
        else:
            section_dirs.add(parts[0])
    for name in section_dirs:
        title = name.replace("-", " ").replace("_", " ").title()
        if _is_listing_dir(name, listing_paths):
            items.append(NavItem(title=title, url=_target_to_url(name + "/")))
        else:
            items.append(_directory_section(title, name, pages, config))
    items.sort(key=lambda item: item.title.lower())
    return items


def _listings_with_intro(config: BartlebyConfig) -> list[str]:
    """The enabled content types whose listing has an intro file, by name.

    The file is not a page, so nothing in the page set puts its directory in the nav.
    """
    content_dir = config.config_dir / "content"
    return [
        name
        for name in config.enabled_content_types()
        if (content_dir / listing_intro_source(name)).is_file()
    ]


def _is_listing_dir(directory: str, listing_paths: tuple[str, ...]) -> bool:
    """True when ``directory`` is a content-type path or contains one.

    Those directories are rendered as a generated listing, so their posts stay out
    of the sidebar tree.
    """
    directory = directory.strip("/")
    return any(path == directory or path.startswith(directory + "/") for path in listing_paths)


def _directory_section(
    title: str,
    directory: str,
    pages: list[Page],
    config: BartlebyConfig,
) -> NavItem:
    """Expand ``directory`` into a section: its index, its pages, and nested sections.

    The index is the directory's ``index.md`` page, or the listing when the directory has the
    name of an enabled content type that keeps its pages elsewhere.
    """
    listing_paths = content_type_dirs(config)
    prefix = directory + "/"
    index_item: NavItem | None = None
    if directory in config.enabled_content_types():
        index_item = NavItem(title=title, url=_target_to_url(prefix))
    children: list[NavItem] = []
    subdirectories = {
        name.removeprefix(prefix).split("/")[0]
        for name in _listings_with_intro(config)
        if name.startswith(prefix)
    }
    for page in pages:
        source = page.source_path.as_posix()
        if not source.startswith(prefix):
            continue
        relative_parts = source[len(prefix) :].split("/")
        if len(relative_parts) > 1:
            subdirectories.add(relative_parts[0])
        elif relative_parts[0] == "index.md":
            index_item = NavItem(title=page.title, url=page.output_url, page=page)
        else:
            children.append(NavItem(title=page.title, url=page.output_url, page=page))
    for name in subdirectories:
        nested = prefix + name
        nested_title = name.replace("-", " ").replace("_", " ").title()
        if _is_listing_dir(nested, listing_paths):
            children.append(NavItem(title=nested_title, url=_target_to_url(nested + "/")))
        else:
            children.append(_directory_section(nested_title, nested, pages, config))
    children.sort(key=lambda item: item.title.lower())
    if index_item is None:
        return NavItem(title=title, children=children, is_section=True)
    return NavItem(
        title=title,
        url=index_item.url,
        children=[index_item, *children],
        is_section=True,
        index_url=index_item.url,
    )


def _flatten(items: list[NavItem]) -> list[Page]:
    """Depth-first walk producing the ordered list of pages referenced in the nav."""
    flat: list[Page] = []
    for item in items:
        if item.page is not None:
            flat.append(item.page)
        flat.extend(_flatten(item.children))
    return flat


def _target_to_url(target: str) -> str:
    """Convert a nav target string like ``blog/`` into a URL."""
    if target.endswith("/"):
        return "/" + target.lstrip("/")
    return "/" + target.strip("/") + "/"
