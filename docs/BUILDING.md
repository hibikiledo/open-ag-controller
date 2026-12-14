# Building OpenAGController

## Requirements

- macOS 13 or later.
- Xcode Command Line Tools (`xcode-select --install`). Full Xcode is not needed. Developed with Swift 6.4; the
  package uses the Swift 5 language mode and tools version 5.9.
- Python 3 (stdlib only), only for running the checks and the reference code.

There are no third-party dependencies.

## Build the app

```bash
cd app
tools/make_app.sh
```

This runs `swift build -c release`, then assembles `app/dist/OpenAGController.app` by hand: the executable, the
resource bundle (constant tables and factory presets), the icon and an `Info.plist`, signed ad hoc. The app is built
for the architecture of the Mac you build on.

Set `BUILD_PATH` to keep build products somewhere other than `app/.build`:

```bash
BUILD_PATH=/tmp/oagc-build tools/make_app.sh
```

## Run

```bash
open dist/OpenAGController.app
```

1. Connect the mixer by USB before or after launching; the app looks for it every few seconds.
2. Quit Yamaha's AG Controller first if it is installed and running.
3. The status line shows `AG06MK2 connected (Firmware V1.00)` when the handshake has finished.

If the mixer holds settings that differ from the app's scene, the app asks whether to overwrite the mixer or stay
offline. It cannot read the mixer's settings; this is how the mixer's protocol works, not a missing feature.

## Install

```bash
cp -R dist/OpenAGController.app /Applications/
```

The app is signed ad hoc, which is fine on the Mac that built it. A copy sent to another Mac will be stopped by
Gatekeeper; build it there, or sign and notarise it with your own Developer ID.

## Where it keeps data

| Path | What |
|---|---|
| `~/Library/Application Support/OpenAGController/scene_user_00.csv` | The current scene, saved shortly after each change |
| `~/Library/Application Support/Yamaha/AGController/scene_user_00.csv` | Yamaha's scene; read once on first launch, never written |

The scene file uses the same CSV format as the original application (see `spec/parts/presets-and-scenes.md`).

## Run the checks

```bash
cd app
tools/check_all.sh
```

For each module the script generates test cases with the Python reference code in `spec/reference`, then runs the
Swift implementation on them through the `agcheck` tool and prints `TOTAL passed / total`. The `engine` check replays
a recording of the original application talking to a real AG06MK2 and requires identical bytes. Expected output:

```
wire      TOTAL 16259 / 16259
eq        TOTAL 46322 / 46322
comp      TOTAL 83383 / 83383
reverb    TOTAL 11460 / 11460
ampsim    TOTAL 30857 / 30857
params    TOTAL 351623 / 351623
fullsync  TOTAL 6000 / 6000
engine    TOTAL 2 / 2
```

The checks use a small executable instead of XCTest so that they run with the Command Line Tools alone.

To check the Python reference itself against the vectors recorded from the original application:

```bash
cd spec/reference
for t in test_*.py; do python3 "$t"; done
```

## Useful one-offs

```bash
# The 32-byte hash the mixer would store for a scene file
.build/release/agcheck hash ~/Library/Application\ Support/OpenAGController/scene_user_00.csv

# Redraw the icon after editing tools/make_icon.swift
tools/make_icns.sh
```

## Troubleshooting

- **Stays "offline"**: check that the mixer appears in Audio MIDI Setup (MIDI Studio) and that no other controller
  app is connected to it.
- **"Unsupported mixer firmware …"**: the app only accepts DSP version `V1.00`, like the original. Please report the
  version string you see (see `CONTRIBUTING.md`).
- **Old or blank icon in the Dock**: macOS caches icons; quit and reopen the app, or log out and in.
