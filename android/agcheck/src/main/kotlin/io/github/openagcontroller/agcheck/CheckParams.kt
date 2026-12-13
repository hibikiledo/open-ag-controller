package io.github.openagcontroller.agcheck

import io.github.openagcontroller.core.*

// Checks Params / Scenes / ParameterStore against vectors from tools/gen_params_vectors.py.
// Expected values are encoded as "i<int>", "b0/1", "s<text>", "n" (None), "d<hex bits>", arrays; "x" = the
// reference raises, "o" = integer outside Int64. A Kotlin null matches "x", "o" and a top-level "n".

private fun pmI(v: Long): Any = "i$v"
private fun pmI(v: Int): Any = "i$v"
private fun pmB(v: Boolean): Any = if (v) "b1" else "b0"
private fun pmS(v: String): Any = "s$v"
private fun pmD(v: Double): Any = "d" + String.format("%016x", java.lang.Double.doubleToRawLongBits(v))
private const val pmN: String = "n"
private fun pmV(v: Params.Value?): Any? = when (v) {
    null -> null
    is Params.Value.IntValue -> pmI(v.v)
    is Params.Value.BoolValue -> pmB(v.v)
    is Params.Value.StringValue -> pmS(v.v)
}
private fun pmOI(v: Long?): Any? = v?.let { pmI(it) }
private fun pmOI(v: Int?): Any? = v?.let { pmI(it) }
private fun pmTable(t: List<Params.TableEntry>): Any = t.map { listOf(pmI(it.raw), pmS(it.text)) }

private fun pmEq(exp: Any?, got: Any?): Boolean {
    if (got == null) {
        return exp is String && (exp == "x" || exp == "o" || exp == "n")
    }
    if (exp is List<*>) {
        val b = got as? List<*> ?: return false
        if (exp.size != b.size) return false
        for (i in exp.indices) if (!pmEq(exp[i], b[i])) return false
        return true
    }
    if (exp is String && got is String) return exp == got
    return false
}

private fun pmShow(v: Any?): String {
    val s = v.toString()
    return if (s.length > 700) s.take(700) + "…(${s.length} chars)" else s
}

private fun pmInt(a: Any?): Long = (a as Number).toLong()
private fun pmDbl(a: Any?): Double = java.lang.Double.longBitsToDouble(java.lang.Long.parseUnsignedLong((a as String).substring(1), 16))
private fun pmET(a: Any?): Params.ExprType = Params.ExprType.of(pmInt(a).toInt())!!

private fun pmFNV(d: ByteArray, from: Int, stride: Int): String {
    var h = -0x340d631b7bdddcdbL   // 0xcbf29ce484222325
    var i = from
    while (i < d.size) { h = (h xor (d[i].toLong() and 0xFF)) * 0x100000001b3L; i += stride }
    return String.format("%016x", h)
}

private fun pmSceneDump(sc: Scenes.Scene): List<Any> {
    val ps: List<Any> = sc.keys.map { k -> listOf(pmS(k), sc.params[k]?.let { pmI(it) } ?: pmN) }
    return listOf(pmI(sc.type), pmS(sc.name), pmI(sc.category), pmI(sc.modelBitmap), pmB(sc.modelBitmapSet), ps, pmS(Scenes.saveScene(sc)))
}

private fun pmConst(name: String): Any? {
    fun <T> items(d: Map<Int, T>, f: (T) -> Any): Any = d.keys.sorted().map { listOf(pmI(it), f(d[it]!!)) }
    fun sitems(d: Map<String, Int>): Any = d.keys.sorted().map { listOf(pmS(it), pmI(d[it]!!)) }
    return when (name) {
        "params" -> Params.table.map { r ->
            listOf(pmI(r.id), pmS(r.qmlName), r.csvKey?.let { pmS(it) } ?: pmN, pmS(r.expr.rawValue), pmI(r.scale), pmI(r.min), pmI(r.max),
                pmI(r.initial), pmI(r.step), pmI(r.scaling))
        }
        "meters" -> Params.meters.map { listOf(pmI(it.id), pmS(it.name)) }
        "scene_type_keys" -> items(Scenes.sceneTypeKeys) { l -> l.map { pmS(it) } }
        "id_by_qml" -> sitems(Params.idByQml)
        "id_by_key" -> sitems(Params.idByKey)
        "misc" -> listOf(pmI(Params.paramMax), pmI(Params.idCompEQOn), pmI(Params.dirtyUI), pmI(Params.dirtyLoad), pmI(Params.nFreq),
            pmI(Params.nGain), pmI(Params.nQ), pmD(Params.kFreqIndex), pmD(Params.fltMin), pmI(Scenes.modelBitmapDefault),
            pmI(Scenes.currentSceneID), pmS(Params.ratioInfText))
        "freq_table" -> pmTable(Params.freqTable)
        "freq_slice" -> items(Params.freqSlice) { listOf(pmI(it.first), pmI(it.last)) }
        "q_table" -> pmTable(Params.qTable)
        "ratio_table" -> pmTable(Params.ratioTable)
        "peq_type_text" -> Params.peqTypeText.map { pmS(it) }
        "freq_grid" -> Params.freqGrid.map { pmD(it) }
        "q_grid" -> Params.qGrid.map { pmD(it) }
        "band_init" -> Params.bandInit.map { listOf(pmI(it.limitSet), pmD(it.freq), pmD(it.q), pmD(it.gain)) }
        "scene_is_user" -> items(Scenes.sceneIsUser) { pmI(it) }
        "scene_default_name" -> items(Scenes.sceneDefaultName) { pmS(it) }
        "model_ids" -> sitems(Scenes.modelIDs)
        "model_names" -> Scenes.modelNames.map { pmS(it) }
        "midi_port_names" -> Scenes.midiPortNames.map { pmS(it) }
        "scene_slots" -> items(Scenes.sceneSlots) { pmI(it) }
        "data_type_scene_types" -> items(Scenes.dataTypeSceneTypes) { listOf(pmI(it.system), pmI(it.user)) }
        "ch_category_images" -> Scenes.chCategoryImages.map { pmS(it) }
        "rev_category_images" -> Scenes.revCategoryImages.map { pmS(it) }
        else -> null
    }
}

private class PmPreset(val type: Int, val text: String)
private val pmPresets = ArrayList<PmPreset>()

private fun pmStore(a: List<Any?>): Any? {
    val st = ParameterStore()
    st.values = a[0].jArr().map(::pmInt).toLongArray()
    val e0 = a[1].jArr().map(::pmInt)
    st.editedCh1 = e0[0] != 0L; st.editedCh2 = e0[1] != 0L; st.editedReverb = e0[2] != 0L
    if (pmInt(a[3]) != 0L) st.normalizeComp = Params::normalizeCompValues
    val ev = ArrayList<Any>()
    st.onTx = { ev.add("t") }
    st.onChanged = { ev.add("c$it") }
    val outs = ArrayList<Any>()
    for (opAny in a[2].jArr()) {
        val op = opAny.jArr()
        val kind = op[0] as String; val pid = pmInt(op[1]).toInt(); val v = pmInt(op[2])
        ev.clear()
        when (kind) {
            "v" -> if (!st.setValue(pid, v)) ev.add("x")
            "s" -> if (!st.setStored(pid, v)) ev.add("x")
            "a" -> {
                val p = pmPresets[pid]
                val sc = Scenes.loadScene(p.type, p.text) ?: return null
                Scenes.applySceneToStore(sc, st)
            }
            else -> { val r = st.value(pid); if (r != null) ev.add("i$r") else ev.add("x") }
        }
        outs.add(ArrayList(ev))
    }
    return listOf(outs, st.values.map { pmI(it) }, st.dirty.map { pmI(it) },
        listOf(pmB(st.editedCh1), pmB(st.editedCh2), pmB(st.editedReverb)), st.log.map { pmS(it) })
}

private fun pmRun(f: String, a: List<Any?>): Any? {
    fun l(k: Int): Long = pmInt(a[k])
    fun i(k: Int): Int = pmInt(a[k]).toInt()
    fun d(k: Int): Double = pmDbl(a[k])
    fun s(k: Int): String = a[k] as String
    fun i32s(k: Int): IntArray = a[k].jArr().map { pmInt(it).toInt() }.toIntArray()
    fun pairs(m: Map<Int, Int>): Any = m.keys.sorted().map { listOf(pmI(it), pmI(m[it]!!)) }
    return when (f) {
        "const" -> pmConst(s(0))
        "tabhash" -> {
            val t = Params.limitTableBytes(s(0)) ?: return null
            listOf(pmI(t.size), pmS(pmFNV(t, from = 0, stride = 7)), pmS(pmFNV(t, from = 3, stride = 11)))
        }
        "bv" -> pmOI(Params.bridgeValue(i(0), l(1)))
        "b2s" -> pmOI(Params.bridgeToStored(i(0), l(1)))
        "c2s" -> pmOI(Params.csvToStored(s(0)))
        "s2c" -> pmS(Params.storedToCsv(l(0)))
        "ev" -> pmV(Params.exprValue(i(0), l(1), pmET(a[2])))
        "es" -> pmOI(Params.exprSetValue(i(0), l(1), pmET(a[2])))
        "tr" -> pmV(Params.translate(i(0), l(1), pmET(a[2])))
        "ei" -> pmV(Params.exprInitial(i(0), pmET(a[1])))
        "emin" -> pmV(Params.exprMinimum(i(0), pmET(a[1])))
        "emax" -> pmV(Params.exprMaximum(i(0), pmET(a[1])))
        "est" -> pmV(Params.exprStep(i(0), pmET(a[1])))
        "esc" -> pmV(Params.exprScaling(i(0), pmET(a[1])))
        "gl" -> Params.gainLimits(i(0), i(1), i(2), i(3))?.let { listOf(pmI(it.lo), pmI(it.hi)) }
        "ql" -> Params.qLimits(i(0), i(1), i(2), i(3))?.let { listOf(pmI(it.lo), pmI(it.hi)) }
        "fi" -> pmOI(Params.freqIndex(d(0)))
        "gi" -> pmOI(Params.gainIndex(d(0)))
        "qi" -> pmI(Params.qIndex(d(0)))
        "nq" -> Params.normalizeEQQ(d(0), d(1), d(2), i(3), i(4))?.let { listOf(pmB(it.ok), pmD(it.q)) }
        "ng" -> Params.normalizeEQGain(d(0), d(1), d(2), i(3), i(4))?.let { listOf(pmB(it.ok), pmD(it.g)) }
        "nf" -> Params.normalizeEQFrequency(d(0), d(1), d(2), i(3), i(4), prev = d(5))?.let { listOf(pmB(it.ok), pmD(it.f)) }
        "nt" -> Params.normalizeEQFromType(d(0), d(1), d(2), i(3), i(4))?.let { listOf(pmB(true), pmD(it.f), pmD(it.g), pmD(it.q)) }
        "ebi" -> Params.eqBandIDs(i(0), i(1))?.let { listOf(pmI(it.type), pmI(it.freq), pmI(it.gain), pmI(it.q)) }
        "rdf" -> pmI(Params.roundDownFreq(l(0)))
        "ruf" -> pmI(Params.roundUpFreq(l(0)))
        "rdq" -> pmI(Params.roundDownQ(l(0)))
        "ruq" -> pmI(Params.roundUpQ(l(0)))
        "sid" -> pmI(Scenes.sceneID(i(0), i(1)))
        "sfn" -> Scenes.sceneFilename(i(0), i(1))?.let { pmS(it) }
        "strtod" -> Scenes.strtod(s(0))?.let { pmD(it) }
        "pcsv" -> Scenes.parseCSV(s(0)).map { r -> r.map { pmS(it) } }
        "ls" -> Scenes.loadScene(i(0), s(1))?.let { pmSceneDump(it) }
        "factory" -> Scenes.factoryPresets(type = i(0)).map { listOf(pmI(it.index)) + pmSceneDump(it.scene) }
        "ptit" -> { val t = Scenes.presetTitles(s(0)); listOf(pmS(t.upper), pmS(t.lower)) }
        "olt" -> pmS(Scenes.oneLineTitle(s(0)))
        "smt" -> Scenes.simpleModeTriple(s(0))?.let { listOf(pmI(it.vocal), pmI(it.microphone), pmI(it.content)) }
        "tmid" -> pmOI(Scenes.toModelID(s(0)))
        "mvis" -> Scenes.modelVisible(l(0), i(1))?.let { pmB(it) }
        "smr" -> pmOI(Scenes.simpleModeRecallIndex(a[0].jArr().map { it as String }, vocal = i(1), microphone = i(2), content = i(3)))
        "store" -> pmStore(a)
        "fromstore" -> {
            val st = ParameterStore()
            st.values = a[0].jArr().map(::pmInt).toLongArray()
            val sc = Scenes.sceneFromStore(i(1), st, name = a[2] as? String) ?: return null
            val sc2 = Scenes.loadScene(i(1), Scenes.saveScene(sc)) ?: return null
            val st2 = ParameterStore()
            st2.editedCh1 = true; st2.editedCh2 = true; st2.editedReverb = true
            Scenes.applySceneToStore(sc2, st2)
            pmSceneDump(sc) + listOf(pmSceneDump(sc2), st2.values.map { pmI(it) }, st2.dirty.map { pmI(it) },
                listOf(pmB(st2.editedCh1), pmB(st2.editedCh2), pmB(st2.editedReverb)))
        }
        "f_range" -> { val r = Params.range(i(0)); listOf(pmI(r.first), pmI(r.last)) }
        "f_initial" -> pmI(Params.initial(i(0)))
        "f_indexRange" -> { val r = Params.indexRange(i(0)); listOf(pmI(r.first), pmI(r.last)) }
        "f_initialIndex" -> pmI(Params.initialIndex(i(0)))
        "f_choices" -> Params.choices(i(0))?.let { pmTable(it) }
        "f_text" -> pmS(Params.text(i(0), stored = i(1)))
        "f_index" -> pmI(Params.index(i(0), stored = i(1)))
        "f_textIndex" -> pmS(Params.textIndex(i(0), index = i(1)))
        "f_write" -> pairs(Params.write(id = i(0), bridgeValue = i(1), values = i32s(2)))
        "f_writeIndex" -> pairs(Params.writeIndex(id = i(0), index = i(1), values = i32s(2)))
        else -> "unknown function $f"
    }
}

fun checkParams(path: String): Boolean {
    val root = loadJSON(path).jObj()
    val cases = root["cases"].jArr().map { it.jArr() }
    pmPresets.clear()
    for (c in cases) {
        if (c[0] as String != "presets") continue
        for (e in c[1].jArr()[0].jArr()) {
            val name = e.jArr()[1] as String
            val text = if (AGResources.exists("presets/$name")) AGResources.text("presets/$name") else ""
            pmPresets.add(PmPreset(pmInt(e.jArr()[0]).toInt(), text))
        }
    }
    var total = 0; var passed = 0; var shown = 0
    val perFn = java.util.TreeMap<String, IntArray>()
    for (c in cases) {
        val f = c[0] as String
        if (f == "presets") continue
        val args = c[1].jArr()
        val got = try { pmRun(f, args) } catch (e: Exception) { "exception $e" }
        val ok = pmEq(c[2], got)
        total += 1
        val e = perFn.getOrPut(f) { IntArray(2) }
        e[0] += 1
        if (ok) { passed += 1; e[1] += 1 } else if (shown < 25 && (e[0] - e[1]) <= 3) {
            shown += 1
            println("MISMATCH $f args=${pmShow(args)}\n  expected ${pmShow(c[2])}\n  got      ${pmShow(got)}")
        }
    }
    for ((f, e) in perFn) if (e[0] != e[1]) println("  $f: ${e[1]} / ${e[0]}")
    println("params: ${perFn.size} functions")
    println("TOTAL $passed / $total")
    return passed == total && total > 0
}
