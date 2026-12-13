import Foundation

/// One Rascal request: command word and unpacked payload bytes (before 8→7-bit packing).
public struct RascalMessage: Equatable {
    public var cmd: UInt16
    public var payload: [UInt8]
    public init(cmd: UInt16, payload: [UInt8]) { self.cmd = cmd; self.payload = payload }
}

/// Rounds a Double to IEEE-754 single precision and back (the original works in float32 in many places).
@inline(__always) public func f32(_ x: Double) -> Double { Double(Float(x)) }

/// Parameter store shared by the sync routines: stored ints (engineering value × 1000) and dirty bit masks.
/// Mirrors `ParamDB` in reference/comp_levels.py and `ParameterDB` in reference/session.py.
public final class ParamDB {
    public static let count = 82
    public var values = [Int32](repeating: 0, count: ParamDB.count)
    public var dirty = [UInt32](repeating: 0, count: ParamDB.count)
    public init() {}

    /// Sets a value; marks `mask` dirty only when the value changes.
    public func set(_ pid: Int, _ value: Int32, mask: UInt32 = 8) {
        guard pid >= 1 && pid < ParamDB.count else { return }
        if values[pid] != value { values[pid] = value; dirty[pid] |= mask }
    }
    public func isDirty(_ pid: Int, _ mask: UInt32) -> Bool { dirty[pid] & mask != 0 }
    /// Reads the value and clears the given dirty bits.
    public func take(_ pid: Int, _ mask: UInt32) -> Int32 { dirty[pid] &= ~mask; return values[pid] }
}

/// Access to the bundled tables and presets.
public enum AGResources {
    public static var directory: URL = {
        // SwiftPM resource bundle next to the executable, or inside an .app's Resources.
        let name = "OpenAGController_AGCore.bundle"
        let candidates = [Bundle.main.resourceURL, Bundle.main.bundleURL, Bundle.main.executableURL?.deletingLastPathComponent()]
        for c in candidates.compactMap({ $0 }) {
            let u = c.appendingPathComponent(name).appendingPathComponent("Resources")
            if FileManager.default.fileExists(atPath: u.path) { return u }
        }
        return Bundle.module.resourceURL!.appendingPathComponent("Resources")
    }()
    public static func url(_ name: String) -> URL { directory.appendingPathComponent(name) }
    public static func data(_ name: String) -> Data { try! Data(contentsOf: url(name)) }
    public static func json(_ name: String) -> Any { try! JSONSerialization.jsonObject(with: data(name)) }
}
