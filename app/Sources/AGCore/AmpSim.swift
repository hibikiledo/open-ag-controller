import Foundation

/// Guitar amp simulator coefficient path (syncAmpSimParams → VstMrsl2203A → SysEx payloads).
/// Operation-by-operation port of reference/ampsim.py: IEEE double arithmetic in the same order.
public enum AmpSim {
    public static let SAMPLE_RATE = 48000.0
    public static let CMD_AMP: UInt16 = 0x1000
    public static let ADDR_BASE = 0x84           // record address = ADDR_BASE + struct byte offset / 2

    /// (min, max) accepted for parameter index 0..7.
    public static let PARAM_RANGE: [(lo: Int, hi: Int)] =
        [(0, 1), (0, 100), (0, 100), (0, 100), (0, 100), (0, 100), (0, 100), (0, 127)]
    public static let PARAM_NAMES = ["Amp.High", "Amp.Gain", "Amp.Master", "Amp.Treble", "Amp.Middle", "Amp.Bass",
                                     "Amp.Presence", "Amp.OutputLevel"]
    public static let PARAM_DB_IDS = [67, 68, 69, 70, 71, 72, 73, 74]

    /// Words of the coefficient struct that do not depend on user parameters (nil = parameter dependent).
    public static let constantWords: [Int?] = {
        let t = AGResources.json("ampsim_tables.json") as! [String: Any]
        return (t["constant_words"] as! [Any]).map { ($0 as? NSNumber)?.intValue }
    }()

    static let PI_F = f32(3.14159265358979)
    static let TWO_PI_F = f32(6.28318530717959)

    // circuit constants (float32 in the binary)
    static let LBV_R1 = f32(38500.0)
    static let LBV_R2 = f32(470000.0)
    static let LBV_C1 = f32(4.7e-10)
    static let LBV_RPOT = f32(1.0e6)
    static let LBV_C2 = f32(1.0e-9)
    static let LBV_RLOAD = f32(0.0)
    static let LBV_MINRATIO = f32(0.0009)

    static let TS_RTREBLE = f32(220000.0)
    static let TS_RMIDDLE = f32(22000.0)
    static let TS_RBASS = f32(670000.0)
    static let TS_C1 = f32(4.23e-10)
    static let TS_C2 = f32(2.29e-8)
    static let TS_C3 = f32(2.2e-8)
    static let TS_RSLOPE = f32(33000.0)
    static let TS_RSLOPE2 = f32(0.0)
    static let TS_GAIN = f32(32.0)

    static let PR_R0 = f32(1.0e6)
    static let PR_R1 = f32(4700.0)
    static let PR_R2 = f32(89000.0)
    static let PR_RPOT = f32(22000.0)
    static let PR_C = f32(1.0e-7)
    static let PR_K5 = f32(25.5)
    static let PR_K6 = f32(358.52630615234375)
    static let PR_K7 = f32(16.0)
    static let PR_K8 = f32(15.0)

    // MARK: helpers

    static func clamp01(_ x: Double) -> Double {
        if 0.0 > x { return 0.0 }
        if x > 1.0 { return 1.0 }
        return x
    }

    /// Audio ("A") taper pot law, 0..1 → 0..1.
    static func potTaperA(_ x: Double) -> Double {
        clamp01(x * ((0.717 * x + 0.275) * x + 0.008))
    }

    /// sat16(int(v)): truncation toward zero, then saturation; never traps (NaN → 0, Python would raise).
    static func truncSat16(_ v: Double) -> Int {
        if v.isNaN { return 0 }
        if v >= 32768.0 { return 32767 }
        if v <= -32769.0 { return -32768 }
        return Int(v)
    }

    /// Round half away from zero to Q15, saturating.
    static func q15(_ x: Double) -> Int {
        truncSat16(x * 32768.0 + (0.0 < x ? 0.5 : -0.5))
    }

    /// Split x (Q15 scaled) into integer part (floor) and a 15-bit fraction word.
    static func q15HiLo(_ x: Double) -> (hi: Int, lo: Int) {
        let s = x * 32768.0
        let fl = s.rounded(.down)
        let hi: Int
        if fl.isNaN { hi = 0 } else if fl >= 32768.0 { hi = 32767 } else if fl < -32768.0 { hi = -32768 } else { hi = Int(fl) }
        let frac = s - Double(hi)
        let lo = truncSat16(frac * 32768.0 + (0.0 < frac ? 0.5 : -0.5))
        return (hi, lo)
    }

    /// Quantise a double to a multiple of 1/scale (round half away from zero).
    static func degenerate(_ x: Double, _ scale: Double = 32768.0) -> Double {
        let n = (x * scale + (x >= 0.0 ? 0.5 : -0.5)).rounded(.towardZero)
        return n / scale
    }

    /// First-order analog section gain*(s+zero)/(s+pole) → digital (b0, b1, a1).
    static func shelf1(_ fs: Double, _ gain: Double, _ ratio: Double, _ pole: Double) -> (Double, Double, Double) {
        let u = 1.0 / ratio
        let q: Double, p: Double, k: Double
        if u > 1.0 {
            q = 1.0 / u
            p = pole / u
            k = 0.85
        } else {
            q = u
            p = pole
            k = 0.9
        }
        let g = gain
        let w = (PI_F * fs) * k
        let s = sqrt((q * q * w * w + p * p) / (w * w + p * p))
        let h = p * 0.5 / fs
        let c = (1.0 - h) / (1.0 + h)
        let e = (s + -1.0) * (1.0 / (1.0 + h))
        let b0: Double, b1: Double, a1: Double
        if u > 1.0 {
            b0 = g / (1.0 + e)
            b1 = (c * -g) / (1.0 + e)
            a1 = (c + e) / (1.0 + e)
        } else {
            b0 = (1.0 + e) * g
            b1 = (-c - e) * g
            a1 = c
        }
        return (b0, b1, a1)
    }

    /// One-pole low-pass coefficient specified at 44.1 kHz, re-matched to fs.
    static func dcfLpfCoef(_ fs: Double, _ fc: Double) -> Double {
        let a = 1.0 - exp(-TWO_PI_F * fc / 44100.0)
        if (fs + 0.5).rounded(.towardZero) == 44100.0 { return a }
        let wv = (fc < 11025.0 ? fc : 11025.0) * TWO_PI_F
        let c1 = cos(wv / -44100.0)
        let g2 = (a * a) / ((1.0 - c1) * ((1.0 - a) + (1.0 - a)) + a * a)
        let c2 = cos(-wv / fs)
        let A = -1.0 / g2 + 1.0
        let B = (-1.0 + c2) + (-1.0 + c2)
        let C = 2.0 - (c2 + c2)
        return (-B - sqrt(-4.0 * A * C + B * B)) / (A + A)
    }

    // MARK: coefficient groups

    /// Amp.High. Words for struct offsets 0x0a, 0x0c, 0x0e.
    static func calcInput(_ high: Int) -> [Int] {
        let d60: Double, d80: Double, da0: Double
        if high != 0 {
            d60 = 0.0; d80 = 596.0 / 32768.0; da0 = 0.0
        } else {
            d60 = 32767.0 / 32768.0; d80 = 0.0; da0 = 229.0 / 32768.0
        }
        return [q15(d60), q15(d80), q15(da0 * 0.5)]
    }

    /// Gain pot with bright cap + input low cut → two first-order sections (b0,b1,a1, b0,b1,a1).
    static func lowcutBrightVol(_ fs: Double, _ vol: Double) -> [Double] {
        let v: Double
        if 1e-6 > vol { v = 1e-6 } else if vol > 0.999 { v = 0.999 } else { v = vol }
        let ra = (1.0 - v) * LBV_RPOT
        var rb = v * LBV_RPOT
        if LBV_RLOAD > 0.0 { rb = (rb * LBV_RLOAD) / (rb + LBV_RLOAD) }
        let r1 = LBV_R1, r2 = LBV_R2, c1 = LBV_C1, c2 = LBV_C2
        let kk = ((c1 * c2) * r2) * ra
        let c1r2 = c1 * r2
        let ssum = ((r2 + r1) + ra) + rb
        let t5 = (ra * rb + (ra * r2 + ra * r1)) * c2
        let t7 = rb + (ra + r1)
        let num1 = (ra * c2 + c1r2) * rb
        let den1 = t5 + c1r2 * t7
        let nq = kk * rb
        let dq = kk * (r1 + rb)
        let g0 = 1e-6 > vol ? 0.0 : nq / dq
        let a0 = rb / nq
        let b0 = ssum / dq
        let a1 = num1 / nq
        let b1 = den1 / dq
        let sqB = sqrt(b1 * b1 - b0 * 4.0)
        let sqA = sqrt(a1 * a1 - a0 * 4.0)
        let aLo = (a1 - sqA) * 0.5
        let bLo = (b1 - sqB) * 0.5
        let aHi = a1 - aLo
        let bHi = b1 - bLo
        let rHi = aHi / bHi
        let t = LBV_MINRATIO / rHi
        let m: Double
        if t > 1.0 { m = 1.0 } else if g0 > t { m = g0 } else { m = t }
        let rLo = aLo / bLo
        let sec1 = shelf1(fs, rLo * (g0 / m), rLo, bLo)
        let sec2 = shelf1(fs, rHi * m, rHi, bHi)
        return [sec1.0, sec1.1, sec1.2, sec2.0, sec2.1, sec2.2]
    }

    /// Amp.Gain. Words for struct offsets 0x10..0x1a.
    static func calcGain(_ gain: Int) -> [Int] {
        let vol = potTaperA(Double(gain) / 100.0)
        return lowcutBrightVol(SAMPLE_RATE, vol).map { q15($0) }
    }

    /// Amp.Master. Word for struct offset 0x48.
    static func calcMaster(_ master: Int) -> [Int] {
        [q15(potTaperA(Double(master) / 100.0) * 0.95)]
    }

    struct Tone { var g0, g1, g2, g3, k1, k1c, k2, mid, k3, k3c, tre: Double }

    /// Marshall type tone stack (topology 1) followed by the 1/64 scaling.
    static func gaTone(_ fs: Double, _ bass: Double, _ middle: Double, _ treble: Double) -> Tone {
        let t = clamp01(treble)
        let m = clamp01(middle)
        let b = potTaperA(bass)
        let rt1 = t * TS_RTREBLE
        let rm = m * TS_RMIDDLE
        let rt2 = TS_RTREBLE - rt1
        let rb = (TS_RMIDDLE - rm) + b * TS_RBASS
        let rs = f32(TS_RSLOPE2 + TS_RSLOPE)
        let k1: Double, k2: Double
        if rb != 0.0 {
            k1 = 1.0 - exp(-1.0 / ((rb * TS_C2) * fs))
            k2 = -0.5 * k1 + 1.0
        } else {
            k1 = 1.0
            k2 = 0.0
        }
        let a2 = 1.0 / TS_C2 / fs
        let a3 = 1.0 / TS_C3 / fs
        let rba3 = rb * a3
        let pp = a2 * a3 + rba3
        let a23 = a2 + a3
        let rms = rm + rs
        let den = (rb + a23) * rms + pp
        let o0 = (pp * TS_GAIN) / den
        let o1 = (rb * (-TS_GAIN * a3)) / den
        let o2 = (((rb + rb) + a23) * rms + rba3) / den
        let o3 = (-rb * rms) / den
        let o6 = rm / rms
        let rt = rt2 + rt1
        let k3 = 1.0 - exp(-1.0 / ((TS_C1 * rt) * fs))
        let tv = (TS_RSLOPE * (-rt1 / rt)) / rs
        let t8 = (1.0 - k3 * 0.5) * tv
        return Tone(g0: o0 * 0.015625, g1: o1 * 0.015625, g2: o2 * 0.5, g3: o3 * 0.5,
                    k1: k1, k1c: 1.0 - k1, k2: k2, mid: o6, k3: k3, k3c: 1.0 - k3, tre: t8)
    }

    /// Amp.Treble/Middle/Bass. 17 words for struct offsets 0x26..0x46.
    static func calcTone(_ treble: Int, _ middle: Int, _ bass: Int, oversampling: Double = 2.0) -> [Int] {
        let c = gaTone(SAMPLE_RATE * oversampling, Double(bass) / 100.0, Double(middle) / 100.0, Double(treble) / 100.0)
        let (h3, l3) = q15HiLo(c.g3)
        let (h2, l2) = q15HiLo(c.g2)
        let (h1, l1) = q15HiLo(c.g1)
        let (h0, l0) = q15HiLo(c.g0)
        return [l3, l2, l1, l0, h3, h2, h1, h0,
                q15(c.k1), q15(c.k1c), q15(c.k3), q15(c.k3c),
                -q15(c.k2), q15(c.mid), q15(c.k2 - c.mid),
                q15(c.tre * 0.5), q15(c.tre * -0.5)]
    }

    /// Presence circuit → (b0, gain, mix, lpf).
    static func presenceSim(_ fs: Double, _ vol: Double) -> (Double, Double, Double, Double) {
        let p0 = PR_R0, p1 = PR_R1, p2 = PR_R2, p4 = PR_C, p5 = PR_K5
        let rv = PR_RPOT * vol
        let p1p2 = p2 * p1
        let p1p2p4 = p1p2 * p4
        let x = p0 * (p4 * (rv * p1))
        let y = p4 * (rv * (p0 * p2))
        let p0p5 = p0 * p5
        let e0 = p0 * p1p2p4
        let n1 = (e0 + y) + x
        let d0 = p0 * p2 + ((p1 * p0p5 + p0 * p1) + p1p2)
        let d1 = y + (((x + e0) + ((rv * p0p5) * p4) * p1) + ((p2 * rv) * p4) * p1)
        let g = n1 / d1
        let z = (p0 * p2 + p0 * p1) / n1
        let pole = d0 / d1
        let r = z / pole
        let (b0, b1, a1) = shelf1(fs, g * r, r, pole)
        let t = -(a1 * b0 + b1) / (b1 + b0)
        let o0 = b0
        let o1 = (PR_K7 * t) / PR_K6
        let o2 = (b1 + b0) / b0
        let lp = dcfLpfCoef(fs, (t + 1.0) * PR_K8)
        let o3 = lp + lp
        return (o0, o1, o2, o3)
    }

    /// Amp.Presence. Returns (4 words for 0x54..0x5a, 1 word for 0xb8).
    static func calcPresence(_ presence: Int, oversampling: Double = 2.0) -> ([Int], [Int]) {
        let vol = potTaperA(Double(100 - presence) / 100.0)
        let (o0, o1, o2, o3) = presenceSim(SAMPLE_RATE * oversampling, vol)
        let d250 = degenerate(o0)
        let d270 = degenerate(o1 * 0.0625)
        let d290 = degenerate(o2)
        let d298 = degenerate(1.0 - o2)
        let d2b8 = degenerate(o3, 16384.0)
        return ([q15(d290), q15(d298), q15(d250), q15(d270)], [q15(d2b8 * 0.5)])
    }

    /// Amp.OutputLevel. Word for struct offset 0x82.
    static func calcOutput(_ level: Int) -> [Int] {
        let x = Double(level) / 127.0
        return [q15(x * x * 0.5)]
    }

    // MARK: struct fields and messages

    /// Clamps the 8 parameters (High, Gain, Master, Treble, Middle, Bass, Presence, OutputLevel) to PARAM_RANGE.
    public static func clampParams(_ p: [Int]) -> [Int] {
        zip(p, PARAM_RANGE).map { v, r in min(max(v, r.lo), r.hi) }
    }

    /// Stored integer (engineering value × 1000) → integer parameter: (v + 500) / 1000 with C truncation.
    public static func dbToParam(_ v: Int) -> Int {
        (v + 500) / 1000        // Swift integer division truncates toward zero, as C does
    }

    /// {struct byte offset: unsigned 16-bit word} for every parameter-dependent field.
    /// `p`: 8 already clamped parameters.
    public static func computeFields(_ p: [Int]) -> [Int: Int] {
        precondition(p.count == 8)
        var out = [Int: Int]()
        func put(_ off: Int, _ words: [Int]) {
            for (i, w) in words.enumerated() { out[off + 2 * i] = w & 0xFFFF }
        }
        put(0x0A, calcInput(p[0]))
        put(0x10, calcGain(p[1]))
        put(0x48, calcMaster(p[2]))
        put(0x26, calcTone(p[3], p[4], p[5]))
        let (pa, pb) = calcPresence(p[6])
        put(0x54, pa)
        put(0xB8, pb)
        put(0x82, calcOutput(p[7]))
        return out
    }

    /// selector → list of (struct byte offset, word count); selectors 4 and 5 are folded into 3.
    public static let RECORDS: [Int: [(off: Int, count: Int)]] = [
        0: [(0x0A, 3)],
        1: [(0x10, 6)],
        2: [(0x48, 1)],
        3: [(0x26, 8), (0x36, 9)],
        6: [(0x54, 4), (0xB8, 1)],
        7: [(0x82, 1)],
    ]
    public static let SEND_ORDER = [0, 1, 2, 3, 6, 7]
    /// parameter index → selector
    public static let DIRTY_GROUP: [Int: Int] = [0: 0, 1: 1, 2: 2, 3: 3, 4: 3, 5: 3, 6: 6, 7: 7]

    /// List of (address offset as returned by the original helper, words) for one selector.
    public static func recordWords(_ fields: [Int: Int], _ sel: Int) -> [(addr: Int, words: [Int])] {
        RECORDS[sel]!.map { rec in (rec.off / 2 + 3, (0..<rec.count).map { fields[rec.off + 2 * $0]! }) }
    }

    /// Payload of the message for one selector: records of [addr, count-1, data...] (uint16 LE).
    public static func payload(_ fields: [Int: Int], _ sel: Int) -> [UInt8] {
        var b = [UInt8]()
        func put(_ w: Int) { b.append(UInt8(w & 0xFF)); b.append(UInt8((w >> 8) & 0xFF)) }
        for rec in RECORDS[sel]! {
            put(ADDR_BASE + rec.off / 2); put(rec.count - 1)
            for i in 0..<rec.count { put(fields[rec.off + 2 * i]!) }
        }
        return b
    }

    /// `params`: 8 integers (High, Gain, Master, Treble, Middle, Bass, Presence, OutputLevel), clamped here.
    /// `dirty`: parameter indices 0..7 whose DB entry is dirty. Returns the messages in transmission order.
    public static func messages(params: [Int], dirty: [Int] = [], force: Bool = false) -> [RascalMessage] {
        let p = clampParams(params)
        let groups = Set(dirty.map { DIRTY_GROUP[$0]! })
        if !force && groups.isEmpty { return [] }
        let fields = computeFields(p)
        return SEND_ORDER.filter { force || groups.contains($0) }
            .map { RascalMessage(cmd: CMD_AMP, payload: payload(fields, $0)) }
    }
}
