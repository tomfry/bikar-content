// Reshapes Velora's coastlines so they look made by nature from above: bays and headlands, coves and spits, small
// rocks offshore, the Three Islands each stretched and bent its own way rather than round. The roads still decide
// where land must be (every road keeps 110 m of land each side, the lake keeps 380 m), bridges and tunnels keep the
// sea under them, the harbour and the fishing villages keep their own shore, and Mars and the Neon Quarter keep a
// channel round them. Reads the island from its pack's map.json (Maps/velora/map.json: its box, coasts, lake, road
// network and villages) and writes the reshaped rings to a file of their own; `coasts.py` then puts them into map.json
// (world.terrain.coasts). From the content repository's root:
//
//   swiftc -O tools/velora/Coastline.swift -o /tmp/coastline && /tmp/coastline Maps/velora/map.json /tmp/coasts.json [seed]
//   python3 tools/velora/coasts.py /tmp/coasts.json
//
// It starts from the coastline in map.json, so run it once per change (it isn't idempotent: each run reshapes what's
// there).
import Foundation
import simd

typealias P = SIMD2<Double>

// MARK: Input

let args = CommandLine.arguments
guard args.count >= 3 else { print("usage: coastline Maps/velora/map.json <rings out.json> [seed]"); exit(1) }
let path = args[1], outPath = args[2]
let seed = args.count > 3 ? UInt64(args[3]) ?? 7 : 7
let map = try! JSONSerialization.jsonObject(with: Data(contentsOf: URL(fileURLWithPath: path))) as! [String: Any]
let world = map["world"] as! [String: Any]
let terrain = world["terrain"] as! [String: Any]
let box = world["box"] as! [String: Any]
let lo = P((box["origin"] as! [Double])[0], (box["origin"] as! [Double])[1])
let size = box["size"] as! Double
func pts(_ a: Any) -> [P] { (a as! [[Double]]).map { P($0[0], $0[1]) } }
let rings = (terrain["coasts"] as! [Any]).map(pts)
let lake = ((terrain["lakes"] as? [[String: Any]])?.first?["points"]).map(pts) ?? []
struct Road { let kind: String; let p: [P] }
let roads = ((world["network"] as! [String: Any])["roads"] as! [[String: Any]]).map {
    Road(kind: $0["kind"] as! String, p: ($0["points"] as! [[Double]]).map { P($0[0], $0[1]) })
}
struct Village { let name: String; let kind: String; let c: P; let r: Double }
let villages = (world["villages"] as! [[String: Any]]).map {
    Village(name: $0["name"] as! String, kind: $0["kind"] as! String, c: P(($0["centre"] as! [Double])[0], ($0["centre"] as! [Double])[1]),
            r: $0["radius"] as! Double)
}

// Rings 1 and 2 are Mars and the Neon Quarter: made, not natural, and left exactly as they are.
let fixed: Set<Int> = [1, 2]
let islands = [3, 4, 5]

// MARK: Grid

let cell = 20.0
let n = Int(size / cell) + 1
func pos(_ i: Int, _ j: Int) -> P { lo + P(Double(i), Double(j)) * cell }

// Segments bucketed for nearest-distance queries.
struct Seg { let a: P; let b: P; let tag: Int }
final class Buckets {
    let b = 160.0
    var grid: [Int: [Seg]] = [:]
    func key(_ i: Int, _ j: Int) -> Int { (j + 10_000) * 100_000 + (i + 10_000) }
    func add(_ s: Seg) {
        let i0 = Int(floor(min(s.a.x, s.b.x) / b)), i1 = Int(floor(max(s.a.x, s.b.x) / b))
        let j0 = Int(floor(min(s.a.y, s.b.y) / b)), j1 = Int(floor(max(s.a.y, s.b.y) / b))
        for j in j0...j1 { for i in i0...i1 { grid[key(i, j), default: []].append(s) } }
    }
    /// Distance to the nearest segment within `limit` (else `limit`), and its tag.
    func nearest(_ p: P, limit: Double, skip: (Int) -> Bool = { _ in false }) -> (d: Double, tag: Int) {
        let ci = Int(floor(p.x / b)), cj = Int(floor(p.y / b)), r = Int(ceil(limit / b))
        var best = limit * limit, tag = -1
        for j in (cj - r)...(cj + r) {
            for i in (ci - r)...(ci + r) {
                for s in grid[key(i, j)] ?? [] where !skip(s.tag) {
                    let ab = s.b - s.a
                    let t = min(max(simd_dot(p - s.a, ab) / max(simd_dot(ab, ab), 1e-9), 0), 1)
                    let d2 = simd_length_squared(s.a + ab * t - p)
                    if d2 < best { best = d2; tag = s.tag }
                }
            }
        }
        return (best.squareRoot(), tag)
    }
}

func inside(_ p: P, _ ring: [P]) -> Bool {
    var c = false
    var j = ring.count - 1
    for i in 0..<ring.count {
        let a = ring[i], b = ring[j]
        if (a.y > p.y) != (b.y > p.y), p.x < (b.x - a.x) * (p.y - a.y) / (b.y - a.y) + a.x { c.toggle() }
        j = i
    }
    return c
}

let coastB = Buckets(), fixedB = Buckets(), roadB = Buckets(), spanB = Buckets(), lakeB = Buckets(), shoreRoadB = Buckets()
for (k, r) in rings.enumerated() {
    for i in 0..<r.count { (fixed.contains(k) ? fixedB : coastB).add(Seg(a: r[i], b: r[(i + 1) % r.count], tag: k)) }
}
for i in 0..<lake.count { lakeB.add(Seg(a: lake[i], b: lake[(i + 1) % lake.count], tag: 0)) }

// The original signed distance (land positive), and which island each cell belongs to.
print("signed distance…")
var f0 = [Double](repeating: -1500, count: n * n)
var owner = [Int](repeating: -1, count: n * n)
let natural = rings.indices.filter { !fixed.contains($0) }
let bboxes = rings.map { r -> (P, P) in (r.reduce(P(1e9, 1e9)) { simd_min($0, $1) }, r.reduce(P(-1e9, -1e9)) { simd_max($0, $1) }) }
DispatchQueue.concurrentPerform(iterations: n) { j in
    for i in 0..<n {
        let p = pos(i, j)
        let (d, tag) = coastB.nearest(p, limit: 1500)
        var land = false
        for k in natural where p.x >= bboxes[k].0.x && p.x <= bboxes[k].1.x && p.y >= bboxes[k].0.y && p.y <= bboxes[k].1.y {
            if inside(p, rings[k]) { land = true; break }
        }
        f0[j * n + i] = land ? d : -d
        owner[j * n + i] = tag
    }
}
func sample(_ g: [Double], _ p: P) -> Double {
    let x = (p.x - lo.x) / cell, y = (p.y - lo.y) / cell
    let i = min(max(Int(floor(x)), 0), n - 2), j = min(max(Int(floor(y)), 0), n - 2)
    let fx = min(max(x - Double(i), 0), 1), fy = min(max(y - Double(j), 0), 1)
    let a = g[j * n + i], b = g[j * n + i + 1], c = g[(j + 1) * n + i], d = g[(j + 1) * n + i + 1]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy
}

// Roads: ordinary roads must stay on land; a bridge's or tunnel's stretch over the sea must stay over it.
var spanDepth: [Double] = []
for (ri, r) in roads.enumerated() {
    for i in 0..<(r.p.count - 1) {
        let s = Seg(a: r.p[i], b: r.p[i + 1], tag: ri)
        if r.kind == "bridge" || r.kind == "tunnel" {
            let depth = -sample(f0, (s.a + s.b) / 2)
            if depth > 20 {
                spanB.add(Seg(a: s.a, b: s.b, tag: spanDepth.count))
                spanDepth.append(depth)
            } else { roadB.add(s) }
        } else {
            roadB.add(s)
            // A road along the main island's shore (the Corniche, the seafronts): it keeps its sea. (The Three Islands'
            // roads all run near their shores; those islands are reshaped regardless.)
            let mid = (s.a + s.b) / 2
            let ci = min(max(Int((mid.x - lo.x) / cell), 0), n - 1), cj = min(max(Int((mid.y - lo.y) / cell), 0), n - 1)
            if sample(f0, mid) < 420 && owner[cj * n + ci] == 0 { shoreRoadB.add(s) }
        }
    }
}

// MARK: Noise

@Sendable func hash(_ x: Int, _ y: Int, _ s: UInt64) -> Double {
    var h = UInt64(bitPattern: Int64(x)) &* 0x9E3779B97F4A7C15 ^ UInt64(bitPattern: Int64(y)) &* 0xC2B2AE3D27D4EB4F ^ s &* 0x165667B19E3779F9
    h ^= h >> 31; h = h &* 0xD6E8FEB86659FD93; h ^= h >> 32
    return Double(h & 0xFFFFFF) / Double(0xFFFFFF) * 2 - 1
}
@Sendable func noise(_ p: P, _ s: UInt64) -> Double {
    let i = Int(floor(p.x)), j = Int(floor(p.y))
    let fx = p.x - Double(i), fy = p.y - Double(j)
    let ux = fx * fx * (3 - 2 * fx), uy = fy * fy * (3 - 2 * fy)
    let a = hash(i, j, s), b = hash(i + 1, j, s), c = hash(i, j + 1, s), d = hash(i + 1, j + 1, s)
    return (a + (b - a) * ux) + ((c + (d - c) * ux) - (a + (b - a) * ux)) * uy
}
/// Octaves (wavelength m, amplitude m), each its own seed.
func fbm(_ p: P, _ octaves: [(Double, Double)], _ s: UInt64) -> Double {
    var v = 0.0
    for (k, o) in octaves.enumerated() { v += noise(p / o.0 + P(Double(k) * 17.3, Double(k) * 9.1), s &+ UInt64(k)) * o.1 }
    return v
}
// Large bays and headlands down to coves and rocky points; the ridged term makes sharp points and round bays.
let coastOctaves: [(Double, Double)] = [(6000, 2100), (3000, 1050), (1400, 460), (600, 190), (260, 80), (110, 30)]
let islandOctaves: [(Double, Double)] = [(1600, 800), (750, 400), (330, 170), (140, 60), (65, 18)]

func smooth(_ x: Double) -> Double { let t = min(max(x, 0), 1); return t * t * (3 - 2 * t) }

// MARK: The new field

print("reshaping…")
// Each of the Three Islands: stretched along its own axis and bent a little, so they're three different shapes.
var islandWarp: [Int: (c: P, rot: Double, sx: Double, sy: Double, bend: Double)] = [:]
let group = islands.map { idx in rings[idx].reduce(P(0, 0), +) / Double(rings[idx].count) }.reduce(P(0, 0), +) / Double(islands.count)
for (k, idx) in islands.enumerated() where idx < rings.count {
    let r = rings[idx]
    let c = r.reduce(P(0, 0), +) / Double(r.count)
    // The long axis points away from the other two (so the headland grows into open sea), turned a little each.
    let away = c - group
    let rot = atan2(away.y, away.x) + [0.5, -0.6, 0.25][k % 3]
    let sx = [2.9, 2.3, 3.2][k % 3], sy = [0.75, 0.95, 0.7][k % 3], bend = [0.0005, -0.0006, 0.00045][k % 3]
    islandWarp[idx] = (c, rot, sx, sy, bend)
}
var f = [Double](repeating: 0, count: n * n)
DispatchQueue.concurrentPerform(iterations: n) { j in
    for i in 0..<n {
        let p = pos(i, j)
        let id = j * n + i
        let o = owner[id]
        var v: Double
        if let w = islandWarp[o] {
            // Into the island's own frame: rotate, squash across the long axis, bend along it.
            let d = p - w.c
            let cr = cos(w.rot), sr = sin(w.rot)
            var u = P(d.x * cr + d.y * sr, -d.x * sr + d.y * cr)
            u.y -= w.bend * u.x * u.x
            // Stretched only on the far side: one end stays round, the other runs out into a headland.
            u = P(u.x > 0 ? u.x / w.sx : u.x / 1.1, u.y / w.sy)
            let back = P(u.x * cr - u.y * sr, u.x * sr + u.y * cr) + w.c
            let near = 0.3 + 0.7 * smooth((sample(f0, back) + 700) / 550)
            v = sample(f0, back) * 0.85 + fbm(p, islandOctaves, seed &+ UInt64(o) &* 31) * near + 60
        } else if fixed.contains(o) || o < 0 {
            v = f0[id]
        } else {
            let q = p + P(fbm(p, [(3000, 700)], seed &+ 101), fbm(p, [(3000, 700)], seed &+ 202))
            let ridge = 1 - abs(fbm(q, [(1800, 1)], seed &+ 303))
            // Full strength along the coast, a quarter of it far out to sea (only the odd rock rises there).
            let near = 0.3 + 0.7 * smooth((f0[id] + 1600) / 1100)
            v = f0[id] + (fbm(q, coastOctaves, seed) + (ridge - 0.5) * 160 + 220) * near
        }
        // No more than 2 km of new land (an island 1.2 km), no bay deeper than 1.2 km.
        v = min(max(v, f0[id] - 1200), f0[id] + (islandWarp[o] != nil ? 1500 : 2000))
        // The harbour and the fishing villages keep the shore they were built on.
        for vil in villages where vil.kind == "harbour" || vil.kind == "fishing" {
            let dv = simd_distance(p, vil.c)
            if dv < vil.r + 300 {
                let t = min(max((dv - vil.r) / 300, 0), 1)
                let keep = 1 - t * t * (3 - 2 * t)
                v = v * (1 - keep) + f0[id] * keep
            }
        }
        // Rules, in order: land round every road and the lake, sea under the bridges and tunnels, a channel round Mars
        // and the Neon Quarter, and the islands kept apart.
        // How much land a road keeps beside it varies along the coast: in places the sea comes right up to it (a road
        // along the shore, with a view), elsewhere there's country between, so the coast doesn't trace the roads.
        let road = roadB.nearest(p, limit: 500).d
        let shoreRoad = shoreRoadB.nearest(p, limit: 1300).d
        // Beside a shore road the coast stays where it was (bays may still bite in, but no new land between the road and
        // the sea), and the road keeps the usual 110 m; elsewhere the margin varies.
        let byTheSea = 1 - smooth((shoreRoad - 600) / 600)
        let margin = 110 + 300 * smooth(noise(p / 1700, seed &+ 404) * 0.9 + 0.35) * (1 - byTheSea)
        if byTheSea > 0 { v = min(v, f0[id] + 40 + (1 - byTheSea) * 2000) }
        v = max(v, margin - road)
        if !lake.isEmpty { v = max(v, 380 - (inside(p, lake) ? 0 : lakeB.nearest(p, limit: 500).d)) }
        // Open water round every bridge and tunnel, not just a canal under it (narrower where it lands, so the
        // landing stays on its shore).
        let span = spanB.nearest(p, limit: 400)
        if span.tag >= 0 { v = min(v, span.d - min(max(spanDepth[span.tag] * 0.8, 60), 250)) }
        v = min(v, fixedB.nearest(p, limit: 600).d - 400)
        // (Only near the shore: deep inland the next island is no business of the coast.)
        if o >= 0 && !fixed.contains(o) && f0[id] < 400 {
            let other = coastB.nearest(p, limit: 1500) { $0 == o }.d
            // Halfway between this shore and the next island's, the sea stays: a channel 120 m wide at least.
            v = min(v, (other - abs(f0[id])) * 0.5 - 60)
        }
        f[id] = v
    }
}

// How much the coast moved (diagnostics).
do {
    var lo_ = 1e9, hi_ = -1e9, sum = 0.0, cnt = 0, nlo = 1e9, nhi = -1e9
    for id in 0..<(n * n) where abs(f0[id]) < 300 && owner[id] == 0 {
        let d = f[id] - f0[id]; lo_ = min(lo_, d); hi_ = max(hi_, d); sum += abs(d); cnt += 1
    }
    for k in 0..<2000 {
        let p = P(Double(k % 50) * 370 - 9000, Double(k / 50) * 450 - 9000)
        let v = fbm(p, coastOctaves, seed); nlo = min(nlo, v); nhi = max(nhi, v)
    }
    print("near the main coast the field moved \(Int(lo_))…\(Int(hi_)) m (mean \(Int(sum / Double(max(cnt, 1)))) m); noise \(Int(nlo))…\(Int(nhi))")
}

// MARK: Contours

print("contouring…")
// Marching squares on f = 0, joined into closed rings (the grid's border is sea).
for i in 0..<n { f[i] = -50; f[(n - 1) * n + i] = -50; f[i * n] = -50; f[i * n + n - 1] = -50 }
func edgePoint(_ a: (Int, Int), _ b: (Int, Int)) -> P {
    let va = f[a.1 * n + a.0], vb = f[b.1 * n + b.0]
    let t = va / (va - vb)
    return pos(a.0, a.1) + (pos(b.0, b.1) - pos(a.0, a.1)) * t
}
// Edge ids: horizontal (i,j)-(i+1,j) = 2*(j*n+i); vertical (i,j)-(i,j+1) = 2*(j*n+i)+1.
var next: [Int: Int] = [:]
var point: [Int: P] = [:]
for j in 0..<(n - 1) {
    for i in 0..<(n - 1) {
        let v0 = f[j * n + i] > 0, v1 = f[j * n + i + 1] > 0, v2 = f[(j + 1) * n + i + 1] > 0, v3 = f[(j + 1) * n + i] > 0
        let code = (v0 ? 1 : 0) | (v1 ? 2 : 0) | (v2 ? 4 : 0) | (v3 ? 8 : 0)
        if code == 0 || code == 15 { continue }
        let bottom = 2 * (j * n + i), top = 2 * ((j + 1) * n + i), left = 2 * (j * n + i) + 1, right = 2 * (j * n + i + 1) + 1
        point[bottom] = point[bottom] ?? (v0 != v1 ? edgePoint((i, j), (i + 1, j)) : nil)
        point[top] = point[top] ?? (v3 != v2 ? edgePoint((i, j + 1), (i + 1, j + 1)) : nil)
        point[left] = point[left] ?? (v0 != v3 ? edgePoint((i, j), (i, j + 1)) : nil)
        point[right] = point[right] ?? (v1 != v2 ? edgePoint((i + 1, j), (i + 1, j + 1)) : nil)
        // Segments with land on the left, so every ring winds the same way.
        let centre = (f[j * n + i] + f[j * n + i + 1] + f[(j + 1) * n + i + 1] + f[(j + 1) * n + i]) / 4 > 0
        var segs: [(Int, Int)] = []
        switch code {
        case 1: segs = [(left, bottom)]
        case 2: segs = [(bottom, right)]
        case 3: segs = [(left, right)]
        case 4: segs = [(right, top)]
        case 5: segs = centre ? [(left, top), (right, bottom)] : [(left, bottom), (right, top)]
        case 6: segs = [(bottom, top)]
        case 7: segs = [(left, top)]
        case 8: segs = [(top, left)]
        case 9: segs = [(top, bottom)]
        case 10: segs = centre ? [(bottom, left), (top, right)] : [(bottom, right), (top, left)]
        case 11: segs = [(top, right)]
        case 12: segs = [(right, left)]
        case 13: segs = [(right, bottom)]
        case 14: segs = [(bottom, left)]
        default: break
        }
        for (a, b) in segs { next[a] = b }
    }
}
var loops: [[P]] = []
var used = Set<Int>()
for start in next.keys where !used.contains(start) {
    var ring: [P] = []
    var e = start
    while !used.contains(e), let p = point[e], let nx = next[e] {
        used.insert(e)
        ring.append(p)
        e = nx
    }
    if ring.count >= 4 { loops.append(ring) }
}
func area(_ r: [P]) -> Double {
    var a = 0.0
    for i in 0..<r.count { let p = r[i], q = r[(i + 1) % r.count]; a += p.x * q.y - q.x * p.y }
    return a / 2
}
/// Douglas–Peucker on a closed ring.
func simplify(_ r: [P], _ tol: Double) -> [P] {
    func dp(_ pts: ArraySlice<P>) -> [P] {
        guard pts.count > 2, let a = pts.first, let b = pts.last else { return Array(pts) }
        var worst = 0.0, at = pts.startIndex
        let ab = b - a, l = max(simd_length(ab), 1e-9)
        for k in pts.indices.dropFirst().dropLast() {
            let d = abs(ab.x * (pts[k].y - a.y) - ab.y * (pts[k].x - a.x)) / l
            if d > worst { worst = d; at = k }
        }
        if worst <= tol { return [a, b] }
        return Array(dp(pts[pts.startIndex...at]).dropLast()) + dp(pts[at...pts.endIndex - 1])
    }
    let half = r.count / 2
    let a = dp(r[0...half]), b = dp(r[half..<r.count] + [r[0]])
    return Array(a.dropLast()) + Array(b.dropLast())
}
// Land has the sea on its right as the loops run (negative area here); the opposite way round are pools of sea
// inside the land, which are left as land (Velora's only inland water is the lake).
var land = loops.filter { area($0) < -9000 }.map { simplify($0, 5) }
land = land.filter { r in !land.contains { o in o != r && abs(area(o)) > abs(area(r)) && inside(r[0], o) } }
print("rings:", land.count)


// MARK: Order, and checks

// In map.json's order: the main island, Mars and Neon (unchanged), the Three Islands, then every islet by size.
func centroid(_ r: [P]) -> P { r.reduce(P(0, 0), +) / Double(r.count) }
func take(containing p: P) -> [P]? {
    guard let k = land.firstIndex(where: { inside(p, $0) }) else { return nil }
    return land.remove(at: k)
}
let mainAnchor = P(0, 0)
guard let mainRing = take(containing: mainAnchor) else { print("no main island"); exit(1) }
var out: [[P]] = [mainRing, rings[1], rings[2]]
// Drop any contour that's really Mars or the Neon Quarter (unchanged, so already in the list).
land.removeAll { r in fixed.contains { inside(centroid(r), rings[$0]) } }
for idx in islands {
    // The island keeps the place its villages and roads are.
    let anchor = villages.first { inside($0.c, rings[idx]) }?.c ?? centroid(rings[idx])
    guard let r = take(containing: anchor) else {
        print("lost an island:", idx, "anchor", anchor, "f", sample(f, anchor), "f0", sample(f0, anchor), "owner", owner[Int((anchor.y - lo.y) / cell) * n + Int((anchor.x - lo.x) / cell)])
        for (k, l) in out.enumerated() where inside(anchor, l) { print("  it's inside output ring", k) }
        exit(1)
    }
    out.append(r)
}
out += land.sorted { abs(area($0)) > abs(area($1)) }

var bad = 0
func onLand(_ p: P) -> Bool { out.contains { inside(p, $0) } }
for r in roads where r.kind != "bridge" && r.kind != "tunnel" {
    for p in r.p where !onLand(p) { bad += 1; if bad < 6 { print("road off land at", p) } }
}
for v in villages where !onLand(v.c) { bad += 1; print("village in the sea:", v.name) }
// Bridges and tunnels still over the sea (Mars and the Neon Quarter are unchanged, so their ends inside them don't count).
var spanBad = 0
for (_, segs) in spanB.grid {
    for s in segs {
        let m = (s.a + s.b) / 2
        if sample(f0, m) < -80 && out.enumerated().contains(where: { !fixed.contains($0.offset) && inside(m, $0.element) }) { spanBad += 1 }
    }
}
if spanBad > 0 { print("bridge or tunnel stretches now over land:", spanBad); bad += spanBad }
print("checks: \(bad) problems; main ring \(mainRing.count) points; islands \(islands.map { out[$0].count }); \(out.count) rings")
guard bad == 0 else { exit(2) }

let coasts = out.map { $0.map { [($0.x * 10).rounded() / 10, ($0.y * 10).rounded() / 10] } }
try! JSONSerialization.data(withJSONObject: coasts).write(to: URL(fileURLWithPath: outPath))
print("wrote \(outPath): put them into the map with `python3 tools/velora/coasts.py \(outPath)`")
