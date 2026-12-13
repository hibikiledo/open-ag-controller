"""Decode a MIDI Monitor .mmon capture into a text trace (one SysEx per line)."""
import plistlib, sys
def load(path):
    p = plistlib.load(open(path, 'rb'))
    a = plistlib.loads(p['messageData'])
    o = a['$objects']
    out = []
    for uid in o[1]['NS.objects']:
        m = o[uid.data]
        cls = o[m['$class'].data]['$classname']
        ep = o[m['originatingEndpoint'].data]
        ep = ep if isinstance(ep, str) else str(ep)
        t = m['timeStampInNanos'] / 1e9
        if cls == 'SMSystemExclusiveMessage':
            d = o[m['data'].data]
            d = d if isinstance(d, bytes) else d.get('NS.bytes', b'')
            out.append((t, ep, bytes([0xF0]) + d + (b'\xF7' if m.get('wasReceivedWithEOX') else b'')))
        else:
            out.append((t, ep, bytes([m['statusByte']])))
    return out
if __name__ == '__main__':
    msgs = load(sys.argv[1]); t0 = msgs[0][0]
    for t, ep, b in msgs:
        if b == b'\xfe': continue
        d = 'RX' if ep.startswith('From') else 'TX'
        print(f'{t-t0:9.3f} {d} {len(b):3d} {b.hex(" ")}')
