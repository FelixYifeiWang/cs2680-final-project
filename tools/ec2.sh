#!/usr/bin/env bash
# Remote runner helper (plain ssh + rsync).
#   tools/ec2.sh sync            copy the project (no .venv, no results) to the host
#   tools/ec2.sh setup           install the pinned environment there (uv sync)
#   tools/ec2.sh keys            copy ONLY the two provider keys (from $GATE_KEY_FILE) into ~/.config/jev-gate/keys.env (mode 600)
#   tools/ec2.sh run NAME CMD..  run CMD in the project dir under nohup; log to ~/jev-gate/logs/NAME.log
#   tools/ec2.sh log NAME        tail that log
#   tools/ec2.sh fetch           copy results/ back (after a key scan on the host)
set -euo pipefail
HOST=${GATE_HOST:-cs2680-project}       # an ssh alias for the run host
HERE=$(cd "$(dirname "$0")/.." && pwd)
REMOTE=jev-gate
case "${1:-}" in
  sync)
    rsync -az --delete --exclude .venv --exclude results --exclude logs --exclude __pycache__ --exclude .pytest_cache \
      "$HERE/" "$HOST:$REMOTE/" && ssh "$HOST" "mkdir -p $REMOTE/results $REMOTE/logs" ;;
  setup)
    ssh "$HOST" "cd $REMOTE && ~/.local/bin/uv sync && ~/.local/bin/uv run pytest -q" ;;
  keys)
    # Reads the local dotenv file named by GATE_KEY_FILE and sends only the two names the project uses, over ssh stdin
    # (never argv).
    : "${GATE_KEY_FILE:?set GATE_KEY_FILE to your local dotenv file}"
    GATE_KEY_FILE="$GATE_KEY_FILE" python3 - <<'PY' | ssh "$HOST" "umask 077 && mkdir -p ~/.config/jev-gate && cat > ~/.config/jev-gate/keys.env"
import os, re, pathlib
for line in pathlib.Path(os.environ["GATE_KEY_FILE"]).expanduser().read_text().splitlines():
    m = re.match(r"\s*(?:export\s+)?(OPENAI_API_KEY|TYPESAFE_API_KEY)\s*=", line)
    if m:
        print(line.strip())
PY
    ssh "$HOST" "ls -l ~/.config/jev-gate/keys.env | cut -c1-10" ;;
  run)
    name=$2; shift 2
    # cd first, then background only the nohup'd command: backgrounding a whole "cd && cmd" list keeps the
    # list's stdout (the ssh channel) open, and ssh never returns.
    ssh "$HOST" "cd $REMOTE; nohup env GATE_KEY_FILE=\$HOME/.config/jev-gate/keys.env ~/.local/bin/uv run $* \
      > logs/$name.log 2>&1 < /dev/null & echo started $name" ;;
  log)
    ssh "$HOST" "tail -n ${3:-40} $REMOTE/logs/$2.log" ;;
  fetch)
    ssh "$HOST" "cd $REMOTE && GATE_KEY_FILE=~/.config/jev-gate/keys.env ~/.local/bin/uv run python -c \
      'from gate.common import load_keys, files_with_keys, RESULTS; load_keys(); h = files_with_keys([RESULTS, __import__(\"pathlib\").Path(\"logs\")]); print(\"key hits:\", h); raise SystemExit(1 if h else 0)'"
    rsync -az "$HOST:$REMOTE/results/" "$HERE/results/" && rsync -az "$HOST:$REMOTE/logs/" "$HERE/results/logs/" ;;
  *) sed -n 2,9p "$0"; exit 1 ;;
esac
