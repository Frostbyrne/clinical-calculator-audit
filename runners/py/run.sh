#!/usr/bin/env bash
# Usage: run.sh <cases.json> <outdir>
# Creates (once) a venv under /tmp/clincalc-runPy/venv with the pinned libraries,
# then evaluates every case with every Python library. See NOTES.md.
set -euo pipefail
if [ $# -ne 2 ]; then echo "usage: $0 <cases.json> <outdir>" >&2; exit 2; fi
HERE="$(cd "$(dirname "$0")" && pwd)"
CASES="$(realpath "$1")"; OUT="$(realpath -m "$2")"
BASE="${CLINCALC_RUNPY_DIR:-/tmp/clincalc-runPy}"
VENV="$BASE/venv"
HEVAL_COMMIT=539b7e8fb13bac5f64ae7bd550fc85d21d2a55d4
NICE=(nice -n 19); [ -e /sys/devices/system/cpu/cpu7 ] && NICE+=(taskset -c 6,7)
export PIP_CACHE_DIR="$BASE/pipcache"

if [ ! -x "$VENV/bin/python" ]; then
  mkdir -p "$BASE"
  "${NICE[@]}" python3 -m venv "$VENV"
  "${NICE[@]}" "$VENV/bin/pip" install -q --only-binary :all: setuptools
  "${NICE[@]}" "$VENV/bin/pip" install -q --only-binary :all: -r "$HERE/requirements.txt"
fi
if ! "$VENV/bin/python" -I -c "import heval" 2>/dev/null; then
  rm -rf "$BASE/src/heval"; mkdir -p "$BASE/src/heval"
  git -C "$BASE/src/heval" init -q
  "${NICE[@]}" git -C "$BASE/src/heval" fetch -q --depth 1 https://github.com/radioxoma/heval.git "$HEVAL_COMMIT"
  git -C "$BASE/src/heval" checkout -q FETCH_HEAD
  "${NICE[@]}" "$VENV/bin/pip" install -q --no-deps --no-build-isolation "$BASE/src/heval"
fi
mkdir -p "$OUT"
cd /tmp   # run from a neutral cwd; -I keeps cwd and user site off sys.path
HEVAL_COMMIT="$HEVAL_COMMIT" "${NICE[@]}" "$VENV/bin/python" -I "$HERE/runner.py" "$CASES" "$OUT"
