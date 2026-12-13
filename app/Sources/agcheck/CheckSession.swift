import Foundation
import AGCore

/// A mixer stand-in: answers the handshake, acknowledges writes, streams status reports, records what it was sent.
final class FakeDevice: MIDITransport {
    var onReceive: (([UInt8]) -> Void)?
    var sent = [[UInt8]]()
    var isOpen = false
    let sysinfo: [UInt8: [UInt8]], hash: [UInt8], report: [UInt8]
    let q = DispatchQueue(label: "fake")
    let lock = NSLock()
    var timer: DispatchSourceTimer?
    init(sysinfo: [UInt8: [UInt8]], hash: [UInt8], report: [UInt8]) { self.sysinfo = sysinfo; self.hash = hash; self.report = report }
    var isPresent: Bool { isOpen }
    func open() -> Bool { isOpen = true; return true }
    func close() { isOpen = false; timer?.cancel(); timer = nil }
    func frame(type: UInt8, seq: UInt16, cmd: UInt16, _ p: [UInt8]) -> [UInt8] {
        [0xF0, 0x43, type << 4] + Wire.modelID + [UInt8(seq & 0xFF), UInt8(seq >> 8), UInt8(cmd & 0xFF), UInt8(cmd >> 8)] + Wire.pack7(p) + [0xF7]
    }
    func send(_ bytes: [UInt8]) -> Bool {
        guard isOpen, let f = Wire.decodeFrame(bytes) else { return false }
        lock.lock(); sent.append(bytes); lock.unlock()
        var reply: [UInt8]
        switch f.cmdRaw {
        case 0x2F00: reply = frame(type: 1, seq: f.seq, cmd: 0x6F00, sysinfo[f.payload[0]] ?? [])
        case 0x2006: reply = frame(type: 1, seq: f.seq, cmd: 0x6006, hash)
        default: reply = frame(type: 3, seq: f.seq, cmd: f.cmdRaw | 0x4000, [0])
        }
        if f.cmdRaw == 0x1040 {
            timer?.cancel(); timer = nil
            if f.payload.first == 1 {
                let t = DispatchSource.makeTimerSource(queue: q)
                t.schedule(deadline: .now() + 0.02, repeating: 0.02)
                t.setEventHandler { [weak self] in if let s = self, s.isOpen { s.onReceive?([0xFE] + s.report) } }
                t.resume(); timer = t
            }
        }
        q.async { self.onReceive?(reply) }
        return true
    }
    var log: [[UInt8]] { lock.lock(); defer { lock.unlock() }; return sent }
}

/// `agcheck engine`: runs the engine against a fake mixer and compares every frame it sends with the real capture.
func checkSession(_ path: String) -> Bool {
    let v = loadJSON(path) as! [String: Any]
    let sysinfo = Dictionary(uniqueKeysWithValues: (v["sysinfo"] as! [String: String]).map { (UInt8($0.key)!, agHexBytes($0.value)) })
    let report = agHexBytes(v["report"] as! String)
    var pass = 0
    let scenarios = v["scenarios"] as! [[String: Any]]
    for sc in scenarios {
        let dev = FakeDevice(sysinfo: sysinfo, hash: agHexBytes(sc["deviceHash"] as! String), report: report)
        let eng = Engine(transport: dev)
        var load = [Int: Int32]()
        for (i, x) in (sc["values"] as! [Int]).enumerated() where i > 0 { load[i] = Int32(x) }
        eng.load(load)
        eng.start()
        let expect = (sc["expect"] as! [String]).map(agHexBytes)
        let overwrite = sc["overwrite"] as! Bool
        var answered = false
        var skip = 0
        let deadline = Date().addingTimeInterval(12)
        while Date() < deadline {
            Thread.sleep(forTimeInterval: 0.05)
            if overwrite && !answered && eng.state == .mismatch { skip = dev.log.count; answered = true; eng.resolveMismatch(overwrite: true) }
            if let last = dev.log.last, Wire.decodeFrame(last)?.cmdRaw == 0x0008 { break }
        }
        eng.stop()
        let got = Array(dev.log.dropFirst(skip))
        let ok = got == expect && eng.state == .online && eng.info.model == "Yamaha AG06MK2"
        print("\(ok ? "ok  " : "FAIL") \(sc["name"]!): sent \(got.count) frames, capture has \(expect.count), state \(eng.state), model '\(eng.info.model)' dsp \(eng.info.dspVersion)")
        if !ok { for (i, (g, e)) in zip(got, expect).enumerated() where g != e { print("  first difference at frame \(i):\n   got \(agHexString(g))\n   exp \(agHexString(e))"); break } }
        if ok { pass += 1 }
    }
    print("TOTAL \(pass) / \(scenarios.count)")
    return pass == scenarios.count
}
