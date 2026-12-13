#!/usr/bin/env python3
"""Generates test vectors for `agcheck params` from the Python reference (spec/reference/params.py).

usage: gen_params_vectors.py <out.json>

File: {"cases": [[function, [args...], expected], ...]}
Encoding of expected values (type and exact value are checked):
  "i<decimal>" int, "b0"/"b1" bool, "s<text>" str, "n" None, "d<16 hex>" float (IEEE bits), JSON array = tuple/list,
  "x" = the reference raises, "o" = the reference yields an integer outside Int64 (Swift returns nil for x and o;
  a top-level None is also nil in Swift where the Swift function returns an Optional).
Arguments: JSON ints, JSON strings, floats as "d<16 hex>", lists.
"""
import glob, json, math, os, random, struct, sys

P = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(P, '..', 'spec', 'reference'))
import params as pm          # noqa: E402
import comp_levels as cl     # noqa: E402

PRESET_DIR = os.path.join(P, '..', 'spec', 'data', 'presets')
rng = random.Random(20261213)
cases = []
RAISES = (IndexError, KeyError, ValueError, OverflowError, AssertionError, ZeroDivisionError, struct.error)
I64 = 2 ** 63


def dbits(x):
    return 'd%016x' % struct.unpack('<Q', struct.pack('<d', x))[0]


def enc(v):
    if isinstance(v, bool):
        return 'b1' if v else 'b0'
    if isinstance(v, int):
        return 'i%d' % v
    if isinstance(v, float):
        return dbits(v)
    if isinstance(v, str):
        return 's' + v
    if v is None:
        return 'n'
    if isinstance(v, (tuple, list)):
        return [enc(x) for x in v]
    if isinstance(v, dict):
        return [[enc(k), enc(x)] for k, x in v.items()]
    raise TypeError(type(v))


def earg(a):
    if isinstance(a, float):
        return dbits(a)
    if isinstance(a, (list, tuple)):
        return [earg(x) for x in a]
    return a


def big(v):
    """True when an int (possibly nested) is outside Int64."""
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return not -I64 <= v < I64
    if isinstance(v, (tuple, list)):
        return any(big(x) for x in v)
    return False


def call(name, fn, *args, post=None):
    try:
        r = fn(*args)
        if post:
            r = post(r)
        r = 'o' if big(r) else enc(r)
    except RAISES:
        r = 'x'
    cases.append([name, [earg(a) for a in args], r])


def raw(name, args, expected):
    cases.append([name, [earg(a) for a in args], expected])


PIDS = list(range(82))
BAD_PIDS = [82, 83, 100, 1000, -1, -7, -45, -69, -82, -83, -200]
ET = [0, 1, 2, 3]

# ------------------------------------------------------------------------------------------------ constants
raw('const', ['params'], enc([list(r) for r in pm.PARAMS]))
raw('const', ['meters'], enc(pm.METERS))
raw('const', ['scene_type_keys'], enc([[t, list(pm.SCENE_TYPE_KEYS[t])] for t in sorted(pm.SCENE_TYPE_KEYS)]))
raw('const', ['id_by_qml'], enc(sorted(pm.ID_BY_QML.items())))
raw('const', ['id_by_key'], enc(sorted(pm.ID_BY_KEY.items())))
raw('const', ['misc'], enc([pm.PARAM_MAX, pm.ID_COMP_EQ_ON, pm.DIRTY_UI, pm.DIRTY_LOAD, pm.N_FREQ, pm.N_GAIN, pm.N_Q,
                            pm.K_FREQ_INDEX, pm.FLT_MIN, pm.MODEL_BITMAP_DEFAULT, pm.CURRENT_SCENE_ID, pm.RATIO_INF_TEXT]))
raw('const', ['freq_table'], enc(pm.FREQ_TABLE))
raw('const', ['freq_slice'], enc(sorted(pm.FREQ_SLICE.items())))
raw('const', ['q_table'], enc(pm.Q_TABLE))
raw('const', ['ratio_table'], enc(pm.RATIO_TABLE))
raw('const', ['peq_type_text'], enc(pm.PEQ_TYPE_TEXT))
raw('const', ['freq_grid'], enc(pm.FREQ_GRID))
raw('const', ['q_grid'], enc(pm.Q_GRID))
raw('const', ['band_init'], enc(pm.BAND_INIT))
raw('const', ['scene_is_user'], enc(sorted(pm.SCENE_IS_USER.items())))
raw('const', ['scene_default_name'], enc(sorted(pm.SCENE_DEFAULT_NAME.items())))
raw('const', ['model_ids'], enc(sorted(pm.MODEL_IDS.items())))
raw('const', ['model_names'], enc(pm.MODEL_NAMES))
raw('const', ['midi_port_names'], enc(pm.MIDI_PORT_NAMES))
raw('const', ['scene_slots'], enc(sorted(pm.SCENE_SLOTS.items())))
raw('const', ['data_type_scene_types'], enc(sorted(pm.DATA_TYPE_SCENE_TYPES.items())))
raw('const', ['ch_category_images'], enc(pm.CH_CATEGORY_IMAGES))
raw('const', ['rev_category_images'], enc(pm.REV_CATEGORY_IMAGES))


def fnv(b):
    h = 0xcbf29ce484222325
    for i in range(0, len(b), 1):
        h = ((h ^ b[i]) * 0x100000001b3) & 0xffffffffffffffff
    return h


pm._load_limits()
import zlib  # noqa: E402
with open(os.path.join(pm._HERE, 'data', 'eq_ui_limit_tables.json')) as f:
    _meta = json.load(f)
with open(os.path.join(pm._HERE, 'data', 'eq_ui_limit_tables.bin.zlib'), 'rb') as f:
    _blob = zlib.decompress(f.read())
for _name, (_off, _size) in sorted(_meta['tables'].items()):
    # hash of every 7th byte block keeps the generator fast while still covering the whole table
    raw('tabhash', [_name], ['i%d' % _size, 's%016x' % fnv(_blob[_off:_off + _size:7]),
                             's%016x' % fnv(_blob[_off + 3:_off + _size:11])])

# ------------------------------------------------------------------------------------------------ bridge / csv
for pid in PIDS + BAD_PIDS:
    s = pm.PARAMS[pid][pm.P_SCALE] if -82 <= pid < 82 else 1000
    vals = {0, 1, -1, s, -s, s - 1, -s + 1, s + 1, -s - 1, 999999, -999999, 2 ** 31 - 1, -2 ** 31, 20000000, 12345678}
    vals |= {rng.randint(-200000, 200000) for _ in range(12)}
    for v in sorted(vals):
        call('bv', pm.bridge_value, pid, v)
        call('b2s', pm.bridge_to_stored, pid, v)

CSV_TEXTS = ['', ' ', '0', '-0', '0.0', '-0.0', '1', '-1', '1.5', '-1.5', '0.7', '0.63', '3.1', '-4.2', '18.7', '10.1',
             '2.8', '0.001', '0.0005', '0.0015', '-0.0005', '0.0004999', '0.9999', '0.99999', '1e3', '1E3', '1e-3',
             '1.5e2', '-2.5E-1', '1e', '1e+', 'e5', '.5', '5.', '.', '+.5', '-.5e1', '+5', '--5', '+-5', ' 12 ',
             '\t12\n', '12 3', '1,5', 'abc', '12abc', 'abc12', '0x10', '0x1p3', 'inf', '-inf', 'Infinity', 'INF',
             'infinit', 'nan', 'NaN', '-nan', '1_000', '1__0', '_1', '1_', '1_.5', '1._5', '1.5_5', '1e1_0', '1_e5',
             '1e_5', '1e40', '1e39', '3.4028235e35', '3.4028236e35', '3.5e35', '-3.5e35', '1e36', '1e300', '1e999',
             '-1e999', '1e-400', '9223372036854775', '9223372036854775.807', '9223372036854776', '-9223372036854775.808',
             '-9223372036854777', '9.3e15', '1e16', '1e17', '1e20', '-1e20', '2147483.647', '2147483.648', '-2147483.648',
             '20000', '19999.9995', '0.1', '0.11', '0.125', '0.14', '00012.50', '1.0000000000000001', '4.35', '4.345',
             '0.0000001', '123456.789', '16777.217', '16777.216', ' 1 ', '1\x1c', '\x0b2\x0c', '1.e2', '.e2',
             '1.5.2', '١٢', '١٢.٥', '1\x1c\u00a0', '\u00a0\x1c1', '\u20031.5\u3000', '1\u00e9', '٣e٣', '٣_٣', 'é', '１', "1'", '1 ', ' 1', '+', '-', '+inf', '+nan', 'in f',
             '- 1', '1 e5', '1e 5', '1E+05', '1e-05', '0e0', '-0e0', '00', '0_0', '1.5e+3', '1.e', 'infinity ', ' NAN ']
for t in CSV_TEXTS:
    call('c2s', pm.csv_to_stored, t)
for _ in range(4000):
    k = rng.random()
    if k < 0.3:
        t = '%.*f' % (rng.randint(0, 6), rng.uniform(-200, 200))
    elif k < 0.5:
        t = repr(rng.uniform(-20000, 20000))
    elif k < 0.6:
        t = '%d' % rng.randint(-10 ** 6, 10 ** 6)
    elif k < 0.7:
        t = '%.*e' % (rng.randint(0, 8), rng.uniform(-1, 1) * 10 ** rng.randint(-8, 22))
    elif k < 0.8:
        t = '%d.%s5' % (rng.randint(-300, 300), '%03d' % rng.randint(0, 999))       # ties in the 4th decimal
    elif k < 0.9:
        t = rng.choice([' ', '', '\t']) + '%g' % rng.uniform(-1e5, 1e5) + rng.choice([' ', '', '\n', 'x', '_', '_1'])
    else:
        t = ''.join(rng.choice('0123456789.eE+-_ x') for _ in range(rng.randint(1, 8)))
    call('c2s', pm.csv_to_stored, t)

S2C = [0, 1, -1, 5, -5, 10, 499, 500, 501, 999, 1000, 1001, -999, -1000, 1500, -4200, 20000000, 2 ** 31 - 1, -2 ** 31,
       2 ** 53, 2 ** 53 + 1, -2 ** 53 - 1, 2 ** 62, 2 ** 63 - 1, -2 ** 63 + 1, 123456789, 999999, 1234567890123456789]
for v in S2C + [rng.randint(-10 ** 7, 10 ** 7) for _ in range(1500)] + [rng.randint(-10 ** 17, 10 ** 17) for _ in range(300)]:
    call('s2c', pm.stored_to_csv, v)

# ------------------------------------------------------------------------------------------------ expressions
def bridge_samples(pid):
    r = pm.PARAMS[pid]
    e = r[pm.P_EXPR]
    out = set()
    if e in ('PEQFrequency', 'PEQQ'):
        t = pm._table_for(pid)
        for raw_, _t in t:
            out |= {raw_ - 1, raw_, raw_ + 1}
        lo, hi = t[0][0], t[-1][0]
        out |= {rng.randint(lo, hi) for _ in range(60)}
        out |= {lo - 1000, hi + 1000, 0, -1, -10 ** 6, 10 ** 9, 20000, 20000000, 19000000, 100, 10000}
    elif e == 'COMPRatio':
        for raw_, _t in pm.RATIO_TABLE:
            out |= {raw_ - 1, raw_, raw_ + 1}
        out |= {0, 1, -1, 1000, 14, 15, 999998, 10 ** 6} | {rng.randint(0, 30000) for _ in range(30)}
    else:
        lo, hi = r[pm.P_MIN], r[pm.P_MAX]
        if hi - lo <= 400:
            out |= set(range(lo - 12, hi + 13))
        else:
            out |= set(range(lo - 12, lo + 120)) | set(range(hi - 120, hi + 13)) | {rng.randint(lo, hi) for _ in range(200)}
        out |= {0, 1, -1, 2, 9, 10, 11, -9, -10, -11, 99, 100, 101, -141, -142, -140, 1000, -1000, 123456, -123456,
                2 ** 31 - 1, -2 ** 31}
    return sorted(out)


for pid in PIDS:
    bs = bridge_samples(pid)
    for et in ET:
        for b in bs:
            call('ev', pm.expr_value, pid, b, et)
    e = pm.PARAMS[pid][pm.P_EXPR]
    if e in ('PEQFrequency', 'PEQQ', 'COMPRatio'):
        n = len(pm._table_for(pid)) if e != 'COMPRatio' else 15
        idx = list(range(-5, n + 6)) + [1000, -1000, 2 ** 31 - 1]
        sv = sorted(set(idx) | set(bs))
    else:
        sv = sorted(set(bs[::3]) | {0, 1, -1, 5})
    for et in ET:
        for v in sv:
            call('es', pm.expr_set_value, pid, v, et)
        for v in bs[::7] + [0, 1, -1, 4, 5, -15, 25, -141, 993]:
            call('tr', pm.translate, pid, v, et)
for pid in PIDS + BAD_PIDS:
    for et in ET:
        call('ei', pm.expr_initial, pid, et)
        call('emin', pm.expr_minimum, pid, et)
        call('emax', pm.expr_maximum, pid, et)
        call('est', pm.expr_step, pid, et)
        call('esc', pm.expr_scaling, pid, et)
for pid in BAD_PIDS:
    for et in ET:
        for v in (0, 1, -3, 20000, 1100, 700):
            call('ev', pm.expr_value, pid, v, et)
            call('es', pm.expr_set_value, pid, v, et)
            call('tr', pm.translate, pid, v, et)

# ------------------------------------------------------------------------------------------------ EQ limits
NAN, INF = float('nan'), float('inf')
for _ in range(4000):
    t = rng.choice([0, 1, 2, 3, 4, 0, 1, 2, 3, 4, 5, -1, 99])
    b = rng.choice([0, 1, 2, 3, 4, 0, 1, 2, 3, 4, 5, -1, -5, -6])
    call('gl', pm.gain_limits, t, b, rng.randint(0, 40), rng.randint(0, 1024))
    call('ql', pm.q_limits, t, b, rng.randint(0, 1024), rng.randint(0, 360))
for _ in range(600):
    t, b = rng.randint(0, 4), rng.randint(0, 4)
    call('gl', pm.gain_limits, t, b, rng.randint(-45, 45), rng.randint(-1100, 1100))
    call('ql', pm.q_limits, t, b, rng.randint(-1100, 1100), rng.randint(-400, 400))
for a in ((0, 0, 41, 0), (0, 0, 40, 1024), (0, 0, 40, 1025), (0, 0, -41, 0), (0, 0, -42, 1024), (0, 0, 0, -1), (0, 0, 0, -2),
          (0, 0, -41, -1), (1, 4, 41, -1)):
    call('gl', pm.gain_limits, *a)
for a in ((0, 0, 1025, 0), (0, 0, 1024, 360), (0, 0, 1024, 361), (0, 0, -1025, 0), (0, 0, 0, -1), (0, 0, -1026, 360), (2, 2, 0, -2)):
    call('ql', pm.q_limits, *a)

F_SPECIAL = [0.0, -0.0, -5.0, 1.0, 19.999, 20.0, 20.0000001, 20.07, 19999.99, 20000.0, 20000.1, 1e9, INF, -INF, NAN, 1e-300]
fs = list(F_SPECIAL)
for i, gp in enumerate(pm.FREQ_GRID):
    fs.append(gp)
    if i + 1 < len(pm.FREQ_GRID):
        mid = math.sqrt(gp * pm.FREQ_GRID[i + 1])
        fs += [mid, math.nextafter(mid, 0) if hasattr(math, 'nextafter') else mid * (1 - 1e-16), mid * (1 + 1e-13), mid * (1 - 1e-13)]
fs += [r_ / 1000.0 for r_, _t in pm.FREQ_TABLE]
fs += [20.0 * 1000.0 ** rng.random() for _ in range(1500)]
for f in fs:
    call('fi', pm.freq_index, f)
gs = [-0.0, 0.0, -18.0, 18.0, -18.1, 18.1, -17.95, 17.95, 17.949999, 1e9, -1e9, INF, -INF, NAN]
gs += [i / 10.0 for i in range(-185, 186)] + [i / 1000.0 for i in range(-18100, 18100, 37)]
gs += [(i + 0.5) / 10.0 for i in range(-181, 181)] + [rng.uniform(-19, 19) for _ in range(800)]
for g in gs:
    call('gi', pm.gain_index, g)
qs = [-1.0, 0.0, -0.0, 0.01, 0.0100001, 0.05, 0.099, 9.5, 9.99999, 10.0, 10.5, 1e9, INF, -INF, NAN]
qs += list(pm.Q_GRID) + [r_ / 1000.0 for r_, _t in pm.Q_TABLE]
for a, b in zip(pm.Q_GRID, pm.Q_GRID[1:]):
    m = (a + b) * 0.5
    qs += [m, m * (1 - 1e-15), m * (1 + 1e-15), a + (b - a) * 0.5]
qs += [0.1 * 100.0 ** rng.random() for _ in range(1000)] + [i / 1000.0 for i in range(0, 10100, 13)]
for q in qs:
    call('qi', pm.q_index, q)

F_UI = [r_ / 1000.0 for r_, _t in pm.FREQ_TABLE]
G_UI = [i / 10.0 for i in range(-180, 181)]
Q_UI = [r_ / 1000.0 for r_, _t in pm.Q_TABLE]


def rf():
    k = rng.random()
    if k < 0.45:
        return rng.choice(F_UI)
    if k < 0.65:
        return rng.choice(pm.FREQ_GRID)
    if k < 0.97:
        return 20.0 * 1000.0 ** rng.random()
    return rng.choice([0.0, 5.0, 20.0, 20000.0, 30000.0, -3.0, -0.0])


def rg():
    k = rng.random()
    if k < 0.6:
        return rng.choice(G_UI)
    if k < 0.97:
        return rng.uniform(-18.5, 18.5)
    return rng.choice([-0.0, 0.0, 18.0, -18.0, 25.0, -25.0])


def rq():
    k = rng.random()
    if k < 0.5:
        return rng.choice(Q_UI)
    if k < 0.7:
        return rng.choice(pm.Q_GRID)
    if k < 0.97:
        return 0.1 * 100.0 ** rng.random()
    return rng.choice([0.0, -0.0, 0.05, 10.0, 12.0, -1.0])


for t in (0, 1, 2, 3, 4):
    for b in (0, 1, 2, 3, 4):
        # lattice over the whole UI grid
        for f in F_UI[::9] + [F_UI[-1]]:
            for g in G_UI[::30]:
                for q in Q_UI[::8]:
                    call('nq', pm.normalize_eq_q, f, g, q, t, b)
                    call('ng', pm.normalize_eq_gain, f, g, q, t, b)
                    call('nf', pm.normalize_eq_frequency, f, g, q, t, b, 0.0)
                    call('nt', pm.normalize_eq_from_type, f, g, q, t, b)
        for _ in range(250):
            f, g, q = rf(), rg(), rq()
            call('nq', pm.normalize_eq_q, f, g, q, t, b)
            call('ng', pm.normalize_eq_gain, f, g, q, t, b)
            call('nt', pm.normalize_eq_from_type, f, g, q, t, b)
            prev = rng.choice([0.0, 0.0, f, rf(), rf(), f * 0.9, f * 1.1, 1e-39, pm.FLT_MIN, -5.0])
            call('nf', pm.normalize_eq_frequency, f, g, q, t, b, prev)
for _ in range(1500):
    t = rng.choice([0, 1, 2, 3, 4, 5, -1, 7])
    b = rng.choice([0, 1, 2, 3, 4, 5, -1, -2, -5, -6, 9])
    f, g, q = rf(), rg(), rq()
    if rng.random() < 0.08:
        f = rng.choice([NAN, INF, -INF])
    if rng.random() < 0.08:
        g = rng.choice([NAN, INF, -INF])
    if rng.random() < 0.08:
        q = rng.choice([NAN, INF, -INF])
    call('nq', pm.normalize_eq_q, f, g, q, t, b)
    call('ng', pm.normalize_eq_gain, f, g, q, t, b)
    call('nf', pm.normalize_eq_frequency, f, g, q, t, b, rng.choice([0.0, rf(), NAN, INF]))
    call('nt', pm.normalize_eq_from_type, f, g, q, t, b)

for ch in (-3, -2, -1, 0, 1, 2, 3):
    for b in (-2, -1, 0, 1, 2, 3, 4, 7):
        call('ebi', pm.eq_band_ids, ch, b)
rv = {0, -1, 19999, 20000, 20001, 18999999, 19000000, 19000001, 20000000, 25000000, 99, 100, 101, 8999, 9000, 9001, 10000, 12000}
for r_, _t in pm.FREQ_TABLE + pm.Q_TABLE:
    rv |= {r_ - 1, r_, r_ + 1}
rv |= {rng.randint(0, 21000000) for _ in range(300)} | {rng.randint(0, 11000) for _ in range(300)}
for v in sorted(rv):
    call('rdf', pm.round_down_freq, v)
    call('ruf', pm.round_up_freq, v)
    call('rdq', pm.round_down_q, v)
    call('ruq', pm.round_up_q, v)

# ------------------------------------------------------------------------------------------------ scenes: basics
for t in list(range(-2, 16)):
    for i in (0, 1, 5, 9, 10, 25, 99, 100, 1234, -1, -9, -10, -123):
        call('sid', pm.scene_id, t, i)
        call('sfn', pm.scene_filename, t, i)

STRTOD = CSV_TEXTS + ['0x', '0x.', '0xg', '0x1', '0X1F', '0x1.8', '0x.8', '0x1.', '0x1p', '0x1p+', '0x1p-2', '0x1.8p1', '0x1P3q',
                      '-0x10', '+0x.1p4', '0x1p1024', '0x1p1023', '0x1p99999999999999999999', '0x0p99999999999999999999',
                      '-0x1p-1080', '0x1p-99999999999999999999', '0x1.fffffffffffff8p1023', '0x1.fffffffffffff7p1023',
                      '1e5x', '1e+x', '1.5e-', '5.e3', '..5', '.5.5', '-', '+', '+-1', '-+1', 'i', 'in', 'inf', 'infi',
                      'infinity', 'infinityx', 'INFINITY', 'nanx', 'na', '-nan(1)', '  \t\r\n\v\f7.25xyz', '\x1c7', ' 7', '7\x00',
                      '1,2', '1 2', '1\n2', '12e', '12e3', '12E+3', '12e-3.5', '007', '-007.50', '1_000', '1e3_0', '٣', 'é1', '♪',
                      '1e400', '-1e400', '1e-400', '4.9e-324', '2.5e-324', '1.7976931348623159e308', '9007199254740993',
                      '0.1e1', '+.e1', '.e1', 'e1', '-.5e+1x', '1e0001', '1e-0', '0x1e5', '0x1e+5', '0e5', '0x0', '0x00.00p5', '00x1', '٣.٥e١', '0x1p٣', '0x٣', '1e٣x', '١٢abc', '-٣']
for t in STRTOD:
    call('strtod', pm._strtod, t)
for _ in range(3000):
    t = ''.join(rng.choice('0123456789.eE+-xXpPabfinINFAT _\t') for _ in range(rng.randint(0, 10)))
    call('strtod', pm._strtod, t)

# ------------------------------------------------------------------------------------------------ CSV / scene files
PRESETS = []         # (scene_type, index, filename, text)
for st, fmt in sorted(pm.SCENE_FILE_FORMAT.items()):
    for i in range(100):
        fn = os.path.join(PRESET_DIR, fmt % i)
        if not os.path.exists(fn):
            break
        with open(fn, encoding='utf-8', newline='') as f:
            PRESETS.append((st, i, fmt % i, f.read()))
assert len(PRESETS) == 70, len(PRESETS)
BY_TYPE = {}
for st, i, fn, text in PRESETS:
    BY_TYPE.setdefault(st, []).append(text)

CSV_ODD = ['', '\n', '\n\n', ',', ',,', 'a', 'a,', 'a,b', 'a,b\n', 'a,b\nc', 'a,b\nc,d\n', 'a,b\r\nc,d\r\n', 'a\rb\nc', 'a\r', 'a\r\n',
           '"', '""', '"""', '""""', '"a"', '"a",b', '"a"\n', '"a"\r\n', '"a"\rb', '"a"\r', '"a"x,b', '"a""b",c', '"a,b",c\n',
           '"a\nb",c\nd', 'a"b,c', 'a,"b', 'a,"b"', 'a,"b"\n', 'a,"b",\n', '"a",', '"a","b"\n"c"', ' "a",b', '"a" ,b',
           'x,y,z\n1\n1,2,3,4\n', '\r\n', '\r', ',\n,', 'é,日本\n♪,"é,"\n', ';Name,Pan1\n"A,B",5\n', '"",""\n"",""', 'a,\nb,', 'a,\nb',
           '"\n', '"\r\n', '"a"\r\nb', '"a"""', '"a"",b\nc"', '""a', 'a\n"', 'a\n""', 'a\n"",', '\n"a"\n', ',"a"x"b",\n']
for t in CSV_ODD:
    call('pcsv', pm.parse_csv, t)
for _ in range(4000):
    t = ''.join(rng.choice('ab1,,,\n\n"""\r é;') for _ in range(rng.randint(0, 18)))
    call('pcsv', pm.parse_csv, t)
for st, i, fn, text in PRESETS[::6]:
    call('pcsv', pm.parse_csv, text)


def scene_dump(sc):
    if sc is None:
        return None
    return [sc.type, sc.name, sc.category, sc.model_bitmap, sc.model_bitmap_set,
            [[k, v] for k, v in sc.params.items()], pm.save_scene(sc)]


def load_dump(st, text):
    return scene_dump(pm.load_scene(st, text))


ODD_CELLS = ['', ' ', 'abc', '1e3', '-1E-3', '0x10', '0x1p3', '.5', '5.', '1.5abc', ' 7', '\t7 ', '+3', '--3', 'inf', 'nan', '-inf',
             '1e39', '1e36', '3.5e35', '1e999', '1e16', '1e17', '-1e17', '9223372036854775', '9223372036854776', '4294967296',
             '4294967295', '4294967297', '-1', '-0.5', '-0.0005', '0.0005', '0.0015', '2.5', '-2.5', '1e10', '1e15', '1e20', '-1e20',
             '1_0', '12 3', '"7"', '7"', '0.9999', '31.9', '-4294967297', '1e300', '0x1p99999', '1,5', '6.3', '0.63', '999.9995']
NAMES = ['DEFAULT', '', 'A,B', 'A"B', '"quoted"', 'é ü', '日本語', 'Voice Low/Speech/Dynamic', ' lead ', 'a/b/c/d', ';Name', 'x,y,z', '♪',
         'tab\there', 'a\rb']


def mutate(text):
    rows = pm.parse_csv(text)
    if len(rows) != 2 or rng.random() < 0.05:
        return text + rng.choice(['x', '\n', 'a,b\n', ','])
    header, values = [list(r) for r in rows]
    k = rng.random()
    nm = rng.randint(1, 4)
    for _ in range(nm):
        c = rng.randrange(1, len(header))
        m = rng.random()
        if m < 0.55:
            values[c] = rng.choice(ODD_CELLS)
        elif m < 0.7:
            values[c] = repr(rng.uniform(-30000, 30000))
        elif m < 0.8:
            header[c] = rng.choice(['Category', 'ModelBitmap', 'Pan1', 'Bogus', '', 'Rev.Dry/Wet', 'pan1', ';Name', 'Amp.On', header[rng.randrange(1, len(header))]])
        elif m < 0.87:
            del header[c]
            del values[c]
        elif m < 0.94:
            header.insert(c, rng.choice(['Category', 'ModelBitmap', 'FXSend2', 'Ch1OutputLevel', 'Extra']))
            values.insert(c, rng.choice(ODD_CELLS + ['3', '7', '31']))
        else:
            j = rng.randrange(1, len(header))
            header[c], header[j] = header[j], header[c]
    if rng.random() < 0.3:
        values[0] = rng.choice(NAMES)
    if rng.random() < 0.05:
        header[0] = rng.choice(['Name', ';name', '', ';Name '])

    def cell(s):
        if ',' in s or '"' in s or '\n' in s or rng.random() < 0.03:
            return '"' + s.replace('"', '""') + '"'
        return s
    eol = rng.choice(['\n', '\n', '\n', '\r\n'])
    out = ','.join(cell(h) for h in header) + eol + ','.join(cell(v) for v in values)
    out += rng.choice([eol, eol, eol, eol, '', eol + eol, eol + 'x' + eol, ','])
    if k < 0.04:
        p = rng.randrange(len(out))
        out = out[:p] + rng.choice(['"', ',', '\n', '\r', 'é', '']) + out[p + rng.randint(0, 2):]
    return out


for st, i, fn, text in PRESETS:
    call('ls', load_dump, st, text)
    for other in range(-1, 14):
        if other != st:
            call('ls', load_dump, other, text)
for _ in range(6000):
    st, i, fn, text = rng.choice(PRESETS)
    m = mutate(text)
    t2 = st if rng.random() < 0.7 else rng.randint(0, 12)
    call('ls', load_dump, t2, m)
for t in CSV_ODD:
    call('ls', load_dump, rng.randint(0, 12), t)

# facade: factory presets per scene type
for st in range(-1, 14):
    lst = []
    if pm.SCENE_IS_USER.get(st) == 0:
        for i in range(pm.SCENE_SLOTS.get(st, 0)):
            fn = os.path.join(PRESET_DIR, pm.scene_filename(st, i))
            if os.path.exists(fn):
                with open(fn, encoding='utf-8', newline='') as f:
                    sc = pm.load_scene(st, f.read())
                if sc is not None:
                    lst.append([i] + scene_dump(sc))
    raw('factory', [st], enc(lst))

# ------------------------------------------------------------------------------------------------ preset helpers
LABELS = sorted({pm.load_scene(st, text).name for st, i, fn, text in PRESETS}) + NAMES + [
    '/', '//', 'a/', '/b', 'a//c', 'Voice Low/Sing/Headset', 'Voice Middle/Speech/Condenser', 'Voice High/Sing/Dynamic',
    'Voice Low/Sing', 'Voice Low/Sing/Headset/x', 'voice low/Sing/Headset', 'Voice Low/sing/Headset', 'Voice Low/Sing/headset',
    'Voice Low /Sing/Headset', 'Guitar/Clean', 'Hall', '', 'a / b', 'é/ü/ö']
for s in LABELS:
    call('ptit', pm.preset_titles, s)
    call('olt', pm.one_line_title, s)
    call('smt', pm.simple_mode_triple, s)
for s in list(pm.MODEL_NAMES) + list(pm.MIDI_PORT_NAMES) + ['', 'Yamaha AG03', 'yamaha ag01', 'Yamaha AG01 ', 'AG03MK2', 'x']:
    call('tmid', pm.to_model_id, s)
for bm in (0, 1, 2, 6, 7, 31, 0xffffffff, 0x80000000, -1, -2, 2 ** 62, 5, 16, 24, 2 ** 40 + 3):
    for mid in (-2, -1, 0, 1, 2, 3, 4, 5, 31, 32, 40, 62, 63, 64, 100):
        call('mvis', pm.model_visible, bm, mid)
EASY = [pm.load_scene(2, t).name for t in BY_TYPE[2]]
for _ in range(400):
    names = list(EASY)
    k = rng.random()
    if k < 0.3:
        rng.shuffle(names)
    if k < 0.6:
        names = names[:rng.randint(0, len(names))]
    if rng.random() < 0.15:
        names.insert(rng.randint(0, len(names)), rng.choice(['bad', 'Voice Low/Sing', 'Voice X/Sing/Headset', 'Voice Low/Sing/Headset']))
    call('smr', pm.simple_mode_recall_index, names, rng.randint(-1, 3), rng.randint(-1, 3), rng.randint(-1, 2))

# ------------------------------------------------------------------------------------------------ ParameterStore
SCENE0 = pm.load_scene(0, BY_TYPE[0][0])


def comp_hook(store, pid, v):
    """RascalModelBridge::normalizeCompValues as wired in Params.normalizeCompValues (transcribed from
    dsp-comp-levels.md section 3; not part of the reference module)."""
    if 6 <= pid <= 8:
        thr = 6
    elif 33 <= pid <= 35:
        thr = 33
    else:
        return False
    ratio, gain = thr + 1, thr + 2
    val = store.values
    ui = cl.UI_RATIOS

    def guard(fn, *a):
        try:
            return fn(*a)
        except IndexError:
            return 0x80000000, False, None
    thr_idx = pm._cdiv(val[thr], 1000) + 60
    fail = None
    if pid == thr:
        if val[ratio] not in ui:
            store.log.append('no found ratio index')
            return False
        res = guard(cl.normalize_comp_threshold, ui.index(val[ratio]), val[gain], v)
        fail = 'fail to normalize COMP threshold'
    elif pid == ratio:
        if v not in ui:
            store.log.append('no found ratio index')
            return False
        res = guard(cl.normalize_comp_ratio, thr_idx, val[gain], ui.index(v))
        fail = 'invalid COMP ratio setting'
    else:
        if val[ratio] not in ui:
            store.log.append('no found ratio index')
            return False
        res = guard(cl.normalize_comp_gain, ui.index(val[ratio]), thr_idx, v * 100)
    status, changed, nv = res
    if status != 0:
        if fail:
            store.log.append(fail)
        store.on_changed(pid)
        return True
    if changed and nv is not None:
        store.set_stored(pid, nv)
        store.on_changed(pid)
        return True
    return False


def initial_values():
    """A realistic DB: the factory scene, optionally overlaid with channel / reverb library presets, then noise."""
    st = pm.ParameterStore()
    k = rng.random()
    if k < 0.9:
        pm.apply_scene_to_store(SCENE0, st)
        if rng.random() < 0.7:
            pm.apply_scene_to_store(pm.load_scene(4, rng.choice(BY_TYPE[4])), st)
        if rng.random() < 0.7:
            pm.apply_scene_to_store(pm.load_scene(8, rng.choice(BY_TYPE[8])), st)
        if rng.random() < 0.5:
            pm.apply_scene_to_store(pm.load_scene(11, rng.choice(BY_TYPE[11])), st)
    vals = list(st.values)
    if rng.random() < 0.35:
        for _ in range(rng.randint(1, 6)):
            vals[rng.randrange(82)] = rng.choice([0, 1000, -1000, 500, 20000, 125000, 18000, -18000, 700, 10000,
                                                  rng.randint(-200000, 200000), rng.randint(-2 ** 31, 2 ** 31 - 1)])
    if rng.random() < 0.5:
        # put the EQ bands near the edges of the valid region
        for ch in (0, 1):
            for b in range(4):
                if rng.random() < 0.5:
                    t_id, f_id, g_id, q_id = pm.eq_band_ids(ch, b)
                    vals[t_id] = rng.choice([0, 0, 0, 1000, 2000, 3000, 4000])
                    vals[f_id] = rng.choice(pm.FREQ_TABLE)[0]
                    vals[g_id] = rng.randint(-180, 180) * 100
                    vals[q_id] = rng.choice(pm.Q_TABLE)[0]
    if rng.random() < 0.5:
        for base in (6, 33):
            vals[base] = rng.randint(-60, 0) * 1000
            vals[base + 1] = rng.choice(cl.UI_RATIOS + [0, 1000])
            vals[base + 2] = rng.randint(0, 180) * 100
    return vals


EQ_IDS = sorted(pm._EQ_ROLE)


def random_edit():
    """(pid, bridge value) of a UI-like edit, biased to the EQ and compressor parameters."""
    k = rng.random()
    if k < 0.5:
        pid = rng.choice(EQ_IDS)
    elif k < 0.7:
        pid = rng.choice([6, 7, 8, 33, 34, 35])
    elif k < 0.76:
        pid = 75
    else:
        pid = rng.randrange(82)
    r = pm.PARAMS[pid]
    e = r[pm.P_EXPR]
    j = rng.random()
    if e in ('PEQFrequency', 'PEQQ'):
        t = pm.FREQ_TABLE if e == 'PEQFrequency' else pm.Q_TABLE
        v = rng.choice(t)[0]
        if j < 0.1:
            v += rng.randint(-500, 500)
        elif j < 0.13:
            v = rng.choice([0, -1000, 10 ** 8, 1, 19999, 20000001])
    elif e == 'COMPRatio':
        v = rng.choice(pm.RATIO_TABLE)[0] if j < 0.9 else rng.choice([0, 1000, 1200, 5, 14, -1])
    elif e == 'PEQType':
        v = rng.randint(0, 4) if j < 0.92 else rng.choice([5, -1, 9, 100])
    else:
        lo, hi = r[pm.P_MIN], r[pm.P_MAX]
        if hi <= lo:
            hi = lo + 1
        v = rng.randint(lo, hi) if j < 0.9 else rng.choice([lo - 1, hi + 1, lo - 50, hi + 50, 0, 100000, -100000])
    return pid, v


def run_sequence(use_comp):
    vals = initial_values()
    st = pm.ParameterStore()
    st.values = list(vals)
    edited0 = [rng.random() < 0.3, rng.random() < 0.3, rng.random() < 0.3]
    st.edited = {'ch1': edited0[0], 'ch2': edited0[1], 'reverb': edited0[2]}
    if use_comp:
        st.normalize_comp = comp_hook
    ev = []
    st.on_tx = lambda: ev.append('t')
    st.on_changed = lambda pid: ev.append('c%d' % pid)
    ops, outs = [], []
    for _ in range(rng.randint(4, 18)):
        k = rng.random()
        del ev[:]
        if k < 0.72:
            pid, v = random_edit()
            if rng.random() < 0.02:
                pid = rng.choice(BAD_PIDS)
            op = ['v', pid, v]
            try:
                st.set_value(pid, v)
            except RAISES:
                ev.append('x')
        elif k < 0.88:
            pid = rng.randrange(82) if rng.random() > 0.04 else rng.choice(BAD_PIDS)
            v = rng.choice([st.values[pid] if -82 <= pid < 82 else 0, 0, 1000, rng.randint(-50000, 50000), rng.randint(-2 ** 31, 2 ** 31 - 1)])
            op = ['s', pid, v]
            try:
                st.set_stored(pid, v)
            except RAISES:
                ev.append('x')
        elif k < 0.95:
            pi = rng.randrange(len(PRESETS))
            op = ['a', pi, 0]
            pst, _i, _fn, text = PRESETS[pi]
            pm.apply_scene_to_store(pm.load_scene(pst, text), st)
        else:
            pid = rng.randrange(82) if rng.random() > 0.1 else rng.choice(BAD_PIDS)
            op = ['r', pid, 0]
            try:
                ev.append('i%d' % st.value(pid))
            except RAISES:
                ev.append('x')
        ops.append(op)
        outs.append(list(ev))
    exp = [outs, ['i%d' % v for v in st.values], ['i%d' % v for v in st.dirty],
           enc([st.edited['ch1'], st.edited['ch2'], st.edited['reverb']]), enc(list(st.log))]
    cases.append(['store', [vals, [int(b) for b in edited0], ops, int(use_comp)], exp])


for _ in range(2500):
    run_sequence(False)
for _ in range(1500):
    run_sequence(True)

# presets for the 'a' op and scene_from_store are addressed by index into this list
raw('presets', [[[st, fn] for st, i, fn, text in PRESETS]], 'n')

# scene_from_store / apply round trips
for _ in range(1200):
    vals = initial_values()
    st = pm.ParameterStore()
    st.values = list(vals)
    t = rng.randint(-1, 13)
    name = rng.choice([None, None] + NAMES)

    def fs(vals_, t_, name_):
        sc = pm.scene_from_store(t_, st, name_)
        text = pm.save_scene(sc)
        sc2 = pm.load_scene(t_, text)
        st2 = pm.ParameterStore()
        st2.edited = {'ch1': True, 'ch2': True, 'reverb': True}
        pm.apply_scene_to_store(sc2, st2)
        return scene_dump(sc) + [scene_dump(sc2), list(st2.values), list(st2.dirty),
                                 [st2.edited['ch1'], st2.edited['ch2'], st2.edited['reverb']]]
    call('fromstore', fs, vals, t, name)

# ------------------------------------------------------------------------------------------------ facade
def to_i32(v):
    return max(-2 ** 31, min(2 ** 31 - 1, v))


def facade_write(pid, v, vals):
    st = pm.ParameterStore()
    st.values = list(vals)
    st.normalize_comp = comp_hook
    before = list(st.values)
    st.set_value(pid, v)
    out = {i: to_i32(st.values[i]) for i in range(82) if st.values[i] != before[i]}
    if pid == pm.ID_COMP_EQ_ON:
        out[pid] = to_i32(st.values[pid])
    return sorted(out.items())


def facade_write_index(pid, idx, vals):
    b = pm.expr_set_value(pid, idx, pm.INDEX)
    if b is None:
        return []
    return facade_write(pid, b, vals)


def index_range(pid):
    lo, hi = pm.expr_minimum(pid, pm.INDEX), pm.expr_maximum(pid, pm.INDEX)
    return (lo, lo) if hi < lo else (lo, hi)


def clamp(v, r):
    return min(r[1], max(r[0], v))


def facade_index(pid, stored):
    return clamp(pm.expr_value(pid, pm.bridge_value(pid, stored), pm.INDEX), index_range(pid))


def facade_text_index(pid, idx):
    b = pm.expr_set_value(pid, idx, pm.INDEX)
    return '' if b is None else pm.expr_value(pid, b, pm.STRING)


def facade_range(pid):
    e = pm.PARAMS[pid][pm.P_EXPR]
    if e in ('PEQFrequency', 'PEQQ'):
        lo, hi = pm.expr_minimum(pid), pm.expr_maximum(pid)
    elif e == 'COMPRatio':
        lo, hi = pm.RATIO_TABLE[pm.PARAMS[pid][pm.P_MIN]][0], pm.RATIO_TABLE[pm.PARAMS[pid][pm.P_MAX]][0]
    else:
        lo, hi = pm.PARAMS[pid][pm.P_MIN], pm.PARAMS[pid][pm.P_MAX]
    return (lo, hi) if lo <= hi else (hi, lo)


def facade_initial(pid):
    e = pm.PARAMS[pid][pm.P_EXPR]
    if e in ('PEQFrequency', 'PEQQ'):
        return pm.expr_initial(pid)
    if e == 'COMPRatio':
        return pm.RATIO_TABLE[pm.PARAMS[pid][pm.P_INIT]][0]
    return pm.PARAMS[pid][pm.P_INIT]


def facade_choices(pid):
    e = pm.PARAMS[pid][pm.P_EXPR]
    if e == 'COMPRatio':
        return pm.RATIO_TABLE
    return pm._table_for(pid)


for pid in PIDS:
    call('f_range', facade_range, pid)
    call('f_initial', facade_initial, pid)
    call('f_indexRange', index_range, pid)
    call('f_initialIndex', lambda p: clamp(pm.expr_initial(p, pm.INDEX), index_range(p)), pid)
    call('f_choices', facade_choices, pid)
    r = pm.PARAMS[pid]
    stored = {b * r[pm.P_SCALE] + d for b in bridge_samples(pid)[::5] for d in (0, 1, -1) if abs(b) < 2 ** 20}
    for s in sorted(stored):
        call('f_text', lambda p, s_: pm.expr_value(p, pm.bridge_value(p, s_), pm.STRING), pid, s)
        call('f_index', facade_index, pid, s)
    lo, hi = index_range(pid)
    idxs = set(range(lo - 3, min(hi, lo + 150) + 4)) | set(range(max(lo, hi - 30), hi + 4)) | {-1000, 1000, 0}
    for i in sorted(idxs):
        call('f_textIndex', facade_text_index, pid, i)


def clamp_vals(vals):
    return [to_i32(v) for v in vals]


for _ in range(7000):
    vals = clamp_vals(initial_values())
    pid, v = random_edit()
    call('f_write', facade_write, pid, v, vals)
for _ in range(5000):
    vals = clamp_vals(initial_values())
    pid, _v = random_edit()
    lo, hi = index_range(pid)
    idx = rng.randint(lo, hi) if rng.random() < 0.93 else rng.choice([lo - 1, hi + 1, -5, hi + 20])
    call('f_writeIndex', facade_write_index, pid, idx, vals)

with open(sys.argv[1], 'w') as f:
    json.dump({'cases': cases}, f, ensure_ascii=False, separators=(',', ':'))
counts = {}
for c in cases:
    counts[c[0]] = counts.get(c[0], 0) + 1
print(len(cases), 'cases:', ' '.join('%s=%d' % kv for kv in sorted(counts.items())))
