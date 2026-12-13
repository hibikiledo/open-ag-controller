import Foundation

/// Parameter layer of AG Controller 1.0.2, ported operation by operation from `spec/reference/params.py`.
///
/// Conventions used for exactness with the Python reference:
/// - Functions return `nil` where the Python reference raises (bad parameter id, NaN/inf conversion, bad index).
/// - Parameter ids are indexed like a Python tuple: -82...-1 wrap around, anything else outside 0...81 is "raises".
/// - Integers are Swift `Int` (64 bit). Python's unbounded integers are not reproduced beyond that range.
public enum Params {
    // ------------------------------------------------------------------------------------------ types
    /// YQParameterAccessor.ExpressionType
    public enum ExprType: Int, CaseIterable { case number = 0, bool = 1, string = 2, index = 3 }

    /// Expression class of a parameter.
    public enum Expr: String {
        case dummy = "Dummy", value = "Value", level = "Level", pan = "Pan", onOff = "OnOff"
        case peqFrequency = "PEQFrequency", peqQ = "PEQQ", peqGain = "PEQGain", peqType = "PEQType"
        case compThreshold = "COMPThreshold", compRatio = "COMPRatio", compAttack = "COMPAttack", compRelease = "COMPRelease"
        case revRevTime = "RevRevTime", revDelay = "RevDelay"
    }

    /// What an expression function returns (Python int / bool / str).
    public enum Value: Equatable {
        case int(Int), bool(Bool), string(String)
        public var intValue: Int? { if case .int(let v) = self { return v }; return nil }
        public var boolValue: Bool? { if case .bool(let v) = self { return v }; return nil }
        public var stringValue: String? { if case .string(let v) = self { return v }; return nil }
    }

    /// One row of the master table. min/max/initial/step are the raw Attribution fields in bridge-value units
    /// (table indices for PEQFrequency / PEQQ / COMPRatio).
    public struct Row {
        public let id: Int, qmlName: String, csvKey: String?, expr: Expr
        public let scale: Int, min: Int, max: Int, initial: Int, step: Int, scaling: Int
    }
    public typealias TableEntry = (raw: Int, text: String)

    // ------------------------------------------------------------------------------------------ master table
    private static func r(_ id: Int, _ qml: String, _ key: String?, _ e: Expr, _ scale: Int, _ mn: Int, _ mx: Int,
                          _ ini: Int, _ step: Int, _ scaling: Int) -> Row {
        Row(id: id, qmlName: qml, csvKey: key, expr: e, scale: scale, min: mn, max: mx, initial: ini, step: step, scaling: scaling)
    }
    public static let table: [Row] = [
        r(0, "PARAM_DUMMY", nil, .dummy, 1, 0, 0, 0, 0, 1),
        r(1, "PARAM_CH1_fxSend", "FXSend1", .level, 1000, -141, 0, 0, 1, 1),
        r(2, "PARAM_CH1_pan", "Pan1", .pan, 1000, -63, 63, 0, 1, 1),
        r(3, "PARAM_CH1_EQ_hpfOn", "HPF1.On", .onOff, 1000, 0, 1, 0, 1, 1),
        r(4, "PARAM_CH1_EQBAND5_frequency", "HPF1.Frequency", .peqFrequency, 1, 0, 59, 0, 1, 1000),
        r(5, "PARAM_CH1_COMP_on", "Comp1.On", .onOff, 1000, 0, 1, 0, 1, 1),
        r(6, "PARAM_CH1_COMP_threshold", "Comp1.Threshold", .compThreshold, 1000, -60, 0, 0, 1, 1),
        r(7, "PARAM_CH1_COMP_ratio", "Comp1.Ratio", .compRatio, 1, 0, 14, 0, 1, 1),
        r(8, "PARAM_CH1_COMP_gain", "Comp1.Gain", .peqGain, 100, 0, 180, 20, 1, 10),
        r(9, "PARAM_CH1_COMP_attack", "Comp1.Attack", .compAttack, 1000, 1, 100, 0, 1, 1),
        r(10, "PARAM_CH1_COMP_release", "Comp1.Release", .compRelease, 1000, 0, 10000, 0, 1, 1),
        r(11, "PARAM_CH1_EQ_on", "EQ1.On", .onOff, 1000, 0, 1, 0, 1, 1),
        r(12, "PARAM_CH1_EQBAND1_type", "EQ1.Low.Type", .peqType, 1000, 0, 4, 0, 1, 1),
        r(13, "PARAM_CH1_EQBAND1_frequency", "EQ1.Low.Freq", .peqFrequency, 1, 0, 120, 0, 1, 1000),
        r(14, "PARAM_CH1_EQBAND1_gain", "EQ1.Low.Gain", .peqGain, 100, -180, 180, 0, 1, 10),
        r(15, "PARAM_CH1_EQBAND1_q", "EQ1.Low.Q", .peqQ, 1, 0, 40, 0, 1, 1000),
        r(16, "PARAM_CH1_EQBAND2_type", "EQ1.MidLow.Type", .peqType, 1000, 0, 4, 0, 1, 1),
        r(17, "PARAM_CH1_EQBAND2_frequency", "EQ1.MidLow.Freq", .peqFrequency, 1, 0, 68, 0, 1, 1000),
        r(18, "PARAM_CH1_EQBAND2_gain", "EQ1.MidLow.Gain", .peqGain, 100, -180, 180, 0, 1, 10),
        r(19, "PARAM_CH1_EQBAND2_q", "EQ1.MidLow.Q", .peqQ, 1, 0, 40, 0, 1, 1000),
        r(20, "PARAM_CH1_EQBAND3_type", "EQ1.MidHigh.Type", .peqType, 1000, 0, 4, 0, 1, 1),
        r(21, "PARAM_CH1_EQBAND3_frequency", "EQ1.MidHigh.Freq", .peqFrequency, 1, 0, 68, 0, 1, 1000),
        r(22, "PARAM_CH1_EQBAND3_gain", "EQ1.MidHigh.Gain", .peqGain, 100, -180, 180, 0, 1, 10),
        r(23, "PARAM_CH1_EQBAND3_q", "EQ1.MidHigh.Q", .peqQ, 1, 0, 40, 0, 1, 1000),
        r(24, "PARAM_CH1_EQBAND4_type", "EQ1.High.Type", .peqType, 1000, 0, 4, 0, 1, 1),
        r(25, "PARAM_CH1_EQBAND4_frequency", "EQ1.High.Freq", .peqFrequency, 1, 0, 68, 0, 1, 1000),
        r(26, "PARAM_CH1_EQBAND4_gain", "EQ1.High.Gain", .peqGain, 100, -180, 180, 0, 1, 10),
        r(27, "PARAM_CH1_EQBAND4_q", "EQ1.High.Q", .peqQ, 1, 0, 40, 0, 1, 1000),
        r(28, "PARAM_CH2_fxSend", "FXSend2", .level, 1000, -141, 0, 0, 1, 1),
        r(29, "PARAM_CH2_pan", "Pan2", .pan, 1000, -63, 63, 0, 1, 1),
        r(30, "PARAM_CH2_EQ_hpfOn", "HPF2.On", .onOff, 1000, 0, 0, 0, 0, 1),
        r(31, "PARAM_CH2_EQBAND5_frequency", "HPF2.Frequency", .peqFrequency, 1, 0, 59, 0, 1, 1000),
        r(32, "PARAM_CH2_COMP_on", "Comp2.On", .onOff, 1000, 0, 0, 0, 0, 1),
        r(33, "PARAM_CH2_COMP_threshold", "Comp2.Threshold", .compThreshold, 1000, -60, 0, 0, 1, 1),
        r(34, "PARAM_CH2_COMP_ratio", "Comp2.Ratio", .compRatio, 1, 0, 14, 0, 1, 1),
        r(35, "PARAM_CH2_COMP_gain", "Comp2.Gain", .peqGain, 100, 0, 180, 20, 1, 10),
        r(36, "PARAM_CH2_COMP_attack", "Comp2.Attack", .compAttack, 1000, 1, 100, 0, 1, 1),
        r(37, "PARAM_CH2_COMP_release", "Comp2.Release", .compRelease, 1000, 0, 10000, 0, 1, 1),
        r(38, "PARAM_CH2_EQ_on", "EQ2.On", .onOff, 1000, 0, 0, 0, 0, 1),
        r(39, "PARAM_CH2_EQBAND1_type", "EQ2.Low.Type", .peqType, 1000, 0, 4, 0, 1, 1),
        r(40, "PARAM_CH2_EQBAND1_frequency", "EQ2.Low.Freq", .peqFrequency, 1, 0, 120, 0, 1, 1000),
        r(41, "PARAM_CH2_EQBAND1_gain", "EQ2.Low.Gain", .peqGain, 100, -180, 180, 0, 1, 10),
        r(42, "PARAM_CH2_EQBAND1_q", "EQ2.Low.Q", .peqQ, 1, 0, 40, 0, 1, 1000),
        r(43, "PARAM_CH2_EQBAND2_type", "EQ2.MidLow.Type", .peqType, 1000, 0, 4, 0, 1, 1),
        r(44, "PARAM_CH2_EQBAND2_frequency", "EQ2.MidLow.Freq", .peqFrequency, 1, 0, 68, 0, 1, 1000),
        r(45, "PARAM_CH2_EQBAND2_gain", "EQ2.MidLow.Gain", .peqGain, 100, -180, 180, 0, 1, 10),
        r(46, "PARAM_CH2_EQBAND2_q", "EQ2.MidLow.Q", .peqQ, 1, 0, 40, 0, 1, 1000),
        r(47, "PARAM_CH2_EQBAND3_type", "EQ2.MidHigh.Type", .peqType, 1000, 0, 4, 0, 1, 1),
        r(48, "PARAM_CH2_EQBAND3_frequency", "EQ2.MidHigh.Freq", .peqFrequency, 1, 0, 68, 0, 1, 1000),
        r(49, "PARAM_CH2_EQBAND3_gain", "EQ2.MidHigh.Gain", .peqGain, 100, -180, 180, 0, 1, 10),
        r(50, "PARAM_CH2_EQBAND3_q", "EQ2.MidHigh.Q", .peqQ, 1, 0, 40, 0, 1, 1000),
        r(51, "PARAM_CH2_EQBAND4_type", "EQ2.High.Type", .peqType, 1000, 0, 4, 0, 1, 1),
        r(52, "PARAM_CH2_EQBAND4_frequency", "EQ2.High.Freq", .peqFrequency, 1, 0, 68, 0, 1, 1000),
        r(53, "PARAM_CH2_EQBAND4_gain", "EQ2.High.Gain", .peqGain, 100, -180, 180, 0, 1, 10),
        r(54, "PARAM_CH2_EQBAND4_q", "EQ2.High.Q", .peqQ, 1, 0, 40, 0, 1, 1000),
        r(55, "PARAM_Reverb_revTime", "Rev.RevTime", .revRevTime, 100, 3, 300, 28, 1, 1),
        r(56, "PARAM_Reverb_diffusion", "Rev.Diffusion", .dummy, 1000, 0, 10, 10, 1, 1),
        r(57, "PARAM_Reverb_hpf", "Rev.HPF CUT", .peqFrequency, 1, 0, 104, 0, 1, 1000),
        r(58, "PARAM_Reverb_lpf", "Rev.LPF CUT", .peqFrequency, 1, 0, 42, 0, 1, 1000),
        r(59, "PARAM_Reverb_revDelay", "Rev.RevDelay", .revDelay, 100, 1, 993, 32, 1, 1),
        r(60, "PARAM_Reverb_density", "Rev.Density", .dummy, 1000, 0, 4, 4, 1, 1),
        r(61, "PARAM_Reverb_erBalance", "Rev.E/R balance", .dummy, 1000, 1, 127, 99, 1, 1),
        r(62, "PARAM_Reverb_initialDelay", "Rev.InitialDelay", .revDelay, 100, 1, 993, 158, 1, 1),
        r(63, "PARAM_Reverb_highDamp", "Rev.HighDump", .dummy, 1000, 1, 8, 7, 1, 1),
        r(64, "PARAM_Reverb_fbLevel", "Rev.F/B Level", .dummy, 1000, 59, 69, 64, 1, 1),
        r(65, "PARAM_Effect_OutputLevel", "Rev.OutputLevel", .dummy, 1000, -124, 0, 0, 1, 1),
        r(66, "PARAM_CH2_AmpSimOn", "Amp.On", .onOff, 1000, 0, 1, 0, 1, 1),
        r(67, "PARAM_Amp_highLow", "Amp.High", .onOff, 1000, 0, 1, 0, 1, 1),
        r(68, "PARAM_Amp_gain", "Amp.Gain", .dummy, 1000, 0, 100, 0, 1, 1),
        r(69, "PARAM_Amp_master", "Amp.Master", .dummy, 1000, 0, 100, 0, 1, 1),
        r(70, "PARAM_Amp_treble", "Amp.Treble", .dummy, 1000, 0, 100, 0, 1, 1),
        r(71, "PARAM_Amp_middle", "Amp.Middle", .dummy, 1000, 0, 100, 0, 1, 1),
        r(72, "PARAM_Amp_bass", "Amp.Bass", .dummy, 1000, 0, 100, 0, 1, 1),
        r(73, "PARAM_Amp_presence", "Amp.Presence", .dummy, 1000, 0, 78, 0, 1, 1),
        r(74, "PARAM_Amp_outputLevel", "Amp.OutputLevel", .dummy, 1000, 0, 127, 0, 1, 1),
        r(75, "PARAM_CH1_CompEqOn", "CompEQ.On", .onOff, 1000, 0, 1, 0, 1, 1),
        r(76, "PARAM_CH1_EffectSendOn", "Effect1.On", .onOff, 1000, 0, 1, 0, 1, 1),
        r(77, "PARAM_CH2_EffectSendOn", "Effect2.On", .onOff, 1000, 0, 0, 0, 0, 1),
        r(78, "PARAM_CH1_OutputLevel", "Ch1OutputLevel", .onOff, 1, 0, 0, 0, 0, 1),
        r(79, "PARAM_CH2_OutputLevel", "Ch2OutputLevel", .onOff, 1, 0, 0, 0, 0, 1),
        r(80, "PARAM_Reverb_DryWet", "Rev.Dry/Wet", .level, 1000, -141, 0, 0, 1, 1),
        r(81, "PARAM_FootSwitchFunction", nil, .dummy, 1000, 0, 2, 0, 1, 1),
    ]
    public static let meters: [(id: Int, name: String)] = [
        (0, "METER_DUMMY"),
        (1, "METER_CH1_Input"),
        (2, "METER_CH2_Input"),
        (3, "METER_CH1_CompGR"),
        (4, "METER_CH2_CompGR"),
        (5, "METER_CH1_Output"),
        (6, "METER_CH2_Output"),
        (7, "METER_Effect_L"),
        (8, "METER_Effect_R"),
        (9, "METER_MasterOut_L"),
        (10, "METER_MasterOut_R"),
        (11, "METER_CH1_Output_AG01"),
        (12, "METER_Max"),
    ]
    public static let paramMax = 82
    public static let idCompEQOn = 75
    public static let idByQml: [String: Int] = Dictionary(uniqueKeysWithValues: table.map { ($0.qmlName, $0.id) })
    public static let idByKey: [String: Int] = Dictionary(uniqueKeysWithValues: table.compactMap { r in r.csvKey.map { ($0, r.id) } })

    // ------------------------------------------------------------------------------------------ Python-semantics helpers
    /// Python sequence index: negative values count from the end; nil where Python raises IndexError.
    @inline(__always) public static func pyIndex(_ i: Int, _ n: Int) -> Int? {
        let j = i < 0 ? i + n : i
        return j >= 0 && j < n ? j : nil
    }
    /// Python `int(float)`: truncation; nil for NaN / infinity (Python raises) and outside the Int64 range.
    @inline(__always) public static func pyInt(_ d: Double) -> Int? {
        guard d.isFinite, d > -9.3e18, d < 9.2e18 else { return nil }
        return Int(d)
    }
    /// Python `min(a, b)` / `max(a, b)`: the first argument wins ties (matters for signed zero).
    @inline(__always) static func pyMin(_ a: Double, _ b: Double) -> Double { b < a ? b : a }
    @inline(__always) static func pyMax(_ a: Double, _ b: Double) -> Double { b > a ? b : a }
    /// C integer division / remainder (truncation toward zero).
    @inline(__always) public static func cdiv(_ a: Int, _ b: Int) -> Int { a / b }
    @inline(__always) public static func cmod(_ a: Int, _ b: Int) -> Int { a - cdiv(a, b) * b }

    /// Row of a parameter id with Python tuple indexing; nil where Python raises.
    @inline(__always) public static func row(_ pid: Int) -> Row? {
        guard let i = pyIndex(pid, table.count) else { return nil }
        return table[i]
    }

    // ------------------------------------------------------------------------------------------ stored <-> CSV text
    private static let pySpace: Set<UInt32> = {
        var s: Set<UInt32> = [0x20, 0x85, 0xA0, 0x1680, 0x2028, 0x2029, 0x202F, 0x205F, 0x3000]
        for c in 0x09...0x0D { s.insert(UInt32(c)) }
        for c in 0x1C...0x1F { s.insert(UInt32(c)) }
        for c in 0x2000...0x200A { s.insert(UInt32(c)) }
        return s
    }()
    @inline(__always) static func isDigit(_ c: UInt32) -> Bool { c >= 48 && c <= 57 }

    /// Correctly rounded, locale-independent conversion of an already validated ASCII number text.
    static func cStrtod(_ ascii: [UInt32]) -> Double {
        var v = String.UnicodeScalarView()
        for c in ascii { v.append(Unicode.Scalar(c)!) }
        let str = String(v)
        if let d = Double(str) { return d }
        return str.withCString { Foundation.strtod($0, nil) }
    }

    /// ASCII digit value of a Unicode decimal digit (category Nd), as Python's float() / re `\d` accept them.
    static func decimalDigit(_ c: UInt32) -> UInt32? {
        if isDigit(c) { return c }
        guard c > 127, let u = Unicode.Scalar(c), u.properties.generalCategory == .decimalNumber,
              let v = u.properties.numericValue, v >= 0, v <= 9 else { return nil }
        return 48 + UInt32(v)
    }

    /// Python `float(str)`: surrounding whitespace, single underscores between digits, inf / infinity / nan.
    /// nil where Python raises ValueError. As in CPython, a string with any non-ASCII character first has its
    /// non-ASCII spaces and decimal digits mapped to ASCII; only space, \t \n \v \f \r are then stripped.
    public static func pyFloat(_ text: String) -> Double? {
        var s = text.unicodeScalars.map { $0.value }
        if s.contains(where: { $0 > 127 }) {
            s = s.map { c in c <= 127 ? c : (pySpace.contains(c) ? 32 : (decimalDigit(c) ?? 63)) }
        }
        @inline(__always) func sp(_ c: UInt32) -> Bool { c == 32 || (c >= 9 && c <= 13) }
        while let l = s.last, sp(l) { s.removeLast() }
        var start = 0
        while start < s.count, sp(s[start]) { start += 1 }
        s = Array(s[start...])
        if s.contains(95) {                              // '_' must sit between two digits
            var out = [UInt32](), prev: UInt32 = 0
            for c in s {
                if c == 95 {
                    if !isDigit(prev) { return nil }
                } else {
                    out.append(c)
                    if prev == 95 && !isDigit(c) { return nil }
                }
                prev = c
            }
            if prev == 95 { return nil }
            s = out
        }
        let n = s.count
        var i = 0
        if i < n, s[i] == 43 || s[i] == 45 { i += 1 }
        let lower = s[i...].map { $0 >= 65 && $0 <= 90 ? $0 + 32 : $0 }
        if lower == [105, 110, 102] || lower == [105, 110, 102, 105, 110, 105, 116, 121] || lower == [110, 97, 110] {
            return cStrtod(s)
        }
        var digits = 0
        while i < n, isDigit(s[i]) { i += 1; digits += 1 }
        if i < n, s[i] == 46 {
            i += 1
            while i < n, isDigit(s[i]) { i += 1; digits += 1 }
        }
        if digits == 0 { return nil }
        if i < n, s[i] == 101 || s[i] == 69 {
            i += 1
            if i < n, s[i] == 43 || s[i] == 45 { i += 1 }
            var ed = 0
            while i < n, isDigit(s[i]) { i += 1; ed += 1 }
            if ed == 0 { return nil }
        }
        if i != n { return nil }
        return cStrtod(s)
    }

    /// Scene load: stored = (int)trunc((float)(float(text) * 1000.0)).
    /// nil where Python raises (unparsable text, NaN, infinity, float32 overflow) or the result exceeds Int64.
    public static func csvToStored(_ text: String) -> Int? {
        guard let d = pyFloat(text) else { return nil }
        return storedFromDouble(d)
    }
    /// int(_f32(v * 1000.0)); nil where Python raises or the result exceeds Int64.
    static func storedFromDouble(_ v: Double) -> Int? {
        let x = v * 1000.0
        let f = Float(x)
        if f.isInfinite && !x.isInfinite { return nil }       // struct.pack('<f') OverflowError
        return pyInt(Double(f))
    }

    /// Scene save: "%.3f" of stored / 1000.
    public static func storedToCsv(_ stored: Int) -> String { fmt3(Double(stored) / 1000.0) }
    static func fmt3(_ x: Double) -> String { String(format: "%.3f", x) }

    /// RascalModelBridge::value(): C integer division (truncates toward zero).
    public static func bridgeValue(_ pid: Int, _ stored: Int) -> Int? {
        guard let p = row(pid) else { return nil }
        return stored / p.scale
    }
    public static func bridgeToStored(_ pid: Int, _ v: Int) -> Int? {
        guard let p = row(pid) else { return nil }
        return v &* p.scale
    }

    // ------------------------------------------------------------------------------------------ display tables
    /// (raw mHz, text), 121 entries.
    public static let freqTable: [TableEntry] = [
        (20000, "20.0Hz"), (21200, "21.2Hz"), (22400, "22.4Hz"), (23600, "23.6Hz"), (25000, "25.0Hz"), (26500, "26.5Hz"),
        (28000, "28.0Hz"), (30000, "30.0Hz"), (31500, "31.5Hz"), (33500, "33.5Hz"), (35500, "35.5Hz"), (37500, "37.5Hz"),
        (40000, "40.0Hz"), (42500, "42.5Hz"), (45000, "45.0Hz"), (47500, "47.5Hz"), (50000, "50.0Hz"), (53000, "53.0Hz"),
        (56000, "56.0Hz"), (60000, "60.0Hz"), (63000, "63.0Hz"), (67000, "67.0Hz"), (71000, "71.0Hz"), (75000, "75.0Hz"),
        (80000, "80.0Hz"), (85000, "85.0Hz"), (90000, "90.0Hz"), (95000, "95.0Hz"), (100000, "100Hz"), (106000, "106Hz"),
        (112000, "112Hz"), (118000, "118Hz"), (125000, "125Hz"), (132000, "132Hz"), (140000, "140Hz"), (150000, "150Hz"),
        (160000, "160Hz"), (170000, "170Hz"), (180000, "180Hz"), (190000, "190Hz"), (200000, "200Hz"), (212000, "212Hz"),
        (224000, "224Hz"), (236000, "236Hz"), (250000, "250Hz"), (265000, "265Hz"), (280000, "280Hz"), (300000, "300Hz"),
        (315000, "315Hz"), (335000, "335Hz"), (355000, "355Hz"), (375000, "375Hz"), (400000, "400Hz"), (425000, "425Hz"),
        (450000, "450Hz"), (475000, "475Hz"), (500000, "500Hz"), (530000, "530Hz"), (560000, "560Hz"), (600000, "600Hz"),
        (630000, "630Hz"), (670000, "670Hz"), (710000, "710Hz"), (750000, "750Hz"), (800000, "800Hz"), (850000, "850Hz"),
        (900000, "900Hz"), (950000, "950Hz"), (1000000, "1.00kHz"), (1060000, "1.06kHz"), (1120000, "1.12kHz"), (1180000, "1.18kHz"),
        (1250000, "1.25kHz"), (1320000, "1.32kHz"), (1400000, "1.40kHz"), (1500000, "1.50kHz"), (1600000, "1.60kHz"), (1700000, "1.70kHz"),
        (1800000, "1.80kHz"), (1900000, "1.90kHz"), (2000000, "2.00kHz"), (2120000, "2.12kHz"), (2240000, "2.24kHz"), (2360000, "2.36kHz"),
        (2500000, "2.50kHz"), (2650000, "2.65kHz"), (2800000, "2.80kHz"), (3000000, "3.00kHz"), (3150000, "3.15kHz"), (3350000, "3.35kHz"),
        (3550000, "3.55kHz"), (3750000, "3.75kHz"), (4000000, "4.00kHz"), (4250000, "4.25kHz"), (4500000, "4.50kHz"), (4750000, "4.75kHz"),
        (5000000, "5.00kHz"), (5300000, "5.30kHz"), (5600000, "5.60kHz"), (6000000, "6.00kHz"), (6300000, "6.30kHz"), (6700000, "6.70kHz"),
        (7100000, "7.10kHz"), (7500000, "7.50kHz"), (8000000, "8.00kHz"), (8500000, "8.50kHz"), (9000000, "9.00kHz"), (9500000, "9.50kHz"),
        (10000000, "10.0kHz"), (10600000, "10.6kHz"), (11200000, "11.2kHz"), (11800000, "11.8kHz"), (12500000, "12.5kHz"), (13200000, "13.2kHz"),
        (14000000, "14.0kHz"), (15000000, "15.0kHz"), (16000000, "16.0kHz"), (17000000, "17.0kHz"), (18000000, "18.0kHz"), (19000000, "19.0kHz"),
        (20000000, "20.0kHz"),
    ]
    /// slice (first, last) of freqTable used by each frequency parameter
    public static let freqSlice: [Int: (first: Int, last: Int)] = [
        13: (0, 120), 40: (0, 120),
        17: (52, 120), 21: (52, 120), 25: (52, 120), 44: (52, 120), 48: (52, 120), 52: (52, 120),
        4: (0, 59), 31: (0, 59), 57: (0, 104), 58: (68, 110)]
    /// (raw Q*1000, text), 41 entries.
    public static let qTable: [TableEntry] = [
        (100, "0.1"), (110, "0.11"), (125, "0.125"), (140, "0.14"), (160, "0.16"), (180, "0.18"),
        (200, "0.2"), (220, "0.22"), (250, "0.25"), (280, "0.28"), (320, "0.32"), (350, "0.35"),
        (400, "0.4"), (450, "0.45"), (500, "0.5"), (560, "0.56"), (630, "0.63"), (700, "0.7"),
        (800, "0.8"), (900, "0.9"), (1000, "1.0"), (1100, "1.1"), (1250, "1.25"), (1400, "1.4"),
        (1600, "1.6"), (1800, "1.8"), (2000, "2.0"), (2200, "2.2"), (2500, "2.5"), (2800, "2.8"),
        (3200, "3.2"), (3500, "3.5"), (4000, "4.0"), (4500, "4.5"), (5000, "5.0"), (5600, "5.6"),
        (6300, "6.3"), (7000, "7.0"), (8000, "8.0"), (9000, "9.0"), (10000, "10.0"),
    ]
    public static let ratioInfText = "INF : 1"
    public static let ratioTable: [TableEntry] = [
        (1100, "1.1 : 1"), (1300, "1.3 : 1"), (1500, "1.5 : 1"), (1700, "1.7 : 1"), (2000, "2.0 : 1"),
        (2500, "2.5 : 1"), (3000, "3.0 : 1"), (3500, "3.5 : 1"), (4000, "4.0 : 1"), (5000, "5.0 : 1"),
        (6000, "6.0 : 1"), (8000, "8.0 : 1"), (10000, "10.0 : 1"), (20000, "20.0 : 1"), (999999, ratioInfText)]
    public static let peqTypeText = ["Preak / Dip", "Low Shelv", "High Shelv", "High Pass", "Low Pass"]   // spelling as in the binary

    private static let freqSliceTables: [Int: [TableEntry]] = {
        var d = [Int: [TableEntry]]()
        for (pid, s) in freqSlice { d[pid] = Array(freqTable[s.first...s.last]) }
        return d
    }()

    /// Display table of a PEQFrequency / PEQQ parameter. nil for other parameters and where Python raises.
    public static func tableFor(_ pid: Int) -> [TableEntry]? {
        guard let p = row(pid) else { return nil }
        if p.expr == .peqFrequency { return freqSliceTables[pid] }
        if p.expr == .peqQ { return qTable }
        return nil
    }

    static func snapDown(_ table: [TableEntry], _ raw: Int) -> Int {
        var idx = 0
        for (i, e) in table.enumerated() where e.raw <= raw { idx = i }
        return idx
    }

    // ------------------------------------------------------------------------------------------ expressions
    static func string(_ expr: Expr, _ v: Int) -> String? {
        switch expr {
        case .dummy, .value: return "\(v)"
        case .onOff: return v != 0 ? "ON" : "OFF"
        case .level: return v <= -141 ? "-INF" : "\(v)dB"
        case .pan: return v == 0 ? "C" : (v < 0 ? "L\(-v)" : "R\(v)")
        case .compThreshold: return "\(v)dB"
        case .compAttack, .compRelease: return "\(v)ms"
        case .peqType: return v >= 0 && v <= 4 ? peqTypeText[v] : peqTypeText[0]
        case .peqGain:
            if v == 0 { return "0dB" }
            let a = v < 0 ? -v : v
            return "\(v < 0 ? "-" : "")\(a / 10).\(a % 10)dB"
        case .revRevTime: return "\(cdiv(v, 10)).\(cmod(v, 10))s"
        case .revDelay: return "\(cdiv(v, 10)).\(cmod(v, 10))ms"
        case .peqFrequency, .peqQ, .compRatio: return nil          // Python raises ValueError
        }
    }

    /// Expression::translate(v, type) for scalar (non table) expressions.
    public static func translate(_ pid: Int, _ v: Int, _ type: ExprType = .number) -> Value? {
        guard let p = row(pid) else { return nil }
        if type == .string { return string(p.expr, v).map { .string($0) } }
        if type == .bool { return .bool(v != 0) }
        if p.expr == .onOff { return .int(v != 0 ? 1 : 0) }
        return .int(v)
    }

    /// Expression::value(bridgeValue, attribution, type): what YQParameterAccessor.value(type) returns.
    public static func exprValue(_ pid: Int, _ bridge: Int, _ type: ExprType = .number) -> Value? {
        guard let p = row(pid) else { return nil }
        if p.expr == .peqFrequency || p.expr == .peqQ {
            guard let t = tableFor(pid) else { return nil }
            let idx = snapDown(t, bridge)
            switch type {
            case .number: return .int(t[idx].raw)
            case .bool: return .bool(false)
            case .string: return .string(t[idx].text)
            case .index: return .int(idx)
            }
        }
        if p.expr == .compRatio {
            var idx = 0
            for (i, e) in ratioTable.enumerated() where e.raw == bridge { idx = i }
            if type == .bool { return .bool(idx != 0) }
            if type == .string { return .string(ratioTable[idx].text) }
            return .int(idx)
        }
        return translate(pid, bridge, type)
    }

    /// Expression::setValue(v, attribution, type): the bridge value handed to RascalModelBridge::setValue.
    /// nil where the original indexes out of bounds (Python returns None) and for a bad parameter id.
    public static func exprSetValue(_ pid: Int, _ v: Int, _ type: ExprType = .number) -> Int? {
        guard let p = row(pid) else { return nil }
        if p.expr == .peqFrequency || p.expr == .peqQ {
            guard let t = tableFor(pid) else { return nil }
            if type == .index { return v >= 0 && v < t.count ? t[v].raw : nil }
            if type == .number { return t[snapDown(t, v)].raw }
            return 0
        }
        if p.expr == .compRatio {
            return v >= 0 && v < ratioTable.count ? ratioTable[v].raw : ratioTable[0].raw
        }
        return v
    }

    enum Field { case initial, minimum, maximum }
    static func attrField(_ pid: Int, _ field: Field, _ type: ExprType) -> Value? {
        guard let p = row(pid) else { return nil }
        let raw = field == .initial ? p.initial : (field == .minimum ? p.min : p.max)
        if p.expr == .peqFrequency || p.expr == .peqQ {
            guard let t = tableFor(pid), let i = pyIndex(raw, t.count) else { return nil }
            switch type {
            case .number: return .int(t[i].raw)
            case .bool: return .bool(false)
            case .string: return .string(t[i].text)
            case .index: return .int(raw)
            }
        }
        if p.expr == .compRatio { return ratioAttr(raw, type) }
        return translate(pid, raw, type)
    }
    /// ExpressionCOMPRatio does not override initial/minimum/maximum: they go through translate(), which
    /// formats tenths, so minimum(STRING) is "0.0 : 1" and maximum(STRING) "1.4 : 1".
    static func ratioAttr(_ raw: Int, _ type: ExprType) -> Value {
        if type == .bool { return .bool(raw != 0) }
        if type == .string { return .string("\(cdiv(raw, 10)).\(cmod(raw, 10)) : 1") }
        return .int(raw)
    }
    public static func exprInitial(_ pid: Int, _ type: ExprType = .number) -> Value? { attrField(pid, .initial, type) }
    public static func exprMinimum(_ pid: Int, _ type: ExprType = .number) -> Value? { attrField(pid, .minimum, type) }
    public static func exprMaximum(_ pid: Int, _ type: ExprType = .number) -> Value? { attrField(pid, .maximum, type) }

    static func plain(_ v: Int, _ type: ExprType) -> Value {
        if type == .bool { return .bool(v != 0) }
        if type == .string { return .string("\(v)") }
        return .int(v)
    }
    public static func exprStep(_ pid: Int, _ type: ExprType = .number) -> Value? { row(pid).map { plain($0.step, type) } }
    public static func exprScaling(_ pid: Int, _ type: ExprType = .number) -> Value? { row(pid).map { plain($0.scaling, type) } }

    // ------------------------------------------------------------------------------------------ EQ limit tables
    public static let nFreq = 1025, nGain = 361, nQ = 41
    /// 1025-point log grid 20 Hz .. 20 kHz, each point rounded to 6 decimals (bundled as eq_ui_freq_grid.json).
    public static let freqGrid: [Double] = (AGResources.json("eq_ui_freq_grid.json") as! [NSNumber]).map { $0.doubleValue }
    public static let kFreqIndex: Double = 1024.0 / log(1000.0)
    /// DSP-side Q grid (note 0.12 / 1.2 where the display table says 0.125 / 1.25).
    public static let qGrid: [Double] = [
        0.1, 0.11, 0.12, 0.14, 0.16, 0.18, 0.2, 0.22, 0.25, 0.28, 0.32, 0.35, 0.4, 0.45, 0.5, 0.56, 0.63, 0.7,
        0.8, 0.9, 1.0, 1.1, 1.2, 1.4, 1.6, 1.8, 2.0, 2.2, 2.5, 2.8, 3.2, 3.5, 4.0, 4.5, 5.0, 5.6, 6.3, 7.0, 8.0,
        9.0, 10.0]
    /// (limit_set, default_freq, default_q, default_gain) for EQ bands 1..4 and the HPF ("band 5").
    public static let bandInit: [(limitSet: Int, freq: Double, q: Double, gain: Double)] = [
        (1, 125.0, 0.7, 0.0), (0, 1000.0, 0.7, 0.0), (0, 4000.0, 0.7, 0.0), (0, 10000.0, 0.7, 0.0), (1, 1000.0, 0.7071, 0.0)]
    public static let fltMin: Double = 1.17549435e-38

    struct Limits {
        var gain = [Int: [Int16]]()
        var q = [Int: [Int8]]()
        var slot = [Int: [Int]]()
        var raw = [String: Data]()
    }
    static let limits: Limits = {
        let meta = AGResources.json("eq_ui_limit_tables.json") as! [String: Any]
        let z = AGResources.data("eq_ui_limit_tables.bin.zlib")
        // zlib stream = 2 byte header + raw deflate + adler32
        let blob = try! NSData(data: z.subdata(in: 2..<z.count)).decompressed(using: .zlib) as Data
        var l = Limits()
        for (name, v) in meta["tables"] as! [String: [NSNumber]] {
            let off = v[0].intValue, size = v[1].intValue
            let raw = blob.subdata(in: off..<(off + size))
            l.raw[name] = raw
            if name.hasPrefix("gain") {
                var a = [Int16](repeating: 0, count: size / 2)
                raw.withUnsafeBytes { p in
                    for i in 0..<(size / 2) { a[i] = Int16(bitPattern: UInt16(p[2 * i]) | (UInt16(p[2 * i + 1]) << 8)) }
                }
                l.gain[Int(name.dropFirst(4))!] = a
            } else {
                l.q[Int(name.dropFirst(1))!] = raw.map { Int8(bitPattern: $0) }
            }
        }
        for (k, v) in meta["slot"] as! [String: [NSNumber]] { l.slot[Int(k)!] = v.map { $0.intValue } }
        return l
    }()
    /// Raw bytes of one limit table ("gain4", "q11", ...), for verification.
    public static func limitTableBytes(_ name: String) -> Data? { limits.raw[name] }
    public static var limitTableNames: [String] { limits.raw.keys.sorted() }

    static func slot(_ eqType: Int, _ band: Int) -> Int? {
        let t = eqType >= 1 && eqType <= 4 ? eqType : 0
        guard let b = pyIndex(band, bandInit.count) else { return nil }
        return limits.slot[bandInit[b].limitSet]![t]
    }

    /// (lo, hi) gain indices allowed at (q index, freq index); lo < 0 means "nothing allowed".
    public static func gainLimits(_ eqType: Int, _ band: Int, _ qi: Int, _ fi: Int) -> (lo: Int, hi: Int)? {
        guard let s = slot(eqType, band), let t = limits.gain[s] else { return nil }
        let o = (qi * nFreq + fi) * 2
        guard let a = pyIndex(o, t.count), let b = pyIndex(o + 1, t.count) else { return nil }
        return (Int(t[a]), Int(t[b]))
    }
    public static func qLimits(_ eqType: Int, _ band: Int, _ fi: Int, _ gi: Int) -> (lo: Int, hi: Int)? {
        guard let s = slot(eqType, band), let t = limits.q[s] else { return nil }
        let o = (fi * nGain + gi) * 2
        guard let a = pyIndex(o, t.count), let b = pyIndex(o + 1, t.count) else { return nil }
        return (Int(t[a]), Int(t[b]))
    }

    public static func freqIndex(_ f: Double) -> Int? {
        if f >= 20000.0 { return 1024 }
        if f <= 20.0 { return 0 }
        return pyInt(log(f * 0.05) * kFreqIndex + 0.5)
    }
    public static func gainIndex(_ g: Double) -> Int? {
        if g >= 18.0 { return 360 }
        if g <= -18.0 { return 0 }
        return pyInt((g + 18.0) * 10.0 + 0.5)
    }
    /// eqLimit_GetQIndex: nearest entry of qGrid, ties go to the upper entry.
    public static func qIndex(_ q: Double) -> Int {
        if q >= 10.0 { return 40 }
        if q <= 0.01 { return 0 }
        var hi = 1
        while q >= qGrid[hi] { hi += 1 }
        let lo = hi - 1
        return (q - qGrid[lo]) < (qGrid[hi] - qGrid[lo]) * 0.5 ? lo : hi
    }

    /// normalizeEQQ(f, g, &q, type, ch, band) -> (ok, q).
    public static func normalizeEQQ(_ f: Double, _ g: Double, _ qIn: Double, _ eqType: Int, _ band: Int) -> (ok: Bool, q: Double)? {
        var q = qIn
        if eqType != 0 {
            guard let b = pyIndex(band, bandInit.count) else { return nil }
            q = bandInit[b].q
        }
        guard let fi = freqIndex(f), let gi = gainIndex(g), let (lo, hi) = qLimits(eqType, band, fi, gi) else { return nil }
        if lo < 0 { return (false, q) }
        guard let h = pyIndex(hi, qGrid.count), let l = pyIndex(lo, qGrid.count) else { return nil }
        return (true, pyMin(qGrid[h], pyMax(qGrid[l], q)))
    }

    /// normalizeEQGain(f, &g, q, type, ch, band) -> (ok, g).
    public static func normalizeEQGain(_ f: Double, _ gIn: Double, _ q: Double, _ eqType: Int, _ band: Int) -> (ok: Bool, g: Double)? {
        var g = gIn
        if eqType == 3 || eqType == 4 {
            guard let b = pyIndex(band, bandInit.count) else { return nil }
            g = bandInit[b].gain
        }
        guard let fi = freqIndex(f), let (lo, hi) = gainLimits(eqType, band, qIndex(q), fi) else { return nil }
        if lo < 0 { return (false, g) }
        return (true, pyMin(Double(hi) * 0.1 - 18.0, pyMax(Double(lo) * 0.1 - 18.0, g)))
    }

    /// normalizeEQFrequency(&f, gain, q, type, ch, band, previous) -> (ok, f).
    public static func normalizeEQFrequency(_ f: Double, _ g: Double, _ q: Double, _ eqType: Int, _ band: Int,
                                            prev: Double = 0.0) -> (ok: Bool, f: Double)? {
        let qi = qIndex(q)
        guard let gi = gainIndex(g), let fi = freqIndex(f), let s = slot(eqType, band), let t = limits.gain[s] else { return nil }
        @inline(__always) func valid(_ i: Int) -> Bool {
            let o = (qi * nFreq + i) * 2
            return Int(t[o]) <= gi && gi <= Int(t[o + 1])
        }
        if valid(fi) { return (true, f) }
        if prev > fltMin {
            if f >= prev && fi > 0 {
                var i = fi - 1
                while i >= 0 {
                    if valid(i) { return (true, freqGrid[i]) }
                    i -= 1
                }
            }
            if fi > 1023 { return (false, f) }
            var i = fi + 1
            while i < nFreq {
                if valid(i) { return (true, freqGrid[i]) }
                i += 1
            }
            return (false, f)
        }
        var d = 1
        while fi - d >= 0 || fi + d < nFreq {
            if fi + d < nFreq && valid(fi + d) { return (true, freqGrid[fi + d]) }
            if fi - d >= 0 && valid(fi - d) { return (true, freqGrid[fi - d]) }
            d += 1
        }
        return (false, f)
    }

    /// normalizeEQParametersFromFilterType(&f, &g, &q, type, ch, band) -> (f, g, q) (always succeeds).
    public static func normalizeEQFromType(_ f: Double, _ g: Double, _ q: Double, _ eqType: Int, _ band: Int)
        -> (f: Double, g: Double, q: Double)? {
        guard let rq = normalizeEQQ(f, g, q, eqType, band) else { return nil }
        if rq.ok { return (f, g, rq.q) }
        guard let rg = normalizeEQGain(f, g, rq.q, eqType, band) else { return nil }
        if rg.ok { return (f, rg.g, rq.q) }
        guard let rf = normalizeEQFrequency(f, rg.g, rq.q, eqType, band, prev: 0.0) else { return nil }
        if rf.ok { return (rf.f, rg.g, rq.q) }
        guard let b = pyIndex(band, bandInit.count) else { return nil }
        return (bandInit[b].freq, bandInit[b].gain, bandInit[b].q)
    }

    // ------------------------------------------------------------------------------------------ EQ band ids, rounding
    /// channel 0/1, band 0..3 -> (type_id, freq_id, gain_id, q_id). Python tuple indexing on channel.
    public static func eqBandIDs(_ channel: Int, _ band: Int) -> (type: Int, freq: Int, gain: Int, q: Int)? {
        guard let c = pyIndex(channel, 2) else { return nil }
        let base = [12, 39][c] + band * 4
        return (base, base + 1, base + 2, base + 3)
    }
    enum EQRole { case type, freq, gain, q }
    static let eqRole: [Int: (role: EQRole, ch: Int, band: Int)] = {
        var d = [Int: (role: EQRole, ch: Int, band: Int)]()
        for ch in 0..<2 {
            for b in 0..<4 {
                let ids = eqBandIDs(ch, b)!
                d[ids.type] = (.type, ch, b); d[ids.freq] = (.freq, ch, b); d[ids.gain] = (.gain, ch, b); d[ids.q] = (.q, ch, b)
            }
        }
        return d
    }()

    public static let dirtyUI = 8        // mask used by agdsp_setParameter
    public static let dirtyLoad = 3      // mask used by agdsp_loadScene

    /// RascalModelBridge::roundDownFreq (used only for the value passed to observers).
    public static func roundDownFreq(_ v: Int) -> Int {
        if v > 18999999 { return 19000000 }                    // sic: 20 kHz is never returned
        var r = 20000
        for e in freqTable[..<119] where e.raw <= v { r = e.raw }
        return r
    }
    public static func roundUpFreq(_ v: Int) -> Int {
        for e in freqTable[..<119] where e.raw >= v { return e.raw }
        return 19000000
    }
    public static func roundDownQ(_ v: Int) -> Int {
        if v > 8999 { return 9000 }                            // sic: 10.0 is never returned
        var r = 100
        for e in qTable[..<39] where e.raw <= v { r = e.raw }
        return r
    }
    public static func roundUpQ(_ v: Int) -> Int {
        for e in qTable[..<39] where e.raw >= v { return e.raw }
        return 9000
    }

    // ------------------------------------------------------------------------------------------ compressor interlock
    /// RascalModelBridge::normalizeCompValues(id, bridgeValue), wired to CompLevels' normalisers as described in
    /// dsp-comp-levels.md section 3. Returns true when the write was handled here (replaced or vetoed).
    ///
    /// Not part of the Python reference (which only has the `normalize_comp` hook). Choices made where the spec
    /// is silent: an unknown stored ratio means "no change" (generic write follows); a failed search vetoes the
    /// write (observers are told to re-read), like a vetoed EQ frequency edit.
    public static func normalizeCompValues(_ store: ParameterStore, _ pid: Int, _ v: Int) -> Bool {
        let thrId: Int
        if pid >= 6 && pid <= 8 { thrId = 6 } else if pid >= 33 && pid <= 35 { thrId = 33 } else { return false }
        let ratioId = thrId + 1, gainId = thrId + 2
        let val = store.values
        func ratioIndex(_ raw: Int) -> Int? { ratioTable.firstIndex { $0.raw == raw } }
        let thrIdx = cdiv(val[thrId], 1000) + 60
        let res: CompLevels.Normalized
        var failText: String? = nil
        if pid == thrId {
            guard let ri = ratioIndex(val[ratioId]) else { store.log.append("no found ratio index"); return false }
            res = CompLevels.normalizeCompThreshold(ratioIdx: ri, gainMdb: val[gainId], thrDB: v)
            failText = "fail to normalize COMP threshold"
        } else if pid == ratioId {
            guard let ri = ratioIndex(v) else { store.log.append("no found ratio index"); return false }
            res = CompLevels.normalizeCompRatio(thrIdx: thrIdx, gainMdb: val[gainId], ratioIdx: ri)
            failText = "invalid COMP ratio setting"
        } else {
            guard let ri = ratioIndex(val[ratioId]) else { store.log.append("no found ratio index"); return false }
            res = CompLevels.normalizeCompGain(ratioIdx: ri, thrIdx: thrIdx, gainMdb: v &* 100)
        }
        if res.status != 0 {
            if let t = failText { store.log.append(t) }
            store.onChanged(pid)
            return true
        }
        if res.changed, let nv = res.value {
            store.setStored(pid, nv)
            store.onChanged(pid)
            return true
        }
        return false
    }

    // ------------------------------------------------------------------------------------------ UI facade
    /// Display string of a stored value (the STRING expression). "" for an invalid id.
    public static func text(_ id: Int, stored: Int32) -> String {
        guard id >= 0 && id < paramMax, let b = bridgeValue(id, Int(stored)) else { return "" }
        return exprValue(id, b, .string)?.stringValue ?? ""
    }

    /// The stored values the original ends up writing for one UI edit `setValue(id, bridgeValue)`: after EQ
    /// normalisation and the compressor interlock. Only ids whose stored value changes are returned, plus
    /// CompEQ.On (75) always when it is the edited id. An empty result means the edit was vetoed or is a no-op.
    public static func write(id: Int, bridgeValue: Int, values: [Int32]) -> [Int: Int32] {
        guard id >= 0 && id < paramMax else { return [:] }
        let st = ParameterStore()
        for i in 0..<Swift.min(paramMax, values.count) { st.values[i] = Int(values[i]) }
        st.normalizeComp = normalizeCompValues
        let before = st.values
        st.setValue(id, bridgeValue)
        var out = [Int: Int32]()
        for i in 0..<paramMax where st.values[i] != before[i] { out[i] = Int32(clamping: st.values[i]) }
        if id == idCompEQOn { out[id] = Int32(clamping: st.values[id]) }
        return out
    }

    // --- index-based entry points (every control as an integer slider over the INDEX expression type)
    /// minimum...maximum of the INDEX expression type (table position for frequency / Q / ratio, the plain
    /// integer steps for the others). min...min when max < min or the id is invalid (0...0).
    public static func indexRange(_ id: Int) -> ClosedRange<Int> {
        guard id >= 0 && id < paramMax, let lo = exprMinimum(id, .index)?.intValue else { return 0...0 }
        let hi = exprMaximum(id, .index)?.intValue ?? lo
        return hi < lo ? lo...lo : lo...hi
    }
    /// exprValue(id, bridgeValue(stored), INDEX), clamped into indexRange.
    public static func index(_ id: Int, stored: Int32) -> Int {
        let r = indexRange(id)
        guard id >= 0 && id < paramMax, let b = bridgeValue(id, Int(stored)),
              let v = exprValue(id, b, .index)?.intValue else { return r.lowerBound }
        return Swift.min(r.upperBound, Swift.max(r.lowerBound, v))
    }
    /// exprInitial(id, INDEX), clamped into indexRange.
    public static func initialIndex(_ id: Int) -> Int {
        let r = indexRange(id)
        guard id >= 0 && id < paramMax, let v = exprInitial(id, .index)?.intValue else { return r.lowerBound }
        return Swift.min(r.upperBound, Swift.max(r.lowerBound, v))
    }
    /// Display string for a control position: exprValue(exprSetValue(index, INDEX), STRING). "" when the index
    /// is outside the table or the id is invalid.
    public static func text(_ id: Int, index: Int) -> String {
        guard id >= 0 && id < paramMax, let b = exprSetValue(id, index, .index) else { return "" }
        return exprValue(id, b, .string)?.stringValue ?? ""
    }
    /// Like `write(id:bridgeValue:values:)`, with the input passed through exprSetValue(id, index, INDEX) as the
    /// original's accessor does for an INDEX-typed control. Empty when the index is outside the table.
    public static func write(id: Int, index: Int, values: [Int32]) -> [Int: Int32] {
        guard id >= 0 && id < paramMax, let b = exprSetValue(id, index, .index) else { return [:] }
        return write(id: id, bridgeValue: b, values: values)
    }

    /// The selectable (bridge value, text) entries of a table parameter (frequency slice, Q, ratio); nil otherwise.
    public static func choices(_ id: Int) -> [TableEntry]? {
        guard id >= 0 && id < paramMax else { return nil }
        if table[id].expr == .compRatio { return ratioTable }
        return tableFor(id)
    }

    /// Bridge-value minimum...maximum. For table parameters (frequency, Q, ratio) these are the bridge values of
    /// the first and last allowed table entry.
    public static func range(_ id: Int) -> ClosedRange<Int> {
        guard id >= 0 && id < paramMax else { return 0...0 }
        let p = table[id]
        let lo: Int, hi: Int
        switch p.expr {
        case .peqFrequency, .peqQ:
            lo = exprMinimum(id, .number)?.intValue ?? 0
            hi = exprMaximum(id, .number)?.intValue ?? 0
        case .compRatio:
            lo = exprSetValue(id, p.min, .index) ?? 0
            hi = exprSetValue(id, p.max, .index) ?? 0
        default:
            lo = p.min; hi = p.max
        }
        return lo <= hi ? lo...hi : hi...lo
    }

    /// Bridge value of the Attribution "initial" field (table entry for frequency / Q / ratio).
    public static func initial(_ id: Int) -> Int {
        guard id >= 0 && id < paramMax else { return 0 }
        let p = table[id]
        switch p.expr {
        case .peqFrequency, .peqQ: return exprInitial(id, .number)?.intValue ?? 0
        case .compRatio: return exprSetValue(id, p.initial, .index) ?? 0
        default: return p.initial
        }
    }
}

/// RascalParameterDB + the write semantics of RascalModelBridge::setValue / CGRascalApp::agdsp_setParameter.
///
/// `values[id]` are the stored ints (engineering value x 1000). `onTx()` is called where the original calls
/// SyncThread::syncRequest(); `onChanged(id)` where observers get onValueChanged. `normalizeComp` may be set to
/// `Params.normalizeCompValues` (or any (store, id, bridgeValue) -> Bool); default: not handled, as in the reference.
public final class ParameterStore {
    public var values = [Int](repeating: 0, count: Params.paramMax)
    public var dirty = [Int](repeating: 0, count: Params.paramMax)
    public var editedCh1 = false, editedCh2 = false, editedReverb = false
    public var normalizeComp: ((ParameterStore, Int, Int) -> Bool)? = nil
    public var onTx: () -> Void = {}
    public var onChanged: (Int) -> Void = { _ in }
    public var log = [String]()
    public init() {}

    private static let ch1Keys = Set(Scenes.sceneTypeKeys[4]!)
    private static let ch2Keys = Set(Scenes.sceneTypeKeys[8]!)
    private static let revKeys = Set(Scenes.sceneTypeKeys[11]!)

    /// RascalModelBridge::value
    public func value(_ pid: Int) -> Int? {
        guard let i = Params.pyIndex(pid, values.count) else { return nil }
        return Params.bridgeValue(pid, values[i])
    }

    /// RascalModelBridge::setValue(id, bridgeValue). Returns false where the Python reference raises (bad id).
    @discardableResult public func setValue(_ pid: Int, _ v: Int) -> Bool {
        if normalizeEQ(pid, v) { return true }
        if let nc = normalizeComp, nc(self, pid, v) { return true }
        guard let p = Params.row(pid) else { return false }
        return setStored(pid, v &* p.scale)
    }

    /// CGRascalApp::agdsp_setParameter(id, stored). Returns false where the Python reference raises (bad id).
    @discardableResult public func setStored(_ pid: Int, _ stored: Int) -> Bool {
        guard let i = Params.pyIndex(pid, values.count) else { return false }
        if pid != Params.idCompEQOn && values[i] == stored { return true }
        if pid > 81 { return true }
        if values[i] != stored {
            values[i] = stored
            dirty[i] |= Params.dirtyUI
        }
        let key = Params.table[i].csvKey
        if !editedCh1 && key != nil && ParameterStore.ch1Keys.contains(key!) {
            editedCh1 = true
        } else if !editedCh2 && key != nil && ParameterStore.ch2Keys.contains(key!) {
            editedCh2 = true
        } else if !editedReverb && key != nil && ParameterStore.revKeys.contains(key!) {
            editedReverb = true
        }
        if pid == Params.idCompEQOn { dirty[i] |= Params.dirtyUI }
        onTx()
        onChanged(pid)
        return true
    }

    /// RascalModelBridge::normalizeEQValues
    private func normalizeEQ(_ pid: Int, _ v: Int) -> Bool {
        guard let role = Params.eqRole[pid] else { return false }
        let band = role.band
        let ids = Params.eqBandIDs(role.ch, band)!
        if role.role == .type {
            let f = Double(values[ids.freq]) / 1000.0, g = Double(values[ids.gain]) / 1000.0, q = Double(values[ids.q]) / 1000.0
            guard let r = Params.normalizeEQFromType(f, g, q, v, band) else { return false }
            if r.f != f { setStored(ids.freq, Params.pyInt(r.f * 1000.0) ?? 0) }
            if r.g != g { setStored(ids.gain, Params.pyInt(r.g * 1000.0) ?? 0) }
            if r.q != q { setStored(ids.q, Params.pyInt(r.q * 1000.0) ?? 0) }
            return false                      // the type itself is then written generically
        }
        let eqType = Params.pyInt(Double(values[ids.type]) / 1000.0) ?? 0
        switch role.role {
        case .freq:
            let g = Double(values[ids.gain]) / 1000.0, q = Double(values[ids.q]) / 1000.0, prev = Double(values[ids.freq]) / 1000.0
            let f = Double(v) / 1000.0
            guard let r = Params.normalizeEQFrequency(f, g, q, eqType, band, prev: prev) else { return false }
            if !r.ok {
                log.append("freq: limited by Previous value")
                onChanged(pid)                // UI re-reads the unchanged value
                return true
            }
            if r.f == f { return false }
            setStored(ids.freq, Params.pyInt(r.f * 1000.0) ?? 0)
            onChanged(pid)
            return true
        case .q:
            let f = Double(values[ids.freq]) / 1000.0, g = Double(values[ids.gain]) / 1000.0
            let q = Double(v) / 1000.0
            guard let r = Params.normalizeEQQ(f, g, q, eqType, band) else { return false }
            if !r.ok {
                onChanged(pid)
                return true
            }
            if r.q == q { return false }
            setStored(ids.q, Params.pyInt(r.q * 1000.0) ?? 0)
            onChanged(pid)
            return true
        default:                              // gain: v is tenths of a dB
            let f = Double(values[ids.freq]) / 1000.0, q = Double(values[ids.q]) / 1000.0
            let g = Double(v) / 10.0
            guard let r = Params.normalizeEQGain(f, g, q, eqType, band) else { return false }
            if !r.ok {
                onChanged(pid)
                return true
            }
            if r.g == g { return false }
            setStored(ids.gain, Params.pyInt(r.g * 1000.0) ?? 0)
            onChanged(pid)
            return true
        }
    }
}
