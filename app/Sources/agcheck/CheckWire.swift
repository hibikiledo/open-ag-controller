import Foundation
import AGCore

func agHexBytes(_ s: String) -> [UInt8] {
    var out = [UInt8](); out.reserveCapacity(s.count / 2)
    var it = s.unicodeScalars.makeIterator()
    func nib(_ c: Unicode.Scalar) -> UInt8 { let v = c.value; return UInt8(v <= 57 ? v - 48 : (v | 32) - 87) }
    while let a = it.next(), let b = it.next() { out.append(nib(a) << 4 | nib(b)) }
    return out
}
func agHexString(_ b: [UInt8]) -> String { b.map { String(format: "%02x", $0) }.joined() }

func checkWire(_ path: String) -> Bool {
    let cases = loadJSON(path) as! [[String: Any]]
    var pass = 0, shown = 0
    for c in cases {
        var ok = true
        switch c["k"] as! String {
        case "frame":
            let data = agHexBytes(c["data"] as! String)
            let cmd = UInt16(c["cmd"] as! Int)
            let f = Wire.encodeFrame(cmd: cmd, seq: Wire.seq14(c["seq"] as! Int), data: data, dev: UInt8(c["dev"] as! Int))
            ok = f.map(agHexString) == (c["frame"] as? String) && agHexString(Wire.pack7(data)) == c["pack"] as! String
            if ok, let f0 = f {
                let fr = (c["mut"] as? String).map(agHexBytes) ?? f0
                let a = Wire.accept(fr)
                if let e = c["accept"] as? [String: Any] {
                    ok = a != nil && Int(a!.cmd) == e["cmd"] as! Int && Int(a!.seq) == e["seq"] as! Int && a!.len == e["len"] as! Int && agHexString(a!.payload) == e["payload"] as! String
                    if ok { var p = Wire.StreamParser(); let r = p.feed([0xFE] + fr); ok = r.count == 1 && r[0] == a! }
                } else { ok = a == nil }
            }
        case "unpack": ok = agHexString(Wire.unpack7(agHexBytes(c["data"] as! String))) == c["out"] as! String
        case "meter": ok = Wire.meterLevel(UInt16(c["raw"] as! Int)) == c["level"] as! Int
        case "md3": ok = agHexString(Session.calculateMD3(agHexBytes(c["data"] as! String))) == c["hash"] as! String
        case "hash": ok = agHexString(Session.hash(of: (c["values"] as! [Int]).map { Int32($0) })) == c["hash"] as! String
        case "ver": ok = Wire.versionString((c["b"] as! [Int]).map { UInt8($0) }) == c["s"] as! String
        case "sw":
            let m = Wire.switchBits(UInt8(c["b"] as! Int)); let e = c["m"] as! [String: Int]
            ok = m.count == e.count && m.allSatisfy { e[String($0.key)] == Int($0.value) }
        case "st":
            let s = Wire.parseStReport(agHexBytes(c["p"] as! String))
            ok = s.n == c["n"] as! Int && s.meters.map { Int($0) } == c["meters"] as! [Int] && Int(s.switches) == c["switches"] as! Int && Int(s.footsw) == c["footsw"] as! Int
        default: ok = false
        }
        if ok { pass += 1 } else if shown < 5 { shown += 1; print("MISMATCH", c) }
    }
    print("TOTAL \(pass) / \(cases.count)")
    return pass == cases.count
}
