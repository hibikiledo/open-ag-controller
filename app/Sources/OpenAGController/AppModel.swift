import SwiftUI
import AGCore

/// Parameter ids (channel 2 = channel 1 + 27).
enum PID {
    static let chOffset = 27
    static let fxSend = 1, pan = 2, hpfOn = 3, hpfFreq = 4, compOn = 5, compThr = 6, compRatio = 7, compGain = 8
    static let compAttack = 9, compRelease = 10, eqOn = 11, eqBand = 12
    static let revTime = 55, revDiffusion = 56, revHPF = 57, revLPF = 58, revDelay = 59, revDensity = 60
    static let revER = 61, revInitialDelay = 62, revHighDamp = 63, revFB = 64, revOut = 65
    static let ampOn = 66, ampHigh = 67, ampGain = 68, ampMaster = 69, ampTreble = 70, ampMiddle = 71
    static let ampBass = 72, ampPresence = 73, ampOutput = 74
    static let compEQOn = 75, effect1On = 76, effect2On = 77, revLevel = 80
}

final class AppModel: ObservableObject {
    @Published var values = [Int32](repeating: 0, count: ParamDB.count)
    @Published var state = Engine.State.offline
    @Published var info = Engine.DeviceInfo()
    @Published var message: String?
    @Published var meters = [UInt8](repeating: 0, count: 11)
    @Published var presetNames: [String: String] = [:]      // "ch1" / "ch2" / "rev" -> last loaded preset

    let engine = Engine(transport: CoreMIDITransport())
    private var meterTimer: Timer?
    private var saveWork: DispatchWorkItem?

    init() {
        let start = Storage.loadUserScene()
        engine.load(start)
        values = engine.values
        engine.onStateChange = { [weak self] s in
            DispatchQueue.main.async {
                guard let self = self else { return }
                self.state = s; self.info = self.engine.info; self.message = self.engine.lastError
            }
        }
        engine.onParamsChanged = { [weak self] _ in
            DispatchQueue.main.async { guard let self = self else { return }; self.values = self.engine.values; self.scheduleSave() }
        }
        engine.start()
        meterTimer = Timer.scheduledTimer(withTimeInterval: 0.05, repeats: true) { [weak self] _ in
            guard let self = self else { return }
            let m = self.engine.meterLevels
            if m != self.meters { self.meters = m }
        }
    }

    func index(_ id: Int) -> Int { Params.index(id, stored: values[id]) }
    func text(_ id: Int) -> String { Params.text(id, stored: values[id]) }
    func isOn(_ id: Int) -> Bool { values[id] != 0 }

    func setIndex(_ id: Int, _ index: Int) { apply(Params.write(id: id, index: index, values: values)) }
    func setOn(_ id: Int, _ on: Bool) { apply(Params.write(id: id, bridgeValue: on ? 1 : 0, values: values)) }

    private func apply(_ changes: [Int: Int32]) {
        guard !changes.isEmpty else { return }
        for (id, v) in changes { values[id] = v; engine.setValue(id, v) }
        scheduleSave()
    }

    func loadPreset(_ p: Storage.Preset, slot: String) {
        engine.load(p.values)
        values = engine.values
        presetNames[slot] = p.name
        scheduleSave()
    }

    private func scheduleSave() {
        saveWork?.cancel()
        let snapshot = values
        let w = DispatchWorkItem { Storage.saveUserScene(snapshot) }
        saveWork = w
        DispatchQueue.global(qos: .utility).asyncAfter(deadline: .now() + 0.5, execute: w)
    }

    var statusText: String {
        switch state {
        case .online: return "\(Session.shortModelName(info.model)) connected · firmware \(info.mainVersion)"
        case .connecting: return "Connecting…"
        case .mismatch: return "Settings differ from the mixer"
        case .offline: return message ?? "No mixer found — editing offline"
        }
    }
}
