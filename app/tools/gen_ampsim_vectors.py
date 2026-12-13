#!/usr/bin/env python3
"""Writes amp simulator test vectors for `agcheck ampsim` from the Python reference.
Usage: python3 tools/gen_ampsim_vectors.py <out.json>"""
import json, os, random, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "..", "spec", "reference")))
import ampsim as A

rng = random.Random(0xA3B51)
DEFAULT = [1, 50, 49, 30, 50, 40, 15, 85]
errors = 0


def make_case(tag, params, dirty, force):
    global errors
    p = A.clamp_params(params)
    try:
        fields = A.compute_fields(*p)
        msgs = [[cmd, pl.hex()] for cmd, pl in A.messages(params, dirty, force)]
        recs = {str(s): [[a, w] for a, w in A.record_words(fields, s)] for s in A.SEND_ORDER}
    except Exception as e:                       # the reference raising = no defined result; not expected
        errors += 1
        print("reference raised for", params, repr(e))
        return None
    return {"tag": tag, "params": params, "dirty": dirty, "force": force, "clamped": p,
            "fields": sorted(fields.items()), "records": recs, "messages": msgs}


def rand_param(i):
    lo, hi = A.PARAM_RANGE[i]
    r = rng.random()
    if r < 0.88:
        return rng.randint(lo, hi)
    if r < 0.94:
        return rng.choice([lo, hi, lo - 1, hi + 1])
    return rng.choice([-1, -100, -2**31, 2**31 - 1, hi + rng.randint(1, 1000), lo - rng.randint(1, 1000)])


def rand_dirty():
    r = rng.random()
    if r < 0.1:
        return []
    if r < 0.4:
        return [rng.randrange(8)]
    d = rng.sample(range(8), rng.randint(1, 8))
    if rng.random() < 0.3:
        d += [rng.choice(d)]                      # repeated index
    return d


cases = []
# 1. every value of every parameter (and a margin outside the range), others at default, forced
for i, (lo, hi) in enumerate(A.PARAM_RANGE):
    for v in range(lo - 3, hi + 4):
        p = list(DEFAULT); p[i] = v
        cases.append(make_case("sweep:%d" % i, p, [], True))
# 2. every subset of dirty parameters, force off and on
for mask in range(256):
    d = [i for i in range(8) if mask >> i & 1]
    cases.append(make_case("dirty", DEFAULT, d, False))
    if mask % 16 == 0:
        cases.append(make_case("dirty", DEFAULT, d, True))
# 3. tone stack corners and a grid (three interacting parameters)
grid = [0, 1, 2, 5, 10, 25, 33, 50, 67, 75, 90, 98, 99, 100]
for t in grid:
    for m in grid:
        for b in grid:
            p = list(DEFAULT); p[3], p[4], p[5] = t, m, b
            cases.append(make_case("tone-grid", p, [3], False))
# 4. random combinations, random dirty sets
for _ in range(6000):
    cases.append(make_case("random", [rand_param(i) for i in range(8)], rand_dirty(), rng.random() < 0.4))
cases = [c for c in cases if c is not None]

# full tone space would be 101^3; sample it more densely with a compact record (selector 3 payload only)
tone = []
for _ in range(20000):
    t, m, b = rng.randint(0, 100), rng.randint(0, 100), rng.randint(0, 100)
    p = list(DEFAULT); p[3], p[4], p[5] = t, m, b
    tone.append([t, m, b, A.payload(A.compute_fields(*p), 3).hex()])

db = []
for v in sorted(set(list(range(-2600, 2600, 7)) + [0, 499, 500, 501, -499, -500, -501, -1499, -1500, -1501, 1499, 1500,
                                                  127000, 126500, 126499, -2**31, 2**31 - 1]
                    + [rng.randint(-2**31, 2**31 - 1) for _ in range(300)])):
    db.append([v, A.db_to_param(v)])

with open(sys.argv[1], "w") as f:
    json.dump({"cases": cases, "tone": tone, "db_to_param": db}, f, separators=(",", ":"))
print("ampsim vectors: %d cases, %d tone, %d db_to_param, reference errors %d -> %s"
      % (len(cases), len(tone), len(db), errors, sys.argv[1]))
