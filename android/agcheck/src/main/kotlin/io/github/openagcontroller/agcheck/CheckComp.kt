package io.github.openagcontroller.agcheck

import io.github.openagcontroller.core.CompLevels
import io.github.openagcontroller.core.ParamDB
import io.github.openagcontroller.core.RascalMessage
import io.github.openagcontroller.core.jArr

// Vectors from tools/gen_comp_vectors.py; format and helpers (ecRun, ecD, ecH, ...) are described in CheckEQ.kt.

fun checkComp(path: String): Boolean {
    val C = CompLevels
    val searchTables = listOf(C.ratioTable, C.releaseTable, C.levelTable)
    fun wordsText(w: IntArray?): String = w?.let { ecIL(it) } ?: "None"
    fun u32(x: Int): String = Integer.toUnsignedString(x)
    fun tri(r: CompLevels.Normalized): String = "${u32(r.status)}|${if (r.changed) 1 else 0}|${r.value?.toString() ?: "None"}"
    fun ints(a: Any?): IntArray = a.jArr().map { ecI(it) }.toIntArray()

    return ecRun(path, "comp", tolerance = mapOf("dbtolin" to EcTol(ulps = 2))) { fam, i ->
        when (fam) {
            "consts" -> {
                val items = C.panLevelItems.map { "${it.pid},${it.kind.name},${it.address}" }
                val range = C.gainRange.map { row -> row.joinToString(",") { "${ecH(it[0])}:${ecH(it[1])}" } }
                listOf(C.CMD_DSP.toString(), C.CMD_SWITCH.toString(), C.CMD_FOOTSW.toString(), C.DIRTY_SYNC.toString(),
                       C.DIRTY_FOOTSW.toString(), ecH(C.DBL_MAX), ecFL(C.panLeftTable), ecFL(C.ratioTable),
                       ecFL(C.releaseTable), ecFL(C.levelTable), ecIL(C.uiRatios), ecIL(C.compBaseAddr),
                       ecIL(C.compFirstID), items.joinToString(";"), ecIL(C.switchIDs), C.footSwID.toString(),
                       range.joinToString(";")).joinToString("|")
            }
            "fix" -> ecH(C.fix(ecD(i[0])))
            "rnd" -> C.rndAway(ecD(i[0])).toString()
            "reven" -> ecH(C.roundEven(ecD(i[0])))
            "q15" -> C.q15(ecD(i[0])).toString()
            "q15e" -> C.q15e(ecD(i[0])).toString()
            "q27" -> C.q27(ecD(i[0])).toString()
            "search" -> {
                val r = C.searchValue(ecD(i[1]), searchTables[ecI(i[0])])
                "${ecH(r.value)}|${r.index}"
            }
            "words" -> ecHex(C.words(ints(i[0])))
            "record" -> ecHex(C.dspRecord(ecI(i[0]), ints(i[1])))
            "drc" -> {
                val r = C.drcCoefMaker(shift = ecD(i[0]), thr = ecD(i[1]), ratioInv = ecD(i[2]), gain = ecD(i[3]),
                                       attack = ecD(i[4]), hold = ecD(i[5]), release = ecD(i[6]))
                "${r.error}|${wordsText(r.words)}"
            }
            "norm" -> {
                val r = C.normaliseComp(thr = ecI(i[0]), ratio = ecI(i[1]), gain = ecI(i[2]), attack = ecI(i[3]), release = ecI(i[4]))
                "${r.thr}|${ecH(r.ratio)}|${ecH(r.gain)}|${r.attack}|${ecH(r.release)}"
            }
            "coef" -> {
                val r = C.compCoefficients(thr = ecI(i[0]), ratio = ecI(i[1]), gain = ecI(i[2]), attack = ecI(i[3]), release = ecI(i[4]))
                "${r.error}|${wordsText(r.words)}"
            }
            "gaindsp" -> C.gainDSP(ecD(i[0])).toString()
            "panleft" -> ecH(C.panLeft(ecI(i[0])))
            "panwords" -> ecIL(C.panWords(ecI(i[0])))
            "dbtolin" -> ecH(C.dbToLin(ecD(i[0])))
            "leveldsp" -> C.levelDSP(ecD(i[0])).toString()
            "levelword" -> C.levelWord(ecI(i[0])).toString()
            "switchdsp" -> C.switchDSP(ecI(i[0]) != 0).toString()
            "sync" -> {
                val fn = i[0] as String
                val db = ParamDB()
                ints(i[1]).copyInto(db.values)
                ints(i[2]).copyInto(db.dirty)
                val force = ecI(i[3]) != 0; val failAt = ecI(i[4]); val model = i[5] as String
                val msgs = ArrayList<String>()
                val send: (RascalMessage) -> Boolean = { m ->
                    val idx = msgs.size
                    msgs.add("${m.cmd}:${ecHex(m.payload)}")
                    idx != failAt
                }
                val st = CompLevels.SwitchState()
                val ret = when (fn) {
                    "comp" -> C.syncCompParams(db = db, force = force, send = send)
                    "pan" -> C.syncPanLevels(db = db, force = force, send = send)
                    "sw" -> C.syncSwitchStates(db = db, force = force, send = send, state = st)
                    "sw0" -> C.syncSwitchStates(db = db, force = force, send = send)
                    else -> C.syncFootSwFunc(db = db, force = force, send = send, model = model)
                }
                "${if (ret) 1 else 0}|${msgs.joinToString(";")}|${db.dirty.joinToString(",") { u32(it) }}|${ecIL(db.values)}|${st.notifyMask}"
            }
            "gainlim" -> C.gainLimitsMdb(ratioIdx = ecI(i[0]), thrIdx = ecI(i[1]))?.let { "${it.lo},${it.hi}" } ?: "nil"
            "nthr" -> tri(C.normalizeCompThreshold(ratioIdx = ecI(i[0]), gainMdb = ecI(i[1]), thrDB = ecI(i[2])))
            "nratio" -> tri(C.normalizeCompRatio(thrIdx = ecI(i[0]), gainMdb = ecI(i[1]), ratioIdx = ecI(i[2])))
            "ngain" -> tri(C.normalizeCompGain(ratioIdx = ecI(i[0]), thrIdx = ecI(i[1]), gainMdb = ecI(i[2])))
            "curve" -> ecH(C.compCurve(threshold = ecD(i[0]), slope = ecD(i[1]), knee = ecD(i[2]), gain = ecD(i[3]), x = ecD(i[4])))
            else -> null
        }
    }
}
