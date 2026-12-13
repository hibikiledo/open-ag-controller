#!/bin/bash
# Builds OpenAGController.app (native arm64) into ./dist. Usage: tools/make_app.sh
set -euo pipefail
cd "$(dirname "$0")/.."
BUILD="${BUILD_PATH:-.build}"
swift build -c release --build-path "$BUILD" --product OpenAGController
APP=dist/OpenAGController.app
rm -rf "$APP"; mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cp "$BUILD/release/OpenAGController" "$APP/Contents/MacOS/OpenAGController"
# Drop debug symbols: they carry the absolute build path of the machine that built it.
strip -S -x "$APP/Contents/MacOS/OpenAGController"
cp -R "$BUILD/release/OpenAGController_AGCore.bundle" "$APP/Contents/Resources/"
cp assets/AppIcon.icns "$APP/Contents/Resources/AppIcon.icns"
cat > "$APP/Contents/Info.plist" <<'P'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleName</key><string>OpenAGController</string>
  <key>CFBundleDisplayName</key><string>OpenAGController</string>
  <key>CFBundleIdentifier</key><string>io.github.openagcontroller</string>
  <key>CFBundleExecutable</key><string>OpenAGController</string>
  <key>CFBundleIconFile</key><string>AppIcon</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>0.1.0</string>
  <key>CFBundleVersion</key><string>1</string>
  <key>LSMinimumSystemVersion</key><string>13.0</string>
  <key>NSHighResolutionCapable</key><true/>
  <key>NSPrincipalClass</key><string>NSApplication</string>
</dict></plist>
P
codesign --force --sign - "$APP" >/dev/null 2>&1
echo "built $APP ($(lipo -archs "$APP/Contents/MacOS/OpenAGController"))"
