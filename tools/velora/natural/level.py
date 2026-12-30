#!/usr/bin/env python3
"""Small repairs to Velora's ground, in the pack's heights.png as it stands (nothing else is written: map.json's roads and
courses stay byte for byte). Plain Python, nothing to install; run it after natural.py's build (`--seabed` and
`--buttes` once each).

    python3 tools/velora/natural/level.py [--write] [--seabed] [--buttes] [--lines <lines.json>] [--out <heights.png>]

- The ground a landmark's model needs level (LEVEL): the castle's walls stand on one height all round.
- `--seabed`: the sea bed where two bakes meet along a straight line (SEABED): between the north headlands and Mars,
  whose sea is baked as a plate of its own with a 40 m step at its edge, and round the Neon Quarter's square island. The
  bed there is made to fall away from the nearest shore as land.swift's does everywhere else (its shelf wide in some
  places, narrow in others), so the water's colour follows the coast.
- `--buttes`: the desert highway's skyline (BUTTES): flat-topped rocks with sheer sides and a skirt of scree, where its
  riders have them ahead against the sky, 185 m or more from any road.
- `--lines`: runs of road as the engine draws them ({"lines": [[[x, y, height], ...], ...]}, TerrainBake's bakeLines or a
  few of its runs), pressed in: the ground at their height beside them, and a bank up or down to the hill's. For a road
  whose drawn line has moved (a hairpin opened where it stands: RouteMap.openHairpins) without laying the island again.
"""
import array, json, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
import grid as G        # finds bake (read_png, write_png)

PACK = os.path.join(ROOT, "Maps", "velora")
# By kind of landmark: level to the first radius (metres), and eased into the hill by the second.
LEVEL = {"castle": (42.0, 60.0)}
# (x, y, the top's half length and half width, the way it runs in degrees, its height, a seed)
BUTTES = [(3700, -3300, 62, 34, 60, 88, 1), (3795, -3222, 13, 11, 0, 62, 2), (6150, -3250, 58, 30, 150, 82, 3), (5500, -1000, 70, 36, 95, 78, 4), (5405, -1010, 14, 11, 40, 54, 5)]
# (west, north, east, south, over how many metres each edge blends into the bed as it is)
SEABED = [(-7200, -6000, 7400, -4500, 300), (4500, -10600, 10700, -5000, 300), (1700, 4300, 6000, 7600, 260)]


def rise(a, b, x):
    t = min(max((x - a) / (b - a), 0.0), 1.0)
    return t * t * (3 - 2 * t)


class Ground:
    """The grid's heights in metres; only the samples changed are written differently."""
    def __init__(self, png, base):
        self.w, self.h, px = G.bake.read_png(png)
        self.px, self.low, self.q = array.array("H", px), base["low"], (base["high"] - base["low"]) / 65535
        self.cell, (self.ox, self.oy) = float(base["cell"]), base["origin"]
        self.changed = {}

    def sample(self, i, j):
        k = j * self.w + i
        return self.changed.get(k, self.low + self.px[k] * self.q)

    def at(self, x, y):
        gi, gj = (x - self.ox) / self.cell, (y - self.oy) / self.cell
        i, j = min(max(int(gi), 0), self.w - 2), min(max(int(gj), 0), self.h - 2)
        u, v = gi - i, gj - j
        return (self.sample(i, j) * (1 - u) + self.sample(i + 1, j) * u) * (1 - v) + (self.sample(i, j + 1) * (1 - u) + self.sample(i + 1, j + 1) * u) * v

    def around(self, lo, hi):
        """The samples of a box: (i, j, x, y)."""
        for j in range(max(int((lo[1] - self.oy) / self.cell), 0), min(int((hi[1] - self.oy) / self.cell) + 2, self.h)):
            for i in range(max(int((lo[0] - self.ox) / self.cell), 0), min(int((hi[0] - self.ox) / self.cell) + 2, self.w)):
                yield i, j, self.ox + i * self.cell, self.oy + j * self.cell

    def set(self, new):
        for (i, j), z in new.items(): self.changed[j * self.w + i] = z


def noise(x, y, seed):
    """Smooth value noise, -1 to 1, one bump a unit."""
    def at(i, j):
        n = (i * 374761393 + j * 668265263 + seed * 2147483647) & 0xFFFFFFFF
        n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
        return ((n ^ (n >> 16)) & 0xFFFF) / 32767.5 - 1
    i, j = math.floor(x), math.floor(y)
    u, v = rise(0, 1, x - i), rise(0, 1, y - j)
    return (at(i, j) * (1 - u) + at(i + 1, j) * u) * (1 - v) + (at(i, j + 1) * (1 - u) + at(i + 1, j + 1) * u) * v


def shore_distance(land, w, h):
    """How far each sample is from the nearest one of land, in samples (Felzenszwalb and Huttenlocher's)."""
    far = 1e12
    def pass1(f):
        n, v, z, k, d = len(f), [0] * len(f), [0.0] * (len(f) + 1), 0, [0.0] * len(f)
        z[0], z[1] = -far, far
        for q in range(1, n):
            while True:
                s = ((f[q] + q * q) - (f[v[k]] + v[k] * v[k])) / (2 * q - 2 * v[k])
                if s > z[k] or k == 0: break
                k -= 1
            if s > z[k]: k += 1
            v[k] = q; z[k] = s if k else -far; z[k + 1] = far
        k = 0
        for q in range(n):
            while z[k + 1] < q: k += 1
            d[q] = (q - v[k]) ** 2 + f[v[k]]
        return d
    cols = [pass1([0.0 if land[j * w + i] else 1e9 for j in range(h)]) for i in range(w)]
    out = []
    for j in range(h): out += [math.sqrt(d) for d in pass1([cols[i][j] for i in range(w)])]
    return out


def seabed(g, west, north, east, south, blend, reach=1200):
    """The bed of a box of sea laid again from its shores (land.swift's shape step's profile)."""
    i0, j0 = [max(int((a - reach - o) / g.cell), 0) for a, o in ((west, g.ox), (north, g.oy))]
    i1, j1 = min(int((east + reach - g.ox) / g.cell), g.w - 1), min(int((south + reach - g.oy) / g.cell), g.h - 1)
    w, h = i1 - i0 + 1, j1 - j0 + 1
    # Land is a sample over the water with most of those round it: not the specks a tunnel's ends left in a row.
    over = [g.sample(i0 + i, j0 + j) > 0 for j in range(h) for i in range(w)]
    def land(i, j): return over[j * w + i] and sum(over[max(b, 0) * w + max(i - 1, 0):max(b, 0) * w + i + 2].count(True) for b in (j - 1, j, min(j + 1, h - 1))) >= 6
    far = shore_distance([land(i, j) for j in range(h) for i in range(w)], w, h)
    new = {}
    for j in range(h):
        y = g.oy + (j0 + j) * g.cell
        if not north <= y <= south: continue
        for i in range(w):
            x, s = g.ox + (i0 + i) * g.cell, far[j * w + i] * g.cell
            if s <= 0 or not west <= x <= east: continue
            # (An edge of the box on the grid's own edge doesn't blend: there's no bed beyond it.)
            inside = min([d for d, edge in ((x - west, west > g.ox), (east - x, i1 < g.w - 1), (y - north, north > g.oy), (south - y, True)) if edge])
            k = rise(0, blend, inside) * rise(4, 36, s)
            if k <= 0: continue
            # (Turned off the grid's own lines, or its lumps would square up with them.)
            u, v = x * 0.82 + y * 0.57, y * 0.82 - x * 0.57
            wide = 0.65 * noise(u / 900, v / 900, 91) + 0.35 * noise(u / 380 + 9, v / 380, 92)
            shelf = 150 + 330 * rise(-0.7, 0.8, wide)
            bed = -0.35 - 2.2 * rise(0, 90, s) - 4.4 * rise(90, shelf, s) - 38 * rise(shelf * 0.9, shelf * 1.9, s)
            old = g.sample(i0 + i, j0 + j)
            new[i0 + i, j0 + j] = old + (min(bed, -0.35) - old) * k
    g.set(new)
    return len(new)


def butte(g, x, y, long, wide, way, height, seed):
    """A butte stood on the ground: a level top with a worn rim, a cliff, and scree down to the flats."""
    foot = sum(g.sample(int((x + 90 * math.cos(a) - g.ox) / g.cell), int((y + 90 * math.sin(a) - g.oy) / g.cell)) for a in range(6)) / 6
    c, sn = math.cos(math.radians(way)), math.sin(math.radians(way))
    new = {}
    for i, j, px, py in g.around((x - 170, y - 170), (x + 170, y + 170)):
        u, v = (px - x) * c + (py - y) * sn, (py - y) * c - (px - x) * sn
        a = math.atan2(v / wide, u / long)
        r = math.hypot(u / long, v / wide)
        edge = (long * wide) ** 0.5 * (r - 1) if r > 0 else -wide     # about how far outside the top's edge
        edge += 7 * noise(math.cos(a) * 3 + seed, math.sin(a) * 3, 81) + 3.5 * noise(px / 17, py / 17, 82 + seed)
        scree = 0.36 * height
        top = height * (1 + 0.05 * noise(px / 40, py / 40, 83 + seed))
        if edge <= 0: z = top
        elif edge < 15: z = top + (scree - top) * rise(0, 15, edge)
        else: z = scree * max(0.0, 1 - (edge - 15) / 62) ** 1.7
        old = g.sample(i, j)
        if z > 0.05 and foot + z > old: new[i, j] = old + (foot + z - old) * rise(0, 6, z)
    g.set(new)
    return len(new)


def level(g, at, flat, ease):
    """The ground round `at` at its height there: within a cell past `flat`, so no slope reaches inside it."""
    z = g.at(*at)
    new = {}
    for i, j, x, y in g.around((at[0] - ease, at[1] - ease), (at[0] + ease, at[1] + ease)):
        k = 1 - rise(flat + g.cell * 0.7, ease, math.dist((x, y), at))
        if k > 0: new[i, j] = g.sample(i, j) + (z - g.sample(i, j)) * k
    g.set(new)
    return z


def press(g, line, shelf=10.0, ends=25.0):
    """A drawn road pressed in: the ground moved by how far the road stands over it, wholly within `shelf` metres and
    fading over a bank three times as long as it's high (30 to 150 m), as the ride meets one (WorldModel.smoothGround);
    nothing at the run's own ends, where the road carries on as it was."""
    s = [0.0]
    for a, b in zip(line, line[1:]): s.append(s[-1] + math.dist(a[:2], b[:2]))
    gaps = [(z - g.at(x, y)) * rise(0, ends, c) * rise(0, ends, s[-1] - c) for (x, y, z), c in zip(line, s)]
    lo, hi = [min(p[k] for p in line) - 160 for k in (0, 1)], [max(p[k] for p in line) + 160 for k in (0, 1)]
    new = {}
    for i, j, x, y in g.around(lo, hi):
        near, d, total, weight = 0.0, 1e9, 0.0, 0.0
        for (px, py, _), gap in zip(line, gaps):
            e = (px - x) ** 2 + (py - y) ** 2
            if e < d: near, d = gap, e
            total += gap / (e + 60); weight += 1 / (e + 60)
        d = math.sqrt(d)
        # Between a hairpin's two legs, what both ask for, by nearness.
        k = rise(shelf, 28, d)
        gap = near * (1 - k) + total / weight * k
        fade = 1 - rise(shelf, shelf + min(max(30, 3 * abs(gap)), 150), d)
        if fade > 0: new[i, j] = g.sample(i, j) + gap * fade
    g.set(new)
    return max(gaps, key=abs)


def main():
    args = sys.argv[1:]
    lines = args[args.index("--lines") + 1] if "--lines" in args else None
    png = os.path.join(PACK, "heights.png")
    out = args[args.index("--out") + 1] if "--out" in args else png
    g = Ground(png, json.load(open(os.path.join(PACK, "map.json")))["world"]["terrain"]["base"])
    for run in (json.load(open(lines))["lines"] if lines else []):
        print("a run of %d points from %.0f, %.0f: pressed by up to %.1f m" % (len(run), run[0][0], run[0][1], press(g, run)))
    for s in json.load(open(os.path.join(PACK, "landmarks.json")))["sites"]:
        if s["kind"] in LEVEL:
            print("%s: level at %.1f m to %.0f m round it" % (s["kind"], level(g, s["at"], *LEVEL[s["kind"]]), LEVEL[s["kind"]][0]))
    if "--seabed" in args:
        for box in SEABED: print("the sea bed laid again from its shores: %d samples" % seabed(g, *box))
    if "--buttes" in args:
        for b in BUTTES: print("a butte at %d, %d: %d samples" % (b[0], b[1], butte(g, *b)))
    moved = 0
    for k, z in g.changed.items():
        v = min(max(int(round((z - g.low) / g.q)), 0), 65535)
        if v != g.px[k]: moved += 1; g.px[k] = v
    print("%d samples changed" % moved)
    if "--write" in args and moved:
        G.bake.write_png(out, g.w, g.h, g.px)
        print("wrote", out)


if __name__ == "__main__":
    main()
