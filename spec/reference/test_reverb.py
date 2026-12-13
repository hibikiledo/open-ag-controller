#!/usr/bin/env python3
"""Checks reverb.py against vectors/reverb.json (ground truth from the original binary).
Usage: python3 test_reverb.py [-v]      exit status 0 = all vectors bit-exact."""
import json, os, sys
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
import reverb

doc = json.load(open(os.path.join(here, "vectors", "reverb.json")))
verbose = "-v" in sys.argv
ok = bad = 0
fail_by_tag = {}
for vec in doc["vectors"]:
    try:
        got = {str(g): p.hex() for g, p in reverb.all_group_payloads(vec["db"]).items()}
    except Exception as e:                      # an exception is a failure, not a crash
        got = {"error": repr(e)}
    if got == vec["groups"]:
        ok += 1
    else:
        bad += 1
        fail_by_tag[vec["tag"]] = fail_by_tag.get(vec["tag"], 0) + 1
        if verbose or bad <= 5:
            print("FAIL", vec["tag"], vec["db"])
            for g in vec["groups"]:
                if got.get(g) != vec["groups"][g]:
                    print("  group", g, "\n   want", vec["groups"][g], "\n   got ", got.get(g, got.get("error")))
# dirty-flag logic sanity (from the static table at 0x102B8B670)
assert reverb.groups_to_send((), False) == []
assert reverb.groups_to_send((), True) == [0, 1, 3, 4, 10]
assert reverb.groups_to_send((63,), False) == [0]
assert reverb.groups_to_send((62, 64), False) == [1, 10]
assert reverb.groups_to_send((59, 60, 61, 57), False) == [1, 3]
total = ok + bad
print("reverb vectors: %d/%d bit-exact (%.2f%%)" % (ok, total, 100.0 * ok / total))
if bad:
    print("failures by tag:", fail_by_tag)
sys.exit(1 if bad else 0)
