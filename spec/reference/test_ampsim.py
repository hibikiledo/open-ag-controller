#!/usr/bin/env python3
"""Checks reference/ampsim.py against vectors captured from the original AGController code.
usage: python3 test_ampsim.py   (exit status 0 = all pass)"""
import json, os, sys
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
import ampsim

data = json.load(open(os.path.join(here, "vectors", "ampsim.json")))
n = ok = 0
word_total = word_bad = 0
maxdiff = 0
for v in data["vectors"]:
    n += 1
    good = True
    params = ampsim.clamp_params([ampsim.db_to_param(x) for x in v["db"]])
    if v["fields"] is not None and params != v["params"]:   # early return leaves stale state
        good = False
        print("PARAM MISMATCH", v["db"], params, v["params"])
    fields = ampsim.compute_fields(*params)
    for k, want in (v["fields"] or {}).items():
        got = fields[int(k, 16)]
        word_total += 1
        if got != want:
            word_bad += 1
            good = False
            d = abs(((got + 32768) & 0xFFFF) - ((want + 32768) & 0xFFFF))
            maxdiff = max(maxdiff, d)
            print("FIELD MISMATCH", v["kind"], params, k, got, want)
    dirty = [i for i in range(8) if v["dirty"] >> i & 1]
    msgs = [[c, p.hex()] for c, p in ampsim.messages(params, dirty=dirty, force=bool(v["force"]))]
    if v["ack"] != 0:                       # original stops after the first unacknowledged message
        msgs = msgs[:1]
    if msgs != v["msgs"]:
        good = False
        print("MESSAGE MISMATCH", v["kind"], params, v["dirty"], v["force"])
    ok += good
print("vectors: %d, passed: %d (%.2f%%)" % (n, ok, 100.0 * ok / n))
print("16-bit words compared: %d, mismatching: %d, max |diff|: %d LSB" % (word_total, word_bad, maxdiff))
sys.exit(0 if ok == n else 1)
