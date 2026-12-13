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
struct LevelMeter: View {
    let value: UInt8
    var body: some View {
        GeometryReader { g in
            let f = value <= 36 ? 0 : CGFloat(Int(value) - 36) / 91
            ZStack(alignment: .bottom) {
                Rectangle().fill(Color.black.opacity(0.35))
                Rectangle().fill(LinearGradient(colors: [.green, .green, .yellow, .red], startPoint: .bottom, endPoint: .top))
                    .mask(alignment: .bottom) { Rectangle().frame(height: g.size.height * f) }
            }
        }
        .frame(width: 6).clipShape(RoundedRectangle(cornerRadius: 2))
    }
}

/// Gain-reduction meter: shown from the top, as in the original (window 48...108).
struct GRMeter: View {
    let value: UInt8
    var body: some View {
        GeometryReader { g in
            let f = (value <= 48 || value >= 108) ? 0 : 1 - CGFloat(Int(value) - 48) / 60
            ZStack(alignment: .top) {
                Rectangle().fill(Color.black.opacity(0.35))
                Rectangle().fill(Color.orange).frame(height: g.size.height * f)
            }
        }
        .frame(width: 6).clipShape(RoundedRectangle(cornerRadius: 2))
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
