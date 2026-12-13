#!/bin/bash
# Regenerates vectors from the Python reference and checks the Kotlin core against them.
# Same vector generators as the Swift app (../app/tools/gen_*_vectors.py). Usage: tools/check_all.sh [module ...]
set -uo pipefail
cd "$(dirname "$0")/.."
V="${VECTORS:-$(mktemp -d)}"
./gradlew -q --offline :agcheck:installDist || exit 1
mods=("$@"); [ ${#mods[@]} -eq 0 ] && mods=(wire eq comp reverb ampsim params fullsync engine)
fail=0
for m in "${mods[@]}"; do
  [ -f "$V/$m.json" ] || python3 "../app/tools/gen_${m}_vectors.py" "$V/$m.json" >/dev/null || { echo "$m: vector generation failed"; fail=1; continue; }
  printf '%-9s ' "$m"; agcheck/build/install/agcheck/bin/agcheck "$m" "$V/$m.json" | tail -1 || fail=1
done
exit $fail
