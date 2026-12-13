import Foundation

/// Composes the per-module code into the complete sync sequence. Port of reference/full_sync.py:
/// comp -> EQ bands + HPF -> on/off switches -> panel switches -> pan/levels -> reverb -> amp -> foot switch.
public enum FullSync {
    public static let compEQOnID = 75

    /// `values` are the 82 stored ints; `dirty` the ids to send (ignored when `force`).
    public static func build(values: [Int32], dirty: Set<Int>, force: Bool, model: String) -> [RascalMessage] {
        var out = [RascalMessage]()
        let send: (RascalMessage) -> Bool = { out.append($0); return true }
        let db = ParamDB()
        db.values = values
        for id in dirty where id > 0 && id < ParamDB.count { db.dirty[id] = 9 }
        func g(_ id: Int?) -> Double { Double(values[id ?? 0]) / 1000.0 }

        _ = CompLevels.syncCompParams(db: db, force: force, send: send)
        for ch in 0..<2 {
            for band in 0..<5 {
                let ids = EQ.paramIDs(channel: ch, band: band)
                let all = [ids.type, ids.freq, ids.gain, ids.q].compactMap { $0 }
                guard force || all.contains(where: dirty.contains) else { continue }
                let m = band == EQ.BAND_HPF
                    ? EQ.eqBandMessage(channel: ch, band: band, type: nil, freq: g(ids.freq))
                    : EQ.eqBandMessage(channel: ch, band: band, type: g(ids.type), freq: g(ids.freq), gain: g(ids.gain), q: g(ids.q))
                if let m = m { out.append(m.message) }
            }
        }
        for (i, sw) in EQ.SWITCHES.enumerated() where force || dirty.contains(sw.paramID) {
            out.append(EQ.switchMessage(index: i, on: values[sw.paramID] != 0).message)
        }
        _ = CompLevels.syncSwitchStates(db: db, force: force, send: send)
        _ = CompLevels.syncPanLevels(db: db, force: force, send: send)
        var rev = [Int: Int32]()
        for id in Reverb.PARAM_IDS { rev[id] = values[id] }
        out += Reverb.syncMessages(db: rev, dirtyIDs: dirty, force: force)
        let ap = AmpSim.PARAM_DB_IDS.map { AmpSim.dbToParam(Int(values[$0])) }
        let ad = AmpSim.PARAM_DB_IDS.enumerated().filter { dirty.contains($0.element) }.map { $0.offset }
        out += AmpSim.messages(params: ap, dirty: ad, force: force)
        db.dirty[CompLevels.footSwID] = dirty.contains(CompLevels.footSwID) ? 8 : 0
        _ = CompLevels.syncFootSwFunc(db: db, force: force, send: send, model: model)
        return out
    }
}
