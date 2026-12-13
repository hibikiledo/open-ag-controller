# DSP: guitar amp simulator (channel 2 "Amp" block)

Status: algorithm recovered from the disassembly of AGController 1.0.2 and checked against the original
code run under Rosetta (see "Verification"). Reference implementation: `reference/ampsim.py`.
Test vectors: `reference/vectors/ampsim.json`, runner `reference/test_ampsim.py`.

## 1. Purpose and structure

The mixer's DSP runs a model of a Marshall JCM800 2203 style amplifier (class `VstMrsl2203A`, source path
`rascal/lib/Lead/SPR2LeadCalc/MRSL2203/Source/Marshall2203A/VstMrsl2203ACore.cpp`, helper library
`VstDg2Lib`). The app does not process audio. It converts the eight user parameters into 16-bit fixed-point
coefficients on the host and writes the changed coefficients into the DSP with SysEx command `0x1000`
(address/count/data records, see `protocol-wire.md`).

Entry point: `RASCAL::SyncThread::syncAmpSimParams(bool force)` (0x100073c10), called from
`SyncThread::sync(bool)` after `syncReverbParams` and before `syncFootSWFunc`.

Signal chain as far as the coefficient names and struct order reveal it (blocks marked * have
parameter-dependent coefficients; all others are constants that the app never transmits):

```
in -> input pad/sensitivity* (Amp.High) -> ReCpsLPF -> ADG1sTube (12AX7 table, stage 1)
   -> Lowcut/Bright gain pot* (Amp.Gain, two 1st-order sections) -> DGTube stage 2 -> ReLS
   -> DGTube stage 3 -> tone stack* (Treble/Middle/Bass, "GATone") -> master volume* (Amp.Master)
   -> ReHPF/DcfLPF -> DGPower (power amp) with presence feedback* (Amp.Presence, "PresenceSim")
   -> DG2SpSim speaker simulator (+ "SpAir") -> output level* (Amp.OutputLevel) -> out
```
The exact ordering of the constant blocks inside the DSP is NOT verified (the app contains only the
coefficient calculation); only the coefficient formulas and addresses below are verified.

## 2. Inputs

`syncAmpSimParams` reads 8 parameters through `RascalParameterDB::value(id, int&, 9)`.
`Amp.On` (ID 66) is NOT read here; it is sent by `syncSwitchStates` (command `0x1030`, payload
`{0x03, on?1:0}` - seen in the disassembly at 0x10007202c..0x1000721d5, owned by the switch-state section).

| idx (`MRSl2203A_UP_PARAM_ID`) | DB ID | name | range after clamp | model meaning |
|---|---|---|---|---|
| 0 | 67 | Amp.High | 0..1 | input switch: 1 = High, 0 = Low |
| 1 | 68 | Amp.Gain | 0..100 | preamp gain pot position, percent |
| 2 | 69 | Amp.Master | 0..100 | master volume pot, percent |
| 3 | 70 | Amp.Treble | 0..100 | tone stack treble pot, percent |
| 4 | 71 | Amp.Middle | 0..100 | tone stack middle pot, percent |
| 5 | 72 | Amp.Bass | 0..100 | tone stack bass pot, percent |
| 6 | 73 | Amp.Presence | 0..100 | presence pot, percent |
| 7 | 74 | Amp.OutputLevel | 0..127 | output level |

Conversion of the stored DB integer `v` (engineering value x 1000) to the `setParameter` argument:

```
p = (v + 500) / 1000        # 32-bit signed C division (truncation toward zero)
p = clamp(p, min[idx], max[idx])   # table above; table lives in the object built by anon_10007a6b0
```
The enum also has IDs 8, 9, 10 (speaker type / air / variant, defaults 1, 2, 0); the app never changes them.

Model object: `VstMrsl2203A` (0x768 bytes) created once per `SyncThread` (helper 0x10007a6b0), with
`setSampleRate(48000.0)`. Internal oversampling factor `OS = 2.0` when `fs <= 48000` (1.0 above); it applies
to the tone stack and presence (they are designed at `fs*OS = 96000 Hz`), NOT to the gain-pot filter (48000).
Constructor defaults of parameters 0..7: 0, 50, 50, 50, 50, 50, 0, 64.

On every call with something to do, ALL eight parameters are applied (`setParameter(0..7)`), then
`OutSpr2Param` rebuilds the whole 0x302-byte struct. The result depends only on the 8 current values
(verified: persistent object == fresh object over 300 random sets).

## 3. Common building blocks

All arithmetic is IEEE double. Constants written `f32(x)` are stored as C `float` and widened to double.

```
PI_F     = f32(pi)   = 3.1415927410125732
TWO_PI_F = f32(2 pi) = 6.2831854820251465
clamp01(x): 0 if 0 > x; 1 if x > 1; else x
```

### 3.1 Pot taper - `VstDg2Lib::GAVolume(x, type)`
`y = x * poly(x)`, then `clamp01(y)`. Type 1 is linear (`y = x`).

| type | poly(x) (Horner, in this order) |
|---|---|
| 0 | `(0.717*x + 0.275)*x + 0.008` |
| 1 | linear, no polynomial |
| 2 | `(1.101*x + -3.02)*x + 2.919` |
| 3 | `(0.769*x + -0.103)*x + 0.334` |
| 4 | `(((1.765572767446429*x + -1.437157575563901)*x + 0.6490665867472103)*x + -0.001302530130882662)*x + 0.02382075150193416` |

Only types 0 ("A" taper) and 1 are used by this app. `taperA(x) = GAVolume(x, 0)`.

### 3.2 Fixed-point conversions
```
q15(x)   = sat16( trunc( x*32768 + (0 < x ? 0.5 : -0.5) ) )        # OutSpr2Param, all ordinary words
hi(x)    = sat16( floor(x*32768) )                                  # double-precision coefficient, high word
lo(x)    = sat16( trunc( f*32768 + (0 < f ? 0.5 : -0.5) ) ),  f = x*32768 - hi(x)     # low word, 0..32767
degenerate(x, S=32768) = trunc( x*S + (x >= 0 ? 0.5 : -0.5) ) / S   # "DegenerateCoef", done in the model
```
`sat16` = clamp to -32768..32767. The original asserts that `degenerate` fits 16 bits (15 bits for S=16384);
no in-range parameter violates it. A word stored after `degenerate` is exactly the integer `n`.

### 3.3 First-order section `shelf1(fs, G, ratio, pole) -> (b0, b1, a1)`
Digital version of `G*(s+zero)/(s+pole)` with `ratio = zero/pole`; inlined identically in
`setLowcutBrightVol` (twice) and `setPresenceSim`. Difference equation `y = b0*x + b1*x1 + a1*y1`.
```
u = 1/ratio
if u > 1:  q = 1/u;  p = pole/u;  k = 0.85
else:      q = u;    p = pole;    k = 0.9
w = (PI_F*fs)*k
s = sqrt( (q*q*w*w + p*p) / (w*w + p*p) )
h = p*0.5/fs
c = (1-h)/(1+h)
e = (s + -1) * (1/(1+h))
if u > 1:  b0 = G/(1+e);    b1 = (c*-G)/(1+e);   a1 = (c+e)/(1+e)
else:      b0 = (1+e)*G;    b1 = (-c-e)*G;       a1 = c
```

### 3.4 `calCoefDcfLPF(fs, fc)` - one-pole LPF coefficient defined at 44.1 kHz, matched to fs
```
a = 1 - exp(-TWO_PI_F*fc/44100)
if (int)(fs+0.5) == 44100: return a
wv = min(11025, fc)*TWO_PI_F
c1 = cos(wv / -44100)
g2 = a*a / ( (1-c1)*((1-a)+(1-a)) + a*a )
c2 = cos(-wv/fs)
A = -1/g2 + 1;  B = 2*(c2-1);  C = 2 - 2*c2
return ( -B - sqrt(-4*A*C + B*B) ) / (2*A)
```

## 4. Coefficient groups (parameter dependent)

Struct offsets are byte offsets into `SPR2_VST_MRSL2203A_PARAM` (array of 385 little-endian int16).

### 4.1 Amp.High -> words 0x0a, 0x0c, 0x0e
| High | 0x0a | 0x0c | 0x0e |
|---|---|---|---|
| 1 (non-zero) | 0 | 596 | 0 |
| 0 | 32767 | 0 | 115 |

(Model stores 32767/32768, 596/32768, 229/32768; the third is halved on output: q15(229/65536) = 115.)

### 4.2 Amp.Gain -> words 0x10..0x1a (two first-order sections), fs = 48000
`vol = taperA(gain/100)`; `setLowcutBrightVol(48000, circuit, vol)`.
Circuit (`LowcutBrightVolCircuit`, floats at 0x102b758b4): `R1=38500, R2=470000, C1=4.7e-10, Rpot=1e6,
C2=1e-9, Rload=0`.
```
v  = 1e-6 if 1e-6 > vol; 0.999 if vol > 0.999; else vol
Ra = (1-v)*Rpot ;  Rb = v*Rpot ;  if Rload > 0: Rb = Rb*Rload/(Rb+Rload)
K  = ((C1*C2)*R2)*Ra
nq = K*Rb ;  dq = K*(R1+Rb)
g0 = 0 if 1e-6 > vol else nq/dq
a0 = Rb/nq                                             # numerator   s^2 + a1 s + a0
a1 = ((Ra*C2 + C1*R2)*Rb)/nq
b0 = (((R2+R1)+Ra)+Rb)/dq                              # denominator s^2 + b1 s + b0
b1 = ((Ra*Rb + (Ra*R2 + Ra*R1))*C2 + (C1*R2)*(Rb + (Ra+R1)))/dq
a_lo = (a1 - sqrt(a1*a1 - 4*a0))*0.5 ;  a_hi = a1 - a_lo        # zeros, rad/s
b_lo = (b1 - sqrt(b1*b1 - 4*b0))*0.5 ;  b_hi = b1 - b_lo        # poles, rad/s
r_hi = a_hi/b_hi ;  t = f32(0.0009)/r_hi
m = 1 if t > 1; g0 if g0 > t; else t
r_lo = a_lo/b_lo
(B0,B1,A1)    = shelf1(48000, r_lo*(g0/m), r_lo, b_lo)   -> 0x10, 0x12, 0x14
(B0',B1',A1') = shelf1(48000, r_hi*m,      r_hi, b_hi)   -> 0x16, 0x18, 0x1a
```
Each of the six doubles is stored as `q15`.

### 4.3 Amp.Master -> word 0x48
`q15( taperA(master/100) * 0.95 )`

### 4.4 Treble / Middle / Bass -> words 0x26..0x46 (17 words), fs = 96000
`setGATone(fs*OS, circuit, {bass/100, middle/100, treble/100})`, topology type 1.
Circuit (`GAToneCircuit`, 0x102b758cc): `Rt=220000` (treble pot, linear), `Rm=22000` (middle pot, linear),
`Rbass=670000` (bass pot, taper type 0), `C1=4.23e-10, C2=2.29e-8, C3=2.2e-8, Rs=33000, Rs2=0, G=32`.
```
T = clamp01(treble) ; M = clamp01(middle) ; B = taperA(bass)
Rt1 = T*Rt ; Rt2 = Rt - Rt1 ; Rmid = M*Rm ; Rb = (Rm - Rmid) + B*Rbass
RS  = f32(Rs2 + Rs)
if Rb != 0: k1 = 1 - exp(-1/((Rb*C2)*fs)) ; k2 = -0.5*k1 + 1
else:       k1 = 1 ; k2 = 0                      # happens at Middle=100, Bass=0
a2 = 1/C2/fs ; a3 = 1/C3/fs ; P = a2*a3 + Rb*a3 ; Rms = Rmid + RS
Den = (Rb + (a2+a3))*Rms + P
g0 = ((P*G)/Den)/64
g1 = ((Rb*(-G*a3))/Den)/64
g2 = ((((Rb+Rb) + (a2+a3))*Rms + Rb*a3)/Den)*0.5
g3 = ((-Rb*Rms)/Den)*0.5
mid = Rmid/Rms
Rtt = Rt2 + Rt1
k3  = 1 - exp(-1/((C1*Rtt)*fs))
tre = (1 - k3*0.5) * ((Rs*(-Rt1/Rtt))/RS)
```
| offset | value | offset | value |
|---|---|---|---|
| 0x26 | lo(g3) | 0x36 | q15(k1) |
| 0x28 | lo(g2) | 0x38 | q15(1-k1) |
| 0x2a | lo(g1) | 0x3a | q15(k3) |
| 0x2c | lo(g0) | 0x3c | q15(1-k3) |
| 0x2e | hi(g3) | 0x3e | -q15(k2) |
| 0x30 | hi(g2) | 0x40 | q15(mid) |
| 0x32 | hi(g1) | 0x42 | q15(k2 - mid) (difference in double, then rounded) |
| 0x34 | hi(g0) | 0x44 | q15(tre*0.5) |
|  |  | 0x46 | q15(tre*-0.5) |

Treble changes only 0x44/0x46; k3 (0x3a/0x3c) is constant in practice (3470 / 29298).

### 4.5 Amp.Presence -> words 0x54..0x5a and 0xb8, fs = 96000
`vol = taperA((100 - presence)/100)`; `setPresenceSim(fs*OS, param, vol)`.
`PresSimParam` (0x102b758fc, floats): `p0=1e6, p1=4700, p2=89000, Rpot=22000, C=1e-7, p5=25.5,
p6=358.52630615234375, p7=16, p8=15`.
```
Rv = Rpot*vol
X  = p0*(C*(Rv*p1)) ;  Y = C*(Rv*(p0*p2)) ;  E0 = p0*((p2*p1)*C)
N1 = (E0 + Y) + X
D0 = p0*p2 + ((p1*(p0*p5) + p0*p1) + p2*p1)
D1 = Y + (((X + E0) + ((Rv*(p0*p5))*C)*p1) + ((p2*Rv)*C)*p1)
g = N1/D1 ; z = (p0*p2 + p0*p1)/N1 ; pole = D0/D1 ; r = z/pole
(b0,b1,a1) = shelf1(fs, g*r, r, pole)
t  = -(a1*b0 + b1)/(b1 + b0)
o0 = b0 ; o1 = (p7*t)/p6 ; o2 = (b1+b0)/b0 ; o3 = 2*calCoefDcfLPF(fs, (t+1)*p8)
```
| offset | value |
|---|---|
| 0x54 | 32768*degenerate(o2) |
| 0x56 | 32768*degenerate(1 - o2) |
| 0x58 | 32768*degenerate(o0) |
| 0x5a | 32768*degenerate(o1*0.0625) |
| 0xb8 | 16384*degenerate(o3, 16384)  (i.e. o3 in Q14) |

### 4.6 Amp.OutputLevel -> word 0x82
`q15( (level/127)^2 * 0.5 )`  (0..16384)

## 5. Messages

All messages use `MIDI_Send_Rascal_SysEx_Msg_Sync_s(0x1000, seq, payload, len)` followed by
`waitForRecv(seq)`; `seq` handling, framing and ack format are in `protocol-wire.md`.
Payload = one or more records `u16 addr, u16 n-1, n x u16 data` (little-endian, n <= 10), with

```
addr = 0x84 + (struct byte offset / 2)
```
(the helper 0x100078850 returns `offset/2 + 3`, the caller adds 0x81).

| # | selector / trigger | records (addr, n) | struct bytes | payload length |
|---|---|---|---|---|
| 1 | Amp.High dirty | (0x0089, 3) | 0x0a..0x0f | 10 |
| 2 | Amp.Gain dirty | (0x008c, 6) | 0x10..0x1b | 16 |
| 3 | Amp.Master dirty | (0x00a8, 1) | 0x48 | 6 |
| 4 | Treble, Middle or Bass dirty | (0x0097, 8) then (0x009f, 9) in ONE message | 0x26..0x35, 0x36..0x47 | 42 |
| 5 | Amp.Presence dirty | (0x00ae, 4) then (0x00e0, 1) in ONE message | 0x54..0x5b, 0xb8 | 18 |
| 6 | Amp.OutputLevel dirty | (0x00c5, 1) | 0x82 | 6 |

Procedure:
1. Lock the DB; for i = 0..7: `dirty[group(i)] |= isDirty(id_i, 9)` (group = i, except Middle/Bass map to
   Treble's group 3); read all 8 values; unlock.
2. If `!force` and nothing dirty: return false, nothing sent. If any `value()` failed: log, return false.
3. Convert and clamp the 8 values (section 2), apply all 8, rebuild the struct.
4. For group in order 0, 1, 2, 3, 6, 7: if `force` or dirty: send the message, wait for the ack. A send
   failure, a missing ack ("ack lost") or a non-zero ack status byte ("invalid ack") aborts the remaining
   messages and returns false. Returns true when the loop completes.
With `force = true` all six messages are sent in the order of the table.
Amp.On does not gate anything here: coefficients are sent regardless of the Amp.On state.
Dirty flags are not cleared inside this function.

## 6. Output struct `SPR2_VST_MRSL2203A_PARAM` (0x302 bytes, 385 int16)

Only the words in section 4 depend on parameters and only those are ever transmitted. Every other word
is constant at 48 kHz with the fixed speaker settings; their values are in
`reference/ampsim_tables.json` (`constant_words`), captured from the original. Their derivation
(`CalcDefaultCoef`: ReCpsLPF, ADG1sTube, DGTube x2, ReLS, ReHPF, DcfLPF, DGPower, DG2SpSim/SpAir, the
12AX7 tables at 0xfe.. and 0x200..) was NOT reverse engineered because a rebuild never needs them.

## 7. Worked examples (payloads captured from the ORIGINAL `syncAmpSimParams`, force = true)

Parameter order: High, Gain, Master, Treble, Middle, Bass, Presence, OutputLevel. Payload bytes in hex
(records of little-endian u16). All six messages have command 0x1000 and are sent in this order.

**E. Guitar/Clean** (ch2_detail_lib_system_00) `1, 50, 49, 30, 50, 40, 15, 85`
```
High      89 00 02 00 | 00 00 54 02 00 00
Gain      8c 00 05 00 | c9 7e 54 84 7a 7a 87 59 8a ae c0 55
Master    a8 00 00 00 | c3 12
Tone      97 00 07 00 | 97 71 b4 05 42 5e 72 2a 77 c1 87 7e 53 ff ad 00
          9f 00 08 00 | cb 00 35 7f 8e 0d 72 72 65 80 00 20 9b 5f d1 ed 2f 12
Presence  ae 00 03 00 | b6 00 4a 7f ba 40 0e 00    e0 00 00 00 | 25 00
OutLevel  c5 00 00 00 | ab 1c
```
Intermediate values for this preset (original model, doubles): gain section 1 = (0.9905045058062957,
-0.966171372276212, 0.9568577763665155), section 2 = (0.6994181087679742, -0.6364256262051685,
0.6699267050807118); master 0.14658674135; tone g0 = 0.005289661121257889, g1 = -0.005257068107282767,
g2 = 0.9884962330351306, g3 = -0.48852882604910564, k1 = 0.006180666857142136, k2 = 0.996909666571429,
mid = 0.25, k3 = 0.10589758605253796, tre = -0.2841153620921193; presence (after degenerate)
o0 = 16570/32768, o1/16 = 14/32768, o2 = 182/32768, o3 = 37/16384; output 0.2239754479508959.

**E. Guitar/Crunch** (..._01) `0, 39, 49, 62, 23, 49, 17, 44`
```
89000200 ff7f00007300
8c000500 af7e2d84887a9246c9bfac46
a8000000 c312
97000700 053a4e65111b9d4544c1ba7e38ffc800  9f000800 7c00847f8e0d72723e800411be6e6cda9425
ae000300 bf00417f39410f00  e0000000 2500
c5000000 af07
```
**E. Guitar/Distortion** (..._02) `0, 90, 50, 36, 62, 20, 17, 42`
```
89000200 ff7f00007300
8c000500 d07f848a4e752a756495926b
a8000000 bf13
97000700 9418f02a62321b0a5bc3a17c62ffa100  9f000800 ca02367d8e0d727265816f252c592eead215
ae000300 bf00417f39410f00  e0000000 2500
c5000000 0007
```
**Model defaults** `0, 50, 50, 50, 50, 50, 0, 64`
```
89000200 ff7f00007300
8c000500 c97e54847a7a87598aaec055
a8000000 bf13
97000700 2035be768c7396602ac1d47e52ffad00  9f000800 7c00847f8e0d72723e800020c25fb2e14e1e
ae000300 81007f7fe93d0a00  e0000000 2400
c5000000 4110
```
**All minimum** `0, 0, 0, 0, 0, 0, 0, 0`
```
89000200 ff7f00007300
8c000500 00000000897a160103ff6f13
a8000000 0000
97000700 8f1cc2166b48440471c38a7c21ffe300  9f000800 9f02617d8e0d72724f810000b17e00000000
ae000300 81007f7fe93d0a00  e0000000 2400
c5000000 0000
```
**All maximum** `1, 100, 100, 100, 100, 100, 100, 127`
```
89000200 000054020000
8c000500 5d7dee8d996f227b90656c96
a8000000 9a79
97000700 721c6c57c32c5f5fa2c05d7f74ff8b00  9f000800 1600ea7f8e0d72720b803333c24c64c39c3c
ae000300 f4020c7d1d7e7200  e0000000 4800
c5000000 0040
```
**Rb = 0 corner** (Middle 100, Bass 0) `1, 0, 0, 0, 100, 0, 0, 0` - tone message:
```
97000700 00001a170000e6680000bb3f00004400  9f000800 ff7f00008e0d727200003333cdcc00000000
```
**Partial update**, Clean preset, only Middle+Bass dirty (mask bits 4,5), force = false: one message, the
tone message above for Clean. Only High+OutputLevel dirty: `89000200000054020000` then `c5000000ab1c`.
Nothing dirty, force = false: no message, returns false.
**Ack failure**: all dirty, first ack lost or invalid: only the High message is sent, returns false.
**DB rounding**: stored `[499, 50499, 49500, 30501, -400, -1600, 100499, 127400]` gives parameters
`[0, 50, 50, 31, 0, 0, 100, 127]`; stored `[500, -500, -501, 100500, 250000, 99500, -100000, 128000]` gives
`[1, 0, 0, 100, 100, 100, 0, 127]`.

Presets 03..25 have `Amp.On = 0` and no other Amp.* columns, so only three factory presets define amp values;
the remaining examples use the model defaults and range corners.

## 8. Verification

* `reference/vectors/ampsim.json`: 1168 vectors produced by running the ORIGINAL
  `RASCAL::SyncThread::syncAmpSimParams` under Rosetta with only `MIDI_Send_Rascal_SysEx_Msg_Sync_s` and
  `SyncThread::waitForRecv` replaced by in-process recorders (harness sources copied to
  `reference/harness_ampsim/`: `amp_sync.cpp`, generator `amp_gen.py`, direct-model harness `amp_h.cpp`).
  Content: 4 presets/defaults, full single-parameter sweeps (2 + 6x101 + 128 = 736), 6 edge cases,
  400 random combinations, 15 dirty-mask cases, 3 ack-failure cases, 4 DB rounding/clamping cases.
* `python3 reference/test_ampsim.py`: 1168 / 1168 vectors pass; 38511 / 38511 16-bit words identical
  (0 LSB difference), all payloads byte-identical, message order/conditions identical.
* The Python code uses libm `exp`, `cos`, `sqrt` natively (arm64) while the original ran x86-64 libm under
  Rosetta, so a last-bit libm difference could in principle flip one rounding by 1 LSB. It does not: the
  six message groups are independent of each other, the sweeps cover every value of High, Gain, Master,
  Treble (which only affects 0x44/0x46), Presence and OutputLevel, and an additional exhaustive run of all
  10201 Middle x Bass pairs (x 3 Treble values, 30603 cases, direct model harness, not stored in the JSON)
  also matched with 0 differing words. The implementation is therefore bit-exact over the whole input range
  on this machine (arm64 macOS libm); another libm could differ by 1 LSB in a tone or presence word.
* Not history dependent: 300 random sets give identical structs with a reused and a fresh model object.

## 9. Call graph and unused code

Reached from `syncAmpSimParams`: helper 0x100078770 (`setParameter` x8 + `OutSpr2Param`), helper
0x100078850 (record extraction), `VstMrsl2203A::setParameter` -> `CalcInternalParam` ->
`VstDg2Lib::GAVolume`, `setLowcutBrightVol`, `setGATone`, `ConvertTone4Spr2`, `setPresenceSim`,
`calCoefDcfLPF`; (IDs 8..10 only: `setDG2SpSim`, `setDG2SpAir`, never triggered by the app after init).
Reached once at construction (0x10007a6b0: ctor, `setSampleRate(48000)` -> `CalcDefaultCoef` + all
`CalcInternalParam` IDs 0..10): `Dsf::Set32Coef`, `up_GetLvlCoe`, `getLevel05`, `setReCpsLPF`,
`setADG1sTube`, `SetL16TblPrm`, `setCexpDcfLPF`, `setDGTube`, `setReLS`, `setReHPF`, `setDcfLPF`,
`setDGPower`, `setDG2SpSim` (-> `dgiir`, `setDgCpxIIR`), `setDG2SpAir`, `GetMaxDg2SpSimPrmDelay`,
`MaxDblFunc`. These only produce the constant words (section 6).
Not called by the app (no call site outside the library itself): every `VstDg2Lib::Calc*` audio routine,
`ReadL16Tbl`, delay-buffer functions, `setBiquad`, `setCpsLPF`, `setPresenceEQ`, `setInvTrans`, `setADGTUBEa*`,
`setADGPOWER`, `setSimAnalogLP/LS`, `setDcfHPFwL`, `setBil1Fb`, `setDGTubeHPF`, `setCoefLS2wQ/HS2wQ/HPF2wQ`
(only via `dgiir`), `ConvertToneBiquad2Integral`, `ConvertBQF1ToIntegral`, `convCoefLintoExp` (only via
`setCexpDcfLPF`), `getCosLevel`, `VstItp::Init/DacInterpolate`, the non-Spr2 overloads, and `setGATone`
topologies 0 and 2.

## 10. Open questions / unverified

1. Constant part of the struct (all words not listed in section 4, incl. the two 129-entry 12AX7 tables):
   values captured (`reference/ampsim_tables.json`), derivation not documented, never transmitted. Whether
   the device already holds identical defaults cannot be checked without hardware; the original app relies on it.
2. The DSP-side meaning of each address (block order, filter topologies, how High's three words and the
   tone words are used) is inferred from names only.
3. Behaviour at sample rates other than 48 kHz is not exercised by the app and not tested.
4. `Amp.On` (ID 66) is outside this function (`syncSwitchStates`, cmd 0x1030, switch index 3) - to be
   confirmed by the section covering switch states.
5. Meaning of the second argument `9` of `isDirty/value` and where dirty flags are cleared: see
   `parameter-model.md`; not analysed here.
