"""Checks reference/session.py against vectors produced by the ORIGINAL binary (vectors/session.json).
Run: python3 -I test_session.py   (from the reference directory or anywhere)"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import session as S

d = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "vectors", "session.json")))
n = 0
for v in d["md3"]:
    assert S.calculate_md3(bytes.fromhex(v["in"])).hex() == v["out"], v
    assert v["guard"] == "eeeeeeee"                       # original writes exactly 32 bytes
    n += 1
for v in d["db_hash"]:
    db = S.ParameterDB()
    for pid, val, ret in v["set"]:
        r = db.set_value(pid, val, 8)
        assert r == ret, (pid, val, ret, r)
    assert db.value == v["values"] and db.dirty == v["dirty"]
    assert db.calculate_hash().hex() == v["hash"]
    assert S.hash_of_values(v["values"]).hex() == v["hash"]
    n += 1
db = S.ParameterDB()
for o in d["db_ops"]:
    op, pid, pid2, val, mask = o["op"], o["id"], o["id2"], o["v"], o["mask"]
    if op in ("setValue", "setValueWithLock"):
        r, out = db.set_value(pid, val, mask), -777
    elif op in ("value", "valueWithLock"):
        r, out = db.get_value(pid, mask); out = -777 if out is None else out
    elif op == "setDirty":
        r, out = db.set_dirty(pid, mask), -777
    elif op == "isDirty":
        r, out = int(db.is_dirty(pid, mask)), -777
    else:
        r, out = int(db.is_dirty_range(pid, pid2, mask)), -777
    assert (r, out) == (o["ret"], o["out"]), (o, r, out)
    n += 1
for v in d["version"]:
    assert S.make_version_string(v["in"]) == v["out"], v
    n += 1
# static-only rules: self-consistency examples (NOT verified against the original)
assert S.dsp_version_ok([0, 1, 0, 0]) and not S.dsp_version_ok([0, 1, 0, 1])
assert S.convert_to_short_model_name("Yamaha AG03MK2") == "AG03"
assert S.search_device(["IAC", "Yamaha AG06MK2"], ["Yamaha AG06MK2"]) == (0, 1, "Yamaha AG06MK2")
assert S.search_device(["Yamaha AG06MK2"], []) is None
assert S.search_device(["Yamaha AG06MK2 Port1", "Yamaha AG01"], ["Yamaha AG01", "Yamaha AG06MK2 Port1"])[2] == "Yamaha AG01"
print("OK: %d vectors from the original binary reproduced" % n)
