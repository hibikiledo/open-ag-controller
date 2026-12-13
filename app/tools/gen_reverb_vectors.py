#!/usr/bin/env python3
"""Writes reverb test vectors for `agcheck reverb` from the Python reference.
Usage: python3 tools/gen_reverb_vectors.py <out.json>"""
import json, os, random, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "..", "spec", "reference")))
import reverb as R

rng = random.Random(0x5EEDBEEF)
I32_MIN, I32_MAX = -2**31, 2**31 - 1
TABLES = {"rev_time": R.REV_TIME_TABLE, "initial_delay": R.INITIAL_DELAY_TABLE, "hpf": R.HPF_TABLE,
          "lpf": R.LPF_TABLE, "rev_delay": R.REV_DELAY_TABLE}
DEFAULT = dict(rev_time=2800, diffusion=10000, hpf=20000, lpf=10000000, rev_delay=3200, density=4000,
               er_balance=99000, initial_delay=15800, high_damp=7000, fb_level=64000)


def candidates(key):
    """Stored ints (value*1000) that hit every index of the parameter, its boundaries and beyond."""
    out = set()
    if key in TABLES:
        t = TABLES[key]
        for i, v in enumerate(t):
            s = int(round(v * 1000))
            out.update((s - 1, s, s + 1))
            if i + 1 < len(t):
                m = int(round((v + t[i + 1]) * 500))
                out.update((m - 1, m, m + 1))
        lo, hi = int(round(t[0] * 1000)), int(round(t[-1] * 1000))
    else:
        lo_v, hi_v, _ = R.RANGES[key]
        lo, hi = int(lo_v * 1000), int(hi_v * 1000)
        for n in range(int(lo_v) - 2, int(hi_v) + 3):
            for d in (-501, -500, -499, -10, -6, -5, -4, -1, 0, 1, 4, 5, 6, 10, 494, 495, 496, 499, 500, 501):
                out.add(n * 1000 + d)
    out.update((0, -1, 1, lo - 1000, hi + 1000, lo * 2, hi * 2, -hi, -1000000, 10**9, I32_MIN, I32_MAX))
    return sorted(v for v in out if I32_MIN <= v <= I32_MAX)


CAND = {k: candidates(k) for k in R.KEYS}


def rand_value(key):
    r = rng.random()
    if r < 0.55:
        return rng.choice(CAND[key])
    if key in TABLES:
        t = TABLES[key]
        lo, hi = int(t[0] * 1000), int(t[-1] * 1000)
    else:
        lo, hi = int(R.RANGES[key][0] * 1000), int(R.RANGES[key][1] * 1000)
    if r < 0.93:
        return rng.randint(lo, hi)
    if r < 0.98:
        span = hi - lo
        return rng.randint(lo - span, hi + span)
    return rng.randint(I32_MIN, I32_MAX)


def rand_dirty():
    r = rng.random()
    if r < 0.1:
        return []
    if r < 0.4:
        return [rng.choice(R.PARAM_IDS)]
    ids = rng.sample(R.PARAM_IDS, rng.randint(1, 10))
    if rng.random() < 0.2:
        ids += rng.sample([1, 54, 65, 66, 81, 100], 2)      # ids that do not belong to the reverb
    return ids


def make_case(tag, vals, dirty, force):
    raw = [vals[k] for k in R.KEYS]
    db = dict(zip(R.PARAM_IDS, raw))
    p = R.condition_params(db)
    assert p == R.condition_params(raw)
    c = R.compute(p)
    internal = c.pop("_internal")
    c["apf_delay"] = internal["apf_delay"]
    c["comb_delay"] = [list(x) for x in internal["comb_delay"]]
    c["taps"] = list(internal["taps"])
    return {
        "tag": tag, "raw": raw, "dirty": dirty, "force": force,
        "cond": p, "coefs": c,
        "groups": R.groups_to_send(dirty, force),
        "all_payloads": {str(g): pl.hex() for g, pl in R.all_group_payloads(db).items()},
        "messages": [[cmd, pl.hex()] for cmd, pl in R.sync_messages(db, dirty, force)],
        "memory": sorted(R.dsp_memory_image(R.compute(p)).items()),
    }


cases = []
# 1. sweep every candidate of every parameter (others at default), everything forced
for key in R.KEYS:
    for v in CAND[key]:
        vals = dict(DEFAULT); vals[key] = v
        cases.append(make_case("sweep:" + key, vals, [], True))
# 2. every single dirty id / pair of dirty ids, force off and on
ids = R.PARAM_IDS + [1, 65]
for force in (False, True):
    cases.append(make_case("dirty:none", DEFAULT, [], force))
    for a in ids:
        cases.append(make_case("dirty:1", DEFAULT, [a], force))
        for b in ids:
            if a < b:
                cases.append(make_case("dirty:2", DEFAULT, [a, b], force))
# 3. every index of the integer parameters crossed with each other (delay layout, density, ER balance)
for dif in range(0, 11):
    for dens in range(0, 5):
        for idx in (0, len(R.INITIAL_DELAY_TABLE) // 2, len(R.INITIAL_DELAY_TABLE) - 1):
            vals = dict(DEFAULT, diffusion=dif * 1000, density=dens * 1000,
                        initial_delay=int(round(R.INITIAL_DELAY_TABLE[idx] * 1000)),
                        rev_delay=int(round(rng.choice(R.REV_DELAY_TABLE) * 1000)),
                        er_balance=rng.randint(1, 127) * 1000)
            cases.append(make_case("cross:dif-density", vals, [], True))
for hd in range(1, 9):
    for i, rt in enumerate(R.REV_TIME_TABLE):
        vals = dict(DEFAULT, high_damp=hd * 1000, rev_time=int(round(rt * 1000)))
        cases.append(make_case("cross:damp-time", vals, [], True))
# 4. random combinations with random dirty sets
for _ in range(4000):
    vals = {k: rand_value(k) for k in R.KEYS}
    cases.append(make_case("random", vals, rand_dirty(), rng.random() < 0.4))

doc = {
    "ui_tables_bits": {k: [struct.pack(">d", float(v)).hex() for v in t] for k, t in TABLES.items()},
    "db_from_engineering": [],
    "cal": [],
    "iir": [],
    "cases": cases,
}
for _ in range(300):
    eng = dict(rev_time=rng.choice(R.REV_TIME_TABLE), diffusion=rng.randint(0, 10), hpf=rng.choice(R.HPF_TABLE),
               lpf=rng.choice(R.LPF_TABLE), rev_delay=rng.choice(R.REV_DELAY_TABLE), density=rng.randint(0, 4),
               er_balance=rng.randint(1, 127), initial_delay=rng.choice(R.INITIAL_DELAY_TABLE),
               high_damp=rng.randint(1, 8), fb_level=rng.randint(59, 69))
    if rng.random() < 0.5:
        eng["rev_time"] = rng.randint(0, 40000) / 2000.0        # exercises round-half-even
        eng["initial_delay"] = rng.randint(0, 400000) / 2000.0
    db = R.db_from_engineering(**eng)
    doc["db_from_engineering"].append({"eng": eng, "raw": [db[i] for i in R.PARAM_IDS]})
for fs in (8000, 11025, 11026, 22050, 24000, 25000, 25001, 32000, 44100, 48000, 96000):
    for _ in range(40):
        x = rng.choice([0, 1, 2, 65535, rng.randint(0, 65535), rng.randint(0, 2**20)])
        fb = rng.randint(-200, 400)
        sc = rng.choice([500, 1, 32767, rng.randint(0, 70000)])
        doc["cal"].append({"fs": fs, "x": x, "d10": R.cal_dly10(fs, x), "d100": R.cal_dly100(fs, x),
                           "scale": sc, "fb": fb, "calfb": R.cal_fb(sc, fb)})
for fs, tab in ((48000, R.TAN_48K), (24000, R.TAN_25K)):
    for kind in ("lpf", "hpf"):
        for fi in range(len(tab)):
            for gi in sorted({0x40, 40, 40 + len(R.POW_FIL) - 1, rng.randint(40, 40 + len(R.POW_FIL) - 1)}):
                try:
                    res = list(R.iir_first_order(fs, kind, fi, gi))
                except Exception:
                    continue
                doc["iir"].append({"fs": fs, "kind": kind, "freq": fi, "gain": gi, "out": res})

with open(sys.argv[1], "w") as f:
    json.dump(doc, f, separators=(",", ":"))
print("reverb vectors: %d cases, %d iir, %d cal, %d eng -> %s"
      % (len(cases), len(doc["iir"]), len(doc["cal"]), len(doc["db_from_engineering"]), sys.argv[1]))
