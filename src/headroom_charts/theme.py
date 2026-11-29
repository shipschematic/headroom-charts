"""Selectable palettes for dark and light terminal backgrounds.

``dark`` is the original brand palette. ``light`` keeps the same accents but
darkens every foreground role, because the original's ivory text disappears on
a white or grey terminal: panel ``style`` values paint a foreground, not a
background fill, so nothing shields the text from the terminal theme.
"""

from __future__ import annotations

from headroom_charts import app

ROLES = (
    "HARVEST",
    "ESPRESSO",
    "RUST",
    "MAROON",
    "IVORY",
    "TEXT_FG",
    "HEADER_FG",
    "HEADER_BG",
    "MODEL_FG",
)

# Captured at import, before any theme is applied, so `dark` restores the
# original constants without restating their hexes here.
DARK = {role: getattr(app, role) for role in ROLES}

# Ivory header background instead of maroon: dark text on light ivory reads at
# 10.67:1, and every foreground stays dark against a white backdrop.
LIGHT = {
    "HARVEST": "#7A5410",
    "ESPRESSO": "#432818",
    "RUST": "#99582A",
    "MAROON": "#6F1D1B",
    "IVORY": "#432818",
    "TEXT_FG": "#432818",
    "HEADER_FG": "#432818",
    "HEADER_BG": "#EFE3D2",
    "MODEL_FG": "#6F1D1B",
}

PALETTES = {"dark": DARK, "light": LIGHT}


def set_theme(name: str) -> None:
    """Apply a named palette to the renderer module."""
    if name not in PALETTES:
        raise ValueError(f"unknown theme {name!r}: choose from {', '.join(PALETTES)}")
    for role, color in PALETTES[name].items():
        setattr(app, role, color)
