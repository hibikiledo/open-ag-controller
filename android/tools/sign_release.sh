#!/bin/sh
# Builds the unsigned "dist" APK and signs it with the release key. apksigner asks for the key's password.
#
#   tools/sign_release.sh [keystore]
#
# The keystore defaults to ~/.android/openagcontroller-release.jks (alias openagcontroller). Create it once with
#
#   keytool -genkeypair -keystore ~/.android/openagcontroller-release.jks -alias openagcontroller \
#           -keyalg RSA -keysize 4096 -validity 10000 -dname "CN=OpenAGController"
#
# and keep a backup: Android installs an update only if it is signed with the same key as the installed app.
set -eu
cd "$(dirname "$0")/.."

KS=${1:-$HOME/.android/openagcontroller-release.jks}
SDK=${ANDROID_HOME:-$HOME/Library/Android/sdk}
BT=$SDK/build-tools/36.0.0
VERSION=$(sed -n 's/.*versionName = "\(.*\)".*/\1/p' app/build.gradle.kts)
OUT=build/dist
APK=$OUT/OpenAGController-$VERSION-android.apk

[ -f "$KS" ] || { echo "No keystore at $KS (see the top of this script)." >&2; exit 1; }

./gradlew -q --offline :app:assembleDist
mkdir -p "$OUT"
"$BT/zipalign" -f -p 4 app/build/outputs/apk/dist/app-dist-unsigned.apk "$OUT/aligned.apk"
"$BT/apksigner" sign --ks "$KS" --ks-key-alias openagcontroller --out "$APK" "$OUT/aligned.apk"
rm -f "$OUT/aligned.apk" "$APK.idsig"
"$BT/apksigner" verify --print-certs "$APK" | grep -E "Signer #1 certificate (DN|SHA-256)"
shasum -a 256 "$APK"
echo "Signed: android/$APK"
