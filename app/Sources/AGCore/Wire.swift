import Foundation

/// The Yamaha "Rascal" SysEx wire protocol (AG01 / AG03MK2 / AG06MK2). Port of reference/rascal_wire.py.
public enum Wire {
    public static let modelID: [UInt8] = [0x3E, 0x1C, 0x78, 0x00]
    public static let maxFrame = 0x200

    public static let cmdRuntimeWrite: UInt16 = 0x1000
    public static let cmdHashWrite: UInt16 = 0x1006
    public static let cmdHashRead: UInt16 = 0x2006
    public static let cmdHashCommit: UInt16 = 0x0008
    public static let cmdSwitch: UInt16 = 0x1030
    public static let cmdMeter: UInt16 = 0x1040
    public static let cmdStReport: UInt16 = 0x2041
    public static let cmdFootSw: UInt16 = 0x1050
    public static let cmdSysInfo: UInt16 = 0x2F00
    public static let sysInfoModel: UInt32 = 0x10, sysInfoMainVer: UInt32 = 0x11, sysInfoDspVer: UInt32 = 0x21

    /// cmd -> (type nibble required on receive, minimum length)
    static let rxTable: [UInt16: (UInt8, Int)] = [
        0x1000: (3, 1), 0x2000: (1, 4), 0x1006: (3, 1), 0x2006: (1, 32), 0x0008: (3, 1),
        0x300F: (1, 4), 0x3010: (1, 3), 0x1030: (3, 1), 0x2030: (1, 3), 0x1040: (3, 1),
        0x2041: (1, 25), 0x2F00: (1, 2), 0x2F7F: (1, 0), 0x1050: (3, 1), 0x2050: (1, 2),
    ]
    public static let ackCmds: Set<UInt16> = [0x0008, 0x1000, 0x1006, 0x1030, 0x1040, 0x1050]

    // MARK: packing

    public static func pack7(_ data: [UInt8]) -> [UInt8] {
        var out = [UInt8](); out.reserveCapacity(data.count * 8 / 7 + 1)
        var acc: UInt32 = 0, nb = 0
        for b in data {
            acc |= UInt32(b) << UInt32(nb); nb += 8
            while nb >= 7 { out.append(UInt8(acc & 0x7F)); acc >>= 7; nb -= 7 }
        }
        if nb > 0 { out.append(UInt8(acc & 0x7F)) }
        return out
    }

    public static func unpack7(_ data: [UInt8]) -> [UInt8] {
        var out = [UInt8](); out.reserveCapacity(data.count)
        var acc: UInt32 = 0, nb = 0
        for b in data {
            acc |= UInt32(b & 0x7F) << UInt32(nb)
            let old = nb
            nb += 7
            if old > 0 { out.append(UInt8(acc & 0xFF)); acc >>= 8; nb -= 8 }
        }
        return out
    }

    /// 13-bit counter -> the 16-bit value placed little-endian in the frame.
    public static func seq14(_ n: Int) -> UInt16 { UInt16((n & 0x7F) | ((n & 0x1F80) << 1)) }
    public static func nextSeq(_ n: Int) -> Int { (n + 1) & 0x1FFF }

    // MARK: frames

    /// Returns the SysEx frame, or nil if it would exceed 512 bytes. `seq` is the raw 16-bit field (see seq14).
    public static func encodeFrame(cmd: UInt16, seq: UInt16, data: [UInt8] = [], dev: UInt8 = 0) -> [UInt8]? {
        let typ: UInt8 = cmd & 0x1000 != 0 ? 1 : 3
        let body = pack7(data)
        if 12 + body.count > maxFrame { return nil }
        return [0xF0, 0x43, (typ << 4) | (dev & 0x0F)] + modelID +
            [UInt8(seq & 0xFF), UInt8(seq >> 8), UInt8(cmd & 0xFF), UInt8(cmd >> 8)] + body + [0xF7]
    }

    public struct Frame: Equatable {
        public var type: UInt8, dev: UInt8, seq: UInt16, cmdRaw: UInt16, payload: [UInt8]
    }

    public static func decodeFrame(_ f: [UInt8]) -> Frame? {
        guard f.count >= 12, f[0] == 0xF0, f[1] == 0x43, f[f.count - 1] == 0xF7 else { return nil }
        let typ = f[2] >> 4, dev = f[2] & 0x0F
        guard (1...3).contains(typ), Array(f[3..<7]) == modelID else { return nil }
        return Frame(type: typ, dev: dev, seq: UInt16(f[7]) | UInt16(f[8]) << 8,
                     cmdRaw: UInt16(f[9]) | UInt16(f[10]) << 8, payload: unpack7(Array(f[11..<(f.count - 1)])))
    }

    public struct Received: Equatable {
        public var cmd: UInt16, seq: UInt16, len: Int, payload: [UInt8]
    }

    /// Mimics the app's receive filter; nil = dropped.
    public static func accept(_ frame: [UInt8]) -> Received? {
        guard let f = decodeFrame(frame) else { return nil }
        let key = f.cmdRaw & 0xBFFF
        guard let (typ, minLen) = rxTable[key] else { return nil }
        let n = 4 + f.payload.count
        if f.type != typ || minLen + 2 > n { return nil }
        return Received(cmd: f.cmdRaw & 0x3FFF, seq: f.seq, len: n, payload: f.payload)
    }

    /// Byte-stream reassembly for plain frames.
    public struct StreamParser {
        var buf: [UInt8]? = nil
        public init() {}
        public mutating func feed(_ data: [UInt8]) -> [Received] {
            var out = [Received]()
            for b in data {
                if b == 0xF0 || b == 0xF7 {
                    if let cur = buf, let r = accept(cur + [0xF7]) { out.append(r) }
                    buf = b == 0xF0 ? [0xF0] : nil
                } else if b >= 0xF8 {
                    continue                      // real-time bytes (Active Sense) may interleave
                } else if buf != nil {
                    buf!.append(b)
                }
            }
            return out
        }
    }

    // MARK: requests

    public static func reqSysInfo(_ sub: UInt32) -> RascalMessage {
        RascalMessage(cmd: cmdSysInfo, payload: [UInt8(sub & 0xFF), UInt8((sub >> 8) & 0xFF), UInt8((sub >> 16) & 0xFF), UInt8(sub >> 24)])
    }
    public static func reqGetHash() -> RascalMessage { RascalMessage(cmd: cmdHashRead, payload: []) }
    public static func reqHashCommit() -> RascalMessage { RascalMessage(cmd: cmdHashCommit, payload: []) }
    public static func reqWriteHash(_ h: [UInt8]) -> RascalMessage { RascalMessage(cmd: cmdHashWrite, payload: h) }
    public static func reqLevelMeter(_ on: Bool) -> RascalMessage { RascalMessage(cmd: cmdMeter, payload: [on ? 1 : 0]) }
    public static func reqSwitch(_ index: UInt8, _ on: Bool) -> RascalMessage { RascalMessage(cmd: cmdSwitch, payload: [index, on ? 1 : 0]) }

    // MARK: responses

    public struct StReport: Equatable {
        public var n: Int, meters: [UInt16], switches: UInt8, footsw: UInt8
    }

    public static func parseStReport(_ p: [UInt8]) -> StReport {
        func g(_ i: Int) -> UInt8 { i < p.count ? p[i] : 0 }
        let n = Int(g(0))
        let meters = (0..<n).map { UInt16(g(2 + 2 * $0)) | UInt16(g(3 + 2 * $0)) << 8 }
        let base = n == 11 ? 25 : 23
        return StReport(n: n, meters: meters, switches: g(base), footsw: g(base + 2))
    }

    /// u16 meter word -> 0..126.
    public static func meterLevel(_ raw: UInt16) -> Int {
        if raw == 0 { return 0 }
        if raw & 0x8000 != 0 { return 126 }
        let db = 20.0 * log10(Double(raw) / 32767.0)
        if db <= -126.0 { return 0 }
        let t = Int((-0.5 - db).rounded(.towardZero)) & 0xFF
        return t <= 126 ? 126 - t : 126
    }

    /// Front-panel switch byte -> [parameter id: stored value (0 or 1000)]; bit 2 fans out to several ids.
    public static func switchBits(_ sw: UInt8) -> [Int: Int32] {
        func v(_ bit: UInt8) -> Int32 { 1000 * Int32((sw >> bit) & 1) }
        return [0x4C: v(0), 0x4D: v(1), 0x05: v(2), 0x0B: v(2), 0x03: v(2), 0x4B: v(2), 0x42: v(3)]
    }

    public static func cString(_ bytes: [UInt8]) -> String {
        String(decoding: bytes.prefix { $0 != 0 }, as: Unicode.ASCII.self)
    }

    /// 4 raw bytes -> "V1.00"-style string.
    public static func versionString(_ b: [UInt8]) -> String {
        guard b.count >= 4 else { return "" }
        return b[0] != 0 ? String(format: "V%X%X.%X%X", b[0], b[1], b[2], b[3]) : String(format: "V%X.%X%X", b[1], b[2], b[3])
    }
}

/// Scene hash and device matching rules. Port of the pure parts of reference/session.py.
public enum Session {
    public static let expectedDSPVersion = "V1.00"
    public static let portCandidates = ["Yamaha AG01", "Yamaha AG03MK2", "Yamaha AG06MK2", "AG06/AG03"]
    public static let firstGenModelNames: Set<String> = ["AG03", "AG06"]

    /// 32-byte rotating byte-sum the device stores ("calculateMD3"; not MD5).
    public static func calculateMD3(_ data: [UInt8]) -> [UInt8] {
        var out = [UInt8](repeating: 0, count: 32)
        var k: UInt32 = 0
        for b in data {
            let r = k & 7
            let x = b ^ 0xA5
            let rot = UInt8(truncatingIfNeeded: (UInt16(x) << UInt16(r)) | (UInt16(x) >> UInt16(8 - r)))
            let j = Int((k >> 3) & 0x1F)
            out[j] = out[j] &+ rot
            k = k &+ 13
        }
        return out
    }

    /// Hash of parameters 0..74 as int32 little-endian (300 bytes).
    public static func hash(of values: [Int32]) -> [UInt8] {
        var bytes = [UInt8](); bytes.reserveCapacity(300)
        for i in 0..<75 {
            let v = UInt32(bitPattern: i < values.count ? values[i] : 0)
            bytes += [UInt8(v & 0xFF), UInt8((v >> 8) & 0xFF), UInt8((v >> 16) & 0xFF), UInt8(v >> 24)]
        }
        return calculateMD3(bytes)
    }

    /// Finds the (input index, output index) of the first candidate present in both port lists.
    public static func searchDevice(outNames: [String], inNames: [String]) -> (inIndex: Int, outIndex: Int, candidate: String)? {
        func match(_ names: [String], _ wanted: String) -> Int? { names.firstIndex { $0 == wanted || $0.contains(wanted) } }
        for cand in portCandidates {
            if let o = match(outNames, cand), let i = match(inNames, cand) { return (i, o, cand) }
        }
        return nil
    }

    public static func shortModelName(_ name: String) -> String {
        name.replacingOccurrences(of: "Yamaha", with: "").replacingOccurrences(of: "MK2", with: "").trimmingCharacters(in: .whitespaces)
    }
}
