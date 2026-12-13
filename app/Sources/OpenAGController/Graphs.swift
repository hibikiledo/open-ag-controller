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

    var body: some View {
        Canvas { ctx, size in
            let bs = bands()
            let on = model.isOn(base + PID.eqOn)
            var path = Path()
            let n = 120
            for i in 0...n {
                let f = 20 * pow(1000, Double(i) / Double(n))
                var db = 0.0
                for b in bs { db += Self.magnitudeDB(type: b.type, f0: b.f, gain: b.g, q: b.q, at: f) }
                let y = size.height / 2 - CGFloat(max(-20, min(20, db))) / 20 * size.height / 2
                let p = CGPoint(x: size.width * CGFloat(i) / CGFloat(n), y: y)
                if i == 0 { path.move(to: p) } else { path.addLine(to: p) }
            }
            var mid = Path(); mid.move(to: CGPoint(x: 0, y: size.height / 2)); mid.addLine(to: CGPoint(x: size.width, y: size.height / 2))
            ctx.stroke(mid, with: .color(.gray.opacity(0.4)), lineWidth: 0.5)
            ctx.stroke(path, with: .color(on ? .green : .gray), lineWidth: 1.5)
        }
        .frame(height: 70)
        .background(RoundedRectangle(cornerRadius: 4).fill(Color.black.opacity(0.6)))
    }
}

/// Display-only compressor transfer curve from threshold, ratio and make-up gain.
struct CompGraph: View {
    @EnvironmentObject var model: AppModel
    let base: Int
    var body: some View {
        Canvas { ctx, size in
            let thr = Double(model.values[base + PID.compThr]) / 1000
            let ratio = max(1, Double(model.values[base + PID.compRatio]) / 1000)
            let gain = Double(model.values[base + PID.compGain]) / 1000
            let on = model.isOn(base + PID.compOn)
            var path = Path()
            for i in 0...60 {
                let x = -60.0 + Double(i)
                let y = min(0, (x <= thr ? x : thr + (x - thr) / ratio) + gain)
                let p = CGPoint(x: size.width * CGFloat(i) / 60, y: size.height * CGFloat(-y / 60))
                if i == 0 { path.move(to: p) } else { path.addLine(to: p) }
            }
            ctx.stroke(path, with: .color(on ? .yellow : .gray), lineWidth: 1.5)
        }
        .frame(height: 70)
        .background(RoundedRectangle(cornerRadius: 4).fill(Color.black.opacity(0.6)))
    }
}
