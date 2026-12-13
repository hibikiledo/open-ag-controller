import Foundation
import AGCore

// Checks Params / Scenes / ParameterStore against vectors from tools/gen_params_vectors.py.
// Expected values are encoded as "i<int>", "b0/1", "s<text>", "n" (None), "d<hex bits>", arrays; "x" = the
// reference raises, "o" = integer outside Int64. A Swift nil matches "x", "o" and a top-level "n".

fileprivate func pmI(_ v: Int) -> Any { "i\(v)" }
fileprivate func pmB(_ v: Bool) -> Any { v ? "b1" : "b0" }
fileprivate func pmS(_ v: String) -> Any { "s" + v }
fileprivate func pmD(_ v: Double) -> Any { "d" + String(format: "%016llx", v.bitPattern) }
fileprivate let pmN: Any = "n"
fileprivate func pmV(_ v: Params.Value?) -> Any? {
    guard let v = v else { return nil }
    switch v {
    case .int(let i): return pmI(i)
    case .bool(let b): return pmB(b)
    case .string(let s): return pmS(s)
    }
}
fileprivate func pmOI(_ v: Int?) -> Any? { v.map { pmI($0) } }
fileprivate func pmTable(_ t: [Params.TableEntry]) -> Any { t.map { [pmI($0.raw), pmS($0.text)] as [Any] } }

fileprivate func pmEq(_ exp: Any, _ got: Any?) -> Bool {
    guard let got = got else {
        if let s = exp as? String { return s == "x" || s == "o" || s == "n" }
        return false
    }
    if let a = exp as? [Any] {
        guard let b = got as? [Any], a.count == b.count else { return false }
        for i in 0..<a.count where !pmEq(a[i], b[i]) { return false }
        return true
    }
    if let a = exp as? String, let b = got as? String { return Array(a.unicodeScalars) == Array(b.unicodeScalars) }
    return false
}

fileprivate func pmShow(_ v: Any?) -> String {
    guard let v = v else { return "nil" }
    if let d = try? JSONSerialization.data(withJSONObject: v, options: [.fragmentsAllowed]), var s = String(data: d, encoding: .utf8) {
        if s.count > 700 { s = String(s.prefix(700)) + "…(\(s.count) chars)" }
        return s
    }
    return "\(v)"
}

fileprivate func pmInt(_ a: Any) -> Int { (a as! NSNumber).intValue }
fileprivate func pmDbl(_ a: Any) -> Double {
    let s = a as! String
    return Double(bitPattern: UInt64(s.dropFirst(), radix: 16)!)
}
fileprivate func pmET(_ a: Any) -> Params.ExprType { Params.ExprType(rawValue: pmInt(a))! }

fileprivate func pmFNV(_ d: Data, from: Int, stride s: Int) -> String {
    var h: UInt64 = 0xcbf29ce484222325
    d.withUnsafeBytes { (p: UnsafeRawBufferPointer) in
        var i = from
        while i < p.count { h = (h ^ UInt64(p[i])) &* 0x100000001b3; i += s }
    }
    return String(format: "%016llx", h)
}

fileprivate func pmSceneDump(_ sc: Scenes.Scene) -> [Any] {
    let ps: [Any] = sc.keys.map { k in [pmS(k), sc.params[k].map { pmI($0) } ?? pmN] as [Any] }
    return [pmI(sc.type), pmS(sc.name), pmI(sc.category), pmI(sc.modelBitmap), pmB(sc.modelBitmapSet), ps, pmS(Scenes.saveScene(sc))]
}

fileprivate func pmConst(_ name: String) -> Any? {
    func items<T>(_ d: [Int: T], _ f: (T) -> Any) -> Any { d.keys.sorted().map { [pmI($0), f(d[$0]!)] as [Any] } }
    func sitems(_ d: [String: Int]) -> Any {
        d.keys.sorted { $0.utf8.lexicographicallyPrecedes($1.utf8) }.map { [pmS($0), pmI(d[$0]!)] as [Any] }
    }
    switch name {
    case "params":
        return Params.table.map { r in
            [pmI(r.id), pmS(r.qmlName), r.csvKey.map { pmS($0) } ?? pmN, pmS(r.expr.rawValue), pmI(r.scale), pmI(r.min), pmI(r.max),
             pmI(r.initial), pmI(r.step), pmI(r.scaling)] as [Any]
        }
    case "meters": return Params.meters.map { [pmI($0.id), pmS($0.name)] as [Any] }
    case "scene_type_keys": return items(Scenes.sceneTypeKeys) { $0.map { pmS($0) } }
    case "id_by_qml": return sitems(Params.idByQml)
    case "id_by_key": return sitems(Params.idByKey)
    case "misc":
        return [pmI(Params.paramMax), pmI(Params.idCompEQOn), pmI(Params.dirtyUI), pmI(Params.dirtyLoad), pmI(Params.nFreq),
                pmI(Params.nGain), pmI(Params.nQ), pmD(Params.kFreqIndex), pmD(Params.fltMin), pmI(Scenes.modelBitmapDefault),
                pmI(Scenes.currentSceneID), pmS(Params.ratioInfText)] as [Any]
    case "freq_table": return pmTable(Params.freqTable)
    case "freq_slice": return items(Params.freqSlice) { [pmI($0.first), pmI($0.last)] as [Any] }
    case "q_table": return pmTable(Params.qTable)
    case "ratio_table": return pmTable(Params.ratioTable)
    case "peq_type_text": return Params.peqTypeText.map { pmS($0) }
    case "freq_grid": return Params.freqGrid.map { pmD($0) }
    case "q_grid": return Params.qGrid.map { pmD($0) }
    case "band_init": return Params.bandInit.map { [pmI($0.limitSet), pmD($0.freq), pmD($0.q), pmD($0.gain)] as [Any] }
    case "scene_is_user": return items(Scenes.sceneIsUser) { pmI($0) }
    case "scene_default_name": return items(Scenes.sceneDefaultName) { pmS($0) }
    case "model_ids": return sitems(Scenes.modelIDs)
    case "model_names": return Scenes.modelNames.map { pmS($0) }
    case "midi_port_names": return Scenes.midiPortNames.map { pmS($0) }
    case "scene_slots": return items(Scenes.sceneSlots) { pmI($0) }
    case "data_type_scene_types": return items(Scenes.dataTypeSceneTypes) { [pmI($0.system), pmI($0.user)] as [Any] }
    case "ch_category_images": return Scenes.chCategoryImages.map { pmS($0) }
    case "rev_category_images": return Scenes.revCategoryImages.map { pmS($0) }
    default: return nil
    }
}

fileprivate var pmPresets: [(type: Int, text: String)] = []

fileprivate func pmStore(_ a: [Any]) -> Any? {
    let st = ParameterStore()
    st.values = (a[0] as! [Any]).map(pmInt)
    let e0 = (a[1] as! [Any]).map(pmInt)
    st.editedCh1 = e0[0] != 0; st.editedCh2 = e0[1] != 0; st.editedReverb = e0[2] != 0
    if pmInt(a[3]) != 0 { st.normalizeComp = Params.normalizeCompValues }
    var ev = [String]()
    st.onTx = { ev.append("t") }
    st.onChanged = { ev.append("c\($0)") }
    var outs = [Any]()
    for opAny in a[2] as! [Any] {
        let op = opAny as! [Any]
        let kind = op[0] as! String, pid = pmInt(op[1]), v = pmInt(op[2])
        ev.removeAll()
        switch kind {
        case "v": if !st.setValue(pid, v) { ev.append("x") }
        case "s": if !st.setStored(pid, v) { ev.append("x") }
        case "a":
            let p = pmPresets[pid]
            guard let sc = Scenes.loadScene(p.type, p.text) else { return nil }
            Scenes.applySceneToStore(sc, st)
        default:
            if let r = st.value(pid) { ev.append("i\(r)") } else { ev.append("x") }
        }
        outs.append(ev as [Any])
    }
    return [outs, st.values.map { pmI($0) }, st.dirty.map { pmI($0) },
            [pmB(st.editedCh1), pmB(st.editedCh2), pmB(st.editedReverb)] as [Any], st.log.map { pmS($0) }] as [Any]
}

fileprivate func pmRun(_ f: String, _ a: [Any]) -> Any? {
    func i(_ k: Int) -> Int { pmInt(a[k]) }
    func d(_ k: Int) -> Double { pmDbl(a[k]) }
    func s(_ k: Int) -> String { a[k] as! String }
    func i32s(_ k: Int) -> [Int32] { (a[k] as! [Any]).map { Int32(pmInt($0)) } }
    func pairs(_ m: [Int: Int32]) -> Any { m.keys.sorted().map { [pmI($0), pmI(Int(m[$0]!))] as [Any] } }
    switch f {
    case "const": return pmConst(s(0))
    case "tabhash":
        guard let t = Params.limitTableBytes(s(0)) else { return nil }
        return [pmI(t.count), pmS(pmFNV(t, from: 0, stride: 7)), pmS(pmFNV(t, from: 3, stride: 11))] as [Any]
    case "bv": return pmOI(Params.bridgeValue(i(0), i(1)))
    case "b2s": return pmOI(Params.bridgeToStored(i(0), i(1)))
    case "c2s": return pmOI(Params.csvToStored(s(0)))
    case "s2c": return pmS(Params.storedToCsv(i(0)))
    case "ev": return pmV(Params.exprValue(i(0), i(1), pmET(a[2])))
    case "es": return pmOI(Params.exprSetValue(i(0), i(1), pmET(a[2])))
    case "tr": return pmV(Params.translate(i(0), i(1), pmET(a[2])))
    case "ei": return pmV(Params.exprInitial(i(0), pmET(a[1])))
    case "emin": return pmV(Params.exprMinimum(i(0), pmET(a[1])))
    case "emax": return pmV(Params.exprMaximum(i(0), pmET(a[1])))
    case "est": return pmV(Params.exprStep(i(0), pmET(a[1])))
    case "esc": return pmV(Params.exprScaling(i(0), pmET(a[1])))
    case "gl": return Params.gainLimits(i(0), i(1), i(2), i(3)).map { [pmI($0.lo), pmI($0.hi)] as [Any] }
    case "ql": return Params.qLimits(i(0), i(1), i(2), i(3)).map { [pmI($0.lo), pmI($0.hi)] as [Any] }
    case "fi": return pmOI(Params.freqIndex(d(0)))
    case "gi": return pmOI(Params.gainIndex(d(0)))
    case "qi": return pmI(Params.qIndex(d(0)))
    case "nq": return Params.normalizeEQQ(d(0), d(1), d(2), i(3), i(4)).map { [pmB($0.ok), pmD($0.q)] as [Any] }
    case "ng": return Params.normalizeEQGain(d(0), d(1), d(2), i(3), i(4)).map { [pmB($0.ok), pmD($0.g)] as [Any] }
    case "nf": return Params.normalizeEQFrequency(d(0), d(1), d(2), i(3), i(4), prev: d(5)).map { [pmB($0.ok), pmD($0.f)] as [Any] }
    case "nt": return Params.normalizeEQFromType(d(0), d(1), d(2), i(3), i(4)).map { [pmB(true), pmD($0.f), pmD($0.g), pmD($0.q)] as [Any] }
    case "ebi": return Params.eqBandIDs(i(0), i(1)).map { [pmI($0.type), pmI($0.freq), pmI($0.gain), pmI($0.q)] as [Any] }
    case "rdf": return pmI(Params.roundDownFreq(i(0)))
    case "ruf": return pmI(Params.roundUpFreq(i(0)))
    case "rdq": return pmI(Params.roundDownQ(i(0)))
    case "ruq": return pmI(Params.roundUpQ(i(0)))
    case "sid": return pmI(Scenes.sceneID(i(0), i(1)))
    case "sfn": return Scenes.sceneFilename(i(0), i(1)).map { pmS($0) }
    case "strtod": return Scenes.strtod(s(0)).map { pmD($0) }
    case "pcsv": return Scenes.parseCSV(s(0)).map { $0.map { pmS($0) } as [Any] }
    case "ls": return Scenes.loadScene(i(0), s(1)).map { pmSceneDump($0) }
    case "factory": return Scenes.factoryPresets(type: i(0)).map { [pmI($0.index)] + pmSceneDump($0.scene) }
    case "ptit": let t = Scenes.presetTitles(s(0)); return [pmS(t.upper), pmS(t.lower)] as [Any]
    case "olt": return pmS(Scenes.oneLineTitle(s(0)))
    case "smt": return Scenes.simpleModeTriple(s(0)).map { [pmI($0.vocal), pmI($0.microphone), pmI($0.content)] as [Any] }
    case "tmid": return pmOI(Scenes.toModelID(s(0)))
    case "mvis": return Scenes.modelVisible(i(0), i(1)).map { pmB($0) }
    case "smr": return pmOI(Scenes.simpleModeRecallIndex((a[0] as! [Any]).map { $0 as! String }, vocal: i(1), microphone: i(2), content: i(3)))
    case "store": return pmStore(a)
    case "fromstore":
        let st = ParameterStore()
        st.values = (a[0] as! [Any]).map(pmInt)
        guard let sc = Scenes.sceneFromStore(i(1), st, name: a[2] as? String),
              let sc2 = Scenes.loadScene(i(1), Scenes.saveScene(sc)) else { return nil }
        let st2 = ParameterStore()
        st2.editedCh1 = true; st2.editedCh2 = true; st2.editedReverb = true
        Scenes.applySceneToStore(sc2, st2)
        return pmSceneDump(sc) + [pmSceneDump(sc2), st2.values.map { pmI($0) }, st2.dirty.map { pmI($0) },
                                  [pmB(st2.editedCh1), pmB(st2.editedCh2), pmB(st2.editedReverb)] as [Any]]
    case "f_range": let r = Params.range(i(0)); return [pmI(r.lowerBound), pmI(r.upperBound)] as [Any]
    case "f_initial": return pmI(Params.initial(i(0)))
    case "f_indexRange": let r = Params.indexRange(i(0)); return [pmI(r.lowerBound), pmI(r.upperBound)] as [Any]
    case "f_initialIndex": return pmI(Params.initialIndex(i(0)))
    case "f_choices": return Params.choices(i(0)).map { pmTable($0) }
    case "f_text": return pmS(Params.text(i(0), stored: Int32(i(1))))
    case "f_index": return pmI(Params.index(i(0), stored: Int32(i(1))))
    case "f_textIndex": return pmS(Params.text(i(0), index: i(1)))
    case "f_write": return pairs(Params.write(id: i(0), bridgeValue: i(1), values: i32s(2)))
    case "f_writeIndex": return pairs(Params.write(id: i(0), index: i(1), values: i32s(2)))
    default: return "unknown function \(f)"
    }
}

func checkParams(_ path: String) -> Bool {
    let root = loadJSON(path) as! [String: Any]
    let cases = root["cases"] as! [[Any]]
    let dir = AGResources.url("presets")
    for c in cases where (c[0] as! String) == "presets" {
        for e in (c[1] as! [Any])[0] as! [[Any]] {
            let text = (try? String(contentsOf: dir.appendingPathComponent(e[1] as! String), encoding: .utf8)) ?? ""
            pmPresets.append((pmInt(e[0]), text))
        }
    }
    var total = 0, passed = 0, shown = 0
    var perFn = [String: (n: Int, ok: Int)]()
    for c in cases {
        let f = c[0] as! String
        if f == "presets" { continue }
        let args = c[1] as! [Any]
        let got = pmRun(f, args)
        let ok = pmEq(c[2], got)
        total += 1
        var e = perFn[f] ?? (0, 0)
        e.n += 1
        if ok { passed += 1; e.ok += 1 } else if shown < 25 && (e.n - e.ok) <= 3 {
            shown += 1
            print("MISMATCH \(f) args=\(pmShow(args))\n  expected \(pmShow(c[2]))\n  got      \(pmShow(got))")
        }
        perFn[f] = e
    }
    for f in perFn.keys.sorted() where perFn[f]!.n != perFn[f]!.ok {
        print("  \(f): \(perFn[f]!.ok) / \(perFn[f]!.n)")
    }
    print("params: \(perFn.count) functions")
    print("TOTAL \(passed) / \(total)")
    return passed == total && total > 0
}
