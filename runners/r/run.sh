#!/usr/bin/env bash
# Usage: run.sh <cases.json> <outdir>
# Runs the R runner (run.R) for admiral, clinPK, kidney.epi, nephro, egfr, transplantr, epocakir,
# cliot and amscorer. Writes <outdir>/<lib>.json, merges into <outdir>/provenance.json, and puts
# warnings / unmapped-function outputs in <outdir>/r_extra/.
# Locally (shared machine) prefix the call yourself, e.g.:
#   nice -n 19 taskset -c 6,7 runners/r/run.sh cases.json results
# (not hard-coded here because CI runners may not have CPUs 6 and 7).
set -euo pipefail
if [ "$#" -ne 2 ]; then
  echo "usage: $0 <cases.json> <outdir>" >&2
  exit 2
fi
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
command -v Rscript >/dev/null 2>&1 || { echo "Rscript not found (R is not installed)" >&2; exit 3; }
mkdir -p "$2"
exec Rscript --vanilla "$here/run.R" "$1" "$2"
