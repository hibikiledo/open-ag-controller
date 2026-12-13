#!/usr/bin/env python3
"""Reference implementation of the AG Controller on-screen graph helpers (display only).

Covers: GraphAxisMap, YQGraphCalc.scaleLines/makeLabel, Filter (the variants reachable from
YQEQGraphCalc), YQEQGraphCalc, CompCalc2, YQCompGraphCalc, the unused CompCalc and
yamaha_calcFreqResp, and the meter value scale.  Python 3 stdlib only.
See spec/parts/graphs-and-meters.md.
"""
import decimal
import math

INF = float("inf")
NAN = float("nan")


def _log10(x):
    """C log10 semantics (no exceptions)."""
    if x != x:
        return NAN
    if x == 0:
        return -INF
    if x < 0:
        return NAN
    if x == INF:
        return INF
    return math.log10(x)


def _exp10(x):
    if x != x:
        return NAN
    try:
        return 10.0 ** x
    except OverflowError:
        return INF


def _div(a, b):
    """IEEE double division (Python raises on /0)."""
    try:
        return a / b
    except ZeroDivisionError:
        if a != a or a == 0:
            return NAN
        neg = (math.copysign(1.0, a) < 0) != (math.copysign(1.0, b) < 0)
        return -INF if neg else INF


def _trunc_i32(x):
    """x86 cvttsd2si: truncate toward zero, 0x80000000 on NaN / overflow."""
    if x != x or x in (INF, -INF):
        return -2147483648
    v = int(x)
    if v < -2147483648 or v > 2147483647:
        return -2147483648
    return v


# --------------------------------------------------------------------------- axis mapping
LINEAR, LOG, UNSET = 0, 1, 2


class GraphAxisMap:
    def __init__(self):
        self.min = 0.0
        self.max = 0.0
        self.len = 0.0
        self.type = UNSET
        self.inverted = False
        self.coef = 0.0
        self.offset = 0.0
        self.range_ok = False
        self.len_ok = False
        self.type_ok = False

    def _update_coef(self):
        if self.type == LINEAR:
            self.coef = _div(self.len, self.max - self.min)
            self.offset = self.min
        elif self.type == LOG:
            self.coef = _div(self.len, _log10(_div(self.max, self.min)))
            self.offset = _log10(self.min)

    def update_axis_range(self, mn, mx):
        if mn > mx:
            self.range_ok = False
            return False
        if self.min == mn and self.max == mx:
            return True
        self.min, self.max = mn, mx
        self._update_coef()
        self.range_ok = True
        return True

    def update_canvas_len(self, length):
        if length < 0:
            self.len_ok = False
            return False
        if self.len == length:
            return True
        self.len = length
        self._update_coef()
        self.len_ok = True
        return True

    def update_map_type(self, t, inverted):
        if not (0 <= t < 2):
            self.type_ok = False
            return False
        if self.type == t and self.inverted == bool(inverted):
            return True
        self.type, self.inverted = t, bool(inverted)
        self._update_coef()
        self.type_ok = True
        return True

    def map(self, v):
        if self.type == LINEAR:
            d = v - self.offset
        elif self.type == LOG:
            if v < 0:
                return 0.0
            d = _log10(v) - self.offset
        else:
            return 0.0
        return self.len - self.coef * d if self.inverted else self.coef * d

    def remap(self, px):
        if self.type not in (LINEAR, LOG):
            return 0.0
        u = _div((self.len - px) if self.inverted else px, self.coef) + self.offset
        return u if self.type == LINEAR else _exp10(u)

    def has_invalid_map_setting(self):
        if not self.range_ok or not self.len_ok or not self.type_ok:
            return True
        if self.type == LOG and (self.min <= 0 or self.max <= 0):
            return True
        return False

    def slice_axis_range(self, step, limit=100000):
        """Linear ticks.  Original quirk: starts one step after ceil(min/step)*step and
        emits one value beyond max."""
        if self.has_invalid_map_setting():
            return []
        x = math.ceil(_div(self.min, step)) * step if math.isfinite(_div(self.min, step)) else _div(self.min, step) * step
        if not (self.max >= x):
            return []
        out = []
        while True:
            x += step
            out.append(x)
            if not (self.max >= x):
                break
            if len(out) > limit:
                raise ValueError("non-terminating tick spec (step <= 0); the original would hang")
        return out

    def slice_axis_range_in_canvas(self, step, limit=1000000):
        """Value under every `step` pixels: remap(0), remap(step), ... while p <= len."""
        if self.has_invalid_map_setting() or not (self.len >= 0):
            return []
        out = []
        p = 0.0
        while True:
            out.append(self.remap(p))
            p = float(_trunc_i32(p + step))
            if not (self.len >= p):
                break
            if len(out) > limit:
                raise ValueError("non-terminating canvas slice; the original would hang")
        return out

    def log_slice_axis_range(self, digits):
        """Log ticks digit*10^e for digits in `digits`, from min up to max."""
        if self.has_invalid_map_setting():
            return []
        m = self.min if not (self.min <= 0) else 0.01
        e = _trunc_i32(math.floor(_log10(m)))
        d = _trunc_i32(math.floor(_div(m, _exp10(float(e)))))
        out = []
        guard = 0
        while True:
            if d > 9:
                e += 1
                d = 1
            v = _exp10(float(e)) * float(d)
            if v > self.max:
                return out
            if d in digits:
                out.append(v)
            d += 1
            guard += 1
            if guard > 100000:
                raise ValueError("non-terminating log slice")


# --------------------------------------------------------------------------- labels / ticks
def _fmt_g6(a):
    """QString::number(a, 'g', 6).  Same layout as C "%.6g", but Qt 5.15 rounds exact decimal ties
    half-up (15385.25 -> "15385.3", C gives "15385.2"), so the digits are produced with decimal."""
    if a != a:
        return "nan"
    if a == INF:
        return "inf"
    if a == -INF:
        return "-inf"
    if a == 0:
        return "0"
    sign = "-" if a < 0 else ""
    d = decimal.Decimal(abs(a))                      # exact binary value
    e = d.adjusted()                                 # decimal exponent of the first digit
    with decimal.localcontext() as ctx:
        ctx.prec = 60
        q = d.scaleb(5 - e).quantize(decimal.Decimal(1), rounding=decimal.ROUND_HALF_UP)
    digits = str(int(q))
    if len(digits) == 7:                             # 999999.5 -> 1000000
        digits = digits[:6]
        e += 1
    if e < -4 or e >= 6:
        m = digits.rstrip("0")
        m = m[0] + ("." + m[1:] if len(m) > 1 else "")
        return "%s%se%s%02d" % (sign, m, "-" if e < 0 else "+", abs(e))
    if e >= 0:
        ip, fp = digits[:e + 1], digits[e + 1:].rstrip("0")
    else:
        ip, fp = "0", ("0" * (-e - 1) + digits).rstrip("0")
    return sign + ip + ("." + fp if fp else "")


def make_label(v, disp_minus, disp_plus, use_unit_prefix):
    a = abs(v)
    if not use_unit_prefix:
        s = _fmt_g6(a)
    elif v == 0:
        s = "0"
    elif a >= 1e6:
        s = "%dM" % _trunc_i32(a / 1e6)
    elif a >= 1e3:
        s = "%dk" % _trunc_i32(a / 1e3)
    elif a >= 1.0:
        s = _fmt_g6(a)
    elif a >= 1e-3:
        s = "%dm" % _trunc_i32(a / 1e-3)
    elif a >= 1e-6:
        s = "%du" % _trunc_i32(a / 1e-6)
    elif a >= 1e-9:
        s = "%dn" % _trunc_i32(a / 1e-9)
    else:
        s = "%dp" % _trunc_i32(a / 1e-12)
    if v < 0 and disp_minus:
        s = "-" + s
    if v > 0 and disp_plus:
        s = "+" + s
    return s


def scale_lines(axis, spec, disp_minus, disp_plus, use_unit_prefix):
    """spec: int/float -> linear step; list of ints -> log digits (QML passes a JS array).
    Anything else -> [] ("no match lineSpecification")."""
    if isinstance(spec, bool):
        return []
    if isinstance(spec, (int, float)):
        values = axis.slice_axis_range(float(spec))
    elif isinstance(spec, (list, tuple)):
        values = axis.log_slice_axis_range([int(x) for x in spec if 1 <= int(x) <= 9])
    else:
        return []
    return [{"pos": axis.map(v), "label": make_label(v, disp_minus, disp_plus, use_unit_prefix)} for v in values]


class GraphCalc:
    """YQGraphCalc: X axis never inverted, Y axis always inverted (pixel 0 = top)."""

    def __init__(self):
        self.x_min = self.x_max = self.y_min = self.y_max = 0.0
        self.x_axis = GraphAxisMap()
        self.y_axis = GraphAxisMap()

    def set_x_min(self, v):
        self.x_min = v
        self.x_axis.update_axis_range(v, self.x_max)

    def set_x_max(self, v):
        self.x_max = v
        self.x_axis.update_axis_range(self.x_min, v)

    def set_y_min(self, v):          # binary symbol: setGraphYMax (misnamed)
        self.y_min = v
        self.y_axis.update_axis_range(v, self.y_max)

    def set_y_max(self, v):          # binary symbol: setGraphYMin (misnamed)
        self.y_max = v
        self.y_axis.update_axis_range(self.y_min, v)

    def set_canvas_width(self, v):
        self.x_axis.update_canvas_len(v)

    def set_canvas_height(self, v):
        self.y_axis.update_canvas_len(v)

    def set_x_map_type(self, t):
        if 0 <= t <= 1:
            self.x_axis.update_map_type(t, False)

    def set_y_map_type(self, t):
        if 0 <= t <= 1:
            self.y_axis.update_map_type(t, True)

    def plot_x_positions(self):
        return self.x_axis.slice_axis_range_in_canvas(1.0)

    def canvas_x(self, v):
        return self.x_axis.map(v)

    def canvas_y(self, v):
        return self.y_axis.map(v)

    def value_x(self, px):
        return self.x_axis.remap(px)

    def value_y(self, px):
        return self.y_axis.remap(px)

    # defaults differ per subclass, see below
    _X_DEFAULTS = (False, False, False)
    _Y_DEFAULTS = (False, False, False)

    def x_scale_lines(self, spec, disp_minus=None, disp_plus=None, use_unit_prefix=None):
        d = self._X_DEFAULTS
        return scale_lines(self.x_axis, spec, d[0] if disp_minus is None else disp_minus,
                           d[1] if disp_plus is None else disp_plus, d[2] if use_unit_prefix is None else use_unit_prefix)

    def y_scale_lines(self, spec, disp_minus=None, disp_plus=None, use_unit_prefix=None):
        d = self._Y_DEFAULTS
        return scale_lines(self.y_axis, spec, d[0] if disp_minus is None else disp_minus,
                           d[1] if disp_plus is None else disp_plus, d[2] if use_unit_prefix is None else use_unit_prefix)


# --------------------------------------------------------------------------- EQ filters
# Coefficients are [b0, b1, b2, a1, a2] with H(z) = (b0 + b1 z^-1 + b2 z^-2) / (1 - a1 z^-1 - a2 z^-2)
FT_PEQ, FT_LSHELF6, FT_LSHELF12, FT_HSHELF6, FT_HSHELF12, FT_HPF, FT_LPF, FT_NONE = range(8)
BAND1, BAND2, BAND3, BAND4, BAND5, BAND6, BAND_ALL = range(7)
P_F, P_G, P_Q = 0, 1, 2
EQ_GRAPH_SAMPLE_RATE = 480000.0


def _poly2z(num, den):
    """Bilinear transform of (n0 + n1/s + n2/s^2)/(d0 + d1/s + d2/s^2) written with t = tan(w/2) folded
    into the polynomial terms (x0 = s^2 term, x1 = s term * t, x2 = const term * t^2)."""
    dn = den[0] + den[1] + den[2]
    return [(num[0] + num[1] + num[2]) / dn, -2.0 * (num[0] - num[2]) / dn, (num[0] - num[1] + num[2]) / dn,
            2.0 * (den[0] - den[2]) / dn, -(den[0] - den[1] + den[2]) / dn]


def coef_peq(F, fs, G, Q):
    g = 10.0 ** (abs(G) / 20.0)
    t = math.tan(F * math.pi / fs)
    if G >= 0:
        N, D = g * t / Q, t / Q
    elif G < 0:
        N, D = t / Q, g * t / Q
    else:
        return None                      # NaN gain: original leaves coefficients untouched
    return _poly2z((1.0, N, t * t), (1.0, D, t * t))


def coef_low_shelf12(F, G, fs):
    g = 10.0 ** (abs(G) / 20.0)
    t = math.tan(F * math.pi / fs)
    r = math.sqrt(2.0) * t
    P = (1.0, r, t * t)
    S = (1.0, r / math.sqrt(g), t * t / g)
    return _poly2z(P, S) if G >= 0 else _poly2z(S, P)


def coef_high_shelf12(F, G, fs):
    g = 10.0 ** (abs(G) / 20.0)
    t = math.tan(F * math.pi / fs)
    r = math.sqrt(2.0) * t
    P = (1.0, r, t * t)
    S = (1.0, r * math.sqrt(g), g * t * t)
    if G >= 0:
        c = _poly2z(P, S)
        return [c[0] * g, c[1] * g, c[2] * g, c[3], c[4]]
    c = _poly2z(S, P)
    return [c[0] / g, c[1] / g, c[2] / g, c[3], c[4]]


def coef_low_shelf6(F, G, fs):
    g = 10.0 ** (G / 20.0)               # signed: the only variant that does not use |G|
    t = math.tan(F * math.pi / fs)
    if G >= 0:
        dn = g + t
        return [(t + 1.0) * g / dn, -g * (1.0 - t) / dn, 0.0, (g - t) / dn, 0.0]
    gt = g * t
    dn = t + 1.0
    return [(gt + 1.0) / dn, -(1.0 - gt) / dn, 0.0, (1.0 - t) / dn, 0.0]


def coef_high_shelf6(F, G, fs):
    g = 10.0 ** (abs(G) / 20.0)
    t = math.tan(F * math.pi / fs)
    gt = g * t
    if G >= 0:
        dn = gt + 1.0
        return [(t + 1.0) * g / dn, -g * (1.0 - t) / dn, 0.0, (1.0 - gt) / dn, 0.0]
    dn = t + 1.0
    return [(gt + 1.0) / (g * dn), -(1.0 - gt) / (g * dn), 0.0, (1.0 - t) / dn, 0.0]


def coef_hpf2(F, fs):
    t = math.tan(F * math.pi / fs)
    r = -2.0 * math.cos(3.0 * math.pi / 4.0) * t
    dn = 1.0 + r + t * t
    return [1.0 / dn, -2.0 / dn, 1.0 / dn, 2.0 * (1.0 - t * t) / dn, -(1.0 - r + t * t) / dn]


def coef_lpf2(F, fs):
    t = math.tan(F * math.pi / fs)
    r = -2.0 * math.cos(3.0 * math.pi / 4.0) * t
    dn = 1.0 + r + t * t
    return [t * t / dn, 2.0 * t * t / dn, t * t / dn, 2.0 * (1.0 - t * t) / dn, -(1.0 - r + t * t) / dn]


def biquad_power_db(c, f, fs):
    """Filter::power for one biquad: 10*log10(|H|^2), -100.0 if |H|^2 <= 0."""
    w = f * (2.0 * math.pi) / fs
    z1 = complex(math.cos(w), -math.sin(w))
    num = c[0] + c[1] * z1 + (c[2] * z1) * z1
    den = (1.0 - c[3] * z1) - (c[4] * z1) * z1
    d2 = (den * den.conjugate()).real
    h = (num * den.conjugate())
    h = complex(_div(h.real, d2), _div(h.imag, d2))
    p = h.real * h.real + h.imag * h.imag
    if p > 0:
        return math.log10(p) * 10.0
    return -100.0


def filter_coefs(ftype, F, G, Q, fs=EQ_GRAPH_SAMPLE_RATE, previous=None):
    """What YQEQGraphCalc::updateFilter puts into the band's Filter."""
    if ftype == FT_PEQ:
        c = coef_peq(F, fs, G, Q)
        return previous if c is None else c
    if ftype == FT_LSHELF6:
        return coef_low_shelf6(F, G, fs)
    if ftype == FT_LSHELF12:
        return coef_low_shelf12(F, G, fs)
    if ftype == FT_HSHELF6:
        return coef_high_shelf6(F, G, fs)
    if ftype == FT_HSHELF12:
        return coef_high_shelf12(F, G, fs)
    if ftype == FT_HPF:
        return coef_hpf2(F, fs)
    if ftype == FT_LPF:
        return coef_lpf2(F, fs)
    if ftype == FT_NONE:
        return [0.0] * 5
    return previous


class EQGraphCalc(GraphCalc):
    """YQEQGraphCalc (QML: YQEqGraphCalc)."""
    _X_DEFAULTS = (False, False, True)
    _Y_DEFAULTS = (False, False, False)

    def __init__(self):
        super().__init__()
        self.sample_rate = EQ_GRAPH_SAMPLE_RATE
        self.set_x_map_type(LOG)
        self.set_y_map_type(LINEAR)
        self.on = {}
        self.ftype = {}
        self.params = {}
        self.coefs = {}
        for b in range(6):
            self.on[b] = False
            self.ftype[b] = FT_NONE
            self.params[b] = {P_F: 100.0, P_G: 20.0, P_Q: 1.0}
            self.coefs[b] = [0.0] * 5
        self.on[BAND_ALL] = False

    def set_band_on_off(self, band, on):
        if 0 <= band <= 5 or band == BAND_ALL:
            self.on[band] = bool(on)
            return True
        return False

    def set_band_filter_type(self, band, ftype):
        if 0 <= band <= 5:
            self.ftype[band] = ftype
            return True
        return False

    def set_band_filter_param(self, band, ptype, value):
        if 0 <= band <= 5:
            self.params[band][ptype] = value
            return True
        return False

    def update_filter(self, band):
        if band == BAND_ALL:
            for b in range(6):
                self.update_filter(b)
            return
        if not (0 <= band <= 5):
            return
        p = self.params[band]
        self.coefs[band] = filter_coefs(self.ftype[band], p[P_F], p[P_G], p[P_Q], self.sample_rate, self.coefs[band])

    def band_power(self, band, f):
        if 0 <= band <= 5:
            if not self.on[band] or self.ftype[band] == FT_NONE:
                return 0.0
            return biquad_power_db(self.coefs[band], f, self.sample_rate)
        if band == BAND_ALL:
            if not self.on[BAND_ALL]:
                return 0.0
            s = 0.0
            for b in range(6):
                s += self.band_power(b, f)
            return s
        return 0.0

    def generate_graph_path(self, band):
        """List of (x, y) canvas points, one per pixel column 0..floor(width)."""
        if not (0 <= band < 7):
            return []
        self.update_filter(band)
        return [(self.x_axis.map(f), self.y_axis.map(self.band_power(band, f))) for f in self.plot_x_positions()]


# --------------------------------------------------------------------------- compressor curve
CP_THRESHOLD, CP_RATIO, CP_KNEE, CP_GAIN = range(4)


class CompCalc2:
    def __init__(self):
        self.threshold = 0.0
        self.ratio = 0.0     # slope reduction 0..1 (= 1 - 1/R)
        self.knee = 0.0
        self.gain = 0.0

    def set_threshold(self, v):
        self.threshold = v

    def set_ratio(self, v):
        m = v if v > 0.0 else (v if v != v else 0.0)       # maxsd(0, v) (NaN passes through)
        self.ratio = m if m < 1.0 else (m if m != m else 1.0)

    def set_knee(self, v):
        self.knee = v

    def set_gain(self, v):
        self.gain = v

    def calc(self, x):
        k = self.knee
        if k == 0:
            d = x - self.threshold
            y = x - d * self.ratio if d > 0 else x
        elif k > 0:
            d = x - self.threshold
            q = d / k
            if q < -1.0:
                y = x
            elif q < 1.0:
                q1 = q + 1.0
                y = x + (q1 * q1) * (k * -0.25 * self.ratio)
            else:
                y = x - d * self.ratio
        else:
            return 0.0
        return y + self.gain


class CompGraphCalc(GraphCalc):
    """YQCompGraphCalc."""
    _X_DEFAULTS = (True, True, False)
    _Y_DEFAULTS = (True, True, False)

    def __init__(self):
        super().__init__()
        self.set_x_map_type(LINEAR)
        self.set_y_map_type(LINEAR)
        self.calc = CompCalc2()
        self.params = {CP_THRESHOLD: 0.0, CP_RATIO: 0.0, CP_KNEE: 0.0, CP_GAIN: 0.0}

    def set_comp_param(self, ptype, value):
        if ptype >= 4:
            return False
        self.params[ptype] = value
        return True

    def generate_graph_path(self):
        xs = self.plot_x_positions()
        c = self.calc
        c.set_threshold(self.params[CP_THRESHOLD])
        c.set_ratio(self.params[CP_RATIO])
        c.set_knee(self.params[CP_KNEE])
        c.set_gain(self.params[CP_GAIN])
        return [(self.x_axis.map(x), self.y_axis.map(c.calc(x))) for x in xs]


# --------------------------------------------------------------------------- dead code kept for completeness
COMPCALC_TABLE2RATIO = [
    1.0, 1.05, 1.1, 1.15, 1.2, 1.25, 1.3, 1.35, 1.4, 1.45, 1.5, 1.55, 1.6, 1.65, 1.7, 1.75,
    1.8, 1.85, 1.9, 1.95, 2.0, 2.05, 2.1, 2.15, 2.2, 2.25, 2.3, 2.35, 2.4, 2.45, 2.5, 2.55,
    2.6, 2.65, 2.7, 2.75, 2.8, 2.85, 2.9, 2.95, 3.0, 3.05, 3.1, 3.15, 3.2, 3.25, 3.3, 3.35,
    3.4, 3.45, 3.5, 3.55, 3.6, 3.65, 3.7, 3.75, 3.8, 3.85, 3.9, 3.95, 4.0, 4.1, 4.2, 4.3,
    4.4, 4.5, 4.6, 4.7, 4.8, 4.9, 5.0, 5.2, 5.4, 5.6, 5.8, 6.0, 6.2, 6.4, 6.6, 6.8,
    7.0, 7.5, 8.0, 8.5, 9.0, 9.5, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0,
    20.0, 22.0, 24.0, 26.0, 28.0, 30.0, 32.0, 34.0, 36.0, 38.0, 40.0, 45.0, 50.0, 55.0, 60.0, 65.0,
    70.0, 80.0, 90.0, 100.0, 150.0, 200.0, 300.0, 500.0, 3000.0,
]
assert len(COMPCALC_TABLE2RATIO) == 121


def table2ratio(n):
    return COMPCALC_TABLE2RATIO[n] if 0 <= n <= 120 else 0.0


def table2threshold(n):
    return float(-n) * 0.2


def table2threshold_offset(n):
    return float(n) * 0.2 + -20.0


class CompCalc:
    """Version-1 compressor curve.  No callers in AG Controller 1.0.2."""

    def __init__(self):
        self.drive = 0.0
        self.threshold = 0.0
        self.offset = 0.0
        self.ratio_factor = 0.6
        self.knee = 1

    def _t(self):
        d, o = self.drive, self.offset
        if o < 0:
            t = o + d
            if d >= -6.2:
                t = d * t / -6.2
            return t
        return o + d

    def calc_threshold(self):
        self.threshold = max(-54.0, self._t())

    def set_drive(self, x):
        self.drive = float(-_trunc_i32(x)) * 0.2
        self.threshold = min(0.0, max(-54.0, self._t()))

    def set_offset(self, x):
        self.offset = float(_trunc_i32(x)) * 0.2 + -20.0
        self.threshold = min(0.0, max(-54.0, self._t()))

    def gain_makeup(self):
        if self.threshold < -54.0:
            self.threshold = -54.0
        elif self.threshold > 0.0:
            self.threshold = 0.0

    def set_ratio(self, x):
        self.ratio_factor = 1.0 - 1.0 / COMPCALC_TABLE2RATIO[_trunc_i32(x)]

    def set_knee(self, k):
        self.knee = k

    def get_comp_curve(self, x):
        thr = self.threshold
        o = max(-30.0, x - thr) / 20.0
        rf = self.ratio_factor
        g = 1.0
        if thr == 0 or self.knee not in (0, 1):
            if o > 0:
                g = _exp10(-rf * o)
        elif self.knee == 1:
            if o > 0.5:
                g = _exp10(-rf * o)
            elif o > -0.5:
                u = o + 0.5
                g = _exp10(-rf * (0.5 * u * u))
        else:
            if o > 1.3:
                g = _exp10(-rf * o)
            elif o > -1.3:
                u = o + 1.3
                g = _exp10(-0.19231 * u * u * rf)
        return _log10(g) * 20.0 + x


def yamaha_calc_freq_resp(f, c, T):
    """yamaha_calcFreqResp(f, {b0,b1,b2,a1,a2}, T = 1/fs) -> dB.  No callers in the app."""
    if c is None:
        return 0.0
    b0, b1, b2, a1, a2 = c
    s = math.sin(f * math.pi * T)
    p = 4.0 * s * s
    num = (b0 + b1 + b2) ** 2 + p * (b0 * b2 * p - (b1 * (b0 + b2) + 4.0 * b0 * b2))
    den = (1.0 - a1 - a2) ** 2 + p * (-a2 * p - (a2 * -4.0 - a1 * (1.0 - a2)))
    return _log10(_div(num, den)) * 10.0


# --------------------------------------------------------------------------- meters
METER_IDS = {
    0: ("METER_DUMMY", 0, 0), 1: ("METER_CH1_Input", 0, 0), 2: ("METER_CH2_Input", 0, 1),
    3: ("METER_CH1_CompGR", 1, 0), 4: ("METER_CH2_CompGR", 1, 1), 5: ("METER_CH1_Output", 2, 0),
    6: ("METER_CH2_Output", 2, 1), 7: ("METER_Effect_L", 3, 0), 8: ("METER_Effect_R", 3, 1),
    9: ("METER_MasterOut_L", 4, 0), 10: ("METER_MasterOut_R", 4, 1), 11: ("METER_CH1_Output_AG01", 5, 0),
}
METER_MAX_ID = 12
METER_POOL_GROUP_SIZES = [2, 2, 2, 2, 2, 1]
METER_ERR = 0x80000000


def meter_minimum(meter_id):
    return 48 if meter_id in (3, 4) else 36


def meter_maximum(meter_id):
    return 108 if meter_id in (3, 4) else 127


class MeterPool:
    def __init__(self):
        self.data = {}

    def initialize(self):
        for g, n in enumerate(METER_POOL_GROUP_SIZES):
            for i in range(n):
                self.data.setdefault((g, i), 0)

    def set(self, group, index, value):
        if group > 5 or index >= METER_POOL_GROUP_SIZES[group]:
            return METER_ERR
        self.data[(group, index)] = value & 0xFF
        return 0

    def get(self, group, index):
        """-> (status, value or None)"""
        if group > 5 or index >= METER_POOL_GROUP_SIZES[group] or (group, index) not in self.data:
            return METER_ERR, None
        return 0, self.data[(group, index)]

    def reset(self):
        for (g, i) in self.data:
            self.data[(g, i)] = 126 if g == 1 else 0


def level_meter_fraction(v, meter_id=1):
    """AGLevelMeter.qml: lit fraction of the bar (0..1)."""
    mn, mx = meter_minimum(meter_id), meter_maximum(meter_id)
    return 0.0 if v <= mn else (v - mn) / (mx - mn)


def level_meter_peak(v, meter_id=1):
    return v >= meter_maximum(meter_id) - 3


def gr_meter_fraction(v, meter_id=3):
    """AGGRMeter.qml: length of the amber bar measured from the top, as a fraction of the height."""
    mn, mx = meter_minimum(meter_id), meter_maximum(meter_id)
    if v <= mn or v >= mx:
        return 0.0
    return 1.0 - (v - mn) / (mx - mn)


if __name__ == "__main__":
    eq = EQGraphCalc()
    eq.set_x_min(20); eq.set_x_max(20000); eq.set_y_min(-20); eq.set_y_max(20)
    eq.set_canvas_width(300); eq.set_canvas_height(150)
    for b in range(5):
        eq.set_band_on_off(b, True)
    eq.set_band_on_off(BAND_ALL, True)
    eq.set_band_filter_type(0, FT_PEQ); eq.set_band_filter_param(0, P_F, 1000); eq.set_band_filter_param(0, P_G, 6)
    print(eq.x_scale_lines([1]))
    print(eq.y_scale_lines(10))
    print(eq.generate_graph_path(BAND_ALL)[:3])
