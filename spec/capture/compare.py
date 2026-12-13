"""Diff the frames AG Controller really sent (ag-capture.mmon) against the reference code."""
import sys
sys.path.insert(0, '../reference')
import full_sync as fs, rascal_wire as rw
from decode_rascal import frames
tx = [(t, f) for t, d, b, f in frames('ag-capture.mmon') if d == 'TX' and f]
rx = [(t, f) for t, d, b, f in frames('ag-capture.mmon') if d == 'RX' and f]
before = fs.stored_from_csv(open('scene_before.csv').read())
after = fs.stored_from_csv(open('scene_after_moves.csv').read())
def window(a, b):
    return [(f['cmd_raw'], f['payload']) for t, f in tx if a <= t < b and f['cmd_raw'] in (0x1000, 0x1030, 0x1050)]
def diff(name, got, exp):
    bad = sum(1 for g, e in zip(got, exp) if g != e) + abs(len(got) - len(exp))
    print(f'{name}: captured {len(got)} frames, reference {len(exp)}, mismatching {bad}')
    for i, (g, e) in enumerate(zip(got, exp)):
        if g != e:
            print(f'  #{i} got {g[0]:04x} {g[1].hex()}\n  #{i} exp {e[0]:04x} {e[1].hex()}')
    return bad
bad = 0
hashes = [f['payload'] for t, f in tx if f['cmd_raw'] == 0x1006]
dev = [f['payload'] for t, f in rx if f['cmd_raw'] == 0x6006]
print('hash(before) matches device hash at first connect:', fs.scene_hash(before) == dev[0])
print('hash written after startup sync == hash(before):', hashes[0] == fs.scene_hash(before))
print('hash written after control moves == hash(after):', hashes[1] == fs.scene_hash(after))
print('hash written after forced sync == hash(before):', hashes[2] == fs.scene_hash(before))
bad += sum(not x for x in (fs.scene_hash(before) == dev[0], hashes[0] == fs.scene_hash(before), hashes[1] == fs.scene_hash(after), hashes[2] == fs.scene_hash(before)))
bad += diff('startup sync (non-zero params dirty)', window(107, 111), fs.build(before, {p for p, v in before.items() if v != 0}))
bad += diff('forced full sync', window(174, 178), fs.build(before, force=True))
moves = window(111, 165)
last = {}
for cmd, p in moves: last[p[:2]] = (cmd, p)
exp = fs.build(after, {p for p in after if after[p] != before.get(p, 0)})
bad += diff('control moves (final value per address)', sorted(last.values()), sorted(exp))
print('RESULT:', 'ALL MATCH' if bad == 0 else f'{bad} MISMATCHES')
