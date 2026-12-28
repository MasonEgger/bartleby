# ABOUTME: Icon pack management, resolution, and build-time tree-shaking.
# Maps icon names to bundled SVGs and copies only referenced icons to site output.

from __future__ import annotations

import re
import shutil
from typing import TYPE_CHECKING

from bartleby.theme_loader import default_theme

if TYPE_CHECKING:
    from pathlib import Path

_PACK_PREFIXES: dict[str, tuple[str, str]] = {
    # pack key: (prefix used in `:name:` references, on-disk directory name)
    "material": ("material-", "material"),
    "fontawesome": ("fontawesome-", "fontawesome-brands"),
    "octicons": ("octicons-", "octicons"),
    "simple": ("simple-", "simple"),
    "lucide": ("lucide-", "lucide"),
}

_SHORTCODE_PACKS: tuple[str, ...] = ("octicons", "lucide")
"""The packs ``base`` vendors whole, so they get ``:pack-name:`` shortcodes in Markdown."""

DEFAULT_ICON_PACKS: dict[str, bool] = dict.fromkeys(_PACK_PREFIXES, True)
"""All bundled icon packs, enabled. The base that config overrides are merged onto."""

_ICON_CLASS_RE = re.compile(r"icon-([a-z0-9-]+)")


def enabled_packs(overrides: dict[str, bool]) -> dict[str, bool]:
    """The pack flags a site runs with: every bundled pack on, then ``theme.icon_packs``.

    :param overrides: The site's ``theme.icon_packs`` mapping of pack key to flag.
    :returns: :data:`DEFAULT_ICON_PACKS` with the overrides merged over it.
    """
    return {**DEFAULT_ICON_PACKS, **overrides}


def get_icon_path(
    icon_name: str, icon_packs: dict[str, bool], icons_dirs: list[Path] | None = None
) -> Path | None:
    """Resolve an icon name like ``material-account`` to an SVG path.

    The search walks ``icons_dirs`` leaf-first, so a child theme's icon wins over
    its parent's icon of the same name.

    :param icon_name: The icon name (without leading ``:``), e.g. ``"material-account"``.
    :param icon_packs: Mapping of pack key to enabled flag. A pack with
        ``False`` is treated as if it didn't exist.
    :param icons_dirs: A theme chain's ``icons/`` directories, leaf-first.
        Defaults to the default theme's icons.
    :returns: An absolute path to the SVG file when found, else ``None``.
    """
    search_dirs = default_theme().icons_dirs() if icons_dirs is None else icons_dirs
    for pack_key, (prefix, dirname) in _PACK_PREFIXES.items():
        if not icon_packs.get(pack_key, False):
            continue
        if not icon_name.startswith(prefix):
            continue
        rest = icon_name[len(prefix) :]
        # FontAwesome lives under "fontawesome-brands/"; strip the leading
        # "brands-" from the rest if present, since the prefix already
        # consumed "fontawesome-".
        if pack_key == "fontawesome" and rest.startswith("brands-"):
            rest = rest[len("brands-") :]
        for base in search_dirs:
            candidate = base / dirname / f"{rest}.svg"
            if candidate.exists():
                return candidate
    return None


def shortcode_packs(icon_packs: dict[str, bool], icons_dirs: list[Path]) -> dict[str, str]:
    """The ``markwright.icons`` ``packs`` option for the bundled shortcode packs.

    markwright maps one prefix to one directory, while a theme chain holds several
    ``icons/`` directories. Each pack resolves to the root-most chain directory that
    holds it, which is the full set ``base`` vendors for every bundled theme. A child
    theme that ships one glyph to restyle an admonition icon therefore keeps that
    override for :func:`get_icon_path` without hiding the rest of the pack from
    shortcodes. A pack no chain directory holds is left out, since markwright rejects a
    directory that does not exist.

    :param icon_packs: Pack key to enabled flag; a pack that is ``False`` or absent is
        left out.
    :param icons_dirs: A theme chain's ``icons/`` directories, leaf-first.
    :returns: The shortcode prefix (``octicons``, ``lucide``) mapped to its directory.
    """
    packs: dict[str, str] = {}
    for pack_key in _SHORTCODE_PACKS:
        if not icon_packs.get(pack_key, False):
            continue
        prefix, dirname = _PACK_PREFIXES[pack_key]
        for base in reversed(icons_dirs):
            if (base / dirname).is_dir():
                packs[prefix.removesuffix("-")] = str(base / dirname)
                break
    return packs


def tree_shake_icons(
    rendered_pages: list[str],
    icon_packs: dict[str, bool],
    output_dir: Path,
    icons_dirs: list[Path] | None = None,
) -> None:
    """Copy only the icons referenced in ``rendered_pages`` to ``output_dir/icons/``.

    :param rendered_pages: Iterable of rendered HTML strings to scan for
        ``class="icon-…"`` references.
    :param icon_packs: Mapping of pack name to enabled flag.
    :param output_dir: The build output directory (``site/``).
    :param icons_dirs: A theme chain's ``icons/`` directories, leaf-first.
    """
    referenced: set[str] = set()
    for html in rendered_pages:
        referenced.update(_ICON_CLASS_RE.findall(html))

    for icon_name in referenced:
        source = get_icon_path(icon_name, icon_packs, icons_dirs)
        if source is None:
            continue
        pack_dir = source.parent.name
        destination = output_dir / "icons" / pack_dir / source.name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
