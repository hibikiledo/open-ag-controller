#!/usr/bin/env python3
"""Reference implementation of the AG Controller (v1.0.2) parametric-EQ / high-pass
filter coefficient path ("dd_1iirdgn" biquad designer + SyncThread glue).

Python 3, standard library only.  See spec/parts/dsp-eq-hpf.md for the prose specification.

Layers (lowest first)
  design_biquad()       filter type + fs/freq/Q/gain  -> 5 real coefficients (b0, b1, b2, a1, a2)
  compensate_16bit()    16-bit rounding + DC-gain compensation of one coefficient
  iir_design_words()    == original dd_1iirdgn(): returns (status, 10 DSP words)
  snap()/validate()     snapping of freq/Q/gain to the device grids + gain limit table
  eq_band_message()     one channel-EQ band or the HPF -> DSP words + payload bytes
  switch_message()      HPF / COMP / EQ on-off cross-fade pair -> payload bytes

Sign convention of the coefficients: the DSP computes
      y[n] = b0*x[n] + b1*x[n-1] + b2*x[n-2] + a1*y[n-1] + a2*y[n-2]
i.e. a1/a2 are already negated with respect to the textbook denominator 1 + A1 z^-1 + A2 z^-2.
"""
import json
import math
import os
import struct

# --------------------------------------------------------------------------------------------
# Constants
# --------------------------------------------------------------------------------------------
FS = 48000                      # the sync path always forces 48 kHz
SCALE = 0.5                     # coefficient pre-scale: fixed point value 1.0 == 0x4000 (Q1.14 / Q1.26)
FLT_MIN = 2.0 ** -126           # smallest accepted Q (1.17549435e-38)
SQRT_HALF = 0.70710678118654757  # 0x3FE6A09E667F3BCC, Q forced for LPF/HPF/shelving types

# filter type codes (DD_1IIRDGN_ARG_FT)
FT_1ST_THROUGH, FT_1ST_LPF, FT_1ST_HPF, FT_1ST_LSH, FT_1ST_HSH = 0, 1, 2, 3, 4
FT_2ND_THROUGH, FT_2ND_LPF, FT_2ND_HPF, FT_2ND_BPF, FT_2ND_BEF = 10, 11, 12, 13, 14
FT_2ND_PEAK, FT_2ND_LSH, FT_2ND_HSH = 15, 16, 17
FILTER_TYPE_NAMES = {
    0: "1st order through", 1: "1st order low pass", 2: "1st order high pass",
    3: "1st order low shelving", 4: "1st order high shelving",
    10: "2nd order through", 11: "2nd order low pass", 12: "2nd order high pass",
    13: "2nd order band pass", 14: "2nd order band eliminate", 15: "2nd order peak/dip",
    16: "2nd order low shelving", 17: "2nd order high shelving",
}
MODE_16BIT, MODE_28BIT = 0, 1   # "MDSP 16bit" / "MDSP 28bit"

# EQn.<band>.Type parameter value (0..4) -> filter type code   (table at 0x102B8B5A0)
EQ_TYPE_PARAM_TO_FT = (FT_2ND_PEAK, FT_2ND_LSH, FT_2ND_HSH, FT_2ND_HPF, FT_2ND_LPF)

# 121 frequencies (Hz), 41 Q values, 73 gains (dB) the device accepts (snap grids)
FREQ_TABLE = (
    20, 21.2, 22.4, 23.6, 25, 26.5, 28, 30, 31.5, 33.5, 35.5, 37.5, 40, 42.5, 45, 47.5, 50, 53, 56, 60,
    63, 67, 71, 75, 80, 85, 90, 95, 100, 106, 112, 118, 125, 132, 140, 150, 160, 170, 180, 190,
    200, 212, 224, 236, 250, 265, 280, 300, 315, 335, 355, 375, 400, 425, 450, 475, 500, 530, 560, 600,
    630, 670, 710, 750, 800, 850, 900, 950, 1000, 1060, 1120, 1180, 1250, 1320, 1400, 1500, 1600, 1700, 1800, 1900,
    2000, 2120, 2240, 2360, 2500, 2650, 2800, 3000, 3150, 3350, 3550, 3750, 4000, 4250, 4500, 4750, 5000, 5300, 5600, 6000,
    6300, 6700, 7100, 7500, 8000, 8500, 9000, 9500, 10000, 10600, 11200, 11800, 12500, 13200, 14000, 15000, 16000, 17000, 18000, 19000,
    20000)
Q_TABLE = (
    0.1, 0.11, 0.12, 0.14, 0.16, 0.18, 0.2, 0.22, 0.25, 0.28, 0.32, 0.35, 0.4, 0.45, 0.5, 0.56, 0.63, 0.7, 0.8, 0.9,
    1, 1.1, 1.2, 1.4, 1.6, 1.8, 2, 2.2, 2.5, 2.8, 3.2, 3.5, 4, 4.5, 5, 5.6, 6.3, 7, 8, 9, 10)
GAIN_TABLE = tuple(-18.0 + 0.5 * i for i in range(73))
FREQ_TABLE = tuple(float(x) for x in FREQ_TABLE)
Q_TABLE = tuple(float(x) for x in Q_TABLE)

# Per channel strip: 4 EQ bands + HPF.  (name, DSP address ch1, DSP address ch2, coefficient mode,
# initial filter type, initial Q)  -- g_psIirInitialParamTbl + address table at 0x102B8B570
BANDS = (
    ("Low",     75, 102, MODE_28BIT, FT_2ND_LSH,  0.7),
    ("MidLow",  85, 112, MODE_16BIT, FT_2ND_PEAK, 0.7),
    ("MidHigh", 90, 117, MODE_16BIT, FT_2ND_PEAK, 0.7),
    ("High",    95, 122, MODE_16BIT, FT_2ND_HSH,  0.7),
    ("HPF",     21,  33, MODE_28BIT, FT_2ND_HPF,  0.7071),
)
BAND_LOW, BAND_MIDLOW, BAND_MIDHIGH, BAND_HIGH, BAND_HPF = range(5)

# On/off switches sent by syncCompEQParams: (parameter id, DSP address, name)   (table at 0x102B8B5C0)
SWITCHES = (
    (3, 31, "HPF1.On"), (5, 57, "Comp1.On"), (11, 100, "EQ1.On"),
    (30, 43, "HPF2.On"), (32, 72, "Comp2.On"), (38, 127, "EQ2.On"),
)
SWITCH_UNITY = 0x4000           # Switch_GetDspValue(true)

CMD_DSP_WRITE = 0x1000          # first argument of MIDI_Send_Rascal_SysEx_Msg_Sync_s for all messages here
PARAMS_PER_CHANNEL = 27         # parameter id of channel 2 = id of channel 1 + 27

_HERE = os.path.dirname(os.path.abspath(__file__))
_gain_limit_cache = None


def _gain_limit():
    global _gain_limit_cache
    if _gain_limit_cache is None:
        with open(os.path.join(_HERE, "data", "eq_gain_limit.json")) as f:
            _gain_limit_cache = json.load(f)["types"]
    return _gain_limit_cache


def gain_index_limits(ftype, mode, q_index, freq_index):
    """(min, max) allowed index into GAIN_TABLE for a filter type 11..17."""
    t = _gain_limit()[str(ftype)][str(mode)]
    return 0, t["rows"][t["q_row"][q_index]][freq_index]


# --------------------------------------------------------------------------------------------
# Filter design
# --------------------------------------------------------------------------------------------
def _pow10(x):
    return math.pow(10.0, x)


def design_biquad(ftype, fs, freq, q, gain_db):
    """Real-valued coefficients [b0, b1, b2, a1, a2] or None when Q is rejected (Q < FLT_MIN).

    Bilinear-transform designs with pre-warping T = tan(pi*f/fs).  The order of the floating point
    operations follows the original so that results agree to the last bit wherever libm agrees.
    """
    t = math.tan(freq * 6.283185307179586 * (1.0 / float(fs)) * 0.5)
    t2 = t * t
    a = _pow10(abs(gain_db) * 0.05)          # amplitude of |gain|, used by shelving/peaking
    boost = gain_db >= 0.0
    c = [0.0, 0.0, 0.0, 0.0, 0.0]

    if ftype in (FT_1ST_THROUGH, FT_2ND_THROUGH):
        c[0] = 1.0
        return c
    if ftype == FT_1ST_LPF:
        d = t + 1.0
        g = _pow10(gain_db / 20.0)
        c[0] = g * t / d
        c[1] = c[0]
        c[3] = (1.0 - t) / d
        return c
    if ftype == FT_1ST_HPF:
        d = t + 1.0
        g = _pow10(gain_db / 20.0)
        c[0] = g / d
        c[1] = -c[0]
        c[3] = (1.0 - t) / d
        return c
    if ftype == FT_1ST_LSH:
        if boost:
            ta = t / a
            d = ta + 1.0
            c[0] = (t + 1.0) / d
            c[1] = -(1.0 - t) / d
            c[3] = (1.0 - ta) / d
        else:
            d = t + 1.0
            ta = t / a
            c[0] = (ta + 1.0) / d
            c[1] = -(1.0 - ta) / d
            c[3] = (1.0 - t) / d
        return c
    if ftype == FT_1ST_HSH:
        ia = 1.0 / a
        if boost:
            d = t + ia
            c[0] = (t + 1.0) / d
            c[1] = -(1.0 - t) / d
            c[3] = (ia - t) / d
        else:
            d = t + 1.0
            c[0] = (t + ia) / d
            c[1] = -(ia - t) / d
            c[3] = (1.0 - t) / d
        return c

    # every remaining type (5..9 and 11..17) checks Q
    if FLT_MIN > q:
        return None
    if ftype not in (11, 12, 13, 14, 15, 16, 17):
        return c                                  # types 5..9: all-zero coefficients

    tq = t / q
    d0 = (tq + 1.0) + t2                          # 1 + T/Q + T^2
    a2_plain = -((1.0 - tq) + t2)                 # numerator of a2 for the "plain" denominator
    if ftype == FT_2ND_LPF:
        g = _pow10(gain_db / 20.0)
        c[0] = g * t2 / d0
        c[1] = c[0] + c[0]
        c[2] = c[0]
        c[3] = 2.0 * (1.0 - t2) / d0
        c[4] = a2_plain / d0
    elif ftype == FT_2ND_HPF:
        g = _pow10(gain_db / 20.0)
        c[0] = g / d0
        c[1] = -2.0 * c[0]
        c[2] = c[0]
        c[3] = 2.0 * (1.0 - t2) / d0
        c[4] = a2_plain / d0
    elif ftype == FT_2ND_BPF:
        c[0] = t / (q * d0)
        c[1] = 0.0
        c[2] = -c[0]
        c[3] = 2.0 * (1.0 - t2) / d0
        c[4] = a2_plain / d0
    elif ftype == FT_2ND_BEF:
        c[0] = (t2 + 1.0) / d0
        c[3] = 2.0 * (1.0 - t2) / d0
        c[1] = -c[3]
        c[2] = c[0]
        c[4] = a2_plain / d0
    elif ftype == FT_2ND_PEAK:
        atq = a * t / q
        if boost:
            d = d0
            c[0] = ((atq + 1.0) + t2) / d
            c[1] = -2.0 * (1.0 - t2) / d
            c[2] = ((1.0 - atq) + t2) / d
            c[3] = -c[1]
            c[4] = a2_plain / d
        else:
            d = (atq + 1.0) + t2
            c[0] = d0 / d
            c[1] = -2.0 * (1.0 - t2) / d
            c[2] = ((1.0 - tq) + t2) / d
            c[3] = -c[1]
            c[4] = -((1.0 - atq) + t2) / d
    elif ftype == FT_2ND_LSH:
        tsq = t / (math.sqrt(a) * q)
        t2a = t2 / a
        if boost:
            d = (tsq + 1.0) + t2a
            c[0] = d0 / d
            c[1] = -2.0 * (1.0 - t2) / d
            c[2] = (t2 + (1.0 - tq)) / d
            c[3] = 2.0 * (1.0 - t2a) / d
            c[4] = -((1.0 - tsq) + t2a) / d
        else:
            d = d0
            c[0] = ((tsq + 1.0) + t2a) / d
            c[1] = -2.0 * (1.0 - t2a) / d
            c[2] = (t2a + (1.0 - tsq)) / d
            c[3] = 2.0 * (1.0 - t2) / d
            c[4] = a2_plain / d
    elif ftype == FT_2ND_HSH:
        ia = 1.0 / a
        tsq = t / (math.sqrt(a) * q)
        if boost:
            d = (ia + tsq) + t2
            c[0] = d0 / d
            c[1] = -2.0 * (1.0 - t2) / d
            c[2] = (t2 + (1.0 - tq)) / d
            c[3] = 2.0 * (ia - t2) / d
            c[4] = -((ia - tsq) + t2) / d
        else:
            d = d0
            c[0] = ((ia + tsq) + t2) / d
            c[1] = -2.0 * (ia - t2) / d
            c[2] = (t2 + (ia - tsq)) / d
            c[3] = 2.0 * (1.0 - t2) / d
            c[4] = a2_plain / d
    return c


# --------------------------------------------------------------------------------------------
# Quantisation
# --------------------------------------------------------------------------------------------
_P15 = 32768.0
_P27 = 134217728.0


def _to_int32(v):
    """cvttsd2si / cvttpd2dq semantics: out-of-range (or NaN) gives INT_MIN."""
    if v != v or v >= 2147483648.0 or v < -2147483648.0:
        return -2147483648
    return int(v)


def _round16(c, scale):
    """Round-to-nearest onto the 16-bit grid, returned as a real value again."""
    return float(_to_int32(math.floor(c * _P15 * scale + 0.5))) / _P15 / scale


def _bad16(v):
    # NB: the original compares the *de-scaled* value against +/-32768 (not +/-1/scale).
    return v >= _P15 or v < -_P15


_COMP_SUM_ONE_B1 = (4, 11, 14, 15, 17)   # adjust b1 so that b0+b1+b2+a1+a2 -> 1  (unity gain at DC)
_COMP_ROUND_ONLY = (0, 3, 10, 16)        # rounding only
_COMP_SUM_ZERO_B1 = (2, 12, 13)          # adjust b1 so that b0+b1+b2 -> 0          (zero gain at DC)
_COMP_SUM_ONE_A1 = (1,)                  # adjust a1 so that b0+b1+a1 -> 1


def compensate_16bit(ftype, coefs, scale=SCALE):
    """Cdd_1iirdgn::CompFilter.  Returns (code, new_coefs); code 3 = one coefficient was adjusted,
    0 = nothing adjusted, other non-zero = range error (2 per offending coefficient)."""
    second = ftype >= 10
    if ftype not in _COMP_SUM_ONE_B1 + _COMP_ROUND_ONLY + _COMP_SUM_ZERO_B1 + _COMP_SUM_ONE_A1:
        return 0, [1.0, 0.0, 0.0, 0.0, 0.0]
    q = [0.0] * 5
    used = (0, 1, 2, 3, 4) if second else (0, 1, 3)
    err = 0
    for i in used:
        q[i] = _round16(coefs[i], scale)
        if _bad16(q[i]):
            err += 2
    if ftype in _COMP_ROUND_ONLY or err:
        return err, q

    if ftype in _COMP_SUM_ONE_A1:
        base, idx, target = q[0] + q[1], 3, 1.0
    elif ftype in _COMP_SUM_ONE_B1:
        base = q[0] + q[3]
        if second:
            base = base + (q[2] + q[4])
        idx, target = 1, 1.0
    else:
        base = (q[0] + q[2]) if second else q[0]
        idx, target = 1, 0.0

    orig = q[idx]
    best = orig
    best_sum = orig + base
    n = _to_int32(math.floor(_P15 * orig * scale))
    for k in range(1, 10):
        for cand_n in (n + k, n - k):
            cand = float(cand_n) / _P15 / scale
            if _bad16(cand):
                continue
            s = base + cand
            if abs(best_sum - target) > abs(s - target):
                best_sum, best = s, cand
    if best != orig:
        q[idx] = best
        return 3, q
    return 0, q


def _word16(c, scale):
    """Cdd_1iirdgn::OutHex16b -> (word, error)."""
    if c == 0.0:
        return 0, 0
    v = math.floor(c * scale * _P15)
    if v >= _P15 or v < -_P15:
        return 0xFFFF, 2
    return int(v) & 0xFFFF, 0


def _words28(c, scale):
    """Cdd_1iirdgn::OutHex28b -> (hi word, lo word, error).  28-bit two's complement, split 16 + 12."""
    if c == 0.0:
        return 0, 0, 0
    v = math.floor(c * scale * _P27 + 0.5)
    if v >= _P27 or v < -_P27:
        return 0xFFFF, 0xFFFF, 2
    iv = int(v) & 0xFFFFFFFF
    return (iv >> 12) & 0xFFFF, iv & 0xFFF, 0


def iir_design_words(ftype, mode, fs, freq, q, gain_db, scale=SCALE):
    """Equivalent of the original dd_1iirdgn(ARG*, DSP_PARAM*).

    Returns (status, words) where words is the 10-entry uint16 image of DD_1IIRDGN_DSP_PARAM:
      mode 0 (16 bit): words[0,2,4,6,8] = b0,b1,b2,a1,a2 ; odd entries are 0
      mode 1 (28 bit): words[2i] = bits 27..12, words[2i+1] = bits 11..0 of coefficient i
    status 0 = ok, -2 = freq above fs/2 (words untouched -> None), -1 = Q rejected or coefficient overflow.
    """
    if freq > float(int(fs / 2) if fs >= 0 else -int(-fs / 2)):
        return -2, None
    c = design_biquad(ftype, fs, freq, q, gain_db)
    if c is None:
        return -1, None
    if mode == 0:
        _, c = compensate_16bit(ftype, c, scale)
    words = [0] * 10
    err = 0
    idxs = (0, 1, 2, 3, 4) if ftype >= 10 else (0, 1, 3)
    for i in idxs:
        if mode == 0:
            w, e = _word16(c[i], scale)
            words[2 * i] = w
        else:
            hi, lo, e = _words28(c[i], scale)
            words[2 * i], words[2 * i + 1] = hi, lo
        err += e
    return (-1 if err else 0), words


# --------------------------------------------------------------------------------------------
# Parameter snapping / validation (SyncThread helper at 0x1000771a0)
# --------------------------------------------------------------------------------------------
def snap(value, table):
    """RascalConv::SearchValue: nearest table entry (ties go to the higher entry).  -> (value, index)"""
    n = len(table)
    if table[0] >= value:
        return table[0], 0
    for i in range(1, n):
        if table[i] >= value:
            if table[i] == value:
                return value, i
            lo, hi = table[i - 1], table[i]
            return (lo, i - 1) if (value - lo) < (hi - value) else (hi, i)
    return table[n - 1], n - 1


def validate(ftype, mode, freq, q, gain_db):
    """Snap freq/Q/gain to the grids and clamp the gain with the limit table.
    Returns (ftype, mode, freq, q, gain_db)."""
    if not 10 <= ftype <= 17:
        ftype = FT_2ND_THROUGH
    if not 0 <= mode <= 1:
        mode = 1
    freq, fi = snap(freq, FREQ_TABLE)
    q, qi = snap(q, Q_TABLE)
    gain_db, gi = snap(gain_db, GAIN_TABLE)
    if ftype >= 11:
        lo, hi = gain_index_limits(ftype, mode, qi, fi)
        if gi < lo:
            gi = lo
        elif gi > hi:
            gi = hi
        gain_db = GAIN_TABLE[gi]
    return ftype, mode, freq, q, gain_db


# --------------------------------------------------------------------------------------------
# Messages
# --------------------------------------------------------------------------------------------
def words_to_payload(address, words):
    """[address, count-1, words...] as little-endian uint16 -> bytes handed to the SysEx layer."""
    return struct.pack("<%dH" % (len(words) + 2), address, len(words) - 1, *words)


def _milli(v):
    """Engineering value -> integer the parameter DB holds (value * 1000)."""
    return int(round(v * 1000.0))


def eq_band_design(band, type_param=None, freq=1000.0, gain_db=0.0, q=0.7):
    """Engineering parameters of one band -> (status, effective parameter dict, DSP words or None).

    band        0..3 = Low, MidLow, MidHigh, High ; 4 = HPF (only `freq` is used for the HPF)
    type_param  EQn.<band>.Type value 0..4 (peak, low shelf, high shelf, high pass, low pass)
    status      0 ok / -1, -2 = dd_1iirdgn failure (the app then sends nothing for this band)
    """
    _name, _a1, _a2, mode, ftype, q0 = BANDS[band]
    f = float(_milli(freq)) * 0.001
    if band == BAND_HPF:
        qv, g = q0, 0.0
    else:
        g = float(_milli(gain_db)) * 0.001
        qv = float(_milli(q)) * 0.001
        if type_param is not None:
            ftype = EQ_TYPE_PARAM_TO_FT[(_milli(type_param) + 500) // 1000]
    ftype, mode, f, qv, g = validate(ftype, mode, f, qv, g)
    q_eff, g_eff = qv, g
    if ftype >= 11 and ftype not in (13, 14, 15):
        q_eff = SQRT_HALF
        if ftype not in (16, 17):
            g_eff = 0.0
    status, words = iir_design_words(ftype, mode, FS, f, q_eff, g_eff, SCALE)
    info = {"ftype": ftype, "mode": mode, "freq": f, "q": q_eff, "gain": g_eff,
            "snapped_q": qv, "snapped_gain": g}
    if status != 0:
        return status, info, None
    out = words if mode == 1 else words[0::2]
    return 0, info, out


def eq_band_message(channel, band, type_param=None, freq=1000.0, gain_db=0.0, q=0.7):
    """-> (address, words, payload bytes) for channel 0/1, or None if the design failed."""
    status, _info, words = eq_band_design(band, type_param, freq, gain_db, q)
    if status != 0:
        return None
    address = BANDS[band][1 + channel]
    return address, words, words_to_payload(address, words)


def switch_message(switch_index, on):
    """HPF/COMP/EQ on-off (index into SWITCHES) -> (address, words, payload bytes).
    words = [bypass gain, effect gain]: exactly one of them is 0x4000."""
    _pid, address, _name = SWITCHES[switch_index]
    words = [0 if on else SWITCH_UNITY, SWITCH_UNITY if on else 0]
    return address, words, words_to_payload(address, words)


def eq_param_ids(channel, band):
    """Parameter-DB ids read for a band: dict(type=, freq=, gain=, q=) (HPF: freq only)."""
    base = PARAMS_PER_CHANNEL * channel
    if band == BAND_HPF:
        return {"freq": base + 4}
    return {"type": base + 12 + 4 * band, "freq": base + 13 + 4 * band,
            "gain": base + 14 + 4 * band, "q": base + 15 + 4 * band}


if __name__ == "__main__":
    for args in ((0, 0, 0, 106, -4, 4), (0, 4, None, 125, 0, 0), (1, 1, 0, 1000, 3, 0.7)):
        adr, w, p = eq_band_message(*args)
        print(args, adr, " ".join("%04X" % x for x in w), p.hex())


# --------------------------------------------------------------------------------------------
# UI-side limiting (normalizeEQQ / normalizeEQGain / normalizeEQFrequency /
# normalizeEQParametersFromFilterType + eqLimit_*).  Used by RascalModelBridge when the user edits
# an EQ parameter, i.e. BEFORE the value reaches the parameter DB.  Finer grids than the sync side:
# 1025 log-spaced frequencies, 361 gains (0.1 dB), 41 Q values.
# `ft` below is the EQ Type parameter value 0..4 (enFILTERTYPE).
# --------------------------------------------------------------------------------------------
UI_FREQ_K = struct.unpack("<d", struct.pack("<Q", 0x406287A7636F435F))[0]   # ~ 1024/ln(1000)
_ui_cache = None
_UI_GAIN_ROW = 1025 * 4          # per Q index: 1025 x (int16 lo, int16 hi) gain indices
_UI_GAIN_TBL = 41 * _UI_GAIN_ROW
_UI_Q_ROW = 361 * 2              # per freq index: 361 x (int8 lo, int8 hi) Q indices
_UI_Q_TBL = 1025 * _UI_Q_ROW
# initial (freq, Q, gain) per band, used as fall-back values
BAND_DEFAULTS = ((125.0, 0.7, 0.0), (1000.0, 0.7, 0.0), (4000.0, 0.7, 0.0), (10000.0, 0.7, 0.0),
                 (1000.0, 0.7071, 0.0))


def _ui():
    global _ui_cache
    if _ui_cache is None:
        import zlib
        with open(os.path.join(_HERE, "data", "eq_ui_limit.bin.zlib"), "rb") as f:
            blob = zlib.decompress(f.read())
        with open(os.path.join(_HERE, "data", "eq_ui_freq_grid.json")) as f:
            grid = json.load(f)
        _ui_cache = (blob, grid)
    return _ui_cache


def _ui_slot(ft, band):
    """table slot 0..9 = coef_mode(band)*5 + ft (ft outside 1..4 counts as 0)"""
    return BANDS[band][3] * 5 + (ft if 1 <= ft <= 4 else 0)


def ui_freq_index(f):
    if f >= 20000.0:
        return 1024
    if f <= 20.0:
        return 0
    return int(math.log(f * 0.05) * UI_FREQ_K + 0.5)


def ui_gain_index(g):
    if g >= 18.0:
        return 360
    if g <= -18.0:
        return 0
    return int((g + 18.0) * 10.0 + 0.5)


def ui_q_index(q):
    """eqLimit_GetQIndex"""
    if q >= 10.0:
        return 40
    if q <= 0.01:
        return 0
    i = 0
    while q >= Q_TABLE[i + 1]:
        i += 1
    return i if (q - Q_TABLE[i]) < (Q_TABLE[i + 1] - Q_TABLE[i]) * 0.5 else i + 1


def _ui_gain_range(slot, qi, fi):
    blob = _ui()[0]
    return struct.unpack_from("<hh", blob, slot * _UI_GAIN_TBL + qi * _UI_GAIN_ROW + fi * 4)


def _ui_q_range(slot, fi, gi):
    blob = _ui()[0]
    return struct.unpack_from("<bb", blob, 10 * _UI_GAIN_TBL + slot * _UI_Q_TBL + fi * _UI_Q_ROW + gi * 2)


def normalize_eq_q(freq, gain, q, ft, band):
    """-> (ok, q).  Non-peak types first reset Q to the band default."""
    if ft != 0:
        q = BAND_DEFAULTS[band][1]
    lo, hi = _ui_q_range(_ui_slot(ft, band), ui_freq_index(freq), ui_gain_index(gain))
    if lo < 0:
        return False, q
    return True, min(Q_TABLE[hi], max(Q_TABLE[lo], q))


def normalize_eq_gain(freq, gain, q, ft, band):
    """-> (ok, gain).  HPF/LPF (ft 3, 4) first reset the gain to the band default (0 dB)."""
    if ft in (3, 4):
        gain = BAND_DEFAULTS[band][2]
    lo, hi = _ui_gain_range(_ui_slot(ft, band), ui_q_index(q), ui_freq_index(freq))
    if lo < 0:
        return False, gain
    return True, min(hi * 0.1 + -18.0, max(lo * 0.1 + -18.0, gain))


def normalize_eq_frequency(freq, gain, q, ft, band, prev_freq=0.0):
    """-> (ok, freq).  If (gain, Q) is not allowed at `freq`, move to an allowed grid frequency.
    prev_freq > 0: direction-aware (value before the edit); prev_freq == 0: nearest allowed."""
    blob, grid = _ui()
    slot = _ui_slot(ft, band)
    fi, qi, gi = ui_freq_index(freq), ui_q_index(q), ui_gain_index(gain)

    def ok(i):
        lo, hi = _ui_gain_range(slot, qi, i)
        return lo <= gi <= hi

    if ok(fi):
        return True, freq
    if prev_freq > FLT_MIN:
        if freq >= prev_freq:
            for i in range(fi - 1, -1, -1):
                if ok(i):
                    return True, grid[i]
        for i in range(fi + 1, 1025):
            if ok(i):
                return True, grid[i]
        return False, freq
    down = next((i for i in range(fi - 1, -1, -1) if ok(i)), None)
    up = next((i for i in range(fi + 1, 1025) if ok(i)), None)
    if down is None and up is None:
        return False, freq
    if up is None or (down is not None and (fi - down) < (up - fi)):
        return True, grid[down]
    return True, grid[up]


def normalize_eq_from_filter_type(freq, gain, q, ft, band):
    """normalizeEQParametersFromFilterType -> (freq, gain, q) after a filter-type change."""
    ok, q2 = normalize_eq_q(freq, gain, q, ft, band)
    if ok:
        return freq, gain, q2
    q = q2
    ok, g2 = normalize_eq_gain(freq, gain, q, ft, band)
    if ok:
        return freq, g2, q
    gain = g2
    ok, f2 = normalize_eq_frequency(freq, gain, q, ft, band, 0.0)
    if ok:
        return f2, gain, q
    d = BAND_DEFAULTS[band]
    return d[0], d[2], d[1]
