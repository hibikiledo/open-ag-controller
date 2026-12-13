# Capturing what the original app sends to your mixer

A capture is the most useful thing you can contribute if you own a model or firmware that has not been tested. It
needs a Mac that can still run Yamaha's AG Controller (Intel, or Apple silicon with Rosetta 2).

## What you need

- Yamaha AG Controller 1.0.2 installed, and your mixer connected by USB.
- [MIDI Monitor](https://www.snoize.com/MIDIMonitor/) by Snoize (free). On first use it installs a small driver that
  lets it see what other applications send.

## Steps

1. Quit AG Controller and OpenAGController.
2. Copy `~/Library/Application Support/Yamaha/AGController/scene_user_00.csv` somewhere. This is the scene the app
   will send; the comparison needs it.
3. Open MIDI Monitor. In **Sources**, tick your mixer under *MIDI sources* and under *Spy on output to destinations*.
4. In the filter, enable **SysEx**. In Preferences, raise the number of remembered events to 200000: the mixer sends
   50 meter reports a second.
5. Start AG Controller and wait until it shows the mixer as connected, plus 5 seconds.
6. Optional: move two or three controls, noting which and to what value. Wait 5 seconds after the last one.
7. Quit AG Controller. Copy `scene_user_00.csv` again (it now holds the state after your moves).
8. In MIDI Monitor, **File → Save**. The document is a `.mmon` file.

## Look at it

```bash
cd spec/capture
python3 decode_capture.py /path/to/your.mmon > trace_full.txt     # raw SysEx
python3 decode_rascal.py  /path/to/your.mmon > trace_decoded.txt  # decoded frames, meters left out
```

The first lines of the decoded trace show the handshake: the model name your mixer reports and its two version
replies. `compare.py` shows how the frames were compared with the reference for the AG06MK2 capture kept in this
folder; adapt the file names and the time windows in it for your own.

## Before you share a capture

A capture contains MIDI data and the names of your MIDI devices, nothing else from your Mac. The scene files contain
your mixer settings. Check both before attaching them to an issue.
