package io.github.openagcontroller.agcheck

import io.github.openagcontroller.core.Reverb
import io.github.openagcontroller.core.hexString
import io.github.openagcontroller.core.jArr
import io.github.openagcontroller.core.jDouble
import io.github.openagcontroller.core.jInt
import io.github.openagcontroller.core.jInts
import io.github.openagcontroller.core.jObj

/** Compares core.Reverb against vectors written by tools/gen_reverb_vectors.py. */
fun checkReverb(path: String): Boolean {
    val doc = loadJSON(path).jObj()
    var total = 0; var passed = 0; var shown = 0
    fun report(ok: Boolean, what: () -> String) {
        total += 1
        if (ok) passed += 1 else if (shown < 8) { shown += 1; println("FAIL " + what()) }
    }
    fun l1(a: Any?): List<Int> = a.jArr().map { it.jInt() }
    fun l2(a: Any?): List<List<Int>> = a.jArr().map { l1(it) }

    // UI value tables must parse to the same doubles as in Python
    val uiTables: Map<String, DoubleArray> = mapOf(
        "rev_time" to Reverb.REV_TIME_TABLE, "initial_delay" to Reverb.INITIAL_DELAY_TABLE, "hpf" to Reverb.HPF_TABLE,
        "lpf" to Reverb.LPF_TABLE, "rev_delay" to Reverb.REV_DELAY_TABLE,
    )
    for ((key, bitsAny) in doc["ui_tables_bits"].jObj()) {
        val bits = bitsAny.jArr().map { it as String }
        val got = uiTables[key]!!.map { ecH(it) }
        report(got == bits) { "ui table $key\n  want $bits\n  got  $got" }
    }

    for (eAny in doc["db_from_engineering"].jArr()) {
        val e = eAny.jObj()
        val v = e["eng"].jObj()
        fun d(k: String): Double = v[k]!!.jDouble()
        val db = Reverb.dbFromEngineering(revTime = d("rev_time"), diffusion = d("diffusion"), hpf = d("hpf"), lpf = d("lpf"),
                                          revDelay = d("rev_delay"), density = d("density"), erBalance = d("er_balance"),
                                          initialDelay = d("initial_delay"), highDamp = d("high_damp"), fbLevel = d("fb_level"))
        val got = Reverb.PARAM_IDS.map { db[it]!! }
        val want = l1(e["raw"])
        report(got == want) { "dbFromEngineering $v\n  want $want\n  got  $got" }
    }

    for (eAny in doc["cal"].jArr()) {
        val e = eAny.jObj()
        val fs = e["fs"].jInt(); val x = e["x"].jInt()
        val got = listOf(Reverb.calDly10(fs, x), Reverb.calDly100(fs, x), Reverb.calFb(e["scale"].jInt(), e["fb"].jInt()))
        val want = listOf(e["d10"].jInt(), e["d100"].jInt(), e["calfb"].jInt())
        report(got == want) { "cal fs=$fs x=$x scale=${e["scale"]} fb=${e["fb"]}\n  want $want\n  got  $got" }
    }

    for (eAny in doc["iir"].jArr()) {
        val e = eAny.jObj()
        val fs = e["fs"].jInt(); val kind = e["kind"] as String; val fi = e["freq"].jInt(); val gi = e["gain"].jInt()
        val r = Reverb.iirFirstOrder(fs = fs, kind = if (kind == "lpf") Reverb.FilterKind.lpf else Reverb.FilterKind.hpf,
                                     freqIdx = fi, gainIdx = gi)
        val want = l1(e["out"])
        report(listOf(r.b0, r.b1, r.a1) == want) { "iir fs=$fs $kind freq=$fi gain=$gi\n  want $want\n  got  $r" }
    }

    for (csAny in doc["cases"].jArr()) {
        val cs = csAny.jObj()
        val raw = cs["raw"].jInts()
        val dirty = l1(cs["dirty"]).toSet()
        val force = cs["force"] as Boolean
        val db = HashMap<Int, Int>()
        for ((pid, v) in Reverb.PARAM_IDS.zip(raw)) db[pid] = v
        val problems = ArrayList<String>()

        // conditioned parameters
        val cd = cs["cond"].jObj()
        val wantP = Reverb.Params()
        wantP.revTimeIdx = cd["rev_time_idx"].jInt(); wantP.initialDelayIdx = cd["initial_delay_idx"].jInt()
        wantP.hpfIdx = cd["hpf_idx"].jInt(); wantP.lpfIdx = cd["lpf_idx"].jInt(); wantP.revDelayIdx = cd["rev_delay_idx"].jInt()
        wantP.diffusion = cd["diffusion"].jInt(); wantP.density = cd["density"].jInt(); wantP.erBalance = cd["er_balance"].jInt()
        wantP.highDamp = cd["high_damp"].jInt(); wantP.fbLevel = cd["fb_level"].jInt()
        val p = Reverb.conditionParams(raw)
        if (p != wantP) problems.add("cond\n   want $wantP\n   got  $p")
        if (Reverb.conditionParams(db as Map<Int, Int>) != p) problems.add("conditionParams(dict) differs from conditionParams(array)")

        // computed word groups (computed from the reference's conditioned params so a later stage is checked alone)
        val cf = cs["coefs"].jObj()
        val wantC = Reverb.Coefs()
        wantC.hpf = cf["hpf"].jInts(); wantC.lpf = cf["lpf"].jInts(); wantC.fb = cf["fb"].jInt()
        wantC.comb = cf["comb"].jArr().map { it.jInts() }; wantC.apf = cf["apf"].jArr().map { it.jInts() }
        wantC.erLevel = cf["er_level"].jInts(); wantC.revLevel = cf["rev_level"].jInts()
        wantC.apfAddr = cf["apf_addr"].jArr().map { it.jInts() }; wantC.combAddr = cf["comb_addr"].jArr().map { it.jInts() }
        wantC.predelayAddr = cf["predelay_addr"].jInts()
        wantC.apfDelay = cf["apf_delay"].jInts(); wantC.combDelay = cf["comb_delay"].jArr().map { it.jInts() }
        wantC.taps = cf["taps"].jInts()
        val c = Reverb.compute(wantP)
        if (c != wantC) problems.add("coefs\n   want $wantC\n   got  $c")

        // group selection
        val wantGroups = l1(cs["groups"])
        val groups = Reverb.groupsToSend(dirtyIDs = dirty, force = force).toList()
        if (groups != wantGroups) problems.add("groups want $wantGroups got $groups")

        // payload of every group, memory image
        val wantAll = cs["all_payloads"].jObj()
        val all = Reverb.allGroupPayloads(db = db)
        for (g in Reverb.GROUP_ORDER) {
            val got = hexString(all[g]!!)
            if (got != wantAll[g.toString()]) problems.add("payload group $g\n   want ${wantAll[g.toString()] ?: "-"}\n   got  $got")
            if (hexString(Reverb.groupPayload(c, g)) != got) problems.add("groupPayload($g) differs from allGroupPayloads")
        }
        if (wantAll.size != Reverb.GROUP_ORDER.size) problems.add("group count")
        val wantMem = l2(cs["memory"]).map { "${it[0]}:${it[1]}" }
        val mem = Reverb.dspMemoryImage(c).entries.sortedBy { it.key }.map { "${it.key}:${it.value}" }
        if (mem != wantMem) problems.add("dspMemoryImage differs")

        // the messages themselves
        val wantMsgs = cs["messages"].jArr().map { val m = it.jArr(); "${m[0].jInt()}:${m[1] as String}" }
        val msgs = Reverb.syncMessages(db = db, dirtyIDs = dirty, force = force).map { "${it.cmd}:${hexString(it.payload)}" }
        if (msgs != wantMsgs) problems.add("messages\n   want $wantMsgs\n   got  $msgs")

        report(problems.isEmpty()) { "${cs["tag"]} raw=${raw.toList()} dirty=$dirty force=$force\n  " + problems.joinToString("\n  ") }
    }

    println("TOTAL $passed / $total")
    return passed == total && total > 0
}
