"""Reference implementation: compressor coefficients, pan / level words, effect switches and
foot-switch message of the Yamaha AG mixers (AG01 / AG03MK2 / AG06MK2), as computed on the host.

Written from the specification in parts/dsp-comp-levels.md. Python 3, standard library only.
Payloads are the *unpacked* bytes handed to the SysEx layer (see parts/protocol-wire.md).
"""
import json
import math
import os
import struct

CMD_DSP = 0x1000
CMD_SWITCH = 0x1030
CMD_FOOTSW = 0x1050
DIRTY_SYNC = 9        # dirty bits tested / cleared by the sync functions
DIRTY_FOOTSW = 8
DBL_MAX = 1.7976931348623157e308

_HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(_HERE, "data", "comp_levels_tables.json")) as _f:
    _T = json.load(_f)
PAN_LEFT = _T["pan_left"]          # 127 float32 values, index = pan + 63
GAIN_RANGE = _T["gain_range"]      # [ratio index 0..14][threshold + 60] -> [min dB, max dB] (float32)

RATIO_TABLE = [1.0, 1.1, 1.3, 1.5, 1.7, 2.0, 2.5, 3.0, 3.5, 4.0, 5.0, 6.0, 8.0, 10.0, 20.0, DBL_MAX]
RELEASE_TABLE = [
    0.241, 5, 11, 16, 21, 27, 32, 37, 43, 48, 53, 59, 64, 69, 75, 80, 85, 91, 96, 101, 107, 112, 117, 123,
    128, 133, 139, 144, 149, 155, 160, 165, 171, 176, 187, 197, 208, 219, 229, 240, 251, 261, 272, 283, 293,
    304, 315, 325, 336, 347, 368, 389, 411, 432, 453, 475, 496, 517, 539, 560, 581, 603, 624, 645, 667, 688,
    730, 773, 816, 858, 901, 944, 986, 1030, 1070, 1110, 1160, 1200, 1240, 1290, 1330, 1370, 1460, 1540,
    1630, 1710, 1800, 1880, 1970, 2050, 2140, 2220, 2310, 2390, 2480, 2570, 2650, 2740, 2910, 3080, 3250,
    3420, 3590, 3760, 3930, 4100, 4270, 4440, 4610, 4780, 4950, 5120, 5300, 5470, 5810, 6150, 6490, 6830,
    7170, 7510, 7850, 8200, 8540, 8880, 9220, 9560, 9900, 10200, 10600, 10900, 11600, 12300, 13000, 13700,
    14300, 15000, 15800]
RELEASE_TABLE = [float(x) for x in RELEASE_TABLE]


def _level_table():
    out = [-DBL_MAX / 100.0]
    for start, count, step in ((-13800, 14, 300), (-9600, 18, 100), (-7800, 190, 20),
                               (-4000, 200, 10), (-2000, 401, 5)):
        out += [(start + i * step) / 100.0 for i in range(count)]
    return out


LEVEL_TABLE = _level_table()       # 824 dB values
UI_RATIOS = [1100, 1300, 1500, 1700, 2000, 2500, 3000, 3500, 4000, 5000, 6000, 8000, 10000, 20000, 999999]

COMP_BASE_ADDR = (45, 60)
COMP_FIRST_ID = (6, 33)
# (parameter id, kind, DSP address) in transmit order
PAN_LEVEL_ITEMS = ((2, "pan", 654), (29, "pan", 657), (78, "level", 656), (1, "level", 521),
                   (79, "level", 659), (28, "level", 522), (65, "level", 660), (80, "level2", 652))
SWITCH_IDS = (76, 77, 75, 66)      # index 0..3 of cmd 0x1030
FOOTSW_ID = 81


# ----------------------------------------------------------------------------- small numeric helpers
def fix(x):
    """Truncate toward zero, result stays a float."""
    return float(math.trunc(x))


def rnd_away(x):
    """Integer nearest to x, halves away from zero (trunc(x +/- 0.5))."""
    return math.trunc(x - 0.5) if x < 0 else math.trunc(x + 0.5)


def round_even(x):
    t = fix(x)
    f = x - t
    if -0.5 < f < 0.5:
        return t
    if f == 0.5 or f == -0.5:
        return t if math.fmod(t, 2.0) == 0 else fix(t + f + f)
    return fix(t + f + f)


def q15(x):
    v = math.floor(x * 32768.0 + 0.5)
    if v >= 32768:
        return 0x7FFF
    if v < -32768:
        return 0x8000
    return v & 0xFFFF


def q15e(x):
    """Returns the low 16 bits; an out-of-range value yields 0 (the original returns 0x80000000)."""
    v = math.floor(x * 32768.0 + 0.5)
    if v == 0:
        return 0
    if v == 32768:
        return 0x7FFF
    if v < -32768 or v > 32768:
        return 0
    return v & 0xFFFF


def q27(x):
    v = math.floor(x * 134217728.0 + 0.5)
    if v >= 134217728:
        return 0x7FFFFFF
    if v < -134217728:
        return 0x8000000
    return v & 0xFFFFFFFF


def search_value(x, table):
    """Nearest table entry (ties to the larger one); returns (value, index)."""
    n = len(table)
    i = 0
    while i < n and table[i] < x:
        i += 1
    if i == n:
        return table[n - 1], n - 1
    if table[i] == x:
        return x, i
    if i == 0:
        return table[0], 0
    lo, hi = table[i - 1], table[i]
    return (lo, i - 1) if (x - lo) < (hi - x) else (hi, i)


def words(ws):
    return b"".join(struct.pack("<H", w & 0xFFFF) for w in ws)


def dsp_record(addr, ws):
    return words([addr, len(ws) - 1]) + words(ws)


# ----------------------------------------------------------------------------- compressor
def _is_num(x, lo, hi, integer):
    """0 ok, 1 not an integer, 2 out of range."""
    if not (lo <= x <= hi):
        return 2
    return 1 if integer and math.floor(x) != x else 0


def drc_coef_maker(shift, thr, ratio_inv, gain, attack, hold, release):
    """Returns (error_code, [11 words] or None). Mirrors DRC_CoefMaker's check order."""
    e = _is_num(float(shift), 0.0, 14.0, True)
    if e:
        return (0x67 if e == 1 else 0x6C), None
    e = _is_num(float(thr), -90.0, 0.0, True)
    if e:
        return (0x71 if e == 1 else 0x78), None
    if _is_num(ratio_inv, 0.0, 1.0, False):
        return 0x7A, None
    ri = fix(ratio_inv * 10000.0) / 10000.0
    c2 = q15(0.5 * ri)
    if _is_num(gain, -74.7, 18.0, False):
        return 0x7B, None
    gain = fix(gain * 100.0) / 100.0
    knee = float(shift) * 6.02
    one_minus = 1.0 - ri
    slope_thr = (ri + -1.0) * float(thr)
    a_db = fix(knee * one_minus + slope_thr)
    c0 = q15e(10.0 ** (a_db / -20.0))
    if ri != 1.0 and a_db / (ri + -1.0) < -96.0:
        return 0x79, None
    if ri == 1.0 and gain != 0.0:
        gain = 0.0
    b_db = fix(one_minus * knee + (slope_thr - gain))
    c1 = q15e(10.0 ** (b_db / -20.0))
    if c0 < 0x8000 and c0 >= 0x1001:
        if c1 <= 5:
            return 0x77, None
    else:
        if c1 < 6 or c0 - c1 > 0x1000:
            return 0x77, None
    if _is_num(release, 0.241, 15800.0, False):
        return 0x7E, None
    release = fix(release * 1000.0) / 1000.0
    x = 65535.0 if release == 0.241 else 15.812174479166666 / (release * 0.001)
    c3 = int(round_even(x)) & 0xFFFF
    e = _is_num(float(hold), 0.0, 5460.0, True)
    if e:
        return (0x75 if e == 1 else 0x7D), None
    c4 = int(round_even(float(hold) * 1000.0 / 167.0)) & 0xFFFF
    e = _is_num(float(attack), 0.0, 100.0, True)
    if e:
        return (0x74 if e == 1 else 0x7C), None
    if attack == 0:
        att = [0x4000, 0, 0, 0, 0, 0]
    else:
        two_pi = 6.28318530717958
        fc = fix(1.0 / (float(attack) / 1000.0 * two_pi))
        t = math.tan(fc * two_pi * 2.0833333333333333e-05 * 0.5)
        den = t + 1.0
        a = q27(t / den * 0.5)
        b = q27((1.0 - t) / den * 0.5)
        att = [a >> 12, a & 0xFFF, a >> 12, a & 0xFFF, b >> 12, b & 0xFFF]
    return 0, [w & 0xFFFF for w in [c0, c1, c2, c3, c4] + att]


def _snap(x, lo, hi, step):
    if x < lo:
        return lo
    if x > hi:
        return hi
    a = rnd_away(x * 100.0)
    b = rnd_away(step * 100.0)
    if math.fmod(a, b) == 0:
        return x
    m = abs(a)
    r = m % b
    m = m - r + (b if r >= b // 2 else 0)
    return (m if a >= 0 else -m) / 100.0


def normalise_comp(v_thr, v_ratio, v_gain, v_attack, v_release):
    """DB integers -> (thr int, ratio, gain, attack int, release) as handed to drc_coef_maker."""
    thr = rnd_away(v_thr * 0.001)
    ratio = v_ratio * 0.001
    if ratio > 20.0:
        ratio = DBL_MAX
    gain = v_gain * 0.001
    attack = rnd_away(v_attack * 0.001) & 0xFFFFFFFF      # stored as uint32
    release = v_release * 0.001
    thr = int(_snap(float(thr), -90.0, 0.0, 1.0))
    gain = _snap(gain, -74.7, 18.0, 0.1)
    attack = int(_snap(float(attack), 0.0, 100.0, 1.0))
    ratio, _ = search_value(ratio, RATIO_TABLE)
    release, _ = search_value(release, RELEASE_TABLE)
    if gain != 0.0 and ratio == 1.0:
        gain = 0.0
    attack = min(attack, 100)
    release = min(release, 15800.0)
    return thr, ratio, gain, attack, release


def comp_coefficients(v_thr, v_ratio, v_gain, v_attack, v_release):
    """DB integers of one channel -> (error_code, 11 words or None)."""
    thr, ratio, gain, attack, release = normalise_comp(v_thr, v_ratio, v_gain, v_attack, v_release)
    return drc_coef_maker(0, thr, 1.0 / ratio, gain, attack, 1, release)


# ----------------------------------------------------------------------------- pan / level / switch words
def gain_dsp(x):
    v = math.trunc(x * 16384.0)
    return v if 0 <= v <= 0x7FFF else 0xFFFF


def pan_left(p):
    return PAN_LEFT[p + 63] if -63 <= p <= 63 else -1.0


def pan_words(v):
    p = max(-63, min(63, rnd_away(v * 0.001)))
    return [gain_dsp(pan_left(p)), gain_dsp(pan_left(-p))]


def db_to_lin(db):
    return -1.0 if db > 0.0 else 10.0 ** (db / 20.0)


def level_dsp(lin):
    if lin > 1.0 or lin < 0.0:
        return 0xFFFF
    return math.trunc(lin * 16384.0) & 0xFFFF


def level_word(v):
    db, _ = search_value(v * 0.001, LEVEL_TABLE)
    return level_dsp(db_to_lin(db))


def switch_dsp(on):
    return 0x4000 if on else 0


# ----------------------------------------------------------------------------- parameter store + sync functions
class ParamDB:
    """Minimal stand-in for RascalParameterDB: int values and dirty bit masks per id."""

    def __init__(self):
        self.values = {}
        self.dirty = {}

    def set(self, pid, value, mask=8):
        if self.values.get(pid, 0) != value:
            self.values[pid] = value
            self.dirty[pid] = self.dirty.get(pid, 0) | mask

    def is_dirty(self, pid, mask):
        return (self.dirty.get(pid, 0) & mask) != 0

    def take(self, pid, mask):
        """Read the value and clear the given dirty bits (what value() does)."""
        self.dirty[pid] = self.dirty.get(pid, 0) & ~mask
        return self.values.get(pid, 0)


def sync_comp_params(db, force, send):
    """send(cmd, payload_bytes) -> True when the device acknowledged. Returns the original's bool."""
    result = bool(force)
    for ch in (0, 1):
        ids = [COMP_FIRST_ID[ch] + i for i in range(5)]
        d = [db.is_dirty(i, DIRTY_SYNC) for i in ids]
        v = [db.take(i, DIRTY_SYNC) for i in ids]
        if not (any(d) or force):
            continue
        err, c = comp_coefficients(*v)
        if err:
            return True
        base = COMP_BASE_ADDR[ch]
        parts = ((d[0] or d[1] or d[2] or force, base, c[0:3]),
                 (d[3] or force, base + 5, c[5:11]),
                 (d[4] or force, base + 3, c[3:4]))
        for wanted, addr, ws in parts:
            if wanted and not send(CMD_DSP, dsp_record(addr, ws)):
                return False
        result = True
    return result


def sync_pan_levels(db, force, send):
    d = [db.is_dirty(pid, DIRTY_SYNC) for pid, _, _ in PAN_LEVEL_ITEMS]
    v = [db.take(pid, DIRTY_SYNC) for pid, _, _ in PAN_LEVEL_ITEMS]
    if not (force or any(d)):
        return False
    for (pid, kind, addr), dirty, value in zip(PAN_LEVEL_ITEMS, d, v):
        if not (force or dirty):
            continue
        if kind == "pan":
            ws = pan_words(value)
        else:
            g = level_word(value)
            ws = [g, g] if kind == "level2" else [g]
        if not send(CMD_DSP, dsp_record(addr, ws)):
            return False
    return True


class SwitchState:
    """Holds the COMP/EQ switch notify-mask counter (SyncThread+0x9E0)."""

    def __init__(self):
        self.notify_mask = 0


def sync_switch_states(db, force, send, state=None):
    d = [False] * 4
    v = [0] * 4
    for k in (0, 1):
        d[k] = db.is_dirty(SWITCH_IDS[k], DIRTY_SYNC)
        v[k] = db.take(SWITCH_IDS[k], DIRTY_SYNC)
    comp_eq = SWITCH_IDS[2]
    if force or db.is_dirty(comp_eq, DIRTY_SYNC):
        if not force and state is not None:
            state.notify_mask = 5
        d[2] = db.is_dirty(comp_eq, DIRTY_SYNC)
        v[2] = db.take(comp_eq, DIRTY_SYNC)
    d[3] = db.is_dirty(SWITCH_IDS[3], DIRTY_SYNC)
    v[3] = db.take(SWITCH_IDS[3], DIRTY_SYNC)
    if not (force or any(d)):
        return False
    for k in range(4):
        if force or d[k]:
            if not send(CMD_SWITCH, bytes([k, 1 if v[k] != 0 else 0])):
                return False
    return True


def sync_foot_sw_func(db, force, send, model):
    if model in ("AG03", "AG06"):
        return False
    dirty = db.is_dirty(FOOTSW_ID, DIRTY_FOOTSW)
    value = db.take(FOOTSW_ID, DIRTY_FOOTSW)
    if not (dirty or force):
        return False
    b = math.trunc(value / 1000.0) & 0xFF
    return bool(send(CMD_FOOTSW, bytes([0x10, b])))


# ----------------------------------------------------------------------------- UI-side interlock
def _f32(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


def gain_limits_mdb(ratio_idx, thr_idx):
    lo, hi = GAIN_RANGE[ratio_idx][thr_idx]
    return max(0, math.ceil(_f32(lo * 1000.0))), math.floor(_f32(hi * 1000.0))


def _fits(ratio_idx, thr_idx, gain_mdb):
    lo, hi = gain_limits_mdb(ratio_idx, thr_idx)
    return lo <= gain_mdb <= hi


def normalize_comp_threshold(ratio_idx, gain_mdb, thr_db):
    """-> (status, changed, new stored threshold or None). status 0 ok, 0x80000000 no threshold fits."""
    if not -60 <= thr_db <= 0:
        return 0, False, None
    t = thr_db
    while t >= -60:
        if _fits(ratio_idx, t + 60, gain_mdb):
            return (0, False, None) if t == thr_db else (0, True, t * 1000)
        t -= 1
    return 0x80000000, False, None


def normalize_comp_ratio(thr_idx, gain_mdb, ratio_idx):
    if ratio_idx > 14:
        return 0x80000000, False, None
    for r in range(ratio_idx, 15):
        if _fits(r, thr_idx, gain_mdb):
            return (0, False, None) if r == ratio_idx else (0, True, UI_RATIOS[r])
    return 0x80000000, False, None


def normalize_comp_gain(ratio_idx, thr_idx, gain_mdb):
    lo, hi = gain_limits_mdb(ratio_idx, thr_idx)
    if lo > gain_mdb:
        return 0, True, lo
    if hi < gain_mdb:
        return 0, True, hi
    return 0, False, None


# ----------------------------------------------------------------------------- on-screen curve (CompCalc2)
def comp_curve(threshold, slope, knee, gain, x):
    slope = min(1.0, max(0.0, slope))
    if knee == 0.0:
        d = x - threshold
        return (x - d * slope if d > 0.0 else x) + gain
    if not knee > 0.0:
        return 0.0
    d = x - threshold
    q = d / knee
    if q < -1.0:
        y = x
    elif q < 1.0:
        y = x + (q + 1.0) * (q + 1.0) * (knee * -0.25 * slope)
    else:
        y = x - d * slope
    return y + gain
