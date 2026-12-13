# DSP: channel EQ, high-pass filter and HPF/COMP/EQ switches

Status: decoded from disassembly and checked against the original code (see section 8).
Source: AGController 1.0.2 x86_64, `RASCAL::SyncThread::syncEQParams` (0x100070c10),
`syncCompEQParams` (0x1000716e0), `dd_1iirdgn` / class `Cdd_1iirdgn` (0x100060c40..0x1000628c0),
helpers 0x1000771a0 / 0x100077300 / 0x100077540.
Reference code: `reference/eq_hpf.py`; data: `reference/data/eq_gain_limit.json`;
vectors: `reference/vectors/eq_hpf.json`; runner: `reference/test_eq_hpf.py`.

## 1. Purpose

The mixer's DSP has, per input channel strip (CH1, CH2): one 2nd-order high-pass filter and a
4-band parametric EQ (Low, MidLow, MidHigh, High), each band one biquad. The host computes the
biquad coefficients in fixed point and writes them into DSP coefficient memory with the generic
"DSP write" message (cmd 0x1000, see `protocol-wire.md`). The HPF, compressor and EQ on/off
switches are written the same way as a pair of cross-fade gains.

## 2. Inputs

Parameter DB (`RascalParameterDB::value(id, int&, 9)`; the call also clears dirty bits `9`).
Ids are 1-based and follow the preset CSV column order; channel 2 = channel 1 + 27.

| id ch1 | id ch2 | CSV name | used as |
|---|---|---|---|
| 3 | 30 | HPFn.On | switch, DSP address 31 / 43 |
| 4 | 31 | HPFn.Frequency | HPF frequency |
| 5 | 32 | Compn.On | switch, DSP address 57 / 72 |
| 11 | 38 | EQn.On | switch, DSP address 100 / 127 |
| 12+4b | 39+4b | EQn.<band>.Type | filter type selector |
| 13+4b | 40+4b | EQn.<band>.Freq | frequency |
| 14+4b | 41+4b | EQn.<band>.Gain | gain |
| 15+4b | 42+4b | EQn.<band>.Q | Q |

b = 0 Low, 1 MidLow, 2 MidHigh, 3 High.

Scaling observed in the sync code: the stored integer is multiplied by 0.001 (`(double)v * 0.001`)
to obtain Hz, dB and Q, so the DB holds engineering value x 1000. The type is recovered with
`(v + 500) / 1000` (C integer division), i.e. also x 1000. A switch is "on" when its integer is
non-zero. (How CSV values get into the DB is the parameter-model teammate's part.)

Sample rate: always 48000 Hz (forced by the validation helper).

## 3. Band table

Per channel, in the order they are processed (`g_psIirInitialParamTbl` 0x102B6E020 and address
table 0x102B8B570):

| idx | band | DSP addr ch1 | DSP addr ch2 | coefficient format | words | initial type | initial Q |
|---|---|---|---|---|---|---|---|
| 0 | Low | 75 | 102 | 28 bit | 10 | 16 low shelf | 0.7 |
| 1 | MidLow | 85 | 112 | 16 bit | 5 | 15 peak | 0.7 |
| 2 | MidHigh | 90 | 117 | 16 bit | 5 | 15 peak | 0.7 |
| 3 | High | 95 | 122 | 16 bit | 5 | 17 high shelf | 0.7 |
| 4 | HPF | 21 | 33 | 28 bit | 10 | 12 high pass (fixed) | 0.7071 |

The coefficient format belongs to the band slot, not to the filter type. The initial type of an EQ
band is always overwritten by the Type parameter before use. All bands: scale 0.5, fs 48000.

Filter type codes (`DD_1IIRDGN_ARG_FT`, names from the string table):

| code | name | code | name |
|---|---|---|---|
| 0 | 1st order through | 10 | 2nd order through |
| 1 | 1st order low pass | 11 | 2nd order low pass |
| 2 | 1st order high pass | 12 | 2nd order high pass |
| 3 | 1st order low shelving | 13 | 2nd order band pass |
| 4 | 1st order high shelving | 14 | 2nd order band eliminate |
| | | 15 | 2nd order peak/dip |
| | | 16 | 2nd order low shelving |
| | | 17 | 2nd order high shelving |

EQ Type parameter -> code (table 0x102B8B5A0): 0 -> 15 peak, 1 -> 16 low shelf, 2 -> 17 high shelf,
3 -> 12 high pass, 4 -> 11 low pass. The index is not range-checked in the original.
Only codes 11, 12, 15, 16, 17 are reachable from the sync path.

## 4. Algorithm for one band (syncEQParams body)

```
f    = freq_int * 0.001
if band != HPF:
    gain = gain_int * 0.001 ; Q = q_int * 0.001
    type = TYPE_TABLE[(type_int + 500) / 1000]
else: type = 12, Q = 0.7071, gain = 0 (never changed)

# validation helper 0x1000771a0 (always returns 0, so "fail to validate coef." cannot occur)
if type not in 10..17: type = 10
if mode not in 0..1:  mode = 1
fs = 48000 ; scale = 0.5
f,  fi = snap(f,    FREQ_TABLE[121])
Q,  qi = snap(Q,    Q_TABLE[41])
gain,gi = snap(gain, GAIN_TABLE[73])
if type >= 11:
    (lo, hi) = GAIN_LIMIT[type-11][mode][qi][fi]
    gi = clamp(gi, lo, hi) ; gain = GAIN_TABLE[gi]

# glue in syncEQParams
if type >= 11 and type not in {13,14,15}:      # LPF, HPF, shelves
    Q = 0.70710678118654757
    if type not in {16,17}: gain = 0           # LPF, HPF
status = dd_1iirdgn(type, mode, fs, f, Q, gain, scale) -> words
if status != 0: log "fail to convert coed", skip the REST OF THIS CHANNEL's bands
send record [addr, n-1, words...]
```

`snap(x, table)` (`RascalConv::SearchValue`): below/equal first entry -> first; above last -> last;
otherwise nearest neighbour, a tie goes to the higher entry.

Snap grids:

- FREQ_TABLE (121): 20, 21.2, 22.4, 23.6, 25, 26.5, 28, 30, 31.5, 33.5, 35.5, 37.5, 40, 42.5, 45,
  47.5, 50, 53, 56, 60, 63, 67, 71, 75, 80, 85, 90, 95, then the same 24 mantissas x10 (100 ... 950),
  x100 (1000 ... 9500), then 10000, 10600, 11200, 11800, 12500, 13200, 14000, 15000, 16000, 17000,
  18000, 19000, 20000. (Full list in `eq_hpf.py`.)
- Q_TABLE (41): 0.1, 0.11, 0.12, 0.14, 0.16, 0.18, 0.2, 0.22, 0.25, 0.28, 0.32, 0.35, 0.4, 0.45, 0.5,
  0.56, 0.63, 0.7, 0.8, 0.9, 1, 1.1, 1.2, 1.4, 1.6, 1.8, 2, 2.2, 2.5, 2.8, 3.2, 3.5, 4, 4.5, 5, 5.6,
  6.3, 7, 8, 9, 10.
- GAIN_TABLE (73): -18.0 ... +18.0 dB in 0.5 dB steps.

GAIN_LIMIT (0x102B8C350, 7 types x 2 modes x 41 Q x 121 freq x 2 bytes = 138908 bytes): min byte
is 0 everywhere; the max byte limits the boost at high frequencies. It is stored in full in
`reference/data/eq_gain_limit.json` (distinct rows + Q-index map). Note the lookup uses the
user's snapped Q index even for shelving types whose Q is then replaced by 0.7071.

### 4.1 Filter design (`Cdd_1iirdgn::GenerateCoefficient`)

Difference equation implemented by the DSP (a1, a2 are stored already negated):

    y[n] = b0 x[n] + b1 x[n-1] + b2 x[n-2] + a1 y[n-1] + a2 y[n-2]

Pre-warp and gain (double precision; evaluation order as written):

    T  = tan( ((f * 6.283185307179586) * (1.0 / fs)) * 0.5 )      T2 = T*T
    A  = 10^(|gain| * 0.05)        G = 10^(gain / 20)        boost = (gain >= 0)
    D0 = (T/Q + 1) + T2            N2 = -((1 - T/Q) + T2)

Rejections: `f > fs/2` -> status -2. For types 5..9 and 11..17: `Q < 2^-126` -> status -1.

| type | b0 | b1 | b2 | a1 | a2 |
|---|---|---|---|---|---|
| 0, 10 through | 1 | 0 | 0 | 0 | 0 |
| 1 LPF1, D=T+1 | G*T/D | b0 | - | (1-T)/D | - |
| 2 HPF1, D=T+1 | G/D | -b0 | - | (1-T)/D | - |
| 3 LSH1 boost, D=T/A+1 | (T+1)/D | -(1-T)/D | - | (1-T/A)/D | - |
| 3 LSH1 cut, D=T+1 | (T/A+1)/D | -(1-T/A)/D | - | (1-T)/D | - |
| 4 HSH1 boost, D=T+1/A | (T+1)/D | -(1-T)/D | - | (1/A-T)/D | - |
| 4 HSH1 cut, D=T+1 | (T+1/A)/D | -(1/A-T)/D | - | (1-T)/D | - |
| 5..9 | 0 | 0 | 0 | 0 | 0 |
| 11 LPF2 | G*T2/D0 | 2*b0 | b0 | 2(1-T2)/D0 | N2/D0 |
| 12 HPF2 | G/D0 | -2*b0 | b0 | 2(1-T2)/D0 | N2/D0 |
| 13 BPF2 | T/(Q*D0) | 0 | -b0 | 2(1-T2)/D0 | N2/D0 |
| 14 BEF2 | (T2+1)/D0 | -a1 | b0 | 2(1-T2)/D0 | N2/D0 |
| 15 peak boost, D=D0, K=A*T/Q | ((K+1)+T2)/D | -2(1-T2)/D | ((1-K)+T2)/D | -b1 | N2/D |
| 15 peak cut, D=(K+1)+T2 | D0/D | -2(1-T2)/D | ((1-T/Q)+T2)/D | -b1 | -((1-K)+T2)/D |
| 16 LSH2 boost, S=T/(sqrt(A)*Q), D=(S+1)+T2/A | D0/D | -2(1-T2)/D | (T2+(1-T/Q))/D | 2(1-T2/A)/D | -((1-S)+T2/A)/D |
| 16 LSH2 cut, D=D0 | ((S+1)+T2/A)/D | -2(1-T2/A)/D | (T2/A+(1-S))/D | 2(1-T2)/D | N2/D |
| 17 HSH2 boost, D=(1/A+S)+T2 | D0/D | -2(1-T2)/D | (T2+(1-T/Q))/D | 2(1/A-T2)/D | -((1/A-S)+T2)/D |
| 17 HSH2 cut, D=D0 | ((1/A+S)+T2)/D | -2(1/A-T2)/D | (T2+(1/A-S))/D | 2(1-T2)/D | N2/D |

LPF/HPF/BPF/BEF ignore the sign split; BPF/BEF ignore gain entirely.

### 4.2 Quantisation (`Cdd_1iirdgn::PutResult`, `OutHex16b`, `OutHex28b`)

`scale` = 0.5, so fixed-point 1.0 is 0x4000 (16 bit, Q1.14) or 2^26 (28 bit, Q1.26).

28-bit bands (Low, HPF) - no compensation:

    if c == 0: hi = lo = 0
    v = floor(c * scale * 2^27 + 0.5)                 # round half up
    if v >= 2^27 or v < -2^27: hi = lo = 0xFFFF, error
    hi = (v >> 12) & 0xFFFF   (bits 27..12 of the two's complement value)
    lo =  v & 0x0FFF          (bits 11..0, upper 4 bits of the word are 0)

16-bit bands (MidLow, MidHigh, High) - first `CompFilter` (4.3), then

    if c == 0: w = 0
    v = floor(c * scale * 2^15)       # exact after CompFilter, no further rounding
    if v >= 2^15 or v < -2^15: w = 0xFFFF, error
    w = v & 0xFFFF

Any error -> dd_1iirdgn returns -1 -> the app logs "fail to convert coed" and sends nothing.
For 1st-order types (code < 10) only b0, b1, a1 are produced; b2 and a2 stay 0.

### 4.3 16-bit DC-gain compensation (`Cdd_1iirdgn::CompFilter`)

All coefficients are first rounded to nearest on the 16-bit grid:
`q_i = int32(floor(c_i * 2^15 * scale + 0.5)) / 2^15 / scale` (one LSB = 2^-14 for scale 0.5).
Then one coefficient is moved by up to +/-9 LSB so that the quantised filter has the exact DC gain
of the ideal one:

| types | adjusted | criterion (minimise) |
|---|---|---|
| 4, 11, 14, 15, 17 | b1 | abs((b0+b1+b2+a1+a2) - 1) (unity DC gain) |
| 2, 12, 13 | b1 | abs(b0+b1+b2) (zero DC gain) |
| 1 | a1 | abs((b0+b1+a1) - 1) |
| 0, 3, 10, 16 | none | rounding only |
| 5..9, >17 | - | result forced to (1,0,0,0,0) |

Search: n = integer value of the coefficient; for k = 1..9 try n+k then n-k; a candidate replaces
the current best only if its error is strictly smaller. (Equivalent to shifting by
clamp(-error_in_LSB, -9, +9).) Note: low shelving (16) in a 16-bit slot is NOT compensated.
The range test inside CompFilter compares the de-scaled value against +/-32768 (original quirk),
so it never triggers for sane coefficients.

## 5. Messages

All use `MIDI_Send_Rascal_SysEx_Msg_Sync_s(0x1000, seq, bytes, len)` then `waitForRecv(seq)`;
ack byte 0 = OK (framing: `protocol-wire.md`). One record per message:

    u16 LE  address
    u16 LE  n-1
    n x u16 LE words

### 5.1 EQ band / HPF (syncEQParams)

- 16-bit band: n = 5, words = b0, b1, b2, a1, a2 (signed Q1.14). 14 bytes.
- 28-bit band: n = 10, words = b0.hi, b0.lo, b1.hi, b1.lo, b2.hi, b2.lo, a1.hi, a1.lo, a2.hi, a2.lo.
  24 bytes.

Order: channel 1 then channel 2; within a channel Low, MidLow, MidHigh, High, HPF.
A band is sent when `force` (the bool argument) is true or any of its parameters (type, freq,
gain, Q; HPF: freq) has dirty bits `9` set. Reading clears those bits.
Band on/off does not suppress coefficient messages (there is no per-band switch).

Failure handling: parameter read error -> return false at once; send failure, lost ack or
non-zero ack -> return false at once; coefficient conversion failure -> remaining bands of that
channel are skipped, the other channel is still processed. Return value otherwise: true if force
or at least one band was processed.

### 5.2 Switches (syncCompEQParams)

Despite its name this function only sends six on/off switches, in this order:

| # | param id | address | meaning |
|---|---|---|---|
| 0 | 3 | 31 | HPF1.On |
| 1 | 5 | 57 | Comp1.On |
| 2 | 11 | 100 | EQ1.On |
| 3 | 30 | 43 | HPF2.On |
| 4 | 32 | 72 | Comp2.On |
| 5 | 38 | 127 | EQ2.On |

Record: address, n-1 = 1, word0 = 0x4000 if OFF else 0, word1 = 0x4000 if ON else 0
(`Switch_GetDspValue(b)` = b ? 0x4000 : 0; a dry/wet gain pair, 0x4000 = 1.0). 8 bytes.
Sent when force or the parameter is dirty (mask 9). Any send/ack failure returns false immediately.

The addresses are consistent with the coefficient blocks: HPF 21..30 + switch 31..32,
EQ 75..99 + switch 100..101 (ch1); HPF 33..42 + 43..44, EQ 102..126 + 127..128 (ch2).

## 6. UI-side limiting (before values reach the parameter DB)

Separate from the sync-side clamp of section 4, the model bridge limits an edited EQ value with
`normalizeEQQ`, `normalizeEQGain`, `normalizeEQFrequency`, `normalizeEQParametersFromFilterType`
(0x10004fd60..0x1000505d0) using tables set up by `eqLimit_Initialize` (the log string calls the
set "CEQFGQLimitByBitSize"). `ft` is the EQ Type parameter value 0..4; `(ch, band)` selects the
band slot (only its coefficient mode and default values matter, so ch is irrelevant).

Grids:

- frequency: 1025 points, table at 0x102B6E350 (20 ... 20000, log spaced, 6 decimals; stored in
  `reference/data/eq_ui_freq_grid.json`).
  `fi = 1024 if f >= 20000; 0 if f <= 20; else (int)(ln(f*0.05) * K + 0.5)`,
  K = 0x406287A7636F435F (about 148.2389 = 1024/ln 1000).
- gain: 361 points, 0.1 dB. `gi = 360 if g >= 18; 0 if g <= -18; else (int)((g+18)*10 + 0.5)`.
- Q: the 41-entry Q_TABLE (`g_QValueTbl`). `eqLimit_GetQIndex(q)`: 40 if q >= 10; 0 if q <= 0.01;
  else with Q[i] <= q < Q[i+1]: i if (q-Q[i]) < (Q[i+1]-Q[i])*0.5 else i+1.

Tables: slot = mode(band)*5 + ft (ft outside 1..4 counts as 0), 10 slots. Each slot has
- GAIN table `[qi][fi] -> (int16 lo, int16 hi)` gain indices (41 x 1025 x 4 bytes); lo < 0 = no
  allowed gain;
- Q table `[fi][gi] -> (int8 lo, int8 hi)` Q indices (1025 x 361 x 2 bytes); lo < 0 = no allowed Q.

They are static data in the binary (`CEQGAINLimit::pp16bitLimitTables` 0x102CDD080 and
`CEQQLimit::pp16bitLimitTables` 0x102CDD0F0, 14 pointers each, index = mode*7 + (type-11); slots use
types 15, 16, 17, 12, 11 in that order). All 20 tables (9 081 500 bytes: 10 gain tables then 10 Q
tables, slot order) are stored zlib-compressed in `reference/data/eq_ui_limit.bin.zlib`.

```
normalizeEQQ(freq, gain, &Q, ft, ch, band) -> bool
    if ft != 0: Q = default Q of the band (0.7)
    (lo, hi) = QTBL[slot][fi(freq)][gi(gain)]
    if lo < 0: return false
    Q = min(Q_TABLE[hi], max(Q_TABLE[lo], Q)) ; return true          # clamp only, no snapping

normalizeEQGain(freq, &gain, Q, ft, ch, band) -> bool
    if ft in {3, 4}: gain = default gain of the band (0)
    (lo, hi) = GAINTBL[slot][qi(Q)][fi(freq)]
    if lo < 0: return false
    gain = min(hi*0.1 - 18, max(lo*0.1 - 18, gain)) ; return true

normalizeEQFrequency(&freq, gain, Q, ft, ch, band, prev) -> bool
    ok(i) := GAINTBL[slot][qi(Q)][i].lo <= gi(gain) <= .hi
    if ok(fi(freq)): return true                                    # freq untouched (not snapped)
    if prev > 2^-126:                                               # direction-aware
        if freq >= prev: search i = fi-1 down to 0; first ok -> freq = GRID[i], true
        search i = fi+1 .. 1024; first ok -> freq = GRID[i], true
        return false
    else:                                                           # nearest
        down = first ok below fi, up = first ok above fi
        none -> false ; choose down only if (fi-down) < (up-fi) (tie -> up) ; freq = GRID[chosen]

normalizeEQParametersFromFilterType(&freq, &gain, &Q, ft, ch, band) -> true
    if normalizeEQQ(...)  : done
    if normalizeEQGain(...): done
    if normalizeEQFrequency(..., prev = 0): done
    else freq, gain, Q = band defaults (125/1000/4000/10000 Hz, 0 dB, 0.7)
```

Callers are `RascalModelBridge::normalizeEQTypeValue/QValue/FreqValue/GainValue` (dispatched from
`normalizeEQValues` through a table of handlers keyed by parameter id); which function is called
for which edit and with what `prev` is not decoded here (see open questions).

## 7. Worked examples (outputs produced by the original code)

EQ/HPF, engineering inputs -> effective design -> words -> payload (hex, as passed to the SysEx layer):

| # | ch | band | Type | Freq | Gain | Q | effective (code, f, Q, gain) | words | payload |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 1 | Low (28 bit) | 0 | 106 | -4 | 4 | 15, 106, 4, -4 | 3FEF 06CE 805C 0F89 3FB6 0BFE 7FA3 0077 C059 0D34 | 4b00 0900 ef3f ce06 5c80 890f b63f fe0b a37f 7700 59c0 340d |
| 2 | 1 | HPF (28 bit) | - | 125 | - | - | 12, 125, 0.70710678, 0 | 3F43 0878 8178 0F0F 3F43 0878 7E84 0E40 C176 0C5F | 1500 0900 433f 7808 7881 0f0f 433f 7808 847e 400e 76c1 5f0c |
| 3 | 1 | MidLow (16 bit) | 0 | 1000 | 3 | 0.7 | 15, 1000, 0.7, 3 | 4240 8BEB 32D5 7415 CAEB | 5500 0400 4042 eb8b d532 1574 ebca |
| 4 | 2 | High (16 bit) | 2 | 10000 | 6 | 0.7 | 17, 10000, 0.70710678, 6 | 5C18 E3AD 1159 F9F7 F4EB | 7a00 0400 185c ade3 5911 f7f9 ebf4 |
| 5 | 2 | MidHigh (16 bit) | 0 | 2800 | 2 | 4 | 15, 2800, 4, 2 | 40B6 8DA0 39CD 7260 C57D | 7500 0400 b640 a08d cd39 6072 7dc5 |
| 6 | 1 | High (16 bit) | 2 | 16000 | 18 | 0.7 | 17, 16000, 0.70710678, 18 | 6752 4014 18D7 A3EA DBD9 | 5f00 0400 5267 1440 d718 eaa3 d9db |
| 7 | 1 | MidLow (16 bit) | 0 | 16000 | 18 | 0.7 | 15, 16000, 0.7, **11** (gain limit) | 7E53 278B D0C1 D876 F0EB | 5500 0400 537e 8b27 c1d0 76d8 ebf0 |

Example 1 decoded: b0 = 0x3FEF6CE / 2^26 = 0.99898..., a1 = 0x7FA3077 / 2^26 = 1.99432 (already
negated denominator term). Example 3: b0 = 0x4240 / 2^14 = 1.03516.

Designer alone (`dd_1iirdgn(type 15, mode, 48000, 1000 Hz, Q 0.7, +6 dB, 0.5)`):
28 bit -> 456E 0A39 8BEA 0F1E 2FA6 0D7F 7415 00E2 CAEA 0848;
16 bit -> 456F 8BEA 2FA7 7415 CAEB (b0 and b2 rounded up, a2 rounded to CAEB; b1 needed no shift).

Switches: EQ1 on -> `6400 0100 0000 0040`; HPF2 off -> `2b00 0100 0040 0000`.

UI limiting: `normalizeEQGain(16000 Hz, 18 dB, Q 0.7, ft 0, band MidLow)` -> gain 11.1;
`normalizeEQFrequency(16000, 18, 0.7, ft 0, MidLow, prev 0)` -> 1811.595552 Hz.

## 8. Verification

Ground truth = original x86_64 functions called under Rosetta (`harness/eq/h1.cpp`, `h2.cpp`).

| what | original code executed | result |
|---|---|---|
| designer `dd_1iirdgn` (types 0-5, 9-17, both modes, fs 44.1/48/96 k, on- and off-grid values, failures) | all | 250 000 random cases: 250 000 identical (status + all 10 words) |
| band path (snap, gain limit, override, design, packing) | element ctor, validation 0x1000771a0, dd_1iirdgn, packer 0x100077300 | 250 000 random cases: 250 000 identical |
| switch words | Switch_GetDspValue, packer 0x100077540 | 3 / 3 |
| UI limiting (4 functions + Q index) | all | 60 000 random cases: 60 000 identical (exact double equality) |
| stored vectors `reference/vectors/eq_hpf.json` | - | 795 / 795 (designer 260, band 292, switch 3, ui 240) via `python3 reference/test_eq_hpf.py` |

Python ran natively (arm64); no libm-related differences in `tan`, `pow(10,x)`, `log`, `sqrt` were
observed in any case, but bit-exactness of those functions across platforms is not guaranteed:
a port should run the vectors. A 1-ulp libm difference can change a coefficient by at most 1 LSB,
and only when the exact value sits on a rounding boundary.

## 9. Open questions / unverified

1. NOT executed, static reading only: the glue inside `syncEQParams` / `syncCompEQParams` themselves
   (parameter ids, x0.001 scaling, type table lookup, Q/gain override, address tables, record header
   `[addr, n-1]`, dirty/force logic, error paths). The harness re-implements that glue around the
   original helpers, because the real functions need the DB singleton and a MIDI device.
2. That the DB integer is engineering value x 1000 is inferred from the x0.001 factor and the
   `(v+500)/1000` type rounding; confirm against the parameter-model part.
3. What the DSP does with the addresses (coefficient RAM layout, smoothing, when the switch pair
   takes effect) is unknown; no device was available.
4. Element field +0x3C (20000 for EQ bands, 600 for HPF; forced to 20000 if outside 20..24000) is
   validated but never used by this path - probably the UI's maximum frequency. The UI range of
   HPF frequency is not established here; the sync path accepts any value and snaps to FREQ_TABLE.
5. `RascalModelBridge::normalizeEQTypeValue/QValue/FreqValue/GainValue`, `roundDownQ/roundUpQ`
   (integer Q x 1000 table at 0x10229AFB0 region) - the orchestration of the section-6 functions
   per UI edit is not decoded.
6. Type parameter values outside 0..4 index past the 5-entry table in the original (values 5..7 read 0, i.e.
   type 0 -> forced to "through"); a rebuild should clamp instead. Not tested.
7. Not part of this path, not decoded: C functions `_CompFilter`, `_DecToDec16b`, `_SimCompVal`,
   `_FixToFlt` and the members `Cdd_1iirdgn::DecToDec16b/SimCompVal` have no callers in the binary
   (dead code); `_FltToFix16/_FltToFix16E/_FltToFix28/_Fix/_Round/_IsNum` are called only from
   `_DRC_CoefMaker` (compressor part); `Dsf::Set32Coef` is called from 0x100057300 (not EQ).
8. 1st-order types 0-4 and types 13/14 are implemented and verified at designer level but are
   unreachable from the app's EQ (only 11, 12, 15, 16, 17 are). For type 1 the original leaves
   garbage in the unused b2/a2 doubles; they are never output.
