"""Inferno Run's third country (rebuilt in version 6): the Ashfall Ascent's South Depot, the lava tube through
Cinderhold's flank, the outpost's magma drill on the volcano, obsidian spires, petrified ash trees and ember vents in
the Ashfall, the lava in Cinderhold's crater; and the Reactor Ring's floodlights. All new shapes made for Bikar, chunky
and pixel-textured, as OBJ (AGENTS.md, "Models"). Bent segments are modelled as outpost.py's are: x across the road, y
up, z along it from 0 (the front, where riders are heading) to the segment's length."""

import math

from hell import tree
from kit import Mesh, decimated, grounded, oval, rng, unit
from models import IRON, around, bar, beacon, fire_cards, flange, lattice
from outpost import far_shell, hall_tone, lamp_panel, lamplight, rib, shell

# The lava tube's cross-section round the road (x, y), clockwise from the left foot: a rough, lopsided bore.
TUBE = [(-9.0, 0.0), (-10.6, 4.2), (-9.4, 9.0), (-4.8, 12.6), (0.4, 13.4), (5.4, 12.2), (9.6, 8.6), (10.4, 3.8), (9.0, 0.0)]


def bore(parts):
    """The tube's section with each side cut in `parts` (its corners kept, the rest on the lines between)."""
    out = []
    for (a, b) in zip(TUBE, TUBE[1:]):
        out += [(a[0] + (b[0] - a[0]) * k / parts, a[1] + (b[1] - a[1]) * k / parts) for k in range(parts)]
    return out + [TUBE[-1]]


def lava_tube():
    """The lava tube through Cinderhold's flank, 12 m of it: a bore of red rock 20 m across and 13 m high, ribbed and
    hollowed as cooled lava leaves it, lava running down channels between banks of crust both sides of the road and
    lighting it from below, stalactites, seams of magma in the walls. Both its ends have the same section."""
    L = 12.0
    m = Mesh("lava-tube", "a rough bore of red rock round the road, lava running beside it, 12 m, bent along the road")

    def tone(p, n):  # lit from the channels below: the crown's dark
        return max(0.5, 1.02 - 0.034 * max(0.0, p[1]))

    m.tone = tone
    r = rng(81)
    sec = bore(2)
    nz = 6
    g = {}
    for i, (x, y) in enumerate(sec):
        d = math.hypot(x, y - 6) or 1
        for j in range(nz + 1):
            end = j in (0, nz)
            o = 0 if end else (r.uniform(0.0, 0.55) + 0.55 * abs(math.sin(j * math.pi / 2)))
            fl = i in (0, len(sec) - 1)
            g[i, j] = (x + x / d * o, 0.0 if fl else y + (y - 6) / d * o * 0.8, L * j / nz + (0 if end or fl else r.uniform(-0.45, 0.45)))
    m.sheet(lambda i, j: g[i, j], len(sec) - 1, nz, lambda p: (-p[0], 6 - p[1], 0), "cliff", scale=12.0)
    shellpts = [(x * 1.15, y * 1.12 - 0.3) for x, y in TUBE]
    m.extrude(shellpts, L, 4.0, "redrock", 4.0, caps=False)
    for s in (-1, 1):  # the floor, the channel's two banks and the lava between them
        prof = [(6.1, 0.04), (6.4, 0.3), (6.8, 0.34), (7.0, 0.05)], [(7.9, 0.05), (8.12, 0.36), (8.5, 0.3), (9.0, 0.02)]  # clear of the road by 6 m
        for q in prof:
            pr = [(-x, y) for x, y in reversed(q)] if s < 0 else q
            jit = [[0 if j in (0, nz) else r.uniform(-0.16, 0.16) for j in range(nz + 1)] for _ in q]
            m.sheet(lambda i, j, pr=pr, jit=jit: (pr[i][0] + jit[i][j] * (0.4 if 0 < i < 3 else (0 if abs(pr[i][0]) in (6.1, 9.0) else 0.5)), pr[i][1] + (abs(jit[i][j]) if 0 < i < 3 else 0), L * j / nz),
                    3, nz, (0, 1, 0), "redrock", scale=4.0, tint=lambda i, j: 0.8)
        c0, c1 = sorted((s * 6.8, s * 8.12))
        for k in range(3):
            z0, z1 = 4.0 * k, 4.0 * (k + 1)
            m.face([(c0, 0.12, z0), (c1, 0.12, z0), (c1, 0.12, z1), (c0, 0.12, z1)], (0, 1, 0),
                   [(0, z0 / 4), (0.33, z0 / 4), (0.33, z1 / 4), (0, z1 / 4)], "lava")
        m.halo((s * 7.45, 0.8, L / 2), 8, "halo-fire")
        for k in range(3):
            m.rock((s * r.uniform(8.0, 8.9), 0.2, r.uniform(1.2, 10.8)), (r.uniform(0.4, 0.8), r.uniform(0.4, 1.0), r.uniform(0.4, 0.8)), 830 + k + 5 * s, 0, 0.15, "redrock", 4.0, floor=-0.1)
    for k, (x, z, l) in enumerate(((-3.2, 2.6, 2.4), (1.5, 4.4, 3.0), (-1.0, 8.6, 1.7), (4.4, 9.3, 2.5), (4.0, 2.2, 1.3), (-5.0, 6.4, 1.6), (0.3, 6.9, 1.0))):
        y = 13.4 - abs(x) * 0.22
        m.tube([(x, y + 0.6, z), (x + 0.05, y - l * 0.18, z), (x + 0.02, y - l * 0.55, z + 0.04), (x + 0.1, y - l, z)], [0.95, 0.42, 0.2, 0.0], 7, "redrock", 4.0)
    for (i, j0) in ((3, 1), (12, 2)):  # seams of magma along the walls
        m.seam([g[i, j] for j in range(j0, j0 + 4)], lambda p: (-p[0], 6 - p[1], 0), 0.4, 0.14)
    lamplight(m, (0, 2.5, L / 2))
    f = Mesh("lava-tube.far", "far version")
    f.tone = tone
    f.extrude([(x, y) for x, y in reversed(TUBE)], L, L, "cliff", 12.0, caps=False)
    f.extrude(shellpts, L, L, "redrock", 4.0, caps=False)
    for s in (-1, 1):
        c0, c1 = sorted((s * 6.8, s * 8.12))
        f.face([(c0, 0.12, 0), (c1, 0.12, 0), (c1, 0.12, L), (c0, 0.12, L)], (0, 1, 0), [(0, 0), (0.33, 0), (0.33, 3), (0, 3)], "lava")
    return m, f


def tube_mouth():
    """The lava tube's mouth: one unbroken face of jagged red rock 46 m wide and 30 m high round the tube's bore, its
    lip hung with stone teeth, lava running down the rock over it and either side into pools, boulders at its foot. Its
    front (-z) faces out of the tube; its inner edge is the tube's own section."""
    m = Mesh("tube-mouth", "a jagged rock face round the lava tube's mouth, lava trickling down it")
    m.tone = grounded(6.0, 0.6, 0.68)
    r = rng(83)
    sec = bore(3)
    n = len(sec) - 1
    share = [0.0, 0.07, 0.24, 0.45, 0.68, 0.9, 1.0]
    depth = [0.0, -1.5, -2.5, -2.0, -2.7, -0.8, 1.6]
    col = [r.uniform(-0.9, 0.9) for _ in sec]
    g = {}
    for i, (x, y) in enumerate(sec):
        a = math.pi * (1 - i / n)
        ox, oy = 23.0 * math.cos(a), -1.5 + 30.0 * math.sin(a) ** 0.72
        q = 1 + (0 if i in (0, n) else r.uniform(-0.05, 0.05))
        ox, oy = ox * q, oy * q if i not in (0, n) else -1.5
        for j, t in enumerate(share):
            foot = i in (0, n)
            z = depth[j] + (0 if j == 0 else col[i] * 0.8 + r.uniform(-0.5, 0.5))
            g[i, j] = (x + (ox - x) * t, (y + (oy - y) * t) if not foot else (0.0 if j == 0 else -1.5), z)
        g[i, len(share)] = (ox * 0.8, oy * 0.8 if i not in (0, n) else -1.5, 14.0)

    def out(p):
        return (p[0] * 0.02, (p[1] - 6) * 0.02, -1) if p[2] < 2.5 else (p[0], max(0.0, p[1] - 4), -0.2)

    m.sheet(lambda i, j: g[i, j], n, len(share), out, "cliff", scale=12.0)
    # Teeth of stone along the lip.
    for i in range(3, n - 2):
        if i % 2:
            continue
        x, y, z = g[i, 1]
        l = r.uniform(1.0, 2.6)
        if abs(x) < 7:  # over the road, none hangs lower than the bore's crown
            l = min(l, max(0.3, y - 12.85))
        m.tube([(x, y + 0.5, z + 0.5), (x * 0.99, y - 0.5, z + 0.45), (x * 0.97, y - 0.5 - l, z + 0.4)], [0.7, 0.4, 0.0], 6, "redrock", 4.0)
    # Lava: down the face over the crown to the lip, and down either side to the ground.
    for i, js in ((9, (5, 4, 3, 2, 1)), (15, (5, 4, 3, 2, 1))):
        for j0, j1 in zip(js, js[1:]):
            a, b = g[i, j0], g[i, j1]
            w0, w1 = 0.35 + 0.12 * (5 - j0), 0.35 + 0.12 * (5 - j1)
            m.face([(a[0] - w0, a[1], a[2] - 0.35), (a[0] + w0, a[1], a[2] - 0.35), (b[0] + w1, b[1], b[2] - 0.35), (b[0] - w1, b[1], b[2] - 0.35)],
                   (0, 0.3, -1), material="lava", scale=4.0)
        x, y, z = g[i, 1]
        w = 0.35 + 0.48
        for k, dl in enumerate((-0.5, 0.15, 0.6)):  # drips off the lip
            l = min((1.4, 2.4, 0.9)[k], max(0.3, y - 12.4)) if abs(x) < 7 else (1.4, 2.4, 0.9)[k]
            m.face([(x + dl - 0.2, y + 0.1, z - 0.36), (x + dl + 0.2, y + 0.1, z - 0.36), (x + dl + 0.02, y - l, z - 0.3), (x + dl - 0.06, y - l, z - 0.3)], (0, 0, -1), material="lava", scale=4.0)
    for s in (-1, 1):
        j = 3
        ids = (6, 5, 4, 3, 2, 1) if s < 0 else (n - 6, n - 5, n - 4, n - 3, n - 2, n - 1)
        for i0, i1 in zip(ids, ids[1:]):
            a, b = g[i0, j], g[i1, j]
            m.face([(a[0] - 0.5, a[1], a[2] - 0.35), (a[0] + 0.5, a[1], a[2] - 0.35), (b[0] + 0.6, b[1], b[2] - 0.35), (b[0] - 0.6, b[1], b[2] - 0.35)],
                   (0, 0.2, -1), material="lava", scale=4.0)
        cx = g[ids[-1], j][0]
        ring = [(cx + 2.0 * math.cos(2 * math.pi * k / 10) * r.uniform(0.85, 1.1), 0.14, -4.0 + 1.6 * math.sin(2 * math.pi * k / 10)) for k in range(10)]
        m.fan(ring, (0, 1, 0), 4.0, "lava")
        for k, (x, _, z) in enumerate(ring):
            if z < -3.4 or k % 3 == 0:
                d = r.uniform(0.4, 0.8)
                m.rock((cx + (x - cx) * 1.1, 0.1, -4 + (z + 4) * 1.15), (d * 1.2, d, d), 860 + k + 20 * s, 0, 0.15, "redrock", 4.0, floor=-0.6)
        for k in range(5):
            d = r.uniform(0.7, 1.9)
            m.rock((s * r.uniform(15.5, 23), 0.1, r.uniform(-5.0, -2.0)), (d * 1.2, d, d), 890 + k + 20 * s, 1, 0.14, "redrock", 4.0, floor=-1.4)
    m.halo((0, 13.5, -1.5), 14, "halo-fire")
    f = Mesh("tube-mouth.far", "far version")
    f.tone = m.tone
    decimated(m, "", 170, ["cliff", "redrock"], 12.0, least=4.5, into=f)
    for i in (9, 15):
        for j0, j1 in ((5, 4), (4, 3), (3, 2), (2, 1)):  # over the face, proud of its bigger facets
            a, b = g[i, j0], g[i, j1]
            w0, w1 = 0.35 + 0.12 * (5 - j0), 0.35 + 0.12 * (5 - j1)
            f.face([(a[0] - w0, a[1], a[2] - 1.3), (a[0] + w0, a[1], a[2] - 1.3), (b[0] + w1, b[1], b[2] - 1.3), (b[0] - w1, b[1], b[2] - 1.3)],
                   (0, 0.3, -1), material="lava", scale=4.0)
    f.halo((0, 13.5, -1.5), 14, "halo-fire")
    return m, f


def depot_hall():
    """The South Depot's shed, 12 m of it: 26 m wide and 12 m high, panelled walls with crane rails on brackets, a
    gantry crane's box girder across it with its trolley, falls and hook, housed lights."""
    L, half, H = 12.0, 13.0, 12.0
    m = Mesh("depot-hall", "the South Depot's shed, 12 m, 26 m wide and 12 m high, a gantry crane over the road")
    m.tone = hall_tone(H)
    shell(m, half, H, L, 4.0)
    rib(m, half, H, 0.0, 0.8, 0.6)
    rib(m, half, H, 6.2, 0.5, 0.3, 0.75, "iron", IRON, 0.08)
    for s in (-1, 1):
        x = s * half
        at = around((x, 0, 0), (-s, 0, 0))
        for z0, z1 in ((0.95, 3.4), (3.6, 6.05), (6.85, 9.2), (9.4, 11.9)):
            q = sorted((s * z0, s * z1))
            bar(m, at, q[0], q[1], 1.2, 4.6, 0, 0.12, 0.07, "plate", 4.0)
            bar(m, at, q[0], q[1], 4.9, 8.3, 0, 0.12, 0.07, "plate", 4.0)
        a, b = sorted((s * 8.0, s * 11.0))
        m.panel(at((a + b) / 2, 6.6, 0.14), (-s, 0, 0), 2.0, 1.4, "socket")
        m.panel(at((a + b) / 2, 6.6, 0.155), (-s, 0, 0), 2.1, 1.5, "grille")
        rail = [(half - 0.9, 9.2), (half - 0.9, 9.6), (half - 0.3, 9.6), (half - 0.3, 9.2), (half - 0.9, 9.2)]
        rail = rail if s > 0 else [(-p[0], p[1]) for p in reversed(rail)]
        m.extrude(rail, L, 4.0, "iron", IRON, caps=False)
        for z in (0.4, 6.45):
            m.beam((x, 8.0, z), (x - s * 0.8, 9.2, z), 0.3, 0.3, "plate-dark", 2.0)
    # The crane: a box girder on two end trucks, the trolley under it, falls, block and hook.
    m.bevel((-half + 0.35, 9.75, 0.95), (half - 0.35, 10.6, 1.65), 0.06, "hazard", 2.0)
    for s in (-1, 1):
        c = s * (half - 0.65)
        m.bevel((c - 0.3, 9.6, 0.4), (c + 0.3, 10.2, 2.2), 0.08, "iron", IRON)
    m.bevel((2.0, 9.1, 0.75), (3.6, 9.75, 1.85), 0.08, "plate-dark", 2.0)
    m.tube([(2.25, 9.35, 0.6), (2.25, 9.35, 2.0)], 0.22, 10, "iron", IRON, caps=(True, True))
    m.tube([(3.35, 9.35, 0.6), (3.35, 9.35, 2.0)], 0.22, 10, "iron", IRON, caps=(True, True))
    for dx in (-0.16, 0.16):
        m.tube([(2.8 + dx, 9.1, 1.3), (2.8 + dx * 0.8, 7.2, 1.3)], 0.03, 4, "iron", IRON)
    m.bevel((2.55, 6.85, 1.14), (3.05, 7.25, 1.46), 0.07, "hazard", 1.0)
    m.tube([(2.8, 6.88, 1.3), (2.8, 6.68, 1.3), (2.98, 6.54, 1.3), (2.95, 6.34, 1.3), (2.78, 6.28, 1.3), (2.62, 6.42, 1.3)], [0.06, 0.07, 0.08, 0.08, 0.06, 0.02], 7, "iron", IRON)
    for x in (-6, 6):
        lamp_panel(m, x, H, 3.8, 3.0, 2.4)
        lamp_panel(m, x, H, 9.6, 3.0, 2.4)
    lamplight(m, (0, H - 2, 6.0))
    f = Mesh("depot-hall.far", "far version")
    far_shell(f, half, H, L, lamp=((-6, 3.8, 3, 2.4), (6, 3.8, 3, 2.4), (-6, 9.6, 3, 2.4), (6, 9.6, 3, 2.4)))
    f.box((-half, 9.75, 0.95), (half, 10.6, 1.65), "hazard", 2.0, "yYzZ")
    return m, f


def drill_rig():
    """The outpost's magma drill on Cinderhold: a lattice derrick 48 m high leaning in to its crown, over a plated
    platform with railings, a control cabin and mud pipes, its drill string hanging from a travelling block and glowing
    where it goes into the rock, red lamps on its crown."""
    m = Mesh("drill-rig", "a lattice derrick 48 m high over a platform, its drill glowing, red lamps on its crown")
    m.tone = grounded(8.0, 0.66, 0.6)
    h = 48.0
    lattice(m, h, 5.6, 1.35, 9, 0.5, 0.24, y0=-1.0)
    for (x, z) in ((-5.7, -5.7), (5.7, -5.7), (5.7, 5.7), (-5.7, 5.7)):
        m.bevel((x - 0.9, -1.5, z - 0.9), (x + 0.9, 0.6, z + 0.9), 0.15, "plate-dark", 2.0, "y")
    # The platform on its own legs, with knee braces.
    m.bevel((-8, 10.6, -8), (8, 12, 8), 0.14, "plate-dark", 4.0)
    for s in (-1, 1):
        m.panel((0, 11.3, s * 8.015), (0, 0, s), 15.4, 0.9, "hazard", ((0, 0), (7.7, 0.45)))
        m.panel((s * 8.015, 11.3, 0), (s, 0, 0), 15.4, 0.9, "hazard", ((0, 0), (7.7, 0.45)))
        for t in (-1, 1):
            m.beam((s * 7.4, -1, t * 7.4), (s * 7.4, 10.7, t * 7.4), 0.6, 0.6, "iron")
            m.beam((s * 7.4, 6.8, t * 7.4), (s * 7.4, 10.7, t * 3.4), 0.34, 0.34, "iron")
            m.beam((s * 7.4, 6.8, t * 7.4), (s * 3.4, 10.7, t * 7.4), 0.34, 0.34, "iron")
            m.bevel((s * 7.4 - 0.7, -1.5, t * 7.4 - 0.7), (s * 7.4 + 0.7, 0.5, t * 7.4 + 0.7), 0.12, "plate-dark", 2.0, "y")
    for k in range(9):  # railings
        a = -7.8 + 1.95 * k
        for s in (-1, 1):
            m.beam((a, 12, s * 7.8), (a, 13.15, s * 7.8), 0.1, material="iron")
            if 0 < k < 8:
                m.beam((s * 7.8, 12, a), (s * 7.8, 13.15, a), 0.1, material="iron")
    for y in (12.6, 13.12):
        for s in (-1, 1):
            m.beam((-7.8, y, s * 7.8), (7.8, y, s * 7.8), 0.09, material="iron")
            m.beam((s * 7.8, y, -7.8), (s * 7.8, y, 7.8), 0.09, material="iron")
    # The cabin, its window lit, and the winch opposite.
    m.bevel((4.4, 12, -7.2), (7.4, 15.0, -3.2), 0.12, "plate", 4.0, "y")
    m.bevel((4.2, 15.0, -7.4), (7.6, 15.25, -3.0), 0.06, "iron", IRON)
    m.panel((4.385, 13.9, -5.2), (-1, 0, 0), 2.6, 1.1, "light-panel")
    m.panel((5.9, 13.9, -7.215), (0, 0, -1), 2.0, 1.1, "light-panel")
    m.tube([(-6.6, 13.2, 3.0), (-6.6, 13.2, 6.4)], 0.8, 14, "rustpipe", 2.0, caps=(True, True))
    for z in (2.9, 6.5):
        m.bevel((-7.4, 12, z - 0.15), (-5.8, 14.2, z + 0.15), 0.08, "iron", IRON, "y")
    # The string: the hot shaft below, a wellhead, the rotary table, the pipe, the block it hangs from.
    m.lathe([(0.9, -1.0), (0.9, 10.7)], 14, "conduit", 2.0)
    for y in (2.4, 5.2, 8.0):
        m.lathe([(0.88, y), (1.35, y + 0.1), (1.35, y + 0.6), (0.88, y + 0.7)], 14, "iron", IRON, crease=20)
    m.lathe([(2.6, -1.2, "redrock"), (1.9, 0.5, "redrock"), (1.1, 0.8, "lava"), (0.85, 0.6)], 12, "redrock", 4.0, smooth=False)
    m.lathe([(1.9, 12.0), (1.9, 12.4), (1.5, 12.55), (0.7, 12.6), (0.7, 13.3), (0.36, 13.4)], 14, "iron", IRON, crease=20)
    m.lathe([(0.34, 13.3), (0.34, 33.5)], 10, "rustpipe", 2.0)
    m.bevel((-0.75, 33.5, -0.5), (0.75, 35.6, 0.5), 0.15, "hazard", 2.0)
    for x in (-0.45, -0.15, 0.15, 0.45):
        m.beam((x, 35.6, 0), (x * 1.6, h + 0.4, 0), 0.06, material="iron")
    for (x, z) in ((-7, -2), (7, 3)):
        m.tube([(x, -1, z), (x, 13.2, z), (x * 0.96, 13.9, z), (x * 0.8, 14.0, z), (x * 0.3, 13.0, z * 0.4)], 0.42, 10, "rustpipe", 2.0)
        for y in (2.0, 6.0, 9.8):
            m.lathe([(0.41, y), (0.62, y), (0.62, y + 0.28), (0.41, y + 0.28)], 10, "iron", IRON, (x, z))
    # The crown: its block, a walkway round it, the lamps.
    m.bevel((-1.9, h, -1.9), (1.9, h + 0.25, 1.9), 0.06, "plate-dark", 2.0)
    m.bevel((-1.1, h + 0.25, -0.7), (1.1, h + 1.4, 0.7), 0.1, "plate-dark", 2.0, "y")
    for s in (-1, 1):
        for t in (-1, 1):
            m.beam((s * 1.8, h + 0.25, t * 1.8), (s * 1.8, h + 1.3, t * 1.8), 0.09, material="iron")
        m.beam((-1.8, h + 1.3, s * 1.8), (1.8, h + 1.3, s * 1.8), 0.08, material="iron")
        m.beam((s * 1.8, h + 1.3, -1.8), (s * 1.8, h + 1.3, 1.8), 0.08, material="iron")
    beacon(m, (-1.6, h + 1.3, -1.6), 0.3, 0.6)
    beacon(m, (1.6, h + 1.3, 1.6), 0.3, 0.6)
    m.halo((0, h + 1.8, 0), 9, "halo-red")
    m.halo((0, 2.0, 0), 16, "halo-fire")
    f = Mesh("drill-rig.far", "far version")
    f.tone = m.tone
    for (x, z) in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        f.beam((x * 5.7, -1, z * 5.7), (x * 1.35, h, z * 1.35), 0.55, material="iron")
        f.beam((x * 7.4, -1, z * 7.4), (x * 7.4, 10.7, z * 7.4), 0.6, material="iron")
    for y in (20, 29, 38):
        w = 5.6 + (1.35 - 5.6) * y / h
        for s in (-1, 1):
            f.beam((-w, y, s * w), (w, y, s * w), 0.3, material="iron")
            f.beam((s * w, y, -w), (s * w, y, w), 0.3, material="iron")
    f.box((-8, 10.6, -8), (8, 12, 8), "hazard", 4.0, "xXYyzZ")
    f.box((4.4, 12, -7.2), (7.4, 15.2, -3.2), "plate", 4.0, "xXYzZ")
    f.lathe([(0.9, -1), (0.9, 10.7)], 6, "conduit", 2.0)
    f.lathe([(0.4, 12), (0.4, 34)], 4, "rustpipe", 2.0)
    f.box((-1.8, h, -1.8), (1.8, h + 0.9, 1.8), "plate-dark", 2.0, "xXyYzZ")
    f.box((-0.35, h + 0.9, -0.35), (0.35, h + 1.8, 0.35), "lamp-red", 1.0, "xXYzZ")
    f.halo((0, h + 1.8, 0), 9, "halo-red")
    f.halo((0, 2.0, 0), 16, "halo-fire")
    return m, f


def shard(m, base, d, length, rad, sides, turn, material="obsidian", squash=0.75):
    """A crystal: flat-sided, swelling a little from its root, cut off to a slanting point."""
    d = unit(d)
    at = lambda t, dx=0.0: tuple(base[i] + d[i] * length * t + (dx if i == 0 else 0) for i in range(3))  # noqa: E731
    m.tube([at(0), at(0.25), at(0.7), at(0.86, 0.05 * rad), at(1.0, 0.3 * rad)], [rad * 0.86, rad, rad * 0.72, rad * 0.5, 0.0], sides, material, 4.0,
           smooth=False, turn=turn, squash=squash)


def obsidian_spire():
    """A cluster of obsidian: long flat-sided crystals of black glass, the tallest 16 m, leaning apart from their root,
    broken stumps and splinters round them."""
    m = Mesh("obsidian-spire", "a cluster of black glass shards, the tallest 16 m")
    m.tone = grounded(3.0, 0.62, 0.75)
    r = rng(91)
    shard(m, (0, -0.8, 0), (0.1, 1, 0.04), 16.8, 1.55, 6, 0.3)
    for k, (a, lean, l, rad) in enumerate(((0.2, 0.34, 9.5, 1.05), (1.5, 0.2, 12.5, 1.2), (2.7, 0.42, 7.6, 0.95), (3.8, 0.25, 10.8, 1.1), (5.1, 0.5, 6.2, 0.85), (5.8, 0.18, 4.8, 0.7))):
        shard(m, (math.cos(a) * 1.35, -0.8, math.sin(a) * 1.35), (math.cos(a) * lean, 1, math.sin(a) * lean), l, rad, 6 if k % 2 else 5, r.uniform(0, 2))
    for k in range(9):
        a = 2 * math.pi * k / 9 + 0.2
        d = r.uniform(2.3, 3.1)
        shard(m, (math.cos(a) * d, -0.4, math.sin(a) * d), (math.cos(a) * r.uniform(0.3, 0.9), 1, math.sin(a) * r.uniform(0.3, 0.9)), r.uniform(1.1, 2.6), r.uniform(0.25, 0.5), 4, a)
    f = decimated(m, "obsidian-spire.far", 80, ["obsidian"], 4.0, least=2.5)
    f.tone = lambda p, n: min(1.0, 1.1 * m.tone(p, n))  # its few big faces catch more of the dark at its foot
    return m, f


def ash_tree():
    """A petrified tree of the Ashfall: grey and pale, thick in the trunk, its limbs snapped short, 6 m."""
    return tree("ash-tree", "a petrified grey tree, its limbs snapped short", 93, "ashwood", 5.0, 0.44, (-0.09, 0.07),
                ((0.4, 0.6, 0.55, 1.9), (0.56, 2.6, 0.7, 1.6), (0.7, 4.4, 0.45, 1.5), (0.85, 1.5, 0.9, 1.1)), True)


def ember_vent():
    """An ember vent in the ash: a broken cone of red rock 6 m across, built up in crusts, seams glowing down its
    sides, coals and fire in its throat."""
    m = Mesh("ember-vent", "a low cone of rock with fire licking from its mouth")
    m.tone = grounded(1.0, 0.62, 0.7, base=-0.1)
    out = oval(94, 14, 3.1, 3.0, 0.08)
    g = m.massif(94, out, [(-0.5, 1.0), (0.45, 0.82), (0.62, 0.7), (1.15, 0.54), (1.28, 0.44), (1.72, 0.34)], "redrock", 4.0, 0.04, 0.07, cap=False)
    rim = g[-1]
    low = [(p[0] * 0.72, 0.95, p[2] * 0.72) for p in rim]
    n = len(rim)
    for k in range(n):
        k1 = (k + 1) % n
        for t in ([rim[k], rim[k1], low[k1]], [rim[k], low[k1], low[k]]):
            m.face(t, (-rim[k][0], 0.4, -rim[k][2]), material="redrock", scale=4.0, tints=[0.7] * 3)
    m.fan(low, (0, 1, 0), 2.0, "lava")
    for k in (2, 7, 11):  # seams down its sides
        m.seam([row[k] for row in g], lambda p: (p[0], 1.2 * math.hypot(p[0], p[2]), p[2]), 0.3, 0.05)
    r = rng(96)
    for k in range(9):
        a, d = r.uniform(0, 6.28), r.uniform(0.18, 0.42)
        q = r.uniform(2.7, 3.3)
        m.rock((q * math.cos(a), 0.05, q * math.sin(a)), (d * 1.2, d, d), 960 + k, 0, 0.15, "redrock", 4.0, floor=-0.3)
    fire_cards(m, (0, 0.95, 0), 1.6, 2.8)
    m.halo((0, 2.4, 0), 7, "halo-fire")
    f = Mesh("ember-vent.far", "far version")
    f.tone = m.tone
    decimated(m, "", 52, ["redrock"], 4.0, least=0.95, into=f)
    f.lathe([(0.75, 1.2), (0, 1.25)], 6, "ember")
    fire_cards(f, (0, 0.95, 0), 1.6, 2.8, 2)
    f.halo((0, 2.4, 0), 7, "halo-fire")
    return m, f


def crater_lava():
    """The lava in Cinderhold's crater: a ragged lake 240 m across lying on the crater's floor (drape), rafts of
    cooled crust drifting on it and a crust round its shore, and its glow, high over it, that shows for kilometres."""
    m = Mesh("crater-lava", "a ragged sheet of lava 240 m across on the crater floor, and its glow")
    r = rng(95)
    n = 28
    edge = [113 * (0.93 + 0.05 * math.sin(3 * a + 1) + r.uniform(-0.025, 0.025)) for a in [2 * math.pi * k / n for k in range(n)]]
    p = lambda k, s: (edge[k % n] * s * math.cos(2 * math.pi * (k % n) / n), edge[k % n] * s * math.sin(2 * math.pi * (k % n) / n))  # noqa: E731
    uv = lambda q, s=26.0: ((q[0] + 5 * math.sin(q[1] / 17)) / s, (q[1] + 5 * math.sin(q[0] / 23)) / s)  # noqa: E731
    rings = [0.0, 0.25, 0.5, 0.75, 1.0]
    for a, b in zip(rings, rings[1:]):
        for k in range(n):
            q = [p(k, a), p(k + 1, a), p(k + 1, b), p(k, b)]
            m.face([(x, 0.3, z) for x, z in q], (0, 1, 0), [uv(x) for x in q], "drape-lava")
    for k in range(n):  # the shore: a bank of crust
        a, b = p(k, 0.965), p(k + 1, 0.965)
        c, d = p(k, 1.02), p(k + 1, 1.02)
        e, f_ = p(k, 1.07), p(k + 1, 1.07)
        m.face([(a[0], 0.3, a[1]), (b[0], 0.3, b[1]), (d[0], 1.7, d[1]), (c[0], 1.7, c[1])], (0, 1, 0), [uv(a, 8), uv(b, 8), uv(d, 8), uv(c, 8)], "drape-crust")
        m.face([(c[0], 1.7, c[1]), (d[0], 1.7, d[1]), (f_[0], 0.1, f_[1]), (e[0], 0.1, e[1])], (0, 1, 0), [uv(c, 8), uv(d, 8), uv(f_, 8), uv(e, 8)], "drape-crust")
    for i in range(26):  # rafts
        a, q = r.uniform(0, 2 * math.pi), 96 * math.sqrt(r.uniform(0.02, 1.0))
        cx, cz, s = q * math.cos(a), q * math.sin(a), r.uniform(4, 13)
        o = [(cx + x, cz + z) for x, z in oval(970 + i, 7, s, s * r.uniform(0.55, 0.9), 0.18)]
        t = [(cx + (x - cx) * 0.88, cz + (z - cz) * 0.88) for x, z in o]
        m.fan([(x, 0.95, z) for x, z in t], (0, 1, 0), 8.0, "drape-crust")
        for k in range(7):
            k1 = (k + 1) % 7
            m.face([(o[k][0], 0.25, o[k][1]), (o[k1][0], 0.25, o[k1][1]), (t[k1][0], 0.95, t[k1][1]), (t[k][0], 0.95, t[k][1])], (o[k][0] - cx, 1, o[k][1] - cz),
                   [uv(o[k], 8), uv(o[k1], 8), uv(t[k1], 8), uv(t[k], 8)], "drape-crust")
    m.halo((0, 40, 0), 90, "halo-fire")
    return m, None


def floodlight():
    """A floodlight mast for the Reactor Ring: a tapered 16 m mast on a bolted foot, climbing rungs, a crossbar on two
    struts with six hooded lamps tipped down at the road (-x), and where it lights the road from."""
    m = Mesh("floodlight", "a 16 m floodlight mast, its lamps tipped at the road")
    m.tone = grounded(1.5, 0.65, 0.7)
    m.bevel((-0.5, -0.5, -0.5), (0.5, 0.25, 0.5), 0.06, "plate-dark", 2.0, "y")
    m.lathe([(0.34, 0.25, "iron"), (0.34, 0.33, "iron"), (0.24, 0.4, "hazard"), (0.23, 1.9, "iron"), (0.14, 17.2, "iron"), (0.0, 17.25)], 12, "iron", IRON)
    m.bevel((0.12, 0.9, -0.2), (0.42, 1.6, 0.2), 0.03, "plate", 2.0)
    m.panel((0.425, 1.25, 0), (1, 0, 0), 0.34, 0.6, "controls")
    for k in range(22):
        y = 2.6 + 0.6 * k
        m.beam((0.05, y, -0.26), (0.05, y, 0.26), 0.035, material="iron")
    tip = unit((-1, -0.55, 0))
    up = unit((-0.55, 1, 0))
    for y in (15.75, 16.85):
        m.beam((-0.18, y, -1.95), (-0.18, y, 1.95), 0.12, 0.12, "iron", caps=True)
    for s in (-1, 1):
        m.beam((0, 15.0, 0), (-0.18, 15.75, s * 1.3), 0.08, material="iron")
    for y in (15.75, 16.85):
        for z in (-1.35, 0.0, 1.35):
            c = (-0.62, y, z)  # a lamp: a hood opening forwards, its lit face inside the lip
            at = lambda a, b, o: tuple(c[i] + tip[i] * o + up[i] * b + (a if i == 2 else 0) for i in range(3))  # noqa: E731
            bk = [at(-0.3, -0.25, -0.35), at(0.3, -0.25, -0.35), at(0.3, 0.25, -0.35), at(-0.3, 0.25, -0.35)]
            fr = [at(-0.56, -0.42, 0.18), at(0.56, -0.42, 0.18), at(0.56, 0.42, 0.18), at(-0.56, 0.42, 0.18)]
            m.face(bk, tuple(-x for x in tip), material="plate-dark")
            for k in range(4):
                k1 = (k + 1) % 4
                o = tuple((fr[k][i] + fr[k1][i]) / 2 - c[i] for i in range(3))
                m.face([bk[k], bk[k1], fr[k1], fr[k]], o, material="plate-dark")
                q = [tuple(p[i] - tip[i] * 0.07 + (c[i] + tip[i] * 0.18 - p[i]) * 0.1 for i in range(3)) for p in (fr[k], fr[k1])]
                m.face([fr[k], fr[k1], q[1], q[0]], tip, material="iron", scale=IRON)
            m.panel(at(0, 0, 0.11), tip, 1.02, 0.76, "light-panel", up=up)
            m.beam((-0.18, y, z), at(0, 0, -0.33), 0.14, 0.14, "iron")
    m.halo((-1.2, 16.4, 0), 7, "halo-amber")
    lamplight(m, (-2.5, 16.0, 0))
    f = Mesh("floodlight.far", "far version")
    f.tone = m.tone
    f.lathe([(0.24, 0), (0.14, 17.2)], 4, "iron", IRON)
    f.box((-1.0, 15.3, -1.9), (-0.2, 17.3, 1.9), "plate-dark", 2.0, "XyYzZ")
    f.panel((-1.02, 16.3, 0), (-1, -0.3, 0), 3.7, 1.9, "light-panel")
    f.halo((-1.2, 16.4, 0), 7, "halo-amber")
    return m, f


ALL = {
    "lava-tube": lava_tube, "tube-mouth": tube_mouth, "depot-hall": depot_hall, "drill-rig": drill_rig,
    "obsidian-spire": obsidian_spire, "ash-tree": ash_tree, "ember-vent": ember_vent, "crater-lava": crater_lava,
    "floodlight": floodlight,
}
