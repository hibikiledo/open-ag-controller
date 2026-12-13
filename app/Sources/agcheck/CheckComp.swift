import Foundation
import AGCore

// Vectors from tools/gen_comp_vectors.py; format and helpers (ecRun, ecD, ecH, ...) are described in CheckEQ.swift.

func checkComp(_ path: String) -> Bool {
    typealias C = CompLevels
    let searchTables = [C.ratioTable, C.releaseTable, C.levelTable]
    func wordsText(_ w: [UInt16]?) -> String { w.map { ecIL($0) } ?? "None" }
    func tri(_ r: C.Normalized) -> String { "\(r.status)|\(r.changed ? 1 : 0)|\(r.value.map { String($0) } ?? "None")" }
    func ints(_ a: Any) -> [Int] { (a as! [Any]).map(ecI) }

    return ecRun(path, "comp") { fam, i in
        switch fam {
        case "consts":
            let items = C.panLevelItems.map { it -> String in
                let kind: String
                switch it.kind { case .pan: kind = "pan"; case .level: kind = "level"; case .level2: kind = "level2" }
                return "\(it.pid),\(kind),\(it.address)"
            }
            let range = C.gainRange.map { row in row.map { "\(ecH($0[0])):\(ecH($0[1]))" }.joined(separator: ",") }
            return [String(C.CMD_DSP), String(C.CMD_SWITCH), String(C.CMD_FOOTSW), String(C.DIRTY_SYNC),
                    String(C.DIRTY_FOOTSW), ecH(C.DBL_MAX), ecFL(C.panLeftTable), ecFL(C.ratioTable),
                    ecFL(C.releaseTable), ecFL(C.levelTable), ecIL(C.uiRatios), ecIL(C.compBaseAddr),
                    ecIL(C.compFirstID), items.joined(separator: ";"), ecIL(C.switchIDs), String(C.footSwID),
                    range.joined(separator: ";")].joined(separator: "|")
        case "fix": return ecH(C.fix(ecD(i[0])))
        case "rnd": return String(C.rndAway(ecD(i[0])))
        case "reven": return ecH(C.roundEven(ecD(i[0])))
        case "q15": return String(C.q15(ecD(i[0])))
        case "q15e": return String(C.q15e(ecD(i[0])))
        case "q27": return String(C.q27(ecD(i[0])))
        case "search":
            let r = C.searchValue(ecD(i[1]), searchTables[ecI(i[0])])
            return "\(ecH(r.value))|\(r.index)"
        case "words": return ecHex(C.words(ints(i[0])))
        case "record": return ecHex(C.dspRecord(ecI(i[0]), ints(i[1])))
        case "drc":
            let r = C.drcCoefMaker(shift: ecD(i[0]), thr: ecD(i[1]), ratioInv: ecD(i[2]), gain: ecD(i[3]),
                                   attack: ecD(i[4]), hold: ecD(i[5]), release: ecD(i[6]))
            return "\(r.error)|\(wordsText(r.words))"
        case "norm":
            let r = C.normaliseComp(thr: ecI(i[0]), ratio: ecI(i[1]), gain: ecI(i[2]), attack: ecI(i[3]), release: ecI(i[4]))
            return "\(r.thr)|\(ecH(r.ratio))|\(ecH(r.gain))|\(r.attack)|\(ecH(r.release))"
        case "coef":
            let r = C.compCoefficients(thr: ecI(i[0]), ratio: ecI(i[1]), gain: ecI(i[2]), attack: ecI(i[3]), release: ecI(i[4]))
            return "\(r.error)|\(wordsText(r.words))"
        case "gaindsp": return String(C.gainDSP(ecD(i[0])))
        case "panleft": return ecH(C.panLeft(ecI(i[0])))
        case "panwords": return ecIL(C.panWords(ecI(i[0])))
        case "dbtolin": return ecH(C.dbToLin(ecD(i[0])))
        case "leveldsp": return String(C.levelDSP(ecD(i[0])))
        case "levelword": return String(C.levelWord(ecI(i[0])))
        case "switchdsp": return String(C.switchDSP(ecI(i[0]) != 0))
        case "sync":
            let fn = i[0] as! String
            let db = ParamDB()
            db.values = ints(i[1]).map { Int32($0) }
            db.dirty = ints(i[2]).map { UInt32($0) }
            let force = ecI(i[3]) != 0, failAt = ecI(i[4]), model = i[5] as! String
            var msgs: [String] = []
            let send: (RascalMessage) -> Bool = { m in
                let idx = msgs.count
                msgs.append("\(m.cmd):\(ecHex(m.payload))")
                return idx != failAt
            }
            let st = C.SwitchState()
            let ret: Bool
            switch fn {
            case "comp": ret = C.syncCompParams(db: db, force: force, send: send)
            case "pan": ret = C.syncPanLevels(db: db, force: force, send: send)
            case "sw": ret = C.syncSwitchStates(db: db, force: force, send: send, state: st)
            case "sw0": ret = C.syncSwitchStates(db: db, force: force, send: send)
            default: ret = C.syncFootSwFunc(db: db, force: force, send: send, model: model)
            }
            return "\(ret ? 1 : 0)|\(msgs.joined(separator: ";"))|\(ecIL(db.dirty))|\(ecIL(db.values))|\(st.notifyMask)"
        case "gainlim":
            guard let r = C.gainLimitsMdb(ratioIdx: ecI(i[0]), thrIdx: ecI(i[1])) else { return "nil" }
            return "\(r.lo),\(r.hi)"
        case "nthr": return tri(C.normalizeCompThreshold(ratioIdx: ecI(i[0]), gainMdb: ecI(i[1]), thrDB: ecI(i[2])))
        case "nratio": return tri(C.normalizeCompRatio(thrIdx: ecI(i[0]), gainMdb: ecI(i[1]), ratioIdx: ecI(i[2])))
        case "ngain": return tri(C.normalizeCompGain(ratioIdx: ecI(i[0]), thrIdx: ecI(i[1]), gainMdb: ecI(i[2])))
        case "curve":
            return ecH(C.compCurve(threshold: ecD(i[0]), slope: ecD(i[1]), knee: ecD(i[2]), gain: ecD(i[3]), x: ecD(i[4])))
        default:
            return nil
        }
    }
}
