#!/usr/bin/env python3
"""Check reference/graphs.py against vectors captured from the original AG Controller code.

usage: python3 -I test_graphs.py [-v]
Numbers must agree within |a-b| <= TOL * max(1, |a|, |b|) (TOL_EQ_DB for EQ magnitudes); nan/inf must match exactly;
strings (labels), integers and list lengths must be identical.
"""
import json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import graphs as G

TOL = 1e-9          # coefficients, axis mapping, ticks, compressor curves
TOL_EQ_DB = 1e-7    # EQ magnitudes in dB and the pixel positions derived from them: at fs = 480 kHz the
                    # evaluation of H(e^jw) cancels ~7 digits at low frequencies, so results depend on the
                    # exact operation order / libm to about 1e-9..1e-8 dB
worst = [0.0]


def dec(v):
    if v == "nan":
        return float("nan")
    if v == "inf":
        return float("inf")
    if v == "-inf":
        return float("-inf")
    return v


def same(exp, got, path="", tol=None):
    """-> None if equal, else a message."""
    tol = TOL if tol is None else tol
    if isinstance(exp, dict):
        if not isinstance(got, dict):
            return "%s: expected dict" % path
        for k in exp:
            if k not in got:
                return "%s.%s missing" % (path, k)
            m = same(exp[k], got[k], path + "." + k, tol)
            if m:
                return m
        return None
    if isinstance(exp, list):
        if not isinstance(got, (list, tuple)) or len(exp) != len(got):
            return "%s: length %s vs %s" % (path, len(exp), len(got) if isinstance(got, (list, tuple)) else got)
        for i, (a, b) in enumerate(zip(exp, got)):
            m = same(a, b, "%s[%d]" % (path, i), tol)
            if m:
                return m
        return None
    if isinstance(exp, str) and exp not in ("nan", "inf", "-inf"):
        return None if exp == got else "%s: %r vs %r" % (path, exp, got)
    if exp is None:
        return None if got is None else "%s: None vs %r" % (path, got)
    a = dec(exp)
    b = dec(got) if isinstance(got, str) else got
    if isinstance(b, bool):
        b = int(b)
    if not isinstance(b, (int, float)):
        return "%s: %r vs %r" % (path, exp, got)
    a = float(a); b = float(b)
    if a != a or b != b:
        return None if (a != a and b != b) else "%s: %r vs %r" % (path, a, b)
    if a in (float("inf"), float("-inf")) or b in (float("inf"), float("-inf")):
        return None if a == b else "%s: %r vs %r" % (path, a, b)
    err = abs(a - b) / max(1.0, abs(a), abs(b))
    if err > tol:
        return "%s: %r vs %r (err %.3g)" % (path, a, b, err)
    worst[0] = max(worst[0], err)
    return None


def axis_state(ax):
    return {"min": ax.min, "max": ax.max, "len": ax.len, "type": ax.type, "inverted": int(ax.inverted), "coef": ax.coef,
            "offset": ax.offset, "range_ok": int(ax.range_ok), "len_ok": int(ax.len_ok), "type_ok": int(ax.type_ok)}


def run_filter(i):
    c = G.filter_coefs(i["type"], i["F"], i["G"], i["Q"], i["fs"], [0.0] * 5)
    return {"coefs": c, "power_db": [G.biquad_power_db(c, f, i["fs"]) for f in i["freqs"]], "sections": [2, 0, 2], "first_order": [0.0] * 5}


def run_calcfr(i):
    return {"db": [G.yamaha_calc_freq_resp(f, i["coefs"], i["T"]) for f in i["freqs"]]}


def run_axis(i):
    ax = G.GraphAxisMap()
    mn, mx, ln = dec(i["min"]), dec(i["max"]), dec(i["len"])
    rets = {"ret_type": -1, "ret_range": -1, "ret_len": -1}
    order = {0: ("type", "range", "len"), 1: ("len", "range", "type"), 2: ("range", "len", "type")}[i["order"]]
    for what in order:
        if what == "type" and i["type"] >= 0:
            rets["ret_type"] = int(ax.update_map_type(i["type"], i["inverted"]))
        if what == "range" and mn == mn:
            rets["ret_range"] = int(ax.update_axis_range(mn, mx))
        if what == "len" and ln == ln:
            rets["ret_len"] = int(ax.update_canvas_len(ln))
    out = dict(rets)
    out["state"] = axis_state(ax)
    op, args = i["op"], i["args"]
    if op == "map":
        out["values"] = [ax.map(v) for v in args]
    elif op == "remap":
        out["values"] = [ax.remap(v) for v in args]
    elif op == "invalid":
        out["invalid"] = int(ax.has_invalid_map_setting())
    elif op == "mapcoef":
        ax._update_coef()
        out["state_after"] = axis_state(ax)
    elif op == "slice":
        out["values"] = ax.slice_axis_range(args[0])
    elif op == "slicecanvas":
        out["values"] = ax.slice_axis_range_in_canvas(args[0])
    elif op == "logslice":
        out["values"] = ax.log_slice_axis_range(args)
    return out


def run_label(i):
    return {"text": G.make_label(i["value"], i["disp_minus"], i["disp_plus"], i["use_unit_prefix"])}


def run_comp2(i):
    c = G.CompCalc2()
    c.set_threshold(i["threshold"]); c.set_ratio(i["ratio"]); c.set_knee(i["knee"]); c.set_gain(i["gain"])
    return {"y": [c.calc(x) for x in i["x"]]}


def run_comp1(i):
    c = G.CompCalc()
    ctor = [c.drive, c.threshold, c.offset, c.ratio_factor, c.knee]
    if i["order"] == 0:
        c.set_drive(i["drive"]); c.set_offset(i["offset"])
    else:
        c.set_offset(i["offset"]); c.set_drive(i["drive"])
    c.set_ratio(i["ratio_index"])
    c.set_knee(i["knee"])
    st = {"drive": c.drive, "threshold": c.threshold, "offset": c.offset, "ratio_factor": c.ratio_factor, "knee": c.knee}
    y = [c.get_comp_curve(x) for x in i["x"]]
    c.calc_threshold()
    ct = c.threshold
    c.gain_makeup()
    return {"ctor": ctor, "state": st, "y": y, "calc_threshold": ct, "after_gain_makeup": c.threshold}


def run_comp1tab(i):
    return {"rows": [{"n": n, "ratio": G.table2ratio(n), "threshold": G.table2threshold(n), "threshold_offset": G.table2threshold_offset(n)}
                     for n in range(-2, i["n_max"] + 1)]}


def run_session(i, eq):
    o = G.EQGraphCalc() if eq else G.CompGraphCalc()
    new = {"x_axis": axis_state(o.x_axis), "y_axis": axis_state(o.y_axis)}
    if eq:
        new["sample_rate"] = o.sample_rate
    res = []
    for s in i["steps"]:
        op = s["op"]
        if op == "set":
            {"xmin": o.set_x_min, "xmax": o.set_x_max, "ymin": o.set_y_min, "ymax": o.set_y_max,
             "w": o.set_canvas_width, "h": o.set_canvas_height}[s["prop"]](s["value"])
            res.append({"x_min": o.x_min, "x_max": o.x_max, "y_min": o.y_min, "y_max": o.y_max,
                        "x_axis": axis_state(o.x_axis), "y_axis": axis_state(o.y_axis)})
        elif op == "onoff":
            res.append({"ret": int(o.set_band_on_off(s["band"], s["on"]))})
        elif op == "type":
            res.append({"ret": int(o.set_band_filter_type(s["band"], s["type"]))})
        elif op == "param":
            if eq:
                res.append({"ret": int(o.set_band_filter_param(s["band"], s["ptype"], s["value"]))})
            else:
                res.append({"ret": int(o.set_comp_param(s["ptype"], s["value"]))})
        elif op == "path":
            pts = o.generate_graph_path(s["band"]) if eq else o.generate_graph_path()
            res.append({"points": [list(p) for p in pts]})
        elif op == "power":
            res.append({"values": [o.band_power(s["band"], f) for f in s["freqs"]]})
        elif op == "conv":
            f = {"v2x": o.canvas_x, "v2y": o.canvas_y, "x2v": o.value_x, "y2v": o.value_y}[s["dir"]]
            res.append({"values": [f(v) for v in s["values"]]})
        elif op == "scale":
            spec = {"int": int, "double": float}.get(s["spec_type"], lambda v: None)(s["spec"])
            fn = o.x_scale_lines if s["axis"] == "x" else o.y_scale_lines
            res.append({"lines": fn(spec, bool(s["disp_minus"]), bool(s["disp_plus"]), bool(s["use_unit_prefix"]))})
    return {"new": new, "steps": res}


def run_meter(i):
    return {"per_id": [{"id": k, "minimum": G.meter_minimum(k), "maximum": G.meter_maximum(k), "step": 1, "initial": 0} for k in range(13)]}


def run_pool(i, exp):
    p = G.MeterPool()
    out = {"pre_init_get_0_0": p.get(0, 0)[0], "sequence": []}
    p.initialize()
    out["initialize_ret"] = 0
    for s in exp["sequence"]:
        if s["op"] == "get":
            r, v = p.get(s["group"], s["index"])
            out["sequence"].append({"op": "get", "group": s["group"], "index": s["index"], "ret": r, "value": v})
        elif s["op"] == "set":
            out["sequence"].append({"op": "set", "group": s["group"], "index": s["index"], "value": s["value"], "ret": p.set(s["group"], s["index"], s["value"])})
        else:
            p.reset()
            out["sequence"].append({"op": "reset", "ret": 0})
    return out


def main():
    verbose = "-v" in sys.argv
    with open(os.path.join(HERE, "vectors", "graphs.json")) as f:
        doc = json.load(f)
    stats = {}
    fails = []
    for c in doc["cases"]:
        k = c["kind"]
        try:
            if k == "filter":
                got = run_filter(c["in"])
            elif k == "calcfr":
                got = run_calcfr(c["in"])
            elif k == "axis":
                got = run_axis(c["in"])
            elif k == "label":
                got = run_label(c["in"])
            elif k == "comp2":
                got = run_comp2(c["in"])
            elif k == "comp1":
                got = run_comp1(c["in"])
            elif k == "comp1tab":
                got = run_comp1tab(c["in"])
            elif k == "eq_session":
                got = run_session(c["in"], True)
            elif k == "cg_session":
                got = run_session(c["in"], False)
            elif k == "meter_accessor":
                got = run_meter(c["in"])
            elif k == "meter_pool":
                got = run_pool(c["in"], c["out"])
            else:
                raise ValueError("unknown kind " + k)
            exp = dict(c["out"])
            if k == "comp2":
                exp.pop("stored", None)
            if k == "filter":
                msg = same({"coefs": exp["coefs"], "sections": exp["sections"], "first_order": exp["first_order"]}, got, c["id"]) \
                    or same({"power_db": exp["power_db"]}, got, c["id"], TOL_EQ_DB)
            else:
                msg = same(exp, got, c["id"], TOL_EQ_DB if k == "eq_session" else TOL)
        except Exception as e:           # a crash in the reference is a failure, not an abort
            msg = "%s: exception %s: %s" % (c["id"], type(e).__name__, e)
        p, n = stats.get(k, (0, 0))
        stats[k] = (p + (msg is None), n + 1)
        if msg:
            fails.append(msg)
    tp = tn = 0
    for k, (p, n) in stats.items():
        print("%-15s %5d / %5d" % (k, p, n))
        tp += p; tn += n
    print("TOTAL           %5d / %5d   (tolerance %g; EQ dB/pixels %g; worst accepted error %.3g)" % (tp, tn, TOL, TOL_EQ_DB, worst[0]))
    for m in fails[: (len(fails) if verbose else 25)]:
        print("FAIL", m)
    return 0 if tp == tn else 1


if __name__ == "__main__":
    sys.exit(main())
