"""Reference implementation of the Yamaha "Rascal" SysEx wire protocol (AG01 / AG03MK2 / AG06MK2).
Python 3, stdlib only. See spec/parts/protocol-wire.md."""
import math
import struct

MODEL_ID = bytes([0x3E, 0x1C, 0x78, 0x00])
MAX_FRAME = 0x200
MAX_PAYLOAD = 437

CMD_RUNTIME_WRITE = 0x1000
CMD_RUNTIME_READ = 0x2000   # parsed by the app, never sent
CMD_HASH_WRITE = 0x1006
CMD_HASH_READ = 0x2006
CMD_HASH_COMMIT = 0x0008
CMD_SWITCH = 0x1030
CMD_GET_SW = 0x2030         # parsed, never sent
CMD_METER = 0x1040
CMD_ST_REPORT = 0x2041      # unsolicited notification
CMD_FOOTSW = 0x1050
CMD_GET_FOOTSW = 0x2050     # parsed, never sent
CMD_SYSINFO = 0x2F00
CMD_BYTES = 0x2F7F          # parsed, never sent
CMD_DSP_CMD = 0x300F        # parsed, never sent
CMD_CODEC_CTRL = 0x3010     # parsed, never sent

SYSINFO_MODEL, SYSINFO_MAIN_VER, SYSINFO_BOOT_VER, SYSINFO_DSP_VER = 0x10, 0x11, 0x12, 0x21

# cmd -> (type nibble required on receive, minLen)
RX_TABLE = {
    0x1000: (3, 1), 0x2000: (1, 4), 0x1006: (3, 1), 0x2006: (1, 32), 0x0008: (3, 1),
    0x300F: (1, 4), 0x3010: (1, 3), 0x1030: (3, 1), 0x2030: (1, 3), 0x1040: (3, 1),
    0x2041: (1, 25), 0x2F00: (1, 2), 0x2F7F: (1, 0), 0x1050: (3, 1), 0x2050: (1, 2),
}
ACK_CMDS = (0x0008, 0x1000, 0x1006, 0x1030, 0x1040, 0x1050)


# ---------------------------------------------------------------- packing
def pack7(data):
    out, acc, nb = bytearray(), 0, 0
    for b in data:
        acc |= b << nb
        nb += 8
        while nb >= 7:
            out.append(acc & 0x7F)
            acc >>= 7
            nb -= 7
    if nb:
        out.append(acc & 0x7F)
    return bytes(out)


def unpack7(data):
    out, acc, nb = bytearray(), 0, 0
    for b in data:
        acc |= (b & 0x7F) << nb
        old = nb
        nb += 7
        if old > 0:
            out.append(acc & 0xFF)
            acc >>= 8
            nb -= 8
    return bytes(out)


def seq14(n):
    """13-bit counter -> 16-bit value placed little-endian in the frame."""
    return (n & 0x7F) | ((n & 0x1F80) << 1)


def next_seq(n):
    return (n + 1) & 0x1FFF


# ---------------------------------------------------------------- frames
def encode_frame(cmd, seq, data=b"", dev=0):
    """Returns the SysEx frame, or None if it would exceed 512 bytes (original returns 0)."""
    typ = 1 if cmd & 0x1000 else 3
    body = pack7(data)
    if 12 + len(body) > MAX_FRAME:
        return None
    return (bytes([0xF0, 0x43, (typ << 4) | (dev & 0x0F)]) + MODEL_ID +
            bytes([seq & 0xFF, (seq >> 8) & 0xFF, cmd & 0xFF, (cmd >> 8) & 0xFF]) + body + b"\xF7")


def decode_frame(frame):
    """Generic decode: dict(type, dev, seq, cmd_raw, payload) or None if not a Rascal plain frame."""
    if len(frame) < 12 or frame[0] != 0xF0 or frame[1] != 0x43 or frame[-1] != 0xF7:
        return None
    typ, dev = frame[2] >> 4, frame[2] & 0x0F
    if typ not in (1, 2, 3) or frame[3:7] != MODEL_ID:
        return None
    return {"type": typ, "dev": dev, "seq": frame[7] | frame[8] << 8,
            "cmd_raw": frame[9] | frame[10] << 8, "payload": unpack7(frame[11:-1])}


def accept(frame):
    """Mimics the app's receive filter. Returns dict(cmd, seq, len, payload) or None (dropped)."""
    f = decode_frame(frame)
    if f is None:
        return None
    key = f["cmd_raw"] & 0xBFFF
    if key not in RX_TABLE:
        return None
    typ, minlen = RX_TABLE[key]
    n = 4 + len(f["payload"])
    if f["type"] != typ or minlen + 2 > n:
        return None
    return {"cmd": f["cmd_raw"] & 0x3FFF, "seq": f["seq"], "len": n, "payload": f["payload"]}


class StreamParser:
    """Byte-stream reassembly equivalent to MIDI_Parse_Recv_Byte for plain (type 1-3) frames."""

    def __init__(self):
        self.buf = None

    def feed(self, data):
        out = []
        for b in data:
            if b in (0xF0, 0xF7):
                if self.buf is not None:
                    r = accept(bytes(self.buf) + b"\xF7")
                    if r:
                        out.append(r)
                self.buf = bytearray([0xF0]) if b == 0xF0 else None
            elif self.buf is not None:
                self.buf.append(b)
        return out


# ---------------------------------------------------------------- request builders (payloads)
def req_sysinfo(sub):
    return CMD_SYSINFO, struct.pack("<I", sub)

def req_model_name():   return req_sysinfo(SYSINFO_MODEL)
def req_main_version(): return req_sysinfo(SYSINFO_MAIN_VER)
def req_dsp_version():  return req_sysinfo(SYSINFO_DSP_VER)
def req_get_hash():     return CMD_HASH_READ, b""
def req_hash_commit():  return CMD_HASH_COMMIT, b""

def req_write_hash(h):
    assert len(h) == 32
    return CMD_HASH_WRITE, bytes(h)

def req_level_meter(on):
    return CMD_METER, bytes([1 if on else 0])

def req_switch(index, on):
    """index 0..3 -> RascalParameterDB ids 0x4C, 0x4D, 0x4B, 0x42."""
    return CMD_SWITCH, bytes([index, 1 if on else 0])

def req_footsw_func(value):
    return CMD_FOOTSW, bytes([0x10, value & 0xFF])

def runtime_record(addr, values):
    assert 1 <= len(values) <= 10
    return struct.pack("<HH", addr & 0xFFFF, len(values) - 1) + b"".join(struct.pack("<H", v & 0xFFFF) for v in values)

def req_runtime_write(records):
    """records: iterable of (addr, [u16 values]) ; values are split into chunks of 10."""
    out = b""
    for addr, values in records:
        out += runtime_record(addr, values)
    return CMD_RUNTIME_WRITE, out


# ---------------------------------------------------------------- response parsers
def parse_response(cmd, p):
    """cmd = masked command (accept()['cmd']), p = decoded payload. Returns a dict with 'variant'."""
    g = lambda i: p[i] if i < len(p) else 0
    if cmd in ACK_CMDS:
        return {"variant": "CmdValAck", "ack": g(0)}
    if cmd == 0x2000:
        addr, n1 = struct.unpack_from("<HH", p.ljust(4, b"\0"))
        raw = p[4:4 + 2 * (n1 + 1)]
        return {"variant": "CmdValRuntimeR", "addr": addr, "values": [raw[i] | raw[i + 1] << 8 for i in range(0, len(raw) - 1, 2)]}
    if cmd == 0x2006:
        return {"variant": "CmdValHashR", "hash": bytes(p[:32])}
    if cmd in (0x2030, 0x3010):
        return {"variant": "CmdValGetSw" if cmd == 0x2030 else "CmdValCodecCtrl", "bytes": bytes([g(0), g(1), g(2)])}
    if cmd == 0x2050:
        return {"variant": "CmdValGetFootSw", "bytes": bytes([g(0), g(2)])}
    if cmd == 0x300F:
        n = g(2) | g(3) << 8
        return {"variant": "CmdValDspCmd", "b0": g(0), "b1": g(1), "data": bytes(p[4:4 + n])}
    if cmd == 0x2041:
        return parse_st_report(p)
    if cmd == 0x2F00:
        return parse_sysinfo(p)
    return {"variant": "CmdValByte", "data": bytes(p)}


def parse_sysinfo(p):
    sub = (p[0] | p[1] << 8) if len(p) >= 2 else 0
    d = p[2:]
    r = {"variant": "CmdValSysInfo", "sub": sub}
    if sub == 0x10:
        r.update(kind="Model", data=bytes(d[:16]), text=bytes(d[:16]).split(b"\0")[0].decode("latin-1"))
    elif sub in (0x11, 0x12):
        r.update(kind="AppVer" if sub == 0x11 else "BootVer", data=bytes(d[:8]),
                 text=bytes(d[:8]).split(b"\0")[0].decode("latin-1"))
    elif sub == 0x21:
        r.update(kind="DspVer", data=bytes(d[:4]), text=dsp_version_string(d[:4]) if len(d) >= 4 else None)
    elif sub in (0x00, 0x80, 0xFF80):
        r.update(kind={0: "Sense", 0x80: "EEPROM", 0xFF80: "ModEEPROM"}[sub], value=d[0] if d else 0)
    elif sub == 0x81:
        a, b = struct.unpack_from("<HI", d.ljust(6, b"\0"))
        r.update(kind="RunningSt", a=a, b=b)
    else:
        r.update(kind="Byte", data=bytes(p))
    return r


def dsp_version_string(b):
    if b[0]:
        return "V%X%X.%X%X" % (b[0], b[1], b[2], b[3])
    return "V%X.%X%X" % (b[1], b[2], b[3])


def parse_st_report(p):
    g = lambda i: p[i] if i < len(p) else 0
    n = g(0)
    meters = [g(2 + 2 * i) | g(3 + 2 * i) << 8 for i in range(n)]
    base = 25 if n == 11 else 23
    return {"variant": "CmdValStReport", "n": n, "b1": g(1), "meters": meters,
            "st0": g(22), "switches": g(base), "st2": g(base + 1), "footsw": g(base + 2)}


def meter_level(raw):
    """u16 meter word -> 0..126 as stored in MeterPool."""
    if raw == 0:
        return 0
    if raw & 0x8000:
        return 126
    db = 20.0 * math.log10(raw / 32767.0)
    if db <= -126.0:
        return 0
    t = int(-0.5 - db) & 0xFF
    return 126 - t if t <= 126 else 126


def switch_bits(sw):
    """Front-panel switch byte -> {RascalParameterDB id: value (0 or 1000)}; bit2 fans out to four ids."""
    v = lambda bit: 1000 * ((sw >> bit) & 1)
    return {0x4C: v(0), 0x4D: v(1), 0x05: v(2), 0x0B: v(2), 0x03: v(2), 0x4B: v(2), 0x42: v(3)}
