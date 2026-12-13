package io.github.openagcontroller.agcheck

import io.github.openagcontroller.core.*

fun checkWire(path: String): Boolean {
    val cases = loadJSON(path).jArr().map { it.jObj() }
    var pass = 0; var shown = 0
    for (c in cases) {
        var ok: Boolean
        when (c["k"] as String) {
            "frame" -> {
                val data = hexBytes(c["data"] as String)
                val cmd = c["cmd"].jInt()
                val f = Wire.encodeFrame(cmd = cmd, seq = Wire.seq14(c["seq"].jInt()), data = data, dev = c["dev"].jInt())
                ok = f?.let(::hexString) == (c["frame"] as? String) && hexString(Wire.pack7(data)) == c["pack"] as String
                if (ok && f != null) {
                    val fr = (c["mut"] as? String)?.let(::hexBytes) ?: f
                    val a = Wire.accept(fr)
                    val e = c["accept"] as? Map<*, *>
                    if (e != null) {
                        ok = a != null && a.cmd == e["cmd"].jInt() && a.seq == e["seq"].jInt() && a.len == e["len"].jInt() &&
                            hexString(a.payload) == e["payload"] as String
                        if (ok) { val p = Wire.StreamParser(); val r = p.feed(byteArrayOf(0xFE.toByte()) + fr); ok = r.size == 1 && r[0] == a }
                    } else ok = a == null
                }
            }
            "unpack" -> ok = hexString(Wire.unpack7(hexBytes(c["data"] as String))) == c["out"] as String
            "meter" -> ok = Wire.meterLevel(c["raw"].jInt()) == c["level"].jInt()
            "md3" -> ok = hexString(Session.calculateMD3(hexBytes(c["data"] as String))) == c["hash"] as String
            "hash" -> ok = hexString(Session.hash(c["values"].jInts())) == c["hash"] as String
            "ver" -> ok = Wire.versionString(c["b"].jInts().map { it.toByte() }.toByteArray()) == c["s"] as String
            "sw" -> {
                val m = Wire.switchBits(c["b"].jInt()); val e = c["m"].jObj()
                ok = m.size == e.size && m.all { (k, v) -> e[k.toString()]?.jInt() == v }
            }
            "st" -> {
                val s = Wire.parseStReport(hexBytes(c["p"] as String))
                ok = s.n == c["n"].jInt() && s.meters.toList() == c["meters"].jInts().toList() &&
                    s.switches == c["switches"].jInt() && s.footsw == c["footsw"].jInt()
            }
            else -> ok = false
        }
        if (ok) pass++ else if (shown < 5) { shown++; println("MISMATCH $c") }
    }
    println("TOTAL $pass / ${cases.size}")
    return pass == cases.size
}
