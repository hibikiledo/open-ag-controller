package io.github.openagcontroller.android

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Slider
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.Tab
import androidx.compose.material3.TabRow
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import io.github.openagcontroller.core.Engine
import io.github.openagcontroller.core.Params
import kotlin.math.cos
import kotlin.math.log10
import kotlin.math.max
import kotlin.math.min
import kotlin.math.pow
import kotlin.math.roundToInt
import kotlin.math.sin
import kotlin.math.sqrt

private val Green = Color(0xFF3DDC84)
private val Amber = Color(0xFFFFB020)
private val CardColor = Color(0xFF1C1F25)

@Composable
fun AppTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = darkColorScheme(
            primary = Color(0xFF4C9AFF), background = Color(0xFF111316), surface = Color(0xFF111316),
            surfaceVariant = CardColor,
        ),
        content = content,
    )
}

@Composable
fun ContentView(model: AppModel) {
    Surface(Modifier.fillMaxSize(), color = MaterialTheme.colorScheme.background) {
        Column(Modifier.fillMaxSize().safeDrawingPadding()) {
            StatusBar(model)
            HorizontalDivider()
            if (!model.ready) {
                Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) { Text("Loading…", color = Color.Gray) }
                return@Column
            }
            BoxWithConstraints(Modifier.fillMaxSize()) {
                if (maxWidth >= 840.dp) {
                    // Tablet / landscape: the three columns side by side, as on the Mac.
                    Row(Modifier.fillMaxSize().padding(12.dp), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                        for (page in 0..2) {
                            Column(Modifier.weight(1f).fillMaxHeight().verticalScroll(rememberScrollState())) { Page(model, page) }
                        }
                    }
                } else {
                    var page by rememberSaveable { mutableIntStateOf(0) }
                    Column(Modifier.fillMaxSize()) {
                        TabRow(selectedTabIndex = page) {
                            listOf("CH 1", "CH 2", "Reverb").forEachIndexed { i, t ->
                                Tab(selected = page == i, onClick = { page = i }, text = { Text(t) })
                            }
                        }
                        Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(12.dp)) { Page(model, page) }
                    }
                }
            }
        }
    }
    if (model.state == Engine.State.MISMATCH) {
        AlertDialog(
            onDismissRequest = {},
            title = { Text("The mixer's settings are different") },
            text = { Text("The settings stored in the mixer don't match this app's. The app cannot read settings back from the mixer; it can only overwrite them with its own.") },
            confirmButton = { TextButton(onClick = { model.resolveMismatch(true) }) { Text("Overwrite the mixer") } },
            dismissButton = { TextButton(onClick = { model.resolveMismatch(false) }) { Text("Stay offline") } },
        )
    }
}

@Composable
private fun Page(model: AppModel, page: Int) {
    when (page) {
        0 -> ChannelColumn(model, "CH 1", 0, "ch1", Storage.ch1Presets, inMeter = 0, grMeter = 2, outMeter = 4)
        1 -> ChannelColumn(model, "CH 2", PID.chOffset, "ch2", Storage.ch2Presets, inMeter = 1, grMeter = 3, outMeter = 5)
        else -> ReverbColumn(model)
    }
}

@Composable
private fun StatusBar(model: AppModel) {
    Column(Modifier.fillMaxWidth().padding(horizontal = 14.dp, vertical = 8.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            val dot = when (model.state) {
                Engine.State.ONLINE -> Green
                Engine.State.OFFLINE -> Color.Gray
                else -> Amber
            }
            Box(Modifier.size(9.dp).clip(CircleShape).background(dot))
            Spacer(Modifier.width(8.dp))
            Text(model.statusText, style = MaterialTheme.typography.bodyMedium, modifier = Modifier.weight(1f))
            if (model.state == Engine.State.OFFLINE) OutlinedButton(onClick = { model.reconnect() }) { Text("Connect") }
        }
        val seen = model.seenDevices
        if (model.state == Engine.State.OFFLINE && seen.isNotEmpty()) {
            Text("MIDI devices seen: ${seen.joinToString("; ")}", style = MaterialTheme.typography.bodySmall,
                color = Color.Gray, modifier = Modifier.padding(top = 4.dp))
        }
    }
}

@Composable
private fun ColumnHeader(title: String, content: @Composable () -> Unit) {
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        Text(title, style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.SemiBold)
        Spacer(Modifier.width(8.dp))
        content()
    }
}

@Composable
private fun ChannelColumn(
    model: AppModel, title: String, base: Int, slot: String, presets: List<Storage.Preset>,
    inMeter: Int, grMeter: Int, outMeter: Int,
) {
    val bandNames = listOf("Low", "Low-mid", "High-mid", "High")
    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
        ColumnHeader(title) {
            PresetMenu(model, slot, presets)
            Spacer(Modifier.weight(1f))
            Row(Modifier.height(34.dp), horizontalArrangement = Arrangement.spacedBy(3.dp)) {
                LevelMeter(model.meters[inMeter]); GRMeter(model.meters[grMeter]); LevelMeter(model.meters[outMeter])
            }
        }
        if (base == 0) ParamToggle(model, "COMP/EQ (front-panel button)", PID.compEQOn)
        Card("Mix") {
            ParamSlider(model, "Pan", base + PID.pan)
            ParamSlider(model, "Reverb send", base + PID.fxSend)
            ParamToggle(model, "Reverb on", if (base == 0) PID.effect1On else PID.effect2On)
        }
        Card("High-pass filter", model, base + PID.hpfOn) {
            ParamSlider(model, "Frequency", base + PID.hpfFreq)
        }
        Card("Compressor", model, base + PID.compOn) {
            CompGraph(model, base)
            ParamSlider(model, "Threshold", base + PID.compThr)
            ParamSlider(model, "Ratio", base + PID.compRatio)
            ParamSlider(model, "Gain", base + PID.compGain)
            ParamSlider(model, "Attack", base + PID.compAttack)
            ParamSlider(model, "Release", base + PID.compRelease)
        }
        Card("Equalizer", model, base + PID.eqOn) {
            EQGraph(model, base)
            for (b in 0 until 4) {
                val i = base + PID.eqBand + 4 * b
                Row(Modifier.fillMaxWidth().padding(top = 6.dp), verticalAlignment = Alignment.CenterVertically) {
                    Text(bandNames[b], style = MaterialTheme.typography.labelLarge, modifier = Modifier.weight(1f))
                    IndexMenu(model, i)
                }
                ParamSlider(model, "Frequency", i + 1)
                ParamSlider(model, "Gain", i + 2)
                ParamSlider(model, "Q", i + 3)
            }
        }
        if (base != 0) AmpCard(model)
    }
}

@Composable
private fun AmpCard(model: AppModel) {
    Card("Amp simulator", model, PID.ampOn) {
        // As in the original: the segment labelled HIGH stores 0, LOW stores 1.
        SingleChoiceSegmentedButtonRow(Modifier.fillMaxWidth()) {
            listOf("HIGH", "LOW").forEachIndexed { i, label ->
                SegmentedButton(
                    selected = (if (model.isOn(PID.ampHigh)) 1 else 0) == i,
                    onClick = { model.setOn(PID.ampHigh, i == 1) },
                    shape = SegmentedButtonDefaults.itemShape(i, 2),
                ) { Text(label) }
            }
        }
        ParamSlider(model, "Gain", PID.ampGain)
        ParamSlider(model, "Master", PID.ampMaster)
        ParamSlider(model, "Bass", PID.ampBass)
        ParamSlider(model, "Middle", PID.ampMiddle)
        ParamSlider(model, "Treble", PID.ampTreble)
        ParamSlider(model, "Presence", PID.ampPresence)
        ParamSlider(model, "Output", PID.ampOutput)
    }
}

@Composable
private fun ReverbColumn(model: AppModel) {
    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
        ColumnHeader("Reverb") {
            PresetMenu(model, "rev", Storage.reverbPresets)
            Spacer(Modifier.weight(1f))
            Row(Modifier.height(34.dp), horizontalArrangement = Arrangement.spacedBy(3.dp)) {
                LevelMeter(model.meters[6]); LevelMeter(model.meters[7])
            }
        }
        Card("Level") { ParamSlider(model, "Level", PID.revLevel) }
        Card("Character") {
            ParamSlider(model, "Time", PID.revTime)
            ParamSlider(model, "Initial delay", PID.revInitialDelay)
            ParamSlider(model, "Rev delay", PID.revDelay)
            ParamSlider(model, "Diffusion", PID.revDiffusion)
            ParamSlider(model, "Density", PID.revDensity)
            ParamSlider(model, "E/R balance", PID.revER)
            ParamSlider(model, "High damp", PID.revHighDamp)
            ParamSlider(model, "Feedback", PID.revFB)
            ParamSlider(model, "HPF", PID.revHPF)
            ParamSlider(model, "LPF", PID.revLPF)
        }
        Card("Master output") {
            Row(Modifier.height(60.dp), horizontalArrangement = Arrangement.spacedBy(3.dp)) {
                LevelMeter(model.meters[8]); LevelMeter(model.meters[9])
            }
        }
    }
}

// MARK: controls

@Composable
private fun Card(title: String, model: AppModel? = null, toggle: Int? = null, content: @Composable () -> Unit) {
    Column(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(10.dp)).background(CardColor).padding(12.dp),
        verticalArrangement = Arrangement.spacedBy(4.dp),
    ) {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Text(title, style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.SemiBold, modifier = Modifier.weight(1f))
            if (model != null && toggle != null) Switch(checked = model.isOn(toggle), onCheckedChange = { model.setOn(toggle, it) })
        }
        content()
    }
}

/** Integer slider over a parameter's control positions, with the original's display text. */
@Composable
private fun ParamSlider(model: AppModel, title: String, id: Int) {
    val r = Params.indexRange(id)
    val hi = max(r.last, r.first + 1)
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        Text(title, style = MaterialTheme.typography.bodySmall, color = Color.Gray, modifier = Modifier.width(84.dp))
        Slider(
            value = model.index(id).toFloat(),
            onValueChange = { v -> val i = v.roundToInt(); if (i != model.index(id)) model.setIndex(id, i) },
            valueRange = r.first.toFloat()..hi.toFloat(),
            modifier = Modifier.weight(1f),
        )
        Text(model.text(id), style = MaterialTheme.typography.bodySmall, fontFamily = FontFamily.Monospace,
            modifier = Modifier.widthIn(min = 76.dp).padding(start = 8.dp))
    }
}

@Composable
private fun ParamToggle(model: AppModel, title: String, id: Int) {
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        Text(title, style = MaterialTheme.typography.bodyMedium, modifier = Modifier.weight(1f))
        Switch(checked = model.isOn(id), onCheckedChange = { model.setOn(id, it) })
    }
}

/** Drop-down over a parameter's positions (EQ band type). */
@Composable
private fun IndexMenu(model: AppModel, id: Int) {
    var open by remember { mutableStateOf(false) }
    Box {
        OutlinedButton(onClick = { open = true }) { Text(model.text(id)) }
        DropdownMenu(expanded = open, onDismissRequest = { open = false }) {
            for (t in Params.indexRange(id)) {
                DropdownMenuItem(text = { Text(Params.textIndex(id, t)) }, onClick = { open = false; model.setIndex(id, t) })
            }
        }
    }
}

@Composable
private fun PresetMenu(model: AppModel, slot: String, presets: List<Storage.Preset>) {
    var open by remember { mutableStateOf(false) }
    Box {
        OutlinedButton(onClick = { open = true }) { Text(model.presetNames[slot] ?: "Presets", maxLines = 1) }
        DropdownMenu(expanded = open, onDismissRequest = { open = false }) {
            for (p in presets) DropdownMenuItem(text = { Text(p.name) }, onClick = { open = false; model.loadPreset(p, slot) })
        }
    }
}

/** Level meter: 0...126, 1 dB per step, bar spans the original's -90 dB...+1 dB window. */
@Composable
private fun LevelMeter(value: Int) {
    val f = if (value <= 36) 0f else (value - 36) / 91f
    Canvas(Modifier.width(6.dp).fillMaxHeight().clip(RoundedCornerShape(2.dp))) {
        drawRect(Color.Black.copy(alpha = 0.35f))
        val h = size.height * f.coerceIn(0f, 1f)
        drawRect(
            Brush.verticalGradient(listOf(Color.Red, Color.Yellow, Green, Green), startY = 0f, endY = size.height),
            topLeft = Offset(0f, size.height - h), size = Size(size.width, h),
        )
    }
}

/** Gain-reduction meter: shown from the top, as in the original (window 48...108). */
@Composable
private fun GRMeter(value: Int) {
    val f = if (value <= 48 || value >= 108) 0f else 1 - (value - 48) / 60f
    Canvas(Modifier.width(6.dp).fillMaxHeight().clip(RoundedCornerShape(2.dp))) {
        drawRect(Color.Black.copy(alpha = 0.35f))
        drawRect(Amber, size = Size(size.width, size.height * f))
    }
}

// MARK: graphs (display only; the mixer's coefficients come from the core)

private data class Band(val type: Int, val f: Double, val g: Double, val q: Double)

private fun magnitudeDB(b: Band, at: Double): Double {
    val fs = 48000.0; val w0 = 2 * Math.PI * b.f / fs; val cw = cos(w0); val sw = sin(w0)
    val qq = max(b.q, 0.05)
    val a = 10.0.pow(b.g / 40); val alpha = sw / (2 * (if (b.type == 0) qq else 0.7071))
    val c: DoubleArray = when (b.type) {
        1 -> { val s = 2 * sqrt(a) * alpha
            doubleArrayOf(a * ((a + 1) - (a - 1) * cw + s), 2 * a * ((a - 1) - (a + 1) * cw), a * ((a + 1) - (a - 1) * cw - s),
                (a + 1) + (a - 1) * cw + s, -2 * ((a - 1) + (a + 1) * cw), (a + 1) + (a - 1) * cw - s) }
        2 -> { val s = 2 * sqrt(a) * alpha
            doubleArrayOf(a * ((a + 1) + (a - 1) * cw + s), -2 * a * ((a - 1) + (a + 1) * cw), a * ((a + 1) + (a - 1) * cw - s),
                (a + 1) - (a - 1) * cw + s, 2 * ((a - 1) - (a + 1) * cw), (a + 1) - (a - 1) * cw - s) }
        3 -> doubleArrayOf((1 + cw) / 2, -(1 + cw), (1 + cw) / 2, 1 + alpha, -2 * cw, 1 - alpha)
        4 -> doubleArrayOf((1 - cw) / 2, 1 - cw, (1 - cw) / 2, 1 + alpha, -2 * cw, 1 - alpha)
        else -> doubleArrayOf(1 + alpha * a, -2 * cw, 1 - alpha * a, 1 + alpha / a, -2 * cw, 1 - alpha / a)
    }
    val w = 2 * Math.PI * at / fs
    fun mag2(c0: Double, c1: Double, c2: Double): Double {
        val re = c0 + c1 * cos(w) + c2 * cos(2 * w); val im = -(c1 * sin(w) + c2 * sin(2 * w))
        return re * re + im * im
    }
    return 10 * log10(max(mag2(c[0], c[1], c[2]) / max(mag2(c[3], c[4], c[5]), 1e-30), 1e-12))
}

@Composable
private fun GraphBox(content: androidx.compose.ui.graphics.drawscope.DrawScope.() -> Unit) {
    Canvas(Modifier.fillMaxWidth().height(80.dp).clip(RoundedCornerShape(6.dp)).background(Color.Black.copy(alpha = 0.6f)), onDraw = content)
}

@Composable
private fun EQGraph(model: AppModel, base: Int) {
    val v = model.values
    val bands = buildList {
        for (b in 0 until 4) {
            val i = base + PID.eqBand + 4 * b
            add(Band(v[i] / 1000, v[i + 1] / 1000.0, v[i + 2] / 1000.0, v[i + 3] / 1000.0))
        }
        if (v[base + PID.hpfOn] != 0) add(Band(3, v[base + PID.hpfFreq] / 1000.0, 0.0, 0.7071))
    }
    val on = v[base + PID.eqOn] != 0
    GraphBox {
        val n = 120
        val path = Path()
        for (i in 0..n) {
            val f = 20 * 1000.0.pow(i.toDouble() / n)
            val db = bands.sumOf { magnitudeDB(it, f) }
            val y = size.height / 2 - (max(-20.0, min(20.0, db)) / 20 * size.height / 2).toFloat()
            val x = size.width * i / n
            if (i == 0) path.moveTo(x, y) else path.lineTo(x, y)
        }
        drawLine(Color.Gray.copy(alpha = 0.4f), Offset(0f, size.height / 2), Offset(size.width, size.height / 2), 1f)
        drawPath(path, if (on) Green else Color.Gray, style = Stroke(width = 3f))
    }
}

@Composable
private fun CompGraph(model: AppModel, base: Int) {
    val v = model.values
    val thr = v[base + PID.compThr] / 1000.0
    val ratio = max(1.0, v[base + PID.compRatio] / 1000.0)
    val gain = v[base + PID.compGain] / 1000.0
    val on = v[base + PID.compOn] != 0
    GraphBox {
        val path = Path()
        for (i in 0..60) {
            val x = -60.0 + i
            val y = min(0.0, (if (x <= thr) x else thr + (x - thr) / ratio) + gain)
            val px = size.width * i / 60; val py = (size.height * (-y / 60)).toFloat()
            if (i == 0) path.moveTo(px, py) else path.lineTo(px, py)
        }
        drawPath(path, if (on) Color.Yellow else Color.Gray, style = Stroke(width = 3f))
    }
}
