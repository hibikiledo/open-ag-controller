package io.github.openagcontroller.agcheck

import io.github.openagcontroller.core.AmpSim
import io.github.openagcontroller.core.hexString
import io.github.openagcontroller.core.jArr
import io.github.openagcontroller.core.jInt
import io.github.openagcontroller.core.jInts
import io.github.openagcontroller.core.jObj

/** Compares core.AmpSim against vectors written by tools/gen_ampsim_vectors.py. */
fun checkAmpSim(path: String): Boolean {
    val doc = loadJSON(path).jObj()
    var total = 0; var passed = 0; var shown = 0
    fun report(ok: Boolean, what: () -> String) {
        total += 1
        if (ok) passed += 1 else if (shown < 8) { shown += 1; println("FAIL " + what()) }
    }

    for (eAny in doc["db_to_param"].jArr()) {
        val e = eAny.jInts()
        val got = AmpSim.dbToParam(e[0])
        report(got == e[1]) { "dbToParam(${e[0]}) want ${e[1]} got $got" }
    }

    for (csAny in doc["cases"].jArr()) {
        val cs = csAny.jObj()
        val params = cs["params"].jInts()
        val dirty = cs["dirty"].jInts()
        val force = cs["force"] as Boolean
        val problems = ArrayList<String>()

        val wantClamped = cs["clamped"].jInts()
        val clamped = AmpSim.clampParams(params)
        if (!clamped.contentEquals(wantClamped)) problems.add("clamped want ${wantClamped.toList()} got ${clamped.toList()}")

        // fields are computed from the reference's clamped parameters so this stage is checked alone
        val wantFields = cs["fields"].jArr().map { it.jInts().toList() }
        val fields = AmpSim.computeFields(wantClamped)
        val gotFields = fields.entries.sortedBy { it.key }.map { listOf(it.key, it.value) }
        if (gotFields != wantFields) {
            val lines = ArrayList<String>()
            val w = wantFields.associate { it[0] to it[1] }
            for (off in (w.keys + fields.keys).toSortedSet()) {
                if (w[off] == fields[off]) continue
                lines.add("struct+0x%02x want %s got %s".format(off, w[off]?.toString() ?: "-", fields[off]?.toString() ?: "-"))
            }
            problems.add("fields\n   " + lines.joinToString("\n   "))
        }

        val wantRecs = cs["records"].jObj()
        for (sel in AmpSim.SEND_ORDER) {
            val got = AmpSim.recordWords(fields, sel).map { "${it.addr}:${it.words.toList()}" }
            val want = wantRecs[sel.toString()].jArr().map { val r = it.jArr(); "${r[0].jInt()}:${r[1].jInts().toList()}" }
            if (got != want) problems.add("recordWords($sel) want $want got $got")
        }

        val wantMsgs = cs["messages"].jArr().map { val m = it.jArr(); "${m[0].jInt()}:${m[1] as String}" }
        val msgs = AmpSim.messages(params = params, dirty = dirty, force = force).map { "${it.cmd}:${hexString(it.payload)}" }
        if (msgs != wantMsgs) problems.add("messages\n   want $wantMsgs\n   got  $msgs")

        report(problems.isEmpty()) { "${cs["tag"]} params=${params.toList()} dirty=${dirty.toList()} force=$force\n  " + problems.joinToString("\n  ") }
    }

    // dense sample of the tone stack (treble, middle, bass → selector 3 payload)
    val base = intArrayOf(1, 50, 49, 30, 50, 40, 15, 85)
    for (eAny in doc["tone"].jArr()) {
        val e = eAny.jArr()
        base[3] = e[0].jInt(); base[4] = e[1].jInt(); base[5] = e[2].jInt()
        val got = hexString(AmpSim.payload(AmpSim.computeFields(base), 3))
        val want = e[3] as String
        report(got == want) { "tone treble=${base[3]} middle=${base[4]} bass=${base[5]}\n  want $want\n  got  $got" }
    }

    println("TOTAL $passed / $total")
    return passed == total && total > 0
}
