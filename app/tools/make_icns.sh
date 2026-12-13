#!/bin/bash
# Renders the icon and packs assets/AppIcon.icns.
set -euo pipefail
cd "$(dirname "$0")/.."
T=$(mktemp -d); mkdir "$T/AppIcon.iconset"
swift tools/make_icon.swift assets/AppIcon.png
for s in 16 32 128 256 512; do
  sips -z $s $s assets/AppIcon.png --out "$T/AppIcon.iconset/icon_${s}x${s}.png" >/dev/null
  sips -z $((s*2)) $((s*2)) assets/AppIcon.png --out "$T/AppIcon.iconset/icon_${s}x${s}@2x.png" >/dev/null
done
iconutil -c icns "$T/AppIcon.iconset" -o assets/AppIcon.icns
rm -rf "$T"; echo "wrote assets/AppIcon.icns"
