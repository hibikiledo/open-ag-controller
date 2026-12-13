package io.github.openagcontroller.core

import java.math.BigDecimal
import java.math.RoundingMode

/**
 * Parameter layer of AG Controller 1.0.2, ported operation by operation from `spec/reference/params.py`.
 *
 * Conventions used for exactness with the Python reference:
 * - Functions return `null` where the Python reference raises (bad parameter id, NaN/inf conversion, bad index).
 * - Parameter ids are indexed like a Python tuple: -82...-1 wrap around, anything else outside 0...81 is "raises".
 * - Integers that are Swift `Int` (64 bit) in the stored / bridge value domain are `Long` here. Python's unbounded
 *   integers are not reproduced beyond that range. Parameter ids and table indices are `Int`.
 */
object Params {
    // ------------------------------------------------------------------------------------------ types
    /** YQParameterAccessor.ExpressionType */
    enum class ExprType(val rawValue: Int) {
        NUMBER(0), BOOL(1), STRING(2), INDEX(3);
        companion object { fun of(rawValue: Int): ExprType? = values().firstOrNull { it.rawValue == rawValue } }
    }

    /** Expression class of a parameter. */
    enum class Expr(val rawValue: String) {
        DUMMY("Dummy"), VALUE("Value"), LEVEL("Level"), PAN("Pan"), ON_OFF("OnOff"),
        PEQ_FREQUENCY("PEQFrequency"), PEQ_Q("PEQQ"), PEQ_GAIN("PEQGain"), PEQ_TYPE("PEQType"),
        COMP_THRESHOLD("COMPThreshold"), COMP_RATIO("COMPRatio"), COMP_ATTACK("COMPAttack"), COMP_RELEASE("COMPRelease"),
        REV_REV_TIME("RevRevTime"), REV_DELAY("RevDelay"),
    }

    /** What an expression function returns (Python int / bool / str). */
    sealed class Value {
        data class IntValue(val v: Long) : Value()
        data class BoolValue(val v: Boolean) : Value()
        data class StringValue(val v: String) : Value()
        val intValue: Long? get() = (this as? IntValue)?.v
        val boolValue: Boolean? get() = (this as? BoolValue)?.v
        val stringValue: String? get() = (this as? StringValue)?.v
    }

    /**
     * One row of the master table. min/max/initial/step are the raw Attribution fields in bridge-value units
     * (table indices for PEQFrequency / PEQQ / COMPRatio).
     */
    data class Row(
        val id: Int, val qmlName: String, val csvKey: String?, val expr: Expr,
        val scale: Int, val min: Int, val max: Int, val initial: Int, val step: Int, val scaling: Int,
    )
    /** Swift tuple (raw: Int, text: String). */
    data class TableEntry(val raw: Int, val text: String)

    // ------------------------------------------------------------------------------------------ master table
    private fun r(id: Int, qml: String, key: String?, e: Expr, scale: Int, mn: Int, mx: Int, ini: Int, step: Int, scaling: Int): Row =
        Row(id = id, qmlName = qml, csvKey = key, expr = e, scale = scale, min = mn, max = mx, initial = ini, step = step, scaling = scaling)
    val table: List<Row> = listOf(
        r(0, "PARAM_DUMMY", null, Expr.DUMMY, 1, 0, 0, 0, 0, 1),
        r(1, "PARAM_CH1_fxSend", "FXSend1", Expr.LEVEL, 1000, -141, 0, 0, 1, 1),
        r(2, "PARAM_CH1_pan", "Pan1", Expr.PAN, 1000, -63, 63, 0, 1, 1),
        r(3, "PARAM_CH1_EQ_hpfOn", "HPF1.On", Expr.ON_OFF, 1000, 0, 1, 0, 1, 1),
        r(4, "PARAM_CH1_EQBAND5_frequency", "HPF1.Frequency", Expr.PEQ_FREQUENCY, 1, 0, 59, 0, 1, 1000),
        r(5, "PARAM_CH1_COMP_on", "Comp1.On", Expr.ON_OFF, 1000, 0, 1, 0, 1, 1),
        r(6, "PARAM_CH1_COMP_threshold", "Comp1.Threshold", Expr.COMP_THRESHOLD, 1000, -60, 0, 0, 1, 1),
        r(7, "PARAM_CH1_COMP_ratio", "Comp1.Ratio", Expr.COMP_RATIO, 1, 0, 14, 0, 1, 1),
        r(8, "PARAM_CH1_COMP_gain", "Comp1.Gain", Expr.PEQ_GAIN, 100, 0, 180, 20, 1, 10),
        r(9, "PARAM_CH1_COMP_attack", "Comp1.Attack", Expr.COMP_ATTACK, 1000, 1, 100, 0, 1, 1),
        r(10, "PARAM_CH1_COMP_release", "Comp1.Release", Expr.COMP_RELEASE, 1000, 0, 10000, 0, 1, 1),
        r(11, "PARAM_CH1_EQ_on", "EQ1.On", Expr.ON_OFF, 1000, 0, 1, 0, 1, 1),
        r(12, "PARAM_CH1_EQBAND1_type", "EQ1.Low.Type", Expr.PEQ_TYPE, 1000, 0, 4, 0, 1, 1),
        r(13, "PARAM_CH1_EQBAND1_frequency", "EQ1.Low.Freq", Expr.PEQ_FREQUENCY, 1, 0, 120, 0, 1, 1000),
        r(14, "PARAM_CH1_EQBAND1_gain", "EQ1.Low.Gain", Expr.PEQ_GAIN, 100, -180, 180, 0, 1, 10),
        r(15, "PARAM_CH1_EQBAND1_q", "EQ1.Low.Q", Expr.PEQ_Q, 1, 0, 40, 0, 1, 1000),
        r(16, "PARAM_CH1_EQBAND2_type", "EQ1.MidLow.Type", Expr.PEQ_TYPE, 1000, 0, 4, 0, 1, 1),
        r(17, "PARAM_CH1_EQBAND2_frequency", "EQ1.MidLow.Freq", Expr.PEQ_FREQUENCY, 1, 0, 68, 0, 1, 1000),
        r(18, "PARAM_CH1_EQBAND2_gain", "EQ1.MidLow.Gain", Expr.PEQ_GAIN, 100, -180, 180, 0, 1, 10),
        r(19, "PARAM_CH1_EQBAND2_q", "EQ1.MidLow.Q", Expr.PEQ_Q, 1, 0, 40, 0, 1, 1000),
        r(20, "PARAM_CH1_EQBAND3_type", "EQ1.MidHigh.Type", Expr.PEQ_TYPE, 1000, 0, 4, 0, 1, 1),
        r(21, "PARAM_CH1_EQBAND3_frequency", "EQ1.MidHigh.Freq", Expr.PEQ_FREQUENCY, 1, 0, 68, 0, 1, 1000),
        r(22, "PARAM_CH1_EQBAND3_gain", "EQ1.MidHigh.Gain", Expr.PEQ_GAIN, 100, -180, 180, 0, 1, 10),
        r(23, "PARAM_CH1_EQBAND3_q", "EQ1.MidHigh.Q", Expr.PEQ_Q, 1, 0, 40, 0, 1, 1000),
        r(24, "PARAM_CH1_EQBAND4_type", "EQ1.High.Type", Expr.PEQ_TYPE, 1000, 0, 4, 0, 1, 1),
        r(25, "PARAM_CH1_EQBAND4_frequency", "EQ1.High.Freq", Expr.PEQ_FREQUENCY, 1, 0, 68, 0, 1, 1000),
        r(26, "PARAM_CH1_EQBAND4_gain", "EQ1.High.Gain", Expr.PEQ_GAIN, 100, -180, 180, 0, 1, 10),
        r(27, "PARAM_CH1_EQBAND4_q", "EQ1.High.Q", Expr.PEQ_Q, 1, 0, 40, 0, 1, 1000),
        r(28, "PARAM_CH2_fxSend", "FXSend2", Expr.LEVEL, 1000, -141, 0, 0, 1, 1),
        r(29, "PARAM_CH2_pan", "Pan2", Expr.PAN, 1000, -63, 63, 0, 1, 1),
        r(30, "PARAM_CH2_EQ_hpfOn", "HPF2.On", Expr.ON_OFF, 1000, 0, 0, 0, 0, 1),
        r(31, "PARAM_CH2_EQBAND5_frequency", "HPF2.Frequency", Expr.PEQ_FREQUENCY, 1, 0, 59, 0, 1, 1000),
        r(32, "PARAM_CH2_COMP_on", "Comp2.On", Expr.ON_OFF, 1000, 0, 0, 0, 0, 1),
        r(33, "PARAM_CH2_COMP_threshold", "Comp2.Threshold", Expr.COMP_THRESHOLD, 1000, -60, 0, 0, 1, 1),
        r(34, "PARAM_CH2_COMP_ratio", "Comp2.Ratio", Expr.COMP_RATIO, 1, 0, 14, 0, 1, 1),
        r(35, "PARAM_CH2_COMP_gain", "Comp2.Gain", Expr.PEQ_GAIN, 100, 0, 180, 20, 1, 10),
        r(36, "PARAM_CH2_COMP_attack", "Comp2.Attack", Expr.COMP_ATTACK, 1000, 1, 100, 0, 1, 1),
        r(37, "PARAM_CH2_COMP_release", "Comp2.Release", Expr.COMP_RELEASE, 1000, 0, 10000, 0, 1, 1),
        r(38, "PARAM_CH2_EQ_on", "EQ2.On", Expr.ON_OFF, 1000, 0, 0, 0, 0, 1),
        r(39, "PARAM_CH2_EQBAND1_type", "EQ2.Low.Type", Expr.PEQ_TYPE, 1000, 0, 4, 0, 1, 1),
        r(40, "PARAM_CH2_EQBAND1_frequency", "EQ2.Low.Freq", Expr.PEQ_FREQUENCY, 1, 0, 120, 0, 1, 1000),
        r(41, "PARAM_CH2_EQBAND1_gain", "EQ2.Low.Gain", Expr.PEQ_GAIN, 100, -180, 180, 0, 1, 10),
        r(42, "PARAM_CH2_EQBAND1_q", "EQ2.Low.Q", Expr.PEQ_Q, 1, 0, 40, 0, 1, 1000),
        r(43, "PARAM_CH2_EQBAND2_type", "EQ2.MidLow.Type", Expr.PEQ_TYPE, 1000, 0, 4, 0, 1, 1),
        r(44, "PARAM_CH2_EQBAND2_frequency", "EQ2.MidLow.Freq", Expr.PEQ_FREQUENCY, 1, 0, 68, 0, 1, 1000),
        r(45, "PARAM_CH2_EQBAND2_gain", "EQ2.MidLow.Gain", Expr.PEQ_GAIN, 100, -180, 180, 0, 1, 10),
        r(46, "PARAM_CH2_EQBAND2_q", "EQ2.MidLow.Q", Expr.PEQ_Q, 1, 0, 40, 0, 1, 1000),
        r(47, "PARAM_CH2_EQBAND3_type", "EQ2.MidHigh.Type", Expr.PEQ_TYPE, 1000, 0, 4, 0, 1, 1),
        r(48, "PARAM_CH2_EQBAND3_frequency", "EQ2.MidHigh.Freq", Expr.PEQ_FREQUENCY, 1, 0, 68, 0, 1, 1000),
        r(49, "PARAM_CH2_EQBAND3_gain", "EQ2.MidHigh.Gain", Expr.PEQ_GAIN, 100, -180, 180, 0, 1, 10),
        r(50, "PARAM_CH2_EQBAND3_q", "EQ2.MidHigh.Q", Expr.PEQ_Q, 1, 0, 40, 0, 1, 1000),
        r(51, "PARAM_CH2_EQBAND4_type", "EQ2.High.Type", Expr.PEQ_TYPE, 1000, 0, 4, 0, 1, 1),
        r(52, "PARAM_CH2_EQBAND4_frequency", "EQ2.High.Freq", Expr.PEQ_FREQUENCY, 1, 0, 68, 0, 1, 1000),
        r(53, "PARAM_CH2_EQBAND4_gain", "EQ2.High.Gain", Expr.PEQ_GAIN, 100, -180, 180, 0, 1, 10),
        r(54, "PARAM_CH2_EQBAND4_q", "EQ2.High.Q", Expr.PEQ_Q, 1, 0, 40, 0, 1, 1000),
        r(55, "PARAM_Reverb_revTime", "Rev.RevTime", Expr.REV_REV_TIME, 100, 3, 300, 28, 1, 1),
        r(56, "PARAM_Reverb_diffusion", "Rev.Diffusion", Expr.DUMMY, 1000, 0, 10, 10, 1, 1),
        r(57, "PARAM_Reverb_hpf", "Rev.HPF CUT", Expr.PEQ_FREQUENCY, 1, 0, 104, 0, 1, 1000),
        r(58, "PARAM_Reverb_lpf", "Rev.LPF CUT", Expr.PEQ_FREQUENCY, 1, 0, 42, 0, 1, 1000),
        r(59, "PARAM_Reverb_revDelay", "Rev.RevDelay", Expr.REV_DELAY, 100, 1, 993, 32, 1, 1),
        r(60, "PARAM_Reverb_density", "Rev.Density", Expr.DUMMY, 1000, 0, 4, 4, 1, 1),
        r(61, "PARAM_Reverb_erBalance", "Rev.E/R balance", Expr.DUMMY, 1000, 1, 127, 99, 1, 1),
        r(62, "PARAM_Reverb_initialDelay", "Rev.InitialDelay", Expr.REV_DELAY, 100, 1, 993, 158, 1, 1),
        r(63, "PARAM_Reverb_highDamp", "Rev.HighDump", Expr.DUMMY, 1000, 1, 8, 7, 1, 1),
        r(64, "PARAM_Reverb_fbLevel", "Rev.F/B Level", Expr.DUMMY, 1000, 59, 69, 64, 1, 1),
        r(65, "PARAM_Effect_OutputLevel", "Rev.OutputLevel", Expr.DUMMY, 1000, -124, 0, 0, 1, 1),
        r(66, "PARAM_CH2_AmpSimOn", "Amp.On", Expr.ON_OFF, 1000, 0, 1, 0, 1, 1),
        r(67, "PARAM_Amp_highLow", "Amp.High", Expr.ON_OFF, 1000, 0, 1, 0, 1, 1),
        r(68, "PARAM_Amp_gain", "Amp.Gain", Expr.DUMMY, 1000, 0, 100, 0, 1, 1),
        r(69, "PARAM_Amp_master", "Amp.Master", Expr.DUMMY, 1000, 0, 100, 0, 1, 1),
        r(70, "PARAM_Amp_treble", "Amp.Treble", Expr.DUMMY, 1000, 0, 100, 0, 1, 1),
        r(71, "PARAM_Amp_middle", "Amp.Middle", Expr.DUMMY, 1000, 0, 100, 0, 1, 1),
        r(72, "PARAM_Amp_bass", "Amp.Bass", Expr.DUMMY, 1000, 0, 100, 0, 1, 1),
        r(73, "PARAM_Amp_presence", "Amp.Presence", Expr.DUMMY, 1000, 0, 78, 0, 1, 1),
        r(74, "PARAM_Amp_outputLevel", "Amp.OutputLevel", Expr.DUMMY, 1000, 0, 127, 0, 1, 1),
        r(75, "PARAM_CH1_CompEqOn", "CompEQ.On", Expr.ON_OFF, 1000, 0, 1, 0, 1, 1),
        r(76, "PARAM_CH1_EffectSendOn", "Effect1.On", Expr.ON_OFF, 1000, 0, 1, 0, 1, 1),
        r(77, "PARAM_CH2_EffectSendOn", "Effect2.On", Expr.ON_OFF, 1000, 0, 0, 0, 0, 1),
        r(78, "PARAM_CH1_OutputLevel", "Ch1OutputLevel", Expr.ON_OFF, 1, 0, 0, 0, 0, 1),
        r(79, "PARAM_CH2_OutputLevel", "Ch2OutputLevel", Expr.ON_OFF, 1, 0, 0, 0, 0, 1),
        r(80, "PARAM_Reverb_DryWet", "Rev.Dry/Wet", Expr.LEVEL, 1000, -141, 0, 0, 1, 1),
        r(81, "PARAM_FootSwitchFunction", null, Expr.DUMMY, 1000, 0, 2, 0, 1, 1),
    )
    data class Meter(val id: Int, val name: String)
    val meters: List<Meter> = listOf(
        Meter(0, "METER_DUMMY"),
        Meter(1, "METER_CH1_Input"),
        Meter(2, "METER_CH2_Input"),
        Meter(3, "METER_CH1_CompGR"),
        Meter(4, "METER_CH2_CompGR"),
        Meter(5, "METER_CH1_Output"),
        Meter(6, "METER_CH2_Output"),
        Meter(7, "METER_Effect_L"),
        Meter(8, "METER_Effect_R"),
        Meter(9, "METER_MasterOut_L"),
        Meter(10, "METER_MasterOut_R"),
        Meter(11, "METER_CH1_Output_AG01"),
        Meter(12, "METER_Max"),
    )
    const val paramMax = 82
    const val idCompEQOn = 75
    val idByQml: Map<String, Int> = table.associate { it.qmlName to it.id }
    val idByKey: Map<String, Int> = table.mapNotNull { r -> r.csvKey?.let { it to r.id } }.toMap()

    // ------------------------------------------------------------------------------------------ Python-semantics helpers
    /** Python sequence index: negative values count from the end; null where Python raises IndexError. */
    fun pyIndex(i: Int, n: Int): Int? {
        val j = if (i < 0) i + n else i
        return if (j >= 0 && j < n) j else null
    }
    internal fun pyIndexL(i: Long, n: Int): Int? {
        val j = if (i < 0) i + n else i
        return if (j >= 0 && j < n) j.toInt() else null
    }
    /** Python `int(float)`: truncation; null for NaN / infinity (Python raises) and outside the Int64 range. */
    fun pyInt(d: Double): Long? {
        if (!(d.isFinite() && d > -9.3e18 && d < 9.2e18)) return null
        return d.toLong()
    }
    /** Python `min(a, b)` / `max(a, b)`: the first argument wins ties (matters for signed zero). */
    internal fun pyMin(a: Double, b: Double): Double = if (b < a) b else a
    internal fun pyMax(a: Double, b: Double): Double = if (b > a) b else a
    /** C integer division / remainder (truncation toward zero). */
    fun cdiv(a: Long, b: Long): Long = a / b
    fun cmod(a: Long, b: Long): Long = a - cdiv(a, b) * b

    /** Row of a parameter id with Python tuple indexing; null where Python raises. */
    fun row(pid: Int): Row? {
        val i = pyIndex(pid, table.size) ?: return null
        return table[i]
    }

    // ------------------------------------------------------------------------------------------ stored <-> CSV text
    private val pySpace: Set<Int> = HashSet<Int>().apply {
        addAll(listOf(0x20, 0x85, 0xA0, 0x1680, 0x2028, 0x2029, 0x202F, 0x205F, 0x3000))
        for (c in 0x09..0x0D) add(c)
        for (c in 0x1C..0x1F) add(c)
        for (c in 0x2000..0x200A) add(c)
    }
    internal fun isDigit(c: Int): Boolean = c in 48..57

    private val NAN_POS = Double.fromBits(0x7ff8000000000000L)
    private val NAN_NEG = Double.fromBits(0x7ff8000000000000L or Long.MIN_VALUE)

    /**
     * Correctly rounded, locale-independent conversion of an already validated ASCII number text
     * (C strtod semantics: optional sign, decimal, hex with optional binary exponent, inf / infinity / nan).
     */
    internal fun cStrtod(ascii: IntArray): Double {
        val str = String(ascii, 0, ascii.size)
        var i = 0
        var neg = false
        if (str.isNotEmpty() && (str[0] == '+' || str[0] == '-')) { neg = str[0] == '-'; i = 1 }
        val rest = str.substring(i).lowercase(java.util.Locale.ROOT)
        if (rest == "inf" || rest == "infinity") return if (neg) Double.NEGATIVE_INFINITY else Double.POSITIVE_INFINITY
        if (rest == "nan") return if (neg) NAN_NEG else NAN_POS
        if (rest.startsWith("0x")) {
            val pAt = rest.indexOf('p')
            val mant = if (pAt >= 0) rest.substring(2, pAt) else rest.substring(2)
            if (mant.all { it == '0' || it == '.' }) return if (neg) -0.0 else 0.0
            val h = if (pAt >= 0) rest else rest + "p0"
            val v = java.lang.Double.parseDouble("0x" + h.substring(2))
            return if (neg) -v else v
        }
        val v = java.lang.Double.parseDouble(rest)
        return if (neg) -v else v
    }

    /**
     * ASCII digit value of a Unicode decimal digit (category Nd), as Python's float() / re `\d` accept them.
     * Uses the JDK's Unicode tables (JDK 21: Unicode 15.0).
     */
    internal fun decimalDigit(c: Int): Int? {
        if (isDigit(c)) return c
        if (c <= 127 || c > 0x10FFFF) return null
        if (Character.getType(c) != Character.DECIMAL_DIGIT_NUMBER.toInt()) return null
        val v = Character.digit(c, 10)
        if (v < 0 || v > 9) return null
        return 48 + v
    }

    /**
     * Python `float(str)`: surrounding whitespace, single underscores between digits, inf / infinity / nan.
     * null where Python raises ValueError. As in CPython, a string with any non-ASCII character first has its
     * non-ASCII spaces and decimal digits mapped to ASCII; only space, \t \n \v \f \r are then stripped.
     */
    fun pyFloat(text: String): Double? {
        var s = text.codePoints().toArray()
        if (s.any { it > 127 }) {
            s = IntArray(s.size) { k -> val c = s[k]; if (c <= 127) c else (if (c in pySpace) 32 else (decimalDigit(c) ?: 63)) }
        }
        fun sp(c: Int): Boolean = c == 32 || (c in 9..13)
        var end = s.size
        while (end > 0 && sp(s[end - 1])) end -= 1
        var start = 0
        while (start < end && sp(s[start])) start += 1
        s = s.copyOfRange(start, end)
        if (s.contains(95)) {                              // '_' must sit between two digits
            val out = ArrayList<Int>(); var prev = 0
            for (c in s) {
                if (c == 95) {
                    if (!isDigit(prev)) return null
                } else {
                    out.add(c)
                    if (prev == 95 && !isDigit(c)) return null
                }
                prev = c
            }
            if (prev == 95) return null
            s = out.toIntArray()
        }
        val n = s.size
        var i = 0
        if (i < n && (s[i] == 43 || s[i] == 45)) i += 1
        val lower = (i until n).map { val c = s[it]; if (c in 65..90) c + 32 else c }
        if (lower == listOf(105, 110, 102) || lower == listOf(105, 110, 102, 105, 110, 105, 116, 121) || lower == listOf(110, 97, 110)) {
            return cStrtod(s)
        }
        var digits = 0
        while (i < n && isDigit(s[i])) { i += 1; digits += 1 }
        if (i < n && s[i] == 46) {
            i += 1
            while (i < n && isDigit(s[i])) { i += 1; digits += 1 }
        }
        if (digits == 0) return null
        if (i < n && (s[i] == 101 || s[i] == 69)) {
            i += 1
            if (i < n && (s[i] == 43 || s[i] == 45)) i += 1
            var ed = 0
            while (i < n && isDigit(s[i])) { i += 1; ed += 1 }
            if (ed == 0) return null
        }
        if (i != n) return null
        return cStrtod(s)
    }

    /**
     * Scene load: stored = (int)trunc((float)(float(text) * 1000.0)).
     * null where Python raises (unparsable text, NaN, infinity, float32 overflow) or the result exceeds Int64.
     */
    fun csvToStored(text: String): Long? {
        val d = pyFloat(text) ?: return null
        return storedFromDouble(d)
    }
    /** int(_f32(v * 1000.0)); null where Python raises or the result exceeds Int64. */
    internal fun storedFromDouble(v: Double): Long? {
        val x = v * 1000.0
        val f = x.toFloat()
        if (f.isInfinite() && !x.isInfinite()) return null       // struct.pack('<f') OverflowError
        return pyInt(f.toDouble())
    }

    /** Scene save: "%.3f" of stored / 1000. */
    fun storedToCsv(stored: Long): String = fmt3(stored.toDouble() / 1000.0)
    /** C printf "%.3f": exact binary value rounded half-even (finite input). */
    internal fun fmt3(x: Double): String {
        val s = BigDecimal(x).setScale(3, RoundingMode.HALF_EVEN).toPlainString()
        val negative = x < 0.0 || (x == 0.0 && 1.0 / x < 0.0)
        return if (negative && !s.startsWith("-")) "-$s" else s
    }

    /** RascalModelBridge::value(): C integer division (truncates toward zero). */
    fun bridgeValue(pid: Int, stored: Long): Long? {
        val p = row(pid) ?: return null
        return stored / p.scale
    }
    fun bridgeToStored(pid: Int, v: Long): Long? {
        val p = row(pid) ?: return null
        return v * p.scale       // wrapping, as Swift &*
    }

    // ------------------------------------------------------------------------------------------ display tables
    /** (raw mHz, text), 121 entries. */
    val freqTable: List<TableEntry> = listOf(
        TableEntry(20000, "20.0Hz"), TableEntry(21200, "21.2Hz"), TableEntry(22400, "22.4Hz"), TableEntry(23600, "23.6Hz"), TableEntry(25000, "25.0Hz"), TableEntry(26500, "26.5Hz"),
        TableEntry(28000, "28.0Hz"), TableEntry(30000, "30.0Hz"), TableEntry(31500, "31.5Hz"), TableEntry(33500, "33.5Hz"), TableEntry(35500, "35.5Hz"), TableEntry(37500, "37.5Hz"),
        TableEntry(40000, "40.0Hz"), TableEntry(42500, "42.5Hz"), TableEntry(45000, "45.0Hz"), TableEntry(47500, "47.5Hz"), TableEntry(50000, "50.0Hz"), TableEntry(53000, "53.0Hz"),
        TableEntry(56000, "56.0Hz"), TableEntry(60000, "60.0Hz"), TableEntry(63000, "63.0Hz"), TableEntry(67000, "67.0Hz"), TableEntry(71000, "71.0Hz"), TableEntry(75000, "75.0Hz"),
        TableEntry(80000, "80.0Hz"), TableEntry(85000, "85.0Hz"), TableEntry(90000, "90.0Hz"), TableEntry(95000, "95.0Hz"), TableEntry(100000, "100Hz"), TableEntry(106000, "106Hz"),
        TableEntry(112000, "112Hz"), TableEntry(118000, "118Hz"), TableEntry(125000, "125Hz"), TableEntry(132000, "132Hz"), TableEntry(140000, "140Hz"), TableEntry(150000, "150Hz"),
        TableEntry(160000, "160Hz"), TableEntry(170000, "170Hz"), TableEntry(180000, "180Hz"), TableEntry(190000, "190Hz"), TableEntry(200000, "200Hz"), TableEntry(212000, "212Hz"),
        TableEntry(224000, "224Hz"), TableEntry(236000, "236Hz"), TableEntry(250000, "250Hz"), TableEntry(265000, "265Hz"), TableEntry(280000, "280Hz"), TableEntry(300000, "300Hz"),
        TableEntry(315000, "315Hz"), TableEntry(335000, "335Hz"), TableEntry(355000, "355Hz"), TableEntry(375000, "375Hz"), TableEntry(400000, "400Hz"), TableEntry(425000, "425Hz"),
        TableEntry(450000, "450Hz"), TableEntry(475000, "475Hz"), TableEntry(500000, "500Hz"), TableEntry(530000, "530Hz"), TableEntry(560000, "560Hz"), TableEntry(600000, "600Hz"),
        TableEntry(630000, "630Hz"), TableEntry(670000, "670Hz"), TableEntry(710000, "710Hz"), TableEntry(750000, "750Hz"), TableEntry(800000, "800Hz"), TableEntry(850000, "850Hz"),
        TableEntry(900000, "900Hz"), TableEntry(950000, "950Hz"), TableEntry(1000000, "1.00kHz"), TableEntry(1060000, "1.06kHz"), TableEntry(1120000, "1.12kHz"), TableEntry(1180000, "1.18kHz"),
        TableEntry(1250000, "1.25kHz"), TableEntry(1320000, "1.32kHz"), TableEntry(1400000, "1.40kHz"), TableEntry(1500000, "1.50kHz"), TableEntry(1600000, "1.60kHz"), TableEntry(1700000, "1.70kHz"),
        TableEntry(1800000, "1.80kHz"), TableEntry(1900000, "1.90kHz"), TableEntry(2000000, "2.00kHz"), TableEntry(2120000, "2.12kHz"), TableEntry(2240000, "2.24kHz"), TableEntry(2360000, "2.36kHz"),
        TableEntry(2500000, "2.50kHz"), TableEntry(2650000, "2.65kHz"), TableEntry(2800000, "2.80kHz"), TableEntry(3000000, "3.00kHz"), TableEntry(3150000, "3.15kHz"), TableEntry(3350000, "3.35kHz"),
        TableEntry(3550000, "3.55kHz"), TableEntry(3750000, "3.75kHz"), TableEntry(4000000, "4.00kHz"), TableEntry(4250000, "4.25kHz"), TableEntry(4500000, "4.50kHz"), TableEntry(4750000, "4.75kHz"),
        TableEntry(5000000, "5.00kHz"), TableEntry(5300000, "5.30kHz"), TableEntry(5600000, "5.60kHz"), TableEntry(6000000, "6.00kHz"), TableEntry(6300000, "6.30kHz"), TableEntry(6700000, "6.70kHz"),
        TableEntry(7100000, "7.10kHz"), TableEntry(7500000, "7.50kHz"), TableEntry(8000000, "8.00kHz"), TableEntry(8500000, "8.50kHz"), TableEntry(9000000, "9.00kHz"), TableEntry(9500000, "9.50kHz"),
        TableEntry(10000000, "10.0kHz"), TableEntry(10600000, "10.6kHz"), TableEntry(11200000, "11.2kHz"), TableEntry(11800000, "11.8kHz"), TableEntry(12500000, "12.5kHz"), TableEntry(13200000, "13.2kHz"),
        TableEntry(14000000, "14.0kHz"), TableEntry(15000000, "15.0kHz"), TableEntry(16000000, "16.0kHz"), TableEntry(17000000, "17.0kHz"), TableEntry(18000000, "18.0kHz"), TableEntry(19000000, "19.0kHz"),
        TableEntry(20000000, "20.0kHz"),
    )
    data class Slice(val first: Int, val last: Int)
    /** slice (first, last) of freqTable used by each frequency parameter */
    val freqSlice: Map<Int, Slice> = mapOf(
        13 to Slice(0, 120), 40 to Slice(0, 120),
        17 to Slice(52, 120), 21 to Slice(52, 120), 25 to Slice(52, 120), 44 to Slice(52, 120), 48 to Slice(52, 120), 52 to Slice(52, 120),
        4 to Slice(0, 59), 31 to Slice(0, 59), 57 to Slice(0, 104), 58 to Slice(68, 110))
    /** (raw Q*1000, text), 41 entries. */
    val qTable: List<TableEntry> = listOf(
        TableEntry(100, "0.1"), TableEntry(110, "0.11"), TableEntry(125, "0.125"), TableEntry(140, "0.14"), TableEntry(160, "0.16"), TableEntry(180, "0.18"),
        TableEntry(200, "0.2"), TableEntry(220, "0.22"), TableEntry(250, "0.25"), TableEntry(280, "0.28"), TableEntry(320, "0.32"), TableEntry(350, "0.35"),
        TableEntry(400, "0.4"), TableEntry(450, "0.45"), TableEntry(500, "0.5"), TableEntry(560, "0.56"), TableEntry(630, "0.63"), TableEntry(700, "0.7"),
        TableEntry(800, "0.8"), TableEntry(900, "0.9"), TableEntry(1000, "1.0"), TableEntry(1100, "1.1"), TableEntry(1250, "1.25"), TableEntry(1400, "1.4"),
        TableEntry(1600, "1.6"), TableEntry(1800, "1.8"), TableEntry(2000, "2.0"), TableEntry(2200, "2.2"), TableEntry(2500, "2.5"), TableEntry(2800, "2.8"),
        TableEntry(3200, "3.2"), TableEntry(3500, "3.5"), TableEntry(4000, "4.0"), TableEntry(4500, "4.5"), TableEntry(5000, "5.0"), TableEntry(5600, "5.6"),
        TableEntry(6300, "6.3"), TableEntry(7000, "7.0"), TableEntry(8000, "8.0"), TableEntry(9000, "9.0"), TableEntry(10000, "10.0"),
    )
    const val ratioInfText = "INF : 1"
    val ratioTable: List<TableEntry> = listOf(
        TableEntry(1100, "1.1 : 1"), TableEntry(1300, "1.3 : 1"), TableEntry(1500, "1.5 : 1"), TableEntry(1700, "1.7 : 1"), TableEntry(2000, "2.0 : 1"),
        TableEntry(2500, "2.5 : 1"), TableEntry(3000, "3.0 : 1"), TableEntry(3500, "3.5 : 1"), TableEntry(4000, "4.0 : 1"), TableEntry(5000, "5.0 : 1"),
        TableEntry(6000, "6.0 : 1"), TableEntry(8000, "8.0 : 1"), TableEntry(10000, "10.0 : 1"), TableEntry(20000, "20.0 : 1"), TableEntry(999999, ratioInfText))
    val peqTypeText = listOf("Preak / Dip", "Low Shelv", "High Shelv", "High Pass", "Low Pass")   // spelling as in the binary

    private val freqSliceTables: Map<Int, List<TableEntry>> = freqSlice.mapValues { (_, s) -> freqTable.subList(s.first, s.last + 1) }

    /** Display table of a PEQFrequency / PEQQ parameter. null for other parameters and where Python raises. */
    fun tableFor(pid: Int): List<TableEntry>? {
        val p = row(pid) ?: return null
        if (p.expr == Expr.PEQ_FREQUENCY) return freqSliceTables[pid]
        if (p.expr == Expr.PEQ_Q) return qTable
        return null
    }

    internal fun snapDown(table: List<TableEntry>, raw: Long): Int {
        var idx = 0
        for ((i, e) in table.withIndex()) if (e.raw <= raw) idx = i
        return idx
    }

    // ------------------------------------------------------------------------------------------ expressions
    internal fun string(expr: Expr, v: Long): String? = when (expr) {
        Expr.DUMMY, Expr.VALUE -> "$v"
        Expr.ON_OFF -> if (v != 0L) "ON" else "OFF"
        Expr.LEVEL -> if (v <= -141) "-INF" else "${v}dB"
        Expr.PAN -> if (v == 0L) "C" else (if (v < 0) "L${-v}" else "R$v")
        Expr.COMP_THRESHOLD -> "${v}dB"
        Expr.COMP_ATTACK, Expr.COMP_RELEASE -> "${v}ms"
        Expr.PEQ_TYPE -> if (v in 0..4) peqTypeText[v.toInt()] else peqTypeText[0]
        Expr.PEQ_GAIN -> {
            if (v == 0L) "0dB" else {
                val a = if (v < 0) -v else v
                "${if (v < 0) "-" else ""}${a / 10}.${a % 10}dB"
            }
        }
        Expr.REV_REV_TIME -> "${cdiv(v, 10)}.${cmod(v, 10)}s"
        Expr.REV_DELAY -> "${cdiv(v, 10)}.${cmod(v, 10)}ms"
        Expr.PEQ_FREQUENCY, Expr.PEQ_Q, Expr.COMP_RATIO -> null          // Python raises ValueError
    }

    /** Expression::translate(v, type) for scalar (non table) expressions. */
    fun translate(pid: Int, v: Long, type: ExprType = ExprType.NUMBER): Value? {
        val p = row(pid) ?: return null
        if (type == ExprType.STRING) return string(p.expr, v)?.let { Value.StringValue(it) }
        if (type == ExprType.BOOL) return Value.BoolValue(v != 0L)
        if (p.expr == Expr.ON_OFF) return Value.IntValue(if (v != 0L) 1 else 0)
        return Value.IntValue(v)
    }

    /** Expression::value(bridgeValue, attribution, type): what YQParameterAccessor.value(type) returns. */
    fun exprValue(pid: Int, bridge: Long, type: ExprType = ExprType.NUMBER): Value? {
        val p = row(pid) ?: return null
        if (p.expr == Expr.PEQ_FREQUENCY || p.expr == Expr.PEQ_Q) {
            val t = tableFor(pid) ?: return null
            val idx = snapDown(t, bridge)
            return when (type) {
                ExprType.NUMBER -> Value.IntValue(t[idx].raw.toLong())
                ExprType.BOOL -> Value.BoolValue(false)
                ExprType.STRING -> Value.StringValue(t[idx].text)
                ExprType.INDEX -> Value.IntValue(idx.toLong())
            }
        }
        if (p.expr == Expr.COMP_RATIO) {
            var idx = 0
            for ((i, e) in ratioTable.withIndex()) if (e.raw.toLong() == bridge) idx = i
            if (type == ExprType.BOOL) return Value.BoolValue(idx != 0)
            if (type == ExprType.STRING) return Value.StringValue(ratioTable[idx].text)
            return Value.IntValue(idx.toLong())
        }
        return translate(pid, bridge, type)
    }

    /**
     * Expression::setValue(v, attribution, type): the bridge value handed to RascalModelBridge::setValue.
     * null where the original indexes out of bounds (Python returns None) and for a bad parameter id.
     */
    fun exprSetValue(pid: Int, v: Long, type: ExprType = ExprType.NUMBER): Long? {
        val p = row(pid) ?: return null
        if (p.expr == Expr.PEQ_FREQUENCY || p.expr == Expr.PEQ_Q) {
            val t = tableFor(pid) ?: return null
            if (type == ExprType.INDEX) return if (v >= 0 && v < t.size) t[v.toInt()].raw.toLong() else null
            if (type == ExprType.NUMBER) return t[snapDown(t, v)].raw.toLong()
            return 0
        }
        if (p.expr == Expr.COMP_RATIO) {
            return (if (v >= 0 && v < ratioTable.size) ratioTable[v.toInt()].raw else ratioTable[0].raw).toLong()
        }
        return v
    }

    internal enum class Field { INITIAL, MINIMUM, MAXIMUM }
    internal fun attrField(pid: Int, field: Field, type: ExprType): Value? {
        val p = row(pid) ?: return null
        val raw = if (field == Field.INITIAL) p.initial else (if (field == Field.MINIMUM) p.min else p.max)
        if (p.expr == Expr.PEQ_FREQUENCY || p.expr == Expr.PEQ_Q) {
            val t = tableFor(pid) ?: return null
            val i = pyIndex(raw, t.size) ?: return null
            return when (type) {
                ExprType.NUMBER -> Value.IntValue(t[i].raw.toLong())
                ExprType.BOOL -> Value.BoolValue(false)
                ExprType.STRING -> Value.StringValue(t[i].text)
                ExprType.INDEX -> Value.IntValue(raw.toLong())
            }
        }
        if (p.expr == Expr.COMP_RATIO) return ratioAttr(raw, type)
        return translate(pid, raw.toLong(), type)
    }
    /**
     * ExpressionCOMPRatio does not override initial/minimum/maximum: they go through translate(), which
     * formats tenths, so minimum(STRING) is "0.0 : 1" and maximum(STRING) "1.4 : 1".
     */
    internal fun ratioAttr(raw: Int, type: ExprType): Value {
        if (type == ExprType.BOOL) return Value.BoolValue(raw != 0)
        if (type == ExprType.STRING) return Value.StringValue("${cdiv(raw.toLong(), 10)}.${cmod(raw.toLong(), 10)} : 1")
        return Value.IntValue(raw.toLong())
    }
    fun exprInitial(pid: Int, type: ExprType = ExprType.NUMBER): Value? = attrField(pid, Field.INITIAL, type)
    fun exprMinimum(pid: Int, type: ExprType = ExprType.NUMBER): Value? = attrField(pid, Field.MINIMUM, type)
    fun exprMaximum(pid: Int, type: ExprType = ExprType.NUMBER): Value? = attrField(pid, Field.MAXIMUM, type)

    internal fun plain(v: Int, type: ExprType): Value {
        if (type == ExprType.BOOL) return Value.BoolValue(v != 0)
        if (type == ExprType.STRING) return Value.StringValue("$v")
        return Value.IntValue(v.toLong())
    }
    fun exprStep(pid: Int, type: ExprType = ExprType.NUMBER): Value? = row(pid)?.let { plain(it.step, type) }
    fun exprScaling(pid: Int, type: ExprType = ExprType.NUMBER): Value? = row(pid)?.let { plain(it.scaling, type) }

    // ------------------------------------------------------------------------------------------ EQ limit tables
    const val nFreq = 1025
    const val nGain = 361
    const val nQ = 41
    /** 1025-point log grid 20 Hz .. 20 kHz, each point rounded to 6 decimals (bundled as eq_ui_freq_grid.json). */
    val freqGrid: DoubleArray = AGResources.json("eq_ui_freq_grid.json").jDoubles()
    val kFreqIndex: Double = 1024.0 / StrictMath.log(1000.0)
    /** DSP-side Q grid (note 0.12 / 1.2 where the display table says 0.125 / 1.25). */
    val qGrid: DoubleArray = doubleArrayOf(
        0.1, 0.11, 0.12, 0.14, 0.16, 0.18, 0.2, 0.22, 0.25, 0.28, 0.32, 0.35, 0.4, 0.45, 0.5, 0.56, 0.63, 0.7,
        0.8, 0.9, 1.0, 1.1, 1.2, 1.4, 1.6, 1.8, 2.0, 2.2, 2.5, 2.8, 3.2, 3.5, 4.0, 4.5, 5.0, 5.6, 6.3, 7.0, 8.0,
        9.0, 10.0)
    data class BandInit(val limitSet: Int, val freq: Double, val q: Double, val gain: Double)
    /** (limit_set, default_freq, default_q, default_gain) for EQ bands 1..4 and the HPF ("band 5"). */
    val bandInit: List<BandInit> = listOf(
        BandInit(1, 125.0, 0.7, 0.0), BandInit(0, 1000.0, 0.7, 0.0), BandInit(0, 4000.0, 0.7, 0.0),
        BandInit(0, 10000.0, 0.7, 0.0), BandInit(1, 1000.0, 0.7071, 0.0))
    const val fltMin: Double = 1.17549435e-38

    internal class Limits {
        val gain = HashMap<Int, ShortArray>()
        val q = HashMap<Int, ByteArray>()
        val slot = HashMap<Int, IntArray>()
        val raw = HashMap<String, ByteArray>()
    }
    internal val limits: Limits by lazy {
        val meta = AGResources.json("eq_ui_limit_tables.json").jObj()
        val blob = AGResources.zlib("eq_ui_limit_tables.bin.zlib")
        val l = Limits()
        for ((name, v) in meta["tables"].jObj()) {
            val off = v.jArr()[0].jInt(); val size = v.jArr()[1].jInt()
            val raw = blob.copyOfRange(off, off + size)
            l.raw[name] = raw
            if (name.startsWith("gain")) {
                l.gain[name.substring(4).toInt()] = ShortArray(size / 2) {
                    ((raw[2 * it].toInt() and 0xFF) or ((raw[2 * it + 1].toInt() and 0xFF) shl 8)).toShort()
                }
            } else {
                l.q[name.substring(1).toInt()] = raw
            }
        }
        for ((k, v) in meta["slot"].jObj()) l.slot[k.toInt()] = v.jInts()
        l
    }
    /** Raw bytes of one limit table ("gain4", "q11", ...), for verification. */
    fun limitTableBytes(name: String): ByteArray? = limits.raw[name]
    val limitTableNames: List<String> get() = limits.raw.keys.sorted()

    internal fun slot(eqType: Int, band: Int): Int? {
        val t = if (eqType in 1..4) eqType else 0
        val b = pyIndex(band, bandInit.size) ?: return null
        return limits.slot[bandInit[b].limitSet]!![t]
    }

    /** Swift tuple (lo: Int, hi: Int). */
    data class Limit(val lo: Int, val hi: Int)

    /** (lo, hi) gain indices allowed at (q index, freq index); lo < 0 means "nothing allowed". */
    fun gainLimits(eqType: Int, band: Int, qi: Int, fi: Int): Limit? {
        val s = slot(eqType, band) ?: return null
        val t = limits.gain[s] ?: return null
        val o = (qi.toLong() * nFreq + fi) * 2
        val a = pyIndexL(o, t.size) ?: return null
        val b = pyIndexL(o + 1, t.size) ?: return null
        return Limit(t[a].toInt(), t[b].toInt())
    }
    fun qLimits(eqType: Int, band: Int, fi: Int, gi: Int): Limit? {
        val s = slot(eqType, band) ?: return null
        val t = limits.q[s] ?: return null
        val o = (fi.toLong() * nGain + gi) * 2
        val a = pyIndexL(o, t.size) ?: return null
        val b = pyIndexL(o + 1, t.size) ?: return null
        return Limit(t[a].toInt(), t[b].toInt())
    }

    fun freqIndex(f: Double): Int? {
        if (f >= 20000.0) return 1024
        if (f <= 20.0) return 0
        return pyInt(StrictMath.log(f * 0.05) * kFreqIndex + 0.5)?.toInt()
    }
    fun gainIndex(g: Double): Int? {
        if (g >= 18.0) return 360
        if (g <= -18.0) return 0
        return pyInt((g + 18.0) * 10.0 + 0.5)?.toInt()
    }
    /** eqLimit_GetQIndex: nearest entry of qGrid, ties go to the upper entry. */
    fun qIndex(q: Double): Int {
        if (q >= 10.0) return 40
        if (q <= 0.01) return 0
        var hi = 1
        while (q >= qGrid[hi]) hi += 1
        val lo = hi - 1
        return if ((q - qGrid[lo]) < (qGrid[hi] - qGrid[lo]) * 0.5) lo else hi
    }

    /** Swift tuples (ok: Bool, q / g / f: Double). */
    data class NormQ(val ok: Boolean, val q: Double)
    data class NormGain(val ok: Boolean, val g: Double)
    data class NormFreq(val ok: Boolean, val f: Double)
    data class FGQ(val f: Double, val g: Double, val q: Double)

    /** normalizeEQQ(f, g, &q, type, ch, band) -> (ok, q). */
    fun normalizeEQQ(f: Double, g: Double, qIn: Double, eqType: Int, band: Int): NormQ? {
        var q = qIn
        if (eqType != 0) {
            val b = pyIndex(band, bandInit.size) ?: return null
            q = bandInit[b].q
        }
        val fi = freqIndex(f) ?: return null
        val gi = gainIndex(g) ?: return null
        val (lo, hi) = qLimits(eqType, band, fi, gi) ?: return null
        if (lo < 0) return NormQ(false, q)
        val h = pyIndex(hi, qGrid.size) ?: return null
        val l = pyIndex(lo, qGrid.size) ?: return null
        return NormQ(true, pyMin(qGrid[h], pyMax(qGrid[l], q)))
    }

    /** normalizeEQGain(f, &g, q, type, ch, band) -> (ok, g). */
    fun normalizeEQGain(f: Double, gIn: Double, q: Double, eqType: Int, band: Int): NormGain? {
        var g = gIn
        if (eqType == 3 || eqType == 4) {
            val b = pyIndex(band, bandInit.size) ?: return null
            g = bandInit[b].gain
        }
        val fi = freqIndex(f) ?: return null
        val (lo, hi) = gainLimits(eqType, band, qIndex(q), fi) ?: return null
        if (lo < 0) return NormGain(false, g)
        return NormGain(true, pyMin(hi.toDouble() * 0.1 - 18.0, pyMax(lo.toDouble() * 0.1 - 18.0, g)))
    }

    /** normalizeEQFrequency(&f, gain, q, type, ch, band, previous) -> (ok, f). */
    fun normalizeEQFrequency(f: Double, g: Double, q: Double, eqType: Int, band: Int, prev: Double = 0.0): NormFreq? {
        val qi = qIndex(q)
        val gi = gainIndex(g) ?: return null
        val fi = freqIndex(f) ?: return null
        val s = slot(eqType, band) ?: return null
        val t = limits.gain[s] ?: return null
        fun valid(i: Int): Boolean {
            val o = (qi * nFreq + i) * 2
            return t[o].toInt() <= gi && gi <= t[o + 1].toInt()
        }
        if (valid(fi)) return NormFreq(true, f)
        if (prev > fltMin) {
            if (f >= prev && fi > 0) {
                var i = fi - 1
                while (i >= 0) {
                    if (valid(i)) return NormFreq(true, freqGrid[i])
                    i -= 1
                }
            }
            if (fi > 1023) return NormFreq(false, f)
            var i = fi + 1
            while (i < nFreq) {
                if (valid(i)) return NormFreq(true, freqGrid[i])
                i += 1
            }
            return NormFreq(false, f)
        }
        var d = 1
        while (fi - d >= 0 || fi + d < nFreq) {
            if (fi + d < nFreq && valid(fi + d)) return NormFreq(true, freqGrid[fi + d])
            if (fi - d >= 0 && valid(fi - d)) return NormFreq(true, freqGrid[fi - d])
            d += 1
        }
        return NormFreq(false, f)
    }

    /** normalizeEQParametersFromFilterType(&f, &g, &q, type, ch, band) -> (f, g, q) (always succeeds). */
    fun normalizeEQFromType(f: Double, g: Double, q: Double, eqType: Int, band: Int): FGQ? {
        val rq = normalizeEQQ(f, g, q, eqType, band) ?: return null
        if (rq.ok) return FGQ(f, g, rq.q)
        val rg = normalizeEQGain(f, g, rq.q, eqType, band) ?: return null
        if (rg.ok) return FGQ(f, rg.g, rq.q)
        val rf = normalizeEQFrequency(f, rg.g, rq.q, eqType, band, prev = 0.0) ?: return null
        if (rf.ok) return FGQ(rf.f, rg.g, rq.q)
        val b = pyIndex(band, bandInit.size) ?: return null
        return FGQ(bandInit[b].freq, bandInit[b].gain, bandInit[b].q)
    }

    // ------------------------------------------------------------------------------------------ EQ band ids, rounding
    /** Swift tuple (type, freq, gain, q). */
    data class BandIDs(val type: Int, val freq: Int, val gain: Int, val q: Int)

    /** channel 0/1, band 0..3 -> (type_id, freq_id, gain_id, q_id). Python tuple indexing on channel. */
    fun eqBandIDs(channel: Int, band: Int): BandIDs? {
        val c = pyIndex(channel, 2) ?: return null
        val base = intArrayOf(12, 39)[c] + band * 4
        return BandIDs(base, base + 1, base + 2, base + 3)
    }
    internal enum class EQRole { TYPE, FREQ, GAIN, Q }
    internal data class EQRoleEntry(val role: EQRole, val ch: Int, val band: Int)
    internal val eqRole: Map<Int, EQRoleEntry> = HashMap<Int, EQRoleEntry>().apply {
        for (ch in 0 until 2) {
            for (b in 0 until 4) {
                val ids = eqBandIDs(ch, b)!!
                put(ids.type, EQRoleEntry(EQRole.TYPE, ch, b)); put(ids.freq, EQRoleEntry(EQRole.FREQ, ch, b))
                put(ids.gain, EQRoleEntry(EQRole.GAIN, ch, b)); put(ids.q, EQRoleEntry(EQRole.Q, ch, b))
            }
        }
    }

    const val dirtyUI = 8        // mask used by agdsp_setParameter
    const val dirtyLoad = 3      // mask used by agdsp_loadScene

    /** RascalModelBridge::roundDownFreq (used only for the value passed to observers). */
    fun roundDownFreq(v: Long): Long {
        if (v > 18999999) return 19000000                    // sic: 20 kHz is never returned
        var r = 20000L
        for (e in freqTable.subList(0, 119)) if (e.raw <= v) r = e.raw.toLong()
        return r
    }
    fun roundUpFreq(v: Long): Long {
        for (e in freqTable.subList(0, 119)) if (e.raw >= v) return e.raw.toLong()
        return 19000000
    }
    fun roundDownQ(v: Long): Long {
        if (v > 8999) return 9000                            // sic: 10.0 is never returned
        var r = 100L
        for (e in qTable.subList(0, 39)) if (e.raw <= v) r = e.raw.toLong()
        return r
    }
    fun roundUpQ(v: Long): Long {
        for (e in qTable.subList(0, 39)) if (e.raw >= v) return e.raw.toLong()
        return 9000
    }

    // ------------------------------------------------------------------------------------------ compressor interlock
    /** Int32-range clamp for handing a 64-bit value to CompLevels (which takes Int); comparisons are unaffected. */
    private fun clampInt(v: Long): Int = v.coerceIn(Int.MIN_VALUE.toLong(), Int.MAX_VALUE.toLong()).toInt()

    /**
     * RascalModelBridge::normalizeCompValues(id, bridgeValue), wired to CompLevels' normalisers as described in
     * dsp-comp-levels.md section 3. Returns true when the write was handled here (replaced or vetoed).
     *
     * Not part of the Python reference (which only has the `normalize_comp` hook). Choices made where the spec
     * is silent: an unknown stored ratio means "no change" (generic write follows); a failed search vetoes the
     * write (observers are told to re-read), like a vetoed EQ frequency edit.
     */
    fun normalizeCompValues(store: ParameterStore, pid: Int, v: Long): Boolean {
        val thrId: Int
        if (pid in 6..8) thrId = 6 else if (pid in 33..35) thrId = 33 else return false
        val ratioId = thrId + 1; val gainId = thrId + 2
        val vals = store.values.copyOf()
        fun ratioIndex(raw: Long): Int? = ratioTable.indexOfFirst { it.raw.toLong() == raw }.takeIf { it >= 0 }
        val thrIdx = cdiv(vals[thrId], 1000) + 60
        val res: CompLevels.Normalized
        var failText: String? = null
        if (pid == thrId) {
            val ri = ratioIndex(vals[ratioId]) ?: run { store.log.add("no found ratio index"); return false }
            res = CompLevels.normalizeCompThreshold(ratioIdx = ri, gainMdb = clampInt(vals[gainId]), thrDB = clampInt(v))
            failText = "fail to normalize COMP threshold"
        } else if (pid == ratioId) {
            val ri = ratioIndex(v) ?: run { store.log.add("no found ratio index"); return false }
            res = CompLevels.normalizeCompRatio(thrIdx = clampInt(thrIdx), gainMdb = clampInt(vals[gainId]), ratioIdx = ri)
            failText = "invalid COMP ratio setting"
        } else {
            val ri = ratioIndex(vals[ratioId]) ?: run { store.log.add("no found ratio index"); return false }
            res = CompLevels.normalizeCompGain(ratioIdx = ri, thrIdx = clampInt(thrIdx), gainMdb = clampInt(v * 100))
        }
        if (res.status != 0) {
            if (failText != null) store.log.add(failText)
            store.onChanged(pid)
            return true
        }
        val nv = res.value
        if (res.changed && nv != null) {
            store.setStored(pid, nv.toLong())
            store.onChanged(pid)
            return true
        }
        return false
    }

    // ------------------------------------------------------------------------------------------ UI facade
    /** Display string of a stored value (the STRING expression). "" for an invalid id. */
    fun text(id: Int, stored: Int): String {
        if (!(id >= 0 && id < paramMax)) return ""
        val b = bridgeValue(id, stored.toLong()) ?: return ""
        return exprValue(id, b, ExprType.STRING)?.stringValue ?: ""
    }

    /**
     * The stored values the original ends up writing for one UI edit `setValue(id, bridgeValue)`: after EQ
     * normalisation and the compressor interlock. Only ids whose stored value changes are returned, plus
     * CompEQ.On (75) always when it is the edited id. An empty result means the edit was vetoed or is a no-op.
     */
    fun write(id: Int, bridgeValue: Int, values: IntArray): Map<Int, Int> = writeBridge(id, bridgeValue.toLong(), values)

    private fun writeBridge(id: Int, bridgeValue: Long, values: IntArray): Map<Int, Int> {
        if (!(id >= 0 && id < paramMax)) return emptyMap()
        val st = ParameterStore()
        for (i in 0 until minOf(paramMax, values.size)) st.values[i] = values[i].toLong()
        st.normalizeComp = ::normalizeCompValues
        val before = st.values.copyOf()
        st.setValue(id, bridgeValue)
        val out = LinkedHashMap<Int, Int>()
        for (i in 0 until paramMax) if (st.values[i] != before[i]) out[i] = clampInt(st.values[i])
        if (id == idCompEQOn) out[id] = clampInt(st.values[id])
        return out
    }

    // --- index-based entry points (every control as an integer slider over the INDEX expression type)
    /**
     * minimum...maximum of the INDEX expression type (table position for frequency / Q / ratio, the plain
     * integer steps for the others). min...min when max < min or the id is invalid (0...0).
     */
    fun indexRange(id: Int): IntRange {
        if (!(id >= 0 && id < paramMax)) return 0..0
        val lo = exprMinimum(id, ExprType.INDEX)?.intValue?.toInt() ?: return 0..0
        val hi = exprMaximum(id, ExprType.INDEX)?.intValue?.toInt() ?: lo
        return if (hi < lo) lo..lo else lo..hi
    }
    /** exprValue(id, bridgeValue(stored), INDEX), clamped into indexRange. */
    fun index(id: Int, stored: Int): Int {
        val r = indexRange(id)
        if (!(id >= 0 && id < paramMax)) return r.first
        val b = bridgeValue(id, stored.toLong()) ?: return r.first
        val v = exprValue(id, b, ExprType.INDEX)?.intValue ?: return r.first
        return minOf(r.last.toLong(), maxOf(r.first.toLong(), v)).toInt()
    }
    /** exprInitial(id, INDEX), clamped into indexRange. */
    fun initialIndex(id: Int): Int {
        val r = indexRange(id)
        if (!(id >= 0 && id < paramMax)) return r.first
        val v = exprInitial(id, ExprType.INDEX)?.intValue ?: return r.first
        return minOf(r.last.toLong(), maxOf(r.first.toLong(), v)).toInt()
    }
    /**
     * Display string for a control position: exprValue(exprSetValue(index, INDEX), STRING). "" when the index
     * is outside the table or the id is invalid. (Swift: `text(_:index:)`; renamed because Kotlin cannot overload
     * on the argument label alone.)
     */
    fun textIndex(id: Int, index: Int): String {
        if (!(id >= 0 && id < paramMax)) return ""
        val b = exprSetValue(id, index.toLong(), ExprType.INDEX) ?: return ""
        return exprValue(id, b, ExprType.STRING)?.stringValue ?: ""
    }
    /**
     * Like `write(id, bridgeValue, values)`, with the input passed through exprSetValue(id, index, INDEX) as the
     * original's accessor does for an INDEX-typed control. Empty when the index is outside the table.
     * (Swift: `write(id:index:values:)`.)
     */
    fun writeIndex(id: Int, index: Int, values: IntArray): Map<Int, Int> {
        if (!(id >= 0 && id < paramMax)) return emptyMap()
        val b = exprSetValue(id, index.toLong(), ExprType.INDEX) ?: return emptyMap()
        return writeBridge(id, b, values)
    }

    /** The selectable (bridge value, text) entries of a table parameter (frequency slice, Q, ratio); null otherwise. */
    fun choices(id: Int): List<TableEntry>? {
        if (!(id >= 0 && id < paramMax)) return null
        if (table[id].expr == Expr.COMP_RATIO) return ratioTable
        return tableFor(id)
    }

    /**
     * Bridge-value minimum...maximum. For table parameters (frequency, Q, ratio) these are the bridge values of
     * the first and last allowed table entry.
     */
    fun range(id: Int): IntRange {
        if (!(id >= 0 && id < paramMax)) return 0..0
        val p = table[id]
        val lo: Int; val hi: Int
        when (p.expr) {
            Expr.PEQ_FREQUENCY, Expr.PEQ_Q -> {
                lo = exprMinimum(id, ExprType.NUMBER)?.intValue?.toInt() ?: 0
                hi = exprMaximum(id, ExprType.NUMBER)?.intValue?.toInt() ?: 0
            }
            Expr.COMP_RATIO -> {
                lo = exprSetValue(id, p.min.toLong(), ExprType.INDEX)?.toInt() ?: 0
                hi = exprSetValue(id, p.max.toLong(), ExprType.INDEX)?.toInt() ?: 0
            }
            else -> { lo = p.min; hi = p.max }
        }
        return if (lo <= hi) lo..hi else hi..lo
    }

    /** Bridge value of the Attribution "initial" field (table entry for frequency / Q / ratio). */
    fun initial(id: Int): Int {
        if (!(id >= 0 && id < paramMax)) return 0
        val p = table[id]
        return when (p.expr) {
            Expr.PEQ_FREQUENCY, Expr.PEQ_Q -> exprInitial(id, ExprType.NUMBER)?.intValue?.toInt() ?: 0
            Expr.COMP_RATIO -> exprSetValue(id, p.initial.toLong(), ExprType.INDEX)?.toInt() ?: 0
            else -> p.initial
        }
    }
}

/**
 * RascalParameterDB + the write semantics of RascalModelBridge::setValue / CGRascalApp::agdsp_setParameter.
 *
 * `values[id]` are the stored ints (engineering value x 1000). `onTx()` is called where the original calls
 * SyncThread::syncRequest(); `onChanged(id)` where observers get onValueChanged. `normalizeComp` may be set to
 * `Params::normalizeCompValues` (or any (store, id, bridgeValue) -> Boolean); default: not handled, as in the reference.
 */
class ParameterStore {
    var values = LongArray(Params.paramMax)
    var dirty = IntArray(Params.paramMax)
    var editedCh1 = false
    var editedCh2 = false
    var editedReverb = false
    var normalizeComp: ((ParameterStore, Int, Long) -> Boolean)? = null
    var onTx: () -> Unit = {}
    var onChanged: (Int) -> Unit = {}
    val log = ArrayList<String>()

    private companion object {
        val ch1Keys = Scenes.sceneTypeKeys[4]!!.toHashSet()
        val ch2Keys = Scenes.sceneTypeKeys[8]!!.toHashSet()
        val revKeys = Scenes.sceneTypeKeys[11]!!.toHashSet()
    }

    /** RascalModelBridge::value */
    fun value(pid: Int): Long? {
        val i = Params.pyIndex(pid, values.size) ?: return null
        return Params.bridgeValue(pid, values[i])
    }

    /** RascalModelBridge::setValue(id, bridgeValue). Returns false where the Python reference raises (bad id). */
    fun setValue(pid: Int, v: Long): Boolean {
        if (normalizeEQ(pid, v)) return true
        val nc = normalizeComp
        if (nc != null && nc(this, pid, v)) return true
        val p = Params.row(pid) ?: return false
        return setStored(pid, v * p.scale)      // wrapping, as Swift &*
    }

    /** CGRascalApp::agdsp_setParameter(id, stored). Returns false where the Python reference raises (bad id). */
    fun setStored(pid: Int, stored: Long): Boolean {
        val i = Params.pyIndex(pid, values.size) ?: return false
        if (pid != Params.idCompEQOn && values[i] == stored) return true
        if (pid > 81) return true
        if (values[i] != stored) {
            values[i] = stored
            dirty[i] = dirty[i] or Params.dirtyUI
        }
        val key = Params.table[i].csvKey
        if (!editedCh1 && key != null && key in ch1Keys) {
            editedCh1 = true
        } else if (!editedCh2 && key != null && key in ch2Keys) {
            editedCh2 = true
        } else if (!editedReverb && key != null && key in revKeys) {
            editedReverb = true
        }
        if (pid == Params.idCompEQOn) dirty[i] = dirty[i] or Params.dirtyUI
        onTx()
        onChanged(pid)
        return true
    }

    /** RascalModelBridge::normalizeEQValues */
    private fun normalizeEQ(pid: Int, v: Long): Boolean {
        val role = Params.eqRole[pid] ?: return false
        val band = role.band
        val ids = Params.eqBandIDs(role.ch, band)!!
        if (role.role == Params.EQRole.TYPE) {
            val f = values[ids.freq].toDouble() / 1000.0; val g = values[ids.gain].toDouble() / 1000.0; val q = values[ids.q].toDouble() / 1000.0
            val r = Params.normalizeEQFromType(f, g, q, clampEqType(v), band) ?: return false
            if (r.f != f) setStored(ids.freq, Params.pyInt(r.f * 1000.0) ?: 0)
            if (r.g != g) setStored(ids.gain, Params.pyInt(r.g * 1000.0) ?: 0)
            if (r.q != q) setStored(ids.q, Params.pyInt(r.q * 1000.0) ?: 0)
            return false                      // the type itself is then written generically
        }
        val eqType = clampEqType(Params.pyInt(values[ids.type].toDouble() / 1000.0) ?: 0)
        when (role.role) {
            Params.EQRole.FREQ -> {
                val g = values[ids.gain].toDouble() / 1000.0; val q = values[ids.q].toDouble() / 1000.0; val prev = values[ids.freq].toDouble() / 1000.0
                val f = v.toDouble() / 1000.0
                val r = Params.normalizeEQFrequency(f, g, q, eqType, band, prev = prev) ?: return false
                if (!r.ok) {
                    log.add("freq: limited by Previous value")
                    onChanged(pid)                // UI re-reads the unchanged value
                    return true
                }
                if (r.f == f) return false
                setStored(ids.freq, Params.pyInt(r.f * 1000.0) ?: 0)
                onChanged(pid)
                return true
            }
            Params.EQRole.Q -> {
                val f = values[ids.freq].toDouble() / 1000.0; val g = values[ids.gain].toDouble() / 1000.0
                val q = v.toDouble() / 1000.0
                val r = Params.normalizeEQQ(f, g, q, eqType, band) ?: return false
                if (!r.ok) {
                    onChanged(pid)
                    return true
                }
                if (r.q == q) return false
                setStored(ids.q, Params.pyInt(r.q * 1000.0) ?: 0)
                onChanged(pid)
                return true
            }
            else -> {                             // gain: v is tenths of a dB
                val f = values[ids.freq].toDouble() / 1000.0; val q = values[ids.q].toDouble() / 1000.0
                val g = v.toDouble() / 10.0
                val r = Params.normalizeEQGain(f, g, q, eqType, band) ?: return false
                if (!r.ok) {
                    onChanged(pid)
                    return true
                }
                if (r.g == g) return false
                setStored(ids.gain, Params.pyInt(r.g * 1000.0) ?: 0)
                onChanged(pid)
                return true
            }
        }
    }

    /**
     * The EQ normalisers take the filter type as Int; Swift passes a 64-bit Int. Only 0 / 1...4 / 3...4 / != 0
     * are tested, so saturating into Int keeps every outcome.
     */
    private fun clampEqType(t: Long): Int = if (t > Int.MAX_VALUE) Int.MAX_VALUE else if (t < Int.MIN_VALUE) Int.MIN_VALUE else t.toInt()
}
