package io.github.openagcontroller.core

/** The Yamaha "Rascal" SysEx wire protocol (AG01 / AG03MK2 / AG06MK2). Port of reference/rascal_wire.py. */
object Wire {
    val modelID: ByteArray = byteArrayOf(0x3E, 0x1C, 0x78, 0x00)
    const val maxFrame = 0x200

    const val cmdRuntimeWrite: Int = 0x1000
    const val cmdHashWrite: Int = 0x1006
    const val cmdHashRead: Int = 0x2006
    const val cmdHashCommit: Int = 0x0008
    const val cmdSwitch: Int = 0x1030
    const val cmdMeter: Int = 0x1040
    const val cmdStReport: Int = 0x2041
    const val cmdFootSw: Int = 0x1050
    const val cmdSysInfo: Int = 0x2F00
    const val sysInfoModel: Int = 0x10
    const val sysInfoMainVer: Int = 0x11
    const val sysInfoDspVer: Int = 0x21

    /** cmd -> (type nibble required on receive, minimum length) */
    internal val rxTable: Map<Int, Pair<Int, Int>> = mapOf(
        0x1000 to (3 to 1), 0x2000 to (1 to 4), 0x1006 to (3 to 1), 0x2006 to (1 to 32), 0x0008 to (3 to 1),
        0x300F to (1 to 4), 0x3010 to (1 to 3), 0x1030 to (3 to 1), 0x2030 to (1 to 3), 0x1040 to (3 to 1),
        0x2041 to (1 to 25), 0x2F00 to (1 to 2), 0x2F7F to (1 to 0), 0x1050 to (3 to 1), 0x2050 to (1 to 2),
    )
    val ackCmds: Set<Int> = setOf(0x0008, 0x1000, 0x1006, 0x1030, 0x1040, 0x1050)

    // MARK: packing

    fun pack7(data: ByteArray): ByteArray {
        val out = java.io.ByteArrayOutputStream(data.size * 8 / 7 + 1)
        var acc = 0L; var nb = 0
        for (b in data) {
            acc = acc or ((b.toLong() and 0xFF) shl nb); nb += 8
            while (nb >= 7) { out.write((acc and 0x7F).toInt()); acc = acc ushr 7; nb -= 7 }
        }
        if (nb > 0) out.write((acc and 0x7F).toInt())
        return out.toByteArray()
    }

    fun unpack7(data: ByteArray): ByteArray {
        val out = java.io.ByteArrayOutputStream(data.size)
        var acc = 0L; var nb = 0
        for (b in data) {
            acc = acc or ((b.toLong() and 0x7F) shl nb)
            val old = nb
            nb += 7
            if (old > 0) { out.write((acc and 0xFF).toInt()); acc = acc ushr 8; nb -= 8 }
        }
        return out.toByteArray()
    }

    /** 13-bit counter -> the 16-bit value placed little-endian in the frame. */
    fun seq14(n: Int): Int = ((n and 0x7F) or ((n and 0x1F80) shl 1)) and 0xFFFF
    fun nextSeq(n: Int): Int = (n + 1) and 0x1FFF

    // MARK: frames

    /** Returns the SysEx frame, or null if it would exceed 512 bytes. `seq` is the raw 16-bit field (see seq14). */
    fun encodeFrame(cmd: Int, seq: Int, data: ByteArray = ByteArray(0), dev: Int = 0): ByteArray? {
        val typ = if (cmd and 0x1000 != 0) 1 else 3
        val body = pack7(data)
        if (12 + body.size > maxFrame) return null
        val head = byteArrayOf(0xF0.toByte(), 0x43, ((typ shl 4) or (dev and 0x0F)).toByte())
        val mid = byteArrayOf((seq and 0xFF).toByte(), ((seq shr 8) and 0xFF).toByte(), (cmd and 0xFF).toByte(), ((cmd shr 8) and 0xFF).toByte())
        return head + modelID + mid + body + byteArrayOf(0xF7.toByte())
    }

    data class Frame(val type: Int, val dev: Int, val seq: Int, val cmdRaw: Int, val payload: ByteArray) {
        override fun equals(other: Any?): Boolean = other is Frame && type == other.type && dev == other.dev &&
            seq == other.seq && cmdRaw == other.cmdRaw && payload.contentEquals(other.payload)
        override fun hashCode(): Int = ((type * 31 + dev) * 31 + seq) * 31 + cmdRaw * 7 + payload.contentHashCode()
    }

    fun decodeFrame(f: ByteArray): Frame? {
        if (!(f.size >= 12 && f[0] == 0xF0.toByte() && f[1] == 0x43.toByte() && f[f.size - 1] == 0xF7.toByte())) return null
        val b2 = f[2].toInt() and 0xFF
        val typ = b2 shr 4; val dev = b2 and 0x0F
        if (typ !in 1..3 || !f.copyOfRange(3, 7).contentEquals(modelID)) return null
        fun u(i: Int) = f[i].toInt() and 0xFF
        return Frame(type = typ, dev = dev, seq = u(7) or (u(8) shl 8),
            cmdRaw = u(9) or (u(10) shl 8), payload = unpack7(f.copyOfRange(11, f.size - 1)))
    }

    data class Received(val cmd: Int, val seq: Int, val len: Int, val payload: ByteArray) {
        override fun equals(other: Any?): Boolean = other is Received && cmd == other.cmd && seq == other.seq &&
            len == other.len && payload.contentEquals(other.payload)
        override fun hashCode(): Int = ((cmd * 31 + seq) * 31 + len) * 31 + payload.contentHashCode()
    }

    /** Mimics the app's receive filter; null = dropped. */
    fun accept(frame: ByteArray): Received? {
        val f = decodeFrame(frame) ?: return null
        val key = f.cmdRaw and 0xBFFF
        val (typ, minLen) = rxTable[key] ?: return null
        val n = 4 + f.payload.size
        if (f.type != typ || minLen + 2 > n) return null
        return Received(cmd = f.cmdRaw and 0x3FFF, seq = f.seq, len = n, payload = f.payload)
    }

    /** Byte-stream reassembly for plain frames. (A class here; Swift's is a struct with a mutating feed.) */
    class StreamParser {
        internal var buf: java.io.ByteArrayOutputStream? = null
        fun feed(data: ByteArray): List<Received> {
            val out = ArrayList<Received>()
            for (bb in data) {
                val b = bb.toInt() and 0xFF
                if (b == 0xF0 || b == 0xF7) {
                    val cur = buf
                    if (cur != null) { cur.write(0xF7); accept(cur.toByteArray())?.let { out.add(it) } }
                    buf = if (b == 0xF0) java.io.ByteArrayOutputStream().also { it.write(0xF0) } else null
                } else if (b >= 0xF8) {
                    continue                      // real-time bytes (Active Sense) may interleave
                } else {
                    buf?.write(b)
                }
            }
            return out
        }
    }

    // MARK: requests

    fun reqSysInfo(sub: Int): RascalMessage =
        RascalMessage(cmd = cmdSysInfo, payload = byteArrayOf(sub.toByte(), (sub shr 8).toByte(), (sub shr 16).toByte(), (sub ushr 24).toByte()))
    fun reqGetHash(): RascalMessage = RascalMessage(cmd = cmdHashRead, payload = ByteArray(0))
    fun reqHashCommit(): RascalMessage = RascalMessage(cmd = cmdHashCommit, payload = ByteArray(0))
    fun reqWriteHash(h: ByteArray): RascalMessage = RascalMessage(cmd = cmdHashWrite, payload = h)
    fun reqLevelMeter(on: Boolean): RascalMessage = RascalMessage(cmd = cmdMeter, payload = byteArrayOf(if (on) 1 else 0))
    fun reqSwitch(index: Int, on: Boolean): RascalMessage =
        RascalMessage(cmd = cmdSwitch, payload = byteArrayOf(index.toByte(), if (on) 1 else 0))

    // MARK: responses

    data class StReport(val n: Int, val meters: IntArray, val switches: Int, val footsw: Int) {
        override fun equals(other: Any?): Boolean = other is StReport && n == other.n && meters.contentEquals(other.meters) &&
            switches == other.switches && footsw == other.footsw
        override fun hashCode(): Int = ((n * 31 + meters.contentHashCode()) * 31 + switches) * 31 + footsw
    }

    fun parseStReport(p: ByteArray): StReport {
        fun g(i: Int): Int = if (i < p.size) p[i].toInt() and 0xFF else 0
        val n = g(0)
        val meters = IntArray(n) { g(2 + 2 * it) or (g(3 + 2 * it) shl 8) }
        val base = if (n == 11) 25 else 23
        return StReport(n = n, meters = meters, switches = g(base), footsw = g(base + 2))
    }

    /** u16 meter word -> 0..126. */
    fun meterLevel(raw: Int): Int {
        if (raw == 0) return 0
        if (raw and 0x8000 != 0) return 126
        val db = 20.0 * StrictMath.log10(raw.toDouble() / 32767.0)
        if (db <= -126.0) return 0
        val t = (-0.5 - db).toLong().toInt() and 0xFF   // rounded(.towardZero)
        return if (t <= 126) 126 - t else 126
    }

    /** Front-panel switch byte -> [parameter id: stored value (0 or 1000)]; bit 2 fans out to several ids. */
    fun switchBits(sw: Int): Map<Int, Int> {
        fun v(bit: Int): Int = 1000 * ((sw shr bit) and 1)
        return mapOf(0x4C to v(0), 0x4D to v(1), 0x05 to v(2), 0x0B to v(2), 0x03 to v(2), 0x4B to v(2), 0x42 to v(3))
    }

    /** Bytes up to the first NUL, decoded as ASCII (non-ASCII bytes become U+FFFD, as Swift's String(decoding:as:)). */
    fun cString(bytes: ByteArray): String {
        val sb = StringBuilder()
        for (b in bytes) {
            if (b.toInt() == 0) break
            sb.append(if (b >= 0) b.toInt().toChar() else '�')
        }
        return sb.toString()
    }

    /** 4 raw bytes -> "V1.00"-style string. */
    fun versionString(b: ByteArray): String {
        if (b.size < 4) return ""
        fun x(i: Int) = Integer.toHexString(b[i].toInt() and 0xFF).uppercase()
        return if (b[0].toInt() != 0) "V${x(0)}${x(1)}.${x(2)}${x(3)}" else "V${x(1)}.${x(2)}${x(3)}"
    }
}

/** Scene hash and device matching rules. Port of the pure parts of reference/session.py. */
object Session {
    const val expectedDSPVersion = "V1.00"
    val portCandidates = listOf("Yamaha AG01", "Yamaha AG03MK2", "Yamaha AG06MK2", "AG06/AG03")
    val firstGenModelNames: Set<String> = setOf("AG03", "AG06")

    /** 32-byte rotating byte-sum the device stores ("calculateMD3"; not MD5). */
    fun calculateMD3(data: ByteArray): ByteArray {
        val out = ByteArray(32)
        var k = 0
        for (b in data) {
            val r = k and 7
            val x = (b.toInt() and 0xFF) xor 0xA5
            val rot = ((x shl r) or (x ushr (8 - r))) and 0xFF
            val j = (k ushr 3) and 0x1F
            out[j] = (out[j] + rot).toByte()
            k += 13     // wraps like UInt32 &+ (only the low bits are used)
        }
        return out
    }

    /** Hash of parameters 0..74 as int32 little-endian (300 bytes). */
    fun hash(values: IntArray): ByteArray {
        val bytes = ByteArray(300)
        for (i in 0 until 75) {
            val v = if (i < values.size) values[i] else 0
            bytes[4 * i] = v.toByte(); bytes[4 * i + 1] = (v shr 8).toByte()
            bytes[4 * i + 2] = (v shr 16).toByte(); bytes[4 * i + 3] = (v ushr 24).toByte()
        }
        return calculateMD3(bytes)
    }

    data class DeviceMatch(val inIndex: Int, val outIndex: Int, val candidate: String)

    /** Finds the (input index, output index) of the first candidate present in both port lists. */
    fun searchDevice(outNames: List<String>, inNames: List<String>): DeviceMatch? {
        fun match(names: List<String>, wanted: String): Int? =
            names.indexOfFirst { it == wanted || it.contains(wanted) }.takeIf { it >= 0 }
        for (cand in portCandidates) {
            val o = match(outNames, cand) ?: continue
            val i = match(inNames, cand) ?: continue
            return DeviceMatch(i, o, cand)
        }
        return null
    }

    fun shortModelName(name: String): String {
        // trimmingCharacters(in: .whitespaces) = Unicode Zs plus TAB (not newlines).
        fun ws(c: Char) = c == '\t' || Character.getType(c) == Character.SPACE_SEPARATOR.toInt()
        return name.replace("Yamaha", "").replace("MK2", "").trim(::ws)
    }
}
