#!/usr/bin/env python3
"""Reference implementation of the AG Controller guitar-amp-simulator coefficient path
(RASCAL::SyncThread::syncAmpSimParams -> VstMrsl2203A -> SPR2_VST_MRSL2203A_PARAM -> SysEx payloads).

Python 3, standard library only.  See spec/parts/dsp-ampsim.md for the derivation.

Only the fields of the coefficient struct that depend on user parameters are computed here; they are
exactly the fields the application transmits.  Everything is IEEE-754 double arithmetic, evaluated in
the same order as the original so that the 16-bit results are identical.

Public API
    db_to_param(v)                    stored DB integer (value*1000) -> model parameter
    compute_fields(high, gain, master, treble, middle, bass, presence, output)
                                      -> {byte offset in struct: unsigned 16-bit word}
    messages(params, dirty=None, force=False)
                                      -> list of (cmd, payload bytes) in transmission order
"""
import math
import struct

SAMPLE_RATE = 48000.0          # VstMrsl2203A::setSampleRate(48000.0), fixed in the application
CMD_AMP = 0x1000               # first argument of MIDI_Send_Rascal_SysEx_Msg_Sync_s
ADDR_BASE = 0x84               # record address = ADDR_BASE + (struct byte offset / 2)

# (min, max) accepted by setParameter index 0..7 after clamping in syncAmpSimParams
PARAM_RANGE = [(0, 1), (0, 100), (0, 100), (0, 100), (0, 100), (0, 100), (0, 100), (0, 127)]
PARAM_NAMES = ["Amp.High", "Amp.Gain", "Amp.Master", "Amp.Treble", "Amp.Middle", "Amp.Bass",
               "Amp.Presence", "Amp.OutputLevel"]
PARAM_DB_IDS = [67, 68, 69, 70, 71, 72, 73, 74]


def f32(x):
    """value of a C `float` constant widened to double"""
    return struct.unpack("<f", struct.pack("<f", x))[0]


PI_F = f32(3.14159265358979)           # 3.1415927410125732  (float pi)
TWO_PI_F = f32(6.28318530717959)       # 6.2831854820251465

# ---- circuit constants (all stored as float32 in the binary) -------------------------------------------
# VstDg2Lib::LowcutBrightVolCircuit  (gain pot with bright cap + input low cut)
LBV_R1 = f32(38500.0)
LBV_R2 = f32(470000.0)
LBV_C1 = f32(4.7e-10)
LBV_RPOT = f32(1.0e6)
LBV_C2 = f32(1.0e-9)
LBV_RLOAD = f32(0.0)
LBV_MINRATIO = f32(0.0009)

# VstDg2Lib::GAToneCircuit  (Marshall type tone stack, topology 1)
TS_RTREBLE = f32(220000.0)
TS_RMIDDLE = f32(22000.0)
TS_RBASS = f32(670000.0)
TS_C1 = f32(4.23e-10)
TS_C2 = f32(2.29e-8)
TS_C3 = f32(2.2e-8)
TS_RSLOPE = f32(33000.0)
TS_RSLOPE2 = f32(0.0)
TS_GAIN = f32(32.0)

# VstDg2Lib::PresSimParam
PR_R0 = f32(1.0e6)
PR_R1 = f32(4700.0)
PR_R2 = f32(89000.0)
PR_RPOT = f32(22000.0)
PR_C = f32(1.0e-7)
PR_K5 = f32(25.5)
PR_K6 = f32(358.52630615234375)
PR_K7 = f32(16.0)
PR_K8 = f32(15.0)


# ---- helpers -----------------------------------------------------------------------------------------
def clamp01(x):
    if 0.0 > x:
        return 0.0
    if x > 1.0:
        return 1.0
    return x


def pot_taper_a(x):
    """VstDg2Lib::GAVolume(x, 0): audio ("A") taper pot law, 0..1 -> 0..1"""
    return clamp01(x * ((0.717 * x + 0.275) * x + 0.008))


def sat16(n):
    return -32768 if n < -32768 else (32767 if n > 32767 else n)


def q15(x):
    """round half away from zero to Q15, saturating"""
    return sat16(int(x * 32768.0 + (0.5 if 0.0 < x else -0.5)))


def q15_hi_lo(x):
    """split x (Q15 scaled) into integer part (floor) and a 15 bit fraction word"""
    s = x * 32768.0
    hi = sat16(math.floor(s))
    frac = s - hi
    lo = sat16(int(frac * 32768.0 + (0.5 if 0.0 < frac else -0.5)))
    return hi, lo


def degenerate(x, scale=32768.0):
    """"DegenerateCoef": quantise a double to a multiple of 1/scale (round half away from zero)"""
    n = int(x * scale + (0.5 if x >= 0.0 else -0.5))
    return n / scale


def shelf1(fs, gain, ratio, pole):
    """First-order analog section gain*(s+zero)/(s+pole) -> digital (b0, b1, a1).

    ratio = zero/pole as computed by the caller.  The section is designed so that DC gain, and the gain at
    0.9*Nyquist (0.85*Nyquist for the inverted case), match the analog prototype.
    y[n] = b0*x[n] + b1*x[n-1] + a1*y[n-1]
    """
    u = 1.0 / ratio
    if u > 1.0:
        q = 1.0 / u
        p = pole / u
        k = 0.85
    else:
        q = u
        p = pole
        k = 0.9
    g = gain
    w = (PI_F * fs) * k
    s = math.sqrt((q * q * w * w + p * p) / (w * w + p * p))
    h = p * 0.5 / fs
    c = (1.0 - h) / (1.0 + h)
    e = (s + -1.0) * (1.0 / (1.0 + h))
    if u > 1.0:
        b0 = g / (1.0 + e)
        b1 = (c * -g) / (1.0 + e)
        a1 = (c + e) / (1.0 + e)
    else:
        b0 = (1.0 + e) * g
        b1 = (-c - e) * g
        a1 = c
    return b0, b1, a1


def dcf_lpf_coef(fs, fc):
    """VstDg2Lib::calCoefDcfLPF: one-pole low-pass coefficient specified at 44.1 kHz, re-matched to fs"""
    a = 1.0 - math.exp(-TWO_PI_F * fc / 44100.0)
    if int(fs + 0.5) == 44100:
        return a
    wv = min(11025.0, fc) * TWO_PI_F
    c1 = math.cos(wv / -44100.0)
    g2 = (a * a) / ((1.0 - c1) * ((1.0 - a) + (1.0 - a)) + a * a)
    c2 = math.cos(-wv / fs)
    A = -1.0 / g2 + 1.0
    B = (-1.0 + c2) + (-1.0 + c2)
    C = 2.0 - (c2 + c2)
    return (-B - math.sqrt(-4.0 * A * C + B * B)) / (A + A)


# ---- coefficient groups ----------------------------------------------------------------------------------
def calc_input(high):
    """Amp.High (input sensitivity switch).  Returns words for struct offsets 0x0a, 0x0c, 0x0e."""
    if high != 0:
        d60, d80, da0 = 0.0, 596.0 / 32768.0, 0.0
    else:
        d60, d80, da0 = 32767.0 / 32768.0, 0.0, 229.0 / 32768.0
    return [q15(d60), q15(d80), q15(da0 * 0.5)]


def lowcut_bright_vol(fs, vol):
    """VstDg2Lib::setLowcutBrightVol -> two first-order sections (b0,b1,a1, b0,b1,a1)"""
    if 1e-6 > vol:
        v = 1e-6
    elif vol > 0.999:
        v = 0.999
    else:
        v = vol
    ra = (1.0 - v) * LBV_RPOT            # upper part of the pot (bridged by the bright cap)
    rb = v * LBV_RPOT                    # lower part of the pot
    if LBV_RLOAD > 0.0:
        rb = (rb * LBV_RLOAD) / (rb + LBV_RLOAD)
    r1, r2, c1, c2 = LBV_R1, LBV_R2, LBV_C1, LBV_C2
    kk = ((c1 * c2) * r2) * ra
    c1r2 = c1 * r2
    ssum = ((r2 + r1) + ra) + rb
    t5 = (ra * rb + (ra * r2 + ra * r1)) * c2
    t7 = rb + (ra + r1)
    num1 = (ra * c2 + c1r2) * rb
    den1 = t5 + c1r2 * t7
    nq = kk * rb                          # numerator normaliser
    dq = kk * (r1 + rb)                   # denominator normaliser
    g0 = 0.0 if 1e-6 > vol else nq / dq
    a0 = rb / nq
    b0 = ssum / dq
    a1 = num1 / nq
    b1 = den1 / dq
    sq_b = math.sqrt(b1 * b1 - b0 * 4.0)
    sq_a = math.sqrt(a1 * a1 - a0 * 4.0)
    a_lo = (a1 - sq_a) * 0.5              # zeros (rad/s), a_lo < a_hi
    b_lo = (b1 - sq_b) * 0.5              # poles (rad/s), b_lo < b_hi
    a_hi = a1 - a_lo
    b_hi = b1 - b_lo
    r_hi = a_hi / b_hi
    t = LBV_MINRATIO / r_hi
    if t > 1.0:
        m = 1.0
    elif g0 > t:
        m = g0
    else:
        m = t
    r_lo = a_lo / b_lo
    sec1 = shelf1(fs, r_lo * (g0 / m), r_lo, b_lo)
    sec2 = shelf1(fs, r_hi * m, r_hi, b_hi)
    return sec1 + sec2


def calc_gain(gain):
    """Amp.Gain.  Words for struct offsets 0x10..0x1a."""
    vol = pot_taper_a(gain / 100.0)
    o = lowcut_bright_vol(SAMPLE_RATE, vol)
    return [q15(x) for x in o]


def calc_master(master):
    """Amp.Master.  Word for struct offset 0x48."""
    return [q15(pot_taper_a(master / 100.0) * 0.95)]


def ga_tone(fs, bass, middle, treble):
    """VstDg2Lib::setGATone (topology 1) followed by the 1/64 scaling and ConvertTone4Spr2."""
    t = clamp01(treble)                  # linear pot
    m = clamp01(middle)                  # linear pot
    b = pot_taper_a(bass)                # audio taper
    rt1 = t * TS_RTREBLE
    rm = m * TS_RMIDDLE
    rt2 = TS_RTREBLE - rt1
    rb = (TS_RMIDDLE - rm) + b * TS_RBASS
    rs = f32(TS_RSLOPE2 + TS_RSLOPE)
    if rb != 0.0:
        k1 = 1.0 - math.exp(-1.0 / ((rb * TS_C2) * fs))
        k2 = -0.5 * k1 + 1.0
    else:
        k1 = 1.0
        k2 = 0.0
    a2 = 1.0 / TS_C2 / fs
    a3 = 1.0 / TS_C3 / fs
    rba3 = rb * a3
    pp = a2 * a3 + rba3
    a23 = a2 + a3
    rms = rm + rs
    den = (rb + a23) * rms + pp
    o0 = (pp * TS_GAIN) / den
    o1 = (rb * (-TS_GAIN * a3)) / den
    o2 = (((rb + rb) + a23) * rms + rba3) / den
    o3 = (-rb * rms) / den
    o6 = rm / rms
    rt = rt2 + rt1
    k3 = 1.0 - math.exp(-1.0 / ((TS_C1 * rt) * fs))
    tv = (TS_RSLOPE * (-rt1 / rt)) / rs
    t8 = (1.0 - k3 * 0.5) * tv
    return {
        "g0": o0 * 0.015625, "g1": o1 * 0.015625, "g2": o2 * 0.5, "g3": o3 * 0.5,
        "k1": k1, "k1c": 1.0 - k1, "k2": k2, "mid": o6, "k3": k3, "k3c": 1.0 - k3, "tre": t8,
    }


def calc_tone(treble, middle, bass, oversampling=2.0):
    """Amp.Treble/Middle/Bass.  17 words for struct offsets 0x26..0x46."""
    c = ga_tone(SAMPLE_RATE * oversampling, bass / 100.0, middle / 100.0, treble / 100.0)
    h3, l3 = q15_hi_lo(c["g3"])
    h2, l2 = q15_hi_lo(c["g2"])
    h1, l1 = q15_hi_lo(c["g1"])
    h0, l0 = q15_hi_lo(c["g0"])
    return [l3, l2, l1, l0, h3, h2, h1, h0,
            q15(c["k1"]), q15(c["k1c"]), q15(c["k3"]), q15(c["k3c"]),
            -q15(c["k2"]), q15(c["mid"]), q15(c["k2"] - c["mid"]),
            q15(c["tre"] * 0.5), q15(c["tre"] * -0.5)]


def presence_sim(fs, vol):
    """VstDg2Lib::setPresenceSim -> (b0, gain, mix, lpf)"""
    p0, p1, p2, p4, p5 = PR_R0, PR_R1, PR_R2, PR_C, PR_K5
    rv = PR_RPOT * vol
    p1p2 = p2 * p1
    p1p2p4 = p1p2 * p4
    x = p0 * (p4 * (rv * p1))
    y = p4 * (rv * (p0 * p2))
    p0p5 = p0 * p5
    e0 = p0 * p1p2p4
    n1 = (e0 + y) + x
    d0 = p0 * p2 + ((p1 * p0p5 + p0 * p1) + p1p2)
    d1 = y + (((x + e0) + ((rv * p0p5) * p4) * p1) + ((p2 * rv) * p4) * p1)
    g = n1 / d1
    z = (p0 * p2 + p0 * p1) / n1
    pole = d0 / d1
    r = z / pole
    b0, b1, a1 = shelf1(fs, g * r, r, pole)
    t = -(a1 * b0 + b1) / (b1 + b0)
    o0 = b0
    o1 = (PR_K7 * t) / PR_K6
    o2 = (b1 + b0) / b0
    lp = dcf_lpf_coef(fs, (t + 1.0) * PR_K8)
    o3 = lp + lp
    return o0, o1, o2, o3


def calc_presence(presence, oversampling=2.0):
    """Amp.Presence.  Returns (4 words for 0x54..0x5a, 1 word for 0xb8)."""
    vol = pot_taper_a((100 - presence) / 100.0)
    o0, o1, o2, o3 = presence_sim(SAMPLE_RATE * oversampling, vol)
    d250 = degenerate(o0)
    d270 = degenerate(o1 * 0.0625)
    d290 = degenerate(o2)
    d298 = degenerate(1.0 - o2)
    d2b8 = degenerate(o3, 16384.0)
    return [q15(d290), q15(d298), q15(d250), q15(d270)], [q15(d2b8 * 0.5)]


def calc_output(level):
    """Amp.OutputLevel.  Word for struct offset 0x82."""
    x = level / 127.0
    return [q15(x * x * 0.5)]


# ---- struct fields and messages -------------------------------------------------------------------------
def clamp_params(p):
    return [min(max(int(v), lo), hi) for v, (lo, hi) in zip(p, PARAM_RANGE)]


def db_to_param(v):
    """stored integer (engineering value * 1000) -> integer parameter: (v + 500) / 1000, C truncation"""
    n = v + 500
    return -((-n) // 1000) if n < 0 else n // 1000


def compute_fields(high, gain, master, treble, middle, bass, presence, output):
    """Return {struct byte offset: unsigned 16-bit word} for every parameter-dependent field."""
    out = {}

    def put(off, words):
        for i, w in enumerate(words):
            out[off + 2 * i] = w & 0xFFFF

    put(0x0A, calc_input(high))
    put(0x10, calc_gain(gain))
    put(0x48, calc_master(master))
    put(0x26, calc_tone(treble, middle, bass))
    pa, pb = calc_presence(presence)
    put(0x54, pa)
    put(0xB8, pb)
    put(0x82, calc_output(output))
    return out


# selector -> list of (struct byte offset, word count); selectors 4 and 5 are folded into 3
RECORDS = {
    0: [(0x0A, 3)],
    1: [(0x10, 6)],
    2: [(0x48, 1)],
    3: [(0x26, 8), (0x36, 9)],
    6: [(0x54, 4), (0xB8, 1)],
    7: [(0x82, 1)],
}
SEND_ORDER = [0, 1, 2, 3, 6, 7]
DIRTY_GROUP = {0: 0, 1: 1, 2: 2, 3: 3, 4: 3, 5: 3, 6: 6, 7: 7}   # parameter index -> selector


def record_words(fields, sel):
    """list of (address offset as returned by the original helper, [words]) for one selector"""
    res = []
    for off, n in RECORDS[sel]:
        res.append((off // 2 + 3, [fields[off + 2 * i] for i in range(n)]))
    return res


def payload(fields, sel):
    """payload bytes of the message for one selector: records of [addr, count-1, data...] (uint16 LE)"""
    b = bytearray()
    for off, n in RECORDS[sel]:
        b += struct.pack("<HH", ADDR_BASE + off // 2, n - 1)
        for i in range(n):
            b += struct.pack("<H", fields[off + 2 * i])
    return bytes(b)


def messages(params, dirty=None, force=False):
    """params: 8 integers (High, Gain, Master, Treble, Middle, Bass, Presence, OutputLevel).
    dirty: iterable of parameter indices 0..7 whose DB entry is dirty.  force: the bool argument.
    Returns [(cmd, payload bytes)] in transmission order (each is followed by waiting for its ack)."""
    p = clamp_params(params)
    groups = set(DIRTY_GROUP[i] for i in (dirty or ()))
    if not force and not groups:
        return []
    fields = compute_fields(*p)
    return [(CMD_AMP, payload(fields, s)) for s in SEND_ORDER if force or s in groups]


if __name__ == "__main__":
    import sys
    args = [int(a) for a in sys.argv[1:9]] if len(sys.argv) >= 9 else [1, 50, 49, 30, 50, 40, 15, 85]
    f = compute_fields(*clamp_params(args))
    print("params", dict(zip(PARAM_NAMES, args)))
    for off in sorted(f):
        print("  struct+0x%02x = 0x%04x (%d)" % (off, f[off], f[off] - 65536 if f[off] > 32767 else f[off]))
    for cmd, pl in messages(args, force=True):
        print("cmd 0x%04x payload %s" % (cmd, pl.hex(" ")))
