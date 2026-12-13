import Foundation
import AGCore

/// The user's current scene on disk, and the bundled factory presets.
enum Storage {
    struct Preset { let name: String; let values: [Int: Int32] }

    static let directory: URL = {
        let d = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0].appendingPathComponent("OpenAGController")
        try? FileManager.default.createDirectory(at: d, withIntermediateDirectories: true)
        return d
    }()
    static let sceneURL = directory.appendingPathComponent("scene_user_00.csv")
    /// Where Yamaha's AG Controller keeps its current scene; read once, never written.
    static let yamahaSceneURL = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
        .appendingPathComponent("Yamaha/AGController/scene_user_00.csv")

    /// Current scene: this app's own file, else the original app's, else the factory scene.
    static func loadUserScene() -> [Int: Int32] {
        for url in [sceneURL, yamahaSceneURL] {
            if let text = try? String(contentsOf: url, encoding: .utf8), let sc = Scenes.loadScene(0, text) { return sc.valuesByID }
        }
        return Scenes.factoryPresets(type: 0).first?.scene.valuesByID ?? [:]
    }

    static func saveUserScene(_ values: [Int32]) {
        guard var sc = Scenes.Scene(type: 0) else { return }
        sc.name = "User Scene"
        for key in sc.keys { if let id = Params.idByKey[key] { sc.params[key] = Int(values[id]) } }
        try? Scenes.saveScene(sc).write(to: sceneURL, atomically: true, encoding: .utf8)
    }

    private static func presets(_ type: Int) -> [Preset] {
        Scenes.factoryPresets(type: type).map { Preset(name: $0.scene.name.replacingOccurrences(of: "/", with: " / "), values: $0.scene.valuesByID) }
    }
    static let ch1Presets = presets(4)
    static let ch2Presets = presets(8)
    static let reverbPresets = presets(11)
}
