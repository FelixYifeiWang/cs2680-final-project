"""Build poster/poster.html, the print version: 36 x 24 in, landscape. Render it with poster/render.sh.

    uv run --group figures python poster/build_poster.py && bash poster/render.sh

The whole project on one page: one coding agent with two decision points (during coding, v5; at submission, v1 to v4),
drawn once with the shared parts in common, then the key results of each. Laid out at its actual print size: every SVG
is drawn at 100 units per inch and placed at an explicit width in inches, so font sizes are given in printed points (pt)
and stay exact. The visuals are drawn from the figure CSVs, in the palette and characters of the walkthrough demo.
The previous versions are in poster/backup-*/.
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
SAGE_TINT, SAND_TINT, LILAC_TINT = "#EEF3EB", "#F6F0E4", "#F4F0F8"
FONT = '"Helvetica Neue", Helvetica, Arial, sans-serif'          # static font: embeds cleanly for printing
UPI = 100                                                         # SVG units per printed inch
REPO_URL = "https://github.com/FelixYifeiWang/cs2680-final-project"   # public; verified to open without login
REPO_SHOWN = REPO_URL.removeprefix("https://")
QR_IN = 2.2                                                       # printed size of the QR code, inches

# Printed sizes in points. FIG_W are the printed widths in inches of the three visuals (also their column widths).
PT = {"title": 48, "subtitle": 20, "chip": 18, "h2": 26, "h3": 16, "body": 20, "small": 16, "refs": 13, "footer": 12,
      "eff_row": 30, "eff_tick": 28, "eff_axis": 26, "eff_tag": 20,
      "v5_head": 22, "v5_row": 26, "v5_value": 22, "v5_tick": 24, "v5_group": 16, "v5_note": 16,
      "arch_panel": 26, "arch_sub": 18, "arch_lane": 22, "arch_main": 22, "arch_card": 20, "arch_detail": 17,
      "arch_chip": 18, "arch_note": 16}
FIG_W = {"architecture": 34.3, "effects": 12.0, "v5": 12.9}
TAKE_W, GAP = 8.2, 0.6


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


def t(x, y, s, pt, weight=400, fill=INK, anchor="start", spacing=0.0):
    ls = f' letter-spacing="{spacing}"' if spacing else ""
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{u(pt):.1f}" font-weight="{weight}" fill="{fill}" '
            f'text-anchor="{anchor}"{ls}>{escape(s)}</text>')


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
    """Tag beside a character: 'judge' (judging readiness) or 'review' (a critic's review)."""
    s = u(pt)
    w = len(label) * s * 0.55 + 2.5 * s
    fill = SKY if kind == "judge" else "#FFFFFF"
    a, b = x + 0.62 * s, x + 1.3 * s                                                       # icon span
    icon = (f'<g fill="none" stroke="{INK}" stroke-width="2.2"><rect x="{a:.1f}" y="{y - 0.04 * s:.1f}" width="{0.68 * s:.1f}" height="{0.34 * s:.1f}" rx="2"/>'
            f'<line x1="{(a + b) / 2:.1f}" y1="{y - 0.04 * s:.1f}" x2="{(a + b) / 2:.1f}" y2="{y - 0.3 * s:.1f}"/><circle cx="{(a + b) / 2:.1f}" cy="{y - 0.42 * s:.1f}" r="{0.13 * s:.1f}"/></g>'
            if kind == "judge" else
            f'<g fill="none" stroke="{INK}" stroke-width="2.4" stroke-linecap="round"><circle cx="{a + 0.26 * s:.1f}" cy="{y - 0.1 * s:.1f}" r="{0.24 * s:.1f}"/>'
            f'<line x1="{a + 0.44 * s:.1f}" y1="{y + 0.08 * s:.1f}" x2="{b:.1f}" y2="{y + 0.34 * s:.1f}"/></g>')
    return (f'<rect x="{x:.1f}" y="{y - 0.85 * s:.1f}" width="{w:.1f}" height="{1.7 * s:.1f}" rx="{0.85 * s:.1f}" fill="{fill}" '
            f'stroke="{INK}" stroke-width="2.2"/>' + icon + t(x + 1.6 * s, y + 0.36 * s, label, pt, 600))


def arrow(x1, y1, x2, y2, dashed=False):
    dash = ' stroke-dasharray="9 8"' if dashed else ""
    a = math.atan2(y2 - y1, x2 - x1)
    hx, hy = x2 - 14 * math.cos(a), y2 - 14 * math.sin(a)
    left, right = (hx + 7 * math.sin(a), hy - 7 * math.cos(a)), (hx - 7 * math.sin(a), hy + 7 * math.cos(a))
    return (f'<line x1="{x1}" y1="{y1}" x2="{hx:.1f}" y2="{hy:.1f}" stroke="{INK}" stroke-width="2.4"{dash}/>'
            f'<polygon points="{x2},{y2} {left[0]:.1f},{left[1]:.1f} {right[0]:.1f},{right[1]:.1f}" fill="{INK}"/>')


def tray(x, y):
    return f'<path d="M {x - 30} {y - 16} L {x - 24} {y + 12} L {x + 24} {y + 12} L {x + 30} {y - 16}" fill="#fff" stroke="{INK}" stroke-width="2.2"/>'


def terminal(x, y):
    return (f'<rect x="{x - 48}" y="{y - 36}" width="96" height="72" rx="10" fill="#fff" stroke="{INK}" stroke-width="2.4"/>'
            + t(x - 30, y + 11, ">_", PT["arch_main"], 700))


def card(x, y, w, h, icon, title, lines):
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="18" fill="#fff" stroke="{FAINT}" stroke-width="2.6"/>', icon]
    top = y + (44 if len(lines) > 1 else 56)
    out.append(t(x + 170, top, title, PT["arch_card"], 650))
    out += [t(x + 170, top + 36 + 28 * i, s_, PT["arch_detail"], fill=MUTED) for i, s_ in enumerate(lines)]
    return "".join(out)


# -- the architecture: one agent, two decision points (34.3 in wide) ----------------------------------------------
ARCH_H = 7.3


def architecture():
    g = [svg_open("architecture", ARCH_H)]
    my = 425                                                                                # the main flow line
    # the issue
    g.append(f'<rect x="20" y="{my - 46}" width="68" height="92" rx="7" fill="#fff" stroke="{INK}" stroke-width="2.4"/>'
             + "".join(f'<line x1="36" y1="{my - 20 + i * 17}" x2="{72 - (i % 2) * 6}" y2="{my - 20 + i * 17}" stroke="{MUTED}" stroke-width="3"/>' for i in range(3)))
    g.append(t(54, my + 82, "Issue", PT["arch_main"], 600, anchor="middle"))

    # decision point 1: during coding (v5)
    g.append(f'<rect x="150" y="8" width="1570" height="712" rx="36" fill="{SAGE_TINT}"/>')
    g.append(arrow(98, my, 186, my))
    g.append(t(190, 72, "During coding (v5)", PT["arch_panel"], 650))
    g.append(t(190, 112, "Before each coding-model call, a router picks low or high thinking.", PT["arch_sub"], fill=MUTED))
    g.append(f'<rect x="190" y="140" width="770" height="520" rx="26" fill="none" stroke="{INK}" stroke-width="2.2" stroke-dasharray="7 9"/>')
    g.append(t(215, 172, "ROUTER", PT["arch_note"], 650, fill=MUTED, spacing=3))
    lmh = "".join(f'<rect x="{222 + i * 44}" y="{262 - 20}" width="38" height="40" rx="8" fill="{f}" stroke="{INK}" stroke-width="2.2"/>'
                  + t(241 + i * 44, 262 + 8, s_, PT["arch_note"], 700, anchor="middle")
                  for i, (s_, f) in enumerate([("L", SAGE_TINT), ("M", SAGE), ("H", GREEN)]))
    g.append(card(210, 192, 730, 140, lmh, "Fixed thinking", ["the same level on every call"]))
    g.append(card(210, 352, 730, 140, head("rule", 290, 422, 0.66), "Rule switch",
                  ["high on the first call and after a failed", "command or a Python run; low otherwise"]))
    g.append(card(210, 512, 730, 140, head("model", 290, 586, 0.66), "Jev or OpenAI Decisions switch",
                  ["“Does the next step need careful reasoning?”", "high if P(yes) ≥ 0.5; low otherwise"]))
    g.append(arrow(962, my, 1124, my) + t(1043, my - 18, "low or high", PT["arch_chip"], 650, anchor="middle"))
    g.append(head("coder", 1200, my, 1.1))
    g.append(t(1200, my + 82, "Coder", PT["arch_main"], 600, anchor="middle")
             + t(1200, my + 110, "GPT-5.4 mini", PT["arch_note"], fill=MUTED, anchor="middle"))
    g.append(arrow(1250, my, 1398, my))
    g.append(terminal(1450, my) + t(1450, my + 82, "runs a command", PT["arch_chip"], 600, anchor="middle"))
    g.append(f'<path d="M 1450 {my + 96} L 1450 {my + 168} Q 1450 {my + 190} 1428 {my + 190}" fill="none" stroke="{INK}" stroke-width="2.4"/>'
             + arrow(1428, my + 190, 964, my + 190) + t(1200, my + 226, "repeat until it submits", PT["arch_note"], fill=MUTED, anchor="middle"))
    g.append(t(190, 700, "v1 to v4 coded at fixed medium thinking.", PT["arch_note"], fill=MUTED))

    # decision point 2: at submission (v1 to v4)
    g.append(f'<rect x="1790" y="8" width="1180" height="712" rx="36" fill="{SAND_TINT}"/>')
    g.append(arrow(1500, my, 1838, my) + t(1650, my - 18, "submits", PT["arch_chip"], 650, anchor="middle"))
    g.append(t(1830, 72, "At submission (v1 to v4)", PT["arch_panel"], 650))
    g.append(t(1830, 112, "Accept, send back, or judge? Every policy resumes from one saved state.", PT["arch_sub"], fill=MUTED))
    g.append(f'<line x1="1840" y1="160" x2="1840" y2="672" stroke="{INK}" stroke-width="2.2" stroke-dasharray="7 9"/>')
    tray_x = 2900
    lanes = [(208, "Submit directly", "the unmodified agent"),
             (350, "Send it back once [1]", ""),
             (494, "A decision model judges", ""),
             (636, "An LLM critic reviews [1]", "")]
    for i, (ly, label, note) in enumerate(lanes):
        lw = len(label) * u(PT["arch_lane"]) * 0.56
        g.append(t(1868, ly - 36, label, PT["arch_lane"], 650) + (t(1868 + lw + 24, ly - 36, note, PT["arch_note"], fill=MUTED) if note else ""))
        g.append(arrow(1850, ly, tray_x - 46, ly) if i == 0 else
                 f'<line x1="1850" y1="{ly}" x2="{tray_x - 46}" y2="{ly}" stroke="{FAINT}" stroke-width="3"/>')
        g.append(tray(tray_x, ly + 2))
    ly = lanes[1][0]
    g.append(f'<rect x="2060" y="{ly - 26}" width="400" height="52" rx="12" fill="{SAND}" stroke="{INK}" stroke-width="2.2"/>'
             + t(2260, ly + 8, "Not complete. Keep working.", PT["arch_chip"], 600, anchor="middle")
             + t(2482, ly + 8, "the next submission is final", PT["arch_note"], fill=MUTED))
    g.append(f'<path d="M 2060 {ly + 14} C 1950 {ly + 66}, 1930 {ly + 66}, 1852 {ly + 18}" fill="none" stroke="{INK}" '
             f'stroke-width="2.2" stroke-dasharray="9 8"/>')
    ly = lanes[2][0]
    g.append(head("check", 2010, ly - 2, 0.62) + t(2048, ly + 8, "one check", PT["arch_chip"], 600))
    g.append(t(2040, ly + 56, "optional; rule- or model-picked", PT["arch_note"], fill=MUTED, anchor="middle"))
    g.append(head("model", 2500, ly, 0.78) + chip(2544, ly, "judges readiness", "judge", PT["arch_chip"]))
    g.append(t(2640, ly + 56, "Jev or OpenAI Decisions; not ready: back to the agent", PT["arch_note"], fill=MUTED, anchor="middle"))
    ly = lanes[3][0]
    g.append(head("coder", 2010, ly, 0.72) + chip(2052, ly, "reviews the patch", "review", PT["arch_chip"])
             + t(2412, ly + 8, "objections go back as feedback", PT["arch_note"], fill=MUTED))
    g.append(t(1830, 704, "v5 runs submitted directly.", PT["arch_note"], fill=MUTED))

    # shared evaluator
    g.append(f'<rect x="3010" y="150" width="410" height="550" rx="36" fill="{LILAC_TINT}"/>')
    g.append(arrow(2944, my, 3092, my, dashed=True))
    g.append(head("evaluator", 3215, 300, 1.25))
    g.append(t(3215, 410, "Independent", PT["arch_main"], 600, anchor="middle") + t(3215, 442, "evaluator", PT["arch_main"], 600, anchor="middle"))
    for i, s_ in enumerate(["hidden tests grade", "each final patch", "after the run; no", "policy sees them"]):
        g.append(t(3215, 500 + i * 28, s_, PT["arch_note"], fill=MUTED, anchor="middle"))
    g.append("</svg>")
    return "".join(g)


# -- result visual 1: at submission, change in resolve rate versus submitting directly (12 in wide) ----------------
EFF_H = 8.3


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


# -- result visual 2: during coding, solve rate, cost and runtime per arm (12.6 in wide) ---------------------------
V5_H = 8.3


def v5_effort():
    d = {r["arm"]: r for r in rows("figures/fig_v5_effort.csv")}
    g = [svg_open("v5", V5_H)]
    label_end, s0, s1, num_x = 320, 352, 604, 620                                        # solve-rate column
    c0, c_max, w0, w_max = 760, 150, 1040, 130                                            # cost and runtime bars
    S = lambda v: s0 + (v - 0.55) / (0.80 - 0.55) * (s1 - s0)                               # noqa: E731
    names = {"L": "Low", "M": "Medium", "H": "High", "RS": "Rule", "JS": "Jev", "OS": "OpenAI Decisions"}
    groups = [("FIXED THINKING", ["L", "M", "H"], 150), ("SWITCH LOW OR HIGH, DECIDED BY", ["RS", "JS", "OS"], 500)]
    step = 104
    g.append(t(s0, 40, "Solve rate", PT["v5_head"], 650) + t(c0, 40, "Cost per run", PT["v5_head"], 650)
             + t(w0, 40, "Runtime per run", PT["v5_head"], 650))
    g.append(f'<circle cx="{s0 + 12}" cy="70" r="11" fill="{SAGE}" stroke="{INK}" stroke-width="2.2"/>'
             + t(s0 + 32, 77, "held-out", PT["v5_note"], fill=MUTED)
             + f'<circle cx="{s0 + 140}" cy="70" r="14" fill="none" stroke="{INK}" stroke-width="2.4"/>'
             + t(s0 + 162, 77, "dev screen", PT["v5_note"], fill=MUTED))
    y_top, y_bot = 92, groups[1][2] + 2 * step + 44
    for v in (0.6, 0.7, 0.8):
        g.append(f'<line x1="{S(v):.1f}" y1="{y_top}" x2="{S(v):.1f}" y2="{y_bot}" stroke="{FAINT}" stroke-width="2"/>'
                 + t(S(v), y_bot + 40, f"{v:.1f}", PT["v5_tick"], anchor="middle"))
    for x in (c0, w0):
        g.append(f'<line x1="{x}" y1="{y_top}" x2="{x}" y2="{y_bot}" stroke="{INK}" stroke-width="2.2"/>')
    cmax = max(float(r["cost_heldout"]) for r in d.values())
    wmax = max(float(r["wall_heldout"]) for r in d.values())
    for gi, (caption, arms, y0) in enumerate(groups):
        g.append(t(10, y0 - 46, caption, PT["v5_group"], 650, fill=MUTED, spacing=2.5))
        for i, arm in enumerate(arms):
            r, y = d[arm], y0 + i * step
            best = arm == "M"
            fill = GREEN if best else (SAGE if r["group"] == "fixed" else SKY)
            if best:
                g.append(f'<rect x="0" y="{y - 44}" width="{FIG_W["v5"] * UPI:.0f}" height="88" rx="16" fill="{SAGE_TINT}"/>')
            sub = f'high on {float(r["high_share_heldout"]):.0%} of calls' if r["group"] == "switch" else ""
            g.append(t(label_end, y + (2 if sub else 10), names[arm], PT["v5_row"], 700 if best else 600, anchor="end"))
            if sub:
                g.append(t(label_end, y + 32, sub, PT["v5_note"], fill=MUTED, anchor="end"))
            sh, sd = float(r["solve_heldout"]), float(r["solve_dev"])
            g.append(f'<circle cx="{S(sd):.1f}" cy="{y}" r="19" fill="none" stroke="{INK}" stroke-width="2.6"/>'
                     f'<circle cx="{S(sh):.1f}" cy="{y}" r="13" fill="{fill}" stroke="{INK}" stroke-width="2.6"/>')
            g.append(t(num_x, y + 8, f"{sh:.3f}", PT["v5_value"], 700 if best else 400))
            cost, wall = float(r["cost_heldout"]), float(r["wall_heldout"])
            for x, v, vmax, wmax_, label in ((c0, cost, cmax, c_max, f"${cost:.3f}"), (w0, wall, wmax, w_max, f"{wall:.0f} s")):
                ln = v / vmax * wmax_
                g.append(f'<rect x="{x}" y="{y - 20}" width="{ln:.1f}" height="40" rx="6" fill="{fill}" stroke="{INK}" stroke-width="2.2"/>'
                         + t(x + ln + 12, y + 8, label, PT["v5_value"], 700 if best else 400))
        if gi == 0:
            g.append(f'<line x1="10" y1="{y0 + 2 * step + 46}" x2="{FIG_W["v5"] * UPI - 10:.0f}" y2="{y0 + 2 * step + 46}" stroke="{FAINT}" stroke-width="1.8"/>')
    g.append("</svg>")
    return "".join(g)


def main():
    v5 = {r["arm"]: r for r in rows("figures/fig_v5_effort.csv")}
    hi_d, hi_lo, hi_hi = (float(v5["H"][k]) for k in ("d_vs_M", "d_vs_M_lo", "d_vs_M_hi"))
    sw = sorted(float(v5[a]["d_vs_M"]) for a in ("RS", "JS", "OS"))
    m_vs_h = float(v5["M"]["cost_heldout"]) / float(v5["H"]["cost_heldout"])
    css = f"""@page {{ size: {PAGE_W}in {PAGE_H}in; margin: 0; }}
* {{ box-sizing: border-box; }}
html, body {{ margin: 0; width: {PAGE_W}in; height: {PAGE_H}in; overflow: hidden; background: {PAPER}; color: {INK}; font-family: {FONT}; }}
body {{ padding: 0.7in 0.85in 0.5in; display: flex; flex-direction: column; gap: 0.5in; }}
header h1 {{ font-size: {PT["title"]}pt; font-weight: 650; letter-spacing: -0.4pt; margin: 0; line-height: 1.1; }}
header p {{ font-size: {PT["subtitle"]}pt; color: {MUTED}; margin: 0.06in 0 0; }}
.chips {{ display: flex; flex-wrap: wrap; gap: 0.14in; margin-top: 0.2in; }}
.chips span {{ font-size: {PT["chip"]}pt; border: 2.5px solid {FAINT}; border-radius: 999px; padding: 0.05in 0.2in; background: #fff; }}
h2 {{ font-size: {PT["h2"]}pt; font-weight: 650; margin: 0 0 0.16in; letter-spacing: -0.2pt; line-height: 1.2; }}
h3 {{ font-size: {PT["h3"]}pt; font-weight: 650; color: {MUTED}; text-transform: uppercase; letter-spacing: 2pt; margin: 0 0 0.07in; }}
p, li {{ font-size: {PT["body"]}pt; line-height: 1.36; margin: 0; }}
ul {{ margin: 0; padding-left: 0.3in; }} li {{ margin-bottom: 0.08in; }}
.muted {{ color: {MUTED}; }} .small {{ font-size: {PT["small"]}pt; line-height: 1.4; }} .refs {{ font-size: {PT["refs"]}pt; line-height: 1.42; }}
.row2 {{ display: grid; grid-template-columns: {FIG_W["v5"]}in {FIG_W["effects"]}in {TAKE_W}in; gap: {GAP}in; align-items: start; }}
.stack > * + * {{ margin-top: 0.3in; }}
.caption {{ margin-top: 0.12in; }}
.code {{ display: flex; gap: 0.3in; align-items: center; }} .url {{ font-size: {PT["body"]}pt; font-weight: 650; margin-bottom: 0.08in; }}
footer {{ margin-top: auto; display: flex; justify-content: space-between; font-size: {PT["footer"]}pt; color: {MUTED}; }}"""
    html = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Judge, Send Back, or Think Harder</title><style>
{css}
</style></head><body>
<header>
<h1>Judge, send back, or think harder?</h1>
<p>Decision models at two points in a coding agent: before each coding step, and when it says it is done. Felix Wang,
CS2680, December 2026.</p>
<div class="chips"><span>mini-SWE-agent 2.4.6</span><span>GPT-5.4 mini</span><span>SWE-bench Verified [7]</span>
<span>Decision models: Jev and OpenAI Decisions</span><span>Tasks are the units: sign-flip tests, 95% task-bootstrap intervals</span>
<span>Settings frozen before every held-out run</span></div>
</header>
<section><h2>One coding agent, two decision points</h2>
{architecture()}</section>
<section class="row2">
<div><h2>During coding: fixed medium was the best setting tested</h2>
{v5_effort()}
<p class="small muted caption">Filled dots and bars: 80 held-out tasks, one run each, frozen before running. Rings: the
55-task dev screen, used only to choose. Paired with fixed medium, high differs by {hi_d:+.3f} [{hi_lo:+.3f},
{hi_hi:+.3f}], and the switches by {sw[0]:+.3f} to {sw[-1]:+.3f}.</p></div>
<div><h2>At submission: only sending it back once helped consistently</h2>
{effects()}
<p class="small muted caption">Lines: 95% task-bootstrap intervals; 20 held-out tasks × 2 repeats per set. On either set
alone, sending back once is not significant. Every judged version's interval includes zero.</p></div>
<div class="stack">
<div><h3>Takeaways</h3><ul>
<li><b>During coding,</b> none of the tested low/high switches beat fixed medium thinking, which matched fixed high at
{m_vs_h:.2f} times the cost.</li>
<li><b>At submission,</b> sending the work back once was the one gain that replicated: +0.075 on each held-out set, at
about 2.2 times the cost.</li>
<li>Judging readiness, by Jev, OpenAI Decisions or a reproduced critic, gave no reliable gain. Checks exposed 2 of 14
wrong first submissions.</li>
<li>Decision calls were fast (0.05 to 0.14 s) and cheap, but in these tests no decision-model policy beat a simple fixed
one.</li></ul></div>
<div><h3>Limits</h3><ul>
<li>20 tasks per submission set; 80 tasks, one run each, during coding. Effects of a few points cannot be ruled
out.</li>
<li>One agent and one model family; one switch threshold.</li>
<li>Hidden tests accept some incorrect patches [6].</li></ul></div>
<div><h3>Related work and references</h3><p class="refs">[1] Zhang et al., Rethinking Verification in Agent Harnesses,
arXiv:2610.34577. [2] ECLoop, arXiv:2607.28815. [3] Done, But Still Working, arXiv:2611.22901. [4] JevCoder,
arXiv:2610.19596. [5] Li, Fast Models, Slow Evidence, arXiv:2610.02267. [6] Wang, Pradel, Liu, ICSE 2026,
arXiv:2503.15223. [7] Jimenez et al., SWE-bench, ICLR 2024.</p></div>
<div class="code"><div>{qr_svg(REPO_URL, QR_IN)}</div><div><h3>Code and data</h3>
<p class="url">github.com/FelixYifeiWang/<br>cs2680-final-project</p>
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
