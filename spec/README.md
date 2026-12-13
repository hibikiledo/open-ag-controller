# AG Controller — rebuild specification

Reverse-engineered from Yamaha **AGController.app 1.0.2** (bundle id `com.yamaha.music.AGController`, internal
version string "1.0.4", x86_64 only, Qt 5.15.5 / QML) so that the owner can rebuild a native replacement that keeps
controlling their own AG mixer once Intel binaries no longer run.

Everything here was recovered from the installed app: the embedded QML source, presets and translations, and the
(unstripped) machine code. The analysis was done without hardware; the result was then checked against a real
AG06MK2 (section 4). A native app built from this specification is in [`../app`](../app).

## 1. What the app is

A fixed 375 × 720 window that edits the DSP inside a Yamaha AG mixer (AG03MK2, AG06MK2, AG01; first-generation
AG03/AG06 are recognised with reduced features) over USB-MIDI System Exclusive.

The important architectural fact: **the mixer does not understand "EQ gain = +3 dB"**. The app converts every
user-level parameter into fixed-point DSP words on the host (biquad coefficients, compressor curves, reverb delay
addresses and gains, a Marshall-2203-style amp model) and writes those words to DSP memory addresses. A rebuild must
reproduce that maths bit-for-bit, which is why this spec ships executable reference implementations and test vectors
captured from the original code.

```
 UI (Simple mode / Detail mode / menu)
      │  reads+writes parameters by ID 0..81, shows meters, recalls presets
 Parameter model  ── 82 int parameters (engineering value × 1000), normalisation rules, dirty flags
      │
 Scene/preset store ── CSV files (70 factory + user scenes), current scene restored at start, saved at exit
      │
 Sync engine ── background thread: connect handshake, hash check, "send what is dirty", 3 s housekeeping
      │            comp → EQ → on/off switches → panel switches → pan/levels → reverb → amp → foot switch
 DSP coefficient generators ── EQ/HPF, compressor, levels/pan, reverb, amp simulator
      │
 Wire protocol ── F0 43 1n/3n 3E 1C 78 00 seq cmd <7-bit packed payload> F7 over CoreMIDI
```

## 2. Documents (read in this order)

| # | File | Contents |
|---|---|---|
| 1 | `parts/protocol-wire.md` | SysEx frame, 8→7-bit packing, sequence numbers, full command table, responses, the unsolicited meter/status report, timing, endpoint matching |
| 2 | `parts/session-and-sync.md` | Connect handshake, version check, the 32-byte configuration hash, hash-mismatch flow, sync order, dirty masks, housekeeping loop, disconnect reasons |
| 3 | `parts/parameter-model.md` | Master table of the 82 parameters (ID ↔ QML name ↔ CSV key ↔ range ↔ display format), write semantics, EQ interlocks, value↔text conversions |
| 4 | `parts/presets-and-scenes.md` | CSV scene format, scene types and slots, file names and locations, start-up/exit behaviour, Simple-mode preset selection rule, factory preset catalogue |
| 5 | `parts/dsp-eq-hpf.md` | 4-band EQ + high-pass: filter design, limits, 16/28-bit quantisation, DSP addresses, on/off switch records |
| 6 | `parts/dsp-comp-levels.md` | Compressor coefficients, pan law, level words, panel-switch and foot-switch messages |
| 7 | `parts/dsp-reverb.md` | Reverb (HALL1 algorithm @48 kHz): tables, coefficient groups, delay-memory layout, record map |
| 8 | `parts/dsp-ampsim.md` | Channel-2 guitar amp simulator: the 33 parameter-dependent words and how they are derived |
| 9 | `parts/graphs-and-meters.md` | Display-only helpers: EQ response curve, compressor curve, axis mapping/ticks, meter scaling |
| 10 | `parts/app-services.md` | Device list / demo mode, connection flags per model, language selection, microphone permission, sound-test audio, start-up sequence |
| 11 | `parts/ui-shell-and-menu.md` | Window, navigation bar, mode switching, alerts, menu screens (console files, settings, licence), shared widgets |
| 12 | `parts/ui-simple-mode.md` | Simple mode screen and the Sound Check flow |
| 13 | `parts/ui-detail-mode.md` | Detail mode overview and editors, graphs interaction, preset tiles |
| 14 | `parts/strings.md` | All UI strings in en/ja/zh, image and font inventory |

Supporting material:

- `reference/*.py` — independently written Python 3 (stdlib only) reference implementations: `rascal_wire.py`, `session.py`,
  `params.py`, `eq_hpf.py`, `comp_levels.py`, `reverb.py`, `ampsim.py`, `graphs.py`.
- `reference/vectors/*.json` + `reference/test_*.py` — outputs captured by executing the **original** binary's
  functions, and runners that check the reference implementations against them.
- `reference/data/`, `reference/*_tables.json` — constant tables lifted from the binary.
- `data/presets/` — the 70 factory preset CSVs (parameter values); `data/example_user_scene_user_00.csv` — a
  current-scene file as written by the original app.
- `tools/extract_resources.py` — extracts the QML, SVG artwork, fonts and translations from *your own installed copy*
  of the app (artwork and fonts are Yamaha's / Google's and are deliberately not copied into this spec).

## 3. Verification status

Run from `reference/`: `for t in test_*.py; do python3 $t; done`

| Area | Vectors from original code | Result |
|---|---|---|
| Wire framing + receive parser | 158 frames, 34 parser cases (834 checks) | all pass |
| Hash, parameter store semantics, version strings | 564 | all pass |
| Parameter model, expressions, EQ interlocks, CSV load/save | 128,783 | all pass |
| EQ / HPF coefficients | 795 (+560,000 random cases during analysis) | bit-exact |
| Compressor, pan, levels, switches | 677 (+exhaustive sweeps) | bit-exact |
| Reverb | 1,171 | bit-exact |
| Amp simulator | 1,168 (38,511 words) | bit-exact |
| Graph helpers (EQ curve, compressor curve, axes, labels) | 2,097 | all pass (floats: rel. 1e-9, EQ dB 1e-7) |

For compressor, pan/levels, switches and amp simulator the *original sync routines themselves* were executed with only
the MIDI send and ack-wait replaced, so payload bytes, record order and dirty-flag behaviour are the original's.
For EQ and reverb the original coefficient generators were executed and the surrounding glue was read from the
disassembly. The connect handshake, run loop, CoreMIDI layer and all UI behaviour were read statically; the
handshake and the full sync sequence were later confirmed against a real AG06MK2 (section 4).

A port to another language should re-run the vectors: several generators depend on `tan`, `pow`, `exp`, `cos`
rounding, and lookup tables are provided where that matters.

## 4. Checked against a real mixer (capture of 2026-12-13)

`capture/` holds a MIDI capture of the original app (1.0.2, under Rosetta) driving a real **AG06MK2**, plus the scene
files it was run with. `python3 capture/compare.py` (run inside `capture/`) diffs it against the reference code:

| Check | Result |
|---|---|
| All 115 frames the app sent re-encode byte-identically with `rascal_wire.encode_frame` | match |
| Handshake order: model name, version (sub 0x11), version (sub 0x21), meters off, get hash, meters on | as specified |
| Scene hash (`calculateMD3`) vs the hash the device returned and the three hashes the app wrote | 4 of 4 match |
| Start-up sync (hash matched; only parameters that differ from 0 are sent) | 30 of 30 frames match |
| Forced full sync after the "configuration is different" alert | 46 of 46 frames match |
| Single control moves (pan, reverb send, reverb level) | match |

`reference/full_sync.py` is the glue used for this: it composes the per-module code into the whole sync sequence.

What the device reported and did:

- Model name: `Yamaha AG06MK2`. Sub 0x11 returns the ASCII string `V1.00`; sub 0x21 returns bytes `00 01 00 00`.
- The foot-switch message (0x1050, payload `10 00`) **is** sent to an AG06MK2 during a full sync.
- Every write was acknowledged with a single `00`. Command `0x0008` follows each hash write (about 3 s after the last
  parameter write) and is acknowledged with `00`.
- Meter reports (0x2041) arrive every 20 ms. The device also sends MIDI Active Sense every 250 ms.
- With matching hashes the app still sends every parameter that differs from 0 at start-up, then rewrites the hash.
- While the "configuration is different" alert is open, the app repeats the handshake up to "get hash" every 3 s and
  does not turn meters on until OK is pressed.
- On quit the app does not turn meters off; the mixer keeps streaming them.

Still not verified:

1. Behaviour of the other models (AG01, AG03MK2, first-generation AG03/AG06) and of firmware other than `V1.00`.
2. Non-zero ack codes (none occurred).
3. The amp simulator's constant coefficients are never transmitted; the app assumes the device already holds them.
4. Amp "HIGH/LOW" switch polarity: the UI writes index 0 for the segment labelled HIGH, while the coefficient code
   treats 1 as High. Reproduce the original behaviour first, then check by ear.
5. Reverb pre-delay: when InitialDelay + RevDelay exceed about 50 ms the original clamps tap addresses and sends them
   anyway. The reference copies this.
6. Detail-mode controls (EQ, compressor, amp knobs) were verified through the full sync, not by moving each control.

## 5. Behaviours a rebuild should deliberately copy

- Parameter storage as `int(value × 1000)`; CSV scenes with the same keys so existing user scenes keep working
  (`~/Library/Application Support/Yamaha/AGController/scene_user_NN.csv`; `scene_user_00` is the current scene).
- The hash handshake: the device stores a 32-byte digest of parameters 0..74. Equal → connect silently. Different →
  the app asks, then overwrites the device with its own state. There is **no read-back** of settings from the mixer.
- Sync order and "one record set per ack" pacing; 2 s response timeout; 3 s housekeeping (re-search endpoint, rewrite
  hash if parameters changed); disconnect after ~3.6 s without a meter/status report.
- Front-panel switch changes arrive only inside the meter/status report and are written back into the parameter store.

## 6. Original quirks you may fix (each is described where it occurs)

- Receive parser accepts short messages and reads stale bytes from the previous one.
- "Rename" of a console file also overwrites its parameters with the current mixer state; delete has no confirmation.
- `ModelBitmap` is corrupted on save (written ÷1000, read back as 0).
- `Timeout.js` ignores its callback; several hit-area and wheel pass-through glitches in Detail mode.
- UI typos: "Lisence", "Preak / Dip", "Low Shelv".
- EQ type values above 4 read past a table.

## 7. Suggested build plan

1. **Core library, no UI** — port `rascal_wire`, `params`, `eq_hpf`, `comp_levels`, `reverb`, `ampsim`, `session`
   and make the JSON vectors pass in the target language.
2. **Fake device** — a loopback that answers the handshake (model name, versions, hash, acks) and emits the periodic
   meter/status report; drive the sync engine against it.
3. **Transport** — CoreMIDI endpoint matching, 512-byte frame limit, send pacing, hot-plug by polling.
4. **Scene store** — CSV load/save, factory presets, current-scene restore/save.
5. **UI** — shell and navigation, Simple mode, Detail mode overview, editors and graphs, menu. Analytics is a no-op
   on macOS and can be dropped; the EULA and opt-out screens are iOS-only.
6. **Hardware pass** — the capture comparison from §4, then the listed checks.

On macOS the app is not sandboxed, needs microphone permission only for Sound Check, and uses no network.
