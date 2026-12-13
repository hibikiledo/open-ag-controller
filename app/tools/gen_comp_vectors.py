#!/usr/bin/env python3
"""Generates test vectors for `agcheck comp` from the Python reference (spec/reference/comp_levels.py).

Usage: python3 tools/gen_comp_vectors.py <out.json>

File format: {"cases": [[family, [inputs...], expected], ...]}
  inputs   ints as JSON ints, doubles as 16-hex-digit IEEE-754 bit patterns (strings)
  expected one canonical string (doubles again as bit patterns) that the Swift side rebuilds and compares.
Cases where the reference raises (overflow, NaN to int, bad index) are left out.
"""
import json
import os
import random
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "..", "spec", "reference")))
import comp_levels as C  # noqa: E402

rng = random.Random(20261214)
cases = []
skipped = 0
NPARAM = 82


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


def i32():
    k = rng.random()
    if k < 0.5:
        return rng.randint(-100000, 100000)
    if k < 0.8:
        return rng.randint(-2 ** 31, 2 ** 31 - 1)
    return rng.choice([0, 1, -1, 499, 500, 501, -499, -500, -501, 1000, -1000, 2 ** 31 - 1, -2 ** 31, 63000, -63000,
                       63500, -63500, 999999, 20000, 20001])


# ---------------------------------------------------------------------------- constants / tables
add("consts", [], lambda: "|".join([
    str(C.CMD_DSP), str(C.CMD_SWITCH), str(C.CMD_FOOTSW), str(C.DIRTY_SYNC), str(C.DIRTY_FOOTSW), H(C.DBL_MAX),
    fl(C.PAN_LEFT), fl(C.RATIO_TABLE), fl(C.RELEASE_TABLE), fl(C.LEVEL_TABLE), il(C.UI_RATIOS),
    il(C.COMP_BASE_ADDR), il(C.COMP_FIRST_ID), ";".join("%d,%s,%d" % it for it in C.PAN_LEVEL_ITEMS),
    il(C.SWITCH_IDS), str(C.FOOTSW_ID),
    ";".join(",".join("%s:%s" % (H(lo), H(hi)) for lo, hi in row) for row in C.GAIN_RANGE)]))

# ---------------------------------------------------------------------------- small numeric helpers
def num_cases(name, fn, fmt, values):
    for x in values:
        add(name, [H(x)], lambda: fmt(fn(x)))


halves = [k / 2.0 for k in range(-41, 42)]
generic = (halves + [rng.uniform(-1000.0, 1000.0) for _ in range(300)] + [rng.uniform(-3.0, 3.0) for _ in range(300)]
           + [0.0, -0.0, 0.49999999999999994, -0.49999999999999994, 1e15, -1e15, 4503599627370497.0, 2.5e9, -2.5e9,
              65534.5, 65535.5, 65536.5, 1e-300, -1e-300])
num_cases("fix", C.fix, H, generic)
num_cases("rnd", C.rnd_away, str, generic)
num_cases("reven", C.round_even, H, generic)
qvals = ([k / 65536.0 for k in range(-70000, 70001, 997)] + [rng.uniform(-1.2, 1.2) for _ in range(400)]
         + [0.0, -0.0, 1.0, -1.0, 0.999969482421875, 0.9999847412109375, 0.99998474121093, -1.0000152587890625,
            -1.000015258789063, 1.0000152587890625, 1.00001525878906, 1.0000457763671875, 1.5258789062e-05,
            1.52587890625e-05, -1.52587890625e-05, 7.9, 100.0, -100.0, 1e9, -1e9, 1e300, -1e300])
num_cases("q15", C.q15, str, qvals)
num_cases("q15e", C.q15e, str, qvals)
q27vals = ([rng.uniform(-1.1, 1.1) for _ in range(500)]
           + [0.0, 1.0, -1.0, 0.5, -0.5, 1.0 - 2.0 ** -27, 1.0 - 2.0 ** -28, -1.0 - 2.0 ** -27, -1.0 - 2.0 ** -28,
              2.0 ** -28, -2.0 ** -28, 3.0, -3.0, 1e300, -1e300])
num_cases("q27", C.q27, str, q27vals)

STABLES = (C.RATIO_TABLE, C.RELEASE_TABLE, C.LEVEL_TABLE)


def search_case(ti, x):
    def run():
        v, i = C.search_value(x, STABLES[ti])
        return "%s|%d" % (H(v), i)
    add("search", [ti, H(x)], run)


for ti, t in enumerate(STABLES):
    fin = [v for v in t if abs(v) < 1e300]
    for i, v in enumerate(t):
        search_case(ti, v)
        if i and abs(t[i - 1]) < 1e300 and abs(v) < 1e300:
            mid = (t[i - 1] + v) / 2.0
            for m in (mid, mid - 1e-9, mid + 1e-9, float(round(mid * 1000.0)) * 0.001):
                search_case(ti, m)
        if abs(v) < 1e300:
            search_case(ti, float(round(v * 1000.0)) * 0.001)
    lo, hi = fin[0], fin[-1]
    for _ in range(300):
        search_case(ti, rng.uniform(lo - (hi - lo) * 0.2, hi + (hi - lo) * 0.2))
    for x in (-1e308, 1e308, C.DBL_MAX, -C.DBL_MAX, -C.DBL_MAX / 100.0, float("inf"), float("-inf"), float("nan"),
              0.0, -0.0, 1e300, -1e300, 8.9e307):
        search_case(ti, x)

for _ in range(60):
    addr = rng.randint(0, 0xFFFF)
    ws = [rng.randint(-70000, 70000) for _ in range(rng.randint(1, 11))]
    add("words", [ws], lambda: C.words(ws).hex())
    add("record", [addr, ws], lambda: C.dsp_record(addr, ws).hex())

# ---------------------------------------------------------------------------- drc_coef_maker
def drc_case(shift, thr, ri, gain, attack, hold, release):
    def run():
        err, w = C.drc_coef_maker(shift, thr, ri, gain, attack, hold, release)
        return "%d|%s" % (err, "None" if w is None else il(w))
    add("drc", [H(shift), H(thr), H(ri), H(gain), H(attack), H(hold), H(release)], run)


def r_shift():
    k = rng.random()
    return float(rng.randint(0, 14)) if k < 0.85 else rng.choice([-1.0, 15.0, 0.5, 13.999, 14.0, 0.0, 100.0, float("nan")])


def r_thr():
    k = rng.random()
    return float(rng.randint(-90, 0)) if k < 0.88 else rng.choice([-91.0, 1.0, -0.5, -89.5, -90.0, 0.0, -1000.0, float("nan")])


def r_ri():
    k = rng.random()
    if k < 0.45:
        return 1.0 / rng.choice(C.RATIO_TABLE)
    if k < 0.9:
        return rng.random()
    return rng.choice([0.0, 1.0, -0.0001, 1.0001, 0.99999, 0.9999, 0.00005, 0.5, float("nan"), 2.0, -1.0])


def r_gain():
    k = rng.random()
    if k < 0.4:
        return rng.randint(-200, 180) / 10.0
    if k < 0.85:
        return rng.uniform(-74.7, 18.0)
    return rng.choice([-74.7, 18.0, -74.71, 18.01, 0.0, -0.0, 0.004, -0.004, 0.01, 100.0, -100.0, float("nan")])


def r_attack():
    k = rng.random()
    return float(rng.randint(0, 100)) if k < 0.88 else rng.choice([-1.0, 101.0, 0.5, 99.5, 0.0, 100.0, 1e6, float("nan")])


def r_hold():
    k = rng.random()
    if k < 0.5:
        return float(rng.randint(0, 5460))
    if k < 0.85:
        return float(rng.randint(0, 20))
    return rng.choice([-1.0, 5461.0, 0.5, 5460.0, 0.0, 1.0, 1e6, float("nan")])


def r_release():
    k = rng.random()
    if k < 0.45:
        return rng.choice(C.RELEASE_TABLE)
    if k < 0.9:
        return 10.0 ** rng.uniform(-0.6, 4.2)
    return rng.choice([0.241, 0.2410001, 0.2414, 0.2419, 0.242, 0.24, 15800.0, 15800.0001, 15800.01, 0.0, -1.0, 1e9,
                       float("nan")])


for _ in range(5000):
    drc_case(r_shift(), r_thr(), r_ri(), r_gain(), r_attack(), r_hold(), r_release())
# grids: every shift, threshold, ratio, attack, release table entry, hold value
for shift in range(15):
    for thr in range(-90, 1, 3):
        drc_case(float(shift), float(thr), 1.0 / rng.choice(C.RATIO_TABLE), rng.uniform(0.0, 12.0), 10.0, 1.0, 100.0)
for thr in range(-90, 1):
    for ratio in C.RATIO_TABLE:
        drc_case(0.0, float(thr), 1.0 / ratio, rng.randint(0, 180) / 10.0, float(rng.randint(0, 100)), 1.0,
                 rng.choice(C.RELEASE_TABLE))
        drc_case(0.0, float(thr), 1.0 / ratio, 0.0, 10.0, 1.0, 100.0)
for a in range(101):
    drc_case(0.0, -20.0, 0.25, 0.0, float(a), 1.0, 100.0)
for r in C.RELEASE_TABLE:
    drc_case(0.0, -20.0, 0.25, 0.0, 10.0, 1.0, r)
for h in list(range(0, 400)) + list(range(5000, 5461, 7)):
    drc_case(0.0, -20.0, 0.25, 0.0, 10.0, float(h), 100.0)

# ---------------------------------------------------------------------------- normalise_comp / comp_coefficients
def db_comp_values():
    def thr():
        k = rng.random()
        if k < 0.6:
            return rng.randint(-60, 0) * 1000
        if k < 0.85:
            return rng.randint(-95000, 5000)
        return i32()

    def ratio():
        k = rng.random()
        if k < 0.6:
            return rng.choice([1000] + C.UI_RATIOS)
        if k < 0.85:
            return rng.randint(0, 25000)
        return i32()

    def gain():
        k = rng.random()
        if k < 0.5:
            return rng.randint(0, 180) * 100
        if k < 0.85:
            return rng.randint(-80000, 20000)
        return i32()

    def attack():
        k = rng.random()
        if k < 0.6:
            return rng.randint(0, 100) * 1000
        if k < 0.85:
            return rng.randint(-2000, 110000)
        return i32()

    def release():
        k = rng.random()
        if k < 0.6:
            return int(round(rng.choice(C.RELEASE_TABLE) * 1000.0))
        if k < 0.85:
            return rng.randint(0, 16500000)
        return i32()
    return [thr(), ratio(), gain(), attack(), release()]


def norm_case(v):
    def run():
        thr, ratio, gain, attack, release = C.normalise_comp(*v)
        return "%d|%s|%s|%d|%s" % (thr, H(ratio), H(gain), attack, H(release))
    add("norm", list(v), run)


def coef_case(v):
    def run():
        err, w = C.comp_coefficients(*v)
        return "%d|%s" % (err, "None" if w is None else il(w))
    add("coef", list(v), run)


for _ in range(4000):
    v = db_comp_values()
    norm_case(v)
    coef_case(v)
for _ in range(1500):
    norm_case([i32() for _ in range(5)])
for thr in range(-60, 1):
    for ratio in [1000] + C.UI_RATIOS:
        coef_case([thr * 1000, ratio, rng.randint(0, 180) * 100, rng.randint(0, 100) * 1000,
                   int(round(rng.choice(C.RELEASE_TABLE) * 1000.0))])
        coef_case([thr * 1000, ratio, 0, 10000, 100000])
for g in range(-75000, 18100, 50):
    v = [-20000, rng.choice(C.UI_RATIOS), g, 10000, 100000]
    norm_case(v)
    coef_case(v)
for a in range(-1500, 101600, 250):
    norm_case([-20000, 4000, 0, a, 100000])
for r in C.RELEASE_TABLE:
    coef_case([-20000, 4000, 0, 10000, int(round(r * 1000.0))])
for r in range(0, 16000000, 4999):
    norm_case([-20000, 4000, 0, 10000, r])
for r in range(900, 21000, 50):
    norm_case([-20000, r, 3000, 10000, 100000])

# ---------------------------------------------------------------------------- pan / level / switch words
gvals = ([rng.uniform(-0.5, 2.5) for _ in range(300)] + list(C.PAN_LEFT)
         + [0.0, -0.0, -1.0, 1.99993896484375, 1.999938964843749, 2.0, 1.9999999, -6.1e-05, -6.2e-05, 1e300, -1e300])
num_cases("gaindsp", C.gain_dsp, str, gvals)
for p in range(-70, 71):
    add("panleft", [p], lambda: H(C.pan_left(p)))
for v in list(range(-66000, 66001, 250)) + [i32() for _ in range(600)]:
    add("panwords", [v], lambda: il(C.pan_words(v)))
dbvals = ([rng.uniform(-140.0, 5.0) for _ in range(300)] + [x for x in C.LEVEL_TABLE]
          + [0.0, -0.0, 1e-9, -1e-9, 1.0, -1e308, -1e300, -400.0, -6500.0, -6400.0])
num_cases("dbtolin", C.db_to_lin, H, dbvals)
lvals = ([rng.uniform(-0.1, 1.1) for _ in range(300)] + [C.db_to_lin(x) for x in C.LEVEL_TABLE]
         + [0.0, -0.0, 1.0, 1.0000000000000002, 0.9999999999999999, -1e-300, -1.0, 2.0, 1e300, 6.103515625e-05,
            6.1035156249e-05])
num_cases("leveldsp", C.level_dsp, str, lvals)
level_ints = set()
for i, db in enumerate(C.LEVEL_TABLE[1:], 1):
    m = int(round(db * 1000.0))
    level_ints.update((m, m - 1, m + 1))
    if i > 1:
        mid = int(round((C.LEVEL_TABLE[i - 1] + db) * 500.0))
        level_ints.update((mid - 1, mid, mid + 1))
level_ints.update(range(-140000, -137000, 37))
level_ints.update([0, 1, 5, 10, 1000, 6000, -200000, -1000000, 2 ** 31 - 1, -2 ** 31])
for v in sorted(level_ints) + [i32() for _ in range(600)]:
    add("levelword", [v], lambda: str(C.level_word(v)))
for on in (0, 1):
    add("switchdsp", [on], lambda: str(C.switch_dsp(bool(on))))

# ---------------------------------------------------------------------------- sync functions
def rand_dirty(ids, p):
    d = [0] * NPARAM
    for pid in range(NPARAM):
        k = rng.random()
        if pid in ids:
            if k < p:
                d[pid] = rng.choice([1, 8, 9, 1, 8, 9, 3, 12, 15, 0xFFFFFFFF, rng.randint(0, 0xFFFFFFFF)])
            elif k < p + 0.15:
                d[pid] = rng.choice([2, 4, 6, 0xF6, 0x80000000])      # bits the sync functions ignore
        elif k < 0.3:
            d[pid] = rng.randint(0, 15)
    return d


def sync_case(fn, values, dirty, force, fail_at, model):
    def run():
        db = C.ParamDB()
        db.values = {i: values[i] for i in range(NPARAM)}
        db.dirty = {i: dirty[i] for i in range(NPARAM)}
        msgs = []

        def send(cmd, payload):
            idx = len(msgs)
            msgs.append("%d:%s" % (cmd, bytes(payload).hex()))
            return idx != fail_at
        st = C.SwitchState()
        if fn == "comp":
            ret = C.sync_comp_params(db, bool(force), send)
        elif fn == "pan":
            ret = C.sync_pan_levels(db, bool(force), send)
        elif fn == "sw":
            ret = C.sync_switch_states(db, bool(force), send, st)
        elif fn == "sw0":
            ret = C.sync_switch_states(db, bool(force), send)
        else:
            ret = C.sync_foot_sw_func(db, bool(force), send, model)
        return "%d|%s|%s|%s|%d" % (int(bool(ret)), ";".join(msgs), il(db.dirty.get(i, 0) for i in range(NPARAM)),
                                   il(db.values.get(i, 0) for i in range(NPARAM)), st.notify_mask)
    add("sync", [fn, values, dirty, force, fail_at, model], run)


def force_flag():
    return 1 if rng.random() < 0.25 else 0


def fail_index(n):
    return rng.randint(0, n) if rng.random() < 0.25 else -1


COMP_IDS = set(range(6, 11)) | set(range(33, 38))
for _ in range(2500):
    values = [rng.randint(-2 ** 31, 2 ** 31 - 1) if rng.random() < 0.1 else rng.randint(-5000, 5000) for _ in range(NPARAM)]
    for ch in (0, 1):
        v = db_comp_values()
        if rng.random() < 0.8:      # mostly values the device accepts, so that messages are produced
            v = [rng.randint(-60, 0) * 1000, rng.choice([1000] + C.UI_RATIOS), rng.choice([0, 0, rng.randint(0, 60) * 100]),
                 rng.randint(0, 100) * 1000, int(round(rng.choice(C.RELEASE_TABLE) * 1000.0))]
        for k in range(5):
            values[C.COMP_FIRST_ID[ch] + k] = v[k]
    sync_case("comp", values, rand_dirty(COMP_IDS, rng.choice([0.0, 0.1, 0.3, 0.6, 1.0])), force_flag(), fail_index(6), "")

PAN_IDS = set(pid for pid, _, _ in C.PAN_LEVEL_ITEMS)
for _ in range(2000):
    values = [i32() for _ in range(NPARAM)]
    for pid, kind, _ in C.PAN_LEVEL_ITEMS:
        if rng.random() < 0.7:
            values[pid] = rng.randint(-64, 64) * 1000 if kind == "pan" else rng.randint(-140000, 1000)
    sync_case("pan", values, rand_dirty(PAN_IDS, rng.choice([0.0, 0.1, 0.3, 0.6, 1.0])), force_flag(), fail_index(8), "")

SW_IDS = set(C.SWITCH_IDS)
for _ in range(1500):
    values = [i32() for _ in range(NPARAM)]
    for pid in SW_IDS:
        if rng.random() < 0.8:
            values[pid] = rng.choice([0, 1000, 0, 1000, 1, -1, 500])
    sync_case(rng.choice(["sw", "sw", "sw0"]), values, rand_dirty(SW_IDS, rng.choice([0.0, 0.2, 0.5, 1.0])),
              force_flag(), fail_index(4), "")

for _ in range(1200):
    values = [i32() for _ in range(NPARAM)]
    if rng.random() < 0.8:
        values[C.FOOTSW_ID] = rng.choice([0, 1000, 2000, 3000, 999, 1999, -1000, -999, 255000, 256000, 300500, -300500])
    sync_case("foot", values, rand_dirty({C.FOOTSW_ID}, rng.choice([0.0, 0.5, 1.0])), force_flag(), fail_index(1),
              rng.choice(["AG01", "AG01", "AG03", "AG06", "AG03MK2", "", "AG08"]))

# ---------------------------------------------------------------------------- UI-side interlock
def opt(x):
    return "None" if x is None else str(x)


def tri(r):
    return "%d|%d|%s" % (r[0], int(r[1]), opt(r[2]))


for r in list(range(-15, 15)) + [15, 16, -16, 100]:
    for t in list(range(-61, 61)) + [61, 62, -62, 1000]:
        add("gainlim", [r, t], lambda: "%d,%d" % C.gain_limits_mdb(r, t))


def r_gmdb():
    k = rng.random()
    if k < 0.5:
        return rng.randint(0, 180) * 100
    if k < 0.9:
        return rng.randint(-2000, 20000)
    return rng.choice([0, -1, 18000, 18001, 6400, 6401, 6399, 100000, -100000])


for _ in range(3000):
    ri = rng.randint(0, 14) if rng.random() < 0.9 else rng.randint(-17, 17)
    ti = rng.randint(0, 60) if rng.random() < 0.9 else rng.randint(-63, 63)
    td = rng.randint(-60, 0) if rng.random() < 0.9 else rng.randint(-70, 10)
    g = r_gmdb()
    add("nthr", [ri, g, td], lambda: tri(C.normalize_comp_threshold(ri, g, td)))
    add("nratio", [ti, g, ri], lambda: tri(C.normalize_comp_ratio(ti, g, ri)))
    add("ngain", [ri, ti, g], lambda: tri(C.normalize_comp_gain(ri, ti, g)))
for ri in range(15):
    for ti in range(61):
        lo, hi = C.gain_limits_mdb(ri, ti)
        for g in (lo - 1, lo, hi, hi + 1):
            add("nthr", [ri, g, ti - 60], lambda: tri(C.normalize_comp_threshold(ri, g, ti - 60)))
            add("nratio", [ti, g, ri], lambda: tri(C.normalize_comp_ratio(ti, g, ri)))
            add("ngain", [ri, ti, g], lambda: tri(C.normalize_comp_gain(ri, ti, g)))

# ---------------------------------------------------------------------------- comp_curve
def curve_case(thr, slope, knee, gain, x):
    add("curve", [H(thr), H(slope), H(knee), H(gain), H(x)], lambda: H(C.comp_curve(thr, slope, knee, gain, x)))


for _ in range(4000):
    thr = rng.choice([rng.uniform(-60.0, 0.0), float(rng.randint(-60, 0))])
    slope = rng.choice([rng.random(), rng.random(), 1.0 - 1.0 / rng.choice(C.RATIO_TABLE), rng.uniform(-0.5, 1.5), 0.0,
                        -0.0, 1.0, float("nan")])
    knee = rng.choice([0.0, 0.0, rng.uniform(0.0, 20.0), rng.uniform(0.0, 20.0), float(rng.randint(1, 12)), -0.0,
                       rng.uniform(-5.0, 0.0), float("nan")])
    gain = rng.choice([0.0, rng.uniform(0.0, 18.0), rng.uniform(-10.0, 30.0)])
    x = rng.choice([rng.uniform(-96.0, 6.0), float(rng.randint(-96, 6)), thr, thr + knee, thr - knee])
    curve_case(thr, slope, knee, gain, x)

with open(sys.argv[1], "w") as f:
    json.dump({"cases": cases}, f, separators=(",", ":"))
fams = {}
for c in cases:
    fams[c[0]] = fams.get(c[0], 0) + 1
print("wrote %d cases (%d skipped because the reference raised): %s" % (len(cases), skipped, fams))
