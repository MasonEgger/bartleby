# ABOUTME: Pins the WCAG contrast ratio of each text-on-color pair in the bundled palettes.
# ABOUTME: Reads the hexes and mixes from each tailwind.css, so a palette change updates the pins.

from __future__ import annotations

import re
from pathlib import Path

import pytest

THEMES = Path(__file__).parent.parent / "src" / "bartleby" / "themes"
MATERIAL_CSS = THEMES / "material" / "tailwind.css"
SCRIVENER_CSS = THEMES / "scrivener" / "tailwind.css"

# WCAG 2.1 AA for normal-size text, and the floor for focus rings and other non-text cues.
AA_TEXT = 4.5
AA_NON_TEXT = 3.0

WHITE = "#ffffff"
BLACK = "#000000"


def _channel(value: int) -> float:
    """Linearize one sRGB channel (WCAG 2.1 relative luminance, step 1)."""
    c = value / 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _rgb(hex_color: str) -> tuple[int, int, int]:
    digits = hex_color.lstrip("#")
    return int(digits[0:2], 16), int(digits[2:4], 16), int(digits[4:6], 16)


def _luminance(hex_color: str) -> float:
    r, g, b = _rgb(hex_color)
    return 0.2126 * _channel(r) + 0.7152 * _channel(g) + 0.0722 * _channel(b)


def contrast(a: str, b: str) -> float:
    """The WCAG contrast ratio between two hex colors, from 1.0 to 21.0."""
    la, lb = _luminance(a), _luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def mix(a: str, b: str, share_of_a: float) -> str:
    """``color-mix(in srgb, a <share>%, b)``: a per-channel blend in sRGB space."""
    pairs = zip(_rgb(a), _rgb(b), strict=True)
    blended = (round(ca * share_of_a + cb * (1 - share_of_a)) for ca, cb in pairs)
    return "#" + "".join(f"{v:02x}" for v in blended)


def _block(css_path: Path, *, dark: bool) -> str:
    """The light or dark variable block of a theme's tailwind.css."""
    css = css_path.read_text(encoding="utf-8")
    _root, _, rest = css.partition(":root {")
    light, _, dark_block = rest.partition('[data-theme="dark"] {')
    return dark_block if dark else light


def _token(name: str, *, dark: bool = False, css_path: Path = MATERIAL_CSS) -> str:
    """The hex fallback of a theme variable in the light or dark block of its tailwind.css."""
    match = re.search(rf"--{name}:[^;]*?(#[0-9a-f]{{6}})", _block(css_path, dark=dark))
    mode = "dark" if dark else "light"
    assert match is not None, f"--{name} has no hex fallback in the {mode} block"
    return match.group(1)


def _mix_share(name: str, *, dark: bool = False, css_path: Path = MATERIAL_CSS) -> float:
    """The share (0 to 1) a ``color-mix`` variable gives its first color."""
    match = re.search(
        rf"--{name}: color-mix\(in srgb, var\([^)]*\) (\d+)%", _block(css_path, dark=dark)
    )
    assert match is not None, (
        f"--{name} is not a color-mix in the {'dark' if dark else 'light'} block"
    )
    return int(match.group(1)) / 100


def _palette() -> dict[str, str]:
    primary = _token("bm-primary")
    return {
        "primary": primary,
        "primary_dark": mix(primary, BLACK, 0.8),
        "accent": _token("bm-accent"),
        "bg": _token("bm-bg"),
        "surface": mix(_token("bm-bg"), BLACK, 0.96),
        "dark_bg": _token("bm-bg", dark=True),
        "dark_surface": mix(_token("bm-bg", dark=True), WHITE, 0.94),
        "dark_link": _token("bm-link", dark=True),
        "dark_accent": _token("bm-accent", dark=True),
    }


def test_material_primary_is_forest_green() -> None:
    """The primary keeps forestgreen's hue (equal red and blue, green well above both)."""
    r, g, b = _rgb(_token("bm-primary"))
    assert r == b
    assert g > 3 * r


# Each entry: (foreground token, background token, the ratio the palette produces).
# The ratio is the computed value rounded to two places, so a palette edit that
# moves a pair shows up here and the AA floor stays visible beside it.
PAIRS = [
    ("white_on_primary", "primary", 5.04),
    ("white_on_primary_dark", "primary_dark", 7.10),
    ("link_on_bg", "bg", 7.10),
    ("link_on_surface", "surface", 6.52),
    ("primary_on_bg", "bg", 5.04),
    ("accent_on_bg", "bg", 5.13),
    ("accent_on_surface", "surface", 4.70),
    ("dark_link_on_dark_bg", "dark_bg", 7.17),
    ("dark_link_on_dark_surface", "dark_surface", 6.03),
    ("dark_accent_on_dark_bg", "dark_bg", 9.18),
    ("dark_accent_on_dark_surface", "dark_surface", 7.72),
]

_FOREGROUNDS = {
    "white_on_primary": WHITE,
    "white_on_primary_dark": WHITE,
    "link_on_bg": "primary_dark",
    "link_on_surface": "primary_dark",
    "primary_on_bg": "primary",
    "accent_on_bg": "accent",
    "accent_on_surface": "accent",
    "dark_link_on_dark_bg": "dark_link",
    "dark_link_on_dark_surface": "dark_link",
    "dark_accent_on_dark_bg": "dark_accent",
    "dark_accent_on_dark_surface": "dark_accent",
}


@pytest.mark.parametrize(("pair", "background", "expected"), PAIRS, ids=[p[0] for p in PAIRS])
def test_material_text_pairs_meet_aa(pair: str, background: str, expected: float) -> None:
    """Every text-on-color pair in the material palette clears 4.5:1 at the pinned ratio."""
    palette = _palette()
    foreground = _FOREGROUNDS[pair]
    fg = palette.get(foreground, foreground)
    ratio = contrast(fg, palette[background])
    assert ratio >= AA_TEXT, f"{pair} is {ratio:.2f}:1"
    assert round(ratio, 2) == pytest.approx(expected, abs=0.005), f"{pair} is {ratio:.2f}:1"


def test_light_link_is_the_dark_primary() -> None:
    """Links in light mode use ``--bm-primary-dark`` so they sit darker than the header bar."""
    css = MATERIAL_CSS.read_text(encoding="utf-8")
    assert "--bm-link: var(--bm-primary-dark);" in css


def test_no_indigo_remains() -> None:
    """The old indigo hexes are gone from the theme source and its config note."""
    theme_dir = MATERIAL_CSS.parent
    for path in (MATERIAL_CSS, theme_dir / "tailwind.config.js"):
        text = path.read_text(encoding="utf-8").lower()
        assert "3f51b5" not in text, path
        assert "536dfe" not in text, path
        assert "indigo" not in text, path


# Muted and faint text: the mixes of text into page that both themes use for secondary
# copy (labels, counters, the environment tag, line-number prefixes) and for bullets.
# Each is checked on the page, the surface, the code background, and every environment tint.

_MATERIAL_ENVIRONMENTS = ("local", "second", "third", "fourth", "fifth")


def _material_mode(*, dark: bool) -> dict[str, str]:
    text = _token("bm-text", dark=dark)
    bg = _token("bm-bg", dark=dark)
    surface = mix(bg, WHITE if dark else BLACK, 0.94 if dark else 0.96)
    code_bg = mix(text, bg, 0.07 if dark else 0.05)
    backgrounds = {"bg": bg, "surface": surface, "code_bg": code_bg}
    for name in _MATERIAL_ENVIRONMENTS:
        backgrounds[f"env_{name}"] = mix(_token(f"bm-env-{name}", dark=dark), bg, 0.12)
    return {
        "muted": mix(text, bg, _mix_share("bm-text-muted")),
        "faint": mix(text, bg, _mix_share("bm-text-faint")),
        **backgrounds,
    }


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
def test_material_muted_text_meets_aa_on_every_surface(dark: bool) -> None:
    mode = _material_mode(dark=dark)
    for background in (
        "bg",
        "surface",
        "code_bg",
        *(f"env_{name}" for name in _MATERIAL_ENVIRONMENTS),
    ):
        ratio = contrast(mode["muted"], mode[background])
        assert ratio >= AA_TEXT, f"muted on {background} is {ratio:.2f}:1"


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
def test_material_faint_meets_the_non_text_floor(dark: bool) -> None:
    """Faint is for bullets and rules, never text, so it holds the 3:1 non-text floor."""
    mode = _material_mode(dark=dark)
    ratio = contrast(mode["faint"], mode["bg"])
    assert ratio >= AA_NON_TEXT, f"faint on bg is {ratio:.2f}:1"


def test_material_muted_and_faint_pins() -> None:
    """The two mixes, so a change to either shows up here beside its reason."""
    assert _mix_share("bm-text-muted") == 0.68
    assert _mix_share("bm-text-faint") == 0.50
    light = _material_mode(dark=False)
    assert round(contrast(light["muted"], light["bg"]), 2) == pytest.approx(5.57, abs=0.005)
    assert round(contrast(light["muted"], light["code_bg"]), 2) == pytest.approx(5.07, abs=0.005)


def test_material_focus_ring_meets_the_non_text_floor() -> None:
    """The accent draws the focus ring on the page; white draws it on the header bar."""
    assert contrast(_token("bm-accent"), _token("bm-bg")) >= AA_NON_TEXT
    assert contrast(_token("bm-accent", dark=True), _token("bm-bg", dark=True)) >= AA_NON_TEXT
    assert contrast(WHITE, _token("bm-primary")) >= AA_NON_TEXT


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
def test_material_sortable_glyph_meets_the_non_text_floor(dark: bool) -> None:
    """Idle muted and active text clear the 3:1 non-text floor on page and surface."""
    css = MATERIAL_CSS.read_text(encoding="utf-8")
    glyph = re.search(r"th\.sortable::after \{([^}]*)\}", css)
    assert glyph is not None and "var(--bm-text-muted)" in glyph.group(1), (
        "idle sort glyph no longer uses the muted token"
    )
    mode = _material_mode(dark=dark)
    text = _token("bm-text", dark=dark)
    for ground in ("bg", "surface"):
        assert contrast(mode["muted"], mode[ground]) >= AA_NON_TEXT, (
            f"idle glyph on {ground} is {contrast(mode['muted'], mode[ground]):.2f}:1"
        )
        assert contrast(text, mode[ground]) >= AA_NON_TEXT, (
            f"active glyph on {ground} is {contrast(text, mode[ground]):.2f}:1"
        )


def test_material_header_links_are_the_on_primary_color() -> None:
    """Header nav links are not faded: white at 80% on the green was 3.83:1."""
    css = MATERIAL_CSS.read_text(encoding="utf-8")
    nav = re.search(r"\.site-nav a,\n  \.nav-tabs a \{([^}]*)\}", css)
    assert nav is not None
    assert "opacity" not in nav.group(1)


_SCRIVENER_ENVIRONMENTS = ("local", "second", "third", "fourth", "fifth")


def _scrivener_mode(*, dark: bool) -> dict[str, str]:
    ink = _token("sc-ink", dark=dark, css_path=SCRIVENER_CSS)
    paper = _token("sc-paper", dark=dark, css_path=SCRIVENER_CSS)
    backgrounds = {
        "paper": paper,
        "surface": mix(ink, paper, _mix_share("sc-surface", dark=dark, css_path=SCRIVENER_CSS)),
        "wash": mix(ink, paper, _mix_share("sc-wash", dark=dark, css_path=SCRIVENER_CSS)),
    }
    for name in _SCRIVENER_ENVIRONMENTS:
        backgrounds[f"env_{name}"] = mix(
            _token(f"sc-env-{name}", dark=dark, css_path=SCRIVENER_CSS), paper, 0.10
        )
    return {
        "muted": mix(ink, paper, _mix_share("sc-muted", dark=dark, css_path=SCRIVENER_CSS)),
        **backgrounds,
    }


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
def test_scrivener_muted_text_meets_aa_on_every_surface(dark: bool) -> None:
    mode = _scrivener_mode(dark=dark)
    for background in (
        "paper",
        "surface",
        "wash",
        *(f"env_{name}" for name in _SCRIVENER_ENVIRONMENTS),
    ):
        ratio = contrast(mode["muted"], mode[background])
        assert ratio >= AA_TEXT, f"muted on {background} is {ratio:.2f}:1"


def test_scrivener_muted_pins() -> None:
    assert _mix_share("sc-muted", css_path=SCRIVENER_CSS) == 0.72
    assert _mix_share("sc-muted", dark=True, css_path=SCRIVENER_CSS) == 0.68
    light = _scrivener_mode(dark=False)
    dark = _scrivener_mode(dark=True)
    assert round(contrast(light["muted"], light["paper"]), 2) == pytest.approx(6.14, abs=0.005)
    assert round(contrast(dark["muted"], dark["paper"]), 2) == pytest.approx(7.11, abs=0.005)


def test_scrivener_focus_ring_meets_the_non_text_floor() -> None:
    """The margin accent draws the focus ring; in dark mode it is mixed 40% toward #cfeccf."""
    light_ring = _token("sc-margin", css_path=SCRIVENER_CSS)
    dark_ring = mix(_token("sc-margin", dark=True, css_path=SCRIVENER_CSS), "#cfeccf", 0.4)
    assert contrast(light_ring, _token("sc-paper", css_path=SCRIVENER_CSS)) >= AA_NON_TEXT
    assert (
        contrast(dark_ring, _token("sc-paper", dark=True, css_path=SCRIVENER_CSS)) >= AA_NON_TEXT
    )


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
def test_scrivener_sortable_glyph_meets_the_non_text_floor(dark: bool) -> None:
    """Idle muted and active ink clear the 3:1 non-text floor on paper and surface."""
    css = SCRIVENER_CSS.read_text(encoding="utf-8")
    glyph = re.search(r"th\.sortable::after \{([^}]*)\}", css)
    assert glyph is not None and "var(--sc-muted)" in glyph.group(1), (
        "idle sort glyph no longer uses the muted token"
    )
    mode = _scrivener_mode(dark=dark)
    ink = _token("sc-ink", dark=dark, css_path=SCRIVENER_CSS)
    for ground in ("paper", "surface"):
        assert contrast(mode["muted"], mode[ground]) >= AA_NON_TEXT, (
            f"idle glyph on {ground} is {contrast(mode['muted'], mode[ground]):.2f}:1"
        )
        assert contrast(ink, mode[ground]) >= AA_NON_TEXT, (
            f"active glyph on {ground} is {contrast(ink, mode[ground]):.2f}:1"
        )


# The forest-green accent (--sc-link, same hue as --sc-margin) prints as link text on the
# page and its surfaces, and as the fence label. Each pair holds AA text contrast. Dark mode
# lifts the accent 40% toward a pale green (#cfeccf), matching the dark block of tailwind.css.


def _scrivener_accent(*, dark: bool) -> dict[str, str]:
    ink = _token("sc-ink", dark=dark, css_path=SCRIVENER_CSS)
    paper = _token("sc-paper", dark=dark, css_path=SCRIVENER_CSS)
    accent = _token("sc-link", dark=dark, css_path=SCRIVENER_CSS)
    if dark:
        accent = mix(accent, "#cfeccf", 0.4)
    return {
        "accent": accent,
        "paper": paper,
        "surface": mix(ink, paper, _mix_share("sc-surface", dark=dark, css_path=SCRIVENER_CSS)),
        # The .code-label ground is ink 8% over paper (the background in tailwind.css).
        "label_bg": mix(ink, paper, 0.08),
    }


# Each entry: (name, background token, light ratio, dark ratio). The ratios are the computed
# values rounded to two places, so a palette edit that moves a pair shows up here beside AA.
_SCRIVENER_ACCENT_PAIRS = [
    ("link_on_paper", "paper", 6.36, 7.81),
    ("link_on_surface", "surface", 5.88, 7.00),
    ("label_on_label_bg", "label_bg", 5.46, 6.47),
]


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
@pytest.mark.parametrize(
    ("pair", "background", "light_ratio", "dark_ratio"),
    _SCRIVENER_ACCENT_PAIRS,
    ids=[entry[0] for entry in _SCRIVENER_ACCENT_PAIRS],
)
def test_scrivener_accent_pairs_meet_aa(
    pair: str, background: str, light_ratio: float, dark_ratio: float, *, dark: bool
) -> None:
    """The forest-green links and fence label clear 4.5:1 on every ground, at the pinned ratio."""
    mode = _scrivener_accent(dark=dark)
    ratio = contrast(mode["accent"], mode[background])
    expected = dark_ratio if dark else light_ratio
    assert ratio >= AA_TEXT, f"{pair} {'dark' if dark else 'light'} is {ratio:.2f}:1"
    assert round(ratio, 2) == pytest.approx(expected, abs=0.005), f"{pair} is {ratio:.2f}:1"


def test_material_search_field_meets_aa() -> None:
    """The field placeholder is AA text and its border clears 3:1 on the green header."""
    primary = _token("bm-primary")
    on_primary = _token("bm-on-primary")
    border = mix(on_primary, primary, _mix_share("bm-search-border"))
    placeholder = mix(on_primary, primary, _mix_share("bm-search-placeholder"))
    assert contrast(border, primary) >= AA_NON_TEXT, f"border is {contrast(border, primary):.2f}:1"
    assert round(contrast(border, primary), 2) == pytest.approx(3.31, abs=0.005)
    assert contrast(placeholder, primary) >= AA_TEXT, (
        f"placeholder is {contrast(placeholder, primary):.2f}:1"
    )
    assert round(contrast(placeholder, primary), 2) == pytest.approx(4.65, abs=0.005)


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
def test_scrivener_search_field_meets_aa(dark: bool) -> None:
    """The header field placeholder is AA text and its border clears 3:1 on paper, both modes."""
    ink = _token("sc-ink", dark=dark, css_path=SCRIVENER_CSS)
    paper = _token("sc-paper", dark=dark, css_path=SCRIVENER_CSS)
    border = mix(ink, paper, _mix_share("sc-search-border", dark=dark, css_path=SCRIVENER_CSS))
    placeholder = mix(ink, paper, _mix_share("sc-muted", dark=dark, css_path=SCRIVENER_CSS))
    assert contrast(border, paper) >= AA_NON_TEXT, f"border is {contrast(border, paper):.2f}:1"
    assert contrast(placeholder, paper) >= AA_TEXT, (
        f"placeholder is {contrast(placeholder, paper):.2f}:1"
    )
    assert round(contrast(border, paper), 2) == pytest.approx(5.07 if dark else 3.59, abs=0.005)
    assert round(contrast(placeholder, paper), 2) == pytest.approx(
        7.11 if dark else 6.14, abs=0.005
    )


# The tooltip tooltips.js shows reads tokens from each theme's .tooltip rule: its text on the
# tooltip surface (AA text), the border against the page where the border separates the
# tooltip (3:1), and the abbr dotted underline as a non-text cue (3:1). Each is checked in
# both color modes, and the token is read from the rule so a restyle updates the pins.


def _rule_body(css_path: Path, selector_pattern: str) -> str:
    """The declaration block of the first rule whose selector matches ``selector_pattern``."""
    match = re.search(selector_pattern, css_path.read_text(encoding="utf-8"))
    assert match is not None, f"{css_path.name} has no rule matching {selector_pattern!r}"
    return match.group(1)


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
def test_material_tooltip_colors_meet_contrast(dark: bool) -> None:
    """Text on the tooltip surface clears AA; the border and the abbr underline clear 3:1."""
    tooltip = _rule_body(MATERIAL_CSS, r"\n  \.tooltip \{([^}]*)\}")
    abbr = _rule_body(MATERIAL_CSS, r"abbr\[title\],\n  abbr\[data-bartleby-title\] \{([^}]*)\}")
    assert "background: var(--bm-surface)" in tooltip and "color: var(--bm-text)" in tooltip
    assert "1px solid var(--bm-text-faint)" in tooltip
    assert "text-decoration-color: var(--bm-text-muted)" in abbr
    text = _token("bm-text", dark=dark)
    bg = _token("bm-bg", dark=dark)
    surface = mix(bg, WHITE if dark else BLACK, 0.94 if dark else 0.96)
    faint = mix(text, bg, _mix_share("bm-text-faint"))
    muted = mix(text, bg, _mix_share("bm-text-muted"))
    text_on_surface = contrast(text, surface)
    assert text_on_surface >= AA_TEXT, f"tooltip text is {text_on_surface:.2f}:1"
    assert round(text_on_surface, 2) == pytest.approx(14.77 if not dark else 11.05, abs=0.01)
    assert contrast(faint, bg) >= AA_NON_TEXT, f"tooltip border is {contrast(faint, bg):.2f}:1"
    assert contrast(muted, bg) >= AA_NON_TEXT, f"abbr underline is {contrast(muted, bg):.2f}:1"


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
def test_scrivener_tooltip_colors_meet_contrast(dark: bool) -> None:
    """Ink on the tooltip surface clears AA; the border and the abbr underline clear 3:1."""
    tooltip = _rule_body(SCRIVENER_CSS, r"\n  \.tooltip \{([^}]*)\}")
    abbr = _rule_body(SCRIVENER_CSS, r"abbr\[title\],\n  abbr\[data-bartleby-title\] \{([^}]*)\}")
    assert "background: var(--sc-surface)" in tooltip and "color: var(--sc-ink)" in tooltip
    assert "1px solid var(--sc-search-border)" in tooltip
    assert "text-decoration-color: var(--sc-muted)" in abbr
    ink = _token("sc-ink", dark=dark, css_path=SCRIVENER_CSS)
    paper = _token("sc-paper", dark=dark, css_path=SCRIVENER_CSS)
    surface = mix(ink, paper, _mix_share("sc-surface", dark=dark, css_path=SCRIVENER_CSS))
    border = mix(ink, paper, _mix_share("sc-search-border", dark=dark, css_path=SCRIVENER_CSS))
    muted = mix(ink, paper, _mix_share("sc-muted", dark=dark, css_path=SCRIVENER_CSS))
    ink_on_surface = contrast(ink, surface)
    assert ink_on_surface >= AA_TEXT, f"tooltip text is {ink_on_surface:.2f}:1"
    assert round(ink_on_surface, 2) == pytest.approx(13.99 if not dark else 12.73, abs=0.01)
    assert contrast(border, paper) >= AA_NON_TEXT, (
        f"tooltip border is {contrast(border, paper):.2f}:1"
    )
    assert contrast(muted, paper) >= AA_NON_TEXT, (
        f"abbr underline is {contrast(muted, paper):.2f}:1"
    )


# Code line numbers and the selected line. The inline number is drawn in the muted token on
# the code surface (AA text). A selected line takes a token-safe accent wash: every syntax
# token, the inherited code text, and the bold accent number all clear AA on it, and the
# marker glyph (the accent, non-text) clears 3:1. Each is read from the rule and the token,
# in both color modes, so a palette or tint change updates the pins here.


def _syntax_tokens(css_path: Path, *, dark: bool) -> list[str]:
    """Every ``--*-tok-*`` color in the light or dark block of a theme's tailwind.css."""
    block = _block(css_path, dark=dark)
    return re.findall(r"--\w+-tok-\w+:\s*(#[0-9a-f]{6})", block)


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
def test_material_line_number_uses_the_muted_token_on_the_code_surface(dark: bool) -> None:
    """The inline line number is the muted token, AA text on the code background both modes."""
    gutter = _rule_body(MATERIAL_CSS, r"\.highlight \[data-linenos\]::before \{([^}]*)\}")
    assert "color: var(--bm-text-muted)" in gutter
    mode = _material_mode(dark=dark)
    ratio = contrast(mode["muted"], mode["code_bg"])
    assert ratio >= AA_TEXT, f"line number is {ratio:.2f}:1"


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
def test_material_selected_line_keeps_tokens_and_number_at_aa(dark: bool) -> None:
    """Every syntax token and the bold accent number clear AA on the selected-line wash."""
    selected = _rule_body(
        MATERIAL_CSS, r"\.highlight \[id\^=\"__span-\"\]\.is-selected \{([^}]*)\}"
    )
    number = _rule_body(
        MATERIAL_CSS,
        r"\.highlight \[id\^=\"__span-\"\]\.is-selected \[data-linenos\]::before \{([^}]*)\}",
    )
    assert "background: var(--bm-code-sel)" in selected
    assert "color: var(--bm-accent)" in number and "font-weight: 700" in number
    accent = _token("bm-accent", dark=dark)
    tint = mix(accent, _token("bm-bg", dark=dark), _mix_share("bm-code-sel", dark=dark))
    code_text = mix(_token("bm-text", dark=dark), accent, 0.90 if not dark else 0.85)
    tokens = [*_syntax_tokens(MATERIAL_CSS, dark=dark), code_text]
    lowest = min(contrast(token, tint) for token in tokens)
    assert lowest >= AA_TEXT, f"lowest token on the selection is {lowest:.2f}:1"
    assert round(lowest, 2) == pytest.approx(4.63 if not dark else 4.85, abs=0.02)
    number_ratio = contrast(accent, tint)
    assert number_ratio >= AA_TEXT, f"selected number is {number_ratio:.2f}:1"
    assert round(number_ratio, 2) == pytest.approx(4.63 if not dark else 6.74, abs=0.02)


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
def test_scrivener_line_number_uses_the_muted_token_on_the_code_surface(dark: bool) -> None:
    """The inline line number is the muted token, AA text on the code wash both modes."""
    gutter = _rule_body(SCRIVENER_CSS, r"\.highlight \[data-linenos\]::before \{([^}]*)\}")
    assert "color: var(--sc-muted)" in gutter
    mode = _scrivener_mode(dark=dark)
    ratio = contrast(mode["muted"], mode["wash"])
    assert ratio >= AA_TEXT, f"line number is {ratio:.2f}:1"


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
def test_scrivener_selected_line_keeps_tokens_and_number_at_aa(dark: bool) -> None:
    """Every syntax token and the bold margin-accent number clear AA on the selected wash."""
    selected = _rule_body(
        SCRIVENER_CSS, r"\.highlight \[id\^=\"__span-\"\]\.is-selected \{([^}]*)\}"
    )
    number = _rule_body(
        SCRIVENER_CSS,
        r"\.highlight \[id\^=\"__span-\"\]\.is-selected \[data-linenos\]::before \{([^}]*)\}",
    )
    assert "background: var(--sc-code-sel)" in selected
    assert "color: var(--sc-margin)" in number and "font-weight: 700" in number
    margin = _token("sc-margin", dark=dark, css_path=SCRIVENER_CSS)
    if dark:
        # The dark --sc-margin is the base green mixed 40% toward a pale green, as the
        # dark block of tailwind.css defines it and the accent test reads it.
        margin = mix(margin, "#cfeccf", 0.4)
    ink = _token("sc-ink", dark=dark, css_path=SCRIVENER_CSS)
    paper = _token("sc-paper", dark=dark, css_path=SCRIVENER_CSS)
    muted = mix(ink, paper, _mix_share("sc-muted", dark=dark, css_path=SCRIVENER_CSS))
    tint = mix(margin, paper, _mix_share("sc-code-sel", dark=dark, css_path=SCRIVENER_CSS))
    tokens = [*_syntax_tokens(SCRIVENER_CSS, dark=dark), ink, muted]
    lowest = min(contrast(token, tint) for token in tokens)
    assert lowest >= AA_TEXT, f"lowest token on the selection is {lowest:.2f}:1"
    assert round(lowest, 2) == pytest.approx(4.85 if not dark else 4.82, abs=0.02)
    number_ratio = contrast(margin, tint)
    assert number_ratio >= AA_TEXT, f"selected number is {number_ratio:.2f}:1"
    assert round(number_ratio, 2) == pytest.approx(5.50 if not dark else 6.12, abs=0.02)


@pytest.mark.parametrize(
    ("css_path", "token"),
    [(MATERIAL_CSS, "--bm-text-muted"), (SCRIVENER_CSS, "--sc-muted")],
    ids=["material", "scrivener"],
)
def test_figcaption_is_the_muted_text_token(css_path: Path, token: str) -> None:
    """A figure caption is muted text, which the muted pins above hold at AA on the page."""
    css = css_path.read_text(encoding="utf-8")
    caption = re.search(r"\.prose figcaption \{([^}]*)\}", css)
    assert caption is not None, "no figcaption rule"
    assert f"color: var({token});" in caption.group(1)


@pytest.mark.parametrize("css_path", [MATERIAL_CSS, SCRIVENER_CSS], ids=["material", "scrivener"])
def test_figure_alignment_stays_off_the_wrapped_content(css_path: Path) -> None:
    """A figure sets no text-align, which a captioned code block or table would inherit.

    The image centers by its own margins and only the caption centers its text.
    """
    css = css_path.read_text(encoding="utf-8")
    figure = re.search(r"\.prose figure \{([^}]*)\}", css)
    caption = re.search(r"\.prose figcaption \{([^}]*)\}", css)
    assert caption is not None
    assert figure is None or "text-align" not in figure.group(1)
    assert "text-align: center;" in caption.group(1)


# markwright buttons and annotations. Each theme's rule names the tokens, and the pair is
# computed from the palette in both color modes and pinned, so a restyle or a palette edit
# shows up here beside the AA floor. The popover reuses the tooltip's colors.


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
def test_material_button_and_annotation_colors_meet_aa(dark: bool) -> None:
    """Button text, the annotation marker, and popover text clear AA in both modes."""
    button = _rule_body(MATERIAL_CSS, r"\n  a\.mw-button \{([^}]*)\}")
    primary_button = _rule_body(MATERIAL_CSS, r"\n  a\.mw-button\.mw-button-primary \{([^}]*)\}")
    marker = _rule_body(MATERIAL_CSS, r"\n  \.prose a\.mw-annotation \{([^}]*)\}")
    open_marker = _rule_body(MATERIAL_CSS, r"\n  \.prose a\.mw-annotation\.is-open \{([^}]*)\}")
    popover = _rule_body(MATERIAL_CSS, r"\n  \.annotation-popover \{([^}]*)\}")
    assert "color: var(--bm-text)" in button and "solid var(--bm-text)" in button
    assert "background: var(--bm-primary)" in primary_button
    assert "color: var(--bm-on-primary)" in primary_button
    assert "background: var(--bm-primary)" in marker and "color: var(--bm-on-primary)" in marker
    assert "background: var(--bm-primary-dark)" in open_marker
    assert "background: var(--bm-surface)" in popover and "color: var(--bm-text)" in popover
    assert "1px solid var(--bm-text-faint)" in popover
    text = _token("bm-text", dark=dark)
    bg = _token("bm-bg", dark=dark)
    primary = _token("bm-primary")
    on_primary = _token("bm-on-primary")
    surface = mix(bg, WHITE if dark else BLACK, 0.94 if dark else 0.96)
    pairs = {
        "button text on page": (contrast(text, bg), 13.14 if dark else 16.10),
        "primary button text": (contrast(on_primary, primary), 5.04),
        "open marker text": (contrast(on_primary, mix(primary, BLACK, 0.8)), 7.10),
        "popover text": (contrast(text, surface), 11.05 if dark else 14.77),
    }
    for name, (ratio, pinned) in pairs.items():
        assert ratio >= AA_TEXT, f"{name} is {ratio:.2f}:1"
        assert round(ratio, 2) == pytest.approx(pinned, abs=0.01), f"{name} is {ratio:.2f}:1"
    faint = mix(text, bg, _mix_share("bm-text-faint"))
    assert contrast(faint, bg) >= AA_NON_TEXT, f"popover edge is {contrast(faint, bg):.2f}:1"


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
def test_scrivener_button_and_annotation_colors_meet_aa(dark: bool) -> None:
    """Button text, the annotation marker, and popover text clear AA in both modes."""
    button = _rule_body(SCRIVENER_CSS, r"\n  a\.mw-button \{([^}]*)\}")
    primary_button = _rule_body(SCRIVENER_CSS, r"\n  a\.mw-button\.mw-button-primary \{([^}]*)\}")
    marker = _rule_body(SCRIVENER_CSS, r"\n  \.prose a\.mw-annotation \{([^}]*)\}")
    open_marker = _rule_body(SCRIVENER_CSS, r"\n  \.prose a\.mw-annotation\.is-open \{([^}]*)\}")
    popover = _rule_body(SCRIVENER_CSS, r"\n  \.annotation-popover \{([^}]*)\}")
    assert "color: var(--sc-ink)" in button and "solid var(--sc-ink)" in button
    assert "background: var(--sc-margin)" in primary_button
    assert "color: var(--sc-paper)" in primary_button
    assert "background: var(--sc-margin)" in marker and "color: var(--sc-paper)" in marker
    assert "background: var(--sc-ink)" in open_marker
    assert "background: var(--sc-surface)" in popover and "color: var(--sc-ink)" in popover
    assert "1px solid var(--sc-search-border)" in popover
    ink = _token("sc-ink", dark=dark, css_path=SCRIVENER_CSS)
    paper = _token("sc-paper", dark=dark, css_path=SCRIVENER_CSS)
    # The margin accent is the link green's hue, lifted toward #cfeccf in dark mode.
    accent = _scrivener_accent(dark=dark)["accent"]
    surface = mix(ink, paper, _mix_share("sc-surface", dark=dark, css_path=SCRIVENER_CSS))
    border = mix(ink, paper, _mix_share("sc-search-border", dark=dark, css_path=SCRIVENER_CSS))
    pairs = {
        "button text on paper": (contrast(ink, paper), 14.20 if dark else 15.13),
        "primary button text": (contrast(paper, accent), 7.81 if dark else 6.36),
        "open marker text": (contrast(paper, ink), 14.20 if dark else 15.13),
        "popover text": (contrast(ink, surface), 12.73 if dark else 13.99),
    }
    for name, (ratio, pinned) in pairs.items():
        assert ratio >= AA_TEXT, f"{name} is {ratio:.2f}:1"
        assert round(ratio, 2) == pytest.approx(pinned, abs=0.01), f"{name} is {ratio:.2f}:1"
    assert contrast(border, paper) >= AA_NON_TEXT, (
        f"popover edge is {contrast(border, paper):.2f}:1"
    )
