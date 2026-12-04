#!/usr/bin/env bash
# Render the print version (36 x 24 in, landscape) to poster/poster.pdf, plus a PNG preview, with headless Chrome.
#   bash poster/render.sh
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
CHROME=${CHROME:-"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"}
"$CHROME" --headless=new --disable-gpu --no-pdf-header-footer --print-to-pdf="$HERE/poster.pdf" \
  "file://$HERE/poster.html" >/dev/null 2>&1
"$CHROME" --headless=new --disable-gpu --hide-scrollbars --window-size=3456,2304 --force-device-scale-factor=0.5 \
  --screenshot="$HERE/poster-preview.png" "file://$HERE/poster.html" >/dev/null 2>&1
ls -la "$HERE/poster.pdf" "$HERE/poster-preview.png"
