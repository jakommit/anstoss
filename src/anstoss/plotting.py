"""A consistent, calm plot style for all notebooks."""

from __future__ import annotations

import matplotlib.pyplot as plt

# Fixed colour order – always assign colours in this order
BLUE = "#257de0"
ORANGE = "#f47230"
AQUA = "#00b894"
GRAY = "#9c9c9c"
TEXT = "#191919"
TEXT_SECONDARY = "#666666"
GRID = "#e6e6e6"

# Match results: fresh but not neon traffic-light tones; a second kind of win gets the lighter green
WIN = "#16a765"
WIN_LIGHT = "#72dba0"
DRAW = "#f7ac1e"
LOSS = "#e8474c"

RESULT_COLORS = {"H": WIN, "D": DRAW, "A": WIN_LIGHT}  # home win, draw, away win


def apply_style() -> None:
    plt.rcParams.update({
        "figure.figsize": (10, 4.5),
        "figure.dpi": 110,
        "axes.facecolor": "white",
        "axes.edgecolor": GRID,
        "axes.labelcolor": TEXT_SECONDARY,
        "axes.titlecolor": TEXT,
        "axes.titlesize": 13,
        "axes.titleweight": "bold",
        "axes.titlelocation": "left",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "axes.grid.axis": "y",
        "grid.color": GRID,
        "grid.linewidth": 0.8,
        "xtick.color": TEXT_SECONDARY,
        "ytick.color": TEXT_SECONDARY,
        "lines.linewidth": 2,
        "lines.markersize": 6,
        "legend.frameon": False,
        "font.size": 10,
    })
