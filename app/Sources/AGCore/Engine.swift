import Foundation

/// Connection and sync engine: the replacement for the original's SyncThread.
/// Owns the parameter store, talks to the mixer through a `MIDITransport`, and runs on its own thread.
public final class Engine {
    public enum State: Equatable { case offline, connecting, online, mismatch }

    public struct DeviceInfo: Equatable {
        public var model = "", mainVersion = "", dspVersion = ""
        public init() {}
    }

    // Timing, from the original.
    public var responseTimeout: TimeInterval = 2.0
    public var housekeepingInterval: TimeInterval = 3.0
    public var notifyLostInterval: TimeInterval = 3.6
    static let tick: TimeInterval = 0.1

    public var onStateChange: ((State) -> Void)?
    /// Parameter ids whose values were changed by the mixer (front-panel switches).
    public var onParamsChanged: (([Int]) -> Void)?

    private let transport: MIDITransport
    private let lock = NSLock()
    private let db = ParamDB()
    private var _state = State.offline
    private var _info = DeviceInfo()
    private var _lastError: String?
    private var meters = [UInt8](repeating: 0, count: 11)

    private var thread: Thread?
    private var stopFlag = false
    private let wake = DispatchSemaphore(value: 0)
    private var decision: Bool?            // answer to the mismatch question
    private var holdOffline = false
    private var forceNext = false

    private var seq = 0
    private let cond = NSCondition()
    private var responses = [Wire.Received]()
    private var parser = Wire.StreamParser()
    private let parserLock = NSLock()

    private var hashPending = false
    private var lastActivity = Date.distantPast
    private var lastReport = Date()
    private var notifyMask = 0
    private var firstReport = true
    private var lastSwitches: UInt8 = 0

    public init(transport: MIDITransport) {
        self.transport = transport
        transport.onReceive = { [weak self] in self?.received($0) }
    }

    // MARK: public state

    public var state: State { lock.lock(); defer { lock.unlock() }; return _state }
    public var info: DeviceInfo { lock.lock(); defer { lock.unlock() }; return _info }
    public var lastError: String? { lock.lock(); defer { lock.unlock() }; return _lastError }
    /// 11 meter values 0...126 (1 dB per step, 126 = full scale); index 2 and 3 are gain reduction.
    public var meterLevels: [UInt8] { lock.lock(); defer { lock.unlock() }; return meters }

    public func value(_ id: Int) -> Int32 { lock.lock(); defer { lock.unlock() }; return db.values[id] }
    public var values: [Int32] { lock.lock(); defer { lock.unlock() }; return db.values }

    /// A change made in the UI: stored and sent to the mixer on the next tick.
    public func setValue(_ id: Int, _ v: Int32) {
        lock.lock(); db.set(id, v, mask: 8); lock.unlock()
        wake.signal()
    }

    /// Scene or preset load: every value that differs is marked for sending.
    public func load(_ newValues: [Int: Int32]) {
        lock.lock()
        for (id, v) in newValues { db.set(id, v, mask: 1) }
        lock.unlock()
        wake.signal()
    }

    public func start() {
        guard thread == nil else { return }
        stopFlag = false
        let t = Thread { [weak self] in self?.run() }
        t.name = "OpenAGController.Engine"
        thread = t
        t.start()
    }

    public func stop() { stopFlag = true; wake.signal() }

    /// Answer to the "configuration is different" question: true overwrites the mixer with the app's settings.
    public func resolveMismatch(overwrite: Bool) {
        lock.lock(); decision = overwrite; lock.unlock()
        wake.signal()
    }

    /// Leaves the held-offline state (after declining an overwrite or a firmware mismatch) and tries again.
    public func reconnect() {
        lock.lock(); holdOffline = false; lastActivity = .distantPast; lock.unlock()
        wake.signal()
    }

    // MARK: run loop

    private func setState(_ s: State, error: String? = nil) {
        lock.lock()
        let changed = _state != s
        _state = s
        if let e = error { _lastError = e } else if s == .online { _lastError = nil }
        lock.unlock()
        if changed { onStateChange?(s) }
    }

    private func run() {
        while !stopFlag {
            switch state {
            case .offline, .connecting:
                lock.lock(); let hold = holdOffline; let force = forceNext; lock.unlock()
                if !hold && Date().timeIntervalSince(lastActivity) >= housekeepingInterval {
                    lastActivity = Date()
                    connect(force: force)
                }
            case .mismatch:
                lock.lock(); let d = decision; decision = nil; lock.unlock()
                if let d = d {
                    if d { connect(force: true) } else {
                        lock.lock(); holdOffline = true; lock.unlock()
                        setState(.offline)
                    }
                }
            case .online:
                if hasDirty() {
                    if sync(force: false) { hashPending = true; lastActivity = Date() } else { disconnect("The mixer stopped responding.") }
                } else if Date().timeIntervalSince(lastReport) >= notifyLostInterval {
                    disconnect("Lost contact with the mixer.")
                } else if Date().timeIntervalSince(lastActivity) >= housekeepingInterval {
                    lastActivity = Date()
                    if !transport.isPresent { disconnect("The mixer was unplugged.") }
                    else if hashPending {
                        if writeHash() { hashPending = false } else { disconnect("The mixer stopped responding.") }
                    }
                }
            }
            _ = wake.wait(timeout: .now() + Engine.tick)
        }
        transport.close()
    }

    private func disconnect(_ reason: String) {
        transport.close()
        lock.lock()
        meters = [UInt8](repeating: 0, count: 11); meters[2] = 126; meters[3] = 126
        lock.unlock()
        lastActivity = Date()
        setState(.offline, error: reason)
    }

    private func connect(force: Bool) {
        setState(.connecting)
        guard transport.open() else { setState(.offline); return }
        seq = 0
        cond.lock(); responses.removeAll(); cond.unlock()
        func fail(_ why: String, hold: Bool = false) {
            transport.close()
            if hold { lock.lock(); holdOffline = true; lock.unlock() }
            lastActivity = Date()
            setState(.offline, error: why)
        }
        guard let m = request(Wire.reqSysInfo(Wire.sysInfoModel)), m.count >= 2 else { return fail("The mixer did not report its model.") }
        guard let mv = request(Wire.reqSysInfo(Wire.sysInfoMainVer)), mv.count >= 2 else { return fail("The mixer did not report its version.") }
        guard let dv = request(Wire.reqSysInfo(Wire.sysInfoDspVer)), dv.count >= 6 else { return fail("The mixer did not report its DSP version.") }
        var inf = DeviceInfo()
        inf.model = Wire.cString(Array(m[2..<min(18, m.count)]))
        inf.mainVersion = Wire.cString(Array(mv[2..<min(10, mv.count)]))
        inf.dspVersion = Wire.versionString(Array(dv[2..<6]))
        lock.lock(); _info = inf; lock.unlock()
        guard inf.dspVersion == Session.expectedDSPVersion else {
            return fail("Unsupported mixer firmware \(inf.dspVersion); this app supports \(Session.expectedDSPVersion).", hold: true)
        }
        guard ack(Wire.reqLevelMeter(false)) else { return fail("The mixer did not respond.") }
        guard let h = request(Wire.reqGetHash()), h.count >= 32 else { return fail("The mixer did not report its configuration.") }
        if !force && Array(h[0..<32]) != Session.hash(of: values) {
            transport.close()
            lock.lock(); decision = nil; lock.unlock()
            setState(.mismatch)
            return
        }
        guard ack(Wire.reqLevelMeter(true)) else { return fail("The mixer did not respond.") }
        lock.lock(); forceNext = false; firstReport = true; notifyMask = 0; lock.unlock()
        lastReport = Date()
        setState(.online)
        if force {
            if sync(force: true) { hashPending = true; lastActivity = Date() } else { disconnect("The mixer stopped responding.") }
        }
    }

    private func hasDirty() -> Bool {
        lock.lock(); defer { lock.unlock() }
        return db.dirty.contains { $0 & 9 != 0 }
    }

    private func sync(force: Bool) -> Bool {
        lock.lock()
        let snapshot = db.values
        var dirty = Set<Int>()
        for i in 1..<ParamDB.count where db.dirty[i] & 9 != 0 { dirty.insert(i); db.dirty[i] &= ~UInt32(9) }
        let model = _info.model
        lock.unlock()
        for msg in FullSync.build(values: snapshot, dirty: dirty, force: force, model: model) {
            if !ack(msg) { return false }
        }
        if !force && dirty.contains(FullSync.compEQOnID) { lock.lock(); notifyMask = 5; lock.unlock() }
        return true
    }

    private func writeHash() -> Bool {
        ack(Wire.reqWriteHash(Session.hash(of: values))) && ack(Wire.reqHashCommit())
    }

    // MARK: request / response

    private func request(_ msg: RascalMessage) -> [UInt8]? {
        let s = Wire.seq14(seq)
        seq = Wire.nextSeq(seq)
        guard let frame = Wire.encodeFrame(cmd: msg.cmd, seq: s, data: msg.payload) else { return nil }
        cond.lock(); responses.removeAll(); cond.unlock()
        guard transport.send(frame) else { return nil }
        let deadline = Date().addingTimeInterval(responseTimeout)
        cond.lock(); defer { cond.unlock() }
        while true {
            if let i = responses.firstIndex(where: { $0.seq == s }) { return responses.remove(at: i).payload }
            responses.removeAll()
            if !cond.wait(until: deadline) { return nil }
        }
    }

    private func ack(_ msg: RascalMessage) -> Bool {
        guard let p = request(msg) else { return false }
        return p.first ?? 0 == 0
    }

    private func received(_ bytes: [UInt8]) {
        parserLock.lock()
        let frames = parser.feed(bytes)
        parserLock.unlock()
        for r in frames {
            if r.cmd == Wire.cmdStReport { status(r.payload) }
            else if r.seq <= 0x3FFF { cond.lock(); responses.append(r); cond.signal(); cond.unlock() }
        }
    }

    // MARK: meter and status reports

    private func status(_ p: [UInt8]) {
        let s = Wire.parseStReport(p)
        var changed = [Int]()
        var needSync = false
        lock.lock()
        lastReport = Date()
        let firstGen = Session.firstGenModelNames.contains(_info.model)
        for (i, raw) in s.meters.prefix(11).enumerated() {
            var v = Wire.meterLevel(raw)
            if i == 2 { v = gainReduction(v, enables: [75, 5], gain: 8, ratio: 7) }
            if i == 3 { v = gainReduction(v, enables: [32], gain: 35, ratio: 34) }
            if i == 10 && firstGen { continue }
            meters[i] = UInt8(v)
        }
        func set(_ id: Int, _ v: Int32, tx: Bool) {
            if db.values[id] != v { db.values[id] = v; if tx { db.dirty[id] |= 1 }; changed.append(id) }
        }
        if firstReport {
            // Start from the app's own idea of the panel switches so that only real differences are adopted.
            lastSwitches = (db.values[76] != 0 ? 1 : 0) | (db.values[77] != 0 ? 2 : 0) | (db.values[75] != 0 ? 4 : 0) | (db.values[66] != 0 ? 8 : 0)
            if !firstGen { set(81, Int32(s.footsw) * 1000, tx: false) }
            firstReport = false
        }
        let diff = s.switches ^ lastSwitches
        func bit(_ b: UInt8) -> Int32 { Int32((s.switches >> b) & 1) * 1000 }
        if diff & 1 != 0 { set(76, bit(0), tx: false) }
        if diff & 2 != 0 { set(77, bit(1), tx: false) }
        if diff & 8 != 0 { set(66, bit(3), tx: false) }
        var applied = diff & 0x0B
        if diff & 4 != 0 && notifyMask == 0 {
            // The COMP/EQ button: the mixer flips its switch, the app must send the matching on/off records.
            for id in [5, 11, 3, 75] { set(id, bit(2), tx: true) }
            db.dirty[75] &= ~UInt32(1)      // the mixer already has the switch itself
            applied |= 4
            needSync = true
        }
        lastSwitches ^= applied
        if notifyMask > 0 { notifyMask -= 1 }
        lock.unlock()
        if needSync { hashPending = true; wake.signal() }
        if !changed.isEmpty { onParamsChanged?(changed) }
    }

    /// Must be called with the lock held.
    private func gainReduction(_ level: Int, enables: [Int], gain: Int, ratio: Int) -> Int {
        if enables.contains(where: { db.values[$0] <= 0 }) { return 126 }
        if db.values[ratio] == 1100 { return 0 }
        return max(0, level - Int((Double(db.values[gain]) / 1000.0 + 0.5).rounded(.towardZero)))
    }
}
