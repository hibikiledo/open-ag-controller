import SwiftUI
import AGCore

@main
struct OpenAGControllerApp: App {
    @NSApplicationDelegateAdaptor(AppDelegate.self) private var appDelegate
    @StateObject private var model = AppModel()
    var body: some Scene {
        WindowGroup("OpenAGController") {
            ContentView().environmentObject(model).frame(minWidth: 1040, minHeight: 640)
        }
    }
}

/// A single-window app: closing the window quits it.
final class AppDelegate: NSObject, NSApplicationDelegate {
    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }
}

struct ContentView: View {
    @EnvironmentObject var model: AppModel
    var body: some View {
        VStack(spacing: 0) {
            HStack(spacing: 8) {
                Circle().fill(model.state == .online ? Color.green : (model.state == .offline ? Color.gray : Color.orange)).frame(width: 9, height: 9)
                Text(model.statusText).font(.callout)
                if model.state == .offline { Button("Connect") { model.engine.reconnect() }.controlSize(.small) }
                Spacer()
                // Labels on the left, meter and its scale flush right; "dBFS" sits under the label, level with the scale.
                Grid(alignment: .trailing, horizontalSpacing: 8, verticalSpacing: 2) {
                    GridRow {
                        Text("Master output").font(.caption).foregroundStyle(.secondary)
                        LiveMeters { m in VStack(spacing: 2) { HLevelMeter(value: m[8]); HLevelMeter(value: m[9]) } }
                            .frame(width: 220)
                    }
                    GridRow {
                        Text("dBFS").font(.system(size: 8)).foregroundStyle(.secondary)
                        MeterScale().frame(width: 220)
                    }
                }
            }
            .padding(.horizontal, 14).padding(.vertical, 8)
            Divider()
            ScrollView {
                HStack(alignment: .top, spacing: 12) {
                    ChannelColumn(title: "CH 1", base: 0, slot: "ch1", presets: Storage.ch1Presets, inMeter: 0, grMeter: 2, outMeter: 4)
                    ChannelColumn(title: "CH 2", base: PID.chOffset, slot: "ch2", presets: Storage.ch2Presets, inMeter: 1, grMeter: 3, outMeter: 5)
                    ReverbColumn()
                }
                .padding(12)
            }
        }
        .alert("The mixer's settings are different", isPresented: Binding(get: { model.state == .mismatch }, set: { _ in })) {
            Button("Overwrite the mixer") { model.engine.resolveMismatch(overwrite: true) }
            Button("Stay offline", role: .cancel) { model.engine.resolveMismatch(overwrite: false) }
        } message: {
            Text("The settings stored in the mixer don't match this app's. The app cannot read settings back from the mixer; it can only overwrite them with its own.")
        }
    }
}

struct ChannelColumn: View {
    @EnvironmentObject var model: AppModel
    let title: String, base: Int, slot: String
    let presets: [Storage.Preset]
    let inMeter: Int, grMeter: Int, outMeter: Int
    private let bandNames = ["Low", "Low-mid", "High-mid", "High"]

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack {
                Text(title).font(.title3.weight(.semibold))
                PresetMenu(slot: slot, presets: presets)
                Spacer()
                LiveMeters { m in
                    HStack(spacing: 3) { LevelMeter(value: m[inMeter]); GRMeter(value: m[grMeter]); LevelMeter(value: m[outMeter]) }
                }.frame(height: 34)
            }
            if base == 0 {
                ParamToggle(title: "COMP/EQ (front-panel button)", id: PID.compEQOn)
            }
            Card(title: "Mix") {
                ParamSlider(title: "Pan", id: base + PID.pan)
                ParamSlider(title: "Reverb send", id: base + PID.fxSend)
                ParamToggle(title: "Reverb on", id: base == 0 ? PID.effect1On : PID.effect2On)
            }
            Card(title: "High-pass filter", toggle: base + PID.hpfOn) {
                ParamSlider(title: "Frequency", id: base + PID.hpfFreq)
            }
            Card(title: "Compressor", toggle: base + PID.compOn) {
                CompGraph(base: base, inMeter: inMeter)
                ParamSlider(title: "Threshold", id: base + PID.compThr)
                ParamSlider(title: "Ratio", id: base + PID.compRatio)
                ParamSlider(title: "Gain", id: base + PID.compGain)
                ParamSlider(title: "Attack", id: base + PID.compAttack)
                ParamSlider(title: "Release", id: base + PID.compRelease)
            }
            Card(title: "Equalizer", toggle: base + PID.eqOn) {
                EQGraph(base: base)
                ForEach(0..<4, id: \.self) { b in
                    let i = base + PID.eqBand + 4 * b
                    HStack {
                        Circle().fill(EQGraph.bandColors[b]).frame(width: 7, height: 7)
                        Text("\(bandNames[b]) (\(EQGraph.bandShortNames[b]))").font(.caption.weight(.medium))
                        Spacer()
                        Picker("", selection: Binding(get: { model.index(i) }, set: { model.setIndex(i, $0) })) {
                            ForEach(Array(Params.indexRange(i)), id: \.self) { t in Text(Params.text(i, index: t)).tag(t) }
                        }.labelsHidden().controlSize(.small).frame(width: 130)
                    }
                    ParamSlider(title: "Frequency", id: i + 1)
                    ParamSlider(title: "Gain", id: i + 2)
                    ParamSlider(title: "Q", id: i + 3)
                }
            }
            if base != 0 { AmpCard() }
        }
        .frame(maxWidth: .infinity)
    }
}

struct AmpCard: View {
    @EnvironmentObject var model: AppModel
    var body: some View {
        Card(title: "Amp simulator", toggle: PID.ampOn) {
            // As in the original: the segment labelled HIGH stores 0, LOW stores 1.
            Picker("Input", selection: Binding(get: { model.isOn(PID.ampHigh) ? 1 : 0 }, set: { model.setOn(PID.ampHigh, $0 == 1) })) {
                Text("HIGH").tag(0); Text("LOW").tag(1)
            }.pickerStyle(.segmented).controlSize(.small)
            ParamSlider(title: "Gain", id: PID.ampGain)
            ParamSlider(title: "Master", id: PID.ampMaster)
            ParamSlider(title: "Bass", id: PID.ampBass)
            ParamSlider(title: "Middle", id: PID.ampMiddle)
            ParamSlider(title: "Treble", id: PID.ampTreble)
            ParamSlider(title: "Presence", id: PID.ampPresence)
            ParamSlider(title: "Output", id: PID.ampOutput)
        }
    }
}

struct ReverbColumn: View {
    @EnvironmentObject var model: AppModel
    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack {
                Text("Reverb").font(.title3.weight(.semibold))
                PresetMenu(slot: "rev", presets: Storage.reverbPresets)
                Spacer()
                LiveMeters { m in HStack(spacing: 3) { LevelMeter(value: m[6]); LevelMeter(value: m[7]) } }.frame(height: 34)
            }
            Card(title: "Level") {
                ParamSlider(title: "Level", id: PID.revLevel)
            }
            Card(title: "Character") {
                ParamSlider(title: "Time", id: PID.revTime)
                ParamSlider(title: "Initial delay", id: PID.revInitialDelay)
                ParamSlider(title: "Rev delay", id: PID.revDelay)
                ParamSlider(title: "Diffusion", id: PID.revDiffusion)
                ParamSlider(title: "Density", id: PID.revDensity)
                ParamSlider(title: "E/R balance", id: PID.revER)
                ParamSlider(title: "High damp", id: PID.revHighDamp)
                ParamSlider(title: "Feedback", id: PID.revFB)
                ParamSlider(title: "HPF", id: PID.revHPF)
                ParamSlider(title: "LPF", id: PID.revLPF)
            }
        }
        .frame(maxWidth: .infinity)
    }
}
