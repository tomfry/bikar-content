// Draws London's billboard pictures (Maps/london/billboards/*.jpg), every brand and show on them made
// up for Bikar (AGENTS.md, "Rules for content": no real brand's name, logo or look). Standard boards are 2:1 (a 48-sheet,
// 768 × 384 px) and wide ones 4:1 (a 96-sheet or a bridge's, 1024 × 256 px); props.json's boards take the pictures
// nearest their own shape. Replace any of them, or drop more in the folder: the boards show whatever's there.
//
//   swiftc -O Maps/london/tools/billboard_art.swift -o /tmp/billboard-art && /tmp/billboard-art
//
// Plain CoreGraphics and CoreText, nothing to install.
import CoreGraphics
import CoreText
import Foundation
import ImageIO
import UniformTypeIdentifiers

let here = URL(fileURLWithPath: #filePath).deletingLastPathComponent()
let out = here.deletingLastPathComponent().appendingPathComponent("billboards")
try? FileManager.default.createDirectory(at: out, withIntermediateDirectories: true)

func rgb(_ hex: UInt32, _ a: CGFloat = 1) -> CGColor {
    CGColor(srgbRed: CGFloat((hex >> 16) & 0xFF) / 255, green: CGFloat((hex >> 8) & 0xFF) / 255, blue: CGFloat(hex & 0xFF) / 255, alpha: a)
}

/// A line of text, `size` points of `font`, fitted to `maxWidth`, its baseline's start at `at` (or centred on `x` with
/// `centre`). Returns its width.
@discardableResult
func text(_ c: CGContext, _ s: String, _ font: String, _ size: CGFloat, _ colour: UInt32, at: CGPoint, maxWidth: CGFloat = .greatestFiniteMagnitude,
          centre: Bool = false, kern: CGFloat = 0) -> CGFloat {
    var size = size
    var line: CTLine
    repeat {
        let f = CTFontCreateWithName(font as CFString, size, nil)
        let attrs: [NSAttributedString.Key: Any] = [NSAttributedString.Key(kCTFontAttributeName as String): f, NSAttributedString.Key(kCTForegroundColorAttributeName as String): rgb(colour), NSAttributedString.Key(kCTKernAttributeName as String): kern * size]
        line = CTLineCreateWithAttributedString(NSAttributedString(string: s, attributes: attrs))
        if CTLineGetTypographicBounds(line, nil, nil, nil) <= maxWidth || size < 8 { break }
        size *= 0.93
    } while true
    let w = CGFloat(CTLineGetTypographicBounds(line, nil, nil, nil))
    c.textPosition = CGPoint(x: centre ? at.x - w / 2 : at.x, y: at.y)
    CTLineDraw(line, c)
    return w
}

func gradient(_ c: CGContext, _ r: CGRect, _ top: UInt32, _ bottom: UInt32) {
    let g = CGGradient(colorsSpace: CGColorSpace(name: CGColorSpace.sRGB)!, colors: [rgb(top), rgb(bottom)] as CFArray, locations: [0, 1])!
    c.saveGState()
    c.clip(to: r)
    c.drawLinearGradient(g, start: CGPoint(x: r.midX, y: r.maxY), end: CGPoint(x: r.midX, y: r.minY), options: [])
    c.restoreGState()
}

func circle(_ c: CGContext, _ p: CGPoint, _ r: CGFloat, fill: UInt32? = nil, stroke: UInt32? = nil, width: CGFloat = 4) {
    let rect = CGRect(x: p.x - r, y: p.y - r, width: 2 * r, height: 2 * r)
    if let fill { c.setFillColor(rgb(fill)); c.fillEllipse(in: rect) }
    if let stroke { c.setStrokeColor(rgb(stroke)); c.setLineWidth(width); c.strokeEllipse(in: rect) }
}

/// A bicycle, side on, `s` across, its wheels' bottoms on `y`.
func bike(_ c: CGContext, at p: CGPoint, _ s: CGFloat, _ colour: UInt32, _ wheel: UInt32) {
    let r = s * 0.2
    let rear = CGPoint(x: p.x - s * 0.3, y: p.y + r), front = CGPoint(x: p.x + s * 0.3, y: p.y + r)
    circle(c, rear, r, stroke: wheel, width: s * 0.03)
    circle(c, front, r, stroke: wheel, width: s * 0.03)
    let crank = CGPoint(x: p.x - s * 0.02, y: p.y + r), seat = CGPoint(x: p.x - s * 0.1, y: p.y + r + s * 0.38)
    let head = CGPoint(x: p.x + s * 0.2, y: p.y + r + s * 0.36)
    c.setStrokeColor(rgb(colour))
    c.setLineWidth(s * 0.035)
    c.setLineCap(.round)
    c.setLineJoin(.round)
    c.move(to: rear); c.addLine(to: crank); c.addLine(to: seat); c.addLine(to: rear)
    c.move(to: crank); c.addLine(to: head); c.addLine(to: seat)
    c.move(to: head); c.addLine(to: front)
    c.move(to: CGPoint(x: seat.x - s * 0.06, y: seat.y + s * 0.03)); c.addLine(to: CGPoint(x: seat.x + s * 0.06, y: seat.y + s * 0.03))
    c.move(to: head); c.addLine(to: CGPoint(x: head.x + s * 0.02, y: head.y + s * 0.07)); c.addLine(to: CGPoint(x: head.x + s * 0.09, y: head.y + s * 0.05))
    c.strokePath()
}

func cup(_ c: CGContext, at p: CGPoint, _ s: CGFloat, _ colour: UInt32, _ steam: UInt32) {
    let body = CGMutablePath()
    body.move(to: CGPoint(x: p.x - s * 0.32, y: p.y + s * 0.62))
    body.addLine(to: CGPoint(x: p.x + s * 0.32, y: p.y + s * 0.62))
    body.addLine(to: CGPoint(x: p.x + s * 0.24, y: p.y))
    body.addLine(to: CGPoint(x: p.x - s * 0.24, y: p.y))
    body.closeSubpath()
    c.setFillColor(rgb(colour)); c.addPath(body); c.fillPath()
    c.setStrokeColor(rgb(colour)); c.setLineWidth(s * 0.07)
    c.addArc(center: CGPoint(x: p.x + s * 0.34, y: p.y + s * 0.38), radius: s * 0.13, startAngle: -.pi / 2, endAngle: .pi / 2, clockwise: false)
    c.strokePath()
    c.setStrokeColor(rgb(steam)); c.setLineWidth(s * 0.04); c.setLineCap(.round)
    for k in -1...1 {
        let x = p.x + CGFloat(k) * s * 0.13
        c.move(to: CGPoint(x: x, y: p.y + s * 0.72))
        c.addCurve(to: CGPoint(x: x, y: p.y + s * 1.05), control1: CGPoint(x: x + s * 0.09, y: p.y + s * 0.82), control2: CGPoint(x: x - s * 0.09, y: p.y + s * 0.95))
    }
    c.strokePath()
}

func plane(_ c: CGContext, at p: CGPoint, _ s: CGFloat, _ colour: UInt32) {
    let path = CGMutablePath()
    path.move(to: CGPoint(x: p.x - s * 0.5, y: p.y))
    path.addLine(to: CGPoint(x: p.x + s * 0.45, y: p.y + s * 0.04))
    path.addQuadCurve(to: CGPoint(x: p.x + s * 0.45, y: p.y - s * 0.04), control: CGPoint(x: p.x + s * 0.56, y: p.y))
    path.closeSubpath()
    path.move(to: CGPoint(x: p.x - s * 0.02, y: p.y)); path.addLine(to: CGPoint(x: p.x - s * 0.18, y: p.y + s * 0.38)); path.addLine(to: CGPoint(x: p.x + s * 0.1, y: p.y + s * 0.02))
    path.move(to: CGPoint(x: p.x - s * 0.02, y: p.y)); path.addLine(to: CGPoint(x: p.x - s * 0.18, y: p.y - s * 0.38)); path.addLine(to: CGPoint(x: p.x + s * 0.1, y: p.y - s * 0.02))
    path.move(to: CGPoint(x: p.x - s * 0.42, y: p.y)); path.addLine(to: CGPoint(x: p.x - s * 0.5, y: p.y + s * 0.16)); path.addLine(to: CGPoint(x: p.x - s * 0.36, y: p.y + s * 0.01))
    c.setFillColor(rgb(colour)); c.addPath(path); c.fillPath()
}

func skyline(_ c: CGContext, _ r: CGRect, _ colour: UInt32, seed: Int) {
    var x = r.minX, k = seed
    c.setFillColor(rgb(colour))
    while x < r.maxX {
        k = (k &* 1103515245 &+ 12345) & 0x7FFFFFFF
        let w = r.height * (0.12 + CGFloat(k % 13) / 60), h = r.height * (0.25 + CGFloat(k % 29) / 40)
        c.fill(CGRect(x: x, y: r.minY, width: w, height: h))
        if k % 5 == 0 { c.fill(CGRect(x: x + w * 0.4, y: r.minY + h, width: w * 0.2, height: r.height * 0.25)) }
        x += w + r.height * 0.01
    }
}

/// The width left for text from `x` to the drawing that takes the right-hand `graphic` heights of the picture.
func room(_ r: CGRect, _ graphic: CGFloat, from x: CGFloat) -> CGFloat { r.maxX - graphic * r.height - x - r.height * 0.07 }

/// One design, drawn into a picture of any shape: `r` is the whole picture (y up), `wide` a 4:1 board.
struct Design {
    let name: String
    let draw: (CGContext, CGRect, Bool) -> Void
}

let heavy = "HelveticaNeue-CondensedBlack", bold = "HelveticaNeue-Bold", round = "AvenirNext-Heavy", serif = "Georgia-Bold",
    display = "Futura-CondensedExtraBold", light = "AvenirNext-Medium"

let designs: [Design] = [
    Design(name: "spokesmith-coffee") { c, r, wide in
        c.setFillColor(rgb(0x3B2A20)); c.fill(r)
        let h = r.height
        cup(c, at: CGPoint(x: r.minX + h * (wide ? 0.6 : 0.55), y: h * 0.18), h * 0.55, 0xF2E4C9, 0xE8C38A)
        let x = r.minX + h * (wide ? 1.15 : 1.05)
        text(c, "SPOKESMITH", heavy, h * 0.24, 0xF2E4C9, at: CGPoint(x: x, y: h * 0.56), maxWidth: r.maxX - x - h * 0.1, kern: 0.04)
        text(c, "COFFEE", heavy, h * 0.16, 0xE8A04A, at: CGPoint(x: x, y: h * 0.38), maxWidth: r.maxX - x - h * 0.1, kern: 0.2)
        text(c, "Brewed for the long ride.", light, h * 0.08, 0xF2E4C9, at: CGPoint(x: x, y: h * 0.2), maxWidth: r.maxX - x - h * 0.1)
    },
    Design(name: "pizza-velo") { c, r, wide in
        gradient(c, r, 0xFFB627, 0xE63A1E)
        let h = r.height
        // A slice, its point down.
        let tip = CGPoint(x: r.maxX - h * (wide ? 0.8 : 0.62), y: h * 0.1)
        let slice = CGMutablePath()
        slice.move(to: tip); slice.addLine(to: CGPoint(x: tip.x - h * 0.34, y: h * 0.86)); slice.addQuadCurve(to: CGPoint(x: tip.x + h * 0.34, y: h * 0.86), control: CGPoint(x: tip.x, y: h * 0.98)); slice.closeSubpath()
        c.setFillColor(rgb(0xFFE08A)); c.addPath(slice); c.fillPath()
        for (dx, dy) in [(-0.1, 0.62), (0.12, 0.7), (0.0, 0.42), (-0.05, 0.24)] as [(CGFloat, CGFloat)] { circle(c, CGPoint(x: tip.x + h * dx, y: h * dy), h * 0.055, fill: 0xC4231B) }
        text(c, "PIZZA VELO", display, h * 0.3, 0xFFFFFF, at: CGPoint(x: r.minX + h * 0.18, y: h * 0.5), maxWidth: tip.x - h * 0.5 - r.minX)
        text(c, "Hot to your door in 20 minutes.", bold, h * 0.085, 0x5A0E06, at: CGPoint(x: r.minX + h * 0.2, y: h * 0.3), maxWidth: tip.x - h * 0.5 - r.minX)
    },
    Design(name: "tailwind-travel") { c, r, wide in
        gradient(c, r, 0x2E7FD9, 0x9ED6FF)
        let h = r.height
        circle(c, CGPoint(x: r.maxX - h * 0.5, y: h * 0.72), h * 0.18, fill: 0xFFE27A)
        plane(c, at: CGPoint(x: r.maxX - h * (wide ? 1.3 : 0.9), y: h * 0.45), h * 0.55, 0xFFFFFF)
        let tw = room(r, wide ? 1.65 : 1.2, from: r.minX + h * 0.16)
        text(c, "TAILWIND", heavy, h * 0.26, 0xFFFFFF, at: CGPoint(x: r.minX + h * 0.16, y: h * 0.55), maxWidth: tw, kern: 0.03)
        text(c, "TRAVEL", heavy, h * 0.13, 0x0E3A70, at: CGPoint(x: r.minX + h * 0.18, y: h * 0.38), maxWidth: tw, kern: 0.4)
        text(c, "Fly further for less.", light, h * 0.08, 0x0E3A70, at: CGPoint(x: r.minX + h * 0.18, y: h * 0.2), maxWidth: tw)
    },
    Design(name: "hotspot-mobile") { c, r, wide in
        c.setFillColor(rgb(0x1B0B3A)); c.fill(r)
        let h = r.height
        for k in 0..<4 {
            circle(c, CGPoint(x: r.maxX - h * 0.55, y: h * 0.2), h * (0.14 + CGFloat(k) * 0.11), stroke: k % 2 == 0 ? 0xFF3FA4 : 0x7A5CFF, width: h * 0.03)
        }
        let phone = CGRect(x: r.maxX - h * 0.72, y: h * 0.12, width: h * 0.34, height: h * 0.66)
        c.setFillColor(rgb(0x0B0B12)); c.addPath(CGPath(roundedRect: phone, cornerWidth: h * 0.05, cornerHeight: h * 0.05, transform: nil)); c.fillPath()
        c.setFillColor(rgb(0x7A5CFF)); c.fill(phone.insetBy(dx: h * 0.025, dy: h * 0.05))
        let hw = room(r, 1.05, from: r.minX + h * 0.16)
        text(c, "HOTSPOT", round, h * 0.22, 0xFFFFFF, at: CGPoint(x: r.minX + h * 0.16, y: h * 0.56), maxWidth: hw)
        text(c, "9G. Faster than a sprint finish.", bold, h * 0.085, 0xFF3FA4, at: CGPoint(x: r.minX + h * 0.18, y: h * 0.36), maxWidth: hw)
        text(c, "mobile", light, h * 0.1, 0xC9B8FF, at: CGPoint(x: r.minX + h * 0.18, y: h * 0.18))
    },
    Design(name: "chainring-cycles") { c, r, wide in
        c.setFillColor(rgb(0x101214)); c.fill(r)
        let h = r.height
        c.setFillColor(rgb(0xC6FF3D)); c.fill(CGRect(x: r.minX, y: 0, width: r.width, height: h * 0.07))
        bike(c, at: CGPoint(x: r.maxX - h * (wide ? 0.9 : 0.75), y: h * 0.14), h * 0.8, 0xC6FF3D, 0xFFFFFF)
        let cw = room(r, wide ? 1.3 : 1.15, from: r.minX + h * 0.15)
        text(c, "CHAINRING", heavy, h * 0.24, 0xFFFFFF, at: CGPoint(x: r.minX + h * 0.15, y: h * 0.58), maxWidth: cw, kern: 0.03)
        text(c, "CYCLES", heavy, h * 0.15, 0xC6FF3D, at: CGPoint(x: r.minX + h * 0.16, y: h * 0.4), maxWidth: cw, kern: 0.35)
        text(c, "Service from £29. Spin happier.", bold, h * 0.075, 0xBFC5CC, at: CGPoint(x: r.minX + h * 0.16, y: h * 0.22), maxWidth: cw)
    },
    Design(name: "the-last-lap") { c, r, wide in
        gradient(c, r, 0x050608, 0x2B1A3A)
        let h = r.height
        skyline(c, CGRect(x: r.minX, y: 0, width: r.width, height: h * 0.32), 0x0B0B10, seed: 7)
        circle(c, CGPoint(x: r.midX, y: h * 0.78), h * 0.12, fill: 0xF0E2C0)
        text(c, "THE LAST LAP", serif, h * 0.24, 0xF3E3C3, at: CGPoint(x: r.midX, y: h * 0.42), maxWidth: r.width * 0.86, centre: true, kern: 0.08)
        text(c, "ONE CITY. ONE RACE. NO SECOND PLACE.", bold, h * 0.062, 0xC79A5E, at: CGPoint(x: r.midX, y: h * 0.3), maxWidth: r.width * 0.8, centre: true, kern: 0.15)
        text(c, "IN CINEMAS FRIDAY", heavy, h * 0.08, 0xFFFFFF, at: CGPoint(x: r.midX, y: h * 0.1), maxWidth: r.width * 0.6, centre: true, kern: 0.2)
    },
    Design(name: "bikar-city-loop") { c, r, wide in
        gradient(c, r, 0x14062E, 0x3A0F5C)
        let h = r.height
        skyline(c, CGRect(x: r.minX, y: 0, width: r.width, height: h * 0.25), 0x0D041F, seed: 3)
        bike(c, at: CGPoint(x: r.maxX - h * (wide ? 1.1 : 0.8), y: h * 0.2), h * 0.75, 0x22E4FF, 0xFF2E88)
        let bw = room(r, wide ? 1.55 : 1.2, from: r.minX + h * 0.16)
        text(c, "BIKAR", display, h * 0.3, 0xFF2E88, at: CGPoint(x: r.minX + h * 0.16, y: h * 0.56), maxWidth: bw, kern: 0.04)
        text(c, "Race the City Loop. Over Tower Bridge.", bold, h * 0.08, 0xFFFFFF, at: CGPoint(x: r.minX + h * 0.18, y: h * 0.38), maxWidth: bw)
        text(c, "Ride any trainer, anywhere.", light, h * 0.07, 0x22E4FF, at: CGPoint(x: r.minX + h * 0.18, y: h * 0.24), maxWidth: bw)
    },
    Design(name: "fizzwheel-cola") { c, r, wide in
        c.setFillColor(rgb(0xD7182A)); c.fill(r)
        let h = r.height
        for k in 0..<(wide ? 4 : 2) {
            let can = CGRect(x: r.maxX - h * (0.42 + CGFloat(k) * 0.34), y: h * 0.12, width: h * 0.26, height: h * 0.62)
            c.setFillColor(rgb(0xF4F1EA)); c.addPath(CGPath(roundedRect: can, cornerWidth: h * 0.04, cornerHeight: h * 0.04, transform: nil)); c.fillPath()
            c.setFillColor(rgb(0xD7182A)); c.fill(CGRect(x: can.minX, y: can.midY - h * 0.08, width: can.width, height: h * 0.16))
            circle(c, CGPoint(x: can.midX, y: can.midY), h * 0.05, stroke: 0xF4F1EA, width: h * 0.015)
        }
        text(c, "Fizzwheel", "Georgia-BoldItalic", h * 0.26, 0xFFFFFF, at: CGPoint(x: r.minX + h * 0.16, y: h * 0.5), maxWidth: r.width * 0.5)
        text(c, "The fizz that keeps you spinning.", bold, h * 0.075, 0xFFE7E7, at: CGPoint(x: r.minX + h * 0.18, y: h * 0.3), maxWidth: r.width * 0.5)
    },
    Design(name: "tandem-money") { c, r, wide in
        c.setFillColor(rgb(0x0E2244)); c.fill(r)
        let h = r.height
        c.setFillColor(rgb(0xD9B44A)); c.fill(CGRect(x: r.minX, y: h * 0.86, width: r.width, height: h * 0.03))
        circle(c, CGPoint(x: r.maxX - h * 0.75, y: h * 0.48), h * 0.24, stroke: 0xD9B44A, width: h * 0.04)
        circle(c, CGPoint(x: r.maxX - h * 0.45, y: h * 0.48), h * 0.24, stroke: 0xD9B44A, width: h * 0.04)
        let mw = room(r, 1.02, from: r.minX + h * 0.16)
        text(c, "Tandem Money", serif, h * 0.2, 0xFFFFFF, at: CGPoint(x: r.minX + h * 0.16, y: h * 0.52), maxWidth: mw)
        text(c, "Banking that keeps pace with you.", light, h * 0.08, 0xD9B44A, at: CGPoint(x: r.minX + h * 0.18, y: h * 0.32), maxWidth: mw)
    },
    Design(name: "podium-sports") { c, r, wide in
        c.setFillColor(rgb(0xF2F2EE)); c.fill(r)
        let h = r.height
        let blocks: [(CGFloat, CGFloat, UInt32)] = [(-1, 0.32, 0xC0C4C8), (0, 0.5, 0xE2B13C), (1, 0.22, 0xC07A3A)]
        for (k, ht, col) in blocks {
            c.setFillColor(rgb(col)); c.fill(CGRect(x: r.maxX - h * (0.75 - k * 0.26), y: h * 0.1, width: h * 0.25, height: h * ht))
        }
        let pw = room(r, 1.03, from: r.minX + h * 0.14)
        text(c, "PODIUM", heavy, h * 0.28, 0xC8102E, at: CGPoint(x: r.minX + h * 0.14, y: h * 0.5), maxWidth: pw, kern: 0.03)
        text(c, "New season kit. Climb in style.", bold, h * 0.08, 0x1A1A1A, at: CGPoint(x: r.minX + h * 0.16, y: h * 0.3), maxWidth: pw)
    },
    Design(name: "thames-sprint-festival") { c, r, wide in
        gradient(c, r, 0x0B5D4B, 0x1C8C6E)
        let h = r.height
        c.setStrokeColor(rgb(0xBFF2DE, 0.5)); c.setLineWidth(h * 0.02)
        for k in 0..<6 { let y = h * (0.12 + CGFloat(k) * 0.03); c.move(to: CGPoint(x: r.minX, y: y)); c.addCurve(to: CGPoint(x: r.maxX, y: y), control1: CGPoint(x: r.width * 0.3, y: y + h * 0.05), control2: CGPoint(x: r.width * 0.7, y: y - h * 0.05)) }
        c.strokePath()
        text(c, "THAMES SPRINT FESTIVAL", heavy, h * 0.17, 0xFFFFFF, at: CGPoint(x: r.midX, y: h * 0.58), maxWidth: r.width * 0.9, centre: true, kern: 0.04)
        text(c, "Saturday 21 November · Embankment · free to watch", bold, h * 0.075, 0xFFE45E, at: CGPoint(x: r.midX, y: h * 0.4), maxWidth: r.width * 0.88, centre: true)
    },
    Design(name: "kaiten-kitchen") { c, r, wide in
        c.setFillColor(rgb(0xF6EFE4)); c.fill(r)
        let h = r.height
        c.setFillColor(rgb(0x1E1E1E)); c.fill(CGRect(x: r.minX, y: h * 0.06, width: r.width, height: h * 0.09))
        for k in 0..<Int(r.width / (h * 0.32)) {
            let x = r.minX + h * 0.2 + CGFloat(k) * h * 0.32
            circle(c, CGPoint(x: x, y: h * 0.22), h * 0.1, fill: [0xE8423B, 0x2E8B57, 0xF2B533][k % 3])
            circle(c, CGPoint(x: x, y: h * 0.22), h * 0.05, fill: 0xFFFFFF)
        }
        text(c, "KAITEN KITCHEN", heavy, h * 0.2, 0x1E1E1E, at: CGPoint(x: r.minX + h * 0.18, y: h * 0.62), maxWidth: r.width * 0.8, kern: 0.06)
        text(c, "Sushi on the move. Grab a plate.", bold, h * 0.08, 0xC4302B, at: CGPoint(x: r.minX + h * 0.2, y: h * 0.45), maxWidth: r.width * 0.8)
    },
    Design(name: "midnight-at-the-monument") { c, r, wide in
        gradient(c, r, 0x0A0F2A, 0x24124A)
        let h = r.height
        for k in 0..<24 { circle(c, CGPoint(x: r.minX + CGFloat((k * 97) % 1000) / 1000 * r.width, y: h * (0.55 + CGFloat((k * 53) % 40) / 100)), h * 0.008, fill: 0xFFFFFF) }
        let col = CGRect(x: r.maxX - h * 0.55, y: h * 0.08, width: h * 0.1, height: h * 0.62)
        c.setFillColor(rgb(0xE9D9B0)); c.fill(col)
        circle(c, CGPoint(x: col.midX, y: col.maxY + h * 0.06), h * 0.07, fill: 0xF2B533)
        text(c, "Midnight at the Monument", serif, h * 0.15, 0xF3E3C3, at: CGPoint(x: r.minX + h * 0.16, y: h * 0.56), maxWidth: col.minX - r.minX - h * 0.3)
        text(c, "A NEW MUSICAL · NOW BOOKING", bold, h * 0.07, 0xF2B533, at: CGPoint(x: r.minX + h * 0.18, y: h * 0.38), maxWidth: col.minX - r.minX - h * 0.3, kern: 0.15)
    },
    Design(name: "freewheel-express") { c, r, wide in
        c.setFillColor(rgb(0x0F6B3E)); c.fill(r)
        let h = r.height
        c.setFillColor(rgb(0xF7C948)); c.fill(CGRect(x: r.maxX - h * 0.9, y: 0, width: h * 0.9, height: h))
        bike(c, at: CGPoint(x: r.maxX - h * 0.45, y: h * 0.2), h * 0.6, 0x0F6B3E, 0x0F6B3E)
        text(c, "FREEWHEEL", heavy, h * 0.24, 0xFFFFFF, at: CGPoint(x: r.minX + h * 0.15, y: h * 0.56), maxWidth: r.width - h * 1.2, kern: 0.03)
        text(c, "EXPRESS", heavy, h * 0.15, 0xF7C948, at: CGPoint(x: r.minX + h * 0.16, y: h * 0.38), kern: 0.3)
        text(c, "Open late. Coast in.", bold, h * 0.08, 0xE6F4EC, at: CGPoint(x: r.minX + h * 0.16, y: h * 0.2), maxWidth: r.width - h * 1.2)
    },
]

func write(_ d: Design, width: Int, height: Int, wide: Bool) throws {
    let space = CGColorSpace(name: CGColorSpace.sRGB)!
    guard let c = CGContext(data: nil, width: width, height: height, bitsPerComponent: 8, bytesPerRow: width * 4, space: space,
                            bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue) else { return }
    c.setShouldAntialias(true)
    c.interpolationQuality = .high
    d.draw(c, CGRect(x: 0, y: 0, width: width, height: height), wide)
    let image = c.makeImage()!
    let url = out.appendingPathComponent(d.name + (wide ? "-wide" : "") + ".jpg")
    let dest = CGImageDestinationCreateWithURL(url as CFURL, UTType.jpeg.identifier as CFString, 1, nil)!
    CGImageDestinationAddImage(dest, image, [kCGImageDestinationLossyCompressionQuality: 0.8] as CFDictionary)
    guard CGImageDestinationFinalize(dest) else { throw NSError(domain: "billboard-art", code: 1) }
    let bytes = (try? FileManager.default.attributesOfItem(atPath: url.path)[.size] as? Int) ?? 0
    print("\(url.lastPathComponent): \(width)×\(height), \(bytes / 1024) KB")
}

// Standard boards: every design. Wide ones: those whose layout reads at 4:1.
let wide: Set<String> = ["pizza-velo", "tailwind-travel", "chainring-cycles", "the-last-lap", "bikar-city-loop", "fizzwheel-cola", "thames-sprint-festival", "kaiten-kitchen"]
for d in designs {
    try write(d, width: 768, height: 384, wide: false)
    if wide.contains(d.name) { try write(d, width: 1024, height: 256, wide: true) }
}
