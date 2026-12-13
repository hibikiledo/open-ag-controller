package io.github.openagcontroller.core

import kotlin.math.floor
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sqrt
import kotlin.math.truncate

/**
 * Guitar amp simulator coefficient path (syncAmpSimParams → VstMrsl2203A → SysEx payloads).
 * Operation-by-operation port of reference/ampsim.py: IEEE double arithmetic in the same order
 * (via app/Sources/AGCore/AmpSim.swift). exp / cos go through [Libm] so the results match macOS libm.
 */
object AmpSim {
    const val SAMPLE_RATE = 48000.0
    const val CMD_AMP: Int = 0x1000
    const val ADDR_BASE = 0x84           // record address = ADDR_BASE + struct byte offset / 2

    /** (min, max) accepted for parameter index 0..7. */
    data class Range(val lo: Int, val hi: Int)
    val PARAM_RANGE: List<Range> =
        listOf(Range(0, 1), Range(0, 100), Range(0, 100), Range(0, 100), Range(0, 100), Range(0, 100), Range(0, 100),
               Range(0, 127))
    val PARAM_NAMES: List<String> = listOf("Amp.High", "Amp.Gain", "Amp.Master", "Amp.Treble", "Amp.Middle", "Amp.Bass",
                                           "Amp.Presence", "Amp.OutputLevel")
    val PARAM_DB_IDS: IntArray = intArrayOf(67, 68, 69, 70, 71, 72, 73, 74)

    /** Words of the coefficient struct that do not depend on user parameters (null = parameter dependent). */
    val constantWords: List<Int?> by lazy {
        AGResources.json("ampsim_tables.json").jObj()["constant_words"].jArr().map { (it as? Number)?.toInt() }
    }

    internal val PI_F = f32(3.14159265358979)
    internal val TWO_PI_F = f32(6.28318530717959)

    // circuit constants (float32 in the binary)
    internal val LBV_R1 = f32(38500.0)
    internal val LBV_R2 = f32(470000.0)
    internal val LBV_C1 = f32(4.7e-10)
    internal val LBV_RPOT = f32(1.0e6)
    internal val LBV_C2 = f32(1.0e-9)
    internal val LBV_RLOAD = f32(0.0)
    internal val LBV_MINRATIO = f32(0.0009)

    internal val TS_RTREBLE = f32(220000.0)
    internal val TS_RMIDDLE = f32(22000.0)
    internal val TS_RBASS = f32(670000.0)
    internal val TS_C1 = f32(4.23e-10)
    internal val TS_C2 = f32(2.29e-8)
    internal val TS_C3 = f32(2.2e-8)
    internal val TS_RSLOPE = f32(33000.0)
    internal val TS_RSLOPE2 = f32(0.0)
    internal val TS_GAIN = f32(32.0)

    internal val PR_R0 = f32(1.0e6)
    internal val PR_R1 = f32(4700.0)
    internal val PR_R2 = f32(89000.0)
    internal val PR_RPOT = f32(22000.0)
    internal val PR_C = f32(1.0e-7)
    internal val PR_K5 = f32(25.5)
    internal val PR_K6 = f32(358.52630615234375)
    internal val PR_K7 = f32(16.0)
    internal val PR_K8 = f32(15.0)

    // MARK: helpers

    internal fun clamp01(x: Double): Double {
        if (0.0 > x) return 0.0
        if (x > 1.0) return 1.0
        return x
    }

    /** Audio ("A") taper pot law, 0..1 → 0..1. */
    internal fun potTaperA(x: Double): Double = clamp01(x * ((0.717 * x + 0.275) * x + 0.008))

    /** sat16(int(v)): truncation toward zero, then saturation; never traps (NaN → 0, Python would raise). */
    internal fun truncSat16(v: Double): Int {
        if (v.isNaN()) return 0
        if (v >= 32768.0) return 32767
        if (v <= -32769.0) return -32768
        return v.toInt()
    }

    /** Round half away from zero to Q15, saturating. */
    internal fun q15(x: Double): Int = truncSat16(x * 32768.0 + (if (0.0 < x) 0.5 else -0.5))

    internal data class HiLo(val hi: Int, val lo: Int)

    /** Split x (Q15 scaled) into integer part (floor) and a 15-bit fraction word. */
    internal fun q15HiLo(x: Double): HiLo {
        val s = x * 32768.0
        val fl = floor(s)
        val hi: Int = if (fl.isNaN()) 0 else if (fl >= 32768.0) 32767 else if (fl < -32768.0) -32768 else fl.toInt()
        val frac = s - hi.toDouble()
        val lo = truncSat16(frac * 32768.0 + (if (0.0 < frac) 0.5 else -0.5))
        return HiLo(hi, lo)
    }

    /** Quantise a double to a multiple of 1/scale (round half away from zero). */
    internal fun degenerate(x: Double, scale: Double = 32768.0): Double {
        val n = truncate(x * scale + (if (x >= 0.0) 0.5 else -0.5))
        return n / scale
    }

    internal data class Section(val b0: Double, val b1: Double, val a1: Double)

    /** First-order analog section gain*(s+zero)/(s+pole) → digital (b0, b1, a1). */
    internal fun shelf1(fs: Double, gain: Double, ratio: Double, pole: Double): Section {
        val u = 1.0 / ratio
        val q: Double; val p: Double; val k: Double
        if (u > 1.0) {
            q = 1.0 / u
            p = pole / u
            k = 0.85
        } else {
            q = u
            p = pole
            k = 0.9
        }
        val g = gain
        val w = (PI_F * fs) * k
        val s = sqrt((q * q * w * w + p * p) / (w * w + p * p))
        val h = p * 0.5 / fs
        val c = (1.0 - h) / (1.0 + h)
        val e = (s + -1.0) * (1.0 / (1.0 + h))
        val b0: Double; val b1: Double; val a1: Double
        if (u > 1.0) {
            b0 = g / (1.0 + e)
            b1 = (c * -g) / (1.0 + e)
            a1 = (c + e) / (1.0 + e)
        } else {
            b0 = (1.0 + e) * g
            b1 = (-c - e) * g
            a1 = c
        }
        return Section(b0, b1, a1)
    }

    /** One-pole low-pass coefficient specified at 44.1 kHz, re-matched to fs. */
    internal fun dcfLpfCoef(fs: Double, fc: Double): Double {
        val a = 1.0 - Libm.exp(-TWO_PI_F * fc / 44100.0)
        if (truncate(fs + 0.5) == 44100.0) return a
        val wv = (if (fc < 11025.0) fc else 11025.0) * TWO_PI_F
        val c1 = Libm.cos(wv / -44100.0)
        val g2 = (a * a) / ((1.0 - c1) * ((1.0 - a) + (1.0 - a)) + a * a)
        val c2 = Libm.cos(-wv / fs)
        val A = -1.0 / g2 + 1.0
        val B = (-1.0 + c2) + (-1.0 + c2)
        val C = 2.0 - (c2 + c2)
        return (-B - sqrt(-4.0 * A * C + B * B)) / (A + A)
    }

    // MARK: coefficient groups

    /** Amp.High. Words for struct offsets 0x0a, 0x0c, 0x0e. */
    internal fun calcInput(high: Int): IntArray {
        val d60: Double; val d80: Double; val da0: Double
        if (high != 0) {
            d60 = 0.0; d80 = 596.0 / 32768.0; da0 = 0.0
        } else {
            d60 = 32767.0 / 32768.0; d80 = 0.0; da0 = 229.0 / 32768.0
        }
        return intArrayOf(q15(d60), q15(d80), q15(da0 * 0.5))
    }

    /** Gain pot with bright cap + input low cut → two first-order sections (b0,b1,a1, b0,b1,a1). */
    internal fun lowcutBrightVol(fs: Double, vol: Double): DoubleArray {
        val v: Double = if (1e-6 > vol) 1e-6 else if (vol > 0.999) 0.999 else vol
        val ra = (1.0 - v) * LBV_RPOT
        var rb = v * LBV_RPOT
        if (LBV_RLOAD > 0.0) rb = (rb * LBV_RLOAD) / (rb + LBV_RLOAD)
        val r1 = LBV_R1; val r2 = LBV_R2; val c1 = LBV_C1; val c2 = LBV_C2
        val kk = ((c1 * c2) * r2) * ra
        val c1r2 = c1 * r2
        val ssum = ((r2 + r1) + ra) + rb
        val t5 = (ra * rb + (ra * r2 + ra * r1)) * c2
        val t7 = rb + (ra + r1)
        val num1 = (ra * c2 + c1r2) * rb
        val den1 = t5 + c1r2 * t7
        val nq = kk * rb
        val dq = kk * (r1 + rb)
        val g0 = if (1e-6 > vol) 0.0 else nq / dq
        val a0 = rb / nq
        val b0 = ssum / dq
        val a1 = num1 / nq
        val b1 = den1 / dq
        val sqB = sqrt(b1 * b1 - b0 * 4.0)
        val sqA = sqrt(a1 * a1 - a0 * 4.0)
        val aLo = (a1 - sqA) * 0.5
        val bLo = (b1 - sqB) * 0.5
        val aHi = a1 - aLo
        val bHi = b1 - bLo
        val rHi = aHi / bHi
        val t = LBV_MINRATIO / rHi
        val m: Double = if (t > 1.0) 1.0 else if (g0 > t) g0 else t
        val rLo = aLo / bLo
        val sec1 = shelf1(fs, rLo * (g0 / m), rLo, bLo)
        val sec2 = shelf1(fs, rHi * m, rHi, bHi)
        return doubleArrayOf(sec1.b0, sec1.b1, sec1.a1, sec2.b0, sec2.b1, sec2.a1)
    }

    /** Amp.Gain. Words for struct offsets 0x10..0x1a. */
    internal fun calcGain(gain: Int): IntArray {
        val vol = potTaperA(gain.toDouble() / 100.0)
        return lowcutBrightVol(SAMPLE_RATE, vol).map { q15(it) }.toIntArray()
    }

    /** Amp.Master. Word for struct offset 0x48. */
    internal fun calcMaster(master: Int): IntArray = intArrayOf(q15(potTaperA(master.toDouble() / 100.0) * 0.95))

    internal data class Tone(val g0: Double, val g1: Double, val g2: Double, val g3: Double, val k1: Double,
                             val k1c: Double, val k2: Double, val mid: Double, val k3: Double, val k3c: Double,
                             val tre: Double)

    /** Marshall type tone stack (topology 1) followed by the 1/64 scaling. */
    internal fun gaTone(fs: Double, bass: Double, middle: Double, treble: Double): Tone {
        val t = clamp01(treble)
        val m = clamp01(middle)
        val b = potTaperA(bass)
        val rt1 = t * TS_RTREBLE
        val rm = m * TS_RMIDDLE
        val rt2 = TS_RTREBLE - rt1
        val rb = (TS_RMIDDLE - rm) + b * TS_RBASS
        val rs = f32(TS_RSLOPE2 + TS_RSLOPE)
        val k1: Double; val k2: Double
        if (rb != 0.0) {
            k1 = 1.0 - Libm.exp(-1.0 / ((rb * TS_C2) * fs))
            k2 = -0.5 * k1 + 1.0
        } else {
            k1 = 1.0
            k2 = 0.0
        }
        val a2 = 1.0 / TS_C2 / fs
        val a3 = 1.0 / TS_C3 / fs
        val rba3 = rb * a3
        val pp = a2 * a3 + rba3
        val a23 = a2 + a3
        val rms = rm + rs
        val den = (rb + a23) * rms + pp
        val o0 = (pp * TS_GAIN) / den
        val o1 = (rb * (-TS_GAIN * a3)) / den
        val o2 = (((rb + rb) + a23) * rms + rba3) / den
        val o3 = (-rb * rms) / den
        val o6 = rm / rms
        val rt = rt2 + rt1
        val k3 = 1.0 - Libm.exp(-1.0 / ((TS_C1 * rt) * fs))
        val tv = (TS_RSLOPE * (-rt1 / rt)) / rs
        val t8 = (1.0 - k3 * 0.5) * tv
        return Tone(g0 = o0 * 0.015625, g1 = o1 * 0.015625, g2 = o2 * 0.5, g3 = o3 * 0.5,
                    k1 = k1, k1c = 1.0 - k1, k2 = k2, mid = o6, k3 = k3, k3c = 1.0 - k3, tre = t8)
    }

    /** Amp.Treble/Middle/Bass. 17 words for struct offsets 0x26..0x46. */
    internal fun calcTone(treble: Int, middle: Int, bass: Int, oversampling: Double = 2.0): IntArray {
        val c = gaTone(SAMPLE_RATE * oversampling, bass.toDouble() / 100.0, middle.toDouble() / 100.0, treble.toDouble() / 100.0)
        val (h3, l3) = q15HiLo(c.g3)
        val (h2, l2) = q15HiLo(c.g2)
        val (h1, l1) = q15HiLo(c.g1)
        val (h0, l0) = q15HiLo(c.g0)
        return intArrayOf(l3, l2, l1, l0, h3, h2, h1, h0,
                          q15(c.k1), q15(c.k1c), q15(c.k3), q15(c.k3c),
                          -q15(c.k2), q15(c.mid), q15(c.k2 - c.mid),
                          q15(c.tre * 0.5), q15(c.tre * -0.5))
    }

    internal data class Presence(val o0: Double, val o1: Double, val o2: Double, val o3: Double)

    /** Presence circuit → (b0, gain, mix, lpf). */
    internal fun presenceSim(fs: Double, vol: Double): Presence {
        val p0 = PR_R0; val p1 = PR_R1; val p2 = PR_R2; val p4 = PR_C; val p5 = PR_K5
        val rv = PR_RPOT * vol
        val p1p2 = p2 * p1
        val p1p2p4 = p1p2 * p4
        val x = p0 * (p4 * (rv * p1))
        val y = p4 * (rv * (p0 * p2))
        val p0p5 = p0 * p5
        val e0 = p0 * p1p2p4
        val n1 = (e0 + y) + x
        val d0 = p0 * p2 + ((p1 * p0p5 + p0 * p1) + p1p2)
        val d1 = y + (((x + e0) + ((rv * p0p5) * p4) * p1) + ((p2 * rv) * p4) * p1)
        val g = n1 / d1
        val z = (p0 * p2 + p0 * p1) / n1
        val pole = d0 / d1
        val r = z / pole
        val (b0, b1, a1) = shelf1(fs, g * r, r, pole)
        val t = -(a1 * b0 + b1) / (b1 + b0)
        val o0 = b0
        val o1 = (PR_K7 * t) / PR_K6
        val o2 = (b1 + b0) / b0
        val lp = dcfLpfCoef(fs, (t + 1.0) * PR_K8)
        val o3 = lp + lp
        return Presence(o0, o1, o2, o3)
    }

    /** Amp.Presence. Returns (4 words for 0x54..0x5a, 1 word for 0xb8). */
    internal fun calcPresence(presence: Int, oversampling: Double = 2.0): Pair<IntArray, IntArray> {
        val vol = potTaperA((100 - presence).toDouble() / 100.0)
        val (o0, o1, o2, o3) = presenceSim(SAMPLE_RATE * oversampling, vol)
        val d250 = degenerate(o0)
        val d270 = degenerate(o1 * 0.0625)
        val d290 = degenerate(o2)
        val d298 = degenerate(1.0 - o2)
        val d2b8 = degenerate(o3, 16384.0)
        return Pair(intArrayOf(q15(d290), q15(d298), q15(d250), q15(d270)), intArrayOf(q15(d2b8 * 0.5)))
    }

    /** Amp.OutputLevel. Word for struct offset 0x82. */
    internal fun calcOutput(level: Int): IntArray {
        val x = level.toDouble() / 127.0
        return intArrayOf(q15(x * x * 0.5))
    }

    // MARK: struct fields and messages

    /** Clamps the 8 parameters (High, Gain, Master, Treble, Middle, Bass, Presence, OutputLevel) to PARAM_RANGE. */
    fun clampParams(p: IntArray): IntArray =
        p.toList().zip(PARAM_RANGE).map { (v, r) -> min(max(v, r.lo), r.hi) }.toIntArray()

    /** Stored integer (engineering value × 1000) → integer parameter: (v + 500) / 1000 with C truncation. */
    fun dbToParam(v: Int): Int = ((v.toLong() + 500) / 1000).toInt()        // Kotlin integer division truncates toward zero, as C does

    /**
     * {struct byte offset: unsigned 16-bit word} for every parameter-dependent field, sorted by offset.
     * `p`: 8 already clamped parameters.
     */
    fun computeFields(p: IntArray): Map<Int, Int> {
        require(p.size == 8)
        val out = java.util.TreeMap<Int, Int>()
        fun put(off: Int, words: IntArray) {
            for ((i, w) in words.withIndex()) out[off + 2 * i] = w and 0xFFFF
        }
        put(0x0A, calcInput(p[0]))
        put(0x10, calcGain(p[1]))
        put(0x48, calcMaster(p[2]))
        put(0x26, calcTone(p[3], p[4], p[5]))
        val (pa, pb) = calcPresence(p[6])
        put(0x54, pa)
        put(0xB8, pb)
        put(0x82, calcOutput(p[7]))
        return out
    }

    /** One record: struct byte offset and word count. */
    data class Record(val off: Int, val count: Int)

    /** selector → list of (struct byte offset, word count); selectors 4 and 5 are folded into 3. */
    val RECORDS: Map<Int, List<Record>> = mapOf(
        0 to listOf(Record(0x0A, 3)),
        1 to listOf(Record(0x10, 6)),
        2 to listOf(Record(0x48, 1)),
        3 to listOf(Record(0x26, 8), Record(0x36, 9)),
        6 to listOf(Record(0x54, 4), Record(0xB8, 1)),
        7 to listOf(Record(0x82, 1)),
    )
    val SEND_ORDER: IntArray = intArrayOf(0, 1, 2, 3, 6, 7)
    /** parameter index → selector */
    val DIRTY_GROUP: Map<Int, Int> = mapOf(0 to 0, 1 to 1, 2 to 2, 3 to 3, 4 to 3, 5 to 3, 6 to 6, 7 to 7)

    /** (address offset as returned by the original helper, words) of one record. */
    data class RecordWords(val addr: Int, val words: IntArray)

    /** List of (address offset as returned by the original helper, words) for one selector. */
    fun recordWords(fields: Map<Int, Int>, sel: Int): List<RecordWords> =
        RECORDS[sel]!!.map { rec -> RecordWords(rec.off / 2 + 3, IntArray(rec.count) { fields[rec.off + 2 * it]!! }) }

    /** Payload of the message for one selector: records of [addr, count-1, data...] (uint16 LE). */
    fun payload(fields: Map<Int, Int>, sel: Int): ByteArray {
        val b = java.io.ByteArrayOutputStream()
        fun put(w: Int) { b.write(w and 0xFF); b.write((w shr 8) and 0xFF) }
        for (rec in RECORDS[sel]!!) {
            put(ADDR_BASE + rec.off / 2); put(rec.count - 1)
            for (i in 0 until rec.count) put(fields[rec.off + 2 * i]!!)
        }
        return b.toByteArray()
    }

    /**
     * `params`: 8 integers (High, Gain, Master, Treble, Middle, Bass, Presence, OutputLevel), clamped here.
     * `dirty`: parameter indices 0..7 whose DB entry is dirty. Returns the messages in transmission order.
     */
    fun messages(params: IntArray, dirty: IntArray = IntArray(0), force: Boolean = false): List<RascalMessage> {
        val p = clampParams(params)
        val groups = dirty.map { DIRTY_GROUP[it]!! }.toSet()
        if (!force && groups.isEmpty()) return emptyList()
        val fields = computeFields(p)
        return SEND_ORDER.filter { force || groups.contains(it) }
            .map { RascalMessage(CMD_AMP, payload(fields, it)) }
    }
}
