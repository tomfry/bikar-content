"""Inferno Run's outpost (rebuilt in version 6): the techbase the lap rides through, its halls built as segments bent
along the road (props.json `along` with `bend`: walls, ceiling and floor edges round it) and its doors, crates, drums
and crags. All new shapes made for Bikar, chunky and pixel-textured, as OBJ (AGENTS.md, "Models").

A bent segment is modelled straight: x across the road (0 its middle), y up from the road, z along it from 0 (the end
riders reach first is at z = L; they ride towards z = 0, the front). Its section at 0 and at L is the same, so segments
join exactly; long faces are cut every few metres so they follow the road's curve."""

import math

from kit import Mesh, decimated, grounded, oval, rng
from models import IRON, around, bar, beacon, flange, lattice


def lamp_panel(m, x, y, z, w, d, material="light-panel"):
    """A ceiling light: a glowing panel facing down, `w` across and `d` along, sunk in an iron housing hung from the
    ceiling, a guard bar across it."""
    t = 0.16
    for s in (-1, 1):
        m.bevel((x + s * w / 2 - t / 2, y - 0.2, z - d / 2 - t / 2), (x + s * w / 2 + t / 2, y + 0.02, z + d / 2 + t / 2), 0.04, "iron", IRON, "Y")
        m.bevel((x - w / 2, y - 0.2, z + s * d / 2 - t / 2), (x + w / 2, y + 0.02, z + s * d / 2 + t / 2), 0.04, "iron", IRON, "YxX")
    m.panel((x, y - 0.08, z), (0, -1, 0), w, d, material, up=(0, 0, 1))
    m.beam((x - w / 2, y - 0.16, z), (x + w / 2, y - 0.16, z), 0.07, 0.05, "iron")


def lamplight(m, p):
    """Where a lamp lights the road from (AGENTS.md's `lamplight`): a triangle with its three corners at the lamp."""
    m.use("lamplight")
    vi = [m._v(p) for _ in range(3)]
    ti = [m._t(0, 0) for _ in range(3)]
    m.groups[-1][1].append(list(zip(vi, ti)))


def inside(half, H, cove=0.8, dado=0.9, wall="plate", ceiling="plate-dark", foot="hazard", floor="floor", floor_from=5.0):
    """A hall's inner section, from the road's right edge up, over and down to its left: a floor, a footing with a
    sloped top (the dado), the wall, a cove, the ceiling."""
    r = [(floor_from, 0.04, floor), (half - 0.16, 0.04, foot, 2.0), (half - 0.16, dado - 0.12, "iron", IRON), (half, dado, wall),
         (half, H - cove, ceiling), (half - cove, H, ceiling)]
    out = list(r)
    mats = [foot, wall]
    l = [(-x, y) for x, y, *_ in reversed(r)]
    ml = [(ceiling, 4.0), (wall, 4.0), ("iron", IRON), (foot, 2.0), (floor, 4.0), (floor, 4.0)]
    return out + [(x, y, a, b) for (x, y), (a, b) in zip(l, ml)]


def outside(half, H, outer=0.6, roof="plate-roof"):
    w, h = half + outer, H + outer
    return [(-w, -1.5, roof), (-w, h, roof), (w, h, roof), (w, -1.5)]


def shell(m, half, H, L, step, **k):
    """A hall's box round the road, inside and out."""
    m.extrude(inside(half, H, **k), L, step, "plate", 4.0, caps=False)
    m.extrude(outside(half, H), L, step, "plate-roof", 4.0, caps=False)


def far_shell(f, half, H, L, wall="plate", ceiling="plate-dark", lamp=None, rib=True):
    """A hall's far version: its section in one piece each side, inside and out, its frame and its light."""
    f.tone = hall_tone(H)
    f.extrude([(half, 0, "hazard", 2.0), (half, 0.9, wall), (half, H - 0.8, ceiling), (half - 0.8, H, ceiling), (-half + 0.8, H, ceiling),
               (-half, H - 0.8, wall), (-half, 0.9, "hazard", 2.0), (-half, 0)], L, L, wall, 4.0, caps=False)
    f.extrude(outside(half, H), L, L, "plate-roof", 4.0, caps=False)
    if rib:
        for s in (-1, 1):
            f.box((min(s * half, s * (half - 0.6)), 0, 0), (max(s * half, s * (half - 0.6)), H, 0.8), "plate-dark", 2.0, ("X" if s < 0 else "x") + "zZ")
        f.box((-half, H - 0.6, 0), (half, H, 0.8), "plate-dark", 2.0, "yzZ")
    for (x, z, w, d) in lamp or ():
        f.panel((x, H - 0.1, z), (0, -1, 0), w, d, "light-panel", up=(0, 0, 1))


def hall_tone(H):
    """Light in a hall: dim at the walls' foot and up in the roof, full where the lamps reach."""
    def tone(p, n):
        y = p[1]
        k = 0.66 + 0.34 * min(1, max(0, y) / 1.6)
        k *= 1 - 0.3 * max(0.0, min(1.0, (y - H * 0.62) / (H * 0.38)))
        return k * (0.92 if n[1] < -0.5 else 1.0)
    return tone


def rib(m, half, H, z, depth=0.8, out=0.6, haunch=0.8, material="plate-dark", scale=2.0, cham=0.12):
    """A frame across the hall at z: a pilaster on each wall, a beam under the ceiling, the corners haunched, its
    edges cut back, a bolted shoe at each foot."""
    z = max(z, 0.08)  # its shoes stand 8 cm proud of it, and the segment starts at 0
    def path(o):
        r = [(half - o, 0.0), (half - o, H - o - haunch), (half - o - haunch, H - o)]
        return r + [(-x, y) for x, y in reversed(r)]
    flush = out < 1.0 and depth > 0.45  # a hall's own frame: its shoes stand at its opening, the pilasters a little back
    shoe, out = (out, out - 0.03) if flush else (out + 0.1, out)
    a, b, w = path(out), path(out - cham), path(0)
    z0, z1, q0, q1 = z, z + depth, z + cham, z + depth - cham
    m.use(material)
    for i in range(5):
        o = (-(a[i + 1][1] - a[i][1]), a[i + 1][0] - a[i][0], 0)
        p = lambda P, k, zz: (P[k][0], P[k][1], zz)  # noqa: E731
        m.face([p(a, i, q0), p(a, i, q1), p(a, i + 1, q1), p(a, i + 1, q0)], o, scale=scale)
        for zz, qq, d in ((z0, q0, -1), (z1, q1, 1)):
            m.face([p(b, i, zz), p(a, i, qq), p(a, i + 1, qq), p(b, i + 1, zz)], (o[0], o[1], d * 3), scale=scale, tints=[1.2] * 4)
            m.face([p(w, i, zz), p(b, i, zz), p(b, i + 1, zz), p(w, i + 1, zz)], (0, 0, d), scale=scale)
    for s in (-1, 1):
        x0, x1 = sorted((s * (half - 0.05), s * (half - shoe)))
        m.bevel((x0, 0, z - 0.08), (x1, 0.5, z + depth + 0.08), 0.05, "iron", IRON, ("X" if s > 0 else "x") + "y")


def pipe_run(m, x, y, rad, L, material, sides=8, joints=(), wall=0):
    """A pipe along a wall, 0 to L, flanged at `joints`, on brackets out from the wall (`wall`: the wall's x)."""
    m.tube([(x, y, L * k / 4) for k in range(5)], rad, sides, material, 2.0 if material == "rustpipe" else 1.0)
    for z in joints:
        flange(m, x, y, z, rad + 0.07, 0.16, sides=sides)
        if wall:
            m.beam((x, y - rad - 0.05, z + 0.5), (wall, y - rad - 0.05, z + 0.5), 0.1, 0.08, "iron")
            m.beam((x, y - rad - 0.08, z + 0.5), (wall, y - rad - 0.45, z + 0.5), 0.07, 0.06, "iron")


def cabinet(m, at, w=4.0, h=4.6, depth=0.35):
    """A bank of computers, `w` wide, against a wall: a plinth, a chamfered case, computer-wall's face let into it, its
    two screens lit in deep bezels, a lamp strip along its hood."""
    bar(m, at, -w / 2 + 0.05, w / 2 - 0.05, 0, 0.36, 0, depth - 0.1, 0.04, "iron", IRON)
    bar(m, at, -w / 2 + 0.02, w / 2 - 0.02, 0.36, h, 0, depth, 0.07, "plate-dark", 2.0)
    n = tuple(a - b for a, b in zip(at(0, 0, 1), at(0, 0, 0)))
    cw = w - 0.3
    m.panel(at(0, 0.36 + (h - 0.36) / 2 - 0.08, depth + 0.01), n, cw, h - 0.75, "computer")
    y0 = 0.36 + (h - 0.36) / 2 - 0.08 - (h - 0.75) / 2
    ch = h - 0.75
    # at's right is the viewer's right, so the picture's u runs with it.
    for (u0, u1, t0) in ((7 / 64, 27 / 64, 0.0), (37 / 64, 57 / 64, 0.5)):
        a0, a1 = -cw / 2 + u0 * cw, -cw / 2 + u1 * cw
        b0, b1 = y0 + (1 - 22 / 64) * ch, y0 + (1 - 8 / 64) * ch
        m.panel(at((a0 + a1) / 2, (b0 + b1) / 2, depth + 0.03), n, a1 - a0, b1 - b0, "monitor", ((t0, 0.5 if t0 == 0 else 0), (t0 + 0.5, 1.0 if t0 == 0 else 0.5)))
        for s in (-1, 1):
            c = (a0 + a1) / 2
            e = c + s * (a1 - a0) / 2
            bar(m, at, min(e, e + s * 0.1), max(e, e + s * 0.1), b0 - 0.1, b1 + 0.1, depth, depth + 0.12, 0.025, "iron", IRON)
            e = (b0 + b1) / 2 + s * (b1 - b0) / 2
            bar(m, at, a0, a1, min(e, e + s * 0.1), max(e, e + s * 0.1), depth, depth + 0.12, 0.025, "iron", IRON)
    bar(m, at, -w / 2 + 0.02, w / 2 - 0.02, h - 0.16, h, depth, depth + 0.16, 0.04, "iron", IRON)
    m.panel(at(0, h - 0.22, depth + 0.02), n, cw, 0.1, "lamp-green")


# MARK: The halls (bent along the road)

def corridor():
    """A corridor of the base, 12 m of it: 14 m wall to wall, 7 m to the ceiling. Raised wall panels over a hazard-
    striped footing, coved corners, a haunched frame every 12 m and lighter ones between, a housed light in the
    ceiling, a flanged pipe run down one wall and a cable tray down the other."""
    L, half, H = 12.0, 7.0, 7.0
    m = Mesh("corridor", "a corridor of the base, 12 m, 14 m wide and 7 m high, bent along the road")
    m.tone = hall_tone(H)
    shell(m, half, H, L, 3.0)
    rib(m, half, H, 0.0)
    rib(m, half, H, 6.2, 0.4, 0.22, 0.66, "iron", IRON, 0.06)
    for s in (-1, 1):
        at = around((s * half, 0, 0), (-s, 0, 0))
        for z0, z1 in ((0.95, 3.45), (3.6, 6.05), (6.75, 9.25), (9.4, 11.9)):  # raised wall panels
            a, b = sorted((s * z0, s * z1))
            bar(m, at, a, b, 1.15, 4.45, 0, 0.1, 0.06, "plate", 4.0)
        a, b = sorted((s * 9.9, s * 11.3))
        n = (-s, 0, 0)
        m.panel(at((a + b) / 2, 2.0, 0.115), n, 1.3, 0.9, "socket")
        m.panel(at((a + b) / 2, 2.0, 0.13), n, 1.4, 1.0, "grille")
    pipe_run(m, -6.5, 5.6, 0.28, L, "rustpipe", 10, (3.0, 9.0), -7)
    pipe_run(m, -6.62, 4.85, 0.14, L, "iron", 6, (), -7)
    # The cable tray: a channel of iron, three cables lying in it, hung on brackets.
    m.extrude([(7.0, 5.0), (6.35, 5.0), (6.35, 5.24), (6.42, 5.24), (6.42, 5.06), (7.0, 5.06)], L, 3, "iron", IRON, caps=False)
    for x, r in ((6.54, 0.06), (6.68, 0.07), (6.83, 0.05)):
        m.tube([(x, 5.06 + r, 3.0 * k) for k in range(5)], r, 5, "socket" if x != 6.68 else "rustpipe", 1.0)
    for z in (2.2, 5.2, 8.2, 11.2):
        m.beam((6.4, 4.96, z), (7.0, 4.6, z), 0.08, 0.06, "iron")
    lamp_panel(m, 0, H, 3.4, 3.2, 2.0)
    lamp_panel(m, 0, H, 9.4, 3.2, 2.0)
    lamplight(m, (0, H - 0.6, 6.4))
    for s in (-1, 1):  # a warning lamp in a cage on each side of the frame
        x = s * 6.43
        m.bevel((min(x, x - s * 0.08), 4.1, 0.2), (max(x, x - s * 0.08), 4.7, 0.6), 0.03, "iron", IRON, "X" if s > 0 else "x")
        m.bevel((min(x - s * 0.08, x - s * 0.17), 4.2, 0.28), (max(x - s * 0.08, x - s * 0.17), 4.6, 0.52), 0.05, "lamp-amber", 1.0, "X" if s > 0 else "x")
    f = Mesh("corridor.far", "far version")
    far_shell(f, half, H, L, lamp=((0, 3.4, 3.2, 2.0), (0, 9.4, 3.2, 2.0)))
    return m, f


def control_deck():
    """The Control Deck (the computer room), 12 m of it: 18 m wide, 8.5 m high; its walls banks of computers (three
    cabinets a side, standing out from the wall, their screens lit), plate and a conduit over them, two housed lights."""
    L, half, H = 12.0, 9.0, 8.5
    m = Mesh("control-deck", "the base's computer room, 12 m, 18 m wide and 8.5 m high, bent along the road")
    m.tone = hall_tone(H)
    shell(m, half, H, L, 4.0, foot="plate-dark", dado=0.4, floor="plate-dark")
    rib(m, half, H, 0.0, out=0.62)
    for s in (-1, 1):
        for k in range(3):
            z = 2.35 + 3.75 * k + 0.35
            cabinet(m, around((s * half, 0, z), (-s, 0, 0)), 3.6, 4.6, 0.42)
        m.extrude(([(half, 4.75), (half - 0.4, 4.75), (half - 0.4, 4.95), (half, 5.15)] if s > 0 else [(-half, 5.15), (-half + 0.4, 4.95), (-half + 0.4, 4.75), (-half, 4.75)]),
                  L, 4, "plate-dark", 2.0, caps=False)
        at = around((s * half, 0, 0), (-s, 0, 0))
        for z0, z1 in ((1.0, 4.4), (4.6, 8.0), (8.2, 11.8)):
            a, b = sorted((s * z0, s * z1))
            bar(m, at, a, b, 5.4, 7.4, 0, 0.1, 0.06, "plate", 4.0)
        m.tube([(s * (half - 0.35), 7.75, 3.0 * k) for k in range(5)], 0.12, 6, "rustpipe", 1.0)
    for x in (-3.2, 3.2):
        lamp_panel(m, x, H, 6.0, 2.4, 3.2)
    m.bevel((-0.6, H - 0.35, 1.2), (0.6, H, 11.6), 0.08, "iron", IRON, "Y")
    lamplight(m, (0, H - 0.8, 6.0))
    f = Mesh("control-deck.far", "far version")
    far_shell(f, half, H, L, lamp=((-3.2, 6.0, 2.4, 3.2), (3.2, 6.0, 2.4, 3.2)))
    for s in (-1, 1):
        for k in range(3):
            f.panel((s * (half - 0.42), 2.4, 2.7 + 3.75 * k), (-s, 0, 0), 3.5, 4.4, "computer")
    return m, f


def slime_hall():
    """The Slime Hall, 12 m of it: 32 m wide and 11 m high, the road a grated walkway between kerbs and railings, the
    floor either side a pit of glowing slime with plated piers standing in it, a girder across under the roof (the
    rafter imps' perch, its top 10.1 m up), drain mouths in the walls, a lamp hung from the girder."""
    L, half, H = 12.0, 16.0, 11.0
    m = Mesh("slime-hall", "the Slime Hall, 12 m, 32 m wide and 11 m high, a walkway over slime, bent along the road")
    m.tone = hall_tone(H)
    sec = [(half, 0, "plate-slimed"), (half, 1.2, "plate"), (half, H - 0.8, "plate-dark"), (half - 0.8, H, "plate-dark"), (-half + 0.8, H, "plate-dark"),
           (-half, H - 0.8, "plate"), (-half, 1.2, "plate-slimed"), (-half, 0)]
    m.extrude(sec, L, 4.0, "plate", 4.0, caps=False)
    m.extrude(outside(half, H), L, 4.0, "plate-roof", 4.0, caps=False)
    for s in (-1, 1):
        x = s * half
        a, b = sorted((s * 5.6, x))
        for k in range(3):
            z0, z1 = k * 4.0, (k + 1) * 4.0
            m.face([(a, 0.06, z0), (b, 0.06, z0), (b, 0.06, z1), (a, 0.06, z1)], (0, 1, 0),
                   [(a / 6, z0 / 6), (b / 6, z0 / 6), (b / 6, z1 / 6), (a / 6, z1 / 6)], "drape-slime")
        # The walkway's kerb, chamfered, and its railing: posts on shoes, a knee rail, a lit handrail.
        kerb = [(5.62, 0, "hazard", 1.5), (5.62, 0.29, "hazard", 1.5), (5.56, 0.35, "hazard", 1.5), (5.04, 0.35, "hazard", 1.5), (4.98, 0.29, "hazard", 1.5), (4.98, 0)]
        kerb = [(-p[0],) + p[1:] for p in kerb] if s < 0 else [(p[0], p[1], "hazard", 1.5) for p in reversed(kerb)]
        m.extrude(kerb, L, 3.0, "hazard", 1.5, caps=False)
        for z in (0.5, 3.5, 6.5, 9.5):
            m.beam((s * 5.3, 0.35, z), (s * 5.3, 1.22, z), 0.09, 0.09, "iron")
            m.bevel((s * 5.3 - 0.13, 0.35, z - 0.13), (s * 5.3 + 0.13, 0.42, z + 0.13), 0.02, "iron", IRON, "y")
        m.tube([(s * 5.3, 0.8, 3.0 * k) for k in range(5)], 0.035, 5, "iron", IRON)
        m.tube([(s * 5.3, 1.25, 3.0 * k) for k in range(5)], 0.055, 6, "lamp-amber", 1.0)
        # Wall panels and pilasters, and a drain's mouth over the slime.
        at = around((x, 0, 0), (-s, 0, 0))
        for z0, z1 in ((1.3, 4.4), (4.6, 7.8), (8.0, 11.7)):
            q = sorted((s * z0, s * z1))
            bar(m, at, q[0], q[1], 1.6, 5.2, 0, 0.12, 0.07, "plate", 4.0)
            bar(m, at, q[0], q[1], 5.5, 9.0, 0, 0.12, 0.07, "plate", 4.0)
        m.bevel((min(x, x - s * 0.7), 0, 0.0), (max(x, x - s * 0.7), 9.0, 1.0), 0.12, "plate-dark", 2.0, ("X" if s > 0 else "x") + "yY")
        m.tube([(x, 2.7, 6.2), (x - s * 0.55, 2.7, 6.2)], 0.75, 12, "rustpipe", 2.0)
        ring = [(x - s * 0.55, 2.7 + 0.8 * math.cos(2 * math.pi * k / 12), 6.2 + 0.8 * math.sin(2 * math.pi * k / 12)) for k in range(13)]
        m.tube(ring, 0.1, 5, "iron", IRON)
        m.panel((x - s * 0.3, 2.7, 6.2), (-s, 0, 0), 1.3, 1.3, "socket")
        # The pier: a stepped foot in the slime, a plated shaft, brackets up to the girder.
        px = s * 10.5
        m.bevel((px - 0.8, 0, -0.0), (px + 0.8, 1.0, 1.0), 0.12, "plate-slimed", 2.0, "yzZ")
        m.bevel((px - 0.5, 1.0, 0.1), (px + 0.5, 8.6, 0.9), 0.1, "plate-dark", 2.0, "yY")
        for y in (3.4, 6.0):
            m.bevel((px - 0.58, y, 0.02), (px + 0.58, y + 0.35, 0.98), 0.06, "iron", IRON)
        for t in (-1, 1):
            m.beam((px + t * 0.45, 6.9, 0.5), (px + t * 1.9, 8.6, 0.5), 0.3, 0.3, "plate-dark", 2.0)
        # A caged green lamp on the wall.
        m.bevel((min(x, x - s * 0.24), 5.95, 5.55), (max(x, x - s * 0.24), 6.65, 6.45), 0.05, "iron", IRON, "X" if s > 0 else "x")
        m.bevel((min(x - s * 0.24, x - s * 0.34), 6.05, 5.65), (max(x - s * 0.24, x - s * 0.34), 6.55, 6.35), 0.05, "lamp-green", 1.0, "X" if s > 0 else "x")
    # The girder: an I-beam with stiffeners, and purlins along the roof.
    m.box((-half, 8.6, 0.0), (half, 8.8, 1.0), "iron", IRON, "yYzZ")
    m.box((-half, 8.8, 0.4), (half, 9.9, 0.6), "iron", IRON, "zZ")
    m.box((-half, 9.9, 0.0), (half, 10.1, 1.0), "iron", IRON, "yYzZ")
    for x in (-14, -10.5, -7, -3.5, 0, 3.5, 7, 10.5, 14):
        for z0, z1, d in ((0.06, 0.4, "z"), (0.6, 0.94, "Z")):
            m.box((x - 0.05, 8.8, z0), (x + 0.05, 9.9, z1), "iron", IRON, "xX" + d)
    for x in (-12.6, -4.2, 4.2, 12.6):  # clear of the imps' heads (at 2.6, 8.4 and -5.8)
        m.extrude([(x - 0.2, H), (x - 0.2, H - 0.4), (x + 0.2, H - 0.4), (x + 0.2, H)][::-1],
                  L, 4.0, "plate-dark", 2.0, caps=False)
    m.bevel((-1.6, 8.3, 0.05), (1.6, 8.6, 0.95), 0.06, "iron", IRON, "Y")
    m.panel((0, 8.29, 0.5), (0, -1, 0), 3.0, 0.7, "light-panel", up=(0, 0, 1))
    lamplight(m, (0, 8.0, 0.5))
    m.halo((-10.5, 4.0, 6.0), 9, "halo-green")
    m.halo((10.5, 4.0, 6.0), 9, "halo-green")
    f = Mesh("slime-hall.far", "far version")
    far_shell(f, half, H, L, rib=False)
    for s in (-1, 1):
        a, b = sorted((s * 5.6, s * half))
        f.face([(a, 0.06, 0), (b, 0.06, 0), (b, 0.06, L), (a, 0.06, L)], (0, 1, 0), material="drape-slime")
        f.box((s * 10.5 - 0.5, 0, 0), (s * 10.5 + 0.5, 8.6, 1), "plate-dark", 2.0, "xXzZ")
        f.box((min(s * 5, s * 5.6), 0, 0), (max(s * 5, s * 5.6), 0.35, L), "hazard", 1.5, "xXY")
    f.box((-half, 8.6, 0), (half, 10.1, 1), "iron", IRON, "yYzZ")
    return m, f


def gate_hall():
    """The Gate Room's chamber, 12 m of it: 24 m wide, 14 m high, haunched buttresses up its walls carrying conduits
    that glow orange towards the gate, wall panels and a gallery ledge between them, red alert lamps, housed lights."""
    L, half, H = 12.0, 12.0, 14.0
    m = Mesh("gate-hall", "the Gate Room's chamber, 12 m, 24 m wide and 14 m high, bent along the road")
    m.tone = hall_tone(H)
    shell(m, half, H, L, 4.0, cove=1.6)
    for z in (0.0, 6.0):
        rib(m, half, H, z, 1.6, 1.2, 1.6, "plate-dark", 2.0, 0.2)
        for s in (-1, 1):
            xc = s * (half - 1.2)
            at = around((xc, 0, z + 0.8), (-s, 0, 0))
            m.panel(at(0, 6.15, 0.04), (-s, 0, 0), 0.5, 10.3, "conduit")
            for t in (-1, 1):
                bar(m, at, min(t * 0.25, t * 0.42), max(t * 0.25, t * 0.42), 0.9, 11.2, 0, 0.16, 0.04, "iron", IRON)
            for y in (0.9, 3.6, 6.2, 8.8, 11.2):
                bar(m, at, -0.52, 0.52, y - 0.14, y + 0.14, 0, 0.24, 0.05, "iron", IRON)
    for s in (-1, 1):
        x = s * half
        at = around((x, 0, 0), (-s, 0, 0))
        for z0, z1 in ((1.8, 5.8), (7.8, 11.8)):
            q = sorted((s * z0, s * z1))
            for y0, y1 in ((1.3, 4.6), (5.6, 8.4), (10.2, 12.0)):
                bar(m, at, q[0], q[1], y0, y1, 0, 0.14, 0.08, "plate", 4.0)
            bar(m, at, q[0], q[1], 4.8, 5.15, 0, 0.6, 0.06, "plate-dark", 2.0)
        for z in (3.8,):
            bar(m, at, s * z - 0.7, s * z + 0.7, 8.7, 10.0, 0, 0.2, 0.06, "iron", IRON)
            bar(m, at, s * z - 0.45, s * z + 0.45, 8.95, 9.75, 0.2, 0.36, 0.08, "lamp-red", 1.0)
        m.halo((x - s * 0.8, 9.4, 3.8), 4.5, "halo-red")
        pipe_run(m, x - s * 0.42, 12.55 - 0.2, 0.2, L, "rustpipe", 8)
    for x in (-5, 5):
        lamp_panel(m, x, H, 3.8, 3.0, 3.0)
        lamp_panel(m, x, H, 9.8, 3.0, 3.0)
    lamplight(m, (0, H - 2, 6.0))
    f = Mesh("gate-hall.far", "far version")
    far_shell(f, half, H, L, rib=False, lamp=((-5, 3.8, 3, 3), (5, 3.8, 3, 3), (-5, 9.8, 3, 3), (5, 9.8, 3, 3)))
    for z in (0.0, 6.0):
        for s in (-1, 1):
            f.box((min(s * half, s * (half - 1.2)), 0, z), (max(s * half, s * (half - 1.2)), H, z + 1.6), "plate-dark", 2.0, ("X" if s < 0 else "x") + "zZ")
            f.panel((s * (half - 1.24), 6.15, z + 0.8), (-s, 0, 0), 0.5, 10.3, "conduit")
        f.box((-half, H - 1.2, z), (half, H, z + 1.6), "plate-dark", 2.0, "yzZ")
    return m, f


def gate_frame():
    """The gate's frame at the Gate Room's far end, across the road (placed at the gate, facing the riders coming): a
    thick end wall, 25 m wide and 14.6 m high, round an opening 15 m wide and 10 m high where the gate's ring stands;
    a deep striped frame, two emitters (finned columns round a glowing core) and the machine over the opening, piped to
    them. Beyond it is Hell: its back is broken red rock."""
    m = Mesh("gate-frame", "the gate's frame: the Gate Room's end wall round the opening, emitters either side")
    m.tone = grounded(3.0, 0.6, 0.62)
    W, H, ow, oh = 12.6, 14.6, 7.5, 10.0
    for (x0, x1, y0, y1) in ((-W, -ow, -1, H), (ow, W, -1, H), (-ow, ow, oh, H)):
        m.face([(x0, y0, 0), (x1, y0, 0), (x1, y1, 0), (x0, y1, 0)], (0, 0, -1), material="plate", scale=4.0)
    for s in (-1, 1):
        m.face([(s * W, -1, 0), (s * W, -1, 1.5), (s * W, H, 1.5), (s * W, H, 0)], (s, 0, 0), material="plate-dark", scale=4.0)
    m.face([(-W, H, 0), (W, H, 0), (W, H, 1.5), (-W, H, 1.5)], (0, 1, 0), material="plate-dark", scale=4.0)
    # Its back: rock, its edges on the wall's so nothing gapes, broken out up to a metre between.
    r = rng(91)

    def rock(x0, x1, y0, y1, nx, ny):
        g = {}
        for i in range(nx + 1):
            for j in range(ny + 1):
                edge = i in (0, nx) or j in (0, ny)
                g[i, j] = (x0 + (x1 - x0) * (i + (0 if edge else r.uniform(-0.25, 0.25))) / nx,
                           y0 + (y1 - y0) * (j + (0 if edge else r.uniform(-0.25, 0.25))) / ny, 1.5 + (0 if edge else r.uniform(0.25, 1.1)))
        m.sheet(lambda i, j: g[i, j], nx, ny, (0, 0, 1), "cliff", scale=8.0)

    rock(-W, -ow, -1, H, 3, 7)
    rock(ow, W, -1, H, 3, 7)
    rock(-ow, ow, oh, H, 7, 3)
    # The opening's frame: a striped casing, its inner arris cut back, with bolted shoes.
    for s in (-1, 1):
        x0, x1 = sorted((s * (ow + 0.45), s * (ow - 0.57)))
        m.bevel((x0, 0, -0.55), (x1, oh + 0.45, 1.65), 0.14, "hazard", 2.0, "yY")
        m.bevel((min(x0, s * (ow - 0.6)) - (0.1 if s < 0 else 0), 0, -0.7), (max(x1, s * (ow - 0.6)) + (0.1 if s > 0 else 0), 0.9, 1.8), 0.08, "iron", IRON, "y")
    m.bevel((-ow - 0.45, oh - 0.6, -0.55), (ow + 0.45, oh + 0.45, 1.65), 0.14, "hazard", 2.0)
    # The emitters.
    for s in (-1, 1):
        c = (s * 9.9, -1.35)
        m.lathe([(1.7, 0, "plate-dark"), (1.7, 0.5, "plate-dark"), (1.45, 0.75, "plate-dark"), (1.45, 1.0, "plate-dark"), (0.85, 1.05)], 14, "plate-dark", 2.0, c, crease=20)
        m.lathe([(0.8, 1.0), (0.8, 11.5)], 12, "conduit", 2.0, c)
        for y in (2.0, 4.0, 6.0, 8.0, 10.0):
            m.lathe([(0.78, y, "iron"), (1.3, y + 0.12, "iron"), (1.45, y + 0.25, "iron"), (1.45, y + 0.5, "iron"), (1.3, y + 0.63, "iron"), (0.78, y + 0.75)], 14, "iron", IRON, c, crease=20)
        for k in range(4):  # the bars that carry the rings
            a = math.pi / 4 + k * math.pi / 2
            m.beam((c[0] + 1.3 * math.cos(a), 0.7, c[1] + 1.3 * math.sin(a)), (c[0] + 1.3 * math.cos(a), 11.6, c[1] + 1.3 * math.sin(a)), 0.26, 0.26, "plate-dark", 2.0)
        m.lathe([(0.8, 11.4, "plate-dark"), (1.55, 11.4, "plate-dark"), (1.65, 11.7, "plate-dark"), (1.45, 12.4, "plate-dark"), (0.7, 12.8, "plate-dark"), (0, 12.9)], 14, "plate-dark", 2.0, c, crease=20)
        m.tube([(c[0], 12.7, c[1]), (c[0], 13.4, c[1]), (c[0] - s * 0.5, 13.75, c[1]), (s * 6.6, 13.75, c[1]), (s * 6.0, 13.4, c[1]), (s * 6.0, 12.3, -0.9)], 0.24, 8, "rustpipe", 2.0)
        m.halo((s * 9.9, 6.0, -2.9), 10, "halo-gate")
        for y in (2.5, 7.5):  # plates on the wall behind
            at = around((s * 11.0, 0, 0), (0, 0, -1))
            bar(m, at, -1.4, 1.4, y, y + 4.4, 0, 0.14, 0.08, "plate-dark", 4.0)
    # The machine over the opening.
    m.bevel((-6.5, 10.75, -1.7), (6.5, 12.4, 0), 0.2, "plate-dark", 2.0, "Z")
    m.panel((0, 11.55, -1.715), (0, 0, -1), 11.0, 0.7, "conduit")
    for k in range(9):
        x = -5.6 + 1.4 * k
        m.bevel((x - 0.12, 11.05, -1.86), (x + 0.12, 12.05, -1.68), 0.04, "iron", IRON, "Z")
    for x in (-4.0, 0.0, 4.0):
        beacon(m, (x, 12.4, -0.9), 0.32, 0.7)
    f = Mesh("gate-frame.far", "far version")
    f.tone = m.tone
    for (x0, x1, y0, y1) in ((-W, -ow, -1, H), (ow, W, -1, H), (-ow, ow, oh, H)):
        f.face([(x0, y0, 0), (x1, y0, 0), (x1, y1, 0), (x0, y1, 0)], (0, 0, -1), material="plate", scale=4.0)
        q = [(x0, y0, 1.5), (x1, y0, 1.5), (x1, y1, 1.5), (x0, y1, 1.5)]
        for i in range(4):  # the broken rock behind stands out a metre
            f.face([q[i], q[(i + 1) % 4], ((x0 + x1) / 2, (y0 + y1) / 2, 2.5)], (0, 0, 1), material="cliff", scale=8.0)
    for s in (-1, 1):
        f.box((min(s * 7.95, s * 6.9), 0, -0.5), (max(s * 7.95, s * 6.9), oh + 0.4, 1.7), "hazard", 2.0, "xXzZ")
        f.lathe([(1.75, 0), (1.75, 0.8), (1.3, 0.8)], 6, "plate-dark", 2.0, (s * 9.9, -1.35), smooth=False)
        f.lathe([(1.3, 0.8), (1.3, 12.6)], 6, "conduit", 2.0, (s * 9.9, -1.35))
        f.face([(s * W, -1, 0), (s * W, -1, 1.5), (s * W, H, 1.5), (s * W, H, 0)], (s, 0, 0), material="plate-dark", scale=4.0)
        f.halo((s * 9.9, 6.0, -2.9), 10, "halo-gate")
    f.box((-ow, oh - 0.6, -0.5), (ow, oh + 0.4, 1.7), "hazard", 2.0, "yzZ")
    f.box((-6.5, 10.75, -1.7), (6.5, 12.4, 0), "plate-dark", 2.0, "xXyYz")
    f.panel((0, 11.55, -1.72), (0, 0, -1), 11.0, 0.7, "conduit")
    f.face([(-W, H, 0), (W, H, 0), (W, H, 1.5), (-W, H, 1.5)], (0, 1, 0), material="plate-dark", scale=4.0)
    return m, f


# MARK: Doors

def blast_door():
    """A blast door in the base's front: a plated façade 36 m wide and 14 m high, panelled, buttressed and coped, with
    a control booth on it behind raked windows; the doorway 14 m wide and 7 m high in a deep striped casing, and two
    ribbed leaves that slide apart into the wall when a rider comes within 45 m (the `door` parts). Warning lamps over
    it, a light either side, a framed panel for its sign (the `sign-…` models). Its front (-z) is the outside face."""
    m = Mesh("blast-door", "a blast door in a plated façade, its two leaves sliding apart as riders come")
    m.tone = grounded(3.0, 0.58, 0.62)
    W, H, dw, dh = 18.0, 14.0, 7.0, 7.0
    front = around((0, 0, 0), (0, 0, -1))
    # The façade round the doorway, its back, its ends and a coping.
    for (x0, x1, y0, y1) in ((-W, -dw, -1.5, H), (dw, W, -1.5, H), (-dw, dw, dh, H)):
        m.face([(x0, y0, 0), (x1, y0, 0), (x1, y1, 0), (x0, y1, 0)], (0, 0, -1), material="plate", scale=4.0)
        m.face([(x0, y0, 1.2), (x1, y0, 1.2), (x1, y1, 1.2), (x0, y1, 1.2)], (0, 0, 1), material="plate-roof", scale=4.0)
    for s in (-1, 1):
        m.face([(s * W, -1.5, 0), (s * W, -1.5, 1.2), (s * W, H, 1.2), (s * W, H, 0)], (s, 0, 0), material="plate-roof", scale=4.0)
    m.bevel((-W - 0.15, H - 0.1, -0.35), (W + 0.15, H + 0.4, 1.4), 0.1, "plate-dark", 2.0)
    m.bevel((-W - 0.1, -1.5, -0.3), (-dw - 1.2, 0.7, 0), 0.1, "plate-dark", 2.0, "yZ")
    m.bevel((dw + 1.2, -1.5, -0.3), (W + 0.1, 0.7, 0), 0.1, "plate-dark", 2.0, "yZ")
    for s in (-1, 1):
        # Buttresses, stepped, a slab light on each bay beyond.
        x0, x1 = sorted((s * (dw + 2.6), s * (dw + 5.0)))
        m.bevel((x0, -1.5, -1.8), (x1, 8.2, 0), 0.16, "plate-dark", 2.0, "yYZ")
        m.face([(x0, 8.2, -1.8), (x1, 8.2, -1.8), (x1, 9.4, -0.9), (x0, 9.4, -0.9)], (0, 1, -1), material="plate-dark")
        for x, o in ((x0, -1), (x1, 1)):
            m.face([(x, 8.2, -1.8), (x, 9.4, -0.9), (x, 9.4, 0), (x, 8.2, 0)], (o, 0, 0), material="plate-dark")
        m.bevel((x0, 9.4, -0.9), (x1, 13.2, 0), 0.12, "plate-dark", 2.0, "yZ")
        m.bevel((x0 - 0.12, -1.5, -1.95), (x1 + 0.12, 1.0, 0), 0.1, "iron", IRON, "yZ")
        for y0, y1 in ((1.2, 6.2), (6.5, 9.8), (10.1, 13.5)):
            a, b = sorted((-s * 12.3, -s * 17.8))
            bar(m, front, a, b, y0, y1, 0, 0.16, 0.09, "plate", 4.0)
        c = s * 11.0 * -1
        bar(m, front, c - 0.75, c + 0.75, 5.85, 6.95, 1.8, 2.06, 0.06, "iron", IRON)
        m.panel(front(c, 6.4, 2.07), (0, 0, -1), 1.2, 0.8, "light-panel")
        m.panel(front(-s * 15.0, 3.6, 0.175), (0, 0, -1), 1.7, 1.7, "socket")
        m.panel(front(-s * 15.0, 3.6, 0.19), (0, 0, -1), 1.8, 1.8, "grille")
    # The doorway's casing: striped, deep, its edges cut back, iron shoes.
    for s in (-1, 1):
        x0, x1 = sorted((s * dw, s * (dw + 1.1)))
        m.bevel((x0, 0, -0.6), (x1, dh, 1.35), 0.12, "hazard", 2.0, "yY")
        m.bevel((x0 - (0 if s > 0 else 0.12), 0, -0.75), (x1 + (0.12 if s > 0 else 0), 0.8, 1.45), 0.08, "iron", IRON, "y")
    m.bevel((-dw - 1.1, dh, -0.6), (dw + 1.1, dh + 1.05, 1.35), 0.12, "hazard", 2.0)
    for x in (-3.0, 3.0):
        m.bevel((x - 0.6, dh + 1.05, -0.62), (x + 0.6, dh + 1.2, 0), 0.03, "iron", IRON, "Z")
        m.bevel((x - 0.45, dh + 1.2, -0.52), (x + 0.45, dh + 1.8, -0.05), 0.12, "lamp-amber", 1.0, "y")
        m.halo((x, dh + 1.7, -0.9), 4, "halo-amber")
    # The sign's panel: striped, in a frame.
    m.panel((0, 10.3, -0.02), (0, 0, -1), 10.4, 2.6, "hazard", ((0, 0), (5.2, 1.3)))
    for s in (-1, 1):
        bar(m, front, min(s * 5.2, s * 5.45), max(s * 5.2, s * 5.45), 8.75, 11.85, 0, 0.24, 0.05, "iron", IRON)
        c = 10.3 + s * 1.425
        bar(m, front, -5.2, 5.2, c - 0.125, c + 0.125, 0, 0.24, 0.05, "iron", IRON)
    # The control booth: raked windows, mullions, a deep roof, an aerial.
    y0, y1 = H + 0.4, H + 3.6
    m.box((-6, y0, 1.19), (6, y1, 1.2), "plate-dark", 2.0, "Z")
    for s in (-1, 1):
        m.face([(s * 6, y0, -1.5), (s * 6, y0, 1.2), (s * 6, y1, 1.2), (s * 6, y1, -2.1)], (s, 0, 0), material="plate-dark")
    m.face([(-6, y0, -1.5), (6, y0, -1.5), (6, y0 + 0.9, -1.67), (-6, y0 + 0.9, -1.67)], (0, 0, -1), material="plate-dark")
    m.face([(-6, y0 + 0.9, -1.67), (6, y0 + 0.9, -1.67), (6, y1, -2.1), (-6, y1, -2.1)], (0, -0.2, -1), material="socket")
    m.face([(-6, y0, -1.5), (6, y0, -1.5), (6, y0, 0), (-6, y0, 0)], (0, -1, 0), material="plate-dark")
    for s in (-1, 1):  # brackets under it
        for x in (2.0 * s, 5.5 * s):
            m.beam((x, H - 1.1, -0.05), (x, y0, -1.3), 0.3, 0.3, "iron", 1.0)
    for k in range(5):
        x = -4.72 + 2.36 * k
        m.face([(x + 1.08, y0 + 1.05, -1.72), (x - 1.08, y0 + 1.05, -1.72), (x - 1.08, y1 - 0.2, -2.09), (x + 1.08, y1 - 0.2, -2.09)], (0, -0.2, -1),
               [(0, 0), (1, 0), (1, 1), (0, 1)], "light-panel")
    for k in range(6):
        x = -5.9 + 2.36 * k
        m.beam((x, y0 + 0.9, -1.7), (x, y1, -2.13), 0.18, 0.18, "iron")
    m.beam((-6, y0 + 0.92, -1.72), (6, y0 + 0.92, -1.72), 0.2, 0.2, "iron")
    m.bevel((-6.4, y1, -2.5), (6.4, y1 + 0.35, 1.5), 0.1, "plate-roof", 4.0)
    m.lathe([(0.5, y1 + 0.35), (0.42, y1 + 0.8), (0.0, y1 + 0.85)], 10, "iron", IRON, (4.2, -0.2))
    m.beam((4.2, y1 + 0.8, -0.2), (4.2, y1 + 2.6, -0.2), 0.07, 0.07, "iron")
    # The two leaves, each its own part, sliding apart into the façade (pivots at their bottom middles).
    hw = dw / 2
    for s_ in (-1, 1):
        cx = s_ * hw
        m.part("door", (cx, 0, 0.6), f"opens {'left' if s_ < 0 else 'right'} {dw - 0.2:g} 45")
        m.bevel((cx - hw, 0, 0.3), (cx + hw, dh, 0.9), 0.05, "door-plate", 2.0, "y")
        lead = s_ * 0.8
        for z, n in ((0.3, -1), (0.9, 1)):
            at = around((cx, 0, z), (0, 0, n))
            a = lambda x: (x - cx) * (-1 if n < 0 else 1)  # noqa: E731
            q = sorted((a(0.0 + s_ * 0.05), a(lead)))
            m.panel(at((q[0] + q[1]) / 2, dh / 2, 0.012), (0, 0, n), q[1] - q[0], dh - 0.3, "hazard", ((0, 0), (0.375, 3.35)))
            q = sorted((a(s_ * 1.05), a(s_ * (dw - 0.25))))
            for y0, y1 in ((0.35, 2.3), (2.75, 4.7), (5.15, 6.7)):  # three raised panels, iron ribs between
                bar(m, at, q[0], q[1], y0, y1, 0, 0.1, 0.07, "door-plate", 2.0)
            for y in (2.52, 4.92):
                bar(m, at, q[0], q[1], y - 0.13, y + 0.13, 0, 0.18, 0.05, "iron", IRON)
        m.end_part()
    f = Mesh("blast-door.far", "far version")
    f.tone = m.tone
    f.box((-W, -1.5, 0), (-dw, H + 0.4, 1.2), "plate", 4.0, "xYzZ")
    f.box((dw, -1.5, 0), (W, H + 0.4, 1.2), "plate", 4.0, "XYzZ")
    f.box((-dw, dh, 0), (dw, H + 0.4, 1.2), "plate", 4.0, "yYzZ")
    for s in (-1, 1):
        x0, x1 = sorted((s * (dw + 2.6), s * (dw + 5.0)))
        f.box((x0, -1.5, -1.8), (x1, 8.8, 0), "plate-dark", 2.0, "xXYz")
        x0, x1 = sorted((s * dw, s * (dw + 1.1)))
        f.box((x0, 0, -0.6), (x1, dh, 1.35), "hazard", 2.0, "xXzZ")
        f.part("door", (s * hw, 0, 0.6), f"opens {'left' if s < 0 else 'right'} {dw - 0.2:g} 45")
        f.box((min(0, s * dw), 0, 0.3), (max(0, s * dw), dh, 0.9), "door-plate", 2.0, "xXzZ")
        f.end_part()
    f.box((-dw - 1.1, dh, -0.6), (dw + 1.1, dh + 1.05, 1.35), "hazard", 2.0, "yYzZ")
    f.panel((0, 10.3, -0.04), (0, 0, -1), 10.4, 2.6, "hazard", ((0, 0), (5.2, 1.3)))
    f.box((-6, H + 0.4, -1.8), (6, H + 3.6, 1.2), "plate-dark", 2.0, "xXyzZ")
    f.box((-6.4, H + 3.6, -2.5), (6.4, H + 3.95, 1.5), "plate-roof", 4.0)
    f.tube([(4.2, H + 3.95, -0.2), (4.2, H + 6.2, -0.2)], [0.12, 0.04], 3, "iron", IRON, smooth=False)
    f.panel((0, H + 2.4, -1.84), (0, 0, -1), 11.0, 1.8, "light-panel")
    return m, f


def bulkhead_wall(name, W, H, about):
    """A wall across the base between two halls of different sizes: panelled plate on both faces, a doorway 14 m wide
    and 7 m high through it (the road's) in a deep striped casing, a lit strip over it, its edges and top closed."""
    m = Mesh(name, about)
    m.tone = grounded(3.0, 0.6, 0.62)
    dw, dh, t = 7.0, 7.0, 1.0
    for z, n in ((0, -1), (t, 1)):
        at = around((0, 0, z), (0, 0, n))
        for (x0, x1, y0, y1) in ((-W, -dw, -1.5, H), (dw, W, -1.5, H), (-dw, dw, dh, H)):
            m.face([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], (0, 0, n), material="plate-dark", scale=4.0)
        side = W - dw - 0.7
        cols = 2 if side > 5 else 1
        if side > 1.2:
            for s in (-1, 1):
                for c in range(cols):
                    a0 = dw + 0.75 + (side - 0.1) * c / cols
                    a1 = dw + 0.75 + (side - 0.1) * (c + 1) / cols - 0.25
                    y = 0.6
                    while y + 2.4 < H - 0.4:
                        bar(m, at, min(s * a0, s * a1), max(s * a0, s * a1), y, y + 2.4, 0, 0.13, 0.07, "plate", 4.0)
                        y += 2.7
        if H - dh > 2.2:
            m.panel(at(0, dh + 1.2, 0.02), (0, 0, n), 8.0, 0.5, "light-panel", ((0, 0), (4, 0.5)))
            for s in (-1, 1):
                bar(m, at, -4.1, 4.1, dh + 1.2 + s * 0.33 - 0.08, dh + 1.2 + s * 0.33 + 0.08, 0, 0.18, 0.04, "iron", IRON)
        if H - dh > 5:
            for k in range(4):
                bar(m, at, -6.9 + 3.5 * k, -3.65 + 3.5 * k, dh + 2.2, H - 0.8, 0, 0.13, 0.08, "plate", 4.0)
    m.face([(-W, H, 0), (W, H, 0), (W, H, t), (-W, H, t)], (0, 1, 0), material="plate-roof")
    for s in (-1, 1):
        m.face([(s * W, -1.5, 0), (s * W, -1.5, t), (s * W, H, t), (s * W, H, 0)], (s, 0, 0), material="plate-roof")
        x0, x1 = sorted((s * (dw + 0.45), s * (dw - 0.47)))
        m.bevel((x0, 0, -0.35), (x1, dh, t + 0.35), 0.12, "hazard", 2.0, "yY")
        m.bevel((min(x0, s * (dw - 0.5)) - (0.08 if s < 0 else 0), 0, -0.45), (max(x1, s * (dw - 0.5)) + (0.08 if s > 0 else 0), 0.7, t + 0.45), 0.07, "iron", IRON, "y")
    m.bevel((-dw - 0.45, dh - 0.5, -0.35), (dw + 0.45, dh + 0.45, t + 0.35), 0.12, "hazard", 2.0)
    f = Mesh(name + ".far", "far version")
    f.tone = m.tone
    f.box((-W, -1.5, 0), (-dw, H, t), "plate-dark", 4.0, "xYzZ")
    f.box((dw, -1.5, 0), (W, H, t), "plate-dark", 4.0, "XYzZ")
    f.box((-dw, dh, 0), (dw, H, t), "plate-dark", 4.0, "yYzZ")
    for s in (-1, 1):
        x0, x1 = sorted((s * (dw + 0.45), s * (dw - 0.5)))
        f.box((x0, 0, -0.35), (x1, dh, t + 0.35), "hazard", 2.0, "xXzZ")
    f.box((-dw - 0.45, dh - 0.5, -0.35), (dw + 0.45, dh + 0.45, t + 0.35), "hazard", 2.0, "yYzZ")
    return m, f


SIGNS = ["OUTPOST 7", "CRAG YARD", "DEEP WING", "RETURN"]


def sign(row):
    """A sign for a blast door's panel (signs.png, row `row`): a lit box 9.6 x 2.2 m in an iron case, standing off the
    façade, a stud at each corner."""
    def make():
        m = Mesh("sign-" + SIGNS[row].split()[0].lower(), f"the sign {SIGNS[row]!r} over a blast door")
        v0, v1 = 1 - (row + 1) / 4, 1 - row / 4
        m.panel((0, 10.3, -0.16), (0, 0, -1), 9.6, 2.2, "signs", ((0, v0), (1, v1)))
        at = around((0, 10.3, 0), (0, 0, -1))
        for s in (-1, 1):
            bar(m, at, min(s * 4.8, s * 4.98), max(s * 4.8, s * 4.98), -1.28, 1.28, 0.03, 0.26, 0.05, "iron", IRON, skip=False)
            bar(m, at, -4.8, 4.8, min(s * 1.1, s * 1.28), max(s * 1.1, s * 1.28), 0.03, 0.26, 0.05, "iron", IRON, skip=False)
            for t in (-1, 1):
                bar(m, at, s * 4.89 - 0.06, s * 4.89 + 0.06, t * 1.19 - 0.06, t * 1.19 + 0.06, 0.26, 0.3, 0.02, "iron", IRON)
        return m, None
    return make


def wall_terminal():
    """A computer terminal against a corridor's wall (+x towards it), facing the road: a 4 m cabinet, its face let into
    a chamfered case, two lit screens in deep bezels, a lamp strip."""
    m = Mesh("wall-terminal", "a computer cabinet set into a corridor wall, its screens lit")
    m.tone = grounded(1.0, 0.65, 0.65)
    cabinet(m, around((0.35, 0, 0), (-1, 0, 0)), 4.0, 4.6, 0.5)
    m.box((-0.15, 4.59, -1.9), (0.35, 4.6, 1.9), "plate-dark", 2.0, "Y")
    return m, None


def hall_end():
    return bulkhead_wall("hall-end", 17.2, 15.2, "a wall across the base between a corridor and a great hall, a doorway through it")


def deck_end():
    return bulkhead_wall("deck-end", 9.9, 9.4, "a wall across the base between a corridor and the Control Deck, a doorway through it")


def wall_crack():
    """A crack in a corridor's wall where Hell is coming through: the plate torn and peeled back round a ragged hole,
    red rock bursting out of it in broken lumps, lava glowing in the dark between them. Stands against the wall (+x
    towards it), facing the road."""
    m = Mesh("wall-crack", "a ragged burst of red rock through a wall, lava in its seams")
    m.tone = grounded(1.0, 0.7, 0.6)
    r = rng(71)
    n = 13  # the hole lies just before the corridor's raised wall panels (0.1 m proud of its wall)
    ring = []
    for k in range(n):
        a = 2 * math.pi * k / n
        q = r.uniform(0.78, 1.05) * (1.12 if k % 2 else 0.88)
        ring.append((2.4 + q * 1.75 * math.sin(a), q * 1.35 * math.cos(a)))
    m.fan([(-0.12, y, z) for y, z in ring], (-1, 0, 0), 2.0, "lava")
    for k in range(n):  # the torn plate, each tongue bent out into the corridor
        (y0, z0), (y1, z1) = ring[k], ring[(k + 1) % n]
        my, mz = (y0 + y1) / 2, (z0 + z1) / 2
        g = r.uniform(1.12, 1.3)
        tip = (-r.uniform(0.24, 0.42), 2.4 + (my - 2.4) * g, mz * g)
        o = (-0.12, 2.4 + (my - 2.4) * 1.03, mz * 1.03)
        m.face([(-0.115, y0, z0), (-0.115, y1, z1), tip], (-1, (2.4 - my) * 0.8, -mz * 0.8), material="plate-dark", scale=2.0)
        back = (tip[0] + 0.05, tip[1] - (my - 2.4) * 0.05, tip[2] - mz * 0.05)
        m.face([(-0.112, y0, z0), (-0.112, y1, z1), back], (0.2, my - 2.4, mz), material="plate-dark", scale=2.0, tints=[0.6] * 3)
        for q0, q1 in (((-0.115, y0, z0), tip), (tip, (-0.115, y1, z1))):  # the plate's torn thickness
            mid = tuple((i + j) / 2 for i, j in zip(q0, q1))
            m.face([q0, q1, back], (mid[0] - back[0], mid[1] - back[1], mid[2] - back[2]), material="iron", scale=1.0)
    lumps = [(0.2, 2.2, 0.1, 0.72), (0.1, 3.1, -0.45, 0.5), (0.1, 3.2, 0.4, 0.42), (0.1, 1.5, 0.55, 0.52), (0.1, 1.45, -0.4, 0.5),
             (0.12, 2.4, -0.85, 0.4), (0.12, 2.5, 0.95, 0.4), (0.1, 3.75, 0.0, 0.34), (-0.3, 0.22, 0.4, 0.3), (-0.35, 0.16, -0.5, 0.22), (-0.15, 0.3, -0.05, 0.36)]
    for k, (x, y, z, d) in enumerate(lumps):
        m.rock((x, y, z), (d * 0.85, d, d), 710 + k, 1 if d > 0.45 else 0, 0.18, "redrock", 2.0, floor=0.0, flats=3)
    m.halo((-0.6, 2.4, 0), 3.5, "halo-fire")
    return m, None


# MARK: The outpost's yard

def crate_at(m, x, y, z, w=1.6, h=1.6, turn=0.0):
    """A steel crate: a pressed panel each side in a frame of corner posts and rails, castings at its corners, on
    skids. `turn` degrees about its upright."""
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    at = lambda p: (x + p[0] * c - p[2] * s, y + p[1], z + p[0] * s + p[2] * c)  # noqa: E731
    k = Mesh("k")
    q, t = w / 2, 0.09
    for n in ((0, 0, -1), (1, 0, 0), (0, 0, 1), (-1, 0, 0)):
        k.panel((n[0] * (q - 0.05), h / 2, n[2] * (q - 0.05)), n, w - 0.1, h - 0.1, "crate")
    k.panel((0, h - 0.05, 0), (0, 1, 0), w - 0.1, w - 0.1, "crate", up=(0, 0, 1))
    for sx in (-1, 1):
        for sz in (-1, 1):
            px, pz = sx * (q - t), sz * (q - t)
            k.bevel((px - t, 0.0, pz - t), (px + t, h, pz + t), 0.025, "iron", IRON, "y")
        for y0 in (0.06, h - 0.17):
            a = sorted((sx * q - sx * 0.01, sx * (q - 0.13)))
            k.bevel((a[0], y0, -q + 2 * t), (a[1], y0 + 0.15, q - 2 * t), 0.02, "iron", IRON, "zZ")
            k.bevel((-q + 2 * t, y0, a[0]), (q - 2 * t, y0 + 0.15, a[1]), 0.02, "iron", IRON, "xX")
    for (mat, faces), _ in zip(k.groups, k.group_part):
        for f in faces:
            pts = [at(k.v[v - 1]) for v, _ in f]
            m.face(pts, None, [k.vt[t_ - 1] for _, t_ in f], mat, tints=[k.tint.get(v, 1.0) for v, _ in f])


def drum_at(m, x, y, z, turn=0.0, sides=14, r=0.42, h=1.2):
    """A drum: rolled rims, two pressed ribs, its label facing out, a recessed lid with its bung."""
    a = 0.028
    prof = [(r - 0.02, 0), (r + a, 0.02), (r + a, 0.07), (r, 0.09), (r, 0.36), (r + a, 0.40), (r, 0.44), (r, 0.76), (r + a, 0.80), (r, 0.84), (r, 1.11), (r + a, 1.13),
            (r + a, 1.18), (r - 0.01, 1.2)]
    k = Mesh("k")
    m.use("drum")
    for i in range(len(prof) - 1):
        (r0, y0), (r1, y1) = prof[i], prof[i + 1]
        slope = (r0 - r1) / max(1e-6, math.hypot(r1 - r0, y1 - y0))
        for q in range(sides):
            a0, a1 = 2 * math.pi * q / sides + turn, 2 * math.pi * (q + 1) / sides + turn
            p = lambda rr, yy, aa: (x + rr * math.cos(aa), y + yy, z + rr * math.sin(aa))  # noqa: E731
            u0 = (2 * (sides - q) / sides) - (1 if 2 * (sides - q) / sides > 1.0001 else 0)
            u1 = u0 - 2 / sides
            nn = lambda aa: (math.cos(aa) * math.sqrt(1 - slope * slope), slope, math.sin(aa) * math.sqrt(1 - slope * slope))  # noqa: E731
            m.face([p(r0, y0, a0), p(r0, y0, a1), p(r1, y1, a1), p(r1, y1, a0)], nn((a0 + a1) / 2),
                   [(u0, y0 / h), (u1, y0 / h), (u1, y1 / h), (u0, y1 / h)], normals=[nn(a0), nn(a1), nn(a1), nn(a0)],
                   tints=[1.12 if r0 > r + 0.01 else 0.95] * 2 + [1.12 if r1 > r + 0.01 else 0.95] * 2)
    ring = [(x + (r - 0.01) * math.cos(2 * math.pi * q / sides + turn), z + (r - 0.01) * math.sin(2 * math.pi * q / sides + turn)) for q in range(sides)]
    for q in range(sides):
        (xa, za), (xb, zb) = ring[q], ring[(q + 1) % sides]
        i = lambda px, pz: (x + (px - x) * 0.94, y + h - 0.05, z + (pz - z) * 0.94)  # noqa: E731
        m.face([(xa, y + h, za), (xb, y + h, zb), i(xb, zb), i(xa, za)], (x - xa, 0.5, z - za), material="iron", scale=IRON)
    m.fan([i(*p) for p in ring], (0, 1, 0), IRON, "iron")
    m.lathe([(0.06, y + h - 0.05), (0.055, y + h - 0.01), (0, y + h - 0.01)], 6, "iron", IRON, (x + 0.22 * math.cos(turn), z + 0.22 * math.sin(turn)))


def crate():
    """A steel crate, 1.6 m: pressed panels in a frame of posts and rails."""
    m = Mesh("crate", "a steel crate, 1.6 m")
    m.tone = grounded(0.5, 0.7)
    crate_at(m, 0, 0, 0)
    return m, None


def drum():
    """A drum, 1.2 m tall, ribbed, its label facing out."""
    m = Mesh("drum", "a rust-red drum, 1.2 m")
    m.tone = grounded(0.4, 0.7)
    drum_at(m, 0, 0, 0, r=0.392)
    return m, None


def cargo():
    """A stack of the outpost's cargo: crates two high, not quite square to each other, drums beside them, all on a
    planked iron pallet. 5 m across."""
    m = Mesh("cargo", "crates stacked two high and drums on a pallet")
    m.tone = grounded(0.7, 0.6)
    for x in (-2.3, 0, 2.3):
        m.bevel((x - 0.2, 0, -1.4), (x + 0.2, 0.12, 1.4), 0.03, "iron", IRON, "y")
    for k in range(7):
        z = -1.4 + 0.4 * k
        m.bevel((-2.6, 0.12, z), (2.6, 0.2, z + 0.34), 0.025, "iron", IRON)
    crate_at(m, -1.72, 0.2, -0.52, turn=2)
    crate_at(m, 0.04, 0.2, -0.5, turn=-3)
    crate_at(m, -0.85, 1.8, -0.45, turn=8)
    crate_at(m, -1.85, 0.2, 0.82, 1.1, 1.1, turn=-6)
    for k, (x, z) in enumerate(((1.6, -0.75), (2.1, 0.12), (1.2, 0.55), (0.2, 0.85))):
        drum_at(m, x, 0.2, z, turn=1.1 * k + 0.4, sides=12)
    f = Mesh("cargo.far", "far version")
    f.tone = m.tone
    f.box((-2.6, 0, -1.4), (2.6, 0.2, 1.4), "iron", IRON, "xXYzZ")
    for (x, y, z) in ((-1.72, 0.2, -0.52), (0.04, 0.2, -0.5), (-0.85, 1.8, -0.45)):
        f.box((x - 0.8, y, z - 0.8), (x + 0.8, y + 1.6, z + 0.8), "crate", 1.6, "xXYzZ")
    for (x, z) in ((1.6, -0.75), (2.1, 0.12), (1.2, 0.55)):
        f.lathe([(0.44, 0.2), (0.44, 1.4), (0, 1.4)], 6, "drum", 1.0, (x, z))
    return m, f


def crag():
    """A grey crag of the outpost's waste: a tilted mass of layered rock, 26 m long and 14 m high, ledged where its beds
    have broken away, fallen blocks at its foot."""
    m = Mesh("crag", "a grey crag of layered rock, 26 m long, 14 m high")
    m.tone = grounded(4.0, 0.6, 0.7)
    out = oval(31, 20, 12.6, 6.4, 0.1)
    rings = [(-3, 1.02), (1.0, 0.98), (3.2, 0.9), (3.6, 0.8), (6.8, 0.76), (7.2, 0.62), (10.2, 0.56), (10.6, 0.42), (12.4, 0.34)]
    m.massif(31, out, rings, "crag", 6.0, 0.05, 0.08, 1.2, lean=(1.6, 0.5))
    r = rng(33)
    for k in range(9):
        a = r.uniform(0, 2 * math.pi)
        d = r.uniform(0.6, 1.7)
        m.rock((12.2 * math.cos(a), 0.1, 6.2 * math.sin(a)), (d * 1.3, d, d), 340 + k, 1 if d > 1 else 0, 0.15, "crag", 6.0, floor=-1.0)
    f = decimated(m, "crag.far", 90, ["crag"], 6.0, least=3.5)
    return m, f


def toxic_pool():
    """A toxic pool: a ragged sheet of glowing slime lying on the ground (drape), 14 m across, in a rim of crusted stones."""
    m = Mesh("toxic-pool", "a ragged pool of glowing slime on the ground, 14 m across")
    m.tone = grounded(0.5, 0.6)
    r = rng(41)
    n = 20
    ring = []
    for k in range(n):
        a = 2 * math.pi * k / n
        rad = 6.6 * (0.88 + 0.12 * math.sin(3 * a + 1)) * r.uniform(0.92, 1.03)
        ring.append((rad * math.cos(a), rad * math.sin(a)))
    uv = lambda p: (0.5 + p[0] / 6, 0.5 + p[1] / 6)  # noqa: E731
    for k in range(n):
        a, b = ring[k], ring[(k + 1) % n]
        c, d = (a[0] * 0.5, a[1] * 0.5), (b[0] * 0.5, b[1] * 0.5)
        m.face([(c[0], 0.11, c[1]), (d[0], 0.11, d[1]), (b[0], 0.08, b[1]), (a[0], 0.08, a[1])], (0, 1, 0), [uv(c), uv(d), uv(b), uv(a)], "drape-slime")
        m.face([(0, 0.12, 0), (d[0], 0.11, d[1]), (c[0], 0.11, c[1])], (0, 1, 0), [uv((0, 0)), uv(d), uv(c)], "drape-slime")
    stones = []
    for k in range(34):
        a = 2 * math.pi * (k + r.uniform(-0.3, 0.3)) / 34
        i = int(a / (2 * math.pi) * n) % n
        q = math.hypot(*ring[i]) + r.uniform(0.0, 0.55)
        d = r.uniform(0.3, 0.75)
        stones.append(((q * math.cos(a), 0.06, q * math.sin(a)), (d * 1.2, d * 0.85, d), 420 + k, d))
        m.rock((q * math.cos(a), 0.06, q * math.sin(a)), (d * 1.2, d * 0.85, d), 420 + k, 1 if d > 0.6 else 0, 0.16, "crag", 3.0, floor=-0.25)
    m.halo((0, 1.5, 0), 12, "halo-green")
    f = Mesh("toxic-pool.far", "far version")
    f.tone = m.tone
    for k in range(0, n, 4):
        a, b = ring[k], ring[(k + 4) % n]
        f.face([(0, 0.12, 0), (b[0], 0.08, b[1]), (a[0], 0.08, a[1])], (0, 1, 0), [uv((0, 0)), uv(b), uv(a)], "drape-slime")
    # Ten of its own stones: the one that reaches furthest each way, and the biggest of the rest.
    far_ = [max(range(34), key=lambda k: s * stones[k][0][i] + stones[k][1][i]) for i in (0, 2) for s in (-1, 1)]
    far_ += [k for k in sorted(range(34), key=lambda k: -stones[k][3]) if k not in far_][:10 - len(set(far_))]
    for k in sorted(set(far_)):
        c, d, seed, _ = stones[k]
        f.rock(c, d, seed, 0, 0.16, "crag", 3.0, floor=-0.25)
    f.halo((0, 1.5, 0), 12, "halo-green")
    return m, f


def radar_mast():
    """The outpost's radar: a cross-braced lattice tower 22 m high, a railed platform, a turntable and yoke carrying a
    tilted dish, its feed on three struts, a caged red lamp on a mast behind."""
    m = Mesh("radar-mast", "a lattice tower with a dish and a red lamp")
    m.tone = grounded(2.5, 0.62, 0.7)
    h = 22.0
    lattice(m, h, 1.4, 0.7, 7, 0.2, 0.1)
    for x in (-1.45, 1.45):
        for z in (-1.45, 1.45):
            m.bevel((x - 0.22, -1, z - 0.22), (x + 0.22, 0.3, z + 0.22), 0.06, "plate-dark", 2.0, "y")
    m.bevel((-1.3, h, -1.3), (1.3, h + 0.2, 1.3), 0.05, "plate-dark", 2.0)
    for x, z in ((-1.2, -1.2), (1.2, -1.2), (1.2, 1.2), (-1.2, 1.2), (0, 1.2), (-1.2, 0), (1.2, 0)):
        m.beam((x, h + 0.2, z), (x, h + 1.15, z), 0.06, material="iron")
    for y in (h + 0.68, h + 1.12):
        for a, b in (((-1.2, 1.2), (1.2, 1.2)), ((-1.2, -1.2), (-1.2, 1.2)), ((1.2, -1.2), (1.2, 1.2))):
            m.beam((a[0], y, a[1]), (b[0], y, b[1]), 0.05, material="iron")
    m.lathe([(0.6, h + 0.2), (0.6, h + 0.5), (0.42, h + 0.6), (0.36, h + 1.9), (0.0, h + 1.95)], 12, "plate-dark", 2.0)
    # The dish: a bowl facing up and forwards (-z), ribbed behind.
    from kit import unit
    n = unit((0, 0.42, -1))
    e = (1, 0, 0)
    g = unit((0, 1, 0.42))
    c = (0, h + 2.7, -0.75)
    R, N = 3.1, 18

    def at(q, k, back=0.0):
        a = 2 * math.pi * (k % N) / N
        d = 0.24 * (q * q) * R * 0.95 - back
        return tuple(c[i] + q * R * (math.cos(a) * e[i] + math.sin(a) * g[i]) + n[i] * d for i in range(3))

    def nrm(q, k, s):
        a = 2 * math.pi * k / N
        t = 0.48 * q * 0.95
        return unit(tuple(s * (n[i] - t * (math.cos(a) * e[i] + math.sin(a) * g[i])) for i in range(3)))

    qs = [0.0, 0.3, 0.65, 1.0]
    for i in range(3):
        for k in range(N):
            for s, b in ((1, 0.0), (-1, 0.12)):
                ks = [(qs[i], k), (qs[i], k + 1), (qs[i + 1], k + 1), (qs[i + 1], k)]
                m.face([at(q, j, b) for q, j in ks], nrm(qs[i] + 0.1, k + 0.5, s), material="plate" if s > 0 else "plate-dark", scale=2.0,
                       normals=[nrm(q, j, s) for q, j in ks])
    for k in range(N):
        m.face([at(1, k), at(1, k + 1), at(1, k + 1, 0.12), at(1, k, 0.12)], tuple(at(1, k)[i] - c[i] for i in range(3)), material="iron", scale=IRON)
    for k in range(0, N, 3):
        m.beam(at(0.12, k, 0.2), at(0.95, k, 0.2), 0.1, 0.16, "iron", up=n)
    f0 = tuple(c[i] + n[i] * 2.1 for i in range(3))
    for k in (1, 7, 13):
        m.beam(at(0.82, k), f0, 0.07, material="iron")
    m.tube([f0, tuple(f0[i] + n[i] * 0.35 for i in range(3))], [0.24, 0.16], 8, "hazard", 1.0, caps=(True, True))
    for s in (-1, 1):  # the yoke
        m.beam((s * 0.55, h + 1.5, 0.0), (s * 0.55, h + 2.75, -0.35), 0.18, 0.3, "iron", caps=True)
    m.beam((-0.65, h + 1.6, 0), (0.65, h + 1.6, 0), 0.24, 0.3, "iron", caps=True)
    m.beam((-0.65, h + 2.65, -0.4), (0.65, h + 2.65, -0.4), 0.2, 0.2, "iron", caps=True)
    m.beam((0, h + 1.12, 1.2), (0, h + 4.4, 1.2), 0.09, material="iron")
    beacon(m, (0, h + 4.4, 1.2), 0.24, 0.55)
    m.halo((0, h + 4.7, 1.2), 6, "halo-red")
    f = Mesh("radar-mast.far", "far version")
    f.tone = m.tone
    for (x, z) in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        f.beam((x * 1.44, -1, z * 1.44), (x * 0.7, h, z * 0.7), 0.2, material="iron")
    f.box((-1.3, h, -1.3), (1.3, h + 0.2, 1.3), "plate-dark", 2.0, "xXyYzZ")
    f.box((-0.5, h + 0.2, -0.5), (0.5, h + 2.4, 0.5), "plate-dark", 2.0, "xXzZ")
    for s, b in ((1, 0.0), (-1, 0.12)):
        for k in range(0, N, 3):
            f.face([at(0, 0, b), at(1, k, b), at(1, k + 3, b)], tuple(s * x for x in n), material="plate" if s > 0 else "plate-dark", scale=2.0)
    f.box((-0.25, h + 4.4, 0.95), (0.25, h + 4.95, 1.45), "lamp-red", 1.0, "xXYzZ")
    f.halo((0, h + 4.7, 1.2), 6, "halo-red")
    return m, f


ALL = {
    "corridor": corridor, "control-deck": control_deck, "slime-hall": slime_hall, "gate-hall": gate_hall,
    "gate-frame": gate_frame, "blast-door": blast_door, "hall-end": hall_end, "deck-end": deck_end,
    "wall-crack": wall_crack, "wall-terminal": wall_terminal, "sign-outpost": sign(0), "sign-crag": sign(1), "sign-deep": sign(2),
    "sign-return": sign(3), "crate": crate, "drum": drum, "cargo": cargo, "crag": crag,
    "toxic-pool": toxic_pool, "radar-mast": radar_mast,
}
