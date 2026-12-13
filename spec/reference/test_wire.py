#!/usr/bin/env python3
"""Checks rascal_wire.py against vectors produced by the ORIGINAL AGController code.
Run: python3 -I test_wire.py"""
import json, os, sys
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
import rascal_wire as rw

vec = json.load(open(os.path.join(here, "vectors", "wire.json")))
ok = bad = 0
def check(name, cond, detail=""):
    global ok, bad
    if cond: ok += 1
    else:
        bad += 1
        print("FAIL", name, detail)

parser = rw.StreamParser()
for v in vec:
    if v["kind"] == "tx":
        data = bytes.fromhex(v["data"]); want = bytes.fromhex(v["frame"])
        got = rw.encode_frame(v["cmd"], v["seq14"], data)
        check("tx:" + v["name"], (got or b"") == want and len(got or b"") == v["ret"])
        if got:
            d = rw.decode_frame(got)
            check("tx-roundtrip:" + v["name"], d and d["payload"] == data and d["seq"] == v["seq14"] and d["cmd_raw"] == v["cmd"])
    else:
        res = parser.feed(bytes.fromhex(v["frame"]))
        o = v["result"]
        check("rx-count:" + v["name"], len(res) == v["calls"], "%d vs %d" % (len(res), v["calls"]))
        if not res or o is None:
            continue
        r = res[-1]; name = "rx:" + v["name"]
        check(name + ":hdr", (r["cmd"], r["seq"], r["len"]) == (o["cmd"], o["seq"], o["len"]))
        p = rw.parse_response(r["cmd"], r["payload"]); val = bytes.fromhex(o["val"]); arr = bytes.fromhex(o["arr"])
        short = "short" in v["name"] or v["name"] in ("ack_empty", "hash_30", "streport_23")  # stale-buffer cases
        if short:
            continue
        c = r["cmd"]
        if c in rw.ACK_CMDS: check(name, p["ack"] == val[0])
        elif c == 0x2000:
            check(name, p["addr"] == val[0] | val[1] << 8 and b"".join(x.to_bytes(2, "little") for x in p["values"]) == arr)
        elif c == 0x2006: check(name, p["hash"] == arr)
        elif c in (0x2030, 0x3010): check(name, p["bytes"] == val[:3])
        elif c == 0x2050: check(name, p["bytes"] == val[:2])
        elif c == 0x300F: check(name, (p["b0"], p["b1"]) == (val[0], val[1]) and p["data"] == arr)
        elif c == 0x2041:
            st = bytes.fromhex(o["st"])
            check(name, p["n"] == val[0] and p["b1"] == val[1] and b"".join(x.to_bytes(2, "little") for x in p["meters"]) == arr
                  and (p["st0"], p["switches"], p["st2"], p["footsw"]) == tuple(st))
        elif c == 0x2F00:
            inner = bytes.fromhex(o["inner"])
            if p["kind"] in ("Model", "AppVer", "BootVer", "DspVer"): check(name, p["sub"] == o["sub"] and p["data"] == inner)
            elif p["kind"] == "RunningSt": check(name, p["a"] == int.from_bytes(inner[:2], "little") and p["b"] == int.from_bytes(inner[4:8], "little"))
            else: check(name, p["value"] == inner[0])

# self-consistency (not ground truth): pack/unpack for all lengths
import random
rnd = random.Random(1)
for n in range(0, 438):
    d = bytes(rnd.randrange(256) for _ in range(n))
    check("selfpack%d" % n, rw.unpack7(rw.pack7(d)) == d)
ntx = sum(1 for v in vec if v["kind"] == "tx"); nrx = len(vec) - ntx
print("vectors from original code: %d tx frames, %d rx parser cases" % (ntx, nrx))
print("checks passed: %d, failed: %d" % (ok, bad))
sys.exit(1 if bad else 0)
