"""Shared figure style: legible in print and in grayscale (markers and hatches carry meaning, not colour alone)."""

import os
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
OUT = ROOT / "figures"

INK = "#1a1a1a"
GRID = "#d0d0d0"
DARK, MID, LIGHT, PALE = "#1f3b73", "#4f7cc4", "#9db8e3", "#e3ebf7"
ACCENT = "#b5472f"
HATCHES = ["", "//", "..", "xx", "\\\\", "oo"]

# Poster mode: FIG_SCALE=1.7 FIG_SUFFIX=_poster scales every font and figure size and writes <name>_poster.{svg,png}.
SCALE = float(os.environ.get("FIG_SCALE", "1"))
SUFFIX = os.environ.get("FIG_SUFFIX", "")
_figure = plt.figure


def _scaled_figure(*args, figsize=None, **kwargs):
    if figsize is not None:
        figsize = (figsize[0] * (1 + (SCALE - 1) * 0.45), figsize[1] * (1 + (SCALE - 1) * 0.6))
    return _figure(*args, figsize=figsize, **kwargs)


plt.figure = _scaled_figure
plt.rcParams.update({
    "font.size": 12 * SCALE, "axes.titlesize": 13 * SCALE, "axes.labelsize": 12 * SCALE,
    "xtick.labelsize": 11 * SCALE, "ytick.labelsize": 11 * SCALE, "legend.fontsize": 10 * SCALE, "axes.edgecolor": INK, "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
    "axes.spines.top": False, "axes.spines.right": False, "svg.fonttype": "none", "svg.hashsalt": "cs2680-final-project", "font.family": ["Helvetica", "Arial", "DejaVu Sans"],
})


def save(fig, name: str) -> None:
    # no date stamp, so rebuilding from the same data gives byte-identical files
    fig.savefig(OUT / f"{name}{SUFFIX}.svg", bbox_inches="tight", metadata={"Date": None})
    fig.savefig(OUT / f"{name}{SUFFIX}.png", dpi=200, bbox_inches="tight")
    plt.close(fig)
