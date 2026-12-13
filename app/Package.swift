// swift-tools-version:5.9
import PackageDescription

let package = Package(
    name: "OpenAGController",
    platforms: [.macOS(.v13)],
    targets: [
        .target(name: "AGCore", resources: [.copy("Resources")]),
        .executableTarget(name: "agcheck", dependencies: ["AGCore"]),
        .executableTarget(name: "OpenAGController", dependencies: ["AGCore"]),
    ],
    swiftLanguageVersions: [.v5]
)
