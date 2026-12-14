package io.github.openagcontroller.android

import android.app.Application
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import io.github.openagcontroller.core.Engine
import io.github.openagcontroller.core.ParamDB
import io.github.openagcontroller.core.Params
import io.github.openagcontroller.core.Scenes
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import java.io.File
import kotlin.math.exp
import kotlin.math.min

/** Parameter ids (channel 2 = channel 1 + 27). Same as PID in the macOS app. */
object PID {
    const val chOffset = 27
    const val fxSend = 1; const val pan = 2; const val hpfOn = 3; const val hpfFreq = 4; const val compOn = 5
    const val compThr = 6; const val compRatio = 7; const val compGain = 8; const val compAttack = 9
    const val compRelease = 10; const val eqOn = 11; const val eqBand = 12
    const val revTime = 55; const val revDiffusion = 56; const val revHPF = 57; const val revLPF = 58
    const val revDelay = 59; const val revDensity = 60; const val revER = 61; const val revInitialDelay = 62
    const val revHighDamp = 63; const val revFB = 64
    const val ampOn = 66; const val ampHigh = 67; const val ampGain = 68; const val ampMaster = 69
    const val ampTreble = 70; const val ampMiddle = 71; const val ampBass = 72; const val ampPresence = 73
    const val ampOutput = 74
    const val compEQOn = 75; const val effect1On = 76; const val effect2On = 77; const val revLevel = 80
}

/** The user's current scene on disk, and the bundled factory presets. Port of Storage.swift. */
class Storage(dir: File) {
    data class Preset(val name: String, val values: Map<Int, Int>)

    private val sceneFile = File(dir, "scene_user_00.csv")

    /** Current scene: this app's own file, else the factory scene. */
    fun loadUserScene(): Map<Int, Int> {
        runCatching { Scenes.loadScene(0, sceneFile.readText()) }.getOrNull()?.let { return it.valuesByID }
        return Scenes.factoryPresets(0).firstOrNull()?.scene?.valuesByID ?: emptyMap()
    }

    fun saveUserScene(values: IntArray) {
        val sc = Scenes.Scene(0) ?: return
        sc.name = "User Scene"
        sc.params = buildMap {
            putAll(sc.params)
            for (key in sc.keys) Params.idByKey[key]?.let { put(key, values[it].toLong()) }
        }
        val tmp = File(sceneFile.parentFile, sceneFile.name + ".tmp")
        tmp.writeText(Scenes.saveScene(sc))
        tmp.renameTo(sceneFile)
    }

    companion object {
        private fun presets(type: Int) = Scenes.factoryPresets(type).map {
            Preset(it.scene.name.replace("/", " / "), it.scene.valuesByID)
        }
        val ch1Presets by lazy { presets(4) }
        val ch2Presets by lazy { presets(8) }
        val reverbPresets by lazy { presets(11) }
    }
}

/** UI state over the engine. Port of AppModel.swift. */
class AppModel(app: Application) : AndroidViewModel(app) {
    private val transport = AndroidMidiTransport(app)
    val engine = Engine(transport)
    private val storage = Storage(app.filesDir)

    var values by mutableStateOf(IntArray(ParamDB.COUNT)); private set
    var state by mutableStateOf(Engine.State.OFFLINE); private set
    var info by mutableStateOf(Engine.DeviceInfo()); private set
    var message by mutableStateOf<String?>(null); private set
    /** Smoothed meter positions; read them while drawing (see [MeterLevels]). */
    val meters = MeterLevels(engine)
    /** "ch1" / "ch2" / "rev" -> last loaded preset name. */
    val presetNames = mutableStateMapOf<String, String>()

    private var saveJob: Job? = null

    /** False until the scene and the core's tables are loaded (off the main thread; about a second on a phone). */
    var ready by mutableStateOf(false); private set

    init {
        viewModelScope.launch(Dispatchers.Default) {
            // Build the core's lookup tables up front, so the first edit and the first sync don't stall.
            Params.writeIndex(PID.eqBand + 1, 0, IntArray(ParamDB.COUNT))
            Storage.ch1Presets; Storage.ch2Presets; Storage.reverbPresets
            engine.load(storage.loadUserScene())
            val v = engine.values
            launch(Dispatchers.Main) {
                values = v
                ready = true
                engine.onStateChange = { s ->
                    viewModelScope.launch { state = s; info = engine.info; message = engine.lastError }
                }
                engine.onParamsChanged = {
                    viewModelScope.launch { values = engine.values; scheduleSave() }
                }
                engine.start()
            }
        }
    }

    override fun onCleared() { engine.stop() }

    fun index(id: Int): Int = Params.index(id, values[id])
    fun text(id: Int): String = Params.text(id, values[id])
    fun isOn(id: Int): Boolean = values[id] != 0

    fun setIndex(id: Int, index: Int) = apply(Params.writeIndex(id, index, values))
    fun setOn(id: Int, on: Boolean) = apply(Params.write(id, if (on) 1 else 0, values))

    private fun apply(changes: Map<Int, Int>) {
        if (changes.isEmpty()) return
        val v = values.copyOf()
        for ((id, x) in changes) { v[id] = x; engine.setValue(id, x) }
        values = v
        scheduleSave()
    }

    fun loadPreset(p: Storage.Preset, slot: String) {
        engine.load(p.values)
        values = engine.values
        presetNames[slot] = p.name
        scheduleSave()
    }

    fun reconnect() = engine.reconnect()
    fun resolveMismatch(overwrite: Boolean) = engine.resolveMismatch(overwrite)

    private fun scheduleSave() {
        saveJob?.cancel()
        val snapshot = values
        saveJob = viewModelScope.launch(Dispatchers.IO) {
            delay(500)
            storage.saveUserScene(snapshot)
        }
    }

    /** The model as Yamaha's product pages write it ("AG06MK2"). The original app drops "MK2"
     *  (Session.shortModelName); here the full model name is kept so it matches the box. */
    private fun modelName(raw: String) = raw.replace("Yamaha", "").trim()

    val statusText: String
        get() = when (state) {
            Engine.State.ONLINE -> "${modelName(info.model)} connected (Firmware ${info.mainVersion})"
            Engine.State.CONNECTING -> "Connecting…"
            Engine.State.MISMATCH -> "Settings differ from the mixer"
            Engine.State.OFFLINE -> message ?: "No mixer found (Offline)"
        }

    /** Shown under the status when no mixer was found but other MIDI devices were: helps with new models/names. */
    val seenDevices: List<String> get() = transport.lastSeen
}

/**
 * Follows the mixer's meter readings (50 a second) smoothly at up to 60 fps: quick to rise, slower to fall, like a
 * hardware meter. Positions stay on the device's 0..126 scale. Read [get] inside a draw block: a new frame then
 * redraws only the meters, not the whole screen. [step] is driven once per frame from ContentView.
 * Port of MeterSmoother in the macOS app.
 */
class MeterLevels(private val engine: Engine) {
    private val shown = FloatArray(11).also { it[2] = 126f; it[3] = 126f }
    private var frame by mutableLongStateOf(0L)
    private var lastNanos = 0L

    operator fun get(i: Int): Float = if (frame >= 0) shown[i] else 0f     // reading `frame` subscribes the caller

    fun step(nanos: Long) {
        val target = engine.meterLevels
        if (lastNanos == 0L) {
            for (i in shown.indices) shown[i] = target[i].toFloat()
        } else {
            val dt = (nanos - lastNanos) / 1e9
            if (dt < MIN_INTERVAL) return
            lastNanos = nanos
            var moved = false
            for (i in shown.indices) {
                val t = target[i].toFloat()
                if (shown[i] == t) continue
                // Gain reduction (2, 3) counts down from 126: a lower value is the meter "rising".
                val rising = if (i == 2 || i == 3) t < shown[i] else t > shown[i]
                shown[i] += ((t - shown[i]) * (1 - exp(-min(dt, 0.5) / if (rising) ATTACK else RELEASE))).toFloat()
                if (kotlin.math.abs(t - shown[i]) < 0.02f) shown[i] = t      // settled: stop redrawing until it changes
                moved = true
            }
            if (!moved) return
        }
        lastNanos = nanos
        frame++
    }

    /** Forget the last frame time, so the next [step] jumps straight to the readings (after a pause). */
    fun reset() { lastNanos = 0L }

    private companion object {
        const val ATTACK = 0.010; const val RELEASE = 0.150         // time constants, seconds
        const val MIN_INTERVAL = 1.0 / 60 - 0.002                   // about 60 fps; the mixer sends 50 readings a second
    }
}
