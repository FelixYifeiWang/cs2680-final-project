#!/usr/bin/env bash
# Rebuild every figure from committed data (no API, no Docker): report/blog size, then the poster sizes the poster
# uses, then refresh the blog copies if a blog/ folder exists.   bash figures/build_all.sh
set -euo pipefail
cd "$(dirname "$0")"
for f in fig_*.py; do uv run --group figures python "$f" > /dev/null 2>&1 || { echo "failed: $f"; exit 1; }; done
for spec in fig_v1_diagnosis:2.3 fig_r_replication:3.0 fig_v4_speed:3.0; do
  FIG_SCALE=${spec##*:} FIG_SUFFIX=_poster uv run --group figures python "${spec%%:*}.py" > /dev/null 2>&1
done
if [ -d ../blog ]; then for svg in ../blog/fig_*.svg; do [ -e "$svg" ] && cp "$(basename "$svg")" "$svg"; done; fi
echo "figures rebuilt"
