"""Compose the per-module reference code into the complete sync sequence of SyncThread.

build(values, dirty, force, model) -> [(cmd, payload bytes)] in transmission order:
comp -> EQ bands + HPF -> on/off switches -> 0x1030 switches -> pan/levels -> reverb -> amp -> foot switch.
`values` = {param id: stored int}; `dirty` = set of dirty ids (ignored when force).
Checked against a capture of AG Controller 1.0.2 driving a real AG06MK2 (see ../capture).
"""
import comp_levels as cl, eq_hpf as eq, reverb as rv, ampsim as amp, params as pm, session as ss

def stored_from_csv(text):
    sc = pm.load_scene(0, text)
    return {pm.ID_BY_KEY[k]: v for k, v in sc.params.items() if v is not None and k in pm.ID_BY_KEY}

def scene_hash(values):
    v = [0] * 82
    for pid, x in values.items():
        v[pid] = x
    return ss.hash_of_values(v)

def build(values, dirty=(), force=False, model="Yamaha AG06MK2"):
    dirty = set(dirty)
    out = []
    send = lambda cmd, payload: (out.append((cmd, bytes(payload))), True)[1]
    db = cl.ParamDB()
    for pid, x in values.items():
        db.values[pid] = x
    for pid in dirty:
        db.dirty[pid] = 9
    g = lambda pid: values.get(pid, 0) / 1000.0
    cl.sync_comp_params(db, force, send)
    for ch in (0, 1):
        for band in (0, 1, 2, 3, 4):
            ids = eq.eq_param_ids(ch, band)
            if not (force or dirty & set(ids.values())):
                continue
            if band == eq.BAND_HPF:
                m = eq.eq_band_message(ch, band, None, g(ids["freq"]))
            else:
                m = eq.eq_band_message(ch, band, g(ids["type"]), g(ids["freq"]), g(ids["gain"]), g(ids["q"]))
            if m:
                send(0x1000, m[2])
    for i, (pid, _addr, _name) in enumerate(eq.SWITCHES):
        if force or pid in dirty:
            send(0x1000, eq.switch_message(i, values.get(pid, 0) != 0)[2])
    cl.sync_switch_states(db, force, send)
    cl.sync_pan_levels(db, force, send)
    out += rv.sync_messages({p: values.get(p, 0) for p in rv.PARAM_IDS}, dirty, force)
    ap = [amp.db_to_param(values.get(p, 0)) for p in amp.PARAM_DB_IDS]
    out += amp.messages(ap, [i for i, p in enumerate(amp.PARAM_DB_IDS) if p in dirty], force)
    db.dirty[cl.FOOTSW_ID] = 8 if cl.FOOTSW_ID in dirty else 0
    cl.sync_foot_sw_func(db, force, send, model)
    return out
