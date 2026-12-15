# Notice

OpenAGController is an independent project. It is not affiliated with, endorsed by or supported by Yamaha
Corporation. "Yamaha", "AG03", "AG06" and "AG01" are trademarks of their owner and are used here only to say which
hardware the software works with.

## What the MIT licence covers

The licence in `LICENSE` covers what this project wrote: the Swift app in `app/`, the Python reference code and
tools in `spec/`, the specification text, and the app icon.

## What comes from Yamaha's application

The project exists so that owners of an AG mixer can keep using it on Macs that no longer run Intel software. To
talk to the mixer, a controller has to send the same numbers the original application sends. These parts of the
repository are therefore data taken from, or measured on, Yamaha AG Controller 1.0.2, and are not covered by the MIT
licence:

| Where | What |
|---|---|
| `spec/data/presets/`, `app/Sources/AGCore/Resources/presets/` | The 70 factory presets (parameter values) |
| `spec/reference/*_tables.json`, `spec/reference/data/`, `app/Sources/AGCore/Resources/*.json`, `*.zlib` | Constant tables used by the coefficient maths |
| `spec/reference/vectors/` | Outputs recorded by running the original application's functions, used as test data |
| `spec/parts/strings.md` | The original user-interface strings, listed for reference |
| `spec/capture/` | A MIDI capture of the original application driving a mixer |

Not included, on purpose: the original binary, its QML source, artwork and fonts. `spec/tools/extract_resources.py`
reads those from a copy you have installed yourself.

If you hold rights in any of this material and want something changed or removed, please open an issue.

## Safety

The software writes DSP coefficients into the mixer. It has been tested with one AG06MK2 on firmware V1.00; see
`docs/VERIFICATION.md` for exactly what has and has not been checked.

Use at your own risk. The software is provided as is, without warranty of any kind, and the authors are not liable
for any damage, direct or indirect (including to the mixer, speakers, headphones or hearing, or loss of data),
arising from its use. Keep monitor levels low the first time you connect.
