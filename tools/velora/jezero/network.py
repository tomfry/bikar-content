#!/usr/bin/env python3
"""Velora's Mars as Jezero crater's western side: its junctions and roads, laid on the real ground (route.py's
road-finder) and graded, in Velora's metres, written as `network.json` for apply.py.

    python3 tools/velora/jezero/network.py          # writes network.json, network.png and a report

Where it lies in Velora: strip post (c, r) stands at (X0 + 20 c, Y0 + 20 r), and a height of Mars stands at
that height + LIFT (the strip's lowest point 20 m above Velora's sea).
"""
import json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from route import *

X0, Y0, LIFT = -8500.0, -11100.0, 2614.0
def world(c, r): return (X0 + 20 * c, Y0 + 20 * r)
def post(x, y): return ((x - X0) / 20, (y - Y0) / 20)

# Mars's coast. Its south shore faces the main island across the channel: about 700 m clear of the island by the
# warp portals, and further south in the west and the east, where the island's coast lies further back, so the rim's
# high ground has room to come down to the sea. Its east edge lies out on the crater floor.
#
# It holds just the delta and the floor round it, so Mars stays in proportion to the rest of the island. Each shore
# wanders a little, as a coast does.
EAST = 5000.0
VELORA = dict(north=-10300.0, west=-2300.0)
NORTH, WEST = VELORA["north"], VELORA["west"]
def shore_south(x):
    """The south shore's y at x (metres)."""
    def blend(a, b, x0, x1): t = ease((x - x0) / (x1 - x0)); return a + (b - a) * t
    if x < -2500: base = blend(-4700.0, -5420.0, -3600, -2500)
    elif x > 2400: base = blend(-5420.0, -5150.0, 2400, 3400)
    else: base = -5420.0
    return base + 30 * math.sin(x / 370.0) + 18 * math.sin(x / 140.0 + 1.3)
def shore_east(y):
    return EAST + 60 * math.sin(y / 330.0) + 25 * math.sin(y / 120.0 + 0.7)
def shore_north(x, ext=VELORA):
    return ext["north"] + 70 * math.sin(x / 410.0 + 0.4) + 30 * math.sin(x / 150.0 + 2.1)
def shore_west(y, ext=VELORA):
    # A headland and a bay or two along it, rather than a straight cut.
    return ext["west"] + 120 * math.sin(y / 520.0 + 1.1) + 45 * math.sin(y / 170.0 + 0.3)
def inland(x, y, ext=VELORA):
    """How far inland a point is, metres (negative out at sea)."""
    return min(shore_south(x) - y, shore_east(y) - x, y - shore_north(x, ext), x - shore_west(y, ext))
def coast_ring(step=200.0, ext=VELORA):
    """The coast as a ring (clockwise seen from above, x east, y south), a point every `step` metres along the shores:
    the north shore west to east, down the east shore, the south shore back west, and up the west shore."""
    def west_at(y): return shore_west(y, ext)
    def north_at(x): return shore_north(x, ext)
    # Where the shores meet: the north-west corner, found by stepping (the shores are near straight there).
    x0 = west_at(ext["north"])
    pts = []
    x = x0
    while x < shore_east(north_at(x)):
        pts.append((x, north_at(x))); x += step
    y = north_at(x) + step
    while y < shore_south(shore_east(y)):
        pts.append((shore_east(y), y)); y += step
    x = shore_east(y)
    while x > west_at(shore_south(x)):
        pts.append((x, shore_south(x))); x -= step
    y = shore_south(x)
    while y > north_at(west_at(y)):
        pts.append((west_at(y), y)); y -= step
    return [(round(p[0], 1), round(p[1], 1)) for p in pts]

# The junctions, strip posts. JS is the start of both courses, on the crater floor by the landing site, where the base is.
NODES = {
    "JS": (607, 238),   # the landing site: the base, the start; the east warp tunnel comes up here
    "JK": (452, 222),   # the foot of the delta front, west of Kodiak
    "JD": (440, 178),   # the top of the delta front
    "JC": (385, 150),   # the west side of the delta top, by its crater
    "JV": (240, 82),    # Neretva Vallis, where the channel opens onto the delta
    "JT": (107, 163),   # the rim crest
    "JN": (520, 100),   # the north edge of the delta top
    "JF": (90, 92),     # the foot of the rim's north face, the head of the channel
    "JR": (250, 262),   # the foot of the crater wall's steepest band, on the descent
    "JW": (440, 266),   # the floor south-west of Kodiak: the west warp tunnel comes up here
    "JE": (628, 266),   # the floor south of the landing site, where the Séítah Road turns north to the base
}
# Velora's own warp portals on the main island's north shore, at the foot of the tunnels.
PORTALS = {"PN1": (-600.0, -4450.0, 10.0), "PN2": (1800.0, -4500.0, 10.0)}

# Roads: from, to, name, kind, the posts it passes between them. Fourteen of them, tunnels included: they take the old
# Mars's fourteen places in map.json's network (apply.py), so no other road on the island moves (a road's place seeds its
# roadside).
ROADS = [
    ("JS", "JK", "Jezero Floor", "tarmac", [(530, 246), (490, 240)]),        # under Kodiak's north side
    ("JK", "JD", "Delta Front", "tarmac", []),
    ("JD", "JC", "Belva Road", "tarmac", []),
    ("JC", "JN", "Delta Top", "tarmac", [(372, 112), (420, 80)]),
    ("JN", "JS", "Delta Top", "tarmac", [(600, 150)]),
    ("JC", "JV", "Neretva Vallis", "tarmac", [(330, 72)]),
    # Up the channel to the foot of the rim's north face, then three hairpins up it to the crest.
    ("JV", "JF", "Neretva Vallis", "tarmac", [(165, 95)]),   # the channel's head, to the foot of the rim
    ("JF", "JT", "Rim Road", "tarmac", [(160, 130), (133, 205)]),
    # Off the crest south-west across its top (clear of the climb's last hairpin), then down the crater wall in a Z:
    # south along the rim's shoulder, a long traverse north across the steepest of the wall, back south below it, and out
    # onto the delta.
    ("JT", "JR", "Rim Descent", "tarmac", [(98, 200), (112, 240), (170, 268), (200, 192)]),
    ("JR", "JW", "Rim Descent", "tarmac", [(300, 240), (420, 225)]),
    ("JW", "JE", "Séítah Road", "dirt", [(470, 262), (540, 262)]),            # under Kodiak's south side
    ("JE", "JS", "Landing Road", "tarmac", []),
]
# (The east tunnel comes up at the base, so the Tour of Velora can leave Mars there without riding a road back again;
# the Séítah Road reaches the base from the south, so Jezero Rim's lap doesn't end in a U-turn.)
TUNNELS = [("PN1", "JW", "Mars Warp Tunnel"), ("PN2", "JS", "Mars Warp Tunnel")]

LIMIT = 0.145    # the steepest any 20 m of road may be once graded (the map check warns over 15%: the ground looks odd)
SMOOTH = 4       # posts either side the ground is averaged over (three times): a road is cut and filled
EASE = 150.0     # metres over which a road meets its junction's height

def ground(c, r):
    """The ground's height at a post, averaged over the posts round it (a junction's height)."""
    return sum(zf(c + dx, r + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)) / 9

def ease(s):
    s = min(max(s, 0.0), 1.0)
    return s * s * (3 - 2 * s)

def open_round(p, passes=3):
    """Chaikin's corner cutting on an open line, its ends kept."""
    for _ in range(passes):
        q = [p[0]]
        for a, b in zip(p, p[1:]):
            q.append((a[0] * 0.75 + b[0] * 0.25, a[1] * 0.75 + b[1] * 0.25))
            q.append((a[0] * 0.25 + b[0] * 0.75, a[1] * 0.25 + b[1] * 0.75))
        q.append(p[-1]); p = q
    return p

def lay(a, b, via):
    """The road's line in posts: the road-finder between each pair of its points, thinned to its corners, rounded."""
    pts = [NODES[a]] + via + [NODES[b]]
    line = []
    for u, v in zip(pts, pts[1:]):
        seg = path(u, v, target=0.09, limit=0.20)
        if seg is None: raise SystemExit("no road from %s to %s" % (u, v))
        line += seg[:-1]
    line.append(pts[-1])
    return even(open_round(thin(line)), 1.0)

def grade(line, h0, h1):
    """The road's heights: the ground's along it, evened, met to its junctions' heights, held under LIMIT."""
    n = len(line)
    cum = [0.0]
    for p, q in zip(line, line[1:]): cum.append(cum[-1] + math.hypot(q[0] - p[0], q[1] - p[1]) * 20)
    e = [zf(*p) for p in line]
    for _ in range(3):
        e = [sum(e[min(max(i + k, 0), n - 1)] for k in range(-SMOOTH, SMOOTH + 1)) / (2 * SMOOTH + 1) for i in range(n)]
    L = cum[-1]
    d0, d1 = h0 - e[0], h1 - e[-1]
    e = [e[i] + d0 * (1 - ease(cum[i] / EASE)) + d1 * (1 - ease((L - cum[i]) / EASE)) for i in range(n)]
    e[0], e[-1] = h0, h1
    for _ in range(20000):
        worst = 0.0
        for i in range(n - 1):
            ds = max(cum[i + 1] - cum[i], 1e-6); g = (e[i + 1] - e[i]) / ds
            if abs(g) > LIMIT + 1e-4:
                over = (abs(g) - LIMIT) * ds / 2 * (1 if g > 0 else -1)
                if i > 0: e[i] += over
                if i + 1 < n - 1: e[i + 1] -= over
                worst = max(worst, abs(g))
        if worst == 0: break
    else: raise SystemExit("a road wouldn't come under %.0f%%" % (LIMIT * 100))
    return e, cum

def build():
    heights = {k: ground(*p) for k, p in NODES.items()}
    nodes = {k: [round(world(*p)[0], 1), round(world(*p)[1], 1), round(heights[k] + LIFT, 2)] for k, p in NODES.items()}
    roads = []
    for a, b, name, kind, via in ROADS:
        line = lay(a, b, via)
        e, cum = grade(line, heights[a], heights[b])
        pts = [[round(world(*p)[0], 1), round(world(*p)[1], 1), round(h + LIFT, 2)] for p, h in zip(line, e)]
        pts[0], pts[-1] = list(nodes[a]), list(nodes[b])
        roads.append({"a": a, "b": b, "k": kind, "n": name, "p": pts, "ground": [round(zf(*p) + LIFT, 2) for p in line]})
    for a, b, name in TUNNELS:
        p0 = PORTALS[a]; p1 = nodes[b]
        n = max(int(math.hypot(p1[0] - p0[0], p1[1] - p0[1]) / 20), 2)
        pts = [[round(p0[0] + (p1[0] - p0[0]) * k / n, 1), round(p0[1] + (p1[1] - p0[1]) * k / n, 1),
                round(p0[2] + (p1[2] - p0[2]) * ease(k / n), 2)] for k in range(n + 1)]
        roads.append({"a": a, "b": b, "k": "tunnel", "n": name, "p": pts})
    return nodes, roads

def report(nodes, roads):
    ok = True
    print("%-16s %-4s %-4s %7s %7s %6s %7s %7s" % ("road", "from", "to", "length", "rise", "max%", "cut/fill", "minR"))
    for r in roads:
        p = r["p"]
        cum = [0.0]
        for u, v in zip(p, p[1:]): cum.append(cum[-1] + math.hypot(v[0] - u[0], v[1] - u[1]))
        gs = [(p[i + 1][2] - p[i][2]) / max(cum[i + 1] - cum[i], 1e-6) * 100 for i in range(len(p) - 1)]
        cut = max((abs(h - g) for (_, _, h), g in zip(p, r.get("ground", []))), default=0)
        rmin = 1e9
        for i in range(2, len(p) - 2):
            a, b, c = p[i - 2], p[i], p[i + 2]
            ab = math.hypot(b[0] - a[0], b[1] - a[1]); bc = math.hypot(c[0] - b[0], c[1] - b[1]); ca = math.hypot(a[0] - c[0], a[1] - c[1])
            area = abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])) / 2
            if area > 1e-6: rmin = min(rmin, ab * bc * ca / (4 * area))
        print("%-16s %-4s %-4s %6.0fm %+6.0fm %5.1f%% %6.1fm %6.0fm" % (r["n"], r["a"], r["b"], cum[-1], p[-1][2] - p[0][2],
              max(abs(g) for g in gs), cut, rmin))
        if max(abs(g) for g in gs) > LIMIT * 100 + 0.1: ok = False; print("   !! too steep")
        if rmin < 17 and r["k"] != "tunnel": print("   (a corner tighter than 17 m)")
    for k, v in sorted(nodes.items()): print("  %s at (%.0f, %.0f), %.0f m" % (k, v[0], v[1], v[2]))
    return ok

def picture(roads, path_out):
    W2, H2 = w * 2, h * 2
    big = array.array('f', [0]) * (W2 * H2)
    for j in range(H2):
        for i in range(W2): big[j * W2 + i] = G[(j // 2) * w + i // 2]
    img = shade(big, W2, H2, 10, lo, hi)
    cols = {"tarmac": (255, 230, 60), "dirt": (255, 160, 60), "tunnel": (160, 120, 255)}
    for r in roads:
        col = cols.get(r["k"], (255, 255, 255))
        for u, v in zip(r["p"], r["p"][1:]):
            (x, y), (x2, y2) = post(u[0], u[1]), post(v[0], v[1])
            n = int(max(abs(x2 - x), abs(y2 - y)) * 4) + 1
            for k in range(n + 1):
                px = int((x + (x2 - x) * k / n) * 2); py = int((y + (y2 - y) * k / n) * 2)
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        if 0 <= px + dx < W2 and 0 <= py + dy < H2: img[((py + dy) * W2 + px + dx) * 3:((py + dy) * W2 + px + dx) * 3 + 3] = bytes(col)
    png(path_out, W2, H2, img)

def closeup(roads, path_out, c0_, r0_, c1_, r1_, k=4):
    W2, H2 = (c1_ - c0_) * k, (r1_ - r0_) * k
    big = array.array('f', [0]) * (W2 * H2)
    for j in range(H2):
        for i in range(W2): big[j * W2 + i] = G[(r0_ + j // k) * w + c0_ + i // k]
    img = shade(big, W2, H2, 20 / k, lo, hi)
    palette = [(255, 230, 60), (60, 240, 255), (255, 90, 200), (120, 255, 120), (255, 140, 40), (180, 140, 255), (255, 255, 255)]
    for n, r in enumerate(roads):
        col = palette[n % len(palette)]
        for u, v in zip(r["p"], r["p"][1:]):
            (x, y), (x2, y2) = post(u[0], u[1]), post(v[0], v[1])
            m = int(max(abs(x2 - x), abs(y2 - y)) * k * 2) + 1
            for t in range(m + 1):
                px = int((x + (x2 - x) * t / m - c0_) * k); py = int((y + (y2 - y) * t / m - r0_) * k)
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        if 0 <= px + dx < W2 and 0 <= py + dy < H2: img[((py + dy) * W2 + px + dx) * 3:((py + dy) * W2 + px + dx) * 3 + 3] = bytes(col)
    png(path_out, W2, H2, img)

if __name__ == "__main__":
    nodes, roads = build()
    ok = report(nodes, roads)
    here = os.path.dirname(os.path.abspath(__file__))
    out = {"nodes": nodes, "roads": [{k: v for k, v in r.items() if k != "ground"} for r in roads],
           "place": {"x0": X0, "y0": Y0, "lift": LIFT, "strip": list(STRIP)}}
    json.dump(out, open(os.path.join(here, "network.json"), "w"), separators=(",", ":"))
    picture(roads, os.path.join(OUT, "network.png"))
    closeup(roads, os.path.join(OUT, "network-west.png"), 60, 50, 360, 290, 3)
    print("written network.json" + ("" if ok else " (with problems: see above)"))
