"""The Blocklands' models: everything built of blocks, drawn here (no model is copied from anywhere).

One grid for all of it: a block is a cube a metre a side and a metre is 16 pixels, on the ground, the trees, the
cottages, the people and the bicycles alike. The trees, bushes, rocks, tufts and flowers grow wherever Bikar's own would
(theme.json's `plants`), so they're light: cubes in vertex colours, each a shade of its own and darker in its creases,
with the leaves' and bark's pixels laid on by materials.json (MATERIALS below, and make_map.py's). The set pieces
(cottages, the tower, the windmill, the start's arch, crags, the waterfall) are planned block by block in the map's
pixel-art textures.

Each has a far version (`.far.obj`) and the plants a `.distant.obj`. Units are metres, +x east, +y up, +z south; a
model's front faces -z (north)."""

import math
import random

from kit import Blocks, Mesh, rng

BUILT, GROUND = 2.0, 4.0  # metres a texture covers: 32 px and 64 px, so 16 pixels a metre on both

# The materials the models share: make_map.py adds its own. The plants' pixels are laid on in the world's metres
# (`project`), 32 of them over 2 m, on the graphics settings that draw them; the rest see each cube in its own shade.
def laid(texture, contrast=1.0):
    return {"texture": texture, "project": "world", "tile": 2, "contrast": contrast, "roughness": 0.95}


TIMBER = {"texture": "planks.png", "roughness": 0.9}
LOG = {"texture": "log.png", "roughness": 0.9}
ASHLAR = {"texture": "stone.png", "roughness": 0.9}
CRAG = {"texture": "rock-block.png", "roughness": 0.95}
MATERIALS = {
    "leaf": laid("leaves.png"),
    "blossom": laid("blossom.png"),
    "needle": laid("needles.png", 0.9),
    "bark": laid("bark.png"),
    "birch-bark": laid("birch-bark.png"),
    "pebble": laid("stone-pixels.png"),
    "hay": {"texture": "hay.png"},
    **{f"{m}/wood": LOG for m in ("cottage", "cottage-tall", "tower", "windmill", "well", "jetty", "arch", "lantern")},
    "fence/fence": TIMBER,
    "field-fence/fence": TIMBER,
    **{f"{m}/ashlar": ASHLAR for m in ("tower", "windmill", "arch", "lantern", "well", "cottage", "cottage-tall")},
    **{f"{m}/rock": CRAG for m in ("crag-pillar", "crag-wide", "crag-spire", "rock-arch", "falls-cliff")},
    "tower/flutter-cream": {"color": "#f2ecda"},
    "path/drape": {"texture": "road-earth.png", "roughness": 0.95},
}


def plant(name, about):
    m = Mesh(name, about)
    m.use("plant")
    return m


# MARK: Shades

LIT = {"x": 0.92, "X": 0.94, "y": 0.66, "Y": 1.0, "z": 0.97, "Z": 0.9}


def clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, v))


def noise3(seed, size):
    """Smooth noise through space, 0-1, its lumps about `size` metres across."""
    kept = {}

    def at(i, j, k):
        if (i, j, k) not in kept:
            kept[(i, j, k)] = rng(seed * 1000003 + i * 73856093 + j * 19349663 + k * 83492791).random()
        return kept[(i, j, k)]

    def value(p):
        f = [v / size for v in p]
        o = [math.floor(v) for v in f]
        t = [(a - b) ** 2 * (3 - 2 * (a - b)) for a, b in zip(f, o)]
        out = 0.0
        for c in range(8):
            d = (c & 1, c >> 1 & 1, c >> 2)
            w = 1.0
            for a in range(3):
                w *= t[a] if d[a] else 1 - t[a]
            out += w * at(o[0] + d[0], o[1] + d[1], o[2] + d[2])
        return out
    return value


def times(c, k):
    return tuple(v * k for v in c)


def slab(m, lo, hi, colour, sides="xXzZY", foot=1.0, head=1.0, material=None):
    """A block in one colour, each face shaded by the way it faces, from `foot` at its bottom to `head` at its top."""
    if material:
        m.use(material)
    (x0, y0, z0), (x1, y1, z1) = lo, hi
    f = {
        "x": [(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)], "X": [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)],
        "y": [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], "Y": [(x0, y1, z0), (x0, y1, z1), (x1, y1, z1), (x1, y1, z0)],
        "z": [(x0, y0, z0), (x0, y1, z0), (x1, y1, z0), (x1, y0, z0)], "Z": [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)],
    }
    out = {"x": (-1, 0, 0), "X": (1, 0, 0), "y": (0, -1, 0), "Y": (0, 1, 0), "z": (0, 0, -1), "Z": (0, 0, 1)}
    for s in sides:
        cols = []
        for p in f[s]:
            k = LIT[s] * (foot if p[1] < (y0 + y1) / 2 else head)
            cols.append(tuple(clamp(v * k / 255) for v in colour))
        m.face(f[s], out[s], [(0, 0), (1, 0), (1, 1), (0, 1)], colours=cols)


def card(m, x, z, dx, dz, y0, y1, colour, root=0.55, lean=(0.0, 0.0)):
    """An upright blade seen from both sides, dark at its root; `lean` how far its top stands off its foot."""
    pts = [(x - dx, y0, z - dz), (x + dx, y0, z + dz), (x + dx + lean[0], y1, z + dz + lean[1]), (x - dx + lean[0], y1, z - dz + lean[1])]
    cols = [tuple(clamp(v * k / 255) for v in colour) for k in (root, root, 1.0, 1.0)]
    for flip in (1, -1):
        m.face(pts, (-dz * flip, 0, dx * flip), [(0, 0), (1, 0), (1, 1), (0, 1)], colours=cols)


# MARK: Trees (theme.json's `plants`)
#
# Everything that grows is built of the same blocks as the ground: cubes a metre a side on the map's own grid (a trunk
# stands in the block from its origin to a metre east and south, so a tree on the grid stays on it at every quarter
# turn). Each leaf cube is a shade of its own, darker where others close it in, so it reads as a cube at any distance;
# close to, materials.json lays the leaves', needles' and bark's pixels on it in the world's metres.

OAK = [(86, 158, 50), (70, 138, 42), (104, 180, 60), (56, 116, 36)]
BIRCH_LEAF = [(142, 194, 74), (122, 176, 62), (164, 210, 90), (100, 154, 54)]
SPRUCE = [(70, 142, 72), (58, 122, 62), (86, 162, 82), (48, 104, 54)]
CHERRY = [(246, 164, 200), (234, 140, 184), (252, 194, 220), (214, 116, 164)]
BARK = (124, 86, 54)
BIRCH_BARK = (228, 226, 218)


def crown(b, palette, seed, y0, y1, sparks=()):
    """Colours a crown's cubes: the palette's shades drifting through it in clumps, lighter towards its top, no cube
    quite its neighbour's; the odd one of `sparks` (a leaf among blossom)."""
    r, clumps = rng(seed), noise3(seed, 2.3)
    for c in sorted(b.cells):
        p = b.middle(c)
        up = clamp((p[1] - y0) / max(0.1, y1 - y0))
        v = clumps(p) * 0.55 + up * 0.28 + r.uniform(-0.24, 0.28)
        col = palette[3] if v < 0.2 else palette[1] if v < 0.4 else palette[0] if v < 0.66 else palette[2]
        if sparks and r.random() < 0.05:
            col = r.choice(sparks)
        b.cells[c] = times(col, (0.9 + 0.14 * up) * r.uniform(0.9, 1.08))


def cubes(cells, size=1.0, at=(0, 0, 0)):
    """Cubes `size` metres a side from whole-number places (i, j, k), the corner of (0, 0, 0) at `at`."""
    lo = [min(c[a] for c in cells) for a in range(3)]
    n = [max(c[a] for c in cells) - lo[a] + 1 for a in range(3)]
    b = Blocks.grid([at[a] + lo[a] * size for a in range(3)], size, n)
    b.cells = {tuple(c[a] - lo[a] for a in range(3)): (0, 0, 0) for c in cells}
    return b


def layer(j, rows, i0, k0):
    """One layer of cubes from its plan: a row of characters a cube each, `#` a cube, the first at (i0, j, k0)."""
    return {(i0 + i, j, k0 + k) for k, row in enumerate(rows) for i, ch in enumerate(row) if ch == "#"}


def stem(m, i, k, y0, y1, colour, material, wide=1, foot=0.72, sides="xXzZ"):
    """A trunk a whole number of blocks square, darker at its foot and up under its leaves."""
    m.use(material)
    top = y1 - 0.9
    for a, b, f, h in ((y0, top, foot, 1.0), (top, y1, 1.0, 0.7)):
        slab(m, (i, a, k), (i + wide, b, k + wide), colour, sides=sides, foot=f, head=h)


def tree(name, about, layers, stems, palette, seed, leaf="leaf", bark="bark", wood=BARK, sparks=(), far=(), boughs=()):
    """A tree of blocks. `stems` its trunk's columns (i, k, blocks wide, top), `boughs` single blocks of its wood, `far`
    the boxes (x0, x1, y0, y1, z0, z1) it's drawn as from a way off; the last version is one box."""
    cells = set().union(*layers)
    b = cubes(cells)
    ys = [c[1] for c in cells]
    crown(b, palette, seed, min(ys), max(ys) + 1, sparks)
    near = plant(name, about)
    for i, k, wide, top in stems:
        stem(near, i, k, -0.4, top, wood, bark, wide)
    for i, j, k, sides in boughs:
        slab(near, (i, j, k), (i + 1, j + 1, k + 1), wood, sides=sides, foot=0.8, head=0.8, material=bark)
    b.draw(near, leaf, deep=0.17)
    col = b.mean()
    f, d = plant(name + ".far", about + " (far)"), plant(name + ".distant", about + " (distant)")
    i, k, wide, top = stems[0]
    slab(f, (i, -0.4, k), (i + wide, top, k + wide), wood, sides="xXzZ", foot=0.75, head=0.8)
    for q, (x0, x1, y0, y1, z0, z1) in enumerate(far):
        slab(f, (x0, y0, z0), (x1, y1, z1), col, sides="xXzZY" + ("y" if q == 0 else ""), foot=0.86, head=1.05)
    slab(d, (i, -0.4, k), (i + wide, top, k + wide), wood, sides="xz")
    x0, x1, y0, _, z0, z1 = far[0]
    slab(d, (x0 + 0.3, y0, z0 + 0.3), (x1 - 0.3, max(q[3] for q in far) - 0.8, z1 - 0.3), col, foot=0.9, head=1.02)
    return [near, f, d]


def oak():
    """A block oak: a trunk four blocks tall under a crown five wide, broader on one side, a knot of cubes on its top."""
    return tree("cube-oak", "a block oak", [
        layer(4, [" ### ", "#####", "#####", "#### ", " ### "], -2, -2),
        layer(5, ["#### ", "######", "######", "##### ", " ### "], -2, -2),
        layer(6, [" ### ", "#### ", "#####", " ### "], -2, -1),
        layer(7, ["##", "###"], -1, 0)],
        [(0, 0, 1, 4)], OAK, 201, far=[(-2, 3, 4, 6, -2, 3), (-1.6, 2.6, 6, 7.2, -1, 2.6)])


def oak_big():
    """A big block oak: a trunk two blocks square, its crown in two lobes one above and to the side of the other."""
    return tree("cube-oak-big", "a big block oak", [
        layer(5, ["  ###  ", " ##### ", "#######", "#######", " ##### ", "  ##   "], -3, -2),
        layer(6, [" ####  ", "#######", "#######", "#######", " ##### ", "  ###  "], -3, -2),
        layer(7, ["  ###  ", " ##### ", " ######", " ##### ", "  ##   "], -3, -2),
        layer(8, [" ### ", "#####", "#### ", " ### "], -1, -2),
        layer(9, ["###", "###"], 0, -1)],
        [(0, 0, 2, 5)], OAK, 202, far=[(-3, 4, 5, 7, -2, 3.6), (-2, 3.6, 7, 8, -1.8, 2.8), (-0.6, 3, 8, 9.6, -1.6, 1.6)])


def birch():
    """A block birch: a tall pale trunk with its dark dashes, a narrow crown."""
    return tree("cube-birch", "a block birch", [
        layer(5, ["###", "###", " ##"], -1, -1), layer(6, ["###", "###", "###"], -1, -1), layer(7, ["## ", "###", "###"], -1, -1),
        layer(8, [" # ", "###", " # "], -1, -1), layer(9, ["##"], 0, 0)],
        [(0, 0, 1, 5)], BIRCH_LEAF, 203, bark="birch-bark", wood=BIRCH_BARK, far=[(-1, 2, 5, 8, -1, 2), (-0.5, 1.5, 8, 9.5, -0.5, 1.5)])


def cherry():
    """A block cherry in blossom: a forked trunk under a wide flat crown in two shelves."""
    return tree("cube-cherry", "a block cherry in blossom", [
        layer(4, ["  ###  ", " ######", "#######", "#######", " ##### ", "  ###  "], -3, -3),
        layer(5, [" ####  ", "###### ", "#######", " ##### ", "  ##   "], -3, -2),
        layer(6, [" ## ", "####", " ## "], -1, -1)],
        [(0, 0, 1, 4)], CHERRY, 204, leaf="blossom", wood=(110, 70, 72), sparks=[(170, 206, 96), (255, 230, 240)],
        boughs=[(1, 3, 0, "XyzZ"), (-1, 3, 0, "xyzZ")], far=[(-3, 4, 4, 5.6, -2.6, 2.6), (-2, 3, 5.6, 6.6, -1.8, 2)])


def spruce():
    """A tall block spruce: three skirts of needles, each two blocks deep, and a spire."""
    wide = ["  ###  ", " ##### ", "#######", "#######", "#######", " ##### ", "  ###  "]
    five = [" ### ", "#####", "#####", "#####", " ### "]
    plus = [" # ", "###", " # "]
    return tree("cube-spruce", "a block spruce", [
        layer(2, wide, -3, -3), layer(3, five, -2, -2), layer(4, plus, -1, -1), layer(5, five, -2, -2), layer(6, plus, -1, -1),
        layer(7, ["###", "###", "###"], -1, -1), layer(8, ["#"], 0, 0), layer(9, plus, -1, -1), layer(10, ["#"], 0, 0),
        layer(11, ["#"], 0, 0)],
        [(0, 0, 1, 2)], SPRUCE, 205, leaf="needle", wood=(92, 64, 44),
        far=[(-2.8, 3.8, 2, 3.4, -2.8, 3.8), (-1.8, 2.8, 3.4, 5.9, -1.8, 2.8), (-0.8, 1.8, 5.9, 9.6, -0.8, 1.8), (0.1, 0.9, 9.6, 12, 0.1, 0.9)])


def bush(name, seed, berries=None):
    """A bush: a few leaf cubes; a berry bush has little square berries on them."""
    r = rng(seed)
    b = cubes(layer(0, ["## ", "###", " # "], -1, -1) | {(0, 1, 0)} | ({(-1, 1, 0)} if berries else set()))
    crown(b, OAK, seed, 0, 2)
    near = plant(name, "a block bush")
    b.draw(near, "leaf", skip="y", deep=0.17)
    if berries:
        near.use("plant")
        for c, s in b.showing("y"):
            pts, _ = b.quad(c, s)
            for _ in range(2):
                if s == "y" or r.random() > 0.62:
                    continue
                u, v, w = r.randrange(2, 12) / 16, r.randrange(3, 12) / 16, 2 / 16
                lo = [min(p[q] for p in pts) for q in range(3)]
                out = DIR[s]
                corners = []
                for a, c_ in ((0, 0), (1, 0), (1, 1), (0, 1)):
                    p, seen = [0, 0, 0], 0
                    for q in range(3):
                        if out[q]:
                            p[q] = lo[q] + out[q] * 0.03
                        else:
                            p[q] = lo[q] + ((u + a * w) if seen == 0 else (v + c_ * w))
                            seen += 1
                    corners.append(tuple(p))
                k = tuple(q / 255 for q in (berries if r.random() < 0.7 else times(berries, 0.8)))
                near.face(corners, out, [(0, 0)] * 4, colours=[k] * 4)
    col = b.mean()
    if berries:
        col = tuple(a * 0.93 + c * 0.07 for a, c in zip(col, berries))
    far, distant = plant(name + ".far", "a block bush (far)"), plant(name + ".distant", "a block bush (distant)")
    slab(far, (-1, -0.2, -1), (1.8, 1, 1.8), col, foot=0.88)
    slab(far, (-1 if berries else 0, 1, 0), (1, 2, 1), col)
    slab(distant, (-0.9, -0.2, -0.9), (1.6, 1.4, 1.6), col, sides="xzY")
    return [near, far, distant]


STONE = [(136, 140, 150), (124, 128, 139), (150, 154, 162), (110, 114, 126)]


def rock(name, seed, moss=None):
    """A rock: blocks of stone heaped, a half block on them; `moss` on its tops."""
    r = rng(seed)
    b = cubes(layer(0, ["## ", "###"], -1, -1) | {(0, 1, 0), (-1, 0, 1)} | (set() if moss else {(0, 1, -1)}))
    near = plant(name, "a block rock")
    top = []
    for c in sorted(b.cells):
        b.cells[c] = times(r.choice(STONE), r.uniform(0.95, 1.05))
    if moss:
        for c, s in list(b.showing("y")):
            if s == "Y":
                pts, dark = b.quad(c, s)
                k = r.uniform(0.92, 1.06)
                top.append((pts, [tuple(clamp(v * k * (1 - 0.17 * d) / 255) for v in moss) for d in dark]))
        for c, s in b.showing("y"):
            if s == "Y":
                continue
            pts, dark = b.quad(c, s)
            near.use("pebble")
            near.face(pts, DIR[s], [(0, 0)] * 4, colours=[tuple(clamp(v * LIT[s] * (1 - 0.17 * d) / 255) for v in b.cells[c]) for d in dark])
        near.use("leaf")
        for pts, cols in top:
            near.face(pts, (0, 1, 0), [(0, 0)] * 4, colours=cols)
    else:
        b.draw(near, "pebble", skip="y", deep=0.17)
    slab(near, (1, 0, 1), (1.5, 0.5, 1.5), STONE[1], foot=0.85, material="pebble")
    col = b.mean()
    far, distant = plant(name + ".far", "a block rock (far)"), plant(name + ".distant", "a block rock (distant)")
    slab(far, (-1, -0.2, -1), (1.7, 1, 1.3), col, foot=0.9)
    slab(far, (0, 1, 0 if moss else -1), (1, 2, 1), col)
    if moss:
        slab(far, (-1, 1, -1), (1.7, 1.03, 1.3), times(moss, 0.95), sides="Y")
    slab(distant, (-1, -0.2, -1), (1.6, 1.4, 1.3), col, sides="xzY")
    return [near, far, distant]


GRASS = [(110, 186, 58), (92, 168, 50), (130, 204, 70), (76, 146, 44)]
PIXEL = 1 / 16


def blade(m, x, z, y0, y1, colour, wide=2, across=0, root=0.6):
    """An upright blade a pixel or two wide, square on (`across` 0) or crosswise (1), seen from both sides."""
    w = wide * PIXEL / 2
    card(m, x, z, *((w, 0) if across == 0 else (0, w)), y0, y1, colour, root=root)


def tufts(name, seed):
    """Grass tufts: blades two pixels wide standing at uneven heights."""
    near, far, r = plant(name, "grass tufts"), plant(name + ".far", "grass tufts (far)"), rng(seed)
    for q, (x, z) in enumerate(((-0.5, -0.31), (-0.31, -0.19), (0.44, 0.06), (0.62, 0.19), (0.5, 0.31), (-0.12, 0.56), (0.06, 0.69), (-0.62, -0.12), (0.25, -0.5))):
        blade(near, x, z, -0.03, r.randrange(5, 13) * PIXEL, GRASS[q % 4], across=q % 2)
    for x, z, h in ((-0.5, -0.25, 0.6), (0.5, 0.15, 0.55), (0, 0.6, 0.45)):
        card(far, x, z, 0.14, 0, 0, h, GRASS[1], root=0.75)
        card(far, x, z, 0, 0.14, 0, h, GRASS[1], root=0.75)
    return [near, far]


HEADS = [(232, 52, 48), (252, 214, 48), (250, 248, 238), (244, 132, 192), (88, 124, 240)]


def flowers(name, seed):
    """Flowers: four square blooms on straight stems, a leaf or two beside them."""
    near, far = plant(name, "flowers"), plant(name + ".far", "flowers (far)")
    for x, z, h, c in ((-0.62, -0.5, 9, 0), (0.44, -0.62, 7, 2), (0.56, 0.44, 10, 4), (-0.31, 0.56, 8, 1)):
        y, col = h * PIXEL, HEADS[c]
        blade(near, x, z, 0, y, (76, 150, 52), wide=1)
        blade(near, x, z, 0, y, (70, 140, 48), wide=1, across=1)
        w = 2 * PIXEL
        slab(near, (x - w, y, z - w), (x + w, y + 2 * PIXEL, z + w), col, foot=0.84)
        slab(near, (x - PIXEL, y + 2 * PIXEL, z - PIXEL), (x + PIXEL, y + 3 * PIXEL, z + PIXEL), (252, 214, 48) if c != 1 else (222, 140, 40))
        card(far, x, z, 0.035, 0, 0, y, (76, 150, 52))
        slab(far, (x - 0.15, y, z - 0.15), (x + 0.15, y + 0.16, z + 0.15), col, sides="zY")
    for q, (x, z) in enumerate(((-0.5, -0.4), (0.3, -0.5), (0.44, 0.56))):
        blade(near, x, z, -0.02, 4 * PIXEL, GRASS[q], across=q % 2)
    return [near, far]


def petals(name, seed):
    """Fallen blossom: little flat squares of pink and white lying on the ground under the cherries, none quite level
    with the next, so where they lie on one another neither flickers."""
    r = rng(seed)
    near, far = plant(name, "fallen blossom"), plant(name + ".far", "fallen blossom (far)")
    for k in range(15):
        a, d = k * 2.4, 1.65 * math.sqrt((k + 0.6) / 15)
        x, z = (round(v / PIXEL) * PIXEL for v in (math.cos(a) * d * 0.82, math.sin(a) * d))
        c = r.choice([(246, 172, 206), (252, 204, 226), (238, 146, 190), (255, 230, 240)])
        w, y = r.choice((1, 1, 2)) * PIXEL, 0.03 + 0.003 * k
        slab(near, (x - w, 0.0, z - w), (x + w, y, z + w), c, sides="Y")
        if k in (2, 7) or k >= 10:
            q = 2 if k < 10 else 1.4                     # (the outer ones nearer their size, so it ends where the full one does)
            slab(far, (x - w * q, 0.0, z - w * q), (x + w * q, y, z + w * q), c, sides="Y")
    return [near, far]


def reeds(name, seed):
    """Reeds: straight stems with square brown heads among upright blades."""
    near, far = plant(name, "reeds"), plant(name + ".far", "reeds (far)")
    r = rng(seed)
    straw, green = (188, 184, 100), [(118, 174, 70), (100, 156, 60), (136, 190, 80)]
    for x, z, h in ((-0.25, 0.12, 2.0), (0.31, -0.37, 1.75), (0.12, 0.56, 1.5)):
        slab(near, (x - PIXEL / 2, -0.2, z - PIXEL / 2), (x + PIXEL / 2, h, z + PIXEL / 2), straw, sides="xXzZ", foot=0.6)
        slab(near, (x - 0.0625, h, z - 0.0625), (x + 0.0625, h + 0.4375, z + 0.0625), (112, 72, 42), sides="xXzZY", foot=0.8)
        slab(far, (x - 0.06, -0.2, z - 0.06), (x + 0.06, h + 0.1, z + 0.06), times(straw, 0.85), sides="xz")
    slab(far, (-0.33, 2.0, 0.02), (-0.17, 2.5, 0.18), (112, 72, 42), sides="xz")
    for q in range(12):
        a, d = q * 2.4, 0.16 + 0.06 * q
        x, z = (round(v / PIXEL) * PIXEL for v in (math.cos(a) * d * 0.75, math.sin(a) * d * 0.9))
        blade(near, x, z, -0.2, r.randrange(13, 28) * PIXEL, green[q % 3], across=q % 2, root=0.5)
    return [near, far]


def hay(name, seed):
    """A bale: two metres of straw bound with two bands of twine (hay.png)."""
    out = []
    for n in (name, name + ".far"):
        m = Mesh(n, "a hay bale" + (" (far)" if "far" in n else ""))
        m.light = footed(-0.1, None, 0.8)
        (x0, y0, z0), (x1, y1, z1) = (-1, -0.12, -0.75), (1, 1.38, 0.75)
        for s, w, h in (("z", 2, 1.5), ("Z", 2, 1.5), ("x", 1.5, 1.5), ("X", 1.5, 1.5)):
            Side(m, s, {"z": z0, "Z": z1, "x": x0, "X": x1}[s]).picture(-w / 2, w / 2, y0, y1, 0, "hay", (0, 0, w / 2, 0.75))
        m.face([(x0, y1, z0), (x0, y1, z1), (x1, y1, z1), (x1, y1, z0)], (0, 1, 0), [(0, 0), (0, 0.75), (1, 0.75), (1, 0)], "hay")
        out.append(m)
    return out


# MARK: Building with textures (props.json, the scenes)

GRAIN = {"wood", "planks", "roof-planks", "fence"}


def tbox(m, lo, hi, material, sides="xXyYzZ", grain=None, px=BUILT, tint=None):
    """A block in a texture at its true pixel size. Stone lies on the map's own grid, so blocks side by side join up;
    timber runs along `grain` (its longest way, if none), a board's edge on the block's, no two boards alike."""
    size = [hi[a] - lo[a] for a in range(3)]
    timber = material in GRAIN
    g = "xyz".index(grain) if grain else max(range(3), key=lambda a: size[a])
    h = abs(hash(tuple(round(v * 64) for v in (*lo, *hi))))
    row, start = h % 4 * 0.25, h // 4 % 16 / 16
    f = {"x": (0, 0, 2, 1), "X": (0, 1, 2, 1), "y": (1, 0, 0, 2), "Y": (1, 1, 0, 2), "z": (2, 0, 0, 1), "Z": (2, 1, 0, 1)}
    out = {"x": (-1, 0, 0), "X": (1, 0, 0), "y": (0, -1, 0), "Y": (0, 1, 0), "z": (0, 0, -1), "Z": (0, 0, 1)}
    m.use(material)
    m.colour = tint
    for s in sides:
        k, end, a, b = f[s]
        pts, uvs = [], []
        for i, j in ((0, 0), (1, 0), (1, 1), (0, 1)):
            p = [0, 0, 0]
            p[k] = (lo, hi)[end][k]
            p[a], p[b] = (lo, hi)[i][a], (lo, hi)[j][b]
            pts.append(tuple(p))
            if timber:
                al, ac = (b, a) if g == b else (a, b)
                uvs.append((start + (p[al] - lo[al]) / px, row + (p[ac] - lo[ac]) / px))
            else:
                uvs.append((p[a] / px, p[b] / px))
        m.face(pts, out[s], uvs)
    m.colour = None


class Side:
    """A wall seen from outside: (u, y, d) is u metres to the right along it, y up, d out from it. `side` as `tbox`'s,
    `plane` where the wall stands, `middle` where u is 0."""

    def __init__(self, m, side, plane, middle=0.0):
        self.m, self.side, self.plane, self.middle = m, side, plane, middle

    def at(self, u, y, d):
        s, q, c = self.side, self.plane, self.middle
        return {"z": (c - u, y, q - d), "Z": (c + u, y, q + d), "x": (q - d, y, c + u), "X": (q + d, y, c - u)}[s]

    def box(self, u0, u1, y0, y1, d0, d1, material, skip="b", grain=None, tint=None, plain=None):
        """A block on the wall; `skip` which of its sides are left out: b(ack), f(ront), l, r, t(op), u(nder)."""
        a, b = self.at(u0, y0, d0), self.at(u1, y1, d1)
        lo, hi = [min(p, q) for p, q in zip(a, b)], [max(p, q) for p, q in zip(a, b)]
        names = {"z": ("z", "Z", "X", "x"), "Z": ("Z", "z", "x", "X"), "x": ("x", "X", "z", "Z"), "X": ("X", "x", "Z", "z")}[self.side]
        ways = dict(zip("fblr", names), t="Y", u="y")
        sides = "".join(w for k, w in ways.items() if k not in skip)
        if grain:
            grain = "y" if grain == "y" else ("x" if self.side in "zZ" else "z")
        if plain:
            slab(self.m, lo, hi, plain, sides=sides, material=material)
        else:
            tbox(self.m, lo, hi, material, sides, grain, tint=tint)

    def picture(self, u0, u1, y0, y1, d, material, uv=(0, 0, 1, 1)):
        """A picture on the wall, the right way round: `uv` the part of it shown (left, bottom, right, top)."""
        a, b, c, e = uv
        pts = [self.at(u0, y0, d), self.at(u1, y0, d), self.at(u1, y1, d), self.at(u0, y1, d)]
        out = {"z": (0, 0, -1), "Z": (0, 0, 1), "x": (-1, 0, 0), "X": (1, 0, 0)}[self.side]
        self.m.face(pts, out, [(a, b), (c, b), (c, e), (a, e)], material=material)


def footed(ground=0.0, eaves=None, foot=0.74):
    """A building's shade: dark at the ground's edge and, on its walls, under its eaves."""
    def light(p, out):
        k = foot + (1 - foot) * clamp((p[1] - ground) / 0.9)
        if eaves and out[1] == 0 and eaves - 0.45 < p[1] <= eaves + 0.01:
            k *= 0.72
        if out[1] < 0:
            k *= 0.7
        return k
    return light


def walls(m, w, d, cuts, material, sides="xXzZ", px=BUILT):
    """Four walls round the origin, cut level at each of `cuts`, so the shade at their foot and head stays there."""
    for a, b in zip(cuts, cuts[1:]):
        tbox(m, (-w, a, -d), (w, b, d), material, sides, grain="x", px=px) if material not in GRAIN else \
            [tbox(m, (-w, a, -d), (w, b, d), material, s, grain="x" if s in "zZ" else "z", px=px) for s in sides]


BLOOMS = [(224, 52, 48), (250, 214, 52), (240, 140, 196), (248, 246, 236)]


def lamp_block(m, x, y, z, s=0.625, cap=True, sides="xXzZ"):
    """A block lantern `s` metres a side standing at (x, y, z), its lit sides (lamp.png), an iron plate over and under."""
    h = s / 2
    for q in sides:
        Side(m, q, {"x": x - h, "X": x + h, "z": z - h, "Z": z + h}[q], x if q in "zZ" else z).picture(-h, h, y, y + s, 0, "lamp")
    tbox(m, (x - h, y, z - h), (x + h, y + s, z + h), "iron", "yY")
    if cap:
        tbox(m, (x - h + 0.125, y + s, z - h + 0.125), (x + h - 0.125, y + s + 0.125, z + h - 0.125), "iron", "xXzZY")


GLASS, DOOR = (0, 0, 1, 1), (0, 0, 0.5, 1)


def block_wall(wall, half, y0, rows, flat=False):
    """A wall of blocks a metre square from its plan: `rows` from the top down, a character a block, the first at the
    wall's left (u = -half). `p` planks, `c` cobbles, `s` dressed stone, `l` an upright log, `b` a log lying along,
    `w` a pane of glass set back two pixels, ` ` nothing. Blocks alike side by side are one face."""
    kinds = {"p": ("planks", "u"), "c": ("cobbles", None), "s": ("ashlar", None), "l": ("wood", "y"), "b": ("wood", "u")}
    n = len(rows)
    if flat:                            # from a way off: the largest rectangles of each kind, its panes laid over them
        left = {(i, n - 1 - j): rows[j][i] for j in range(n) for i in range(len(rows[j]))}
        for (i, j), ch in sorted(left.items()):
            if ch == "w":
                left[i, j] = "s" if "s" in rows[n - 1 - j] else "p"
                wall.picture(i - half, i + 1 - half, y0 + j, y0 + j + 1, 0.05, "window", GLASS)
        while left:
            i, j = min(left)
            ch, w, h = left[i, j], 1, 1
            while left.get((i, j + h)) == ch:
                h += 1
            while all(left.get((i + w, j + q)) == ch for q in range(h)):
                w += 1
            for a in range(w):
                for q in range(h):
                    del left[i + a, j + q]
            if ch != " ":
                wall.box(i - half, i + w - half, y0 + j, y0 + j + h, -0.5, 0, kinds[ch][0], skip="blrtu", grain=kinds[ch][1])
        return
    for j, row in enumerate(rows):
        y, i = y0 + n - 1 - j, 0
        while i < len(row):
            ch, k = row[i], i + 1
            while ch not in "wl" and k < len(row) and row[k] == ch:
                k += 1
            u0, u1 = i - half, k - half
            i = k
            if ch == " ":
                continue
            if ch == "w":               # the pane, and the reveal round it: its sill lit, its head and sides dark
                wall.picture(u0, u1, y, y + 1, -0.125, "window", GLASS)
                for a, b, skip, t in ((y - 0.125, y, "bflru", 1.0), (y + 1, y + 1.125, "bflrt", 0.55)):
                    wall.box(u0, u1, a, b, -0.125, 0, "wood", skip=skip, grain="u", tint=(t, t, t))
                wall.box(u0 - 0.125, u0, y, y + 1, -0.125, 0, "wood", skip="bfltu", grain="y", tint=(0.7,) * 3)
                wall.box(u1, u1 + 0.125, y, y + 1, -0.125, 0, "wood", skip="bfrtu", grain="y", tint=(0.7,) * 3)
                continue
            material, grain = kinds[ch]
            proud = 0.0625 if ch in "lb" else 0
            wall.box(u0, u1, y, y + 1, -0.5, proud, material, skip="blrtu" if not proud else "b", grain=grain)


def stepped_roof(m, w, d, y, over=1, material="roof-planks", gable="planks", coarse=False):
    """A roof in steps, its ridge along x: a slab half a block thick at each half metre in, over the walls by `over`
    half blocks; the gables behind it filled in boards. Returns the ridge's height."""
    k, z, size = 0, d + over * 0.5, 1.0 if coarse else 0.5
    while z > 1e-6:
        y0, y1, z0 = y + k * size, y + (k + 1) * size, max(0.0, z - size)
        t = 1.0 if k % 2 else 0.94
        if z0 < 1e-6:                   # the ridge: one slab across both sides
            tbox(m, (-w - 0.5, y0, -z), (w + 0.5, y1, z), material, "xXzZY", grain="x", tint=(t, t, t))
        else:
            for s in (-1, 1):
                a, b = sorted((s * z0, s * z))
                tbox(m, (-w - 0.5, y0, a), (w + 0.5, y1, b), material, ("Z" if s > 0 else "z") + "xXY" + ("y" if k == 0 else ""),
                     grain="x", tint=(t, t, t))
            q = min(z0, d)
            tbox(m, (-w, y0, -q), (w, y1, q), gable, "xX", grain="z")
        k, z = k + 1, z - size
    return y + k * size


def cottage(name="cottage", w=3.5, d=3.0, plans=None):
    """A cottage of blocks: a course of cobbles, plank walls between corner posts of logs, panes of glass a block
    square, a log beam over each floor, a red roof in half-block steps, a cobbled chimney, a lantern by its door. Its
    walls run down below its origin, so it stands level on a slope."""
    front, back, end, storeys = plans
    m, far = Mesh(name, "a block cottage"), Mesh(name + ".far", "a block cottage (far)")
    top = len(front)
    for mesh, flat in ((m, False), (far, True)):
        mesh.light = footed(0.0, top)
        tbox(mesh, (-w, -1.6, -d), (w, 0, d), "cobbles", "xXzZ")
        for s, plane, half, rows in (("z", -d, w, front), ("Z", d, w, back), ("x", -w, d, end), ("X", w, d, end)):
            block_wall(Side(mesh, s, plane), half, 0, rows, flat)
        wall = Side(mesh, "z", -d)
        wall.picture(-0.5, 0.5, 0, 2, -0.125 if not flat else 0.05, "door", DOOR)
        if not flat:
            wall.box(-0.625, -0.5, 0, 2, -0.125, 0, "wood", skip="bfltu", grain="y", tint=(0.7,) * 3)
            wall.box(0.5, 0.625, 0, 2, -0.125, 0, "wood", skip="bfrtu", grain="y", tint=(0.7,) * 3)
            wall.box(-0.5, 0.5, 2, 2.125, -0.125, 0, "wood", skip="bflrt", grain="u", tint=(0.55,) * 3)
        # A step of stone, and a trough of flowers under each front window.
        wall.box(-1, 1, -0.6, 0 if flat else -0.02, 0, 1, "ashlar", skip="bu")
        if not flat:
            r = rng(len(name) + 60)
            for u in (-2.0, 2.0):
                wall.box(u - 0.5, u + 0.5, 0.625, 0.9375, 0, 0.375, "wood", grain="u", skip="b")
                for q in range(4):
                    c = u - 0.375 + q * 0.25
                    wall.box(c - 0.0625, c + 0.0625, 0.9375, 0.9375 + r.choice((2, 3, 4)) / 16, 0.125, 0.25, "plant", plain=BLOOMS[(q + int(u)) % 4], skip="u")
            x, _, z = wall.at(1.0, 0, 0.25)
            lamp_block(m, x, 1.9, z, 0.375, cap=False)
            wall.box(0.9375, 1.0625, 2.275, 2.4, 0, 0.3, "iron", skip="b")
        mesh.light = None
        ridge = stepped_roof(mesh, w, d, top, coarse=flat)
        cx, cz = w - 1.5, 1.0
        mesh.light = footed(top + 1.5, None, 0.75)
        tbox(mesh, (cx - 0.5, top + 1, cz - 0.5), (cx + 0.5, ridge + 0.5, cz + 0.5), "cobbles", "xXzZY")
        if not flat:
            tbox(mesh, (cx - 0.25, ridge + 0.5, cz - 0.25), (cx + 0.25, ridge + 0.75, cz + 0.25), "iron", "xXzZY")
        mesh.light = None
    return [m, far]


COTTAGE = (["lbbbbbl", "lpppppl", "lwp pwl", "ccc ccc"], ["lbbbbbl", "lpppppl", "lpwpwpl", "ccccccc"], ["lbbbbl", "lppppl", "lpwwpl", "cccccc"], 1)
TALL = (["lbbbbbl", "lpppppl", "lwpwpwl", "lbbbbbl", "lpppppl", "lwp pwl", "ccc ccc"],
        ["lbbbbbl", "lpppppl", "lpwpwpl", "lbbbbbl", "lpppppl", "lpwpwpl", "ccccccc"],
        ["lbbbbl", "lppppl", "lpwwpl", "lbbbbl", "lppppl", "lppppl", "cccccc"], 2)


def lantern():
    """A lantern on a post, 3.4 m tall: a cobbled block, a log post, a block of light in its iron frame."""
    m, far = Mesh("lantern", "a lantern post"), Mesh("lantern.far", "a lantern post (far)")
    for mesh in (m, far):
        mesh.light = footed(0.0, None, 0.7)
        tbox(mesh, (-0.375, -0.4, -0.375), (0.375, 0.4375, 0.375), "cobbles", "xXzZY")
        tbox(mesh, (-0.125, 0.4375, -0.125), (0.125, 2.5, 0.125), "wood", "xXzZ", grain="y")
        mesh.light = None
        lamp_block(mesh, 0, 2.5, 0, 0.75, cap=mesh is m)
    tbox(m, (-0.4375, 3.25, -0.4375), (0.4375, 3.3125, 0.4375), "iron", "xXzZYy")
    return [m, far]


def fence(name="fence", foot=-1.8):
    """A run of fence, 4 m (props.json's `bend`; its posts go deep, to the turf where the blocks beside the road step
    down): a square post every 2 m and two rails, on to the next run's post."""
    m, far = Mesh(name, "a block fence, 4 m a length"), Mesh(name + ".far", "a block fence (far)")
    for mesh in (m, far):
        for z in (0, 2):
            mesh.light = footed(0.0, None, 0.7)
            tbox(mesh, (-0.125, foot, z - 0.125), (0.125, 1.25, z + 0.125), "fence", "xXzZY" if mesh is m else "xXY", grain="y")
            mesh.light = None
            if mesh is m:
                for y in (0.375, 0.8125):
                    tbox(m, (-0.0625, y, z + 0.125), (0.0625, y + 0.1875, z + 1.875), "fence", "xXyY", grain="z")
        if mesh is far:
            for y in (0.375, 0.8125):
                tbox(far, (-0.0625, y, 0.125), (0.0625, y + 0.1875, 3.875), "fence", "xXY", grain="z")
    return [m, far]


def pennant(mesh, x, y, cols, rows=4):
    """A flag flying from (x, y): cream blocks on the material's blue, freer the further from its pole."""
    mesh.part("flag", pivot=(x, y, 0))
    for i in range(cols):
        for j in range(rows):
            if cols > 2 and i == cols - 1 and j in (1, 2):
                continue
            u0, u1, v0, v1 = i / cols, (i + 1) / cols, j / rows, (j + 1) / rows
            mesh.use("flutter-cream" if cols > 2 and (i in (3, 4) and j in (1, 2) or i == 0) else "flutter-flag")
            mesh.face([(2 * u0, -1.0 * v0, 0), (2 * u1, -1.0 * v0, 0), (2 * u1, -1.0 * v1, 0), (2 * u0, -1.0 * v1, 0)], (0, 0, -1),
                      [(u0, v0, 0.98 * u0), (u1, v0, 0.98 * u1), (u1, v1, 0.98 * u1), (u0, v1, 0.98 * u0)])


def tower():
    """A watchtower of dressed stone, 13 m, on a foot of cobbles: panes of glass a block square, a top a block wider
    with merlons a block square, a lantern on each front corner, a pennant on its pole."""
    m, far = Mesh("tower", "a block watchtower"), Mesh("tower.far", "a block watchtower (far)")
    shaft = ["sssssss"] * 3 + ["ssswsss"] + ["sssssss"] * 2 + ["ssswsss"] + ["sssssss"] + ["ccccccc"]
    front = ["sssssss"] * 3 + ["sswswss"] + ["sssssss"] * 3 + ["sss sss"] + ["ccc ccc"]
    for mesh, flat in ((m, False), (far, True)):
        mesh.light = footed(0.0, 9.0, 0.72)
        tbox(mesh, (-3.5, -2, -3.5), (3.5, 0, 3.5), "cobbles", "xXzZ")
        for s in "zZxX":
            block_wall(Side(mesh, s, {"z": -3.5, "Z": 3.5, "x": -3.5, "X": 3.5}[s]), 3.5, 0, front if s == "z" else shaft, flat)
        wall = Side(mesh, "z", -3.5)
        wall.picture(-0.5, 0.5, 0, 2, 0.05 if flat else -0.25, "door", DOOR)
        if not flat:
            wall.box(-0.75, -0.5, 0, 2, -0.25, 0, "ashlar", skip="bfltu", tint=(0.7,) * 3)
            wall.box(0.5, 0.75, 0, 2, -0.25, 0, "ashlar", skip="bfrtu", tint=(0.7,) * 3)
            wall.box(-0.5, 0.5, 2, 2.25, -0.25, 0, "ashlar", skip="bflrt", tint=(0.55,) * 3)
        wall.box(-1, 1, -0.8, 0, 0, 1, "ashlar", skip="bu")
        mesh.light = footed(8.8, None, 0.8)
        tbox(mesh, (-4.5, 9, -4.5), (4.5, 11, 4.5), "ashlar", "xXzZy")
        tbox(mesh, (-4.5, 11, -4.5), (4.5, 11, 4.5), "planks", "Y", grain="x")
        for x in range(-4, 5, 2):
            for z in range(-4, 5, 2):
                if max(abs(x), abs(z)) == 4 and (not flat or max(abs(x), abs(z)) == 4 and (x in (-4, 0, 4) and z in (-4, 0, 4))):
                    tbox(mesh, (x - 0.5, 11, z - 0.5), (x + 0.5, 12, z + 0.5), "ashlar", "xXzZY")
        mesh.light = None
        for x in (-4, 4) if not flat else ():
            lamp_block(mesh, x, 12, -4, 0.75)
        tbox(mesh, (-0.125, 11, -0.125), (0.125, 16, 0.125), "wood", "xXzZ" if not flat else "xz", grain="y")
        pennant(mesh, 0.125, 15.9, 8 if not flat else 2, 4 if not flat else 1)
    return [m, far]


def windmill():
    """A windmill of blocks: a foot of cobbles, a plank tower stepping in half a block to a cap of red steps, panes of
    glass, a ring of slabs round it, and four sails of squares of cloth on their spars that turn (the `sails` part,
    about its pivot on the front, -z)."""
    m, far = Mesh("windmill", "a block windmill"), Mesh("windmill.far", "a block windmill (far)")
    for mesh, flat in ((m, False), (far, True)):
        mesh.light = footed(0.0, None, 0.72)
        tbox(mesh, (-2.5, -1.5, -2.5), (2.5, 0, 2.5), "cobbles", "xXzZ")
        for s in "zZxX":
            block_wall(Side(mesh, s, -2.5 if s.islower() else 2.5), 2.5, 0, ["ccccc", "cc cc", "cc cc"] if s == "z" else ["ccccc"] * 3, flat)
            block_wall(Side(mesh, s, -2.0 if s.islower() else 2.0), 2, 3, ["pppp", "pppp", "pwwp", "pppp", "bbbb"] if s in "xX" else ["pppp"] * 4 + ["bbbb"], flat)
        wall = Side(mesh, "z", -2.5)
        wall.picture(-0.5, 0.5, 0, 2, 0.05 if flat else -0.125, "door", DOOR)
        wall.box(-1, 1, -0.6, -0.02, 0, 1, "ashlar", skip="bu")
        mesh.light = footed(2.5, None, 0.8)
        tbox(mesh, (-3, 3, -3), (3, 3.25, 3), "planks", grain="x")
        mesh.light = None
        for k, (w, y) in enumerate(((2.5, 8), (2.0, 8.5), (1.5, 9), (1.0, 9.5), (0.5, 10)) if not flat else ((2.5, 8), (1.75, 9), (0.75, 10))):
            tbox(mesh, (-w, y, -w), (w, y + (0.5 if not flat else 1), w), "roof-planks", "xXzZY" + ("y" if k == 0 else ""), grain="x")
        if not flat:
            for x in (-3, 0, 3):        # posts round the ring
                for z in (-3, 0, 3):
                    if x or z:
                        a, c = max(-2.875, min(2.875, x)), max(-2.875, min(2.875, z))
                        tbox(mesh, (a - 0.125, 3.25, c - 0.125), (a + 0.125, 4.125, c + 0.125), "wood", "xXzZY", grain="y")
            for s in "zZxX":
                Side(mesh, s, -2.9375 if s.islower() else 2.9375).box(-2.75, 2.75, 3.75, 3.9375, -0.0625, 0.0625, "wood", skip="lr", grain="u")
        tbox(mesh, (-0.5, 6.5, -3.25), (0.5, 7.5, -2), "wood", "xXyYz", grain="z")
        # The sails, each a quarter turn on from the last, drawn about their pivot.
        mesh.part("sails", pivot=(0, 7.0, -3.5))
        for k in range(4):
            def put(x0, y0, x1, y1, z0, z1, material, sides, tint=None):
                q = [[(x, y), (-y, x), (-x, -y), (y, -x)][k] for x, y in ((x0, y0), (x1, y1))]
                lo = (min(q[0][0], q[1][0]), min(q[0][1], q[1][1]), z0)
                hi = (max(q[0][0], q[1][0]), max(q[0][1], q[1][1]), z1)
                tbox(mesh, lo, hi, material, sides, tint=tint)
            put(-0.125, 0, 0.125, 6, -0.25, 0.0, "wood", "xXyYzZ")
            if flat:
                put(0.125, 1.5, 1.375, 6, -0.125, -0.125, "sail", "z")
                continue
            for j in range(4):          # squares of cloth, every other one a shade darker, a bar over each
                y, g = 1.5 + j * 1.125, 1.0 if j % 2 else 0.88
                put(0.125, y, 1.375, y + 1.0, -0.125, -0.125, "sail", "z", tint=(g, g, g))
                put(0.125, y + 1.0, 1.5, y + 1.125, -0.1875, -0.0625, "wood", "xXyYzZ")
        tbox(mesh, (-0.375, -0.375, -0.375), (0.375, 0.375, 0.0), "iron", "xXyYz")
    return [m, far]


def well():
    """A well: a ring of cobbles three blocks square round still water, a log post either side, a stepped roof of slabs
    over it and a bucket on its rope."""
    m, far = Mesh("well", "a block well"), Mesh("well.far", "a block well (far)")
    for mesh, flat in ((m, False), (far, True)):
        mesh.light = footed(0.0, None, 0.72)
        tbox(mesh, (-1.5, -0.5, -1.5), (1.5, 1.0, 1.5), "cobbles", "xXzZ")
        for lo, hi in (((-1.5, -1.5), (1.5, -0.5)), ((-1.5, 0.5), (1.5, 1.5)), ((-1.5, -0.5), (-0.5, 0.5)), ((0.5, -0.5), (1.5, 0.5))):
            tbox(mesh, (lo[0], 1.0, lo[1]), (hi[0], 1.0, hi[1]), "cobbles", "Y")
        mesh.light = None
        if not flat:
            for s in "xXzZ":
                Side(mesh, s, {"x": 0.5, "X": -0.5, "z": 0.5, "Z": -0.5}[s]).box(-0.5, 0.5, 0.5, 1.0, -0.1, 0, "cobbles", skip="blrtu", tint=(0.55,) * 3)
        mesh.use("water")
        mesh.face([(-0.5, 0.75, -0.5), (-0.5, 0.75, 0.5), (0.5, 0.75, 0.5), (0.5, 0.75, -0.5)], (0, 1, 0), [(0, 0), (0, 1), (1, 1), (1, 0)])
        for s in (-1, 1):
            tbox(mesh, (s - 0.125, 1.0, -0.125), (s + 0.125, 3.0, 0.125), "wood", "xXzZ", grain="y")
        for k, z in enumerate((1.5, 1.0, 0.5) if not flat else (1.5, 0.75)):
            tbox(mesh, (-1.75, 3 + 0.5 * k, -z), (1.75, 3.5 + 0.5 * k, z), "roof-planks", "xXzZY" + ("y" if k == 0 else ""), grain="x")
    tbox(m, (-0.875, 2.375, -0.125), (0.875, 2.625, 0.125), "wood", "yYzZ", grain="x")
    tbox(m, (-0.03125, 1.75, -0.03125), (0.03125, 2.375, 0.03125), "sail", "xXzZ", tint=(0.72, 0.6, 0.42))
    tbox(m, (-0.1875, 1.375, -0.1875), (0.1875, 1.75, 0.1875), "planks", "xXzZyY", grain="y")
    return [m, far]


def jetty():
    """A timber jetty out over the water, 18 m long and 3 wide: a deck of slabs on square log piles, a rail down one
    side, block lanterns at its end, a crate; its land end at the origin, running out to the front (-z)."""
    m, far = Mesh("jetty", "a block jetty"), Mesh("jetty.far", "a block jetty (far)")
    for mesh, flat in ((m, False), (far, True)):
        mesh.light = lambda p, out: (0.6 if out[1] < 0 else 1.0) * (0.62 + 0.38 * clamp((p[1] + 0.8) / 1.2))
        for k in range(9 if not flat else 1):
            z1, z0, t = -2.0 * k, -2.0 * (k + 1) if not flat else -18, 0.94 if k % 2 else 1.0
            tbox(mesh, (-1.5, 0.54, z0), (1.5, 0.79, z1), "planks", "xXY" + ("z" if k == 8 or flat else "") + ("Z" if k == 0 else "") + "y",
                 grain="x", tint=(t, t, t))
        for z in (-17.5, -11.5, -5.5, -0.5) if not flat else (-17.5, -11.5, -5.5):
            for s in (-1, 1):
                tall = 1.79 if s < 0 or z == -17.5 else 0.54
                tbox(mesh, (s * 1.25 - 0.25, -4, z - 0.25), (s * 1.25 + 0.25, tall, z + 0.25), "wood", "xXzZY", grain="y")
        if not flat:
            for y in (1.04, 1.48):
                tbox(mesh, (-1.3125, y, -17.25), (-1.1875, y + 0.1875, -0.75), "wood", "xXyY", grain="z")
            tbox(mesh, (-0.75, 0.79, -16.5), (0.25, 1.79, -15.5), "planks", "xXzZY", grain="x")
        mesh.light = None
        for s in (-1, 1):
            lamp_block(mesh, s * 1.25, 1.79, -17.5, 0.625, cap=not flat)
    return [m, far]


def start_arch():
    """The start's arch: a pier of stone blocks either side of the road (13 m apart inside) on cobbles, log beams across,
    a red stepped roof along them, block lanterns, and the banner hung under it: BLOCK LANDS, read from either side.
    Placed across the road (`at` the line, turned to face the riders)."""
    m, far = Mesh("arch", "the start's arch"), Mesh("arch.far", "the start's arch (far)")
    for mesh, flat in ((m, False), (far, True)):
        mesh.light = footed(0.0, 8.0, 0.72)
        for s in (-1, 1):
            def put(a, b, y0, y1, d, material, sides="xXzZ", **k):
                x0, x1 = sorted((s * a, s * b))
                tbox(mesh, (x0, y0, -d), (x1, y1, d), material, sides, **k)
            put(6.5, 9.5, -1.0, 0, 1.5, "cobbles")
            put(6.5, 9.5, 0, 1.0, 1.5, "cobbles", "xXzZY")
            put(7, 9, 1.0, 2.0, 1, "ashlar")
            put(7, 9, 2.0, 8.0, 1, "ashlar")
            if not flat:
                put(6.75, 9.25, 4.0, 4.5, 1.25, "ashlar", "xXzZyY")
                put(6, 7, 7.5, 8.0, 0.5, "wood", "xyzZ", grain="x")
                for z in (-1, 1):
                    lamp_block(mesh, s * 8, 5.25, z * 1.375, 0.75)
                    tbox(mesh, (s * 8 - 0.0625, 6.125, min(z, z * 1.375)), (s * 8 + 0.0625, 6.25, max(z, z * 1.375)), "iron")
        mesh.light = footed(8.0, None, 0.8)
        tbox(mesh, (-9.5, 8, -1), (9.5, 9, 1), "wood", "xXyzZ", grain="x")
        for k, z in enumerate((1.5, 1.0, 0.5) if not flat else (1.5, 0.75)):
            tbox(mesh, (-10, 9 + 0.5 * k, -z), (10, 9.5 + 0.5 * k, z), "roof-planks", "xXzZY" + ("y" if k == 0 else ""), grain="x")
        mesh.light = None
        for s, q in (("z", -0.0625), ("Z", 0.0625)):
            # banner.png's two words side by side, 16 of its pixels a metre as everything else.
            hung = Side(mesh, s, q)
            hung.picture(-4, 0, 5.5, 7.5, 0, "banner", (0, 0.5, 1, 1))
            hung.picture(0, 4, 5.5, 7.5, 0, "banner", (0, 0, 1, 0.5))
        for y in (5.375, 7.5):
            tbox(mesh, (-4.125, y, -0.125), (4.125, y + 0.125, 0.125), "wood", grain="x")
        for x in (-3.5, 3.5):
            tbox(mesh, (x - 0.0625, 7.625, -0.0625), (x + 0.0625, 8, 0.0625), "iron", "xXzZ")
    return [m, far]


# MARK: Clouds, sand and what's under the road

def cloud(name, seed, w, d, about="a slab cloud"):
    """A cloud for the sky (life.json): a flat slab of white in squares of 6 m, a second slab on part of it, its edges
    stepping in and out, cool underneath."""
    cell, high = 6.0, 5.0
    nx, nz = round(w / cell), round(d / cell)
    lumps = noise3(seed, 3.1)
    cells = set()
    for i in range(nx):
        for k in range(nz):
            x, z = (i + 0.5) / nx * 2 - 1, (k + 0.5) / nz * 2 - 1
            v = 1 - max(abs(x), abs(z)) ** 2 + (lumps((i, 0, k)) - 0.5) * 1.1
            if v > 0.12:
                cells.add((i, 0, k))
            if v > 0.86:
                cells.add((i, 1, k))
    b = Blocks([w * (i / nx - 0.5) for i in range(nx + 1)], [0, high, high * 1.8], [d * (k / nz - 0.5) for k in range(nz + 1)])
    b.cells = {c: (255, 255, 255) for c in cells}
    m, far = Mesh(name, about), Mesh(name + ".far", about + " (far)")
    m.use("cloud")
    tone = {"x": (232, 240, 252), "X": (236, 243, 253), "z": (240, 246, 254), "Z": (228, 237, 251)}
    # Tops and undersides in rows, sides in runs: as few faces as the shape allows.
    for j in (0, 1):
        for side, col in (("Y", (255, 255, 255)), ("y", (206, 220, 242))):
            up = 1 if side == "Y" else -1
            for k in range(nz):
                i = 0
                while i < nx:
                    if (i, j, k) not in cells or (i, j + up, k) in cells:
                        i += 1
                        continue
                    e = i
                    while (e, j, k) in cells and (e, j + up, k) not in cells:
                        e += 1
                    slab(m, (b.lines[0][i], b.lines[1][j], b.lines[2][k]), (b.lines[0][e], b.lines[1][j + 1], b.lines[2][k + 1]), times(col, 1 / LIT[side]), sides=side)
                    i = e
        for side, (di, dk) in (("x", (-1, 0)), ("X", (1, 0)), ("z", (0, -1)), ("Z", (0, 1))):
            for (i, jj, k) in sorted(cells):
                if jj == j and (i + di, j, k + dk) not in cells:
                    slab(m, (b.lines[0][i], b.lines[1][j], b.lines[2][k]), (b.lines[0][i + 1], b.lines[1][j + 1], b.lines[2][k + 1]),
                         times(tone[side], 1 / LIT[side]), sides=side)
    far.use("cloud")
    for fx, fz, y0, y1 in ((0.46, 0.36, 0, high), (0.34, 0.46, 0, high), (0.28, 0.24, high, high * 1.8)):
        slab(far, (-w * fx, y0, -d * fz), (w * fx, y1, d * fz), (250, 252, 255), sides="xXzZY" + ("y" if not y0 else ""), foot=0.94)
    return [m, far]


def stud():
    """A road stud under the road's surface, where nothing shows: what it's for is its `clear` (props.json), which keeps
    Bikar's own roadside dressing (its fences, posts, cottages and signs) off this map's roads, so only the map's own
    things stand along them. 2 triangles."""
    m = Mesh("road-stud", "a stud under the road (its clearing keeps Bikar's roadside off)")
    m.use("iron")
    m.face([(-0.1, -0.6, -0.1), (-0.1, -0.6, 0.1), (0.1, -0.6, 0.1), (0.1, -0.6, -0.1)], (0, 1, 0), [(0, 0), (0, 1), (1, 1), (1, 0)])
    return [m]


def sand_cap():
    """Sand over one 4 m block of the ground (laid on the blocks at a lake's edge, at each block's middle): a thin slab
    of sand, its top and its four sides, so a shore of them steps down to the water in sand."""
    m, r = Mesh("sand-cap", "sand over a block"), rng(246)
    # Half-metre squares in three tones (dry and pale, plain, damp and dark), each at one of four heights: level in the
    # middle but for scoops, its edge broken down in steps; and tongues of sand over the block's sides, as turf's lip is.
    tones = [(1.0, 1.0, 1.0), (0.9, 0.87, 0.8), (0.76, 0.7, 0.6)]
    n, size = 8, 0.505
    high, tone = {}, {}
    for i in range(n):
        for k in range(n):
            rim = min(i, k, n - 1 - i, n - 1 - k)
            high[i, k] = r.choice([0.06, 0.06, 0.13, 0.13, 0.2]) if rim == 0 else r.choice([0.13, 0.2, 0.2, 0.2]) if rim == 1 else 0.2
            tone[i, k] = 2 if high[i, k] < 0.1 else 1 if high[i, k] < 0.15 else 0
    for i, k in ((2, 3), (3, 3), (3, 4), (5, 5), (5, 2)):
        high[i, k], tone[i, k] = 0.13, 1
    for i, k in ((3, 2), (4, 5), (6, 4), (2, 6)):
        tone[i, k] = 1
    for i, k in ((4, 2), (2, 5), (5, 4)):            # low ridges the wind has left
        high[i, k] = 0.27
    for (i, k), y in high.items():
        x0, z0 = -2.02 + i * size, -2.02 + k * size
        t = tuple(v * r.uniform(0.97, 1.0) for v in tones[tone[i, k]])
        slab_face(m, (x0, -0.02, z0), (x0 + size, y, z0 + size), "Y", "sand", t)
        for side, di, dk in (("x", -1, 0), ("X", 1, 0), ("z", 0, -1), ("Z", 0, 1)):
            low = high.get((i + di, k + dk), -0.02)
            if low < y:
                slab_face(m, (x0, low, z0), (x0 + size, y, z0 + size), side, "sand", times(t, {"x": 0.8, "X": 0.82, "z": 0.86, "Z": 0.76}[side]))
    for side in "xXzZ":
        for k in range(n):
            drop = r.choice([0, 0.12, 0.25, 0.25, 0.5])
            if drop:
                u0 = -2.02 + k * size
                w0, w1 = (-2.07, -2.0) if side in "xz" else (2.0, 2.07)
                lo, hi = ((w0, -drop, u0), (w1, 0.0, u0 + size)) if side in "xX" else ((u0, -drop, w0), (u0 + size, 0.0, w1))
                t = tones[1 if drop < 0.4 else 2]
                for s in {"x": "xzZY", "X": "XzZY", "z": "zxXY", "Z": "ZxXY"}[side]:
                    slab_face(m, lo, hi, s, "sand", times(t, 0.95 if s == "Y" else 0.82))
    for x, z, w, h, col in ((-1.1, 0.75, 0.125, 0.09, 0.72), (0.9, -0.95, 0.1, 0.07, 0.8), (0.3, 1.1, 0.07, 0.05, 0.66)):
        for side in "xXzZY":
            slab_face(m, (x - w, 0.13, z - w), (x + w, 0.2 + h, z + w), side, "sand", (col * (1.0 if side == "Y" else 0.8),) * 3)
    far = Mesh("sand-cap.far", "sand over a block (far)")
    far.box((-2.02, -0.02, -2.02), (2.02, 0.2, 2.02), "sand", scale=4.0, sides="Y")
    return [m, far]


# MARK: Crags of stone

def stone_blocks(m, b, seed, turf=True, deep=0.17, lip=1.0, clear=0.0):
    """Draws a shape of blocks in the ground's own rock, turf on every top and a lip of it (and the earth under it) over
    each top's sides; the rock's creases dark, its faces a shade apart from the next, all at the ground's pixel size."""
    lumps, r = noise3(seed, 6.0), rng(seed)
    out = {s: DIR[s] for s in DIR}
    # Its beds: each course of blocks a stone of its own, warm or cool, pale or dark, dipping a little across the crag.
    beds = [r.choice([(1.1, 1.05, 0.97), (0.98, 0.98, 1.0), (0.84, 0.86, 0.92), (1.04, 0.98, 0.9), (0.92, 0.95, 1.0), (1.16, 1.12, 1.05)])
            for _ in range(len(b.lines[1]) + 8)]
    laid = {}

    def bed(c):
        return beds[c[1] + (1 if lumps((c[0] * 1.7, 40, c[2] * 1.7)) > 0.55 else 0)]

    def moved(c):
        """Where the rock's picture starts on this block (whole pixels), so no two neighbours show the same patch."""
        if c not in laid:
            q = random.Random(seed * 1000003 + c[0] * 7919 + c[1] * 104729 + c[2] * 1299709)
            laid[c] = (q.randrange(32) / 32, q.randrange(32) / 32)
        return laid[c]
    for c, s in b.showing():
        pts, dark = b.quad(c, s)
        o = out[s]
        top = (c[0], c[1] + 1, c[2]) not in b.cells and turf
        k = 0.76 + 0.34 * lumps(b.middle(c)) + r.uniform(-0.05, 0.05)
        lit = [k * (0.7 if s == "y" else 1.0) * (1 - deep * d) for d in dark]
        if s == "Y" and turf:
            m.face(pts, o, [(p[0] / GROUND, p[2] / GROUND) for p in pts], "turf", [((1 - deep * d),) * 3 for d in dark])
            continue
        if s in "yY":
            m.face(pts, o, [(p[0] / GROUND, p[2] / GROUND) for p in pts], "rock", [tuple(min(1, q) for q in times(bed(c), v)) for v in lit])
            continue
        a = 2 if s in "xX" else 0
        du, dv = moved(c)
        y1 = max(p[1] for p in pts)
        cut = y1 - lip if top else y1
        lower = [(p[0], min(p[1], cut), p[2]) for p in pts]
        m.face(lower, o, [(p[a] / GROUND + du, p[1] / GROUND + dv) for p in lower], "rock", [tuple(min(1, q) for q in times(bed(c), v)) for v in lit])
        # Here and there a block's face has a lump standing out of it, or a stain of moss under its turf.
        wide = max(p[a] for p in pts) - min(p[a] for p in pts)
        if not top and lit[0] and r.random() < 0.16 and abs(b.middle(c)[0]) >= clear:
            u0, v0 = min(p[a] for p in pts) + r.choice([0.125, 0.25, 0.5]) * wide, min(p[1] for p in pts) + r.choice([0, 0.5])
            u1, v1 = u0 + 0.5 * wide, v0 + r.choice([0.75, 1.0, 1.25])
            face = pts[0][2 if a == 0 else 0]
            out_ = (o[2] if a == 0 else o[0]) * 0.25
            lo_, hi_ = sorted((face, face + out_))
            lo = (u0, v0, lo_) if a == 0 else (lo_, v0, u0)
            hi = (u1, v1, hi_) if a == 0 else (hi_, v1, u1)
            back = {(0, 1): "z", (0, -1): "Z", (2, 1): "x", (2, -1): "X"}[(a, 1 if out_ > 0 else -1)]
            for side in "xXyYzZ".replace(back, ""):
                k2 = lit[0] * {"Y": 1.12, "y": 0.6}.get(side, 1.03)
                slab_face(m, lo, hi, side, "rock", tuple(min(1, q) for q in times(bed(c), k2)), (du, dv))
        if top:
            upper = [(p[0], max(p[1], cut), p[2]) for p in pts]
            m.face(upper, o, [(p[a] / GROUND, 1 - (y1 - p[1]) / GROUND) for p in upper], "earth",
                   [((0.94 if s in "xX" else 1.0) * (1 - deep * 0.6 * d),) * 3 for d in dark])


DIR = {"x": (-1, 0, 0), "X": (1, 0, 0), "y": (0, -1, 0), "Y": (0, 1, 0), "z": (0, 0, -1), "Z": (0, 0, 1)}


def slab_face(m, lo, hi, side, material, colour, at=(0, 0)):
    """One side of a box in the ground's pixels, in one shade."""
    k = "xyz".index(side.lower())
    u, v = [q for q in range(3) if q != k] if k != 0 else (2, 1)
    pts = []
    for a, b in ((lo[u], lo[v]), (hi[u], lo[v]), (hi[u], hi[v]), (lo[u], hi[v])):
        p = [0, 0, 0]
        p[k], p[u], p[v] = (hi if side.isupper() else lo)[k], a, b
        pts.append(tuple(p))
    m.face(pts, DIR[side], [(p[u] / GROUND + at[0], p[v] / GROUND + at[1]) for p in pts], material, [colour] * 4)


def steps(a, b, size):
    n = max(1, round((b - a) / size))
    return [a + (b - a) * i / n for i in range(n + 1)]


def little_oak(m, far, x, y, z, seed, big=1.0):
    """A small oak rooted in a crag's turf, and its far version's."""
    stem_top, at = 2, (x - 0.5, y, z - 0.5)
    b = cubes(layer(2, [" ## ", "####", "####", " #  "], -1, -1) | layer(3, [" ##", "###", "## "], -1, -1) | layer(4, ["#"], 0, 0), at=at)
    crown(b, OAK, seed, y + 2, y + 5)
    b.draw(m, "leaf", deep=0.17)
    col = b.mean()
    for mesh in (m, far):
        slab(mesh, (at[0], y - 0.4, at[2]), (at[0] + 1, y + stem_top, at[2] + 1), BARK, sides="xXzZ", foot=0.75, material="bark" if mesh is m else "plant")
    slab(far, (at[0] - 1, y + 2, at[2] - 1), (at[0] + 2.6, y + 4, at[2] + 2.4), col, sides="xXzZYy", material="plant")


def clump(m, x, y, z, seed):
    """Something growing on a ledge: a leaf cube or two, or a few blades of grass."""
    r = rng(seed)
    if r.random() < 0.55:
        b = cubes({(0, 0, 0), (r.choice((-1, 1)), 0, 0)}, at=(x - 0.5, y, z - 0.5))
        crown(b, OAK, seed, y, y + 1)
        b.draw(m, "leaf", skip="y", deep=0.17)
    else:
        m.use("plant")
        for q in range(6):
            blade(m, x + r.randrange(-9, 10) * PIXEL, z + r.randrange(-9, 10) * PIXEL, y, y + r.randrange(6, 14) * PIXEL, GRASS[q % 4], across=q % 2)


def crag(name, seed, tiers, about):
    """A crag of the ground's own rock standing out of it: tiers in blocks of 2 m, their corners broken off and their
    faces stepping in and out, ledges part way up, turf on every top with a lip of it over the edge, scrub on the ledges
    and a little oak at the top."""
    r = rng(seed)
    x0, z0 = min(t[0] for t in tiers), min(t[1] for t in tiers)
    x1, z1 = max(t[2] for t in tiers), max(t[3] for t in tiers)
    y0, y1 = tiers[0][4], tiers[-1][5]
    size = 2.0 if x1 - x0 > 9 else 1.34
    b = Blocks(steps(x0, x1, size), steps(y0, y1, 2.0), steps(z0, z1, size))
    n = [len(l) - 1 for l in b.lines]
    wear = noise3(seed + 3, 3.4)
    heights = {}
    cx, cz = (tiers[-1][0] + tiers[-1][2]) / 2, (tiers[-1][1] + tiers[-1][3]) / 2
    for i in range(n[0]):
        for k in range(n[2]):
            x, _, z = b.middle((i, 0, k))
            top, rim = None, 9.0
            for t in tiers:
                if t[0] < x < t[2] and t[1] < z < t[3]:
                    top = t[5]
                    rim = min(x - t[0], t[2] - x, z - t[1], t[3] - z)
                    corner = min(x - t[0], t[2] - x) < size and min(z - t[1], t[3] - z) < size
            if top is None:
                continue
            v = wear((x, top, z))
            if rim < size:
                # Its rim: a corner down a good way, the rest a step or two here and there.
                top -= (2 * round(1 + 5 * v)) if corner else 2 * max(0, round(9 * (v - 0.4)))
            heights[(i, k)] = top
    for (i, k), top in heights.items():
        for j in range(n[1]):
            if (b.lines[1][j] + b.lines[1][j + 1]) / 2 < top:
                b.cells[(i, j, k)] = STONE[0]
    m, far = Mesh(name, about), Mesh(name + ".far", about + " (far)")
    stone_blocks(m, b, seed)
    spots = [c for c in sorted(heights) if b.lines[1][0] + 4 < heights[c] < y1 - 1]
    for q in range(min(len(spots), 9 if len(spots) > 30 else 5)):
        i, k = spots[(q * 37 + seed) % len(spots)]
        j = max(j for (a, j, c) in b.cells if (a, c) == (i, k))
        x, _, z = b.middle((i, 0, k))
        clump(m, x, b.lines[1][j + 1], z, seed * 10 + q)
    # (Its tree on the block nearest the top's middle.)
    i, k = min(heights, key=lambda c: math.dist(b.middle((c[0], 0, c[1]))[::2], (cx, cz)))
    peak = b.lines[1][1 + max(j for (a, j, c) in b.cells if (a, c) == (i, k))]
    little_oak(m, far, cx, peak - 0.05, cz, seed + 7)
    for q, (a, c, e, g, h0, h1) in enumerate(tiers):
        tbox(far, (a, h0 - 0.0, c), (e, h1 - 1, g), "rock", "xXzZ", px=GROUND)
        for s in "xXzZ":
            w = Side(far, s, {"x": a, "X": e, "z": c, "Z": g}[s], (c + g) / 2 if s in "xX" else (a + e) / 2)
            half = (g - c) / 2 if s in "xX" else (e - a) / 2
            w.picture(-half, half, h1 - 1, h1, 0, "earth", (0, 0.75, half / 2, 1))
        tbox(far, (a, h1, c), (e, h1, g), "turf", "Y", px=GROUND)
    return [m, far]


def rock_arch():
    """A natural arch of rock over the road: legs either side (from 8 m out from the road's middle), its opening stepping
    in to a crown 13 m over the road, turf along its back with a lip down its sides, scrub on its shoulders and a small
    oak on top. Placed across the road (`at`, turned to it)."""
    seed = 331
    xs = [-15.0, -13.25, -11.5, -9.75, -8.0, -6, -4, -2, 0, 2, 4, 6, 8.0, 9.75, 11.5, 13.25, 15.0]
    b = Blocks(xs, [-2, 0, 2, 4, 6, 8, 10, 11.6, 13.2, 14.6, 16, 18, 20, 21.5, 23], [-4, -2.6, -1, 1, 2.6, 4])
    wear = noise3(seed, 3.6)
    n = [len(l) - 1 for l in b.lines]
    for i in range(n[0]):
        for j in range(n[1]):
            for k in range(n[2]):
                x, y, z = b.middle((i, j, k))
                v = wear((x, y, z))
                ax, outer = abs(x), k in (0, n[2] - 1)
                # The opening: 8 m either side up to 13.2 m, then its crown steps in over the road.
                if ax < 8 and y < 13.2 or ax < 6 and y < 14.6 and v > 0.3 or ax < 3 and y < 16 and v > 0.42:
                    continue
                top = 20 + (3 if -8 < x < 6 and not outer else 0) - (4 if ax > 13.3 else 2 if ax > 11.6 else 0)
                if y > top or outer and (y > 18 and v > 0.45 or ax > 13.3 and v > 0.4 or 10 < y < 18 and ax > 9 and v > 0.62):
                    continue
                if ax > 13.3 and 7 < y and v > 0.55:
                    continue
                b.cells[(i, j, k)] = STONE[0]
    m, far = Mesh("rock-arch", "a stone arch over the road"), Mesh("rock-arch.far", "a stone arch over the road (far)")
    stone_blocks(m, b, seed)

    def height(x, z):
        c = [max(q for q in range(n[a]) if b.lines[a][q] <= v) for a, v in ((0, x), (2, z))]
        return max(b.lines[1][j + 1] for (i, j, k) in b.cells if i == c[0] and k == c[1])
    for q, (x, z) in enumerate(((-12.4, 0.3), (-9, -1.8), (-5, 0), (7, 1.6), (10.6, -0.2), (12.4, 1.7), (0.6, 1.6))):
        clump(m, x, height(x, z), z, seed + q)
    little_oak(m, far, 3.0, 22.95, 0.0, seed + 7, big=0.8)
    for x0, x1 in ((-15, -8), (8, 15)):
        tbox(far, (x0, -2, -4), (x1, 14, 4), "rock", "xXzZ", px=GROUND)
    tbox(far, (-14, 14, -4), (14, 19, 4), "rock", "xXyzZ", px=GROUND)
    tbox(far, (-15, 14, -4), (15, 14, 4), "turf", "Y", px=GROUND)
    tbox(far, (-12, 19, -3.6), (12, 20, 3.6), "turf", "xXzZY", px=GROUND)
    tbox(far, (-8, 20, -2.6), (6, 22, 2.6), "rock", "xXzZ", px=GROUND)
    tbox(far, (-8, 22, -2.6), (6, 23, 2.6), "turf", "xXzZY", px=GROUND)
    return [m, far]


def falls_cliff():
    """A cliff of rock with a waterfall down its face into the pool in front of it (map.json's lake): the cliff 28 m
    wide and 30 high, its face to the front (-z) at z 0, ledges and buttresses across it, the falls a 5 m sheet from a
    notch at its top, breaking over a ledge, to below the water, boulders at its foot, turf on its top and a lip of it
    over the face."""
    seed = 341
    xs = [-14, -12, -10, -8, -6, -4.25, -2.5, 0, 2.5, 4.25, 6, 8, 10, 12, 14]
    b = Blocks(xs, steps(-6, 32, 2.0), [0, 1.4, 3, 5, 7, 9, 11.5, 14])
    wear = noise3(seed, 5.0)
    n = [len(l) - 1 for l in b.lines]
    for i in range(n[0]):
        for k in range(n[2]):
            x, _, z = b.middle((i, 0, k))
            top = 26 if abs(x) < 2.5 else 30 if x < 0 else 32
            v = wear((x, 10, z))
            if abs(x) > 2.5:
                if k == 0:
                    # The face's front blocks: buttresses of different heights, some all the way up.
                    top = [6, 14, 22, 30][min(3, int(v * 4.4))] if abs(x) > 4.3 else top - 4 * round(v)
                elif k == 1:
                    top -= 2 * round(3 * max(0, v - 0.35))
                if abs(x) > 12:
                    top -= 2 * round(9 * wear((x, 3, z)))
                if k == n[2] - 1:
                    top -= 2 * round(3 * v)
            for j in range(n[1]):
                y = (b.lines[1][j] + b.lines[1][j + 1]) / 2
                if y < top:
                    b.cells[(i, j, k)] = STONE[0]
    m, far = Mesh("falls-cliff", "a waterfall off a cliff"), Mesh("falls-cliff.far", "a waterfall off a cliff (far)")
    stone_blocks(m, b, seed, clear=3.0)
    for q, (i, k) in enumerate(((1, 1), (3, 0), (4, 2), (9, 0), (10, 1), (11, 3), (12, 1), (2, 4))):
        x, _, z = b.middle((i, 0, k))
        clump(m, x, b.lines[1][1 + max(j for (a, j, c) in b.cells if (a, c) == (i, k))], z, seed + q)
    little_oak(m, far, -7.5, 29.95, 6.0, seed + 11)
    little_oak(m, far, 8.0, 31.95, 8.0, seed + 12, big=0.85)
    # The falls: down from the notch to a ledge a third of the way down, out over it, and on into the pool.
    m.use("falls")

    def sheet(x0, x1, y0, y1, z, v0, v1):
        m.face([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], (0, 0, -1), [(0, v0), (1, v0), (1, v1), (0, v1)])
    sheet(-2.4, 2.4, 17.6, 26.12, -0.12, 4.2, 6)
    m.face([(-2.4, 17.6, -0.4), (2.4, 17.6, -0.4), (2.4, 17.6, -0.12), (-2.4, 17.6, -0.12)], (0, 1, 0), [(0, 4.1), (1, 4.1), (1, 4.2), (0, 4.2)])
    sheet(-2.4, 2.4, -3, 17.6, -0.4, 0, 4.1)
    m.face([(-2.4, 26.12, -0.12), (2.4, 26.12, -0.12), (2.4, 26.12, 13.9), (-2.4, 26.12, 13.9)], (0, 1, 0), [(0, 0), (1, 0), (1, 3), (0, 3)])
    m.light = lambda p, out: 0.8 + 0.2 * clamp((p[1] + 1) / 3)
    tbox(m, (-3.1, 16.4, -0.36), (3.1, 17.4, 0.2), "rock", "xXyYz", px=GROUND)
    for lo, hi in (((-4.6, -6, -1.6), (-2.7, 1.1, 0.2)), ((-3.4, -6, -1.1), (-2.5, 2.2, 0.2)), ((2.6, -6, -1.3), (4.4, 1.6, 0.2)), ((4.4, -6, -0.8), (5.6, 0.7, 0.2))):
        tbox(m, lo, hi, "rock", "xXzY", px=GROUND)
        tbox(far, lo, hi[:2] + (0.6,), "rock", "xXzY", px=GROUND)
    m.light = None
    for (x0, x1, y1) in ((-14, -2.5, 30), (2.5, 14, 32), (-2.5, 2.5, 26)):
        tbox(far, (x0, -6, 0.6), (x1, y1 - 1, 14), "rock", "xXzZ", px=GROUND)
        tbox(far, (x0, y1 - 1, 0.6), (x1, y1, 14), "turf", "xXzZY", px=GROUND)
    far.use("falls")
    far.face([(-2.4, -3, -0.4), (2.4, -3, -0.4), (2.4, 26.12, -0.4), (-2.4, 26.12, -0.4)], (0, 0, -1), [(0, 0), (1, 0), (1, 6), (0, 6)])
    far.face([(-2.4, 26.12, -0.4), (2.4, 26.12, -0.4), (2.4, 26.12, 13.9), (-2.4, 26.12, 13.9)], (0, 1, 0), [(0, 0), (1, 0), (1, 3), (0, 3)])
    return [m, far]


# MARK: The farms' ground

def crop_plot():
    """A crop plot, 12 m square: tilled ridges between furrows, rows of cabbages, wheat, carrots and pumpkins at their
    own stages, a boarded water channel down its middle and a scarecrow keeping watch."""
    r = rng(341)
    m = Mesh("crop-plot", "a crop plot with its water channel")
    far = Mesh("crop-plot.far", "a crop plot (far)")
    m.use("plant")
    soil = [(110, 76, 50), (98, 68, 44), (120, 84, 56), (90, 62, 40)]
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.75, s * 6.4))
        slab(m, (x0, -0.6, -6.4), (x1, 0.02, 6.4), (92, 63, 41), sides="xXzZY", foot=0.7)
    kinds = ["wheat", "cabbage", "carrot", "wheat", "pumpkin", "cabbage", "wheat", "carrot"]
    for row, x in enumerate((-5.6, -4.3, -3.0, -1.7, 1.7, 3.0, 4.3, 5.6)):
        # The ridge, in lengths, each a shade of its own.
        z = -6.2
        while z < 6.1:
            w = min(6.2 - z, r.choice([1.0, 1.5, 2.0]))
            slab(m, (x - 0.42, 0.0, z), (x + 0.42, 0.14 + r.choice([0, 0.02]), z + w - 0.02), r.choice(soil), sides="xXzZY", foot=0.72)
            z += w
        kind, y = kinds[row], 0.13
        for q in range(16 if kind in ("wheat", "carrot") else 9 if kind == "cabbage" else 6):
            count = 16 if kind in ("wheat", "carrot") else 9 if kind == "cabbage" else 6
            z = -5.8 + 11.6 * q / (count - 1) + r.uniform(-0.1, 0.1)
            g = r.uniform(0.92, 1.06)
            if kind == "wheat":
                h = r.uniform(0.62, 0.8)
                for dx in (-0.2, 0.18):
                    card(m, x + dx, z, 0.12, 0, y, y + h, times((206, 178, 84), g), root=0.6)
                    slab(m, (x + dx - 0.07, y + h - 0.16, z - 0.05), (x + dx + 0.07, y + h + 0.08, z + 0.05), times((232, 200, 104), g))
            elif kind == "cabbage":
                w = r.uniform(0.2, 0.27)
                slab(m, (x - w, y, z - w), (x + w, y + 0.12, z + w), times((74, 140, 62), g), foot=0.75)
                slab(m, (x - w * 0.62, y + 0.12, z - w * 0.62), (x + w * 0.62, y + 0.32, z + w * 0.62), times((132, 186, 92), g), foot=0.88)
            elif kind == "carrot":
                slab(m, (x - 0.05, y, z - 0.05), (x + 0.05, y + 0.05, z + 0.05), (226, 126, 46))
                for dx, dz in ((0.13, 0), (0, 0.13)):
                    card(m, x, z, dx, dz, y + 0.03, y + r.uniform(0.28, 0.4), times((86, 156, 52), g), root=0.7)
            else:
                w = r.uniform(0.2, 0.3)
                slab(m, (x - w, y, z - w), (x + w, y + w * 1.5, z + w), times((222, 128, 40), g), foot=0.78)
                slab(m, (x - w * 0.5, y + 0.02, z - w - 0.03), (x + w * 0.5, y + w * 1.44, z + w + 0.03), times((236, 146, 52), g), sides="zZY", foot=0.8)
                slab(m, (x - 0.04, y + w * 1.5, z - 0.04), (x + 0.04, y + w * 1.5 + 0.1, z + 0.04), (86, 110, 50))
                slab(m, (x - 0.36, y, z + w + 0.05), (x + 0.1, y + 0.06, z + w + 0.35), (78, 142, 50))
    # The channel, its boards and the water standing in it.
    for s in (-1, 1):
        a, b = sorted((s * 0.62, s * 0.78))
        tbox(m, (a, -0.4, -6.4), (b, 0.18, 6.4), "planks", "xXzZY", grain="z")
    for z in (-3.2, 3.4):
        tbox(m, (-0.85, 0.18, z - 0.25), (0.85, 0.24, z + 0.25), "planks", grain="x")
    m.use("water")
    m.face([(-0.62, 0.02, -6.4), (-0.62, 0.02, 6.4), (0.62, 0.02, 6.4), (0.62, 0.02, -6.4)], (0, 1, 0), [(0, 0), (0, 1), (1, 1), (1, 0)])
    # The scarecrow: a coat on a cross of poles, a sack head under a straw hat.
    m.use("plant")
    x, z = -2.35, 1.0
    slab(m, (x - 0.05, 0, z - 0.05), (x + 0.05, 1.5, z + 0.05), (120, 84, 52), sides="xXzZ", foot=0.6)
    slab(m, (x - 0.85, 1.28, z - 0.04), (x + 0.85, 1.36, z + 0.04), (120, 84, 52), sides="xXyYzZ")
    slab(m, (x - 0.24, 0.72, z - 0.14), (x + 0.24, 1.46, z + 0.14), (62, 92, 150), sides="xXyYzZ", foot=0.82)
    for s in (-1, 1):
        a, b = sorted((x + s * 0.24, x + s * 0.68))
        slab(m, (a, 1.2, z - 0.1), (b, 1.44, z + 0.1), (56, 84, 138), sides="xXyYzZ", foot=0.85)
        a, b = sorted((x + s * 0.68, x + s * 0.8))
        slab(m, (a, 1.22, z - 0.07), (b, 1.42, z + 0.07), (226, 190, 92), sides="xXyYzZ")
        slab(m, (x + s * 0.1 - 0.035, 1.72, z - 0.19), (x + s * 0.1 + 0.035, 1.79, z - 0.17), (40, 32, 28), sides="xXyYz")
    slab(m, (x - 0.2, 0.72, z - 0.15), (x + 0.02, 0.92, z - 0.14), (190, 80, 60), sides="z")
    slab(m, (x - 0.18, 1.48, z - 0.17), (x + 0.18, 1.84, z + 0.17), (214, 188, 138), sides="xXyYzZ", foot=0.86)
    slab(m, (x - 0.09, 1.57, z - 0.185), (x + 0.09, 1.6, z - 0.17), (40, 32, 28), sides="z")
    slab(m, (x - 0.32, 1.84, z - 0.31), (x + 0.32, 1.89, z + 0.31), (226, 190, 92), sides="xXyYzZ")
    slab(m, (x - 0.17, 1.89, z - 0.16), (x + 0.17, 2.06, z + 0.16), (214, 176, 78))
    far.use("plant")
    slab(far, (-6.4, -0.6, -6.4), (6.4, 0.06, 6.4), (96, 67, 43))
    for row, x in enumerate((-5.6, -4.3, -3.0, -1.7, 1.7, 3.0, 4.3, 5.6)):
        c, h = {"wheat": ((198, 168, 80), 0.72), "cabbage": ((96, 148, 66), 0.34), "carrot": ((84, 138, 50), 0.4), "pumpkin": ((168, 116, 44), 0.34)}[kinds[row]]
        slab(far, (x - 0.34, 0.06, -6.0), (x + 0.34, 0.06 + h, 6.0), c, foot=0.7)
    # The scarecrow, in five blocks.
    x, z = -2.35, 1.0
    slab(far, (x - 0.05, 0, z - 0.05), (x + 0.05, 0.75, z + 0.05), (120, 84, 52), sides="xXzZ", foot=0.6)
    slab(far, (x - 0.24, 0.72, z - 0.14), (x + 0.24, 1.48, z + 0.14), (62, 92, 150), sides="xXyYzZ", foot=0.82)
    slab(far, (x - 0.8, 1.2, z - 0.1), (x + 0.8, 1.44, z + 0.1), (56, 84, 138), sides="xXyYzZ", foot=0.85)
    slab(far, (x - 0.18, 1.48, z - 0.17), (x + 0.18, 1.84, z + 0.17), (214, 188, 138), sides="xXzZ", foot=0.86)
    slab(far, (x - 0.3, 1.84, z - 0.29), (x + 0.3, 2.06, z + 0.29), (220, 183, 85), sides="xXyYzZ")
    far.use("water")
    far.face([(-0.62, 0.08, -6.4), (-0.62, 0.08, 6.4), (0.62, 0.08, 6.4), (0.62, 0.08, -6.4)], (0, 1, 0), [(0, 0), (0, 1), (1, 1), (1, 0)])
    return [m, far]


def path_patch():
    """An earth path lying on the ground (`drape`), 3 m wide and 12 long, in the road's own earth, its edges ragged in
    half-metre blocks and a little darker, a stray block or two beside it."""
    r = rng(351)
    m = Mesh("path", "an earth path")
    m.use("drape")
    left = right = 3
    for k in range(24):
        z0, z1 = -6 + 0.5 * k, -5.5 + 0.5 * k
        left, right = [max(2, min(4, v + r.choice([-1, 0, 0, 1]))) for v in (left, right)]
        x0, x1 = -0.5 * left, 0.5 * right
        for a, b in ((x0, x0 + 0.5), (x0 + 0.5, x1 - 0.5), (x1 - 0.5, x1)):
            g = 0.95 + r.uniform(-0.03, 0.05)
            ka, kb = (0.74 if a == x0 else g), (0.74 if b == x1 else g)
            pts = [(a, 0.05, z0), (a, 0.05, z1), (b, 0.05, z1), (b, 0.05, z0)]
            m.face(pts, (0, 1, 0), [(p[0] / 8 + 0.5, p[2] / 8) for p in pts], colours=[(ka,) * 3, (ka,) * 3, (kb,) * 3, (kb,) * 3])
    for x, z in ((-2.0, -3.5), (1.5, -1.0), (-2.0, 2.5), (1.5, 4.0)):
        pts = [(x, 0.045, z), (x, 0.045, z + 0.5), (x + 0.5, 0.045, z + 0.5), (x + 0.5, 0.045, z)]
        m.face(pts, (0, 1, 0), [(p[0] / 8 + 0.5, p[2] / 8) for p in pts], colours=[(0.76,) * 3] * 4)
    # Flat stones trodden into it, pebbles at its sides and tufts of grass over its edges (all lying on the ground too).
    for k in range(11):
        x, z = r.choice([-1, 1]) * r.uniform(0.15, 1.0), -5.6 + k * 1.05 + r.uniform(-0.25, 0.25)
        w, d, h = r.choice([0.1875, 0.25, 0.3125]), r.choice([0.125, 0.1875, 0.25]), r.choice([0.075, 0.09])
        g = r.uniform(0.78, 1.0)
        chip(m, x, z, w, d, h, (0.72 * g, 0.74 * g, 0.8 * g))
    for k in range(9):
        x, z = r.choice([-1, 1]) * r.uniform(1.25, 1.75), -5.5 + k * 1.3 + r.uniform(-0.3, 0.3)
        chip(m, x, z, 0.0625, 0.0625, 0.13, (0.6, 0.62, 0.68))
    for k in range(22):
        x, z = (1 if k % 2 else -1) * r.uniform(1.3, 1.85), -5.8 + k * 0.54 + r.uniform(-0.2, 0.2)
        for _ in range(3):
            dx, dz = r.uniform(-0.16, 0.16), r.uniform(-0.16, 0.16)
            chip(m, x + dx, z + dz, 0.03, 0.03, r.uniform(0.14, 0.3), times(r.choice(GRASS), 1 / 255), cap=False)
    return [m]


def chip(m, x, z, w, d, h, colour, cap=True):
    """A little block in its own colour lying on the ground (`drape-plain`)."""
    lo, hi = (x - w, 0.03, z - d), (x + w, h, z + d)
    for side in "xXzZ" + "Y":
        slab_face(m, lo, hi, side, "drape-plain", tuple(min(1, v * (1.0 if side == "Y" else 0.8)) for v in colour))


def all_models():
    out = oak() + oak_big() + birch() + cherry() + spruce()
    out += bush("cube-bush", 207)
    out += bush("cube-berry-bush", 208, berries=(222, 44, 70))
    out += rock("cube-rock", 209)
    out += rock("cube-mossy-rock", 210, moss=(104, 176, 60))
    out += tufts("cube-tufts", 211)
    out += flowers("cube-flowers", 213)
    out += petals("cube-petals", 214)
    out += reeds("cube-reeds", 215)
    out += hay("cube-hay", 216)
    out += lantern()
    out += fence()
    # The crop fields', each length on its own ground.
    out += fence("field-fence", -0.4)
    out += cottage("cottage", plans=COTTAGE)
    out += cottage("cottage-tall", plans=TALL)
    out += tower()
    out += windmill()
    out += well()
    out += jetty()
    out += start_arch()
    out += cloud("cloud", 221, 70, 44)
    out += cloud("cloud-long", 222, 130, 60)
    out += stud()
    out += sand_cap()
    out += crag("crag-pillar", 231, [(-6, -6, 6, 6, -4, 14), (-4.5, -5, 4.5, 4, 14, 26), (-3, -3.5, 3, 2.5, 26, 34)], "a stone pillar")
    out += crag("crag-wide", 232, [(-14, -9, 14, 9, -4, 10), (-10, -7, 8, 7, 10, 18), (-6, -4, 3, 4, 18, 24)], "a stone crag")
    out += crag("crag-spire", 233, [(-4, -4, 4, 4, -4, 20), (-3, -3, 3, 2, 20, 34), (-2, -2, 2, 1, 34, 42)], "a stone spire")
    out += rock_arch()
    out += falls_cliff()
    out += crop_plot()
    out += path_patch()
    return out
