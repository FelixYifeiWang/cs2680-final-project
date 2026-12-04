# Printing the poster

**File:** `poster/poster.pdf`, one page, 2592 × 1728 pt = **36 × 24 in, landscape**.
- **Size.** The staff announcement specifies a 24 × 36 in poster but not its orientation, so this version is
  landscape.
- **Layout.** It was laid out at this size (`poster/build_poster.py`), not shrunk from a larger design.

**Print settings**
- **Scale.** 100% (actual size). Turn off "fit to page" and "shrink to printable area".
- **Paper.** 36 × 24 in landscape, or 24 × 36 in rotated 90 degrees: same sheet, same result.
- **Fonts.** Helvetica Neue, embedded as TrueType. Colors are muted pastels, and every chart still reads in grayscale
  because markers differ by shape.
- **QR code.** 2.2 in square, bottom right, with a white quiet zone. It encodes
  `https://github.com/FelixYifeiWang/cs2680-final-project`; the printed copy was checked to decode to that URL.

**Printed text sizes**, measured from the PDF:

| Element | Size |
|---|---|
| Title | 48 pt |
| Main result chart: row labels | 30 pt |
| Main result chart: tick labels | 28 pt |
| Main result chart: axis title | 26 pt |
| Section titles | 26 pt |
| Architecture lane labels | 24 pt |
| Speed chart: ticks and axis titles | 22 pt |
| Body text | 20 pt |
| Speed chart: point labels | 20 pt |
| Measured and estimated notes | 18 pt |
| Architecture tags | 18 pt |
| Captions | 16 pt |
| Architecture notes | 16 pt |
| References | 13 pt |
| Footer (smallest text on the page) | 12 pt |

**Course rule.** "Include at least one figure that is legible from two meters away." The main result chart ("Only
sending it back once helped consistently") prints its labels at 26 to 30 pt for this.

The design sizes are recorded in `poster/font-sizes.json`. Rebuild with
`uv run --group figures python poster/build_poster.py && bash poster/render.sh`.
