import Foundation

/// Compressor coefficients, pan / level words, effect switches and foot-switch message, as computed on the host.
/// Operation-by-operation port of reference/comp_levels.py. Payloads are the unpacked bytes handed to the SysEx layer.
public enum CompLevels {
    public static let CMD_DSP: UInt16 = 0x1000
    public static let CMD_SWITCH: UInt16 = 0x1030
    public static let CMD_FOOTSW: UInt16 = 0x1050
    public static let DIRTY_SYNC: UInt32 = 9       // dirty bits tested / cleared by the sync functions
    public static let DIRTY_FOOTSW: UInt32 = 8
    public static let DBL_MAX: Double = Double.greatestFiniteMagnitude

    // ------------------------------------------------------------------------------------ tables
    static let tables: [String: Any] = (AGResources.json("comp_levels_tables.json") as? [String: Any]) ?? [:]
    /// 127 float32 values, index = pan + 63.
    public static let panLeftTable: [Double] = ((tables["pan_left"] as? [NSNumber]) ?? []).map { f32($0.doubleValue) }
    /// [ratio index 0...14][threshold + 60] -> [min dB, max dB] (float32).
    public static let gainRange: [[[Double]]] =
        ((tables["gain_range"] as? [[[NSNumber]]]) ?? []).map { $0.map { $0.map { f32($0.doubleValue) } } }

    public static let ratioTable: [Double] =
        [1.0, 1.1, 1.3, 1.5, 1.7, 2.0, 2.5, 3.0, 3.5, 4.0, 5.0, 6.0, 8.0, 10.0, 20.0, DBL_MAX]
    public static let releaseTable: [Double] = [
        0.241, 5, 11, 16, 21, 27, 32, 37, 43, 48, 53, 59, 64, 69, 75, 80, 85, 91, 96, 101, 107, 112, 117, 123,
        128, 133, 139, 144, 149, 155, 160, 165, 171, 176, 187, 197, 208, 219, 229, 240, 251, 261, 272, 283, 293,
        304, 315, 325, 336, 347, 368, 389, 411, 432, 453, 475, 496, 517, 539, 560, 581, 603, 624, 645, 667, 688,
        730, 773, 816, 858, 901, 944, 986, 1030, 1070, 1110, 1160, 1200, 1240, 1290, 1330, 1370, 1460, 1540,
        1630, 1710, 1800, 1880, 1970, 2050, 2140, 2220, 2310, 2390, 2480, 2570, 2650, 2740, 2910, 3080, 3250,
        3420, 3590, 3760, 3930, 4100, 4270, 4440, 4610, 4780, 4950, 5120, 5300, 5470, 5810, 6150, 6490, 6830,
        7170, 7510, 7850, 8200, 8540, 8880, 9220, 9560, 9900, 10200, 10600, 10900, 11600, 12300, 13000, 13700,
        14300, 15000, 15800]
    /// 824 dB values.
    public static let levelTable: [Double] = {
        var out: [Double] = [-DBL_MAX / 100.0]
        for (start, count, step) in [(-13800, 14, 300), (-9600, 18, 100), (-7800, 190, 20), (-4000, 200, 10),
                                     (-2000, 401, 5)] {
            for i in 0..<count { out.append(Double(start + i * step) / 100.0) }
        }
        return out
    }()
    public static let uiRatios: [Int] =
        [1100, 1300, 1500, 1700, 2000, 2500, 3000, 3500, 4000, 5000, 6000, 8000, 10000, 20000, 999999]

    public static let compBaseAddr: [Int] = [45, 60]
    public static let compFirstID: [Int] = [6, 33]
    public enum ItemKind { case pan, level, level2 }
    /// (parameter id, kind, DSP address) in transmit order.
    public static let panLevelItems: [(pid: Int, kind: ItemKind, address: Int)] = [
        (2, .pan, 654), (29, .pan, 657), (78, .level, 656), (1, .level, 521),
        (79, .level, 659), (28, .level, 522), (65, .level, 660), (80, .level2, 652)]
    public static let switchIDs: [Int] = [76, 77, 75, 66]      // index 0...3 of cmd 0x1030
    public static let footSwID = 81

    // ------------------------------------------------------------------------------------ small numeric helpers
    /// Double (integral) -> Int without trapping: saturates, NaN gives 0. Exact wherever the reference is defined
    /// and fits 64 bits.
    @inline(__always) static func toInt(_ d: Double) -> Int {
        if d != d { return 0 }
        if d >= 9.223372036854775e18 { return Int.max }
        if d <= -9.223372036854775e18 { return Int.min }
        return Int(d)
    }

    /// Truncate toward zero, result stays a Double.
    /// (Never -0.0: the reference goes through an integer.)
    @inline(__always) public static func fix(_ x: Double) -> Double {
        let t = x.rounded(.towardZero)
        return t == 0 ? 0.0 : t
    }

    /// libm pow(). Kept opaque to the optimizer, which otherwise rewrites pow(10.0, x) into __exp10(x);
    /// that differs from pow (what the reference uses) in the last bit for some x.
    @inline(never) @_optimize(none) static func libmPow(_ base: Double, _ e: Double) -> Double { pow(base, e) }

    /// Integer nearest to x, halves away from zero (trunc(x +/- 0.5)).
    public static func rndAway(_ x: Double) -> Int {
        x < 0 ? toInt((x - 0.5).rounded(.towardZero)) : toInt((x + 0.5).rounded(.towardZero))
    }

    public static func roundEven(_ x: Double) -> Double {
        let t = fix(x)
        let f = x - t
        if -0.5 < f && f < 0.5 { return t }
        if f == 0.5 || f == -0.5 {
            return fmod(t, 2.0) == 0 ? t : fix(t + f + f)
        }
        return fix(t + f + f)
    }

    public static func q15(_ x: Double) -> Int {
        let v = (x * 32768.0 + 0.5).rounded(.down)
        if v >= 32768 { return 0x7FFF }
        if v < -32768 { return 0x8000 }
        return toInt(v) & 0xFFFF
    }

    /// Returns the low 16 bits; an out-of-range value yields 0 (the original returns 0x80000000).
    public static func q15e(_ x: Double) -> Int {
        let v = (x * 32768.0 + 0.5).rounded(.down)
        if v == 0 { return 0 }
        if v == 32768 { return 0x7FFF }
        if v < -32768 || v > 32768 { return 0 }
        return toInt(v) & 0xFFFF
    }

    public static func q27(_ x: Double) -> Int {
        let v = (x * 134217728.0 + 0.5).rounded(.down)
        if v >= 134217728 { return 0x7FFFFFF }
        if v < -134217728 { return 0x8000000 }
        return toInt(v) & 0xFFFF_FFFF
    }

    /// Nearest table entry (ties to the larger one).
    public static func searchValue(_ x: Double, _ table: [Double]) -> (value: Double, index: Int) {
        let n = table.count
        var i = 0
        while i < n && table[i] < x { i += 1 }
        if i == n { return (table[n - 1], n - 1) }
        if table[i] == x { return (x, i) }
        if i == 0 { return (table[0], 0) }
        let lo = table[i - 1], hi = table[i]
        return (x - lo) < (hi - x) ? (lo, i - 1) : (hi, i)
    }

    /// Little-endian bytes of the low 16 bits of each word.
    public static func words(_ ws: [Int]) -> [UInt8] {
        var out: [UInt8] = []
        out.reserveCapacity(ws.count * 2)
        for w in ws { out.append(UInt8(w & 0xFF)); out.append(UInt8((w >> 8) & 0xFF)) }
        return out
    }

    public static func dspRecord(_ addr: Int, _ ws: [Int]) -> [UInt8] {
        words([addr, ws.count - 1]) + words(ws)
    }

    // ------------------------------------------------------------------------------------ compressor
    /// 0 ok, 1 not an integer, 2 out of range.
    @inline(__always) static func isNum(_ x: Double, _ lo: Double, _ hi: Double, _ integer: Bool) -> Int {
        if !(lo <= x && x <= hi) { return 2 }
        return integer && x.rounded(.down) != x ? 1 : 0
    }

    /// Returns (error code, 11 words or nil). Mirrors DRC_CoefMaker's check order.
    public static func drcCoefMaker(shift: Double, thr: Double, ratioInv: Double, gain gainIn: Double, attack: Double,
                                    hold: Double, release releaseIn: Double) -> (error: Int, words: [UInt16]?) {
        var e = isNum(shift, 0.0, 14.0, true)
        if e != 0 { return (e == 1 ? 0x67 : 0x6C, nil) }
        e = isNum(thr, -90.0, 0.0, true)
        if e != 0 { return (e == 1 ? 0x71 : 0x78, nil) }
        if isNum(ratioInv, 0.0, 1.0, false) != 0 { return (0x7A, nil) }
        let ri = fix(ratioInv * 10000.0) / 10000.0
        let c2 = q15(0.5 * ri)
        if isNum(gainIn, -74.7, 18.0, false) != 0 { return (0x7B, nil) }
        var gain = fix(gainIn * 100.0) / 100.0
        let knee = shift * 6.02
        let oneMinus = 1.0 - ri
        let slopeThr = (ri + -1.0) * thr
        let aDB = fix(knee * oneMinus + slopeThr)
        let c0 = q15e(libmPow(10.0, aDB / -20.0))
        if ri != 1.0 && aDB / (ri + -1.0) < -96.0 { return (0x79, nil) }
        if ri == 1.0 && gain != 0.0 { gain = 0.0 }
        let bDB = fix(oneMinus * knee + (slopeThr - gain))
        let c1 = q15e(libmPow(10.0, bDB / -20.0))
        if c0 < 0x8000 && c0 >= 0x1001 {
            if c1 <= 5 { return (0x77, nil) }
        } else {
            if c1 < 6 || c0 - c1 > 0x1000 { return (0x77, nil) }
        }
        if isNum(releaseIn, 0.241, 15800.0, false) != 0 { return (0x7E, nil) }
        let release = fix(releaseIn * 1000.0) / 1000.0
        let x = release == 0.241 ? 65535.0 : 15.812174479166666 / (release * 0.001)
        let c3 = toInt(roundEven(x)) & 0xFFFF
        e = isNum(hold, 0.0, 5460.0, true)
        if e != 0 { return (e == 1 ? 0x75 : 0x7D, nil) }
        let c4 = toInt(roundEven(hold * 1000.0 / 167.0)) & 0xFFFF
        e = isNum(attack, 0.0, 100.0, true)
        if e != 0 { return (e == 1 ? 0x74 : 0x7C, nil) }
        let att: [Int]
        if attack == 0 {
            att = [0x4000, 0, 0, 0, 0, 0]
        } else {
            let twoPi = 6.28318530717958
            let fc = fix(1.0 / (attack / 1000.0 * twoPi))
            let t = tan(fc * twoPi * 2.0833333333333333e-05 * 0.5)
            let den = t + 1.0
            let a = q27(t / den * 0.5)
            let b = q27((1.0 - t) / den * 0.5)
            att = [a >> 12, a & 0xFFF, a >> 12, a & 0xFFF, b >> 12, b & 0xFFF]
        }
        return (0, ([c0, c1, c2, c3, c4] + att).map { UInt16($0 & 0xFFFF) })
    }

    static func snapStep(_ x: Double, _ lo: Double, _ hi: Double, _ step: Double) -> Double {
        if x < lo { return lo }
        if x > hi { return hi }
        if x != x { return x }                       // NaN: the reference raises
        let a = rndAway(x * 100.0)
        let b = rndAway(step * 100.0)
        if b == 0 { return x }                       // the reference raises
        if fmod(Double(a), Double(b)) == 0 { return x }
        var m = abs(a)
        let r = m % b
        m = m - r + (r >= b / 2 ? b : 0)
        return Double(a >= 0 ? m : -m) / 100.0
    }

    /// DB integers -> (thr, ratio, gain, attack, release) as handed to drcCoefMaker.
    public static func normaliseComp(thr vThr: Int, ratio vRatio: Int, gain vGain: Int, attack vAttack: Int,
                                     release vRelease: Int)
        -> (thr: Int, ratio: Double, gain: Double, attack: Int, release: Double) {
        var thr = rndAway(Double(vThr) * 0.001)
        var ratio = Double(vRatio) * 0.001
        if ratio > 20.0 { ratio = DBL_MAX }
        var gain = Double(vGain) * 0.001
        var attack = rndAway(Double(vAttack) * 0.001) & 0xFFFF_FFFF      // stored as uint32
        var release = Double(vRelease) * 0.001
        thr = toInt(snapStep(Double(thr), -90.0, 0.0, 1.0))
        gain = snapStep(gain, -74.7, 18.0, 0.1)
        attack = toInt(snapStep(Double(attack), 0.0, 100.0, 1.0))
        ratio = searchValue(ratio, ratioTable).value
        release = searchValue(release, releaseTable).value
        if gain != 0.0 && ratio == 1.0 { gain = 0.0 }
        attack = min(attack, 100)
        release = min(release, 15800.0)
        return (thr, ratio, gain, attack, release)
    }

    /// DB integers of one channel -> (error code, 11 words or nil).
    public static func compCoefficients(thr: Int, ratio: Int, gain: Int, attack: Int, release: Int)
        -> (error: Int, words: [UInt16]?) {
        let n = normaliseComp(thr: thr, ratio: ratio, gain: gain, attack: attack, release: release)
        return drcCoefMaker(shift: 0, thr: Double(n.thr), ratioInv: 1.0 / n.ratio, gain: n.gain,
                            attack: Double(n.attack), hold: 1, release: n.release)
    }

    // ------------------------------------------------------------------------------------ pan / level / switch words
    public static func gainDSP(_ x: Double) -> Int {
        let v = (x * 16384.0).rounded(.towardZero)
        return v >= 0 && v <= 32767 ? Int(v) : 0xFFFF
    }

    public static func panLeft(_ p: Int) -> Double {
        -63 <= p && p <= 63 ? panLeftTable[p + 63] : -1.0
    }

    public static func panWords(_ v: Int) -> [Int] {
        let p = max(-63, min(63, rndAway(Double(v) * 0.001)))
        return [gainDSP(panLeft(p)), gainDSP(panLeft(-p))]
    }

    public static func dbToLin(_ db: Double) -> Double {
        db > 0.0 ? -1.0 : libmPow(10.0, db / 20.0)
    }

    public static func levelDSP(_ lin: Double) -> Int {
        if lin > 1.0 || lin < 0.0 { return 0xFFFF }
        return toInt((lin * 16384.0).rounded(.towardZero)) & 0xFFFF
    }

    public static func levelWord(_ v: Int) -> Int {
        levelDSP(dbToLin(searchValue(Double(v) * 0.001, levelTable).value))
    }

    public static func switchDSP(_ on: Bool) -> Int { on ? 0x4000 : 0 }

    // ------------------------------------------------------------------------------------ sync functions
    /// `send` returns true when the device acknowledged. Returns the original's bool.
    public static func syncCompParams(db: ParamDB, force: Bool, send: (RascalMessage) -> Bool) -> Bool {
        var result = force
        for ch in 0..<2 {
            let ids = (0..<5).map { compFirstID[ch] + $0 }
            let d = ids.map { db.isDirty($0, DIRTY_SYNC) }
            let v = ids.map { Int(db.take($0, DIRTY_SYNC)) }
            if !(d.contains(true) || force) { continue }
            let (err, cw) = compCoefficients(thr: v[0], ratio: v[1], gain: v[2], attack: v[3], release: v[4])
            guard err == 0, let c = cw?.map({ Int($0) }) else { return true }
            let base = compBaseAddr[ch]
            let parts: [(Bool, Int, [Int])] = [
                (d[0] || d[1] || d[2] || force, base, Array(c[0..<3])),
                (d[3] || force, base + 5, Array(c[5..<11])),
                (d[4] || force, base + 3, Array(c[3..<4]))]
            for (wanted, addr, ws) in parts {
                if wanted && !send(RascalMessage(cmd: CMD_DSP, payload: dspRecord(addr, ws))) { return false }
            }
            result = true
        }
        return result
    }

    public static func syncPanLevels(db: ParamDB, force: Bool, send: (RascalMessage) -> Bool) -> Bool {
        let d = panLevelItems.map { db.isDirty($0.pid, DIRTY_SYNC) }
        let v = panLevelItems.map { Int(db.take($0.pid, DIRTY_SYNC)) }
        if !(force || d.contains(true)) { return false }
        for (k, item) in panLevelItems.enumerated() {
            if !(force || d[k]) { continue }
            let ws: [Int]
            switch item.kind {
            case .pan: ws = panWords(v[k])
            case .level: ws = [levelWord(v[k])]
            case .level2: let g = levelWord(v[k]); ws = [g, g]
            }
            if !send(RascalMessage(cmd: CMD_DSP, payload: dspRecord(item.address, ws))) { return false }
        }
        return true
    }

    /// Holds the COMP/EQ switch notify-mask counter (SyncThread+0x9E0).
    public final class SwitchState {
        public var notifyMask: Int = 0
        public init() {}
    }

    public static func syncSwitchStates(db: ParamDB, force: Bool, send: (RascalMessage) -> Bool,
                                        state: SwitchState? = nil) -> Bool {
        var d = [Bool](repeating: false, count: 4)
        var v = [Int32](repeating: 0, count: 4)
        for k in 0..<2 {
            d[k] = db.isDirty(switchIDs[k], DIRTY_SYNC)
            v[k] = db.take(switchIDs[k], DIRTY_SYNC)
        }
        let compEQ = switchIDs[2]
        if force || db.isDirty(compEQ, DIRTY_SYNC) {
            if !force, let state = state { state.notifyMask = 5 }
            d[2] = db.isDirty(compEQ, DIRTY_SYNC)
            v[2] = db.take(compEQ, DIRTY_SYNC)
        }
        d[3] = db.isDirty(switchIDs[3], DIRTY_SYNC)
        v[3] = db.take(switchIDs[3], DIRTY_SYNC)
        if !(force || d.contains(true)) { return false }
        for k in 0..<4 where force || d[k] {
            if !send(RascalMessage(cmd: CMD_SWITCH, payload: [UInt8(k), v[k] != 0 ? 1 : 0])) { return false }
        }
        return true
    }

    /// model: "AG01", "AG03" or "AG06" (AG03 / AG06 have no foot-switch function: nothing is read or sent).
    public static func syncFootSwFunc(db: ParamDB, force: Bool, send: (RascalMessage) -> Bool, model: String) -> Bool {
        if model == "AG03" || model == "AG06" { return false }
        let dirty = db.isDirty(footSwID, DIRTY_FOOTSW)
        let value = db.take(footSwID, DIRTY_FOOTSW)
        if !(dirty || force) { return false }
        let b = UInt8(toInt((Double(value) / 1000.0).rounded(.towardZero)) & 0xFF)
        return send(RascalMessage(cmd: CMD_FOOTSW, payload: [0x10, b]))
    }

    // ------------------------------------------------------------------------------------ UI-side interlock
    /// Python-style list index: negative values count from the end; nil where the reference raises.
    @inline(__always) static func pyIndex(_ i: Int, _ n: Int) -> Int? {
        let j = i < 0 ? i + n : i
        return j >= 0 && j < n ? j : nil
    }

    /// Allowed make-up gain (milli-dB) for a ratio index 0...14 and threshold index (threshold + 60) 0...60.
    /// nil where the reference raises (index outside the table).
    public static func gainLimitsMdb(ratioIdx: Int, thrIdx: Int) -> (lo: Int, hi: Int)? {
        guard let r = pyIndex(ratioIdx, gainRange.count), let t = pyIndex(thrIdx, gainRange[r].count) else { return nil }
        let lo = gainRange[r][t][0], hi = gainRange[r][t][1]
        return (max(0, toInt(f32(lo * 1000.0).rounded(.up))), toInt(f32(hi * 1000.0).rounded(.down)))
    }

    static func fits(_ ratioIdx: Int, _ thrIdx: Int, _ gainMdb: Int) -> Bool? {
        guard let (lo, hi) = gainLimitsMdb(ratioIdx: ratioIdx, thrIdx: thrIdx) else { return nil }
        return lo <= gainMdb && gainMdb <= hi
    }

    public static let statusNoFit: UInt32 = 0x8000_0000
    public typealias Normalized = (status: UInt32, changed: Bool, value: Int?)

    /// -> (status, changed, new stored threshold or nil). status 0 ok, 0x80000000 no threshold fits
    /// (also returned where the reference raises on an out-of-table index).
    public static func normalizeCompThreshold(ratioIdx: Int, gainMdb: Int, thrDB: Int) -> Normalized {
        if !(-60 <= thrDB && thrDB <= 0) { return (0, false, nil) }
        var t = thrDB
        while t >= -60 {
            guard let ok = fits(ratioIdx, t + 60, gainMdb) else { return (statusNoFit, false, nil) }
            if ok { return t == thrDB ? (0, false, nil) : (0, true, t * 1000) }
            t -= 1
        }
        return (statusNoFit, false, nil)
    }

    public static func normalizeCompRatio(thrIdx: Int, gainMdb: Int, ratioIdx: Int) -> Normalized {
        if ratioIdx > 14 { return (statusNoFit, false, nil) }
        var r = ratioIdx
        while r < 15 {
            guard let ok = fits(r, thrIdx, gainMdb) else { return (statusNoFit, false, nil) }
            if ok {
                if r == ratioIdx { return (0, false, nil) }
                guard let u = pyIndex(r, uiRatios.count) else { return (statusNoFit, false, nil) }
                return (0, true, uiRatios[u])
            }
            r += 1
        }
        return (statusNoFit, false, nil)
    }

    public static func normalizeCompGain(ratioIdx: Int, thrIdx: Int, gainMdb: Int) -> Normalized {
        guard let (lo, hi) = gainLimitsMdb(ratioIdx: ratioIdx, thrIdx: thrIdx) else { return (statusNoFit, false, nil) }
        if lo > gainMdb { return (0, true, lo) }
        if hi < gainMdb { return (0, true, hi) }
        return (0, false, nil)
    }

    // ------------------------------------------------------------------------------------ on-screen curve (CompCalc2)
    public static func compCurve(threshold: Double, slope slopeIn: Double, knee: Double, gain: Double, x: Double) -> Double {
        let m = slopeIn > 0.0 ? slopeIn : 0.0          // Python max(0.0, slope)
        let slope = m < 1.0 ? m : 1.0              // Python min(1.0, m)
        if knee == 0.0 {
            let d = x - threshold
            return (d > 0.0 ? x - d * slope : x) + gain
        }
        if !(knee > 0.0) { return 0.0 }
        let d = x - threshold
        let q = d / knee
        let y: Double
        if q < -1.0 {
            y = x
        } else if q < 1.0 {
            y = x + (q + 1.0) * (q + 1.0) * (knee * -0.25 * slope)
        } else {
            y = x - d * slope
        }
        return y + gain
    }
}
