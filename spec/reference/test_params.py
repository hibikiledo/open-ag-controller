#!/usr/bin/env python3
"""Replays reference/vectors/params.json (captured from the original binary) against reference/params.py.
Usage: python3 test_params.py        (exit code 0 = all vectors reproduced)"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import params as p

V = json.load(open(os.path.join(HERE, 'vectors', 'params.json')))
results = []

def close(a, b):
    return abs(a - b) <= 1e-9 * max(1.0, abs(a))

def section(name, fn):
    n, bad = fn()
    results.append((name, n, len(bad)))
    print('%-28s %7d vectors  %s' % (name, n, 'OK' if not bad else 'FAIL (%d) e.g. %r' % (len(bad), bad[:3])))

def t_expr():
    n, bad = 0, []
    for pid in range(82):
        e = V['expr_sweep'][str(pid)]
        for t in range(4):
            for x, exp in zip(e['value']['in'], e['value']['t%d' % t]):
                n += 1
                got = p.expr_value(pid, x, t)
                if got != exp or type(got) != type(exp):
                    bad.append(('value', pid, t, x, exp, got))
            for x, exp in zip(e['setValue']['in'], e['setValue']['t%d' % t]):
                if exp is None:
                    continue
                n += 1
                got = p.expr_set_value(pid, x, t)
                if got != exp:
                    bad.append(('setValue', pid, t, x, exp, got))
    return n, bad

def t_attr():
    n, bad = 0, []
    fns = {'initial': p.expr_initial, 'minimum': p.expr_minimum, 'maximum': p.expr_maximum,
           'step': p.expr_step, 'scaling': p.expr_scaling}
    for pid in range(82):
        for name, fn in fns.items():
            for t in range(4):
                n += 1
                exp = V['expr_attr'][str(pid)][name][t]
                got = fn(pid, t)
                if got != exp or type(got) != type(exp):
                    bad.append((name, pid, t, exp, got))
    return n, bad

def t_ratio():
    n, bad = 0, []
    for row in V['ratio_extra']['value']:
        for t in range(4):
            n += 1
            got = p.expr_value(7, row[0], t)
            if got != row[1 + t]:
                bad.append((row, t, got))
    for row in V['ratio_extra']['translate']:
        for t in range(4):
            n += 1
            got = p._ratio_attr(row[0], t)
            if got != row[1 + t]:
                bad.append((row, t, got))
    return n, bad

def t_round():
    n, bad = 0, []
    for v, d, u in V['round_freq']:
        n += 1
        if (p.round_down_freq(v), p.round_up_freq(v)) != (d, u):
            bad.append((v, d, u))
    for v, d, u in V['round_q']:
        n += 1
        if (p.round_down_q(v), p.round_up_q(v)) != (d, u):
            bad.append((v, d, u))
    if not close(p.K_FREQ_INDEX, V['K4']):
        bad.append(('K4', V['K4'], p.K_FREQ_INDEX))
    return n + 1, bad

def t_eq_freq():
    bad = []
    for row in V['eq_freq']:
        f, g, q, t, a, b, prev, r, fo = row
        ok, f2 = p.normalize_eq_frequency(f, g, q, t, b, prev)
        if int(ok) != r or not close(f2, fo):
            bad.append((row, ok, f2))
    return len(V['eq_freq']), bad

def t_eq_q():
    bad = []
    for row in V['eq_q']:
        f, g, q, t, a, b, r, qo = row
        ok, q2 = p.normalize_eq_q(f, g, q, t, b)
        if int(ok) != r or not close(q2, qo):
            bad.append((row, ok, q2))
    return len(V['eq_q']), bad

def t_eq_gain():
    bad = []
    for row in V['eq_gain']:
        f, g, q, t, a, b, r, go = row
        ok, g2 = p.normalize_eq_gain(f, g, q, t, b)
        if int(ok) != r or not close(g2, go):
            bad.append((row, ok, g2))
    return len(V['eq_gain']), bad

def t_eq_type():
    bad = []
    for row in V['eq_type']:
        f, g, q, t, a, b, r, fo, go, qo = row
        ok, f2, g2, q2 = p.normalize_eq_from_type(f, g, q, t, b)
        if not (close(f2, fo) and close(g2, go) and close(q2, qo)):
            bad.append((row, f2, g2, q2))
    return len(V['eq_type']), bad

def t_bridge():
    bad = []
    for pid, v, before, after, dirty, rv in V['bridge_set']:
        s = p.ParameterStore()
        _role, ch, band = p._EQ_ROLE[pid]
        ids = p.eq_band_ids(ch, band)
        for i, x in zip(ids, before):
            s.values[i] = x
        s.set_value(pid, v)
        if [s.values[i] for i in ids] != after or [s.dirty[i] for i in ids] != dirty or s.value(pid) != rv:
            bad.append((pid, v, before, after, [s.values[i] for i in ids]))
    return len(V['bridge_set']), bad

section('expression value/setValue', t_expr)
section('expression attributes', t_attr)
section('ratio INF / translate', t_ratio)
section('roundUp/Down + K4', t_round)
section('normalizeEQFrequency', t_eq_freq)
section('normalizeEQQ', t_eq_q)
section('normalizeEQGain', t_eq_gain)
section('normalizeEQParametersFromFilterType', t_eq_type)
section('RascalModelBridge::setValue (EQ)', t_bridge)
def t_csv_parse():
    bad = []
    for r in V['scene']['parse']:
        rows = p.parse_csv(r['input'])
        exp_rows, exp_cols = r['rows'], r['cols']
        flat = [c for row in rows for c in row]
        exp = [c[1] for c in r['cells']]
        ok = len(rows) == exp_rows and (len(rows[0]) if rows else 0) == exp_cols and flat == exp
        if ok:
            for c, t in zip(r['cells'], flat):
                v = p._strtod(t)
                e = c[0]
                if isinstance(e, str):
                    ok = ok and ((e == 'nan' and v != v) or (e == 'inf' and v == float('inf')) or (e == '-inf' and v == float('-inf')))
                else:
                    ok = ok and close(v, e)
        if not ok:
            bad.append((r['input'], rows))
    return len(V['scene']['parse']), bad

def t_scene_load():
    bad = []
    for r in V['scene']['load']:
        sc = p.load_scene(r['type'], r['input'])
        if r['load'] != 0:
            if sc is not None:
                bad.append((r['file'], 'expected failure'))
            continue
        if sc is None:
            bad.append((r['file'], 'unexpected failure'))
            continue
        exp = {k: v for k, v in r['params'].items() if k not in ('Category', 'ModelBitmap')}
        if sc.name != r['name'] or sc.category != r['category'] or sc.model_bitmap != r['modelBitmap'] or sc.params != exp:
            bad.append((r['file'], sc.name, sc.category, sc.model_bitmap))
    return len(V['scene']['load']), bad

def t_scene_save():
    bad = []
    for r in V['scene']['save']:
        sc = p.Scene(r['type'])
        for k, (v, _rc) in r['values'].items():
            if k == 'ModelBitmap':
                sc.model_bitmap, sc.model_bitmap_set = v, True
            elif k != 'Category':
                sc.params[k] = v
        got = p.save_scene(sc)
        if got != r['file']:
            bad.append((r['type'], got[-80:], r['file'][-80:]))
    return len(V['scene']['save']), bad

section('CSV parser', t_csv_parse)
section('SceneDataFile::load', t_scene_load)
section('SceneDataFile::save', t_scene_save)
def t_presets():
    """Consistency of the preset helpers with the factory files (names/bitmaps loaded by the original loader)
    and with the bind table in view/simple/SimpleModeView.qml (index = 6*(2-vocal) + 2*mic + content)."""
    n, bad = 0, []
    fac = [r for r in V['scene']['load'] if r['type'] == 2 and r['file'].startswith('ch1_easy')]
    names = [r['name'] for r in fac]
    for i, name in enumerate(names):
        n += 1
        vocal, mic, content = p.simple_mode_triple(name)
        if i != 6 * (2 - vocal) + 2 * mic + content or p.simple_mode_recall_index(names, vocal, mic, content) != i:
            bad.append((i, name))
    ag01 = [r['name'] for r in fac if p.model_visible(r['modelBitmap'], 0)]
    n += 1
    if len(ag01) != 6 or any(p.simple_mode_triple(x)[1] != 1 for x in ag01) or p.simple_mode_recall_index(ag01, 2, 0, 0) is not None:
        bad.append(('AG01 list', ag01))
    n += 3
    if p.preset_titles('Voice High/Speech/Dynamic') != ('Voice High', 'Speech'): bad.append('titles')
    if p.one_line_title('Default') != 'Default' or p.one_line_title('E. Guitar/Clean') != 'E. Guitar / Clean': bad.append('one line')
    if p.to_model_id('Yamaha AG03MK2') != 1 or p.to_model_id('AG03MK2') is not None: bad.append('model id')
    return n, bad

section('preset helpers (consistency)', t_presets)
#@@MORE@@
total_bad = sum(r[2] for r in results)
print('TOTAL %d vectors, %d failures' % (sum(r[1] for r in results), total_bad))
sys.exit(1 if total_bad else 0)
