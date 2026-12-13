package io.github.openagcontroller.agcheck

import io.github.openagcontroller.core.*
import java.util.concurrent.Executors
import java.util.concurrent.ScheduledFuture
import java.util.concurrent.TimeUnit

/** A mixer stand-in: answers the handshake, acknowledges writes, streams status reports, records what it was sent. */
class FakeDevice(val sysinfo: Map<Int, ByteArray>, val hash: ByteArray, val report: ByteArray) : MidiTransport {
    override var onReceive: ((ByteArray) -> Unit)? = null
    private val sent = ArrayList<ByteArray>()
    @Volatile var isOpen = false
    private val q = Executors.newSingleThreadScheduledExecutor { r -> Thread(r, "fake").also { it.isDaemon = true } }
    private var timer: ScheduledFuture<*>? = null
    override val isPresent: Boolean get() = isOpen
    override fun open(): Boolean { isOpen = true; return true }
    override fun close() { isOpen = false; timer?.cancel(false); timer = null }

    private fun frame(type: Int, seq: Int, cmd: Int, p: ByteArray): ByteArray =
        byteArrayOf(0xF0.toByte(), 0x43, (type shl 4).toByte()) + Wire.modelID +
            byteArrayOf((seq and 0xFF).toByte(), (seq shr 8).toByte(), (cmd and 0xFF).toByte(), (cmd shr 8).toByte()) +
            Wire.pack7(p) + byteArrayOf(0xF7.toByte())

    override fun send(bytes: ByteArray): Boolean {
        if (!isOpen) return false
        val f = Wire.decodeFrame(bytes) ?: return false
        synchronized(sent) { sent.add(bytes) }
        val reply = when (f.cmdRaw) {
            0x2F00 -> frame(1, f.seq, 0x6F00, sysinfo[f.payload[0].toInt() and 0xff] ?: ByteArray(0))
            0x2006 -> frame(1, f.seq, 0x6006, hash)
            else -> frame(3, f.seq, f.cmdRaw or 0x4000, byteArrayOf(0))
        }
        if (f.cmdRaw == 0x1040) {
            timer?.cancel(false); timer = null
            if (f.payload.isNotEmpty() && f.payload[0].toInt() == 1) {
                timer = q.scheduleAtFixedRate({ if (isOpen) onReceive?.invoke(byteArrayOf(0xFE.toByte()) + report) }, 20, 20, TimeUnit.MILLISECONDS)
            }
        }
        q.execute { onReceive?.invoke(reply) }
        return true
    }
    val log: List<ByteArray> get() = synchronized(sent) { sent.toList() }
}

/** `agcheck engine`: runs the engine against a fake mixer and compares every frame it sends with the real capture. */
fun checkSession(path: String): Boolean {
    val v = loadJSON(path).jObj()
    val sysinfo = v["sysinfo"].jObj().entries.associate { it.key.toInt() to hexBytes(it.value.jStr()) }
    val report = hexBytes(v["report"].jStr())
    var pass = 0
    val scenarios = v["scenarios"].jArr()
    for (scAny in scenarios) {
        val sc = scAny.jObj()
        val dev = FakeDevice(sysinfo, hexBytes(sc["deviceHash"].jStr()), report)
        val eng = Engine(dev)
        val load = HashMap<Int, Int>()
        sc["values"].jInts().forEachIndexed { i, x -> if (i > 0) load[i] = x }
        eng.load(load)
        eng.start()
        val expect = sc["expect"].jArr().map { hexBytes(it.jStr()) }
        val overwrite = sc["overwrite"] as Boolean
        var answered = false
        var skip = 0
        val deadline = System.nanoTime() + 12_000_000_000L
        while (System.nanoTime() < deadline) {
            Thread.sleep(50)
            if (overwrite && !answered && eng.state == Engine.State.MISMATCH) { skip = dev.log.size; answered = true; eng.resolveMismatch(true) }
            val last = dev.log.lastOrNull()
            if (last != null && Wire.decodeFrame(last)?.cmdRaw == 0x0008) break
        }
        eng.stop()
        val got = dev.log.drop(skip)
        val ok = got.size == expect.size && got.zip(expect).all { (g, e) -> g.contentEquals(e) } &&
            eng.state == Engine.State.ONLINE && eng.info.model == "Yamaha AG06MK2"
        println("${if (ok) "ok  " else "FAIL"} ${sc["name"]}: sent ${got.size} frames, capture has ${expect.size}, state ${eng.state}, model '${eng.info.model}' dsp ${eng.info.dspVersion}")
        if (!ok) {
            val i = got.zip(expect).indexOfFirst { (g, e) -> !g.contentEquals(e) }
            if (i >= 0) println("  first difference at frame $i:\n   got ${hexString(got[i])}\n   exp ${hexString(expect[i])}")
        }
        if (ok) pass++
    }
    println("TOTAL $pass / ${scenarios.size}")
    return pass == scenarios.size
}
