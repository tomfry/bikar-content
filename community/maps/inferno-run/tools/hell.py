"""Inferno Run's Hell (rebuilt in version 6): dead trees, fire cages, ruined brick huts, bone-white arches over the road,
mesas and red peaks on the skyline, iron stakes. All new shapes made for Bikar, chunky and pixel-textured, as OBJ
(AGENTS.md, "Models"). Nothing here is anyone's remains: the arches are pale stone, the cages hold fires, the stakes
are bare."""

import math

from kit import Mesh, decimated, grounded, oval, rng, unit
from models import BRICK, IRON, coals, fire_cards, framed_rune


def branch(m, r, base, d, length, r0, r1, sides, material, bends=3, wander=0.25, rise=0.12, scale=1.0, turn=0.0):
    """A limb that wanders as it grows: from `base` along `d`, `bends` pieces, its radius `r0` to `r1`. Returns its
    points and directions, to grow others from."""
    pts, ds = [base], [unit(d)]
    for k in range(bends):
        d = unit(tuple(ds[-1][i] + r.uniform(-wander, wander) + (rise if i == 1 else 0) for i in range(3)))
        pts.append(tuple(pts[-1][i] + d[i] * length / bends for i in range(3)))
        ds.append(d)
    rad = [r0 + (r1 - r0) * (k / bends) ** 0.85 for k in range(bends + 1)]
    m.tube(pts, rad, sides, material, scale, turn=turn)
    return pts, ds, rad


def tree(name, about, seed, material, h, r0, lean, limbs, snapped):
    """A bare tree: a trunk flaring into roots, wandering up to `h`, `limbs` (height share, bearing, rise, length) each
    forking into twigs; `snapped`: its ends broken off square and splintered rather than tapering out."""
    m = Mesh(name, about)
    m.tone = grounded(1.2, 0.6, 0.72)
    r = rng(seed)
    n = 6
    pts = [(lean[0] * h * t + 0.16 * math.sin(5 * t + seed), -0.4 + (h + 0.4) * t, lean[1] * h * t + 0.16 * math.cos(4 * t + seed)) for t in [k / n for k in range(n + 1)]]
    pts[0] = (0, -0.4, 0)
    rad = [r0 * (1.45 if k == 0 else 1.0 - 0.72 * (k / n) ** 1.1) for k in range(n + 1)]
    m.tube(pts, rad, 9, material, 1.0, caps=(False, snapped), wrap=2)
    at = lambda t: tuple(pts[min(n - 1, int(t * n))][i] + (pts[min(n - 1, int(t * n)) + 1][i] - pts[min(n - 1, int(t * n))][i]) * (t * n - min(n - 1, int(t * n))) for i in range(3))  # noqa: E731
    for k in range(5):  # roots
        a = 2 * math.pi * k / 5 + r.uniform(-0.3, 0.3)
        c, s = math.cos(a), math.sin(a)
        l = r.uniform(0.9, 1.5)
        m.tube([(c * r0 * 0.5, 0.55, s * r0 * 0.5), (c * r0 * 1.5, 0.16, s * r0 * 1.5), (c * l, -0.12, s * l)], [r0 * 0.5, r0 * 0.36, r0 * 0.12], 5, material, 1.0)
    ends, twigs = [], []
    for (t, a, rise, ln) in limbs:
        b = at(t)
        thick = r0 * (1 - 0.72 * t) * 0.62
        p, d, q = branch(m, r, b, (math.cos(a), rise, math.sin(a)), ln, thick, thick * (0.5 if snapped else 0.3), 6, material, 3, 0.22)
        ends.append((p, d, q))
        for j, sgn in ((2, 1), (3, -1), (3, 1)):
            e = unit((math.cos(a + sgn * 0.75), d[j][1] + 0.35, math.sin(a + sgn * 0.75)))
            tw = ln * r.uniform(0.3, 0.5) * (0.6 if snapped else 1)
            twigs.append(branch(m, r, p[j], e, tw, q[j] * 0.75, q[j] * 0.3 if snapped else 0.0, 4, material, 2, 0.3))
        if snapped:
            m.fan(_ring(p[-1], d[-1], q[-1], 6), d[-1], 1.0, material)
    top = pts[-1]
    for j in range(2 if snapped else 3):
        a = 2.1 * j + seed
        twigs.append(branch(m, r, top, (math.cos(a) * 0.6, 1, math.sin(a) * 0.6), h * (0.12 if snapped else 0.24), rad[-1] * 0.8, 0.0, 5, material, 2, 0.25))
    f = Mesh(name + ".far", "far version")
    f.tone = m.tone
    f.tube([pts[0], pts[3], pts[-1], tuple(pts[-1][i] + (0.2, h * (0.05 if snapped else 0.2), 0.1)[i] for i in range(3))], [r0 * 1.2, rad[3], rad[-1], 0.0], 4, material, 1.0)
    for (p, d, q) in ends:
        f.tube(p, q[:-1] + [0.0], 3, material, 1.0)
    outer = {max(range(len(twigs)), key=lambda k: s * twigs[k][0][-1][i]) for i, s in ((0, -1), (0, 1), (1, 1), (2, -1), (2, 1))}
    for k in sorted(outer):  # the twigs that reach furthest each way
        p, d, q = twigs[k]
        f.tube([p[0], p[-1]], [q[0] * 1.2, 0.0], 3, material, 1.0)
    return m, f


def _ring(c, d, rad, sides):
    from kit import cross
    e = unit(cross(d, (0, 1, 0) if abs(d[1]) < 0.9 else (1, 0, 0)))
    g = cross(d, e)
    return [tuple(c[i] + rad * (math.cos(2 * math.pi * k / sides) * e[i] + math.sin(2 * math.pi * k / sides) * g[i]) for i in range(3)) for k in range(sides)]


def dead_tree():
    """A dead tree: a black, leaning trunk 7 m tall flaring into its roots, limbs wandering up and out, forked into
    twigs."""
    return tree("dead-tree", "a dead black tree, bare limbs reaching up", 7, "deadwood", 5.6, 0.4, (0.1, 0.05),
                ((0.42, 0.3, 0.6, 3.0), (0.58, 2.4, 0.8, 2.7), (0.72, 4.3, 0.5, 2.4), (0.86, 1.4, 1.0, 2.0), (0.93, 5.4, 0.9, 1.7)), False)


def fire_cage():
    """A fire cage: a hexagonal cage of real iron bars 2 m across and 2.8 m tall on a coped brick block, hoops round
    it, a domed iron cap with a ring on it, coals and fire inside."""
    m = Mesh("fire-cage", "an iron cage on a brick block with a fire burning inside")
    m.tone = grounded(0.7, 0.6, 0.7)
    m.bevel((-1.2, -0.6, -1.2), (1.2, 0.4, 1.2), 0.05, "brick", BRICK, "yY")
    m.bevel((-1.35, 0.4, -1.35), (1.35, 0.62, 1.35), 0.06, "basalt", 2.0)
    m.bevel((-1.33, -0.6, -1.33), (1.33, 0.12, 1.33), 0.06, "basalt", 2.0, "y")
    N = 6
    for y in (0.66, 2.0, 3.32):
        m.lathe([(0.96, y), (1.06, y), (1.06, y + 0.1), (0.96, y + 0.1)], 12, "iron", IRON, turn=0)
    for k in range(12):
        a = 2 * math.pi * k / 12
        w = 0.1 if k % 2 == 0 else 0.06
        m.beam((1.0 * math.cos(a), 0.62, 1.0 * math.sin(a)), (1.0 * math.cos(a), 3.4, 1.0 * math.sin(a)), w, w, "iron", up=(math.cos(a), 0, math.sin(a)))
    m.lathe([(0.95, 3.38), (1.14, 3.4), (1.14, 3.5), (0.95, 3.68), (0.62, 3.94), (0.24, 4.1), (0.12, 4.22), (0.12, 4.34), (0, 4.36)], 12, "iron", IRON)
    ring = [(0.2 * math.cos(2 * math.pi * k / 10), 4.55 + 0.2 * math.sin(2 * math.pi * k / 10), 0) for k in range(11)]
    m.tube(ring, 0.04, 5, "iron", IRON)
    m.lathe([(0.35, 0.62), (0.5, 0.7), (0.72, 0.96), (0.74, 1.02), (0.66, 1.02), (0.55, 0.86)], 12, "iron", IRON)
    coals(m, (0, 0.92, 0), 0.62, 80)
    fire_cards(m, (0, 0.85, 0), 1.35, 1.9)
    m.halo((0, 1.8, 0), 6, "halo-fire")
    f = Mesh("fire-cage.far", "far version")
    f.box((-1.3, -0.6, -1.3), (1.3, 0.62, 1.3), "brick", BRICK, "xXYzZ")
    f.lathe([(1.0, 0.62), (1.0, 3.4)], 6, "bars", 1.0, wrap=6, smooth=False)
    f.lathe([(1.14, 3.42), (0.2, 4.1), (0, 4.6)], 6, "iron", IRON)
    fire_cards(f, (0, 0.85, 0), 1.35, 1.9, 2)
    f.halo((0, 1.8, 0), 6, "halo-fire")
    return m, f


def brick_hut():
    """A ruined hut of scorched brick, 7 x 5 m: half-metre-thick walls stepped where they've broken, a stone lintel
    over its doorway and a barred window, charred rafters under what's left of its roof, a fire burning on its floor."""
    m = Mesh("brick-hut", "a squat ruined hut of scorched brick, a glow in its doorway")
    m.tone = grounded(1.4, 0.55, 0.6)
    r = rng(23)
    W, D, t = 3.5, 2.5, 0.25

    def wall(along_x, c, tops, openings=()):
        """A wall in half-metre columns, `tops` their heights, centred on `c`, `t` either side; `openings`: (first
        column, last, sill, head)."""
        n = len(tops)
        L = n * 0.5
        P = lambda a, y, o: (a - L / 2, y, c + o) if along_x else (c + o, y, a - L / 2)  # noqa: E731
        N = (lambda s: (0, 0, s)) if along_x else (lambda s: (s, 0, 0))
        A = (lambda s: (s, 0, 0)) if along_x else (lambda s: (0, 0, s))

        def spans(k):
            """The solid stretches of column k, foot to top."""
            for (a, b, y0, y1) in openings:
                if a <= k <= b:
                    return ([(-0.8, y0)] if y0 > 0 else []) + ([(y1, tops[k])] if tops[k] > y1 else [])
            return [(-0.8, tops[k])]

        k = 0
        while k < n:  # runs of like columns as one face
            e = k
            while e + 1 < n and spans(e + 1) == spans(k):
                e += 1
            a0, a1 = k * 0.5, (e + 1) * 0.5
            for (y0, y1) in spans(k):
                for s in (-1, 1):
                    m.face([P(a0, y0, s * t), P(a1, y0, s * t), P(a1, y1, s * t), P(a0, y1, s * t)], N(s), material="brick", scale=BRICK)
                m.face([P(a0, y1, -t), P(a1, y1, -t), P(a1, y1, t), P(a0, y1, t)], (0, 1, 0), material="brick", scale=BRICK, tints=[1.15] * 4)
                if y0 > 0:
                    m.face([P(a0, y0, -t), P(a1, y0, -t), P(a1, y0, t), P(a0, y0, t)], (0, -1, 0), material="brick", scale=BRICK)
            k = e + 1
        for k in range(n + 1):  # the steps between columns
            L_ = spans(k - 1) if k > 0 else []
            R_ = spans(k) if k < n else []
            cuts = sorted({y for s_ in L_ + R_ for y in s_})
            for y0, y1 in zip(cuts, cuts[1:]):
                mid = (y0 + y1) / 2
                l = any(a < mid < b for a, b in L_)
                q = any(a < mid < b for a, b in R_)
                if l != q:
                    m.face([P(k * 0.5, y0, -t), P(k * 0.5, y0, t), P(k * 0.5, y1, t), P(k * 0.5, y1, -t)], A(1 if l else -1), material="brick", scale=BRICK, tints=[1.08] * 4)

    # Front (door in the middle, a window right of it), back, and sides between them.
    wall(True, -D, [1.6, 2.1, 2.1, 2.9, 3.4, 3.4, 3.4, 3.4, 3.4, 3.4, 3.1, 2.6, 2.6, 1.9, 1.2], [(6, 8, 0, 2.4), (11, 12, 1.2, 2.2)])
    wall(True, D, [3.4] * 11 + [2.9, 2.9, 2.4, 2.4])
    wall(False, -W, [2.0, 2.6, 3.1, 3.4, 3.4, 3.4, 3.4, 3.4, 3.4])
    wall(False, W, [0.9, 0.9, 1.4, 1.4, 2.2, 2.9, 2.9, 3.4, 3.0])
    m.bevel((-1.1, 2.4, -D - 0.36), (1.1, 2.78, -D + 0.3), 0.05, "basalt", 2.0)       # lintel
    m.bevel((-1.0, -0.8, -D - 0.6), (1.0, 0.1, -D + 0.3), 0.06, "basalt", 2.0, "y")   # step
    m.bevel((1.65, 1.08, -D - 0.36), (2.85, 1.22, -D + 0.3), 0.04, "basalt", 2.0)     # sill
    for x in (1.98, 2.25, 2.52):
        m.beam((x, 1.2, -D), (x, 2.2, -D), 0.06, 0.06, "iron")
    # What's left of its roof: rafters from the back wall, brick slabs on two thirds of them, the rest bare and burnt.
    for k, x in enumerate((-3.2, -2.1, -1.0, 0.1, 1.2, 2.3)):
        long = (1.9, 1.5, 1.9, 0.6, 2.6, 1.2)[k]
        z1 = D + 0.45 - 0.0
        m.beam((x, 3.48, z1), (x, 3.52 + 0.06 * long, D - long - 1.2), 0.2, 0.22, "deadwood", caps=True)
    for (x0, x1, z0, z1, tilt) in ((-3.8, -2.0, 0.3, 2.95, 0.0), (-1.98, 0.6, 0.0, 2.95, 0.02), (0.62, 1.7, 1.5, 2.95, 0.0)):
        m.bevel((x0, 3.62, z0), (x1, 3.86 + tilt, z1), 0.05, "basalt", 2.0)
    m.beam((-2.6, 0.1, -1.4), (0.3, 3.3, 0.6), 0.2, 0.2, "deadwood", caps=True)  # one fallen in
    m.beam((2.9, 0.1, -0.6), (1.4, 1.7, 1.6), 0.18, 0.18, "deadwood", caps=True)
    # Fallen brick along the broken side and in the doorway's mouth.
    bricks = []
    for k in range(16):
        a = r.uniform(-0.9, 1.0)
        x, z = (W + r.uniform(-0.6, 1.3), r.uniform(-3.0, 0.8)) if k < 11 else (r.uniform(-3.4, -2.0), -D - r.uniform(0.3, 1.0))
        d = r.uniform(0.14, 0.34)
        bricks.append(((x, d * 0.3, z), (d * 1.4, d, d), 230 + k))
        m.rock((x, d * 0.3, z), (d * 1.4, d, d), 230 + k, 0, 0.2, "brick", BRICK, floor=-0.1, flats=2)
    m.box((-W, 0.02, -D), (W, 0.03, D), "socket", 1.0, "Y")
    coals(m, (0.2, 0.12, 0.3), 0.6, 90)
    fire_cards(m, (0.2, 0.05, 0.3), 1.5, 1.8)
    m.halo((0, 1.4, -D - 0.6), 5, "halo-fire")
    f = Mesh("brick-hut.far", "far version")
    f.tone = m.tone
    for (lo, hi) in (((-3.75, -0.8, -2.75), (-0.75, 2.8, -2.25)), ((0.75, -0.8, -2.75), (3.75, 2.4, -2.25)), ((-0.75, 2.4, -2.75), (0.75, 3.4, -2.25)),
                     ((-3.75, -0.8, 2.25), (3.75, 3.2, 2.75)), ((-3.75, -0.8, -2.25), (-3.25, 3.3, 2.25)), ((3.25, -0.8, -2.25), (3.75, 2.0, 2.25))):
        f.box(lo, hi, "brick", BRICK, "xXYzZ")
    f.box((-3.8, 3.4, 0.2), (1.0, 3.8, 2.95), "basalt", 2.0, "xXyYzZ")
    for q in (max(bricks, key=lambda b: b[0][0] + b[1][0]), min(bricks, key=lambda b: b[0][2] - b[1][2])):  # the rubble that lies furthest out
        f.rock(*q, 0, 0.2, "brick", BRICK, floor=-0.1, flats=2)
    f.panel((0, 1.2, -1.2), (0, 0, -1), 1.4, 2.4, "lamp-door")
    f.halo((0, 1.4, -D - 0.6), 5, "halo-fire")
    return m, f


def bone_arch():
    """An arch over the road (centred on it): two pillars of bone-white stone on stepped plinths, runes burning in
    their faces, a round arch of separate wedge-cut blocks springing from their capitals, a burning rune on its
    keystone and ringed horns curling up from its crown."""
    m = Mesh("bone-arch", "an arch of bone-white stone over the road, runes, horns on its crown")
    m.tone = grounded(3.0, 0.6, 0.66)
    cy, R0, R1 = 9.0, 8.1, 10.4
    for s in (-1, 1):
        c = s * 9.15
        m.bevel((c - 1.45, -1.0, -1.45), (c + 1.45, 0.7, 1.45), 0.12, "bonestone", 2.0, "y")
        m.bevel((c - 1.25, 0.7, -1.2), (c + 1.25, 1.3, 1.2), 0.14, "bonestone", 2.0, "y")
        for k in range(4):  # the shaft, four courses with a joint sunk between
            y0, y1 = 1.3 + 1.75 * k, 1.3 + 1.75 * (k + 1)
            m.bevel((c - 1.02, y0, -1.0), (c + 1.02, y1, 1.0), 0.09, "bonestone", 2.0, "yY")
        m.bevel((c - 1.2, 8.3, -1.15), (c + 1.2, 8.62, 1.15), 0.08, "bonestone", 2.0)
        m.bevel((c - 1.4, 8.62, -1.32), (c + 1.4, cy, 1.32), 0.1, "bonestone", 2.0)
        for z in (-1, 1):
            framed_rune(m, (c, 5.65, z * 1.0), (0, 0, z), 0.95, (0 if s < 0 else 1) + (3 if z > 0 else 0))
    n = 15

    def pt(r, a, z):
        return (r * math.cos(a), cy + r * math.sin(a), z)

    for k in range(n):
        key = k == n // 2
        g = 0.012
        a0, a1 = math.pi * k / n + (0 if k == 0 else g), math.pi * (k + 1) / n - (0 if k == n - 1 else g)
        if key:
            a0, a1 = a0 - 0.02, a1 + 0.02
        z1 = 1.28 if key else (1.06 if k % 2 else 1.0)
        r0, r1 = (R0 - 0.3, R1 + 0.5) if key else (R0, R1 + (0.08 if k % 2 else 0))
        b = 0.09
        ba = b / R1
        o = lambda a: (math.cos(a), math.sin(a), 0)  # noqa: E731
        am = (a0 + a1) / 2
        for z in (-1, 1):
            i = [pt(r0 + b, a0 + ba, z * z1), pt(r0 + b, a1 - ba, z * z1), pt(r1 - b, a1 - ba, z * z1), pt(r1 - b, a0 + ba, z * z1)]
            e = [pt(r0, a0, z * (z1 - b)), pt(r0, a1, z * (z1 - b)), pt(r1, a1, z * (z1 - b)), pt(r1, a0, z * (z1 - b))]
            m.face(i, (0, 0, z), material="bonestone")
            c = pt((r0 + r1) / 2, am, 0)
            for q in range(4):
                q1 = (q + 1) % 4
                mid = tuple((e[q][j] + e[q1][j]) / 2 - c[j] for j in range(3))
                m.face([e[q], e[q1], i[q1], i[q]], (mid[0], mid[1], z * 1.0), material="bonestone", tints=[1.15] * 4)
        zz = z1 - b
        m.face([pt(r0, a0, -zz), pt(r0, a1, -zz), pt(r0, a1, zz), pt(r0, a0, zz)], tuple(-x for x in o(am)), material="bonestone")
        m.face([pt(r1, a0, -zz), pt(r1, a1, -zz), pt(r1, a1, zz), pt(r1, a0, zz)], o(am), material="bonestone")
        for a, s in ((a0, -1), (a1, 1)):
            m.face([pt(r0, a, -zz), pt(r1, a, -zz), pt(r1, a, zz), pt(r0, a, zz)], (-math.sin(a) * s, math.cos(a) * s, 0), material="bonestone", tints=[0.55] * 4)
    for z in (-1, 1):
        framed_rune(m, (0, cy + 9.35, z * 1.28), (0, 0, z), 1.0, 2 if z < 0 else 5)
    # The horns, from a stone saddle on the crown.
    m.bevel((-2.9, cy + R1 - 0.55, -0.85), (2.9, cy + R1 + 0.35, 0.85), 0.2, "bonestone", 2.0)
    for s in (-1, 1):
        pts, rad = [], []
        for k in range(9):
            t = k / 8
            a = -0.15 + 2.1 * t
            pts.append((s * (2.0 + 3.0 * math.sin(a) * (0.5 + 0.5 * t) + 0.4 * t), cy + R1 + 0.1 + 4.1 * math.sin(min(1.5, a * 0.95)) * (0.35 + 0.65 * min(1, t * 1.5)) - (0.7 * max(0, t - 0.75) * 4 * 0.3), 0))
            rad.append(0.66 * (1 - t) ** 0.8 * (1.0 if k % 2 else 0.93))
        m.tube(pts, rad, 10, "bone", 2.0)
    m.halo((0, cy + 10.0, -1.6), 7, "halo-fire")
    f = Mesh("bone-arch.far", "far version")
    f.tone = m.tone
    for s in (-1, 1):
        f.box((s * 9.15 - 1.5, -1.0, -1.4), (s * 9.15 + 1.5, 1.0, 1.4), "bonestone", 2.0, "xXYzZ")
        f.box((s * 9.15 - 1.05, 1.0, -1.0), (s * 9.15 + 1.05, cy, 1.0), "bonestone", 2.0, "xXzZ")
        f.tube([(s * 1.9, cy + R1, 0), (s * 3.4, cy + R1 + 3.2, 0), (s * 5.4, cy + R1 + 3.6, 0)], [0.66, 0.4, 0.0], 4, "bone", 2.0)
    for k in range(6):
        a0, a1 = math.pi * k / 6, math.pi * (k + 1) / 6
        for z in (-1, 1):
            f.face([pt(R0, a0, z), pt(R0, a1, z), pt(R1, a1, z), pt(R1, a0, z)], (0, 0, z), material="bonestone")
        am = (a0 + a1) / 2
        f.face([pt(R0, a0, -1), pt(R0, a1, -1), pt(R0, a1, 1), pt(R0, a0, 1)], (-math.cos(am), -math.sin(am), 0), material="bonestone")
        f.face([pt(R1, a0, -1), pt(R1, a1, -1), pt(R1, a1, 1), pt(R1, a0, 1)], (math.cos(am), math.sin(am), 0), material="bonestone")
    f.halo((0, cy + 10.0, -1.6), 7, "halo-fire")
    return m, f


def mesa():
    """A mesa: a red butte about 130 m across and 55 m high, tiers of sheer broken cliff over a skirt of scree, ledges
    between its beds, flat on top, a stack standing off one end. For the skyline (a few hundred metres off the road)."""
    m = Mesh("mesa", "a red butte in tiers of layered cliff, flat-topped")
    m.tone = grounded(22.0, 0.72, 0.75, base=-4)
    out = oval(51, 30, 60, 54, 0.1)
    rings = [(-8, 1.12), (6, 0.98), (14, 0.88), (15.5, 0.86), (29, 0.83), (30.2, 0.74), (34, 0.71), (35, 0.66), (52.5, 0.62), (54.5, 0.59)]
    m.massif(51, out, rings, "redrock-far", 40.0, 0.02, 0.09, 0.6)
    k = Mesh("k")
    k.massif(54, oval(53, 9, 11, 9, 0.12), [(-8, 1.5), (4, 1.05), (12, 0.8), (26, 0.7), (27, 0.78), (36, 0.66)], "redrock-far", 40.0, 0.06, 0.08, 1.0, lean=(2, 1))
    moved(m, k, (62, 0, -22))
    f = decimated(m, "mesa.far", 145, ["redrock-far"], 40.0)
    return m, f


def moved(m, k, by):
    """Copies the faces of `k` into `m`, moved by `by`."""
    for mat, faces in k.groups:
        for f in faces:
            m.face([tuple(k.v[v - 1][i] + by[i] for i in range(3)) for v, _ in f], None, [k.vt[t - 1] for _, t in f], mat,
                   normals=[k.normals[v] for v, _ in f] if f[0][0] in k.normals else None)


def peak():
    """A red peak: a jagged spire 122 m high on a broad foot, ridged with buttresses, gullies between, lesser spires
    on its shoulders; for the skyline."""
    m = Mesh("peak", "a jagged red peak 120 m high")
    m.tone = grounded(50.0, 0.72, 0.8, base=-10)
    n = 26

    def star(seed, n, rad, deep):
        r = rng(seed)
        o = []
        for k in range(n):
            a = 2 * math.pi * k / n
            q = rad * (1.0 if k % 4 == 0 else (1 - deep if k % 4 == 2 else 1 - deep * 0.55)) * r.uniform(0.92, 1.08)
            o.append((q * math.cos(a), q * math.sin(a)))
        return o

    main = [(-10, 1.0), (8, 0.8), (26, 0.62), (29, 0.55), (50, 0.4), (53, 0.33), (76, 0.21), (79, 0.17), (100, 0.085), (114, 0.03)]
    m.massif(61, star(61, 28, 84, 0.34), main, "redrock-far", 48.0, 0.05, 0.05, 8.0, lean=(12, 4))
    for (seed, at, rad, h) in ((62, (-27, 0, 12), 24, 74), (63, (34, 0, -20), 22, 62), (64, (14, 0, 34), 19, 50)):
        k = Mesh("k")
        k.massif(seed, star(seed, 12, rad, 0.3), [(-4, 1.0), (h * 0.35, 0.72), (h * 0.62, 0.42), (h * 0.66, 0.34), (h * 0.95, 0.06)], "redrock-far", 48.0, 0.07, 0.06, h * 0.06, lean=(at[0] * -0.12, at[2] * -0.12))
        moved(m, k, at)
    f = decimated(m, "peak.far", 130, ["redrock-far"], 48.0)
    return m, f


def stake():
    """An iron stake, 3.4 m: a twisted square bar in a riveted shoe, a collar with embers glowing in it, a forged
    leaf-shaped tip and four hooked barbs."""
    m = Mesh("stake", "an iron stake with a barbed tip")
    m.tone = grounded(0.5, 0.65)
    m.bevel((-0.17, -0.3, -0.17), (0.17, 0.14, 0.17), 0.04, "iron", IRON, "y")
    n = 9
    for k in range(n):  # the twist
        y0, y1 = 0.14 + 2.2 * k / n, 0.14 + 2.2 * (k + 1) / n
        t0, t1 = 0.35 * k, 0.35 * (k + 1)
        r0, r1 = 0.115 - 0.004 * k, 0.115 - 0.004 * (k + 1)
        for q in range(4):
            a, b = math.pi / 2 * q, math.pi / 2 * (q + 1)
            p = lambda r_, y, t: (r_ * math.cos(t), y, r_ * math.sin(t))  # noqa: E731
            o = (math.cos((a + b) / 2 + t0), 0, math.sin((a + b) / 2 + t0))
            m.face([p(r0, y0, a + t0), p(r0, y0, b + t0), p(r1, y1, b + t1)], o, material="iron", scale=IRON)
            m.face([p(r0, y0, a + t0), p(r1, y1, b + t1), p(r1, y1, a + t1)], o, material="iron", scale=IRON)
    m.lathe([(0.07, 2.3), (0.2, 2.34), (0.22, 2.4), (0.2, 2.42)], 8, "iron", IRON)
    m.lathe([(0.17, 2.4), (0.17, 2.56)], 8, "ember", IRON)
    m.lathe([(0.2, 2.54), (0.22, 2.56), (0.2, 2.62), (0.07, 2.68)], 8, "iron", IRON)
    m.lathe([(0.06, 2.64), (0.075, 2.76), (0.17, 2.94), (0.1, 3.18), (0.0, 3.4)], 4, "iron", IRON, smooth=False)
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        c, s = math.cos(a), math.sin(a)
        m.tube([(0.04 * c, 2.72, 0.04 * s), (0.2 * c, 2.86, 0.2 * s), (0.33 * c, 2.78, 0.33 * s), (0.37 * c, 2.62, 0.37 * s)], [0.035, 0.035, 0.025, 0.0], 4, "iron", IRON)
    f = Mesh("stake.far", "far version")
    f.lathe([(0.13, -0.3), (0.08, 2.6), (0.15, 2.9), (0.0, 3.4)], 4, "iron", IRON, smooth=False)
    f.lathe([(0.2, 2.38), (0.2, 2.58)], 4, "ember", IRON, smooth=False)
    return m, f


def boulder():
    """A boulder of red rock (Hell's ground is strewn with them): split along flat planes, a broken-off slab leaning on
    it and shards at its foot."""
    m = Mesh("boulder", "a jagged boulder of red rock")
    m.tone = grounded(0.8, 0.6, 0.7, base=-0.2)
    m.rock((0.05, 0.62, 0), (1.62, 1.35, 1.36), 192, 2, 0.05, "redrock", 4.0, floor=-0.4, flats=9)
    m.rock((-1.15, 0.25, 0.75), (0.62, 0.72, 0.5), 191, 1, 0.12, "redrock", 4.0, floor=-0.4, flats=4)
    m.rock((1.25, 0.08, -0.85), (0.42, 0.32, 0.36), 195, 0, 0.2, "redrock", 4.0, floor=-0.3)
    m.rock((0.9, 0.05, 1.15), (0.26, 0.22, 0.3), 196, 0, 0.2, "redrock", 4.0, floor=-0.3)
    f = decimated(m, "boulder.far", 64, ["redrock"], 4.0, least=0.9)
    return m, f


ALL = {
    "boulder": boulder,
    "dead-tree": dead_tree, "fire-cage": fire_cage, "brick-hut": brick_hut, "bone-arch": bone_arch, "mesa": mesa,
    "peak": peak, "stake": stake,
}
