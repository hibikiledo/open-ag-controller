import Foundation
import AGCore

func checkFullSync(_ path: String) -> Bool {
    let cases = loadJSON(path) as! [[String: Any]]
    var pass = 0, shown = 0
    for c in cases {
        let values = (c["values"] as! [Int]).map { Int32($0) }
        let got = FullSync.build(values: values, dirty: Set(c["dirty"] as! [Int]), force: c["force"] as! Bool, model: c["model"] as! String)
        let exp = (c["out"] as! [[Any]]).map { RascalMessage(cmd: UInt16($0[0] as! Int), payload: agHexBytes($0[1] as! String)) }
        let ok = got == exp && agHexString(Session.hash(of: values)) == c["hash"] as! String
        if ok { pass += 1 } else if shown < 3 {
            shown += 1
            print("MISMATCH dirty=\(c["dirty"]!) force=\(c["force"]!) got \(got.count) msgs, expected \(exp.count)")
            for (i, (g, e)) in zip(got, exp).enumerated() where g != e { print("  #\(i) got \(String(g.cmd, radix: 16)) \(agHexString(g.payload))\n  #\(i) exp \(String(e.cmd, radix: 16)) \(agHexString(e.payload))"); break }
        }
    }
    print("TOTAL \(pass) / \(cases.count)")
    return pass == cases.count
}
