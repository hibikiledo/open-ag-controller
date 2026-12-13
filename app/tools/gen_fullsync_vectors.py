"""Vectors for `agcheck fullsync` from reference/full_sync.py (itself checked against the real capture)."""
import sys, os, json, random, glob
root = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'spec')
sys.path.insert(0, os.path.join(root, 'reference'))
import full_sync as fs, params as pm
r = random.Random(7)
scenes = []
for f in sorted(glob.glob(os.path.join(root, 'data', 'presets', '*.csv'))) + glob.glob(os.path.join(root, 'capture', 'scene_*.csv')):
    text = open(f).read(); rows = pm.parse_csv(text)
    d = {}
    for k, v in zip(rows[0][1:], rows[1][1:]):
        if k in pm.ID_BY_KEY and v != '': d[pm.ID_BY_KEY[k]] = pm.csv_to_stored(v)
    scenes.append(d)
cases = []
def rnd_values():
    v = {}
    for s in r.sample(scenes, 4): v.update(s)
    for p in pm.PARAMS[1:]:
        if r.random() < 0.15:
            lo, hi, sc = p[pm.P_MIN], p[pm.P_MAX], p[pm.P_SCALE]
            v[p[0]] = r.randint(lo, max(lo, hi)) * sc if sc != 1 or p[3] not in ('PEQFrequency', 'PEQQ', 'COMPRatio') else v.get(p[0], 0)
    return v
for i in range(6000):
    v = rnd_values()
    force = r.random() < 0.25
    dirty = [] if force else r.sample(range(1, 82), r.choice([1, 1, 2, 3, 8, 30, 81]))
    model = r.choice(['Yamaha AG06MK2', 'Yamaha AG03MK2', 'Yamaha AG01', 'AG03', 'AG06'])
    try:
        out = fs.build(v, dirty, force, model)
    except Exception:
        continue
    cases.append({"values": [v.get(i, 0) for i in range(82)], "dirty": dirty, "force": force, "model": model,
                  "out": [[c, p.hex()] for c, p in out], "hash": fs.scene_hash(v).hex()})
json.dump(cases, open(sys.argv[1], 'w'))
print(len(cases), 'cases')
