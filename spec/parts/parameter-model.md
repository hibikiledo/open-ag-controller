# Parameter model (AG Controller 1.0.2, macOS x86_64)

Scope: parameter identifiers, the stored value encoding, `RascalModelBridge` write semantics,
`YQParameterAccessor` / `YQMeterDataAccessor`, and every `Expression*` class.
Machine-readable companion: `reference/params.py`, vectors `reference/vectors/params.json`,
runner `reference/test_params.py`. Presets and scene files: `parts/presets-and-scenes.md`.

Verification legend used below:

- **[dyn]** observed by calling the original code in a harness (dlopen of the unmodified binary, pure functions only).
- **[mem]** read from the process memory of the harness after the binary's static initialisers ran.
- **[static]** read from disassembly / static data only.

Addresses are virtual addresses in the x86_64 slice of `AGController` 1.0.2.

## 1. Identifiers

### 1.1 One numbering for everything

There is a single parameter numbering, 0..81:

- QML enum `ParameterID.ID` (registered to QML as `YQParamID`, e.g. `YQParamID.PARAM_CH1_fxSend`) [static: moc data]
- internal `EnRascalID` — numerically identical; the conversion table at `0x10229aa60` is the identity map [static]
- index into the CSV column-name table `_g_ppszColumnNameTbl` (`0x102cdcdf0`, 82 `char*`) [static]
- index into `RascalParameterDB` (`int values[82]`) [static]

`PARAM_DUMMY` = 0 is "no parameter"; column 0 of the CSV table is `Name` (the scene name, not a numeric parameter).
The enum terminator is spelled `RARAM_Max` (= 82) in the binary (sic).
ID 81 (`PARAM_FootSwitchFunction`) has a NULL column name: it is never stored in a scene file.

### 1.2 Master table

Columns:

- **scale**: `RascalModelBridge` divides the stored integer by this to get the "bridge value" that the Expression sees, and multiplies on write (section 2.2).
- **min / max / init / step / disp scaling**: the raw `Attribution` fields, in bridge-value units (for index-typed expressions these are *indices*, see section 3).
- **scene_system_00**: the value in the factory default scene CSV (engineering units; stored int = value x 1000).
- **scene types**: which scene types (section 4 of presets-and-scenes.md) contain the key. 0/1 full scene sys/user, 2/3 CH1 simple lib, 4/5 CH1 detail lib, 6/7 CH2 simple lib, 8/9 CH2 detail lib, 10 reverb simple lib, 11/12 reverb detail lib.

| ID | QML `ParameterID.` | CSV key | Expr | scale | min | max | init | step | disp scaling | scene_system_00 | scene types |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | PARAM_DUMMY | - | Dummy | 1 | 0 | 0 | 0 | 0 | 1 | - | - |
| 1 | PARAM_CH1_fxSend | `FXSend1` | Level | 1000 | -141 | 0 | 0 | 1 | 1 | 0 | 0,1,2,3,4,5 |
| 2 | PARAM_CH1_pan | `Pan1` | Pan | 1000 | -63 | 63 | 0 | 1 | 1 | 0 | 0,1,2,3,4,5 |
| 3 | PARAM_CH1_EQ_hpfOn | `HPF1.On` | OnOff | 1000 | 0 | 1 | 0 | 1 | 1 | 1 | 0,1,2,3,4,5 |
| 4 | PARAM_CH1_EQBAND5_frequency | `HPF1.Frequency` | PEQFrequency | 1 | 0 | 59 | 0 | 1 | 1000 | 125 | 0,1,2,3,4,5 |
| 5 | PARAM_CH1_COMP_on | `Comp1.On` | OnOff | 1000 | 0 | 1 | 0 | 1 | 1 | 1 | 0,1,2,3,4,5 |
| 6 | PARAM_CH1_COMP_threshold | `Comp1.Threshold` | COMPThreshold | 1000 | -60 | 0 | 0 | 1 | 1 | -24 | 0,1,2,3,4,5 |
| 7 | PARAM_CH1_COMP_ratio | `Comp1.Ratio` | COMPRatio | 1 | 0 | 14 | 0 | 1 | 1 | 4 | 0,1,2,3,4,5 |
| 8 | PARAM_CH1_COMP_gain | `Comp1.Gain` | PEQGain | 100 | 0 | 180 | 20 | 1 | 10 | 3.1 | 0,1,2,3,4,5 |
| 9 | PARAM_CH1_COMP_attack | `Comp1.Attack` | COMPAttack | 1000 | 1 | 100 | 0 | 1 | 1 | 27 | 0,1,2,3,4,5 |
| 10 | PARAM_CH1_COMP_release | `Comp1.Release` | COMPRelease | 1000 | 0 | 10000 | 0 | 1 | 1 | 123 | 0,1,2,3,4,5 |
| 11 | PARAM_CH1_EQ_on | `EQ1.On` | OnOff | 1000 | 0 | 1 | 0 | 1 | 1 | 1 | 0,1,2,3,4,5 |
| 12 | PARAM_CH1_EQBAND1_type | `EQ1.Low.Type` | PEQType | 1000 | 0 | 4 | 0 | 1 | 1 | 0 | 0,1,2,3,4,5 |
| 13 | PARAM_CH1_EQBAND1_frequency | `EQ1.Low.Freq` | PEQFrequency | 1 | 0 | 120 | 0 | 1 | 1000 | 106 | 0,1,2,3,4,5 |
| 14 | PARAM_CH1_EQBAND1_gain | `EQ1.Low.Gain` | PEQGain | 100 | -180 | 180 | 0 | 1 | 10 | -4 | 0,1,2,3,4,5 |
| 15 | PARAM_CH1_EQBAND1_q | `EQ1.Low.Q` | PEQQ | 1 | 0 | 40 | 0 | 1 | 1000 | 4 | 0,1,2,3,4,5 |
| 16 | PARAM_CH1_EQBAND2_type | `EQ1.MidLow.Type` | PEQType | 1000 | 0 | 4 | 0 | 1 | 1 | 0 | 0,1,2,3,4,5 |
| 17 | PARAM_CH1_EQBAND2_frequency | `EQ1.MidLow.Freq` | PEQFrequency | 1 | 0 | 68 | 0 | 1 | 1000 | 710 | 0,1,2,3,4,5 |
| 18 | PARAM_CH1_EQBAND2_gain | `EQ1.MidLow.Gain` | PEQGain | 100 | -180 | 180 | 0 | 1 | 10 | -1 | 0,1,2,3,4,5 |
| 19 | PARAM_CH1_EQBAND2_q | `EQ1.MidLow.Q` | PEQQ | 1 | 0 | 40 | 0 | 1 | 1000 | 7 | 0,1,2,3,4,5 |
| 20 | PARAM_CH1_EQBAND3_type | `EQ1.MidHigh.Type` | PEQType | 1000 | 0 | 4 | 0 | 1 | 1 | 0 | 0,1,2,3,4,5 |
| 21 | PARAM_CH1_EQBAND3_frequency | `EQ1.MidHigh.Freq` | PEQFrequency | 1 | 0 | 68 | 0 | 1 | 1000 | 2500 | 0,1,2,3,4,5 |
| 22 | PARAM_CH1_EQBAND3_gain | `EQ1.MidHigh.Gain` | PEQGain | 100 | -180 | 180 | 0 | 1 | 10 | 1.5 | 0,1,2,3,4,5 |
| 23 | PARAM_CH1_EQBAND3_q | `EQ1.MidHigh.Q` | PEQQ | 1 | 0 | 40 | 0 | 1 | 1000 | 0.63 | 0,1,2,3,4,5 |
| 24 | PARAM_CH1_EQBAND4_type | `EQ1.High.Type` | PEQType | 1000 | 0 | 4 | 0 | 1 | 1 | 0 | 0,1,2,3,4,5 |
| 25 | PARAM_CH1_EQBAND4_frequency | `EQ1.High.Freq` | PEQFrequency | 1 | 0 | 68 | 0 | 1 | 1000 | 4500 | 0,1,2,3,4,5 |
| 26 | PARAM_CH1_EQBAND4_gain | `EQ1.High.Gain` | PEQGain | 100 | -180 | 180 | 0 | 1 | 10 | 0 | 0,1,2,3,4,5 |
| 27 | PARAM_CH1_EQBAND4_q | `EQ1.High.Q` | PEQQ | 1 | 0 | 40 | 0 | 1 | 1000 | 0.7 | 0,1,2,3,4,5 |
| 28 | PARAM_CH2_fxSend | `FXSend2` | Level | 1000 | -141 | 0 | 0 | 1 | 1 | 0 | 0,1,6,7,8,9 |
| 29 | PARAM_CH2_pan | `Pan2` | Pan | 1000 | -63 | 63 | 0 | 1 | 1 | 0 | 0,1,6,7,8,9 |
| 30 | PARAM_CH2_EQ_hpfOn | `HPF2.On` | OnOff | 1000 | 0 | 0 | 0 | 0 | 1 | 0 | 0,1,6,7,8,9 |
| 31 | PARAM_CH2_EQBAND5_frequency | `HPF2.Frequency` | PEQFrequency | 1 | 0 | 59 | 0 | 1 | 1000 | 125 | 0,1,6,7,8,9 |
| 32 | PARAM_CH2_COMP_on | `Comp2.On` | OnOff | 1000 | 0 | 0 | 0 | 0 | 1 | 0 | 0,1,6,7,8,9 |
| 33 | PARAM_CH2_COMP_threshold | `Comp2.Threshold` | COMPThreshold | 1000 | -60 | 0 | 0 | 1 | 1 | -24 | 0,1,6,7,8,9 |
| 34 | PARAM_CH2_COMP_ratio | `Comp2.Ratio` | COMPRatio | 1 | 0 | 14 | 0 | 1 | 1 | 4 | 0,1,6,7,8,9 |
| 35 | PARAM_CH2_COMP_gain | `Comp2.Gain` | PEQGain | 100 | 0 | 180 | 20 | 1 | 10 | 3.1 | 0,1,6,7,8,9 |
| 36 | PARAM_CH2_COMP_attack | `Comp2.Attack` | COMPAttack | 1000 | 1 | 100 | 0 | 1 | 1 | 27 | 0,1,6,7,8,9 |
| 37 | PARAM_CH2_COMP_release | `Comp2.Release` | COMPRelease | 1000 | 0 | 10000 | 0 | 1 | 1 | 123 | 0,1,6,7,8,9 |
| 38 | PARAM_CH2_EQ_on | `EQ2.On` | OnOff | 1000 | 0 | 0 | 0 | 0 | 1 | 0 | 0,1,6,7,8,9 |
| 39 | PARAM_CH2_EQBAND1_type | `EQ2.Low.Type` | PEQType | 1000 | 0 | 4 | 0 | 1 | 1 | 0 | 0,1,6,7,8,9 |
| 40 | PARAM_CH2_EQBAND1_frequency | `EQ2.Low.Freq` | PEQFrequency | 1 | 0 | 120 | 0 | 1 | 1000 | 106 | 0,1,6,7,8,9 |
| 41 | PARAM_CH2_EQBAND1_gain | `EQ2.Low.Gain` | PEQGain | 100 | -180 | 180 | 0 | 1 | 10 | -4 | 0,1,6,7,8,9 |
| 42 | PARAM_CH2_EQBAND1_q | `EQ2.Low.Q` | PEQQ | 1 | 0 | 40 | 0 | 1 | 1000 | 4 | 0,1,6,7,8,9 |
| 43 | PARAM_CH2_EQBAND2_type | `EQ2.MidLow.Type` | PEQType | 1000 | 0 | 4 | 0 | 1 | 1 | 0 | 0,1,6,7,8,9 |
| 44 | PARAM_CH2_EQBAND2_frequency | `EQ2.MidLow.Freq` | PEQFrequency | 1 | 0 | 68 | 0 | 1 | 1000 | 710 | 0,1,6,7,8,9 |
| 45 | PARAM_CH2_EQBAND2_gain | `EQ2.MidLow.Gain` | PEQGain | 100 | -180 | 180 | 0 | 1 | 10 | -1 | 0,1,6,7,8,9 |
| 46 | PARAM_CH2_EQBAND2_q | `EQ2.MidLow.Q` | PEQQ | 1 | 0 | 40 | 0 | 1 | 1000 | 7 | 0,1,6,7,8,9 |
| 47 | PARAM_CH2_EQBAND3_type | `EQ2.MidHigh.Type` | PEQType | 1000 | 0 | 4 | 0 | 1 | 1 | 0 | 0,1,6,7,8,9 |
| 48 | PARAM_CH2_EQBAND3_frequency | `EQ2.MidHigh.Freq` | PEQFrequency | 1 | 0 | 68 | 0 | 1 | 1000 | 2500 | 0,1,6,7,8,9 |
| 49 | PARAM_CH2_EQBAND3_gain | `EQ2.MidHigh.Gain` | PEQGain | 100 | -180 | 180 | 0 | 1 | 10 | 1.5 | 0,1,6,7,8,9 |
| 50 | PARAM_CH2_EQBAND3_q | `EQ2.MidHigh.Q` | PEQQ | 1 | 0 | 40 | 0 | 1 | 1000 | 0.63 | 0,1,6,7,8,9 |
| 51 | PARAM_CH2_EQBAND4_type | `EQ2.High.Type` | PEQType | 1000 | 0 | 4 | 0 | 1 | 1 | 0 | 0,1,6,7,8,9 |
| 52 | PARAM_CH2_EQBAND4_frequency | `EQ2.High.Freq` | PEQFrequency | 1 | 0 | 68 | 0 | 1 | 1000 | 4500 | 0,1,6,7,8,9 |
| 53 | PARAM_CH2_EQBAND4_gain | `EQ2.High.Gain` | PEQGain | 100 | -180 | 180 | 0 | 1 | 10 | 0 | 0,1,6,7,8,9 |
| 54 | PARAM_CH2_EQBAND4_q | `EQ2.High.Q` | PEQQ | 1 | 0 | 40 | 0 | 1 | 1000 | 0.7 | 0,1,6,7,8,9 |
| 55 | PARAM_Reverb_revTime | `Rev.RevTime` | RevRevTime | 100 | 3 | 300 | 28 | 1 | 1 | 2.8 | 0,1,2,3,10,11,12 |
| 56 | PARAM_Reverb_diffusion | `Rev.Diffusion` | Dummy | 1000 | 0 | 10 | 10 | 1 | 1 | 10 | 0,1,2,3,10,11,12 |
| 57 | PARAM_Reverb_hpf | `Rev.HPF CUT` | PEQFrequency | 1 | 0 | 104 | 0 | 1 | 1000 | 20 | 0,1,2,3,10,11,12 |
| 58 | PARAM_Reverb_lpf | `Rev.LPF CUT` | PEQFrequency | 1 | 0 | 42 | 0 | 1 | 1000 | 10000 | 0,1,2,3,10,11,12 |
| 59 | PARAM_Reverb_revDelay | `Rev.RevDelay` | RevDelay | 100 | 1 | 993 | 32 | 1 | 1 | 3.2 | 0,1,2,3,10,11,12 |
| 60 | PARAM_Reverb_density | `Rev.Density` | Dummy | 1000 | 0 | 4 | 4 | 1 | 1 | 4 | 0,1,2,3,10,11,12 |
| 61 | PARAM_Reverb_erBalance | `Rev.E/R balance` | Dummy | 1000 | 1 | 127 | 99 | 1 | 1 | 99 | 0,1,2,3,10,11,12 |
| 62 | PARAM_Reverb_initialDelay | `Rev.InitialDelay` | RevDelay | 100 | 1 | 993 | 158 | 1 | 1 | 15.8 | 0,1,2,3,10,11,12 |
| 63 | PARAM_Reverb_highDamp | `Rev.HighDump` | Dummy | 1000 | 1 | 8 | 7 | 1 | 1 | 7 | 0,1,2,3,10,11,12 |
| 64 | PARAM_Reverb_fbLevel | `Rev.F/B Level` | Dummy | 1000 | 59 | 69 | 64 | 1 | 1 | 64 | 0,1,2,3,10,11,12 |
| 65 | PARAM_Effect_OutputLevel | `Rev.OutputLevel` | Dummy | 1000 | -124 | 0 | 0 | 1 | 1 | 0 | 0,1 |
| 66 | PARAM_CH2_AmpSimOn | `Amp.On` | OnOff | 1000 | 0 | 1 | 0 | 1 | 1 | 0 | 0,1,6,7,8,9 |
| 67 | PARAM_Amp_highLow | `Amp.High` | OnOff | 1000 | 0 | 1 | 0 | 1 | 1 | 0 | 0,1,6,7,8,9 |
| 68 | PARAM_Amp_gain | `Amp.Gain` | Dummy | 1000 | 0 | 100 | 0 | 1 | 1 | 100 | 0,1,6,7,8,9 |
| 69 | PARAM_Amp_master | `Amp.Master` | Dummy | 1000 | 0 | 100 | 0 | 1 | 1 | 49 | 0,1,6,7,8,9 |
| 70 | PARAM_Amp_treble | `Amp.Treble` | Dummy | 1000 | 0 | 100 | 0 | 1 | 1 | 30 | 0,1,6,7,8,9 |
| 71 | PARAM_Amp_middle | `Amp.Middle` | Dummy | 1000 | 0 | 100 | 0 | 1 | 1 | 80 | 0,1,6,7,8,9 |
| 72 | PARAM_Amp_bass | `Amp.Bass` | Dummy | 1000 | 0 | 100 | 0 | 1 | 1 | 66 | 0,1,6,7,8,9 |
| 73 | PARAM_Amp_presence | `Amp.Presence` | Dummy | 1000 | 0 | 78 | 0 | 1 | 1 | 29 | 0,1,6,7,8,9 |
| 74 | PARAM_Amp_outputLevel | `Amp.OutputLevel` | Dummy | 1000 | 0 | 127 | 0 | 1 | 1 | 42 | 0,1,6,7,8,9 |
| 75 | PARAM_CH1_CompEqOn | `CompEQ.On` | OnOff | 1000 | 0 | 1 | 0 | 1 | 1 | 0 | 0,1,2,3 |
| 76 | PARAM_CH1_EffectSendOn | `Effect1.On` | OnOff | 1000 | 0 | 1 | 0 | 1 | 1 | 0 | 0,1,2,3,10 |
| 77 | PARAM_CH2_EffectSendOn | `Effect2.On` | OnOff | 1000 | 0 | 0 | 0 | 0 | 1 | 0 | 0,1,10 |
| 78 | PARAM_CH1_OutputLevel | `Ch1OutputLevel` | OnOff | 1 | 0 | 0 | 0 | 0 | 1 | (empty) | 0 |
| 79 | PARAM_CH2_OutputLevel | `Ch2OutputLevel` | OnOff | 1 | 0 | 0 | 0 | 0 | 1 | (empty) | 0 |
| 80 | PARAM_Reverb_DryWet | `Rev.Dry/Wet` | Level | 1000 | -141 | 0 | 0 | 1 | 1 | -0.1 | 0,1,2,3,10,11,12 |
| 81 | PARAM_FootSwitchFunction | - | Dummy | 1000 | 0 | 2 | 0 | 1 | 1 | - | - |

Table source: attribution table at runtime address `0x102ce6940` (82 entries of 40 bytes:
`{int id; int scale; int initial; int min; int max; int step; int scaling; int pad; Expression* expr}`) [mem],
names from moc data [static], keys from `_g_ppszColumnNameTbl` [static], scene-type membership from
`SceneDataFactory` (dumped by constructing each scene type in the harness) [dyn].

Notes:

- IDs 30, 32, 38, 77 (CH2 `hpfOn`, `COMP_on`, `EQ_on`, `EffectSendOn`) and 78, 79 have min = max = 0 and step 0 in the
  table, unlike their CH1 twins (min 0, max 1). This is what the binary contains. The OnOff expression does not use
  min/max, so toggling still works.
- IDs 78/79 (`CH1_OutputLevel`, `CH2_OutputLevel`) use the OnOff expression with scale 1: they are not user parameters
  in this app version (the columns are empty in `scene_system_00.csv`, absent from user scenes).
- The factory default of `Rev.Dry/Wet` is `-0.1` (stored -100): the bridge value is `-100 / 1000 = 0` (integer
  division truncates toward zero), so the UI shows `0dB` while the stored/transmitted value is -100.
- "Dummy" rows are parameters with no dedicated formatter: the app shows them as plain integers (`"%d"`).

### 1.3 Meter IDs

QML enum `MeterDataID.ID` (registered as `YQMeterID`) [static: moc data]:

| ID | QML `MeterDataID.` |
|---|---|
| 0 | METER_DUMMY |
| 1 | METER_CH1_Input |
| 2 | METER_CH2_Input |
| 3 | METER_CH1_CompGR |
| 4 | METER_CH2_CompGR |
| 5 | METER_CH1_Output |
| 6 | METER_CH2_Output |
| 7 | METER_Effect_L |
| 8 | METER_Effect_R |
| 9 | METER_MasterOut_L |
| 10 | METER_MasterOut_R |
| 11 | METER_CH1_Output_AG01 |
| 12 | METER_Max |

### 1.4 Stored value encoding (`RascalParameterDB`)

Singleton. Layout [static]: mutex at +0, `int values[82]` at +0x40, `unsigned dirty[82]` at +0x188. Valid IDs 1..81.

**Stored int = engineering value x 1000**, for every parameter, where "engineering value" is exactly the number
written in the CSV scene files:

| Kind | Engineering unit | Example CSV | Stored int |
|---|---|---|---|
| on/off | 0 or 1 | `1` | 1000 |
| level (fxSend, Dry/Wet) | integer step -141..0 (not dB; -141 = -INF) | `-20` | -20000 |
| pan | -63..63 | `0` | 0 |
| frequency | Hz | `106` | 106000 |
| EQ gain, comp make-up gain | dB | `-4.5` | -4500 |
| Q | Q | `0.7` | 700 |
| EQ type | 0..4 | `2` | 2000 |
| comp threshold | dB | `-24` | -24000 |
| comp ratio | ratio (INF = 999.999) | `4` | 4000 |
| comp attack / release | ms | `27` | 27000 |
| reverb time | seconds | `2.8` | 2800 |
| reverb delays | ms | `15.8` | 15800 |
| other reverb / amp values | raw device integer | `64` | 64000 |

Conversion on scene load is `(int)trunc((float)(csv_double * 1000.0))` (single-precision intermediate) [static].
Saving writes `stored / 1000` with `"%.3f"` (see presets-and-scenes.md).

Dirty flags: `setValue(id, v, mask)` stores and ORs `mask` into `dirty[id]` only if the value differs;
`value(id, &v, mask)` reads and clears the `mask` bits; `setDirty` ORs; `isDirty` tests [static].
Masks seen: 8 = "changed by UI/app" (`agdsp_setParameter`), 3 = "changed by scene load", 6 cleared by
`agdsp_getParameter`, 0 in `agdsp_saveScene`. The consumer of these bits is the MIDI sync thread (teammate's module).

`calculateHash` = `calculateMD3` over the first 300 bytes (`values[0..74]`) [static].

## 2. RascalModelBridge

Singleton (`RascalModelBridge::instance()`), owner of the attribution table and the observer list.

### 2.1 Read

`int value(ParameterID id)` = `DB.values[id] / scale[id]` (signed integer division, truncation toward zero) [static].

`attribution(id)` returns the table entry (section 1.2).

### 2.2 Write: `setValue(ParameterID id, int v)`

```
rid = toRascalID(id)                         # identity
if normalizeEQValues(rid, v):  return        # EQ band parameter that was handled/vetoed (2.4)
if normalizeCompValues(rid, v): return       # compressor module (see compressor part)
CGRascalApp::agdsp_setParameter(rid, v * scale[id])
```

`v` is the bridge value (stored / scale). No clamping to min/max happens here: range limiting is the job of the
Expression's `setValue` (section 3) and of the QML controls. [static]

### 2.3 `CGRascalApp::agdsp_setParameter(id, stored)` and transmit trigger [static]

```
if id != 75 (CH1_CompEqOn):
    if DB.values[id] == stored: return               # no change: no tx, no notification
conn.agdsp_setParameter(id, stored, noTx = app.flag0)   # flag0 is 0 after construction
RascalModelBridge::notifyParamChanged(id, stored)    # -> every observer.onValueChanged(id, ...)
```

ID 75 is always forwarded, even when unchanged (it is the "COMP/EQ" hardware-button mirror).

`CAGDSPCONNECTION::agdsp_setParameter(id, stored, noTx)`:

1. `id > 81` -> error `0xffff8005`.
2. `id == 75` and a sync thread exists -> `syncThread.enableCompEqSWNotifyMask()`.
3. `DB.setValueWithLock(id, stored, 8)`.
4. "Edited" flags (used for the `*` / edited state of the preset selectors). Using the CSV key of `id`:
   - if `!ch1Edited` and key is valid for scene type 4 (CH1 detail lib) -> `ch1Edited = true`, notify library observers `onLibraryStateChanged(4)`;
   - else if `!ch2Edited` and key valid for type 8 -> `ch2Edited = true`, notify `(8)`;
   - else if `!reverbEdited` and key valid for type 11 -> `reverbEdited = true`, notify `(11)`.
   (flags at `CAGDSPCONNECTION+0x48/+0x49/+0x4a`; cleared by `agdsp_loadScene` of the matching library type.)
5. `id == 75` -> `DB.setDirty(75, 8)` (forces a send even if unchanged).
6. `!noTx` and sync thread exists -> `syncThread.syncRequest()` (send dirty parameters to the device).

`RascalModelBridge::triggerTx()` = `syncThread.syncRequest()`; `triggerTxAll()` = `syncThread.syncAllRequest()`
(full dump). The MIDI encoding itself is in the device-protocol part.

`notifyParamChanged(id, stored)` calls `onValueChanged(paramID, stored / scale)` on every observer. The division
is done unsigned 64-bit, so the second argument is garbage for negative values; `YQParameterAccessor` ignores it and
re-reads through `value()`.

### 2.4 EQ band interdependent limits (`normalizeEQValues`)

Only the 32 parameters of the 4-band EQs take part (IDs 12..27 for CH1, 39..54 for CH2). The HPF frequency
(IDs 4, 31) and all reverb parameters are written generically. For each band the bridge knows the IDs of
`type`, `freq`, `gain`, `q` (band table at runtime `0x102CE7660`) plus `(channel, band)`.

Everything in this section is reproduced by `reference/params.py` (`ParameterStore.set_value`,
`normalize_eq_*`) and was compared with the original code: 6000 random `RascalModelBridge::setValue` calls
(values and dirty flags) and 24000 calls of the four pure helpers, zero mismatches [dyn].

#### 2.4.1 Limit tables

Purpose: the device computes 16-bit fixed-point biquads; some (type, f, Q, gain) combinations are not representable,
so the app refuses or bends them.

- Frequency grid: 1025 points, `FREQ_GRID[i] = round(20 * 1000^(i/1024), 6)` Hz.
  `freq_index(f)` = 1024 if f >= 20000; 0 if f <= 20; else `(int)(ln(f * 0.05) * 1024/ln(1000) + 0.5)`.
- Gain grid: 361 points, -18.0..+18.0 dB in 0.1 dB. `gain_index(g)` = 360 if g >= 18; 0 if g <= -18; else `(int)((g + 18) * 10 + 0.5)`.
- Q grid (`g_QValueTbl`, 41 points): 0.1 0.11 **0.12** 0.14 0.16 0.18 0.2 0.22 0.25 0.28 0.32 0.35 0.4 0.45 0.5 0.56
  0.63 0.7 0.8 0.9 1.0 1.1 **1.2** 1.4 1.6 1.8 2.0 2.2 2.5 2.8 3.2 3.5 4.0 4.5 5.0 5.6 6.3 7.0 8.0 9.0 10.0.
  `q_index(q)` = 40 if q >= 10; 0 if q <= 0.01; else nearest grid point (exact midpoint goes up).
- Per (limit set, EQ type) there are two tables (raw copies in `reference/data/eq_ui_limit_tables.bin.zlib`,
  index in `eq_ui_limit_tables.json`):
  - gain table `[q_index][freq_index] -> (lo, hi)` gain indices (int16 pairs; `lo < 0` = no gain allowed);
  - Q table `[freq_index][gain_index] -> (lo, hi)` Q indices (int8 pairs; `lo < 0` = no Q allowed).
- Limit set per band (`g_psIirInitialParamTbl`, identical for both channels), with the band defaults used below:

  | band | param names | limit set | default freq | default Q | default gain |
  |---|---|---|---|---|---|
  | 0 | EQBAND1 / `Low` | 1 | 125 Hz | 0.7 | 0 dB |
  | 1 | EQBAND2 / `MidLow` | 0 | 1000 Hz | 0.7 | 0 dB |
  | 2 | EQBAND3 / `MidHigh` | 0 | 4000 Hz | 0.7 | 0 dB |
  | 3 | EQBAND4 / `High` | 0 | 10000 Hz | 0.7 | 0 dB |

- Table slot for `(set, type)`: set 0 -> `[4, 5, 6, 1, 0]`, set 1 -> `[11, 12, 13, 8, 7]` indexed by EQ type 0..4
  (peak, low shelf, high shelf, high pass, low pass); a type outside 1..4 uses the type-0 slot.
  Set 1 (used by band 1 / `Low`) forbids far less than set 0: its peak, low-shelf and low-pass gain tables contain no forbidden cell at all.

#### 2.4.2 Pure helpers

```
normalizeEQQ(f, g, &q, type, band):
    if type != 0: q = bandDefaultQ                    # shelves / HPF / LPF always use Q 0.7
    (lo, hi) = Qtable[freq_index(f)][gain_index(g)]
    if lo < 0: return false
    q = min(Q_GRID[hi], max(Q_GRID[lo], q)); return true

normalizeEQGain(f, &g, q, type, band):
    if type in (3, 4): g = bandDefaultGain            # HPF / LPF have no gain
    (lo, hi) = GainTable[q_index(q)][freq_index(f)]
    if lo < 0: return false
    g = min(hi*0.1 - 18, max(lo*0.1 - 18, g)); return true

normalizeEQFrequency(&f, g, q, type, band, prev):
    valid(i) := lo <= gain_index(g) <= hi  for (lo, hi) = GainTable[q_index(q)][i]
    fi = freq_index(f)
    if valid(fi): return true                          # f unchanged (NOT snapped to the grid)
    if prev > FLT_MIN:                                 # directional search, "prev" = current frequency
        if f >= prev and fi > 0:
            for i = fi-1 down to 0: if valid(i): f = FREQ_GRID[i]; return true
        if fi > 1023: return false
        for i = fi+1 .. 1024: if valid(i): f = FREQ_GRID[i]; return true
        return false
    else:                                              # no previous value: nearest valid, upper wins a tie
        for d = 1, 2, ...: if valid(fi+d): f = FREQ_GRID[fi+d]; return true
                           if valid(fi-d): f = FREQ_GRID[fi-d]; return true
        return false

normalizeEQParametersFromFilterType(&f, &g, &q, type, band):       # always returns true
    if normalizeEQQ(f, g, &q, ...): return true        # (q stays replaced by the default even when this fails)
    if normalizeEQGain(f, &g, q, ...): return true
    if normalizeEQFrequency(&f, g, q, ..., prev = 0): return true
    f, g, q = band defaults; return true
```

Note the direction rule of `normalizeEQFrequency` with a previous value: when moving **up** (f >= prev) it first
looks for the nearest valid frequency **below** the request (stop just before the forbidden zone), and only then
above; when moving down it only searches upward.

#### 2.4.3 What `setValue` does per parameter kind

`T, F, G, Q` = stored ints of the band's type/freq/gain/q; `int()` = C truncation; "generic write" =
`agdsp_setParameter(id, v * scale)` of section 2.2/2.3 (which is a no-op when the value is unchanged).

| Edited | Input `v` | Algorithm |
|---|---|---|
| type | 0..4 | `f=F/1000.0, g=G/1000.0, q=Q/1000.0`; `normalizeEQParametersFromFilterType(f,g,q, v)`; for each of f, g, q that changed: `agdsp_setParameter(its id, int(x*1000.0))`; then generic write of the type (`v*1000`). |
| freq | mHz | `type=int(T/1000.0)`, `prev=F/1000.0`, `f=v/1000.0`; `ok = normalizeEQFrequency(f, G/1000.0, Q/1000.0, type, band, prev)`. `ok` and f unchanged: generic write (`v`). `ok` and changed: write `int(f*1000.0)` (a 1025-grid value such as 599228, not a display-table value). Not ok: nothing is written; a `qDebug` line `freq: limited by Previous value  <Hz>  ->  <Hz>` is printed (the requested and the current frequency; which is printed first was not determined). |
| q | Q x 1000 | `q=v/1000.0`; `ok = normalizeEQQ(F/1000.0, G/1000.0, q, type, band)`. Unchanged: generic write. Changed: write `int(q*1000.0)` (may be 120 or 1200, which the display table shows as "0.11" / "1.1"). Not ok: nothing written. |
| gain | tenths of dB | `g=v/10.0`; `ok = normalizeEQGain(F/1000.0, g, Q/1000.0, type, band)`. Unchanged: generic write (`v*100`). Changed: write `int(g*1000.0)`. Not ok: nothing written. |

In the "changed" and "not ok" cases the bridge additionally notifies the edited parameter's observers
(`onValueChanged`), so the control that the user is dragging snaps back to the value that was really stored.
The value passed with that notification is `roundDownFreq/roundUpFreq` (resp. `roundDownQ/roundUpQ`) of the
written value, chosen by direction (down if the request was above the result); these helpers use the display
tables **without their last entry** (results are capped at 19 kHz / Q 9.0). `YQParameterAccessor` ignores the
notification argument, so this has no visible effect.

Consequences worth keeping in a re-implementation:

- A type change never fails; it may silently move Q (always to 0.7 for non-peaking types), gain (0 dB for HPF/LPF) and, as a last resort, frequency.
- Switching back to type 0 (peak) does **not** restore the old Q/gain.
- Frequency edits are vetoed (not clamped) when no valid frequency exists in the search direction.

### 2.5 Compressor interdependencies (`normalizeCompValues`)

`RascalModelBridge::normalizeCompValues(EnRascalID, int)` (`0x100012280`, helpers `normalizeCompThreshold`
`0x100012f90`, `normalizeCompRatio` `0x1000130e0`, `normalizeCompGain` `0x1000131f0`) is called second in
`setValue` and can also swallow the write. It is specified in the compressor part; `reference/params.py`
exposes the hook `ParameterStore.normalize_comp`.

## 3. Accessors and Expressions

### 3.1 `YQParameterAccessor` (QML type) [static: moc data + disassembly]

| Member | Kind | Notes |
|---|---|---|
| `paramID : ParameterID::ID` | property, READ/WRITE, NOTIFY `paramIDChanged` | default 0 (`PARAM_DUMMY`) |
| `valueChanged()` | signal | emitted when the bound parameter changes (any writer) |
| `paramIDChanged()` | signal | |
| `recalled()` | signal | emitted after a scene or library load, if `paramID != 0` |
| `QVariant value(ExpressionType type = NUMBER)` | invokable | |
| `void setValue(QVariant v, ExpressionType type = NUMBER)` | invokable | |
| `QVariant initial(type = NUMBER)` | invokable | |
| `QVariant minimum(type = NUMBER)` | invokable | |
| `QVariant maximuim(type = NUMBER)` | invokable | spelled `maximuim` (sic) |
| `QVariant step(type = NUMBER)` | invokable | |
| `QVariant scaling(type = NUMBER)` | invokable | |
| `enum ExpressionType { NUMBER = 0, BOOL = 1, STRING = 2, Index = 3 }` | enum | |

Behaviour:

- `setParamID(id)`: unregister as observer of the old ID, register for the new one, cache the attribution entry, emit `paramIDChanged`.
- `value(type)`: `paramID == 0` -> `QVariant(0)`; else `expr.value(bridge.value(paramID), attr, type)`.
- `setValue(v, type)`: `raw = expr.setValue(v.toInt(), attr, type)`; `bridge.setValue(paramID, raw)`.
  Note `QVariant::toInt()`: a QML double is rounded to nearest, a bool becomes 0/1, a non-numeric string becomes 0.
- `initial/minimum/maximuim/step/scaling(type)`: the Expression's method of the same name applied to the attribution.
- `onValueChanged(id, _)` -> emit `valueChanged()` if `id == paramID`.
- `onSceneLoaded` / `onLibraryLoaded` -> emit `recalled()` if `paramID != 0`.

### 3.2 `YQMeterDataAccessor` (QML type) [static]

| Member | Kind | Notes |
|---|---|---|
| `meterDataID : MeterDataID::ID` | property, READ/WRITE, NOTIFY `notifyMeterDataIDChanged` | setter emits only when the value changes |
| `notifyMeterDataIDChanged()` | signal | |
| `QVariant value()` | invokable | `QVariant(int)` = `RascalModelBridge::value(MeterDataID)` |
| `QVariant initial()` | invokable | always `0` |
| `QVariant minimum()` | invokable | `48` for `CH1_CompGR` / `CH2_CompGR` (IDs 3, 4), `36` for every other ID |
| `QVariant maximuim()` | invokable | `108` for IDs 3, 4; `127` otherwise (sic spelling) |
| `QVariant step()` | invokable | always `1` |

There is **no change signal for the meter value**: QML polls `value()` (timer driven, see the UI parts).

`RascalModelBridge::value(MeterDataID id)` looks the ID up in a static table (`0x10229acf0`, 12-byte entries
`{id, group, index}`) and returns the latest byte from `RASCAL::MeterPool::meterData(group, index)`
(0 when no data has been received yet):

| MeterDataID | group | index |
|---|---|---|
| 0 METER_DUMMY | 0 | 0 |
| 1 CH1_Input | 0 | 0 |
| 2 CH2_Input | 0 | 1 |
| 3 CH1_CompGR | 1 | 0 |
| 4 CH2_CompGR | 1 | 1 |
| 5 CH1_Output | 2 | 0 |
| 6 CH2_Output | 2 | 1 |
| 7 Effect_L | 3 | 0 |
| 8 Effect_R | 3 | 1 |
| 9 MasterOut_L | 4 | 0 |
| 10 MasterOut_R | 4 | 1 |
| 11 CH1_Output_AG01 | 5 | 0 |

The byte is the raw 7-bit meter value sent by the device (how the pool is filled: device-protocol part). The
min/max above are the display window the QML meters map onto their bar: level meters 36..127, gain-reduction
meters 48..108. The dB meaning of the raw byte is not defined in this module (open question).

### 3.3 Expression interface

Every attribution entry points to a stateless Expression object. Virtual slots [static]:

| Slot | Method | Base behaviour |
|---|---|---|
| 2 | `value(int bridgeValue, Attribution&, type)` | `translate(bridgeValue, type)` |
| 3 | `setValue(int v, Attribution&, type)` -> int bridge value | identity (returns `v`) |
| 4 | `initial(attr, type)` | `translate(attr.initial, type)` |
| 5 | `minimum(attr, type)` | `translate(attr.min, type)` |
| 6 | `maximum(attr, type)` | `translate(attr.max, type)` |
| 7 | `scaling(attr, type)` | NUMBER/Index: `attr.scaling`; BOOL: `!= 0`; STRING: decimal string |
| 8 | `step(attr, type)` | same as scaling, on `attr.step` |
| 9 | `translate(int v, type)` | NUMBER/Index: `v`; BOOL: `v != 0`; STRING: per class |

"Bridge value" = stored int / scale (section 2.1). **No Expression clamps to min/max** except where stated.

### 3.4 Expression classes

All rows below were confirmed by sweeping the original `value()` / `setValue()` of every parameter ID for all four
types in the harness [dyn]; `reference/vectors/params.json` holds the sweep and `reference/test_params.py` replays it
against `reference/params.py`.

| Class | Used by IDs | bridge value means | STRING format | Deviations from base |
|---|---|---|---|---|
| `ExpressionDummy` | 0, 56, 60, 61, 63, 64, 65, 68-74, 81 | integer | `"%d"` | none |
| `ExpressionValue` | (none; instance exists but is not referenced by the table) | integer | `"%d"` | none |
| `ExpressionOnOff` | 3, 5, 11, 30, 32, 38, 66, 67, 75-79 | 0/1 | `"ON"` if v != 0 else `"OFF"` | NUMBER/Index value -> `1` if v != 0 else `0` |
| `ExpressionLevel` | 1, 28, 80 | step -141..0 | v <= -141 -> `"-INF"`, else `"%ddB"` | none |
| `ExpressionPan` | 2, 29 | -63..63 | v < 0 `"L%d"` (abs), 0 `"C"`, v > 0 `"R%d"` | none |
| `ExpressionCOMPThreshold` | 6, 33 | dB | `"%ddB"` | none |
| `ExpressionCOMPAttack` | 9, 36 | ms | `"%dms"` | none |
| `ExpressionCOMPRelease` | 10, 37 | ms | `"%dms"` | none |
| `ExpressionCOMPRatio` | 7, 34 | stored ratio x 1000 | table below | index table, see 3.6 |
| `ExpressionPEQType` | 12, 16, 20, 24, 39, 43, 47, 51 | 0..4 | 0 `"Preak / Dip"` (sic), 1 `"Low Shelv"`, 2 `"High Shelv"`, 3 `"High Pass"`, 4 `"Low Pass"`, anything else `"Preak / Dip"` | none |
| `ExpressionPEQGain` | 14, 18, 22, 26, 41, 45, 49, 53 (EQ gain), 8, 35 (comp gain) | tenths of dB | 0 -> `"0dB"`; else `"%s%d.%ddB"` with sign, abs/10, abs%10 (`-4` -> `"-0.4dB"`, `180` -> `"18.0dB"`) | none |
| `ExpressionPEQFrequency` | 4, 31, 13, 40, 17, 21, 25, 44, 48, 52, 57, 58 | mHz (stored int itself, scale 1) | table text | index table, see 3.5 |
| `ExpressionPEQQ` | 15, 19, 23, 27, 42, 46, 50, 54 | Q x 1000 (scale 1) | table text | index table, see 3.5 |
| `ExpressionRevRevTime` | 55 | tenths of a second | `"%d.%ds"` (v/10, v%10) | none |
| `ExpressionRevDelay` | 59, 62 | tenths of a ms | `"%d.%dms"` | none |

For the "none" classes the UI works directly in bridge units: e.g. comp threshold slider -60..0 writes
`setValue(-24)` -> stored -24000; EQ gain slider -180..180 writes tenths (`setValue(-45)` -> stored -4500, scale 100);
reverb time 3..300 tenths of a second (scale 100: `28` -> stored 2800).

### 3.5 Table-indexed expressions: `ExpressionPEQFrequency`, `ExpressionPEQQ`

Each instance owns a list of `{int raw, QString text}`. Attribution min/max/initial are **indices** into the list
(min is always 0), `scaling` = 1000 (raw units per display unit).

- `value(raw, attr, type)`: `idx` = index of the last entry with `entry.raw <= raw` (0 if `raw` is below the first entry).
  NUMBER -> `entry[idx].raw`; BOOL -> `false`; STRING -> `entry[idx].text`; Index -> `idx`.
- `setValue(v, attr, type)`: Index -> `entry[v].raw` (no bounds check in the binary: callers must stay in 0..max);
  NUMBER -> snap down to the last entry `<= v` (first entry if below); BOOL / STRING -> 0.
- `initial/minimum/maximum(attr, type)`: NUMBER -> `entry[field].raw`; Index -> `field`; STRING -> text; BOOL -> false.

**Frequency master list**: 121 entries, 1/12-decade ISO-like series from 20 Hz to 20 kHz. Raw = Hz x 1000.

```
Hz : 20.0 21.2 22.4 23.6 25.0 26.5 28.0 30.0 31.5 33.5 35.5 37.5 40.0 42.5 45.0 47.5 50.0 53.0 56.0 60.0
     63.0 67.0 71.0 75.0 80.0 85.0 90.0 95.0
     100 106 112 118 125 132 140 150 160 170 180 190 200 212 224 236 250 265 280 300 315 335 355 375
     400 425 450 475 500 530 560 600 630 670 710 750 800 850 900 950
kHz: 1.00 1.06 1.12 1.18 1.25 1.32 1.40 1.50 1.60 1.70 1.80 1.90 2.00 2.12 2.24 2.36 2.50 2.65 2.80 3.00
     3.15 3.35 3.55 3.75 4.00 4.25 4.50 4.75 5.00 5.30 5.60 6.00 6.30 6.70 7.10 7.50 8.00 8.50 9.00 9.50
     10.0 10.6 11.2 11.8 12.5 13.2 14.0 15.0 16.0 17.0 18.0 19.0 20.0
```

Display text is exactly as printed above plus the unit: below 100 Hz one decimal (`"31.5Hz"`), 100..950 Hz integer
(`"106Hz"`), from 1 kHz three significant digits (`"1.06kHz"`, `"10.6kHz"`, `"20.0kHz"`).

Per-parameter sub-lists (contiguous slices of the master list; index 0 of the parameter = first slice entry):

| IDs | Slice of master list | Range | Count (max index) |
|---|---|---|---|
| 13, 40 (band 1 freq) | 0..120 | 20 Hz .. 20 kHz | 121 (120) |
| 17, 21, 25, 44, 48, 52 (bands 2-4 freq) | 52..120 | 400 Hz .. 20 kHz | 69 (68) |
| 4, 31 (HPF = band 5 freq) | 0..59 | 20 Hz .. 600 Hz | 60 (59) |
| 57 (reverb HPF) | 0..104 | 20 Hz .. 8 kHz | 105 (104) |
| 58 (reverb LPF) | 68..110 | 1 kHz .. 11.2 kHz | 43 (42) |

**Q list**: 41 entries (static table `0x102CD5340`), raw = Q x 1000, attribution max index 40:

```
raw : 100 110 125 140 160 180 200 220 250 280 320 350 400 450 500 560 630 700 800 900
      1000 1100 1250 1400 1600 1800 2000 2200 2500 2800 3200 3500 4000 4500 5000 5600 6300 7000 8000 9000 10000
text: "0.1" "0.11" "0.125" "0.14" "0.16" "0.18" "0.2" "0.22" "0.25" "0.28" "0.32" "0.35" "0.4" "0.45" "0.5"
      "0.56" "0.63" "0.7" "0.8" "0.9" "1.0" "1.1" "1.25" "1.4" "1.6" "1.8" "2.0" "2.2" "2.5" "2.8" "3.2" "3.5"
      "4.0" "4.5" "5.0" "5.6" "6.3" "7.0" "8.0" "9.0" "10.0"
```

(The DSP-side Q table used by the limiter in 2.4 has 0.12 and 1.2 where this display table has 0.125 and 1.25.)

### 3.6 `ExpressionCOMPRatio`

15-entry table (runtime `0x102CE80C0`), index 0..14 (attribution min 0, max 14):

| index | stored / bridge value | STRING |
|---|---|---|
| 0 | 1100 | `"1.1 : 1"` |
| 1 | 1300 | `"1.3 : 1"` |
| 2 | 1500 | `"1.5 : 1"` |
| 3 | 1700 | `"1.7 : 1"` |
| 4 | 2000 | `"2.0 : 1"` |
| 5 | 2500 | `"2.5 : 1"` |
| 6 | 3000 | `"3.0 : 1"` |
| 7 | 3500 | `"3.5 : 1"` |
| 8 | 4000 | `"4.0 : 1"` |
| 9 | 5000 | `"5.0 : 1"` |
| 10 | 6000 | `"6.0 : 1"` |
| 11 | 8000 | `"8.0 : 1"` |
| 12 | 10000 | `"10.0 : 1"` |
| 13 | 20000 | `"20.0 : 1"` |
| 14 | 999999 | `"INF : 1"` |

- `setValue(idx, attr, anyType)` -> `table[idx].raw`; out-of-range `idx` -> 1100.
- `value(raw, attr, type)`: `idx` = index of the entry whose raw value **equals** `raw` exactly, else 0.
  NUMBER / Index -> `idx`; BOOL -> `idx != 0`; STRING -> text.
- Scale is 1, so the stored int is the table raw value (ratio x 1000; `INF` = 999999).

## Verification status

Run `python3 reference/test_params.py` (about 128,800 vectors, all reproduced by `reference/params.py`).
Harness sources that produced the vectors are kept in `reference/harness_params/` (they `dlopen` a copy of the
original binary and call individual functions; no Qt application, no MIDI, the app itself is never launched).

| Topic | How verified |
|---|---|
| Enum names / numeric IDs (parameters, meters) | static: moc metadata |
| CSV key per ID, scene-type key sets | static table + dynamic dump of `SceneDataFactory` |
| Attribution table (scale, min, max, initial, step, scaling, expression class) | read from process memory after the original initialiser ran |
| All Expression classes: `value`, `setValue` for 4 types over full ranges, `initial/minimum/maximum/step/scaling` | **dynamic**, 119,573 vectors |
| `normalizeEQFrequency / Q / Gain / ParametersFromFilterType`, limit tables, `roundUp/Down*` | **dynamic**, 6,053 vectors in the file (24,000 compared during development) |
| `RascalModelBridge::setValue` + `value` for the 32 EQ band parameters (stored values and dirty flags) | **dynamic**, 3,000 vectors in the file (6,000 compared) |
| Generic write path (`agdsp_setParameter`, id 75 special case, edited flags, tx trigger, observer notification) | static only |
| `YQParameterAccessor`, `YQMeterDataAccessor`, meter mapping | static only |
| `normalizeCompValues` | not covered here (compressor part) |

## Open questions

- **Dirty-mask bit meanings** (1, 2, 4, 8) are only known by usage (8 = UI edit, 3 = scene load, 6 cleared by `agdsp_getParameter`). The reader is the sync thread (device-protocol part). [static only]
- **Meter raw byte -> dB** mapping is not in this module; only the display windows 36..127 and 48..108 are known. [static only]
- `YQParameterAccessor` / `YQMeterDataAccessor` method bodies, `agdsp_setParameter`, the edited flags and the notification paths were read from disassembly only (they need a running Qt object graph); the Expressions, the EQ helpers and `RascalModelBridge::setValue/value` were executed. The "edited" flag update and `syncRequest` call are therefore [static].
- CH2 on/off attributions with min = max = 0 (IDs 30, 32, 38, 77): the table content is certain [mem]; whether any QML control depends on `minimum()/maximuim()` for these IDs was not checked here (see UI parts).
- `ExpressionPEQFrequency/PEQQ::setValue(Index)` with an out-of-range index reads outside the list in the original (undefined); the reference returns `None`.
- `normalizeCompValues` is specified by the compressor part; this document only fixes the call order.
