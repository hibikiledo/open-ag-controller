# Verification

What has been checked, how, and what has not. Hardware used: one Yamaha AG06MK2, firmware `V1.00`, on 2026-12-13.

## The chain of evidence

```
 original application (Intel binary)
      │  its own functions were executed and their outputs recorded   → spec/reference/vectors
 Python reference (spec/reference)        must reproduce those outputs
      │  generates fresh cases                                        → app/tools/gen_*_vectors.py
 Swift core (app/Sources/AGCore)          must reproduce the Python results
      │
 real mixer                               capture of the original vs. the reference, and vs. the new app
```

## 1. Python reference against the original application

Run `for t in test_*.py; do python3 "$t"; done` in `spec/reference`.

| Area | Cases | Result |
|---|---|---|
| Wire framing and receive parser | 834 checks | all pass |
| Hash, parameter store, version strings | 564 | all pass |
| Parameter model, interlocks, CSV load/save | 128,783 | all pass |
| EQ and high-pass coefficients | 795 | bit-exact |
| Compressor, pan, levels, switches | 677 | bit-exact |
| Reverb | 1,171 | bit-exact |
| Amp simulator | 1,168 (38,511 words) | bit-exact |
| Graph helpers | 2,097 | all pass |

## 2. Swift core against the Python reference

Run `tools/check_all.sh` in `app`.

| Check | Cases | Result |
|---|---|---|
| `wire` | 16,259 | all pass |
| `eq` | 46,322 | all pass |
| `comp` | 83,383 | all pass |
| `reverb` | 11,460 | all pass |
| `ampsim` | 30,857 | all pass |
| `params` | 351,623 | all pass |
| `fullsync` | 6,000 | all pass |
| `engine` | 2 scenarios | byte-identical |

The `engine` check runs the real engine against a scripted mixer that answers as the AG06MK2 did in the capture:
a start-up with matching hash (38 frames) and a start-up with a different hash followed by an overwrite (54 frames).
The engine must send exactly the frames the original sent, including sequence numbers and the hash.

## 3. Original application on a real mixer

`spec/capture` holds a MIDI capture of the original driving the AG06MK2. `python3 compare.py` in that folder compares
it with the reference and ends with `RESULT: ALL MATCH`:

- all 115 frames the original sent re-encode identically;
- the scene hash equals the one the mixer returned, and the three hashes the original wrote;
- start-up sync 30 of 30 frames, forced full sync 46 of 46 frames, three single control moves.

## 4. OpenAGController on a real mixer

Recorded the same way, with the new app in place of the original:

- The first 38 frames (handshake, start-up sync, hash write, commit) are byte-identical to the original's first launch.
- The mixer acknowledged every write.
- One control was moved (channel 1 pan) and moved back. The mixer accepted each write, and the hash stored afterwards
  equals the original one.

## Not verified

On hardware:

1. Any model other than the AG06MK2, and any firmware other than `V1.00`.
2. The "settings differ" prompt and the overwrite that follows (checked against the scripted mixer only).
3. Moving EQ, compressor, reverb and amp controls one at a time, and loading presets. Their output is covered by the
   full-sync comparison, where every parameter is sent, but not as individual moves.
4. Front-panel button changes reaching the app.
5. Meters with real audio.
6. By ear: nobody has listened to confirm that each control sounds as it does with the original.

In the logic:

7. The compressor interlock (how threshold, ratio and gain limit each other) follows the specification's reading of
   the original code; that routine of the original was never executed for comparison.
8. Amp HIGH/LOW: the app stores the same value as the original for each position, but which position is really "high"
   has not been checked by ear.
9. The amp simulator's constant coefficients are never sent by either application; both assume the mixer has them.
10. Reverb: when initial delay plus reverb delay exceeds about 50 ms the original clamps some addresses and sends
    them anyway. This behaviour is copied, not understood.
11. Error replies from the mixer (none ever occurred).

If you can test any of these, see `CONTRIBUTING.md`.
