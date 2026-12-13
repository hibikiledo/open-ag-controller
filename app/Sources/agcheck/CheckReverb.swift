import Foundation
import AGCore

private func hexString(_ b: [UInt8]) -> String { b.map { String(format: "%02x", $0) }.joined() }

/// Compares AGCore.Reverb against vectors written by tools/gen_reverb_vectors.py.
func checkReverb(_ path: String) -> Bool {
    let doc = loadJSON(path) as! [String: Any]
    var total = 0, passed = 0, shown = 0
    func report(_ ok: Bool, _ what: @autoclosure () -> String) {
        total += 1
        if ok { passed += 1 } else if shown < 8 { shown += 1; print("FAIL " + what()) }
    }

    // UI value tables must parse to the same doubles as in Python
    let uiTables: [String: [Double]] = [
        "rev_time": Reverb.REV_TIME_TABLE, "initial_delay": Reverb.INITIAL_DELAY_TABLE, "hpf": Reverb.HPF_TABLE,
        "lpf": Reverb.LPF_TABLE, "rev_delay": Reverb.REV_DELAY_TABLE,
    ]
    for (key, bits) in doc["ui_tables_bits"] as! [String: [String]] {
        let got = uiTables[key]!.map { String(format: "%016llx", $0.bitPattern) }
        report(got == bits, "ui table \(key)\n  want \(bits)\n  got  \(got)")
    }

    for e in doc["db_from_engineering"] as! [[String: Any]] {
        let v = e["eng"] as! [String: NSNumber]
        func d(_ k: String) -> Double { v[k]!.doubleValue }
        let db = Reverb.dbFromEngineering(revTime: d("rev_time"), diffusion: d("diffusion"), hpf: d("hpf"), lpf: d("lpf"),
                                          revDelay: d("rev_delay"), density: d("density"), erBalance: d("er_balance"),
                                          initialDelay: d("initial_delay"), highDamp: d("high_damp"), fbLevel: d("fb_level"))
        let got = Reverb.PARAM_IDS.map { Int(db[$0]!) }
        let want = e["raw"] as! [Int]
        report(got == want, "dbFromEngineering \(v)\n  want \(want)\n  got  \(got)")
    }

    for e in doc["cal"] as! [[String: Int]] {
        let fs = e["fs"]!, x = e["x"]!
        let got = [Reverb.calDly10(fs, x), Reverb.calDly100(fs, x), Reverb.calFb(e["scale"]!, e["fb"]!)]
        let want = [e["d10"]!, e["d100"]!, e["calfb"]!]
        report(got == want, "cal fs=\(fs) x=\(x) scale=\(e["scale"]!) fb=\(e["fb"]!)\n  want \(want)\n  got  \(got)")
    }

    for e in doc["iir"] as! [[String: Any]] {
        let fs = e["fs"] as! Int, kind = e["kind"] as! String, fi = e["freq"] as! Int, gi = e["gain"] as! Int
        let r = Reverb.iirFirstOrder(fs: fs, kind: kind == "lpf" ? .lpf : .hpf, freqIdx: fi, gainIdx: gi)
        let want = e["out"] as! [Int]
        report([r.b0, r.b1, r.a1] == want, "iir fs=\(fs) \(kind) freq=\(fi) gain=\(gi)\n  want \(want)\n  got  \(r)")
    }

    for cs in doc["cases"] as! [[String: Any]] {
        let raw = (cs["raw"] as! [Int]).map { Int32($0) }
        let dirty = cs["dirty"] as! [Int]
        let force = cs["force"] as! Bool
        var db = [Int: Int32]()
        for (pid, v) in zip(Reverb.PARAM_IDS, raw) { db[pid] = v }
        var problems = [String]()

        // conditioned parameters
        let cd = cs["cond"] as! [String: Int]
        var wantP = Reverb.Params()
        wantP.revTimeIdx = cd["rev_time_idx"]!; wantP.initialDelayIdx = cd["initial_delay_idx"]!
        wantP.hpfIdx = cd["hpf_idx"]!; wantP.lpfIdx = cd["lpf_idx"]!; wantP.revDelayIdx = cd["rev_delay_idx"]!
        wantP.diffusion = cd["diffusion"]!; wantP.density = cd["density"]!; wantP.erBalance = cd["er_balance"]!
        wantP.highDamp = cd["high_damp"]!; wantP.fbLevel = cd["fb_level"]!
        let p = Reverb.conditionParams(raw)
        if p != wantP { problems.append("cond\n   want \(wantP)\n   got  \(p)") }
        if Reverb.conditionParams(db) != p { problems.append("conditionParams(dict) differs from conditionParams(array)") }

        // computed word groups (computed from the reference's conditioned params so a later stage is checked alone)
        let cf = cs["coefs"] as! [String: Any]
        var wantC = Reverb.Coefs()
        wantC.hpf = cf["hpf"] as! [Int]; wantC.lpf = cf["lpf"] as! [Int]; wantC.fb = cf["fb"] as! Int
        wantC.comb = cf["comb"] as! [[Int]]; wantC.apf = cf["apf"] as! [[Int]]
        wantC.erLevel = cf["er_level"] as! [Int]; wantC.revLevel = cf["rev_level"] as! [Int]
        wantC.apfAddr = cf["apf_addr"] as! [[Int]]; wantC.combAddr = cf["comb_addr"] as! [[Int]]
        wantC.predelayAddr = cf["predelay_addr"] as! [Int]
        wantC.apfDelay = cf["apf_delay"] as! [Int]; wantC.combDelay = cf["comb_delay"] as! [[Int]]
        wantC.taps = cf["taps"] as! [Int]
        let c = Reverb.compute(wantP)
        if c != wantC {
            let pairs: [(String, String, String)] = [
                ("hpf", "\(wantC.hpf)", "\(c.hpf)"), ("lpf", "\(wantC.lpf)", "\(c.lpf)"), ("fb", "\(wantC.fb)", "\(c.fb)"),
                ("comb", "\(wantC.comb)", "\(c.comb)"), ("apf", "\(wantC.apf)", "\(c.apf)"),
                ("er_level", "\(wantC.erLevel)", "\(c.erLevel)"), ("rev_level", "\(wantC.revLevel)", "\(c.revLevel)"),
                ("apf_addr", "\(wantC.apfAddr)", "\(c.apfAddr)"), ("comb_addr", "\(wantC.combAddr)", "\(c.combAddr)"),
                ("predelay_addr", "\(wantC.predelayAddr)", "\(c.predelayAddr)"),
                ("apf_delay", "\(wantC.apfDelay)", "\(c.apfDelay)"), ("comb_delay", "\(wantC.combDelay)", "\(c.combDelay)"),
                ("taps", "\(wantC.taps)", "\(c.taps)"),
            ]
            for (n, w, g) in pairs where w != g { problems.append("coefs.\(n)\n   want \(w)\n   got  \(g)") }
        }

        // group selection
        let wantGroups = cs["groups"] as! [Int]
        let groups = Reverb.groupsToSend(dirtyIDs: Set(dirty), force: force)
        if groups != wantGroups { problems.append("groups want \(wantGroups) got \(groups)") }

        // payload of every group, memory image
        let wantAll = cs["all_payloads"] as! [String: String]
        let all = Reverb.allGroupPayloads(db: db)
        for g in Reverb.GROUP_ORDER {
            let got = hexString(all[g]!)
            if got != wantAll[String(g)] { problems.append("payload group \(g)\n   want \(wantAll[String(g)] ?? "-")\n   got  \(got)") }
            if hexString(Reverb.groupPayload(c, g)) != got { problems.append("groupPayload(\(g)) differs from allGroupPayloads") }
        }
        if wantAll.count != Reverb.GROUP_ORDER.count { problems.append("group count") }
        let wantMem = (cs["memory"] as! [[Int]]).map { "\($0[0]):\($0[1])" }
        let mem = Reverb.dspMemoryImage(c).sorted { $0.key < $1.key }.map { "\($0.key):\($0.value)" }
        if mem != wantMem { problems.append("dspMemoryImage differs") }

        // the messages themselves
        let wantMsgs = (cs["messages"] as! [[Any]]).map { "\($0[0] as! Int):\($0[1] as! String)" }
        let msgs = Reverb.syncMessages(db: db, dirtyIDs: Set(dirty), force: force).map { "\(Int($0.cmd)):\(hexString($0.payload))" }
        if msgs != wantMsgs { problems.append("messages\n   want \(wantMsgs)\n   got  \(msgs)") }

        report(problems.isEmpty, "\(cs["tag"] as! String) raw=\(raw) dirty=\(dirty) force=\(force)\n  " + problems.joined(separator: "\n  "))
    }

    print("TOTAL \(passed) / \(total)")
    return passed == total && total > 0
}
