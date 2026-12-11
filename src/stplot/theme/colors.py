"""Backend-neutral colour utilities (WCAG contrast) shared by every plot template."""

from __future__ import annotations

from matplotlib.colors import to_rgb

DARK_TEXT = "#111111"
LIGHT_TEXT = "#ffffff"


def relative_luminance(color: str) -> float:
    """WCAG 2.x relative luminance (0 = black, 1 = white) of any Matplotlib colour spec."""

    def _lin(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (_lin(c) for c in to_rgb(color))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(color_a: str, color_b: str) -> float:
    """WCAG contrast ratio between two colours (1.0 – 21.0; text needs >= 4.5, large >= 3)."""
    la, lb = sorted((relative_luminance(color_a), relative_luminance(color_b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def contrast_text_color(
    background: str, *, dark: str = DARK_TEXT, light: str = LIGHT_TEXT, fallback: str = DARK_TEXT
) -> str:
    """Return whichever of ``dark`` / ``light`` text has the higher WCAG contrast on ``background``.

    Unlike a fixed brightness cut-off, this picks dark text on mid-tone fills such as the
    sky-blue band A or coral band D, where white text falls below WCAG AA. Unparseable
    colours return ``fallback``.
    """
    try:
        to_rgb(background)
    except (ValueError, TypeError):
        return fallback
    if contrast_ratio(background, dark) >= contrast_ratio(background, light):
        return dark
    return light


# Hatch patterns for redundant (non-colour) category encoding, in category order. The
# first category stays solid so the dominant/best band reads as a plain fill.
CATEGORY_HATCHES: tuple[str, ...] = ("", "//", "..", "xx", "\\\\", "++", "oo", "--")


def category_hatches(n: int) -> list[str]:
    """Return ``n`` hatch patterns (cycling) for encoding categories without colour."""
    return [CATEGORY_HATCHES[i % len(CATEGORY_HATCHES)] for i in range(n)]


# How much lighter Interim results are drawn than Final ones (see tint_color).
INTERIM_TINT = 0.5
# Lighter still: the "partly" shades of a met / not-met colour (e.g. pair effects).
LIGHT_TINT = 0.6

# A different shape per water body on network maps (with the colour, so the map reads in
# greyscale and for colour-blind readers), and the marker area that makes them look equal.
WATER_BODY_MARKERS: dict[str, str] = {
    "River SoE": "o",
    "River impact": "^",
    "Lake": "s",
    "Estuary": "D",
    "Coastal": "P",
}
MARKER_AREA_SCALE: dict[str, float] = {"o": 1.0, "^": 1.35, "s": 1.0, "D": 0.88, "P": 1.75}


def tint_color(color: str, amount: float = 0.5) -> str:
    """Mix ``color`` with white: ``amount`` 0 keeps it, 1 gives white.

    Used for the lighter shade of a category, e.g. Interim results next to Final ones.
    """
    from matplotlib.colors import to_hex, to_rgb

    amount = min(max(float(amount), 0.0), 1.0)
    return to_hex([c + (1.0 - c) * amount for c in to_rgb(color)])
