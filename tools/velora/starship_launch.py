#!/usr/bin/env python3
"""Writes Maps/velora/models/starship-launch.obj: Velora's starship on its pad, as its launch draws it.

A concrete pad 26 m square, a stainless barrel 9 m across and 36 m tall on a 1.8 m skirt, an ogive nose in six rings
(the last two dark tiles), a dark window band, two flaps at the top and two big fins at the bottom (plates 0.35 m
thick, each on a hinge fairing), three engine bells, and the flame: a cone 40 m long under the engines. The parts are
what life.json's timeline moves: `stage-1` (the ship, which lifts) and `flame` (shown while the engines burn, drawn as
light); the pad stands still. Each face is its colour (vertex colours, sRGB), so its materials need no entry in
materials.json.

From the content repository's root:  python3 tools/velora/starship_launch.py
"""
import math
import os

OUT = os.path.join(os.path.dirname(__file__), "..", "..", "Maps", "velora", "models", "starship-launch.obj")

STEEL, STEEL_DARK, TILE, CONCRETE, FLAME = 0xC9CCD0, 0x9A9EA4, 0x1C1C20, 0x7A6F66, 0xFF9E38


class Part:
    def __init__(self, name=None, pivot=(0, 0, 0)):
        self.name, self.pivot = name, pivot
        self.meshes = {}  # material -> (verts [(p, n, colour)], faces [(a, b, c)])

    def mesh(self, colour, name=None):
        key = name or "launch-%06x" % colour
        return self.meshes.setdefault(key, ([], []))

    def tri(self, colour, a, b, c, na=None, nb=None, nc=None, name=None):
        """A triangle, anticlockwise seen from outside; flat unless normals are given."""
        verts, faces = self.mesh(colour, name)
        if na is None:
            u = [b[i] - a[i] for i in range(3)]
            v = [c[i] - a[i] for i in range(3)]
            n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
            length = math.sqrt(sum(x * x for x in n)) or 1
            na = nb = nc = tuple(x / length for x in n)
        base = len(verts)
        for p, n in ((a, na), (b, nb), (c, nc)):
            verts.append((p, n, colour))
        faces.append((base, base + 1, base + 2))

    def quad(self, colour, a, b, c, d, **kw):
        self.tri(colour, a, b, c, **kw)
        self.tri(colour, a, c, d, **kw)


def box(part, colour, centre, size):
    cx, cy, cz = centre
    hx, hy, hz = size[0] / 2, size[1] / 2, size[2] / 2
    c = [(cx + sx * hx, cy + sy * hy, cz + sz * hz) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
    # Indices: (sx, sy, sz) -> 4*sx' + 2*sy' + sz'.
    def p(sx, sy, sz):
        return c[4 * (sx > 0) + 2 * (sy > 0) + (sz > 0)]
    part.quad(colour, p(-1, -1, 1), p(1, -1, 1), p(1, 1, 1), p(-1, 1, 1))      # +z
    part.quad(colour, p(1, -1, -1), p(-1, -1, -1), p(-1, 1, -1), p(1, 1, -1))  # -z
    part.quad(colour, p(1, -1, 1), p(1, -1, -1), p(1, 1, -1), p(1, 1, 1))      # +x
    part.quad(colour, p(-1, -1, -1), p(-1, -1, 1), p(-1, 1, 1), p(-1, 1, -1))  # -x
    part.quad(colour, p(-1, 1, 1), p(1, 1, 1), p(1, 1, -1), p(-1, 1, -1))      # +y
    part.quad(colour, p(-1, -1, -1), p(1, -1, -1), p(1, -1, 1), p(-1, -1, 1))  # -y


def frustum(part, colour, centre, r_bottom, r_top, height, segments, caps=True, name=None):
    """An upright cone or cylinder (SceneKit's SCNCone and SCNCylinder), its middle at `centre`, smooth round its side."""
    cx, cy, cz = centre
    y0, y1 = cy - height / 2, cy + height / 2
    slope = (r_bottom - r_top) / height
    for i in range(segments):
        a0, a1 = 2 * math.pi * i / segments, 2 * math.pi * (i + 1) / segments
        def at(r, a, y):
            return (cx + r * math.sin(a), y, cz + r * math.cos(a))
        def normal(a):
            n = (math.sin(a), slope, math.cos(a))
            length = math.sqrt(sum(x * x for x in n))
            return tuple(x / length for x in n)
        b0, b1, t0, t1 = at(r_bottom, a0, y0), at(r_bottom, a1, y0), at(r_top, a0, y1), at(r_top, a1, y1)
        n0, n1 = normal(a0), normal(a1)
        if r_bottom > 1e-6:
            part.tri(colour, b0, b1, t1, n0, n1, n1, name=name)
        if r_top > 1e-6:
            part.tri(colour, b0, t1, t0, n0, n1, n0, name=name)
        if caps:
            if r_top > 1e-6:
                part.tri(colour, (cx, y1, cz), t0, t1, name=name)
            if r_bottom > 1e-6:
                part.tri(colour, (cx, y0, cz), b1, b0, name=name)


def plate(part, colour, outline, origin, side, depth):
    """A flat outline (x, y) extruded `depth` across z about z 0, at `origin`, mirrored in x by `side`."""
    ox, oy, oz = origin
    pts = [(ox + side * x, oy + y) for x, y in outline]
    front = [(x, y, oz + depth / 2) for x, y in pts]
    back = [(x, y, oz - depth / 2) for x, y in pts]
    n = len(pts)
    # A convex outline: fans; wound so the faces look outwards whichever way the plate is mirrored.
    for i in range(1, n - 1):
        a, b, c = front[0], front[i], front[i + 1]
        # (The outline runs clockwise seen from +z; mirrored, anticlockwise.)
        if side < 0:
            part.tri(colour, a, b, c)
            part.tri(colour, back[0], back[i + 1], back[i])
        else:
            part.tri(colour, a, c, b)
            part.tri(colour, back[0], back[i], back[i + 1])
    for i in range(n):
        j = (i + 1) % n
        if side < 0:
            part.quad(colour, back[i], back[j], front[j], front[i])
        else:
            part.quad(colour, back[j], back[i], front[i], front[j])


def build():
    r, barrel_h, base = 4.5, 36.0, 1.8
    pad = Part()
    box(pad, CONCRETE, (0, -0.9, 0), (26, 2.4, 26))
    ship = Part("stage-1")
    frustum(ship, STEEL, (0, base + barrel_h / 2, 0), r, r, barrel_h, 36)
    nose_y = base + barrel_h
    for k in range(6):
        t0, t1 = k / 6, (k + 1) / 6
        r0 = r * math.sqrt(max(1 - t0 * t0, 0.02))
        r1 = r * math.sqrt(max(1 - t1 * t1, 0.02))
        frustum(ship, TILE if k >= 4 else STEEL, (0, nose_y + 1, 0), r0, r1, 2, 36)
        nose_y += 2
    box(ship, TILE, (0, base + barrel_h - 6, r + 0.02), (5.5, 0.55, 0.3))
    for side in (-1, 1):
        for y, root, tip, span, sweep in ((base + barrel_h + 1, 6.5, 3, 4.2, 2.2), (base - 0.5, 13, 7.5, 5.2, 1.5)):
            outline = [(0, 0), (0, root), (span, root - sweep), (span, root - sweep - tip)]
            plate(ship, STEEL_DARK, outline, (side * (r - 0.2), y, 0), side, 0.35)
            box(ship, TILE, (side * r, y + root / 2, 0), (0.7, root, 1.1))
    for k in range(3):
        a = k / 3 * 2 * math.pi
        frustum(ship, TILE, (math.cos(a) * 1.6, base - 0.9, math.sin(a) * 1.6), 1.05, 0.6, 2, 24)
    flame = Part("flame", (0, base - 1.8, 0))
    # In the flame's own frame: 40 m of plume under the engines, 2.4 m across at the top, 0.4 at the tip.
    frustum(flame, FLAME, (0, -20, 0), 0.4, 2.4, 40, 20, caps=False, name="launch-flame")
    return [pad, ship, flame]


def srgb(c):
    return ((c >> 16) & 255) / 255, ((c >> 8) & 255) / 255, (c & 255) / 255


def write(parts):
    lines = []
    count = sum(len(f) for p in parts for _, f in p.meshes.values())
    lines.append("# starship-launch (velora:starship-launch): the starship on its pad, as its launch draws it: %d triangles." % count)
    lines.append("# Written by tools/velora/starship_launch.py; life.json's timeline lifts stage-1 and shows the flame.")
    vbase = 1
    for part in parts:
        if part.name:
            lines.append("o " + part.name)
            if any(part.pivot):
                lines.append("# pivot %g %g %g" % part.pivot)
        for material, (verts, faces) in part.meshes.items():
            for p, n, colour in verts:
                rr, gg, bb = srgb(colour)
                lines.append("v %.4f %.4f %.4f %.4f %.4f %.4f" % (p[0], p[1], p[2], rr, gg, bb))
            for p, n, colour in verts:
                lines.append("vn %.5f %.5f %.5f" % n)
            lines.append("usemtl " + material)
            for a, b, c in faces:
                lines.append("f %d//%d %d//%d %d//%d" % (vbase + a, vbase + a, vbase + b, vbase + b, vbase + c, vbase + c))
            vbase += len(verts)
    with open(OUT, "w") as f:
        f.write("\n".join(lines) + "\n")
    return count


if __name__ == "__main__":
    print("starship-launch.obj:", write(build()), "triangles")
