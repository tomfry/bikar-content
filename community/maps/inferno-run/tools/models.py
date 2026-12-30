"""Inferno Run's fortress, its hall of pillars, the lava falls and the tech base's street furniture (version 6: rebuilt
as solid construction). All new shapes made for Bikar, as OBJ (AGENTS.md, "Models"): metres, +x away from the road (for
things placed along it), +y up, the front towards -z. Each returns its full version and, for anything placed many times
or seen from far off, a far version.

The look is the 90s one, hard pixels and a small palette, on models built the way the real things are: walls with a
battered foot, a string course and coped merlons; iron made of bars that meet; edges chamfered where they'd catch the
light. The dark at a wall's foot and under its eaves is in the vertex colours (`Mesh.tone`)."""

import math

from kit import Mesh, decimated, grounded, rng, unit

BRICK = 4.0   # keep-brick.png: 128 px over 4 m, half a metre to a brick
IRON = 1.0    # forged-iron.png: 64 px a metre


def rune(m, c, n, w, i, up=(0, 1, 0)):
    """One of the six burning runes (runes, a cell 21 x 32 px) on a plate `w` wide and half as tall again."""
    u, v = (i % 3) * 21 / 64, 0.5 if i < 3 else 0.0
    m.panel(c, n, w, w * 1.5, "runes", ((u, v), (u + 21 / 64, v + 0.5)), up)


def fire_cards(m, base, width, height, cards=3):
    """A fire: the flame sprite (fire.png) on crossed cards standing on `base`, seen from both sides."""
    x, y, z = base
    for k in range(cards):
        a = math.pi * k / cards + 0.2
        s = 1.0 if k == 0 else 0.84
        dx, dz = math.cos(a) * width / 2 * s, math.sin(a) * width / 2 * s
        a0, a1 = (0.02, 0.98) if k % 2 == 0 else (0.98, 0.02)  # just inside the picture, so its foot never shows at the tips
        uv = [(a0, 0.02), (a1, 0.02), (a1, 0.97), (a0, 0.97)]
        m.face([(x - dx, y, z - dz), (x + dx, y, z + dz), (x + dx, y + height * s, z + dz), (x - dx, y + height * s, z - dz)],
               (dz, 0, -dx), uv, "fire")


def coals(m, c, r, seed, n=7):
    """A heap of glowing coals, `r` across, at `c`."""
    q = rng(seed)
    for k in range(n):
        a = 2 * math.pi * k / (n - 1) if k else 0
        d = r * 0.62 if k else 0
        s = r * q.uniform(0.3, 0.42)
        m.rock((c[0] + d * math.cos(a), c[1] + (0 if k else r * 0.12), c[2] + d * math.sin(a)), (s, s * 0.8, s), seed + k, 0, 0.2,
               "ember" if k % 3 else "socket", 1.0, flats=0)


def merlon(m, lo, hi, cap=0.24, over=0.1, skip="y"):
    """A block of battlement with a stone coping."""
    m.bevel(lo, (hi[0], hi[1] - cap, hi[2]), 0.05, "brick", BRICK, skip + "Y")
    m.bevel((lo[0] - over, hi[1] - cap, lo[2] - over), (hi[0] + over, hi[1], hi[2] + over), 0.07, "basalt", 2.0)


# MARK: The fortress

def rampart():
    """The tall inner wall: 12 m of it, a battered foot, a stone string course, coped battlements over a wall walk,
    arrow slits lit from behind and a stepped buttress with a burning rune in a stone frame. A bent segment."""
    m = Mesh("rampart", "the fortress's tall wall, 12 m, battlements and a rune-plated buttress, bent along the road")
    m.tone = grounded(3.5, 0.5, soot=(5.5, 9.5, 0.82))
    m.extrude([(-0.35, -2.5), (-0.35, 0.8, "basalt"), (0, 1.25), (0, 7.2, "basalt"), (-0.3, 7.5, "basalt"), (-0.3, 7.85, "basalt"),
               (-0.24, 7.85), (-0.24, 8.4), (0.5, 8.4), (0.5, 7.9, "basalt"), (2.3, 7.9), (2.3, 8.6, "basalt"), (2.6, 8.6), (2.6, -2.5)],
              12, 2, "brick", BRICK, caps=False)
    for z, o in ((0, -1), (12, 1)):
        m.face([(-0.35, -2.5, z), (2.6, -2.5, z), (2.6, 0.8, z), (-0.35, 0.8, z)], (0, 0, o), material="brick", scale=BRICK)
        m.face([(-0.35, 0.8, z), (0, 0.8, z), (0, 1.25, z)], (0, 0, o), material="basalt")
        m.face([(0, 7.2, z), (0, 7.85, z), (-0.3, 7.85, z), (-0.3, 7.5, z)], (0, 0, o), material="basalt")
        m.face([(0, 0.8, z), (2.6, 0.8, z), (2.6, 7.9, z), (0, 7.9, z)], (0, 0, o), material="brick", scale=BRICK)
        m.face([(-0.24, 7.85, z), (0.5, 7.85, z), (0.5, 8.4, z), (-0.24, 8.4, z)], (0, 0, o), material="brick", scale=BRICK)
        m.face([(2.3, 7.9, z), (2.6, 7.9, z), (2.6, 8.6, z), (2.3, 8.6, z)], (0, 0, o), material="brick", scale=BRICK)
    for k in range(4):
        merlon(m, (-0.24, 8.4, 0.7 + 3 * k), (0.5, 9.55, 2.3 + 3 * k))
    # Corbels under the string course.
    for k in range(12):
        if k not in (5, 6):
            m.bevel((-0.24, 6.85, k + 0.34), (0, 7.3, k + 0.66), 0.06, "basalt", 2.0, "XY")
    # Arrow slits in stone frames, a light behind them.
    for z in (2.0, 10.0):
        slit(m, (0, 4.3, z), (-1, 0, 0), 0.22, 1.7)
    # The buttress: a plinth, a shaft, a weathered cap.
    m.bevel((-1.1, -2.5, 4.7), (0, 1.0, 7.3), 0.12, "basalt", 2.0, "Xy")
    m.bevel((-0.8, 1.0, 5.0), (0, 5.9, 7.0), 0.08, "brick", BRICK, "XyY")
    m.bevel((-0.95, 5.9, 4.85), (0, 6.2, 7.15), 0.06, "basalt", 2.0, "X")
    m.face([(-0.8, 6.2, 5.0), (-0.8, 6.2, 7.0), (0, 7.0, 7.0), (0, 7.0, 5.0)], (-1, 1, 0), material="basalt")
    for z, o in ((5.0, -1), (7.0, 1)):
        m.face([(-0.8, 6.2, z), (0, 6.2, z), (0, 7.0, z)], (0, 0, o), material="brick", scale=BRICK)
    framed_rune(m, (-0.8, 3.5, 6.0), (-1, 0, 0), 1.2, 0)
    f = Mesh("rampart.far", "far version")
    f.tone = grounded(3.5, 0.5, soot=(5.5, 9.5, 0.82))
    f.extrude([(-0.3, -2.5), (-0.3, 0.9), (0, 1.2), (0, 7.2, "basalt"), (-0.3, 7.5, "basalt"), (-0.3, 7.9), (-0.24, 8.4), (0.5, 8.4),
               (2.6, 8.4), (2.6, -2.5)], 12, 6, "brick", BRICK)
    for k in range(4):
        f.box((-0.24, 8.4, 0.7 + 3 * k), (0.5, 9.55, 2.3 + 3 * k), "brick", BRICK, "xXYzZ")
    f.box((-0.8, -2.5, 5), (0, 6.6, 7), "brick", BRICK, "xYzZ")
    rune(f, (-0.86, 3.5, 6.0), (-1, 0, 0), 1.2, 0)
    return m, f


def around(c, n):
    """A place in front of a wall: a function of (right, up, out) from `c` on a wall facing `n`."""
    r = (n[2], 0, -n[0])
    return lambda a, b, o: (c[0] + r[0] * a + n[0] * o, c[1] + b, c[2] + r[2] * a + n[2] * o)


def bar(m, at, a0, a1, b0, b1, o0, o1, bevel=0.05, material="basalt", scale=2.0, skip=True):
    """A chamfered block set against a wall, in that wall's own (right, up, out)."""
    p, q = at(a0, b0, o0), at(a1, b1, o1)
    lo, hi = tuple(min(x, y) for x, y in zip(p, q)), tuple(max(x, y) for x, y in zip(p, q))
    d = tuple(x - y for x, y in zip(at(0, 0, 0), at(0, 0, 1)))
    s = "".join(c for c, i, v in (("X", 0, 1), ("x", 0, -1), ("Z", 2, 1), ("z", 2, -1)) if abs(d[i] - v) < 1e-6)
    m.bevel(lo, hi, bevel, material, scale, s if skip else "")


def slit(m, c, n, w, h):
    """An arrow slit: a stone frame standing off the wall, the light deep inside it."""
    at = around(c, n)
    for s in (-1, 1):
        bar(m, at, s * w / 2, s * (w / 2 + 0.24), -h / 2, h / 2, 0, 0.14)
    bar(m, at, -w / 2 - 0.36, w / 2 + 0.36, h / 2, h / 2 + 0.26, 0, 0.2)
    bar(m, at, -w / 2 - 0.36, w / 2 + 0.36, -h / 2 - 0.2, -h / 2, 0, 0.24)
    m.panel(at(0, 0, 0.02), n, w, h, "ember")


def framed_rune(m, c, n, w, i):
    """A burning rune sunk in a frame of black stone."""
    at = around(c, n)
    h = w * 1.5
    rune(m, at(0, 0, 0.03), n, w, i)
    for s in (-1, 1):
        bar(m, at, s * w / 2, s * (w / 2 + 0.18), -h / 2 - 0.18, h / 2 + 0.18, 0, 0.12, 0.04)
        bar(m, at, -w / 2, w / 2, s * h / 2, s * (h / 2 + 0.18), 0, 0.12, 0.04)


def tower():
    """A wall tower: round, 18 m, on a battered stone foot, banded with stone, a corbelled fighting top with coped
    merlons, burning slits towards the road, a fire in an iron basket on top."""
    m = Mesh("tower", "a round wall tower with burning slits and a fire on its top")
    m.tone = grounded(5.0, 0.5, soot=(9.0, 17.8, 0.8))
    N = 16
    m.lathe([(5.1, -3, "basalt"), (5.1, 0.3, "basalt"), (4.62, 1.5, "brick"), (4.42, 7.0, "basalt"), (4.58, 7.1, "basalt"), (4.58, 7.5, "basalt"),
             (4.42, 7.6, "brick"), (4.2, 14.75)], N, "brick", BRICK, wrap=7)
    for k in range(N):  # corbels
        a = 2 * math.pi * k / N
        x, z = math.cos(a), math.sin(a)
        m.beam((4.1 * x, 13.6, 4.1 * z), (5.15 * x, 14.75, 5.15 * z), 0.5, 0.55, "basalt", 2.0)
    m.lathe([(4.15, 14.7, "basalt"), (5.3, 14.7, "basalt"), (5.3, 15.1, "brick"), (5.22, 15.1, "brick"), (5.22, 16.4, "brick"), (4.6, 16.4, "brick"),
             (4.6, 15.5, "basalt"), (0.01, 15.5)], N, "brick", BRICK, wrap=8, crease=30)
    for k in range(8):
        a = 2 * math.pi * (k + 0.5) / 8
        wedge(m, a, 0.23, 4.6, 5.22, 16.4, 17.55, "brick", BRICK)
        wedge(m, a, 0.25, 4.5, 5.32, 17.55, 17.8, "basalt", 2.0)
    for y in (3.4, 9.4, 12.0):
        r = 4.62 - (y - 1.5) * 0.034 + 0.02
        slit(m, (-r, y + 0.9, 0), (-1, 0, 0), 0.4, 1.6)
    # The fire basket.
    m.lathe([(0.5, 15.5), (0.35, 16.0), (0.5, 16.3), (1.25, 16.9), (1.35, 17.1), (1.2, 17.1), (0.9, 16.85)], 10, "iron", IRON)
    coals(m, (0, 16.95, 0), 1.0, 40)
    fire_cards(m, (0, 16.7, 0), 2.7, 3.0)
    m.halo((0, 17.8, 0), 9, "halo-fire")
    f = Mesh("tower.far", "far version")
    f.tone = grounded(5.0, 0.5, soot=(9.0, 17.8, 0.8))
    f.lathe([(5.1, -3), (4.62, 1.5), (4.2, 14.2, "basalt"), (5.25, 14.9, "brick"), (5.25, 17.0, "basalt"), (0.01, 17.0)], 8, "brick", BRICK, wrap=8)
    for y in (3.4, 9.4, 12.0):
        f.panel((-4.75, y + 0.9, 0), (-1, 0, 0), 0.4, 1.6, "ember")
    fire_cards(f, (0, 16.7, 0), 2.7, 3.0, 2)
    f.halo((0, 17.8, 0), 9, "halo-fire")
    return m, f


def wedge(m, a, half, r0, r1, y0, y1, material, scale):
    """A block cut to a ring's curve: `half` the angle it covers either side of `a`, between two radii and heights."""
    m.use(material)
    p = lambda r, t, y: (r * math.cos(a + t), y, r * math.sin(a + t))  # noqa: E731
    o = (math.cos(a), 0, math.sin(a))
    side = (-math.sin(a), 0, math.cos(a))
    for (ta, tb) in ((-half, 0), (0, half)):
        m.face([p(r1, ta, y0), p(r1, tb, y0), p(r1, tb, y1), p(r1, ta, y1)], o, scale=scale)
        m.face([p(r0, ta, y1), p(r0, tb, y1), p(r1, tb, y1), p(r1, ta, y1)], (0, 1, 0), scale=scale, tints=[1.15] * 4)
        m.face([p(r0, ta, y0), p(r0, tb, y0), p(r1, tb, y0), p(r1, ta, y0)], (0, -1, 0), scale=scale)
    m.face([p(r0, -half, y0), p(r0, half, y0), p(r0, half, y1), p(r0, -half, y1)], tuple(-x for x in o), scale=scale)
    for s in (-1, 1):
        m.face([p(r0, s * half, y0), p(r1, s * half, y0), p(r1, s * half, y1), p(r0, s * half, y1)], tuple(s * x for x in side), scale=scale)


def gate_tower():
    """One of the gatehouse's two towers: square, 21 m, stone quoins up its corners, a battered foot, a corbelled top
    with coped merlons, and a tall barred window burning in each side."""
    m = Mesh("gate-tower", "a square gate tower with overhanging battlements and burning windows")
    m.tone = grounded(5.0, 0.5, soot=(10.0, 21.0, 0.8))
    m.box((-3.5, 1.2, -3.5), (3.5, 17.4, 3.5), "brick", BRICK, "xXzZ")
    m.box((-3.85, -3, -3.85), (3.85, 0.7, 3.85), "basalt", 2.0, "xXzZ")
    sides = [((0, 0, -3.5), (0, 0, -1)), ((0, 0, 3.5), (0, 0, 1)), ((-3.5, 0, 0), (-1, 0, 0)), ((3.5, 0, 0), (1, 0, 0))]
    for c, n in sides:
        at = around(c, n)
        m.face([at(-3.85, 0.7, 0.35), at(3.85, 0.7, 0.35), at(3.5, 1.2, 0), at(-3.5, 1.2, 0)], (n[0], 1, n[2]), material="basalt")
        bar(m, at, -3.56, 3.56, 8.2, 8.6, -0.02, 0.16, 0.06)
        for k in range(7):  # corbels
            x = -3.0 + k
            q = [at(x - 0.22, 17.0, 0), at(x + 0.22, 17.0, 0), at(x + 0.22, 18.0, 0.7), at(x - 0.22, 18.0, 0.7)]
            m.face(q, (n[0], -1, n[2]), material="basalt")
            for s in (-1, 1):
                r = (n[2] * s, 0, -n[0] * s)
                m.face([at(x + 0.22 * s, 17.0, 0), at(x + 0.22 * s, 18.0, 0.7), at(x + 0.22 * s, 18.0, 0)], r, material="basalt")
        # The window: a stone frame and sill, a glow, an iron grid before it.
        # On the front and the back it's flush with the wall: the gatehouse hangs its banners 12 cm before it.
        d = 0.05 if n[2] else 1
        for s in (-1, 1):
            bar(m, at, s * 0.7, s * 1.08, 11.0, 14.0, 0, max(0.045, 0.2 * d), *(() if d == 1 else (0.01,)))
        bar(m, at, -1.25, 1.25, 14.0, 14.45, 0, max(0.05, 0.3 * d), *(() if d == 1 else (0.01,)))
        bar(m, at, -1.3, 1.3, 10.7, 11.0, 0, max(0.05, 0.36 * d), *(() if d == 1 else (0.01,)))
        m.panel(at(0, 12.5, 0.02), n, 1.4, 3.0, "ember")
        for a in (-0.35, 0, 0.35):
            m.beam(at(a, 11.0, 0.1 if d == 1 else 0.02), at(a, 14.0, 0.1 if d == 1 else 0.02), 0.07 if d == 1 else 0.05, material="iron")
        for b in (11.75, 12.5, 13.25):
            m.beam(at(-0.7, b, 0.11 if d == 1 else 0.022), at(0.7, b, 0.11 if d == 1 else 0.022), 0.07 if d == 1 else 0.05, material="iron")
        slit(m, at(0, 5.0, 0), n, 0.3, 1.8)
    for sx in (-1, 1):  # quoins, long and short
        for sz in (-1, 1):
            for k in range(8):
                y = 1.3 + 2 * k
                if 8.0 < y + 0.8 and y < 8.7:
                    continue
                lx, lz = (0.95, 0.6) if k % 2 else (0.6, 0.95)
                xs, zs = sorted((sx * 3.56, sx * (3.56 - lx))), sorted((sz * 3.56, sz * (3.56 - lz)))
                m.box((xs[0], y, zs[0]), (xs[1], y + 0.95, zs[1]), "basalt", 2.0, ("X" if sx > 0 else "x") + ("Z" if sz > 0 else "z") + "Yy")
    m.bevel((-4.25, 18.0, -4.25), (4.25, 18.4, 4.25), 0.08, "basalt", 2.0)
    m.box((-4.2, 18.4, -4.2), (4.2, 19.6, 4.2), "brick", BRICK, "xXYzZ")
    for i in range(4):
        t = -4.2 + i * 2.4
        for (x0, z0, x1, z1) in ((t, -4.2, t + 1.2, -3.4), (t, 3.4, t + 1.2, 4.2), (-4.2, t, -3.4, t + 1.2), (3.4, t, 4.2, t + 1.2)):
            if i in (0, 3) and abs(z0) < 4.3 and x1 - x0 < 1 and (i in (0, 3)):
                continue
            merlon(m, (x0, 19.6, z0), (x1, 21.0, z1), over=0.06)
    f = Mesh("gate-tower.far", "far version")
    f.tone = grounded(5.0, 0.5, soot=(10.0, 21.0, 0.8))
    f.box((-3.85, -3, -3.85), (3.85, 0.9, 3.85), "basalt", 2.0, "xXYzZ")
    f.box((-3.5, 0.9, -3.5), (3.5, 17.8, 3.5), "brick", BRICK, "xXzZ")
    f.box((-4.2, 17.8, -4.2), (4.2, 19.6, 4.2), "brick", BRICK, "xXyYzZ")
    for x in (-4.2, -0.6, 3.0):
        for z in (-4.2, 3.4):
            f.box((x, 19.6, z), (x + 1.2, 21.0, z + 0.8), "brick", BRICK, "xXYzZ")
    for c, n in sides:
        f.panel(around(c, n)(0, 12.5, 0.04), n, 1.4, 3.0, "ember")
    return m, f


def gate_arch():
    """The gate across the road: a deep lintel on stone corbels, burning runes framed on both faces, a coped parapet,
    and the portcullis raised into it, its spiked bars hanging over the road at 8.4 m."""
    m = Mesh("gate-arch", "the gatehouse's lintel over the road, runes burning on both faces, the portcullis raised")
    m.tone = grounded(0, 1.0, 0.6)
    m.box((-8.2, 9.9, -2.6), (8.2, 12.8, 2.6), "brick", BRICK, "zZxX")
    m.bevel((-8.2, 9.5, -2.75), (8.2, 9.9, -0.45), 0.08, "basalt", 2.0, "xX")
    m.bevel((-8.2, 9.5, 0.45), (8.2, 9.9, 2.75), 0.08, "basalt", 2.0, "xX")
    m.face([(-8.2, 9.9, -0.5), (8.2, 9.9, -0.5), (8.2, 9.9, 0.5), (-8.2, 9.9, 0.5)], (0, -1, 0), material="socket")
    for z0, z1 in ((-2.8, -1.9), (1.9, 2.8)):
        m.bevel((-8.2, 12.7, z0), (8.2, 13.0, z1), 0.07, "basalt", 2.0, "xX")
    m.box((-8.2, 12.8, -1.9), (8.2, 12.9, 1.9), "basalt", 2.0, "Y")
    for side in (-1, 1):
        z = 2.6 * side
        for k, x in enumerate((-5.6, -3.4, -1.2, 1.2, 3.4, 5.6)):
            framed_rune(m, (x, 11.3, z), (0, 0, side), 1.25, k if side < 0 else 5 - k)
        for x in (-7.4, 7.4):  # corbels where it meets the towers
            for k in range(3):
                xs = sorted((x + math.copysign(0.8, x), x - math.copysign(0.1 + 0.35 * k, x) + math.copysign(0.6, x)))
                m.bevel((xs[0], 8.3 + 0.4 * k, min(z, z - side * 1.6)), (xs[1], 8.7 + 0.4 * k, max(z, z - side * 1.6)), 0.05, "basalt", 2.0, "")
    for i in range(7):
        x = -7.6 + i * 2.33
        for z0, z1 in ((-2.6, -1.95), (1.95, 2.6)):
            merlon(m, (x, 13.0, z0), (x + 1.2, 14.2, z1), over=0.06)
    # The portcullis: flat bars, two rails, a spike on each.
    for i in range(15):
        x = -7.0 + i
        m.beam((x, 8.85, 0), (x, 9.9, 0), 0.16, 0.12, "iron")
        m.lathe([(0.001, 8.4), (0.13, 8.72), (0.08, 8.86)], 4, "iron", IRON, (x, 0), smooth=False)
    for y, z in ((9.05, 0.1), (9.05, -0.1), (9.6, 0.1), (9.6, -0.1)):
        m.beam((-7.3, y, z), (7.3, y, z), 0.16, 0.07, "iron")
    f = Mesh("gate-arch.far", "far version")
    f.tone = grounded(0, 1.0, 0.6)
    f.box((-8.2, 9.5, -2.7), (8.2, 13.0, 2.7), "brick", BRICK, "yYzZ")
    for i in range(7):
        x = -7.6 + i * 2.33
        for z0, z1 in ((-2.6, -1.95), (1.95, 2.6)):
            f.box((x, 13.0, z0), (x + 1.2, 14.2, z1), "brick", BRICK, "xXYzZ")
    for side in (-1, 1):
        for k, x in enumerate((-5.6, -3.4, -1.2, 1.2, 3.4, 5.6)):
            rune(f, (x, 11.3, 2.74 * side), (0, 0, side), 1.25, k if side < 0 else 5 - k)
    f.box((-7.3, 8.5, -0.1), (7.3, 9.5, 0.1), "iron", IRON, "yzZ")
    return m, f


def wall_banner():
    """A banner hanging from an iron rod on two brackets: the fortress's crest, the cloth falling in folds."""
    m = Mesh("wall-banner", "a hanging banner with the fortress's crest")
    # It hangs a hand off a wall behind it (the gatehouse) or before it (the ramparts): all but its brackets within 6 cm.
    m.tube([(-1.42, 6.08, 0), (1.42, 6.08, 0)], 0.045, 8, "iron", IRON)
    for s in (-1, 1):
        m.ball((1.46 * s, 6.08, 0), (0.1, 0.1, 0.06), "iron", 8, 4)
        m.tube([(1.24 * s, 6.08, 0), (1.24 * s, 6.12, 0.1), (1.24 * s, 5.85, 0.12)], 0.035, 5, "iron", IRON)
        m.bevel((1.24 * s - 0.09, 5.72, 0.08), (1.24 * s + 0.09, 6.22, 0.13), 0.02, "iron", IRON)
    nu, nv = 10, 5

    def at(i, j):
        u, v = i / nu, j / nv
        fall = 1 - v
        z = (0.044 * math.sin(u * 4 * math.pi + 0.6) + 0.014 * math.sin(u * 9 + fall * 4)) * (0.25 + 0.75 * fall)
        return (1.15 - 2.3 * u, 1.2 + 4.9 * v, z)

    def lit(i, j):
        return 0.86 + 0.24 * math.cos(i / nu * 4 * math.pi + 0.6)

    m.sheet(at, nu, nv, (0, 0, -1), "banner", uv=lambda i, j: (i / nu, j / nv), smooth=True, tint=lit)
    return m, None


def brazier():
    """An iron fire basket on three bowed legs: a riveted bowl with a rolled rim, a ring bracing the legs, clawed feet,
    coals and flame."""
    m = Mesh("brazier", "an iron fire basket on three legs, burning")
    m.tone = grounded(0.8, 0.6, 0.8)
    for k in range(3):
        a = 2 * math.pi * k / 3 + 0.5
        c, s = math.cos(a), math.sin(a)
        path = [(0.66, 0.05), (0.52, 0.2), (0.34, 0.7), (0.32, 1.1), (0.46, 1.5)]
        m.tube([(r * c, y, r * s) for r, y in path], [0.04, 0.055, 0.05, 0.05, 0.05], 6, "iron", IRON)
        m.bevel((0.64 * c - 0.1, 0, 0.64 * s - 0.1), (0.64 * c + 0.1, 0.07, 0.64 * s + 0.1), 0.025, "iron", IRON, "y")
    ring = [(0.36 * math.cos(2 * math.pi * k / 12), 0.62, 0.36 * math.sin(2 * math.pi * k / 12)) for k in range(13)]
    m.tube(ring, 0.03, 5, "iron", IRON)
    m.lathe([(0.0, 1.34), (0.3, 1.38), (0.52, 1.52), (0.68, 1.76), (0.71, 1.86), (0.745, 1.88), (0.745, 1.95), (0.68, 1.95), (0.6, 1.78)],
            14, "iron", IRON, wrap=4)
    for k in range(10):  # rivets round the bowl
        a = 2 * math.pi * k / 10
        m.beam((0.6 * math.cos(a), 1.68, 0.6 * math.sin(a)), (0.76 * math.cos(a), 1.76, 0.76 * math.sin(a)), 0.05, 0.05, "iron", caps=True)
    coals(m, (0, 1.82, 0), 0.6, 60)
    fire_cards(m, (0, 1.78, 0), 1.25, 1.46)
    m.halo((0, 2.5, 0), 4.5, "halo-fire")
    f = Mesh("brazier.far", "far version")
    for k in range(3):
        a = 2 * math.pi * k / 3 + 0.5
        f.beam((0.64 * math.cos(a), 0, 0.64 * math.sin(a)), (0.36 * math.cos(a), 1.5, 0.36 * math.sin(a)), 0.1, material="iron")
    f.lathe([(0.2, 1.36), (0.74, 1.94)], 6, "iron", IRON)
    f.lathe([(0.74, 1.93), (0.0, 1.95)], 6, "ember")
    fire_cards(f, (0, 1.78, 0), 1.25, 1.46, 2)
    f.halo((0, 2.5, 0), 4.5, "halo-fire")
    return m, f


# MARK: The hall of pillars

def pillar():
    """One of the Hall of Pillars' pillars: 10.4 m, a stepped plinth, a shaft with its corners cut back, a burning band
    of runes between black mouldings, and a capital that steps out to carry the roof."""
    m = Mesh("pillar", "a square pillar with a band of burning runes")
    m.tone = grounded(2.6, 0.55, 0.7, soot=(6.0, 10.4, 0.8))
    m.bevel((-1.3, -1.5, -1.3), (1.3, 0.55, 1.3), 0.12, "bonestone", 2.0, "y")
    m.bevel((-1.08, 0.55, -1.08), (1.08, 1.05, 1.08), 0.14, "bonestone", 2.0, "y")

    def shaft(y0, y1, h=0.8, cut=0.18):
        c = [(-h + cut, -h), (h - cut, -h), (h, -h + cut), (h, h - cut), (h - cut, h), (-h + cut, h), (-h, h - cut), (-h, -h + cut)]
        for k in range(8):
            a, b = c[k], c[(k + 1) % 8]
            m.face([(a[0], y0, a[1]), (b[0], y0, b[1]), (b[0], y1, b[1]), (a[0], y1, a[1])], (a[0] + b[0], 0, a[1] + b[1]),
                   material="bonestone", tints=[1.12] * 4 if k % 2 else None)

    shaft(1.05, 3.35)
    shaft(3.55, 5.25, 0.76, 0.1)
    shaft(5.45, 8.9)
    for y in (3.35, 5.25):
        m.bevel((-0.92, y, -0.92), (0.92, y + 0.2, 0.92), 0.07, "basalt", 2.0)
    for k, n in enumerate(((0, 0, -1), (1, 0, 0), (0, 0, 1), (-1, 0, 0))):
        rune(m, (n[0] * 0.775, 4.4, n[2] * 0.775), n, 1.08, k)
    m.bevel((-0.92, 8.75, -0.92), (0.92, 9.0, 0.92), 0.07, "bonestone", 2.0)
    for n in ((0, 0, -1), (1, 0, 0), (0, 0, 1), (-1, 0, 0)):
        at = around((0, 0, 0), n)
        m.face([at(-0.8, 9.0, 0.8), at(0.8, 9.0, 0.8), at(1.18, 9.6, 1.18), at(-1.18, 9.6, 1.18)], (n[0], -0.6, n[2]), material="bonestone")
    m.bevel((-1.25, 9.6, -1.25), (1.25, 10.4, 1.25), 0.1, "bonestone", 2.0)
    f = Mesh("pillar.far", "far version")
    f.tone = grounded(2.6, 0.55, 0.7, soot=(6.0, 10.4, 0.8))
    f.box((-1.3, -1.5, -1.3), (1.3, 0.9, 1.3), "bonestone", 2.0, "xXYzZ")
    f.box((-0.8, 0.9, -0.8), (0.8, 9.3, 0.8), "bonestone", 2.0, "xXzZ")
    f.box((-1.25, 9.3, -1.25), (1.25, 10.4, 1.25), "bonestone", 2.0, "xXyzZ")
    for k, n in enumerate(((0, 0, -1), (1, 0, 0), (0, 0, 1), (-1, 0, 0))):
        rune(f, (n[0] * 0.83, 4.4, n[2] * 0.83), n, 1.08, k)
    return m, f


def hall_roof():
    """The hall's roof: 14 m of it, brick coffers 20 m across between black stone ribs and purlins, an iron lantern
    ring at each crossing, a stepped cornice down both edges, spikes along the ridge. Bent along the road."""
    m = Mesh("hall-roof", "the Hall of Pillars' roof, 20 m across and 14 m long, bent along the road")
    m.tone = lambda p, n: 0.62 if n[1] < -0.5 else (0.8 if p[1] < 10.5 else 0.96)
    for k in range(7):
        z0, z1 = k * 2, (k + 1) * 2
        m.box((-10.6, 10.5, z0), (10.6, 11.4, z1), "brick", BRICK, "yY")
    for s in (-1, 1):
        p = [(10.6, 9.9), (10.8, 9.9), (11.0, 10.1), (11.0, 10.9), (11.15, 11.05), (11.15, 11.6), (10.6, 11.6), (10.6, 11.35)]
        p = [(-x, y) for x, y in p] if s < 0 else [(x, y) for x, y in p][::-1]
        m.extrude(p, 14, 2, "basalt", 2.0)
        m.box((min(10.0 * s, 10.6 * s), 10.0, 0), (max(10.0 * s, 10.6 * s), 10.5, 14), "basalt", 2.0, "yxXzZ")
        for x in (3.4, 6.8):  # purlins
            m.extrude([(s * x - 0.2, 10.5), (s * x - 0.2, 10.2), (s * x - 0.1, 10.1), (s * x + 0.1, 10.1), (s * x + 0.2, 10.2), (s * x + 0.2, 10.5)][::-1],
                      14, 2, "basalt", 2.0, caps=False)
    for z in (0.0, 7.0):  # ribs, chamfered along their soffits
        pts = [(z, 10.5), (z, 9.85), (z + 0.2, 9.65), (z + 0.8, 9.65), (z + 1.0, 9.85), (z + 1.0, 10.5)]
        for (za, ya), (zb, yb) in zip(pts, pts[1:]):
            for x0, x1 in ((-10.0, 0), (0, 10.0)):
                m.face([(x0, ya, za), (x1, ya, za), (x1, yb, zb), (x0, yb, zb)], (0, -(zb - za) - 1e-6, (yb - ya)), material="basalt")
    for x in (-3.4, 3.4):  # lanterns under the ribs
        ring = [(x + 0.42 * math.cos(2 * math.pi * k / 10), 9.95 - 0.02, 3.9 + 0.42 * math.sin(2 * math.pi * k / 10)) for k in range(11)]
        m.tube(ring, 0.05, 5, "iron", IRON)
        m.lathe([(0.3, 9.86), (0.0, 9.82)][::-1], 8, "ember", 1.0, (x, 3.9))
    for k in range(7):
        z = k * 2 + 0.6
        m.lathe([(0.34, 11.4), (0.3, 11.55), (0.2, 11.7), (0.0, 13.2)], 6, "iron", IRON, (0, z))
    f = Mesh("hall-roof.far", "far version")
    f.tone = m.tone
    f.box((-11.1, 10.4, 0), (11.1, 11.5, 14), "brick", BRICK, "yYxXzZ")
    for k in range(7):  # the spikes along its ridge
        f.lathe([(0.3, 11.45), (0.0, 13.2)], 3, "iron", IRON, (0, k * 2 + 0.6), smooth=False)
    for z in (0.0, 7.0):
        f.box((-10, 9.7, z), (10, 10.4, z + 1), "basalt", 2.0, "yzZ")
    return m, f


# MARK: The Molten Stair

def crag_face(seed, x0, x1, y0, y1, nx, ny, depth, jag, slope):
    """A cliff's surface: a grid of points (x, y, how far back), blocky: columns and beds stepping in and out."""
    r = rng(seed)
    col = [r.uniform(-1, 1) for _ in range(nx + 1)]
    bed = [r.uniform(-1, 1) for _ in range(ny + 1)]
    g = {}
    for i in range(nx + 1):
        for j in range(ny + 1):
            t = j / ny
            inner = 0 < i < nx
            x = x0 + (x1 - x0) * i / nx + (r.uniform(-0.3, 0.3) * (x1 - x0) / nx if inner else 0)
            y = y0 + (y1 - y0) * t + (r.uniform(-0.28, 0.28) * (y1 - y0) / ny if 0 < j < ny else 0)
            g[i, j] = (x, y, depth + slope * t + jag * (0.55 * col[i] + 0.35 * bed[j] + r.uniform(-0.45, 0.45)))
    return g


def lava_fall():
    """A crag of Hell's rock 30 m high: broken columns and ledges, a gully worn down its face where the lava pours over
    its lip into a burning pool ringed with boulders, seams of magma in the joints."""
    m = Mesh("lava-fall", "a crag of lava rock, lava pouring over its lip into a burning pool")
    m.tone = grounded(8.0, 0.55, 0.7)
    r = rng(5)
    nx, ny = 14, 8
    top = [r.uniform(28.5, 32) for _ in range(nx + 1)]
    for i in range(6, 9):
        top[i] = 27.2
    g = crag_face(5, -17, 17, -4, 1, nx, ny, -6.0, 1.5, 1.6)

    def front(i, j):
        x, y, z = g[i, j]
        y = -4 + (top[i] + 4) * ((y + 4) / 5)
        if j == ny:
            y = top[i]
        k = max(0.0, 1 - abs(x) / 6.6)            # the gully the fall runs in
        z = max(z, -7.4) if k == 0 else -6.1 + 1.0 * min(1, k * 3)
        edge = min(1.0, (17 - abs(x)) / 3)        # and the corners rounded off
        return (x * (1 if j < ny - 1 else 0.96), y, z + (1 - edge) * 2.6)

    m.sheet(front, nx, ny, (0, 0.1, -1), "cliff", scale=8.0)
    for s in (-1, 1):  # its flanks and its back
        i = 0 if s < 0 else nx
        h = crag_face(7 + s, 0, 1, 0, 1, 4, ny, 17.0, 1.4, -1.6)

        def flank(a, j, s=s, i=i, h=h):
            p = front(i, j)
            if a == 0:
                return p
            z = p[2] + (6.0 - p[2]) * a / 4
            return (s * (h[a, j][2] - (1.2 if a == 4 else 0)), p[1], z)

        m.sheet(flank, 4, ny, (s, 0.1, 0), "cliff", scale=8.0)
        for a in range(4):  # the top, falling back
            p, q = flank(a, ny), flank(a + 1, ny)
            m.face([p, q, (s * 4, 30.2, 1.5)], (0, 1, 0), material="cliff", scale=8.0)
    back = [flank(4, j, -1, 0, crag_face(6, 0, 1, 0, 1, 4, ny, 17.0, 1.4, -1.6)) for j in range(ny + 1)]
    ahead = [flank(4, j, 1, nx, crag_face(8, 0, 1, 0, 1, 4, ny, 17.0, 1.4, -1.6)) for j in range(ny + 1)]
    bk = {}
    flank_end = {-1: back[ny], 1: ahead[ny]}
    for i in range(7):
        for j in range(ny + 1):
            a, b, t = back[j], ahead[j], i / 6
            in_ = 0 < i < 6
            y = a[1] + (b[1] - a[1]) * t
            bk[i, j] = (a[0] + (b[0] - a[0]) * t, (y if j < ny else (y if not in_ else 29.4 + r.uniform(-0.8, 0.8))), 6.0 + (r.uniform(0.2, 2.2) if in_ else 0))
    m.sheet(lambda i, j: bk[i, j], 6, ny, (0, 0, 1), "cliff", scale=8.0)
    for i in range(6):
        m.face([bk[i, ny], bk[i + 1, ny], (0, 30.2, 1.5)], (0, 1, 0), material="cliff", scale=8.0)
    for i in range(nx):
        p, q = front(i, ny), front(i + 1, ny)
        s = -1 if p[0] + q[0] < 0 else 1
        m.face([p, q, (s * 4, 30.2, 1.5)], (0, 1, 0), material="cliff", scale=8.0)
    for s in (-1, 1):
        m.face([(s * 4, 30.2, 1.5), (0, 30.2, 1.5), flank_end[s]], (0, 1, 0), material="cliff", scale=8.0)
    # The channel it comes down on top, the fall itself in three widening sheets, and the pool.
    m.face([(-3.6, 27.5, -5.2), (3.6, 27.5, -5.2), (2.6, 30.35, 1.2), (-2.6, 30.35, 1.2)], (0, 1, 0), material="lava", scale=4.0)
    rows = [(27.5, 3.6, -5.2), (26.8, 3.9, -6.3), (14.0, 4.4, -6.5), (0.4, 5.0, -6.9)]
    for (ya, wa, za), (yb, wb, zb) in zip(rows, rows[1:]):
        for s in (-1, 1):
            m.face([(0, ya, za - 0.25), (s * wa, ya, za), (s * wb, yb, zb), (0, yb, zb - 0.25)], (0, 0.1, -1), material="falls",
                   uvs=[(0.5, ya / 8), (0.5 + s * wa / 8, ya / 8), (0.5 + s * wb / 8, yb / 8), (0.5, yb / 8)])
    ring = []
    n = 14
    for k in range(n):
        a = math.pi * (1 + k / (n - 1))
        ring.append((9.0 * math.cos(a) * r.uniform(0.92, 1.0), -7.0 + 9.0 * math.sin(a) * r.uniform(0.9, 1.0)))
    ring = [(9.0, -5.5)] + ring[::-1] + [(-9.0, -5.5)]
    m.fan([(x, 0.28, z) for x, z in ring], (0, 1, 0), 4.0, "lava")
    for k, (x, z) in enumerate(ring[1:-1]):
        d = r.uniform(0.75, 1.25)
        m.rock((x * 1.03, 0.1, -7 + (z + 7) * 1.03), (d * 1.15, d * 0.95, d), 300 + k, 1 if k % 3 == 0 else 0, 0.16, "cliff", 8.0, floor=-0.5, flats=2)
    for k, (x, y, z, d) in enumerate(((-6.0, 0.6, -7.2, 1.7), (6.2, 0.5, -7.4, 1.9), (-11, 0.3, -7.4, 1.6), (12.5, 0.2, -7.0, 1.8), (-15.0, 0, -5.4, 1.5))):
        m.rock((x, y, z), (d * 1.2, d, d), 330 + k, 1, 0.16, "cliff", 8.0, floor=-0.8)
    # Seams of magma: zigzag cracks lying in the face.
    for (i, j0, j1) in ((2, 1, 5), (11, 2, 6), (4, 3, 7), (13, 0, 4)):
        m.seam([front(i, j) for j in range(j0, j1 + 1)], (0, 0, -1), 0.6, 0.12)
    m.halo((0, 3.0, -11), 14, "halo-fire")
    m.halo((0, 26, -7), 8, "halo-fire")
    f = Mesh("lava-fall.far", "far version")
    f.tone = grounded(8.0, 0.55, 0.7)
    decimated(m, "", 130, ["cliff"], 8.0, least=2.6, into=f)
    f.face([(-3.6, 27.5, -5.2), (3.6, 27.5, -5.2), (2.6, 30.35, 1.2), (-2.6, 30.35, 1.2)], (0, 1, 0), material="lava", scale=4.0)
    f.face([(-5, 0.4, -7.1), (5, 0.4, -7.1), (3.8, 27.4, -6.4), (-3.8, 27.4, -6.4)], (0, 0, -1), material="falls")
    f.fan([(x, 0.28, z) for x, z in ring[::2] + [ring[-1]]], (0, 1, 0), 4.0, "lava")
    f.halo((0, 3.0, -11), 14, "halo-fire")
    return m, f


def obelisk():
    """A rune obelisk: a stepped plinth and a tapering black needle 11.4 m tall with its arrises cut back, runes
    burning down all four faces between raised borders."""
    m = Mesh("obelisk", "a tapering needle of black stone with burning runes")
    m.tone = grounded(2.5, 0.6, 0.7)
    m.bevel((-1.6, -1.2, -1.6), (1.6, 0.4, 1.6), 0.12, "basalt", 2.0, "y")
    m.bevel((-1.25, 0.4, -1.25), (1.25, 0.8, 1.25), 0.1, "basalt", 2.0, "y")
    H0, H1 = 0.8, 9.6
    half = lambda y: 0.86 + (0.54 - 0.86) * (y - H0) / (H1 - H0)  # noqa: E731
    cut = 0.1
    for k, n in enumerate(((0, 0, -1), (1, 0, 0), (0, 0, 1), (-1, 0, 0))):
        at = around((0, 0, 0), n)
        h0, h1 = half(H0), half(H1)
        m.face([at(-h0 + cut, H0, h0), at(h0 - cut, H0, h0), at(h1 - cut, H1, h1), at(-h1 + cut, H1, h1)], n, material="basalt")
        m.face([at(h0 - cut, H0, h0), at(h0, H0, h0 - cut), at(h1, H1, h1 - cut), at(h1 - cut, H1, h1)],
               (n[0] + n[2], 0, n[2] - n[0]), material="basalt", tints=[1.35] * 4)
        m.face([at(-h1 - 0.08, H1, h1 + 0.08), at(h1 + 0.08, H1, h1 + 0.08), at(h1 + 0.08, H1 + 0.22, h1 + 0.08), at(-h1 - 0.08, H1 + 0.22, h1 + 0.08)], n, material="basalt", tints=[1.2] * 4)
        m.face([at(-h1 - 0.08, H1 + 0.22, h1 + 0.08), at(h1 + 0.08, H1 + 0.22, h1 + 0.08), at(0, 11.4, 0)], (n[0], 0.5, n[2]), material="basalt")
        m.face([at(-h1 - 0.08, H1, h1 + 0.08), at(h1 + 0.08, H1, h1 + 0.08), at(h1, H1, h1), at(-h1, H1, h1)], (0, -1, 0), material="basalt")
        lean = (h0 - h1) / (H1 - H0)
        up = unit((-n[0] * lean, 1, -n[2] * lean))
        nn = unit((n[0], lean, n[2]))
        for j in range(4):  # four runes up each face, smaller as it narrows
            y = 2.5 + 1.8 * j
            w = 0.98 - 0.09 * j
            c = at(0, y, half(y) + 0.02)
            rune(m, c, nn, w, (k + j * 2 + (j > 2)) % 6, up)
        for s in (-1, 1):  # the borders either side of them
            a, b = at(s * (half(1.5) - 0.17), 1.5, half(1.5) + 0.02), at(s * (half(9.4) - 0.13), 9.4, half(9.4) + 0.02)
            m.beam(a, b, 0.1, 0.1, "basalt", 2.0, up=n)
        for y in (1.5, 9.35):
            m.beam(at(-half(y) + 0.13, y, half(y) + 0.02), at(half(y) - 0.13, y, half(y) + 0.02), 0.12, 0.1, "basalt", 2.0)
    f = Mesh("obelisk.far", "far version")
    f.tone = grounded(2.5, 0.6, 0.7)
    f.box((-1.6, -1.2, -1.6), (1.6, 0.6, 1.6), "basalt", 2.0, "xXYzZ")
    f.lathe([(1.2, 0.6), (0.78, 9.7), (0.0, 11.4)], 4, "basalt", 2.0, turn=45, smooth=False, wrap=4)
    for k, n in enumerate(((0, 0, -1), (1, 0, 0), (0, 0, 1), (-1, 0, 0))):
        at = around((0, 0, 0), n)
        f.face([at(-0.45, 1.6, 0.86), at(0.45, 1.6, 0.86), at(0.34, 8.0, 0.65), at(-0.34, 8.0, 0.65)], n,
               [(0, 0), (21 / 64, 0), (21 / 64, 1), (0, 1)], "runes")
    return m, f


def lava_boulder():
    """A boulder of lava rock split into plates, the magma it's still hot with glowing in the cracks between them."""
    m = Mesh("lava-boulder", "a jagged lava-rock boulder with glowing seams")
    m.tone = grounded(0.9, 0.6, 0.65, base=-0.3)
    from kit import cross, dot, icosphere, sub
    r = rng(17)
    v, faces = icosphere(1)
    # Its plates: the 12 corners of an icosahedron and its 30 edges' middles, each a cell of the ball.
    size = (1.34, 0.93, 1.18)
    knock = [r.uniform(0.86, 1.1) for _ in v]
    at = lambda p, k=1.0: (p[0] * size[0] * k, p[1] * size[1] * k + 0.55, p[2] * size[2] * k)  # noqa: E731
    m.use("lava")
    for (a, b, c) in faces:
        tri = [at(v[a], 0.86), at(v[b], 0.86), at(v[c], 0.86)]
        m.face(tri, tuple(sum(p[i] for p in tri) / 3 - (0.55 if i == 1 else 0) for i in range(3)), scale=2.0)
    cent = [unit(tuple(v[a][i] + v[b][i] + v[c][i] for i in range(3))) for a, b, c in faces]
    for k, p in enumerate(v):
        around_ = [cent[i] for i, f_ in enumerate(faces) if k in f_]
        e = unit(cross(p, (0.3, 1, 0.2)))
        g = cross(p, e)
        around_.sort(key=lambda q: math.atan2(dot(q, g), dot(q, e)))
        gap = 0.1 if (k * 7) % 5 else 0.24
        rim = [unit(tuple(q[i] + (p[i] - q[i]) * gap for i in range(3))) for q in around_]
        hi = [at(tuple(q[i] + (p[i] - q[i]) * 0.16 for i in range(3)), knock[k]) for q in rim]
        lo = [at(q, 0.84) for q in rim]
        out = sub(at(p), at((0, 0, 0)))
        top = at(p, knock[k] * 1.06)
        n = len(rim)
        for i in range(n):
            j = (i + 1) % n
            m.face([hi[i], hi[j], top], out, material="cliff", scale=4.0)
            mid = tuple((hi[i][q] + hi[j][q]) / 2 - at(p)[q] for q in range(3))
            m.face([lo[i], lo[j], hi[j], hi[i]], mid, material="cliff", scale=4.0, tints=[0.5, 0.5, 1.1, 1.1])
    f = Mesh("lava-boulder.far", "far version")
    f.tone = grounded(0.9, 0.6, 0.65, base=-0.3)
    v0, f0 = icosphere(0)
    for i, (a, b, c) in enumerate(f0):
        tri = [at(v0[a], 1.04), at(v0[b], 1.04), at(v0[c], 1.04)]
        f.face(tri, tuple(sum(p[q] for p in tri) / 3 - (0.55 if q == 1 else 0) for q in range(3)), material="cliff", scale=4.0)
    e = [(p, q) for (a, b, c) in f0 for p, q in ((a, b), (b, c), (c, a)) if p < q]
    for (a, b) in e[::3]:
        p, q = at(v0[a], 1.05), at(v0[b], 1.05)
        o = tuple((p[i] + q[i]) / 2 - (0.55 if i == 1 else 0) for i in range(3))
        s = unit(cross(sub(q, p), o))
        o = unit(o)
        mid = tuple((p[i] + q[i]) / 2 + o[i] * 0.1 for i in range(3))
        f.face([p, tuple(mid[i] + s[i] * 0.08 for i in range(3)), q, tuple(mid[i] - s[i] * 0.08 for i in range(3))], o, material="lava")
    return m, f


# MARK: The tech base

def barrier():
    """A crash barrier, 6 m, bent along the road: the stepped concrete-barrier section in striped steel, a scuffed
    kerb, an iron cap rail, a joint strap and amber markers. Its ends match, so a run of them is one barrier."""
    m = Mesh("barrier", "a hazard-striped crash barrier, 6 m, bent along the road")
    m.tone = grounded(0.45, 0.6)
    side = [(-0.36, 0, "iron"), (-0.36, 0.12, "hazard"), (-0.22, 0.42, "hazard"), (-0.15, 0.9, "iron")]
    cap = [(-0.2, 0.9, "iron"), (-0.2, 0.97, "iron"), (-0.17, 1.0, "iron"), (0.17, 1.0, "iron"), (0.2, 0.97, "iron"), (0.2, 0.9, "iron")]
    prof = side + cap + [(0.15, 0.9, "hazard"), (0.22, 0.42, "hazard"), (0.36, 0.12, "iron"), (0.36, 0)]
    m.extrude(prof, 6, 2, "iron", 1.0)
    # The stripes laid afresh: slanting back the same way on both sides, the picture 1.5 m high and long.
    for s in (-1, 1):  # straps over the joints between plates, and markers
        for z in (1.9, 3.9):
            m.face([(s * 0.37, 0.13, z), (s * 0.37, 0.13, z + 0.2), (s * 0.235, 0.43, z + 0.2), (s * 0.235, 0.43, z)], (s, 0.5, 0), material="iron", scale=1.0)
            m.face([(s * 0.235, 0.43, z), (s * 0.235, 0.43, z + 0.2), (s * 0.165, 0.9, z + 0.2), (s * 0.165, 0.9, z)], (s, 0.1, 0), material="iron", scale=1.0)
        for z in (1.0, 5.0):
            m.bevel((min(s * 0.15, s * 0.24), 0.68, z - 0.09), (max(s * 0.15, s * 0.24), 0.78, z + 0.09), 0.02, "lamp-amber", 1.0, "X" if s < 0 else "x")
    f = Mesh("barrier.far", "far version")
    f.tone = grounded(0.45, 0.6)
    f.extrude([(-0.36, 0), (-0.22, 0.42), (-0.17, 1.0, "iron"), (0.17, 1.0), (0.22, 0.42), (0.36, 0)], 6, 6, "hazard", 1.0)
    return m, f


def flange(m, x, y, z, r, axis_len=0.1, material="iron", sides=12):
    """A pipe's bolted flange, a ring round it at z."""
    m.tube([(x, y, z - axis_len / 2), (x, y, z + axis_len / 2)], r, sides, material, IRON, caps=(True, True))


def pipes():
    """Three rusted pipes on iron trestles, 10 m, bent along the road: bolted flanges, saddles where they rest, a valve
    with a handwheel and a lit gauge box on the second trestle."""
    m = Mesh("pipes", "rusted pipes on trestles, 10 m, bent along the road")
    m.tone = grounded(0.7, 0.65, 0.65)
    P = ((0.5, 0.95, 0.42, 14), (1.5, 1.0, 0.5, 14), (1.0, 2.05, 0.32, 12))
    for (cx, cy, rad, n) in P:
        m.tube([(cx, cy, k * 2.5) for k in range(5)], rad, n, "rustpipe", 2.0)
        for z in (2.6, 7.6):
            flange(m, cx, cy, z - 0.07, rad + 0.09, 0.1, sides=n)
            flange(m, cx, cy, z + 0.07, rad + 0.09, 0.1, sides=n)
    for z in (0.75, 5.75):
        for x in (0.0, 2.1):
            m.beam((x, 0, z), (x, 2.5, z), 0.16, 0.16, "iron")
            m.bevel((x - 0.18, 0, z - 0.18), (x + 0.18, 0.06, z + 0.18), 0.02, "iron", IRON, "y")
        for y in (0.42, 1.62, 2.45):
            m.beam((-0.08, y, z), (2.18, y, z), 0.14, 0.12, "iron", caps=True)
        m.beam((0.05, 0.5, z), (2.05, 1.55, z), 0.07, 0.05, "iron")
    # The valve on the top pipe, and the gauge box.
    m.tube([(1.0, 2.3, 4.2), (1.0, 2.62, 4.2)], [0.16, 0.12], 8, "iron", IRON)
    ring = [(1.0 + 0.3 * math.cos(2 * math.pi * k / 12), 2.66, 4.2 + 0.3 * math.sin(2 * math.pi * k / 12)) for k in range(13)]
    m.tube(ring, 0.035, 5, "hazard", 1.0)
    for a in (0, math.pi / 2):
        m.beam((1.0 - 0.3 * math.cos(a), 2.66, 4.2 - 0.3 * math.sin(a)), (1.0 + 0.3 * math.cos(a), 2.66, 4.2 + 0.3 * math.sin(a)), 0.05, material="iron")
    m.bevel((-0.25, 1.15, 5.45), (-0.08, 1.85, 6.05), 0.03, "iron", IRON)
    m.panel((-0.255, 1.4, 5.75), (-1, 0, 0), 0.44, 0.4, "controls")
    m.panel((-0.256, 1.72, 5.75), (-1, 0, 0), 0.4, 0.12, "lamp-green")
    f = Mesh("pipes.far", "far version")
    f.tone = grounded(0.7, 0.65, 0.65)
    for (cx, cy, rad, n) in P:
        f.tube([(cx, cy, 0), (cx, cy, 10)], rad, 6, "rustpipe", 2.0)
    for z in (0.75, 5.75):
        f.box((-0.08, 0, z - 0.08), (0.08, 2.5, z + 0.08), "iron", IRON, "xXzZ")
        f.box((2.02, 0, z - 0.08), (2.18, 2.5, z + 0.08), "iron", IRON, "xXzZ")
    return m, f


def console():
    """A control desk facing the road (-x): a kick space under it, a sloping keyboard deck, dials and switches, two lit
    screens in a hooded cabinet, a lamp strip, a grille and cables at its back."""
    m = Mesh("console", "a control desk with lit screens, facing the road")
    m.tone = grounded(0.5, 0.6, 0.6)
    Z = 1.3
    # The body: a section swept across it, between two end plates that stand proud.
    prof = [(-0.3, 0), (-0.3, 0.72), (-0.5, 0.82), (-0.5, 0.95), (0.18, 1.2), (0.18, 1.42), (0.3, 2.42), (0.6, 2.5), (0.6, 0)]
    mats = ["iron", "iron", "plate", "plate", "plate", "plate", "plate", "plate"]
    m.extrude([(x, y, mats[min(i, 7)]) for i, (x, y) in enumerate(prof)], 2 * Z - 0.16, 1.2, "plate", 2.0, caps=False, z0=-Z + 0.08)
    for s in (-1, 1):
        z0, z1 = sorted((s * (Z - 0.1), s * Z))
        big = [(-0.34, 0), (-0.34, 0.7), (-0.55, 0.8), (-0.55, 1.0), (0.1, 1.24), (0.12, 1.4), (0.24, 2.52), (0.62, 2.6), (0.62, 0)]
        for (a, b) in zip(big, big[1:]):
            m.face([(a[0], a[1], z0), (a[0], a[1], z1), (b[0], b[1], z1), (b[0], b[1], z0)], (-(b[1] - a[1]), b[0] - a[0], 0), material="iron", scale=IRON, tints=[1.15] * 4)
        for z, o in ((z0, -1), (z1, 1)):  # its sides, in two convex pieces
            m.face([(-0.34, 0, z), (0.62, 0, z), (0.62, 1.24, z), (0.1, 1.24, z), (-0.55, 1.0, z), (-0.55, 0.8, z), (-0.34, 0.7, z)], (0, 0, o), material="iron", scale=IRON)
            m.face([(0.1, 1.24, z), (0.62, 1.24, z), (0.62, 2.6, z), (0.24, 2.52, z), (0.12, 1.4, z)], (0, 0, o), material="iron", scale=IRON)
    # On the deck: a panel of dials either side of a lit read-out.
    slope = unit((-0.25, 0.68, 0))
    upx = unit((0.68, 0.25, 0))
    on = lambda t, o=0.012: (-0.5 + 0.68 * t + slope[0] * o, 0.95 + 0.25 * t + slope[1] * o)  # noqa: E731
    x, y = on(0.5)
    for z in (-0.84, 0.84):
        m.panel((x, y, z), slope, 0.62, 0.56, "controls", up=upx)
    m.panel((x, y, 0), slope, 0.9, 0.5, "monitor", ((0, 0), (0.5, 0.5)), up=upx)
    for (z0, z1) in ((-0.5, -0.45), (0.45, 0.5)):
        a, b = on(0.08, 0.015), on(0.92, 0.015)
        m.beam((a[0], a[1], (z0 + z1) / 2), (b[0], b[1], (z0 + z1) / 2), 0.05, 0.03, "iron", up=slope)
    # The screens, in frames on the cabinet's leaning face.
    lean = unit((-1.0, 0.12, 0))
    up2 = unit((0.12, 1.0, 0))
    for z, uv in ((-0.56, ((0, 0.5), (0.5, 1))), (0.56, ((0.5, 0.0), (1, 1)))):
        c = (0.24 + lean[0] * 0.012, 1.92, z)
        m.panel(c, lean, 0.98, 0.72, "monitor", uv, up=up2)
        for s in (-1, 1):
            m.beam((c[0] - 0.052, 1.52, z + s * 0.52), (c[0] + 0.045, 2.32, z + s * 0.52), 0.07, 0.07, "iron")
            m.beam((c[0] + s * 0.046, 1.92 + s * 0.39, z - 0.55), (c[0] + s * 0.046, 1.92 + s * 0.39, z + 0.55), 0.07, 0.07, "iron")
    m.panel((0.175, 1.31, 0), (-1, 0, 0), 2.2, 0.08, "lamp-amber")
    m.panel((-0.305, 0.36, 0), (-1, 0, 0), 2.2, 0.5, "grille")
    m.panel((0.605, 1.3, 0), (1, 0, 0), 1.4, 1.2, "grille")
    for z in (-0.9, 0.9):
        m.tube([(0.62, 1.9, z), (0.72, 1.7, z), (0.72, 0.6, z * 0.9), (0.66, 0.05, z * 0.8)], 0.045, 6, "socket", 1.0)
    f = Mesh("console.far", "far version")
    f.tone = m.tone
    f.extrude([(-0.4, 0), (-0.5, 0.95), (0.18, 1.2, "plate"), (0.3, 2.5), (0.6, 2.5), (0.6, 0)], 2 * Z, 2 * Z, "plate", 2.0, z0=-Z)
    f.panel((0.2, 1.9, 0), lean, 2.1, 0.72, "monitor", ((0, 0.5), (1, 1)), up=up2)
    f.panel((x, y + 0.01, 0), slope, 2.2, 0.5, "monitor", ((0, 0), (1, 0.5)), up=upx)
    return m, f


def switch():
    """A switch box on a post facing the road (-x): a base plate, a conduit up the post, a hooded striped box, a big
    lit lever in its slot and two lamps in collars."""
    m = Mesh("switch", "a switch box on a post, its lever and lamps lit, facing the road")
    m.tone = grounded(0.4, 0.6, 0.65)
    m.bevel((-0.26, 0, -0.26), (0.26, 0.07, 0.26), 0.025, "iron", IRON, "y")
    m.tube([(0, 0.07, 0), (0, 1.22, 0)], 0.09, 10, "iron", IRON)
    m.lathe([(0.17, 0.07), (0.1, 0.2)], 10, "iron", IRON)
    m.tube([(0.14, 0.07, 0.16), (0.14, 0.9, 0.16), (0.1, 1.25, 0.16)], 0.03, 6, "rustpipe", 1.0)
    m.bevel((-0.2, 1.2, -0.55), (0.2, 2.3, 0.55), 0.05, "plate", 2.0)
    m.extrude([(-0.36, 2.28), (-0.34, 2.36), (0.0, 2.46), (0.24, 2.42), (0.24, 2.3), (-0.2, 2.3), (-0.36, 2.28)], 1.2, 1.2, "iron", IRON, z0=-0.6)
    m.bevel((-0.24, 1.3, -0.45), (-0.2, 2.2, 0.45), 0.02, "hazard", 1.4, "X")
    m.bevel((-0.27, 1.38, -0.17), (-0.24, 1.98, 0.17), 0.015, "iron", IRON, "X")
    m.beam((-0.26, 1.6, 0), (-0.335, 1.86, 0), 0.07, 0.07, "iron")
    m.tube([(-0.335, 1.86, -0.12), (-0.335, 1.86, 0.12)], 0.055, 8, "lamp-green", caps=(True, True))
    m.panel((-0.275, 1.52, 0), (-1, 0, 0), 0.12, 0.22, "socket")
    for z, mat in ((0.3, "lamp-red"), (-0.3, "lamp-green")):
        m.tube([(-0.24, 2.06, z), (-0.27, 2.06, z)], 0.075, 10, "iron", IRON, caps=(False, True))
        m.ball((-0.275, 2.06, z), (0.045, 0.055, 0.055), mat, 8, 4)
    m.halo((-0.5, 1.75, 0), 1.6, "halo-green")
    return m, None


def bulkhead():
    """A tech-base block 16 m wide and 10 m high (the road's on its -x side): buttressed plate walls on a dark plinth, a
    parapet, a great door half open on a lit bay in a striped frame, a lit window strip, roof plant and a warning lamp."""
    m = Mesh("bulkhead", "a plated block with a half-open sliding door facing the road")
    m.tone = grounded(2.4, 0.55, 0.65)
    # The walls, the front one round the door's bay (4.4 m wide, 6.4 m high, 2 m deep).
    m.box((0.35, 0.6, -8), (10, 9.2, 8), "plate", 4.0, "XzZ")
    for (z0, z1, y0, y1) in ((-8, -2.2, 0.6, 9.2), (2.2, 8, 0.6, 9.2), (-2.2, 2.2, 6.4, 9.2)):
        m.box((0.35, y0, z0), (0.36, y1, z1), "plate", 4.0, "x")
    m.box((0.1, -1.5, -8.2), (10.2, 0.6, -2.2), "plate-dark", 2.0, "xXYzZ")
    m.box((0.1, -1.5, 2.2), (10.2, 0.6, 8.2), "plate-dark", 2.0, "xXYzZ")
    m.box((3.2, -1.5, -2.2), (10.2, 0.6, 2.2), "plate-dark", 2.0, "X")
    m.bevel((0.05, 9.2, -8.3), (10.2, 10.0, 8.3), 0.12, "plate-dark", 4.0)
    m.box((0.6, 10.0, -7.8), (9.6, 10.02, 7.8), "plate-roof", 4.0, "Y")
    for s in (-1, 1):  # buttresses up the front, and pilasters down the sides
        for z in (5.6 * s, 7.75 * s):
            m.bevel((-0.15, -1.5, z - 0.35), (0.4, 7.6, z + 0.35), 0.1, "plate-dark", 2.0, "Xy")
            m.face([(-0.15, 7.6, z - 0.35), (-0.15, 7.6, z + 0.35), (0.35, 8.5, z + 0.35), (0.35, 8.5, z - 0.35)], (-1, 0.5, 0), material="plate-dark")
            for o in (-1, 1):
                m.face([(-0.15, 7.6, z + 0.35 * o), (0.35, 7.6, z + 0.35 * o), (0.35, 8.5, z + 0.35 * o)], (0, 0, o), material="plate-dark")
        for x in (2.4, 5.2, 8.0):
            m.bevel((x - 0.3, -1.5, min(s * 7.9, s * 8.35)), (x + 0.3, 9.2, max(s * 7.9, s * 8.35)), 0.08, "plate-dark", 2.0, ("z" if s > 0 else "Z") + "yY")
        # A lit window strip in each half of the front, barred.
        z = 3.95 * s
        m.panel((0.33, 7.9, z), (-1, 0, 0), 2.0, 0.6, "light-panel", ((0, 0), (1, 0.5)))
        at = around((0.35, 7.9, z), (-1, 0, 0))
        for t in (-1, 1):
            bar(m, at, -1.15, 1.15, t * 0.3, t * 0.44, 0, 0.16, 0.03, "iron", IRON)
            bar(m, at, t * 1.0, t * 1.15, -0.3, 0.3, 0, 0.16, 0.03, "iron", IRON)
        # A ladder's length of pipe and a vent on the flank facing the road.
        m.panel((0.33, 3.0, 4.55 * s * 0.999), (-1, 0, 0), 1.1, 1.1, "grille")
        m.panel((0.34, 3.0, 4.55 * s * 0.999), (-1, 0, 0), 1.0, 1.0, "socket")
    # The bay: its walls, floor, ceiling and lit back.
    for s in (-1, 1):
        m.box((0.35, 0, 2.2 * s - 0.005), (2.4, 6.4, 2.2 * s + 0.005), "plate-dark", 2.0, "Z" if s < 0 else "z")
    m.face([(0.1, 6.4, -2.2), (2.4, 6.4, -2.2), (2.4, 6.4, 2.2), (0.1, 6.4, 2.2)], (0, -1, 0), material="plate-dark")
    m.face([(0, 0.05, -2.2), (2.4, 0.05, -2.2), (2.4, 0.05, 2.2), (0, 0.05, 2.2)], (0, 1, 0), material="plate-dark")
    m.panel((2.4, 3.2, 0), (-1, 0, 0), 4.4, 6.4, "socket")
    m.panel((2.38, 3.1, 0), (-1, 0, 0), 2.8, 5.0, "lamp-door")
    for z in (-0.7, 0, 0.7):
        m.beam((2.3, 0.05, z), (2.3, 6.3, z), 0.14, material="iron")
    for y in (1.8, 3.6, 5.2):
        m.beam((2.3, y, -2.2), (2.3, y, 2.2), 0.14, material="iron")
    # The two leaves drawn half back, ribbed, their leading edges striped; the rail they hang from; the frame.
    for s in (-1, 1):
        z0, z1 = sorted((s * 1.45, s * 4.15))
        m.bevel((-0.2, 0.05, z0), (0.05, 6.5, z1), 0.05, "door-plate", 2.0, "Y")
        for y in (1.3, 3.0, 4.7):
            m.bevel((-0.3, y, z0 + 0.1), (-0.2, y + 0.3, z1 - 0.1), 0.05, "iron", IRON, "X")
        e = sorted((s * 1.45, s * 1.75))
        m.box((-0.215, 0.05, e[0]), (-0.21, 6.5, e[1]), "hazard", 1.4, "x")
        j = sorted((s * 4.2, s * 4.85))
        m.bevel((-0.5, 0, j[0]), (0.35, 6.6, j[1]), 0.08, "hazard", 1.4, "XyY")
    m.bevel((-0.5, 6.6, -4.85), (0.35, 7.25, 4.85), 0.08, "hazard", 1.4, "X")
    m.bevel((-0.62, 7.6, -0.55), (0.35, 7.72, 0.55), 0.03, "iron", IRON, "X")
    m.tube([(-0.35, 7.72, 0), (-0.35, 8.1, 0), (-0.35, 8.22, 0)], [0.24, 0.22, 0.1], 10, "lamp-red", caps=(False, True))
    m.halo((-1.0, 7.9, 0), 3.5, "halo-red")
    # On the roof: a vent stack, an air plant and pipes between them.
    m.bevel((5.2, 10.0, -5.5), (8.6, 11.2, -1.8), 0.1, "plate-dark", 2.0, "y")
    m.panel((5.19, 10.6, -3.65), (-1, 0, 0), 2.4, 0.9, "grille")
    m.lathe([(0.6, 10.0), (0.6, 11.0), (0.85, 11.05), (0.85, 11.4), (0.0, 11.5)], 12, "iron", IRON, (6.5, 4.0))
    m.tube([(6.8, 10.5, -1.8), (6.8, 10.5, 3.4)], 0.2, 8, "rustpipe", 2.0)
    f = Mesh("bulkhead.far", "far version")
    f.tone = m.tone
    f.box((0.35, 0.6, -8), (10, 9.2, 8), "plate", 4.0, "xXzZ")
    f.box((0.1, -1.5, -8.2), (10.2, 0.6, 8.2), "plate-dark", 4.0, "xXYzZ")
    f.box((0.05, 9.2, -8.3), (10.2, 10, 8.3), "plate-dark", 4.0, "xXyYzZ")
    for s in (-1, 1):
        f.box((-0.15, -1.5, s * 7.75 - 0.35), (0.35, 8.2, s * 7.75 + 0.35), "plate-dark", 2.0, "xYzZ")
        j = sorted((s * 1.45, s * 4.85))
        f.box((-0.3, 0, j[0]), (0.35, 6.6, j[1]), "door-plate", 2.0, "xzZ")
    f.box((-0.5, 6.6, -4.85), (0.35, 7.25, 4.85), "hazard", 1.4, "xyYzZ")
    f.box((5.2, 10.0, -5.5), (8.6, 11.2, -1.8), "plate-dark", 2.0, "xXYzZ")
    f.lathe([(0.75, 10.0), (0.75, 11.5), (0.0, 11.5)], 5, "iron", IRON, (6.5, 4.0), smooth=False)
    f.panel((0.3, 3.2, 0), (-1, 0, 0), 2.9, 6.4, "lamp-door")
    return m, f


def vent():
    """A floor vent, 3.2 m square: a chamfered iron kerb, bars across its mouth, the heat of what's below glowing
    through them and out of the slots in its sides."""
    m = Mesh("vent", "a grated floor vent glowing from below")
    m.tone = grounded(0.5, 0.65, 0.7)
    c, h = 0.07, 0.6

    def ring(r, y):  # the kerb's outline at a level, its corners cut back
        q = 0.1 if r > 1.4 else 0.0
        return [(-r, y, r - q), (-r, y, q - r), (q - r, y, -r), (r - q, y, -r), (r, y, q - r), (r, y, r - q), (r - q, y, r), (q - r, y, r)]

    rings = [ring(1.6, -0.3), ring(1.6, h - c), ring(1.6 - c, h), ring(1.3 + c, h), ring(1.3, h - c), ring(1.3, 0.15)]
    for j, (a, b) in enumerate(zip(rings, rings[1:])):
        for i in range(8):
            k = (i + 1) % 8
            mx, mz = (a[i][0] + a[k][0]) / 2, (a[i][2] + a[k][2]) / 2
            m.face([a[i], a[k], b[k], b[i]], [(mx, 0, mz), (mx, 1, mz), (0, 1, 0), (-mx, 2, -mz), (-mx, 0, -mz)][j], material="iron", scale=IRON)
    for s in (-1, 1):
        for z in (-0.9, -0.3, 0.3, 0.9):
            m.panel((s * 1.605, 0.27, z), (s, 0, 0), 0.42, 0.16, "ember")
            m.panel((z, 0.27, s * 1.605), (0, 0, s), 0.42, 0.16, "ember")
    m.box((-1.3, 0.1, -1.3), (1.3, 0.2, 1.3), "lava", 2.6, "Y")
    for k in range(9):
        m.bevel((-1.2 + 0.3 * k - 0.05, 0.42, -1.3), (-1.2 + 0.3 * k + 0.05, 0.54, 1.3), 0.02, "iron", IRON, "zZ")
    for z in (-0.65, 0, 0.65):
        m.beam((-1.3, 0.44, z), (1.3, 0.44, z), 0.08, 0.08, "iron")
    m.halo((0, 1.2, 0), 5, "halo-red")
    return m, None


def chimney():
    """A smoke stack of the furnaces under the keep, 25 m: a stepped foot, a tapering brick shaft hooped with iron, a
    flared stone crown glowing at its mouth, rungs up one side, and a crack with the fire showing through."""
    m = Mesh("chimney", "a black stone stack glowing at its mouth")
    m.tone = grounded(5.0, 0.5, 0.65, soot=(12, 23.5, 0.6))
    m.lathe([(2.6, -2, "basalt"), (2.6, 1.0, "basalt"), (2.45, 1.3, "basalt"), (2.45, 2.0, "basalt"), (2.15, 2.4, "brick"), (1.62, 21.0, "basalt"),
             (1.72, 21.2, "basalt"), (2.05, 22.0, "basalt"), (2.05, 23.2, "basalt"), (1.95, 23.5, "basalt"), (1.55, 23.5, "basalt"), (1.45, 23.0, "lava"), (0.0, 23.05)],
            14, "brick", BRICK, wrap=4, crease=25)
    for y in (6.0, 10.0, 14.0, 18.0):
        r = 2.15 - (y - 2.4) * 0.0285
        m.lathe([(r + 0.01, y - 0.14), (r + 0.09, y - 0.1), (r + 0.09, y + 0.1), (r + 0.01, y + 0.14)], 14, "iron", IRON)
    for k in range(24):
        y = 2.8 + 0.75 * k
        r = 2.15 - (y - 2.4) * 0.0285
        m.tube([(-r + 0.02, y, -0.22), (-r - 0.16, y, -0.22), (-r - 0.16, y, 0.22), (-r + 0.02, y, 0.22)], 0.025, 4, "iron", IRON)
    pts = [(0.0, 7.4), (0.16, 8.2), (-0.1, 9.0), (0.12, 9.6), (0.02, 10.4), (0.2, 11.4), (0.05, 12.2)]
    on = [((2.17 - (y - 2.4) * 0.0285) * math.sin(t), y, -(2.17 - (y - 2.4) * 0.0285) * math.cos(t)) for t, y in pts]
    m.seam(on, lambda p: (p[0], 0, p[2]), 0.34, 0.04)
    m.halo((0, 24.5, 0), 10, "halo-fire")
    f = Mesh("chimney.far", "far version")
    f.tone = m.tone
    f.lathe([(2.6, -2, "basalt"), (2.45, 2.0, "brick"), (1.62, 21.0, "basalt"), (2.05, 22.0, "basalt"), (2.0, 23.5, "lava"), (0, 23.4)], 7, "brick", BRICK, wrap=4)
    f.halo((0, 24.5, 0), 10, "halo-fire")
    return m, f


def lattice(m, h, foot, top, bays, leg, brace, y0=-1.0, material="iron", ring=True):
    """A four-legged lattice tower: legs from (±foot) to (±top) at height h, `bays` cross-braced bays a side."""
    half = lambda y: foot + (top - foot) * y / h  # noqa: E731
    c = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    for (x, z) in c:
        a, b = half(y0), half(h)
        m.beam((x * a, y0, z * a), (x * b, h, z * b), leg, leg, material)
    ys = [0.4 + (h - 0.4) * (1 - (1 - k / bays) ** 1.25) for k in range(bays + 1)]
    for k, y in enumerate(ys):
        w = half(y)
        for i in range(4):
            p, q = c[i], c[(i + 1) % 4]
            if ring:
                m.beam((p[0] * w, y, p[1] * w), (q[0] * w, y, q[1] * w), brace, brace, material)
            if k < bays:
                v, yb = half(ys[k + 1]), ys[k + 1]
                m.beam((p[0] * w, y, p[1] * w), (q[0] * v, yb, q[1] * v), brace * 0.8, brace * 0.5, material)
                m.beam((q[0] * w, y, q[1] * w), (p[0] * v, yb, p[1] * v), brace * 0.8, brace * 0.5, material)


def beacon(m, c, r=0.3, h=0.6):
    """A red warning lamp in an iron cage, its foot at `c`."""
    x, y, z = c
    m.lathe([(r * 1.35, y), (r * 1.35, y + 0.1), (r, y + 0.12)], 10, "iron", IRON, (x, z))
    m.lathe([(r * 0.9, y + 0.12), (r * 0.9, y + h * 0.7), (r * 0.5, y + h), (0, y + h * 1.04)], 10, "lamp-red", 1.0, (x, z))
    for k in range(4):
        a = math.pi / 4 + k * math.pi / 2
        dx, dz = math.cos(a), math.sin(a)
        m.beam((x + dx * r * 1.15, y + 0.1, z + dz * r * 1.15), (x + dx * r * 1.0, y + h * 1.02, z + dz * r * 1.0), 0.04, material="iron")


def pylon():
    """A lattice mast, 20 m, cross-braced, a ladder up one side, a platform and a caged red lamp on its top."""
    m = Mesh("pylon", "a lattice mast with a red lamp on its top")
    m.tone = grounded(2.0, 0.65)
    h = 20.0
    lattice(m, h, 1.2, 0.42, 7, 0.17, 0.09)
    for x in (-1.2, 1.2):
        for z in (-1.2, 1.2):
            m.bevel((x - 0.3, -1, z - 0.3), (x + 0.3, 0.25, z + 0.3), 0.06, "plate-dark", 2.0, "y")
    m.bevel((-0.62, h, -0.62), (0.62, h + 0.1, 0.62), 0.03, "iron", IRON)
    beacon(m, (0, h + 0.1, 0), 0.26, 0.55)
    m.halo((0, h + 0.3, 0), 6, "halo-red")
    f = Mesh("pylon.far", "far version")
    f.tone = m.tone
    for (x, z) in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        f.beam((x * 1.24, -1, z * 1.24), (x * 0.42, h, z * 0.42), 0.16, material="iron")
    f.box((-0.3, h, -0.3), (0.3, h + 0.6, 0.3), "lamp-red", 1.0, "xXYzZ")
    f.halo((0, h + 0.3, 0), 6, "halo-red")
    return m, f


def reactor_core():
    """The reactor: a stepped containment drum ribbed with buttresses and hung with lit vents, and out of it a 26 m
    column of light in a cage of eight curved iron ribs and thick clamped rings, under a domed cap with its pipes."""
    m = Mesh("reactor-core", "a column of light in iron rings on a plated drum, glowing")
    m.tone = grounded(4.0, 0.6, 0.65)
    m.lathe([(10, -2, "plate-dark"), (10, 0.6, "plate-dark"), (9.7, 0.9, "plate"), (9.6, 3.2, "hazard"), (9.75, 3.2, "hazard"), (9.75, 3.7, "plate-dark"), (9.4, 4.0, "plate-dark"),
             (7.4, 4.0, "plate-dark"), (7.0, 4.7, "plate"), (6.2, 4.7, "plate-dark"), (5.9, 5.6, "plate-dark"), (4.7, 5.8)], 24, "plate", 4.0, wrap=16, crease=20)
    for k in range(12):  # buttresses round the drum, a lit vent between
        a = 2 * math.pi * k / 12
        c, s = math.cos(a), math.sin(a)
        p = lambda r, y, w: (r * c - w * s, y, r * s + w * c)  # noqa: E731
        w = 0.35
        prof = [(10.5, -2), (10.5, 1.2), (9.9, 3.1), (9.4, 3.1)]
        for (ra, ya), (rb, yb) in zip(prof, prof[1:]):
            m.face([p(ra, ya, -w), p(ra, ya, w), p(rb, yb, w), p(rb, yb, -w)], (c, 0.3, s), material="plate-dark")
        for o in (-1, 1):
            m.face([p(9.4, -2, o * w)] + [p(r, y, o * w) for r, y in prof], (-s * o, 0, c * o), material="plate-dark")
        b = a + math.pi / 12
        m.panel((9.62 * math.cos(b), 2.0, 9.62 * math.sin(b)), (math.cos(b), 0, math.sin(b)), 1.8, 0.9, "grille")
        m.panel((9.55 * math.cos(b), 2.0, 9.55 * math.sin(b)), (math.cos(b), 0, math.sin(b)), 1.7, 0.8, "core")
    # The column, in bands of brighter and dimmer light.
    n = 18
    ys = [5.6 + (30 - 5.6) * k / 12 for k in range(13)]
    for k in range(12):
        for i in range(n):
            a0, a1 = 2 * math.pi * i / n, 2 * math.pi * ((i + 1) % n) / n
            t = [0.62, 0.62, 1.0, 1.0] if k % 2 == 0 else [1.0, 1.0, 0.62, 0.62]
            m.face([(4.3 * math.cos(a), y, 4.3 * math.sin(a)) for a, y in ((a0, ys[k]), (a1, ys[k]), (a1, ys[k + 1]), (a0, ys[k + 1]))],
                   (math.cos((a0 + a1) / 2) if i < n - 1 else math.cos(a0), 0, math.sin((a0 + a1) / 2) if i < n - 1 else math.sin(a0)), material="core", tints=t)
    for y in (8.0, 15.0, 22.0, 28.6):
        m.lathe([(4.4, y, "iron"), (5.2, y, "iron"), (5.55, y + 0.25, "plate"), (5.55, y + 1.15, "iron"), (5.2, y + 1.4, "iron"), (4.4, y + 1.4)], 18, "plate", 2.0, wrap=16, crease=20)
    for k in range(8):
        a = math.pi / 8 + k * math.pi / 4
        c, s = math.cos(a), math.sin(a)
        path = [(6.6, 4.4), (6.3, 8.7), (5.95, 15.7), (5.95, 22.7), (5.7, 29.3), (4.6, 31.4)]
        for (ra, ya), (rb, yb) in zip(path, path[1:]):
            m.beam((ra * c, ya, ra * s), (rb * c, yb, rb * s), 0.6, 0.55, "iron", 2.0, up=(c, 0, s))
        for y in (8.7, 15.7, 22.7):  # clamps where the ribs cross the rings
            r = 6.3 if y < 9 else 5.95
            m.beam((r * c, y - 0.55, r * s), (r * c, y + 0.55, r * s), 0.95, 0.9, "plate-dark", 2.0, caps=True, up=(c, 0, s))
    m.lathe([(4.4, 30.0, "iron"), (5.6, 30.0, "plate"), (5.6, 30.9, "plate-dark"), (5.2, 31.2, "plate-dark"), (4.2, 32.1, "plate-dark"), (2.4, 32.8, "hazard"),
             (2.0, 32.8, "hazard"), (2.0, 33.3, "iron"), (0.0, 33.5)], 18, "plate", 2.0, wrap=14, crease=20)
    for k in range(4):
        a = math.pi * k / 2
        c, s = math.cos(a), math.sin(a)
        m.tube([(3.0 * c, 32.2, 3.0 * s), (4.6 * c, 32.6, 4.6 * s), (6.8 * c, 31.6, 6.8 * s), (7.4 * c, 29.0, 7.4 * s), (7.4 * c, 4.5, 7.4 * s)], 0.28, 8, "rustpipe", 2.0)
        for y in (10, 18, 26):
            m.lathe([(0.29, y), (0.42, y), (0.42, y + 0.3), (0.29, y + 0.3)], 8, "iron", IRON, (7.4 * c, 7.4 * s))
    m.halo((0, 17, 0), 46, "halo-blue")
    m.halo((0, 31, 0), 16, "halo-blue")
    f = Mesh("reactor-core.far", "far version")
    f.tone = m.tone
    f.lathe([(10.3, -2, "plate"), (9.6, 3.6, "plate-dark"), (5.6, 5.0)], 12, "plate", 4.0, wrap=16)
    f.lathe([(4.3, 5.0), (4.3, 30.0)], 10, "core", 2.0)
    for y in (8.0, 15.0, 22.0, 28.6):
        f.lathe([(4.4, y), (5.6, y + 0.1), (5.6, y + 1.3), (4.4, y + 1.4)], 10, "plate", 2.0, wrap=16)
    for k in range(8):
        a = math.pi / 8 + k * math.pi / 4
        c, s = math.cos(a), math.sin(a)
        f.beam((6.6 * c, 4.4, 6.6 * s), (5.8 * c, 30.0, 5.8 * s), 0.6, 0.5, "iron", 2.0, up=(c, 0, s))
    f.lathe([(5.6, 30.0), (5.6, 30.9, "plate-dark"), (2.2, 32.9, "plate-dark"), (0, 33.5)], 10, "plate", 2.0, wrap=14)
    f.halo((0, 17, 0), 46, "halo-blue")
    return m, f


ALL = {
    "rampart": rampart, "tower": tower, "gate-tower": gate_tower, "gate-arch": gate_arch,
    "wall-banner": wall_banner, "brazier": brazier, "pillar": pillar, "hall-roof": hall_roof,
    "lava-fall": lava_fall, "obelisk": obelisk, "lava-boulder": lava_boulder,
    "barrier": barrier, "pipes": pipes, "console": console, "switch": switch, "bulkhead": bulkhead, "vent": vent,
    "chimney": chimney, "pylon": pylon, "reactor-core": reactor_core,
}
