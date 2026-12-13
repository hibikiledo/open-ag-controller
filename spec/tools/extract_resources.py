#!/usr/bin/env python3
"""Extract the Qt resources (QML, SVG artwork, fonts, translations, factory presets) embedded in your own
installed copy of AGController.app, so a rebuild can reuse the artwork you already have a licence to use.

Usage:  python3 extract_resources.py [/Applications/AGController.app] [output_dir]

Needs the Xcode command line tools (uses `otool`). Works on the 1.0.2 x86_64 build; nothing is modified.
How it works: every Qt resource bundle is registered by a call
    qRegisterResourceData(3, tree, names, payload)
whose three pointers are loaded with rip-relative `leaq` instructions right before the call. The script reads those
addresses from the disassembly and walks the Qt rcc v3 tree (22-byte nodes; names are length+hash+UTF-16BE;
payload entries are 4-byte length + bytes, zlib-compressed when flag bit 0 is set).
"""
import os, re, struct, subprocess, sys, zlib

app = sys.argv[1] if len(sys.argv) > 1 else '/Applications/AGController.app'
out = sys.argv[2] if len(sys.argv) > 2 else 'agcontroller_resources'
binp = os.path.join(app, 'Contents', 'MacOS', 'AGController')
data = open(binp, 'rb').read()
BASE = 0x100000000  # __TEXT vmaddr; __TEXT file offset is 0
lines = subprocess.run(['otool', '-tV', binp], capture_output=True, text=True).stdout.split('\n')

regs = []
for i, l in enumerate(lines):
    if 'qRegisterResourceData' in l and 'callq' in l:
        vals = {}
        for j in range(max(0, i - 6), i):
            m = re.match(r'([0-9a-f]+)\s+leaq\s+(-?0x[0-9a-f]+)\(%rip\), %(\w+)', lines[j])
            if m:
                nxt = int(re.match(r'([0-9a-f]+)', lines[j + 1]).group(1), 16)
                vals[m.group(3)] = nxt + int(m.group(2), 16)
        if {'rsi', 'rdx', 'rcx'} <= set(vals):
            regs.append((vals['rsi'], vals['rdx'], vals['rcx']))

total = 0
for tree, names, payload in dict.fromkeys(regs):
    t, n, p = tree - BASE, names - BASE, payload - BASE

    def name_at(off):
        ln, = struct.unpack_from('>H', data, n + off)
        return data[n + off + 6:n + off + 6 + ln * 2].decode('utf-16-be')

    def walk(idx, path):
        global total
        o = t + idx * 22
        name_off, flags = struct.unpack_from('>IH', data, o)
        if flags & 2:  # directory
            cnt, first = struct.unpack_from('>II', data, o + 6)
            sub = path + ([name_at(name_off)] if idx else [])
            for c in range(cnt):
                walk(first + c, sub)
        else:
            _country, _lang, doff = struct.unpack_from('>HHI', data, o + 6)
            ln, = struct.unpack_from('>I', data, p + doff)
            blob = data[p + doff + 4:p + doff + 4 + ln]
            if flags & 1:
                blob = zlib.decompress(blob[4:])
            fp = os.path.join(out, *path, name_at(name_off))
            os.makedirs(os.path.dirname(fp), exist_ok=True)
            with open(fp, 'wb') as f:
                f.write(blob)
            total += 1

    walk(0, [])
print('extracted %d files to %s' % (total, out))
