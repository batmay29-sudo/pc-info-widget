"""Dark red on black theme."""

from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont

BACKGROUND = "#000000"
TEXT = "#B83232"
TEXT_MUTED = "#8B2525"
TEXT_BRIGHT = "#D64545"
ACCENT = "#7A1F1F"
BORDER = "#B83232"
BORDER_WIDTH = 2
CORNER_RADIUS = 18

# Squared, blocky faces first; each falls back to whatever is installed.
FONT_STACK = (
    "Bahnschrift SemiBold",
    "Bahnschrift",
    "Segoe UI Black",
    "Arial Black",
    "Segoe UI",
)
FONT_FAMILY = FONT_STACK[-1]

# Fraction of the clock's line height removed so the digits stack tightly.
CLOCK_TIGHTEN = 0.28

SIZE_TIME = 17
SIZE_WEEKDAY = 12
SIZE_SECTION = 11
SIZE_BODY = 11
SIZE_SMALL = 9

FONT_TIME = (FONT_FAMILY, SIZE_TIME, "bold")
FONT_WEEKDAY = (FONT_FAMILY, SIZE_WEEKDAY, "bold")
FONT_SECTION = (FONT_FAMILY, SIZE_SECTION, "bold")
FONT_BODY = (FONT_FAMILY, SIZE_BODY)
FONT_SMALL = (FONT_FAMILY, SIZE_SMALL)


def resolve_fonts(root: tk.Misc) -> None:
    """Pick the first installed family in FONT_STACK; fonts vary per machine."""
    global FONT_FAMILY, FONT_TIME, FONT_WEEKDAY, FONT_SECTION, FONT_BODY, FONT_SMALL

    available = set(tkfont.families(root))
    for family in FONT_STACK:
        if family in available:
            FONT_FAMILY = family
            break

    FONT_TIME = (FONT_FAMILY, SIZE_TIME, "bold")
    FONT_WEEKDAY = (FONT_FAMILY, SIZE_WEEKDAY, "bold")
    FONT_SECTION = (FONT_FAMILY, SIZE_SECTION, "bold")
    FONT_BODY = (FONT_FAMILY, SIZE_BODY)
    FONT_SMALL = (FONT_FAMILY, SIZE_SMALL)
