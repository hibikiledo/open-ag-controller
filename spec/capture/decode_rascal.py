"""Decode ag-capture.mmon into Rascal frames using the reference codec. Usage: decode_rascal.py [--meters]"""
import sys, struct
sys.path.insert(0, '../reference')
import rascal_wire as rw
from decode_capture import load
def records(p):
    out, i = [], 0
    while i + 4 <= len(p):
        addr, n = struct.unpack_from('<HH', p, i); n += 1
        ws = struct.unpack_from('<%dH' % n, p, i + 4); i += 4 + 2 * n
        out.append((addr, list(ws)))
    return out, p[i:]
def frames(path):
    msgs = load(path); t0 = msgs[0][0]
    for t, ep, b in msgs:
        if b == b'\xfe': continue
        f = rw.decode_frame(b)
        yield t - t0, ('RX' if ep.startswith('From') else 'TX'), b, f
if __name__ == '__main__':
    meters = '--meters' in sys.argv
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    for t, d, b, f in frames(args[0] if args else 'ag-capture.mmon'):
        if f is None:
            print(f'{t:9.3f} {d} raw {b.hex(" ")}'); continue
        cmd = f['cmd_raw']; p = f['payload']
        if cmd & 0xBFFF == 0x2041 and not meters: continue
        s = f'{t:9.3f} {d} t{f["type"]} seq={f["seq"]:04x} cmd={cmd:04x} '
        if d == 'TX' and cmd == 0x1000:
            recs, rest = records(p)
            s += ' '.join(f'[{a:04x}:' + ' '.join(f'{w:04x}' for w in ws) + ']' for a, ws in recs)
            if rest: s += ' rest=' + rest.hex()
        else:
            s += p.hex(' ')
        print(s)
