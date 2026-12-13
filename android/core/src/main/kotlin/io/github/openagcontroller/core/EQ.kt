package io.github.openagcontroller.core

import kotlin.math.abs
import kotlin.math.floor
import kotlin.math.sqrt
import kotlin.math.truncate

/**
 * Parametric EQ / high-pass filter coefficient path ("dd_1iirdgn" biquad designer + SyncThread glue).
 * Operation-by-operation port of reference/eq_hpf.py (everything except the UI-side limiting),
 * via app/Sources/AGCore/EQ.swift.
 *
 * Coefficient sign convention: y[n] = b0*x[n] + b1*x[n-1] + b2*x[n-2] + a1*y[n-1] + a2*y[n-2].
 */
object EQ {
    // ------------------------------------------------------------------------------------ constants
    const val FS: Double = 48000.0
    const val SCALE: Double = 0.5
    val FLT_MIN: Double = java.lang.Float.MIN_NORMAL.toDouble()   // 0x1p-126
    const val SQRT_HALF: Double = 0.70710678118654757

    const val FT_1ST_THROUGH = 0; const val FT_1ST_LPF = 1; const val FT_1ST_HPF = 2; const val FT_1ST_LSH = 3
    const val FT_1ST_HSH = 4
    const val FT_2ND_THROUGH = 10; const val FT_2ND_LPF = 11; const val FT_2ND_HPF = 12; const val FT_2ND_BPF = 13
    const val FT_2ND_BEF = 14
    const val FT_2ND_PEAK = 15; const val FT_2ND_LSH = 16; const val FT_2ND_HSH = 17
    val filterTypeNames: Map<Int, String> = mapOf(
        0 to "1st order through", 1 to "1st order low pass", 2 to "1st order high pass",
        3 to "1st order low shelving", 4 to "1st order high shelving",
        10 to "2nd order through", 11 to "2nd order low pass", 12 to "2nd order high pass",
        13 to "2nd order band pass", 14 to "2nd order band eliminate", 15 to "2nd order peak/dip",
        16 to "2nd order low shelving", 17 to "2nd order high shelving",
    )
    const val MODE_16BIT = 0; const val MODE_28BIT = 1

    /** EQn.<band>.Type parameter value (0..4) -> filter type code. */
    val eqTypeParamToFT: IntArray = intArrayOf(15, 16, 17, 12, 11)

    /** 121 frequencies (Hz), 41 Q values, 73 gains (dB) the device accepts (snap grids). */
    val freqTable: DoubleArray = doubleArrayOf(
        20.0, 21.2, 22.4, 23.6, 25.0, 26.5, 28.0, 30.0, 31.5, 33.5, 35.5, 37.5, 40.0, 42.5, 45.0, 47.5, 50.0, 53.0, 56.0, 60.0,
        63.0, 67.0, 71.0, 75.0, 80.0, 85.0, 90.0, 95.0, 100.0, 106.0, 112.0, 118.0, 125.0, 132.0, 140.0, 150.0, 160.0, 170.0, 180.0, 190.0,
        200.0, 212.0, 224.0, 236.0, 250.0, 265.0, 280.0, 300.0, 315.0, 335.0, 355.0, 375.0, 400.0, 425.0, 450.0, 475.0, 500.0, 530.0, 560.0, 600.0,
        630.0, 670.0, 710.0, 750.0, 800.0, 850.0, 900.0, 950.0, 1000.0, 1060.0, 1120.0, 1180.0, 1250.0, 1320.0, 1400.0, 1500.0, 1600.0, 1700.0, 1800.0, 1900.0,
        2000.0, 2120.0, 2240.0, 2360.0, 2500.0, 2650.0, 2800.0, 3000.0, 3150.0, 3350.0, 3550.0, 3750.0, 4000.0, 4250.0, 4500.0, 4750.0, 5000.0, 5300.0, 5600.0, 6000.0,
        6300.0, 6700.0, 7100.0, 7500.0, 8000.0, 8500.0, 9000.0, 9500.0, 10000.0, 10600.0, 11200.0, 11800.0, 12500.0, 13200.0, 14000.0, 15000.0, 16000.0, 17000.0, 18000.0, 19000.0,
        20000.0)
    val qTable: DoubleArray = doubleArrayOf(
        0.1, 0.11, 0.12, 0.14, 0.16, 0.18, 0.2, 0.22, 0.25, 0.28, 0.32, 0.35, 0.4, 0.45, 0.5, 0.56, 0.63, 0.7, 0.8, 0.9,
        1.0, 1.1, 1.2, 1.4, 1.6, 1.8, 2.0, 2.2, 2.5, 2.8, 3.2, 3.5, 4.0, 4.5, 5.0, 5.6, 6.3, 7.0, 8.0, 9.0, 10.0)
    val gainTable: DoubleArray = DoubleArray(73) { -18.0 + 0.5 * it.toDouble() }

    /** One of the 4 EQ bands or the HPF of a channel strip. */
    data class Band(
        val name: String,
        val addresses: IntArray,   // DSP address for channel 0 / 1
        val mode: Int,
        val ftype: Int,            // initial filter type
        val q: Double,             // initial Q
    )
    val BANDS: List<Band> = listOf(
        Band(name = "Low", addresses = intArrayOf(75, 102), mode = 1, ftype = 16, q = 0.7),
        Band(name = "MidLow", addresses = intArrayOf(85, 112), mode = 0, ftype = 15, q = 0.7),
        Band(name = "MidHigh", addresses = intArrayOf(90, 117), mode = 0, ftype = 15, q = 0.7),
        Band(name = "High", addresses = intArrayOf(95, 122), mode = 0, ftype = 17, q = 0.7),
        Band(name = "HPF", addresses = intArrayOf(21, 33), mode = 1, ftype = 12, q = 0.7071),
    )
    const val BAND_LOW = 0; const val BAND_MIDLOW = 1; const val BAND_MIDHIGH = 2; const val BAND_HIGH = 3
    const val BAND_HPF = 4

    /** On/off switch sent by syncCompEQParams. */
    data class Switch(val paramID: Int, val address: Int, val name: String)
    val SWITCHES: List<Switch> = listOf(
        Switch(paramID = 3, address = 31, name = "HPF1.On"), Switch(paramID = 5, address = 57, name = "Comp1.On"),
        Switch(paramID = 11, address = 100, name = "EQ1.On"), Switch(paramID = 30, address = 43, name = "HPF2.On"),
        Switch(paramID = 32, address = 72, name = "Comp2.On"), Switch(paramID = 38, address = 127, name = "EQ2.On"),
    )
    const val SWITCH_UNITY: Int = 0x4000
    const val CMD_DSP_WRITE: Int = 0x1000
    const val PARAMS_PER_CHANNEL = 27

    // ------------------------------------------------------------------------------------ gain limit table
    internal class GainLimit(val qRow: IntArray, val rows: List<IntArray>)
    /** [ftype 11...17][mode 0...1] */
    internal val gainLimit: Map<Int, Map<Int, GainLimit>> by lazy {
        val out = HashMap<Int, Map<Int, GainLimit>>()
        val types = AGResources.json("eq_gain_limit.json").jObj()["types"].jObj()
        for ((ft, modesAny) in types) {
            val fti = ft.toIntOrNull() ?: continue
            val m = HashMap<Int, GainLimit>()
            for ((mo, tAny) in modesAny.jObj()) {
                val moi = mo.toIntOrNull() ?: continue
                val t = tAny.jObj()
                m[moi] = GainLimit(t["q_row"].jInts(), t["rows"].jArr().map { it.jInts() })
            }
            out[fti] = m
        }
        out
    }

    data class GainIndexLimits(val min: Int, val max: Int)

    /**
     * (min, max) allowed index into gainTable for a filter type 11...17.
     * Arguments outside the table (the reference raises) give the unrestricted range (0, 72).
     */
    fun gainIndexLimits(ftype: Int, mode: Int, qIndex: Int, freqIndex: Int): GainIndexLimits {
        val t = gainLimit[ftype]?.get(mode)
        if (t == null || qIndex < 0 || qIndex >= t.qRow.size) return GainIndexLimits(0, 72)
        val r = t.qRow[qIndex]
        if (!(r >= 0 && r < t.rows.size && freqIndex >= 0 && freqIndex < t.rows[r].size)) return GainIndexLimits(0, 72)
        return GainIndexLimits(0, t.rows[r][freqIndex])
    }

    // ------------------------------------------------------------------------------------ filter design
    /** libm pow(base, e) as the reference computes it; see [Libm]. */
    internal fun libmPow(base: Double, e: Double): Double = Libm.pow(base, e)
    private fun pow10(x: Double): Double = libmPow(10.0, x)

    /** Real-valued coefficients [b0, b1, b2, a1, a2], or null when Q is rejected (Q < FLT_MIN). */
    fun designBiquad(ftype: Int, fs: Double, freq: Double, q: Double, gainDB: Double): DoubleArray? {
        val t = Libm.tan(freq * 6.283185307179586 * (1.0 / fs) * 0.5)
        val t2 = t * t
        val a = pow10(abs(gainDB) * 0.05)
        val boost = gainDB >= 0.0
        val c = DoubleArray(5)

        if (ftype == FT_1ST_THROUGH || ftype == FT_2ND_THROUGH) {
            c[0] = 1.0
            return c
        }
        if (ftype == FT_1ST_LPF) {
            val d = t + 1.0
            val g = pow10(gainDB / 20.0)
            c[0] = g * t / d
            c[1] = c[0]
            c[3] = (1.0 - t) / d
            return c
        }
        if (ftype == FT_1ST_HPF) {
            val d = t + 1.0
            val g = pow10(gainDB / 20.0)
            c[0] = g / d
            c[1] = -c[0]
            c[3] = (1.0 - t) / d
            return c
        }
        if (ftype == FT_1ST_LSH) {
            if (boost) {
                val ta = t / a
                val d = ta + 1.0
                c[0] = (t + 1.0) / d
                c[1] = -(1.0 - t) / d
                c[3] = (1.0 - ta) / d
            } else {
                val d = t + 1.0
                val ta = t / a
                c[0] = (ta + 1.0) / d
                c[1] = -(1.0 - ta) / d
                c[3] = (1.0 - t) / d
            }
            return c
        }
        if (ftype == FT_1ST_HSH) {
            val ia = 1.0 / a
            if (boost) {
                val d = t + ia
                c[0] = (t + 1.0) / d
                c[1] = -(1.0 - t) / d
                c[3] = (ia - t) / d
            } else {
                val d = t + 1.0
                c[0] = (t + ia) / d
                c[1] = -(ia - t) / d
                c[3] = (1.0 - t) / d
            }
            return c
        }

        // every remaining type checks Q
        if (FLT_MIN > q) return null
        if (!(ftype >= 11 && ftype <= 17)) return c

        val tq = t / q
        val d0 = (tq + 1.0) + t2
        val a2Plain = -((1.0 - tq) + t2)
        when (ftype) {
            FT_2ND_LPF -> {
                val g = pow10(gainDB / 20.0)
                c[0] = g * t2 / d0
                c[1] = c[0] + c[0]
                c[2] = c[0]
                c[3] = 2.0 * (1.0 - t2) / d0
                c[4] = a2Plain / d0
            }
            FT_2ND_HPF -> {
                val g = pow10(gainDB / 20.0)
                c[0] = g / d0
                c[1] = -2.0 * c[0]
                c[2] = c[0]
                c[3] = 2.0 * (1.0 - t2) / d0
                c[4] = a2Plain / d0
            }
            FT_2ND_BPF -> {
                c[0] = t / (q * d0)
                c[1] = 0.0
                c[2] = -c[0]
                c[3] = 2.0 * (1.0 - t2) / d0
                c[4] = a2Plain / d0
            }
            FT_2ND_BEF -> {
                c[0] = (t2 + 1.0) / d0
                c[3] = 2.0 * (1.0 - t2) / d0
                c[1] = -c[3]
                c[2] = c[0]
                c[4] = a2Plain / d0
            }
            FT_2ND_PEAK -> {
                val atq = a * t / q
                if (boost) {
                    val d = d0
                    c[0] = ((atq + 1.0) + t2) / d
                    c[1] = -2.0 * (1.0 - t2) / d
                    c[2] = ((1.0 - atq) + t2) / d
                    c[3] = -c[1]
                    c[4] = a2Plain / d
                } else {
                    val d = (atq + 1.0) + t2
                    c[0] = d0 / d
                    c[1] = -2.0 * (1.0 - t2) / d
                    c[2] = ((1.0 - tq) + t2) / d
                    c[3] = -c[1]
                    c[4] = -((1.0 - atq) + t2) / d
                }
            }
            FT_2ND_LSH -> {
                val tsq = t / (sqrt(a) * q)
                val t2a = t2 / a
                if (boost) {
                    val d = (tsq + 1.0) + t2a
                    c[0] = d0 / d
                    c[1] = -2.0 * (1.0 - t2) / d
                    c[2] = (t2 + (1.0 - tq)) / d
                    c[3] = 2.0 * (1.0 - t2a) / d
                    c[4] = -((1.0 - tsq) + t2a) / d
                } else {
                    val d = d0
                    c[0] = ((tsq + 1.0) + t2a) / d
                    c[1] = -2.0 * (1.0 - t2a) / d
                    c[2] = (t2a + (1.0 - tsq)) / d
                    c[3] = 2.0 * (1.0 - t2) / d
                    c[4] = a2Plain / d
                }
            }
            else -> { // FT_2ND_HSH
                val ia = 1.0 / a
                val tsq = t / (sqrt(a) * q)
                if (boost) {
                    val d = (ia + tsq) + t2
                    c[0] = d0 / d
                    c[1] = -2.0 * (1.0 - t2) / d
                    c[2] = (t2 + (1.0 - tq)) / d
                    c[3] = 2.0 * (ia - t2) / d
                    c[4] = -((ia - tsq) + t2) / d
                } else {
                    val d = d0
                    c[0] = ((ia + tsq) + t2) / d
                    c[1] = -2.0 * (ia - t2) / d
                    c[2] = (t2 + (ia - tsq)) / d
                    c[3] = 2.0 * (1.0 - t2) / d
                    c[4] = a2Plain / d
                }
            }
        }
        return c
    }

    // ------------------------------------------------------------------------------------ quantisation
    internal const val P15: Double = 32768.0
    internal const val P27: Double = 134217728.0

    /** cvttsd2si semantics: out-of-range (or NaN) gives INT_MIN. `v` is already an integral value. */
    internal fun toInt32(v: Double): Long {
        if (v != v || v >= 2147483648.0 || v < -2147483648.0) return -2147483648L
        return v.toLong()
    }

    private fun round16(c: Double, scale: Double): Double =
        toInt32(floor(c * P15 * scale + 0.5)).toDouble() / P15 / scale

    private fun bad16(v: Double): Boolean = v >= P15 || v < -P15

    internal val compSumOneB1: Set<Int> = setOf(4, 11, 14, 15, 17)
    internal val compRoundOnly: Set<Int> = setOf(0, 3, 10, 16)
    internal val compSumZeroB1: Set<Int> = setOf(2, 12, 13)
    internal val compSumOneA1: Set<Int> = setOf(1)

    data class Compensated(val code: Int, val coefs: DoubleArray)

    /**
     * Cdd_1iirdgn::CompFilter. code 3 = one coefficient was adjusted, 0 = nothing adjusted,
     * other non-zero = range error (2 per offending coefficient).
     */
    fun compensate16bit(ftype: Int, coefs: DoubleArray, scale: Double = SCALE): Compensated {
        val second = ftype >= 10
        if (!(compSumOneB1.contains(ftype) || compRoundOnly.contains(ftype) || compSumZeroB1.contains(ftype)
              || compSumOneA1.contains(ftype))) {
            return Compensated(0, doubleArrayOf(1.0, 0.0, 0.0, 0.0, 0.0))
        }
        val q = DoubleArray(5)
        val used = if (second) intArrayOf(0, 1, 2, 3, 4) else intArrayOf(0, 1, 3)
        var err = 0
        for (i in used) {
            q[i] = round16(coefs[i], scale)
            if (bad16(q[i])) err += 2
        }
        if (compRoundOnly.contains(ftype) || err != 0) return Compensated(err, q)

        val base: Double; val idx: Int; val target: Double
        if (compSumOneA1.contains(ftype)) {
            base = q[0] + q[1]; idx = 3; target = 1.0
        } else if (compSumOneB1.contains(ftype)) {
            var b = q[0] + q[3]
            if (second) b = b + (q[2] + q[4])
            base = b; idx = 1; target = 1.0
        } else {
            base = if (second) (q[0] + q[2]) else q[0]
            idx = 1; target = 0.0
        }

        val orig = q[idx]
        var best = orig
        var bestSum = orig + base
        val n = toInt32(floor(P15 * orig * scale))
        for (k in 1 until 10) {
            for (candN in longArrayOf(n + k, n - k)) {
                val cand = candN.toDouble() / P15 / scale
                if (bad16(cand)) continue
                val s = base + cand
                if (abs(bestSum - target) > abs(s - target)) {
                    bestSum = s; best = cand
                }
            }
        }
        if (best != orig) {
            q[idx] = best
            return Compensated(3, q)
        }
        return Compensated(0, q)
    }

    /** Cdd_1iirdgn::OutHex16b -> (word, error). */
    private fun word16(c: Double, scale: Double): IntArray {
        if (c == 0.0) return intArrayOf(0, 0)
        val v = floor(c * scale * P15)
        if (v != v || v >= P15 || v < -P15) return intArrayOf(0xFFFF, 2)   // NaN: the reference raises
        return intArrayOf(v.toInt() and 0xFFFF, 0)
    }

    /** Cdd_1iirdgn::OutHex28b -> (hi word, lo word, error). 28-bit two's complement, split 16 + 12. */
    private fun words28(c: Double, scale: Double): IntArray {
        if (c == 0.0) return intArrayOf(0, 0, 0)
        val v = floor(c * scale * P27 + 0.5)
        if (v != v || v >= P27 || v < -P27) return intArrayOf(0xFFFF, 0xFFFF, 2)   // NaN: the reference raises
        val iv = v.toLong() and 0xFFFF_FFFFL
        return intArrayOf(((iv shr 12) and 0xFFFF).toInt(), (iv and 0xFFF).toInt(), 0)
    }

    data class DesignWords(val status: Int, val words: IntArray?)

    /**
     * Equivalent of the original dd_1iirdgn(ARG*, DSP_PARAM*).
     * status 0 = ok, -2 = freq above fs/2 (words null), -1 = Q rejected (words null) or coefficient overflow.
     * mode 0: words[0,2,4,6,8] = b0,b1,b2,a1,a2; mode 1: words[2i] = bits 27..12, words[2i+1] = bits 11..0.
     */
    fun iirDesignWords(ftype: Int, mode: Int, fs: Double, freq: Double, q: Double, gainDB: Double,
                       scale: Double = SCALE): DesignWords {
        if (freq > truncate(fs / 2)) return DesignWords(-2, null)
        var c = designBiquad(ftype = ftype, fs = fs, freq = freq, q = q, gainDB = gainDB) ?: return DesignWords(-1, null)
        if (mode == 0) c = compensate16bit(ftype = ftype, coefs = c, scale = scale).coefs
        val words = IntArray(10)
        var err = 0
        val idxs = if (ftype >= 10) intArrayOf(0, 1, 2, 3, 4) else intArrayOf(0, 1, 3)
        for (i in idxs) {
            if (mode == 0) {
                val (w, e) = word16(c[i], scale)
                words[2 * i] = w
                err += e
            } else {
                val (hi, lo, e) = words28(c[i], scale)
                words[2 * i] = hi; words[2 * i + 1] = lo
                err += e
            }
        }
        return DesignWords(if (err != 0) -1 else 0, words)
    }

    // ------------------------------------------------------------------------------------ snapping / validation
    data class Snapped(val value: Double, val index: Int)

    /** RascalConv::SearchValue: nearest table entry (ties go to the higher entry). */
    fun snap(value: Double, table: DoubleArray): Snapped {
        val n = table.size
        if (table[0] >= value) return Snapped(table[0], 0)
        for (i in 1 until n) {
            if (!(table[i] >= value)) continue
            if (table[i] == value) return Snapped(value, i)
            val lo = table[i - 1]; val hi = table[i]
            return if ((value - lo) < (hi - value)) Snapped(lo, i - 1) else Snapped(hi, i)
        }
        return Snapped(table[n - 1], n - 1)
    }

    data class Validated(val ftype: Int, val mode: Int, val freq: Double, val q: Double, val gainDB: Double)

    /** Snap freq/Q/gain to the grids and clamp the gain with the limit table. */
    fun validate(ftype: Int, mode: Int, freq: Double, q: Double, gainDB: Double): Validated {
        var ft = ftype; var mo = mode
        if (!(10 <= ft && ft <= 17)) ft = FT_2ND_THROUGH
        if (!(0 <= mo && mo <= 1)) mo = 1
        val (f, fi) = snap(freq, freqTable)
        val (qv, qi) = snap(q, qTable)
        var (g, gi) = snap(gainDB, gainTable)
        if (ft >= 11) {
            val (lo, hi) = gainIndexLimits(ftype = ft, mode = mo, qIndex = qi, freqIndex = fi)
            if (gi < lo) gi = lo else if (gi > hi) gi = hi
            g = gainTable[gi]
        }
        return Validated(ft, mo, f, qv, g)
    }

    // ------------------------------------------------------------------------------------ messages
    /** [address, count-1, words...] as little-endian uint16. */
    fun wordsToPayload(address: Int, words: IntArray): ByteArray {
        val all = intArrayOf(address, (words.size - 1) and 0xFFFF) + words
        val out = ByteArray(2 * all.size)
        for ((k, w) in all.withIndex()) { out[2 * k] = (w and 0xFF).toByte(); out[2 * k + 1] = ((w shr 8) and 0xFF).toByte() }
        return out
    }

    /**
     * Engineering value -> value * 1000 rounded half-to-even, kept as an integral Double
     * (the reference's Python int converted back to float).
     */
    private fun milliD(v: Double): Double = Math.rint(v * 1000.0)

    /** Engineering value -> integer the parameter DB holds (value * 1000). Saturates; NaN gives 0. */
    fun milli(v: Double): Long {
        val m = milliD(v)
        if (m != m) return 0
        if (m >= 9.2e18) return Long.MAX_VALUE
        if (m <= -9.2e18) return Long.MIN_VALUE
        return m.toLong()
    }

    data class BandDesign(
        var status: Int,          // 0 ok / -1, -2 = dd_1iirdgn failure (the app then sends nothing)
        var ftype: Int,
        var mode: Int,
        var freq: Double,
        var q: Double,            // effective Q handed to the designer
        var gain: Double,         // effective gain handed to the designer
        var snappedQ: Double,
        var snappedGain: Double,
        var words: IntArray?,     // 10 words (28-bit mode) or 5 words (16-bit mode); null on failure
    )

    /**
     * Engineering parameters of one band -> effective parameters + DSP words.
     * band 0...3 = Low, MidLow, MidHigh, High; 4 = HPF (only `freq` is used for the HPF).
     * type = EQn.<band>.Type value 0...4 (peak, low shelf, high shelf, high pass, low pass); null keeps the band default.
     * Returns null where the reference raises: band outside 0...4, or a type that maps outside the table.
     */
    fun eqBandDesign(band: Int, type: Double? = null, freq: Double = 1000.0, gain: Double = 0.0,
                     q: Double = 0.7): BandDesign? {
        if (!(band >= 0 && band < BANDS.size)) return null
        val b = BANDS[band]
        var ftype = b.ftype
        val f = milliD(freq) * 0.001
        val qv: Double; val g: Double
        if (band == BAND_HPF) {
            qv = b.q; g = 0.0
        } else {
            g = milliD(gain) * 0.001
            qv = milliD(q) * 0.001
            if (type != null) {
                val m = milliD(type)
                if (!(m == m && abs(m) < 1e15)) return null
                val mi = m.toLong() + 500
                var idx = if (mi >= 0) mi / 1000 else -((-mi + 999) / 1000)     // floor division
                if (idx < 0) idx += eqTypeParamToFT.size                       // Python negative index
                if (!(idx >= 0 && idx < eqTypeParamToFT.size)) return null
                ftype = eqTypeParamToFT[idx.toInt()]
            }
        }
        val v = validate(ftype = ftype, mode = b.mode, freq = f, q = qv, gainDB = g)
        var qEff = v.q; var gEff = v.gainDB
        if (v.ftype >= 11 && !(v.ftype == 13 || v.ftype == 14 || v.ftype == 15)) {
            qEff = SQRT_HALF
            if (!(v.ftype == 16 || v.ftype == 17)) gEff = 0.0
        }
        val (status, words) = iirDesignWords(ftype = v.ftype, mode = v.mode, fs = FS, freq = v.freq, q = qEff,
                                             gainDB = gEff, scale = SCALE)
        val out = BandDesign(status = status, ftype = v.ftype, mode = v.mode, freq = v.freq, q = qEff, gain = gEff,
                             snappedQ = v.q, snappedGain = v.gainDB, words = null)
        if (status != 0) return out
        if (words != null) {
            out.words = if (v.mode == 1) words else IntArray((words.size + 1) / 2) { words[2 * it] }
        }
        return out
    }

    /** DSP address, words and the message to send for one band or switch. */
    data class BandMessage(val address: Int, val words: IntArray, val message: RascalMessage)

    /**
     * One channel-EQ band or the HPF -> DSP address, words and the message to send; null if the design failed.
     * channel 0/1.
     */
    fun eqBandMessage(channel: Int, band: Int, type: Double? = null, freq: Double = 1000.0,
                      gain: Double = 0.0, q: Double = 0.7): BandMessage? {
        if (!(channel >= 0 && channel < 2)) return null
        val d = eqBandDesign(band = band, type = type, freq = freq, gain = gain, q = q) ?: return null
        if (d.status != 0) return null
        val words = d.words ?: return null
        val address = BANDS[band].addresses[channel]
        return BandMessage(address, words, RascalMessage(CMD_DSP_WRITE, wordsToPayload(address = address, words = words)))
    }

    /** HPF/COMP/EQ on-off (index into SWITCHES). words = [bypass gain, effect gain]: exactly one is 0x4000. */
    fun switchMessage(index: Int, on: Boolean): BandMessage {
        val address = SWITCHES[index].address
        val words = intArrayOf(if (on) 0 else SWITCH_UNITY, if (on) SWITCH_UNITY else 0)
        return BandMessage(address, words, RascalMessage(CMD_DSP_WRITE, wordsToPayload(address = address, words = words)))
    }

    /** Parameter-DB ids read for a band (HPF: freq only). */
    data class ParamIDs(var type: Int?, var freq: Int, var gain: Int?, var q: Int?)

    fun paramIDs(channel: Int, band: Int): ParamIDs {
        val base = PARAMS_PER_CHANNEL * channel
        if (band == BAND_HPF) return ParamIDs(type = null, freq = base + 4, gain = null, q = null)
        return ParamIDs(type = base + 12 + 4 * band, freq = base + 13 + 4 * band, gain = base + 14 + 4 * band,
                        q = base + 15 + 4 * band)
    }
}
