import SwiftUI
import AGCore

/// Integer slider over a parameter's control positions, with the original's display text.
struct ParamSlider: View {
    @EnvironmentObject var model: AppModel
    let title: String
    let id: Int
    var body: some View {
        let r = Params.indexRange(id)
        HStack(spacing: 8) {
            Text(title).font(.caption).foregroundStyle(.secondary).frame(width: 64, alignment: .leading)
            Slider(value: Binding(get: { Double(model.index(id)) },
                                  set: { let i = Int($0.rounded()); if i != model.index(id) { model.setIndex(id, i) } }),
                   in: Double(r.lowerBound)...Double(max(r.upperBound, r.lowerBound + 1)))
                .controlSize(.small)
            Text(model.text(id)).font(.caption.monospacedDigit()).frame(width: 70, alignment: .trailing)
        }
    }
}

struct ParamToggle: View {
    @EnvironmentObject var model: AppModel
    let title: String
    let id: Int
    var body: some View {
        Toggle(title, isOn: Binding(get: { model.isOn(id) }, set: { model.setOn(id, $0) }))
            .toggleStyle(.switch).controlSize(.small)
    }
}

struct Card<Content: View>: View {
    let title: String
    var toggle: Int? = nil
    @ViewBuilder var content: Content
    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack {
                Text(title).font(.subheadline.weight(.semibold))
                Spacer()
                if let t = toggle { ParamToggle(title: "", id: t).labelsHidden() }
            }
            content
        }
        .padding(10)
        .background(RoundedRectangle(cornerRadius: 8).fill(Color(nsColor: .controlBackgroundColor)))
    }
}

/// Level meter: 0...126, 1 dB per step, bar spans the original's -90 dB...+1 dB window.
/// Drawn with Canvas: these redraw every frame, and a Canvas is far cheaper than a tree of masked shapes.
struct LevelMeter: View {
    let value: Double
    var body: some View {
        MeterBar(fraction: value <= 36 ? 0 : (value - 36) / 91, horizontal: false).frame(width: 6)
    }
}

/// The same meter laid on its side (left to right), for the master output in the status bar.
struct HLevelMeter: View {
    let value: Double
    var body: some View {
        MeterBar(fraction: value <= 36 ? 0 : (value - 36) / 91, horizontal: true).frame(height: 5)
    }
}

private struct MeterBar: View {
    let fraction: Double
    let horizontal: Bool
    private static let colors: [Color] = [.green, .green, .yellow, .red]
    var body: some View {
        Canvas { ctx, size in
            let r = CGRect(origin: .zero, size: size)
            ctx.clip(to: Path(roundedRect: r, cornerRadius: 2))
            ctx.fill(Path(r), with: .color(.black.opacity(0.35)))
            let f = CGFloat(max(0, min(1, fraction)))
            let bar = horizontal ? CGRect(x: 0, y: 0, width: size.width * f, height: size.height)
                                 : CGRect(x: 0, y: size.height * (1 - f), width: size.width, height: size.height * f)
            let g = Gradient(colors: Self.colors)
            ctx.fill(Path(bar), with: horizontal
                     ? .linearGradient(g, startPoint: .zero, endPoint: CGPoint(x: size.width, y: 0))
                     : .linearGradient(g, startPoint: CGPoint(x: 0, y: size.height), endPoint: .zero))
        }
    }
}

/// Meter position to dBFS: 1 dB per step, 126 = 0 dBFS, 0 = silence (graphs-and-meters.md 5.4).
func meterDBFS(_ value: Double) -> Double? { value < 0.5 ? nil : value - 126 }

/// Follows the mixer's meter readings (50 a second) smoothly at the screen's frame rate: quick to rise, slower to
/// fall, like a hardware meter. Positions stay on the device's 0...126 scale. Main thread only.
final class MeterSmoother {
    static let attack = 0.010, release = 0.150          // time constants, seconds
    private let engine: Engine
    private var shown = [Double](repeating: 0, count: 11)
    private var last: Date?

    init(engine: Engine) { self.engine = engine; shown[2] = 126; shown[3] = 126 }

    /// The positions to draw at `date`. Views drawing the same frame share one update.
    func levels(at date: Date) -> [Double] {
        let target = engine.meterLevels.map(Double.init)
        guard let l = last else { last = date; shown = target; return shown }
        let dt = date.timeIntervalSince(l)
        guard dt > 0.001 else { return shown }
        last = date
        for i in shown.indices {
            // Gain reduction (2, 3) counts down from 126: a lower value is the meter "rising".
            let rising = (i == 2 || i == 3) ? target[i] < shown[i] : target[i] > shown[i]
            shown[i] += (target[i] - shown[i]) * (1 - exp(-min(dt, 0.5) / (rising ? Self.attack : Self.release)))
        }
        return shown
    }
}

/// Redraws its content at up to 60 fps while the mixer is online, with the smoothed meter positions.
/// (The mixer sends 50 readings a second, so drawing faster than that only costs CPU.)
struct LiveMeters<Content: View>: View {
    @EnvironmentObject var model: AppModel
    @ViewBuilder var content: ([Double]) -> Content
    var body: some View {
        TimelineView(.animation(minimumInterval: 1.0 / 60, paused: !model.metersLive)) { t in
            content(model.meters.levels(at: t.date))
        }
    }
}

/// dBFS ticks under a horizontal level meter, placed on the meter's own scale (-90 dB ... +1 dB).
struct MeterScale: View {
    static let ticks = [-80, -60, -40, -20, -10, 0]
    var body: some View {
        Canvas { ctx, size in
            func x(_ db: Int) -> CGFloat { size.width * CGFloat(db + 90) / 91 }
            var marks = Path()
            for db in Self.ticks { marks.move(to: CGPoint(x: x(db), y: 0)); marks.addLine(to: CGPoint(x: x(db), y: 2.5)) }
            ctx.stroke(marks, with: .color(.secondary), lineWidth: 0.75)
            for db in Self.ticks {
                ctx.draw(Text("\(db)").font(.system(size: 8).monospacedDigit()).foregroundColor(.secondary),
                         at: CGPoint(x: x(db), y: 3), anchor: .top)
            }
        }
        .frame(height: 13)
    }
}

/// Gain-reduction meter: shown from the top, as in the original (window 48...108).
struct GRMeter: View {
    let value: Double
    var body: some View {
        Canvas { ctx, size in
            let f = (value <= 48 || value >= 108) ? 0 : 1 - CGFloat(value - 48) / 60
            let r = CGRect(origin: .zero, size: size)
            ctx.clip(to: Path(roundedRect: r, cornerRadius: 2))
            ctx.fill(Path(r), with: .color(.black.opacity(0.35)))
            ctx.fill(Path(CGRect(x: 0, y: 0, width: size.width, height: size.height * f)), with: .color(.orange))
        }
        .frame(width: 6)
    }
}

struct PresetMenu: View {
    @EnvironmentObject var model: AppModel
    let slot: String
    let presets: [Storage.Preset]
    var body: some View {
        Menu(model.presetNames[slot] ?? "Presets") {
            ForEach(Array(presets.enumerated()), id: \.offset) { _, p in
                Button(p.name) { model.loadPreset(p, slot: slot) }
            }
        }
        .controlSize(.small)
    }
}
