"""Light and dark colours of the dashboard. Page and text colours are repeated in .streamlit/config.toml."""

from __future__ import annotations

import colorsys
import math
from dataclasses import dataclass

from .clubs import Club
from .plotting import GRID, TEXT, TEXT_SECONDARY

MIN_CONTRAST = 3  # WCAG minimum for graphical elements
MIN_LINE_DISTANCE = 0.35  # in RGB space, where black and white are 1.73 apart


def _rgb(color: str) -> tuple[float, ...]:
    return tuple(int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))


def _luminance(color: str) -> float:
    red, green, blue = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in _rgb(color))
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast(first: str, second: str) -> float:
    """WCAG contrast ratio between two colours, from 1 to 21."""
    low, high = sorted((_luminance(first), _luminance(second)))
    return (high + 0.05) / (low + 0.05)


@dataclass(frozen=True)
class Theme:
    dark: bool
    background: str
    card: str
    text: str
    text_secondary: str
    text_faint: str
    grid: str
    control: str
    control_hover: str
    control_active: str
    logo_filter: str  # CSS filter for crests and league logos

    def css_variables(self) -> str:
        names = ("card", "text", "text_secondary", "text_faint", "grid", "control", "control_hover", "control_active",
                 "logo_filter")
        return ":root {" + "".join(f"--{name.replace('_', '-')}:{getattr(self, name)};" for name in names) + "}"

    def visible(self, color: str) -> str:
        """A club or league colour that stands out from the page.

        The stored colours already suit a white page. On a dark one, black and grey
        tones turn light, and dark colours get lighter while keeping their hue.
        """
        if not self.dark or contrast(color, self.background) >= MIN_CONTRAST:
            return color
        red, green, blue = _rgb(color)
        if max(red, green, blue) - min(red, green, blue) < 0.06:
            return self.text
        hue, lightness, saturation = colorsys.rgb_to_hls(red, green, blue)
        while contrast(color, self.background) < MIN_CONTRAST:
            lightness += 0.01
            color = "#" + "".join(f"{round(c * 255):02x}" for c in colorsys.hls_to_rgb(hue, lightness, saturation))
        return color

    def line_colors(self, club: Club) -> tuple[str, str]:
        """Primary and secondary club colour for two lines in one chart."""
        primary, secondary = self.visible(club.primary), self.visible(club.secondary)
        # Lightening can bring two shades close together; the second line then takes the text colour
        if self.dark and math.dist(_rgb(primary), _rgb(secondary)) < MIN_LINE_DISTANCE:
            secondary = self.text
        return primary, secondary


LIGHT = Theme(dark=False, background="#ffffff", card="#ffffff", text=TEXT, text_secondary=TEXT_SECONDARY,
              text_faint="#8a8a8a", grid=GRID, control="#ededeb", control_hover="#e3e3e0", control_active="#ffffff",
              logo_filter="none")
DARK = Theme(dark=True, background="#161616", card="#1e1e1d", text="#ededeb", text_secondary="#a6a6a2",
             text_faint="#7d7d79", grid="#323230", control="#2a2a28", control_hover="#353532", control_active="#4a4a46",
             # A thin light outline keeps black and navy crests visible
             logo_filter="drop-shadow(0 0 1px rgba(255,255,255,.9)) drop-shadow(0 0 1px rgba(255,255,255,.5))")
