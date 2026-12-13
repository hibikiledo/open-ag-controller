"""Vectors for `agcheck wire`, generated from the Python reference. Usage: gen_wire_vectors.py out.json"""
import sys, os, json, random
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'spec', 'reference'))
import rascal_wire as rw, session as ss
r = random.Random(1)
cases = []
cmds = list(rw.RX_TABLE) + [c | 0x4000 for c in rw.RX_TABLE] + [0x1234, 0x7777]
for i in range(4000):
    n = r.choice([0, 1, 2, 3, 6, 7, 8, 9, 32, 100, 436, 437, 438, 439, 600]) if i % 3 else r.randrange(0, 60)
    data = bytes(r.randrange(256) for _ in range(n))
    cmd = r.choice(cmds); seq = r.randrange(0x2000); dev = r.randrange(16)
    f = rw.encode_frame(cmd, rw.seq14(seq), data, dev)
    c = {"k": "frame", "cmd": cmd, "seq": seq, "dev": dev, "data": data.hex(), "frame": f.hex() if f else None,
         "pack": rw.pack7(data).hex()}
    if f:
        if r.random() < 0.2:
            f = bytearray(f); f[r.randrange(len(f))] = r.randrange(128); f = bytes(f)
            c["mut"] = f.hex()
        a = rw.accept(f)
        c["accept"] = None if a is None else {"cmd": a["cmd"], "seq": a["seq"], "len": a["len"], "payload": a["payload"].hex()}
    cases.append(c)
for i in range(2000):
    data = bytes(r.randrange(128) for _ in range(r.randrange(0, 80)))
    cases.append({"k": "unpack", "data": data.hex(), "out": rw.unpack7(data).hex()})
for raw in list(range(0, 2000)) + [r.randrange(65536) for _ in range(3000)] + [0x7FFF, 0x8000, 0xFFFF]:
    cases.append({"k": "meter", "raw": raw, "level": rw.meter_level(raw)})
for i in range(2000):
    data = bytes(r.randrange(256) for _ in range(r.choice([0, 1, 7, 8, 9, 300, 333])))
    cases.append({"k": "md3", "data": data.hex(), "hash": ss.calculate_md3(data).hex()})
for i in range(1000):
    v = [r.randrange(-2**31, 2**31) if r.random() < 0.5 else r.randrange(-150000, 20000001) for _ in range(82)]
    v[0] = 0
    cases.append({"k": "hash", "values": v, "hash": ss.hash_of_values(v).hex()})
for i in range(500):
    b = [r.choice([0, 1, 2, 9, 10, 15, 255]) for _ in range(4)]
    cases.append({"k": "ver", "b": b, "s": ss.make_version_string(b)})
for i in range(256):
    cases.append({"k": "sw", "b": i, "m": {str(k): v for k, v in rw.switch_bits(i).items()}})
for i in range(1500):
    p = bytes(r.randrange(256) for _ in range(r.choice([25, 27, 29, 30, 40])))
    if r.random() < 0.7: p = bytes([r.choice([10, 11])]) + p[1:]
    s = rw.parse_st_report(p)
    cases.append({"k": "st", "p": p.hex(), "n": s["n"], "meters": s["meters"], "switches": s["switches"], "footsw": s["footsw"]})
json.dump(cases, open(sys.argv[1], 'w'))
print(len(cases), 'cases')
