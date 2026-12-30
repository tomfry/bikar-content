// Draws London's map image (Maps/london/chart.jpg, the pack's drawn map, which its chart.json names):
// the flat picture of the city the setup screen's map table is covered with, edge to edge across the map's whole
// square (london.json `box`). Buildings,
// streets by class, parks and woods, water and the railway, from the OpenStreetMap tiles fetch.py saves
// (tools/london/cache/fabric-*.json), plus the river from london.json. Antialiased with CoreGraphics.
//
//   python3 tools/london/fetch.py fabric
//   swiftc -O tools/london/Fabric.swift -o /tmp/fabric && /tmp/fabric [area] [out]
//
// `area` is a data area (tools/london/areas.py): london (the default) or an area of its own, such as richmond, whose
// tiles are in cache/<area>, whose city file is Cities/<Area>/<area>.json and whose image is its pack's chart.jpg
// (Maps/<area>/chart.jpg). Paths are the content repository's (Bikar's Content/), wherever it's run from.
//
// Data © OpenStreetMap contributors (ODbL).
import CoreGraphics
import Foundation
import ImageIO
import UniformTypeIdentifiers

let here = URL(fileURLWithPath: #filePath).deletingLastPathComponent()
let root = here.deletingLastPathComponent().deletingLastPathComponent()
let area = CommandLine.arguments.count > 1 ? CommandLine.arguments[1] : "london"
let folder = "Cities/\(area.prefix(1).uppercased() + area.dropFirst())"
let cache = area == "london" ? here.appendingPathComponent("cache") : here.appendingPathComponent("cache/\(area)")
let jsonURL = root.appendingPathComponent("\(folder)/\(area).json")
let outURL = CommandLine.arguments.count > 2 ? URL(fileURLWithPath: CommandLine.arguments[2])
    : root.appendingPathComponent("Maps/\(area)/chart.jpg")
let side = 3072

let city = try JSONSerialization.jsonObject(with: Data(contentsOf: jsonURL)) as! [String: Any]
let origin = city["origin"] as! [Double]
let box = city["box"] as! [Double]
let lat0 = origin[0], lon0 = origin[1]
let kx = cos(lat0 * .pi / 180) * 111_320
let scale = Double(side) / box[2]

func px(lat: Double, lon: Double) -> CGPoint {
    let x = (lon - lon0) * kx, y = (lat0 - lat) * 110_574
    return CGPoint(x: (x - box[0]) * scale, y: (y - box[1]) * scale)
}
func px(metres p: [Double]) -> CGPoint { CGPoint(x: (p[0] - box[0]) * scale, y: (p[1] - box[1]) * scale) }

func col(_ hex: UInt32, _ a: CGFloat = 1) -> CGColor {
    CGColor(srgbRed: CGFloat((hex >> 16) & 0xFF) / 255, green: CGFloat((hex >> 8) & 0xFF) / 255, blue: CGFloat(hex & 0xFF) / 255, alpha: a)
}

// MARK: The tiles

struct Way { var tags: [String: String]; var pts: [CGPoint]; var closed: Bool }
struct Area { var tags: [String: String]; var rings: [[CGPoint]] }
var ways: [Way] = []
var areas: [Area] = []
var seen = Set<String>()

func points(_ g: [[String: Any]]) -> [(Double, Double)] { g.compactMap { p in (p["lat"] as? Double).flatMap { la in (p["lon"] as? Double).map { (la, $0) } } } }

/// Closed rings from a relation's member ways (joined end to end where they meet).
func rings(_ members: [[(Double, Double)]]) -> [[(Double, Double)]] {
    var open = members.filter { $0.count >= 2 }
    var out: [[(Double, Double)]] = []
    while var cur = open.popLast() {
        var grew = true
        while grew && !(cur.first! == cur.last! && cur.count > 3) {
            grew = false
            for (i, m) in open.enumerated() {
                if m.first! == cur.last! { cur += m.dropFirst(); open.remove(at: i); grew = true; break }
                if m.last! == cur.last! { cur += m.reversed().dropFirst(); open.remove(at: i); grew = true; break }
                if m.last! == cur.first! { cur = m + cur.dropFirst(); open.remove(at: i); grew = true; break }
                if m.first! == cur.first! { cur = m.reversed() + cur.dropFirst(); open.remove(at: i); grew = true; break }
            }
        }
        if cur.count > 3 && cur.first! == cur.last! { out.append(cur) }
    }
    return out
}

let files = (try FileManager.default.contentsOfDirectory(at: cache, includingPropertiesForKeys: nil)).filter { $0.lastPathComponent.hasPrefix("fabric-") }
for f in files.sorted(by: { $0.path < $1.path }) {
    let o = try JSONSerialization.jsonObject(with: Data(contentsOf: f)) as! [String: Any]
    for e in o["elements"] as? [[String: Any]] ?? [] {
        let type = e["type"] as? String ?? "", id = "\(type)\(e["id"] as? Int ?? 0)"
        // The tiles list relations without their members; fabric-rel.json has them whole.
        if type == "relation" && e["members"] == nil { continue }
        guard !seen.contains(id) else { continue }
        seen.insert(id)
        let tags = e["tags"] as? [String: String] ?? [:]
        if type == "way", let g = e["geometry"] as? [[String: Any]] {
            let ll = points(g)
            guard ll.count >= 2 else { continue }
            let closed = ll.count > 3 && ll.first! == ll.last!
            ways.append(Way(tags: tags, pts: ll.map { px(lat: $0.0, lon: $0.1) }, closed: closed))
        } else if type == "relation", let ms = e["members"] as? [[String: Any]] {
            let outer = ms.filter { ($0["role"] as? String) == "outer" }.compactMap { ($0["geometry"] as? [[String: Any]]).map(points) }
            let inner = ms.filter { ($0["role"] as? String) == "inner" }.compactMap { ($0["geometry"] as? [[String: Any]]).map(points) }
            let rs = rings(outer) + rings(inner)
            if !rs.isEmpty { areas.append(Area(tags: tags, rings: rs.map { $0.map { px(lat: $0.0, lon: $0.1) } })) }
        }
    }
}
print("fabric: \(ways.count) ways, \(areas.count) multipolygons from \(files.count) tiles")

// MARK: Drawing

let ctx = CGContext(data: nil, width: side, height: side, bitsPerComponent: 8, bytesPerRow: side * 4,
                    space: CGColorSpace(name: CGColorSpace.sRGB)!, bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue)!
ctx.translateBy(x: 0, y: CGFloat(side))
ctx.scaleBy(x: 1, y: -1)
ctx.setShouldAntialias(true)
ctx.setFillColor(col(0xC6C8B8))
ctx.fill(CGRect(x: 0, y: 0, width: side, height: side))
ctx.setLineCap(.round)
ctx.setLineJoin(.round)

func fill(_ rings: [[CGPoint]], _ c: CGColor) {
    let path = CGMutablePath()
    for r in rings where r.count >= 3 { path.addLines(between: r); path.closeSubpath() }
    ctx.addPath(path)
    ctx.setFillColor(c)
    ctx.fillPath(using: .evenOdd)
}
func stroke(_ pts: [CGPoint], width metres: Double, _ c: CGColor) {
    guard pts.count >= 2 else { return }
    let path = CGMutablePath()
    path.addLines(between: pts)
    ctx.addPath(path)
    ctx.setStrokeColor(c)
    ctx.setLineWidth(CGFloat(max(metres * scale, 0.6)))
    ctx.strokePath()
}
func isGreen(_ t: [String: String]) -> Bool {
    if let l = t["leisure"], ["park", "garden", "pitch", "playground", "common", "nature_reserve", "recreation_ground", "golf_course"].contains(l) { return true }
    if let l = t["landuse"], ["grass", "forest", "recreation_ground", "cemetery", "allotments", "meadow", "village_green"].contains(l) { return true }
    if let n = t["natural"], ["wood", "scrub", "heath", "grassland"].contains(n) { return true }
    return false
}
func isWood(_ t: [String: String]) -> Bool { t["natural"] == "wood" || t["landuse"] == "forest" || t["natural"] == "scrub" }

// Parks and greens (pitches a shade lighter, woods a shade darker).
for a in areas where isGreen(a.tags) { fill(a.rings, col(isWood(a.tags) ? 0x86B068 : 0x96BC76)) }
for w in ways where w.closed && isGreen(w.tags) && w.tags["building"] == nil {
    let c: UInt32 = isWood(w.tags) ? 0x86B068 : (w.tags["leisure"] == "pitch" ? 0xA4C686 : 0x96BC76)
    fill([w.pts], col(c))
}
// Water: the river from the city data, lakes and ponds from the tiles.
if let thames = city["thames"] as? [[[Double]]] { fill(thames.map { $0.map(px(metres:)) }, col(0x5696CE)) }
for a in areas where a.tags["natural"] == "water" { fill(a.rings, col(0x5696CE)) }
for w in ways where w.closed && w.tags["natural"] == "water" { fill([w.pts], col(0x5696CE)) }

// Streets, widest under: casings first, then the fill, so junctions merge cleanly.
func streetWidth(_ t: [String: String]) -> (Double, UInt32)? {
    guard let h = t["highway"], t["tunnel"] == nil || t["tunnel"] == "no", t["area"] != "yes" else { return nil }
    switch h {
    case "motorway", "trunk", "primary", "motorway_link", "trunk_link", "primary_link": return (15, 0xF6ECCC)
    case "secondary", "secondary_link", "tertiary", "tertiary_link": return (12, 0xF6ECCC)
    case "residential", "unclassified", "living_street", "road": return (8.5, 0xECE9E0)
    case "service": return (4.5, 0xECE9E0)
    case "pedestrian": return (6, 0xECE9E0)
    case "footway", "path", "cycleway", "bridleway", "steps", "track": return (2.2, 0xE4E1D6)
    default: return nil
    }
}
for w in ways where w.tags["highway"] == "pedestrian" && w.tags["area"] == "yes" && w.closed { fill([w.pts], col(0xE6E2D6)) }
let streetWays = ways.compactMap { w in streetWidth(w.tags).map { (w, $0) } }.sorted { $0.1.0 < $1.1.0 }
for (w, s) in streetWays where s.0 >= 8 { stroke(w.pts, width: s.0 + 1.6, col(0xB4B2A6)) }
for (w, s) in streetWays { stroke(w.pts, width: s.0, col(s.1)) }

// The railway: a dark bed with a light centre line.
for w in ways where ["rail", "light_rail"].contains(w.tags["railway"] ?? "") && w.tags["tunnel"] == nil && w.tags["service"] == nil {
    stroke(w.pts, width: 4.2, col(0x7E766E))
    stroke(w.pts, width: 1.2, col(0xB8B0A4))
}

// Buildings, with a darker edge.
func isBuilding(_ t: [String: String]) -> Bool {
    guard let b = t["building"], b != "no" else { return false }
    if t["location"] == "underground" || (t["layer"].flatMap(Int.init) ?? 0) < 0 { return false }
    return true
}
var nb = 0
for a in areas where isBuilding(a.tags) { fill(a.rings, col(0x8A8692)); nb += 1 }
ctx.setStrokeColor(col(0x686470))
ctx.setLineWidth(CGFloat(max(0.7 * scale, 0.35)))
for w in ways where w.closed && isBuilding(w.tags) {
    fill([w.pts], col(0x8A8692))
    let path = CGMutablePath()
    path.addLines(between: w.pts)
    path.closeSubpath()
    ctx.addPath(path)
    ctx.strokePath()
    nb += 1
}
print("fabric: \(nb) buildings, \(streetWays.count) streets")

let image = ctx.makeImage()!
// A JPEG (a third the size of the PNG for a picture this busy) unless asked for a .png.
let png = outURL.pathExtension.lowercased() == "png"
let dest = CGImageDestinationCreateWithURL(outURL as CFURL, (png ? UTType.png : UTType.jpeg).identifier as CFString, 1, nil)!
CGImageDestinationAddImage(dest, image, png ? nil : [kCGImageDestinationLossyCompressionQuality: 0.85] as CFDictionary)
guard CGImageDestinationFinalize(dest) else { fatalError("couldn't write \(outURL.path)") }
print("wrote \(outURL.path)")
