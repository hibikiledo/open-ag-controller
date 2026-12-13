package io.github.openagcontroller.android

import android.content.Context
import android.media.midi.MidiDevice
import android.media.midi.MidiDeviceInfo
import android.media.midi.MidiInputPort
import android.media.midi.MidiManager
import android.media.midi.MidiOutputPort
import android.media.midi.MidiReceiver
import android.os.Handler
import android.os.HandlerThread
import io.github.openagcontroller.core.MidiTransport
import io.github.openagcontroller.core.Session
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit

/**
 * [MidiTransport] over android.media.midi. The AG mixers are class-compliant USB MIDI devices, so Android's MIDI
 * service exposes them without a driver or a USB permission prompt.
 *
 * Naming: in android.media.midi a device's *input* port is the one we write to, its *output* port the one we read.
 * Matching: CoreMIDI shows ports as "Yamaha AG06MK2"; Android reports manufacturer and product separately
 * (e.g. "Yamaha Corporation" / "AG06MK2"), so the model part of each of [Session.portCandidates] is looked for in
 * the device's name, product and manufacturer, in the same order as on macOS (MK2 models before the first generation).
 */
class AndroidMidiTransport(context: Context) : MidiTransport {
    private val manager = context.getSystemService(Context.MIDI_SERVICE) as MidiManager
    private val thread = HandlerThread("OpenAGController.MIDI").also { it.start() }
    private val handler = Handler(thread.looper)

    @Volatile override var onReceive: ((ByteArray) -> Unit)? = null

    private var device: MidiDevice? = null
    private var input: MidiInputPort? = null
    private var output: MidiOutputPort? = null
    @Volatile private var deviceId = -1

    /** What the last search saw, for the "no mixer found" message: one line per MIDI device. */
    @Volatile var lastSeen: List<String> = emptyList(); private set
    /** The matched device's description, while connected. */
    @Volatile var connectedName: String = ""; private set

    private val receiver = object : MidiReceiver() {
        override fun onSend(msg: ByteArray, offset: Int, count: Int, timestamp: Long) {
            onReceive?.invoke(msg.copyOfRange(offset, offset + count))
        }
    }

    @Suppress("DEPRECATION")      // getDevices() is fine for USB byte-stream devices on every API level we support
    private fun devices(): Array<MidiDeviceInfo> = manager.devices

    private fun describe(info: MidiDeviceInfo): String {
        val p = info.properties
        return listOfNotNull(
            p.getString(MidiDeviceInfo.PROPERTY_MANUFACTURER),
            p.getString(MidiDeviceInfo.PROPERTY_PRODUCT),
            p.getString(MidiDeviceInfo.PROPERTY_NAME),
        ).distinct().joinToString(" · ")
    }

    /** The first device (in candidate order) whose description contains a candidate's model name. */
    private fun find(all: Array<MidiDeviceInfo>): MidiDeviceInfo? {
        val usable = all.filter { it.inputPortCount > 0 && it.outputPortCount > 0 }
        for (cand in Session.portCandidates) {
            val models = cand.removePrefix("Yamaha ").split('/').map { it.trim() }
            for (info in usable) {
                val d = describe(info).uppercase()
                if (models.any { m -> Regex("""\b${Regex.escape(m.uppercase())}\b""").containsMatchIn(d) }) return info
            }
        }
        return null
    }

    override fun open(): Boolean {
        close()
        val all = devices()
        lastSeen = all.map { describe(it) }
        val info = find(all) ?: return false
        val latch = CountDownLatch(1)
        var opened: MidiDevice? = null
        manager.openDevice(info, { d -> opened = d; latch.countDown() }, handler)
        if (!latch.await(3, TimeUnit.SECONDS) || opened == null) return false
        val dev = opened!!
        val inPort = dev.openInputPort(0)
        val outPort = dev.openOutputPort(0)
        if (inPort == null || outPort == null) {
            inPort?.close(); outPort?.close(); dev.close()
            return false
        }
        outPort.connect(receiver)
        synchronized(this) { device = dev; input = inPort; output = outPort; deviceId = info.id }
        connectedName = describe(info)
        return true
    }

    override val isPresent: Boolean
        get() = deviceId >= 0 && devices().any { it.id == deviceId }

    override fun close() {
        synchronized(this) {
            output?.let { runCatching { it.disconnect(receiver) }; runCatching { it.close() } }
            input?.let { runCatching { it.close() } }
            device?.let { runCatching { it.close() } }
            output = null; input = null; device = null; deviceId = -1
        }
        connectedName = ""
    }

    override fun send(bytes: ByteArray): Boolean {
        val port = synchronized(this) { input } ?: return false
        return runCatching { port.send(bytes, 0, bytes.size); true }.getOrDefault(false)
    }
}
