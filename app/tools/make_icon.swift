// Draws the OpenAGController icon (1024 px master) and writes it as PNG. Usage: swift tools/make_icon.swift out.png
import AppKit

let S: CGFloat = 1024
let rep = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: Int(S), pixelsHigh: Int(S), bitsPerSample: 8, samplesPerPixel: 4,
                           hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: rep)
let ctx = NSGraphicsContext.current!.cgContext
func rgb(_ r: CGFloat, _ g: CGFloat, _ b: CGFloat, _ a: CGFloat = 1) -> CGColor { CGColor(srgbRed: r / 255, green: g / 255, blue: b / 255, alpha: a) }
let space = CGColorSpace(name: CGColorSpace.sRGB)!
func gradient(_ colors: [CGColor], _ stops: [CGFloat]) -> CGGradient { CGGradient(colorsSpace: space, colors: colors as CFArray, locations: stops)! }

// Body: the standard macOS rounded square (824 pt on a 1024 canvas) with a soft drop shadow.
let body = CGRect(x: 100, y: 100, width: 824, height: 824)
let bodyPath = CGPath(roundedRect: body, cornerWidth: 186, cornerHeight: 186, transform: nil)
ctx.saveGState()
ctx.setShadow(offset: CGSize(width: 0, height: -12), blur: 28, color: rgb(0, 0, 0, 0.45))
ctx.addPath(bodyPath); ctx.setFillColor(rgb(24, 26, 34)); ctx.fillPath()
ctx.restoreGState()
ctx.saveGState()
ctx.addPath(bodyPath); ctx.clip()
ctx.drawLinearGradient(gradient([rgb(52, 58, 78), rgb(26, 29, 40), rgb(14, 15, 22)], [0, 0.55, 1]),
                       start: CGPoint(x: 512, y: 924), end: CGPoint(x: 512, y: 100), options: [])
// Soft glow behind the faders.
ctx.drawRadialGradient(gradient([rgb(90, 200, 160, 0.22), rgb(90, 200, 160, 0)], [0, 1]),
                       startCenter: CGPoint(x: 512, y: 470), startRadius: 0, endCenter: CGPoint(x: 512, y: 470), endRadius: 430, options: [])
ctx.restoreGState()
// Thin top highlight on the body edge.
ctx.saveGState()
ctx.addPath(bodyPath); ctx.clip()
ctx.addPath(CGPath(roundedRect: body.insetBy(dx: 3, dy: 3), cornerWidth: 183, cornerHeight: 183, transform: nil))
ctx.setStrokeColor(rgb(255, 255, 255, 0.10)); ctx.setLineWidth(6); ctx.strokePath()
ctx.restoreGState()

// Three faders: a recessed track, a lit level below the cap, and a cap.
let xs: [CGFloat] = [312, 512, 712]
let levels: [CGFloat] = [0.42, 0.74, 0.56]
let lit: [[CGColor]] = [[rgb(64, 196, 255), rgb(92, 120, 255)], [rgb(120, 230, 150), rgb(40, 190, 170)], [rgb(255, 196, 90), rgb(255, 120, 90)]]
let trackBottom: CGFloat = 250, trackTop: CGFloat = 774, trackW: CGFloat = 34
for i in 0..<3 {
    let x = xs[i]
    let track = CGRect(x: x - trackW / 2, y: trackBottom, width: trackW, height: trackTop - trackBottom)
    let trackPath = CGPath(roundedRect: track, cornerWidth: trackW / 2, cornerHeight: trackW / 2, transform: nil)
    ctx.addPath(trackPath); ctx.setFillColor(rgb(6, 7, 10, 0.85)); ctx.fillPath()
    ctx.addPath(trackPath); ctx.setStrokeColor(rgb(255, 255, 255, 0.07)); ctx.setLineWidth(3); ctx.strokePath()
    let capY = trackBottom + (trackTop - trackBottom) * levels[i]
    // Lit part of the track.
    ctx.saveGState()
    ctx.addPath(trackPath); ctx.clip()
    ctx.clip(to: CGRect(x: track.minX, y: trackBottom, width: trackW, height: capY - trackBottom))
    ctx.drawLinearGradient(gradient(lit[i], [0, 1]), start: CGPoint(x: x, y: capY), end: CGPoint(x: x, y: trackBottom), options: [])
    ctx.restoreGState()
    // Tick marks beside the track.
    for t in 0...6 {
        let y = trackBottom + 30 + CGFloat(t) * (trackTop - trackBottom - 60) / 6
        ctx.setFillColor(rgb(255, 255, 255, t % 3 == 0 ? 0.28 : 0.14))
        ctx.fill(CGRect(x: x + 46, y: y - 3, width: t % 3 == 0 ? 30 : 18, height: 6))
    }
    // Cap.
    let cap = CGRect(x: x - 74, y: capY - 44, width: 148, height: 88)
    let capPath = CGPath(roundedRect: cap, cornerWidth: 22, cornerHeight: 22, transform: nil)
    ctx.saveGState()
    ctx.setShadow(offset: CGSize(width: 0, height: -10), blur: 22, color: rgb(0, 0, 0, 0.6))
    ctx.addPath(capPath); ctx.setFillColor(rgb(230, 232, 238)); ctx.fillPath()
    ctx.restoreGState()
    ctx.saveGState()
    ctx.addPath(capPath); ctx.clip()
    ctx.drawLinearGradient(gradient([rgb(252, 252, 255), rgb(214, 218, 228), rgb(168, 174, 190)], [0, 0.5, 1]),
                           start: CGPoint(x: x, y: cap.maxY), end: CGPoint(x: x, y: cap.minY), options: [])
    ctx.restoreGState()
    // Coloured grip line on the cap.
    ctx.addPath(CGPath(roundedRect: CGRect(x: cap.minX + 22, y: capY - 5, width: cap.width - 44, height: 10), cornerWidth: 5, cornerHeight: 5, transform: nil))
    ctx.setFillColor(lit[i][0]); ctx.fillPath()
}
NSGraphicsContext.current = nil
try! rep.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: CommandLine.arguments[1]))
