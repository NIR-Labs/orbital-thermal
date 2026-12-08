"""Shared chart colors and axis styling."""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")

SERIES = ["#257de0", "#f47230", "#00b894"]  # validated categorical slots 1-3
INK, INK_2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"


def style(ax):
    """Light grid, no top/right spines, muted ticks."""
    ax.grid(True, color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(AXIS)
    ax.tick_params(colors=INK_2, which="both")


def save(fig, path):
    path = Path(path)
    path.parent.mkdir(exist_ok=True)
    fig.savefig(path, dpi=150, facecolor="white")
    print(f"\nwrote {path}")
