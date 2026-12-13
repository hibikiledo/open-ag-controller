import Foundation
import AGCore

private func hexString(_ b: [UInt8]) -> String { b.map { String(format: "%02x", $0) }.joined() }

/// Compares AGCore.AmpSim against vectors written by tools/gen_ampsim_vectors.py.
func checkAmpSim(_ path: String) -> Bool {
    let doc = loadJSON(path) as! [String: Any]
    var total = 0, passed = 0, shown = 0
    func report(_ ok: Bool, _ what: @autoclosure () -> String) {
        total += 1
        if ok { passed += 1 } else if shown < 8 { shown += 1; print("FAIL " + what()) }
    }

    for e in doc["db_to_param"] as! [[Int]] {
        let got = AmpSim.dbToParam(e[0])
        report(got == e[1], "dbToParam(\(e[0])) want \(e[1]) got \(got)")
    }

    for cs in doc["cases"] as! [[String: Any]] {
        let params = cs["params"] as! [Int]
        let dirty = cs["dirty"] as! [Int]
        let force = cs["force"] as! Bool
        var problems = [String]()

        let wantClamped = cs["clamped"] as! [Int]
        let clamped = AmpSim.clampParams(params)
        if clamped != wantClamped { problems.append("clamped want \(wantClamped) got \(clamped)") }

        // fields are computed from the reference's clamped parameters so this stage is checked alone
        let wantFields = cs["fields"] as! [[Int]]
        let fields = AmpSim.computeFields(wantClamped)
        let gotFields = fields.sorted { $0.key < $1.key }.map { [$0.key, $0.value] }
        if gotFields != wantFields {
            var lines = [String]()
            let w = Dictionary(uniqueKeysWithValues: wantFields.map { ($0[0], $0[1]) })
            for off in Set(w.keys).union(fields.keys).sorted() where w[off] != fields[off] {
                lines.append(String(format: "struct+0x%02x want %@ got %@", off,
                                    w[off].map { String($0) } ?? "-", fields[off].map { String($0) } ?? "-"))
            }
            problems.append("fields\n   " + lines.joined(separator: "\n   "))
        }

        let wantRecs = cs["records"] as! [String: [[Any]]]
        for sel in AmpSim.SEND_ORDER {
            let got = AmpSim.recordWords(fields, sel).map { "\($0.addr):\($0.words)" }
            let want = wantRecs[String(sel)]!.map { "\($0[0] as! Int):\($0[1] as! [Int])" }
            if got != want { problems.append("recordWords(\(sel)) want \(want) got \(got)") }
        }

        let wantMsgs = (cs["messages"] as! [[Any]]).map { "\($0[0] as! Int):\($0[1] as! String)" }
        let msgs = AmpSim.messages(params: params, dirty: dirty, force: force).map { "\(Int($0.cmd)):\(hexString($0.payload))" }
        if msgs != wantMsgs { problems.append("messages\n   want \(wantMsgs)\n   got  \(msgs)") }

        report(problems.isEmpty, "\(cs["tag"] as! String) params=\(params) dirty=\(dirty) force=\(force)\n  " + problems.joined(separator: "\n  "))
    }

    // dense sample of the tone stack (treble, middle, bass → selector 3 payload)
    var base = [1, 50, 49, 30, 50, 40, 15, 85]
    for e in doc["tone"] as! [[Any]] {
        base[3] = e[0] as! Int; base[4] = e[1] as! Int; base[5] = e[2] as! Int
        let got = hexString(AmpSim.payload(AmpSim.computeFields(base), 3))
        let want = e[3] as! String
        report(got == want, "tone treble=\(base[3]) middle=\(base[4]) bass=\(base[5])\n  want \(want)\n  got  \(got)")
    }

    print("TOTAL \(passed) / \(total)")
    return passed == total && total > 0
}
