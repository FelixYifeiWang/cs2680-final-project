"""Figure: the experiment design. One unmodified run to its first submission, a saved state (messages, counters,
container), then every configuration resumes from that identical state. v1 gates (judges) and v2 gates (critic,
verified probes, restarts) are shown side by side. No data.
Run: uv run --group figures python figures/fig_design.py -> figures/fig_design.{svg,png}
"""

from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
from style import SCALE, INK, LIGHT, MID, PALE, plt, save


def box(ax, x, y, w, h, text, face=PALE, size=10.0, bold=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08", fc=face, ec=INK, lw=1.1))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=size, color=INK,
            fontweight="bold" if bold else "normal", wrap=True)


def arrow(ax, x0, y0, x1, y1):
    ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=12, color=INK, lw=1.1))


def main():
    fig, ax = plt.subplots(figsize=(13, 6.2))
    ax.set_xlim(0, 13)
    ax.set_ylim(0, 6.2)
    ax.axis("off")
    box(ax, 0.2, 2.6, 2.3, 1.1, "SWE-bench Verified task\nissue text only", LIGHT)
    arrow(ax, 2.5, 3.15, 3.0, 3.15)
    box(ax, 3.0, 2.45, 2.6, 1.4, "mini-SWE-agent 2.4.6\nGPT-5.4 mini\nruns to its FIRST\nsubmission", MID, bold=True)
    arrow(ax, 5.6, 3.15, 6.1, 3.15)
    box(ax, 6.1, 2.45, 2.3, 1.4, "Pause + save state\nmessages, counters,\nbudget, container\n(docker commit)", PALE)
    ax.text(7.25, 2.15, "every arm resumes from\nthe identical state", ha="center", va="top", fontsize=9 * SCALE, style="italic")
    v1 = ["A  accept (unmodified)", "R  reject once (published)", "B  judge the evidence",
          "C  rule picks 1 check, judge", "D  model picks 1 check, judge"]
    v2 = ["K  published critic: run probes,\n    return its feedback", "E2  return only verified failures",
          "RK  return once; critic feedback\n    if it objects", "FR  fresh restart with facts",
          "R2 / K0  ablations"]
    ax.text(10.65, 6.05, "v1 (frozen): Jev or OpenAI Decisions as judge", ha="center", fontsize=10 * SCALE, fontweight="bold")
    for i, t in enumerate(v1):
        y = 5.35 - i * 0.52
        box(ax, 9.0, y, 3.3, 0.42, t, PALE if i > 1 else LIGHT, size=9)
        arrow(ax, 8.4, 3.15, 9.0, y + 0.21)
    ax.text(10.65, 2.62, "v2 (new): evidence, repair, restart", ha="center", fontsize=10 * SCALE, fontweight="bold")
    for i, t in enumerate(v2):
        y = 1.95 - i * 0.47
        box(ax, 9.0, y, 3.3, 0.40, t, PALE, size=8.5)
        arrow(ax, 8.4, 3.15, 9.0, y + 0.20)
    ax.text(0.2, 1.5, "Graded afterwards, in a separate process, by the\nSWE-bench harness: every final patch and every\n"
                      "checkpoint (each submission a gate saw). Agents,\njudges, critic and checks never see reference\n"
                      "patches or hidden tests.", fontsize=9.5 * SCALE, va="top", color=INK)
    save(fig, "fig_design")


if __name__ == "__main__":
    main()
