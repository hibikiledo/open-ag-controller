"""Scenarios for `agcheck engine`, taken from the real capture in ../spec/capture. Usage: gen_engine_vectors.py out.json"""
import sys, os, json
root = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'spec')
sys.path.insert(0, os.path.join(root, 'reference')); sys.path.insert(0, os.path.join(root, 'capture'))
os.chdir(os.path.join(root, 'capture'))
import full_sync as fs
from decode_rascal import frames
fr = list(frames('ag-capture.mmon'))
tx = lambda a, b: [raw.hex() for t, d, raw, f in fr if d == 'TX' and a <= t < b]
before = fs.stored_from_csv(open('scene_before.csv').read())
after = fs.stored_from_csv(open('scene_after_moves.csv').read())
vals = lambda d: [d.get(i, 0) for i in range(82)]
sysinfo = {}
report = None
for t, d, raw, f in fr:
    if d == 'RX' and f and f['cmd_raw'] == 0x6F00: sysinfo[f['payload'][0]] = f['payload'].hex()
    if d == 'RX' and f and f['cmd_raw'] & 0xBFFF == 0x2041 and report is None and t > 107: report = raw.hex()
out = {"sysinfo": {str(k): v for k, v in sysinfo.items()}, "report": report, "scenarios": [
    {"name": "startup, hashes match", "values": vals(before), "deviceHash": fs.scene_hash(before).hex(),
     "overwrite": False, "expect": tx(106.9, 111)},
    {"name": "mismatch, forced full sync", "values": vals(before), "deviceHash": fs.scene_hash(after).hex(),
     "overwrite": True, "expect": tx(174.1, 178)},
]}
json.dump(out, open(sys.argv[1], 'w'))
print([len(s["expect"]) for s in out["scenarios"]], 'frames expected')
