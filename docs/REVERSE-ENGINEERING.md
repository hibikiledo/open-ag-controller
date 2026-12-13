# How the specification was recovered

This is a record of method, so that the specification can be audited, extended to other firmware, or repeated for
a later version of the original application.

## Why

Yamaha AG Controller 1.0.2 for macOS is built for Intel only. It runs on Apple silicon through Rosetta 2, and stops
when Rosetta does. The mixer itself is fine; only the software that sets up its DSP is going away. The goal was
interoperability: let an owner keep adjusting a mixer they already have.

## Starting point

- The application is Qt 5.15 with a QML user interface. The QML source, presets and translations are embedded as Qt
  resources and can be read out directly (`spec/tools/extract_resources.py`).
- The machine code is not stripped: C++ symbol names such as `RASCAL::SyncThread::syncAmpSimParams` are present.

## Steps

1. **Inventory.** List the bundle, extract the Qt resource tree, read the QML to learn the screens, the parameter
   names and how the UI calls into C++.
2. **Static reading.** Disassemble the C++ side: the parameter store, the scene files, the sync thread, the
   coefficient generators, the SysEx framing and the CoreMIDI layer.
3. **Execute the original functions.** Small harness programs (`spec/reference/harness_*`) load the original binary
   and call its functions directly with chosen inputs, with only the MIDI send and the wait for a reply replaced.
   The outputs became the vectors in `spec/reference/vectors`. This is what makes "bit-exact" a measured statement
   and not a reading of the disassembly.
4. **Write the reference.** Python implementations (`spec/reference/*.py`), written from the specification text and
   checked against the vectors until every case matched.
5. **Write the specification.** One document per area in `spec/parts`, each stating what was executed and what was
   only read.
6. **Hardware check.** Record the original driving a real mixer and compare with the reference (`spec/capture`,
   `docs/CAPTURING.md`). This confirmed the handshake and the sync order, and corrected details that static reading
   had left open: the version string format, that the foot-switch message is sent to an AG06MK2, and the timing of
   the hash write.
7. **Port and compare.** The Swift core is checked against the Python reference on generated cases, then against the
   capture (`docs/VERIFICATION.md`).

## How to read the confidence of a statement in the spec

| Wording in the spec | Means |
|---|---|
| "bit-exact", "vectors" | The original code was run and the reference reproduces its output |
| "captured", "on a real AG06MK2" | Seen on the wire with hardware |
| "read from the disassembly", "static" | Understood by reading; not executed |
| "not verified" | Listed in `spec/README.md` section 4 and `docs/VERIFICATION.md` |

## What is not in this repository

The original binary, its QML, images and fonts. To repeat the work you need your own installed copy of the
application; the harness sources expect it and will not run without it.

## Tools used

`otool`, `nm`, `lldb` and a C++ compiler from the Xcode Command Line Tools; Python 3; MIDI Monitor (Snoize) for the
capture.
