package io.github.openagcontroller.core

import java.util.zip.Inflater

/** One Rascal request: command word and unpacked payload bytes (before 8→7-bit packing). */
data class RascalMessage(val cmd: Int, val payload: ByteArray) {
    override fun equals(other: Any?): Boolean =
        other is RascalMessage && cmd == other.cmd && payload.contentEquals(other.payload)
    override fun hashCode(): Int = cmd * 31 + payload.contentHashCode()
}

/** Rounds a Double to IEEE-754 single precision and back (the original works in float32 in many places). */
@Suppress("NOTHING_TO_INLINE")
inline fun f32(x: Double): Double = x.toFloat().toDouble()

/**
 * Parameter store shared by the sync routines: stored ints (engineering value × 1000) and dirty bit masks.
 * Mirrors `ParamDB` in reference/comp_levels.py and `ParameterDB` in reference/session.py.
 */
class ParamDB {
    companion object { const val COUNT = 82 }
    val values = IntArray(COUNT)
    val dirty = IntArray(COUNT)

    /** Sets a value; marks `mask` dirty only when the value changes. */
    fun set(pid: Int, value: Int, mask: Int = 8) {
        if (pid < 1 || pid >= COUNT) return
        if (values[pid] != value) { values[pid] = value; dirty[pid] = dirty[pid] or mask }
    }
    fun isDirty(pid: Int, mask: Int): Boolean = dirty[pid] and mask != 0
    /** Reads the value and clears the given dirty bits. */
    fun take(pid: Int, mask: Int): Int { dirty[pid] = dirty[pid] and mask.inv(); return values[pid] }
}

/** Access to the bundled tables and presets (on the classpath under agcore/, copied from the Swift package). */
object AGResources {
    fun bytes(name: String): ByteArray {
        val s = AGResources::class.java.classLoader.getResourceAsStream("agcore/$name")
            ?: error("missing resource agcore/$name")
        return s.use { it.readBytes() }
    }
    fun text(name: String): String = bytes(name).toString(Charsets.UTF_8)
    fun json(name: String): Any? = Json.parse(text(name))
    fun exists(name: String): Boolean =
        AGResources::class.java.classLoader.getResource("agcore/$name") != null

    /** Inflates a zlib stream (2-byte header, deflate, adler32). */
    fun zlib(name: String): ByteArray {
        val inf = Inflater()
        inf.setInput(bytes(name))
        val out = java.io.ByteArrayOutputStream()
        val buf = ByteArray(1 shl 16)
        while (!inf.finished()) {
            val n = inf.inflate(buf)
            if (n == 0 && (inf.needsInput() || inf.needsDictionary())) break
            out.write(buf, 0, n)
        }
        inf.end()
        return out.toByteArray()
    }
}

/**
 * Minimal JSON reader, so the core needs no library on either platform.
 * Objects → LinkedHashMap<String, Any?>, arrays → ArrayList<Any?>, numbers → Long when written without
 * fraction or exponent and in range, otherwise Double; strings, booleans and null as themselves.
 */
object Json {
    fun parse(s: String): Any? { val p = P(s); p.ws(); val v = p.value(); p.ws(); require(p.i == s.length) { "trailing JSON at ${p.i}" }; return v }

    private class P(val s: String) {
        var i = 0
        fun ws() { while (i < s.length && s[i].isWhitespace()) i++ }
        fun value(): Any? = when (val c = s[i]) {
            '{' -> obj(); '[' -> arr(); '"' -> str()
            't' -> { expect("true"); true }; 'f' -> { expect("false"); false }; 'n' -> { expect("null"); null }
            else -> if (c == '-' || c.isDigit()) num() else error("bad JSON at $i")
        }
        fun expect(w: String) { require(s.startsWith(w, i)) { "bad JSON at $i" }; i += w.length }
        fun obj(): Map<String, Any?> {
            val m = LinkedHashMap<String, Any?>(); i++; ws()
            if (s[i] == '}') { i++; return m }
            while (true) {
                ws(); val k = str(); ws(); require(s[i] == ':'); i++; ws(); m[k] = value(); ws()
                if (s[i] == ',') { i++; continue }; require(s[i] == '}'); i++; return m
            }
        }
        fun arr(): List<Any?> {
            val a = ArrayList<Any?>(); i++; ws()
            if (s[i] == ']') { i++; return a }
            while (true) {
                ws(); a.add(value()); ws()
                if (s[i] == ',') { i++; continue }; require(s[i] == ']'); i++; return a
            }
        }
        fun str(): String {
            require(s[i] == '"'); i++
            val b = StringBuilder()
            while (true) {
                val c = s[i++]
                when (c) {
                    '"' -> return b.toString()
                    '\\' -> when (val e = s[i++]) {
                        'n' -> b.append('\n'); 't' -> b.append('\t'); 'r' -> b.append('\r')
                        'b' -> b.append('\b'); 'f' -> b.append('\u000C')
                        'u' -> { b.append(s.substring(i, i + 4).toInt(16).toChar()); i += 4 }
                        else -> b.append(e)
                    }
                    else -> b.append(c)
                }
            }
        }
        fun num(): Any {
            val st = i
            if (s[i] == '-') i++
            while (i < s.length && s[i].isDigit()) i++
            var frac = false
            if (i < s.length && s[i] == '.') { frac = true; i++; while (i < s.length && s[i].isDigit()) i++ }
            if (i < s.length && (s[i] == 'e' || s[i] == 'E')) {
                frac = true; i++
                if (s[i] == '+' || s[i] == '-') i++
                while (i < s.length && s[i].isDigit()) i++
            }
            val t = s.substring(st, i)
            if (!frac) t.toLongOrNull()?.let { return it }
            return t.toDouble()
        }
    }
}

// Convenience casts for parsed JSON.
@Suppress("UNCHECKED_CAST") fun Any?.jObj(): Map<String, Any?> = this as Map<String, Any?>
@Suppress("UNCHECKED_CAST") fun Any?.jArr(): List<Any?> = this as List<Any?>
fun Any?.jInt(): Int = (this as Number).toInt()
fun Any?.jLong(): Long = (this as Number).toLong()
fun Any?.jDouble(): Double = (this as Number).toDouble()
fun Any?.jStr(): String = this as String
fun Any?.jInts(): IntArray = jArr().map { it.jInt() }.toIntArray()
fun Any?.jDoubles(): DoubleArray = jArr().map { it.jDouble() }.toDoubleArray()

fun hexBytes(s: String): ByteArray = ByteArray(s.length / 2) { s.substring(2 * it, 2 * it + 2).toInt(16).toByte() }
fun hexString(b: ByteArray): String = b.joinToString("") { "%02x".format(it.toInt() and 0xff) }
