# Graphs and meters (display-only C++ helpers)

Scope: `YQGraphCalc`, `GraphAxisMap`, `YQEQGraphCalc` (QML name `YQEqGraphCalc`), `Filter`, `YQCompGraphCalc`,
`CompCalc2` (+ unused `CompCalc`, `yamaha_calcFreqResp`), `YQMeterDataAccessor`, `RASCAL::MeterPool` (value scale only),
`ImageProvider`. Nothing in this part is sent to the device.

Status legend: **[V]** verified by calling the original function through the Rosetta harness and comparing with
`reference/graphs.py`; **[S]** read from the disassembly only; **[U]** unverified / open.
Reference: `reference/graphs.py`, vectors `reference/vectors/graphs.json`, runner `reference/test_graphs.py`.
Harness source: `$S/harness/graph/gh.cpp`; generator `$S/tools/graph_gen_vectors.py`.

## 1. GraphAxisMap (plain C++, 0x38 bytes)

Maps a value range onto a pixel length, linear or log10, optionally inverted (pixel 0 = max value).

| off | field | init |
|---|---|---|
| 0x00 | double min | 0 |
| 0x08 | double max | 0 |
| 0x10 | double len (canvas length, px) | 0 |
| 0x18 | int mapType: 0 = LINEAR, 1 = LOG, 2 = unset | 2 |
| 0x1c | bool inverted | false |
| 0x20 | double coef | 0 |
| 0x28 | double offset | 0 |
| 0x30 | bool rangeOk | false |
| 0x31 | bool lenOk | false |
| 0x32 | bool typeOk | false |

Coefficients (recomputed by every successful update; nothing is computed while mapType = 2):

```
LINEAR: coef = len / (max - min)          offset = min
LOG:    coef = len / log10(max / min)     offset = log10(min)
```

Methods (all messages go to qDebug, text exactly as quoted, including the typos):

* `updateAxisRange(min, max) -> bool`: if `min > max`: log "GraphAxisMap : Unexpecetd!! Range bottom  > range top == true --> cant update Axis range",
  rangeOk = false, return false (fields unchanged). If both equal the stored values: return true (rangeOk untouched).
  Else store, recompute coef/offset, rangeOk = true, return true. `min == max` is accepted (coef becomes inf).
* `updateCanvasLen(len) -> bool`: if `len < 0`: log "GraphAxisMap : Unexpecetd!! Graph size < 0 == true --> cant update graph size",
  lenOk = false, return false. Unchanged: return true. Else store, recompute, lenOk = true.
* `updateMapType(type, inverted) -> bool`: `type >= 2`: log "GraphAxisMap : Unexpecetd!! Unknown map type --> cant update graph size",
  typeOk = false, return false. Unchanged (type and inverted): return true. Else store both, recompute, typeOk = true.
* `updateMapCoef()`: recompute coef/offset only; returns 0. (No caller found.)
* `map(v) -> px`:
  * LINEAR: `d = v - offset; px = inverted ? len - coef*d : coef*d`
  * LOG: if `v < 0`: log "GraphAxisMap : Unexpecetd!! Can't convert minus value : log10( <v> ) is invalid", return 0.
    else `d = log10(v) - offset`, same formula. `v = 0` gives -inf (not inverted) / +inf.
  * other type: 0.
* `remap(px) -> v`: `u = (inverted ? len - px : px) / coef + offset`; LINEAR returns `u`, LOG returns `10^u`; other type 0.
* `hasInvalidMapSetting() -> bool` (true = invalid; first failing test logs and wins):
  1. !rangeOk: "GraphAxisMap : Unexpecetd!! Axis range setting is invalid"
  2. !lenOk: "GraphAxisMap : Unexpecetd!! Graph size setting is invalid"
  3. !typeOk: "GraphAxisMap : Unexpecetd!! MapType setting is invalid"
  4. LOG and `min <= 0`: "GraphAxisMap : Unexpecetd!! MapType is LOG but axis min is under 0"
  5. LOG and `max <= 0`: "GraphAxisMap : Unexpecetd!! MapType is LOG but axis max is under 0"
* `sliceAxisRange(step) -> vector<double>` (linear tick values). **Quirk, verified: the first multiple is skipped and one
  value beyond max is emitted.**
  ```
  if invalid: return []
  x = ceil(min/step) * step
  if not (max >= x): return []
  loop: x += step; out.append(x); if max < x: break
  ```
  Example: min -20, max 20, step 10 -> [-10, 0, 10, 20, 30]. step must be > 0 (step <= 0 never terminates or returns []).
* `sliceAxisRangeInCanvas(step) -> vector<double>` (value under each pixel column):
  ```
  if invalid or not (len >= 0): return []
  p = 0.0
  loop: out.append(remap(p)); p = (double)(int32)(p + step); if len < p: break
  ```
  With step 1 this is floor(len)+1 values for p = 0, 1, ..., floor(len).
* `logSliceAxisRange(list<int> digits) -> vector<double>` (log ticks: digit x 10^e):
  ```
  if invalid: return []
  m = min if min > 0 else 0.01
  e = (int)floor(log10(m)); d = (int)floor(m / 10^e)
  loop:
     if d > 9: e += 1; d = 1
     v = d * 10^e
     if v > max: return out
     if d in digits: out.append(v)
     d += 1
  ```
  Example: 20..20000, digits [1] -> [100, 1000, 10000].

## 2. YQGraphCalc (QObject base class)

Members: 0x10 graphXMin, 0x18 graphXMax, 0x20 graphYMin, 0x28 graphYMax (doubles, init 0), 0x30 canvasWidth, 0x38 canvasHeight,
0x40 xMapType, 0x44 yMapType (these four are **never written**; the getters always return 0), 0x48 `GraphAxisMap* xAxis`,
0x50 `GraphAxisMap* yAxis`.

moc data (revision 8):

| kind | signature |
|---|---|
| signal | `graphScaleChanged()` (emitted by every setter below, even when nothing changed or the update failed) |
| slot | `setGraphXMin(double)`: store, `xAxis.updateAxisRange(v, graphXMax)` |
| slot | `setGraphXMax(double)`: store, `xAxis.updateAxisRange(graphXMin, v)` |
| slot | `setGraphYMax(double graphYMin)`: **misnamed in the binary**: stores graphY*Min*, `yAxis.updateAxisRange(v, graphYMax)` |
| slot | `setGraphYMin(double graphYMax)`: misnamed: stores graphY*Max*, `yAxis.updateAxisRange(graphYMin, v)` |
| slot | `setCanvasWidth(double)`: `xAxis.updateCanvasLen(v)` |
| slot | `setCanvasHeight(double)`: `yAxis.updateCanvasLen(v)` |
| slot | `setXMapType(MapType)`: if type <= 1: `xAxis.updateMapType(type, inverted=false)` |
| slot | `setYMapType(MapType)`: if type <= 1: `yAxis.updateMapType(type, inverted=true)` |
| invokable | `QVariantList xScaleLines(QVariant interval, bool dispMinus, bool dispPlus, bool useUnitPrefix)` = scaleLines on xAxis |
| invokable | `QVariantList yScaleLines(...)` same on yAxis |
| property | `double canvasWidth` READ canvasWidth WRITE setCanvasWidth (reads back 0) |
| property | `double canvasHeight` READ canvasHeight WRITE setCanvasHeight (reads back 0) |

The Y axis is always inverted (pixel 0 = top = max value); the X axis never is.

Other C++ helpers: `canvasXFromGraphXVal(v) = xAxis.map(v)`, `canvasYFromGraphYVal(v) = yAxis.map(v)`,
`graphXValFromCanvasX(px) = xAxis.remap(px)`, `graphYValFromCanvasY(px) = yAxis.remap(px)`,
`plotXPositions() = xAxis.sliceAxisRangeInCanvas(1.0)` (as QVector<double>).

### 2.1 scaleLines(spec, axis, dispMinus, dispPlus, useUnitPrefix)

```
t = spec.typeName()
if t == "int" or t == "double":  values = axis.sliceAxisRange(spec.toReal())
elif t == "QJSValue":            digits = [x.toInt() for x in spec.toList() if 1 <= x.toInt() <= 9]   # a JS array
                                 values = axis.logSliceAxisRange(digits)
else: qDebug "no match lineSpecification"; return []
return [ {"pos": axis.map(v), "label": makeLabel(v, dispMinus, dispPlus, useUnitPrefix)} for v in values ]
```

Each element reaches QML as an object with number `pos` (pixels) and string `label`.
A JS number literal such as `10` arrives as "int"; `[1]` as "QJSValue".

### 2.2 makeLabel(v, dispMinus, dispPlus, useUnitPrefix) -> QString

```
a = |v|
if not useUnitPrefix:      s = QString::number(a, 'g', 6)          # C "%.6g"
elif v == 0:               s = "0"
elif a >= 1e6:             s = str((int)(a / 1e6))   + "M"
elif a >= 1e3:             s = str((int)(a / 1e3))   + "k"
elif a >= 1.0:             s = QString::number(a, 'g', 6)
elif a >= 1e-3:            s = str((int)(a / 1e-3))  + "m"
elif a >= 1e-6:            s = str((int)(a / 1e-6))  + "u"
elif a >= 1e-9:            s = str((int)(a / 1e-9))  + "n"
else:                      s = str((int)(a / 1e-12)) + "p"
if v < 0 and dispMinus: s = "-" + s
if v > 0 and dispPlus:  s = "+" + s
```
`(int)` truncates toward zero (so 1500 -> "1k", 999999.5 -> "999k", 0.00099 -> "990u", 1e-15 -> "0p"); it is a 32-bit
conversion, so a quotient >= 2^31 prints as -2147483648 (1e16 with dispPlus -> "+-2147483648M").
`QString::number(a, 'g', 6)` has the layout of C `%.6g` ("1.23457e+06", "1e-15", no trailing zeros) but Qt 5.15 rounds
exact decimal ties half-up where C rounds half-even: 15385.25 -> "15385.3", 100000.5 -> "100001" (verified).
-0.0 prints "0" with no sign.

## 3. YQEQGraphCalc (QML type `YQEqGraphCalc`, module com.yamaha.yqframework 1.0)

Extends YQGraphCalc. Members: 0x58 `QVariantList bandIds` = [0,1,2,3,4,5]; 0x60 `double sampleRate = 480000.0`
(ten times 48 kHz: the curve is evaluated on an oversampled model so that it does not show bilinear warping near 20 kHz);
0x68 `QHash<BandId, Filter*>`; 0x70 `QHash<BandId, bool> on`; 0x78 `QHash<BandId, FilterType>`;
0x80 `QHash<BandId, QHash<ParamType, double>>`.

Constructor: `setXMapType(LOG)`, `setYMapType(LINEAR)`; for band 0..5: new Filter, on = false, type = FilterType_FilterNone,
params = {F: 100.0, G: 20.0, Q: 1.0}, `updateFilter(band)`; then on[BandAll] = false.

Enums (moc):

| BandId | | FilterType | | ParamType | |
|---|---|---|---|---|---|
| Band1 | 0 | FilterType_PEQ | 0 | F | 0 |
| Band2 | 1 | FilterType_LShelf6DBOct | 1 | G | 1 |
| Band3 | 2 | FilterType_LShelf12DBOct | 2 | Q | 2 |
| Band4 | 3 | FilterType_HShelf6DBOct | 3 | ParamType_NUM | 3 |
| Band5 | 4 | FilterType_HShelf12DBOct | 4 | | |
| Band6 | 5 | FilterType_HPF | 5 | | |
| BandAll | 6 | FilterType_LPF | 6 | | |
| BandIdNum | 7 | FilterType_FilterNone | 7 | | |
| | | FilterType_FilterTypeNum | 8 | | |

Properties: `freqMin` (R graphXMin / W setGraphXMin), `freqMax` (graphXMax / setGraphXMax), `gainMin` (graphYMin / the
slot named setGraphYMax), `gainMax` (graphYMax / the slot named setGraphYMin) - i.e. they behave as named;
`bandIds` (QVariantList, READ, NOTIFY `bandIdsChanged(QVariantList)`; the signal is never emitted by the code read).

Invokables:

| method | behaviour |
|---|---|
| `xScaleLines(interval, dispMinus = false, dispPlus = false, useUnitPrefix = true)` | scaleLines on X (3 default-argument clones) |
| `yScaleLines(interval, dispMinus = false, dispPlus = false, useUnitPrefix = false)` | scaleLines on Y |
| `double canvasXFromFreq(double)` / `canvasYFromGain(double)` | axis.map |
| `double freqFromCanvasX(double)` / `gainFromCanvasY(double)` | axis.remap |
| `bool setBandOnOff(BandId, bool)` | bands 0..5 and BandAll: store, true. Other: qDebug "CPP setBandFilterType() : unknown band ID", false |
| `bool setBandFilterType(BandId, FilterType)` | bands 0..5: store (type not validated), true. BandAll: "CPP setBandFilterType() : BandAll doesn't have filter", false. Other: unknown band ID, false |
| `bool setBandFilterParam(BandId, ParamType, double)` | bands 0..5: params[band][type] = v, true. BandAll/other: false (same messages) |
| `QVariantList generateGraphPath(BandId)` | see 3.2 |

None of the setters recomputes anything; `generateGraphPath` calls `updateFilter(bandId)` first.

### 3.1 updateFilter(band) and the Filter class

`updateFilter(BandAll)` updates bands 0..5. For one band, with F, G, Q = params and fs = 480000:

| FilterType | call | used by the QML |
|---|---|---|
| PEQ | `Filter::setCoef(F, fs, G, Q)` -> `setCoefPDFPQ` | yes (device type 0) |
| LShelf6DBOct | `setCoefLOWS(F, G, fs)` -> `setCoefLOWS_B` | no |
| LShelf12DBOct | `setCoefLOWS_2(F, G, fs)` -> `setCoefLOWS_2B` | yes (device type 1) |
| HShelf6DBOct | `setCoefHIGS(F, G, fs)` -> `setCoefHIGS_B` | no |
| HShelf12DBOct | `setCoefHIGS_2(F, G, fs)` -> `setCoefHIGS_2B` | yes (device type 2) |
| HPF | `setCoefHPF(F, fs)` -> `setCoefHPF(long order = 2, F, fs)` | yes (device type 3, and band 5) |
| LPF | `setCoefLPF(F, fs)` -> `setCoefLPF(long order = 2, F, fs)` | yes (device type 4) |
| FilterNone | `Filter::clear()` (all coefficients 0) | initial state |
| > 7 | qDebug "CPP setBandFilterType() : unknown filter type"; filter left as it was | |

Q is used by PEQ only. G is ignored by HPF/LPF. EqGraph.qml maps the device's band-type parameter
0,1,2,3,4 -> PEQ, LShelf12DBOct, HShelf12DBOct, HPF, LPF.

**Unused `Filter` members (no caller anywhere in the binary):** `setCoefPDFCQ`, `setCoefPEQ_C`, `setCoefLOWS_A`,
`setCoefLOWS(…, short)`, `setCoefLOWS_2A`, `setCoefLOWS_2(…, short)`, `setCoefLOWS_PM_2A/2B`, `setCoefHIGS_A`,
`setCoefHIGS(…, short)`, `setCoefHIGS_2A`, `setCoefHIGS_2(…, short)`, `setCoefHIGS_PM_2A/2B`, `setCoefHPFChev`,
`setCoefHPFIChev`, `setCoefLPFChev`, `setCoefLPFIChev`, `setCoefHPFQfct`, `setCoefLPFQfct`, `setCoefBPFQfct`,
`setCoefBPF`, `setCoefBPFChev`, `setCoefBPFIChev`, `setCoefBPF_Q`, `setCoefBEF`, `setCoefBEFChev`, `setCoefBEFIChev`,
`setCoefLowShelf_C`, `setCoefHiShelf_C`, `setCoefLowShelf_2C`, `setCoefHiShelf_2C`, `*CoefToZet`, `BpfCoefTrans`,
`BuboCoefTrans`, `cal`, `phase`, `setDelay`, `clearDelay`, `setDcfLPF/HPF`, `getCoef`, `getOCoef`. Not specified here.

Filter object: `double* delay`, `double* coef` (5 doubles per biquad: b0, b1, b2, a1, a2), a first-order section
(0x20 b0, 0x28 b1, 0x30 a1), 0x38 even part of the order, 0x40 odd remainder, 0x48 order (always 2 here, so exactly one biquad
and no first-order section).

Transfer function of a section (note the sign convention of a1, a2):

```
H(z) = (b0 + b1 z^-1 + b2 z^-2) / (1 - a1 z^-1 - a2 z^-2)
```

Coefficient formulas. Common: `t = tan(pi * F / fs)`, `g = 10^(|G| / 20)`.

**PEQ** (`setCoefPDFPQ(F, fs, G, Q)`):
```
(N, D) = (g*t/Q, t/Q)   if G >= 0      # boost: gain in the numerator
         (t/Q, g*t/Q)   if G <  0      # cut:   gain in the denominator
den = 1 + D + t^2
b0 = (1 + N + t^2)/den   b1 = -2(1 - t^2)/den   b2 = (1 - N + t^2)/den
a1 =  2(1 - t^2)/den     a2 = -(1 - D + t^2)/den
```
(G = NaN leaves the coefficients unchanged.)

**Low shelf 12 dB/oct** (`setCoefLOWS_2B(F, G, fs)`), `r = sqrt(2)*t`:
```
P0, P1, P2 = 1, r, t^2                       # plain Butterworth polynomial
S0, S1, S2 = 1, r/sqrt(g), t^2/g             # scaled polynomial
(num, den) = (P, S) if G >= 0 else (S, P)
dn = den0 + den1 + den2
b0 = (num0 + num1 + num2)/dn   b1 = -2(num0 - num2)/dn   b2 = (num0 - num1 + num2)/dn
a1 = 2(den0 - den2)/dn         a2 = -(den0 - den1 + den2)/dn
```

**High shelf 12 dB/oct** (`setCoefHIGS_2B(F, G, fs)`):
```
P0, P1, P2 = 1, r, t^2
S0, S1, S2 = 1, r*sqrt(g), g*t^2
G >= 0: num = g*P, den = S        G < 0: num = S/g, den = P
(same b/a expressions as the low shelf)
```

**HPF, order 2 Butterworth** (`setCoefHPF(2, F, fs)`), `r = sqrt(2)*t` (generally `-2 cos((n+1+2k) pi / 2n) * t` for section k of order n):
```
dn = 1 + r + t^2
b0 = 1/dn   b1 = -2/dn   b2 = 1/dn   a1 = 2(1 - t^2)/dn   a2 = -(1 - r + t^2)/dn
```

**LPF, order 2 Butterworth** (`setCoefLPF(2, F, fs)`):
```
b0 = t^2/dn   b1 = 2 t^2/dn   b2 = t^2/dn   (a1, a2 as HPF)
```

**6 dB/oct shelves** (reachable through the enum, not used by the QML): one-pole sections stored in the biquad with b2 = a2 = 0.
```
high shelf (setCoefHIGS_B):  G >= 0: dn = 1 + g*t;  b0 = g(1 + t)/dn;        b1 = -g(1 - t)/dn;        a1 = (1 - g*t)/dn
                             G <  0: dn = 1 + t;    b0 = (1 + g*t)/(g*dn);   b1 = -(1 - g*t)/(g*dn);   a1 = (1 - t)/dn
low shelf (setCoefLOWS_B):   uses the SIGNED gain  gs = 10^(G/20)  (the only variant without |G|)
                             G >= 0: dn = gs + t;   b0 = gs(1 + t)/dn;       b1 = -gs(1 - t)/dn;       a1 = (gs - t)/dn
                             G <  0: dn = 1 + t;    b0 = (1 + gs*t)/dn;      b1 = -(1 - gs*t)/dn;      a1 = (1 - t)/dn
```
(Verified: a +6 dB 6 dB/oct shelf of either kind reads +2.037 dB at F.)

**Magnitude** `Filter::power(f, fs)` -> dB:
```
w = 2*pi*f/fs ;  z1 = cos(w) - j sin(w)
H = product over sections of (b0 + b1 z1 + b2 z1^2) / (1 - a1 z1 - a2 z1^2)      (complex arithmetic)
p = |H|^2 ;  return 10*log10(p) if p > 0 else -100.0
```
A cleared filter therefore gives -100 dB, but see bandPower.

### 3.2 bandPower and generateGraphPath

```
bandPower(band, f):
   band 0..5:  0.0 if not on[band] or type[band] == FilterNone else filter[band].power(f, 480000)
   BandAll:    0.0 if not on[BandAll] else sum(bandPower(b, f) for b in 0..5)        # dB sum = cascade
   other:      0.0 (+ qDebug)

generateGraphPath(band):
   band >= 7: qDebug "CPP generateGraphPath() " / "received bandId( … ) doesn't exist"; return []
   updateFilter(band)
   for f in plotXPositions():                    # frequency under pixel column 0, 1, …, floor(canvasWidth)
       append QPointF( xAxis.map(f), yAxis.map(bandPower(band, f)) )
```

Output: `QVariantList` of `QPointF`; QML reads `plotList[i].x`, `plotList[i].y` (pixels, y down). Number of points =
floor(canvasWidth) + 1, one per pixel column, i.e. log-spaced frequencies `f_i = freqMin * (freqMax/freqMin)^(i/canvasWidth)`.
There is **no dB clamp**: y is the plain linear map and may lie outside the canvas (the Canvas clips).
If an axis is invalid the list is empty (and the QML then throws on `plotList[0]`).

How EqGraph.qml uses it: `freqMin 20, freqMax 20000, gainMin -20, gainMax 20`, canvas = item size; all six on-flags and
BandAll set true at start; band 5 fixed to HPF (its on-flag follows the `EQ_hpfOn` parameter); bands 1-4 get F, G, Q in
engineering units (`value()/scaling()`) and the mapped type. The "EQ on" parameter only changes the stroke colour.
Grid: `xScaleLines([1])` -> lines at 100, 1 k, 10 k labelled "100", "1k", "10k"; `yScaleLines(10)` -> values
-10, 0, 10, 20, 30 labelled (no sign!) "10", "0", "10", "20", "30"; the QML suppresses the labels "20" and "-20".

## 4. YQCompGraphCalc

Extends YQGraphCalc. Members: 0x58 `CompCalc2*`, 0x60 `QHash<ParamType, double>` (all four initialised to 0.0).
Constructor: X and Y both LINEAR (Y inverted).

Enum ParamType: Threshold 0, Ratio 1, Knee 2, Gain 3, ParamTypeNum 4.
Properties: `inputMin`/`inputMax` (X range), `outputMin`/`outputMax` (Y range) - same wiring as the EQ ones.

| invokable | behaviour |
|---|---|
| `xScaleLines / yScaleLines(interval, dispMinus = true, dispPlus = true, useUnitPrefix = false)` | scaleLines |
| `double canvasXFromInput(double)`, `canvasYFromOutput(double)`, `inputFromCanvasX(double)`, `outputFromCanvasY(double)` | map / remap |
| `bool setCompParam(ParamType, double)` | type < 4 (signed compare): store, true. Else qDebug "CPP setParam() " / "no paramter type ( … )", false |
| `QVariantList generateGraphPath()` | below |

```
generateGraphPath():
   xs = plotXPositions()                              # input dB under each pixel column
   c.setThreshold(p[Threshold]); c.setRatio(p[Ratio]); c.setKnee(p[Knee]); c.setGain(p[Gain])
   return [ QPointF(xAxis.map(x), yAxis.map(c.CalcCompressor(x))) for x in xs ]
```

### 4.1 CompCalc2 (the one that is used)

Fields: threshold, ratio, knee, gain (doubles, init 0). `setRatio(r)` stores `min(1, max(0, r))`; the others store as is.
"ratio" is a **slope reduction factor** k = 1 - 1/R in 0..1 (0 = no compression, 1 = limiter), not R itself.

```
CalcCompressor(x):                       # x, result in dB
   if knee == 0:
        d = x - threshold
        y = x - d*ratio if d > 0 else x
   elif knee > 0:
        d = x - threshold;  q = d / knee
        if   q < -1: y = x
        elif q <  1: y = x - 0.25 * knee * ratio * (q + 1)^2          # quadratic knee of half-width `knee` dB
        else:        y = x - d*ratio
   else (knee < 0 or NaN): return 0.0
   return y + gain
```

How CompGraph.qml drives it: axes -80..+20 dB both ways;
`setCompParam(Gain, gain.value()/gain.scaling())`, `setCompParam(Ratio, ratio.value()/ratio.maximuim())`,
`setCompParam(Threshold, threshold.value())` (raw bridge value; per parameter-model.md the comp threshold bridge value is
already dB, -60..0, display scaling 1; gain is 0..180 with display scaling 10 = 0..18 dB; ratio is an index 0..14),
Knee is never set (0 = hard knee). So the drawn slope above threshold is
`1 - ratioIndex/ratioMax`, a display approximation that is unrelated to the real ratio table.
Grid: `x/yScaleLines(20)` -> -60, -40, -20, 0, +20, +40 with labels "-60", "-40", "-20", "0", "+20", "+40"
(QML hides "+20" and "-80"). The handle "T" sits at (threshold, threshold + gain).

### 4.2 CompCalc (version 1) - dead code, no callers

Documented because it is in the binary; verified through the harness. Fields: drive (0), threshold (0), offset (0),
ratioFactor (0.6), knee (int, 1).

```
Table2Threshold(n)       = -n * 0.2
Table2ThresholdOffset(n) = n * 0.2 - 20.0
Table2Ratio(n)           = TABLE[n] for 0 <= n <= 120 else 0.0        # 121 doubles, listed in graphs.py (COMPCALC_TABLE2RATIO)
T(drive, offset)         = offset + drive                 if offset >= 0 or drive < -6.2
                           drive * (offset + drive) / -6.2 otherwise
setDrive(x):  drive  = -(int)x * 0.2;        threshold = min(0, max(-54, T))
setOffset(x): offset = (int)x * 0.2 - 20.0;  threshold = min(0, max(-54, T))
calcThreshold(): threshold = max(-54, T)
gainMakeup():  threshold = clamp(threshold, -54, 0)      (misleading name)
setRatio(x):  ratioFactor = 1 - 1/TABLE[(int)x]          (no bounds check)
setKnee(k):   knee = k
getCompCurve(x):
    o = max(-30, x - threshold) / 20
    hard = (threshold == 0) or knee not in (0, 1)
    if hard:        e = -ratioFactor*o                      if o > 0    else 0
    elif knee == 1: e = -ratioFactor*o                      if o > 0.5  else -ratioFactor*0.5*(o + 0.5)^2    if o > -0.5 else 0
    else (knee 0):  e = -ratioFactor*o                      if o > 1.3  else -ratioFactor*0.19231*(o + 1.3)^2 if o > -1.3 else 0
    return x + 20*log10(10^e)
```

### 4.3 yamaha_calcFreqResp(f, const SBiquadIIR_5Coefs* c, T) - dead code, no callers

`c = {b0, b1, b2, a1, a2}` (same sign convention as Filter), `T = 1/fs`:
```
p = 4 sin^2(pi f T)
num = (b0+b1+b2)^2 + p*( b0*b2*p - (b1*(b0+b2) + 4*b0*b2) )
den = (1-a1-a2)^2  + p*( -a2*p   + (a1*(1-a2) + 4*a2) )
return 10*log10(num/den)            (0.0 if c is null)
```

## 5. Meters

### 5.1 MeterDataID::ID (QML `YQMeterID.*`)

| value | name | MeterPool (group, index) |
|---|---|---|
| 0 | METER_DUMMY | (0, 0) |
| 1 | METER_CH1_Input | (0, 0) |
| 2 | METER_CH2_Input | (0, 1) |
| 3 | METER_CH1_CompGR | (1, 0) |
| 4 | METER_CH2_CompGR | (1, 1) |
| 5 | METER_CH1_Output | (2, 0) |
| 6 | METER_CH2_Output | (2, 1) |
| 7 | METER_Effect_L | (3, 0) |
| 8 | METER_Effect_R | (3, 1) |
| 9 | METER_MasterOut_L | (4, 0) |
| 10 | METER_MasterOut_R | (4, 1) |
| 11 | METER_CH1_Output_AG01 | (5, 0) |
| 12 | METER_Max | (no table entry) |

(table of 12 × {id, group, index} at 0x10229acf0, read by `RascalModelBridge::value(MeterDataID::ID)` without bounds check).

### 5.2 RASCAL::MeterPool

Singleton holding `std::map<uint32 key, uint8 value>`, key = `(group << 16) | index`. Group sizes (table 0x102b8aa20):
`[2, 2, 2, 2, 2, 1]`. `initialize()` creates every entry with value 0.
`setMeterData(group, index, value)` / `meterData(group, index, &out)` return 0, or 0x80000000 if group > 5,
index >= size, or (get only) the entry does not exist; on error `out` is untouched.
`resetMeterData()` (called on disconnect): group 1 (gain reduction) entries := 126, all others := 0.

### 5.3 YQMeterDataAccessor (QML type)

Property `meterDataID` (MeterDataID::ID, READ/WRITE; changing it emits `notifyMeterDataIDChanged()`; there is **no value-changed
signal** - the UI polls). Invokables, all returning `QVariant(int)`:

| method | result |
|---|---|
| `value()` | the raw MeterPool byte for the id (0 on any error) |
| `initial()` | 0 |
| `minimum()` | 48 for ids 3, 4 (CompGR); 36 otherwise |
| `maximuim()` (sic) | 108 for ids 3, 4; 127 otherwise |
| `step()` | 1 |

### 5.4 Value scale

The byte stored in MeterPool is produced by `SyncThread::onRxMeterAndStatus` (protocol-wire.md §4.3): 0..126,
**1 dB per step, 126 = 0 dBFS**, i.e. `v = 126 + round(dBFS)` clamped to 0..126 (0 = silence / <= -126 dB). The QML has no
dB conversion of its own; it only uses these positions:

* Level meter (AGLevelMeter.qml), polled every 50 ms by a Timer in LayoutView.qml, repaint only when the value changed:
  `fill = 0 if v <= 36 else (v - 36) / (127 - 36)` (fraction of the bar length, bottom-up in portrait, left-to-right in
  landscape). So the bar spans -90 dBFS .. +1 dB and full scale (126) is 90/91 of the length. Peak lamp: lit (#d05848) while
  `v >= 127 - 3 = 124` (>= -2 dBFS), no hold. Gradient stops along the bar diagonal: 0.0 rgb(208,88,72)/256,
  0.1 (239,235,94), 0.5 (156,213,70), 1.0 (113,191,57) (components divided by 256 in the QML), top = stop 0.
* Gain-reduction meter (AGGRMeter.qml), ids 3/4: the device byte is first converted by the coordinator's gain-reduction rule
  (126 = no reduction / comp off). `if v <= 48 or v >= 108: nothing shown; else the amber (#efb254) bar is visible from the
  top down to (1 - (v - 48)/60) of the height` (the part below is painted with the background colour). Lower v = more
  reduction = longer bar. The QML itself comments that 108 is arbitrary. The dB meaning of the 48..108 window is not
  defined in the app **[U]** (by the 1 dB/step scale, v = 126 - n would be n dB below the reference).
* Sound-test input meter (simple mode, SoundTestInputMeter.qml): thresholds 0x55 = 85 ("-41 dB", upper end of "Low"),
  0x78 = 120 ("-6 dB", upper end of "Good"), 0x7f = 127 (peak, "Loud"); consistent with v = 126 + dB.

## 6. ImageProvider / CacheImage [S]

Not a graph helper: it pre-renders the 24 "sound test" help illustrations. Registered with the QML engine under the id
`cacheprovider`, so QML uses `image://cacheprovider/<name>` (SoundTestMain.qml).

* `CacheImage(name, path)`: `{QString name; QImage image}`. Renders the SVG at `path` with `QSvgRenderer` into a
  **1024 x 1024 `QImage::Format_ARGB32`** image pre-filled with `Qt::transparent` (the SVG is stretched to the full square).
* `ImageProvider()`: `QQuickImageProvider(Image)` with a `QList<CacheImage>`; the constructor starts a background task
  (QFuture/QRunnable, function at 0x10000fad0) that builds the 24 entries, so the first screens do not wait for SVG rendering.
* `requestImage(id, QSize* size, const QSize& requestedSize)`: linear search for `name == id`; returns a copy of the cached
  1024 x 1024 image, or a null `QImage` if there is no such name. `size` is not written and `requestedSize` is ignored
  (scaling is left to the QML `Image`).

| names | resource |
|---|---|
| `AG01_1` .. `AG01_4` | `:/image/SoundTest_01_1.svg` .. `_4.svg` |
| `AG03_1` .. `AG03_5` | `:/image/SoundTest_03_1.svg` .. `_5.svg` |
| `AG06_1` .. `AG06_5` | `:/image/SoundTest_06_1.svg` .. `_5.svg` |
| `AG03MK2_1` .. `AG03MK2_5` | `:/image/SoundTest_03mk2_1.svg` .. `_5.svg` |
| `AG06MK2_1` .. `AG06MK2_5` | `:/image/SoundTest_06mk2_1.svg` .. `_5.svg` |

A rebuild can simply load the SVGs directly; the cache is a start-up optimisation only.

## 7. Worked examples (outputs of the original code)

* PEQ F = 1000, G = +6, Q = 1, fs = 480000: coefs b0..a2 = 1.0064714363528591, -1.9868252854194832, 0.98052407979292944,
  1.9868252854194832, -0.98699551614578851; power(100 / 1000 / 10000 Hz) = 0.12882732355692061 / 6.0000000000000844 / 0.1284686517727513 dB.
* LShelf12 F = 100, G = +6: power(10 / 100 / 1000) = 5.9987056576829865 / 2.0370720198542855 / 0.00032516592896685920 dB
  (the shelf frequency is the half-gain-in-power point: 2.04 dB for a 6 dB shelf).
* HPF F = 80: power(20 / 80 / 1000) = -24.099332713401758 / -3.0102999568394981 / -0.00017787328654719970 dB.
* Axis LOG 20..20000 over 300 px: map(20, 100, 1000, 20000) = 0, 69.897000433601875, 169.89700043360187, 300; map(0) = -inf; map(-1) = 0 (+ debug line).
* Axis LINEAR inverted -20..20 over 150 px: map(-20, 0, 20, 5) = 150, 75, 0, 56.25; sliceAxisRange(10) = [-10, 0, 10, 20, 30].
* Axis LOG 20..20000 over 10 px, sliceAxisRangeInCanvas(1): 11 values 20.000000000000004, 39.905246299377602, ..., 20000.000000000004.
* EQ graph 20..20000 Hz, -20..20 dB, canvas 8 x 100, band 1 = PEQ 1 kHz +6 dB Q 1, on: generateGraphPath(Band1) =
  (0, 49.987056279879987) (1, 49.927278158535842) (2, 49.593144747527198) (3, 47.778512797087188) (4, 39.756085913576996)
  (5, 38.978126403919795) (6, 47.541783305195707) (7, 49.549011876805935) (8, 49.92010100701858).
* `yScaleLines(10)` on that graph (JSON): `[{"label":"10","pos":75},{"label":"0","pos":50},{"label":"10","pos":25},{"label":"20","pos":0},{"label":"30","pos":-25}]`.
* CompCalc2 thr -20, ratio 0.5, knee 0, gain 3: f(-40, -20, -10, 0) = -37, -17, -12, -7. Comp graph -80..20 on 10 x 100 px with
  these values: path = (0,97) (1,87) (2,77) (3,67) (4,57) (5,47) (6,37) (7,32) (8,27) (9,22) (10,17);
  `xScaleLines(20)`: labels "-60","-40","-20","0","+20","+40" at pos 2, 4, 6, 8, 10, 12.
* makeLabel: (1000, prefix) "1k"; (1500, prefix) "1k"; (0.00025, +/-, prefix) "+250u"; (1234567.5, no prefix) "1.23457e+06"; (-20, minus) "-20".
* CompCalc (dead): setDrive(50), setOffset(10), setRatio(20), knee 1 -> drive -10, offset -18, threshold -28, ratioFactor 0.5;
  getCompCurve(-40, -20, -10, 0) = -40, -24.05, -19, -14.

## 8. Verification

`python3 -I reference/test_graphs.py` -> **2097 / 2097 cases pass**. All expected values in `reference/vectors/graphs.json`
were produced by calling the original functions inside the x86_64 binary (no Qt application object, no device):

| kind | cases | what was called in the original |
|---|---|---|
| filter | 328 | `Filter::setCoef / setCoefLOWS / LOWS_2 / HIGS / HIGS_2 / setCoefHPF / setCoefLPF / clear`, `Filter::power` (8 types, fs 480k/96k/48k/44.1k) |
| calcfr | 42 | `yamaha_calcFreqResp` |
| axis | 328 | `GraphAxisMap` ctor, update* (3 call orders, all error returns and flags), map, remap, hasInvalidMapSetting, updateMapCoef, sliceAxisRange, sliceAxisRangeInCanvas, logSliceAxisRange |
| label | 1026 | `YQGraphCalc::makeLabel` |
| comp2 | 128 | `CompCalc2` setters + `CalcCompressor` |
| comp1 / comp1tab | 156 / 1 | `CompCalc` setters, getCompCurve, calcThreshold, gainMakeup, Table2* for n = -2..125 |
| eq_session | 44 | real `YQEQGraphCalc` objects: property setters, setBandOnOff/FilterType/FilterParam (incl. error returns), generateGraphPath, bandPower, the four conversions, x/yScaleLines (int, double and an unsupported QVariant type) |
| cg_session | 42 | real `YQCompGraphCalc` objects: same, with setCompParam |
| meter_accessor / meter_pool | 1 / 1 | `YQMeterDataAccessor::minimum/maximuim/step/initial` for ids 0..12; `MeterPool::initialize/set/get/reset` for all groups incl. out-of-range |

Tolerances: relative 1e-9 (`|a-b| <= 1e-9 * max(1, |a|, |b|)`) for coefficients, axis maps, ticks, compressor curves; **1e-7** for EQ
magnitudes in dB and the pixel y derived from them (worst observed 1.5e-8: at fs = 480 kHz the evaluation of H cancels about seven
digits at low frequencies, so the last digits depend on operation order). Labels, integers, list lengths, nan/inf: exact.
An earlier run failed 18 cases: 17 on the 1e-9 limit for EQ dB (hence the separate tolerance) and 1 label tie (fixed by the
Qt half-up rounding rule above).

Not executed, read from the disassembly / QML only:

* [S] `scaleLines` with a JS array (QJSValue -> digit list): needs a QML engine. The digit filter (ints 1..9) is from the
  disassembly; `logSliceAxisRange` itself is verified.
* [S] qDebug message texts; moc tables (names, default-argument clones, property wiring); `graphScaleChanged` emission.
* [S] `YQMeterDataAccessor::value()` -> `RascalModelBridge::value(MeterDataID)` and the id -> (group, index) table (needs the bridge singleton).
* [S] ImageProvider / CacheImage (section 6).
* [S] QML-side meter drawing rules (read from the .qml sources, which are plain text).
* Not tested on purpose because the original never returns: `sliceAxisRange(step <= 0)` and `sliceAxisRangeInCanvas(step < 1)`
  (the loop variable stops advancing). A rebuild should reject these.

## 9. Open questions

* [U] Why 480000.0 for the graph sample rate: the value is certain, the stated reason (avoid warping) is an inference. The
  device's real EQ coefficients are another teammate's part (eq/hpf); the graph does not use them.
* [U] The physical meaning (dB) of the gain-reduction window 48..108 and of the level-meter floor 36.
* [U] The drawn compressor slope `1 - ratioIndex/14` is a display approximation; it does not use the device's ratio table
  (dsp-comp-levels.md). Index 14 draws a flat (limiter) line, index 0 a straight 1:1 line.
* [U] `bandIdsChanged` has no emitter in the code read; `canvasWidth`/`canvasHeight` read back as 0 (member never written) -
  looks like an original bug, harmless because the QML only writes them.
