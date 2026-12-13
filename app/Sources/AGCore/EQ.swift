import Foundation

/// Parametric EQ / high-pass filter coefficient path ("dd_1iirdgn" biquad designer + SyncThread glue).
/// Operation-by-operation port of reference/eq_hpf.py (everything except the UI-side limiting).
///
/// Coefficient sign convention: y[n] = b0*x[n] + b1*x[n-1] + b2*x[n-2] + a1*y[n-1] + a2*y[n-2].
public enum EQ {
    // ------------------------------------------------------------------------------------ constants
    public static let FS: Double = 48000
    public static let SCALE: Double = 0.5
    public static let FLT_MIN: Double = 0x1p-126
    public static let SQRT_HALF: Double = 0.70710678118654757

    public static let FT_1ST_THROUGH = 0, FT_1ST_LPF = 1, FT_1ST_HPF = 2, FT_1ST_LSH = 3, FT_1ST_HSH = 4
    public static let FT_2ND_THROUGH = 10, FT_2ND_LPF = 11, FT_2ND_HPF = 12, FT_2ND_BPF = 13, FT_2ND_BEF = 14
    public static let FT_2ND_PEAK = 15, FT_2ND_LSH = 16, FT_2ND_HSH = 17
    public static let filterTypeNames: [Int: String] = [
        0: "1st order through", 1: "1st order low pass", 2: "1st order high pass",
        3: "1st order low shelving", 4: "1st order high shelving",
        10: "2nd order through", 11: "2nd order low pass", 12: "2nd order high pass",
        13: "2nd order band pass", 14: "2nd order band eliminate", 15: "2nd order peak/dip",
        16: "2nd order low shelving", 17: "2nd order high shelving",
    ]
    public static let MODE_16BIT = 0, MODE_28BIT = 1

    /// EQn.<band>.Type parameter value (0..4) -> filter type code.
    public static let eqTypeParamToFT: [Int] = [15, 16, 17, 12, 11]

    /// 121 frequencies (Hz), 41 Q values, 73 gains (dB) the device accepts (snap grids).
    public static let freqTable: [Double] = [
        20, 21.2, 22.4, 23.6, 25, 26.5, 28, 30, 31.5, 33.5, 35.5, 37.5, 40, 42.5, 45, 47.5, 50, 53, 56, 60,
        63, 67, 71, 75, 80, 85, 90, 95, 100, 106, 112, 118, 125, 132, 140, 150, 160, 170, 180, 190,
        200, 212, 224, 236, 250, 265, 280, 300, 315, 335, 355, 375, 400, 425, 450, 475, 500, 530, 560, 600,
        630, 670, 710, 750, 800, 850, 900, 950, 1000, 1060, 1120, 1180, 1250, 1320, 1400, 1500, 1600, 1700, 1800, 1900,
        2000, 2120, 2240, 2360, 2500, 2650, 2800, 3000, 3150, 3350, 3550, 3750, 4000, 4250, 4500, 4750, 5000, 5300, 5600, 6000,
        6300, 6700, 7100, 7500, 8000, 8500, 9000, 9500, 10000, 10600, 11200, 11800, 12500, 13200, 14000, 15000, 16000, 17000, 18000, 19000,
        20000]
    public static let qTable: [Double] = [
        0.1, 0.11, 0.12, 0.14, 0.16, 0.18, 0.2, 0.22, 0.25, 0.28, 0.32, 0.35, 0.4, 0.45, 0.5, 0.56, 0.63, 0.7, 0.8, 0.9,
        1, 1.1, 1.2, 1.4, 1.6, 1.8, 2, 2.2, 2.5, 2.8, 3.2, 3.5, 4, 4.5, 5, 5.6, 6.3, 7, 8, 9, 10]
    public static let gainTable: [Double] = (0..<73).map { -18.0 + 0.5 * Double($0) }

    /// One of the 4 EQ bands or the HPF of a channel strip.
    public struct Band {
        public let name: String
        public let addresses: [UInt16]   // DSP address for channel 0 / 1
        public let mode: Int
        public let ftype: Int            // initial filter type
        public let q: Double             // initial Q
    }
    public static let BANDS: [Band] = [
        Band(name: "Low", addresses: [75, 102], mode: 1, ftype: 16, q: 0.7),
        Band(name: "MidLow", addresses: [85, 112], mode: 0, ftype: 15, q: 0.7),
        Band(name: "MidHigh", addresses: [90, 117], mode: 0, ftype: 15, q: 0.7),
        Band(name: "High", addresses: [95, 122], mode: 0, ftype: 17, q: 0.7),
        Band(name: "HPF", addresses: [21, 33], mode: 1, ftype: 12, q: 0.7071),
    ]
    public static let BAND_LOW = 0, BAND_MIDLOW = 1, BAND_MIDHIGH = 2, BAND_HIGH = 3, BAND_HPF = 4

    /// On/off switch sent by syncCompEQParams.
    public struct Switch {
        public let paramID: Int
        public let address: UInt16
        public let name: String
    }
    public static let SWITCHES: [Switch] = [
        Switch(paramID: 3, address: 31, name: "HPF1.On"), Switch(paramID: 5, address: 57, name: "Comp1.On"),
        Switch(paramID: 11, address: 100, name: "EQ1.On"), Switch(paramID: 30, address: 43, name: "HPF2.On"),
        Switch(paramID: 32, address: 72, name: "Comp2.On"), Switch(paramID: 38, address: 127, name: "EQ2.On"),
    ]
    public static let SWITCH_UNITY: UInt16 = 0x4000
    public static let CMD_DSP_WRITE: UInt16 = 0x1000
    public static let PARAMS_PER_CHANNEL = 27

    // ------------------------------------------------------------------------------------ gain limit table
    struct GainLimit { let qRow: [Int]; let rows: [[Int]] }
    /// [ftype 11...17][mode 0...1]
    static let gainLimit: [Int: [Int: GainLimit]] = {
        var out: [Int: [Int: GainLimit]] = [:]
        guard let root = AGResources.json("eq_gain_limit.json") as? [String: Any],
              let types = root["types"] as? [String: Any] else { return out }
        for (ft, modesAny) in types {
            guard let fti = Int(ft), let modes = modesAny as? [String: Any] else { continue }
            var m: [Int: GainLimit] = [:]
            for (mo, tAny) in modes {
                guard let moi = Int(mo), let t = tAny as? [String: Any],
                      let qRow = t["q_row"] as? [NSNumber], let rows = t["rows"] as? [[NSNumber]] else { continue }
                m[moi] = GainLimit(qRow: qRow.map { $0.intValue }, rows: rows.map { $0.map { $0.intValue } })
            }
            out[fti] = m
        }
        return out
    }()

    /// (min, max) allowed index into gainTable for a filter type 11...17.
    /// Arguments outside the table (the reference raises) give the unrestricted range (0, 72).
    public static func gainIndexLimits(ftype: Int, mode: Int, qIndex: Int, freqIndex: Int) -> (min: Int, max: Int) {
        guard let t = gainLimit[ftype]?[mode], qIndex >= 0, qIndex < t.qRow.count else { return (0, 72) }
        let r = t.qRow[qIndex]
        guard r >= 0, r < t.rows.count, freqIndex >= 0, freqIndex < t.rows[r].count else { return (0, 72) }
        return (0, t.rows[r][freqIndex])
    }

    // ------------------------------------------------------------------------------------ filter design
    /// libm pow(10, x). Kept opaque to the optimizer, which otherwise rewrites pow(10.0, x) into __exp10(x);
    /// that differs from pow (what the reference uses) in the last bit for some x.
    @inline(never) @_optimize(none) static func libmPow(_ base: Double, _ e: Double) -> Double { pow(base, e) }
    @inline(__always) static func pow10(_ x: Double) -> Double { libmPow(10.0, x) }

    /// Real-valued coefficients [b0, b1, b2, a1, a2], or nil when Q is rejected (Q < FLT_MIN).
    public static func designBiquad(ftype: Int, fs: Double, freq: Double, q: Double, gainDB: Double) -> [Double]? {
        let t = tan(freq * 6.283185307179586 * (1.0 / fs) * 0.5)
        let t2 = t * t
        let a = pow10(abs(gainDB) * 0.05)
        let boost = gainDB >= 0.0
        var c: [Double] = [0.0, 0.0, 0.0, 0.0, 0.0]

        if ftype == FT_1ST_THROUGH || ftype == FT_2ND_THROUGH {
            c[0] = 1.0
            return c
        }
        if ftype == FT_1ST_LPF {
            let d = t + 1.0
            let g = pow10(gainDB / 20.0)
            c[0] = g * t / d
            c[1] = c[0]
            c[3] = (1.0 - t) / d
            return c
        }
        if ftype == FT_1ST_HPF {
            let d = t + 1.0
            let g = pow10(gainDB / 20.0)
            c[0] = g / d
            c[1] = -c[0]
            c[3] = (1.0 - t) / d
            return c
        }
        if ftype == FT_1ST_LSH {
            if boost {
                let ta = t / a
                let d = ta + 1.0
                c[0] = (t + 1.0) / d
                c[1] = -(1.0 - t) / d
                c[3] = (1.0 - ta) / d
            } else {
                let d = t + 1.0
                let ta = t / a
                c[0] = (ta + 1.0) / d
                c[1] = -(1.0 - ta) / d
                c[3] = (1.0 - t) / d
            }
            return c
        }
        if ftype == FT_1ST_HSH {
            let ia = 1.0 / a
            if boost {
                let d = t + ia
                c[0] = (t + 1.0) / d
                c[1] = -(1.0 - t) / d
                c[3] = (ia - t) / d
            } else {
                let d = t + 1.0
                c[0] = (t + ia) / d
                c[1] = -(ia - t) / d
                c[3] = (1.0 - t) / d
            }
            return c
        }

        // every remaining type checks Q
        if FLT_MIN > q { return nil }
        if !(ftype >= 11 && ftype <= 17) { return c }

        let tq = t / q
        let d0 = (tq + 1.0) + t2
        let a2Plain = -((1.0 - tq) + t2)
        switch ftype {
        case FT_2ND_LPF:
            let g = pow10(gainDB / 20.0)
            c[0] = g * t2 / d0
            c[1] = c[0] + c[0]
            c[2] = c[0]
            c[3] = 2.0 * (1.0 - t2) / d0
            c[4] = a2Plain / d0
        case FT_2ND_HPF:
            let g = pow10(gainDB / 20.0)
            c[0] = g / d0
            c[1] = -2.0 * c[0]
            c[2] = c[0]
            c[3] = 2.0 * (1.0 - t2) / d0
            c[4] = a2Plain / d0
        case FT_2ND_BPF:
            c[0] = t / (q * d0)
            c[1] = 0.0
            c[2] = -c[0]
            c[3] = 2.0 * (1.0 - t2) / d0
            c[4] = a2Plain / d0
        case FT_2ND_BEF:
            c[0] = (t2 + 1.0) / d0
            c[3] = 2.0 * (1.0 - t2) / d0
            c[1] = -c[3]
            c[2] = c[0]
            c[4] = a2Plain / d0
        case FT_2ND_PEAK:
            let atq = a * t / q
            if boost {
                let d = d0
                c[0] = ((atq + 1.0) + t2) / d
                c[1] = -2.0 * (1.0 - t2) / d
                c[2] = ((1.0 - atq) + t2) / d
                c[3] = -c[1]
                c[4] = a2Plain / d
            } else {
                let d = (atq + 1.0) + t2
                c[0] = d0 / d
                c[1] = -2.0 * (1.0 - t2) / d
                c[2] = ((1.0 - tq) + t2) / d
                c[3] = -c[1]
                c[4] = -((1.0 - atq) + t2) / d
            }
        case FT_2ND_LSH:
            let tsq = t / (sqrt(a) * q)
            let t2a = t2 / a
            if boost {
                let d = (tsq + 1.0) + t2a
                c[0] = d0 / d
                c[1] = -2.0 * (1.0 - t2) / d
                c[2] = (t2 + (1.0 - tq)) / d
                c[3] = 2.0 * (1.0 - t2a) / d
                c[4] = -((1.0 - tsq) + t2a) / d
            } else {
                let d = d0
                c[0] = ((tsq + 1.0) + t2a) / d
                c[1] = -2.0 * (1.0 - t2a) / d
                c[2] = (t2a + (1.0 - tsq)) / d
                c[3] = 2.0 * (1.0 - t2) / d
                c[4] = a2Plain / d
            }
        default: // FT_2ND_HSH
            let ia = 1.0 / a
            let tsq = t / (sqrt(a) * q)
            if boost {
                let d = (ia + tsq) + t2
                c[0] = d0 / d
                c[1] = -2.0 * (1.0 - t2) / d
                c[2] = (t2 + (1.0 - tq)) / d
                c[3] = 2.0 * (ia - t2) / d
                c[4] = -((ia - tsq) + t2) / d
            } else {
                let d = d0
                c[0] = ((ia + tsq) + t2) / d
                c[1] = -2.0 * (ia - t2) / d
                c[2] = (t2 + (ia - tsq)) / d
                c[3] = 2.0 * (1.0 - t2) / d
                c[4] = a2Plain / d
            }
        }
        return c
    }

    // ------------------------------------------------------------------------------------ quantisation
    static let P15: Double = 32768.0
    static let P27: Double = 134217728.0

    /// cvttsd2si semantics: out-of-range (or NaN) gives INT_MIN. `v` is already an integral value.
    @inline(__always) static func toInt32(_ v: Double) -> Int {
        if v != v || v >= 2147483648.0 || v < -2147483648.0 { return -2147483648 }
        return Int(v)
    }

    @inline(__always) static func round16(_ c: Double, _ scale: Double) -> Double {
        Double(toInt32((c * P15 * scale + 0.5).rounded(.down))) / P15 / scale
    }

    @inline(__always) static func bad16(_ v: Double) -> Bool { v >= P15 || v < -P15 }

    static let compSumOneB1: Set<Int> = [4, 11, 14, 15, 17]
    static let compRoundOnly: Set<Int> = [0, 3, 10, 16]
    static let compSumZeroB1: Set<Int> = [2, 12, 13]
    static let compSumOneA1: Set<Int> = [1]

    /// Cdd_1iirdgn::CompFilter. code 3 = one coefficient was adjusted, 0 = nothing adjusted,
    /// other non-zero = range error (2 per offending coefficient).
    public static func compensate16bit(ftype: Int, coefs: [Double], scale: Double = SCALE) -> (code: Int, coefs: [Double]) {
        let second = ftype >= 10
        if !(compSumOneB1.contains(ftype) || compRoundOnly.contains(ftype) || compSumZeroB1.contains(ftype)
             || compSumOneA1.contains(ftype)) {
            return (0, [1.0, 0.0, 0.0, 0.0, 0.0])
        }
        var q = [Double](repeating: 0.0, count: 5)
        let used = second ? [0, 1, 2, 3, 4] : [0, 1, 3]
        var err = 0
        for i in used {
            q[i] = round16(coefs[i], scale)
            if bad16(q[i]) { err += 2 }
        }
        if compRoundOnly.contains(ftype) || err != 0 { return (err, q) }

        let base: Double, idx: Int, target: Double
        if compSumOneA1.contains(ftype) {
            base = q[0] + q[1]; idx = 3; target = 1.0
        } else if compSumOneB1.contains(ftype) {
            var b = q[0] + q[3]
            if second { b = b + (q[2] + q[4]) }
            base = b; idx = 1; target = 1.0
        } else {
            base = second ? (q[0] + q[2]) : q[0]
            idx = 1; target = 0.0
        }

        let orig = q[idx]
        var best = orig
        var bestSum = orig + base
        let n = toInt32((P15 * orig * scale).rounded(.down))
        for k in 1..<10 {
            for candN in [n + k, n - k] {
                let cand = Double(candN) / P15 / scale
                if bad16(cand) { continue }
                let s = base + cand
                if abs(bestSum - target) > abs(s - target) {
                    bestSum = s; best = cand
                }
            }
        }
        if best != orig {
            q[idx] = best
            return (3, q)
        }
        return (0, q)
    }

    /// Cdd_1iirdgn::OutHex16b -> (word, error).
    static func word16(_ c: Double, _ scale: Double) -> (UInt16, Int) {
        if c == 0.0 { return (0, 0) }
        let v = (c * scale * P15).rounded(.down)
        if v != v || v >= P15 || v < -P15 { return (0xFFFF, 2) }   // NaN: the reference raises
        return (UInt16(truncatingIfNeeded: Int(v)), 0)
    }

    /// Cdd_1iirdgn::OutHex28b -> (hi word, lo word, error). 28-bit two's complement, split 16 + 12.
    static func words28(_ c: Double, _ scale: Double) -> (UInt16, UInt16, Int) {
        if c == 0.0 { return (0, 0, 0) }
        let v = (c * scale * P27 + 0.5).rounded(.down)
        if v != v || v >= P27 || v < -P27 { return (0xFFFF, 0xFFFF, 2) }   // NaN: the reference raises
        let iv = Int(v) & 0xFFFF_FFFF
        return (UInt16((iv >> 12) & 0xFFFF), UInt16(iv & 0xFFF), 0)
    }

    /// Equivalent of the original dd_1iirdgn(ARG*, DSP_PARAM*).
    /// status 0 = ok, -2 = freq above fs/2 (words nil), -1 = Q rejected (words nil) or coefficient overflow.
    /// mode 0: words[0,2,4,6,8] = b0,b1,b2,a1,a2; mode 1: words[2i] = bits 27..12, words[2i+1] = bits 11..0.
    public static func iirDesignWords(ftype: Int, mode: Int, fs: Double, freq: Double, q: Double, gainDB: Double,
                                      scale: Double = SCALE) -> (status: Int, words: [UInt16]?) {
        if freq > (fs / 2).rounded(.towardZero) { return (-2, nil) }
        guard var c = designBiquad(ftype: ftype, fs: fs, freq: freq, q: q, gainDB: gainDB) else { return (-1, nil) }
        if mode == 0 { c = compensate16bit(ftype: ftype, coefs: c, scale: scale).coefs }
        var words = [UInt16](repeating: 0, count: 10)
        var err = 0
        let idxs = ftype >= 10 ? [0, 1, 2, 3, 4] : [0, 1, 3]
        for i in idxs {
            if mode == 0 {
                let (w, e) = word16(c[i], scale)
                words[2 * i] = w
                err += e
            } else {
                let (hi, lo, e) = words28(c[i], scale)
                words[2 * i] = hi; words[2 * i + 1] = lo
                err += e
            }
        }
        return (err != 0 ? -1 : 0, words)
    }

    // ------------------------------------------------------------------------------------ snapping / validation
    /// RascalConv::SearchValue: nearest table entry (ties go to the higher entry).
    public static func snap(_ value: Double, _ table: [Double]) -> (value: Double, index: Int) {
        let n = table.count
        if table[0] >= value { return (table[0], 0) }
        for i in 1..<n where table[i] >= value {
            if table[i] == value { return (value, i) }
            let lo = table[i - 1], hi = table[i]
            return (value - lo) < (hi - value) ? (lo, i - 1) : (hi, i)
        }
        return (table[n - 1], n - 1)
    }

    /// Snap freq/Q/gain to the grids and clamp the gain with the limit table.
    public static func validate(ftype: Int, mode: Int, freq: Double, q: Double, gainDB: Double)
        -> (ftype: Int, mode: Int, freq: Double, q: Double, gainDB: Double) {
        var ftype = ftype, mode = mode
        if !(10 <= ftype && ftype <= 17) { ftype = FT_2ND_THROUGH }
        if !(0 <= mode && mode <= 1) { mode = 1 }
        let (f, fi) = snap(freq, freqTable)
        let (qv, qi) = snap(q, qTable)
        var (g, gi) = snap(gainDB, gainTable)
        if ftype >= 11 {
            let (lo, hi) = gainIndexLimits(ftype: ftype, mode: mode, qIndex: qi, freqIndex: fi)
            if gi < lo { gi = lo } else if gi > hi { gi = hi }
            g = gainTable[gi]
        }
        return (ftype, mode, f, qv, g)
    }

    // ------------------------------------------------------------------------------------ messages
    /// [address, count-1, words...] as little-endian uint16.
    public static func wordsToPayload(address: UInt16, words: [UInt16]) -> [UInt8] {
        var out: [UInt8] = []
        out.reserveCapacity(2 * (words.count + 2))
        for w in [address, UInt16(truncatingIfNeeded: words.count - 1)] + words {
            out.append(UInt8(w & 0xFF)); out.append(UInt8(w >> 8))
        }
        return out
    }

    /// Engineering value -> value * 1000 rounded half-to-even, kept as an integral Double
    /// (the reference's Python int converted back to float).
    @inline(__always) static func milliD(_ v: Double) -> Double { (v * 1000.0).rounded(.toNearestOrEven) }

    /// Engineering value -> integer the parameter DB holds (value * 1000). Saturates; NaN gives 0.
    public static func milli(_ v: Double) -> Int {
        let m = milliD(v)
        if m != m { return 0 }
        if m >= 9.2e18 { return Int.max }
        if m <= -9.2e18 { return Int.min }
        return Int(m)
    }

    public struct BandDesign {
        public var status: Int          // 0 ok / -1, -2 = dd_1iirdgn failure (the app then sends nothing)
        public var ftype: Int
        public var mode: Int
        public var freq: Double
        public var q: Double            // effective Q handed to the designer
        public var gain: Double         // effective gain handed to the designer
        public var snappedQ: Double
        public var snappedGain: Double
        public var words: [UInt16]?     // 10 words (28-bit mode) or 5 words (16-bit mode); nil on failure
    }

    /// Engineering parameters of one band -> effective parameters + DSP words.
    /// band 0...3 = Low, MidLow, MidHigh, High; 4 = HPF (only `freq` is used for the HPF).
    /// type = EQn.<band>.Type value 0...4 (peak, low shelf, high shelf, high pass, low pass); nil keeps the band default.
    /// Returns nil where the reference raises: band outside 0...4, or a type that maps outside the table.
    public static func eqBandDesign(band: Int, type: Double? = nil, freq: Double = 1000.0, gain: Double = 0.0,
                                    q: Double = 0.7) -> BandDesign? {
        guard band >= 0 && band < BANDS.count else { return nil }
        let b = BANDS[band]
        var ftype = b.ftype
        let f = milliD(freq) * 0.001
        var qv: Double, g: Double
        if band == BAND_HPF {
            qv = b.q; g = 0.0
        } else {
            g = milliD(gain) * 0.001
            qv = milliD(q) * 0.001
            if let tp = type {
                let m = milliD(tp)
                guard m == m, abs(m) < 1e15 else { return nil }
                let mi = Int(m) + 500
                var idx = mi >= 0 ? mi / 1000 : -((-mi + 999) / 1000)     // floor division
                if idx < 0 { idx += eqTypeParamToFT.count }               // Python negative index
                guard idx >= 0 && idx < eqTypeParamToFT.count else { return nil }
                ftype = eqTypeParamToFT[idx]
            }
        }
        let v = validate(ftype: ftype, mode: b.mode, freq: f, q: qv, gainDB: g)
        var qEff = v.q, gEff = v.gainDB
        if v.ftype >= 11 && !(v.ftype == 13 || v.ftype == 14 || v.ftype == 15) {
            qEff = SQRT_HALF
            if !(v.ftype == 16 || v.ftype == 17) { gEff = 0.0 }
        }
        let (status, words) = iirDesignWords(ftype: v.ftype, mode: v.mode, fs: FS, freq: v.freq, q: qEff, gainDB: gEff,
                                             scale: SCALE)
        var out = BandDesign(status: status, ftype: v.ftype, mode: v.mode, freq: v.freq, q: qEff, gain: gEff,
                             snappedQ: v.q, snappedGain: v.gainDB, words: nil)
        if status != 0 { return out }
        if let w = words {
            out.words = v.mode == 1 ? w : stride(from: 0, to: w.count, by: 2).map { w[$0] }
        }
        return out
    }

    /// One channel-EQ band or the HPF -> DSP address, words and the message to send; nil if the design failed.
    /// channel 0/1.
    public static func eqBandMessage(channel: Int, band: Int, type: Double? = nil, freq: Double = 1000.0,
                                     gain: Double = 0.0, q: Double = 0.7)
        -> (address: UInt16, words: [UInt16], message: RascalMessage)? {
        guard channel >= 0 && channel < 2,
              let d = eqBandDesign(band: band, type: type, freq: freq, gain: gain, q: q),
              d.status == 0, let words = d.words else { return nil }
        let address = BANDS[band].addresses[channel]
        return (address, words, RascalMessage(cmd: CMD_DSP_WRITE, payload: wordsToPayload(address: address, words: words)))
    }

    /// HPF/COMP/EQ on-off (index into SWITCHES). words = [bypass gain, effect gain]: exactly one is 0x4000.
    public static func switchMessage(index: Int, on: Bool) -> (address: UInt16, words: [UInt16], message: RascalMessage) {
        let address = SWITCHES[index].address
        let words: [UInt16] = [on ? 0 : SWITCH_UNITY, on ? SWITCH_UNITY : 0]
        return (address, words, RascalMessage(cmd: CMD_DSP_WRITE, payload: wordsToPayload(address: address, words: words)))
    }

    /// Parameter-DB ids read for a band (HPF: freq only).
    public struct ParamIDs: Equatable {
        public var type: Int?
        public var freq: Int
        public var gain: Int?
        public var q: Int?
    }
    public static func paramIDs(channel: Int, band: Int) -> ParamIDs {
        let base = PARAMS_PER_CHANNEL * channel
        if band == BAND_HPF { return ParamIDs(type: nil, freq: base + 4, gain: nil, q: nil) }
        return ParamIDs(type: base + 12 + 4 * band, freq: base + 13 + 4 * band, gain: base + 14 + 4 * band,
                        q: base + 15 + 4 * band)
    }
}
