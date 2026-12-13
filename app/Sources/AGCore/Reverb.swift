import Foundation

/// Reverb coefficient path: engineering parameters → DSP words → payloads of the 0x1000 "write DSP words"
/// messages. Operation-by-operation port of reference/reverb.py (which is bit-exact against the original app).
public enum Reverb {
    // MARK: tables (reverb_tables.json)

    private static let T = AGResources.json("reverb_tables.json") as! [String: Any]
    private static func entry(_ name: String) -> [String: Any] { T[name] as! [String: Any] }
    private static func ints(_ name: String) -> [Int] { entry(name)["values"] as! [Int] }
    private static func ints2(_ name: String) -> [[Int]] { entry(name)["values"] as! [[Int]] }
    private static func f32Table(_ name: String) -> [Double] {
        (entry(name)["bits"] as! [String]).map { Double(Float(bitPattern: UInt32($0, radix: 16)!)) }
    }
    private static func uiTable(_ name: String) -> [Double] {
        (entry("ui_value_tables")[name] as! [NSNumber]).map { $0.doubleValue }
    }

    public static let TAN_48K = f32Table("prg_up_tTanFc48000")
    public static let TAN_25K = f32Table("prg_up_tTanFc25000")
    public static let POW_FIL = f32Table("prg_up_tPowFil")
    public static let WET2 = ints("prg_up_tWet2")
    public static let DLY200 = ints("prg_up_tDly200")
    public static let COMB_G30 = ints2("up_tRevCombG30")
    public static let HD4 = ints("up_tHd4")
    public static let COMB_DLY3 = ints2("up_tRevCombDly3")
    public static let APF_TBL3 = ints2("up_tRevApfTbl3")
    public static let APF_DENSITY6 = ints("up_t6ApfDensity")
    public static let FIX_PRM = ints2("up_tRevFixPrm")
    public static let REC_TC = ints("up_tRecTC")
    public static let REV_GAIN = ints2("up_tRevGain")
    public static let REV_DIF = ints("up_tRevDif")
    public static let REV_ER = ints2("up_tRevEr")
    public static let ROOM = ints("up_tRoom")
    public static let TYPE_ROW = ints("rev_type_to_fixprm_row")

    public static let REV_TIME_TABLE = uiTable("rev_time_s")
    public static let INITIAL_DELAY_TABLE = uiTable("initial_delay_ms")
    public static let HPF_TABLE = uiTable("hpf_hz")
    public static let LPF_TABLE = uiTable("lpf_hz")
    public static let REV_DELAY_TABLE = uiTable("rev_delay_ms")
    /// key → [min, max, step]
    public static let RANGES: [String: [Double]] = {
        var r = [String: [Double]]()
        for (k, v) in entry("ui_ranges") where !k.hasPrefix("_") { r[k] = (v as! [NSNumber]).map { $0.doubleValue } }
        return r
    }()

    // MARK: fixed configuration

    public static let SAMPLE_RATE = 48000
    public static let EFFECT_TYPE = 0
    public static let DS_BUF_FIRST = 0x0400
    public static let DS_BUF_LAST = 0x37FF
    public static let CMD_WRITE_WORDS: UInt16 = 0x1000

    /// Parameter slots in the order syncReverbParams reads them from the parameter DB.
    public static let SLOTS: [(id: Int, key: String)] = [
        (55, "rev_time"), (56, "diffusion"), (62, "initial_delay"), (57, "hpf"), (58, "lpf"),
        (59, "rev_delay"), (60, "density"), (61, "er_balance"), (63, "high_damp"), (64, "fb_level"),
    ]
    public static let PARAM_IDS: [Int] = SLOTS.map { $0.id }
    public static let KEYS: [String] = SLOTS.map { $0.key }
    static let OWN_GROUP: [Int: Int] = [0: 0, 1: 1, 3: 3, 4: 4, 9: 10]
    static let DIRTY_REMAP: [Int: Int] = [2: 1, 5: 1, 6: 1, 7: 1, 8: 0]
    public static let GROUP_ORDER = [0, 1, 3, 4, 10]

    // MARK: small numeric helpers

    @inline(__always) static func s16(_ x: Int) -> Int { let v = x & 0xFFFF; return v & 0x8000 != 0 ? v - 0x10000 : v }
    @inline(__always) static func u16(_ x: Int) -> Int { x & 0xFFFF }
    @inline(__always) static func u32(_ x: Int) -> Int { x & 0xFFFF_FFFF }

    /// Delay given in 0.1 ms units → samples (truncating fixed point).
    public static func calDly10(_ fs: Int, _ tenthMs: Int) -> Int {
        let k: Int
        if fs > 48000 { k = 0x5000 } else if fs > 44100 { k = 0x4CCC } else if fs > 32000 { k = 0x468F }
        else if fs > 25000 { k = 0x3333 } else if fs > 22050 { k = 0x2800 } else if fs > 11025 { k = 0x2347 }
        else { k = 0x11A3 }
        return u32(k &* tenthMs) >> 12
    }

    /// Delay given in 0.01 ms units → samples (truncating fixed point).
    public static func calDly100(_ fs: Int, _ hundredthMs: Int) -> Int {
        let k: Int
        if fs > 48000 { k = 0x8000 } else if fs > 44100 { k = 0x7AE1 } else if fs > 32000 { k = 0x70E5 }
        else if fs > 25000 { k = 0x51EB } else if fs > 22050 { k = 0x4000 } else if fs > 11025 { k = 0x3872 }
        else { k = 0x1C39 }
        return u32(k &* hundredthMs) >> 16
    }

    /// Feedback level: (fb - 64) * scale as a 16-bit word.
    public static func calFb(_ scale: Int, _ fb: Int) -> Int { u16((fb - 64) &* scale) }

    // MARK: parameter conditioning

    static func clampStep(_ x: Double, _ lo: Double, _ hi: Double, _ step: Double) -> Double {
        if !(x >= lo && hi >= x) { return lo > x ? lo : hi }
        let xs = x * 100.0
        var xi = Int(xs + (xs < 0 ? -0.5 : 0.5))
        let si = Int(step * 100.0 + 0.5)
        var rem = abs(xi) % si
        if xi < 0 { rem = -rem }
        if rem == 0 { return x }
        xi = xi - rem + (rem >= si / 2 ? si : 0)
        return Double(xi) / 100.0
    }

    /// Index of the nearest table entry; ties go to the larger entry; out of range clamps.
    static func nearestIndex(_ x: Double, _ table: [Double]) -> Int {
        let n = table.count
        if table[0] >= x { return 0 }
        for i in 1..<n where table[i] >= x {
            if table[i] == x { return i }
            return (table[i] - x) <= (x - table[i - 1]) ? i : i - 1
        }
        return n - 1
    }

    /// Index-level parameter set used by the DSP calculation.
    public struct Params: Equatable {
        public var revTimeIdx = 0, initialDelayIdx = 0, hpfIdx = 0, lpfIdx = 0, revDelayIdx = 0
        public var diffusion = 0, density = 0, erBalance = 0, highDamp = 0, fbLevel = 0
        public init() {}
    }

    /// Engineering values (as in the preset CSVs) → {param id: stored int (value × 1000)}.
    public static func dbFromEngineering(revTime: Double, diffusion: Double, hpf: Double, lpf: Double, revDelay: Double,
                                         density: Double, erBalance: Double, initialDelay: Double, highDamp: Double,
                                         fbLevel: Double) -> [Int: Int32] {
        let v: [String: Double] = ["rev_time": revTime, "diffusion": diffusion, "hpf": hpf, "lpf": lpf,
                                   "rev_delay": revDelay, "density": density, "er_balance": erBalance,
                                   "initial_delay": initialDelay, "high_damp": highDamp, "fb_level": fbLevel]
        var db = [Int: Int32]()
        for (pid, key) in SLOTS { db[pid] = Int32((v[key]! * 1000).rounded(.toNearestOrEven)) }
        return db
    }

    /// `raw`: the 10 stored values in SLOTS order.
    public static func conditionParams(_ raw: [Int32]) -> Params {
        precondition(raw.count == 10)
        var val = [String: Double]()
        for (k, i) in zip(KEYS, raw) { val[k] = Double(i) * 0.001 }
        var p = Params()
        p.revTimeIdx = nearestIndex(val["rev_time"]!, REV_TIME_TABLE)
        p.initialDelayIdx = nearestIndex(val["initial_delay"]!, INITIAL_DELAY_TABLE)
        p.hpfIdx = nearestIndex(val["hpf"]!, HPF_TABLE)
        p.lpfIdx = 34 + nearestIndex(val["lpf"]!, LPF_TABLE)
        p.revDelayIdx = nearestIndex(val["rev_delay"]!, REV_DELAY_TABLE)
        func ranged(_ key: String) -> Int {
            let r = RANGES[key]!
            return Int(clampStep(val[key]!, r[0], r[1], r[2]))      // truncation toward zero
        }
        p.diffusion = ranged("diffusion")
        p.density = ranged("density")
        p.erBalance = ranged("er_balance")
        p.highDamp = ranged("high_damp")
        p.fbLevel = ranged("fb_level")
        return p
    }

    /// `db`: {param id: stored int}; must contain every id in PARAM_IDS.
    public static func conditionParams(_ db: [Int: Int32]) -> Params {
        conditionParams(PARAM_IDS.map { db[$0]! })
    }

    // MARK: first-order IIR (HPF / LPF / comb damping filter), Q14 coefficients

    public enum FilterKind { case lpf, hpf }

    /// Returns (b0, b1, a1) as unsigned 16-bit words (Q14, two's complement). All arithmetic is single precision.
    public static func iirFirstOrder(fs: Int, kind: FilterKind, freqIdx: Int, gainIdx: Int = 0x40) -> (b0: Int, b1: Int, a1: Int) {
        let k: Double
        if fs == 48000 { k = TAN_48K[freqIdx] } else if fs == 24000 { k = TAN_25K[freqIdx] }
        else { preconditionFailure("only fs 48000 / 24000 occur in this application") }
        let g = POW_FIL[gainIdx - 40]
        let one = 1.0
        let inv = f32(one / f32(k + one))
        let oneMinus = f32(one - k)
        let b0: Double, b1: Double
        switch kind {
        case .lpf:
            b0 = f32(f32(k * g) * inv)
            b1 = b0
        case .hpf:
            b0 = f32(g * inv)
            b1 = -b0
        }
        let a1 = f32(oneMinus * inv)

        let scale = 16384.0
        let p0 = f32(scale * b0)
        let p1 = f32(scale * b1)
        let p2 = f32(scale * a1)
        func half(_ x: Double) -> Double { x < 0.0 ? -0.5 : 0.5 }
        var r0 = f32(half(b0) + p0)
        var r1 = f32(half(b1) + p1)
        let r2 = f32(half(a1) + p2)
        let e0 = f32(Double(s16(Int(r0))) - p0)
        let e1 = f32(Double(s16(Int(r1))) - p1)
        let s = f32(e0 + e1)
        if s < -0.5 {
            if e1 >= e0 { r0 = f32(r0 + 1.0) } else { r1 = f32(r1 + 1.0) }
        } else if s > 0.5 {
            if e0 > e1 { r0 = f32(r0 - 1.0) } else { r1 = f32(r1 - 1.0) }
        }
        return (u16(Int(r0)), u16(Int(r1)), u16(Int(r2)))
    }

    // MARK: delay-memory address helpers

    @inline(__always) static func evenUp(_ n: Int) -> Int { n + (n & 1) }

    /// Offset of a tap inside one section of the interleaved (2× down-sampled) delay memory.
    static func dsOffset(_ delay: Int, _ length: Int) -> Int {
        precondition(length & 1 == 0 && delay < length, "getOfstInDsDelayBuf precondition")
        let half = length >> 1
        return delay >= half ? 2 * (delay - half) : 2 * delay + 1
    }

    // MARK: the coefficient calculation

    /// Every computed word group (all values are unsigned 16-bit words unless noted).
    public struct Coefs: Equatable {
        public var hpf = [Int](), lpf = [Int]()
        public var fb = 0
        public var comb = [[Int]]()            // 4 × [out level, g*b0, g*b0, a1]
        public var apf = [[Int]]()             // 6 × 4
        public var erLevel = [Int](), revLevel = [Int]()
        public var apfAddr = [[Int]](), combAddr = [[Int]](), predelayAddr = [Int]()
        // internals (not transmitted)
        public var apfDelay = [Int](), combDelay = [[Int]](), taps = [Int]()
        public init() {}
    }

    public static func compute(_ p: Params, fs: Int = SAMPLE_RATE, effectType: Int = EFFECT_TYPE) -> Coefs {
        let row = FIX_PRM[TYPE_ROW[effectType]]
        let erRow = row[0], combRow = row[1], apfRow = row[3]
        var c = Coefs()

        // input filters (run at 48 kHz)
        let h = iirFirstOrder(fs: fs, kind: .hpf, freqIdx: p.hpfIdx)
        c.hpf = [h.b0, h.b1, h.a1]
        let l = iirFirstOrder(fs: fs, kind: .lpf, freqIdx: p.lpfIdx)
        c.lpf = [l.b0, l.b1, l.a1]

        // feedback level
        c.fb = calFb(500, p.fbLevel)

        // comb gains: reverb time + high damp (damping filter designed for fs/2)
        let damp = iirFirstOrder(fs: fs >> 1, kind: .lpf, freqIdx: HD4[p.highDamp])
        var tc = REC_TC[u16(p.revTimeIdx + 3)] - 56
        tc = ((tc + 128) & 0xFF) - 128
        for i in 0..<4 {
            let code = COMB_G30[combRow][i]
            if code == 0 {
                let lvl = REV_GAIN[0][1]
                c.comb.append([lvl < 0x8000 ? u16(s16(lvl) >> 1) : u16(u32(s16(lvl)) >> 1), 0, 0, 0])
                continue
            }
            var idx = min(code + tc, 255)
            if idx < 0 { idx = 0 }
            let g = REV_GAIN[idx][0], lvl = REV_GAIN[idx][1]
            let gain = u16(Int(f32(f32(Double(g) * Double(s16(damp.b0))) * f32(pow(2.0, -15)))))
            c.comb.append([u16(u32(s16(lvl)) >> 1), gain, gain, damp.a1])
        }

        // all-pass coefficients (density selects which of the 6 are active)
        let mask = APF_DENSITY6[p.density]
        let apfTbl = APF_TBL3[apfRow]
        var apfDelay = [Int]()
        for i in 0..<6 {
            var src = i
            if p.diffusion == 0 && (i & 0xFFFE) == 4 { src = i - 2 }
            apfDelay.append((calDly100(fs, apfTbl[2 * src]) + 1) >> 1)
            if (mask >> i) & 1 != 0 {
                let raw = apfTbl[2 * i + 1]
                let g = s16(raw + (raw >> 15)) >> 1
                c.apf.append([u16(-g), u16(0x4000 - g), u16(0x4000 + g), u16(g)])
            } else {
                c.apf.append([0x4000, 0, 0, 0])
            }
        }

        // comb delays
        let dif = calDly100(fs, REV_DIF[p.diffusion])
        let combTbl = COMB_DLY3[combRow]
        var combDelay = [[Int]]()                       // per comb: [tapA, tapB, loop]
        for i in 0..<4 {
            let loop = calDly100(fs, combTbl[2 * i + 1])
            let base = calDly100(fs, combTbl[2 * i])
            var spread = base - dif
            if spread <= 0 { spread = 1 }
            let tapA: Int, tapB: Int
            if i & 1 != 0 { tapA = spread; tapB = base } else { tapA = base; tapB = spread }
            combDelay.append([tapA >> 1, tapB >> 1, loop >> 1])
        }

        // early reflection / wet balance
        let initD = calDly10(fs, DLY200[p.initialDelayIdx])
        let erTbl = REV_ER[erRow]
        let t0 = calDly100(fs, erTbl[1]) * ROOM[6] / 10            // operands non-negative: floor == trunc
        let inRange = [t0 + 1 + initD, t0 + 1 + dif + initD].allSatisfy { 0 < $0 && $0 < 0x8000 }
        let erGain = inRange ? (u32(erTbl[6]) >> 1) & 0xFFFF : 0
        let er = p.erBalance
        let wetEr = f32(Double(WET2[128 - er]) * f32(pow(2.0, -15)))
        let v = Int(f32(Double(s16(erGain)) * wetEr))
        let erLevel = u16(u32(s16(2 * v)) >> 1)
        let revLevel = u16(WET2[er] >> 1)
        c.erLevel = [erLevel, erLevel]
        c.revLevel = [Int](repeating: revLevel, count: 8)

        // pre-delay taps (half-rate samples)
        let tapInit = initD >> 1
        let tapDif = (initD + dif) >> 1
        let tapRev = (initD + calDly10(fs, DLY200[p.revDelayIdx])) >> 1

        // delay memory layout
        var cur = DS_BUF_FIRST
        for i in 0..<6 {
            let length = evenUp(apfDelay[i] + 1)
            c.apfAddr.append([cur + dsOffset(apfDelay[i], length), cur + 1, cur + length - 1, cur])
            cur += length
        }
        cur += 4
        for i in 0..<4 {
            let tapA = combDelay[i][0], tapB = combDelay[i][1], loop = combDelay[i][2]
            let length = evenUp(max(tapA, tapB, loop) + 1)
            c.combAddr.append([cur + dsOffset(loop, length),
                               cur + 1 + dsOffset(tapA, length),
                               cur + 1 + dsOffset(tapB, length),
                               cur + 1,
                               cur + length - 1,
                               cur])
            cur += length
        }
        let length = evenUp(max(tapInit, tapDif, tapRev) + 1)
        var aInit = cur + dsOffset(tapInit, length)
        var aDif = cur + dsOffset(tapDif, length)
        var aRev = cur + dsOffset(tapRev, length)
        var aEnd = cur + length - 1
        precondition(DS_BUF_LAST & 1 != 0, "delay memory must end on an odd address")
        if aInit > DS_BUF_LAST { aInit = DS_BUF_LAST - 1 }
        if aDif > DS_BUF_LAST { aDif = DS_BUF_LAST - 1 }
        if aRev > DS_BUF_LAST { aRev = DS_BUF_LAST - 1 }
        if aEnd > DS_BUF_LAST { aEnd = DS_BUF_LAST }
        c.predelayAddr = [aRev, aInit, aDif, aEnd, cur + 1, cur]
        c.apfDelay = apfDelay
        c.combDelay = combDelay
        c.taps = [tapInit, tapDif, tapRev]
        return c
    }

    // MARK: message building

    /// List of (dsp address, words) for one message group (0, 1, 3, 4 or 10).
    public static func groupChunks(_ c: Coefs, _ group: Int) -> [(addr: Int, words: [Int])] {
        switch group {
        case 0:
            return [(0x279, c.comb[0] + c.comb[1]), (0x281, c.comb[2] + c.comb[3])]
        case 1:
            let a = c.apf, ad = c.apfAddr, cd = c.combAddr
            return [(0x257, c.erLevel + a[0] + a[1]),
                    (0x261, a[2] + a[3]),
                    (0x269, a[4] + a[5]),
                    (0x271, c.revLevel),
                    (0x216, ad[0] + ad[1]),
                    (0x21E, ad[2] + ad[3]),
                    (0x226, ad[4] + ad[5]),
                    (0x22E, cd[0]),
                    (0x234, cd[1]),
                    (0x23A, cd[2]),
                    (0x240, cd[3]),
                    (0x210, c.predelayAddr)]
        case 3: return [(0x246, c.hpf)]
        case 4: return [(0x249, c.lpf)]
        case 10: return [(0x256, [c.fb])]
        default: preconditionFailure("unknown reverb group \(group)")
        }
    }

    /// Payload of the single message carrying one group: records <u16 LE address> <u16 LE count-1> <u16 LE words>.
    public static func groupPayload(_ c: Coefs, _ group: Int) -> [UInt8] {
        var out = [UInt8]()
        func put(_ w: Int) { out.append(UInt8(w & 0xFF)); out.append(UInt8((w >> 8) & 0xFF)) }
        for (addr, words) in groupChunks(c, group) {
            put(addr); put(words.count - 1)
            for w in words { put(w & 0xFFFF) }
        }
        return out
    }

    /// Which groups syncReverbParams sends, in order, for a set of dirty parameter ids.
    public static func groupsToSend(dirtyIDs: Set<Int> = [], force: Bool = false) -> [Int] {
        var flags = [Bool](repeating: false, count: 10)
        var anyDirty = false
        for (slot, pid) in PARAM_IDS.enumerated() where dirtyIDs.contains(pid) {
            anyDirty = true
            flags[OWN_GROUP[slot] != nil ? slot : DIRTY_REMAP[slot]!] = true
        }
        if !(force || anyDirty) { return [] }
        return (0..<10).compactMap { s in
            guard let g = OWN_GROUP[s], force || flags[s] else { return nil }
            return g
        }
    }

    /// Full behaviour of syncReverbParams up to the unpacked payloads, in transmission order.
    public static func syncMessages(db: [Int: Int32], dirtyIDs: Set<Int> = [], force: Bool = false) -> [RascalMessage] {
        let groups = groupsToSend(dirtyIDs: dirtyIDs, force: force)
        if groups.isEmpty { return [] }
        let c = compute(conditionParams(db))
        return groups.map { RascalMessage(cmd: CMD_WRITE_WORDS, payload: groupPayload(c, $0)) }
    }

    public static func allGroupPayloads(db: [Int: Int32]) -> [Int: [UInt8]] {
        let c = compute(conditionParams(db))
        var r = [Int: [UInt8]]()
        for g in GROUP_ORDER { r[g] = groupPayload(c, g) }
        return r
    }

    /// {dsp address: word} for everything the reverb path writes (0x210..0x288).
    public static func dspMemoryImage(_ c: Coefs) -> [Int: Int] {
        var mem = [Int: Int]()
        for g in GROUP_ORDER {
            for (addr, words) in groupChunks(c, g) {
                for (i, w) in words.enumerated() { mem[addr + i] = w & 0xFFFF }
            }
        }
        return mem
    }
}
