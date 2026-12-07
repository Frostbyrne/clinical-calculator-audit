#!/usr/bin/env bash
# Usage: run.sh <cases.json> <outdir>
# Installs the pinned npm packages under $CLINCALC_JS_PREFIX (default /tmp/clincalc-runJS) if
# they are missing, then evaluates every case with every JS library. Output:
#   <outdir>/results/<lib>.json, <outdir>/provenance.json
set -euo pipefail
if [ $# -ne 2 ]; then echo "usage: $0 <cases.json> <outdir>" >&2; exit 2; fi
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CASES="$(realpath "$1")"
mkdir -p "$2"; OUT="$(realpath "$2")"
export CLINCALC_JS_PREFIX="${CLINCALC_JS_PREFIX:-/tmp/clincalc-runJS}"
export npm_config_cache="$CLINCALC_JS_PREFIX/npmcache"
RUN="nice -n 19"; [ -e /sys/devices/system/cpu/cpu7 ] && RUN="nice -n 19 taskset -c 6,7"

PKGS=(medcalc@0.2.0 @precisa-saude/calculadoras-clinicas@1.2.1 clixa-core@0.1.2 ceddcozum@0.3.7 periop-calculators@1.3.0 @oath-md/oath-mcp@0.2.1)
need=0
for p in "${PKGS[@]}"; do
  name="${p%@*}"; ver="${p##*@}"
  pj="$CLINCALC_JS_PREFIX/node_modules/$name/package.json"
  if [ ! -f "$pj" ] || [ "$(node -p "require('$pj').version")" != "$ver" ]; then need=1; fi
done
if [ "$need" = 1 ]; then
  mkdir -p "$CLINCALC_JS_PREFIX"
  [ -f "$CLINCALC_JS_PREFIX/package.json" ] || echo '{"name":"clincalc-runjs","private":true}' > "$CLINCALC_JS_PREFIX/package.json"
  $RUN npm install --prefix "$CLINCALC_JS_PREFIX" --ignore-scripts --no-audit --no-fund --save-exact "${PKGS[@]}" >&2
fi
cd /tmp
$RUN node "$HERE/runner.mjs" "$CASES" "$OUT"
