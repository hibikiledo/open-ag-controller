package io.github.openagcontroller.core

import kotlin.math.abs
import kotlin.math.max
import kotlin.math.min

/**
 * Reverb coefficient path: engineering parameters → DSP words → payloads of the 0x1000 "write DSP words"
 * messages. Operation-by-operation port of reference/reverb.py (which is bit-exact against the original app),
 * via app/Sources/AGCore/Reverb.swift.
 */
object Reverb {
    // MARK: tables (reverb_tables.json)

    private val T: Map<String, Any?> by lazy { AGResources.json("reverb_tables.json").jObj() }
    private fun entry(name: String): Map<String, Any?> = T[name].jObj()
    private fun ints(name: String): IntArray = entry(name)["values"].jInts()
    private fun ints2(name: String): List<IntArray> = entry(name)["values"].jArr().map { it.jInts() }
    private fun f32Table(name: String): DoubleArray =
        entry(name)["bits"].jArr().map { java.lang.Float.intBitsToFloat(java.lang.Long.parseLong(it as String, 16).toInt()).toDouble() }
            .toDoubleArray()
    private fun uiTable(name: String): DoubleArray = entry("ui_value_tables")[name].jDoubles()

    val TAN_48K: DoubleArray by lazy { f32Table("prg_up_tTanFc48000") }
    val TAN_25K: DoubleArray by lazy { f32Table("prg_up_tTanFc25000") }
    val POW_FIL: DoubleArray by lazy { f32Table("prg_up_tPowFil") }
    val WET2: IntArray by lazy { ints("prg_up_tWet2") }
    val DLY200: IntArray by lazy { ints("prg_up_tDly200") }
    val COMB_G30: List<IntArray> by lazy { ints2("up_tRevCombG30") }
    val HD4: IntArray by lazy { ints("up_tHd4") }
    val COMB_DLY3: List<IntArray> by lazy { ints2("up_tRevCombDly3") }
    val APF_TBL3: List<IntArray> by lazy { ints2("up_tRevApfTbl3") }
    val APF_DENSITY6: IntArray by lazy { ints("up_t6ApfDensity") }
    val FIX_PRM: List<IntArray> by lazy { ints2("up_tRevFixPrm") }
    val REC_TC: IntArray by lazy { ints("up_tRecTC") }
    val REV_GAIN: List<IntArray> by lazy { ints2("up_tRevGain") }
    val REV_DIF: IntArray by lazy { ints("up_tRevDif") }
    val REV_ER: List<IntArray> by lazy { ints2("up_tRevEr") }
    val ROOM: IntArray by lazy { ints("up_tRoom") }
    val TYPE_ROW: IntArray by lazy { ints("rev_type_to_fixprm_row") }

    val REV_TIME_TABLE: DoubleArray by lazy { uiTable("rev_time_s") }
    val INITIAL_DELAY_TABLE: DoubleArray by lazy { uiTable("initial_delay_ms") }
    val HPF_TABLE: DoubleArray by lazy { uiTable("hpf_hz") }
    val LPF_TABLE: DoubleArray by lazy { uiTable("lpf_hz") }
    val REV_DELAY_TABLE: DoubleArray by lazy { uiTable("rev_delay_ms") }
    /** key → [min, max, step] */
    val RANGES: Map<String, DoubleArray> by lazy {
        val r = HashMap<String, DoubleArray>()
        for ((k, v) in entry("ui_ranges")) if (!k.startsWith("_")) r[k] = v.jDoubles()
        r
    }

    // MARK: fixed configuration

    const val SAMPLE_RATE = 48000
    const val EFFECT_TYPE = 0
    const val DS_BUF_FIRST = 0x0400
    const val DS_BUF_LAST = 0x37FF
    const val CMD_WRITE_WORDS: Int = 0x1000

    /** Parameter slots in the order syncReverbParams reads them from the parameter DB. */
    data class Slot(val id: Int, val key: String)
    val SLOTS: List<Slot> = listOf(
        Slot(55, "rev_time"), Slot(56, "diffusion"), Slot(62, "initial_delay"), Slot(57, "hpf"), Slot(58, "lpf"),
        Slot(59, "rev_delay"), Slot(60, "density"), Slot(61, "er_balance"), Slot(63, "high_damp"), Slot(64, "fb_level"),
    )
    val PARAM_IDS: IntArray = SLOTS.map { it.id }.toIntArray()
    val KEYS: List<String> = SLOTS.map { it.key }
    internal val OWN_GROUP: Map<Int, Int> = mapOf(0 to 0, 1 to 1, 3 to 3, 4 to 4, 9 to 10)
    internal val DIRTY_REMAP: Map<Int, Int> = mapOf(2 to 1, 5 to 1, 6 to 1, 7 to 1, 8 to 0)
    val GROUP_ORDER: IntArray = intArrayOf(0, 1, 3, 4, 10)

    // MARK: small numeric helpers

    internal fun s16(x: Int): Int { val v = x and 0xFFFF; return if (v and 0x8000 != 0) v - 0x10000 else v }
    internal fun u16(x: Int): Int = x and 0xFFFF
    internal fun u16(x: Long): Int = (x and 0xFFFF).toInt()
    internal fun u32(x: Int): Long = x.toLong() and 0xFFFF_FFFFL

    /** Delay given in 0.1 ms units → samples (truncating fixed point). */
    fun calDly10(fs: Int, tenthMs: Int): Int {
        val k: Int = if (fs > 48000) 0x5000 else if (fs > 44100) 0x4CCC else if (fs > 32000) 0x468F
        else if (fs > 25000) 0x3333 else if (fs > 22050) 0x2800 else if (fs > 11025) 0x2347
        else 0x11A3
        return ((k.toLong() * tenthMs.toLong() and 0xFFFF_FFFFL) shr 12).toInt()
    }

    /** Delay given in 0.01 ms units → samples (truncating fixed point). */
    fun calDly100(fs: Int, hundredthMs: Int): Int {
        val k: Int = if (fs > 48000) 0x8000 else if (fs > 44100) 0x7AE1 else if (fs > 32000) 0x70E5
        else if (fs > 25000) 0x51EB else if (fs > 22050) 0x4000 else if (fs > 11025) 0x3872
        else 0x1C39
        return ((k.toLong() * hundredthMs.toLong() and 0xFFFF_FFFFL) shr 16).toInt()
    }

    /** Feedback level: (fb - 64) * scale as a 16-bit word. */
    fun calFb(scale: Int, fb: Int): Int = u16((fb.toLong() - 64) * scale.toLong())

    // MARK: parameter conditioning

    internal fun clampStep(x: Double, lo: Double, hi: Double, step: Double): Double {
        if (!(x >= lo && hi >= x)) return if (lo > x) lo else hi
        val xs = x * 100.0
        var xi = (xs + (if (xs < 0) -0.5 else 0.5)).toLong()
        val si = (step * 100.0 + 0.5).toLong()
        var rem = abs(xi) % si
        if (xi < 0) rem = -rem
        if (rem == 0L) return x
        xi = xi - rem + (if (rem >= si / 2) si else 0L)
        return xi.toDouble() / 100.0
    }

    /** Index of the nearest table entry; ties go to the larger entry; out of range clamps. */
    internal fun nearestIndex(x: Double, table: DoubleArray): Int {
        val n = table.size
        if (table[0] >= x) return 0
        for (i in 1 until n) {
            if (!(table[i] >= x)) continue
            if (table[i] == x) return i
            return if ((table[i] - x) <= (x - table[i - 1])) i else i - 1
        }
        return n - 1
    }

    /** Index-level parameter set used by the DSP calculation. */
    data class Params(
        var revTimeIdx: Int = 0, var initialDelayIdx: Int = 0, var hpfIdx: Int = 0, var lpfIdx: Int = 0,
        var revDelayIdx: Int = 0,
        var diffusion: Int = 0, var density: Int = 0, var erBalance: Int = 0, var highDamp: Int = 0, var fbLevel: Int = 0,
    )

    /** Engineering values (as in the preset CSVs) → {param id: stored int (value × 1000)}. */
    fun dbFromEngineering(revTime: Double, diffusion: Double, hpf: Double, lpf: Double, revDelay: Double,
                          density: Double, erBalance: Double, initialDelay: Double, highDamp: Double,
                          fbLevel: Double): Map<Int, Int> {
        val v: Map<String, Double> = mapOf("rev_time" to revTime, "diffusion" to diffusion, "hpf" to hpf, "lpf" to lpf,
                                           "rev_delay" to revDelay, "density" to density, "er_balance" to erBalance,
                                           "initial_delay" to initialDelay, "high_damp" to highDamp, "fb_level" to fbLevel)
        val db = LinkedHashMap<Int, Int>()
        for ((pid, key) in SLOTS) db[pid] = Math.rint(v[key]!! * 1000).toInt()
        return db
    }

    /** `raw`: the 10 stored values in SLOTS order. */
    fun conditionParams(raw: IntArray): Params {
        require(raw.size == 10)
        val v = HashMap<String, Double>()
        for ((k, i) in KEYS.zip(raw.toList())) v[k] = i.toDouble() * 0.001
        val p = Params()
        p.revTimeIdx = nearestIndex(v["rev_time"]!!, REV_TIME_TABLE)
        p.initialDelayIdx = nearestIndex(v["initial_delay"]!!, INITIAL_DELAY_TABLE)
        p.hpfIdx = nearestIndex(v["hpf"]!!, HPF_TABLE)
        p.lpfIdx = 34 + nearestIndex(v["lpf"]!!, LPF_TABLE)
        p.revDelayIdx = nearestIndex(v["rev_delay"]!!, REV_DELAY_TABLE)
        fun ranged(key: String): Int {
            val r = RANGES[key]!!
            return clampStep(v[key]!!, r[0], r[1], r[2]).toInt()      // truncation toward zero
        }
        p.diffusion = ranged("diffusion")
        p.density = ranged("density")
        p.erBalance = ranged("er_balance")
        p.highDamp = ranged("high_damp")
        p.fbLevel = ranged("fb_level")
        return p
    }

    /** `db`: {param id: stored int}; must contain every id in PARAM_IDS. */
    fun conditionParams(db: Map<Int, Int>): Params = conditionParams(PARAM_IDS.map { db[it]!! }.toIntArray())

    // MARK: first-order IIR (HPF / LPF / comb damping filter), Q14 coefficients

    @Suppress("EnumEntryName")
    enum class FilterKind { lpf, hpf }

    data class FirstOrder(val b0: Int, val b1: Int, val a1: Int)

    /** Returns (b0, b1, a1) as unsigned 16-bit words (Q14, two's complement). All arithmetic is single precision. */
    fun iirFirstOrder(fs: Int, kind: FilterKind, freqIdx: Int, gainIdx: Int = 0x40): FirstOrder {
        val k: Double = if (fs == 48000) TAN_48K[freqIdx] else if (fs == 24000) TAN_25K[freqIdx]
        else error("only fs 48000 / 24000 occur in this application")
        val g = POW_FIL[gainIdx - 40]
        val one = 1.0
        val inv = f32(one / f32(k + one))
        val oneMinus = f32(one - k)
        val b0: Double; val b1: Double
        when (kind) {
            FilterKind.lpf -> {
                b0 = f32(f32(k * g) * inv)
                b1 = b0
            }
            FilterKind.hpf -> {
                b0 = f32(g * inv)
                b1 = -b0
            }
        }
        val a1 = f32(oneMinus * inv)

        val scale = 16384.0
        val p0 = f32(scale * b0)
        val p1 = f32(scale * b1)
        val p2 = f32(scale * a1)
        fun half(x: Double): Double = if (x < 0.0) -0.5 else 0.5
        var r0 = f32(half(b0) + p0)
        var r1 = f32(half(b1) + p1)
        val r2 = f32(half(a1) + p2)
        val e0 = f32(s16(r0.toInt()).toDouble() - p0)
        val e1 = f32(s16(r1.toInt()).toDouble() - p1)
        val s = f32(e0 + e1)
        if (s < -0.5) {
            if (e1 >= e0) r0 = f32(r0 + 1.0) else r1 = f32(r1 + 1.0)
        } else if (s > 0.5) {
            if (e0 > e1) r0 = f32(r0 - 1.0) else r1 = f32(r1 - 1.0)
        }
        return FirstOrder(u16(r0.toInt()), u16(r1.toInt()), u16(r2.toInt()))
    }

    // MARK: delay-memory address helpers

    private fun evenUp(n: Int): Int = n + (n and 1)

    /** Offset of a tap inside one section of the interleaved (2× down-sampled) delay memory. */
    internal fun dsOffset(delay: Int, length: Int): Int {
        require(length and 1 == 0 && delay < length) { "getOfstInDsDelayBuf precondition" }
        val half = length shr 1
        return if (delay >= half) 2 * (delay - half) else 2 * delay + 1
    }

    // MARK: the coefficient calculation

    /** Every computed word group (all values are unsigned 16-bit words unless noted). */
    class Coefs {
        var hpf = IntArray(0); var lpf = IntArray(0)
        var fb = 0
        var comb = listOf<IntArray>()            // 4 × [out level, g*b0, g*b0, a1]
        var apf = listOf<IntArray>()             // 6 × 4
        var erLevel = IntArray(0); var revLevel = IntArray(0)
        var apfAddr = listOf<IntArray>(); var combAddr = listOf<IntArray>(); var predelayAddr = IntArray(0)
        // internals (not transmitted)
        var apfDelay = IntArray(0); var combDelay = listOf<IntArray>(); var taps = IntArray(0)

        private fun fields(): List<Any> =
            listOf(hpf, lpf, fb, comb, apf, erLevel, revLevel, apfAddr, combAddr, predelayAddr, apfDelay, combDelay, taps)
        private fun norm(a: Any): Any = when (a) {
            is IntArray -> a.toList()
            is List<*> -> a.map { norm(it!!) }
            else -> a
        }
        override fun equals(other: Any?): Boolean = other is Coefs && fields().map(::norm) == other.fields().map(::norm)
        override fun hashCode(): Int = fields().map(::norm).hashCode()
        override fun toString(): String = "Coefs(" + listOf("hpf", "lpf", "fb", "comb", "apf", "erLevel", "revLevel", "apfAddr",
            "combAddr", "predelayAddr", "apfDelay", "combDelay", "taps").zip(fields().map(::norm))
            .joinToString(", ") { "${it.first}=${it.second}" } + ")"
    }

    fun compute(p: Params, fs: Int = SAMPLE_RATE, effectType: Int = EFFECT_TYPE): Coefs {
        val row = FIX_PRM[TYPE_ROW[effectType]]
        val erRow = row[0]; val combRow = row[1]; val apfRow = row[3]
        val c = Coefs()

        // input filters (run at 48 kHz)
        val h = iirFirstOrder(fs = fs, kind = FilterKind.hpf, freqIdx = p.hpfIdx)
        c.hpf = intArrayOf(h.b0, h.b1, h.a1)
        val l = iirFirstOrder(fs = fs, kind = FilterKind.lpf, freqIdx = p.lpfIdx)
        c.lpf = intArrayOf(l.b0, l.b1, l.a1)

        // feedback level
        c.fb = calFb(500, p.fbLevel)

        // comb gains: reverb time + high damp (damping filter designed for fs/2)
        val damp = iirFirstOrder(fs = fs shr 1, kind = FilterKind.lpf, freqIdx = HD4[p.highDamp])
        var tc = REC_TC[u16(p.revTimeIdx + 3)] - 56
        tc = ((tc + 128) and 0xFF) - 128
        val comb = ArrayList<IntArray>()
        val p2m15 = f32(Libm.pow(2.0, -15.0))      // exact: 2^-15
        for (i in 0 until 4) {
            val code = COMB_G30[combRow][i]
            if (code == 0) {
                val lvl = REV_GAIN[0][1]
                comb.add(intArrayOf(if (lvl < 0x8000) u16(s16(lvl) shr 1) else u16(u32(s16(lvl)) shr 1), 0, 0, 0))
                continue
            }
            var idx = min(code + tc, 255)
            if (idx < 0) idx = 0
            val g = REV_GAIN[idx][0]; val lvl = REV_GAIN[idx][1]
            val gain = u16(f32(f32(g.toDouble() * s16(damp.b0).toDouble()) * p2m15).toInt())
            comb.add(intArrayOf(u16(u32(s16(lvl)) shr 1), gain, gain, damp.a1))
        }
        c.comb = comb

        // all-pass coefficients (density selects which of the 6 are active)
        val mask = APF_DENSITY6[p.density]
        val apfTbl = APF_TBL3[apfRow]
        val apfDelay = IntArray(6)
        val apf = ArrayList<IntArray>()
        for (i in 0 until 6) {
            var src = i
            if (p.diffusion == 0 && (i and 0xFFFE) == 4) src = i - 2
            apfDelay[i] = (calDly100(fs, apfTbl[2 * src]) + 1) shr 1
            if ((mask shr i) and 1 != 0) {
                val raw = apfTbl[2 * i + 1]
                val g = s16(raw + (raw shr 15)) shr 1
                apf.add(intArrayOf(u16(-g), u16(0x4000 - g), u16(0x4000 + g), u16(g)))
            } else {
                apf.add(intArrayOf(0x4000, 0, 0, 0))
            }
        }
        c.apf = apf

        // comb delays
        val dif = calDly100(fs, REV_DIF[p.diffusion])
        val combTbl = COMB_DLY3[combRow]
        val combDelay = ArrayList<IntArray>()                       // per comb: [tapA, tapB, loop]
        for (i in 0 until 4) {
            val loop = calDly100(fs, combTbl[2 * i + 1])
            val base = calDly100(fs, combTbl[2 * i])
            var spread = base - dif
            if (spread <= 0) spread = 1
            val tapA: Int; val tapB: Int
            if (i and 1 != 0) { tapA = spread; tapB = base } else { tapA = base; tapB = spread }
            combDelay.add(intArrayOf(tapA shr 1, tapB shr 1, loop shr 1))
        }

        // early reflection / wet balance
        val initD = calDly10(fs, DLY200[p.initialDelayIdx])
        val erTbl = REV_ER[erRow]
        val t0 = calDly100(fs, erTbl[1]) * ROOM[6] / 10            // operands non-negative: floor == trunc
        val inRange = intArrayOf(t0 + 1 + initD, t0 + 1 + dif + initD).all { 0 < it && it < 0x8000 }
        val erGain = if (inRange) ((u32(erTbl[6]) shr 1) and 0xFFFFL).toInt() else 0
        val er = p.erBalance
        val wetEr = f32(WET2[128 - er].toDouble() * p2m15)
        val v = f32(s16(erGain).toDouble() * wetEr).toInt()
        val erLevel = u16(u32(s16(2 * v)) shr 1)
        val revLevel = u16(WET2[er] shr 1)
        c.erLevel = intArrayOf(erLevel, erLevel)
        c.revLevel = IntArray(8) { revLevel }

        // pre-delay taps (half-rate samples)
        val tapInit = initD shr 1
        val tapDif = (initD + dif) shr 1
        val tapRev = (initD + calDly10(fs, DLY200[p.revDelayIdx])) shr 1

        // delay memory layout
        var cur = DS_BUF_FIRST
        val apfAddr = ArrayList<IntArray>()
        for (i in 0 until 6) {
            val length = evenUp(apfDelay[i] + 1)
            apfAddr.add(intArrayOf(cur + dsOffset(apfDelay[i], length), cur + 1, cur + length - 1, cur))
            cur += length
        }
        c.apfAddr = apfAddr
        cur += 4
        val combAddr = ArrayList<IntArray>()
        for (i in 0 until 4) {
            val tapA = combDelay[i][0]; val tapB = combDelay[i][1]; val loop = combDelay[i][2]
            val length = evenUp(max(max(tapA, tapB), loop) + 1)
            combAddr.add(intArrayOf(cur + dsOffset(loop, length),
                                    cur + 1 + dsOffset(tapA, length),
                                    cur + 1 + dsOffset(tapB, length),
                                    cur + 1,
                                    cur + length - 1,
                                    cur))
            cur += length
        }
        c.combAddr = combAddr
        val length = evenUp(max(max(tapInit, tapDif), tapRev) + 1)
        var aInit = cur + dsOffset(tapInit, length)
        var aDif = cur + dsOffset(tapDif, length)
        var aRev = cur + dsOffset(tapRev, length)
        var aEnd = cur + length - 1
        check(DS_BUF_LAST and 1 != 0) { "delay memory must end on an odd address" }
        if (aInit > DS_BUF_LAST) aInit = DS_BUF_LAST - 1
        if (aDif > DS_BUF_LAST) aDif = DS_BUF_LAST - 1
        if (aRev > DS_BUF_LAST) aRev = DS_BUF_LAST - 1
        if (aEnd > DS_BUF_LAST) aEnd = DS_BUF_LAST
        c.predelayAddr = intArrayOf(aRev, aInit, aDif, aEnd, cur + 1, cur)
        c.apfDelay = apfDelay
        c.combDelay = combDelay
        c.taps = intArrayOf(tapInit, tapDif, tapRev)
        return c
    }

    // MARK: message building

    /** One record of a group message: DSP address and its words. */
    data class Chunk(val addr: Int, val words: IntArray)

    /** List of (dsp address, words) for one message group (0, 1, 3, 4 or 10). */
    fun groupChunks(c: Coefs, group: Int): List<Chunk> = when (group) {
        0 -> listOf(Chunk(0x279, c.comb[0] + c.comb[1]), Chunk(0x281, c.comb[2] + c.comb[3]))
        1 -> {
            val a = c.apf; val ad = c.apfAddr; val cd = c.combAddr
            listOf(Chunk(0x257, c.erLevel + a[0] + a[1]),
                   Chunk(0x261, a[2] + a[3]),
                   Chunk(0x269, a[4] + a[5]),
                   Chunk(0x271, c.revLevel),
                   Chunk(0x216, ad[0] + ad[1]),
                   Chunk(0x21E, ad[2] + ad[3]),
                   Chunk(0x226, ad[4] + ad[5]),
                   Chunk(0x22E, cd[0]),
                   Chunk(0x234, cd[1]),
                   Chunk(0x23A, cd[2]),
                   Chunk(0x240, cd[3]),
                   Chunk(0x210, c.predelayAddr))
        }
        3 -> listOf(Chunk(0x246, c.hpf))
        4 -> listOf(Chunk(0x249, c.lpf))
        10 -> listOf(Chunk(0x256, intArrayOf(c.fb)))
        else -> error("unknown reverb group $group")
    }

    /** Payload of the single message carrying one group: records <u16 LE address> <u16 LE count-1> <u16 LE words>. */
    fun groupPayload(c: Coefs, group: Int): ByteArray {
        val out = java.io.ByteArrayOutputStream()
        fun put(w: Int) { out.write(w and 0xFF); out.write((w shr 8) and 0xFF) }
        for ((addr, words) in groupChunks(c, group)) {
            put(addr); put(words.size - 1)
            for (w in words) put(w and 0xFFFF)
        }
        return out.toByteArray()
    }

    /** Which groups syncReverbParams sends, in order, for a set of dirty parameter ids. */
    fun groupsToSend(dirtyIDs: Set<Int> = emptySet(), force: Boolean = false): IntArray {
        val flags = BooleanArray(10)
        var anyDirty = false
        for ((slot, pid) in PARAM_IDS.withIndex()) {
            if (!dirtyIDs.contains(pid)) continue
            anyDirty = true
            flags[if (OWN_GROUP[slot] != null) slot else DIRTY_REMAP[slot]!!] = true
        }
        if (!(force || anyDirty)) return IntArray(0)
        return (0 until 10).mapNotNull { s ->
            val g = OWN_GROUP[s]
            if (g == null || !(force || flags[s])) null else g
        }.toIntArray()
    }

    /** Full behaviour of syncReverbParams up to the unpacked payloads, in transmission order. */
    fun syncMessages(db: Map<Int, Int>, dirtyIDs: Set<Int> = emptySet(), force: Boolean = false): List<RascalMessage> {
        val groups = groupsToSend(dirtyIDs = dirtyIDs, force = force)
        if (groups.isEmpty()) return emptyList()
        val c = compute(conditionParams(db))
        return groups.map { RascalMessage(CMD_WRITE_WORDS, groupPayload(c, it)) }
    }

    fun allGroupPayloads(db: Map<Int, Int>): Map<Int, ByteArray> {
        val c = compute(conditionParams(db))
        val r = LinkedHashMap<Int, ByteArray>()
        for (g in GROUP_ORDER) r[g] = groupPayload(c, g)
        return r
    }

    /** {dsp address: word} for everything the reverb path writes (0x210..0x288), sorted by address. */
    fun dspMemoryImage(c: Coefs): Map<Int, Int> {
        val mem = java.util.TreeMap<Int, Int>()
        for (g in GROUP_ORDER) {
            for ((addr, words) in groupChunks(c, g)) {
                for ((i, w) in words.withIndex()) mem[addr + i] = w and 0xFFFF
            }
        }
        return mem
    }
}
