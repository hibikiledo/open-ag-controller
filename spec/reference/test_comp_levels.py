#!/usr/bin/env python3
"""Checks comp_levels.py against vectors recorded from the original AGController code.
Usage: python3 test_comp_levels.py [-v]"""
import json, os, struct, sys
from collections import Counter
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import comp_levels as cl

hd = lambda h: struct.unpack(">d", bytes.fromhex(h))[0]
dh = lambda x: struct.pack(">d", float(x)).hex()


def close(a_hex, b):
    """Doubles: bit-exact, or within 4 ulp-ish relative error (libm exp10 vs pow)."""
    a = hd(a_hex)
    return a == b or abs(a - b) <= 1e-15 * max(abs(a), abs(b))


def run_sync(fn, i):
    db = cl.ParamDB()
    db.values = {int(k): v for k, v in i["values"].items()}
    db.dirty = {int(k): v for k, v in i["dirty"].items()}
    msgs = []

    def send(cmd, payload):
        idx = len(msgs)
        msgs.append([cmd, payload.hex()])
        return not (i["fail_kind"] and idx == i["fail_at"])
    st = cl.SwitchState()
    if fn == "sync_comp":
        ret = cl.sync_comp_params(db, i["force"], send)
    elif fn == "sync_pan":
        ret = cl.sync_pan_levels(db, i["force"], send)
    elif fn == "sync_sw":
        ret = cl.sync_switch_states(db, i["force"], send, st)
    else:
        ret = cl.sync_foot_sw_func(db, i["force"], send, i["model"])
    return {"ret": int(ret), "msgs": msgs, "dirty_after": {k: db.dirty.get(int(k), 0) for k in i["dirty"]},
            "notify_mask": st.notify_mask}


def check(v):
    fn, i, o = v["fn"], v["in"], v["out"]
    if fn.startswith("sync_"):
        return run_sync(fn, i) == o
    if fn == "drc":
        err, c = cl.drc_coef_maker(i["shift"], i["thr"], hd(i["ratio_inv"]), hd(i["gain"]), i["attack"], i["hold"], hd(i["release"]))
        return err == o["ret"] and (err != 0 or c == o["coef"])
    if fn == "comp_normalise":
        # feed the struct fields directly (the DB-integer front end is covered by sync_comp)
        thr = int(cl._snap(float(i["thr"]), -90.0, 0.0, 1.0))
        gain = cl._snap(hd(i["gain"]), -74.7, 18.0, 0.1)
        att = int(cl._snap(float(i["attack"]), 0.0, 100.0, 1.0))
        ratio, _ = cl.search_value(hd(i["ratio"]), cl.RATIO_TABLE)
        rel, _ = cl.search_value(hd(i["release"]), cl.RELEASE_TABLE)
        if gain != 0.0 and ratio == 1.0:
            gain = 0.0
        return (thr, dh(ratio), dh(gain), min(att, 100), dh(min(rel, 15800.0))) == (o["thr"], o["ratio"], o["gain"], o["attack"], o["release"])
    if fn == "panpot":
        x = cl.pan_left(i["pan"])
        return dh(x) == o["v"] and (cl.gain_dsp(x) & 0xFFFFFFFF) == (o["dsp"] & 0xFFFF if o["dsp"] == -1 else o["dsp"])
    if fn == "db2lin":
        x = cl.db_to_lin(hd(i["db"]))
        return close(o["v"], x) and cl.level_dsp(x) == (o["dsp"] & 0xFFFF)
    if fn == "gain_dsp":
        return cl.gain_dsp(hd(i["x"])) == (o["dsp"] & 0xFFFF)
    if fn == "level_dsp":
        return cl.level_dsp(hd(i["x"])) == (o["dsp"] & 0xFFFF)
    if fn == "switch_dsp":
        return cl.switch_dsp(i["on"] != 0) == o["dsp"]
    if fn == "search":
        val, idx = cl.search_value(hd(i["x"]), cl.RATIO_TABLE if i["table"] == "ratio" else cl.RELEASE_TABLE)
        return dh(val) == o["v"] and idx == o["idx"]
    if fn in ("normalize_thr", "normalize_ratio", "normalize_gain"):
        if fn == "normalize_thr":
            st, ch, new = cl.normalize_comp_threshold(i["ratio_idx"], i["gain_mdb"], i["thr_db"])
        elif fn == "normalize_ratio":
            st, ch, new = cl.normalize_comp_ratio(i["thr_idx"], i["gain_mdb"], i["ratio_idx"])
        else:
            st, ch, new = cl.normalize_comp_gain(i["ratio_idx"], i["thr_idx"], i["gain_mdb"])
        return (st & 0xFFFFFFFF) == (o["ret"] & 0xFFFFFFFF) and int(ch) == o["changed"] and (not ch or new == o["out"])
    if fn == "comp_curve":
        y = cl.comp_curve(*(hd(i[k]) for k in ("threshold", "slope", "knee", "gain", "x")))
        return close(o["y"], y)
    raise ValueError(fn)


def main():
    doc = json.load(open(os.path.join(HERE, "vectors", "comp_levels.json")))
    t = doc["tables_from_original"]
    tab_ok = ([dh(x) for x in cl.RATIO_TABLE] == t["ratio_table"] and cl.RELEASE_TABLE == t["release_table"]
              and [dh(x) for x in cl.LEVEL_TABLE] == t["level_table"])
    print("constant tables identical to the original's runtime tables:", tab_ok)
    tot, ok = Counter(), Counter()
    for n, v in enumerate(doc["vectors"]):
        tot[v["fn"]] += 1
        try:
            good = check(v)
        except Exception as e:      # a crash is a failure
            good = False
            if "-v" in sys.argv:
                print("EXC", n, v["fn"], repr(e))
        ok[v["fn"]] += good
        if not good and "-v" in sys.argv:
            print("FAIL", n, json.dumps(v)[:600])
    for k in sorted(tot):
        print("%-16s %4d / %4d" % (k, ok[k], tot[k]))
    print("TOTAL %d / %d" % (sum(ok.values()), sum(tot.values())))
    return 0 if tab_ok and ok == tot else 1


if __name__ == "__main__":
    sys.exit(main())
