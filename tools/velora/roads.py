#!/usr/bin/env python3
"""Velora's route builder: turns a course's junctions into map.json's route over the island's roads (`route_json`,
`make_legs`, `route_path`…). It's a library for tools/velora/natural/natural.py, which lays the island's roads and
builds its courses (docs/velora-terrain.md in the app's repository), and for tools/velora/jezero.

It can also lay a design of its own, an earlier shape of the island over which natural.py's is laid: the Cima Corona
hairpin climb and its crest road, Isola Bianca's bridge, causeway and shore road, five connectors between roads that
pass without meeting, the Col du Géant after Alpe d'Huez (geant.py), and the routes that ride them. That would undo
natural.py's roads, so `main` runs only with --old-island. It reads and writes the pack's map.json
(Maps/velora/map.json), the island's one source: its road network, hills, regions and villages, and its routes.

The design adds to the roads map.json has (taking its own additions out first, so it can be rerun), with one exception:
the Col du Géant, whose old roads (G1-G2's heights, G2-G3, G3-G4, G4-G5) it replaces, moving G3 and G4, adding the col
(GC), and rewriting the two routes that ride them (geant in full, tour spliced: REWRITE, SPLICE).

    python3 tools/velora/roads.py --old-island            # rewrite Maps/velora/map.json
    python3 tools/velora/roads.py --old-island --check    # design report only (lengths, gradients, clearances), nothing written
    python3 tools/velora/roads.py --old-island --check --preview out.svg [x0 y0 x1 y1]   # draw the network (or a box of it), new roads in red

(BIKAR_VELORA_MAP points it at a copy, to try a change without touching the app's map.)

What it writes into map.json
  world.network   the junctions (nodes) and roads (a point every 20 m with its height); every other field of a road
                  (its `surface`) stays with it
  world.terrain   the hills it adds (and the Velora Alps' old ones the Col du Géant's replace)
  world.regions, world.villages   the ones it adds (each keeping any other fields it has: a region's `flavour`, a
                  village's `square`)
  routes          the new routes (ROUTES: each in place, or after the others the first time): points, legs, streets and
                  nodes worked out from the roads; and the Col du Géant's two old routes (REWRITE, SPLICE). Every other
                  field of a route stays as it is.
Other existing nodes, roads and routes are never touched, so their laps and physics hashes stay as they are: check
with `bikar maps` before and after.

To add a road: give it to ROADS below (ends, name, kind, the points it passes through, its heights), run with
--check until its gradients and clearances are right, then run for real. To add a route: add it to ROUTES (a path of
junctions, each step a road of the network). Keep every index unique and never reuse one.
"""
import json, math, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # its neighbours, under python3 -I too
import geant

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import mapjson  # noqa: E402  (tools/mapjson.py: map.json read and written as Bikar writes it)

MAP = os.environ.get("BIKAR_VELORA_MAP") or mapjson.pack("velora")
STEP = 20.0

# ---------------------------------------------------------------------------------------------------------------
# Geometry

def dist(a, b): return math.hypot(a[0] - b[0], a[1] - b[1])

def catmull(pts, per=24):
    """Centripetal Catmull-Rom through the points (open)."""
    n = len(pts)
    out = []
    def P(i): return pts[min(max(i, 0), n - 1)]
    for i in range(n - 1):
        p0, p1, p2, p3 = P(i - 1), P(i), P(i + 1), P(i + 2)
        if i == 0: p0 = (2 * p1[0] - p2[0], 2 * p1[1] - p2[1])
        if i == n - 2: p3 = (2 * p2[0] - p1[0], 2 * p2[1] - p1[1])
        t0 = 0.0
        t1 = t0 + max(dist(p0, p1), 1e-9) ** 0.5
        t2 = t1 + max(dist(p1, p2), 1e-9) ** 0.5
        t3 = t2 + max(dist(p2, p3), 1e-9) ** 0.5
        for k in range(per):
            t = t1 + (t2 - t1) * k / per
            def L(a, b, ta, tb): return (a[0] + (b[0] - a[0]) * (t - ta) / (tb - ta), a[1] + (b[1] - a[1]) * (t - ta) / (tb - ta))
            a1, a2, a3 = L(p0, p1, t0, t1), L(p1, p2, t1, t2), L(p2, p3, t2, t3)
            b1, b2 = L(a1, a2, t0, t2), L(a2, a3, t1, t3)
            out.append(L(b1, b2, t1, t2))
    out.append(pts[-1])
    return out

def cumulative(pts):
    cum = [0.0]
    for i in range(1, len(pts)): cum.append(cum[-1] + dist(pts[i], pts[i - 1]))
    return cum

def resample(pts, step=STEP, count=None):
    """Points evenly spaced along a line, first and last kept."""
    cum = cumulative(pts)
    total = cum[-1]
    n = count or max(int(round(total / step)), 1)
    out, j = [], 0
    for i in range(n + 1):
        s = total * i / n
        while j < len(cum) - 2 and cum[j + 1] < s: j += 1
        f = (s - cum[j]) / max(cum[j + 1] - cum[j], 1e-9)
        out.append((pts[j][0] + (pts[j + 1][0] - pts[j][0]) * f, pts[j][1] + (pts[j + 1][1] - pts[j][1]) * f))
    return out

def relax(pts, passes=1, pin=2):
    """A light smoothing that leaves the ends where they are."""
    p = list(pts)
    for _ in range(passes):
        q = list(p)
        for i in range(pin, len(p) - pin):
            q[i] = ((p[i - 1][0] + 2 * p[i][0] + p[i + 1][0]) / 4, (p[i - 1][1] + 2 * p[i][1] + p[i + 1][1]) / 4)
        p = q
    return p

def radius(a, b, c):
    cross = abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]))
    return 1e9 if cross < 1e-9 else dist(a, b) * dist(b, c) * dist(c, a) / (2 * cross)

def min_radius(pts, span=1):
    return min((radius(pts[i - span], pts[i], pts[i + span]) for i in range(span, len(pts) - span)), default=1e9)

def seg_dist(p, a, b):
    ab = (b[0] - a[0], b[1] - a[1])
    l2 = ab[0] ** 2 + ab[1] ** 2
    t = 0 if l2 < 1e-12 else min(max(((p[0] - a[0]) * ab[0] + (p[1] - a[1]) * ab[1]) / l2, 0), 1)
    return dist(p, (a[0] + ab[0] * t, a[1] + ab[1] * t))

def inside(p, ring):
    c, j = False, len(ring) - 1
    for i in range(len(ring)):
        a, b = ring[i], ring[j]
        if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < (b[0] - a[0]) * (p[1] - a[1]) / (b[1] - a[1]) + a[0]: c = not c
        j = i
    return c

def smooth(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)

def ramp(s, total, ease):
    """0…1 along a road: a steady gradient, eased in and out over `ease` metres at each end."""
    e = min(ease, total / 2 - 1e-6)
    # The gradient's shape is a trapezium of unit plateau; integrate it.
    area = total - e
    if s < e: v = s * s / (2 * e)
    elif s > total - e: v = area - (total - s) ** 2 / (2 * e)
    else: v = s - e / 2
    return v / area

def heights(pts, knots, ease=140):
    """Heights along a road from knots [(fraction, height)…]: between knots the gradient is steady, eased at each knot."""
    cum = cumulative(pts)
    total = cum[-1]
    out = []
    for s in cum:
        u = s / total
        k = 0
        while k < len(knots) - 2 and u > knots[k + 1][0]: k += 1
        (u0, h0), (u1, h1) = knots[k], knots[k + 1]
        span = (u1 - u0) * total
        out.append(h0 + (h1 - h0) * ramp((u - u0) * total, span, ease))
    return out

def pitches(pts, h0, h1, rel, ease=180):
    """Heights along a climb from `h0` to `h1` whose gradient changes by pitch: `rel` is [(fraction where the pitch ends,
    its steepness relative to the others)…]. The gradient eases in and out over `ease` metres at the ends and over
    about 160 m between pitches, and never falls to nothing on the way."""
    cum = cumulative(pts)
    total = cum[-1]
    def raw(s):
        u = s / total
        g = rel[-1][1]
        for end, r in rel:
            if u <= end: g = r; break
        return g * smooth(s / ease) * smooth((total - s) / ease)
    step = 10.0
    n = int(total / step) + 1
    g = [raw(min(i * step, total)) for i in range(n + 1)]
    sm = []
    for i in range(n + 1):
        lo, hi = max(i - 8, 0), min(i + 8, n)
        sm.append(sum(g[lo:hi + 1]) / (hi - lo + 1))
    acc = [0.0]
    for i in range(1, n + 1): acc.append(acc[-1] + (sm[i - 1] + sm[i]) / 2)
    out = []
    for s in cum:
        x = min(s / step, n - 1e-9)
        i = int(x)
        v = acc[i] + (acc[min(i + 1, n)] - acc[i]) * (x - i)
        out.append(h0 + (h1 - h0) * v / acc[-1])
    out[-1] = h1
    return out

# ---------------------------------------------------------------------------------------------------------------
# The climb: Cima Corona. A wall of hairpins above the Valley Road, north-south rungs stepping west up the mountain
# from the junction at G6, each pair of rungs closing to a hairpin at one end and opening at the other.

SUMMIT_HEIGHT = 668.0

def corona(nodes):
    g6 = nodes["G6"][:2]
    rungs = 13
    r = 24.0            # hairpin radius
    wide = 104.0        # between two rungs at their open end
    drift = (wide - 2 * r) / 2
    x_north = -2622.0   # the first rung's north end
    # Out of the junction heading west, then round to the south onto the first rung.
    path = catmull([g6, (g6[0] - 95, g6[1] - 12), (g6[0] - 195, g6[1] - 36), (g6[0] - 272, g6[1] - 40), (x_north + 8, g6[1] - 12)], per=10)
    ends = []
    for i in range(rungs):
        # Even rungs run south, odd rungs north; every rung drifts west along its length.
        yn = -404 + 26 * math.sin(i * 0.9 + 0.4) - 1.5 * i
        ys = -12 + 22 * math.sin(i * 1.3 + 1.0) + 3.0 * i
        south = i % 2 == 0
        xa = x_north - i * (drift + 2 * r)
        if i == 0: yn = g6[1] + 22
        xb = xa - drift
        a, b = ((xa, yn), (xb, ys)) if south else ((xa, ys), (xb, yn))
        ends.append((a, b, south))
    # A hairpin's two rung ends share their tip's latitude.
    for i in range(rungs - 1):
        a0, b0, s0 = ends[i]
        a1, b1, s1 = ends[i + 1]
        y = (b0[1] + a1[1]) / 2
        ends[i] = (a0, (b0[0], y), s0)
        ends[i + 1] = ((a1[0], y), b1, s1)
    for i, (a, b, south) in enumerate(ends):
        n = 14
        for k in range(n + 1):
            t = k / n
            bow = 5.0 * math.sin(math.pi * t) * (1 if i % 3 else -1)
            path.append((a[0] + (b[0] - a[0]) * t + bow, a[1] + (b[1] - a[1]) * t))
        if i < rungs - 1:
            # Round the end: a half circle from this rung's end to the next one's start, bulging away from the rungs.
            nxt = ends[i + 1][0]
            cx, cy = (b[0] + nxt[0]) / 2, b[1]
            rad = abs(b[0] - nxt[0]) / 2
            sign = 1 if south else -1
            for k in range(1, 12):
                ang = math.pi * k / 12
                path.append((cx + rad * math.cos(ang), cy + sign * rad * 1.15 * math.sin(ang)))
    # Off the last rung and round to the west: the summit.
    last = ends[-1][1]
    path += [(last[0] - 5, last[1] + 24), (last[0] - 26, last[1] + 44), (last[0] - 58, last[1] + 48), (last[0] - 92, last[1] + 38)]
    # (A point every 10 m, so the hairpins are round where the road is only drawn, not ridden.)
    return resample(relax(resample(path, 4.0), passes=6), 10.0)

def summit(nodes):
    p = corona(nodes)[-1]
    return (round(p[0], 1), round(p[1], 1))

# ---------------------------------------------------------------------------------------------------------------
# The design

NEW_NODES = {
    # id: (x, y, height)
    "CR": (0.0, 0.0, SUMMIT_HEIGHT),               # Cima Corona, the summit (placed by `corona`)
    "I1": (7040.0, 1560.0, 10.0),                  # Isola Bianca: where the bridge from the Corniche lands
    "I2": (7045.0, 2135.0, 8.0),                   # … where the causeway lands
    "I3": (7790.0, 1700.0, 9.0),                   # … Cala Bianca, the village on its seaward shore
}

def roads_design(nodes):
    """Every new road: (from, to, name, kind, points, height knots (or a function of the points), ease)."""
    N = lambda k: tuple(nodes[k][:2])
    H = lambda k: nodes[k][2]
    out = []
    SUMMIT = N("CR")
    # 1. The climb and the crest road from its summit to the Col du Géant.
    # Its gradient comes in pitches: a steady start, a hard middle, a breather, and the steepest ramps near the top.
    out.append(("G6", "CR", "Cima Corona", "tarmac", corona(nodes),
                lambda pts: pitches(pts, H("G6"), SUMMIT_HEIGHT, [(0.14, 0.9), (0.33, 1.04), (0.47, 0.94), (0.63, 1.08), (0.74, 0.9), (0.9, 1.1), (1, 0.98)]), 0))
    # The crest road west from the summit, down to the Col du Géant's climb at G3 (on its way into hairpin 12).
    sx, sy = SUMMIT
    g3 = N("G3")
    crest = [SUMMIT, (sx - 110, sy - 12), (sx - 260, sy - 8), (g3[0] + 230, g3[1] + 40), g3]
    out.append(("CR", "G3", "Cresta", "tarmac", resample(catmull(crest)), [(0, SUMMIT_HEIGHT), (1, H("G3"))], 120))
    # 1b. The Col du Géant, after Alpe d'Huez (geant.py): the climbing side in two (G2-G3, G3-GC: the crest road joins at
    # G3), the north side down to G4, the Glacier Road on to G5, and the Valley Road from Valle levelled to the foot.
    out += GEANT_ROADS
    # 2. Isola Bianca, the island off the Corniche's high point: the stone bridge down to it (leaving the Corniche north
    # of the Capo Bianco lighthouse, which stands at 6520, 1385 and must keep 60 m clear), its shore road, and the long
    # timber causeway back to the mainland at C3.
    bridge = [N("C4"), (6335, 1372), (6435, 1305), (6550, 1272), (6690, 1335), (6830, 1440), (6950, 1525), N("I1")]
    out.append(("C4", "I1", "Ponte Bianco", "bridge", resample(catmull(bridge)), [(0, H("C4")), (0.4, 25), (1, H("I1"))], 110))
    north = [N("I1"), (7110, 1500), (7180, 1330), (7290, 1120), (7440, 990), (7590, 1010), (7700, 1150), (7790, 1340), (7830, 1530), N("I3")]
    out.append(("I1", "I3", "Lungomare Bianca", "tarmac", resample(catmull(north)), [(0, H("I1")), (0.3, 22), (0.55, 13), (1, H("I3"))], 90))
    south = [N("I3"), (7740, 1880), (7630, 2010), (7480, 2060), (7310, 2140), (7160, 2190), N("I2")]
    out.append(("I3", "I2", "Lungomare Bianca", "tarmac", resample(catmull(south)), [(0, H("I3")), (0.5, 12), (1, H("I2"))], 90))
    west = [N("I2"), (7030, 2010), (7060, 1850), (7050, 1690), N("I1")]
    out.append(("I2", "I1", "Via della Cala", "tarmac", resample(catmull(west)), [(0, H("I2")), (0.5, 16), (1, H("I1"))], 90))
    causeway = [N("I2"), (6900, 2190), (6700, 2270), (6450, 2380), (6220, 2480), (6060, 2530), (5950, 2530), (5880, 2470), (5852, 2400), N("C3")]
    out.append(("I2", "C3", "Passerella Bianca", "bridge", resample(catmull(causeway)), [(0, H("I2")), (0.2, 6.5), (0.78, 6.5), (1, H("C3"))], 90))
    # 3. Connectors.
    saddle = [N("G6"), (-2180, -372), (-2020, -420), (-1820, -470), (-1600, -430), (-1380, -340), (-1180, -285), (-990, -278), (-860, -292), N("T8")]
    out.append(("G6", "T8", "Saddle Road", "tarmac", resample(catmull(saddle)), [(0, H("G6")), (0.45, 171), (1, H("T8"))], 160))
    sea = [N("E4"), (3105, 1110), (3180, 1220), (3300, 1300), (3400, 1400), (3400, 1540), (3490, 1630), N("C9")]
    out.append(("E4", "C9", "Sea Lane", "tarmac", resample(catmull(sea)), [(0, H("E4")), (1, H("C9"))], 110))
    orchard = [N("K4"), (2160, -1140), (2230, -960), (2260, -740), (2190, -520), (2110, -300), (2080, -110), N("E1")]
    out.append(("K4", "E1", "Orchard Lane", "tarmac", resample(catmull(orchard)), [(0, H("K4")), (0.5, 88), (1, H("E1"))], 160))
    terrace = [N("K2"), (390, 1850), (560, 1790), (760, 1800), (960, 1870), (1160, 1930), (1330, 1930), N("K1")]
    out.append(("K2", "K1", "Terrace Road", "tarmac", resample(catmull(terrace)), [(0, H("K2")), (0.5, 58), (1, H("K1"))], 160))
    creek = [N("D6"), (5720, -1160), (5880, -1110), (6020, -1020), (6100, -890), (6110, -780), N("C6")]
    out.append(("D6", "C6", "Dry Creek Road", "tarmac", resample(catmull(creek)), [(0, H("D6")), (1, H("C6"))], 150))
    return out

# The connectors' ends (roads between junctions the island already had): how a rerun knows them from the old roads.
CONNECTORS = {("G6", "T8"), ("E4", "C9"), ("K4", "E1"), ("K2", "K1"), ("D6", "C6")}

# ---------------------------------------------------------------------------------------------------------------
# The Col du Géant, after Alpe d'Huez. Its old roads are replaced (the first design's G2-G3 climb and G3-G4 north face,
# and the Glacier Road G4-G5; the Valley Road G1-G2 keeps its line and is levelled to the new foot), G2 drops to the
# valley floor, G3 moves onto the new climb where the crest road from Cima Corona joins it, the col is a new junction
# (GC), and G4 moves to the foot of the new north side.
GEANT_REPLACED = {("G1", "G2"), ("G2", "G3"), ("G3", "G4"), ("G4", "G5"), ("G3", "GC"), ("GC", "G4")}
GEANT_ROADS = []   # filled by geant_build

def geant_build(data, valley):
    """Places G2, G3, GC and G4 and makes the Col du Géant's roads (as roads_design entries, heights given)."""
    nodes = data["nodes"]
    nodes["G2"] = [geant.G2[0], geant.G2[1], geant.FOOT]
    up = geant.climb(resample, relax)
    hs = geant.climb_heights(up)
    cum = cumulative(up)
    j = min(range(len(cum)), key=lambda i: abs(cum[i] - geant.JUNCTION_KM * 1000 * cum[-1] / geant.LENGTH))
    nodes["G3"] = [round(up[j][0], 1), round(up[j][1], 1), round(hs[j], 2)]
    nodes["GC"] = [round(up[-1][0], 1), round(up[-1][1], 1), round(hs[-1], 2)]
    down = geant.north(tuple(nodes["GC"][:2]), resample, relax)
    nodes["G4"] = [round(down[-1][0], 1), round(down[-1][1], 1), geant.G4_HEIGHT]
    glacier = geant.glacier(tuple(nodes["G4"][:2]), tuple(nodes["G5"][:2]), resample, catmull)
    a, b = list(hs[:j + 1]), list(hs[j:])
    GEANT_ROADS[:] = [
        ("G1", "G2", "Valley Road", "tarmac", valley, [(0, nodes["G1"][2]), (1, geant.FOOT)], 200),
        ("G2", "G3", "Col du Géant", "tarmac", up[:j + 1], lambda pts, a=a: a, 0),
        ("G3", "GC", "Col du Géant", "tarmac", up[j:], lambda pts, b=b: b, 0),
        ("GC", "G4", "Col du Géant", "tarmac", down,
         lambda pts: pitches(pts, nodes["GC"][2], geant.G4_HEIGHT, geant.NORTH_PITCHES), 0),
        ("G4", "G5", "Glacier Road", "tarmac", glacier, [(0, geant.G4_HEIGHT), (1, nodes["G5"][2])], 150),
    ]

# The mountain round it: the Velora Alps' hills that the first design gave the old col are replaced by ones fitted (least
# squares) to the new roads and a few summits: the massif west of the climb and the col, the north flank under the north
# side's hairpins, the south-west foothill, the climb's own spine and the shoulder east of it.
GEANT_OLD_HILLS = [(-5500, -600, 1100, 900, 20, 920), (-4700, 1500, 650, 520, 0, 480), (-3900, -1900, 700, 500, -20, 300)]
GEANT_HILLS = [(-5300, -1100, 900, 1300, 15, 1155), (-4300, -2250, 1000, 450, 0, 594), (-4900, 1200, 700, 600, 0, 397),
               (-4650, -300, 600, 1100, 20, 216), (-3700, -1200, 550, 550, 0, 225)]

HILLS = [(7430.0, 1620.0, 300.0, 340.0, 20.0, 46.0, "Isola Bianca")] + [h + ("Col du Géant",) for h in GEANT_HILLS]
REGIONS = [("Isola Bianca", "coast", (7450.0, 1550.0), 800.0),
           # the glacier lies on the summit north-west of the col, above the pass rather than on the road
           ("Glacier Shoulder", "snow", (-5800.0, -1600.0), 600.0)]
VILLAGES = [("Cala Bianca", "fishing", (7790.0, 1700.0), 230.0)]   # (+ the Géant's, placed off its hairpins: geant_villages)
VILLAGES_WRITTEN = []

def geant_villages(data):
    """The climb's places, after Alpe d'Huez's: a hamlet at hairpin 16 (La Garde's bend), the village at hairpin 7 (Huez's),
    and the ski station on the run in to the col."""
    up = [r for r in data["roads"] if (r["a"], r["b"]) == ("G2", "G3")][0]["p"] + \
         [r for r in data["roads"] if (r["a"], r["b"]) == ("G3", "GC")][0]["p"][1:]
    pins = geant.hairpins([(q[0], q[1]) for q in up])
    assert len(pins) == 21, "the Col du Géant has %d hairpins, not 21" % len(pins)
    def pin(n): return pins[21 - n][1]
    cum = cumulative(up)
    station = up[min(range(len(cum)), key=lambda i: abs(cum[i] - (cum[-1] - 520)))]
    return [("Ronco", "alpine", (round(pin(16)[0]), round(pin(16)[1])), 170.0),
            ("Pradella", "alpine", (round(pin(7)[0]), round(pin(7)[1])), 250.0),
            ("Pian del Géant", "alpine", (round(station[0]), round(station[1])), 380.0)]

# Routes: id, index, name, blurb, suits, junctions, sprint (road, sprint name, which run of that road), climbs {road: name},
# wind [(road, m/s, from degrees)]. The scenery a route is locked to is read off the regions along it.
ROUTES = [
    dict(id="corona", index=17, name="Cima Corona",
         blurb="Out of Valle on the valley floor, then the wall: twelve numbered hairpins to Cima Corona, along the crest to the Col du Géant and down its nine steepest bends to the valley.",
         suits=[".mountain", ".hillRepeats"],
         nodes=["G1", "G6", "CR", "G3", "G2", "G1"], sprint=("Valley Road", "Valle Sprint", 0), climbs={"Cima Corona": "Cima Corona"}),
    dict(id="bianca", index=18, name="Isola Bianca",
         blurb="Up the Corniche to its high point, down the bridge under the Capo Bianco light to the island, round by Cala Bianca and home along the timber causeway.",
         suits=[".flat", ".rolling", ".crit", ".intervals", ".recovery"],
         nodes=["C3", "C4", "I1", "I3", "I2", "C3"], sprint=("Passerella Bianca", "Causeway Sprint", 0), climbs={"Corniche": "Corniche Rise"},
         wind=[("Passerella Bianca", 7, 200)]),
    dict(id="saddle", index=19, name="Saddle and Shore",
         blurb="From the alpine valley over the Saddle Road to the vineyards, down past Trefoglio and Harbour Lane to the city's edge, and back along the South Shore and the Alpine Approach.",
         suits=[".hilly", ".rolling", ".granFondo"],
         nodes=["G6", "T8", "T9", "T0", "T6", "K2", "H6", "H1", "S1", "B0", "S2", "G1", "G6"], sprint=("South Shore", "Spiaggia Sprint", 0),
         climbs={"Saddle Road": "The Saddle"}),
    dict(id="orchard", index=20, name="Orchards to the Sea",
         blurb="Round the Eight and down Sea Lane to the Corniche, north along the shore, the Salt Road and Mill Lane inland, and home down Orchard Lane.",
         suits=[".rolling", ".hilly", ".flat", ".timeTrial"],
         nodes=["E1", "E2", "E3", "E4", "C9", "C8", "C7", "D8", "D1", "K4", "E1"], sprint=("Corniche", "Corniche Sprint", 0),
         climbs={"Eight": "Eight Hills"}),
    dict(id="terrace", index=21, name="Terrace and Docks",
         blurb="Up Harbour Lane, along the Terrace Road above the city, down the Ridge Road and home along the quays.",
         suits=[".rolling", ".intervals", ".flat"],
         nodes=["H6", "K2", "K1", "H5", "H4", "H3", "H2", "H1", "H6"], sprint=("Quayside", "Quayside Sprint", 0),
         climbs={}),
    dict(id="summits", index=22, name="Two Summits",
         blurb="The queen stage: up the Col du Géant's nine steepest bends from Valle, on along the crest to Cima Corona, down its wall of hairpins, over the Saddle Road to the vineyards, round the lake and home up the Foothill Road.",
         suits=[".mountain", ".granFondo", ".hilly"],
         nodes=["G1", "G2", "G3", "CR", "G6", "T8", "T7", "T0", "T1", "L5", "L4", "L3", "L2", "L1", "L7", "G6", "G1"], sprint=("Lakeside", "Lakeside Sprint", 0),
         climbs={"Saddle Road": "The Saddle", "Cresta": "Cima Corona"},
         # Through the warp tunnels from the lake's north shore to Mars and back, on a free ride (a race or a group ride
         # keeps to the main road): out along the North Road and the Dune Road, under the sea to the base on Jezero's floor,
         # round under Kodiak and back through the west tunnel to the Shore Road (tools/velora/jezero).
         splits=[dict(nodes=["L4", "K3", "PN2", "JS", "JE", "JW", "PN1", "L3"], name="Mars Warp", climbs={})]),
]

# ---------------------------------------------------------------------------------------------------------------
# Building

def strip(data):
    """Takes this tool's earlier additions out of the data, so a run always starts from the original island (with the
    Col du Géant's old roads gone, which it replaces)."""
    for k in list(NEW_NODES) + ["GC"]: data["nodes"].pop(k, None)
    data["roads"] = [r for r in data["roads"] if r["a"] not in NEW_NODES and r["b"] not in NEW_NODES and (r["a"], r["b"]) not in CONNECTORS
                     and (r["a"], r["b"]) not in GEANT_REPLACED]
    names = {r[0] for r in REGIONS}
    data["regions"] = [r for r in data["regions"] if r["n"] not in names]
    data["villages"] = [v for v in data["villages"] if v["n"] not in {v[0] for v in VILLAGES} | {"Ronco", "Pradella", "Pian del Géant"}]

# Where a replaced road's successor goes in the list: the roads keep their places in map.json, because a road's place
# among a route's other roads seeds its roadside (RouteDressing), so moving one would redress every road after it on
# every map. The new north side (GC-G4) goes at the end.
GEANT_SLOT = {("G3", "GC"): ("G3", "G4")}

def build(data):
    valley = [r for r in data["roads"] if (r["a"], r["b"]) == ("G1", "G2")][0]["p"]
    valley = [(q[0], q[1]) for q in valley]
    order = [GEANT_SLOT.get((r["a"], r["b"]), (r["a"], r["b"])) for r in data["roads"]]
    # Its regions go back where they stood among the others (another tool's added after them stay after them:
    # tools/velora/jezero's), or at the end the first time.
    mine = {r[0] for r in REGIONS}
    places = {r["n"]: i for i, r in enumerate(data["regions"]) if r["n"] in mine}
    strip(data)
    old_roads = list(data["roads"])
    for k, v in NEW_NODES.items(): data["nodes"][k] = [v[0], v[1], v[2]]
    nodes = data["nodes"]
    nodes["CR"][0], nodes["CR"][1] = summit(nodes)
    geant_build(data, valley)
    added = []
    for a, b, name, kind, pts, knots, ease in roads_design(nodes):
        pts = list(pts)
        pts[0], pts[-1] = tuple(nodes[a][:2]), tuple(nodes[b][:2])
        hs = knots(pts) if callable(knots) else heights(pts, knots, ease)
        assert a in NEW_NODES or b in NEW_NODES or (a, b) in CONNECTORS or (a, b) in GEANT_REPLACED, (a, b)
        road = {"a": a, "b": b, "k": kind, "n": name,
                "p": [[round(p[0], 1), round(p[1], 1), round(h, 2)] for p, h in zip(pts, hs)]}
        road["p"][0] = [nodes[a][0], nodes[a][1], nodes[a][2]]
        road["p"][-1] = [nodes[b][0], nodes[b][1], nodes[b][2]]
        added.append(road)
    by_slot = {GEANT_SLOT.get((r["a"], r["b"]), (r["a"], r["b"])): r for r in old_roads + added}
    data["roads"] = [by_slot.pop(k) for k in order if k in by_slot] + [r for r in old_roads + added if GEANT_SLOT.get((r["a"], r["b"]), (r["a"], r["b"])) in by_slot]
    for name, biome, c, r in REGIONS:
        region = {"b": biome, "c": list(c), "n": name, "r": r}
        if name in places: data["regions"].insert(min(places[name], len(data["regions"])), region)
        else: data["regions"].append(region)
    VILLAGES_WRITTEN[:] = VILLAGES + geant_villages(data)
    for name, kind, c, r in VILLAGES_WRITTEN:
        data["villages"].append({"c": list(c), "k": kind, "n": name, "r": r})
    return old_roads, added

def road_length(r): return cumulative(r["p"])[-1]

def report(data, old_roads, added):
    coasts = data["coasts"]
    ok = True
    print("%-18s %-7s %-7s %7s %6s %6s %7s %7s %6s" % ("road", "from", "to", "length", "rise", "avg%", "max%", "minR", "clear"))
    for r in added:
        p = r["p"]
        cum = cumulative(p)
        grades = [(p[i + 1][2] - p[i][2]) / max(cum[i + 1] - cum[i], 1e-6) * 100 for i in range(len(p) - 1)]
        # Clearance: the nearest other road, away from this road's own ends.
        clear = 1e9
        for o in old_roads + [x for x in added if x is not r]:
            q = o["p"]
            for i in range(len(p)):
                if min(cum[i], cum[-1] - cum[i]) < 130: continue
                for j in range(len(q) - 1):
                    if abs(q[j][0] - p[i][0]) > 400 or abs(q[j][1] - p[i][1]) > 400: continue
                    clear = min(clear, seg_dist(p[i], q[j], q[j + 1]))
        # Its own other rungs (a hairpin's legs), 150 m or more along.
        own = 1e9
        for i in range(0, len(p)):
            for j in range(i + 8, len(p)):
                d = dist(p[i], p[j])
                if d < own: own = d
        land = sum(1 for q in p if any(inside(q, c) for c in coasts))
        rise = p[-1][2] - p[0][2]
        mr = min_radius([(q[0], q[1]) for q in p])
        print("%-18s %-7s %-7s %6.0fm %+5.0fm %5.1f%% %6.1f%% %6.0fm %5.0fm  own %4.0fm  on land %d/%d" %
              (r["n"], r["a"], r["b"], cum[-1], rise, rise / cum[-1] * 100, max(abs(g) for g in grades), mr, clear, own, land, len(p)))
        # (The Col du Géant copies Alpe d'Huez: 160 m pieces of it reach 11%; every other road is held to about 9%.)
        if max(abs(g) for g in grades) > (11.6 if r["n"] == "Col du Géant" else 9.6 if (r["a"], r["b"]) in GEANT_REPLACED else 9.2): ok = False; print("   !! too steep")
        if mr < 17: ok = False; print("   !! a corner tighter than 17 m")
        if r["k"] != "bridge" and land != len(p): ok = False; print("   !! off the land")
    return ok

# ---------------------------------------------------------------------------------------------------------------
# Routes

def route_path(data, route):
    """The route's road, junction to junction: points with heights and the road each belongs to."""
    by = {}
    for r in data["roads"]:
        by.setdefault((r["a"], r["b"]), r)
    pts, names = [], []
    for a, b in zip(route["nodes"], route["nodes"][1:]):
        if (a, b) in by: r, p = by[(a, b)], by[(a, b)]["p"]
        elif (b, a) in by: r, p = by[(b, a)], list(reversed(by[(b, a)]["p"]))
        else: raise SystemExit("no road joins %s and %s (%s)" % (a, b, route["id"]))
        # A road that leaves its junction at a height of its own (a few of the island's do) is eased onto the route.
        p = [list(q) for q in p]
        if pts:
            e = pts[-1][2] - p[0][2]
            cum = cumulative(p)
            for i, q in enumerate(p): q[2] += e * (1 - smooth(cum[i] / 150))
            p = p[1:]
        pts += p
        names += [r["n"]] * len(p)
    # … and the loop closes on its own first height.
    e = pts[0][2] - pts[-1][2]
    cum = cumulative(pts)
    for i, q in enumerate(pts): q[2] += e * (1 - smooth((cum[-1] - cum[i]) / 150))
    return pts, names

def control_points(pts):
    """The route's drawn shape: a point every 60 m on the straights, closer round the bends (so the curve through
    them is the road to within half a metre and a hairpin keeps its arc)."""
    cum = cumulative(pts)
    n = len(pts)
    keep = [0]
    i = 0
    while i < n - 1:
        j = i + 1
        while j < n - 1 and cum[j + 1] - cum[i] <= 60.5:
            if max(seg_dist(pts[k], pts[i], pts[j + 1]) for k in range(i + 1, j + 1)) > 0.5: break
            j += 1
        keep.append(j)
        i = j
    # The loop's last point is its first again: leave it out (the spline closes itself).
    out = [pts[k] for k in keep[:-1]]
    if dist(out[-1], out[0]) < 12: out.pop()
    return out

def spline_length(unit_pts):
    """The drawn road's length as the app measures it: RouteDesign.polyline()."""
    return cumulative(spline_points(unit_pts))[-1]

def spline_points(unit_pts):
    """The drawn road as the app samples it (RouteDesign.polyline()), closed."""
    n = len(unit_pts)
    per = max(1600 // n, 4)
    def P(i): return unit_pts[i % n]
    out = []
    for i in range(n):
        p0, p1, p2, p3 = P(i - 1), P(i), P(i + 1), P(i + 2)
        t0 = 0.0
        t1 = t0 + max(dist(p0, p1), 1e-9) ** 0.5
        t2 = t1 + max(dist(p1, p2), 1e-9) ** 0.5
        t3 = t2 + max(dist(p2, p3), 1e-9) ** 0.5
        for k in range(per):
            t = t1 + (t2 - t1) * k / per
            def L(a, b, ta, tb):
                return a if tb - ta < 1e-9 else (a[0] + (b[0] - a[0]) * (t - ta) / (tb - ta), a[1] + (b[1] - a[1]) * (t - ta) / (tb - ta))
            a1, a2, a3 = L(p0, p1, t0, t1), L(p1, p2, t1, t2), L(p2, p3, t2, t3)
            b1, b2 = L(a1, a2, t0, t2), L(a2, a3, t1, t3)
            out.append(L(b1, b2, t1, t2))
    out.append(out[0])
    return out

def make_legs(pts, names, route):
    """The set lap's profile: the road's own heights in 160 m pieces, like gradients run together.

    With `within` (metres) in the route, it follows the road closely instead (Jezero's, whose ground is baked to meet
    its roads): `piece` metre pieces (40), run together only while the leg stays within `within` of the road's heights,
    and what the sprint's flat 300 m would have climbed is climbed by the leg after it."""
    within = route.get("within")
    cum = cumulative(pts)
    total = cum[-1]
    def height(s):
        s = min(max(s, 0), total)
        lo, hi = 0, len(cum) - 1
        while lo < hi - 1:
            mid = (lo + hi) // 2
            if cum[mid] <= s: lo = mid
            else: hi = mid
        f = (s - cum[lo]) / max(cum[hi] - cum[lo], 1e-9)
        return pts[lo][2] + (pts[hi][2] - pts[lo][2]) * f
    def name_at(s):
        k = min(range(len(cum)), key=lambda i: abs(cum[i] - s))
        return names[min(k + 1, len(names) - 1)]
    # The sprint: 300 m of the flattest stretch of its road.
    sprint = None
    if route.get("sprint"):
        road, title, which = route["sprint"]
        runs, start = [], None
        for i, nm in enumerate(names + [None]):
            if nm == road and start is None: start = i
            if nm != road and start is not None: runs.append((cum[start], cum[min(i, len(cum) - 1)])); start = None
        runs = [r for r in runs if r[1] - r[0] > 400]
        if runs:
            a, b = runs[min(which, len(runs) - 1)]
            best = None
            s = a + 60
            while s + 300 < b - 60:
                steep = max(abs(height(s + k * 50 + 50) - height(s + k * 50)) / 50 * 100 for k in range(6))
                net = abs(height(s + 300) - height(s))
                # (on a level road, the middle of it; or with `sprintNear` "start", as near its start as it can)
                near = (s - a) if route.get("sprintNear") == "start" else abs(s + 150 - (a + b) / 2)
                score = steep + net + near / 20000
                if best is None or score < best[0] - 1e-9: best = (score, s)
                s += 20
            if best: sprint = (round(best[1] / 10) * 10, title)
    cuts = [0.0]
    if sprint: marks = [sprint[0], sprint[0] + 300]
    else: marks = []
    s = 0.0
    bounds = sorted(set([0.0, total] + marks))
    pieces = []
    for a, b in zip(bounds, bounds[1:]):
        if sprint and abs(a - sprint[0]) < 1e-6:
            pieces.append((a, b, "sprint"))
            continue
        n = max(int(round((b - a) / route.get("piece", 40 if within else 160))), 1)
        for k in range(n): pieces.append((a + (b - a) * k / n, a + (b - a) * (k + 1) / n, "road"))
    legs = []   # [metres, grade, kind, name]
    carry = 0.0
    def close_enough(a0, b, g):
        # (The run of pieces as one leg: within `within` of the road everywhere along it.)
        if not within: return abs(legs[-1][1] - g) < 0.4
        h0, gg = height(a0), (height(b) - height(a0)) / (b - a0)
        n = max(int((b - a0) / 10), 1)
        return all(abs(height(a0 + (b - a0) * k / n) - (h0 + gg * (b - a0) * k / n)) <= within for k in range(1, n))
    at = 0.0
    for a, b, kind in pieces:
        if kind == "sprint":
            # (Laid flat, the road's rise over the sprint carried into the next leg; or, with `within`, on the road's own
            # gradient, so the profile never kicks after it.)
            legs.append([b - a, (height(b) - height(a)) / (b - a) * 100 if within else 0.0, "sprint", sprint[1]])
            at = b
            continue
        g = (height(b) - height(a) + carry) / (b - a) * 100
        carry = 0.0
        if legs and legs[-1][2] == "road" and close_enough(at - legs[-1][0], b, g) and (legs[-1][1] > 0.5) == (g > 0.5) and (legs[-1][1] < -0.5) == (g < -0.5) \
                and legs[-1][0] + (b - a) <= 960.5 and name_at((a + b) / 2) == legs[-1][4]:
            m = legs[-1][0]
            legs[-1][1] = (legs[-1][1] * m + g * (b - a)) / (m + b - a)
            legs[-1][0] = m + b - a
        else:
            legs.append([b - a, g, "road", None, name_at((a + b) / 2)])
        at = b
    # Climbs: the first leg of each run of climbing takes the name of the road it climbs (with `climbMin` metres and
    # `climbRise` metres of rise at least, when the route gives them; and with `uniqueClimbs`, each name only on the
    # biggest climb it would go on; never the roads in `climbSkip`).
    i = 0
    climbs = route.get("climbs", {})
    named = []
    while i < len(legs):
        if legs[i][2] == "road" and legs[i][1] > 1.5:
            j = i
            length = rise = 0.0
            by_road = {}
            while j < len(legs) and legs[j][2] == "road" and legs[j][1] > 1.5:
                length += legs[j][0]; rise += legs[j][0] * legs[j][1] / 100
                by_road[legs[j][4]] = by_road.get(legs[j][4], 0) + legs[j][0]
                j += 1
            main = max(by_road, key=by_road.get)
            if length >= route.get("climbMin", 500) and rise / length >= 0.025 and rise >= route.get("climbRise", 0) \
                    and main not in route.get("climbSkip", ()):
                legs[i][3] = climbs.get(main, main)
                named.append((rise, i))
            i = j
        else:
            i += 1
    if route.get("uniqueClimbs"):
        best = {}
        for rise, i in named:
            if legs[i][3] not in best or rise > best[legs[i][3]][0]: best[legs[i][3]] = (rise, i)
        keep = {i for _, i in best.values()}
        for _, i in named:
            if i not in keep: legs[i][3] = None
    # (What the sprint's 300 m would have climbed is a few centimetres, which the lap's flats take up: MapLap.close.)
    return legs, sprint, total

def countries(data, pts):
    """The countries along a road, most of it first: the dominant region every 150 m (RegionField.dominantBiome)."""
    order = ["coast", "village", "forest", "desert", "alpine", "snow", "city", "grid", "mars"]
    cum = cumulative(pts)
    seen = {}
    s, i = 0.0, 0
    while s < cum[-1]:
        while i < len(cum) - 2 and cum[i + 1] < s: i += 1
        p = pts[i]
        mix = {}
        for r in data["regions"]:
            d = dist(p, r["c"]) / r["r"]
            mix[r["b"]] = mix.get(r["b"], 0) + math.exp(-d * d * 2.2)
        best = max(order, key=lambda b: (mix.get(b, 0), -order.index(b)))
        seen[best] = seen.get(best, 0) + 1
        s += 50
    return sorted(seen, key=lambda b: -seen[b])

def stretched(legs, length):
    """The legs stretched to `length` (the drawn lap, as MapLap stretches them), every grade eased so each leg climbs
    what it did: the heights stay the road's."""
    f = length / sum(l[0] for l in legs)
    return [[l[0] * f, l[1] / f] + l[2:] for l in legs]

def settle(legs):
    """The legs as written (metres to 0.1, grades to 0.01%, a sprint to the metre), each leg's rounding carried into
    the next, so the heights never drift from the road's: a leg's rise and length are what's left over."""
    out, rise, more = [], 0.0, 0.0
    for l in legs:
        l = list(l)
        if l[2] == "sprint":
            m = round(l[0]); more += l[0] - m; l[0] = m
        else:
            want = l[0] + more
            m = round(want * 10) / 10; more = want - m
            r = l[0] * l[1] / 100 + rise
            g = round(r / m * 100 * 100) / 100
            rise = r - m * g / 100
            l[0], l[1] = m, g
        out.append(l)
    return out

def fork_json(data, unit, sp):
    """A fork of a route (`splits` in ROUTES: the junctions its other road passes, first and last on the route, and its
    name) as map.json's fork: where its junctions are round the drawn lap, the other road's shape between them (its
    points, as the routes' are laid, to four places of the box) and its profile."""
    lo, size = data["lo"], data["size"]
    c = spline_points(unit)
    cum = cumulative(c)
    def at(p):
        q = ((p[0] - lo[0]) / size, (p[1] - lo[1]) / size)
        i = min(range(len(c)), key=lambda k: (c[k][0] - q[0]) ** 2 + (c[k][1] - q[1]) ** 2)
        return cum[i] / cum[-1]
    nodes = data["nodes"]
    pts, names = open_stretch(data, sp["nodes"])
    alt = [unit_of(data, p, 4) for p in open_control_points(pts)[1:-1]]
    legs, _, _ = make_legs(pts, names, dict(climbs=sp.get("climbs", {})))
    return {"start": float("%.4f" % at(nodes[sp["nodes"][0]])), "end": float("%.4f" % at(nodes[sp["nodes"][-1]])),
            "points": [mapjson.from_unit(u, box_of(data)) for u in alt], "legs": [leg_json(l) for l in legs],
            "name": sp["name"], "nodes": list(sp["nodes"])}

def leg_json(l):
    """A leg as map.json has it: metres to a tenth (a sprint's whole), its grade to a hundredth of a percent, `kind` only
    for a sprint and a name only on a climb."""
    if l[2] == "sprint": return {"length": round(l[0]), "grade": float("%.2f" % l[1]), "name": l[3], "kind": "sprint"}
    m, g = float("%.1f" % l[0]), l[1]
    if g >= 0.5: return {"length": m, "grade": float("%.2f" % g), **({"name": l[3]} if l[3] else {})}
    if g <= -0.5: return {"length": m, "grade": -float("%.2f" % -g)}
    return {"length": m, "grade": float("%.2f" % g)}

def unit_of(data, p, places):
    """A point as a fraction of the island's box, to so many places (as the routes' points are laid in it)."""
    lo, size = data["lo"], data["size"]
    return (round((p[0] - lo[0]) / size, places), round((p[1] - lo[1]) / size, places))

def box_of(data):
    return {"origin": data["lo"], "size": data["size"]}

def route_json(data, route):
    """A route (ROUTES, REWRITE) as map.json's route: the fields this tool writes."""
    pts, names = route_path(data, route)
    locked = countries(data, pts)
    ctrl = control_points(pts)
    unit = [unit_of(data, p, 5) for p in ctrl]
    drawn = spline_length(unit) * data["size"]
    legs, sprint, total = make_legs(pts, names, route)
    if route.get("within"):
        # Already the drawn lap's length (what MapLap would stretch them to), so they climb exactly what the road does.
        legs = settle(stretched(legs, round(drawn / 10) * 10))
    cum = cumulative(pts)
    streets = []
    for i, nm in enumerate(names):
        if not streets or streets[-1][1] != nm: streets.append((cum[max(i - 1, 0)] / total if i else 0.0, nm))
    net = sum(l[0] * l[1] / 100 for l in legs)
    ascent = sum(l[0] * max(l[1], 0) / 100 for l in legs)
    steepest = max(abs(l[1]) for l in legs)
    # How hard the route turns at each junction (a turn of more than about 110 degrees is a hairpin on the spot).
    turns = []
    n = len(pts)
    for i in range(n):
        if i == 0 or names[i] != names[i - 1] or any(dist(pts[i - 1], data["nodes"][k]) < 1 for k in route["nodes"]):
            j = (i - 1) % n
            a, b, c = pts[(j - 2) % n], pts[j], pts[(j + 2) % n]
            if dist(a, b) < 1 or dist(b, c) < 1: continue
            d0 = ((b[0] - a[0]) / dist(a, b), (b[1] - a[1]) / dist(a, b)); d1 = ((c[0] - b[0]) / dist(b, c), (c[1] - b[1]) / dist(b, c))
            ang = math.degrees(math.acos(min(max(d0[0] * d1[0] + d0[1] * d1[1], -1), 1)))
            node = min(data["nodes"], key=lambda k: dist(data["nodes"][k], b))
            if dist(data["nodes"][node], b) < 1 and ang > 25: turns.append("%s %d°" % (node, round(ang)))
    info = dict(id=route["id"], drawn=drawn, legs=total, net=net, ascent=ascent, steepest=steepest, points=len(unit), nlegs=len(legs),
                sprint=sprint, kom=[(l[3]) for l in legs if l[2] == "road" and l[3]], turns=turns, locked=locked)
    wind = []
    for road, speed, deg in route.get("wind", []):
        idx = [i for i, nm in enumerate(names) if nm == road]
        if idx: wind.append({"start": float("%.2f" % (cum[idx[0]] / total)), "end": float("%.2f" % (cum[idx[-1]] / total)), "speed": int(speed), "from": int(deg)})
    out = {"id": route["id"], "index": route["index"], "name": route["name"], "blurb": route["blurb"],
           "scenery": locked, "suits": [x.lstrip(".") for x in route["suits"]],
           "points": [mapjson.from_unit(u, box_of(data)) for u in unit],
           "legs": [leg_json(l) for l in legs],
           "streets": [{"start": float("%.4f" % u), "name": nm} for u, nm in streets],
           "nodes": list(route["nodes"]), "startHeight": float("%g" % pts[0][2])}
    if wind: out["wind"] = wind
    if route.get("splits"): out["forks"] = [fork_json(data, unit, sp) for sp in route["splits"]]
    return out, info

def put_route(J, out):
    """A route this tool writes, into map.json: in place (every field it doesn't write kept), or after the others."""
    for r in J["routes"]:
        if r["id"] == out["id"]:
            for k in ("forks", "wind"):
                if k not in out: r.pop(k, None)
            r.update(out)
            return
    J["routes"].append({**out, "multiplayer": True})

# ---------------------------------------------------------------------------------------------------------------
# The old routes over the Col du Géant. `geant` is written afresh (REWRITE, like the routes above, but in its own place);
# the Tour of Velora keeps everything but its stretch from Valle (G1) to G5, which is spliced in from the new roads
# (SPLICE): its points and legs there, and its forks', winds' and streets' places on the lap after it.

REWRITE = [
    dict(id="geant", index=5, name="Col du Géant",
         blurb="Out of Valle along the valley floor to the foot of the wall, then 13.8 km at 8%: twenty-one numbered hairpins, the steepest first, past Ronco and Pradella to Pian del Géant and the col, thirteen hairpins down the north face above the lake, and home along the Glacier Road and the foot of the hills.",
         suits=[".mountain", ".hillRepeats"],
         nodes=["G1", "G2", "G3", "GC", "G4", "G5", "G6", "G1"], sprint=("Valley Road", "Valley Sprint", 1), climbs={"Col du Géant": "Col du Géant"}),
]
SPLICE = dict(id="tour", nodes=["G1", "G2", "G3", "GC", "G4", "G5"], climbs={"Col du Géant": "Col du Géant"})

def leg_of(j):
    """A map.json leg as [metres, grade, kind, name]."""
    if j.get("kind") == "sprint": return [j["length"], j.get("grade", 0.0), "sprint", j.get("name")]
    return [j["length"], j["grade"], "road", j.get("name")]

def open_control_points(pts):
    """control_points for an open stretch: a point every 60 m on the straights, closer round bends, both ends kept."""
    cum = cumulative(pts)
    keep, i, n = [0], 0, len(pts)
    while i < n - 1:
        j = i + 1
        while j < n - 1 and cum[j + 1] - cum[i] <= 60.5:
            if max(seg_dist(pts[k], pts[i], pts[j + 1]) for k in range(i + 1, j + 1)) > 0.5: break
            j += 1
        keep.append(j)
        i = j
    return [pts[k] for k in keep]

def splice_route(data, tour):
    """The Tour with its Col du Géant stretch (G1 to G5) built from the roads, in its map.json route (in place). A tour
    whose stretch is already the roads' is left as it is (the splice is laid once, and again only when those roads
    change)."""
    lo, size = data["lo"], data["size"]
    unit = [unit_of(data, p, 4) for p in tour["points"]]
    def curve(u):
        c = spline_points(u)
        return c, cumulative(c)
    def at(c, cum, p):
        """Arc length along the drawn curve of its point nearest p (metres)."""
        q = ((p[0] - lo[0]) / size, (p[1] - lo[1]) / size)
        i = min(range(len(c)), key=lambda k: (c[k][0] - q[0]) ** 2 + (c[k][1] - q[1]) ** 2)
        return cum[i] * size
    c0, cum0 = curve(unit)
    total0 = round(cum0[-1] * size / 10) * 10
    nodes = data["nodes"]
    s1, s5 = at(c0, cum0, nodes["G1"]), at(c0, cum0, nodes["G5"])
    # The stretch from the roads.
    pts, names = open_stretch(data, SPLICE["nodes"])
    new_unit = [unit_of(data, p, 5) for p in open_control_points(pts)]
    # (Laid in the route to four places, as its other points are.)
    new_unit = [(round(u[0], 4), round(u[1], 4)) for u in new_unit]
    i1 = min(range(len(unit)), key=lambda k: (unit[k][0] - new_unit[0][0]) ** 2 + (unit[k][1] - new_unit[0][1]) ** 2)
    i5 = min(range(len(unit)), key=lambda k: (unit[k][0] - new_unit[-1][0]) ** 2 + (unit[k][1] - new_unit[-1][1]) ** 2)
    seq = SPLICE["nodes"]
    has = any(tour["nodes"][k:k + len(seq)] == seq for k in range(len(tour["nodes"])))
    if has and unit[i1:i5 + 1] == new_unit:
        return dict(old=total0, new=total0, stretch_old=s5 - s1, stretch_new=s5 - s1, legs=len(tour["legs"]), same=True)
    unit1 = unit[:i1] + new_unit + unit[i5 + 1:]
    c1, cum1 = curve(unit1)
    total1 = round(cum1[-1] * size / 10) * 10
    t1, t5 = at(c1, cum1, nodes["G1"]), at(c1, cum1, nodes["G5"])
    shift = (t5 - t1) - (s5 - s1)
    def moved(u):
        s = u * total0
        return (s if s <= s1 else s + shift) / total1
    # Legs: the old ones in drawn metres, cut at G1 and G5, the new stretch's between.
    legs = [leg_of(l) for l in tour["legs"]]
    k = total0 / sum(l[0] for l in legs)
    for l in legs: l[0] *= k
    before, after, at_s = [], [], 0.0
    for l in legs:
        a, b = at_s, at_s + l[0]
        if b <= s1 + 0.05: before.append(l)
        elif a >= s5 - 0.05: after.append(l)
        else:
            if a < s1: before.append([s1 - a, l[1], l[2], l[3]])
            if b > s5: after.append([b - s5, l[1], l[2], None if l[2] == "road" else l[3]])
        at_s = b
    mid, _, _ = make_legs(pts, names, dict(climbs=SPLICE["climbs"]))
    mid = [[m[0] * (t5 - t1) / cumulative(pts)[-1], m[1], m[2], m[3]] for m in mid]
    legs1 = before + mid + after
    tour["points"] = [mapjson.from_unit(u, box_of(data)) for u in unit1]
    tour["legs"] = [leg_json(l) for l in legs1]
    # Forks: their junctions found again on the new line; winds and streets moved by the stretch's change in length.
    for f in tour.get("forks", []):
        if f.get("nodes"):
            f["start"] = float("%.4f" % (at(c1, cum1, nodes[f["nodes"][0]]) / total1))
            f["end"] = float("%.4f" % (at(c1, cum1, nodes[f["nodes"][-1]]) / total1))
    for w in tour.get("wind", []):
        w["start"], w["end"] = float("%.2f" % moved(w["start"])), float("%.2f" % moved(w["end"]))
    spans = [(moved(st["start"]), st["name"]) for st in tour.get("streets", []) if st["start"] * total0 < s1 - 5 or st["start"] * total0 > s5 - 5]
    cum = cumulative(pts)
    for i, nm in enumerate(names):
        u = (t1 + cum[max(i - 1, 0)] / cum[-1] * (t5 - t1)) / total1 if i else t1 / total1
        spans.append((u, nm))
    spans.sort()
    merged = []
    for u, n in spans:
        if not merged or merged[-1][1] != n: merged.append((u, n))
    tour["streets"] = [{"start": float("%.4f" % u), "name": n} for u, n in merged]
    old_seq = ["G1", "G2", "G3", "G4", "G5"]
    for k in range(len(tour["nodes"])):
        if tour["nodes"][k:k + len(old_seq)] == old_seq:
            tour["nodes"][k:k + len(old_seq)] = list(seq)
            break
    return dict(old=total0, new=total1, stretch_old=s5 - s1, stretch_new=t5 - t1, legs=len(legs1), same=False)

def open_stretch(data, path):
    """A stretch of road junction to junction (route_path without the loop's closing ease)."""
    by = {}
    for r in data["roads"]: by.setdefault((r["a"], r["b"]), r)
    pts, names = [], []
    for a, b in zip(path, path[1:]):
        if (a, b) in by: r, p = by[(a, b)], by[(a, b)]["p"]
        else: r, p = by[(b, a)], list(reversed(by[(b, a)]["p"]))
        p = [list(q) for q in p]
        if pts:
            e = pts[-1][2] - p[0][2]
            c = cumulative(p)
            for i, q in enumerate(p): q[2] += e * (1 - smooth(c[i] / 150))
            p = p[1:]
        pts += p
        names += [r["n"]] * len(p)
    return pts, names

# ---------------------------------------------------------------------------------------------------------------
# Writing

ROAD_KEYS = ("from", "to", "kind", "name", "points")

def island(J):
    """The island as this tool works on it, from map.json: nodes {id: [x, y, height]}, roads [{a, b, k, n, p}] in the
    network's order, coasts, lake, regions [{b, c, n, r}], villages [{c, k, n, r}], and the box (lo, size)."""
    w = J["world"]
    return {
        "lo": list(w["box"]["origin"]), "size": w["box"]["size"],
        "nodes": {n["id"]: [n["at"][0], n["at"][1], n["height"]] for n in w["network"]["nodes"]},
        "roads": [{"a": r["from"], "b": r["to"], "k": r["kind"], "n": r["name"], "p": r["points"]} for r in w["network"]["roads"]],
        "coasts": w["terrain"]["coasts"],
        "lake": w["terrain"]["lakes"][0]["points"],
        "regions": [{"b": r["biome"], "c": r["centre"], "n": r["name"], "r": r["radius"]} for r in w["regions"]],
        "villages": [{"c": v["centre"], "k": v["kind"], "n": v["name"], "r": v["radius"]} for v in w["villages"]],
    }

def hill_json(h):
    out = {"centre": [h[0], h[1]], "sigma": [h[2], h[3]], "height": h[5]}
    if h[4] != 0: out["rotation"] = h[4]
    return out

def hill_key(h):
    return (h["centre"][0], h["centre"][1], h["sigma"][0], h["sigma"][1], h.get("rotation", 0), h["height"])

def update_map(J, data):
    """The island's network, hills, regions and villages, into map.json: each road, region and village keeps the fields
    it had that this tool doesn't write (a road's `surface`, a region's `flavour`, a village's `square`)."""
    w = J["world"]
    road_extra = {(r["from"], r["to"]): {k: v for k, v in r.items() if k not in ROAD_KEYS} for r in w["network"]["roads"]}
    w["network"]["nodes"] = [{"id": k, "at": [v[0], v[1]], "height": v[2]} for k, v in sorted(data["nodes"].items())]
    w["network"]["roads"] = [{"from": r["a"], "to": r["b"], "kind": r["k"], "name": r["n"], "points": r["p"], **road_extra.get((r["a"], r["b"]), {})}
                             for r in data["roads"]]
    region_extra = {r["name"]: {k: v for k, v in r.items() if k not in ("name", "biome", "centre", "radius")} for r in w["regions"]}
    w["regions"] = [{"name": r["n"], "biome": r["b"], "centre": list(r["c"]), "radius": r["r"], **region_extra.get(r["n"], {})} for r in data["regions"]]
    village_extra = {v["name"]: {k: x for k, x in v.items() if k not in ("name", "kind", "centre", "radius")} for v in w["villages"]}
    w["villages"] = [{"name": v["n"], "kind": v["k"], "centre": list(v["c"]), "radius": v["r"], **village_extra.get(v["n"], {})} for v in data["villages"]]
    # The hills it adds (and the Velora Alps' old ones the Col du Géant's replace), after the island's own.
    mine = {tuple(h[:6]) for h in HILLS} | {tuple(h) for h in GEANT_OLD_HILLS}
    w["terrain"]["hills"] = [h for h in w["terrain"]["hills"] if hill_key(h) not in mine] + [hill_json(h) for h in HILLS]

def preview(data, added, path, box=None):
    x0, y0, x1, y1 = box or (-6600, -5000, 8600, 7500)
    W = 1800; k = W / (x1 - x0); H = int((y1 - y0) * k)
    T = lambda p: "%.1f,%.1f" % ((p[0] - x0) * k, (p[1] - y0) * k)
    o = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d"><rect width="%d" height="%d" fill="#1e3c6e"/>' % (W, H, W, H)]
    for ring in data["coasts"]: o.append('<polygon fill="#78aa5a" points="%s"/>' % " ".join(T(p) for p in ring))
    o.append('<polygon fill="#3c78c8" points="%s"/>' % " ".join(T(p) for p in data["lake"]))
    for v in data["villages"]:
        o.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="none" stroke="#e67a3c" stroke-dasharray="4 3"/>' % ((v["c"][0] - x0) * k, (v["c"][1] - y0) * k, v["r"] * k))
    for r in data["roads"]:
        col = "#d22" if r in added else ("#eee" if r["k"] in ("bridge", "tunnel") else "#222")
        o.append('<polyline fill="none" stroke="%s" stroke-width="%s" points="%s"/>' % (col, "2" if r in added else "1.3", " ".join(T(p) for p in r["p"])))
    for name, n in data["nodes"].items():
        if x0 <= n[0] <= x1 and y0 <= n[1] <= y1:
            o.append('<circle cx="%.1f" cy="%.1f" r="2.5" fill="#ff0"/><text x="%.1f" y="%.1f" font-size="11" fill="#ff0">%s %d</text>' %
                     ((n[0] - x0) * k, (n[1] - y0) * k, (n[0] - x0) * k + 4, (n[1] - y0) * k - 4, name, n[2]))
    o.append("</svg>")
    open(path, "w").write("\n".join(o))

def main():
    if "--old-island" not in sys.argv:
        sys.exit("roads.py's designs are superseded: Velora is built by tools/velora/natural/natural.py (see this file's docstring)")
    check = "--check" in sys.argv
    J = mapjson.load(MAP)
    data = island(J)
    old_roads, added = build(data)
    ok = report(data, old_roads, added)
    print()
    routes = []
    for route in REWRITE:
        out, info = route_json(data, route)
        routes.append(out)
        print("%-9s drawn %6.0f m, legs %6.0f m in %d, net %+.1f m, ascent %4.0f m, steepest %.2f%%, %d points, sprint %s, climbs %s (rewritten in place)" %
              (info["id"], info["drawn"], info["legs"], info["nlegs"], info["net"], info["ascent"], info["steepest"], info["points"], info["sprint"], info["kom"]))
        print("          turns at junctions: %s; country: %s" % (", ".join(info["turns"]), " ".join(info["locked"])))
    tour = json.loads(json.dumps(mapjson.route(J, SPLICE["id"])))
    info = splice_route(data, tour)
    if info["same"]: print("%-9s its Col du Géant stretch is the roads' already: left as it is" % SPLICE["id"])
    else: print("%-9s lap %.0f m -> %.0f m: G1 to G5 was %.0f m, now %.0f m; %d legs (spliced)" % (SPLICE["id"], info["old"], info["new"], info["stretch_old"], info["stretch_new"], info["legs"]))
    for route in ROUTES:
        out, info = route_json(data, route)
        routes.append(out)
        print("%-9s drawn %6.0f m, legs %6.0f m in %d, net %+.1f m, ascent %4.0f m, steepest %.2f%%, %d points, sprint %s, climbs %s" %
              (info["id"], info["drawn"], info["legs"], info["nlegs"], info["net"], info["ascent"], info["steepest"], info["points"], info["sprint"], info["kom"]))
        print("          turns at junctions: %s; country: %s" % (", ".join(info["turns"]), " ".join(info["locked"])))
        if info["steepest"] > (11.6 if "G3" in route["nodes"] else 9.2) or abs(info["net"]) > 5: ok = False; print("   !! check this route")
    if "--preview" in sys.argv:
        at = sys.argv.index("--preview")
        box = tuple(float(v) for v in sys.argv[at + 2:at + 6]) if len(sys.argv) >= at + 6 else None
        preview(data, added, sys.argv[at + 1], box)
    if not ok:
        print("\nproblems above: nothing written" if not check else "\nproblems above")
        if not check: sys.exit(2)
    if check: return
    update_map(J, data)
    for out in routes: put_route(J, out)
    mapjson.route(J, SPLICE["id"]).update(tour)
    changed = mapjson.save(MAP, J)
    print("\n%s %s (%d roads, %d junctions, %d routes of this tool's)" % ("wrote" if changed else "no change to", os.path.relpath(MAP),
                                                                         len(data["roads"]), len(data["nodes"]), len(ROUTES) + len(REWRITE) + 1))

if __name__ == "__main__":
    main()
