<p align="center"><img src="app/assets/AppIcon.png" width="128" alt=""></p>

# OpenAGController

A native macOS app, and an Android app, for the Yamaha AG06MK2 mixer's built-in DSP (EQ, compressor, high-pass,
reverb, amp simulator), and the specification they were built from.

Yamaha's own AG Controller for macOS is an Intel-only application, so it stops working when Rosetta 2 goes away.
This project documents how that application talks to the mixer and rebuilds it for Apple silicon.

<p align="center"><img src="docs/images/screenshot-window.png" width="760" alt="The OpenAGController window on a Mac, connected to an AG06MK2"><br><sub>The Mac app, connected to an AG06MK2</sub></p>

<details>
<summary>Show every control (the whole window, scrolled)</summary>
<p align="center"><img src="docs/images/screenshot.jpg" width="760" alt="OpenAGController on a Mac, showing every control for both channels and the reverb"></p>
</details>

<p align="center"><img src="docs/images/android.jpg" width="300" alt="OpenAGController on an Android phone, connected to an AG06MK2"><br><sub>The Android version on a Pixel 9 Pro, connected to an AG06MK2</sub></p>

<details>
<summary>Show every control on Android (each tab, scrolled)</summary>
<p align="center">
<img src="docs/images/android-ch1.jpg" width="250" alt="The Android app's CH 1 tab, scrolled to show every control">
<img src="docs/images/android-ch2.jpg" width="250" alt="The Android app's CH 2 tab, scrolled to show every control, including the amp simulator">
<img src="docs/images/android-reverb.jpg" width="250" alt="The Android app's Reverb tab">
</p>
</details>

> Independent project, not affiliated with Yamaha. Tested with **one AG06MK2 on firmware V1.00**. See
> [NOTICE.md](NOTICE.md) and [what has been verified](docs/VERIFICATION.md) before you point it at your mixer.
>
> **Use at your own risk.** This software writes DSP settings directly into your mixer. It is provided as is,
> without warranty of any kind, and the authors are not liable for any damage, direct or indirect (including to the
> mixer, speakers, headphones or hearing, or loss of data), arising from its use. Keep monitor levels low the first
> time you connect.

## What is in this repository

| Folder | Contents |
|---|---|
| [`spec/`](spec/README.md) | The specification: wire protocol, session and sync, the 82 parameters, scene files, and the DSP coefficient maths, with Python reference code and test vectors recorded from the original application |
| [`app/`](app/README.md) | OpenAGController: a Swift / SwiftUI app and a core library ported from the reference code |
| [`android/`](android/README.md) | An Android version, tried on a Pixel 9 Pro with an AG06MK2 (phone-powered): the core library ported to Kotlin and checked against the same vectors, and a Compose app |
| [`docs/`](docs/) | How to build, how it is put together, how it was verified, how the reverse engineering was done |

## Download

**Mac:** a prebuilt app for Apple silicon is on the [Releases page](https://github.com/hibikiledo/open-ag-controller/releases).
It is not notarized by Apple, so macOS blocks it the first time: open it once, then go to
**System Settings → Privacy & Security** and click **Open Anyway**. Or clear the download flag in Terminal:

```bash
xattr -dr com.apple.quarantine /Applications/OpenAGController.app
```

**Android** (8.0 or later, preview): download `OpenAGController-0.2.0-android.apk` from the
[Android release](https://github.com/hibikiledo/open-ag-controller/releases/tag/android-v0.2.0) on the phone and
open it; Android asks you to allow installs from your browser the first time. Connect the phone to the mixer with a
USB-C cable or an OTG adapter. See [android/README.md](android/README.md) for what has been tested.

**iPhone and iPad:** there is no version here, because Yamaha's own AG Controller app on the App Store still works.

## Build from source

You need a Mac on macOS 13 or later with the Xcode Command Line Tools (`xcode-select --install`). Xcode is not needed.

```bash
git clone https://github.com/hibikiledo/open-ag-controller.git
cd open-ag-controller/app
tools/make_app.sh
open dist/OpenAGController.app
```

Plug the mixer in over USB first. Quit Yamaha's AG Controller if it is running: two controllers writing to one mixer
will fight. Full instructions: [docs/BUILDING.md](docs/BUILDING.md).

## What works

- Connects to an AG06MK2, checks the firmware version, and keeps the mixer and the app in step.
- Channel 1 and 2: pan, reverb send, high-pass filter, compressor, 4-band EQ; channel 2 amp simulator; reverb.
- Factory presets for the channels and the reverb.
- Remembers the current scene between launches, and imports it from Yamaha's app on first launch.
- Level meters (the master output on a dBFS scale) and compressor gain reduction, with each channel's input level
  shown live on its compressor curve; follows the mixer's front-panel COMP/EQ, REVERB and AMP SIM buttons.

On a real AG06MK2 the app's connect and start-up messages are byte-for-byte the same as the original's.

## What does not (yet)

- Other models (AG03MK2, AG01, first-generation AG03/AG06) are recognised by the code but have never been tried.
- No Simple mode, user preset library, Sound Check, Japanese or Chinese text, or foot-switch setting.
- Like the original, the app cannot read settings back from the mixer. If the mixer's stored settings differ, it asks
  before overwriting them.

The full list, including what has only been tested against a simulated mixer, is in
[docs/VERIFICATION.md](docs/VERIFICATION.md).

## Documentation

| Document | For |
|---|---|
| [docs/BUILDING.md](docs/BUILDING.md) | Building, installing, running the checks, changing the icon |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | How the app is structured and how a control move reaches the mixer |
| [docs/VERIFICATION.md](docs/VERIFICATION.md) | What was tested, how, and what was not |
| [docs/REVERSE-ENGINEERING.md](docs/REVERSE-ENGINEERING.md) | How the specification was recovered from the original application |
| [docs/CAPTURING.md](docs/CAPTURING.md) | Recording what the original app sends to your own mixer, to help support another model |
| [spec/README.md](spec/README.md) | The specification itself, starting with a reading order |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Reporting results from your hardware and sending changes |

## Licence

MIT for this project's own code and text; see [LICENSE](LICENSE). Some data in the repository comes from Yamaha's
application and is not covered by that licence; [NOTICE.md](NOTICE.md) lists it.
