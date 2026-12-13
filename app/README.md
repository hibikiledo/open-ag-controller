# OpenAGController (app)

A native (Apple silicon) replacement for Yamaha AG Controller 1.0.2, built from the specification in [`../spec`](../spec/README.md).
Project overview and full documentation: [`../README.md`](../README.md), [`../docs`](../docs).
Tested with an AG06MK2 on firmware V1.00.

## Build and run

Needs only the Xcode Command Line Tools.

    tools/make_app.sh          # builds dist/OpenAGController.app
    open dist/OpenAGController.app

## Layout

- `Sources/AGCore` – everything except the UI: wire protocol (`Wire.swift`), DSP coefficient generators (`EQ`, `CompLevels`,
  `Reverb`, `AmpSim`), parameter model and scene files (`Params`, `Scenes`), the sync sequence (`FullSync`), the
  connection engine (`Engine`) and the CoreMIDI transport.
- `Sources/OpenAGController` – the SwiftUI app.
- `Sources/agcheck` + `tools/gen_*_vectors.py` – checks of the Swift core against the Python reference.

## Checks

    tools/check_all.sh

Each module is compared with the Python reference on generated cases; `engine` replays the capture of the original
app talking to a real AG06MK2 and requires byte-identical frames.

## Behaviour notes

- The current scene is saved to `~/Library/Application Support/OpenAGController/scene_user_00.csv`. On first launch it is
  imported from Yamaha's app (`~/Library/Application Support/Yamaha/AGController/`), which is never written.
- As in the original, the app cannot read settings from the mixer. When the mixer's stored hash differs it asks
  before overwriting.
- Not carried over from the original: simple mode, user preset libraries, sound test, languages other than English,
  the foot-switch function setting, and Yamaha's artwork. The layout is this app's own.
- The amp HIGH/LOW switch stores the same values as the original (HIGH = 0); which position is really "high" has
  not been checked by ear.
