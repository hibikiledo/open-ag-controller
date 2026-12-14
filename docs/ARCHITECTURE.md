# Architecture

## The one fact that shapes everything

The mixer does not understand "EQ gain +3 dB". The controller converts every setting into fixed-point DSP words
(filter coefficients, compressor curves, reverb delays and gains, an amp model) and writes those words to memory
addresses in the mixer's DSP over USB-MIDI System Exclusive. So most of this project is arithmetic that has to match
the original bit for bit.

```
 SwiftUI views           app/Sources/OpenAGController
      │  slider index / switch
 AppModel                published values, presets, saving; smoothed meters
      │
 ───────────────────────── AGCore library ─────────────────────────
 Params / Scenes         82 parameters (value × 1000 as Int32), ranges, text, CSV scenes, factory presets
      │  setValue(id, value) marks the parameter dirty
 Engine                  own thread: connect, handshake, hash check, sync, meters, housekeeping
      │
 FullSync                turns "these parameters are dirty" into an ordered list of messages
      │  uses
 EQ · CompLevels · Reverb · AmpSim     coefficient generators
      │
 Wire                    SysEx framing, 8→7-bit packing, sequence numbers, parser
      │
 MIDITransport           CoreMIDI (or a fake device in the checks)
```

## Modules (`app/Sources/AGCore`)

| File | Role | Specification |
|---|---|---|
| `Wire.swift` | Frame encode/decode, stream parser, request builders, scene hash, endpoint search | `spec/parts/protocol-wire.md`, `session-and-sync.md` |
| `Params.swift`, `Scenes.swift` | Parameter ranges, index ↔ value ↔ text, interlocks, CSV load/save, presets | `parameter-model.md`, `presets-and-scenes.md` |
| `EQ.swift` | 4-band EQ and high-pass biquads, quantisation, on/off switch records | `dsp-eq-hpf.md` |
| `CompLevels.swift` | Compressor, pan law, levels, panel and foot switch messages | `dsp-comp-levels.md` |
| `Reverb.swift` | Reverb tables, coefficient groups, delay memory layout | `dsp-reverb.md` |
| `AmpSim.swift` | The 33 parameter-dependent words of the channel-2 amp simulator | `dsp-ampsim.md` |
| `FullSync.swift` | The sync order and which records each dirty parameter produces | `session-and-sync.md` |
| `Engine.swift` | Connection state machine and timing | `session-and-sync.md` |
| `MIDITransport.swift` | `MIDITransport` protocol and the CoreMIDI implementation | `protocol-wire.md` |
| `Core.swift` | Shared types (`RascalMessage`, `ParamDB`) and resource lookup | |

Each generator is a port of the matching file in `spec/reference`, operation by operation, and is checked against it
(see `docs/VERIFICATION.md`).

## Life of a connection

1. Every 3 s while offline the engine looks for a MIDI source and destination whose names match a supported model.
2. Handshake: ask the model name, the version string, the DSP version; turn meters off; ask for the stored hash.
3. The DSP version must be `V1.00`, otherwise the engine stays offline.
4. The app computes a 32-byte hash of parameters 0–74 and compares it with the mixer's.
   - Equal: turn meters on and send every parameter that is not zero.
   - Different: stop and ask the user. "Overwrite the mixer" sends everything; "Stay offline" does nothing.
5. About 3 s after the last write, the new hash is written to the mixer and committed.
6. The mixer reports meters and panel switches every 20 ms. No report for 3.6 s means the connection is lost.

## Life of a control move

1. A slider calls `AppModel.setIndex`, which asks `Params` for the stored value(s). One control can change several
   parameters (for example the compressor's threshold, ratio and gain limit one another).
2. `Engine.setValue` stores each value and marks it dirty.
3. On its next 100 ms tick the engine takes the dirty set, `FullSync.build` produces the messages in the original's
   order (compressor, EQ and high-pass, switches, pan and levels, reverb, amp), and each is sent and acknowledged
   before the next. The acknowledgement timeout is 2 s.
4. `AppModel` saves the scene file a moment later; the engine rewrites the mixer's hash after 3 s of quiet.

Front-panel buttons travel the other way: they arrive inside the meter report, are written into the parameter
store, and the affected DSP switches are re-sent.

## Design choices

- **Core without UI.** `AGCore` has no SwiftUI or AppKit dependency, so it can be driven from the command line
  (`agcheck`) and tested against a fake mixer.
- **`MIDITransport` protocol.** The engine does not know about CoreMIDI. The checks plug in a scripted device that
  replays a real capture.
- **Same scene format as the original.** Existing scenes keep working in both directions.
- **Floating point.** The generators depend on the exact results of `pow`, `tan`, `exp` and `cos`. One helper is kept
  out of the optimiser because Swift otherwise rewrites `pow(10, x)` into `__exp10`, which differs in the last bit.
- **Deliberately not copied:** the original's 375 × 720 phone-style layout, Simple mode, and its artwork.
