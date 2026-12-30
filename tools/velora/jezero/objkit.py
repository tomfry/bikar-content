"""Building models in OBJ text for Jezero (base.py's base, dust.py's dust): boxes, cylinders, vaults, domes and beams in
vertex colours and named materials, and Mars's dust on whatever faces up. Plain Python, nothing to install."""
import math

# Mars's dust (sRGB 0-1, as an OBJ's vertex colours are): the fine orange-red powder that settles on everything's tops.
DUST = (0.80, 0.50, 0.32)
# How much of a face's colour the dust takes where it lies flattest (a roof): a slight oranging, not a coat of paint.
DUST_AMOUNT = 0.38
# Faces the dust leaves alone: lights, glass, things that lie on the ground or draw their own way.
CLEAN = ("glow", "halo", "light", "lamplight", "windows", "water", "falls", "screen", "drape", "glass", "board", "flutter")

def clean(material):
    return material is None or any(material == c or material.startswith(c + "-") for c in CLEAN)

def dusted(colour, ny, amount=DUST_AMOUNT):
    """A colour with the dust that lies on a face whose normal's upward part is `ny`: none on walls, more the flatter."""
    t = min(max((ny - 0.25) / 0.75, 0.0), 1.0) ** 1.5 * amount
    return tuple(c + (d - c) * t for c, d in zip(colour, DUST))

def sub(a, b): return tuple(a[i] - b[i] for i in range(3))
def add(a, b): return tuple(a[i] + b[i] for i in range(3))
def scale(a, s): return tuple(x * s for x in a)
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
def norm(a):
    l = math.sqrt(sum(x * x for x in a)) or 1e-9
    return tuple(x / l for x in a)

def normal(points):
    """A face's normal, its corners counter-clockwise seen from outside (Newell's method)."""
    n = [0.0, 0.0, 0.0]
    for i, p in enumerate(points):
        q = points[(i + 1) % len(points)]
        n[0] += (p[1] - q[1]) * (p[2] + q[2]); n[1] += (p[2] - q[2]) * (p[0] + q[0]); n[2] += (p[0] - q[0]) * (p[1] + q[1])
    return norm(n)


class Obj:
    """An OBJ being written: its parts (`o`, with a pivot: `stand` parts stand on their own ground), materials and
    faces, each face's corners its own vertices in its colour, dusted if it faces up."""

    def __init__(self, dust=True):
        self.lines, self.nv, self.mat, self.dust = [], 0, None, dust
        self.pivot = (0.0, 0.0, 0.0)
        self.triangles = 0

    def part(self, name, pivot=(0.0, 0.0, 0.0)):
        """A new part; faces after it are given in the model's frame (the pivot is taken off for the file)."""
        self.pivot = pivot
        self.lines.append("o %s" % name)
        self.lines.append("# pivot %g %g %g" % pivot)

    def use(self, mat):
        if mat != self.mat:
            self.lines.append("usemtl %s" % mat); self.mat = mat

    def face(self, points, colour=(1.0, 1.0, 1.0), mat=None):
        """A face (counter-clockwise seen from outside, convex) in the model's frame: one of more than 8 corners as a
        fan of triangles (the OBJ reader's limit)."""
        if len(points) > 8:
            for k in range(1, len(points) - 1): self.face([points[0], points[k], points[k + 1]], colour, mat)
            return
        if mat: self.use(mat)
        c = colour
        if self.dust and not clean(self.mat):
            c = dusted(colour, normal(points)[1])
        for p in points:
            q = sub(p, self.pivot)
            self.lines.append("v %.4f %.4f %.4f %.4f %.4f %.4f" % (q[0], q[1], q[2], c[0], c[1], c[2]))
        n = len(points)
        self.lines.append("f " + " ".join(str(self.nv + 1 + k) for k in range(n)))
        self.nv += n
        self.triangles += n - 2

    def quad(self, a, b, c, d, colour=(1, 1, 1), mat=None): self.face([a, b, c, d], colour, mat)

    def box(self, lo, hi, colour=(1, 1, 1), mat=None, skip=()):
        x0, y0, z0 = lo; x1, y1, z1 = hi
        sides = {
            "top": [(x0, y1, z0), (x0, y1, z1), (x1, y1, z1), (x1, y1, z0)],
            "bottom": [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)],
            "front": [(x0, y0, z0), (x0, y1, z0), (x1, y1, z0), (x1, y0, z0)],
            "back": [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)],
            "left": [(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)],
            "right": [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)],
        }
        for k, q in sides.items():
            if k not in skip: self.face(q, colour, mat)

    def beam(self, a, b, w=0.1, colour=(1, 1, 1), mat=None):
        """A square tube from a to b."""
        d = norm(sub(b, a))
        u = norm(cross(d, (0, 1, 0) if abs(d[1]) < 0.9 else (1, 0, 0))); v = cross(u, d)
        h = w / 2
        ring = lambda p: [add(p, add(scale(u, su * h), scale(v, sv * h))) for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        ra, rb = ring(a), ring(b)
        for i in range(4):
            j = (i + 1) % 4
            self.face([ra[i], rb[i], rb[j], ra[j]], colour, mat)
        self.face([ra[0], ra[1], ra[2], ra[3]], colour, mat)
        self.face([rb[3], rb[2], rb[1], rb[0]], colour, mat)

    def cylinder(self, centre, radius, length, axis="x", n=16, colour=(1, 1, 1), mat=None, caps=True, arc=(0.0, 360.0)):
        """A cylinder about `axis` through `centre`, `length` long; `arc` (degrees from straight up) for a part of one
        (a vault is (-90, 90))."""
        a0, a1 = math.radians(arc[0]), math.radians(arc[1])
        steps = max(int(n * (a1 - a0) / (2 * math.pi)), 2)
        angles = [a0 + (a1 - a0) * k / steps for k in range(steps + 1)]
        h = length / 2
        def pt(t, ang):
            s, c = math.sin(ang) * radius, math.cos(ang) * radius
            if axis == "x": return (centre[0] + t, centre[1] + c, centre[2] + s)
            if axis == "z": return (centre[0] + s, centre[1] + c, centre[2] + t)
            return (centre[0] + s, centre[1] + t, centre[2] + c)          # y: ang round from +z
        for k in range(steps):
            p = [pt(-h, angles[k]), pt(-h, angles[k + 1]), pt(h, angles[k + 1]), pt(h, angles[k])]
            # Outward: counter-clockwise seen from outside.
            if axis == "z": p = p[::-1]
            self.face(p, colour, mat)
        if caps:
            for t in (-h, h):
                ring = [pt(t, a) for a in angles[:-1]] if (a1 - a0) >= 2 * math.pi - 1e-6 else [pt(t, a) for a in angles]
                if (a1 - a0) < 2 * math.pi - 1e-6:
                    # A part of a cylinder (a vault): its end is the arc and the axis between its ends.
                    ring.append((centre[0] + (t if axis == "x" else 0), centre[1] + (t if axis == "y" else 0), centre[2] + (t if axis == "z" else 0)))
                # Round the axis the ring runs anticlockwise about +x and +y, clockwise about +z.
                outward = (t > 0) if axis in ("x", "y") else (t < 0)
                self.face(ring if outward else ring[::-1], colour, mat)

    def dome(self, centre, radius, height=None, n=20, rings=6, colour=(1, 1, 1), mat=None, band=None):
        """A dome on the ground at `centre` (its foot's middle): a cap of a sphere `height` tall (a hemisphere if left
        out). `band`: (from, to, colour, material) of rings, a band of windows round it."""
        h = height or radius
        # The sphere the cap is cut from.
        R = (radius * radius + h * h) / (2 * h)
        top = h
        def pt(i, j):
            # ring i from the foot (0) to the top (rings), j round
            y = top * i / rings
            r = math.sqrt(max(R * R - (y + R - h) ** 2, 0.0))
            a = 2 * math.pi * j / n
            return (centre[0] + r * math.sin(a), centre[1] + y, centre[2] + r * math.cos(a))
        for i in range(rings):
            c, m = colour, mat
            if band and band[0] <= i < band[1]: c, m = band[2], band[3]
            for j in range(n):
                p = [pt(i, j), pt(i, j + 1), pt(i + 1, j + 1), pt(i + 1, j)] if i < rings - 1 else [pt(i, j), pt(i, j + 1), pt(i + 1, j)]
                self.face(p, c, m)

    def disc(self, centre, radius, n=24, colour=(1, 1, 1), mat=None, y=0.0):
        """A flat disc facing up (a pad laid on the ground with a `drape` material: y is its height above it)."""
        ring = [(centre[0] + radius * math.sin(2 * math.pi * k / n), y, centre[2] + radius * math.cos(2 * math.pi * k / n)) for k in range(n)]
        self.face(ring, colour, mat)

    def text(self, header):
        return header + "\n".join(self.lines) + "\n"

    def write(self, path, header):
        open(path, "w").write(self.text(header))
        return self.triangles
