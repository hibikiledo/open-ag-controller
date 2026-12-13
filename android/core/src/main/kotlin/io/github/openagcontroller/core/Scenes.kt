package io.github.openagcontroller.core

/**
 * Scene / library CSV files and preset list helpers, ported from `spec/reference/params.py`.
 * Functions return null where the Python reference returns None or raises.
 *
 * Swift `Int` values that can exceed 32 bits (stored parameter values, category, model bitmap) are `Long` here.
 */
object Scenes {
    // ------------------------------------------------------------------------------------------ tables
    /** CSV keys contained in each scene type (order = SceneDataFactory insertion order). */
    val sceneTypeKeys: Map<Int, List<String>> = mapOf(
        0 to listOf("FXSend1", "Pan1", "HPF1.On", "HPF1.Frequency", "Comp1.On", "Comp1.Threshold", "Comp1.Ratio", "Comp1.Gain", "Comp1.Attack", "Comp1.Release", "EQ1.On", "EQ1.Low.Type", "EQ1.Low.Freq", "EQ1.Low.Gain", "EQ1.Low.Q", "EQ1.MidLow.Type", "EQ1.MidLow.Freq", "EQ1.MidLow.Gain", "EQ1.MidLow.Q", "EQ1.MidHigh.Type", "EQ1.MidHigh.Freq", "EQ1.MidHigh.Gain", "EQ1.MidHigh.Q", "EQ1.High.Type", "EQ1.High.Freq", "EQ1.High.Gain", "EQ1.High.Q", "FXSend2", "Pan2", "HPF2.On", "HPF2.Frequency", "Comp2.On", "Comp2.Threshold", "Comp2.Ratio", "Comp2.Gain", "Comp2.Attack", "Comp2.Release", "EQ2.On", "EQ2.Low.Type", "EQ2.Low.Freq", "EQ2.Low.Gain", "EQ2.Low.Q", "EQ2.MidLow.Type", "EQ2.MidLow.Freq", "EQ2.MidLow.Gain", "EQ2.MidLow.Q", "EQ2.MidHigh.Type", "EQ2.MidHigh.Freq", "EQ2.MidHigh.Gain", "EQ2.MidHigh.Q", "EQ2.High.Type", "EQ2.High.Freq", "EQ2.High.Gain", "EQ2.High.Q", "Rev.RevTime", "Rev.Diffusion", "Rev.HPF CUT", "Rev.LPF CUT", "Rev.RevDelay", "Rev.Density", "Rev.E/R balance", "Rev.InitialDelay", "Rev.HighDump", "Rev.F/B Level", "Rev.OutputLevel", "Amp.On", "Amp.High", "Amp.Gain", "Amp.Master", "Amp.Treble", "Amp.Middle", "Amp.Bass", "Amp.Presence", "Amp.OutputLevel", "CompEQ.On", "Effect1.On", "Effect2.On", "Ch1OutputLevel", "Ch2OutputLevel", "Rev.Dry/Wet", "Category", "ModelBitmap"),
        1 to listOf("FXSend1", "Pan1", "HPF1.On", "HPF1.Frequency", "Comp1.On", "Comp1.Threshold", "Comp1.Ratio", "Comp1.Gain", "Comp1.Attack", "Comp1.Release", "EQ1.On", "EQ1.Low.Type", "EQ1.Low.Freq", "EQ1.Low.Gain", "EQ1.Low.Q", "EQ1.MidLow.Type", "EQ1.MidLow.Freq", "EQ1.MidLow.Gain", "EQ1.MidLow.Q", "EQ1.MidHigh.Type", "EQ1.MidHigh.Freq", "EQ1.MidHigh.Gain", "EQ1.MidHigh.Q", "EQ1.High.Type", "EQ1.High.Freq", "EQ1.High.Gain", "EQ1.High.Q", "FXSend2", "Pan2", "HPF2.On", "HPF2.Frequency", "Comp2.On", "Comp2.Threshold", "Comp2.Ratio", "Comp2.Gain", "Comp2.Attack", "Comp2.Release", "EQ2.On", "EQ2.Low.Type", "EQ2.Low.Freq", "EQ2.Low.Gain", "EQ2.Low.Q", "EQ2.MidLow.Type", "EQ2.MidLow.Freq", "EQ2.MidLow.Gain", "EQ2.MidLow.Q", "EQ2.MidHigh.Type", "EQ2.MidHigh.Freq", "EQ2.MidHigh.Gain", "EQ2.MidHigh.Q", "EQ2.High.Type", "EQ2.High.Freq", "EQ2.High.Gain", "EQ2.High.Q", "Rev.RevTime", "Rev.Diffusion", "Rev.HPF CUT", "Rev.LPF CUT", "Rev.RevDelay", "Rev.Density", "Rev.E/R balance", "Rev.InitialDelay", "Rev.HighDump", "Rev.F/B Level", "Rev.OutputLevel", "Amp.On", "Amp.High", "Amp.Gain", "Amp.Master", "Amp.Treble", "Amp.Middle", "Amp.Bass", "Amp.Presence", "Amp.OutputLevel", "CompEQ.On", "Effect1.On", "Effect2.On", "Rev.Dry/Wet", "Category", "ModelBitmap"),
        2 to listOf("FXSend1", "Effect1.On", "Pan1", "HPF1.On", "HPF1.Frequency", "Comp1.On", "Comp1.Threshold", "Comp1.Ratio", "Comp1.Gain", "Comp1.Attack", "Comp1.Release", "EQ1.On", "EQ1.Low.Type", "EQ1.Low.Freq", "EQ1.Low.Gain", "EQ1.Low.Q", "EQ1.MidLow.Type", "EQ1.MidLow.Freq", "EQ1.MidLow.Gain", "EQ1.MidLow.Q", "EQ1.MidHigh.Type", "EQ1.MidHigh.Freq", "EQ1.MidHigh.Gain", "EQ1.MidHigh.Q", "EQ1.High.Type", "EQ1.High.Freq", "EQ1.High.Gain", "EQ1.High.Q", "Rev.RevTime", "Rev.Diffusion", "Rev.HPF CUT", "Rev.LPF CUT", "Rev.RevDelay", "Rev.Density", "Rev.E/R balance", "Rev.InitialDelay", "Rev.HighDump", "Rev.F/B Level", "Rev.Dry/Wet", "CompEQ.On", "Category", "ModelBitmap"),
        3 to listOf("FXSend1", "Effect1.On", "Pan1", "HPF1.On", "HPF1.Frequency", "Comp1.On", "Comp1.Threshold", "Comp1.Ratio", "Comp1.Gain", "Comp1.Attack", "Comp1.Release", "EQ1.On", "EQ1.Low.Type", "EQ1.Low.Freq", "EQ1.Low.Gain", "EQ1.Low.Q", "EQ1.MidLow.Type", "EQ1.MidLow.Freq", "EQ1.MidLow.Gain", "EQ1.MidLow.Q", "EQ1.MidHigh.Type", "EQ1.MidHigh.Freq", "EQ1.MidHigh.Gain", "EQ1.MidHigh.Q", "EQ1.High.Type", "EQ1.High.Freq", "EQ1.High.Gain", "EQ1.High.Q", "Rev.RevTime", "Rev.Diffusion", "Rev.HPF CUT", "Rev.LPF CUT", "Rev.RevDelay", "Rev.Density", "Rev.E/R balance", "Rev.InitialDelay", "Rev.HighDump", "Rev.F/B Level", "Rev.Dry/Wet", "CompEQ.On", "Category", "ModelBitmap"),
        4 to listOf("FXSend1", "Pan1", "HPF1.On", "HPF1.Frequency", "Comp1.On", "Comp1.Threshold", "Comp1.Ratio", "Comp1.Gain", "Comp1.Attack", "Comp1.Release", "EQ1.On", "EQ1.Low.Type", "EQ1.Low.Freq", "EQ1.Low.Gain", "EQ1.Low.Q", "EQ1.MidLow.Type", "EQ1.MidLow.Freq", "EQ1.MidLow.Gain", "EQ1.MidLow.Q", "EQ1.MidHigh.Type", "EQ1.MidHigh.Freq", "EQ1.MidHigh.Gain", "EQ1.MidHigh.Q", "EQ1.High.Type", "EQ1.High.Freq", "EQ1.High.Gain", "EQ1.High.Q", "Category", "ModelBitmap"),
        5 to listOf("FXSend1", "Pan1", "HPF1.On", "HPF1.Frequency", "Comp1.On", "Comp1.Threshold", "Comp1.Ratio", "Comp1.Gain", "Comp1.Attack", "Comp1.Release", "EQ1.On", "EQ1.Low.Type", "EQ1.Low.Freq", "EQ1.Low.Gain", "EQ1.Low.Q", "EQ1.MidLow.Type", "EQ1.MidLow.Freq", "EQ1.MidLow.Gain", "EQ1.MidLow.Q", "EQ1.MidHigh.Type", "EQ1.MidHigh.Freq", "EQ1.MidHigh.Gain", "EQ1.MidHigh.Q", "EQ1.High.Type", "EQ1.High.Freq", "EQ1.High.Gain", "EQ1.High.Q", "Category", "ModelBitmap"),
        6 to listOf("FXSend2", "Pan2", "HPF2.On", "HPF2.Frequency", "Comp2.On", "Comp2.Threshold", "Comp2.Ratio", "Comp2.Gain", "Comp2.Attack", "Comp2.Release", "EQ2.On", "EQ2.Low.Type", "EQ2.Low.Freq", "EQ2.Low.Gain", "EQ2.Low.Q", "EQ2.MidLow.Type", "EQ2.MidLow.Freq", "EQ2.MidLow.Gain", "EQ2.MidLow.Q", "EQ2.MidHigh.Type", "EQ2.MidHigh.Freq", "EQ2.MidHigh.Gain", "EQ2.MidHigh.Q", "EQ2.High.Type", "EQ2.High.Freq", "EQ2.High.Gain", "EQ2.High.Q", "Amp.On", "Amp.High", "Amp.Gain", "Amp.Master", "Amp.Treble", "Amp.Middle", "Amp.Bass", "Amp.Presence", "Amp.OutputLevel", "Category", "ModelBitmap"),
        7 to listOf("FXSend2", "Pan2", "HPF2.On", "HPF2.Frequency", "Comp2.On", "Comp2.Threshold", "Comp2.Ratio", "Comp2.Gain", "Comp2.Attack", "Comp2.Release", "EQ2.On", "EQ2.Low.Type", "EQ2.Low.Freq", "EQ2.Low.Gain", "EQ2.Low.Q", "EQ2.MidLow.Type", "EQ2.MidLow.Freq", "EQ2.MidLow.Gain", "EQ2.MidLow.Q", "EQ2.MidHigh.Type", "EQ2.MidHigh.Freq", "EQ2.MidHigh.Gain", "EQ2.MidHigh.Q", "EQ2.High.Type", "EQ2.High.Freq", "EQ2.High.Gain", "EQ2.High.Q", "Amp.On", "Amp.High", "Amp.Gain", "Amp.Master", "Amp.Treble", "Amp.Middle", "Amp.Bass", "Amp.Presence", "Amp.OutputLevel", "Category", "ModelBitmap"),
        8 to listOf("FXSend2", "Pan2", "HPF2.On", "HPF2.Frequency", "Comp2.On", "Comp2.Threshold", "Comp2.Ratio", "Comp2.Gain", "Comp2.Attack", "Comp2.Release", "EQ2.On", "EQ2.Low.Type", "EQ2.Low.Freq", "EQ2.Low.Gain", "EQ2.Low.Q", "EQ2.MidLow.Type", "EQ2.MidLow.Freq", "EQ2.MidLow.Gain", "EQ2.MidLow.Q", "EQ2.MidHigh.Type", "EQ2.MidHigh.Freq", "EQ2.MidHigh.Gain", "EQ2.MidHigh.Q", "EQ2.High.Type", "EQ2.High.Freq", "EQ2.High.Gain", "EQ2.High.Q", "Amp.On", "Amp.High", "Amp.Gain", "Amp.Master", "Amp.Treble", "Amp.Middle", "Amp.Bass", "Amp.Presence", "Amp.OutputLevel", "Category", "ModelBitmap"),
        9 to listOf("FXSend2", "Pan2", "HPF2.On", "HPF2.Frequency", "Comp2.On", "Comp2.Threshold", "Comp2.Ratio", "Comp2.Gain", "Comp2.Attack", "Comp2.Release", "EQ2.On", "EQ2.Low.Type", "EQ2.Low.Freq", "EQ2.Low.Gain", "EQ2.Low.Q", "EQ2.MidLow.Type", "EQ2.MidLow.Freq", "EQ2.MidLow.Gain", "EQ2.MidLow.Q", "EQ2.MidHigh.Type", "EQ2.MidHigh.Freq", "EQ2.MidHigh.Gain", "EQ2.MidHigh.Q", "EQ2.High.Type", "EQ2.High.Freq", "EQ2.High.Gain", "EQ2.High.Q", "Amp.On", "Amp.High", "Amp.Gain", "Amp.Master", "Amp.Treble", "Amp.Middle", "Amp.Bass", "Amp.Presence", "Amp.OutputLevel", "Category", "ModelBitmap"),
        10 to listOf("Rev.RevTime", "Rev.Diffusion", "Rev.HPF CUT", "Rev.LPF CUT", "Rev.RevDelay", "Rev.Density", "Rev.E/R balance", "Rev.InitialDelay", "Rev.HighDump", "Rev.F/B Level", "Effect1.On", "Effect2.On", "Rev.Dry/Wet", "Category", "ModelBitmap"),
        11 to listOf("Rev.RevTime", "Rev.Diffusion", "Rev.HPF CUT", "Rev.LPF CUT", "Rev.RevDelay", "Rev.Density", "Rev.E/R balance", "Rev.InitialDelay", "Rev.HighDump", "Rev.F/B Level", "Rev.Dry/Wet", "Category", "ModelBitmap"),
        12 to listOf("Rev.RevTime", "Rev.Diffusion", "Rev.HPF CUT", "Rev.LPF CUT", "Rev.RevDelay", "Rev.Density", "Rev.E/R balance", "Rev.InitialDelay", "Rev.HighDump", "Rev.F/B Level", "Rev.Dry/Wet", "Category", "ModelBitmap"),
    )
    val sceneFilePrefix: Map<Int, String> = mapOf(
        0 to "scene_system_", 1 to "scene_user_",
        2 to "ch1_easy_lib_system_", 3 to "ch1_easy_lib_user_",
        4 to "ch1_detail_lib_system_", 5 to "ch1_detail_lib_user_",
        6 to "ch2_easy_lib_system_", 7 to "ch2_easy_lib_user_",
        8 to "ch2_detail_lib_system_", 9 to "ch2_detail_lib_user_",
        10 to "rev_easy_lib_system_", 11 to "rev_detail_lib_system_", 12 to "rev_detail_lib_user_")
    val sceneIsUser: Map<Int, Int> = mapOf(0 to 0, 1 to 1, 2 to 0, 3 to 1, 4 to 0, 5 to 1, 6 to 0, 7 to 1, 8 to 0, 9 to 1, 10 to 0, 11 to 0, 12 to 1)
    val sceneDefaultName: Map<Int, String> = mapOf(
        1 to "User Scene", 3 to "CH1 easy libray", 5 to "CH1 detail library", 7 to "CH2 easy libray",
        9 to "CH2 detail library", 12 to "Rev detail library")
    const val modelBitmapDefault: Long = 0xffffffffL

    fun sceneID(type: Int, index: Int): Int = (type shl 16) or index

    /** "<prefix>%02d.csv"; null for an unknown scene type. */
    fun sceneFilename(type: Int, index: Int): String? {
        val p = sceneFilePrefix[type] ?: return null
        val a = Math.abs(index.toLong())
        val digits = a.toString()
        val body = if (index < 0) "-$digits" else (if (digits.length < 2) "0$digits" else digits)
        return "$p$body.csv"
    }

    // ------------------------------------------------------------------------------------------ strtod
    private data class StrtodMatch(val end: Int, val isHex: Boolean)

    /**
     * C strtod() prefix parse as modelled by the reference (`_strtod`): leading C whitespace, then the longest
     * decimal / hex / inf / nan prefix; 0.0 when there is none. null where the reference raises (hex overflow).
     */
    fun strtod(text: String): Double? {
        val all = text.codePoints().toArray()
        var st = 0
        while (st < all.size && all[st].let { it == 0x20 || it == 0x09 || it == 0x0A || it == 0x0B || it == 0x0C || it == 0x0D }) st += 1
        val s = all.copyOfRange(st, all.size)
        val n = s.size
        fun dig(i: Int): Boolean = i < n && Params.decimalDigit(s[i]) != null       // re \d: Unicode Nd
        fun hex(i: Int): Boolean =
            i < n && ((s[i] in 48..57) || (s[i] in 97..102) || (s[i] in 65..70))      // ASCII only
        fun lc(i: Int): Int = if (i < n) (if (s[i] in 65..90) s[i] + 32 else s[i]) else 0
        fun word(i: Int, w: String): Boolean {
            var j = i
            for (c in w) { if (lc(j) != c.code) return false; j += 1 }
            return true
        }
        /** end of the match of the alternation starting at i, and whether it is the hex alternative */
        fun body(i: Int): StrtodMatch? {
            // hex
            if (i < n && s[i] == 48 && lc(i + 1) == 120) {
                var j = i + 2
                var ok = false
                if (hex(j)) {
                    while (hex(j)) j += 1
                    if (j < n && s[j] == 46) j += 1
                    while (hex(j)) j += 1
                    ok = true
                } else if (j < n && s[j] == 46 && hex(j + 1)) {
                    j += 1
                    while (hex(j)) j += 1
                    ok = true
                }
                if (ok) {
                    if (lc(j) == 112) {
                        var k = j + 1
                        if (k < n && (s[k] == 43 || s[k] == 45)) k += 1
                        if (dig(k)) { while (dig(k)) k += 1; j = k }
                    }
                    return StrtodMatch(j, true)
                }
            }
            // decimal
            var j = i
            var ok = false
            if (dig(j)) {
                while (dig(j)) j += 1
                if (j < n && s[j] == 46) j += 1
                while (dig(j)) j += 1
                ok = true
            } else if (j < n && s[j] == 46 && dig(j + 1)) {
                j += 1
                while (dig(j)) j += 1
                ok = true
            }
            if (ok) {
                if (lc(j) == 101) {
                    var k = j + 1
                    if (k < n && (s[k] == 43 || s[k] == 45)) k += 1
                    if (dig(k)) { while (dig(k)) k += 1; j = k }
                }
                return StrtodMatch(j, false)
            }
            if (word(i, "inf")) return StrtodMatch(if (word(i + 3, "inity")) i + 8 else i + 3, false)
            if (word(i, "nan")) return StrtodMatch(i + 3, false)
            return null
        }
        var m: StrtodMatch? = null
        if (n > 0 && (s[0] == 43 || s[0] == 45)) m = body(1)
        if (m == null) m = body(0)
        val mm = m ?: return 0.0
        val m0 = s.copyOfRange(0, mm.end)
        if (mm.isHex && m0.any { it > 127 }) return null   // float.fromhex ValueError (non-ASCII exponent digit)
        val v = Params.cStrtod(IntArray(m0.size) { Params.decimalDigit(m0[it]) ?: m0[it] })
        if (mm.isHex && v.isInfinite()) return null             // float.fromhex OverflowError
        return v
    }

    // ------------------------------------------------------------------------------------------ CSV
    private enum class Term { COMMA, NL, EOF }

    /**
     * CSVSheet parser on the file content. Returns rows of cell texts padded to a rectangle, with the quirks
     * of the original (presets-and-scenes.md 4.4). Works on Unicode scalars (code points) like the Python reference.
     */
    fun parseCSV(data: String): List<List<String>> {
        val d = data.codePoints().toArray()
        val n = d.size
        val rows = ArrayList<List<String>>(); var row = ArrayList<String>()
        var pos = 0
        if (n == 0) return emptyList()
        fun str(a: IntArray, from: Int, to: Int): String = String(a, from, to - from)
        val QUOTE = '"'.code; val COMMA = ','.code; val LF = '\n'.code; val CR = '\r'.code
        while (pos < n) {
            val text: String
            val term: Term
            if (d[pos] == QUOTE) {
                var i = pos + 1
                val out = StringBuilder()
                while (true) {
                    if (i >= n) { term = Term.EOF; break }
                    val c = d[i]
                    if (c == QUOTE) {
                        if (i + 1 >= n) { term = Term.EOF; i += 1; break }
                        val nxt = d[i + 1]
                        if (nxt == QUOTE) { out.append('"'); i += 2; continue }
                        if (nxt == COMMA) { term = Term.COMMA; i += 2; break }
                        if (nxt == LF) { term = Term.NL; i += 2; break }
                        if (nxt == CR) {
                            if (i + 2 < n && d[i + 2] == LF) { term = Term.NL; i += 3 } else { term = Term.COMMA; i += 2 }
                            break
                        }
                        out.append('"')
                        i += 1
                        continue
                    }
                    out.appendCodePoint(c)
                    i += 1
                }
                text = out.toString()
                pos = i
            } else {
                var i = pos
                while (i < n && d[i] != COMMA && d[i] != LF) i += 1
                var cellEnd = i
                if (i >= n) {
                    term = Term.EOF; text = str(d, pos, cellEnd); pos = i
                } else {
                    term = if (d[i] == LF) Term.NL else Term.COMMA
                    if (term == Term.NL && cellEnd > pos && d[cellEnd - 1] == CR) cellEnd -= 1
                    text = str(d, pos, cellEnd)
                    pos = i + 1
                }
            }
            row.add(text)
            if (term == Term.NL) {
                rows.add(row); row = ArrayList()
            } else if (term == Term.EOF) {
                row.add("")          // quirk: extra empty cell when the file does not end with LF
                rows.add(row); row = ArrayList()
            }
        }
        if (row.isNotEmpty()) rows.add(row)
        val width = rows.maxOfOrNull { it.size } ?: 0
        return rows.map { it + List(width - it.size) { "" } }
    }

    /**
     * SceneData: name, category, modelBitmap and the set parameters {csv key: stored int}. A key of the scene
     * type that is missing from `params` is "unset" (Python None).
     * (A Swift struct: assign a new `params` map rather than sharing a mutable one.)
     */
    data class Scene(
        var type: Int,
        var name: String,
        var category: Long,
        var modelBitmap: Long,
        var modelBitmapSet: Boolean,
        var params: Map<String, Long>,
    ) {
        /** Parameter keys of this scene type (without Category / ModelBitmap), in table order. */
        val keys: List<String> get() = sceneTypeKeys[type]!!.filter { it != "Category" && it != "ModelBitmap" }
        /** Stored values by parameter id (Int32(clamping:)). */
        val valuesByID: Map<Int, Int> get() {
            val d = LinkedHashMap<Int, Int>()
            for ((k, v) in params) { val id = Params.idByKey[k]; if (id != null) d[id] = v.coerceIn(Int.MIN_VALUE.toLong(), Int.MAX_VALUE.toLong()).toInt() }
            return d
        }
        companion object {
            /** Swift `init?(type:)`: null for an unknown scene type. */
            operator fun invoke(type: Int): Scene? {
                if (sceneTypeKeys[type] == null) return null
                return Scene(type = type, name = sceneDefaultName[type] ?: "", category = 0,
                    modelBitmap = if (type == 7 || type == 9) 6 else modelBitmapDefault,
                    modelBitmapSet = type == 7 || type == 9, params = emptyMap())
            }
        }
    }

    /** int(v) & 0xffffffff with Python semantics; null for NaN / infinity. */
    internal fun u32(v: Double): Long? {
        if (!v.isFinite()) return null
        val t = if (v < 0) Math.ceil(v) else Math.floor(v)       // rounded(.towardZero)
        var m = t % 4294967296.0                                 // fmod
        if (m < 0) m += 4294967296.0
        return m.toLong()
    }

    /**
     * SceneDataFile::load on file content. null on error (not exactly two rows), for an unknown scene type, where
     * the reference raises (NaN / infinite / float32-overflowing cell of a known key) and when a value exceeds Int64.
     */
    fun loadScene(type: Int, data: String): Scene? {
        val sc = Scene(type) ?: return null
        val rows = parseCSV(data)
        if (rows.size != 2) return null
        val header = rows[0]; val values = rows[1]
        val keys = sc.keys.toHashSet()
        val params = LinkedHashMap<String, Long>()
        val overflow = HashSet<String>()        // keys whose (latest) value does not fit Int64
        for ((col, key) in header.withIndex()) {
            if (col == 0) {
                if (key == ";Name") sc.name = values[0]
                continue
            }
            val v = strtod(values[col]) ?: return null
            if (key == "Category") {
                sc.category = u32(v) ?: return null
            } else if (key == "ModelBitmap") {
                sc.modelBitmap = u32(v) ?: return null
                sc.modelBitmapSet = true
            } else if (key in keys) {
                val x = v * 1000.0
                val f = x.toFloat()
                if (!f.isFinite()) return null                   // reference raises (NaN, infinity, float32 overflow)
                val s = Params.pyInt(f.toDouble())
                if (s != null) {
                    params[key] = s; overflow.remove(key)
                } else {
                    overflow.add(key)
                }
            }
        }
        if (overflow.isNotEmpty()) return null
        sc.params = params
        return sc
    }

    /** SceneDataFile::save -> file content. */
    fun saveScene(sc: Scene): String {
        val keys = sceneTypeKeys[sc.type]!!.sortedWith { a, b -> utf8Compare(a, b) }
        val cells = ArrayList<String>()
        for (k in keys) {
            if (k == "Category") {
                cells.add(Params.fmt3(sc.category.toDouble()))
            } else if (k == "ModelBitmap") {
                cells.add(if (sc.modelBitmapSet) Params.fmt3(sc.modelBitmap.toDouble() / 1000.0) else "")
            } else {
                val v = sc.params[k]
                cells.add(if (v != null) Params.fmt3(v.toDouble() / 1000.0) else "")
            }
        }
        var name = sc.name
        if (name.contains(',')) name = "\"" + name + "\""
        return ";Name," + keys.joinToString(",") + "\n" + name + "," + cells.joinToString(",") + "\n"
    }

    private fun utf8Compare(a: String, b: String): Int {
        val x = a.toByteArray(Charsets.UTF_8); val y = b.toByteArray(Charsets.UTF_8)
        for (i in 0 until minOf(x.size, y.size)) {
            val c = (x[i].toInt() and 0xFF) - (y[i].toInt() and 0xFF)
            if (c != 0) return c
        }
        return x.size - y.size
    }

    /** agdsp_loadScene: copy every set parameter into the DB (dirty mask 3); unset keys leave the DB untouched. */
    fun applySceneToStore(sc: Scene, store: ParameterStore) {
        for (key in sc.keys) {
            val v = sc.params[key] ?: continue
            val pid = Params.idByKey[key] ?: continue
            if (store.values[pid] != v) {
                store.values[pid] = v
                store.dirty[pid] = store.dirty[pid] or Params.dirtyLoad
            }
        }
        if (sc.type == 2 || sc.type == 4) {
            store.editedCh1 = false
        } else if (sc.type == 6 || sc.type == 8) {
            store.editedCh2 = false
        } else if (sc.type == 10 || sc.type == 11) {
            store.editedReverb = false
        }
    }

    /** agdsp_saveScene: copy the DB into a scene of the given type. null for an unknown scene type. */
    fun sceneFromStore(type: Int, store: ParameterStore, name: String? = null): Scene? {
        val sc = Scene(type) ?: return null
        if (name != null) sc.name = name
        val params = LinkedHashMap<String, Long>()
        for (key in sc.keys) {
            val pid = Params.idByKey[key]
            if (pid != null) params[key] = store.values[pid]
        }
        sc.params = params
        return sc
    }

    // ------------------------------------------------------------------------------------------ preset list helpers
    val modelIDs: Map<String, Int> = mapOf("AG01" to 0, "AG03MK2" to 1, "AG06MK2" to 2, "AG03" to 3, "AG06" to 4)
    val modelNames = listOf("Yamaha AG01", "Yamaha AG03MK2", "Yamaha AG06MK2", "AG03", "AG06")      // AGProduct.modelName
    val midiPortNames = listOf("AG01", "AG03MK2", "AG06MK2", "AG03", "AG06")                       // AGProduct.midiPortName
    /** cached slots per scene type; others: none */
    val sceneSlots: Map<Int, Int> = mapOf(0 to 1, 1 to 10, 2 to 18, 4 to 21, 8 to 26, 11 to 4)
    const val currentSceneID = 0x10000
    data class SystemUser(val system: Int, val user: Int)
    val dataTypeSceneTypes: Map<Int, SystemUser> = mapOf(
        0 to SystemUser(0, 0), 1 to SystemUser(2, 3), 2 to SystemUser(4, 5), 3 to SystemUser(6, 7),
        4 to SystemUser(8, 9), 5 to SystemUser(10, 12), 6 to SystemUser(11, 12))
    /** prefix "qrc:/image/" */
    val chCategoryImages = listOf(
        "icon_ch_default_navy.svg", "icon_dynamic_navy.svg", "icon_condencer_navy.svg", "icon_headset_navy.svg",
        "icon_EG_navy.svg", "icon_AG_navy.svg", "icon_EB_navy.svg", "icon_user_navy.svg")
    val revCategoryImages = listOf(
        "icon_rev_default_navy.svg", "icon_hall_navy.svg", "icon_stage_navy.svg", "icon_room_navy.svg", "icon_user_navy.svg")

    /** PresetList::toModelID: exact match on AGProduct.modelName; null if unknown. */
    fun toModelID(modelName: String): Int? = modelNames.indexOf(modelName).takeIf { it >= 0 }

    /** (bitmap & (1 << modelID)) != 0; null for a negative model id (Python raises). */
    fun modelVisible(modelBitmap: Long, modelID: Int): Boolean? {
        if (modelID < 0) return null
        return (modelBitmap shr minOf(modelID, 63)) and 1L != 0L
    }

    internal fun split(s: String): List<String> = s.split("/")

    data class Titles(val upper: String, val lower: String)

    /** PresetElement upperTitle / lowerTitle. */
    fun presetTitles(labelName: String): Titles {
        val p = split(labelName)
        return Titles(p[0], if (p.size >= 2) p[1] else "")
    }
    fun oneLineTitle(labelName: String): String {
        val (u, l) = presetTitles(labelName)
        return u + (if (u.isNotEmpty() && l.isNotEmpty()) " / " else "") + l
    }

    internal val vocal = mapOf("Voice Low" to 0, "Voice Middle" to 1, "Voice High" to 2)
    internal val mic = mapOf("Dynamic" to 0, "Condenser" to 1, "Headset" to 2)
    internal val content = mapOf("Speech" to 0, "Sing" to 1)

    data class SimpleModeTriple(val vocal: Int, val microphone: Int, val content: Int)

    /** (vocal, microphone, content) of a ch1_easy preset name "Voice X/Content/Mic". null where the original asserts. */
    fun simpleModeTriple(labelName: String): SimpleModeTriple? {
        val p = split(labelName)
        if (p.size != 3) return null
        val v = vocal[p[0]] ?: return null
        val m = mic[p[2]] ?: return null
        val c = content[p[1]] ?: return null
        return SimpleModeTriple(v, m, c)
    }

    /**
     * SimpleModePresetData::recall: index (in the model-filtered list) of the first match. null when there is
     * none, and also where the reference raises (an unparsable name before the first match).
     */
    fun simpleModeRecallIndex(elementNames: List<String>, vocal: Int, microphone: Int, content: Int): Int? {
        for ((i, name) in elementNames.withIndex()) {
            val t = simpleModeTriple(name) ?: return null
            if (t == SimpleModeTriple(vocal, microphone, content)) return i
        }
        return null
    }

    // ------------------------------------------------------------------------------------------ facade
    data class FactoryPreset(val index: Int, val scene: Scene)

    /** The bundled factory presets of one scene type (file names per `sceneFilename`), in slot order. */
    fun factoryPresets(type: Int): List<FactoryPreset> {
        if (sceneIsUser[type] != 0) return emptyList()
        val n = sceneSlots[type] ?: return emptyList()
        val out = ArrayList<FactoryPreset>()
        for (i in 0 until n) {
            val name = sceneFilename(type, i) ?: continue
            if (!AGResources.exists("presets/$name")) continue
            val text = decodeUTF8(AGResources.bytes("presets/$name")) ?: continue
            val sc = loadScene(type, text) ?: continue
            out.add(FactoryPreset(i, sc))
        }
        return out
    }

    /** Strict UTF-8 decoding (null on malformed input, as Swift's String(data:encoding: .utf8)). */
    internal fun decodeUTF8(b: ByteArray): String? = try {
        Charsets.UTF_8.newDecoder()
            .onMalformedInput(java.nio.charset.CodingErrorAction.REPORT)
            .onUnmappableCharacter(java.nio.charset.CodingErrorAction.REPORT)
            .decode(java.nio.ByteBuffer.wrap(b)).toString()
    } catch (e: java.nio.charset.CharacterCodingException) { null }
}
