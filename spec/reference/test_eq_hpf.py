#!/usr/bin/env python3
"""Checks reference/eq_hpf.py against vectors/eq_hpf.json (ground truth from the original binary).
Usage: python3 test_eq_hpf.py        (exit status 0 = all vectors reproduced bit-exactly)"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import eq_hpf as E  # noqa: E402

V = json.load(open(os.path.join(HERE, "vectors", "eq_hpf.json")))
fails = []
counts = {}


def check(group, ok, vec, got):
    counts.setdefault(group, [0, 0])
    counts[group][0] += 1
    if ok:
        counts[group][1] += 1
    elif len(fails) < 20:
        fails.append((group, vec, got))


for v in V["designer"]:
    st, words = E.iir_design_words(v["type"], v["mode"], v["fs"], v["freq"], v["q"], v["gain"], v["scale"])
    ok = st == v["status"] and (st != 0 or words == v["words"])
    check("designer", ok, v, (st, words))

for v in V["band"]:
    st, info, words = E.eq_band_design(v["band"], v["type_param"], v["freq"], v["gain"], v["q"])
    ok = (st == v["status"] and words == v["words"] and info["ftype"] == v["eff_type"]
          and info["mode"] == v["mode"] and info["freq"] == v["eff_freq"]
          and info["q"] == v["eff_q"] and info["gain"] == v["eff_gain"])
    if ok and st == 0:      # record framing for both channels must be self-consistent
        for ch in (0, 1):
            adr, w, payload = E.eq_band_message(ch, v["band"], v["type_param"], v["freq"], v["gain"], v["q"])
            ok = ok and len(payload) == 4 + 2 * len(w) and payload[:2] == adr.to_bytes(2, "little")
    check("band", ok, v, (st, info, words))

for v in V["switch"]:
    _a, words, _p = E.switch_message(0, v["param_value"] != 0)
    check("switch", words == v["words"], v, words)

for v in V["ui"]:
    f, g, q, ft, b = v["freq"], v["gain"], v["q"], v["ft"], v["band"]
    fn = v["fn"]
    if fn == "normalizeEQQ":
        ok_, x = E.normalize_eq_q(f, g, q, ft, b)
        got = (int(ok_), f, g, x)
    elif fn == "normalizeEQGain":
        ok_, x = E.normalize_eq_gain(f, g, q, ft, b)
        got = (int(ok_), f, x, q)
    elif fn == "normalizeEQFrequency":
        ok_, x = E.normalize_eq_frequency(f, g, q, ft, b, v["prev_freq"])
        got = (int(ok_), x, g, q)
    else:
        got = (1,) + tuple(E.normalize_eq_from_filter_type(f, g, q, ft, b))
    check("ui", got == (v["ret"], v["out_freq"], v["out_gain"], v["out_q"]), v, got)

total = sum(c[0] for c in counts.values())
passed = sum(c[1] for c in counts.values())
for g, (n, p) in counts.items():
    print("%-9s %4d / %4d" % (g, p, n))
print("TOTAL     %4d / %4d  (%.2f%%)" % (passed, total, 100.0 * passed / total))
for f in fails:
    print("FAIL", f)
sys.exit(0 if passed == total else 1)
