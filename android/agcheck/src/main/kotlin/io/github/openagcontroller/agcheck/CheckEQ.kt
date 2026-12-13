package io.github.openagcontroller.agcheck

import io.github.openagcontroller.core.EQ
import io.github.openagcontroller.core.jArr
import io.github.openagcontroller.core.jObj

// Vector files written by tools/gen_eq_vectors.py and tools/gen_comp_vectors.py:
//   {"cases": [[family, [inputs...], expected], ...]}
// Inputs: ints as JSON ints, doubles as 16-hex-digit IEEE-754 bit patterns, null = None.
// Expected: one canonical string, rebuilt here from the Kotlin result and compared exactly.

/** Double from its 16-hex-digit bit pattern. */
fun ecD(a: Any?): Double = Double.fromBits(java.lang.Long.parseUnsignedLong(a as String, 16))
fun ecI(a: Any?): Int = (a as Number).toInt()
fun ecL(a: Any?): Long = (a as Number).toLong()
fun ecNull(a: Any?): Boolean = a == null
/** Bit pattern of a double as 16 hex digits. */
fun ecH(x: Double): String = java.lang.Long.toHexString(x.toRawBits()).padStart(16, '0')
fun ecFL(xs: DoubleArray): String = xs.joinToString(",") { ecH(it) }
fun ecFL(xs: List<Double>): String = xs.joinToString(",") { ecH(it) }
fun ecIL(xs: IntArray): String = xs.joinToString(",")
fun ecIL(xs: List<Number>): String = xs.joinToString(",")
fun ecHex(bytes: ByteArray): String {
    val digits = "0123456789abcdef"
    val sb = StringBuilder(bytes.size * 2)
    for (b in bytes) { val v = b.toInt() and 0xFF; sb.append(digits[v shr 4]); sb.append(digits[v and 15]) }
    return sb.toString()
}

private fun ecJSON(a: Any?): String = when (a) {
    null -> "null"
    is String -> "\"" + a.replace("\\", "\\\\").replace("\"", "\\\"") + "\""
    is List<*> -> a.joinToString(",", "[", "]") { ecJSON(it) }
    is Map<*, *> -> a.entries.joinToString(",", "{", "}") { ecJSON(it.key.toString()) + ":" + ecJSON(it.value) }
    else -> a.toString()
}

/** How far a family's double results may be from the vectors: within `ulps` units in the last place, or `abs`. */
data class EcTol(val ulps: Long, val abs: Double = 0.0)

/** Largest ulp and absolute gap seen in one comparison. */
data class EcGap(val ulps: Long, val abs: Double)

/**
 * Compares two results that are comma-separated lists of 16-hex-digit doubles. Returns the largest gap among the
 * values that are not within tolerance-free equality, or null if the lists differ in anything else (length, a
 * non-double field) or some value is outside `tol`.
 */
fun ecWithin(got: String, exp: String, tol: EcTol): EcGap? {
    val xs = got.split(','); val ys = exp.split(',')
    if (xs.size != ys.size) return null
    var ulps = 0L; var abs = 0.0
    for ((x, y) in xs.zip(ys)) {
        if (x == y) continue
        if (x.length != 16 || y.length != 16) return null
        val bx = java.lang.Long.parseUnsignedLong(x, 16); val by = java.lang.Long.parseUnsignedLong(y, 16)
        val u = if ((bx xor by) < 0) Long.MAX_VALUE else kotlin.math.abs(bx - by)
        val d = kotlin.math.abs(Double.fromBits(bx) - Double.fromBits(by))
        if (u > tol.ulps && !(d <= tol.abs)) return null
        ulps = maxOf(ulps, minOf(u, tol.ulps + 1)); abs = maxOf(abs, d)
    }
    return EcGap(ulps, abs)
}

/**
 * Runs every case through `eval` (null = unknown family) and prints per-family counts and the first mismatches.
 * `tolerance` lists families whose result is a plain double computed with pow/tan: the Kotlin core uses StrictMath
 * (fdlibm) while the vectors come from macOS libm, and the two can differ in the last bits. Such a case passes when
 * every double is within the family's tolerance; how many needed it, and the largest gap, are printed.
 * The DSP words built from these doubles are checked exactly in their own families.
 */
fun ecRun(path: String, label: String, tolerance: Map<String, EcTol> = emptyMap(), eval: (String, List<Any?>) -> String?): Boolean {
    val cases = try { loadJSON(path).jObj()["cases"].jArr() } catch (e: Exception) {
        println("$label: cannot read vectors at $path"); return false
    }
    val order = ArrayList<String>()
    val total = HashMap<String, Int>(); val passed = HashMap<String, Int>(); val shown = HashMap<String, Int>()
    val near = HashMap<String, Int>(); val gap = HashMap<String, EcGap>()
    for (cAny in cases) {
        val c = cAny.jArr()
        val fam = c[0] as String; val inputs = c[1].jArr(); val expected = c[2] as String
        if (total[fam] == null) order.add(fam)
        total[fam] = (total[fam] ?: 0) + 1
        val got = eval(fam, inputs) ?: "<unknown family>"
        val tol = tolerance[fam]
        val g = if (got != expected && tol != null) ecWithin(got, expected, tol) else null
        if (got == expected || g != null) {
            passed[fam] = (passed[fam] ?: 0) + 1
            if (g != null) {
                near[fam] = (near[fam] ?: 0) + 1
                val o = gap[fam] ?: EcGap(0, 0.0)
                gap[fam] = EcGap(maxOf(o.ulps, g.ulps), maxOf(o.abs, g.abs))
            }
        } else if ((shown[fam] ?: 0) < 4) {
            shown[fam] = (shown[fam] ?: 0) + 1
            val decoded = inputs.joinToString(", ") { a ->
                if (a is String && a.length == 16 && a.all { it in "0123456789abcdef" }) ecD(a).toString() else ecJSON(a)
            }
            fun clip(s: String) = if (s.length > 600) s.take(600) + "…" else s
            println("MISMATCH $label.$fam\n  in       ${clip(ecJSON(inputs))}\n  decoded  ${clip(decoded)}\n  expected ${clip(expected)}\n  got      ${clip(got)}")
        }
    }
    var p = 0; var t = 0
    for (fam in order) {
        val a = passed[fam] ?: 0; val b = total[fam]!!
        val n = near[fam]
        val approx = if (n != null) {
            val tl = tolerance[fam]!!; val gp = gap[fam]!!
            val lim = "${tl.ulps} ulp" + if (tl.abs > 0) " or ${"%.1e".format(java.util.Locale.ROOT, tl.abs)} absolute" else ""
            "   ($n differ from macOS libm within $lim; largest ${if (gp.ulps > tl.ulps) ">${tl.ulps}" else gp.ulps.toString()} ulp, ${"%.2e".format(java.util.Locale.ROOT, gp.abs)} absolute)"
        } else ""
        println("$label.$fam: $a / $b${if (a == b) "" else "   FAIL"}$approx")
        p += a; t += b
    }
    println("TOTAL $p / $t")
    return p == t && t > 0
}

fun checkEQ(path: String): Boolean {
    val tables = listOf(EQ.freqTable, EQ.qTable, EQ.gainTable)
    fun wordsText(w: IntArray?): String = w?.let { ecIL(it) } ?: "None"
    return ecRun(path, "eq", tolerance = mapOf("design" to EcTol(ulps = 8, abs = StrictMath.scalb(1.0, -40)))) { fam, i ->
        when (fam) {
            "tables" -> listOf(ecFL(EQ.freqTable), ecFL(EQ.qTable), ecFL(EQ.gainTable)).joinToString("|")
            "consts" -> {
                val bands = EQ.BANDS.map { "${it.name},${it.addresses[0]},${it.addresses[1]},${it.mode},${it.ftype},${ecH(it.q)}" }
                val switches = EQ.SWITCHES.map { "${it.paramID},${it.address},${it.name}" }
                listOf(ecH(EQ.FS), ecH(EQ.SCALE), ecH(EQ.FLT_MIN), ecH(EQ.SQRT_HALF), ecIL(EQ.eqTypeParamToFT),
                       EQ.SWITCH_UNITY.toString(), EQ.CMD_DSP_WRITE.toString(), EQ.PARAMS_PER_CHANNEL.toString(),
                       bands.joinToString(";"), switches.joinToString(";")).joinToString("|")
            }
            "limits" -> (0 until 41).joinToString(";") { qi ->
                (0 until 121).joinToString(",") { fi ->
                    val l = EQ.gainIndexLimits(ftype = ecI(i[0]), mode = ecI(i[1]), qIndex = qi, freqIndex = fi)
                    "${l.min}:${l.max}"
                }
            }
            "design" -> {
                val c = EQ.designBiquad(ftype = ecI(i[0]), fs = ecD(i[1]), freq = ecD(i[2]), q = ecD(i[3]), gainDB = ecD(i[4]))
                c?.let { ecFL(it) } ?: "None"
            }
            "comp16" -> {
                val r = EQ.compensate16bit(ftype = ecI(i[0]), coefs = i[1].jArr().map { ecD(it) }.toDoubleArray(), scale = ecD(i[2]))
                "${r.code}|${ecFL(r.coefs)}"
            }
            "iir" -> {
                val r = EQ.iirDesignWords(ftype = ecI(i[0]), mode = ecI(i[1]), fs = ecD(i[2]), freq = ecD(i[3]), q = ecD(i[4]),
                                          gainDB = ecD(i[5]), scale = ecD(i[6]))
                "${r.status}|${wordsText(r.words)}"
            }
            "snap" -> {
                val r = EQ.snap(ecD(i[1]), tables[ecI(i[0])])
                "${ecH(r.value)}|${r.index}"
            }
            "validate" -> {
                val r = EQ.validate(ftype = ecI(i[0]), mode = ecI(i[1]), freq = ecD(i[2]), q = ecD(i[3]), gainDB = ecD(i[4]))
                "${r.ftype}|${r.mode}|${ecFL(doubleArrayOf(r.freq, r.q, r.gainDB))}"
            }
            "band" -> {
                val d = EQ.eqBandDesign(band = ecI(i[0]), type = if (ecNull(i[1])) null else ecD(i[1]), freq = ecD(i[2]),
                                        gain = ecD(i[3]), q = ecD(i[4]))
                if (d == null) "nil"
                else "${d.status}|${d.ftype}|${d.mode}|${ecFL(doubleArrayOf(d.freq, d.q, d.gain, d.snappedQ, d.snappedGain))}|${wordsText(d.words)}"
            }
            "msg" -> {
                val m = EQ.eqBandMessage(channel = ecI(i[0]), band = ecI(i[1]), type = if (ecNull(i[2])) null else ecD(i[2]),
                                         freq = ecD(i[3]), gain = ecD(i[4]), q = ecD(i[5]))
                if (m == null) "None" else "${m.message.cmd}|${m.address}|${ecIL(m.words)}|${ecHex(m.message.payload)}"
            }
            "switch" -> {
                val m = EQ.switchMessage(index = ecI(i[0]), on = ecI(i[1]) != 0)
                "${m.message.cmd}|${m.address}|${ecIL(m.words)}|${ecHex(m.message.payload)}"
            }
            "ids" -> {
                val p = EQ.paramIDs(channel = ecI(i[0]), band = ecI(i[1]))
                fun o(x: Int?): String = x?.toString() ?: "None"
                listOf(o(p.type), o(p.freq), o(p.gain), o(p.q)).joinToString(",")
            }
            else -> null
        }
    }
}
