package io.github.openagcontroller.core

import java.util.concurrent.Semaphore
import java.util.concurrent.TimeUnit
import java.util.concurrent.locks.ReentrantLock
import kotlin.concurrent.withLock

/**
 * Byte pipe to the mixer. The engine talks to this, so tests can substitute a fake device.
 * On Android the implementation wraps android.media.midi; on the JVM agcheck uses a fake mixer.
 */
interface MidiTransport {
    /** Called with raw incoming bytes (any chunking: the engine reassembles SysEx frames itself). */
    var onReceive: ((ByteArray) -> Unit)?
    /** Finds the mixer's ports and connects. Returns false if no supported device is present. */
    fun open(): Boolean
    /** True while the device is still attached. */
    val isPresent: Boolean
    fun close()
    fun send(bytes: ByteArray): Boolean
}

/**
 * Connection and sync engine: the replacement for the original's SyncThread.
 * Owns the parameter store, talks to the mixer through a [MidiTransport], and runs on its own thread.
 * Port of app/Sources/AGCore/Engine.swift; keep the two in step.
 */
class Engine(private val transport: MidiTransport) {
    enum class State { OFFLINE, CONNECTING, ONLINE, MISMATCH }

    data class DeviceInfo(val model: String = "", val mainVersion: String = "", val dspVersion: String = "")

    // Timing, from the original (seconds).
    var responseTimeout = 2.0
    var housekeepingInterval = 3.0
    var notifyLostInterval = 3.6
    private val tick = 0.1

    @Volatile var onStateChange: ((State) -> Unit)? = null
    /** Parameter ids whose values were changed by the mixer (front-panel switches). */
    @Volatile var onParamsChanged: ((List<Int>) -> Unit)? = null

    private val lock = ReentrantLock()
    private val db = ParamDB()
    private var _state = State.OFFLINE
    private var _info = DeviceInfo()
    private var _lastError: String? = null
    private var meters = IntArray(11)

    private var thread: Thread? = null
    @Volatile private var stopFlag = false
    private val wake = Semaphore(0)
    private var decision: Boolean? = null           // answer to the mismatch question
    private var holdOffline = false
    private var forceNext = false

    private var seq = 0
    private val respLock = ReentrantLock()
    private val respCond = respLock.newCondition()
    private val responses = ArrayList<Wire.Received>()
    private val parser = Wire.StreamParser()
    private val parserLock = ReentrantLock()

    @Volatile private var hashPending = false
    @Volatile private var lastActivity = DISTANT_PAST
    @Volatile private var lastReport = now()
    private var notifyMask = 0
    private var firstReport = true
    private var lastSwitches = 0

    init { transport.onReceive = { received(it) } }

    // MARK: public state

    val state: State get() = lock.withLock { _state }
    val info: DeviceInfo get() = lock.withLock { _info }
    val lastError: String? get() = lock.withLock { _lastError }
    /** 11 meter values 0...126 (1 dB per step, 126 = full scale); index 2 and 3 are gain reduction. */
    val meterLevels: IntArray get() = lock.withLock { meters.copyOf() }

    fun value(id: Int): Int = lock.withLock { db.values[id] }
    val values: IntArray get() = lock.withLock { db.values.copyOf() }

    /** A change made in the UI: stored and sent to the mixer on the next tick. */
    fun setValue(id: Int, v: Int) {
        lock.withLock { db.set(id, v, mask = 8) }
        wake.release()
    }

    /** Scene or preset load: every value that differs is marked for sending. */
    fun load(newValues: Map<Int, Int>) {
        lock.withLock { for ((id, v) in newValues) db.set(id, v, mask = 1) }
        wake.release()
    }

    fun start() {
        if (thread != null) return
        stopFlag = false
        thread = Thread({ run() }, "OpenAGController.Engine").also { it.isDaemon = true; it.start() }
    }

    fun stop() { stopFlag = true; wake.release() }

    /** Answer to the "configuration is different" question: true overwrites the mixer with the app's settings. */
    fun resolveMismatch(overwrite: Boolean) {
        lock.withLock { decision = overwrite }
        wake.release()
    }

    /** Leaves the held-offline state (after declining an overwrite or a firmware mismatch) and tries again. */
    fun reconnect() {
        lock.withLock { holdOffline = false; lastActivity = DISTANT_PAST }
        wake.release()
    }

    // MARK: run loop

    private fun setState(s: State, error: String? = null) {
        val changed: Boolean
        lock.withLock {
            changed = _state != s
            _state = s
            if (error != null) _lastError = error else if (s == State.ONLINE) _lastError = null
        }
        if (changed) onStateChange?.invoke(s)
    }

    private fun run() {
        while (!stopFlag) {
            when (state) {
                State.OFFLINE, State.CONNECTING -> {
                    val (hold, force) = lock.withLock { holdOffline to forceNext }
                    if (!hold && now() - lastActivity >= housekeepingInterval) {
                        lastActivity = now()
                        connect(force)
                    }
                }
                State.MISMATCH -> {
                    val d = lock.withLock { val x = decision; decision = null; x }
                    if (d != null) {
                        if (d) connect(force = true) else {
                            lock.withLock { holdOffline = true }
                            setState(State.OFFLINE)
                        }
                    }
                }
                State.ONLINE -> {
                    if (hasDirty()) {
                        if (sync(force = false)) { hashPending = true; lastActivity = now() } else disconnect("The mixer stopped responding.")
                    } else if (now() - lastReport >= notifyLostInterval) {
                        disconnect("Lost contact with the mixer.")
                    } else if (now() - lastActivity >= housekeepingInterval) {
                        lastActivity = now()
                        if (!transport.isPresent) disconnect("The mixer was unplugged.")
                        else if (hashPending) {
                            if (writeHash()) hashPending = false else disconnect("The mixer stopped responding.")
                        }
                    }
                }
            }
            wake.tryAcquire((tick * 1000).toLong(), TimeUnit.MILLISECONDS)
        }
        transport.close()
        thread = null
    }

    private fun disconnect(reason: String) {
        transport.close()
        lock.withLock { meters = IntArray(11); meters[2] = 126; meters[3] = 126 }
        lastActivity = now()
        setState(State.OFFLINE, error = reason)
    }

    private fun connect(force: Boolean) {
        setState(State.CONNECTING)
        if (!transport.open()) { setState(State.OFFLINE); return }
        seq = 0
        respLock.withLock { responses.clear() }
        fun fail(why: String, hold: Boolean = false) {
            transport.close()
            if (hold) lock.withLock { holdOffline = true }
            lastActivity = now()
            setState(State.OFFLINE, error = why)
        }
        val m = request(Wire.reqSysInfo(Wire.sysInfoModel))
        if (m == null || m.size < 2) return fail("The mixer did not report its model.")
        val mv = request(Wire.reqSysInfo(Wire.sysInfoMainVer))
        if (mv == null || mv.size < 2) return fail("The mixer did not report its version.")
        val dv = request(Wire.reqSysInfo(Wire.sysInfoDspVer))
        if (dv == null || dv.size < 6) return fail("The mixer did not report its DSP version.")
        val inf = DeviceInfo(
            model = Wire.cString(m.copyOfRange(2, minOf(18, m.size))),
            mainVersion = Wire.cString(mv.copyOfRange(2, minOf(10, mv.size))),
            dspVersion = Wire.versionString(dv.copyOfRange(2, 6)),
        )
        lock.withLock { _info = inf }
        if (inf.dspVersion != Session.expectedDSPVersion) {
            return fail("Unsupported mixer firmware ${inf.dspVersion}; this app supports ${Session.expectedDSPVersion}.", hold = true)
        }
        if (!ack(Wire.reqLevelMeter(false))) return fail("The mixer did not respond.")
        val h = request(Wire.reqGetHash())
        if (h == null || h.size < 32) return fail("The mixer did not report its configuration.")
        if (!force && !h.copyOfRange(0, 32).contentEquals(Session.hash(values))) {
            transport.close()
            lock.withLock { decision = null }
            setState(State.MISMATCH)
            return
        }
        if (!ack(Wire.reqLevelMeter(true))) return fail("The mixer did not respond.")
        lock.withLock { forceNext = false; firstReport = true; notifyMask = 0 }
        lastReport = now()
        setState(State.ONLINE)
        if (force) {
            if (sync(force = true)) { hashPending = true; lastActivity = now() } else disconnect("The mixer stopped responding.")
        }
    }

    private fun hasDirty(): Boolean = lock.withLock { db.dirty.any { it and 9 != 0 } }

    private fun sync(force: Boolean): Boolean {
        val snapshot: IntArray
        val dirty = HashSet<Int>()
        val model: String
        lock.withLock {
            snapshot = db.values.copyOf()
            for (i in 1 until ParamDB.COUNT) if (db.dirty[i] and 9 != 0) { dirty.add(i); db.dirty[i] = db.dirty[i] and 9.inv() }
            model = _info.model
        }
        for (msg in FullSync.build(values = snapshot, dirty = dirty, force = force, model = model)) {
            if (!ack(msg)) return false
        }
        if (!force && FullSync.compEQOnID in dirty) lock.withLock { notifyMask = 5 }
        return true
    }

    private fun writeHash(): Boolean =
        ack(Wire.reqWriteHash(Session.hash(values))) && ack(Wire.reqHashCommit())

    // MARK: request / response

    private fun request(msg: RascalMessage): ByteArray? {
        val s = Wire.seq14(seq)
        seq = Wire.nextSeq(seq)
        val frame = Wire.encodeFrame(cmd = msg.cmd, seq = s, data = msg.payload) ?: return null
        respLock.withLock { responses.clear() }
        if (!transport.send(frame)) return null
        val deadline = System.nanoTime() + (responseTimeout * 1e9).toLong()
        respLock.withLock {
            while (true) {
                val i = responses.indexOfFirst { it.seq == s }
                if (i >= 0) return responses.removeAt(i).payload
                responses.clear()
                val left = deadline - System.nanoTime()
                if (left <= 0) return null
                respCond.awaitNanos(left)
            }
        }
    }

    private fun ack(msg: RascalMessage): Boolean {
        val p = request(msg) ?: return false
        return (if (p.isEmpty()) 0 else p[0].toInt() and 0xff) == 0
    }

    private fun received(bytes: ByteArray) {
        val frames = parserLock.withLock { parser.feed(bytes) }
        for (r in frames) {
            if (r.cmd == Wire.cmdStReport) status(r.payload)
            else if (r.seq <= 0x3FFF) respLock.withLock { responses.add(r); respCond.signal() }
        }
    }

    // MARK: meter and status reports

    private fun status(p: ByteArray) {
        val s = Wire.parseStReport(p)
        val changed = ArrayList<Int>()
        var needSync = false
        lock.withLock {
            lastReport = now()
            val firstGen = _info.model in Session.firstGenModelNames
            for ((i, raw) in s.meters.take(11).withIndex()) {
                var v = Wire.meterLevel(raw)
                if (i == 2) v = gainReduction(v, enables = intArrayOf(75, 5), gain = 8, ratio = 7)
                if (i == 3) v = gainReduction(v, enables = intArrayOf(32), gain = 35, ratio = 34)
                if (i == 10 && firstGen) continue
                meters[i] = v
            }
            fun set(id: Int, v: Int, tx: Boolean) {
                if (db.values[id] != v) { db.values[id] = v; if (tx) db.dirty[id] = db.dirty[id] or 1; changed.add(id) }
            }
            if (firstReport) {
                // Start from the app's own idea of the panel switches so that only real differences are adopted.
                lastSwitches = (if (db.values[76] != 0) 1 else 0) or (if (db.values[77] != 0) 2 else 0) or
                    (if (db.values[75] != 0) 4 else 0) or (if (db.values[66] != 0) 8 else 0)
                if (!firstGen) set(81, s.footsw * 1000, tx = false)
                firstReport = false
            }
            val sw = s.switches
            val diff = sw xor lastSwitches
            fun bit(b: Int): Int = ((sw shr b) and 1) * 1000
            if (diff and 1 != 0) set(76, bit(0), tx = false)
            if (diff and 2 != 0) set(77, bit(1), tx = false)
            if (diff and 8 != 0) set(66, bit(3), tx = false)
            var applied = diff and 0x0B
            if (diff and 4 != 0 && notifyMask == 0) {
                // The COMP/EQ button: the mixer flips its switch, the app must send the matching on/off records.
                for (id in intArrayOf(5, 11, 3, 75)) set(id, bit(2), tx = true)
                db.dirty[75] = db.dirty[75] and 1.inv()      // the mixer already has the switch itself
                applied = applied or 4
                needSync = true
            }
            lastSwitches = lastSwitches xor applied
            if (notifyMask > 0) notifyMask -= 1
        }
        if (needSync) { hashPending = true; wake.release() }
        if (changed.isNotEmpty()) onParamsChanged?.invoke(changed)
    }

    /** Must be called with the lock held. */
    private fun gainReduction(level: Int, enables: IntArray, gain: Int, ratio: Int): Int {
        if (enables.any { db.values[it] <= 0 }) return 126
        if (db.values[ratio] == 1100) return 0
        return maxOf(0, level - (db.values[gain] / 1000.0 + 0.5).toInt())   // Swift: .rounded(.towardZero)
    }

    private companion object {
        const val DISTANT_PAST = -1e18
        fun now(): Double = System.nanoTime() / 1e9
    }
}
