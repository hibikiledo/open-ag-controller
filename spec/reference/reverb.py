#!/usr/bin/env python3
"""Reference implementation of the AG Controller (v1.0.2) reverb coefficient path.

Engineering parameters -> DSP coefficient / delay-address words -> payload bytes of the
"write DSP words" messages (command 0x1000) that RASCAL::SyncThread::syncReverbParams sends.

Written from the specification in ../parts/dsp-reverb.md (no code was copied; the
constant tables live in reverb_tables.json).  Python 3, standard library only.

Quick use:
    import reverb
    msgs = reverb.sync_messages(reverb.db_from_engineering(
        rev_time=2.8, diffusion=10, hpf=20, lpf=10000, rev_delay=3.2, density=4,
        er_balance=99, initial_delay=15.8, high_damp=7, fb_level=64), force=True)
    for cmd, payload in msgs: print(hex(cmd), payload.hex())
"""
import json
import os
import struct

_HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(_HERE, "reverb_tables.json")) as _f:
    _T = json.load(_f)


def _f32_table(name):
    return [struct.unpack(">f", bytes.fromhex(b))[0] for b in _T[name]["bits"]]


TAN_48K = _f32_table("prg_up_tTanFc48000")      # tan(pi*f/48000) per frequency index
TAN_25K = _f32_table("prg_up_tTanFc25000")      # table the original selects for fs = 24000
POW_FIL = _f32_table("prg_up_tPowFil")          # 10^(dB/20) gain table, index 24 = 1.0
WET2 = _T["prg_up_tWet2"]["values"]             # int16 square-law level curve, index 0..128
DLY200 = _T["prg_up_tDly200"]["values"]         # delay in 0.1 ms units per delay index
COMB_G30 = _T["up_tRevCombG30"]["values"]
HD4 = _T["up_tHd4"]["values"]
COMB_DLY3 = _T["up_tRevCombDly3"]["values"]
APF_TBL3 = _T["up_tRevApfTbl3"]["values"]
APF_DENSITY6 = _T["up_t6ApfDensity"]["values"]
FIX_PRM = _T["up_tRevFixPrm"]["values"]
REC_TC = _T["up_tRecTC"]["values"]
REV_GAIN = _T["up_tRevGain"]["values"]
REV_DIF = _T["up_tRevDif"]["values"]            # diffusion spread in 0.01 ms units
REV_ER = _T["up_tRevEr"]["values"]
ROOM = _T["up_tRoom"]["values"]
TYPE_ROW = _T["rev_type_to_fixprm_row"]["values"]

REV_TIME_TABLE = _T["ui_value_tables"]["rev_time_s"]
INITIAL_DELAY_TABLE = _T["ui_value_tables"]["initial_delay_ms"]
HPF_TABLE = _T["ui_value_tables"]["hpf_hz"]
LPF_TABLE = _T["ui_value_tables"]["lpf_hz"]
REV_DELAY_TABLE = _T["ui_value_tables"]["rev_delay_ms"]
RANGES = {k: v for k, v in _T["ui_ranges"].items() if not k.startswith("_")}

# ---------------------------------------------------------------------------------------------
# Fixed configuration used by the app
# ---------------------------------------------------------------------------------------------
SAMPLE_RATE = 48000
EFFECT_TYPE = 0            # U5M_REV3_HALL1 (the app never selects U5M_REV3_PLATE = 7)
DS_BUF_FIRST = 0x0400      # first word of the down-sampled delay memory given to the reverb
DS_BUF_LAST = 0x37FF       # last word (must be odd)
CMD_WRITE_WORDS = 0x1000   # first argument of MIDI_Send_Rascal_SysEx_Msg_Sync_s

# Parameter slots in the order syncReverbParams reads them from RascalParameterDB.
#            (param id, key)
SLOTS = [
    (55, "rev_time"),
    (56, "diffusion"),
    (62, "initial_delay"),
    (57, "hpf"),
    (58, "lpf"),
    (59, "rev_delay"),
    (60, "density"),
    (61, "er_balance"),
    (63, "high_damp"),
    (64, "fb_level"),
]
PARAM_IDS = [s[0] for s in SLOTS]
KEYS = [s[1] for s in SLOTS]
# slot -> message group it triggers.  Slots 0,1,3,4,9 own a group; the others piggy-back.
_OWN_GROUP = {0: 0, 1: 1, 3: 3, 4: 4, 9: 10}
_DIRTY_REMAP = {2: 1, 5: 1, 6: 1, 7: 1, 8: 0}
GROUP_ORDER = [0, 1, 3, 4, 10]


# ---------------------------------------------------------------------------------------------
# small numeric helpers
# ---------------------------------------------------------------------------------------------
def _f32(x):
    """Round a Python float to IEEE-754 single precision (the original works in float32)."""
    return struct.unpack("<f", struct.pack("<f", x))[0]


def _s16(x):
    x &= 0xFFFF
    return x - 0x10000 if x & 0x8000 else x


def _u16(x):
    return x & 0xFFFF


def _u32(x):
    return x & 0xFFFFFFFF


def cal_dly10(fs, tenth_ms):
    """Delay given in 0.1 ms units -> samples (truncating fixed point)."""
    if fs > 48000:
        k = 0x5000
    elif fs > 44100:
        k = 0x4CCC
    elif fs > 32000:
        k = 0x468F
    elif fs > 25000:
        k = 0x3333
    elif fs > 22050:
        k = 0x2800
    elif fs > 11025:
        k = 0x2347
    else:
        k = 0x11A3
    return _u32(k * tenth_ms) >> 12


def cal_dly100(fs, hundredth_ms):
    """Delay given in 0.01 ms units -> samples (truncating fixed point)."""
    if fs > 48000:
        k = 0x8000
    elif fs > 44100:
        k = 0x7AE1
    elif fs > 32000:
        k = 0x70E5
    elif fs > 25000:
        k = 0x51EB
    elif fs > 22050:
        k = 0x4000
    elif fs > 11025:
        k = 0x3872
    else:
        k = 0x1C39
    return _u32(k * hundredth_ms) >> 16


def cal_fb(scale, fb):
    """Feedback level: (fb - 64) * scale as a signed 16-bit word."""
    return _u16((fb - 64) * scale)


# ---------------------------------------------------------------------------------------------
# parameter conditioning (what the app does between the parameter DB and the DSP calc)
# ---------------------------------------------------------------------------------------------
def _clamp_step(x, lo, hi, step):
    if not (x >= lo and hi >= x):
        return lo if lo > x else hi
    xs = x * 100.0
    xi = int(xs + (-0.5 if xs < 0 else 0.5))
    si = int(step * 100.0 + 0.5)
    rem = abs(xi) % si
    if xi < 0:
        rem = -rem
    if rem == 0:
        return x
    xi = xi - rem + (si if rem >= si // 2 else 0)
    return xi / 100.0


def _nearest_index(x, table):
    """Index of the nearest table entry; ties go to the larger entry; out of range clamps."""
    n = len(table)
    if table[0] >= x:
        return 0
    for i in range(1, n):
        if table[i] >= x:
            if table[i] == x:
                return i
            return i if (table[i] - x) <= (x - table[i - 1]) else i - 1
    return n - 1


def db_from_engineering(rev_time, diffusion, hpf, lpf, rev_delay, density, er_balance,
                        initial_delay, high_damp, fb_level):
    """Engineering values (as in the preset CSVs) -> dict {param id: RascalParameterDB int}.
    The DB stores value * 1000 as an integer."""
    v = dict(rev_time=rev_time, diffusion=diffusion, hpf=hpf, lpf=lpf, rev_delay=rev_delay,
             density=density, er_balance=er_balance, initial_delay=initial_delay,
             high_damp=high_damp, fb_level=fb_level)
    return {pid: int(round(v[key] * 1000)) for pid, key in SLOTS}


def condition_params(db):
    """db: {param id: int} or a sequence of 10 ints in SLOTS order.
    Returns the index-level parameter set used by the DSP calculation."""
    if isinstance(db, dict):
        raw = [db[pid] for pid in PARAM_IDS]
    else:
        raw = list(db)
    val = {k: float(i) * 0.001 for k, i in zip(KEYS, raw)}
    p = {}
    p["rev_time_idx"] = _nearest_index(val["rev_time"], REV_TIME_TABLE)
    p["initial_delay_idx"] = _nearest_index(val["initial_delay"], INITIAL_DELAY_TABLE)
    p["hpf_idx"] = _nearest_index(val["hpf"], HPF_TABLE)
    p["lpf_idx"] = 34 + _nearest_index(val["lpf"], LPF_TABLE)
    p["rev_delay_idx"] = _nearest_index(val["rev_delay"], REV_DELAY_TABLE)
    for key in ("diffusion", "density", "er_balance", "high_damp", "fb_level"):
        lo, hi, step = RANGES[key]
        p[key] = int(_clamp_step(val[key], lo, hi, step))    # truncation toward zero
    return p


# ---------------------------------------------------------------------------------------------
# first-order IIR (HPF / LPF / comb damping filter), Q14 coefficients
# ---------------------------------------------------------------------------------------------
def iir_first_order(fs, kind, freq_idx, gain_idx=0x40):
    """Returns (b0, b1, a1) as unsigned 16-bit words (Q14, two's complement).
    kind: 'lpf' or 'hpf'.  All arithmetic is IEEE single precision, as in the original."""
    if fs == 48000:
        k = TAN_48K[freq_idx]
    elif fs == 24000:
        k = TAN_25K[freq_idx]
    else:
        raise ValueError("only fs 48000 / 24000 occur in this application")
    g = POW_FIL[gain_idx - 40]
    one = 1.0
    inv = _f32(one / _f32(k + one))
    one_minus = _f32(one - k)
    if kind == "lpf":
        b0 = _f32(_f32(k * g) * inv)
        b1 = b0
    elif kind == "hpf":
        b0 = _f32(g * inv)
        b1 = -b0
    else:
        raise ValueError(kind)
    a1 = _f32(one_minus * inv)

    scale = 16384.0          # (16 >> 1) * 2048 for both the b and the a coefficients
    p0 = _f32(scale * b0)
    p1 = _f32(scale * b1)
    p2 = _f32(scale * a1)

    def half(x):
        return -0.5 if x < 0.0 else 0.5

    r0 = _f32(half(b0) + p0)
    r1 = _f32(half(b1) + p1)
    r2 = _f32(half(a1) + p2)
    e0 = _f32(float(_s16(int(r0))) - p0)
    e1 = _f32(float(_s16(int(r1))) - p1)
    s = _f32(e0 + e1)
    # keep b0+b1 (DC / Nyquist gain) from drifting by more than half an LSB
    if s < -0.5:
        if e1 >= e0:
            r0 = _f32(r0 + 1.0)
        else:
            r1 = _f32(r1 + 1.0)
    elif s > 0.5:
        if e0 > e1:
            r0 = _f32(r0 - 1.0)
        else:
            r1 = _f32(r1 - 1.0)
    return _u16(int(r0)), _u16(int(r1)), _u16(int(r2))


# ---------------------------------------------------------------------------------------------
# delay-memory address helpers
# ---------------------------------------------------------------------------------------------
def _even_up(n):
    return n + (n & 1)


def ds_offset(delay, length):
    """Offset of a tap inside one section of the interleaved (2x down-sampled) delay memory."""
    if length & 1 or not delay < length:
        raise AssertionError("getOfstInDsDelayBuf precondition")
    half = length >> 1
    return 2 * (delay - half) if delay >= half else 2 * delay + 1


# ---------------------------------------------------------------------------------------------
# the coefficient calculation
# ---------------------------------------------------------------------------------------------
def compute(p, fs=SAMPLE_RATE, effect_type=EFFECT_TYPE):
    """p: result of condition_params().  Returns a dict with every computed word group."""
    row = FIX_PRM[TYPE_ROW[effect_type]]
    er_row, comb_row, apf_row = row[0], row[1], row[3]
    c = {}

    # ---- input filters (run at 48 kHz) ---------------------------------------------------
    c["hpf"] = list(iir_first_order(fs, "hpf", p["hpf_idx"]))
    c["lpf"] = list(iir_first_order(fs, "lpf", p["lpf_idx"]))

    # ---- feedback level ------------------------------------------------------------------
    c["fb"] = cal_fb(500, p["fb_level"])

    # ---- comb gains: reverb time + high damp (damping filter designed for fs/2) ----------
    damp_b0, _damp_b1, damp_a1 = iir_first_order(fs >> 1, "lpf", HD4[p["high_damp"]])
    tc = REC_TC[_u16(p["rev_time_idx"] + 3)] - 56
    tc = ((tc + 128) & 0xFF) - 128                      # signed 8-bit
    comb = []
    for i in range(4):
        code = COMB_G30[comb_row][i]
        if code == 0:
            gain, lvl = 0, REV_GAIN[0][1]
            comb.append([_u16(_s16(lvl) >> 1) if lvl < 0x8000 else _u16(_u32(_s16(lvl)) >> 1), 0, 0, 0])
            continue
        idx = min(code + tc, 255)
        if idx < 0:
            idx = 0
        g, lvl = REV_GAIN[idx]
        gain = _u16(int(_f32(_f32(float(g) * float(_s16(damp_b0))) * _f32(2.0 ** -15))))
        comb.append([_u16(_u32(_s16(lvl)) >> 1), gain, gain, damp_a1])
    c["comb"] = comb                                    # 4 x [out level, g*b0, g*b0, a1]

    # ---- all-pass coefficients (density selects which of the 6 are active) ----------------
    mask = APF_DENSITY6[p["density"]]
    apf_tbl = APF_TBL3[apf_row]
    apf_coef, apf_delay = [], []
    for i in range(6):
        src = i
        if p["diffusion"] == 0 and (i & 0xFFFE) == 4:
            src = i - 2                                 # APF 4/5 reuse the delays of APF 2/3
        apf_delay.append((cal_dly100(fs, apf_tbl[2 * src]) + 1) >> 1)
        if (mask >> i) & 1:
            raw = apf_tbl[2 * i + 1]
            g = _s16(raw + (raw >> 15)) >> 1
            apf_coef.append([_u16(-g), _u16(0x4000 - g), _u16(0x4000 + g), _u16(g)])
        else:
            apf_coef.append([0x4000, 0, 0, 0])
    c["apf"] = apf_coef

    # ---- comb delays ----------------------------------------------------------------------
    dif = cal_dly100(fs, REV_DIF[p["diffusion"]])
    comb_tbl = COMB_DLY3[comb_row]
    comb_delay = []                                     # per comb: (tapA, tapB, loop)
    for i in range(4):
        loop = cal_dly100(fs, comb_tbl[2 * i + 1])
        base = cal_dly100(fs, comb_tbl[2 * i])
        spread = base - dif
        if spread <= 0:
            spread = 1
        if i & 1:
            tap_a, tap_b = spread, base
        else:
            tap_a, tap_b = base, spread
        comb_delay.append((tap_a >> 1, tap_b >> 1, loop >> 1))

    # ---- early reflection / wet balance ------------------------------------------------------
    init = cal_dly10(fs, DLY200[p["initial_delay_idx"]])
    er_tbl = REV_ER[er_row]
    t0 = cal_dly100(fs, er_tbl[1]) * ROOM[6] // 10
    in_range = all(0 < v < 0x8000 for v in (t0 + 1 + init, t0 + 1 + dif + init))
    er_gain = (_u32(er_tbl[6]) >> 1) & 0xFFFF if in_range else 0
    er = p["er_balance"]
    wet_er = _f32(float(WET2[128 - er]) * _f32(2.0 ** -15))
    v = int(_f32(float(_s16(er_gain)) * wet_er))
    er_level = _u16(_u32(_s16(2 * v)) >> 1)
    rev_level = _u16(WET2[er] >> 1)
    c["er_level"] = [er_level, er_level]
    c["rev_level"] = [rev_level] * 8

    # ---- pre-delay taps (half-rate samples) -----------------------------------------------
    tap_init = init >> 1
    tap_dif = (init + dif) >> 1
    tap_rev = (init + cal_dly10(fs, DLY200[p["rev_delay_idx"]])) >> 1

    # ---- delay memory layout ------------------------------------------------------------------
    cur = DS_BUF_FIRST
    apf_addr = []
    for i in range(6):
        length = _even_up(apf_delay[i] + 1)
        apf_addr.append([cur + ds_offset(apf_delay[i], length), cur + 1, cur + length - 1, cur])
        cur += length
    cur += 4
    comb_addr = []
    for i in range(4):
        tap_a, tap_b, loop = comb_delay[i]
        length = _even_up(max(tap_a, tap_b, loop) + 1)
        comb_addr.append([cur + ds_offset(loop, length),
                          cur + 1 + ds_offset(tap_a, length),
                          cur + 1 + ds_offset(tap_b, length),
                          cur + 1,
                          cur + length - 1,
                          cur])
        cur += length
    length = _even_up(max(tap_init, tap_dif, tap_rev) + 1)
    a_init = cur + ds_offset(tap_init, length)
    a_dif = cur + ds_offset(tap_dif, length)
    a_rev = cur + ds_offset(tap_rev, length)
    a_end = cur + length - 1
    if not DS_BUF_LAST & 1:
        raise AssertionError("delay memory must end on an odd address")
    if a_init > DS_BUF_LAST:
        a_init = DS_BUF_LAST - 1
    if a_dif > DS_BUF_LAST:
        a_dif = DS_BUF_LAST - 1
    if a_rev > DS_BUF_LAST:
        a_rev = DS_BUF_LAST - 1
    if a_end > DS_BUF_LAST:
        a_end = DS_BUF_LAST
    c["apf_addr"] = apf_addr
    c["comb_addr"] = comb_addr
    c["predelay_addr"] = [a_rev, a_init, a_dif, a_end, cur + 1, cur]
    c["_internal"] = dict(apf_delay=apf_delay, comb_delay=comb_delay,
                          taps=(tap_init, tap_dif, tap_rev))
    return c


# ---------------------------------------------------------------------------------------------
# message building
# ---------------------------------------------------------------------------------------------
def group_chunks(c, group):
    """List of (dsp_address, [words]) for one message group."""
    if group == 0:
        return [(0x279, c["comb"][0] + c["comb"][1]),
                (0x281, c["comb"][2] + c["comb"][3])]
    if group == 1:
        a, ad, cd = c["apf"], c["apf_addr"], c["comb_addr"]
        return [(0x257, c["er_level"] + a[0] + a[1]),
                (0x261, a[2] + a[3]),
                (0x269, a[4] + a[5]),
                (0x271, c["rev_level"]),
                (0x216, ad[0] + ad[1]),
                (0x21E, ad[2] + ad[3]),
                (0x226, ad[4] + ad[5]),
                (0x22E, cd[0]),
                (0x234, cd[1]),
                (0x23A, cd[2]),
                (0x240, cd[3]),
                (0x210, c["predelay_addr"])]
    if group == 3:
        return [(0x246, c["hpf"])]
    if group == 4:
        return [(0x249, c["lpf"])]
    if group == 10:
        return [(0x256, [c["fb"]])]
    raise ValueError(group)


def group_payload(c, group):
    """Payload bytes of the single message that carries one group: a concatenation of
    records  <u16 LE address> <u16 LE word count - 1> <words, u16 LE each>."""
    out = bytearray()
    for addr, words in group_chunks(c, group):
        out += struct.pack("<HH", addr, len(words) - 1)
        out += struct.pack("<%dH" % len(words), *[w & 0xFFFF for w in words])
    return bytes(out)


def groups_to_send(dirty_ids=(), force=False):
    """Which groups syncReverbParams sends, in order, for a set of dirty parameter ids."""
    flags = [False] * 10
    any_dirty = False
    for slot, pid in enumerate(PARAM_IDS):
        if pid in dirty_ids:
            any_dirty = True
            flags[slot if slot in _OWN_GROUP else _DIRTY_REMAP[slot]] = True
    if not (force or any_dirty):
        return []
    return [_OWN_GROUP[s] for s in range(10) if s in _OWN_GROUP and (force or flags[s])]


def sync_messages(db, dirty_ids=(), force=False):
    """Full behaviour of syncReverbParams up to the unpacked payloads.
    Returns [(0x1000, payload_bytes), ...] in transmission order."""
    groups = groups_to_send(dirty_ids, force)
    if not groups:
        return []
    c = compute(condition_params(db))
    return [(CMD_WRITE_WORDS, group_payload(c, g)) for g in groups]


def all_group_payloads(db):
    c = compute(condition_params(db))
    return {g: group_payload(c, g) for g in GROUP_ORDER}


def dsp_memory_image(c):
    """{dsp address: word} for everything the reverb path writes (0x210..0x288)."""
    mem = {}
    for g in GROUP_ORDER:
        for addr, words in group_chunks(c, g):
            for i, w in enumerate(words):
                mem[addr + i] = w & 0xFFFF
    return mem


if __name__ == "__main__":
    import sys
    presets = {
        "Default": dict(rev_time=2.8, diffusion=10, hpf=20, lpf=10000, rev_delay=3.2, density=4,
                        er_balance=99, initial_delay=15.8, high_damp=7, fb_level=64),
        "Hall": dict(rev_time=3.2, diffusion=8, hpf=20, lpf=6700, rev_delay=2, density=4,
                     er_balance=56, initial_delay=36, high_damp=7, fb_level=64),
        "Room": dict(rev_time=1, diffusion=8, hpf=85, lpf=8000, rev_delay=6, density=4,
                     er_balance=64, initial_delay=15, high_damp=7, fb_level=64),
        "Stage": dict(rev_time=1.8, diffusion=6, hpf=20, lpf=10600, rev_delay=12.8, density=4,
                      er_balance=50, initial_delay=46, high_damp=7, fb_level=64),
    }
    for name, eng in presets.items():
        db = db_from_engineering(**eng)
        print("==", name, [db[i] for i in PARAM_IDS], condition_params(db))
        for cmd, payload in sync_messages(db, force=True):
            print("  cmd 0x%04x  %s" % (cmd, payload.hex()))
