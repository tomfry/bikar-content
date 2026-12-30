// Velora's ground (docs/velora-terrain.md): shapes the island's natural ground (TerrainBake's bakeNatural) into
// the new island, lays its roads over it, and presses them in. Plain Swift, nothing to install:
//
//   swiftc -O -o /tmp/land tools/velora/natural/land.swift
//   /tmp/land shape  <job.json>    the coast drawn afresh, new islands, the lake basins, erosion; the shores traced
//   /tmp/land route  <job.json>    least-effort roads over the ground, junction to junction
//   /tmp/land press  <job.json>    the roads pressed into the ground, as the engine meets them
//
// Grids are raw little-endian 32-bit floats (metres), row by row from the north-west corner (grid.py turns them to
// and from heights.png). Every job is a JSON file written by natural.py, which says what each field is.
import Foundation

// MARK: - Basics

@inline(__always) func clamp<T: Comparable>(_ x: T, _ a: T, _ b: T) -> T { min(max(x, a), b) }
@inline(__always) func sstep(_ a: Float, _ b: Float, _ x: Float) -> Float {
    let t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
}
@inline(__always) func mix(_ a: Float, _ b: Float, _ t: Float) -> Float { a + (b - a) * t }

struct Grid {
    let w: Int, h: Int
    let ox: Double, oy: Double, cell: Double
    var v: [Float]
    init(w: Int, h: Int, ox: Double, oy: Double, cell: Double, fill: Float = 0) {
        self.w = w; self.h = h; self.ox = ox; self.oy = oy; self.cell = cell
        v = [Float](repeating: fill, count: w * h)
    }
    init(_ path: String, w: Int, h: Int, ox: Double, oy: Double, cell: Double) {
        self.w = w; self.h = h; self.ox = ox; self.oy = oy; self.cell = cell
        let d = FileManager.default.contents(atPath: path)!
        precondition(d.count == w * h * 4, "\(path): \(d.count) bytes, not \(w)×\(h) floats")
        v = d.withUnsafeBytes { Array($0.bindMemory(to: Float.self)) }
    }
    func write(_ path: String) {
        let d = v.withUnsafeBufferPointer { Data(buffer: $0) }
        FileManager.default.createFile(atPath: path, contents: d)
    }
    @inline(__always) subscript(i: Int, j: Int) -> Float {
        get { v[j * w + i] }
        set { v[j * w + i] = newValue }
    }
    @inline(__always) func x(_ i: Int) -> Double { ox + Double(i) * cell }
    @inline(__always) func y(_ j: Int) -> Double { oy + Double(j) * cell }
    /// Bilinear, metres in; the edge's value beyond the grid.
    func at(_ x: Double, _ y: Double) -> Float {
        let gx = clamp((x - ox) / cell, 0, Double(w - 1) - 1e-6), gy = clamp((y - oy) / cell, 0, Double(h - 1) - 1e-6)
        let i = Int(gx), j = Int(gy), fx = Float(gx - Double(i)), fy = Float(gy - Double(j))
        return mix(mix(self[i, j], self[i + 1, j], fx), mix(self[i, j + 1], self[i + 1, j + 1], fx), fy)
    }
}

// Hash noise (value-gradient), deterministic everywhere.
@inline(__always) func hash(_ x: Int32, _ y: Int32, _ s: UInt32) -> UInt32 {
    var h = UInt32(bitPattern: x) &* 0x8DA6B343 ^ UInt32(bitPattern: y) &* 0xD8163841 ^ s &* 0xCB1AB31F
    h ^= h >> 13; h = h &* 0x5BD1E995; h ^= h >> 15
    return h
}
@inline(__always) func grad(_ ix: Int32, _ iy: Int32, _ s: UInt32, _ dx: Float, _ dy: Float) -> Float {
    let a = Float(hash(ix, iy, s) & 0xFFFF) / 65536 * 2 * .pi
    return cos(a) * dx + sin(a) * dy
}
func noise(_ x: Float, _ y: Float, _ s: UInt32) -> Float {
    let fx = floor(x), fy = floor(y)
    let ix = Int32(fx), iy = Int32(fy), dx = x - fx, dy = y - fy
    let u = dx * dx * (3 - 2 * dx), v = dy * dy * (3 - 2 * dy)
    let a = grad(ix, iy, s, dx, dy), b = grad(ix + 1, iy, s, dx - 1, dy)
    let c = grad(ix, iy + 1, s, dx, dy - 1), d = grad(ix + 1, iy + 1, s, dx - 1, dy - 1)
    return mix(mix(a, b, u), mix(c, d, u), v) * 1.4
}
func fbm(_ x: Float, _ y: Float, _ s: UInt32, octaves: Int = 4) -> Float {
    var sum: Float = 0, amp: Float = 0.5, f: Float = 1, norm: Float = 0
    for o in 0..<octaves { sum += amp * noise(x * f, y * f, s &+ UInt32(o) &* 101); norm += amp; amp *= 0.5; f *= 2.03 }
    return sum / norm
}
func ridged(_ x: Float, _ y: Float, _ s: UInt32, octaves: Int = 3) -> Float {
    var sum: Float = 0, amp: Float = 0.5, f: Float = 1, norm: Float = 0
    for o in 0..<octaves { let n = 1 - abs(noise(x * f, y * f, s &+ UInt32(o) &* 131)); sum += amp * n * n; norm += amp; amp *= 0.5; f *= 2.1 }
    return sum / norm
}

typealias Pt = (x: Double, y: Double)
func pts(_ a: Any?) -> [Pt] { ((a as? [[Double]]) ?? []).map { ($0[0], $0[1]) } }

/// Cells inside a polygon (even-odd, scanline), set to `value` in `mask`.
func fill(_ ring: [Pt], _ g: Grid, _ mask: inout [UInt8], value: UInt8 = 1) {
    guard ring.count >= 3 else { return }
    for j in 0..<g.h {
        let y = g.y(j)
        var xs: [Double] = []
        for k in 0..<ring.count {
            let a = ring[k], b = ring[(k + 1) % ring.count]
            if (a.y <= y) != (b.y <= y) { xs.append(a.x + (y - a.y) / (b.y - a.y) * (b.x - a.x)) }
        }
        xs.sort()
        var k = 0
        while k + 1 < xs.count {
            let i0 = max(Int(ceil((xs[k] - g.ox) / g.cell)), 0), i1 = min(Int(floor((xs[k + 1] - g.ox) / g.cell)), g.w - 1)
            if i0 <= i1 { for i in i0...i1 { mask[j * g.w + i] = value } }
            k += 2
        }
    }
}

/// Exact Euclidean distance (cells) from every cell to the nearest cell where `seed` is true (Felzenszwalb).
func edt(_ seed: [Bool], w: Int, h: Int) -> [Float] {
    let inf: Float = 1e12
    var f = seed.map { $0 ? 0 : inf }
    func pass(_ get: (Int) -> Float, _ set: (Int, Float) -> Void, n: Int) {
        var v = [Int](repeating: 0, count: n), z = [Float](repeating: 0, count: n + 1)
        var k = 0; v[0] = 0; z[0] = -inf; z[1] = inf
        let fq = (0..<n).map(get)
        for q in 1..<n {
            var s: Float = 0
            repeat {
                let p = v[k]
                s = ((fq[q] + Float(q * q)) - (fq[p] + Float(p * p))) / Float(2 * q - 2 * p)
                if s <= z[k] { k -= 1 } else { break }
            } while k >= 0
            k += 1; v[k] = q; z[k] = s; z[k + 1] = inf
        }
        k = 0
        for q in 0..<n {
            while z[k + 1] < Float(q) { k += 1 }
            let p = v[k]
            set(q, Float((q - p) * (q - p)) + fq[p])
        }
    }
    for i in 0..<w { pass({ f[$0 * w + i] }, { f[$0 * w + i] = $1 }, n: h) }
    for j in 0..<h { pass({ f[j * w + $0] }, { f[j * w + $0] = $1 }, n: w) }
    return f.map { $0.squareRoot() }
}

/// A box blur of `r` cells, twice (near Gaussian).
func blur(_ g: Grid, _ r: Int) -> Grid {
    var a = g, b = g
    for _ in 0..<2 {
        for j in 0..<g.h {
            var s: Float = 0, n: Float = 0
            for i in 0..<min(r, g.w) { s += a[i, j]; n += 1 }
            for i in 0..<g.w {
                if i + r < g.w { s += a[i + r, j]; n += 1 }
                if i - r - 1 >= 0 { s -= a[i - r - 1, j]; n -= 1 }
                b[i, j] = s / n
            }
        }
        for i in 0..<g.w {
            var s: Float = 0, n: Float = 0
            for j in 0..<min(r, g.h) { s += b[i, j]; n += 1 }
            for j in 0..<g.h {
                if j + r < g.h { s += b[i, j + r]; n += 1 }
                if j - r - 1 >= 0 { s -= b[i, j - r - 1]; n -= 1 }
                a[i, j] = s / n
            }
        }
    }
    return a
}

// MARK: - Contours

/// The rings where `field` crosses `level` (marching squares), each closed, in metres; only rings round cells where
/// `inside(i, j)` (a mask of which crossings count) is true. Rings run anticlockwise round the high side.
func contours(_ field: Grid, level: Float, where use: (Int, Int) -> Bool) -> [[Pt]] {
    let w = field.w, h = field.h
    // Edge crossings keyed by edge: horizontal edge (i,j)-(i+1,j): key 2*(j*w+i); vertical (i,j)-(i,j+1): 2*(j*w+i)+1.
    func pt(_ i: Int, _ j: Int, _ i2: Int, _ j2: Int) -> Pt {
        let a = field[i, j] - level, b = field[i2, j2] - level
        let t = Double(a / (a - b))
        return (field.x(i) + (field.x(i2) - field.x(i)) * t, field.y(j) + (field.y(j2) - field.y(j)) * t)
    }
    var next: [Int: Int] = [:]
    var where_: [Int: Pt] = [:]
    for j in 0..<(h - 1) {
        for i in 0..<(w - 1) where use(i, j) {
            let a = field[i, j] > level, b = field[i + 1, j] > level, c = field[i + 1, j + 1] > level, d = field[i, j + 1] > level
            let code = (a ? 1 : 0) | (b ? 2 : 0) | (c ? 4 : 0) | (d ? 8 : 0)
            if code == 0 || code == 15 { continue }
            let top = 2 * (j * w + i), right = 2 * (j * w + i + 1) + 1, bottom = 2 * ((j + 1) * w + i), left = 2 * (j * w + i) + 1
            func edge(_ k: Int) -> Pt {
                if k == top { return pt(i, j, i + 1, j) }
                if k == bottom { return pt(i, j + 1, i + 1, j + 1) }
                if k == left { return pt(i, j, i, j + 1) }
                return pt(i + 1, j, i + 1, j + 1)
            }
            // Segments walk with the high side on the left (y grows south: screen-like orientation).
            var segs: [(Int, Int)] = []
            switch code {
            case 1: segs = [(left, top)]
            case 2: segs = [(top, right)]
            case 3: segs = [(left, right)]
            case 4: segs = [(right, bottom)]
            case 5: segs = [(left, top), (right, bottom)]
            case 6: segs = [(top, bottom)]
            case 7: segs = [(left, bottom)]
            case 8: segs = [(bottom, left)]
            case 9: segs = [(bottom, top)]
            case 10: segs = [(top, right), (bottom, left)]
            case 11: segs = [(bottom, right)]
            case 12: segs = [(right, left)]
            case 13: segs = [(right, top)]
            case 14: segs = [(top, left)]
            default: break
            }
            for (s, e) in segs {
                next[s] = e
                if where_[s] == nil { where_[s] = edge(s) }
                if where_[e] == nil { where_[e] = edge(e) }
            }
        }
    }
    var rings: [[Pt]] = []
    var seen = Set<Int>()
    // (In order, so each ring starts at the same point and comes out the same, run after run.)
    for start in next.keys.sorted() where !seen.contains(start) {
        var ring: [Pt] = []
        var k = start
        while !seen.contains(k), let n = next[k] {
            seen.insert(k)
            ring.append(where_[k]!)
            k = n
        }
        if k == start && ring.count >= 3 { rings.append(ring) }
    }
    return rings
}

func area(_ r: [Pt]) -> Double {
    var a = 0.0
    for k in 0..<r.count { let p = r[k], q = r[(k + 1) % r.count]; a += p.x * q.y - q.x * p.y }
    return a / 2
}

/// Douglas–Peucker on a closed ring, to `tol` metres.
func simplify(_ ring: [Pt], _ tol: Double) -> [Pt] {
    guard ring.count > 8 else { return ring }
    func dp(_ p: ArraySlice<Pt>) -> [Pt] {
        guard p.count > 2, let a = p.first, let b = p.last else { return Array(p) }
        let L = max(hypot(b.x - a.x, b.y - a.y), 1e-9)
        var best = 0.0, at = p.startIndex
        for k in p.indices.dropFirst().dropLast() {
            let q = p[k]
            let d = abs((b.x - a.x) * (a.y - q.y) - (a.x - q.x) * (b.y - a.y)) / L
            if d > best { best = d; at = k }
        }
        if best <= tol { return [a, b] }
        return Array(dp(p[p.startIndex...at]).dropLast()) + dp(p[at...p.endIndex - 1])
    }
    // Split at the point furthest from the first.
    let far = ring.indices.max { hypot(ring[$0].x - ring[0].x, ring[$0].y - ring[0].y) < hypot(ring[$1].x - ring[0].x, ring[$1].y - ring[0].y) }!
    let a = dp(ring[0...far]), b = dp(ArraySlice(Array(ring[far...]) + [ring[0]]))
    return Array(a.dropLast()) + Array(b.dropLast())
}

// MARK: - Shaping

func shape(_ job: [String: Any]) {
    let W = job["w"] as! Int, H = job["h"] as! Int
    let o = job["origin"] as! [Double], cell = job["cell"] as! Double
    let natural = Grid(job["natural"] as! String, w: W, h: H, ox: o[0], oy: o[1], cell: cell)
    let old = Grid(job["old"] as! String, w: W, h: H, ox: o[0], oy: o[1], cell: cell)
    var out = old
    let t0 = Date()
    // 1. The old land, and how far every cell is from its shore (metres, positive on land).
    var land = [UInt8](repeating: 0, count: W * H)
    for r in (job["coasts"] as? [Any] ?? []) { fill(pts(r), natural, &land, value: 1) }
    let toLand = edt(land.map { $0 == 1 }, w: W, h: H), toSea = edt(land.map { $0 == 0 }, w: W, h: H)
    var sd = Grid(w: W, h: H, ox: o[0], oy: o[1], cell: cell)
    for k in 0..<(W * H) { sd.v[k] = land[k] == 1 ? toSea[k] * Float(cell) : -toLand[k] * Float(cell) }
    // Where the old grid stays exactly as it is (Mars, the Neon Quarter, the harbour city), with a margin it blends over.
    var keep = [UInt8](repeating: 0, count: W * H)
    for r in (job["keep"] as? [Any] ?? []) { fill(pts(r), natural, &keep, value: 1) }
    var fromKeep = edt(keep.map { $0 == 1 }, w: W, h: H)
    // Kept roads' corridors (the Col du Géant's climb): today's ground within `r` metres of each line.
    if let lines = job["keepLines"] as? [[String: Any]], !lines.isEmpty {
        var on = [Bool](repeating: false, count: W * H)
        for l in lines {
            let p = pts(l["points"])
            for k in 0..<max(p.count - 1, 1) {
                let a = p[k], b = p[min(k + 1, p.count - 1)]
                let n = max(Int(hypot(b.x - a.x, b.y - a.y) / (cell * 0.5)), 1)
                for t in 0...n {
                    let x = a.x + (b.x - a.x) * Double(t) / Double(n), y = a.y + (b.y - a.y) * Double(t) / Double(n)
                    let i = Int(((x - o[0]) / cell).rounded()), j = Int(((y - o[1]) / cell).rounded())
                    if i >= 0, j >= 0, i < W, j < H { on[j * W + i] = true }
                }
            }
        }
        let fromLine = edt(on, w: W, h: H)
        let r = Float((lines.first?["r"] as? Double) ?? 260) / Float(cell)
        for k in 0..<(W * H) { fromKeep[k] = min(fromKeep[k], max(fromLine[k] - r, 0)) }
    }
    let keepBlend = Float(job["keepBlend"] as? Double ?? 120)
    // Places the shore mustn't move from (villages on the water, quays, the lighthouse, bridges' ends): each `at`, `r`.
    let protect = (job["protect"] as? [[String: Any]] ?? []).map { (p: pts([$0["at"]!]).first!, r: $0["r"] as! Double) }
    print(String(format: "[shape] old land and distances in %.1f s", Date().timeIntervalSince(t0)))

    // 2. The shore's new line: f = the old shore's distance + a displacement, land where f > 0. The displacement moves
    // the shore out on the spurs and ridges (headlands) and in up the valleys (bays), with kilometre bays and points,
    // 150 m coves and 30 m rocky points over it.
    let smooth = blur(natural, Int(220 / cell)), broad = blur(natural, Int(900 / cell))
    // How much of the ground within ~500 m was land: high in a narrow channel between two islands, where the shore
    // mustn't grow out (they'd join).
    var landShare = Grid(w: W, h: H, ox: o[0], oy: o[1], cell: cell)
    for k in 0..<(W * H) { landShare.v[k] = land[k] == 1 ? 1 : 0 }
    landShare = blur(landShare, Int(260 / cell))
    let c = job["coast"] as? [String: Double] ?? [:]
    let bayAmp = Float(c["bay"] ?? 330), coveAmp = Float(c["cove"] ?? 55), pointAmp = Float(c["point"] ?? 11), ridgeGain = Float(c["ridge"] ?? 2.2)
    var f = Grid(w: W, h: H, ox: o[0], oy: o[1], cell: cell)
    var rocky = Grid(w: W, h: H, ox: o[0], oy: o[1], cell: cell)
    for j in 0..<H {
        for i in 0..<W {
            let k = j * W + i
            let s = sd.v[k]
            if abs(s) > 1600 { f.v[k] = s; continue }
            let x = Float(natural.x(i)), y = Float(natural.y(j))
            var damp: Float = 1
            for pr in protect {
                let d = Float(hypot(Double(x) - pr.p.x, Double(y) - pr.p.y))
                damp *= sstep(Float(pr.r), Float(pr.r) * 2.2 + 120, d)
            }
            let ridge = clamp((smooth.v[k] - broad.v[k]) * ridgeGain, -260, 260)
            let bay = fbm(x / 1900, y / 1900, 77, octaves: 2) * bayAmp
            let cove = fbm(x / 240, y / 240, 78, octaves: 4) * coveAmp + fbm(x / 650, y / 650, 81, octaves: 2) * coveAmp * 2.6
            let rock = sstep(0.0, 0.35, fbm(x / 700, y / 700, 80, octaves: 2) + (smooth.v[k] - 30) / 120)
            rocky.v[k] = rock
            let point = (noise(x / 70, y / 70, 79) + 0.5 * noise(x / 33, y / 33, 82)) * pointAmp * (0.35 + 0.65 * rock)
            var d = (bay + ridge + cove + point) * damp
            if d > 0 && s < 0 { d *= 1 - sstep(0.42, 0.62, landShare.v[k]) }
            f.v[k] = s + d
        }
    }
    do {
        var n = 0, sum: Double = 0, lo: Float = 1e9, hi: Float = -1e9
        for k in 0..<(W * H) where abs(sd.v[k]) < 40 { let dd = f.v[k] - sd.v[k]; n += 1; sum += Double(abs(dd)); lo = min(lo, dd); hi = max(hi, dd) }
        print(String(format: "[shape] shore displacement at the old shore: mean |%.0f| m, %.0f … %.0f m over %d cells", sum / Double(max(n, 1)), lo, hi, n))
    }
    // New islands: each its own field (a long, bent body round its axis, ragged), and its own relief.
    var isle = Grid(w: W, h: H, ox: o[0], oy: o[1], cell: cell, fill: -1e9)
    var isleH = Grid(w: W, h: H, ox: o[0], oy: o[1], cell: cell)
    for (n, spec) in (job["islands"] as? [[String: Any]] ?? []).enumerated() {
        let c = pts([spec["at"]!]).first!
        let len = spec["length"] as! Double, wid = spec["width"] as! Double, ang = (spec["angle"] as? Double ?? 0) * .pi / 180
        let bend = spec["bend"] as? Double ?? 0, top = Float(spec["height"] as? Double ?? 40), seed = UInt32(spec["seed"] as? Int ?? n * 17 + 3)
        let ragged = Float(spec["ragged"] as? Double ?? 0.25)
        let reach = (len / 2 + wid) * 1.6
        let i0 = max(Int((c.x - reach - o[0]) / cell), 0), i1 = min(Int((c.x + reach - o[0]) / cell), W - 1)
        let j0 = max(Int((c.y - reach - o[1]) / cell), 0), j1 = min(Int((c.y + reach - o[1]) / cell), H - 1)
        guard i0 < i1, j0 < j1 else { continue }
        for j in j0...j1 {
            for i in i0...i1 {
                let dx = natural.x(i) - c.x, dy = natural.y(j) - c.y
                var u = dx * cos(ang) + dy * sin(ang), v = -dx * sin(ang) + dy * cos(ang)
                v -= bend * (u / (len / 2)) * (u / (len / 2)) * wid   // a crescent: the ends swept one way
                let t = u / (len / 2)
                let halfW = wid / 2 * max(1 - pow(abs(t), 2.4), 0).squareRoot()
                let x = Float(natural.x(i)), y = Float(natural.y(j))
                let rag = fbm(x / 180, y / 180, seed, octaves: 3) * ragged * Float(wid) + noise(x / 45, y / 45, seed &+ 9) * 6
                let across = Float(halfW) - Float(abs(v)) + rag
                let along = Float(len / 2 - abs(u)) + rag * 1.5
                let fi = min(across, along)
                let k = j * W + i
                if fi > isle.v[k] {
                    isle.v[k] = fi
                    // A spine along it, rising to `top`, with crags.
                    let spine = Float(max(1 - abs(v) / max(halfW, 1), 0)) * Float(max(1 - pow(abs(t), 2), 0))
                    isleH.v[k] = top * (0.25 + 0.75 * spine) * (0.75 + 0.5 * ridged(x / 260, y / 260, seed &+ 4))
                }
            }
        }
    }
    // 3. Land and sea: the sea is what's connected to the grid's edge; a hollow inland below the shore's line is land.
    // No two landmasses grow together: a cell of the old sea becomes land only if it's nearer one of them than any
    // other by `channel` metres (so every strait stays at least that wide).
    let channel = Float(job["channel"] as? Double ?? 160) / Float(cell)
    var nearest1 = [Float](repeating: .infinity, count: W * H), nearest2 = [Float](repeating: .infinity, count: W * H)
    do {
        var label = [Int32](repeating: -1, count: W * H)
        var masses = 0
        for start in 0..<(W * H) where land[start] == 1 && label[start] < 0 {
            var st = [start]; label[start] = Int32(masses); var n = 0
            while let k = st.popLast() {
                n += 1
                let i = k % W, j = k / W
                for q in [i > 0 ? k - 1 : -1, i < W - 1 ? k + 1 : -1, j > 0 ? k - W : -1, j < H - 1 ? k + W : -1] where q >= 0 && land[q] == 1 && label[q] < 0 {
                    label[q] = Int32(masses); st.append(q)
                }
            }
            masses += 1
        }
        for m in 0..<masses {
            let d = edt(label.map { $0 == Int32(m) }, w: W, h: H)
            for k in 0..<(W * H) {
                if d[k] < nearest1[k] { nearest2[k] = nearest1[k]; nearest1[k] = d[k] } else if d[k] < nearest2[k] { nearest2[k] = d[k] }
            }
        }
        print("[shape] \(masses) landmasses kept apart by \(Int(channel * Float(cell))) m")
    }
    // Under the bridges: wherever a bridge crossed the sea, the sea stays under it, `r` metres either side (the new
    // shores come no nearer its span than its ends).
    var wet = [Bool](repeating: false, count: W * H)
    for l in (job["wet"] as? [[String: Any]] ?? []) {
        let p = pts(l["points"]), r = (l["r"] as? Double) ?? 40
        let ri = Int((r / cell).rounded(.up))
        for k in 0..<max(p.count - 1, 1) {
            let a = p[k], b = p[min(k + 1, p.count - 1)]
            let n = max(Int(hypot(b.x - a.x, b.y - a.y) / (cell * 0.5)), 1)
            for t in 0...n {
                let x = a.x + (b.x - a.x) * Double(t) / Double(n), y = a.y + (b.y - a.y) * Double(t) / Double(n)
                let ci = Int(((x - o[0]) / cell).rounded()), cj = Int(((y - o[1]) / cell).rounded())
                for dj in -ri...ri { for di in -ri...ri where Double(di * di + dj * dj) * cell * cell <= r * r {
                    let i = ci + di, j = cj + dj
                    if i >= 0, j >= 0, i < W, j < H, old.v[j * W + i] < -0.5 { wet[j * W + i] = true }
                } }
            }
        }
    }
    var isLand = [Bool](repeating: false, count: W * H)
    for k in 0..<(W * H) {
        let grows = land[k] == 0 && f.v[k] > 0 && nearest2[k] - nearest1[k] < channel
        isLand[k] = ((f.v[k] > 0 && !grows) || isle.v[k] > 0) && !wet[k]
    }
    var sea = [Bool](repeating: false, count: W * H)
    var stack: [Int] = []
    for i in 0..<W { stack.append(i); stack.append((H - 1) * W + i) }
    for j in 0..<H { stack.append(j * W); stack.append(j * W + W - 1) }
    while let k = stack.popLast() {
        if sea[k] || isLand[k] { continue }
        sea[k] = true
        let i = k % W, j = k / W
        if i > 0 { stack.append(k - 1) }; if i < W - 1 { stack.append(k + 1) }
        if j > 0 { stack.append(k - W) }; if j < H - 1 { stack.append(k + W) }
    }
    for k in 0..<(W * H) where !sea[k] { isLand[k] = true }
    // No slivers: land thinner than about 30 m along the shore is opened away (an islet, a new island and an old islet
    // stay whatever their size), then specks under 1,500 m² go.
    do {
        let r = 2
        var thin = isLand
        for j in 0..<H { for i in 0..<W where isLand[j * W + i] {
            var all = true
            outer: for dj in -r...r { for di in -r...r where di * di + dj * dj <= r * r {
                let ii = i + di, jj = j + dj
                if ii < 0 || jj < 0 || ii >= W || jj >= H || !isLand[jj * W + ii] { all = false; break outer }
            } }
            thin[j * W + i] = all
        } }
        var opened = thin
        for j in 0..<H { for i in 0..<W where thin[j * W + i] {
            for dj in -r...r { for di in -r...r where di * di + dj * dj <= r * r {
                let ii = i + di, jj = j + dj
                if ii >= 0, jj >= 0, ii < W, jj < H { opened[jj * W + ii] = true }
            } }
        } }
        for k in 0..<(W * H) where isLand[k] && !opened[k] {
            let protectedCell = isle.v[k] > 0 || (land[k] == 0 && old.v[k] > -0.5 && sd.v[k] < -160)
            if !protectedCell { isLand[k] = false }
        }
        // Specks.
        var label = [Int32](repeating: -1, count: W * H)
        var next: Int32 = 0
        for start in 0..<(W * H) where isLand[start] && label[start] < 0 {
            var cells: [Int] = []
            var st = [start]; label[start] = next
            while let k = st.popLast() {
                cells.append(k)
                let i = k % W, j = k / W
                for n in [i > 0 ? k - 1 : -1, i < W - 1 ? k + 1 : -1, j > 0 ? k - W : -1, j < H - 1 ? k + W : -1] where n >= 0 && isLand[n] && label[n] < 0 {
                    label[n] = next; st.append(n)
                }
            }
            next += 1
            if Double(cells.count) * cell * cell < 1500 && !cells.contains(where: { land[$0] == 0 && old.v[$0] > -0.5 && sd.v[$0] < -160 }) {
                for k in cells { isLand[k] = false }
            }
        }
        var water = [Bool](repeating: false, count: W * H)
        for k in 0..<(W * H) { water[k] = !isLand[k] }
        sea = water
    }
    let toShoreSea = edt(isLand, w: W, h: H)            // cells: at sea, how far to the new land
    let toShoreLand = edt(sea, w: W, h: H)              // cells: on land, how far to the new sea
    // 4. The heights: the land comes down to the water over a fade that's long on high ground and short on the rocky
    // points (cliffs); the sea bed shelves away from the new shore and joins the old bed further out.
    let beach = Float(job["beach"] as? Double ?? 0.6)
    for k in 0..<(W * H) {
        let i = k % W, j = k / W
        if isLand[k] {
            let d = toShoreLand[k] * Float(cell)
            let fromIsle = isle.v[k] > 0 && isle.v[k] >= f.v[k]
            let L = fromIsle ? max(isleH.v[k], natural.v[k] * 0.15 + isleH.v[k] * 0.85) : natural.v[k]
            let fade = mix(140 + 0.55 * max(L, 0), 22 + 0.15 * max(L, 0), rocky.v[k] * sstep(18, 60, L))
            let e = sstep(0, 1, d / fade)
            out.v[k] = max(beach + (max(L, beach) - beach) * e, beach * min(d / 8, 1) + 0.25)
        } else {
            let s = toShoreSea[k] * Float(cell)
            let x = Float(natural.x(i)), y = Float(natural.y(j))
            let shelf = 170 + 430 * sstep(-0.4, 0.45, fbm(x / 1700, y / 1700, 91, octaves: 2))
            var bed = -0.35 - 2.2 * sstep(0, 90, s) - 4.4 * sstep(90, shelf, s) - 36 * sstep(shelf * 0.9, shelf * 1.9, s)
            let bar = ridged(x / 760, y / 760, 92, octaves: 2)
            bed = mix(bed, -0.8, sstep(0.66, 0.84, bar) * sstep(40, 110, s) * (1 - sstep(shelf * 0.8, shelf * 1.2, s)))
            if land[k] == 0 && old.v[k] > -0.5 && s > 120 && sd.v[k] < -160 {
                out.v[k] = old.v[k]                 // an islet the old grid raised out of the sea: it stays
            } else {
                out.v[k] = min(mix(bed, min(old.v[k], -0.35), sstep(1400, 2400, s)), -0.35)
            }
            _ = i; _ = j
        }
    }
    // The grid's own edge: beyond it the ground keeps the edge's height, so the sea bed falls to deep water over the
    // last `edge` metres, or a shelf that reached the edge would run on out to sea as a band of shallows.
    let edge = Float(job["edge"] as? Double ?? 500)
    for k in 0..<(W * H) where !isLand[k] {
        let i = k % W, j = k / W
        let d = Float(min(min(i, W - 1 - i), min(j, H - 1 - j))) * Float(cell)
        guard d < edge else { continue }
        let deep = min(old.v[k], out.v[k], -44)
        out.v[k] = mix(out.v[k], deep, 1 - sstep(0, edge, d))
    }
    print(String(format: "[shape] the new shore in %.1f s", Date().timeIntervalSince(t0)))

    // 5. The lake basins: each lake's ground lowered into a basin round its skeleton (a body and arms up its valleys),
    // ragged, so the shore is the ground's own contour at the lake's level.
    var lakeOut: [[String: Any]] = []
    for spec in (job["lakes"] as? [[String: Any]] ?? []) {
        let level = Float(spec["level"] as! Double), depth = Float(spec["depth"] as? Double ?? 8)
        let bones = (spec["bones"] as! [[String: Any]]).map { (a: pts([$0["a"]!]).first!, b: pts([$0["b"]!]).first!, r: $0["r"] as! Double) }
        let seed = UInt32(spec["seed"] as? Int ?? 5), ragged = Float(spec["ragged"] as? Double ?? 0.3)
        var lo = (x: Double.infinity, y: Double.infinity), hi = (x: -Double.infinity, y: -Double.infinity)
        for b in bones { for p in [b.a, b.b] { lo.x = min(lo.x, p.x - b.r * 2.5); lo.y = min(lo.y, p.y - b.r * 2.5); hi.x = max(hi.x, p.x + b.r * 2.5); hi.y = max(hi.y, p.y + b.r * 2.5) } }
        let i0 = max(Int((lo.x - o[0]) / cell), 1), i1 = min(Int((hi.x - o[0]) / cell), W - 2)
        let j0 = max(Int((lo.y - o[1]) / cell), 1), j1 = min(Int((hi.y - o[1]) / cell), H - 2)
        for j in j0...j1 {
            for i in i0...i1 {
                let x = natural.x(i), y = natural.y(j)
                var t: Double = 9
                for b in bones {
                    let abx = b.b.x - b.a.x, aby = b.b.y - b.a.y
                    let u = clamp(((x - b.a.x) * abx + (y - b.a.y) * aby) / max(abx * abx + aby * aby, 1e-9), 0, 1)
                    let d = hypot(x - (b.a.x + abx * u), y - (b.a.y + aby * u))
                    t = min(t, d / b.r)
                }
                let fx = Float(x), fy = Float(y)
                let tt = Float(t) * (1 + ragged * fbm(fx / 210, fy / 210, seed, octaves: 3)) + 0.08 * noise(fx / 50, fy / 50, seed &+ 3)
                guard tt < 1.6 else { continue }
                let k = j * W + i
                // Inside (tt < 1) the bed, below the level; round it the ground eases down to 2 m above the water.
                let bed = level - depth * sstep(0, 0.9, 1 - tt)
                let rim = level + 2 + max(out.v[k] - level - 2, 0) * sstep(1, 1.6, tt)
                out.v[k] = tt < 1 ? min(out.v[k], mix(level - 0.6, bed, sstep(0.75, 1, 1 - tt) + 0.2)) : min(out.v[k], rim)
            }
        }
        // The shore: the contour at 1.8 m above the water round the basin (the ground at the shore is that much above
        // it, as the engine wants), the ring round the lake's first bone.
        let rings = contours(out, level: level + 1.8, where: { i, j in i >= i0 && i <= i1 && j >= j0 && j <= j1 })
        let c0 = bones[0].a
        // The lake's ring is round the low side: the other way from a ring round high ground.
        let lakeRings = rings.filter { area($0) > 0 }.filter { r in
            var inside = false
            for k in 0..<r.count { let a = r[k], b = r[(k + 1) % r.count]; if (a.y > c0.y) != (b.y > c0.y), c0.x < a.x + (c0.y - a.y) / (b.y - a.y) * (b.x - a.x) { inside.toggle() } }
            return inside
        }
        if let ring = lakeRings.max(by: { abs(area($0)) < abs(area($1)) }) {
            let simple = simplify(ring, spec["tolerance"] as? Double ?? 2.5)
            lakeOut.append(["name": spec["name"]!, "level": Double(level), "points": simple.map { [($0.x * 10).rounded() / 10, ($0.y * 10).rounded() / 10] },
                            "area": abs(area(ring))])
            print(String(format: "[shape] lake %@: %d points, %.2f km²", spec["name"] as! String, simple.count, abs(area(ring)) / 1e6))
        } else {
            print("[shape] lake \(spec["name"]!): no shore found round its first bone")
        }
    }

    // 6. Water's work: droplets run down the land, carrying and dropping silt, cutting gullies down the slopes and
    // laying fans at their feet (away from the kept places and the lakes' water).
    if let e = job["erosion"] as? [String: Double] {
        var mask = [Bool](repeating: false, count: W * H)
        for k in 0..<(W * H) { mask[k] = isLand[k] && fromKeep[k] * Float(cell) > keepBlend && out.v[k] > 1.5 }
        erode(&out, mask: mask, droplets: Int(e["droplets"] ?? 300_000), seed: UInt64(e["seed"] ?? 11), strength: Float(e["strength"] ?? 1))
        print(String(format: "[shape] erosion done at %.1f s", Date().timeIntervalSince(t0)))
    }

    // 7. The kept places as they are, blended in over the margin: the old grid, with the engine's roughness laid on it
    // (`rough`, when given: the map doesn't ask the engine for it, so the grid carries it).
    let rough = (job["rough"] as? String).map { Grid($0, w: W, h: H, ox: o[0], oy: o[1], cell: cell) }
    for k in 0..<(W * H) {
        let d = fromKeep[k] * Float(cell)
        if d < keepBlend { out.v[k] = mix(old.v[k] + (rough?.v[k] ?? 0), out.v[k], sstep(0, keepBlend, d)) }
    }
    out.write(job["out"] as! String)
    // 8. The new shores: the contour at the water's level (rings round land, anticlockwise), outside the kept places.
    let allRings = contours(out, level: 0.15, where: { _, _ in true })
    print("[shape] \(allRings.count) rings at the shore, areas \(allRings.map { Int(area($0) / 1000) }.sorted().suffix(6)) … \(allRings.map { Int(area($0) / 1000) }.sorted().prefix(4)) thousand m²")
    let shoreRings = allRings.filter { area($0) < 0 }   // (y runs south: a ring round land has a negative area)
    let minArea = job["islandArea"] as? Double ?? 2000
    let kept = shoreRings.filter { abs(area($0)) >= minArea }.map { simplify($0, job["tolerance"] as? Double ?? 3) }
    for r in kept.sorted(by: { abs(area($0)) > abs(area($1)) }) {
        var per = 0.0
        for k in 0..<r.count { per += hypot(r[(k + 1) % r.count].x - r[k].x, r[(k + 1) % r.count].y - r[k].y) }
        let a = abs(area(r))
        print(String(format: "[shape]   shore round %.2f km², %.1f km long, wiggle %.2f, %d points", a / 1e6, per / 1000, per / (2 * (Double.pi * a).squareRoot()), r.count))
    }
    let json: [String: Any] = ["coasts": kept.map { r in r.map { [($0.x * 10).rounded() / 10, ($0.y * 10).rounded() / 10] } }, "lakes": lakeOut]
    let d = try! JSONSerialization.data(withJSONObject: json)
    FileManager.default.createFile(atPath: job["shores"] as! String, contents: d)
    print(String(format: "[shape] %d shores (%d points), %.1f s in all", kept.count, kept.reduce(0) { $0 + $1.count }, Date().timeIntervalSince(t0)))
}

/// Hydraulic erosion by droplets (each picks up silt where it speeds downhill and drops it where it slows), on the
/// cells `mask` allows.
func erode(_ g: inout Grid, mask: [Bool], droplets: Int, seed: UInt64, strength: Float) {
    let W = g.w, H = g.h
    var rng = seed &* 0x9E3779B97F4A7C15 | 1
    func rand() -> Float { rng ^= rng << 13; rng ^= rng >> 7; rng ^= rng << 17; return Float(rng % 1_000_000) / 1_000_000 }
    let inertia: Float = 0.08, capacity: Float = 5.5 * strength, minSlope: Float = 0.01, deposit: Float = 0.25, erodeK: Float = 0.3 * strength
    let evaporate: Float = 0.015, gravity: Float = 4, maxSteps = 90, radius = 2
    // Brush weights round a point.
    var brush: [(Int, Int, Float)] = []
    var tot: Float = 0
    for dj in -radius...radius { for di in -radius...radius {
        let d = Float(di * di + dj * dj).squareRoot()
        if d <= Float(radius) { let wgt = 1 - d / Float(radius); brush.append((di, dj, wgt)); tot += wgt }
    } }
    brush = brush.map { ($0.0, $0.1, $0.2 / tot) }
    let cellM = Float(g.cell)
    func heightGrad(_ x: Float, _ y: Float) -> (Float, Float, Float) {
        let i = Int(x), j = Int(y), u = x - Float(i), v = y - Float(j)
        let a = g[i, j], b = g[i + 1, j], c = g[i, j + 1], d = g[i + 1, j + 1]
        let gx = ((b - a) * (1 - v) + (d - c) * v) / cellM, gy = ((c - a) * (1 - u) + (d - b) * u) / cellM
        return (a * (1 - u) * (1 - v) + b * u * (1 - v) + c * (1 - u) * v + d * u * v, gx, gy)
    }
    var used = 0, tries = 0
    while used < droplets && tries < droplets * 20 {
        tries += 1
        var x = rand() * Float(W - 3) + 1, y = rand() * Float(H - 3) + 1
        guard mask[Int(y) * W + Int(x)] else { continue }
        used += 1
        var dx: Float = 0, dy: Float = 0, speed: Float = 1, water: Float = 1, silt: Float = 0
        for _ in 0..<maxSteps {
            let i = Int(x), j = Int(y)
            guard i >= 1, j >= 1, i < W - 2, j < H - 2, mask[j * W + i] else { break }
            let (h0, gx, gy) = heightGrad(x, y)
            dx = dx * inertia - gx * (1 - inertia); dy = dy * inertia - gy * (1 - inertia)
            let len = (dx * dx + dy * dy).squareRoot()
            if len < 1e-6 { break }
            dx /= len; dy /= len
            let nx = x + dx, ny = y + dy
            guard nx >= 1, ny >= 1, nx < Float(W - 2), ny < Float(H - 2) else { break }
            let (h1, _, _) = heightGrad(nx, ny)
            let dh = h1 - h0
            let cap = max(-dh / cellM, minSlope) * speed * water * capacity
            if silt > cap || dh > 0 {
                let drop = dh > 0 ? min(dh, silt) : (silt - cap) * deposit
                silt -= drop
                let u = x - Float(i), v = y - Float(j)
                g[i, j] += drop * (1 - u) * (1 - v); g[i + 1, j] += drop * u * (1 - v)
                g[i, j + 1] += drop * (1 - u) * v; g[i + 1, j + 1] += drop * u * v
            } else {
                let take = min((cap - silt) * erodeK, -dh)
                for (di, dj, wgt) in brush {
                    let ii = i + di, jj = j + dj
                    guard ii >= 0, jj >= 0, ii < W, jj < H, mask[jj * W + ii] else { continue }
                    let t = min(take * wgt, max(g[ii, jj] - 0.5, 0))
                    g[ii, jj] -= t; silt += t
                }
            }
            speed = (max(speed * speed + dh * -gravity / cellM * 8, 0)).squareRoot()
            water *= 1 - evaporate
            x = nx; y = ny
        }
    }
    print("[erode] \(used) droplets")
}


// MARK: - Roads

/// Lays roads over the ground, each the least effort from its start to its end through its waypoints: every step's
/// gradient costs (beyond its kind's easy gradient) and is capped, the ground across it costs (a road on a side slope is
/// a ledge), and every turn costs, a hairpin most, so a road sweeps where its kind sweeps, climbs a wall in a few long
/// switchbacks and runs straight only where the ground lets it. Water, the lakes, the landmarks and the roads already
/// laid are kept clear of. Roads are laid in the job's order, each one keeping off those before it.
func route(_ job: [String: Any]) {
    let W = job["w"] as! Int, H = job["h"] as! Int
    let o = job["origin"] as! [Double], cell = job["cell"] as! Double
    let full = Grid(job["ground"] as! String, w: W, h: H, ox: o[0], oy: o[1], cell: cell)
    let step = job["step"] as? Int ?? 2
    let sc = cell * Double(step)
    let SW = W / step, SH = H / step
    // The ground the search sees: smoothed over ~30 m (a road is cut and filled through the small bumps).
    let soft = blur(full, 2)
    var g = Grid(w: SW, h: SH, ox: o[0], oy: o[1], cell: sc)
    for j in 0..<SH { for i in 0..<SW { g[i, j] = soft[i * step, j * step] } }
    // Where no road may go: the sea and its edge, the lakes and their 18 m, the landmarks' ground.
    var blocked = [Bool](repeating: false, count: SW * SH)
    let seaEdge = Float(job["seaEdge"] as? Double ?? 0.9)
    var sea = [Bool](repeating: false, count: SW * SH)
    for k in 0..<(SW * SH) { sea[k] = g.v[k] < seaEdge }
    var lakeMask = [UInt8](repeating: 0, count: SW * SH)
    for r in (job["lakes"] as? [Any] ?? []) { fill(pts(r), g, &lakeMask, value: 1) }
    let toLake = edt(lakeMask.map { $0 == 1 }, w: SW, h: SH)
    let toSea = edt(sea, w: SW, h: SH)
    for k in 0..<(SW * SH) where sea[k] || toLake[k] * Float(sc) < 18 || toSea[k] * Float(sc) < 10 { blocked[k] = true }
    for c in (job["avoid"] as? [[String: Any]] ?? []) {
        let p = pts([c["at"]!]).first!, r = c["r"] as! Double
        let i0 = max(Int((p.x - r - o[0]) / sc), 0), i1 = min(Int((p.x + r - o[0]) / sc), SW - 1)
        let j0 = max(Int((p.y - r - o[1]) / sc), 0), j1 = min(Int((p.y + r - o[1]) / sc), SH - 1)
        if i0 <= i1 && j0 <= j1 { for j in j0...j1 { for i in i0...i1 where hypot(g.x(i) - p.x, g.y(j) - p.y) < r { blocked[j * SW + i] = true } } }
    }
    // The roads already there (kept ones), as cells taken; each road laid joins them.
    var taken = [Bool](repeating: false, count: SW * SH)
    func mark(_ line: [Pt]) {
        for k in 0..<max(line.count - 1, 1) {
            let a = line[k], b = line[min(k + 1, line.count - 1)]
            let n = max(Int(hypot(b.x - a.x, b.y - a.y) / (sc * 0.5)), 1)
            for t in 0...n {
                let x = a.x + (b.x - a.x) * Double(t) / Double(n), y = a.y + (b.y - a.y) * Double(t) / Double(n)
                let i = Int(((x - o[0]) / sc).rounded()), j = Int(((y - o[1]) / sc).rounded())
                if i >= 0, j >= 0, i < SW, j < SH { taken[j * SW + i] = true }
            }
        }
    }
    for r in (job["kept"] as? [Any] ?? []) { mark(pts(r)) }
    var toTaken = edt(taken, w: SW, h: SH)
    var moves: [(Int, Int, Double)] = []
    for dx in -2...2 { for dy in -2...2 where (dx, dy) != (0, 0) && gcd(abs(dx), abs(dy)) == 1 { moves.append((dx, dy, hypot(Double(dx), Double(dy)) * sc)) } }
    let heads = moves.map { atan2(Double($0.1), Double($0.0)) }
    var out: [[String: Any]] = []
    let t0 = Date()
    for spec in (job["roads"] as! [[String: Any]]) {
        let name = spec["name"] as! String
        let way = pts(spec["way"])
        let target = spec["target"] as? Double ?? 0.06, limit = spec["limit"] as? Double ?? 0.12
        let turnK = spec["turn"] as? Double ?? 120, hairpin = spec["hairpin"] as? Double ?? 450
        let side = spec["side"] as? Double ?? 1.2
        let shore = spec["shore"] as? [String: Double]
        let wander = spec["wander"] as? Double ?? 0.2
        let seed = UInt32(truncatingIfNeeded: name.hashValue & 0xFFFF) &+ 401
        let margin0 = spec["margin"] as? Double ?? 700
      var attempt = 0
      var done = false
      while !done && attempt < 3 {
        let margin = margin0 * Double(1 + attempt)
        let limit = limit + 0.02 * Double(attempt)
        attempt += 1
        var turn = [[Double]](repeating: [Double](repeating: 0, count: moves.count), count: moves.count)
        for a in 0..<moves.count { for b in 0..<moves.count {
            let t = abs(remainder(heads[b] - heads[a], 2 * .pi))
            turn[a][b] = turnK * pow(t / .pi, 2) + (t > 100 * .pi / 180 ? hairpin : 0) + (t > 150 * .pi / 180 ? 1e6 : 0)
        } }
        var path: [Pt] = []
        var heading = -1
        var failed = false
        for leg in 0..<(way.count - 1) {
            let a = way[leg], b = way[leg + 1]
            let ai = clamp(Int(((a.x - o[0]) / sc).rounded()), 1, SW - 2), aj = clamp(Int(((a.y - o[1]) / sc).rounded()), 1, SH - 2)
            let bi = clamp(Int(((b.x - o[0]) / sc).rounded()), 1, SW - 2), bj = clamp(Int(((b.y - o[1]) / sc).rounded()), 1, SH - 2)
            let x0 = max(min(ai, bi) - Int(margin / sc), 1), x1 = min(max(ai, bi) + Int(margin / sc), SW - 2)
            let y0 = max(min(aj, bj) - Int(margin / sc), 1), y1 = min(max(aj, bj) + Int(margin / sc), SH - 2)
            let bw = x1 - x0 + 1, nm = moves.count
            let bh = y1 - y0 + 1
            var dist = [Double](repeating: .infinity, count: bw * bh * (nm + 1))
            var prev = [Int32](repeating: -1, count: bw * bh * (nm + 1))
            func sid(_ i: Int, _ j: Int, _ h: Int) -> Int { ((j - y0) * bw + (i - x0)) * (nm + 1) + (h + 1) }
            var heap = Heap()
            let s0 = sid(ai, aj, heading)
            dist[s0] = 0
            heap.push(0, s0)
            var end = -1
            func nearEnds(_ i: Int, _ j: Int) -> Bool {
                let x = g.x(i), y = g.y(j)
                return hypot(x - way[0].x, y - way[0].y) < 90 || hypot(x - way.last!.x, y - way.last!.y) < 90
                    || hypot(x - a.x, y - a.y) < 60 || hypot(x - b.x, y - b.y) < 60
            }
            while let (_, u) = heap.pop() {
                let h = u % (nm + 1) - 1, c = u / (nm + 1)
                let i = c % bw + x0, j = c / bw + y0
                let du = dist[u]
                if i == bi && j == bj { end = u; break }
                let zu = g[i, j]
                for (k, m) in moves.enumerated() {
                    let vi = i + m.0, vj = j + m.1
                    guard vi >= x0, vi <= x1, vj >= y0, vj <= y1 else { continue }
                    let kk = vj * SW + vi
                    let endish = nearEnds(vi, vj)
                    if blocked[kk] && !endish { continue }
                    let near = toTaken[kk] * Float(sc)
                    if near < 22 && !endish { continue }
                    let gr = Double(abs(g[vi, vj] - zu)) / m.2
                    if gr > limit && !endish { continue }
                    let nx = -Double(m.1), ny = Double(m.0), nl = hypot(nx, ny)
                    let si = clamp(Int((Double(i) + nx / nl).rounded()), 0, SW - 1), sj = clamp(Int((Double(j) + ny / nl).rounded()), 0, SH - 1)
                    let cross = min(Double(abs(g[si, sj] - zu)) / sc, 1)
                    // A wander over the ground (the small rises, a field's edge, a stream), so a road on even ground
                    // still bends now and then rather than running ruler-straight.
                    let wx = Float(g.x(vi)), wy = Float(g.y(vj))
                    let w = Double(fbm(wx / 140, wy / 140, 977, octaves: 2) + 0.5 * fbm(wx / 55, wy / 55, 978, octaves: 1))
                    var cost = m.2 * (1 + pow(gr / target, 2) * 1.5 + cross * side) * (1 + wander * w)
                    if near < 60 && !endish { cost *= 1 + 3.5 * Double(1 - sstep(22, 60, near)) }
                    if let sh = shore {
                        let edge = sh["lake"] != nil ? Double(toLake[kk] * Float(sc)) : Double(toSea[kk] * Float(sc))
                        cost *= 1 + max(edge - (sh["setback"] ?? 40), 0) / 100 * (sh["pull"] ?? 1)
                    }
                    if h >= 0 { cost += turn[h][k] }
                    let v = sid(vi, vj, k)
                    let nd = du + cost
                    if nd < dist[v] {
                        dist[v] = nd; prev[v] = Int32(u)
                        heap.push(nd + hypot(Double(vi - bi), Double(vj - bj)) * sc, v)
                    }
                }
            }
            if end < 0 { print("[route] \(name): no way from \(a) to \(b)"); failed = true; break }
            var cells: [Int] = []
            var u = end
            while u >= 0 { cells.append(u); u = Int(prev[u]) }
            cells.reverse()
            heading = end % (nm + 1) - 1
            let legPts = cells.map { c -> Pt in let cc = c / (nm + 1); return (g.x(cc % bw + x0), g.y(cc / bw + y0)) }
            path += path.isEmpty ? legPts : Array(legPts.dropFirst())
        }
        if failed {
            if attempt < 3 { print("[route] \(name): again, wider and up to \(Int((limit + 0.02) * 100))%"); continue }
            out.append(["name": name, "failed": true]); done = true; continue
        }
        done = true
        path[0] = way[0]; path[path.count - 1] = way.last!
        mark(path)
        toTaken = edt(taken, w: SW, h: SH)
        var len = 0.0
        for k in 1..<path.count { len += hypot(path[k].x - path[k - 1].x, path[k].y - path[k - 1].y) }
        out.append(["name": name, "points": path.map { [$0.x, $0.y] }])
        print(String(format: "[route] %@: %.1f km (%.0f s)", name, len / 1000, Date().timeIntervalSince(t0)))
      }
    }
    let d = try! JSONSerialization.data(withJSONObject: ["roads": out])
    FileManager.default.createFile(atPath: job["out"] as! String, contents: d)
}

func gcd(_ a: Int, _ b: Int) -> Int { b == 0 ? a : gcd(b, a % b) }

/// A binary min-heap of (priority, state).
struct Heap {
    var p: [Double] = [], s: [Int] = []
    mutating func push(_ pr: Double, _ st: Int) {
        p.append(pr); s.append(st)
        var i = p.count - 1
        while i > 0 { let up = (i - 1) / 2; if p[up] <= p[i] { break }; p.swapAt(up, i); s.swapAt(up, i); i = up }
    }
    mutating func pop() -> (Double, Int)? {
        guard !p.isEmpty else { return nil }
        let top = (p[0], s[0])
        let lp = p.removeLast(), ls = s.removeLast()
        if !p.isEmpty {
            p[0] = lp; s[0] = ls
            var i = 0
            while true {
                let l = 2 * i + 1, r = l + 1
                var m = i
                if l < p.count && p[l] < p[m] { m = l }
                if r < p.count && p[r] < p[m] { m = r }
                if m == i { break }
                p.swapAt(m, i); s.swapAt(m, i); i = m
            }
        }
        return top
    }
}

// MARK: - Pressing the roads in

/// The roads pressed into the ground, as the engine meets them: within 8 m of a road's middle the ground is the road's
/// height, and the difference eases out over a bank three times as long as it is high (30 to 150 m). Bridges and
/// tunnels aren't given (the water and the hill stay).
func press(_ job: [String: Any]) {
    let W = job["w"] as! Int, H = job["h"] as! Int
    let o = job["origin"] as! [Double], cell = job["cell"] as! Double
    var g = Grid(job["ground"] as! String, w: W, h: H, ox: o[0], oy: o[1], cell: cell)
    var near = [Float](repeating: .infinity, count: W * H)
    var height = [Float](repeating: 0, count: W * H)
    // How far out the ground is level with the nearest road (8 m; a village's street, its `flat`: the houses' plots).
    var level = [Float](repeating: 8, count: W * H)
    let reach: Double = 30 + 150
    for r in (job["roads"] as! [[String: Any]]) {
        let line = (r["points"] as! [[Double]])
        let flat = Float(r["flat"] as? Double ?? 8)
        for k in 0..<(line.count - 1) {
            let a = line[k], b = line[k + 1]
            let n = max(Int(hypot(b[0] - a[0], b[1] - a[1]) / 4), 1)
            for t in 0...n {
                let f = Double(t) / Double(n)
                let x = a[0] + (b[0] - a[0]) * f, y = a[1] + (b[1] - a[1]) * f, hr = Float(a[2] + (b[2] - a[2]) * f)
                let ci = (x - o[0]) / cell, cj = (y - o[1]) / cell
                let rr = Int(reach / cell) + 1
                guard Int(cj) + rr + 1 >= 0, Int(cj) - rr < H, Int(ci) + rr + 1 >= 0, Int(ci) - rr < W else { continue }
                for jj in max(Int(cj) - rr, 0)...min(Int(cj) + rr + 1, H - 1) {
                    let dy = g.y(jj) - y
                    if abs(dy) > reach { continue }
                    for ii in max(Int(ci) - rr, 0)...min(Int(ci) + rr + 1, W - 1) {
                        let dx = g.x(ii) - x
                        let dd = Float(dx * dx + dy * dy)
                        if dd > Float(reach * reach) { continue }
                        let c = jj * W + ii
                        // Where two roads cross at different heights (a flyover), the ground is the lower road's: the
                        // upper crosses on its deck.
                        if dd < 64 && near[c] < 64 && abs(hr - height[c]) > 4 {
                            if hr < height[c] { near[c] = dd; height[c] = hr; level[c] = flat }
                        } else if dd < near[c] { near[c] = dd; height[c] = hr; level[c] = flat }
                    }
                }
            }
        }
    }
    var met = 0, worst: Float = 0
    for c in 0..<(W * H) where near[c].isFinite {
        let d = near[c].squareRoot(), gh = g.v[c], hr = height[c]
        let bank = min(max(3 * abs(hr - gh), 30), 150)
        // (A village's level ground stops at the water: the sea and the lakes beside its street stay as they are.)
        let lv: Float = gh > 0.5 ? level[c] : 8
        let wgt: Float = d <= lv ? 1 : (d < lv + bank ? 1 - sstep(0, 1, (d - lv) / bank) : 0)
        if wgt > 0 { g.v[c] = gh + (hr - gh) * wgt; met += 1; if d < 8 { worst = max(worst, abs(hr - gh)) } }
    }
    g.write(job["out"] as! String)
    print(String(format: "[press] %d cells meet a road; the deepest cut or fill under a road %.1f m", met, worst))
}

// MARK: - Preview

/// A picture of a grid: hill-shaded, coloured by height (sea blue, lowland green, high ground brown and grey, snow),
/// every `step` cells a pixel, with lines over it (`lines`: [{points, colour [r,g,b], width}]), as a 24-bit BMP.
func preview(_ job: [String: Any]) {
    let W = job["w"] as! Int, H = job["h"] as! Int
    let o = job["origin"] as! [Double], cell = job["cell"] as! Double
    let g = Grid(job["grid"] as! String, w: W, h: H, ox: o[0], oy: o[1], cell: cell)
    let box = job["box"] as? [Double] ?? [o[0], o[1], o[0] + Double(W) * cell, o[1] + Double(H) * cell]
    let px = job["pixel"] as? Double ?? 16   // metres a pixel
    let PW = Int((box[2] - box[0]) / px), PH = Int((box[3] - box[1]) / px)
    var img = [UInt8](repeating: 0, count: PW * PH * 3)
    for y in 0..<PH {
        for x in 0..<PW {
            let mx = box[0] + (Double(x) + 0.5) * px, my = box[1] + (Double(y) + 0.5) * px
            let h = g.at(mx, my)
            let hx = g.at(mx + px, my) - g.at(mx - px, my), hy = g.at(mx, my + px) - g.at(mx, my - px)
            let nx = -hx / Float(2 * px) * 2, ny = -hy / Float(2 * px) * 2
            let shade = clamp((nx * -0.6 + ny * -0.6 + 1) / (nx * nx + ny * ny + 1).squareRoot() * 0.85, 0.25, 1.15)
            var c: (Float, Float, Float)
            if h < 0 { let t = sstep(-40, 0, h); c = (0.10 + 0.25 * t, 0.25 + 0.45 * t, 0.45 + 0.35 * t) }
            else if h < 60 { let t = h / 60; c = (0.45 + 0.1 * t, 0.62 - 0.05 * t, 0.32) }
            else if h < 400 { let t = (h - 60) / 340; c = (0.55 + 0.1 * t, 0.57 - 0.12 * t, 0.32 + 0.02 * t) }
            else if h < 900 { let t = (h - 400) / 500; c = (0.65 - 0.05 * t, 0.45 + 0.05 * t, 0.34 + 0.12 * t) }
            else { let t = min((h - 900) / 400, 1); c = (0.6 + 0.35 * t, 0.5 + 0.45 * t, 0.46 + 0.5 * t) }
            let s = h < 0 ? 1 : shade
            let k = (y * PW + x) * 3
            img[k] = UInt8(clamp(c.0 * s * 255, 0, 255)); img[k + 1] = UInt8(clamp(c.1 * s * 255, 0, 255)); img[k + 2] = UInt8(clamp(c.2 * s * 255, 0, 255))
        }
    }
    for line in (job["lines"] as? [[String: Any]] ?? []) {
        let p = pts(line["points"]), col = (line["colour"] as? [Int]) ?? [255, 255, 255], wd = line["width"] as? Double ?? 1
        let closed = line["closed"] as? Bool ?? false
        let n = closed ? p.count : p.count - 1
        guard n > 0 else { continue }
        for k in 0..<n {
            let a = p[k], b = p[(k + 1) % p.count]
            let L = max(hypot(b.x - a.x, b.y - a.y) / (px * 0.5), 1)
            for t in 0...Int(L) {
                let mx = a.x + (b.x - a.x) * Double(t) / L, my = a.y + (b.y - a.y) * Double(t) / L
                let cx = (mx - box[0]) / px, cy = (my - box[1]) / px
                let r = max(wd / 2, 0.5)
                for yy in Int(cy - r)...Int(cy + r) { for xx in Int(cx - r)...Int(cx + r) {
                    guard xx >= 0, yy >= 0, xx < PW, yy < PH else { continue }
                    let kk = (yy * PW + xx) * 3
                    img[kk] = UInt8(col[0]); img[kk + 1] = UInt8(col[1]); img[kk + 2] = UInt8(col[2])
                } }
            }
        }
    }
    // BMP, bottom-up rows padded to four bytes.
    let row = (PW * 3 + 3) & ~3
    var d = Data()
    func u32(_ v: Int) { var x = UInt32(v).littleEndian; d.append(Data(bytes: &x, count: 4)) }
    func u16(_ v: Int) { var x = UInt16(v).littleEndian; d.append(Data(bytes: &x, count: 2)) }
    d.append(contentsOf: [0x42, 0x4D]); u32(54 + row * PH); u32(0); u32(54)
    u32(40); u32(PW); u32(PH); u16(1); u16(24); u32(0); u32(row * PH); u32(2835); u32(2835); u32(0); u32(0)
    for y in (0..<PH).reversed() {
        var r = [UInt8](repeating: 0, count: row)
        for x in 0..<PW { let k = (y * PW + x) * 3; r[x * 3] = img[k + 2]; r[x * 3 + 1] = img[k + 1]; r[x * 3 + 2] = img[k] }
        d.append(contentsOf: r)
    }
    FileManager.default.createFile(atPath: job["out"] as! String, contents: d)
    print("[preview] \(PW) × \(PH)")
}

// MARK: - Main

let args = CommandLine.arguments
guard args.count >= 3, let data = FileManager.default.contents(atPath: args[2]),
      let job = try? JSONSerialization.jsonObject(with: data) as? [String: Any] else {
    print("land shape|route|press <job.json>"); exit(2)
}
switch args[1] {
case "shape": shape(job)
case "preview": preview(job)
case "route": route(job)
case "press": press(job)
default: print("unknown command \(args[1])"); exit(2)
}
