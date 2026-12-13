#!/bin/bash
# Regenerates vectors from the Python reference (../spec/reference) and checks the Swift core against them.
set -uo pipefail
cd "$(dirname "$0")/.."
V="${VECTORS:-$(mktemp -d)}"; B="${BUILD_PATH:-.build}"
swift build -c release --build-path "$B" --product agcheck 2>&1 | grep -E 'error|Build complete' || true
fail=0
for m in wire eq comp reverb ampsim params fullsync engine; do
  python3 "tools/gen_${m}_vectors.py" "$V/$m.json" >/dev/null || { echo "$m: vector generation failed"; fail=1; continue; }
  printf '%-9s ' "$m"; "$B/release/agcheck" "$m" "$V/$m.json" | tail -1 || fail=1
done
exit $fail
