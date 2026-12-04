# Printing the poster

**File:** `poster/poster.pdf`, one page, 2592 × 1728 pt = **36 × 24 in, landscape**.
- **Size.** The staff announcement specifies a 24 × 36 in poster but not its orientation, so this version is
  landscape.
- **Layout.** It was laid out at this size (`poster/build_poster.py`), not shrunk from a larger design. Each figure is
  placed at its design width, which was checked in the rendered page (34.3, 12.9 and 12.0 in), so the sizes below are
  the printed sizes.
- **Content.** The whole project: one coding agent with two decision points (during coding, v5; at submission, v1 to
  v4), then the key result of each and the takeaways. The previous versions are in `poster/backup-*/`; the version
  before this redesign is `poster/backup-v3-36x24/`.

**Print settings**
- **Scale.** 100% (actual size). Turn off "fit to page" and "shrink to printable area".
- **Paper.** 36 × 24 in landscape, or 24 × 36 in rotated 90 degrees: same sheet, same result.
- **Fonts.** Helvetica Neue, embedded as TrueType. Colors are muted pastels, and every chart still reads in grayscale
  because markers differ by shape or fill.
- **QR code.** 2.2 in square, bottom right, with a white quiet zone. It encodes
  `https://github.com/FelixYifeiWang/cs2680-final-project`; the rendered PDF was checked to decode to that URL.

**Printed text sizes** (from `poster/font-sizes.json`):

| Element | Size |
|---|---|
| Title | 48 pt |
| Submission chart: row labels | 30 pt |
| Submission chart: tick labels | 28 pt |
| During-coding chart: row labels | 26 pt |
| Submission chart: axis title; section titles; architecture panel titles | 26 pt |
| During-coding chart: tick labels | 24 pt |
| During-coding chart: column titles and values | 22 pt |
| Architecture lane and main labels | 22 pt |
| Body text, subtitle | 20 pt |
| Submission chart: point labels; architecture card titles | 20 pt |
| Setup chips; architecture chips and panel subtitles | 18 pt |
| Architecture card details | 17 pt |
| Captions, notes, chart sub-labels | 16 pt |
| References | 13 pt |
| Footer (smallest text on the page) | 12 pt |

**Course rule.** "Include at least one figure that is legible from two meters away." The two result charts print
their row labels at 26 to 30 pt and their values and ticks at 22 to 28 pt.

Rebuild with `uv run --group figures python poster/build_poster.py && bash poster/render.sh`.
