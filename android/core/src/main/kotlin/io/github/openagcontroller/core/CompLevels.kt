package io.github.openagcontroller.core

import kotlin.math.abs
import kotlin.math.ceil
import kotlin.math.floor
import kotlin.math.max
import kotlin.math.min
import kotlin.math.truncate

/**
 * Compressor coefficients, pan / level words, effect switches and foot-switch message, as computed on the host.
 * Operation-by-operation port of reference/comp_levels.py (via app/Sources/AGCore/CompLevels.swift).
 * Payloads are the unpacked bytes handed to the SysEx layer.
 *
 * Swift `Int` values that can exceed 32 bits (rndAway, q27, the internal toInt) are `Long` here.
 */
object CompLevels {
    const val CMD_DSP: Int = 0x1000
    const val CMD_SWITCH: Int = 0x1030
    const val CMD_FOOTSW: Int = 0x1050
    const val DIRTY_SYNC: Int = 9       // dirty bits tested / cleared by the sync functions
    const val DIRTY_FOOTSW: Int = 8
    const val DBL_MAX: Double = Double.MAX_VALUE

    // ------------------------------------------------------------------------------------ tables
    internal val tables: Map<String, Any?> by lazy { AGResources.json("comp_levels_tables.json").jObj() }
    /** 127 float32 values, index = pan + 63. */
    val panLeftTable: DoubleArray by lazy { tables["pan_left"].jArr().map { f32(it.jDouble()) }.toDoubleArray() }
    /** [ratio index 0...14][threshold + 60] -> [min dB, max dB] (float32). */
    val gainRange: List<List<DoubleArray>> by lazy {
        tables["gain_range"].jArr().map { r -> r.jArr().map { p -> p.jArr().map { f32(it.jDouble()) }.toDoubleArray() } }
    }

    val ratioTable: DoubleArray =
        doubleArrayOf(1.0, 1.1, 1.3, 1.5, 1.7, 2.0, 2.5, 3.0, 3.5, 4.0, 5.0, 6.0, 8.0, 10.0, 20.0, DBL_MAX)
    val releaseTable: DoubleArray = doubleArrayOf(
        0.241, 5.0, 11.0, 16.0, 21.0, 27.0, 32.0, 37.0, 43.0, 48.0, 53.0, 59.0, 64.0, 69.0, 75.0, 80.0, 85.0, 91.0, 96.0,
        101.0, 107.0, 112.0, 117.0, 123.0,
        128.0, 133.0, 139.0, 144.0, 149.0, 155.0, 160.0, 165.0, 171.0, 176.0, 187.0, 197.0, 208.0, 219.0, 229.0, 240.0,
        251.0, 261.0, 272.0, 283.0, 293.0,
        304.0, 315.0, 325.0, 336.0, 347.0, 368.0, 389.0, 411.0, 432.0, 453.0, 475.0, 496.0, 517.0, 539.0, 560.0, 581.0,
        603.0, 624.0, 645.0, 667.0, 688.0,
        730.0, 773.0, 816.0, 858.0, 901.0, 944.0, 986.0, 1030.0, 1070.0, 1110.0, 1160.0, 1200.0, 1240.0, 1290.0, 1330.0,
        1370.0, 1460.0, 1540.0,
        1630.0, 1710.0, 1800.0, 1880.0, 1970.0, 2050.0, 2140.0, 2220.0, 2310.0, 2390.0, 2480.0, 2570.0, 2650.0, 2740.0,
        2910.0, 3080.0, 3250.0,
        3420.0, 3590.0, 3760.0, 3930.0, 4100.0, 4270.0, 4440.0, 4610.0, 4780.0, 4950.0, 5120.0, 5300.0, 5470.0, 5810.0,
        6150.0, 6490.0, 6830.0,
        7170.0, 7510.0, 7850.0, 8200.0, 8540.0, 8880.0, 9220.0, 9560.0, 9900.0, 10200.0, 10600.0, 10900.0, 11600.0,
        12300.0, 13000.0, 13700.0,
        14300.0, 15000.0, 15800.0)
    /** 824 dB values. */
    val levelTable: DoubleArray = run {
        val out = ArrayList<Double>()
        out.add(-DBL_MAX / 100.0)
        for ((start, count, step) in listOf(Triple(-13800, 14, 300), Triple(-9600, 18, 100), Triple(-7800, 190, 20),
                                            Triple(-4000, 200, 10), Triple(-2000, 401, 5))) {
            for (i in 0 until count) out.add((start + i * step).toDouble() / 100.0)
        }
        out.toDoubleArray()
    }
    val uiRatios: IntArray =
        intArrayOf(1100, 1300, 1500, 1700, 2000, 2500, 3000, 3500, 4000, 5000, 6000, 8000, 10000, 20000, 999999)

    val compBaseAddr: IntArray = intArrayOf(45, 60)
    val compFirstID: IntArray = intArrayOf(6, 33)
    @Suppress("EnumEntryName")
    enum class ItemKind { pan, level, level2 }
    /** (parameter id, kind, DSP address) in transmit order. */
    data class PanLevelItem(val pid: Int, val kind: ItemKind, val address: Int)
    val panLevelItems: List<PanLevelItem> = listOf(
        PanLevelItem(2, ItemKind.pan, 654), PanLevelItem(29, ItemKind.pan, 657), PanLevelItem(78, ItemKind.level, 656),
        PanLevelItem(1, ItemKind.level, 521), PanLevelItem(79, ItemKind.level, 659), PanLevelItem(28, ItemKind.level, 522),
        PanLevelItem(65, ItemKind.level, 660), PanLevelItem(80, ItemKind.level2, 652))
    val switchIDs: IntArray = intArrayOf(76, 77, 75, 66)      // index 0...3 of cmd 0x1030
    const val footSwID = 81

    // ------------------------------------------------------------------------------------ small numeric helpers
    /**
     * Double (integral) -> Long without trapping: saturates, NaN gives 0. Exact wherever the reference is defined
     * and fits 64 bits. (Same thresholds as the Swift version.)
     */
    internal fun toInt(d: Double): Long {
        if (d != d) return 0
        if (d >= 9.223372036854775e18) return Long.MAX_VALUE
        if (d <= -9.223372036854775e18) return Long.MIN_VALUE
        return d.toLong()
    }

    /** Truncate toward zero, result stays a Double. (Never -0.0: the reference goes through an integer.) */
    fun fix(x: Double): Double {
        val t = truncate(x)
        return if (t == 0.0) 0.0 else t
    }

    /** libm pow(10, e) as the reference computes it; see [Libm]. */
    internal fun libmPow(base: Double, e: Double): Double = Libm.pow(base, e)

    /** Integer nearest to x, halves away from zero (trunc(x +/- 0.5)). */
    fun rndAway(x: Double): Long =
        if (x < 0) toInt(truncate(x - 0.5)) else toInt(truncate(x + 0.5))

    fun roundEven(x: Double): Double {
        val t = fix(x)
        val f = x - t
        if (-0.5 < f && f < 0.5) return t
        if (f == 0.5 || f == -0.5) {
            return if (t % 2.0 == 0.0) t else fix(t + f + f)
        }
        return fix(t + f + f)
    }

    fun q15(x: Double): Int {
        val v = floor(x * 32768.0 + 0.5)
        if (v >= 32768) return 0x7FFF
        if (v < -32768) return 0x8000
        return (toInt(v) and 0xFFFF).toInt()
    }

    /** Returns the low 16 bits; an out-of-range value yields 0 (the original returns 0x80000000). */
    fun q15e(x: Double): Int {
        val v = floor(x * 32768.0 + 0.5)
        if (v == 0.0) return 0
        if (v == 32768.0) return 0x7FFF
        if (v < -32768 || v > 32768) return 0
        return (toInt(v) and 0xFFFF).toInt()
    }

    /** Low 32 bits as an unsigned value (hence Long). */
    fun q27(x: Double): Long {
        val v = floor(x * 134217728.0 + 0.5)
        if (v >= 134217728) return 0x7FFFFFF
        if (v < -134217728) return 0x8000000
        return toInt(v) and 0xFFFF_FFFFL
    }

    data class SearchResult(val value: Double, val index: Int)

    /** Nearest table entry (ties to the larger one). */
    fun searchValue(x: Double, table: DoubleArray): SearchResult {
        val n = table.size
        var i = 0
        while (i < n && table[i] < x) i += 1
        if (i == n) return SearchResult(table[n - 1], n - 1)
        if (table[i] == x) return SearchResult(x, i)
        if (i == 0) return SearchResult(table[0], 0)
        val lo = table[i - 1]
        val hi = table[i]
        return if ((x - lo) < (hi - x)) SearchResult(lo, i - 1) else SearchResult(hi, i)
    }

    /** Little-endian bytes of the low 16 bits of each word. */
    fun words(ws: IntArray): ByteArray {
        val out = ByteArray(ws.size * 2)
        for ((k, w) in ws.withIndex()) { out[2 * k] = (w and 0xFF).toByte(); out[2 * k + 1] = ((w shr 8) and 0xFF).toByte() }
        return out
    }

    fun dspRecord(addr: Int, ws: IntArray): ByteArray = words(intArrayOf(addr, ws.size - 1)) + words(ws)

    // ------------------------------------------------------------------------------------ compressor
    /** 0 ok, 1 not an integer, 2 out of range. */
    private fun isNum(x: Double, lo: Double, hi: Double, integer: Boolean): Int {
        if (!(lo <= x && x <= hi)) return 2
        return if (integer && floor(x) != x) 1 else 0
    }

    /** (error code, 11 words or null). */
    data class CoefResult(val error: Int, val words: IntArray?)

    /** Returns (error code, 11 words or null). Mirrors DRC_CoefMaker's check order. */
    fun drcCoefMaker(shift: Double, thr: Double, ratioInv: Double, gain: Double, attack: Double,
                     hold: Double, release: Double): CoefResult {
        val gainIn = gain
        val releaseIn = release
        var e = isNum(shift, 0.0, 14.0, true)
        if (e != 0) return CoefResult(if (e == 1) 0x67 else 0x6C, null)
        e = isNum(thr, -90.0, 0.0, true)
        if (e != 0) return CoefResult(if (e == 1) 0x71 else 0x78, null)
        if (isNum(ratioInv, 0.0, 1.0, false) != 0) return CoefResult(0x7A, null)
        val ri = fix(ratioInv * 10000.0) / 10000.0
        val c2 = q15(0.5 * ri)
        if (isNum(gainIn, -74.7, 18.0, false) != 0) return CoefResult(0x7B, null)
        var g = fix(gainIn * 100.0) / 100.0
        val knee = shift * 6.02
        val oneMinus = 1.0 - ri
        val slopeThr = (ri + -1.0) * thr
        val aDB = fix(knee * oneMinus + slopeThr)
        val c0 = q15e(libmPow(10.0, aDB / -20.0))
        if (ri != 1.0 && aDB / (ri + -1.0) < -96.0) return CoefResult(0x79, null)
        if (ri == 1.0 && g != 0.0) g = 0.0
        val bDB = fix(oneMinus * knee + (slopeThr - g))
        val c1 = q15e(libmPow(10.0, bDB / -20.0))
        if (c0 < 0x8000 && c0 >= 0x1001) {
            if (c1 <= 5) return CoefResult(0x77, null)
        } else {
            if (c1 < 6 || c0 - c1 > 0x1000) return CoefResult(0x77, null)
        }
        if (isNum(releaseIn, 0.241, 15800.0, false) != 0) return CoefResult(0x7E, null)
        val rel = fix(releaseIn * 1000.0) / 1000.0
        val x = if (rel == 0.241) 65535.0 else 15.812174479166666 / (rel * 0.001)
        val c3 = (toInt(roundEven(x)) and 0xFFFF).toInt()
        e = isNum(hold, 0.0, 5460.0, true)
        if (e != 0) return CoefResult(if (e == 1) 0x75 else 0x7D, null)
        val c4 = (toInt(roundEven(hold * 1000.0 / 167.0)) and 0xFFFF).toInt()
        e = isNum(attack, 0.0, 100.0, true)
        if (e != 0) return CoefResult(if (e == 1) 0x74 else 0x7C, null)
        val att: IntArray
        if (attack == 0.0) {
            att = intArrayOf(0x4000, 0, 0, 0, 0, 0)
        } else {
            val twoPi = 6.28318530717958
            val fc = fix(1.0 / (attack / 1000.0 * twoPi))
            val t = Libm.tan(fc * twoPi * 2.0833333333333333e-05 * 0.5)
            val den = t + 1.0
            val a = q27(t / den * 0.5)
            val b = q27((1.0 - t) / den * 0.5)
            att = longArrayOf(a shr 12, a and 0xFFF, a shr 12, a and 0xFFF, b shr 12, b and 0xFFF)
                .map { it.toInt() }.toIntArray()
        }
        return CoefResult(0, (intArrayOf(c0, c1, c2, c3, c4) + att).map { it and 0xFFFF }.toIntArray())
    }

    internal fun snapStep(x: Double, lo: Double, hi: Double, step: Double): Double {
        if (x < lo) return lo
        if (x > hi) return hi
        if (x != x) return x                       // NaN: the reference raises
        val a = rndAway(x * 100.0)
        val b = rndAway(step * 100.0)
        if (b == 0L) return x                      // the reference raises
        if (a.toDouble() % b.toDouble() == 0.0) return x
        var m = abs(a)
        val r = m % b
        m = m - r + (if (r >= b / 2) b else 0L)
        return (if (a >= 0) m else -m).toDouble() / 100.0
    }

    data class NormalisedComp(val thr: Int, val ratio: Double, val gain: Double, val attack: Int, val release: Double)

    /** DB integers -> (thr, ratio, gain, attack, release) as handed to drcCoefMaker. */
    fun normaliseComp(thr: Int, ratio: Int, gain: Int, attack: Int, release: Int): NormalisedComp {
        var vThr = rndAway(thr.toDouble() * 0.001)
        var vRatio = ratio.toDouble() * 0.001
        if (vRatio > 20.0) vRatio = DBL_MAX
        var vGain = gain.toDouble() * 0.001
        var vAttack = rndAway(attack.toDouble() * 0.001) and 0xFFFF_FFFFL      // stored as uint32
        var vRelease = release.toDouble() * 0.001
        vThr = toInt(snapStep(vThr.toDouble(), -90.0, 0.0, 1.0))
        vGain = snapStep(vGain, -74.7, 18.0, 0.1)
        vAttack = toInt(snapStep(vAttack.toDouble(), 0.0, 100.0, 1.0))
        vRatio = searchValue(vRatio, ratioTable).value
        vRelease = searchValue(vRelease, releaseTable).value
        if (vGain != 0.0 && vRatio == 1.0) vGain = 0.0
        vAttack = min(vAttack, 100L)
        vRelease = min(vRelease, 15800.0)
        return NormalisedComp(vThr.toInt(), vRatio, vGain, vAttack.toInt(), vRelease)
    }

    /** DB integers of one channel -> (error code, 11 words or null). */
    fun compCoefficients(thr: Int, ratio: Int, gain: Int, attack: Int, release: Int): CoefResult {
        val n = normaliseComp(thr = thr, ratio = ratio, gain = gain, attack = attack, release = release)
        return drcCoefMaker(shift = 0.0, thr = n.thr.toDouble(), ratioInv = 1.0 / n.ratio, gain = n.gain,
                            attack = n.attack.toDouble(), hold = 1.0, release = n.release)
    }

    // ------------------------------------------------------------------------------------ pan / level / switch words
    fun gainDSP(x: Double): Int {
        val v = truncate(x * 16384.0)
        return if (v >= 0 && v <= 32767) v.toInt() else 0xFFFF
    }

    fun panLeft(p: Int): Double = if (-63 <= p && p <= 63) panLeftTable[p + 63] else -1.0

    fun panWords(v: Int): IntArray {
        val p = max(-63L, min(63L, rndAway(v.toDouble() * 0.001))).toInt()
        return intArrayOf(gainDSP(panLeft(p)), gainDSP(panLeft(-p)))
    }

    fun dbToLin(db: Double): Double = if (db > 0.0) -1.0 else libmPow(10.0, db / 20.0)

    fun levelDSP(lin: Double): Int {
        if (lin > 1.0 || lin < 0.0) return 0xFFFF
        return (toInt(truncate(lin * 16384.0)) and 0xFFFF).toInt()
    }

    fun levelWord(v: Int): Int = levelDSP(dbToLin(searchValue(v.toDouble() * 0.001, levelTable).value))

    fun switchDSP(on: Boolean): Int = if (on) 0x4000 else 0

    // ------------------------------------------------------------------------------------ sync functions
    /** `send` returns true when the device acknowledged. Returns the original's bool. */
    fun syncCompParams(db: ParamDB, force: Boolean, send: (RascalMessage) -> Boolean): Boolean {
        var result = force
        for (ch in 0 until 2) {
            val ids = (0 until 5).map { compFirstID[ch] + it }
            val d = ids.map { db.isDirty(it, DIRTY_SYNC) }
            val v = ids.map { db.take(it, DIRTY_SYNC) }
            if (!(d.contains(true) || force)) continue
            val (err, cw) = compCoefficients(thr = v[0], ratio = v[1], gain = v[2], attack = v[3], release = v[4])
            if (err != 0 || cw == null) return true
            val c = cw
            val base = compBaseAddr[ch]
            val parts: List<Triple<Boolean, Int, IntArray>> = listOf(
                Triple(d[0] || d[1] || d[2] || force, base, c.copyOfRange(0, 3)),
                Triple(d[3] || force, base + 5, c.copyOfRange(5, 11)),
                Triple(d[4] || force, base + 3, c.copyOfRange(3, 4)))
            for ((wanted, addr, ws) in parts) {
                if (wanted && !send(RascalMessage(CMD_DSP, dspRecord(addr, ws)))) return false
            }
            result = true
        }
        return result
    }

    fun syncPanLevels(db: ParamDB, force: Boolean, send: (RascalMessage) -> Boolean): Boolean {
        val d = panLevelItems.map { db.isDirty(it.pid, DIRTY_SYNC) }
        val v = panLevelItems.map { db.take(it.pid, DIRTY_SYNC) }
        if (!(force || d.contains(true))) return false
        for ((k, item) in panLevelItems.withIndex()) {
            if (!(force || d[k])) continue
            val ws: IntArray = when (item.kind) {
                ItemKind.pan -> panWords(v[k])
                ItemKind.level -> intArrayOf(levelWord(v[k]))
                ItemKind.level2 -> { val g = levelWord(v[k]); intArrayOf(g, g) }
            }
            if (!send(RascalMessage(CMD_DSP, dspRecord(item.address, ws)))) return false
        }
        return true
    }

    /** Holds the COMP/EQ switch notify-mask counter (SyncThread+0x9E0). */
    class SwitchState {
        var notifyMask: Int = 0
    }

    fun syncSwitchStates(db: ParamDB, force: Boolean, send: (RascalMessage) -> Boolean,
                         state: SwitchState? = null): Boolean {
        val d = BooleanArray(4)
        val v = IntArray(4)
        for (k in 0 until 2) {
            d[k] = db.isDirty(switchIDs[k], DIRTY_SYNC)
            v[k] = db.take(switchIDs[k], DIRTY_SYNC)
        }
        val compEQ = switchIDs[2]
        if (force || db.isDirty(compEQ, DIRTY_SYNC)) {
            if (!force && state != null) state.notifyMask = 5
            d[2] = db.isDirty(compEQ, DIRTY_SYNC)
            v[2] = db.take(compEQ, DIRTY_SYNC)
        }
        d[3] = db.isDirty(switchIDs[3], DIRTY_SYNC)
        v[3] = db.take(switchIDs[3], DIRTY_SYNC)
        if (!(force || d.contains(true))) return false
        for (k in 0 until 4) {
            if (!(force || d[k])) continue
            if (!send(RascalMessage(CMD_SWITCH, byteArrayOf(k.toByte(), if (v[k] != 0) 1 else 0)))) return false
        }
        return true
    }

    /** model: "AG01", "AG03" or "AG06" (AG03 / AG06 have no foot-switch function: nothing is read or sent). */
    fun syncFootSwFunc(db: ParamDB, force: Boolean, send: (RascalMessage) -> Boolean, model: String): Boolean {
        if (model == "AG03" || model == "AG06") return false
        val dirty = db.isDirty(footSwID, DIRTY_FOOTSW)
        val value = db.take(footSwID, DIRTY_FOOTSW)
        if (!(dirty || force)) return false
        val b = (toInt(truncate(value.toDouble() / 1000.0)) and 0xFF).toByte()
        return send(RascalMessage(CMD_FOOTSW, byteArrayOf(0x10, b)))
    }

    // ------------------------------------------------------------------------------------ UI-side interlock
    /** Python-style list index: negative values count from the end; null where the reference raises. */
    private fun pyIndex(i: Int, n: Int): Int? {
        val j = if (i < 0) i + n else i
        return if (j >= 0 && j < n) j else null
    }

    data class GainLimits(val lo: Int, val hi: Int)

    /**
     * Allowed make-up gain (milli-dB) for a ratio index 0...14 and threshold index (threshold + 60) 0...60.
     * null where the reference raises (index outside the table).
     */
    fun gainLimitsMdb(ratioIdx: Int, thrIdx: Int): GainLimits? {
        val r = pyIndex(ratioIdx, gainRange.size) ?: return null
        val t = pyIndex(thrIdx, gainRange[r].size) ?: return null
        val lo = gainRange[r][t][0]
        val hi = gainRange[r][t][1]
        return GainLimits(max(0L, toInt(ceil(f32(lo * 1000.0)))).toInt(), toInt(floor(f32(hi * 1000.0))).toInt())
    }

    private fun fits(ratioIdx: Int, thrIdx: Int, gainMdb: Int): Boolean? {
        val (lo, hi) = gainLimitsMdb(ratioIdx = ratioIdx, thrIdx = thrIdx) ?: return null
        return lo <= gainMdb && gainMdb <= hi
    }

    /** 0x80000000 (UInt32 in Swift; negative as a Kotlin Int, compare with ==). */
    const val statusNoFit: Int = 0x8000_0000.toInt()

    /** (status, changed, new stored value or null). `status` is a UInt32 bit pattern. */
    data class Normalized(val status: Int, val changed: Boolean, val value: Int?)

    /**
     * -> (status, changed, new stored threshold or null). status 0 ok, 0x80000000 no threshold fits
     * (also returned where the reference raises on an out-of-table index).
     */
    fun normalizeCompThreshold(ratioIdx: Int, gainMdb: Int, thrDB: Int): Normalized {
        if (!(-60 <= thrDB && thrDB <= 0)) return Normalized(0, false, null)
        var t = thrDB
        while (t >= -60) {
            val ok = fits(ratioIdx, t + 60, gainMdb) ?: return Normalized(statusNoFit, false, null)
            if (ok) return if (t == thrDB) Normalized(0, false, null) else Normalized(0, true, t * 1000)
            t -= 1
        }
        return Normalized(statusNoFit, false, null)
    }

    fun normalizeCompRatio(thrIdx: Int, gainMdb: Int, ratioIdx: Int): Normalized {
        if (ratioIdx > 14) return Normalized(statusNoFit, false, null)
        var r = ratioIdx
        while (r < 15) {
            val ok = fits(r, thrIdx, gainMdb) ?: return Normalized(statusNoFit, false, null)
            if (ok) {
                if (r == ratioIdx) return Normalized(0, false, null)
                val u = pyIndex(r, uiRatios.size) ?: return Normalized(statusNoFit, false, null)
                return Normalized(0, true, uiRatios[u])
            }
            r += 1
        }
        return Normalized(statusNoFit, false, null)
    }

    fun normalizeCompGain(ratioIdx: Int, thrIdx: Int, gainMdb: Int): Normalized {
        val (lo, hi) = gainLimitsMdb(ratioIdx = ratioIdx, thrIdx = thrIdx) ?: return Normalized(statusNoFit, false, null)
        if (lo > gainMdb) return Normalized(0, true, lo)
        if (hi < gainMdb) return Normalized(0, true, hi)
        return Normalized(0, false, null)
    }

    // ------------------------------------------------------------------------------------ on-screen curve (CompCalc2)
    fun compCurve(threshold: Double, slope: Double, knee: Double, gain: Double, x: Double): Double {
        val m = if (slope > 0.0) slope else 0.0          // Python max(0.0, slope)
        val s = if (m < 1.0) m else 1.0                  // Python min(1.0, m)
        if (knee == 0.0) {
            val d = x - threshold
            return (if (d > 0.0) x - d * s else x) + gain
        }
        if (!(knee > 0.0)) return 0.0
        val d = x - threshold
        val q = d / knee
        val y: Double = if (q < -1.0) {
            x
        } else if (q < 1.0) {
            x + (q + 1.0) * (q + 1.0) * (knee * -0.25 * s)
        } else {
            x - d * s
        }
        return y + gain
    }
}
