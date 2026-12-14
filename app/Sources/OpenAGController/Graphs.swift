import SwiftUI
import AGCore

/// Display-only EQ response (standard biquad formulas at 48 kHz; the mixer's own coefficients come from AGCore).
struct EQGraph: View {
    @EnvironmentObject var model: AppModel
    let base: Int        // 0 for channel 1, 27 for channel 2

    private func bands() -> [(type: Int, f: Double, g: Double, q: Double)] {
        var out = [(Int, Double, Double, Double)]()
        for b in 0..<4 {
            let i = base + PID.eqBand + 4 * b
            out.append((Int(model.values[i]) / 1000, Double(model.values[i + 1]) / 1000, Double(model.values[i + 2]) / 1000, Double(model.values[i + 3]) / 1000))
        }
        if model.isOn(base + PID.hpfOn) { out.append((3, Double(model.values[base + PID.hpfFreq]) / 1000, 0, 0.7071)) }
        return out
    }

    private static func magnitudeDB(type: Int, f0: Double, gain: Double, q: Double, at f: Double) -> Double {
        let fs = 48000.0, w0 = 2 * Double.pi * f0 / fs, cw = cos(w0), sw = sin(w0)
        let qq = max(q, 0.05)
        let A = pow(10, gain / 40), alpha = sw / (2 * (type == 0 ? qq : 0.7071))
        var b0 = 1.0, b1 = 0.0, b2 = 0.0, a0 = 1.0, a1 = 0.0, a2 = 0.0
        switch type {
        case 1:
            let s = 2 * sqrt(A) * alpha
            b0 = A * ((A + 1) - (A - 1) * cw + s); b1 = 2 * A * ((A - 1) - (A + 1) * cw); b2 = A * ((A + 1) - (A - 1) * cw - s)
            a0 = (A + 1) + (A - 1) * cw + s; a1 = -2 * ((A - 1) + (A + 1) * cw); a2 = (A + 1) + (A - 1) * cw - s
        case 2:
            let s = 2 * sqrt(A) * alpha
            b0 = A * ((A + 1) + (A - 1) * cw + s); b1 = -2 * A * ((A - 1) + (A + 1) * cw); b2 = A * ((A + 1) + (A - 1) * cw - s)
            a0 = (A + 1) - (A - 1) * cw + s; a1 = 2 * ((A - 1) - (A + 1) * cw); a2 = (A + 1) - (A - 1) * cw - s
        case 3:
            b0 = (1 + cw) / 2; b1 = -(1 + cw); b2 = (1 + cw) / 2; a0 = 1 + alpha; a1 = -2 * cw; a2 = 1 - alpha
        case 4:
            b0 = (1 - cw) / 2; b1 = 1 - cw; b2 = (1 - cw) / 2; a0 = 1 + alpha; a1 = -2 * cw; a2 = 1 - alpha
        default:
            b0 = 1 + alpha * A; b1 = -2 * cw; b2 = 1 - alpha * A; a0 = 1 + alpha / A; a1 = -2 * cw; a2 = 1 - alpha / A
        }
        let w = 2 * Double.pi * f / fs
        func mag2(_ c0: Double, _ c1: Double, _ c2: Double) -> Double {
            let re = c0 + c1 * cos(w) + c2 * cos(2 * w), im = -(c1 * sin(w) + c2 * sin(2 * w))
            return re * re + im * im
        }
        return 10 * log10(max(mag2(b0, b1, b2) / max(mag2(a0, a1, a2), 1e-30), 1e-12))
    }

    /// One colour per band, shared by the graph's markers and the band headings under it.
    static let bandColors: [Color] = [
        Color(red: 1.00, green: 0.42, blue: 0.42), Color(red: 1.00, green: 0.69, blue: 0.13),
        Color(red: 0.30, green: 0.60, blue: 1.00), Color(red: 0.78, green: 0.49, blue: 1.00),
    ]
    static let bandShortNames = ["L", "LM", "HM", "H"]

    var body: some View {
        Canvas { ctx, size in
            let bs = bands()
            let on = model.isOn(base + PID.eqOn)
            let plot = GraphAxes.plotRect(size)
            func x(_ f: Double) -> CGFloat { plot.minX + plot.width * CGFloat(log10(max(20, min(20000, f)) / 20) / 3) }
            func y(_ db: Double) -> CGFloat { plot.midY - CGFloat(max(-20, min(20, db))) / 20 * plot.height / 2 }
            func response(_ f: Double) -> Double { bs.reduce(0) { $0 + Self.magnitudeDB(type: $1.type, f0: $1.f, gain: $1.g, q: $1.q, at: f) } }

            let freqs: [(Double, String)] = [(20, "20"), (50, "50"), (100, "100"), (200, "200"), (500, "500"),
                                             (1000, "1k"), (2000, "2k"), (5000, "5k"), (10000, "10k"), (20000, "20k")]
            GraphAxes.draw(ctx, plot: plot,
                           xTicks: freqs.map { (x($0.0), $0.1) },
                           yTicks: [20, 10, 0, -10, -20].map { (y(Double($0)), $0 > 0 ? "+\($0)" : "\($0)") },
                           xUnit: "Hz", yUnit: "dB", emphasizeY: y(0))

            var path = Path()
            let n = 160
            for i in 0...n {
                let f = 20 * pow(1000, Double(i) / Double(n))
                let p = CGPoint(x: x(f), y: y(response(f)))
                if i == 0 { path.move(to: p) } else { path.addLine(to: p) }
            }
            ctx.drawLayer { l in
                l.clip(to: Path(plot))
                l.stroke(path, with: .color(on ? .green : .gray), lineWidth: 1.5)
            }

            // Where each band sits: a dashed line at its frequency and a dot on the curve.
            for b in 0..<4 {
                let f = bs[b].f, px = x(f), py = y(response(f))
                let c = on ? Self.bandColors[b] : Color.gray
                var line = Path(); line.move(to: CGPoint(x: px, y: plot.minY)); line.addLine(to: CGPoint(x: px, y: plot.maxY))
                ctx.stroke(line, with: .color(c.opacity(0.45)), style: StrokeStyle(lineWidth: 1, dash: [2, 2]))
                ctx.fill(Path(ellipseIn: CGRect(x: px - 4, y: py - 4, width: 8, height: 8)), with: .color(c))
                ctx.stroke(Path(ellipseIn: CGRect(x: px - 4, y: py - 4, width: 8, height: 8)), with: .color(.black.opacity(0.6)), lineWidth: 1)
                let above = py - plot.minY > 16
                ctx.draw(Text(Self.bandShortNames[b]).font(.system(size: 9, weight: .semibold)).foregroundColor(c),
                         at: CGPoint(x: px, y: above ? py - 6 : py + 6), anchor: above ? .bottom : .top)
            }
        }
        .frame(height: 130)
        .background(RoundedRectangle(cornerRadius: 4).fill(Color.black.opacity(0.6)))
    }
}

/// Display-only compressor transfer curve from threshold, ratio and make-up gain.
/// The live dot shows where the channel's input level currently sits on the curve.
struct CompGraph: View {
    @EnvironmentObject var model: AppModel
    let base: Int
    let inMeter: Int     // index into the meter levels of this channel's input meter

    private struct Curve {
        let thr, ratio, gain: Double
        let on: Bool
        func output(_ input: Double) -> Double { min(0, (input <= thr ? input : thr + (input - thr) / ratio) + gain) }
        func x(_ db: Double, _ plot: CGRect) -> CGFloat { plot.minX + plot.width * CGFloat((db + 60) / 60) }
        func y(_ db: Double, _ plot: CGRect) -> CGFloat { plot.minY + plot.height * CGFloat(-max(-60, min(0, db)) / 60) }
    }

    private var curve: Curve {
        Curve(thr: Double(model.values[base + PID.compThr]) / 1000,
              ratio: max(1, Double(model.values[base + PID.compRatio]) / 1000),
              gain: Double(model.values[base + PID.compGain]) / 1000,
              on: model.isOn(base + PID.compOn))
    }

    var body: some View {
        let c = curve
        Canvas { ctx, size in
            let plot = GraphAxes.plotRect(size)
            let ticks = [0, -12, -24, -36, -48, -60]
            GraphAxes.draw(ctx, plot: plot,
                           xTicks: ticks.reversed().map { (c.x(Double($0), plot), "\($0)") },
                           yTicks: ticks.map { (c.y(Double($0), plot), "\($0)") },
                           xUnit: "In dB", yUnit: "Out dB")

            // 1:1 reference: no compression and no gain.
            var unity = Path(); unity.move(to: CGPoint(x: c.x(-60, plot), y: c.y(-60, plot))); unity.addLine(to: CGPoint(x: c.x(0, plot), y: c.y(0, plot)))
            ctx.stroke(unity, with: .color(.gray.opacity(0.5)), style: StrokeStyle(lineWidth: 0.75, dash: [3, 3]))

            var path = Path()
            for i in 0...60 {
                let input = -60.0 + Double(i)
                let p = CGPoint(x: c.x(input, plot), y: c.y(c.output(input), plot))
                if i == 0 { path.move(to: p) } else { path.addLine(to: p) }
            }
            ctx.stroke(path, with: .color(c.on ? .yellow : .gray), lineWidth: 1.5)
        }
        // Live input level, redrawn every frame on its own layer so the curve isn't recomputed.
        // With the compressor off the signal passes 1:1, so the dot rides the dashed line.
        .overlay {
            LiveMeters { m in
                Canvas { ctx, size in
                    guard let level = meterDBFS(m[inMeter]), level > -60 else { return }
                    let plot = GraphAxes.plotRect(size)
                    let input = min(0, level)
                    let p = CGPoint(x: c.x(input, plot), y: c.y(c.on ? c.output(input) : input, plot))
                    var guides = Path()
                    guides.move(to: CGPoint(x: p.x, y: plot.maxY)); guides.addLine(to: p); guides.addLine(to: CGPoint(x: plot.minX, y: p.y))
                    ctx.stroke(guides, with: .color(.white.opacity(0.35)), style: StrokeStyle(lineWidth: 0.75, dash: [2, 2]))
                    ctx.fill(Path(ellipseIn: CGRect(x: p.x - 7, y: p.y - 7, width: 14, height: 14)), with: .color(.white.opacity(0.18)))
                    ctx.fill(Path(ellipseIn: CGRect(x: p.x - 3.5, y: p.y - 3.5, width: 7, height: 7)), with: .color(.white))
                }
            }
        }
        .frame(height: 130)
        .background(RoundedRectangle(cornerRadius: 4).fill(Color.black.opacity(0.6)))
    }
}

/// Grid, tick labels and unit captions shared by the EQ and compressor graphs.
enum GraphAxes {
    static let font = Font.system(size: 9).monospacedDigit()

    static func plotRect(_ size: CGSize) -> CGRect {
        CGRect(x: 30, y: 8, width: max(1, size.width - 30 - 12), height: max(1, size.height - 8 - 18))
    }

    static func draw(_ ctx: GraphicsContext, plot: CGRect, xTicks: [(CGFloat, String)], yTicks: [(CGFloat, String)],
                     xUnit: String, yUnit: String, emphasizeY: CGFloat? = nil) {
        var grid = Path()
        for (px, _) in xTicks { grid.move(to: CGPoint(x: px, y: plot.minY)); grid.addLine(to: CGPoint(x: px, y: plot.maxY)) }
        for (py, _) in yTicks { grid.move(to: CGPoint(x: plot.minX, y: py)); grid.addLine(to: CGPoint(x: plot.maxX, y: py)) }
        ctx.stroke(grid, with: .color(.gray.opacity(0.22)), lineWidth: 0.5)
        if let e = emphasizeY {
            var mid = Path(); mid.move(to: CGPoint(x: plot.minX, y: e)); mid.addLine(to: CGPoint(x: plot.maxX, y: e))
            ctx.stroke(mid, with: .color(.gray.opacity(0.5)), lineWidth: 0.75)
        }
        ctx.stroke(Path(plot), with: .color(.gray.opacity(0.45)), lineWidth: 0.75)
        let label = Color.gray
        for (px, t) in xTicks {
            ctx.draw(Text(t).font(font).foregroundColor(label), at: CGPoint(x: px, y: plot.maxY + 3), anchor: .top)
        }
        for (py, t) in yTicks {
            ctx.draw(Text(t).font(font).foregroundColor(label), at: CGPoint(x: plot.minX - 4, y: py), anchor: .trailing)
        }
        let unit = Color.gray.opacity(0.8)
        ctx.draw(Text(yUnit).font(font).foregroundColor(unit), at: CGPoint(x: plot.minX + 4, y: plot.minY + 3), anchor: .topLeading)
        ctx.draw(Text(xUnit).font(font).foregroundColor(unit), at: CGPoint(x: plot.maxX - 4, y: plot.maxY - 3), anchor: .bottomTrailing)
    }
}
