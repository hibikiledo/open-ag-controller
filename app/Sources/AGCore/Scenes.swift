import Foundation

/// Scene / library CSV files and preset list helpers, ported from `spec/reference/params.py`.
/// Functions return nil where the Python reference returns None or raises.
public enum Scenes {
    // ------------------------------------------------------------------------------------------ tables
    /// CSV keys contained in each scene type (order = SceneDataFactory insertion order).
    public static let sceneTypeKeys: [Int: [String]] = [
        0: ["FXSend1", "Pan1", "HPF1.On", "HPF1.Frequency", "Comp1.On", "Comp1.Threshold", "Comp1.Ratio", "Comp1.Gain", "Comp1.Attack", "Comp1.Release", "EQ1.On", "EQ1.Low.Type", "EQ1.Low.Freq", "EQ1.Low.Gain", "EQ1.Low.Q", "EQ1.MidLow.Type", "EQ1.MidLow.Freq", "EQ1.MidLow.Gain", "EQ1.MidLow.Q", "EQ1.MidHigh.Type", "EQ1.MidHigh.Freq", "EQ1.MidHigh.Gain", "EQ1.MidHigh.Q", "EQ1.High.Type", "EQ1.High.Freq", "EQ1.High.Gain", "EQ1.High.Q", "FXSend2", "Pan2", "HPF2.On", "HPF2.Frequency", "Comp2.On", "Comp2.Threshold", "Comp2.Ratio", "Comp2.Gain", "Comp2.Attack", "Comp2.Release", "EQ2.On", "EQ2.Low.Type", "EQ2.Low.Freq", "EQ2.Low.Gain", "EQ2.Low.Q", "EQ2.MidLow.Type", "EQ2.MidLow.Freq", "EQ2.MidLow.Gain", "EQ2.MidLow.Q", "EQ2.MidHigh.Type", "EQ2.MidHigh.Freq", "EQ2.MidHigh.Gain", "EQ2.MidHigh.Q", "EQ2.High.Type", "EQ2.High.Freq", "EQ2.High.Gain", "EQ2.High.Q", "Rev.RevTime", "Rev.Diffusion", "Rev.HPF CUT", "Rev.LPF CUT", "Rev.RevDelay", "Rev.Density", "Rev.E/R balance", "Rev.InitialDelay", "Rev.HighDump", "Rev.F/B Level", "Rev.OutputLevel", "Amp.On", "Amp.High", "Amp.Gain", "Amp.Master", "Amp.Treble", "Amp.Middle", "Amp.Bass", "Amp.Presence", "Amp.OutputLevel", "CompEQ.On", "Effect1.On", "Effect2.On", "Ch1OutputLevel", "Ch2OutputLevel", "Rev.Dry/Wet", "Category", "ModelBitmap"],
        1: ["FXSend1", "Pan1", "HPF1.On", "HPF1.Frequency", "Comp1.On", "Comp1.Threshold", "Comp1.Ratio", "Comp1.Gain", "Comp1.Attack", "Comp1.Release", "EQ1.On", "EQ1.Low.Type", "EQ1.Low.Freq", "EQ1.Low.Gain", "EQ1.Low.Q", "EQ1.MidLow.Type", "EQ1.MidLow.Freq", "EQ1.MidLow.Gain", "EQ1.MidLow.Q", "EQ1.MidHigh.Type", "EQ1.MidHigh.Freq", "EQ1.MidHigh.Gain", "EQ1.MidHigh.Q", "EQ1.High.Type", "EQ1.High.Freq", "EQ1.High.Gain", "EQ1.High.Q", "FXSend2", "Pan2", "HPF2.On", "HPF2.Frequency", "Comp2.On", "Comp2.Threshold", "Comp2.Ratio", "Comp2.Gain", "Comp2.Attack", "Comp2.Release", "EQ2.On", "EQ2.Low.Type", "EQ2.Low.Freq", "EQ2.Low.Gain", "EQ2.Low.Q", "EQ2.MidLow.Type", "EQ2.MidLow.Freq", "EQ2.MidLow.Gain", "EQ2.MidLow.Q", "EQ2.MidHigh.Type", "EQ2.MidHigh.Freq", "EQ2.MidHigh.Gain", "EQ2.MidHigh.Q", "EQ2.High.Type", "EQ2.High.Freq", "EQ2.High.Gain", "EQ2.High.Q", "Rev.RevTime", "Rev.Diffusion", "Rev.HPF CUT", "Rev.LPF CUT", "Rev.RevDelay", "Rev.Density", "Rev.E/R balance", "Rev.InitialDelay", "Rev.HighDump", "Rev.F/B Level", "Rev.OutputLevel", "Amp.On", "Amp.High", "Amp.Gain", "Amp.Master", "Amp.Treble", "Amp.Middle", "Amp.Bass", "Amp.Presence", "Amp.OutputLevel", "CompEQ.On", "Effect1.On", "Effect2.On", "Rev.Dry/Wet", "Category", "ModelBitmap"],
        2: ["FXSend1", "Effect1.On", "Pan1", "HPF1.On", "HPF1.Frequency", "Comp1.On", "Comp1.Threshold", "Comp1.Ratio", "Comp1.Gain", "Comp1.Attack", "Comp1.Release", "EQ1.On", "EQ1.Low.Type", "EQ1.Low.Freq", "EQ1.Low.Gain", "EQ1.Low.Q", "EQ1.MidLow.Type", "EQ1.MidLow.Freq", "EQ1.MidLow.Gain", "EQ1.MidLow.Q", "EQ1.MidHigh.Type", "EQ1.MidHigh.Freq", "EQ1.MidHigh.Gain", "EQ1.MidHigh.Q", "EQ1.High.Type", "EQ1.High.Freq", "EQ1.High.Gain", "EQ1.High.Q", "Rev.RevTime", "Rev.Diffusion", "Rev.HPF CUT", "Rev.LPF CUT", "Rev.RevDelay", "Rev.Density", "Rev.E/R balance", "Rev.InitialDelay", "Rev.HighDump", "Rev.F/B Level", "Rev.Dry/Wet", "CompEQ.On", "Category", "ModelBitmap"],
        3: ["FXSend1", "Effect1.On", "Pan1", "HPF1.On", "HPF1.Frequency", "Comp1.On", "Comp1.Threshold", "Comp1.Ratio", "Comp1.Gain", "Comp1.Attack", "Comp1.Release", "EQ1.On", "EQ1.Low.Type", "EQ1.Low.Freq", "EQ1.Low.Gain", "EQ1.Low.Q", "EQ1.MidLow.Type", "EQ1.MidLow.Freq", "EQ1.MidLow.Gain", "EQ1.MidLow.Q", "EQ1.MidHigh.Type", "EQ1.MidHigh.Freq", "EQ1.MidHigh.Gain", "EQ1.MidHigh.Q", "EQ1.High.Type", "EQ1.High.Freq", "EQ1.High.Gain", "EQ1.High.Q", "Rev.RevTime", "Rev.Diffusion", "Rev.HPF CUT", "Rev.LPF CUT", "Rev.RevDelay", "Rev.Density", "Rev.E/R balance", "Rev.InitialDelay", "Rev.HighDump", "Rev.F/B Level", "Rev.Dry/Wet", "CompEQ.On", "Category", "ModelBitmap"],
        4: ["FXSend1", "Pan1", "HPF1.On", "HPF1.Frequency", "Comp1.On", "Comp1.Threshold", "Comp1.Ratio", "Comp1.Gain", "Comp1.Attack", "Comp1.Release", "EQ1.On", "EQ1.Low.Type", "EQ1.Low.Freq", "EQ1.Low.Gain", "EQ1.Low.Q", "EQ1.MidLow.Type", "EQ1.MidLow.Freq", "EQ1.MidLow.Gain", "EQ1.MidLow.Q", "EQ1.MidHigh.Type", "EQ1.MidHigh.Freq", "EQ1.MidHigh.Gain", "EQ1.MidHigh.Q", "EQ1.High.Type", "EQ1.High.Freq", "EQ1.High.Gain", "EQ1.High.Q", "Category", "ModelBitmap"],
        5: ["FXSend1", "Pan1", "HPF1.On", "HPF1.Frequency", "Comp1.On", "Comp1.Threshold", "Comp1.Ratio", "Comp1.Gain", "Comp1.Attack", "Comp1.Release", "EQ1.On", "EQ1.Low.Type", "EQ1.Low.Freq", "EQ1.Low.Gain", "EQ1.Low.Q", "EQ1.MidLow.Type", "EQ1.MidLow.Freq", "EQ1.MidLow.Gain", "EQ1.MidLow.Q", "EQ1.MidHigh.Type", "EQ1.MidHigh.Freq", "EQ1.MidHigh.Gain", "EQ1.MidHigh.Q", "EQ1.High.Type", "EQ1.High.Freq", "EQ1.High.Gain", "EQ1.High.Q", "Category", "ModelBitmap"],
        6: ["FXSend2", "Pan2", "HPF2.On", "HPF2.Frequency", "Comp2.On", "Comp2.Threshold", "Comp2.Ratio", "Comp2.Gain", "Comp2.Attack", "Comp2.Release", "EQ2.On", "EQ2.Low.Type", "EQ2.Low.Freq", "EQ2.Low.Gain", "EQ2.Low.Q", "EQ2.MidLow.Type", "EQ2.MidLow.Freq", "EQ2.MidLow.Gain", "EQ2.MidLow.Q", "EQ2.MidHigh.Type", "EQ2.MidHigh.Freq", "EQ2.MidHigh.Gain", "EQ2.MidHigh.Q", "EQ2.High.Type", "EQ2.High.Freq", "EQ2.High.Gain", "EQ2.High.Q", "Amp.On", "Amp.High", "Amp.Gain", "Amp.Master", "Amp.Treble", "Amp.Middle", "Amp.Bass", "Amp.Presence", "Amp.OutputLevel", "Category", "ModelBitmap"],
        7: ["FXSend2", "Pan2", "HPF2.On", "HPF2.Frequency", "Comp2.On", "Comp2.Threshold", "Comp2.Ratio", "Comp2.Gain", "Comp2.Attack", "Comp2.Release", "EQ2.On", "EQ2.Low.Type", "EQ2.Low.Freq", "EQ2.Low.Gain", "EQ2.Low.Q", "EQ2.MidLow.Type", "EQ2.MidLow.Freq", "EQ2.MidLow.Gain", "EQ2.MidLow.Q", "EQ2.MidHigh.Type", "EQ2.MidHigh.Freq", "EQ2.MidHigh.Gain", "EQ2.MidHigh.Q", "EQ2.High.Type", "EQ2.High.Freq", "EQ2.High.Gain", "EQ2.High.Q", "Amp.On", "Amp.High", "Amp.Gain", "Amp.Master", "Amp.Treble", "Amp.Middle", "Amp.Bass", "Amp.Presence", "Amp.OutputLevel", "Category", "ModelBitmap"],
        8: ["FXSend2", "Pan2", "HPF2.On", "HPF2.Frequency", "Comp2.On", "Comp2.Threshold", "Comp2.Ratio", "Comp2.Gain", "Comp2.Attack", "Comp2.Release", "EQ2.On", "EQ2.Low.Type", "EQ2.Low.Freq", "EQ2.Low.Gain", "EQ2.Low.Q", "EQ2.MidLow.Type", "EQ2.MidLow.Freq", "EQ2.MidLow.Gain", "EQ2.MidLow.Q", "EQ2.MidHigh.Type", "EQ2.MidHigh.Freq", "EQ2.MidHigh.Gain", "EQ2.MidHigh.Q", "EQ2.High.Type", "EQ2.High.Freq", "EQ2.High.Gain", "EQ2.High.Q", "Amp.On", "Amp.High", "Amp.Gain", "Amp.Master", "Amp.Treble", "Amp.Middle", "Amp.Bass", "Amp.Presence", "Amp.OutputLevel", "Category", "ModelBitmap"],
        9: ["FXSend2", "Pan2", "HPF2.On", "HPF2.Frequency", "Comp2.On", "Comp2.Threshold", "Comp2.Ratio", "Comp2.Gain", "Comp2.Attack", "Comp2.Release", "EQ2.On", "EQ2.Low.Type", "EQ2.Low.Freq", "EQ2.Low.Gain", "EQ2.Low.Q", "EQ2.MidLow.Type", "EQ2.MidLow.Freq", "EQ2.MidLow.Gain", "EQ2.MidLow.Q", "EQ2.MidHigh.Type", "EQ2.MidHigh.Freq", "EQ2.MidHigh.Gain", "EQ2.MidHigh.Q", "EQ2.High.Type", "EQ2.High.Freq", "EQ2.High.Gain", "EQ2.High.Q", "Amp.On", "Amp.High", "Amp.Gain", "Amp.Master", "Amp.Treble", "Amp.Middle", "Amp.Bass", "Amp.Presence", "Amp.OutputLevel", "Category", "ModelBitmap"],
        10: ["Rev.RevTime", "Rev.Diffusion", "Rev.HPF CUT", "Rev.LPF CUT", "Rev.RevDelay", "Rev.Density", "Rev.E/R balance", "Rev.InitialDelay", "Rev.HighDump", "Rev.F/B Level", "Effect1.On", "Effect2.On", "Rev.Dry/Wet", "Category", "ModelBitmap"],
        11: ["Rev.RevTime", "Rev.Diffusion", "Rev.HPF CUT", "Rev.LPF CUT", "Rev.RevDelay", "Rev.Density", "Rev.E/R balance", "Rev.InitialDelay", "Rev.HighDump", "Rev.F/B Level", "Rev.Dry/Wet", "Category", "ModelBitmap"],
        12: ["Rev.RevTime", "Rev.Diffusion", "Rev.HPF CUT", "Rev.LPF CUT", "Rev.RevDelay", "Rev.Density", "Rev.E/R balance", "Rev.InitialDelay", "Rev.HighDump", "Rev.F/B Level", "Rev.Dry/Wet", "Category", "ModelBitmap"],
    ]
    public static let sceneFilePrefix: [Int: String] = [
        0: "scene_system_", 1: "scene_user_",
        2: "ch1_easy_lib_system_", 3: "ch1_easy_lib_user_",
        4: "ch1_detail_lib_system_", 5: "ch1_detail_lib_user_",
        6: "ch2_easy_lib_system_", 7: "ch2_easy_lib_user_",
        8: "ch2_detail_lib_system_", 9: "ch2_detail_lib_user_",
        10: "rev_easy_lib_system_", 11: "rev_detail_lib_system_", 12: "rev_detail_lib_user_"]
    public static let sceneIsUser: [Int: Int] = [0: 0, 1: 1, 2: 0, 3: 1, 4: 0, 5: 1, 6: 0, 7: 1, 8: 0, 9: 1, 10: 0, 11: 0, 12: 1]
    public static let sceneDefaultName: [Int: String] = [
        1: "User Scene", 3: "CH1 easy libray", 5: "CH1 detail library", 7: "CH2 easy libray",
        9: "CH2 detail library", 12: "Rev detail library"]
    public static let modelBitmapDefault = 0xffffffff

    public static func sceneID(_ type: Int, _ index: Int) -> Int { (type << 16) | index }

    /// "<prefix>%02d.csv"; nil for an unknown scene type.
    public static func sceneFilename(_ type: Int, _ index: Int) -> String? {
        guard let p = sceneFilePrefix[type] else { return nil }
        let a = index.magnitude
        let digits = String(a)
        let body = index < 0 ? "-" + digits : (digits.count < 2 ? "0" + digits : digits)
        return p + body + ".csv"
    }

    // ------------------------------------------------------------------------------------------ strtod
    /// C strtod() prefix parse as modelled by the reference (`_strtod`): leading C whitespace, then the longest
    /// decimal / hex / inf / nan prefix; 0.0 when there is none. nil where the reference raises (hex overflow).
    public static func strtod(_ text: String) -> Double? {
        let all = text.unicodeScalars.map { $0.value }
        var st = 0
        while st < all.count, [0x20, 0x09, 0x0A, 0x0B, 0x0C, 0x0D].contains(all[st]) { st += 1 }
        let s = Array(all[st...])
        let n = s.count
        @inline(__always) func dig(_ i: Int) -> Bool { i < n && Params.decimalDigit(s[i]) != nil }      // re \d: Unicode Nd
        @inline(__always) func hex(_ i: Int) -> Bool {
            i < n && ((s[i] >= 48 && s[i] <= 57) || (s[i] >= 97 && s[i] <= 102) || (s[i] >= 65 && s[i] <= 70))   // ASCII only
        }
        @inline(__always) func lc(_ i: Int) -> UInt32 { i < n ? (s[i] >= 65 && s[i] <= 90 ? s[i] + 32 : s[i]) : 0 }
        func word(_ i: Int, _ w: String) -> Bool {
            var j = i
            for c in w.unicodeScalars { if lc(j) != c.value { return false }; j += 1 }
            return true
        }
        /// end of the match of the alternation starting at i, and whether it is the hex alternative
        func body(_ i: Int) -> (end: Int, isHex: Bool)? {
            // hex
            if i < n, s[i] == 48, lc(i + 1) == 120 {
                var j = i + 2
                var ok = false
                if hex(j) {
                    while hex(j) { j += 1 }
                    if j < n, s[j] == 46 { j += 1 }
                    while hex(j) { j += 1 }
                    ok = true
                } else if j < n, s[j] == 46, hex(j + 1) {
                    j += 1
                    while hex(j) { j += 1 }
                    ok = true
                }
                if ok {
                    if lc(j) == 112 {
                        var k = j + 1
                        if k < n, s[k] == 43 || s[k] == 45 { k += 1 }
                        if dig(k) { while dig(k) { k += 1 }; j = k }
                    }
                    return (j, true)
                }
            }
            // decimal
            var j = i
            var ok = false
            if dig(j) {
                while dig(j) { j += 1 }
                if j < n, s[j] == 46 { j += 1 }
                while dig(j) { j += 1 }
                ok = true
            } else if j < n, s[j] == 46, dig(j + 1) {
                j += 1
                while dig(j) { j += 1 }
                ok = true
            }
            if ok {
                if lc(j) == 101 {
                    var k = j + 1
                    if k < n, s[k] == 43 || s[k] == 45 { k += 1 }
                    if dig(k) { while dig(k) { k += 1 }; j = k }
                }
                return (j, false)
            }
            if word(i, "inf") { return (word(i + 3, "inity") ? i + 8 : i + 3, false) }
            if word(i, "nan") { return (i + 3, false) }
            return nil
        }
        var m: (end: Int, isHex: Bool)? = nil
        if n > 0, s[0] == 43 || s[0] == 45 { m = body(1) }
        if m == nil { m = body(0) }
        guard let mm = m else { return 0.0 }
        let m0 = Array(s[..<mm.end])
        if mm.isHex && m0.contains(where: { $0 > 127 }) { return nil }   // float.fromhex ValueError (non-ASCII exponent digit)
        let v = Params.cStrtod(m0.map { Params.decimalDigit($0) ?? $0 })
        if mm.isHex && v.isInfinite { return nil }             // float.fromhex OverflowError
        return v
    }

    // ------------------------------------------------------------------------------------------ CSV
    /// CSVSheet parser on the file content. Returns rows of cell texts padded to a rectangle, with the quirks
    /// of the original (presets-and-scenes.md 4.4). Works on Unicode scalars like the Python reference.
    public static func parseCSV(_ data: String) -> [[String]] {
        let d = Array(data.unicodeScalars)
        let n = d.count
        var rows = [[String]](), row = [String]()
        var pos = 0
        if n == 0 { return [] }
        enum Term { case comma, nl, eof }
        func str(_ a: ArraySlice<Unicode.Scalar>) -> String { var v = String.UnicodeScalarView(); v.append(contentsOf: a); return String(v) }
        while pos < n {
            var text: String
            var term: Term
            if d[pos] == "\"" {
                var i = pos + 1
                var out = [Unicode.Scalar]()
                while true {
                    if i >= n { term = .eof; break }
                    let c = d[i]
                    if c == "\"" {
                        if i + 1 >= n { term = .eof; i += 1; break }
                        let nxt = d[i + 1]
                        if nxt == "\"" { out.append("\""); i += 2; continue }
                        if nxt == "," { term = .comma; i += 2; break }
                        if nxt == "\n" { term = .nl; i += 2; break }
                        if nxt == "\r" {
                            if i + 2 < n && d[i + 2] == "\n" { term = .nl; i += 3 } else { term = .comma; i += 2 }
                            break
                        }
                        out.append("\"")
                        i += 1
                        continue
                    }
                    out.append(c)
                    i += 1
                }
                text = str(out[...])
                pos = i
            } else {
                var i = pos
                while i < n && d[i] != "," && d[i] != "\n" { i += 1 }
                var cell = d[pos..<i]
                if i >= n {
                    term = .eof; pos = i
                } else {
                    term = d[i] == "\n" ? .nl : .comma
                    pos = i + 1
                    if term == .nl, let l = cell.last, l == "\r" { cell = cell.dropLast() }
                }
                text = str(cell)
            }
            row.append(text)
            if term == .nl {
                rows.append(row); row = []
            } else if term == .eof {
                row.append("")          // quirk: extra empty cell when the file does not end with LF
                rows.append(row); row = []
            }
        }
        if !row.isEmpty { rows.append(row) }
        let width = rows.map { $0.count }.max() ?? 0
        return rows.map { $0 + [String](repeating: "", count: width - $0.count) }
    }

    /// SceneData: name, category, modelBitmap and the set parameters {csv key: stored int}. A key of the scene
    /// type that is missing from `params` is "unset" (Python None).
    public struct Scene: Equatable {
        public var type: Int
        public var name: String
        public var category: Int = 0
        public var modelBitmap: Int
        public var modelBitmapSet: Bool
        public var params: [String: Int] = [:]
        /// nil for an unknown scene type.
        public init?(type: Int) {
            guard sceneTypeKeys[type] != nil else { return nil }
            self.type = type
            name = sceneDefaultName[type] ?? ""
            modelBitmap = (type == 7 || type == 9) ? 6 : modelBitmapDefault
            modelBitmapSet = type == 7 || type == 9
        }
        /// Parameter keys of this scene type (without Category / ModelBitmap), in table order.
        public var keys: [String] { sceneTypeKeys[type]!.filter { $0 != "Category" && $0 != "ModelBitmap" } }
        /// Stored values by parameter id.
        public var valuesByID: [Int: Int32] {
            var d = [Int: Int32]()
            for (k, v) in params { if let id = Params.idByKey[k] { d[id] = Int32(clamping: v) } }
            return d
        }
    }

    /// int(v) & 0xffffffff with Python semantics; nil for NaN / infinity.
    static func u32(_ v: Double) -> Int? {
        guard v.isFinite else { return nil }
        var m = fmod(v.rounded(.towardZero), 4294967296.0)
        if m < 0 { m += 4294967296.0 }
        return Int(m)
    }

    /// SceneDataFile::load on file content. nil on error (not exactly two rows), for an unknown scene type, where
    /// the reference raises (NaN / infinite / float32-overflowing cell of a known key) and when a value exceeds Int64.
    public static func loadScene(_ type: Int, _ data: String) -> Scene? {
        guard var sc = Scene(type: type) else { return nil }
        let rows = parseCSV(data)
        if rows.count != 2 { return nil }
        let header = rows[0], values = rows[1]
        let keys = Set(sc.keys)
        var overflow = Set<String>()        // keys whose (latest) value does not fit Int64
        for (col, key) in header.enumerated() {
            if col == 0 {
                if key == ";Name" { sc.name = values[0] }
                continue
            }
            guard let v = strtod(values[col]) else { return nil }
            if key == "Category" {
                guard let c = u32(v) else { return nil }
                sc.category = c
            } else if key == "ModelBitmap" {
                guard let c = u32(v) else { return nil }
                sc.modelBitmap = c
                sc.modelBitmapSet = true
            } else if keys.contains(key) {
                let x = v * 1000.0
                let f = Float(x)
                if !f.isFinite { return nil }                   // reference raises (NaN, infinity, float32 overflow)
                if let s = Params.pyInt(Double(f)) {
                    sc.params[key] = s; overflow.remove(key)
                } else {
                    overflow.insert(key)
                }
            }
        }
        if !overflow.isEmpty { return nil }
        return sc
    }

    /// SceneDataFile::save -> file content.
    public static func saveScene(_ sc: Scene) -> String {
        let keys = sceneTypeKeys[sc.type]!.sorted { $0.utf8.lexicographicallyPrecedes($1.utf8) }
        var cells = [String]()
        for k in keys {
            if k == "Category" {
                cells.append(Params.fmt3(Double(sc.category)))
            } else if k == "ModelBitmap" {
                cells.append(sc.modelBitmapSet ? Params.fmt3(Double(sc.modelBitmap) / 1000.0) : "")
            } else if let v = sc.params[k] {
                cells.append(Params.fmt3(Double(v) / 1000.0))
            } else {
                cells.append("")
            }
        }
        var name = sc.name
        if name.unicodeScalars.contains(",") { name = "\"" + name + "\"" }
        return ";Name," + keys.joined(separator: ",") + "\n" + name + "," + cells.joined(separator: ",") + "\n"
    }

    /// agdsp_loadScene: copy every set parameter into the DB (dirty mask 3); unset keys leave the DB untouched.
    public static func applySceneToStore(_ sc: Scene, _ store: ParameterStore) {
        for key in sc.keys {
            guard let v = sc.params[key], let pid = Params.idByKey[key] else { continue }
            if store.values[pid] != v {
                store.values[pid] = v
                store.dirty[pid] |= Params.dirtyLoad
            }
        }
        if sc.type == 2 || sc.type == 4 {
            store.editedCh1 = false
        } else if sc.type == 6 || sc.type == 8 {
            store.editedCh2 = false
        } else if sc.type == 10 || sc.type == 11 {
            store.editedReverb = false
        }
    }

    /// agdsp_saveScene: copy the DB into a scene of the given type. nil for an unknown scene type.
    public static func sceneFromStore(_ type: Int, _ store: ParameterStore, name: String? = nil) -> Scene? {
        guard var sc = Scene(type: type) else { return nil }
        if let n = name { sc.name = n }
        for key in sc.keys {
            if let pid = Params.idByKey[key] { sc.params[key] = store.values[pid] }
        }
        return sc
    }

    // ------------------------------------------------------------------------------------------ preset list helpers
    public static let modelIDs: [String: Int] = ["AG01": 0, "AG03MK2": 1, "AG06MK2": 2, "AG03": 3, "AG06": 4]
    public static let modelNames = ["Yamaha AG01", "Yamaha AG03MK2", "Yamaha AG06MK2", "AG03", "AG06"]      // AGProduct.modelName
    public static let midiPortNames = ["AG01", "AG03MK2", "AG06MK2", "AG03", "AG06"]                       // AGProduct.midiPortName
    /// cached slots per scene type; others: none
    public static let sceneSlots: [Int: Int] = [0: 1, 1: 10, 2: 18, 4: 21, 8: 26, 11: 4]
    public static let currentSceneID = 0x10000
    public static let dataTypeSceneTypes: [Int: (system: Int, user: Int)] = [
        0: (0, 0), 1: (2, 3), 2: (4, 5), 3: (6, 7), 4: (8, 9), 5: (10, 12), 6: (11, 12)]
    /// prefix "qrc:/image/"
    public static let chCategoryImages = [
        "icon_ch_default_navy.svg", "icon_dynamic_navy.svg", "icon_condencer_navy.svg", "icon_headset_navy.svg",
        "icon_EG_navy.svg", "icon_AG_navy.svg", "icon_EB_navy.svg", "icon_user_navy.svg"]
    public static let revCategoryImages = [
        "icon_rev_default_navy.svg", "icon_hall_navy.svg", "icon_stage_navy.svg", "icon_room_navy.svg", "icon_user_navy.svg"]

    /// PresetList::toModelID: exact match on AGProduct.modelName; nil if unknown.
    public static func toModelID(_ modelName: String) -> Int? { modelNames.firstIndex(of: modelName) }

    /// (bitmap & (1 << modelID)) != 0; nil for a negative model id (Python raises).
    public static func modelVisible(_ modelBitmap: Int, _ modelID: Int) -> Bool? {
        if modelID < 0 { return nil }
        return (modelBitmap >> Swift.min(modelID, 63)) & 1 != 0
    }

    static func split(_ s: String) -> [String] {
        var parts = [String](), cur = String.UnicodeScalarView()
        for c in s.unicodeScalars {
            if c == "/" { parts.append(String(cur)); cur = String.UnicodeScalarView() } else { cur.append(c) }
        }
        parts.append(String(cur))
        return parts
    }

    /// PresetElement upperTitle / lowerTitle.
    public static func presetTitles(_ labelName: String) -> (upper: String, lower: String) {
        let p = split(labelName)
        return (p[0], p.count >= 2 ? p[1] : "")
    }
    public static func oneLineTitle(_ labelName: String) -> String {
        let (u, l) = presetTitles(labelName)
        return u + (!u.isEmpty && !l.isEmpty ? " / " : "") + l
    }

    static let vocal = ["Voice Low": 0, "Voice Middle": 1, "Voice High": 2]
    static let mic = ["Dynamic": 0, "Condenser": 1, "Headset": 2]
    static let content = ["Speech": 0, "Sing": 1]

    /// (vocal, microphone, content) of a ch1_easy preset name "Voice X/Content/Mic". nil where the original asserts.
    public static func simpleModeTriple(_ labelName: String) -> (vocal: Int, microphone: Int, content: Int)? {
        let p = split(labelName)
        guard p.count == 3, let v = vocal[p[0]], let m = mic[p[2]], let c = content[p[1]] else { return nil }
        return (v, m, c)
    }

    /// SimpleModePresetData::recall: index (in the model-filtered list) of the first match. nil when there is
    /// none, and also where the reference raises (an unparsable name before the first match).
    public static func simpleModeRecallIndex(_ elementNames: [String], vocal: Int, microphone: Int, content: Int) -> Int? {
        for (i, name) in elementNames.enumerated() {
            guard let t = simpleModeTriple(name) else { return nil }
            if t == (vocal, microphone, content) { return i }
        }
        return nil
    }

    // ------------------------------------------------------------------------------------------ facade
    /// The bundled factory presets of one scene type (file names per `sceneFilename`), in slot order.
    public static func factoryPresets(type: Int) -> [(index: Int, scene: Scene)] {
        guard sceneIsUser[type] == 0, let n = sceneSlots[type] else { return [] }
        let dir = AGResources.url("presets")
        var out = [(index: Int, scene: Scene)]()
        for i in 0..<n {
            guard let name = sceneFilename(type, i),
                  let data = try? Data(contentsOf: dir.appendingPathComponent(name)),
                  let text = String(data: data, encoding: .utf8),
                  let sc = loadScene(type, text) else { continue }
            out.append((i, sc))
        }
        return out
    }
}
