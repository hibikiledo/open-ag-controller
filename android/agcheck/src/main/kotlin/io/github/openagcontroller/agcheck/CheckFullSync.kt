package io.github.openagcontroller.agcheck

import io.github.openagcontroller.core.*

fun checkFullSync(path: String): Boolean {
    val cases = loadJSON(path).jArr()
    var pass = 0; var shown = 0
    for (cAny in cases) {
        val c = cAny.jObj()
        val values = c["values"].jInts()
        val got = FullSync.build(values = values, dirty = c["dirty"].jInts().toSet(), force = c["force"] as Boolean, model = c["model"].jStr())
        val exp = c["out"].jArr().map { val e = it.jArr(); RascalMessage(e[0].jInt(), hexBytes(e[1].jStr())) }
        val ok = got == exp && hexString(Session.hash(values)) == c["hash"].jStr()
        if (ok) pass++ else if (shown < 3) {
            shown++
            println("MISMATCH dirty=${c["dirty"]} force=${c["force"]} got ${got.size} msgs, expected ${exp.size}")
            val i = got.zip(exp).indexOfFirst { (g, e) -> g != e }
            if (i >= 0) println("  #$i got ${got[i].cmd.toString(16)} ${hexString(got[i].payload)}\n  #$i exp ${exp[i].cmd.toString(16)} ${hexString(exp[i].payload)}")
        }
    }
    println("TOTAL $pass / ${cases.size}")
    return pass == cases.size
}
