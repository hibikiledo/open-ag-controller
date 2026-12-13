#!/usr/bin/env python3
"""Generates test vectors for `agcheck eq` from the Python reference (spec/reference/eq_hpf.py).

Usage: python3 tools/gen_eq_vectors.py <out.json>

File format: {"cases": [[family, [inputs...], expected], ...]}
  inputs   ints as JSON ints, doubles as 16-hex-digit IEEE-754 bit patterns (strings), null = None
  expected one canonical string (doubles again as bit patterns) that the Swift side rebuilds and compares.
Cases where the reference raises (overflow, division by zero, bad index) are left out.
"""
import json
import os
import random
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "..", "spec", "reference")))
import eq_hpf as E  # noqa: E402

rng = random.Random(20261213)
cases = []
skipped = 0


def H(x):
    return struct.pack(">d", float(x)).hex()


def fl(xs):
    return ",".join(H(x) for x in xs)


def il(xs):
    return ",".join(str(int(x)) for x in xs)


def add(family, inputs, fn):
    global skipped
    try:
        out = fn()
    except (OverflowError, ZeroDivisionError, ValueError, IndexError, KeyError):
        skipped += 1
        return
    cases.append([family, inputs, out])


ALL_FT = list(range(-1, 21))
REAL_FT = [0, 1, 2, 3, 4, 10, 11, 12, 13, 14, 15, 16, 17]
FS_LIST = [48000.0, 44100.0, 96000.0, 22051.0, 8000.0, 48001.0, 192000.0]
SCALES = [0.5, 0.5, 0.5, 1.0, 0.25, 2.0, 0.125]


def rand_freq():
    k = rng.random()
    if k < 0.35:
        return rng.choice(E.FREQ_TABLE)
    if k < 0.75:
        return 10.0 ** rng.uniform(0.5, 4.5)
    if k < 0.85:
        return rng.uniform(0.0, 30000.0)
    if k < 0.92:
        return rng.choice([0.0, 1e-6, 24000.0, 23999.999, 24000.001, 22050.0, 20000.0, 20.0, 12000.0, 1e5, 1e9])
    return rng.uniform(-100.0, 100.0)


def rand_q():
    k = rng.random()
    if k < 0.4:
        return rng.choice(E.Q_TABLE)
    if k < 0.8:
        return 10.0 ** rng.uniform(-1.5, 1.5)
    if k < 0.9:
        return rng.choice([E.SQRT_HALF, 0.7071, 0.0, E.FLT_MIN, E.FLT_MIN * 0.999, 1e-30, 1e-39, -1.0, 100.0, 1e6])
    return rng.uniform(-1.0, 20.0)


def rand_gain():
    k = rng.random()
    if k < 0.4:
        return rng.choice(E.GAIN_TABLE)
    if k < 0.8:
        return rng.uniform(-20.0, 20.0)
    if k < 0.9:
        return rng.choice([0.0, -0.0, 18.0, -18.0, 0.25, -0.25, 60.0, -60.0, 100.0, -100.0])
    return rng.uniform(-80.0, 80.0)


# ---------------------------------------------------------------------------- constants / tables
add("tables", [], lambda: "|".join([fl(E.FREQ_TABLE), fl(E.Q_TABLE), fl(E.GAIN_TABLE)]))
add("consts", [], lambda: "|".join([
    H(E.FS), H(E.SCALE), H(E.FLT_MIN), H(E.SQRT_HALF), il(E.EQ_TYPE_PARAM_TO_FT), str(E.SWITCH_UNITY),
    str(E.CMD_DSP_WRITE), str(E.PARAMS_PER_CHANNEL),
    ";".join("%s,%d,%d,%d,%d,%s" % (n, a1, a2, m, ft, H(q)) for n, a1, a2, m, ft, q in E.BANDS),
    ";".join("%d,%d,%s" % s for s in E.SWITCHES)]))
for ft in range(11, 18):
    for mode in (0, 1):
        add("limits", [ft, mode], lambda: ";".join(
            ",".join("%d:%d" % E.gain_index_limits(ft, mode, qi, fi) for fi in range(121)) for qi in range(41)))

# ---------------------------------------------------------------------------- design_biquad
def design_case(ft, fs, f, q, g):
    def run():
        c = E.design_biquad(ft, fs, f, q, g)
        return "None" if c is None else fl(c)
    add("design", [ft, H(fs), H(f), H(q), H(g)], run)


for ft in ALL_FT:
    for _ in range(60):
        design_case(ft, rng.choice(FS_LIST), rand_freq(), rand_q(), rand_gain())
for ft in REAL_FT:
    for _ in range(250):
        design_case(ft, 48000.0, rand_freq(), rand_q(), rand_gain())
    for f in E.FREQ_TABLE:
        design_case(ft, 48000.0, f, rng.choice(E.Q_TABLE), rng.choice(E.GAIN_TABLE))

# ---------------------------------------------------------------------------- compensate_16bit
def comp_case(ft, c, scale):
    def run():
        code, q = E.compensate_16bit(ft, c, scale)
        return "%d|%s" % (code, fl(q))
    add("comp16", [ft, [H(x) for x in c], H(scale)], run)


for ft in ALL_FT:
    for _ in range(40):
        k = rng.random()
        if k < 0.5:
            c = [rng.uniform(-2.0, 2.0) for _ in range(5)]
        elif k < 0.7:
            c = [rng.uniform(-4.5, 4.5) for _ in range(5)]
        elif k < 0.8:
            c = [rng.choice([0.0, 1.0, -1.0, 2.0, -2.0, 1.99997, -2.00003, 0.5 / 32768, 1.5 / 16384, -0.5 / 16384])
                 for _ in range(5)]
        elif k < 0.9:
            c = [rng.uniform(-70000.0, 70000.0) for _ in range(5)]
        else:
            c = [rng.choice([1e6, -1e6, 65536.0, -65536.0, 32768.0, -32768.0, 131072.0, 1e12, -1e12, 1e300, 0.3])
                 for _ in range(5)]
        comp_case(ft, c, rng.choice(SCALES))
for ft in REAL_FT:
    for _ in range(250):
        c = E.design_biquad(ft, 48000.0, rng.choice(E.FREQ_TABLE), rng.choice(E.Q_TABLE), rng.choice(E.GAIN_TABLE))
        comp_case(ft, c, 0.5)

# ---------------------------------------------------------------------------- iir_design_words
def iir_case(ft, mode, fs, f, q, g, scale):
    def run():
        st, w = E.iir_design_words(ft, mode, fs, f, q, g, scale)
        return "%d|%s" % (st, "None" if w is None else il(w))
    add("iir", [ft, mode, H(fs), H(f), H(q), H(g), H(scale)], run)


for ft in ALL_FT:
    for mode in (0, 1, 2, -1):
        for _ in range(25):
            iir_case(ft, mode, rng.choice(FS_LIST), rand_freq(), rand_q(), rand_gain(), rng.choice(SCALES))
for ft in REAL_FT:
    for mode in (0, 1):
        for _ in range(150):
            iir_case(ft, mode, 48000.0, rand_freq(), rand_q(), rand_gain(), 0.5)
        for f in E.FREQ_TABLE:
            iir_case(ft, mode, 48000.0, f, rng.choice(E.Q_TABLE), rng.choice(E.GAIN_TABLE), 0.5)
        for q in E.Q_TABLE:
            iir_case(ft, mode, 48000.0, rng.choice(E.FREQ_TABLE), q, rng.choice(E.GAIN_TABLE), 0.5)
        for g in E.GAIN_TABLE:
            iir_case(ft, mode, 48000.0, rng.choice(E.FREQ_TABLE), rng.choice(E.Q_TABLE), g, 0.5)
# large gains / tiny Q / extreme values that overflow the fixed-point range (status -1 with words)
for _ in range(600):
    iir_case(rng.choice(REAL_FT), rng.choice((0, 1)), 48000.0, rng.choice(E.FREQ_TABLE),
             10.0 ** rng.uniform(-6, 1), rng.uniform(-150.0, 150.0), rng.choice(SCALES))
for fs in FS_LIST:
    for d in (-1.0, -0.5, -1e-9, 0.0, 1e-9, 0.5, 1.0):
        iir_case(15, 0, fs, float(int(fs / 2)) + d, 1.0, 3.0, 0.5)

# ---------------------------------------------------------------------------- snap
TABLES = (E.FREQ_TABLE, E.Q_TABLE, E.GAIN_TABLE)


def snap_case(ti, v):
    def run():
        val, idx = E.snap(v, TABLES[ti])
        return "%s|%d" % (H(val), idx)
    add("snap", [ti, H(v)], run)


for ti, t in enumerate(TABLES):
    for i, v in enumerate(t):
        snap_case(ti, v)
        if i:
            mid = (t[i - 1] + v) / 2.0
            for m in (mid, mid * (1 - 1e-15), mid * (1 + 1e-15), mid - 1e-12, mid + 1e-12,
                      float(round(mid * 1000.0)) * 0.001):
                snap_case(ti, m)
        snap_case(ti, float(round(v * 1000.0)) * 0.001)
    lo, hi = t[0], t[-1]
    for _ in range(300):
        snap_case(ti, rng.uniform(lo - (hi - lo) * 0.2, hi + (hi - lo) * 0.2))
    for v in (-1e300, 1e300, float("inf"), float("-inf"), float("nan"), 0.0, -0.0, lo, hi, lo - 1e-9, hi + 1e-9):
        snap_case(ti, v)

# ---------------------------------------------------------------------------- validate
def validate_case(ft, mode, f, q, g):
    def run():
        r = E.validate(ft, mode, f, q, g)
        return "%d|%d|%s" % (r[0], r[1], fl(r[2:]))
    add("validate", [ft, mode, H(f), H(q), H(g)], run)


for ft in range(8, 20):
    for mode in (-1, 0, 1, 2):
        for _ in range(30):
            validate_case(ft, mode, rand_freq(), rand_q(), rand_gain())
for ft in range(10, 18):
    for mode in (0, 1):
        for qv in E.Q_TABLE:
            for f in rng.sample(E.FREQ_TABLE, 6):
                validate_case(ft, mode, f, qv, rng.choice((18.0, 18.0, 17.5, rng.choice(E.GAIN_TABLE))))

# ---------------------------------------------------------------------------- eq_band_design / eq_band_message
def opt(x):
    return None if x is None else H(x)


def band_case(band, tp, f, g, q):
    def run():
        st, info, w = E.eq_band_design(band, tp, f, g, q)
        return "%d|%d|%d|%s|%s" % (st, info["ftype"], info["mode"],
                                   fl([info["freq"], info["q"], info["gain"], info["snapped_q"], info["snapped_gain"]]),
                                   "None" if w is None else il(w))
    add("band", [band, opt(tp), H(f), H(g), H(q)], run)


def msg_case(ch, band, tp, f, g, q):
    def run():
        r = E.eq_band_message(ch, band, tp, f, g, q)
        if r is None:
            return "None"
        adr, w, p = r
        return "%d|%d|%s|%s" % (E.CMD_DSP_WRITE, adr, il(w), p.hex())
    add("msg", [ch, band, opt(tp), H(f), H(g), H(q)], run)


TYPE_PARAMS = [None, 0, 1, 2, 3, 4, 0.0, 1.0, 2.0, 3.0, 4.0, 0.4, 0.4994, 0.4995, 0.4996, 0.5, 0.5004, 0.5005, 1.4999,
               1.5, 2.5, 3.4995, 3.5, 4.4, 4.4994, 4.4996, 4.6, 5.0, 7.0, -0.3, -0.5, -0.5006, -1.0, -2.0, -4.6, -5.0,
               -5.6, -100.0]
for band in range(5):
    # every frequency grid point for every type
    for tp in (None, 0, 1, 2, 3, 4):
        for f in E.FREQ_TABLE:
            g = rng.choice(E.GAIN_TABLE)
            q = rng.choice(E.Q_TABLE)
            band_case(band, tp, f, g, q)
            msg_case(rng.choice((0, 1)), band, tp, f, g, q)
    # every gain and Q grid point
    for g in E.GAIN_TABLE:
        for tp in (0, 1, 2):
            band_case(band, tp, rng.choice(E.FREQ_TABLE), g, rng.choice(E.Q_TABLE))
    for q in E.Q_TABLE:
        for tp in (0, 1, 2, 3, 4):
            f = rng.choice(E.FREQ_TABLE)
            band_case(band, tp, f, 18.0, q)
            band_case(band, tp, f, -18.0, q)
    # random values in and beyond the ranges, odd type values
    for _ in range(500):
        tp = rng.choice(TYPE_PARAMS)
        f, g, q = rand_freq(), rand_gain(), rand_q()
        if rng.random() < 0.3:
            f = rng.uniform(15.0, 26000.0)
        band_case(band, tp, f, g, q)
        msg_case(rng.choice((0, 1)), band, tp, f, g, q)
    for ch in (0, 1):
        msg_case(ch, band, None, 1000.0, 0.0, 0.7)
        for tp in (0, 1, 2, 3, 4):
            msg_case(ch, band, tp, 106.0, -4.0, 4.0)
            msg_case(ch, band, tp, 20000.0, 18.0, 10.0)
            msg_case(ch, band, tp, 20.0, -18.0, 0.1)

# ---------------------------------------------------------------------------- switches / ids
for i in range(len(E.SWITCHES)):
    for on in (0, 1):
        def run():
            adr, w, p = E.switch_message(i, bool(on))
            return "%d|%d|%s|%s" % (E.CMD_DSP_WRITE, adr, il(w), p.hex())
        add("switch", [i, on], run)
for ch in (0, 1):
    for band in range(5):
        def run():
            d = E.eq_param_ids(ch, band)
            return ",".join(str(d.get(k, "None")) for k in ("type", "freq", "gain", "q"))
        add("ids", [ch, band], run)

with open(sys.argv[1], "w") as f:
    json.dump({"cases": cases}, f, separators=(",", ":"))
fams = {}
for c in cases:
    fams[c[0]] = fams.get(c[0], 0) + 1
print("wrote %d cases (%d skipped because the reference raised): %s" % (len(cases), skipped, fams))
