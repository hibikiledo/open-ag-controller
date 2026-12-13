# Capture of AG Controller 1.0.2 with a real AG06MK2 (2026-12-13)

- `ag-capture.mmon` – MIDI Monitor document (device input + spied app output).
- `scene_before.csv` – the app's scene at launch and again for the forced full sync.
- `scene_after_moves.csv` – the scene after moving CH1 pan, CH1 reverb send and reverb level.
- `decode_capture.py` – .mmon → raw SysEx lines (`trace_full.txt`).
- `decode_rascal.py` – → decoded frames without meter reports (`trace_decoded.txt`); `--meters` includes them.
- `compare.py` – diffs the captured frames against `../reference/full_sync.py`. Expected last line: `RESULT: ALL MATCH`.

Timeline (seconds in the traces): 107 first launch and start-up sync; 127–132 three control moves; 165–174 relaunch
with the original scene restored, alert shown; 174 forced full sync; 177 hash write.
