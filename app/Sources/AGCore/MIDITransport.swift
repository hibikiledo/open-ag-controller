import Foundation
import CoreMIDI

/// Byte pipe to the mixer. The engine talks to this, so tests can substitute a fake device.
public protocol MIDITransport: AnyObject {
    var onReceive: (([UInt8]) -> Void)? { get set }
    /// Finds the mixer's ports and connects. Returns false if no supported device is present.
    func open() -> Bool
    /// True while the device's endpoints still exist.
    var isPresent: Bool { get }
    func close()
    func send(_ bytes: [UInt8]) -> Bool
}

/// CoreMIDI implementation: finds the AG's source and destination by name.
public final class CoreMIDITransport: MIDITransport {
    public var onReceive: (([UInt8]) -> Void)?
    private var client = MIDIClientRef()
    private var inPort = MIDIPortRef()
    private var outPort = MIDIPortRef()
    private var source = MIDIEndpointRef()
    private var dest = MIDIEndpointRef()
    public private(set) var portName = ""

    public init() {
        MIDIClientCreateWithBlock("OpenAGController" as CFString, &client) { _ in }
        MIDIInputPortCreateWithBlock(client, "OpenAGController In" as CFString, &inPort) { [weak self] list, _ in
            guard let self = self, let cb = self.onReceive else { return }
            for packet in list.unsafeSequence() {
                let len = Int(packet.pointee.length)
                let ptr = UnsafeRawPointer(packet).advanced(by: MemoryLayout<MIDIPacket>.offset(of: \.data)!)
                cb(Array(UnsafeRawBufferPointer(start: ptr, count: len)))
            }
        }
        MIDIOutputPortCreate(client, "OpenAGController Out" as CFString, &outPort)
    }

    private static func name(_ e: MIDIEndpointRef) -> String {
        var s: Unmanaged<CFString>?
        if MIDIObjectGetStringProperty(e, kMIDIPropertyDisplayName, &s) == noErr, let v = s?.takeRetainedValue() { return v as String }
        if MIDIObjectGetStringProperty(e, kMIDIPropertyName, &s) == noErr, let v = s?.takeRetainedValue() { return v as String }
        return ""
    }
    private static var sources: [MIDIEndpointRef] { (0..<MIDIGetNumberOfSources()).map { MIDIGetSource($0) } }
    private static var destinations: [MIDIEndpointRef] { (0..<MIDIGetNumberOfDestinations()).map { MIDIGetDestination($0) } }

    public func open() -> Bool {
        close()
        let srcs = Self.sources, dsts = Self.destinations
        guard let m = Session.searchDevice(outNames: dsts.map(Self.name), inNames: srcs.map(Self.name)) else { return false }
        source = srcs[m.inIndex]; dest = dsts[m.outIndex]; portName = m.candidate
        return MIDIPortConnectSource(inPort, source, nil) == noErr
    }

    public var isPresent: Bool {
        source != 0 && dest != 0 && Self.sources.contains(source) && Self.destinations.contains(dest)
    }

    public func close() {
        if source != 0 { MIDIPortDisconnectSource(inPort, source) }
        source = 0; dest = 0
    }

    public func send(_ bytes: [UInt8]) -> Bool {
        guard dest != 0 else { return false }
        var buffer = [UInt8](repeating: 0, count: 1024)
        return buffer.withUnsafeMutableBytes { raw -> Bool in
            let list = raw.baseAddress!.assumingMemoryBound(to: MIDIPacketList.self)
            let pkt = MIDIPacketListInit(list)
            guard MIDIPacketListAdd(list, 1024, pkt, 0, bytes.count, bytes) != nil else { return false }
            return MIDISend(outPort, dest, list) == noErr
        }
    }
}
