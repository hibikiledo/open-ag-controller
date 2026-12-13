# DSP: Reverb coefficient path

Status: algorithm recovered from the disassembly of AG Controller 1.0.2 (x86_64) and checked against
the original code called through the harness. Verification result: see section 10.

Related files

- `reference/reverb.py` — independently written Python reference implementation (stdlib only).
- `reference/reverb_tables.json` — every constant table, extracted from the binary.
- `reference/vectors/reverb.json` + `reference/test_reverb.py` — ground-truth vectors and runner.
- `parts/protocol-wire.md` — SysEx framing of command 0x1000 (not repeated here).
- `parts/parameter-model.md` — parameter IDs, stored integer = engineering value x 1000.

## 1. Purpose

The mixer's reverb is a Yamaha "U5M REV3" algorithm (source names in the binary:
`../rascal/lib/Reverb/calc_rev/prog/u5m_rev3.cpp`, `prg_up_com.cpp`). The mixer does not accept
"reverb time = 2.8 s"; the host computes fixed-point filter coefficients, gains and delay-memory
addresses and writes them as 16-bit words into DSP coefficient memory `0x210..0x288` with command
`0x1000`. `RASCAL::SyncThread::syncReverbParams(bool force)` (0x100073190) does this.

Fixed configuration in this app (all verified in the code):

| Item | Value | Where |
|---|---|---|
| Sample rate | 48000 (asserted `prm->SampFreq==48000`) | wrapper ctor 0x100079d50 writes 0xBB80 |
| Effect type | 0 = `U5M_REV3_HALL1`, always. `U5M_REV3_PLATE` (7) is accepted by the library but never selected: the type field is zeroed in the constructor and written nowhere else. The preset "Category" column does not reach this code. | ctor, `revCtrl_paramInit` |
| Delay memory given to the reverb | words `0x0400..0x37FF` of the down-sampled ("Ds") delay buffer | ctor |
| Reverb core rate | fs/2 (delays are halved, damping filter designed for 24 kHz) | `revCtrl_prmChange`, `up_SetCombg3` |

### Signal flow as far as the coefficient names reveal it (interpretation, not verified on hardware)

```
in -> HPF (1st order) -> LPF (1st order) -> [2:1 down-sample] -> pre-delay line
        0x246..248         0x249..24B                              taps: init, init+dif, init+revDelay
                                                                    |
   early reflection tap * ER level (0x257,0x258) ------------------+--> out
                                                                    |
   6 series all-pass filters (0x259..0x270, addresses 0x216..0x22D)
   4 parallel comb filters with 1st-order damping LPF in the loop
        (gains 0x279..0x288, addresses 0x22E..0x245), feedback level 0x256
   reverb level x8 (0x271..0x278)  --> out
```

## 2. Inputs

`syncReverbParams` reads ten parameters from `RascalParameterDB` (in this order) with
`value(id, int&, 9)` and converts each with `double v = (double)int * 0.001`.

| Slot | Param ID | CSV column | Engineering unit | Conditioning | Result used by DSP calc |
|---|---|---|---|---|---|
| 0 | 55 | Rev.RevTime | s | nearest entry of `rev_time_s` (70 entries, 0.3..30) | index 0..69 |
| 1 | 56 | Rev.Diffusion | - | clamp 0..10, step 1 | integer 0..10 |
| 2 | 62 | Rev.InitialDelay | ms | nearest entry of `initial_delay_ms` (64 entries, 0.1..99.3) | index 0..63 |
| 3 | 57 | Rev.HPF CUT | Hz | nearest entry of `hpf_hz` (53 entries, 20..8000) | frequency index 0..52 |
| 4 | 58 | Rev.LPF CUT | Hz | nearest entry of `lpf_hz` (22 entries, 1000..11000) | frequency index 34..55 (= 34 + position) |
| 5 | 59 | Rev.RevDelay | ms | nearest entry of `rev_delay_ms` (same 64 values) | index 0..63 |
| 6 | 60 | Rev.Density | - | clamp 0..4, step 1 | integer 0..4 |
| 7 | 61 | Rev.E/R balance | - | clamp 1..127, step 1 | integer 1..127 |
| 8 | 63 | Rev.HighDump | - | clamp 1..8, step 1 | integer 1..8 |
| 9 | 64 | Rev.F/B Level | - | clamp 59..69, step 1 | integer 59..69 (64 = zero feedback) |

`Rev.OutputLevel` (65) and `Rev.Dry/Wet` are NOT read by `syncReverbParams`; they are handled
elsewhere (not this module).

The value tables are in `reverb_tables.json` under `ui_value_tables`; ranges under `ui_ranges`.
HPF and LPF share one frequency-index scale: index 0 = 20 Hz ... 34 = 1 kHz ... 52 = 8 kHz,
53 = 9 kHz, 54 = 10 kHz, 55 = 11 kHz.

### 2.1 Conditioning rules (functions 0x100077980 and 0x100077ec0)

Table parameters (`RascalConv::SearchValue`, 0x10005c940), table ascending, `n` entries:

```
if x <= t[0]            -> index 0
else i = first index >= 1 with t[i] >= x
     none               -> index n-1
     t[i] == x          -> i
     (t[i]-x) <= (x-t[i-1]) -> i      (tie goes UP)
     else               -> i-1
```

Range parameters (min, max, step = 1):

```
if x < min -> min ; if x > max -> max
else xi = trunc(x*100 + 0.5); rem = xi mod 100
     if rem != 0: xi = xi - rem + (100 if rem >= 50 else 0); x = xi/100
value = (int16) trunc(x)
```

All of this is IEEE double arithmetic on `int * 0.001`. Multiples of 1000 in 0..200000 convert
exactly, so for values written by the app the rule reduces to "clamp".

## 3. Tables

All in `reference/reverb_tables.json` (name = symbol in the binary):

| Name | Type | Use |
|---|---|---|
| `prg_up_tTanFc48000` | float32[64] | K = tan(pi f/fs) per frequency index, HPF/LPF |
| `prg_up_tTanFc25000` | float32[64] | K for the damping filter (the code picks the "25000" table for fs = 24000) |
| `prg_up_tPowFil` | float32[52] | gain table; index 24 (= 0x40 - 40) = 1.0 is the only one used |
| `prg_up_tWet2` | int16[136] | square-law level curve for E/R balance, index 0..128 |
| `prg_up_tDly200` | uint16[128] | delay index -> delay in 0.1 ms |
| `up_tRevDif` | uint16[16] | diffusion 0..10 -> spread in 0.01 ms |
| `up_tRevFixPrm` | uint16[12][6] | per type row: [0] ER row, [1] comb row, [3] APF row |
| `rev_type_to_fixprm_row` | uint8[12] | effect type -> FixPrm row (type 0 -> row 0) |
| `up_tRevApfTbl3` | uint16[4][12] | 6 pairs (delay in 0.01 ms, coefficient Q15) |
| `up_t6ApfDensity` | uint8[5] | density -> bit mask of active all-pass filters: 0, 0x28, 0x3C, 0x3E, 0x3F |
| `up_tRevCombDly3` | uint16[4][12] | per comb i: [2i] tap delay, [2i+1] loop delay (0.01 ms) |
| `up_tRevCombG30` | uint8[4][6] | per comb gain code |
| `up_tRecTC` | uint8[112] | reverb-time index (+3) -> gain-code offset (+56) |
| `up_tRevGain` | uint16[256][2] | gain code -> (loop gain Q15, output level) |
| `up_tHd4` | uint8[24] | high damp 0..10 -> frequency index of damping LPF |
| `up_tRevEr` | int16[8][18] | early reflection: [1] delay, [6] level |
| `up_tRoom` | uint8[16] | only entry [6] = 10 is used (scale x10/10 = 1) |
| `rev_default_params` | uint16[8][16] | library defaults per type (row 0 equals the "Default" preset) |

For type HALL1: FixPrm row 0 = `[0,0,4,0,4,0]` -> ER row 0, comb row 0, APF row 0.

## 4. Helper functions

All integer arithmetic is 32-bit unsigned unless noted; `>>` is a logical shift.

```
CalDly10(fs=48000, x)  = (0x4CCC * x) >> 12      # x in 0.1 ms  -> samples (4.8/unit)
CalDly100(fs=48000, x) = (0x7AE1 * x) >> 16      # x in 0.01 ms -> samples (0.48/unit)
CalFb(scale, fb)       = int16((fb - 64) * scale)
even_up(n)             = n + (n & 1)
ds_offset(d, L)        = 2*(d - L/2) if d >= L/2 else 2*d + 1     # L even, d < L (asserted)
```

(The multipliers for other sample rates are in `reverb.py`; only 48000 occurs.)

### 4.1 First-order IIR `up_SetIIR(fs, order=1, shiftA=1, shiftB=1, type, freqIdx, gainIdx=0x40, ...)`

Everything is IEEE **single precision**; each operation below is one rounded float32 operation.

```
K = tan_table_for_fs[freqIdx]        (fs 48000 -> tTanFc48000, fs 24000 -> tTanFc25000)
g = prg_up_tPowFil[gainIdx - 40]     (= 1.0)
inv = 1 / (K + 1)
LPF (type 0):  b0 = (K*g) * inv ;  b1 = b0
HPF (type 1):  b0 = g * inv     ;  b1 = -b0
a1 = (1 - K) * inv

p0 = 16384*b0 ; p1 = 16384*b1 ; p2 = 16384*a1            # Q14
r_k = p_k + (-0.5 if coefficient < 0 else +0.5)
e0 = float(int16(trunc(r0))) - p0 ; e1 = float(int16(trunc(r1))) - p1 ; s = e0 + e1
if   s < -0.5:  (r0 += 1) if e1 >= e0 else (r1 += 1)
elif s > +0.5:  (r0 -= 1) if e0 >  e1 else (r1 -= 1)
words: b0 = trunc(r0), b1 = trunc(r1), a1 = trunc(r2)     (low 16 bits)
```

The realised filter is presumably `y = b0 x + b1 x1 + a1 y1` (sign convention of a1 not verified on
hardware; the words are what matters).

## 5. Coefficient calculation

Inputs: `rt` (rev-time index), `dif`, `init` (initial-delay index), `hpf`, `lpf` (frequency
indexes), `rdly` (rev-delay index), `dens`, `er`, `hd`, `fb`. Every sync recomputes everything
(`revCtrl_typeChange` is called each time), regardless of which parameter changed.

### 5.1 Input filters and feedback

```
HPF words (0x246..0x248) = IIR(48000, HPF, hpf)  -> b0, b1, a1
LPF words (0x249..0x24B) = IIR(48000, LPF, lpf)  -> b0, b1, a1
FB word   (0x256)        = CalFb(500, fb) = int16((fb-64)*500)
```

### 5.2 Comb gains (`up_SetCombg3`) — reverb time and high damp

```
(db0, _, da1) = IIR(24000, LPF, up_tHd4[hd])
tc = int8(up_tRecTC[rt + 3] - 56)
for comb i = 0..3:
    code = up_tRevCombG30[0][i]                    # 56, 60, 64, 67
    idx  = clamp(code + tc, 0, 255)
    (G, lvl) = up_tRevGain[idx]
    gain = trunc( float32(float32(G * int16(db0)) * 2^-15) )
    words[i] = [ lvl >> 1, gain, gain, da1 ]
```

(If a code were 0 the three gain words would be 0 and `lvl = up_tRevGain[0][1]`; does not occur for HALL1.)
Comb 0,1 -> 0x279..0x280, comb 2,3 -> 0x281..0x288.

### 5.3 All-pass filters (`up_SetApf3`)

```
mask = up_t6ApfDensity[dens]
for i = 0..5:
    src = i-2 if (dif == 0 and i in {4,5}) else i
    apf_delay[i] = (CalDly100(48000, ApfTbl3[0][2*src]) + 1) >> 1
    if mask bit i set:
        g = ApfTbl3[0][2*i+1] >> 1
        words[i] = [ -g, 0x4000 - g, 0x4000 + g, g ]
    else:
        words[i] = [ 0x4000, 0, 0, 0 ]            # bypass
```

### 5.4 Comb delays (`up_SetCombd3`)

```
d = CalDly100(48000, up_tRevDif[dif])
for i = 0..3:
    loop = CalDly100(48000, CombDly3[0][2*i+1])
    base = CalDly100(48000, CombDly3[0][2*i])
    spread = max(base - d, 1)
    (tapA, tapB) = (base, spread) if i even else (spread, base)
    comb_delay[i] = (tapA >> 1, tapB >> 1, loop >> 1)
```

### 5.5 Early/late balance

```
D    = CalDly10(48000, prg_up_tDly200[init])
t0   = CalDly100(48000, up_tRevEr[0][1])                    # 737
ok   = 0 < t0+1+D < 0x8000 and 0 < t0+1+d+D < 0x8000        # always true for HALL1
erG  = (up_tRevEr[0][6] >> 1) if ok else 0                  # 4915
wet  = float32(prg_up_tWet2[128 - er]) * 2^-15              # float32
ER level word  = trunc(float32(erG * wet))                  # written twice: 0x257, 0x258
Rev level word = prg_up_tWet2[er] >> 1                      # written 8 times: 0x271..0x278
```

(`up_SetRevEr3` also computes tap addresses, but `revCtrl_prmChange` discards them.)

### 5.6 Pre-delay taps (half-rate samples)

```
tap_init = D >> 1
tap_dif  = (D + d) >> 1
tap_rev  = (D + CalDly10(48000, prg_up_tDly200[rdly])) >> 1
```

### 5.7 Delay-memory layout (`calc_revAddrInDsBuf`, `getOfstInDsDelayBuf`)

Sections are laid out consecutively from `cur = 0x0400`:

```
for APF i = 0..5:
    L = even_up(apf_delay[i] + 1)
    apf_addr[i] = [ cur + ds_offset(apf_delay[i], L),  cur + 1,  cur + L - 1,  cur ]
    cur += L
cur += 4
for comb i = 0..3:
    (tapA, tapB, loop) = comb_delay[i]
    L = even_up(max(tapA, tapB, loop) + 1)
    comb_addr[i] = [ cur + ds_offset(loop, L),
                     cur + 1 + ds_offset(tapA, L),
                     cur + 1 + ds_offset(tapB, L),
                     cur + 1,  cur + L - 1,  cur ]
    cur += L
L = even_up(max(tap_init, tap_dif, tap_rev) + 1)
a_init = cur + ds_offset(tap_init, L); a_dif = cur + ds_offset(tap_dif, L); a_rev = cur + ds_offset(tap_rev, L)
a_end  = cur + L - 1
if a_init > 0x37FF: a_init = 0x37FE      (same for a_dif, a_rev)
if a_end  > 0x37FF: a_end  = 0x37FF
predelay_addr = [ a_rev, a_init, a_dif, a_end, cur + 1, cur ]
```

Addresses are 32-bit internally; only the low 16 bits are transmitted.

### 5.8 Words computed but never transmitted

`revCtrl_typeChange` also fills struct words that map to DSP addresses `0x24C..0x255`
(`0AA0 2000 2000 0AA0 0000 EAA0 3200 0E00 3200 0E00`), `0x289..0x28B` (`4000 4000 4000`) and
`0x28C,0x28D` (`trunc(p176/128*16384)` = `2000 2000` with the library default 64). No message group
of the app sends them (the chunk builder has a "group 5" for 0x28C but no table entry uses it).

## 6. DSP word map (what is written where)

| Address | Count | Content |
|---|---|---|
| 0x210 | 6 | pre-delay: a_rev, a_init, a_dif, a_end, start+1, start |
| 0x216 | 24 | APF 0..5 addresses, 4 each: tap, start+1, end, start |
| 0x22E | 24 | comb 0..3 addresses, 6 each: loop tap, tapA, tapB, start+1, end, start |
| 0x246 | 3 | HPF b0, b1, a1 (Q14) |
| 0x249 | 3 | LPF b0, b1, a1 (Q14) |
| 0x256 | 1 | feedback level, int16 = (fb-64)*500 |
| 0x257 | 2 | ER level (same word twice) |
| 0x259 | 24 | APF 0..5 coefficients, 4 each: -g, 0x4000-g, 0x4000+g, g (Q14-ish; bypass = 4000 0000 0000 0000) |
| 0x271 | 8 | reverb (late) level, same word 8 times |
| 0x279 | 16 | comb 0..3, 4 each: output level, gain, gain, damping a1 |

## 7. Messages

Command: `MIDI_Send_Rascal_SysEx_Msg_Sync_s(0x1000, seq, payload, len)` followed by
`waitForRecv(seq)`; framing/ack in `protocol-wire.md`. The payload is a concatenation of records

```
u16 LE address | u16 LE (n - 1) | n x u16 LE word        (n <= 10)
```

One message per group; a group's records are concatenated into ONE payload:

| Order | Group | Sent when dirty (or `force`) | Records (address:n) | Payload bytes |
|---|---|---|---|---|
| 1 | 0 | RevTime (55), HighDump (63) | 0x279:8, 0x281:8 | 40 |
| 2 | 1 | Diffusion (56), InitialDelay (62), RevDelay (59), Density (60), E/R balance (61) | 0x257:10, 0x261:8, 0x269:8, 0x271:8, 0x216:8, 0x21E:8, 0x226:8, 0x22E:6, 0x234:6, 0x23A:6, 0x240:6, 0x210:6 | 224 |
| 3 | 3 | HPF CUT (57) | 0x246:3 | 10 |
| 4 | 4 | LPF CUT (58) | 0x249:3 | 10 |
| 5 | 10 | F/B Level (64) | 0x256:1 | 6 |

Procedure:

1. Lock the DB. For each of the ten IDs: `isDirty(id, 9)`; then `value(id, &v, 9)` (which clears
   dirty bits 0 and 3 of that parameter). Unlock.
2. If `!force` and nothing was dirty: return false, send nothing.
3. Convert and condition the values, recompute ALL coefficients.
4. For each group in the order above: send if `force` or its dirty flag is set. After each message
   wait for the ack; an ack with non-zero status byte, a lost ack or a send error aborts the
   remaining groups and returns false. Returns true when all selected groups were acknowledged.

The static table driving this is at 0x102B8B670: `(id, group, remap)` =
(55,0,-), (56,1,-), (62,2,->1), (57,3,-), (58,4,-), (59,6,->1), (60,7,->1), (61,8,->1), (63,9,->0), (64,10,-).

`syncReverbParams` is the 6th step of `SyncThread::sync(force)` (after Comp, EQ, CompEQ, switch
states, pan/levels; before AmpSim and foot switch).

## 8. Functions: reachable vs. unused

Reachable from `syncReverbParams`: wrapper helpers 0x100077980 (condition), 0x100077ec0 (apply),
0x100078070 (record builder), `RascalConv::SearchValue`, `revCtrl_typeChange`, `revCtrl_prmChange`,
`up_SetCombg3`, `up_SetApf3`, `up_SetCombd3`, `up_SetRevEr3`, `up_SetIIR`, `prg_up_CalDly10`,
`prg_up_CalDly100`, `prg_up_CalFb`. `revCtrl_paramInit` runs once in the constructor.

Not called on this path (confirmed by call-site search of the whole disassembly): `up_SetCombg`,
`up_SetCombg_Tyros`, `up_SetCombd`, `up_SetApf`, `up_SetApfC`, `up_SetRevEr`, `up_SetEr`,
`up_SetErRevCoe`, `up_SetRsimCombg`, `up_SetRsimCombd`, `prg_up_GetLvlCoe`, `prg_up_GetWetCoe`,
`prg_up_GetOutCoe`. Inside `up_SetIIR` only filter types 0 and 1 with order 1 are used.

## 9. Worked examples

Payload bytes below were produced by the ORIGINAL code through the harness; the intermediate values are from `reverb.py` (which reproduces those payloads bit-exactly). The scene default (`scene_system_00.csv`) has the same reverb values as preset 00. Each payload is a sequence of records `addr, n-1, words` (section 7).

### 9.1 preset00 Default

DB integers (ids 55,56,62,57,58,59,60,61,63,64): `[2800, 10000, 15800, 20000, 10000000, 3200, 4000, 99000, 7000, 64000]`

Conditioned: `{'rev_time_idx': 25, 'initial_delay_idx': 10, 'hpf_idx': 0, 'lpf_idx': 54, 'rev_delay_idx': 2, 'diffusion': 10, 'density': 4, 'er_balance': 99, 'high_damp': 7, 'fb_level': 64}`

Intermediate (reference implementation): APF delays `[684, 531, 451, 371, 458, 378]`, comb (tapA,tapB,loop) `[(1982, 1913, 2487), (1557, 1626, 2133), (1289, 1220, 1793), (686, 755, 1575)]`, pre-delay taps (init, init+dif, rev) `[379, 448, 455]`

Coefficient set: HPF `3feb c015 3fd5` LPF `1bca 1bc9 086d` FB `0000` ER level `03ca` rev level `3fff`; comb `083b 2581 2581 df64 | 07ba 26f3 26f3 df64 | 073c 2839 2839 df64 | 06e0 2913 2913 df64`

Payloads from the ORIGINAL code (hex bytes, u16 little-endian):

```
group 0  ( 40 bytes): 790207003b088125812564dfba07f326f32664df810207003c073928392864dfe0061329132964df
group 1  (224 bytes): 57020900ca03ca03e4d5e4151c6a1c2a33d33313cd6ccd2c610207007fd27f12816d812da0d2a012606d602d69020700c1d2c1123f6d3f2df2d2f2120e6d0e2d71020700ff3fff3fff3fff3fff3fff3fff3fff3f16020700aa060104ad060004c008af06c108ae061e020700840ac308850ac208f80b870af90b860a26020700c20dfb0bc50dfa0b3e0fc70d410fc60d2e020500fc180b158114470ffd18460f340205005221d31c5d1dff185321fe183a02050054286524db23552155285421400205007c2eb42d3e2e57287d2e5628100205004430ac2f363045307f2e7e2e
group 3  ( 10 bytes): 46020200eb3f15c0d53f
group 4  ( 10 bytes): 49020200ca1bc91b6d08
group 10 (  6 bytes): 560200000000
```

### 9.2 preset01 Hall

DB integers (ids 55,56,62,57,58,59,60,61,63,64): `[3200, 8000, 36000, 20000, 6700000, 2000, 4000, 56000, 7000, 64000]`

Conditioned: `{'rev_time_idx': 29, 'initial_delay_idx': 23, 'hpf_idx': 0, 'lpf_idx': 51, 'rev_delay_idx': 1, 'diffusion': 8, 'density': 4, 'er_balance': 56, 'high_damp': 7, 'fb_level': 64}`

Intermediate (reference implementation): APF delays `[684, 531, 451, 371, 458, 378]`, comb (tapA,tapB,loop) `[(1982, 1961, 2487), (1604, 1626, 2133), (1289, 1268, 1793), (734, 755, 1575)]`, pre-delay taps (init, init+dif, rev) `[871, 892, 911]`

Coefficient set: HPF `3feb c015 3fd5` LPF `1523 1523 15ba` FB `0000` ER level `1332` rev level `30c7`; comb `07da 269b 269b df64 | 075b 27eb 27eb df64 | 06e0 2913 2913 df64 | 0687 29d7 29d7 df64`

Payloads from the ORIGINAL code (hex bytes, u16 little-endian):

```
group 0  ( 40 bytes): 79020700da079b269b2664df5b07eb27eb2764df81020700e0061329132964df8706d729d72964df
group 1  (224 bytes): 5702090032133213e4d5e4151c6a1c2a33d33313cd6ccd2c610207007fd27f12816d812da0d2a012606d602d69020700c1d2c1123f6d3f2df2d2f2120e6d0e2d71020700c730c730c730c730c730c730c730c73016020700aa060104ad060004c008af06c108ae061e020700840ac308850ac208f80b870af90b860a26020700c20dfb0bc50dfa0b3e0fc70d410fc60d2e020500fc180b15e114470ffd18460f340205005221311d5d1dff185321fe183a020500542865243b24552155285421400205007c2e142e3e2e57287d2e5628100205000c32bc31e6310d327f2e7e2e
group 3  ( 10 bytes): 46020200eb3f15c0d53f
group 4  ( 10 bytes): 4902020023152315ba15
group 10 (  6 bytes): 560200000000
```

### 9.3 preset02 Room

DB integers (ids 55,56,62,57,58,59,60,61,63,64): `[1000, 8000, 15000, 85000, 8000000, 6000, 4000, 64000, 7000, 64000]`

Conditioned: `{'rev_time_idx': 7, 'initial_delay_idx': 9, 'hpf_idx': 13, 'lpf_idx': 52, 'rev_delay_idx': 4, 'diffusion': 8, 'density': 4, 'er_balance': 64, 'high_damp': 7, 'fb_level': 64}`

Intermediate (reference implementation): APF delays `[684, 531, 451, 371, 458, 378]`, comb (tapA,tapB,loop) `[(1982, 1961, 2487), (1604, 1626, 2133), (1289, 1268, 1793), (734, 755, 1575)]`, pre-delay taps (init, init+dif, rev) `[343, 364, 496]`

Coefficient set: HPF `3fa0 c060 3f40` LPF `176d 176d 1126` FB `0000` ER level `1332` rev level `3fff`; comb `0b6e 1765 1765 df64 | 0aff 1a13 1a13 df64 | 0a87 1c97 1c97 df64 | 0a29 1e5c 1e5c df64`

Payloads from the ORIGINAL code (hex bytes, u16 little-endian):

```
group 0  ( 40 bytes): 790207006e0b6517651764dfff0a131a131a64df81020700870a971c971c64df290a5c1e5c1e64df
group 1  (224 bytes): 5702090032133213e4d5e4151c6a1c2a33d33313cd6ccd2c610207007fd27f12816d812da0d2a012606d602d69020700c1d2c1123f6d3f2df2d2f2120e6d0e2d71020700ff3fff3fff3fff3fff3fff3fff3fff3f16020700aa060104ad060004c008af06c108ae061e020700840ac308850ac208f80b870af90b860a26020700c20dfb0bc50dfa0b3e0fc70d410fc60d2e020500fc180b15e114470ffd18460f340205005221311d5d1dff185321fe183a020500542865243b24552155285421400205007c2e142e3e2e57287d2e5628100205006c303a2f642f6f307f2e7e2e
group 3  ( 10 bytes): 46020200a03f60c0403f
group 4  ( 10 bytes): 490202006d176d172611
group 10 (  6 bytes): 560200000000
```

### 9.4 preset03 Stage

DB integers (ids 55,56,62,57,58,59,60,61,63,64): `[1800, 6000, 46000, 20000, 10600000, 12800, 4000, 50000, 7000, 64000]`

Conditioned: `{'rev_time_idx': 15, 'initial_delay_idx': 29, 'hpf_idx': 0, 'lpf_idx': 55, 'rev_delay_idx': 8, 'diffusion': 6, 'density': 4, 'er_balance': 50, 'high_damp': 7, 'fb_level': 64}`

Intermediate (reference implementation): APF delays `[684, 531, 451, 371, 458, 378]`, comb (tapA,tapB,loop) `[(1982, 1972, 2487), (1615, 1626, 2133), (1289, 1279, 1793), (745, 755, 1575)]`, pre-delay taps (init, init+dif, rev) `[1096, 1107, 1401]`

Coefficient set: HPF `3feb c015 3fd5` LPF `1de7 1de7 0432` FB `0000` ER level `1332` rev level `26b7`; comb `09a7 208a 208a df64 | 0923 2285 2285 df64 | 089e 244c 244c df64 | 083b 2581 2581 df64`

Payloads from the ORIGINAL code (hex bytes, u16 little-endian):

```
group 0  ( 40 bytes): 79020700a7098a208a2064df23098522852264df810207009e084c244c2464df3b088125812564df
group 1  (224 bytes): 5702090032133213e4d5e4151c6a1c2a33d33313cd6ccd2c610207007fd27f12816d812da0d2a012606d602d69020700c1d2c1123f6d3f2df2d2f2120e6d0e2d71020700b726b726b726b726b726b726b726b72616020700aa060104ad060004c008af06c108ae061e020700840ac308850ac208f80b870af90b860a26020700c20dfb0bc50dfa0b3e0fc70d410fc60d2e020500fc180b15f714470ffd18460f340205005221471d5d1dff185321fe183a020500542865245124552155285421400205007c2e2a2e3e2e57287d2e562810020500f6339431aa31f7337f2e7e2e
group 3  ( 10 bytes): 46020200eb3f15c0d53f
group 4  ( 10 bytes): 49020200e71de71d3204
group 10 (  6 bytes): 560200000000
```

### 9.5 scene default

DB integers (ids 55,56,62,57,58,59,60,61,63,64): `[2800, 10000, 15800, 20000, 10000000, 3200, 4000, 99000, 7000, 64000]`

Conditioned: `{'rev_time_idx': 25, 'initial_delay_idx': 10, 'hpf_idx': 0, 'lpf_idx': 54, 'rev_delay_idx': 2, 'diffusion': 10, 'density': 4, 'er_balance': 99, 'high_damp': 7, 'fb_level': 64}`

Intermediate (reference implementation): APF delays `[684, 531, 451, 371, 458, 378]`, comb (tapA,tapB,loop) `[(1982, 1913, 2487), (1557, 1626, 2133), (1289, 1220, 1793), (686, 755, 1575)]`, pre-delay taps (init, init+dif, rev) `[379, 448, 455]`

Coefficient set: HPF `3feb c015 3fd5` LPF `1bca 1bc9 086d` FB `0000` ER level `03ca` rev level `3fff`; comb `083b 2581 2581 df64 | 07ba 26f3 26f3 df64 | 073c 2839 2839 df64 | 06e0 2913 2913 df64`

Payloads from the ORIGINAL code (hex bytes, u16 little-endian):

```
group 0  ( 40 bytes): 790207003b088125812564dfba07f326f32664df810207003c073928392864dfe0061329132964df
group 1  (224 bytes): 57020900ca03ca03e4d5e4151c6a1c2a33d33313cd6ccd2c610207007fd27f12816d812da0d2a012606d602d69020700c1d2c1123f6d3f2df2d2f2120e6d0e2d71020700ff3fff3fff3fff3fff3fff3fff3fff3f16020700aa060104ad060004c008af06c108ae061e020700840ac308850ac208f80b870af90b860a26020700c20dfb0bc50dfa0b3e0fc70d410fc60d2e020500fc180b158114470ffd18460f340205005221d31c5d1dff185321fe183a02050054286524db23552155285421400205007c2eb42d3e2e57287d2e5628100205004430ac2f363045307f2e7e2e
group 3  ( 10 bytes): 46020200eb3f15c0d53f
group 4  ( 10 bytes): 49020200ca1bc91b6d08
group 10 (  6 bytes): 560200000000
```

### 9.6 example user scene

DB integers (ids 55,56,62,57,58,59,60,61,63,64): `[4000, 3000, 99300, 475000, 5600000, 99300, 1000, 40000, 8000, 69000]`

Conditioned: `{'rev_time_idx': 37, 'initial_delay_idx': 63, 'hpf_idx': 28, 'lpf_idx': 49, 'rev_delay_idx': 63, 'diffusion': 3, 'density': 1, 'er_balance': 40, 'high_damp': 8, 'fb_level': 69}`

Intermediate (reference implementation): APF delays `[684, 531, 451, 371, 458, 378]`, comb (tapA,tapB,loop) `[(1982, 1979, 2487), (1622, 1626, 2133), (1289, 1286, 1793), (752, 755, 1575)]`, pre-delay taps (init, init+dif, rev) `[2383, 2386, 4766]`

Coefficient set: HPF `3df9 c207 3bf1` LPF `11c1 11c0 1c7f` FB `09c4` ER level `1332` rev level `1886`; comb `071d 2d15 2d15 d481 | 06a4 2e48 2e48 d481 | 0631 2f54 2f54 d481 | 05de 3006 3006 d481`

Payloads from the ORIGINAL code (hex bytes, u16 little-endian):

```
group 0  ( 40 bytes): 790207001d07152d152d81d4a406482e482e81d4810207003106542f542f81d4de050630063081d4
group 1  (224 bytes): 570209003213321300400000000000000040000000000000610207000040000000000000a0d2a012606d602d690207000040000000000000f2d2f2120e6d0e2d710207008618861886188618861886188618861816020700aa060104ad060004c008af06c108ae061e020700840ac308850ac208f80b870af90b860a26020700c20dfb0bc50dfa0b3e0fc70d410fc60d2e020500fc180b150515470ffd18460f340205005221551d5d1dff185321fe183a020500542865245f24552155285421400205007c2e382e3e2e57287d2e562810020500fe37fe37822eff377f2e7e2e
group 3  ( 10 bytes): 46020200f93d07c2f13b
group 4  ( 10 bytes): 49020200c111c0117f1c
group 10 (  6 bytes): 56020000c409
```


## 10. Verification

Method: the harness `harness/rev/h1.cpp` (scratchpad) loads the original code and calls, per vector,
the wrapper constructor 0x100079d50, the conditioning function 0x100077980, the apply function
0x100077ec0 (which tail-calls `revCtrl_typeChange` -> `revCtrl_prmChange`, `up_Set*`) and the record
builder 0x100078070 for groups 0, 1, 3, 4, 10. Inputs are DB integers, converted with the same
`(double)int * 0.001`.

`reference/vectors/reverb.json` holds 1171 vectors: the 4 factory presets, the scene default, the
example user scene, a full sweep of every parameter over its whole value table/range with the others
at the default (449 vectors), 130 out-of-range / off-grid edge values, 400 random on-grid
combinations and 200 random off-grid combinations (including negative and far out-of-range integers).

Result of `python3 reference/test_reverb.py`: **1171/1171 payload sets bit-exact (100%)** — all five
group payloads of every vector identical to the original. Nothing is approximate; the float32 steps
of the IIR design are reproduced exactly by rounding each operation to single precision.

Not covered by the vectors: the dirty-flag/ordering logic and the ack handling (read from the
disassembly only; `syncReverbParams` needs the parameter DB singleton and a MIDI port), effect type
PLATE, sample rates other than 48 kHz.

Observation worth knowing for a rebuild (original behaviour, reproduced by the reference and covered
by 298 of the vectors): the pre-delay section starts at about 0x2E6E..0x2E7E, leaving roughly 2430
words, i.e. about 50 ms at the half rate. When InitialDelay + max(RevDelay, diffusion spread) is
longer, the section end is clamped to 0x37FF and any tap address beyond it becomes 0x37FE (e.g.
InitialDelay index 3 with RevDelay index 62 already overflows). The app sends these clamped
addresses as they are; what the mixer then does was not tested.

## 11. Open questions / unverified

- Signal-flow picture and the meaning of individual words (which word is "tap", "end", sign of a1)
  are inferred from names and code structure; not confirmed on hardware.
- Record framing (address, n-1, words) was read from the disassembly of `syncReverbParams`; the
  harness reproduces that framing in C around the ORIGINAL record builder (0x100078070), because
  `syncReverbParams` itself cannot be called without a MIDI device. It agrees with `protocol-wire.md`.
- `SearchValue` reads one element past the table when the value is above the last entry (then
  returns the last index). The reference returns the last index.
- Effect type PLATE (7) and other sample rates exist in the library but are not exercised; the
  reference implements HALL1 / 48 kHz only for the tables that differ.
- Where `Rev.OutputLevel` (65) and `Rev.Dry/Wet` are sent is outside this module.
- APF/comb sections are not range-checked (they always end near 0x2E7E with the HALL1 tables); the
  pre-delay section is clamped at 0x37FF as described in section 10. Whether the clamped taps are
  an intended limit or a latent bug of the original is unknown; a rebuild must send the same words.
- The mapping "param ID -> CSV column" for 55..64 follows `parameter-model.md`; it is consistent
  with this code (value tables, ranges and library defaults match the "Default" preset).
