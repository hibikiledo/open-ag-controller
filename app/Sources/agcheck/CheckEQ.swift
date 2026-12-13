import Foundation
import AGCore

// Vector files written by tools/gen_eq_vectors.py and tools/gen_comp_vectors.py:
//   {"cases": [[family, [inputs...], expected], ...]}
// Inputs: ints as JSON ints, doubles as 16-hex-digit IEEE-754 bit patterns, null = None.
// Expected: one canonical string, rebuilt here from the Swift result and compared exactly.

/// Double from its 16-hex-digit bit pattern.
func ecD(_ a: Any) -> Double { Double(bitPattern: UInt64(a as! String, radix: 16)!) }
func ecI(_ a: Any) -> Int { (a as! NSNumber).intValue }
func ecNull(_ a: Any) -> Bool { a is NSNull }
/// Bit pattern of a double as 16 hex digits.
func ecH(_ x: Double) -> String {
    let s = String(x.bitPattern, radix: 16)
    return String(repeating: "0", count: 16 - s.count) + s
}
func ecFL(_ xs: [Double]) -> String { xs.map(ecH).joined(separator: ",") }
func ecIL<T: BinaryInteger>(_ xs: [T]) -> String { xs.map { String($0) }.joined(separator: ",") }
func ecHex(_ bytes: [UInt8]) -> String {
    let digits = Array("0123456789abcdef".utf8)
    var out = [UInt8](); out.reserveCapacity(bytes.count * 2)
    for b in bytes { out.append(digits[Int(b >> 4)]); out.append(digits[Int(b & 15)]) }
    return String(decoding: out, as: UTF8.self)
}

/// Runs every case through `eval` (nil = unknown family) and prints per-family counts and the first mismatches.
func ecRun(_ path: String, _ label: String, _ eval: (String, [Any]) -> String?) -> Bool {
    guard let root = loadJSON(path) as? [String: Any], let cases = root["cases"] as? [[Any]] else {
        print("\(label): cannot read vectors at \(path)"); return false
    }
    var order: [String] = []
    var total: [String: Int] = [:], passed: [String: Int] = [:]
    var shown: [String: Int] = [:]
    for c in cases {
        let fam = c[0] as! String, inputs = c[1] as! [Any], expected = c[2] as! String
        if total[fam] == nil { order.append(fam) }
        total[fam, default: 0] += 1
        let got = eval(fam, inputs) ?? "<unknown family>"
        if got == expected {
            passed[fam, default: 0] += 1
        } else if shown[fam, default: 0] < 4 {
            shown[fam, default: 0] += 1
            let inText = String(data: (try? JSONSerialization.data(withJSONObject: inputs)) ?? Data(), encoding: .utf8) ?? "?"
            let decoded = inputs.map { a -> String in
                if let s = a as? String, s.count == 16, let u = UInt64(s, radix: 16) { return "\(Double(bitPattern: u))" }
                return "\(a)"
            }.joined(separator: ", ")
            func clip(_ s: String) -> String { s.count > 600 ? String(s.prefix(600)) + "…" : s }
            print("MISMATCH \(label).\(fam)\n  in       \(clip(inText))\n  decoded  \(clip(decoded))\n  expected \(clip(expected))\n  got      \(clip(got))")
        }
    }
    var p = 0, t = 0
    for fam in order {
        let a = passed[fam, default: 0], b = total[fam]!
        print("\(label).\(fam): \(a) / \(b)\(a == b ? "" : "   FAIL")")
        p += a; t += b
    }
    print("TOTAL \(p) / \(t)")
    return p == t && t > 0
}

func checkEQ(_ path: String) -> Bool {
    let tables = [EQ.freqTable, EQ.qTable, EQ.gainTable]
    func wordsText(_ w: [UInt16]?) -> String { w.map { ecIL($0) } ?? "None" }
    return ecRun(path, "eq") { fam, i in
        switch fam {
        case "tables":
            return [ecFL(EQ.freqTable), ecFL(EQ.qTable), ecFL(EQ.gainTable)].joined(separator: "|")
        case "consts":
            let bands = EQ.BANDS.map { "\($0.name),\($0.addresses[0]),\($0.addresses[1]),\($0.mode),\($0.ftype),\(ecH($0.q))" }
            let switches = EQ.SWITCHES.map { "\($0.paramID),\($0.address),\($0.name)" }
            return [ecH(EQ.FS), ecH(EQ.SCALE), ecH(EQ.FLT_MIN), ecH(EQ.SQRT_HALF), ecIL(EQ.eqTypeParamToFT),
                    String(EQ.SWITCH_UNITY), String(EQ.CMD_DSP_WRITE), String(EQ.PARAMS_PER_CHANNEL),
                    bands.joined(separator: ";"), switches.joined(separator: ";")].joined(separator: "|")
        case "limits":
            return (0..<41).map { qi in
                (0..<121).map { fi -> String in
                    let l = EQ.gainIndexLimits(ftype: ecI(i[0]), mode: ecI(i[1]), qIndex: qi, freqIndex: fi)
                    return "\(l.min):\(l.max)"
                }.joined(separator: ",")
            }.joined(separator: ";")
        case "design":
            let c = EQ.designBiquad(ftype: ecI(i[0]), fs: ecD(i[1]), freq: ecD(i[2]), q: ecD(i[3]), gainDB: ecD(i[4]))
            return c.map(ecFL) ?? "None"
        case "comp16":
            let r = EQ.compensate16bit(ftype: ecI(i[0]), coefs: (i[1] as! [Any]).map(ecD), scale: ecD(i[2]))
            return "\(r.code)|\(ecFL(r.coefs))"
        case "iir":
            let r = EQ.iirDesignWords(ftype: ecI(i[0]), mode: ecI(i[1]), fs: ecD(i[2]), freq: ecD(i[3]), q: ecD(i[4]),
                                      gainDB: ecD(i[5]), scale: ecD(i[6]))
            return "\(r.status)|\(wordsText(r.words))"
        case "snap":
            let r = EQ.snap(ecD(i[1]), tables[ecI(i[0])])
            return "\(ecH(r.value))|\(r.index)"
        case "validate":
            let r = EQ.validate(ftype: ecI(i[0]), mode: ecI(i[1]), freq: ecD(i[2]), q: ecD(i[3]), gainDB: ecD(i[4]))
            return "\(r.ftype)|\(r.mode)|\(ecFL([r.freq, r.q, r.gainDB]))"
        case "band":
            guard let d = EQ.eqBandDesign(band: ecI(i[0]), type: ecNull(i[1]) ? nil : ecD(i[1]), freq: ecD(i[2]),
                                          gain: ecD(i[3]), q: ecD(i[4])) else { return "nil" }
            return "\(d.status)|\(d.ftype)|\(d.mode)|\(ecFL([d.freq, d.q, d.gain, d.snappedQ, d.snappedGain]))|\(wordsText(d.words))"
        case "msg":
            guard let m = EQ.eqBandMessage(channel: ecI(i[0]), band: ecI(i[1]), type: ecNull(i[2]) ? nil : ecD(i[2]),
                                           freq: ecD(i[3]), gain: ecD(i[4]), q: ecD(i[5])) else { return "None" }
            return "\(m.message.cmd)|\(m.address)|\(ecIL(m.words))|\(ecHex(m.message.payload))"
        case "switch":
            let m = EQ.switchMessage(index: ecI(i[0]), on: ecI(i[1]) != 0)
            return "\(m.message.cmd)|\(m.address)|\(ecIL(m.words))|\(ecHex(m.message.payload))"
        case "ids":
            let p = EQ.paramIDs(channel: ecI(i[0]), band: ecI(i[1]))
            func o(_ x: Int?) -> String { x.map { String($0) } ?? "None" }
            return [o(p.type), o(p.freq), o(p.gain), o(p.q)].joined(separator: ",")
        default:
            return nil
        }
    }
}
