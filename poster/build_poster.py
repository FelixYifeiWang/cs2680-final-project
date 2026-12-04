"""Build poster/poster.html, the print version: 36 x 24 in, landscape (the staff announcement specifies 24 x 36 in;
orientation was left open). Render it with poster/render.sh.

    uv run --group figures python poster/build_poster.py && bash poster/render.sh

Laid out at its actual print size, not shrunk from a larger design. Every SVG is drawn at 100 units per inch and placed
at an explicit width in inches, so font sizes are given in printed points (pt) and stay exact. The visuals are drawn from
the analysis CSVs, in the palette and characters of the walkthrough demo.
"""

import csv
import json
import math
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE_W, PAGE_H = 36, 24                                          # inches, landscape
INK, MUTED, FAINT, PAPER = "#2B2A28", "#8C857B", "#E7E1D6", "#FBF8F3"
SAGE, SKY, CLAY, SAND, LILAC, GREEN = "#B5CBAE", "#B3C8DE", "#E8BDA6", "#EEDDB3", "#CBC0DF", "#6E9C6A"
FONT = '"Helvetica Neue", Helvetica, Arial, sans-serif'          # static font: embeds cleanly for printing
UPI = 100                                                         # SVG units per printed inch
REPO_URL = "https://github.com/FelixYifeiWang/cs2680-final-project"   # public; verified to open without login
REPO_SHOWN = REPO_URL.removeprefix("https://")
QR_IN = 2.2                                                       # printed size of the QR code, inches

# Printed sizes in points. FIG_W are the printed widths in inches of the three visuals (also their column widths).
PT = {"title": 48, "subtitle": 20, "h2": 26, "h3": 16, "body": 20, "small": 16, "refs": 13, "footer": 12,
      "eff_row": 30, "eff_tick": 28, "eff_axis": 26, "eff_tag": 20,
      "spd_tick": 22, "spd_axis": 22, "spd_label": 20,
      "arch_lane": 24, "arch_main": 22, "arch_chip": 18, "arch_note": 16}
FIG_W = {"architecture": 25.4, "effects": 12.0, "speed": 10.4}
LEFT_W, FIND_W, GAP = 8.3, 10.7, 0.6


def qr_svg(url, size_in):
    """A QR code for url as crisp vector squares (segno's module matrix plus a 4-module quiet zone)."""
    import segno
    qr = segno.make(url, error="m")
    rows_, border = [list(r) for r in qr.matrix], 4
    n = len(rows_) + 2 * border
    path = []
    for y, row in enumerate(rows_):
        x = 0
        while x < len(row):
            if row[x]:
                start = x
                while x < len(row) and row[x]:
                    x += 1
                path.append(f"M{start + border} {y + border}h{x - start}v1h-{x - start}z")
            else:
                x += 1
    return (f'<svg viewBox="0 0 {n} {n}" style="width:{size_in}in;height:{size_in}in;display:block" shape-rendering="crispEdges" '
            f'xmlns="http://www.w3.org/2000/svg" role="img" aria-label="QR code: {escape(url)}"><rect width="{n}" height="{n}" fill="#fff"/>'
            f'<path d="{"".join(path)}" fill="{INK}"/></svg>')


def u(pt):
    """Points to SVG units at UPI units per inch."""
    return pt * UPI / 72


def rows(path):
    return list(csv.DictReader((ROOT / path).open()))


def t(x, y, s, pt, weight=400, fill=INK, anchor="start"):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{u(pt):.1f}" font-weight="{weight}" fill="{fill}" '
            f'text-anchor="{anchor}">{escape(s)}</text>')


def svg_open(name, h_in):
    w = FIG_W[name]
    return (f'<svg viewBox="0 0 {w * UPI:.0f} {h_in * UPI:.0f}" style="width:{w}in;height:{h_in}in;display:block" '
            f'xmlns="http://www.w3.org/2000/svg" font-family=\'{FONT}\'>')


# -- characters (static versions of the demo's) -------------------------------------------------------------------
def face(x, y, k):
    return (f'<circle cx="{x - 10 * k:.1f}" cy="{y:.1f}" r="{2.8 * k:.1f}" fill="{INK}"/><circle cx="{x + 10 * k:.1f}" cy="{y:.1f}" r="{2.8 * k:.1f}" fill="{INK}"/>'
            f'<path d="M {x - 6 * k:.1f} {y + 8 * k:.1f} Q {x:.1f} {y + 14 * k:.1f} {x + 6 * k:.1f} {y + 8 * k:.1f}" fill="none" stroke="{INK}" '
            f'stroke-width="{1.9 * k:.1f}" stroke-linecap="round"/>')


def head(kind, x, y, k):
    sw = f'stroke="{INK}" stroke-width="{2.2 * k:.1f}"'
    if kind == "coder":
        body = f'<rect x="{x - 36 * k:.1f}" y="{y - 36 * k:.1f}" width="{72 * k:.1f}" height="{72 * k:.1f}" rx="{18 * k:.1f}" fill="{SAGE}" {sw}/>'
    elif kind == "model":
        body = (f'<circle cx="{x}" cy="{y}" r="{38 * k:.1f}" fill="{SKY}" {sw}/><line x1="{x}" y1="{y - 38 * k:.1f}" x2="{x}" '
                f'y2="{y - 50 * k:.1f}" {sw}/><circle cx="{x}" cy="{y - 53 * k:.1f}" r="{4 * k:.1f}" fill="{SKY}" {sw}/>')
    elif kind == "rule":
        body = f'<rect x="{x - 30 * k:.1f}" y="{y - 38 * k:.1f}" width="{60 * k:.1f}" height="{76 * k:.1f}" rx="{10 * k:.1f}" fill="{SAND}" {sw}/>'
    elif kind == "check":
        pts = " ".join(f"{x + 38 * k * math.cos(math.pi / 6 + i * math.pi / 3):.1f},{y + 38 * k * math.sin(math.pi / 6 + i * math.pi / 3):.1f}"
                       for i in range(6))
        body = f'<polygon points="{pts}" fill="{CLAY}" {sw}/>'
    else:  # evaluator
        body = f'<rect x="{x - 34 * k:.1f}" y="{y - 40 * k:.1f}" width="{68 * k:.1f}" height="{80 * k:.1f}" rx="{34 * k:.1f}" fill="{LILAC}" {sw}/>'
    return body + face(x, y - 6 * k, k)


def chip(x, y, label, kind, pt):
    """Tag beside a character: 'choose' (picking a check) or 'judge' (judging readiness)."""
    s = u(pt)
    w = len(label) * s * 0.55 + 2.5 * s
    fill, stroke = ("#FFFFFF", CLAY) if kind == "choose" else (SKY, INK)
    a, b = x + 0.62 * s, x + 1.3 * s                                                       # icon span
    icon = (f'<g stroke="{INK}" stroke-width="2.2" stroke-linecap="round"><line x1="{a:.1f}" y1="{y - 0.26 * s:.1f}" x2="{b:.1f}" y2="{y - 0.26 * s:.1f}"/>'
            f'<line x1="{a:.1f}" y1="{y:.1f}" x2="{b:.1f}" y2="{y:.1f}"/><line x1="{a:.1f}" y1="{y + 0.26 * s:.1f}" x2="{a + 0.4 * s:.1f}" y2="{y + 0.26 * s:.1f}"/></g>'
            if kind == "choose" else
            f'<g fill="none" stroke="{INK}" stroke-width="2.2"><rect x="{a:.1f}" y="{y - 0.04 * s:.1f}" width="{0.68 * s:.1f}" height="{0.34 * s:.1f}" rx="2"/>'
            f'<line x1="{(a + b) / 2:.1f}" y1="{y - 0.04 * s:.1f}" x2="{(a + b) / 2:.1f}" y2="{y - 0.3 * s:.1f}"/><circle cx="{(a + b) / 2:.1f}" cy="{y - 0.42 * s:.1f}" r="{0.13 * s:.1f}"/></g>')
    return (f'<rect x="{x:.1f}" y="{y - 0.85 * s:.1f}" width="{w:.1f}" height="{1.7 * s:.1f}" rx="{0.85 * s:.1f}" fill="{fill}" '
            f'stroke="{stroke}" stroke-width="2.2"/>' + icon + t(x + 1.6 * s, y + 0.36 * s, label, pt, 600))


def arrow(x1, y1, x2, y2, dashed=False):
    dash = ' stroke-dasharray="9 8"' if dashed else ""
    a = math.atan2(y2 - y1, x2 - x1)
    hx, hy = x2 - 14 * math.cos(a), y2 - 14 * math.sin(a)
    left, right = (hx + 7 * math.sin(a), hy - 7 * math.cos(a)), (hx - 7 * math.sin(a), hy + 7 * math.cos(a))
    return (f'<line x1="{x1}" y1="{y1}" x2="{hx:.1f}" y2="{hy:.1f}" stroke="{INK}" stroke-width="2.4"{dash}/>'
            f'<polygon points="{x2},{y2} {left[0]:.1f},{left[1]:.1f} {right[0]:.1f},{right[1]:.1f}" fill="{INK}"/>')


def tray(x, y):
    return f'<path d="M {x - 30} {y - 16} L {x - 24} {y + 12} L {x + 24} {y + 12} L {x + 30} {y - 16}" fill="#fff" stroke="{INK}" stroke-width="2.2"/>'


# -- the architecture illustration (25.4 in wide) -----------------------------------------------------------------
ARCH_H = 8.5


def architecture():
    g = [svg_open("architecture", ARCH_H)]
    cy = 440
    g.append(f'<rect x="40" y="{cy - 48}" width="68" height="92" rx="7" fill="#fff" stroke="{INK}" stroke-width="2.4"/>'
             + "".join(f'<line x1="56" y1="{cy - 22 + i * 17}" x2="{92 - (i % 2) * 6}" y2="{cy - 22 + i * 17}" stroke="{MUTED}" stroke-width="3"/>' for i in range(3)))
    g.append(t(74, cy + 84, "Issue", PT["arch_main"], 600, anchor="middle"))
    g.append(arrow(118, cy, 196, cy))
    g.append(head("coder", 268, cy, 1.25))
    g.append(t(268, cy + 86, "Coder", PT["arch_main"], 600, anchor="middle") + t(268, cy + 116, "GPT-5.4 mini", PT["arch_note"], fill=MUTED, anchor="middle"))
    g.append(arrow(330, cy, 448, cy))
    g.append(f'<line x1="480" y1="62" x2="480" y2="790" stroke="{INK}" stroke-width="2.2" stroke-dasharray="7 9"/>')
    g.append(t(480, 40, "First submission: state saved", PT["arch_main"], 600, anchor="middle"))
    g.append(t(480, 828, "every version resumes from this identical state", PT["arch_note"], fill=MUTED, anchor="middle"))
    lanes = [("Submit directly", []),
             ("Send it back once", [("sign", 930)]),
             ("A decision model judges", [("model-judge", 1620)]),
             ("A rule picks a check, then the model judges", [("rule-choose", 930), ("check", 1330), ("model-judge", 1620)]),
             ("The model picks a check, then judges", [("model-choose", 930), ("check", 1330), ("model-judge", 1620)])]
    ys, tray_x, k = [110, 262, 414, 566, 718], 2075, 0.82
    for (label, steps), y in zip(lanes, ys):
        ly = y + 26
        g.append(t(512, y - 34, label, PT["arch_lane"], 600))
        g.append(arrow(490, ly, tray_x - 48, ly) if not steps else
                 f'<line x1="490" y1="{ly}" x2="{tray_x - 48}" y2="{ly}" stroke="{FAINT}" stroke-width="3"/>')
        for kind, x in steps:
            if kind == "sign":
                g.append(f'<rect x="{x - 200}" y="{ly - 28}" width="400" height="56" rx="12" fill="{SAND}" stroke="{INK}" stroke-width="2.2"/>'
                         + t(x, ly + 8, "Not complete. Keep working.", PT["arch_chip"], 600, anchor="middle"))
                g.append(f'<path d="M {x - 200} {ly + 14} C {x - 320} {ly + 70}, 580 {ly + 70}, 500 {ly + 16}" fill="none" stroke="{INK}" '
                         f'stroke-width="2.2" stroke-dasharray="9 8"/>' + t(x + 222, ly + 8, "once; the next submission is final", PT["arch_note"], fill=MUTED))
            elif kind == "model-judge":
                g.append(head("model", x, ly, k) + chip(x + 46, ly, "judges readiness", "judge", PT["arch_chip"]))
            elif kind == "rule-choose":
                g.append(head("rule", x, ly - 2, k * 0.9) + chip(x + 40, ly, "picks a check", "choose", PT["arch_chip"]))
            elif kind == "model-choose":
                g.append(head("model", x, ly, k) + chip(x + 46, ly, "picks a check", "choose", PT["arch_chip"]))
            elif kind == "check":
                g.append(head("check", x, ly - 2, k) + t(x + 44, ly + 8, "runs it", PT["arch_chip"], 600))
        g.append(tray(tray_x, ly + 2))
    g.append(t(1666, ys[2] + 78, "if not ready: back to the agent", PT["arch_note"], fill=MUTED))
    g.append(t(1330, ys[3] + 80, "in a throwaway copy", PT["arch_note"], fill=MUTED, anchor="middle"))
    g.append(t(tray_x, ys[-1] + 88, "Submitted", PT["arch_main"], 600, anchor="middle"))
    g.append(f'<line x1="2170" y1="50" x2="2170" y2="800" stroke="{INK}" stroke-width="2.4" stroke-dasharray="12 10"/>')
    g.append('<rect x="2200" y="210" width="330" height="480" rx="36" fill="#F4F0F8"/>')
    g.append(arrow(2120, cy, 2290, cy, dashed=True))
    g.append(head("evaluator", 2365, 360, 1.3))
    g.append(t(2365, 474, "Independent", PT["arch_main"], 600, anchor="middle") + t(2365, 506, "evaluator", PT["arch_main"], 600, anchor="middle"))
    for i, s_ in enumerate(["grades each final", "patch afterwards", "with hidden tests;", "no version sees them"]):
        g.append(t(2365, 552 + i * 28, s_, PT["arch_note"], fill=MUTED, anchor="middle"))
    g.append("</svg>")
    return "".join(g)


# -- result visual 1: change in resolve rate versus submitting directly (12 in wide) ------------------------------
EFF_H = 8.9


def effects():
    v1 = {r["config"]: r for r in rows("figures/fig_v1_results.csv")}
    e2 = {r["config"]: r for r in rows("figures/fig_v2_results.csv")}
    pooled = next(r for r in rows("figures/fig_r_replication.csv") if r["comparison"].startswith("held-out pooled"))
    x0, x1, lo, hi = 470, 1160, -0.10, 0.25
    X = lambda v: x0 + (v - lo) / (hi - lo) * (x1 - x0)                                     # noqa: E731
    g = [svg_open("effects", EFF_H)]
    k1, k2 = ("d_resolve", "d_resolve_lo", "d_resolve_hi"), ("d_vs_A", "d_vs_A_lo", "d_vs_A_hi")
    groups = [(["Send back once"], [(v1["R"], k1, "o", GREEN, "first set"), (e2["R"], k2, "s", GREEN, "fresh set"),
                                    (pooled, ("mean_diff", "ci_low", "ci_high"), "d", GREEN, "pooled, post hoc")]),
              (["Model judges"], [(v1["B-jev"], k1, "o", SKY, "Jev"), (v1["B-oai"], k1, "s", SKY, "OpenAI")]),
              (["Rule picks check,", "model judges"], [(v1["C-jev"], k1, "o", SKY, "Jev"), (v1["C-oai"], k1, "s", SKY, "OpenAI")]),
              (["Model picks check,", "model judges"], [(v1["D-jev"], k1, "o", SKY, "Jev"), (v1["D-oai"], k1, "s", SKY, "OpenAI")]),
              (["Published critic"], [(e2["K"], k2, "o", LILAC, "fresh set")])]
    step, gap, y = 54, 30, 50
    layout = []
    for name, pts in groups:
        ys = [y + i * step for i in range(len(pts))]
        layout.append((name, pts, ys))
        y = ys[-1] + step + gap
    y_end = y - step - gap + 40
    for v in (-0.1, 0.0, 0.1, 0.2):
        dash = ' stroke-dasharray="10 9"' if v == 0 else ""
        g.append(f'<line x1="{X(v):.1f}" y1="14" x2="{X(v):.1f}" y2="{y_end}" stroke="{INK if v == 0 else FAINT}" '
                 f'stroke-width="{2.6 if v == 0 else 2}"{dash}/>')
        g.append(t(X(v), y_end + 46, f"{v:+.1f}" if v else "0", PT["eff_tick"], anchor="middle"))
    g.append(t((x0 + x1) / 2 - 30, y_end + 104, "Change in resolve rate vs submitting directly", PT["eff_axis"], 600, anchor="middle"))

    def mark(v, yy, shape, fill, big):
        r = 17 if big else 13
        if shape == "o":
            return f'<circle cx="{X(v):.1f}" cy="{yy}" r="{r}" fill="{fill}" stroke="{INK}" stroke-width="2.6"/>'
        if shape == "s":
            return f'<rect x="{X(v) - r:.1f}" y="{yy - r}" width="{2 * r}" height="{2 * r}" fill="{fill}" stroke="{INK}" stroke-width="2.6"/>'
        return (f'<polygon points="{X(v):.1f},{yy - r - 5} {X(v) + r + 5:.1f},{yy} {X(v):.1f},{yy + r + 5} {X(v) - r - 5:.1f},{yy}" '
                f'fill="{fill}" stroke="{INK}" stroke-width="2.6"/>')

    for gi, (name, pts, ys) in enumerate(layout):
        for (r, keys, shape, fill, tag), yy in zip(pts, ys):
            d, a, b = (float(r[kk]) for kk in keys)
            g.append(f'<line x1="{X(a):.1f}" y1="{yy}" x2="{X(b):.1f}" y2="{yy}" stroke="{INK}" stroke-width="{4 if shape == "d" else 3.4}"/>'
                     + mark(d, yy, shape, fill, shape == "d") + t(max(X(b), X(d)) + 26, yy + 9, tag, PT["eff_tag"], fill=MUTED))
        mid = (ys[0] + ys[-1]) / 2
        for j, line in enumerate(name):
            g.append(t(x0 - 36, mid + u(PT["eff_row"]) * 0.36 + (j - (len(name) - 1) / 2) * u(PT["eff_row"]) * 1.12,
                       line, PT["eff_row"], 600, anchor="end"))
        if gi < len(layout) - 1:
            sep = ys[-1] + (step + gap) / 2
            g.append(f'<line x1="10" y1="{sep:.1f}" x2="{x1}" y2="{sep:.1f}" stroke="{FAINT}" stroke-width="1.8"/>')
    g.append("</svg>")
    return "".join(g)


# -- result visual 2: the same narrow judgment, measured latency per call versus quality (10.4 in wide) ------------
SPD_H = 7.2


def speed():
    data = {r["judge"]: r for r in rows("figures/fig_v4_speed.csv")}
    x0, x1, y0, y1 = 150, 1010, 570, 36
    lx0, lx1, ylo, yhi = math.log10(0.015), math.log10(2.0), 0.85, 1.01
    X = lambda v: x0 + (math.log10(v) - lx0) / (lx1 - lx0) * (x1 - x0)                      # noqa: E731
    Y = lambda v: y0 - (v - ylo) / (yhi - ylo) * (y0 - y1)                                    # noqa: E731
    g = [svg_open("speed", SPD_H)]
    for v in (0.85, 0.90, 0.95, 1.00):
        g.append(f'<line x1="{x0}" y1="{Y(v):.1f}" x2="{x1}" y2="{Y(v):.1f}" stroke="{FAINT}" stroke-width="2"/>'
                 + t(x0 - 14, Y(v) + 10, f"{v:.2f}", PT["spd_tick"], anchor="end"))
    for v, s_ in ((0.03, "0.03"), (0.1, "0.1"), (0.3, "0.3"), (1.0, "1")):
        g.append(f'<line x1="{X(v):.1f}" y1="{y1}" x2="{X(v):.1f}" y2="{y0}" stroke="{FAINT}" stroke-width="2"/>'
                 + t(X(v), y0 + 40, s_, PT["spd_tick"], anchor="middle"))
    g.append(t((x0 + x1) / 2, y0 + 92, "Measured seconds per call (median, log scale)", PT["spd_axis"], 600, anchor="middle"))
    g.append(f'<text transform="translate(34 {(y0 + y1) / 2:.1f}) rotate(-90)" font-size="{u(PT["spd_axis"]):.1f}" font-weight="600" '
             f'fill="{INK}" text-anchor="middle">Balanced accuracy</text>')
    pts = [("jev", "o", SKY, "Jev", (22, 42)), ("oai", "s", SKY, "OpenAI Decisions", (22, 46)),
           ("llm-none", "t", SAGE, "GPT-5.4 mini, no reasoning", (-20, -32)), ("llm-med", "d", SAGE, "GPT-5.4 mini, medium", (-20, 54))]
    for key, shape, fill, label, (dx, dy) in pts:
        r = data[key]
        x, y = X(float(r["j1_latency_median_s"])), Y(float(r["j1_balanced_accuracy"]))
        g.append(f'<line x1="{x:.1f}" y1="{Y(float(r["j1_ci_low"])):.1f}" x2="{x:.1f}" y2="{Y(float(r["j1_ci_high"])):.1f}" stroke="{INK}" stroke-width="3"/>')
        if shape == "o":
            g.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="15" fill="{fill}" stroke="{INK}" stroke-width="2.6"/>')
        elif shape == "s":
            g.append(f'<rect x="{x - 14:.1f}" y="{y - 14:.1f}" width="28" height="28" fill="{fill}" stroke="{INK}" stroke-width="2.6"/>')
        elif shape == "t":
            g.append(f'<polygon points="{x:.1f},{y - 18:.1f} {x + 17:.1f},{y + 12:.1f} {x - 17:.1f},{y + 12:.1f}" fill="{fill}" stroke="{INK}" stroke-width="2.6"/>')
        else:
            g.append(f'<polygon points="{x:.1f},{y - 19:.1f} {x + 19:.1f},{y:.1f} {x:.1f},{y + 19:.1f} {x - 19:.1f},{y:.1f}" fill="{fill}" stroke="{INK}" stroke-width="2.6"/>')
        g.append(t(x + dx, y + dy, label, PT["spd_label"], anchor="end" if dx < 0 else "start"))
    rx, ry = X(0.02), Y(float(data["rule"]["j1_balanced_accuracy"]))
    g.append(f'<g stroke="{INK}" stroke-width="5" stroke-linecap="round"><line x1="{rx - 12:.1f}" y1="{ry - 12:.1f}" x2="{rx + 12:.1f}" y2="{ry + 12:.1f}"/>'
             f'<line x1="{rx - 12:.1f}" y1="{ry + 12:.1f}" x2="{rx + 12:.1f}" y2="{ry - 12:.1f}"/></g>' + t(rx + 26, ry + 9, "rule, no call", PT["spd_label"]))
    g.append("</svg>")
    return "".join(g)


def main():
    sp = {r["judge"]: r for r in rows("figures/fig_v4_speed.csv")}
    est = lambda k: float(sp[k]["est_j1_every_command_s_per_run"])                             # noqa: E731
    lat = lambda k: float(sp[k]["j1_latency_median_s"])                                        # noqa: E731
    auc = [float(sp[k]["ready_auroc_dev"]) for k in ("jev", "oai", "llm-none", "llm-med")]
    css = f"""@page {{ size: {PAGE_W}in {PAGE_H}in; margin: 0; }}
* {{ box-sizing: border-box; }}
html, body {{ margin: 0; width: {PAGE_W}in; height: {PAGE_H}in; overflow: hidden; background: {PAPER}; color: {INK}; font-family: {FONT}; }}
body {{ padding: 0.72in 0.85in 0.5in; display: flex; flex-direction: column; gap: 0.38in; }}
header h1 {{ font-size: {PT["title"]}pt; font-weight: 650; letter-spacing: -0.4pt; margin: 0; line-height: 1.1; }}
header p {{ font-size: {PT["subtitle"]}pt; color: {MUTED}; margin: 0.06in 0 0; }}
h2 {{ font-size: {PT["h2"]}pt; font-weight: 650; margin: 0 0 0.1in; letter-spacing: -0.2pt; line-height: 1.2; }}
h3 {{ font-size: {PT["h3"]}pt; font-weight: 650; color: {MUTED}; text-transform: uppercase; letter-spacing: 2pt; margin: 0 0 0.07in; }}
p, li {{ font-size: {PT["body"]}pt; line-height: 1.36; margin: 0; }}
ul {{ margin: 0; padding-left: 0.3in; }} li {{ margin-bottom: 0.06in; }}
.muted {{ color: {MUTED}; }} .small {{ font-size: {PT["small"]}pt; line-height: 1.4; }} .refs {{ font-size: {PT["refs"]}pt; line-height: 1.42; }}
.row1 {{ display: grid; grid-template-columns: {LEFT_W}in {FIG_W["architecture"]}in; gap: {GAP}in; align-items: start; }}
.row2 {{ display: grid; grid-template-columns: {FIG_W["effects"]}in {FIG_W["speed"]}in {FIND_W}in; gap: {GAP}in; align-items: start; }}
.stack > * + * {{ margin-top: 0.32in; }}
.note {{ border-left: 5px solid {FAINT}; padding-left: 0.18in; }} .est {{ border-left: 5px solid {CLAY}; padding-left: 0.18in; }}
.note, .est {{ font-size: {PT["small"] + 2}pt; line-height: 1.38; }}
.code {{ display: flex; gap: 0.3in; align-items: center; }} .url {{ font-size: {PT["body"]}pt; font-weight: 650; overflow-wrap: anywhere; margin-bottom: 0.08in; }}
footer {{ margin-top: auto; display: flex; justify-content: space-between; font-size: {PT["footer"]}pt; color: {MUTED}; }}"""
    html = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Judge, Check, or Send Back</title><style>
{css}
</style></head><body>
<header>
<h1>Judge, check, or send it back?</h1>
<p>What helps a coding agent when it says it is done. Felix Wang, CS2680, December 2026.</p>
</header>
<section class="row1">
<div class="stack">
<div><h3>Question</h3><p>When a coding agent submits a patch, should the harness accept it, judge the evidence, run
one more check, or send the work back? Can a decision model make such calls faster than an LLM?</p></div>
<div><h3>Gap</h3><ul>
<li>Published submit gates: about 29 tasks, no intervals [1].</li>
<li>None of the closest studies varied only the evidence, with the decision point and judge fixed [1-4].</li>
<li>Here: five versions from identical saved states, two decision APIs, and a breakdown into evidence, decision and
repair.</li></ul></div>
<div><h3>Setup</h3><ul>
<li>mini-SWE-agent with GPT-5.4 mini on SWE-bench Verified. Judges: Jev and OpenAI Decisions.</li>
<li>Two held-out sets of 20 tasks, 2 repeats each, frozen before running.</li>
<li>Tasks are the units: sign-flip tests and 95% task-bootstrap intervals.</li></ul></div>
</div>
<div><h2>Five versions, one shared agent. Only the step after the first submission changes.</h2>
{architecture()}</div>
</section>
<section class="row2">
<div><h2>Only sending it back once helped consistently</h2>
{effects()}
<p class="small muted">Lines: 95% task-bootstrap intervals. Each set alone, sending back once is not significant. Every
judged version's interval includes zero.</p></div>
<div><h2>Same narrow judgment: faster per call</h2>
<p class="small muted">"Did this command run a test?" on 232 held-out commands, labelled by tracing the run.</p>
{speed()}
<div class="stack" style="margin-top:0.12in">
<p class="note"><b>Measured per call.</b> Decision models {lat("jev"):.2f} to {lat("oai"):.2f} s; GPT-5.4 mini
{lat("llm-none"):.2f} to {lat("llm-med"):.2f} s. Equal quality was not established (margin 0.05).</p>
<p class="est"><b>Estimated per run, not measured.</b> On every Python command: {est("jev"):.1f} to {est("oai"):.1f} s versus
{est("llm-none"):.1f} to {est("llm-med"):.1f} s. This agent makes no such calls.</p>
</div></div>
<div class="stack">
<div><h3>Findings</h3><ul>
<li>Sending it back once was the one gain that replicated: +0.075 on each held-out set. Pooled post hoc: +0.075
[+0.025, +0.150], at about 2.2 times the cost.</li>
<li>Judging the evidence gave no reliable improvement, with or without a check.</li>
<li>Why: checks exposed 2 of 14 wrong first submissions, and returned patches were rarely fixed.</li>
<li>No judge was reliable at readiness (development states, AUROC {min(auc):.2f} to {max(auc):.2f}).</li></ul></div>
<div><h3>Follow-up: thinking level during coding</h3><ul>
<li>Held-out, 80 new tasks: fixed medium thinking solved 0.738 at $0.074 and 70 s per run; fixed high 0.725 at
$0.113 and 102 s.</li>
<li>Switching low and high per step, by a rule, Jev or OpenAI Decisions, solved 0.637 to 0.688. None of these
switches beat fixed medium.</li>
<li>A 55-task dev screen had the rule switch level with high; held-out did not confirm it.</li></ul></div>
<div><h3>Limitations</h3><ul>
<li>20 tasks per set: only large effects show.</li>
<li>One agent and one model family.</li>
<li>Hidden tests accept some incorrect patches [6].</li></ul></div>
<div><h3>References</h3><p class="refs">[1] Zhang et al., Rethinking Verification in Agent Harnesses, arXiv:2610.34577.
[2] ECLoop, arXiv:2607.28815. [3] Done, But Still Working, arXiv:2611.22901. [4] JevCoder, arXiv:2610.19596.
[5] Li, Fast Models, Slow Evidence, arXiv:2610.02267. [6] Wang, Pradel, Liu, ICSE 2026, arXiv:2503.15223.
[7] Jimenez et al., SWE-bench, ICLR 2024.</p></div>
<div class="code"><div>{qr_svg(REPO_URL, QR_IN)}</div><div><h3>Code and data</h3><p class="url">{REPO_SHOWN}</p>
<p class="small">Code, raw measurements, analysis and figure scripts, and how to reproduce every number.</p></div></div>
</div>
</section>
<footer><span>Code, data and full results: {REPO_SHOWN}</span>
<span>AI assistance is documented in the repository README.</span></footer>
</body></html>"""
    (ROOT / "poster/poster.html").write_text(html)
    (ROOT / "poster/font-sizes.json").write_text(json.dumps({"page_in": [PAGE_W, PAGE_H], "points": PT,
                                                            "figure_widths_in": FIG_W}, indent=1) + "\n")
    print(f"wrote poster/poster.html ({PAGE_W} x {PAGE_H} in) and poster/font-sizes.json")


if __name__ == "__main__":
    main()
