# DSP: compressor, pan / levels, effect switches, foot switch

Status: verified. Every transmit-path algorithm below was executed in the original binary and the
reference implementation reproduces it bit-exactly (section 9).

Sources (AGController 1.0.2, x86_64): `RASCAL::SyncThread::syncCompParams` 0x100070120,
comp-struct normaliser 0x100076b20, part packer 0x100076ef0, `DRC_CoefMaker` 0x100051110
(`IsNum`, `Fix`, `Round`, `FltToFix16`, `FltToFix16E`, `FltToFix28`), `RascalConv::SearchValue` 0x10005c940,
`syncPanLevels` 0x100072460 (`PanPot_GetLeftChlLevel`, `Gain_GetDspValue`, `Level_dB2Lin`, `Level_GetDspValue`),
`syncSwitchStates` 0x100071f00, `syncFootSWFunc` 0x1000747a0, `enableCompEqSWNotifyMask` 0x100076740,
`RascalModelBridge::normalizeCompValues` 0x100012280 (+ `normalizeCompThreshold/Ratio/Gain`),
`CompCalc` / `CompCalc2` 0x100038ee0..0x100039370.

Envelope, 7-bit packing, sequence numbers and acks are in `protocol-wire.md`. The six HPF/COMP/EQ on-off
switch records (`syncCompEQParams`) are in `dsp-eq-hpf.md` §5.2. This part gives DSP addresses and word contents.

All multi-byte payload fields are little-endian unsigned 16-bit words. A cmd 0x1000 record is
`u16 addr, u16 (n-1), n x u16`.

## 1. Inputs

`RascalParameterDB::value(id, out, mask)` returns the stored int32 and clears `dirty[id] & mask`;
`isDirty(id, mask)` tests `dirty[id] & mask`. Every function here uses mask 9 (bits 0 and 3), except
the foot switch (mask 8). Stored integer = engineering value x 1000.

| id ch1 | id ch2 | name | unit | used as |
|---|---|---|---|---|
| 1 | 28 | FXSendN | dB | level, DSP addr 521 / 522 |
| 2 | 29 | PanN | -63..+63 | pan pair, DSP addr 654 / 657 |
| 6 | 33 | CompN.Threshold | dB | comp |
| 7 | 34 | CompN.Ratio | ratio (999999 = infinity) | comp |
| 8 | 35 | CompN.Gain | dB | comp |
| 9 | 36 | CompN.Attack | ms | comp |
| 10 | 37 | CompN.Release | ms | comp |
| 65 | | Rev.OutputLevel | dB | level, DSP addr 660 |
| 66 | | Amp.On | 0 / non-0 | switch index 3 |
| 75 | | CompEQ.On | 0 / non-0 | switch index 2 |
| 76 | | Effect1.On | 0 / non-0 | switch index 0 |
| 77 | | Effect2.On | 0 / non-0 | switch index 1 |
| 78 | | Ch1OutputLevel | dB | level, DSP addr 656 |
| 79 | | Ch2OutputLevel | dB | level, DSP addr 659 |
| 80 | | Rev.Dry/Wet | dB | level written twice, DSP addr 652..653 |
| 81 | | (no name; foot switch function) | enum x 1000 | cmd 0x1050 |

Ids were read from `_g_ppszColumnNameTbl` (0x102cdcdf0), index = id.

Call order inside `SyncThread::sync(force)`: syncCompParams, syncEQParams, syncCompEQParams,
syncSwitchStates, syncPanLevels, syncReverbParams, syncAmpSimParams, syncFootSWFunc.

## 2. Compressor (`syncCompParams(force)`)

### 2.1 Sequence

For channel c = 0, 1 (ids base = 6 + 27c), under the DB lock: read dirty flags d0..d4 then values v0..v4
of ids base..base+4 (the read clears mask 9 on all five).

* If no flag is set and `force` is false: skip this channel.
* If any `value()` failed: log, return false.
* Otherwise compute the 11 coefficient words (2.2-2.4). If `DRC_CoefMaker` returns non-zero:
  log "fail to convert coef", stop the whole function (channel 2 is not even read) and return true.
* Send up to three records, in this order, each followed by an ack wait:

| part | condition | DSP address | words |
|---|---|---|---|
| 1 | d0 or d1 or d2 or force | B + 0 | coef[0], coef[1], coef[2] |
| 3 | d3 or force | B + 5 | coef[5..10] (6 words) |
| 4 | d4 or force | B + 3 | coef[3] |

  with B = 45 (0x2D) for channel 1 and 60 (0x3C) for channel 2. cmd = 0x1000.
  Payload sizes: 10, 16 and 6 bytes. coef[4] (hold) is never transmitted.
* A send error, lost ack or non-zero ack aborts the function with return value false.

Return value: `force`, or true once any channel was processed.

(The packer also knows part 0 = coef[0..1] at +0 and part 2 = coef[1] at +1; this function never asks for them.)

### 2.2 From DB integers to normalised parameters

All arithmetic is IEEE double. `rnd(x)` = truncate(x + 0.5) for x >= 0, truncate(x - 0.5) for x < 0.

```
thr     = rnd(v0 * 0.001)                       (int)
ratio   = v1 * 0.001 ; if ratio > 20.0: ratio = DBL_MAX     (infinity:1)
gain    = v2 * 0.001
attack  = rnd(v3 * 0.001)                       (int, later treated as uint32)
release = v4 * 0.001
```

Normaliser 0x100076b20, for each of (thr; range -90..0 step 1), (gain; -74.7..18 step 0.1),
(attack as double of the uint32; 0..100 step 1):

```
if x < min: x = min
elif x > max: x = max
else:
    a = rnd(x*100) ; b = rnd(step*100)            (ints)
    if a % b != 0:                                 (C remainder)
        m = |a| ; r = m % b
        m = m - r + (b if r >= b/2 else 0)         (b/2 = C integer division)
        x = sign(a) * m / 100.0
    (else x is left untouched)
```

then `ratio = SearchValue(ratio, RATIO_TABLE)`, `release = SearchValue(release, RELEASE_TABLE)`,
and finally: if gain != 0 and ratio == 1.0 then gain = 0; if attack > 100 then attack = 100;
if release > 15800 then release = 15800.

`SearchValue(x, tbl)`: i = first index with tbl[i] >= x. If none: last element. If tbl[i] == x: x.
If i == 0: tbl[0]. Otherwise the nearer of tbl[i-1], tbl[i]; a tie goes to tbl[i].

RATIO_TABLE (16): 1.0 1.1 1.3 1.5 1.7 2.0 2.5 3.0 3.5 4.0 5.0 6.0 8.0 10.0 20.0 DBL_MAX

RELEASE_TABLE (137, ms):
```
0.241 5 11 16 21 27 32 37 43 48 53 59 64 69 75 80 85 91 96 101 107 112 117 123 128 133 139 144 149 155 160 165
171 176 187 197 208 219 229 240 251 261 272 283 293 304 315 325 336 347 368 389 411 432 453 475 496 517 539 560
581 603 624 645 667 688 730 773 816 858 901 944 986 1030 1070 1110 1160 1200 1240 1290 1330 1370 1460 1540 1630
1710 1800 1880 1970 2050 2140 2220 2310 2390 2480 2570 2650 2740 2910 3080 3250 3420 3590 3760 3930 4100 4270
4440 4610 4780 4950 5120 5300 5470 5810 6150 6490 6830 7170 7510 7850 8200 8540 8880 9220 9560 9900 10200 10600
10900 11600 12300 13000 13700 14300 15000 15800
```

### 2.3 `DRC_CoefMaker(param, coef)`

Parameter block handed over (defaults from the constructor 0x100079290 in brackets):

| off | type | field | value |
|---|---|---|---|
| 0 | u32 | shift ("knee" in 6.02 dB steps, range 0..14) | constant 0, never written by the app |
| 4 | i32 | threshold dB (-90..0) | thr [-20] |
| 8 | f64 | ratioInv (0..1) | 1.0 / ratio [0.25] |
| 16 | f64 | gain dB (-74.7..18) | gain [6.0] |
| 24 | u32 | attack ms (0..100) | attack [30] |
| 28 | u32 | hold (0..5460) | constant 1, never written by the app |
| 32 | f64 | release ms (0.241..15800) | release [208.0] |

Helpers: `Fix(x)` = truncate toward zero. `Round(x)` = round half to even.
`Q15(x)`: v = floor(x*32768 + 0.5); 0x7FFF if v >= 32768; 0x8000 if v < -32768; else v & 0xFFFF.
`Q15E(x)`: v = floor(x*32768 + 0.5); 0 if v == 0; 0x7FFF if v == 32768; "overflow" (low word 0) if v < -32768 or v > 32768; else v.
`Q27(x)`: v = floor(x*2^27 + 0.5); 0x7FFFFFF if v >= 2^27; 0x8000000 if v < -2^27; else v.

```
ri    = Fix(ratioInv * 10000) / 10000
coef2 = Q15(0.5 * ri)
gain  = Fix(gain * 100) / 100
A     = Fix(shift*6.02*(1 - ri) + (ri - 1)*thr)
coef0 = Q15E(10 ** (A / -20))
if ri != 1 and A/(ri - 1) < -96: error 0x79
if ri == 1 and gain != 0: gain = 0
B     = Fix(shift*6.02*(1 - ri) + ((ri - 1)*thr - gain))
coef1 = Q15E(10 ** (B / -20))
validity: if coef0 (as int16) >= 0 and coef0 > 0x1000:  require coef1 > 5
          else:                                         require coef1 >= 6 and coef0 - coef1 <= 0x1000
          otherwise error 0x77
release = Fix(release * 1000) / 1000
coef3 = 65535 if release == 0.241 else Round(15.812174479166666 / (release * 0.001))      (low 16 bits)
coef4 = Round(hold * 1000 / 167)                                                           (= 6)
if attack == 0: coef5..10 = 0x4000, 0, 0, 0, 0, 0
else:
    fc = Fix(1.0 / (attack/1000 * 6.28318530717958))
    t  = tan(fc * 6.28318530717958 * 2.0833333333333333e-05 * 0.5)          (fs = 48 kHz)
    a  = Q27(t/(1 + t) * 0.5) ; b = Q27((1 - t)/(1 + t) * 0.5)
    coef5 = a >> 12 ; coef6 = a & 0xFFF ; coef7 = a >> 12 ; coef8 = a & 0xFFF
    coef9 = b >> 12 ; coef10 = b & 0xFFF
```

A and B are whole dB, so coef0/coef1 only take the values `Q15E(10**(-n/20))`, n integer.
Because `Q15E` reports overflow as a zero low word, B < 0 (make-up gain larger than the gain reduction
at 0 dBFS, plus 1 dB slack from the truncation) always ends in error 0x77 and nothing is sent.
Range errors (IsNum): 0x67/0x6C shift, 0x71/0x78 threshold, 0x7A ratioInv, 0x73/0x7B gain,
0x76/0x7E release, 0x75/0x7D hold, 0x74/0x7C attack (first = not an integer, second = out of range).

### 2.4 Meaning of the words (inferred from the maths, not from device documentation)

coef0 = static curve gain at 0 dBFS before make-up (Q15), coef1 = the same including make-up,
coef2 = 0.5/ratio (Q15), coef3 = release rate, coef5..10 = one-pole low-pass for the attack detector
(b0 = b1 = t/(1+t), a1 = (1-t)/(1+t), each halved, 28-bit value split into high 16 and low 12 bits).

## 3. UI-side threshold / ratio / gain interlock (`normalizeCompValues(id, uiValue)`)

Not part of the transmit path but it is what keeps `DRC_CoefMaker` away from error 0x77.
Called from `RascalModelBridge::setValue` for ids 6,7,8 / 33,34,35; UI units: threshold in dB (-60..0),
gain in 0.1 dB, ratio as ratio x 1000. Ratio index: 1100 1300 1500 1700 2000 2500 3000 3500 4000 5000 6000
8000 10000 20000 999999 -> 0..14 (anything else: "no found ratio index", no change).
Table `GAIN_RANGE[15][61]` of float32 pairs (min, max) at 0x102b6c360, indexed [ratioIdx][thr + 60];
lo = max(0, ceil(float32(min * 1000))), hi = floor(float32(max * 1000)), "fits" = lo <= gain_mdB <= hi.

* threshold changed: starting at the new threshold and walking down 1 dB at a time, take the first
  threshold whose entry fits the current gain; if it is not the requested one, store it (x 1000) instead.
  None down to -60: "fail to normalize COMP threshold".
* ratio changed: starting at the new ratio index and walking up, take the first ratio whose entry fits
  the current gain at the current threshold; none up to index 14: "invalid COMP ratio setting".
* gain changed: clamp to [lo, hi] of the current (ratio, threshold) entry.

The table is exported as `gain_range` in `reference/data/comp_levels_tables.json`. No entry has a positive
minimum, so the effective range is always 0..hi.

## 4. Pan and levels (`syncPanLevels(force)`)

Eight items, read (and cleared) under one lock, then processed in this order; an item is sent when it was
dirty or `force` is set. If nothing is dirty and `force` is false the function returns false.

| # | id | kind | DSP addr | words |
|---|---|---|---|---|
| 0 | 2 | pan | 654 | L, R |
| 1 | 29 | pan | 657 | L, R |
| 2 | 78 | level | 656 | g |
| 3 | 1 | level | 521 | g |
| 4 | 79 | level | 659 | g |
| 5 | 28 | level | 522 | g |
| 6 | 65 | level | 660 | g |
| 7 | 80 | level | 652 | g, g |

Pan: `p = clamp(rnd(v * 0.001), -63, 63)`; `L = G(PAN[p + 63])`, `R = G(PAN[63 - p])`, with
`G(x) = trunc(x * 16384)`, replaced by 0xFFFF when outside 0..0x7FFF. PAN is a 127-entry float32 table
(0x102b75b90) equal to sqrt(2)*cos((i/126)*pi/2): 1.41421 at i=0, 1.0 at i=63, 0 at i=126.
Centre = 0x4000 / 0x4000, hard left = 0x5A82 / 0x0000.

Level: `dB = SearchValue(v * 0.001, LEVEL_TABLE)` (same nearest rule, tie to the higher entry),
`lin = 10 ** (dB / 20)` (dB > 0 would give -1), `g = trunc(lin * 16384)` (0xFFFF if lin > 1 or lin < 0).
LEVEL_TABLE (824 entries): -DBL_MAX/100 ("-inf dB"); -138..-99 step 3; -96..-79 step 1; -78.0..-40.2 step 0.2;
-40.0..-20.1 step 0.1; -20.00..0.00 step 0.05 (each built as integer hundredths / 100.0).
0 dB = 0x4000. The "-inf" entry cannot be reached from an integer parameter; everything below about -84.3 dB
already truncates to 0.

Failure of any record aborts with return false; normal completion returns true.

## 5. Effect switches (`syncSwitchStates(force)`)

cmd 0x1030, payload 2 bytes `index, state` with state = (value != 0):

| index | id |
|---|---|
| 0 | 76 Effect1.On |
| 1 | 77 Effect2.On |
| 2 | 75 CompEQ.On |
| 3 | 66 Amp.On |

Sent in index order for every item that is dirty (mask 9) or when forced. Id 75 is special: when not forced
it is only read (and its dirty bits cleared) if it is dirty, and in that case the "COMP/EQ switch notify mask"
counter (SyncThread+0x9E0) is set to 5. `enableCompEqSWNotifyMask()` sets the same counter to 5 and is called
by `agdsp_setParameter` whenever id 75 is written. `onRxMeterAndStatus` ignores the device-reported COMP/EQ
switch state while the counter is non-zero and decrements it once per status message.

## 6. Foot switch function (`syncFootSWFunc(force)`)

Skipped (returns false) when the model string is exactly "AG03" or "AG06". Otherwise, if id 81 is dirty
under mask 8 or `force`: cmd 0x1050, payload 2 bytes `0x10, trunc(value / 1000) & 0xFF`.

## 7. On-screen curve classes (not in the transmit path)

`CompCalc2` is used only by `YQCompGraphCalc`. With threshold T, slope s (clamped to 0..1), knee K, gain G:
K == 0: y = x - max(x - T, 0)*s + G. K > 0, q = (x - T)/K: q < -1: y = x + G; q < 1: y = x - 0.25*K*s*(q+1)^2 + G;
else y = x - (x - T)*s + G. K < 0: returns 0. `CompCalc` (Table2Ratio, calcThreshold, getCompCurve, ...) has no
caller anywhere in the binary.

## 8. Worked examples (all produced by the original code; payload bytes in hex, words little-endian)

### 8.1 Compressor, cmd 0x1000, forced sync, channel 1 (channel 2: same words at 3c00 / 4100 / 3f00)

Inputs are thr dB, ratio, gain dB, attack ms, release ms (DB ints are these x 1000).

| # | inputs | normalised | part 1 (addr 45) | part 3 (addr 50) | part 4 (addr 48) |
|---|---|---|---|---|---|
| 1 | -24, 4, 3.1, 27, 123 | A=18, B=14 | `2d00 0200 1d10 8a19 0010` | `3200 0500 0500 c205 0500 c205 f53f 7c04` | `3000 0000 8100` |
| 2 | -20, 6, 4, 30, 109 | release 107; A=16, B=12 | `2d00 0200 4914 2720 aa0a` | `3200 0500 0500 c205 0500 c205 f53f 7c04` | `3000 0000 9400` |
| 3 | -18, 3, 2, 35, 218 | release 219; A=12, B=10 | `2d00 0200 2720 7a28 5515` | `3200 0500 0400 9c04 0400 9c04 f73f c706` | `3000 0000 4800` |
| 4 | -24.5, 4, 3.1, 27, 123 | thr -25; A=18, B=15 | `2d00 0200 1d10 c316 0010` | as #1 | `3000 0000 8100` |
| 5 | 0, 1, 5, 0, 0 | gain 0 (ratio 1), release 0.241 | `2d00 0200 ff7f ff7f 0040` | `3200 0500 0040 0000 0000 0000 0000 0000` | `3000 0000 ffff` |
| 6 | -90, 999.999, 18, 100, 0.241 | ratio inf; A=90, B=72 | `2d00 0200 0100 0800 0000` | `3200 0500 0100 2801 0100 2801 fd3f b00d` | `3000 0000 ffff` |
| 7 | -10, 15, 3.14, 27.4, 109 | ratio 20, gain 3.1, attack 27, release 107 | `2d00 0200 6b2d 2740 3303` | as #1 | `3000 0000 9400` |
| 8 | -100, 4, 0, 150, 20000 | thr -90, attack 100, release 15800 | `2d00 0200 0f00 0f00 0010` | `3200 0500 0100 2801 0100 2801 fd3f b00d` | `3000 0000 0100` |
| 9 | -10, 2, 18, -1, 0.3 | B = -13: error 0x77 | nothing is sent, function returns true | | |

Example 1 step by step: ri = 0.25; coef2 = floor(0.125*32768 + 0.5) = 4096 = 0x1000;
A = Fix(-0.75 * -24) = 18, coef0 = floor(10^-0.9 * 32768 + 0.5) = 4125 = 0x101D;
B = Fix(18 - 3.1) = 14, coef1 = floor(10^-0.7 * 32768 + 0.5) = 6538 = 0x198A;
attack 27: fc = Fix(1/(0.027 * 2pi)) = 5, t = tan(5 * 2pi / 48000 / 2), a = Q27(t/(1+t)/2) = 0x0055C2 -> 0x0005, 0x05C2;
b = Q27((1-t)/(1+t)/2) = 0x3FF547C -> 0x3FF5, 0x047C; release 123: Round(15.8121744.../0.123) = 129 = 0x0081.
With only the attack dirty (no force) the single record `3200 0500 0500 c205 0500 c205 f53f 7c04` is sent.

### 8.2 Pan / levels, cmd 0x1000

| input | payload |
|---|---|
| Pan1 = 0 | `8e02 0100 0040 0040` |
| Pan1 = -63 | `8e02 0100 825a 0000` |
| Pan2 = +63 | `9102 0100 0000 825a` |
| Pan1 = +31.499 (-> 31) | `8e02 0100 2823 6753` |
| Pan1 = -21 | `8e02 0100 624e 412d` |
| Pan1 = -64 (clamped to -63) | `8e02 0100 825a 0000` |
| Ch1OutputLevel = 0 dB | `9002 0000 0040` |
| Ch1OutputLevel = -6 dB | `9002 0000 1320` |
| FXSend1 = -10 dB | `0902 0000 3d14` |
| FXSend1 = +5 dB (clamped to 0) | `0902 0000 0040` |
| Ch2OutputLevel = -20 dB | `9302 0000 6606` |
| Ch2OutputLevel = -78 dB | `9302 0000 0200` |
| FXSend2 = -30 dB | `0a02 0000 0602` |
| FXSend2 = -0.075 dB (tie -> -0.05) | `0a02 0000 a13f` |
| Rev.OutputLevel = -3 dB | `9402 0000 4e2d` |
| Rev.Dry/Wet = -0.1 dB | `8c02 0100 443f 443f` |
| Rev.Dry/Wet = 0 dB | `8c02 0100 0040 0040` |

A forced sync sends eight records in the order 654, 657, 656, 521, 659, 522, 660, 652.

### 8.3 Switches (cmd 0x1030) and foot switch (cmd 0x1050)

| situation | messages |
|---|---|
| forced, all off | `00 00`, `01 00`, `02 00`, `03 00` |
| forced, Effect1 = 1000 | `00 01`, `01 00`, `02 00`, `03 00` |
| forced, Effect2 = 1000 | `00 00`, `01 01`, `02 00`, `03 00` |
| not forced, only id 75 dirty (bit 3), value 1000 | `02 01`; notify-mask counter becomes 5 |
| not forced, id 66 dirty with bit 2 only (mask 4) | nothing, returns false |
| foot switch, AG01, forced, value 0 | `10 00` |
| foot switch, AG01, dirty mask 8, value 1000 | `10 01` |
| foot switch, AG01, dirty mask 1 only, value 2000 | nothing (mask 8 is tested), returns false |
| foot switch, dirty mask 9, value 3999 | `10 03` |
| foot switch, model "AG03" or "AG06" | nothing, returns false |
| foot switch, model "AG03MK2" / "AG06MK2" / empty | sent as for AG01 |

## 9. Verification

Method: the original x86_64 code was loaded as a private copy and its own `syncCompParams`, `syncPanLevels`,
`syncSwitchStates`, `syncFootSWFunc`, `DRC_CoefMaker`, normaliser, `SearchValue`, `PanPot_GetLeftChlLevel`,
`Level_*`, `Gain_GetDspValue`, `Switch_GetDspValue`, `normalizeCompThreshold/Ratio/Gain` and `CompCalc2`
were executed. Only the two transport functions (`MIDI_Send_Rascal_SysEx_Msg_Sync_s`, `waitForRecv`) were
replaced in process memory by recorders, so payloads, order, dirty-flag handling and return values are the
original's. Harness: scratchpad `harness/comp/` (hook.h, gen.cpp); request builder `tools/comp_mkvec.py`.

* `reference/vectors/comp_levels.json`: 677 vectors (181 comp syncs incl. all 47 factory presets, off-grid,
  out-of-range, rejected settings and transport failures; 47 pan/level syncs; 43 switch syncs; 43 foot switch;
  62 direct `DRC_CoefMaker` calls covering 9 different return codes; helpers). `reference/test_comp_levels.py`:
  **677 / 677 pass**, integer outputs bit-exact; the three runtime constant tables are identical.
* Exhaustive sweeps through the original `syncCompParams` / `syncPanLevels` (not stored in the project,
  compared by `tools/comp_exh.py`): all 1,351,168 combinations of threshold -90..0, 16 ratios, gain -74.7..18.0
  (427,584 of them rejected by both sides); attack -2..130 ms; release -1..16500 ms in 0.5 ms steps (33,003);
  levels -150..+2 dB in 0.005 dB steps (30,401); pan -70..+70 in 0.25 steps (561). **0 mismatches.**
* Floating point: the only libm calls are 10**x and tan. They matched on this machine (macOS arm64 Python
  vs. the original under Rosetta). To be independent of the math library a rebuild can use the lookup tables
  in `reference/data/comp_levels_tables.json` (`gain_q15`, `attack_words`, `release_word`, `level_word`,
  `pan_word`), which cover the whole reachable domain.

## 10. Open questions / unverified

1. Model string: the foot-switch message is suppressed for the exact strings "AG03" and "AG06". Which string
   a real AG03MK2 / AG06MK2 reports was not observable (no device); the name table in the binary lists
   "AG01", "AG03MK2", "AG06MK2", "AG03", "AG06".
2. Meaning of foot-switch values (id 81) and of the leading byte 0x10 is not known from this module.
3. The names given to the DSP words (section 2.4), to parameter-block word 0 ("shift") and word 28 ("hold")
   are inferred from the arithmetic. Both are constants (0 and 1); coef[4] = 6 is computed but never sent.
4. `normalizeCompValues` itself was not executed (it needs the application singletons). Its three inlined
   searches were read from the disassembly and match the stand-alone `normalizeComp*` functions, which were
   executed (122 vectors). The stand-alone functions have no caller.
5. The UI limits threshold to -60..0 and ratio to 1.1..inf, while the transmit path accepts -90..0 and
   ratio 1.0. Behaviour of the device for those extra values is unknown.
6. Release values that are not in RELEASE_TABLE (e.g. factory presets with 109 or 218 ms) are snapped only
   at transmit time; whether the UI shows the snapped or the stored number belongs to the parameter model.
7. `SearchValue` reads one element past the table when x is above the last entry and returns x if that
   element happens to equal x. Unreachable for the ratio table; for release it would need a heap word equal
   to the input, so the reference ignores it.
8. Failure of `RascalParameterDB::value()` (log + return false) cannot be triggered: all ids are constants.
9. Transport failures were simulated (send error, lost ack, non-zero ack); all three abort the current
   function identically. Any retry is outside this module.
