"""Small tools the Inferno Run scenery script uses: a PNG writer, an OBJ mesh builder and the route's geometry.

Plain Python 3 (no packages to install), so anyone can run `python3 tools/make_scenery.py` in the map's folder and get
the same files. See make_scenery.py for what's made and AGENTS.md (in the repository's root) for the formats.
"""

import json
import math
import random
import struct
import zlib


# MARK: PNG

def write_png(path, pixels, size):
    """Writes `pixels` (rows of (r, g, b, a), 0-255) as an RGBA PNG, `size` px square."""
    raw = b"".join(b"\x00" + bytes(c for px in row for c in px) for row in pixels)

    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(raw, 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


class Canvas:
    """A square picture to draw pixel art on, one pixel at a time; it wraps at its edges, so textures tile."""

    def __init__(self, size, fill=(0, 0, 0, 255)):
        self.size = size
        self.px = [[fill for _ in range(size)] for _ in range(size)]

    def set(self, x, y, c):
        self.px[y % self.size][x % self.size] = tuple(max(0, min(255, int(v))) for v in c)

    def get(self, x, y):
        return self.px[y % self.size][x % self.size]

    def rect(self, x0, y0, w, h, c):
        for y in range(y0, y0 + h):
            for x in range(x0, x0 + w):
                self.set(x, y, c)

    def save(self, path):
        write_png(path, self.px, self.size)


def shade(c, k):
    """A colour made lighter (k > 1) or darker (k < 1), alpha kept."""
    return (c[0] * k, c[1] * k, c[2] * k, c[3] if len(c) > 3 else 255)


def mix(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(4))


# MARK: OBJ

class Mesh:
    """An OBJ model being built: vertices, texture coordinates and faces in materials (AGENTS.md, "Models").

    Units are metres, +x east (away from the road for a roadside model), +y up, +z south; a model's front faces -z.
    Faces are given in any order and turned to face `out` (counter-clockwise seen from outside, as OBJ wants)."""

    def __init__(self, name, about=""):
        self.name, self.about = name, about
        self.v, self.vt, self.groups = [], [], []
        # Smooth shading and light (version 6): `vn` the file's normals, `corner` each corner's normal (or None: flat),
        # `tint` each corner's own colour multiplier, `tone` a function of (place, normal) that shades every corner that
        # doesn't glow (soot at a wall's foot, the dark under an eave).
        self.normals, self.tint, self.tone = {}, {}, None
        self.paint = None
        self.material = None
        # Named parts (AGENTS.md, "Named parts"): (name, pivot, extra comment) for each; 0 is the unnamed part.
        self.parts = [(None, (0.0, 0.0, 0.0), None)]
        self.group_part = []
        self.current = 0

    def use(self, material):
        if not self.groups or self.groups[-1][0] != material or self.group_part[-1] != self.current:
            self.groups.append((material, []))
            self.group_part.append(self.current)
        self.material = material

    def part(self, name, pivot, extra=None):
        """Starts a named part turning (or sliding) about `pivot`: what's modelled until `end_part` is given in the
        model's frame and written in the part's own (less its pivot). `extra`: a comment line after the pivot
        (`opens left 6 40`, for a door)."""
        self.parts.append((name, tuple(pivot), extra))
        self.current = len(self.parts) - 1
        self.material = None

    def end_part(self):
        self.current = 0
        self.material = None

    def _v(self, p):
        q = self.parts[self.current][1]
        self.v.append(tuple(round(p[i] - q[i], 4) for i in range(3)))
        if self.paint is not None:
            self.tint[len(self.v)] = self.paint
        return len(self.v)

    def _t(self, u, v, w=None):
        self.vt.append((round(u, 4), round(v, 4)) if w is None else (round(u, 4), round(v, 4), round(w, 4)))
        return len(self.vt)

    def face(self, pts, out=None, uvs=None, material=None, normals=None, tints=None, scale=2.0):
        """A face of 3-8 corners. `out`: the way it should face (its corners are turned round if they don't).
        `uvs`: a texture coordinate per corner ((u, v) or (u, v, w)); none: planar, a texture copy every `scale` m.
        `normals`: a normal per corner, for a face shaded round; `tints`: a brightness (or r, g, b) per corner."""
        if material:
            self.use(material)
        elif not self.groups or self.group_part[-1] != self.current:
            self.use(self.material or "plate")
        pts = list(pts)
        uvs = list(uvs) if uvs else None
        normals = list(normals) if normals else None
        tints = list(tints) if tints else None
        if out is not None:
            n = normal(pts)
            if dot(n, out) < 0:
                for l in (pts, uvs, normals, tints):
                    if l:
                        l.reverse()
        if uvs is None:
            uvs = planar(pts, scale)
        # Corners that meet count once (a cone's tip).
        keep = [i for i in range(len(pts)) if max(abs(a - b) for a, b in zip(pts[i], pts[i - 1])) > 1e-5]
        if len(keep) < 3:
            return
        pts, uvs = [pts[i] for i in keep], [uvs[i] for i in keep]
        normals = [normals[i] for i in keep] if normals else None
        tints = [tints[i] for i in keep] if tints else None
        nn = normal(pts)
        if dot(nn, nn) < 1e-14:
            return
        if len(pts) > 4:  # drawn as a fan from its first corner: start where no triangle of it is a sliver of nothing
            def least(s):
                q = pts[s:] + pts[:s]
                return min(dot(normal([q[0], q[i], q[i + 1]]), nn) for i in range(1, len(q) - 1))

            at = 0 if least(0) > 1e-9 else max(range(len(pts)), key=least)
            pts, uvs = pts[at:] + pts[:at], uvs[at:] + uvs[:at]
            normals = normals and normals[at:] + normals[:at]
            tints = tints and tints[at:] + tints[:at]
        vi = [self._v(p) for p in pts]
        for k, i in enumerate(vi):
            if normals:
                self.normals[i] = normals[k]
            if tints:
                self.tint[i] = times(self.tint.get(i, 1.0), tints[k])
        ti = [self._t(*t) for t in uvs]
        self.groups[-1][1].append(list(zip(vi, ti)))

    def quad(self, a, b, c, d, out, scale=2.0, material=None, uv=None):
        self.face([a, b, c, d], out, uv or planar([a, b, c, d], scale), material)

    def box(self, lo, hi, material=None, scale=2.0, sides="xXyYzZ"):
        """An axis-aligned box from `lo` to `hi` (x0, y0, z0)-(x1, y1, z1); `sides` which faces (x -x, X +x…)."""
        if material:
            self.use(material)
        x0, y0, z0 = lo
        x1, y1, z1 = hi
        f = {
            "x": ([(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)], (-1, 0, 0)),
            "X": ([(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], (1, 0, 0)),
            "y": ([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], (0, -1, 0)),
            "Y": ([(x0, y1, z0), (x0, y1, z1), (x1, y1, z1), (x1, y1, z0)], (0, 1, 0)),
            "z": ([(x0, y0, z0), (x0, y1, z0), (x1, y1, z0), (x1, y0, z0)], (0, 0, -1)),
            "Z": ([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], (0, 0, 1)),
        }
        for s in sides:
            pts, out = f[s]
            self.face(pts, out, planar(pts, scale))

    def prism(self, centre, r0, r1, y0, y1, sides, material=None, scale=2.0, cap=True, bottom=False, twist=0.0, axis="y"):
        """A cylinder, cone or frustum with `sides` faces round `centre` (x, z), from y0 (radius r0) to y1 (r1).
        `axis` "z": lying along z instead (centre is then (x, y), y0..y1 along z)."""
        if material:
            self.use(material)

        def at(r, a, y):
            if axis == "y":
                return (centre[0] + r * math.cos(a), y, centre[1] + r * math.sin(a))
            return (centre[0] + r * math.cos(a), centre[1] + r * math.sin(a), y)

        up = (0, 1, 0) if axis == "y" else (0, 0, 1)
        ring = [twist + 2 * math.pi * k / sides for k in range(sides)]
        circ = 2 * math.pi * max(r0, r1)
        for k in range(sides):
            a, b = ring[k], ring[(k + 1) % sides]
            mid = (a + b) / 2
            out = (math.cos(mid), 0, math.sin(mid)) if axis == "y" else (math.cos(mid), math.sin(mid), 0)
            p = [at(r0, a, y0), at(r0, b, y0), at(r1, b, y1), at(r1, a, y1)]
            u0, u1 = circ * k / sides / scale, circ * (k + 1) / sides / scale
            uv = [(u0, y0 / scale), (u1, y0 / scale), (u1, y1 / scale), (u0, y1 / scale)]
            if r1 < 1e-6:
                self.face([p[0], p[1], p[2]], out, uv[:3])
            else:
                self.face(p, out, uv)
        if cap and r1 > 1e-6:
            self.disc([at(r1, a, y1) for a in ring], up, scale)
        if bottom and r0 > 1e-6:
            self.disc([at(r0, a, y0) for a in ring], tuple(-x for x in up), scale)

    def disc(self, pts, out, scale):
        """A flat convex polygon of any number of corners, as faces of at most 8 (OBJ's limit in AGENTS.md)."""
        uv = [(p[0] / scale, p[2] / scale) for p in pts]
        if len(pts) <= 8:
            self.face(pts, out, uv)
            return
        k = 0
        while k < len(pts) - 2:
            idx = [0] + list(range(k + 1, min(k + 8, len(pts))))
            self.face([pts[i] for i in idx], out, [uv[i] for i in idx])
            k += 6

    def halo(self, centre, size, material="halo"):
        """A glow that faces you (AGENTS.md's `halo`): one quad, its corners at the middle, `size` metres."""
        self.use(material)
        w = size / 100
        vi = [self._v(centre) for _ in range(4)]
        ti = [self._t(0, 0, w), self._t(1, 0, w), self._t(1, 1, w), self._t(0, 1, w)]
        self.groups[-1][1].append(list(zip(vi, ti)))

    # MARK: Solid construction (version 6)

    def bevel(self, lo, hi, b, material=None, scale=2.0, skip=""):
        """A box with its edges chamfered by `b`: what a corner needs to catch the light. `skip`: sides left out (as
        `box` names them), the chamfers that would meet them left out too, so it can stand against a wall."""
        if material:
            self.use(material)
        sg = {"x": (0, -1), "X": (0, 1), "y": (1, -1), "Y": (1, 1), "z": (2, -1), "Z": (2, 1)}
        gone = {sg[c] for c in skip}
        mid = [(lo[i] + hi[i]) / 2 for i in range(3)]

        def at(signs, face):
            """The corner in direction `signs`, pulled in on every axis but `face`'s, unless that side's left out."""
            p = []
            for i in range(3):
                edge = hi[i] if signs[i] > 0 else lo[i]
                p.append(edge if i == face or (i, signs[i]) in gone else edge - signs[i] * b)
            return tuple(p)

        for ax in range(3):
            u, w = [i for i in range(3) if i != ax]
            for s in (-1, 1):
                if (ax, s) in gone:
                    continue
                pts = []
                for (su, sw) in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    g = [0, 0, 0]
                    g[ax], g[u], g[w] = s, su, sw
                    pts.append(at(g, ax))
                out = [0, 0, 0]
                out[ax] = s
                self.face(pts, out, scale=scale)
        for ax in range(3):  # the edges that run along `ax`
            u, w = [i for i in range(3) if i != ax]
            for su in (-1, 1):
                for sw in (-1, 1):
                    if (u, su) in gone or (w, sw) in gone:
                        continue
                    pts = []
                    for (s, f) in ((-1, u), (1, u), (1, w), (-1, w)):
                        g = [0, 0, 0]
                        g[ax], g[u], g[w] = s, su, sw
                        pts.append(at(g, f))
                    out = [0, 0, 0]
                    out[u], out[w] = su, sw
                    self.face(pts, out, scale=scale, tints=[1.18] * 4)
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1):
                    if (0, sx) in gone or (1, sy) in gone or (2, sz) in gone:
                        continue
                    g = (sx, sy, sz)
                    self.face([at(g, 0), at(g, 1), at(g, 2)], g, scale=scale, tints=[1.18] * 3)

    def beam(self, a, b, w, d=None, material=None, scale=1.0, caps=False, up=(0, 1, 0)):
        """A square bar from `a` to `b`, `w` across and `d` deep (as `w`): a lattice's leg or brace, at any slope."""
        if material:
            self.use(material)
        d = w if d is None else d
        t = unit(sub(b, a))
        if abs(dot(t, up)) > 0.98:
            up = (0, 0, 1) if abs(t[2]) < 0.9 else (1, 0, 0)
        e = unit(cross(t, up))
        f = cross(e, t)
        L = math.sqrt(dot(sub(b, a), sub(b, a)))
        c = [(-1, -1), (1, -1), (1, 1), (-1, 1)]

        def at(p, k):
            return tuple(p[i] + e[i] * w / 2 * c[k][0] + f[i] * d / 2 * c[k][1] for i in range(3))

        for k in range(4):
            k1 = (k + 1) % 4
            q = [at(a, k), at(a, k1), at(b, k1), at(b, k)]
            mx, my = (c[k][0] + c[k1][0]) / 2, (c[k][1] + c[k1][1]) / 2
            wd = w if my else d
            self.face(q, tuple(e[i] * mx + f[i] * my for i in range(3)),
                      [(0, 0), (wd / scale, 0), (wd / scale, L / scale), (0, L / scale)])
        if caps:
            for p, s in ((a, -1), (b, 1)):
                self.face([at(p, k) for k in range(4)], tuple(x * s for x in t), scale=scale)

    def tube(self, pts, radii, sides, material=None, scale=1.0, smooth=True, caps=(False, False), wrap=None, squash=1.0,
             up=(0, 1, 0), turn=0.0, tints=None):
        """A round bar along `pts`, its radius at each: a pipe, a limb, a horn, shaded round if `smooth`. The texture
        goes a whole number of copies round it (`wrap`; about one every `scale` m) and one every `scale` m along."""
        if material:
            self.use(material)
        n = len(pts)
        radii = list(radii) if hasattr(radii, "__len__") else [radii] * n
        ts = [unit(sub(pts[min(i + 1, n - 1)], pts[max(i - 1, 0)])) for i in range(n)]
        ref = up if abs(dot(up, ts[0])) < 0.9 else ((0, 0, 1) if abs(ts[0][2]) < 0.9 else (1, 0, 0))
        nn = unit(sub(ref, tuple(ts[0][i] * dot(ref, ts[0]) for i in range(3))))
        wrap = wrap or max(1, round(2 * math.pi * max(radii) / scale))
        rings, outs, along = [], [], [0.0]
        for i in range(n):
            t = ts[i]
            nn = unit(sub(nn, tuple(t[k] * dot(nn, t) for k in range(3))))
            bb = cross(t, nn)
            ring, o = [], []
            for k in range(sides):
                a = turn + 2 * math.pi * k / sides
                off = tuple(nn[j] * math.cos(a) * squash + bb[j] * math.sin(a) for j in range(3))
                ring.append(tuple(pts[i][j] + off[j] * radii[i] for j in range(3)))
                o.append(unit(tuple(nn[j] * math.cos(a) + bb[j] * math.sin(a) * squash for j in range(3))))
            rings.append(ring)
            outs.append(o)
            if i:
                along.append(along[-1] + math.sqrt(dot(sub(pts[i], pts[i - 1]), sub(pts[i], pts[i - 1]))))
        for i in range(n - 1):
            for k in range(sides):
                k1 = (k + 1) % sides
                q = [rings[i][k], rings[i][k1], rings[i + 1][k1], rings[i + 1][k]]
                o = [outs[i][k], outs[i][k1], outs[i + 1][k1], outs[i + 1][k]]
                u0, u1, v0, v1 = wrap * k / sides, wrap * (k + 1) / sides, along[i] / scale, along[i + 1] / scale
                self.face(q, tuple(sum(x[j] for x in o) for j in range(3)), [(u0, v0), (u1, v0), (u1, v1), (u0, v1)],
                          normals=o if smooth else None,
                          tints=[tints[i], tints[i], tints[i + 1], tints[i + 1]] if tints else None)
        for end, (i, s) in enumerate(((0, -1), (n - 1, 1))):
            if caps[end] and radii[i] > 1e-6:
                self.fan(rings[i], tuple(x * s for x in ts[i]), scale)
        return pts[-1]

    def fan(self, ring, out, scale=1.0, material=None):
        """A flat convex polygon of any number of corners, in faces of at most 8."""
        if material:
            self.use(material)
        k = 0
        while k < len(ring) - 2:
            idx = [0] + list(range(k + 1, min(k + 8, len(ring))))
            self.face([ring[i] for i in idx], out, scale=scale)
            k += 6

    def lathe(self, profile, sides, material=None, scale=1.0, centre=(0, 0), wrap=None, smooth=True, inward=False,
              arc=(0.0, 360.0), turn=0.0, crease=50.0):
        """A turned shape round the upright through `centre` (x, z): `profile` is (radius, y) from one end to the
        other, travelled so its outside is on the right going up. Shaded round, its hard bends (over `crease`
        degrees) kept hard. A step of the profile can name a material: (radius, y, material)."""
        if material:
            self.use(material)
        segs = []
        for i in range(len(profile) - 1):
            (r0, y0), (r1, y1) = profile[i][:2], profile[i + 1][:2]
            L = math.hypot(r1 - r0, y1 - y0) or 1e-9
            segs.append(((y1 - y0) / L, -(r1 - r0) / L, L))
        wrap = wrap or max(1, round(2 * math.pi * max(p[0] for p in profile) / scale))
        v = 0.0
        sgn = -1 if inward else 1
        cs = math.cos(math.radians(crease))
        full = abs(arc[1] - arc[0]) > 359.9
        for i, (nr, ny, L) in enumerate(segs):
            def edge(j):
                if 0 <= j < len(segs) and segs[j][0] * nr + segs[j][1] * ny > cs:
                    a, b = segs[j][0] + nr, segs[j][1] + ny
                    h = math.hypot(a, b) or 1
                    return a / h, b / h
                return nr, ny
            n0, n1 = edge(i - 1), edge(i + 1)
            (r0, y0), (r1, y1) = profile[i][:2], profile[i + 1][:2]
            if len(profile[i]) > 2:
                self.use(profile[i][2])
            for k in range(sides):
                a0 = math.radians(turn + arc[0] + (arc[1] - arc[0]) * k / sides)
                a1 = math.radians(turn + arc[0] + (arc[1] - arc[0]) * (k + 1) / sides)
                if full and k == sides - 1:
                    a1 = math.radians(turn + arc[0])
                at = lambda r, y, a: (centre[0] + r * math.cos(a), y, centre[1] + r * math.sin(a))  # noqa: E731
                no = lambda n, a: tuple(sgn * x for x in (n[0] * math.cos(a), n[1], n[0] * math.sin(a)))  # noqa: E731
                q = [at(r0, y0, a0), at(r0, y0, a1), at(r1, y1, a1), at(r1, y1, a0)]
                o = [no(n0, a0), no(n0, a1), no(n1, a1), no(n1, a0)]
                u0, u1 = wrap * (1 - k / sides), wrap * (1 - (k + 1) / sides)
                am = (math.radians(turn + arc[0] + (arc[1] - arc[0]) * (k + 0.5) / sides))
                self.face(q, no((nr, ny), am), [(u0, v / scale), (u1, v / scale), (u1, (v + L) / scale), (u0, (v + L) / scale)],
                          normals=o if smooth else None)
            v += L

    def ball(self, c, r, material=None, sides=10, rings=6, scale=1.0):
        """A smooth ball (or an egg: `r` a radius or three)."""
        if material:
            self.use(material)
        r = (r, r, r) if not hasattr(r, "__len__") else r

        def at(i, k):
            la, lo = -math.pi / 2 + math.pi * i / rings, 2 * math.pi * (k % sides) / sides
            d = (math.cos(la) * math.cos(lo), math.sin(la), math.cos(la) * math.sin(lo))
            return tuple(c[j] + d[j] * r[j] for j in range(3)), unit(tuple(d[j] / r[j] for j in range(3)))

        for i in range(rings):
            for k in range(sides):
                q = [at(i, k), at(i, k + 1), at(i + 1, k + 1), at(i + 1, k)]
                self.face([x[0] for x in q], tuple(sum(x[1][j] for x in q) for j in range(3)),
                          [(k / sides, i / rings), ((k + 1) / sides, i / rings), ((k + 1) / sides, (i + 1) / rings), (k / sides, (i + 1) / rings)],
                          normals=[x[1] for x in q])

    def rock(self, c, r, seed, sub_=1, rough=0.18, material=None, scale=2.0, floor=None, flats=3):
        """A broken rock: a ball of triangles knocked about, and sheared off along a few flat planes (`flats`), so it
        has faces and arrises like split stone rather than a potato's lumps. `floor`: nothing goes lower."""
        if material:
            self.use(material)
        rr = random.Random(seed)
        v, f = icosphere(sub_)
        cuts = []
        for _ in range(flats):
            d = unit((rr.uniform(-1, 1), rr.uniform(-0.2, 1), rr.uniform(-1, 1)))
            cuts.append((d, rr.uniform(0.62, 0.85)))
        pts = []
        for p in v:
            k = 1 + rr.uniform(-rough, rough)
            q = tuple(x * k for x in p)
            for d, h in cuts:
                over = dot(q, d) - h
                if over > 0:
                    q = tuple(q[i] - d[i] * over * 0.92 for i in range(3))
            q = tuple(c[i] + q[i] * r[i] for i in range(3))
            if floor is not None and q[1] < floor:
                q = (q[0], floor, q[2])
            pts.append(q)
        for (a, b, d) in f:
            tri = [pts[a], pts[b], pts[d]]
            mid = tuple(sum(p[i] for p in tri) / 3 for i in range(3))
            if floor is not None and all(abs(p[1] - floor) < 1e-6 for p in tri):
                continue
            self.face(tri, sub(mid, c), scale=scale)

    def seam(self, pts, out, wide=0.2, off=0.1, material="ember"):
        """A crack glowing in a surface: a strip along `pts` (each a place on it), pinched at both ends and swelling
        between, `off` proud of it; brightest where it's widest. `out`: which way the surface faces at a place."""
        n = len(pts)
        q = []
        for i, p in enumerate(pts):
            t = unit(sub(pts[min(i + 1, n - 1)], pts[max(i - 1, 0)]))
            o = unit(out(p) if callable(out) else out)
            s = unit(cross(t, o))
            w = wide / 2 * (0.12 if i in (0, n - 1) else (1.0 if i % 2 else 0.6))
            q.append((tuple(p[j] - s[j] * w + o[j] * off for j in range(3)), tuple(p[j] + s[j] * w + o[j] * off for j in range(3)), o, 0.55 if i in (0, n - 1) else (1.0 if i % 2 else 0.8)))
        for (a, b, o, k0), (c, d, _, k1) in zip(q, q[1:]):
            self.face([a, b, d], o, material=material, tints=[k0, k0, k1])
            self.face([a, d, c], o, material=material, tints=[k0, k1, k1])

    def massif(self, seed, outline, rings, material=None, scale=8.0, jag=0.06, column=0.07, top=0.0, lean=(0.0, 0.0), cap=True):
        """A great rock: `outline` its foot, (x, z) in order round it, and `rings` (height, share of the outline) from
        the foot up, each jogged in columns and beds so it breaks like stone; two rings at nearly one height make a
        ledge. Closed (if `cap`) with a broken top `top` m higher in the middle. `lean`: how far its top is shifted (x, z)."""
        if material:
            self.use(material)
        r = random.Random(seed)
        n = len(outline)
        col = [r.uniform(-column, column) for _ in range(n)]
        for k in range(0, n, 3):
            col[k] -= column * 0.9
        h = rings[-1][0] - rings[0][0]
        size = max(max(abs(c) for c in p) for p in outline)
        g = []
        for j, (y, s) in enumerate(rings):
            row = []
            for k, (x, z) in enumerate(outline):
                q = s * (1 + col[k] * (0.4 + 0.6 * min(1, j / 2)) + r.uniform(-jag, jag))
                f = (y - rings[0][0]) / h
                yy = y + (r.uniform(-0.03, 0.03) * h if 0 < j < len(rings) - 1 else (r.uniform(-0.05, 0.04) * h if j else 0))
                row.append((x * q + lean[0] * f, yy, z * q + lean[1] * f))
            g.append(row)
        for j in range(len(rings) - 1):
            for k in range(n):
                k1 = (k + 1) % n
                q = [g[j][k], g[j][k1], g[j + 1][k1], g[j + 1][k]]
                m0 = tuple(sum(p[i] for p in q) / 4 for i in range(3))
                f = (m0[1] - rings[0][0]) / h
                o = (m0[0] - lean[0] * f, 0.15 * size, m0[2] - lean[1] * f)
                for t in ((0, 1, 2), (0, 2, 3)) if (j + k) % 2 else ((0, 1, 3), (1, 2, 3)):
                    self.face([q[i] for i in t], o, scale=scale)
        if not cap:
            return g
        last = g[-1]
        c = tuple(sum(p[i] for p in last) / n + (top if i == 1 else 0) for i in range(3))
        inner = [tuple(p[i] + (c[i] - p[i]) * r.uniform(0.4, 0.6) + (r.uniform(-0.02, 0.04) * h if i == 1 else 0) for i in range(3)) for p in last]
        for k in range(n):
            k1 = (k + 1) % n
            for t in ([last[k], last[k1], inner[k1]], [last[k], inner[k1], inner[k]], [inner[k], inner[k1], c]):
                self.face(t, (0, 1, 0), scale=scale)
        return g

    def sheet(self, at, nu, nv, out, material=None, uv=None, smooth=False, scale=2.0, tint=None):
        """A surface of `nu` x `nv` patches: `at(i, j)` its corner i along and j up. `out`: which way it faces (a
        direction, or a function of a patch's middle). Two triangles a patch, split the way that keeps it convex."""
        if material:
            self.use(material)
        g = [[at(i, j) for j in range(nv + 1)] for i in range(nu + 1)]
        nr = None
        if smooth:
            nr = [[None] * (nv + 1) for _ in range(nu + 1)]
            for i in range(nu + 1):
                for j in range(nv + 1):
                    a = sub(g[min(i + 1, nu)][j], g[max(i - 1, 0)][j])
                    b = sub(g[i][min(j + 1, nv)], g[i][max(j - 1, 0)])
                    n = unit(cross(a, b))
                    o = out(g[i][j]) if callable(out) else out
                    nr[i][j] = n if dot(n, o) >= 0 else tuple(-x for x in n)
        for i in range(nu):
            for j in range(nv):
                c = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
                q = [g[a][b] for a, b in c]
                uvs = [uv(a, b) for a, b in c] if uv else None
                mid = tuple(sum(p[k] for p in q) / 4 for k in range(3))
                o = out(mid) if callable(out) else out
                bend = abs(dot(unit(normal([q[0], q[1], q[2]])), sub(q[3], q[0])))
                sets = [(0, 1, 2, 3)] if bend < 1e-4 else ([(0, 1, 2), (0, 2, 3)] if (i + j) % 2 else [(0, 1, 3), (1, 2, 3)])
                for s in sets:
                    self.face([q[k] for k in s], o, [uvs[k] for k in s] if uvs else None, scale=scale,
                              normals=[nr[c[k][0]][c[k][1]] for k in s] if smooth else None,
                              tints=[tint(*c[k]) for k in s] if tint else None)

    def panel(self, c, n, w, h, material=None, uv=((0, 0), (1, 1)), up=(0, 1, 0), tints=None):
        """A flat picture `w` x `h` with its middle at `c`, facing `n`, the right way round to someone looking at it."""
        n = unit(n)
        r = unit(cross(up, n))
        u = cross(n, r)
        at = lambda a, b: tuple(c[i] + r[i] * a * w / 2 + u[i] * b * h / 2 for i in range(3))  # noqa: E731
        (u0, v0), (u1, v1) = uv
        self.face([at(-1, -1), at(1, -1), at(1, 1), at(-1, 1)], n, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], material,
                  tints=tints)

    def extrude(self, profile, length, step, material=None, scale=2.0, caps=True, z0=0.0, tints=None):
        """A section carried along z (a wall, a kerb, a rail), cut every `step` m so it bends with the road. `profile`:
        (x, y), (x, y, material) or (x, y, material, scale) in order, its outside on the left going round; a point's material is that of the
        side leaving it. `caps`: its two ends closed (a fan, so the section should be nearly convex)."""
        if material:
            self.use(material)
        base = self.material
        n = max(1, int(round(length / step)))
        for i in range(len(profile) - 1):
            (xa, ya), (xb, yb) = profile[i][:2], profile[i + 1][:2]
            self.use(profile[i][2] if len(profile[i]) > 2 else base)
            sc = profile[i][3] if len(profile[i]) > 3 else scale
            for k in range(n):
                a, b = z0 + length * k / n, z0 + length * (k + 1) / n
                self.face([(xa, ya, a), (xa, ya, b), (xb, yb, b), (xb, yb, a)], (-(yb - ya), xb - xa, 0), scale=sc,
                          tints=[tints[i], tints[i], tints[i + 1], tints[i + 1]] if tints else None)
        if caps:
            self.use(base)
            for z, o in ((z0, -1), (z0 + length, 1)):
                self.fan([(p[0], p[1], z) for p in profile], (0, 0, o), scale)

    def triangles(self):
        return sum(len(f) - 2 for _, faces in self.groups for f in faces)

    # Materials that give light or are drawn the game's own way: never shaded by `tone`.
    LIT = ("lamp", "light", "glows", "ember", "conduit", "core", "halo", "lava", "fire", "falls", "drape", "monitor", "runes", "signs")

    def write(self, path):
        lines = [f"# {self.name}: {self.about}" if self.about else f"# {self.name}",
                 "# Made by tools/make_scenery.py for Inferno Run (CC-BY-4.0).",
                 f"# {self.triangles()} triangles"]
        vs, ts, ns, body = {}, {}, {}, []

        def index(book, key):
            return book.setdefault(key, len(book) + 1)

        smooth = bool(self.normals)
        coloured = self.tone is not None or bool(self.tint)
        for pi, (name, pivot, extra) in enumerate(self.parts):
            groups = {}
            for (mat, faces), gp in zip(self.groups, self.group_part):
                if gp == pi and faces:
                    groups.setdefault(mat, []).extend(faces)
            if pi > 0:
                body.append(f"o {name}")
                body.append("# pivot %g %g %g" % tuple(round(x, 4) for x in pivot))
                if extra:
                    body.append(f"# {extra}")
            for mat, faces in groups.items():
                body.append(f"usemtl {mat}")
                glows = mat.startswith(self.LIT)
                for f in faces:
                    pts = [self.v[v - 1] for v, _ in f]
                    flat = unit(normal(pts))
                    words = []
                    for (v, t), p in zip(f, pts):
                        n = self.normals.get(v, flat)
                        if coloured:
                            k = self.tint.get(v, 1.0)
                            if self.tone and not glows:
                                k = times(k, self.tone(tuple(p[i] + pivot[i] for i in range(3)), n))
                            k = k if hasattr(k, "__len__") else (k, k, k)
                            key = "v %g %g %g %g %g %g" % (p + tuple(round(max(0.0, min(1.0, x)), 2) for x in k))
                        else:
                            key = "v %g %g %g" % p
                        uv = self.vt[t - 1]
                        w = f"{index(vs, key)}/{index(ts, ('vt %g %g' if len(uv) == 2 else 'vt %g %g %g') % uv)}"
                        if smooth:
                            w += "/%d" % index(ns, "vn %g %g %g" % tuple(round(x, 3) + 0.0 for x in n))
                        words.append(w)
                    body.append("f " + " ".join(words))
        with open(path, "w") as fh:
            fh.write("\n".join(lines + list(vs) + list(ts) + list(ns) + body) + "\n")


def oval(seed, n, rx, rz, rough=0.12):
    """A rough oval, `n` points round it: a rock's outline."""
    r = random.Random(seed)
    out = []
    for k in range(n):
        a = 2 * math.pi * (k + r.uniform(-0.25, 0.25)) / n
        q = 1 + r.uniform(-rough, rough)
        out.append((rx * q * math.cos(a), rz * q * math.sin(a)))
    return out


def times(a, b):
    """Two brightnesses (numbers, or r, g, b) multiplied."""
    if not hasattr(a, "__len__") and not hasattr(b, "__len__"):
        return a * b
    a = a if hasattr(a, "__len__") else (a, a, a)
    b = b if hasattr(b, "__len__") else (b, b, b)
    return tuple(x * y for x, y in zip(a, b))


def unit(v):
    n = math.sqrt(sum(c * c for c in v)) or 1.0
    return tuple(c / n for c in v)


def icosphere(level):
    """An icosahedron's corners (unit) and triangles, each split in four `level` times."""
    t = (1 + 5 ** 0.5) / 2
    v = [unit(p) for p in [(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t),
                           (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]]
    f = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6),
         (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    for _ in range(level):
        mids, g = {}, []

        def mid(a, b):
            k = (min(a, b), max(a, b))
            if k not in mids:
                mids[k] = len(v)
                v.append(unit(tuple(v[a][i] + v[b][i] for i in range(3))))
            return mids[k]

        for (a, b, c) in f:
            x, y, z = mid(a, b), mid(b, c), mid(c, a)
            g += [(a, x, z), (b, y, x), (c, z, y), (x, y, z)]
        f = g
    return v, f


def grounded(foot=1.0, dark=0.6, under=0.72, top=1.0, base=0.0, soot=None):
    """A `tone`: dark at the foot (over `foot` m from `base`), darker underneath than on top, and optionally `soot`
    (y0, y1, k): dimming to `k` from y0 up (or down) to y1."""
    def tone(p, n):
        k = dark + (1 - dark) * max(0.0, min(1.0, (p[1] - base) / foot)) if foot else 1.0
        k *= under if n[1] < -0.5 else (top if n[1] > 0.5 else 0.94)
        if soot:
            t = max(0.0, min(1.0, (p[1] - soot[0]) / (soot[1] - soot[0])))
            k *= 1 + (soot[2] - 1) * t
        return k
    return tone


def sub(a, b):
    return tuple(a[i] - b[i] for i in range(3))


def dot(a, b):
    return sum(a[i] * b[i] for i in range(3))


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def normal(pts):
    n = (0.0, 0.0, 0.0)
    for i in range(1, len(pts) - 1):
        c = cross(sub(pts[i], pts[0]), sub(pts[i + 1], pts[0]))
        n = (n[0] + c[0], n[1] + c[1], n[2] + c[2])
    return n


def planar(pts, scale):
    """Texture coordinates projected onto the face's own plane: a copy every `scale` metres, upright on walls and
    reading the right way round from outside whichever way the wall faces."""
    n = normal(pts)
    ax = [abs(x) for x in n]
    if ax[1] >= ax[0] and ax[1] >= ax[2]:
        return [(p[0] / scale, -p[2] / scale) for p in pts]
    if ax[0] >= ax[2]:
        s = -1 if n[0] > 0 else 1
        return [(s * p[2] / scale, p[1] / scale) for p in pts]
    s = -1 if n[2] < 0 else 1
    return [(s * p[0] / scale, p[1] / scale) for p in pts]


# MARK: The route

class Route:
    """A route's road as Bikar draws it (`RouteDesign.catmullRom`, 1,600 samples round the loop), in map metres."""

    def __init__(self, route):
        p = route["points"]
        n = len(p)
        per = max(1600 // n, 4)
        out = []

        def d(a, b):
            return math.hypot(a[0] - b[0], a[1] - b[1])

        for i in range(n):
            p0, p1, p2, p3 = p[(i - 1) % n], p[i], p[(i + 1) % n], p[(i + 2) % n]
            t0 = 0.0
            t1 = t0 + max(d(p0, p1), 1e-9) ** 0.5
            t2 = t1 + max(d(p1, p2), 1e-9) ** 0.5
            t3 = t2 + max(d(p2, p3), 1e-9) ** 0.5
            for k in range(per):
                tt = t1 + (t2 - t1) * k / per

                def lerp(a, b, ta, tb):
                    if tb - ta < 1e-9:
                        return a
                    f = (tt - ta) / (tb - ta)
                    return (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)

                a1, a2, a3 = lerp(p0, p1, t0, t1), lerp(p1, p2, t1, t2), lerp(p2, p3, t2, t3)
                b1, b2 = lerp(a1, a2, t0, t2), lerp(a2, a3, t1, t3)
                out.append(lerp(b1, b2, t1, t2))
        out.append(out[0])
        self.pts = out
        self.cum = [0.0]
        for i in range(1, len(out)):
            self.cum.append(self.cum[-1] + d(out[i], out[i - 1]))
        self.length = self.cum[-1]

    def at(self, f):
        """Where the road is at a fraction of the lap, and which way it runs (unit, map x east and y south)."""
        s = (f % 1.0) * self.length
        lo, hi = 0, len(self.cum) - 1
        while lo < hi - 1:
            mid = (lo + hi) // 2
            if self.cum[mid] <= s:
                lo = mid
            else:
                hi = mid
        a, b = self.pts[lo], self.pts[hi]
        seg = max(self.cum[hi] - self.cum[lo], 1e-9)
        t = (s - self.cum[lo]) / seg
        p = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
        n = math.hypot(b[0] - a[0], b[1] - a[1]) or 1
        return p, ((b[0] - a[0]) / n, (b[1] - a[1]) / n)

    def nearest(self, q):
        """The fraction of the lap nearest a point, and how far it is."""
        best = (1e18, 0.0)
        for i, p in enumerate(self.pts):
            dd = math.hypot(p[0] - q[0], p[1] - q[1])
            if dd < best[0]:
                best = (dd, self.cum[i] / self.length)
        return best[1], best[0]


def heading(d):
    """Degrees clockwise from north for a direction (map x east, y south): props.json's `yaw`."""
    return math.degrees(math.atan2(d[0], -d[1])) % 360


def load_routes(folder):
    with open(f"{folder}/map.json") as f:
        m = json.load(f)
    return {r["id"]: Route(r) for r in m["routes"]}


def rng(seed):
    return random.Random(seed)


# MARK: Far versions of rocks

def decimated(m, name, target, materials, scale=8.0, least=0.0, into=None):
    """The far version of a rock `m`: its own faces in `materials`, thinned to about `target` triangles by collapsing the
    edges that change its shape least. Corners only ever go; the ones left stand where they stood, and its summits, its
    widest points all round (at every tenth of its height too) always stay, so its outline's the same at the swap.
    Loose pieces under `least` m across are left out, unless one is what reaches furthest. `into`: a Mesh to add to."""
    place, pts, tris = {}, [], []
    for (mat, faces) in m.groups:
        if mat not in materials:
            continue
        for f in faces:
            q = []
            for v, _ in f:
                p = m.v[v - 1]
                key = tuple(round(x, 2) for x in p)
                if key not in place:
                    place[key] = len(pts)
                    pts.append(p)
                q.append(place[key])
            tris += [(q[0], q[i], q[i + 1], mat) for i in range(1, len(q) - 1) if len({q[0], q[i], q[i + 1]}) == 3]
    root = list(range(len(pts)))

    def find(i):
        while root[i] != i:
            root[i] = root[root[i]]
            i = root[i]
        return i

    for a, b, c, _ in tris:
        root[find(b)] = find(a)
        root[find(c)] = find(a)
    pieces = {}
    for i in {i for t in tris for i in t[:3]}:
        pieces.setdefault(find(i), []).append(i)
    used = [i for p in pieces.values() for i in p]
    lo, hi = [min(pts[i][k] for i in used) for k in range(3)], [max(pts[i][k] for i in used) for k in range(3)]
    pin = {f(used, key=lambda i: pts[i][k]) for f in (min, max) for k in range(3)}
    above = [i for i in used if pts[i][1] >= 0]
    pin |= {f(above, key=lambda i: pts[i][k]) for f in (min, max) for k in (0, 2)}
    small = {p for p, q in pieces.items() if not pin & set(q)
             and max(max(pts[i][k] for i in q) - min(pts[i][k] for i in q) for k in range(3)) < least}
    tris = [t for t in tris if find(t[0]) not in small]
    used = [i for p, q in pieces.items() if p not in small for i in q]
    for band in range(5):  # what stands out furthest in each fifth of its height, eight ways round
        y0, y1 = (lo[1] + (hi[1] - lo[1]) * (band + d) / 5 for d in (0, 1))
        row = [i for i in used if y0 <= pts[i][1] <= y1]
        if row and target > 60:
            pin |= {max(row, key=lambda i: pts[i][0] * math.cos(a) + pts[i][2] * math.sin(a)) for a in (k * math.pi / 2 for k in range(4))}
    # Each corner's quadric: the squared distance to its faces' planes, weighed by their size.
    Q = {i: [0.0] * 10 for i in used}

    def plane(i, n, d, w):
        q, e = Q[i], (n[0], n[1], n[2], d)
        k = 0
        for a in range(4):
            for b in range(a, 4):
                q[k] += w * e[a] * e[b]
                k += 1

    count = {}
    for t in tris:
        p = [pts[i] for i in t[:3]]
        c = cross(sub(p[1], p[0]), sub(p[2], p[0]))
        size = math.sqrt(dot(c, c))
        if size < 1e-9:
            continue
        n = tuple(x / size for x in c)
        for i in t[:3]:
            plane(i, n, -dot(n, p[0]), size)
        for a, b in ((0, 1), (1, 2), (2, 0)):
            count.setdefault(frozenset((t[a], t[b])), []).append((n, size))
    for e, at in count.items():  # an open edge holds its line
        if len(at) == 1:
            a, b = e
            d = sub(pts[b], pts[a])
            n = unit(cross(d, at[0][0]))
            for i in e:
                plane(i, n, -dot(n, pts[a]), 3 * dot(d, d))
    by = {i: set() for i in used}
    live = dict(enumerate(tris))
    for k, t in live.items():
        for i in t[:3]:
            by[i].add(k)

    def cost(a, b):
        q = [x + y for x, y in zip(Q[a], Q[b])]
        x, y, z = pts[b]
        return (q[0] * x * x + 2 * q[1] * x * y + 2 * q[2] * x * z + 2 * q[3] * x + q[4] * y * y + 2 * q[5] * y * z + 2 * q[6] * y
                + q[7] * z * z + 2 * q[8] * z + q[9])

    def fits(a, b):  # moving a onto b: nothing turned over, the surface still one sheet
        na, nb = ({i for k in by[j] for i in live[k][:3]} for j in (a, b))
        if len((na & nb) - {a, b}) > 2:
            return False
        kept = {frozenset(live[k][:3]) for k in by[b]}
        for k in by[a] - by[b]:
            t = live[k][:3]
            if frozenset(b if i == a else i for i in t) in kept:  # the last of a loose stone folding flat
                return False
            p = [pts[i] for i in t]
            q = [pts[b if i == a else i] for i in t]
            u, w = cross(sub(p[1], p[0]), sub(p[2], p[0])), cross(sub(q[1], q[0]), sub(q[2], q[0]))
            l = math.sqrt(dot(u, u) * dot(w, w))
            if l < 1e-9 or dot(u, w) < 0.25 * l:
                return False
        return True

    import heapq
    heap = []

    def offer(i):
        for j in {j for k in by[i] for j in live[k][:3]} - {i}:
            for a, b in ((i, j), (j, i)):
                if a not in pin:
                    heapq.heappush(heap, (cost(a, b), a, b, stamp[a], stamp[b]))

    left = {}  # a loose stone keeps eight triangles, so it's still a stone
    for t in tris:
        left[find(t[0])] = left.get(find(t[0]), 0) + 1
    stamp = dict.fromkeys(used, 0)
    for i in used:
        offer(i)
    while heap and len(live) > target:
        _, a, b, sa, sb = heapq.heappop(heap)
        if stamp.get(a) != sa or stamp.get(b) != sb or not by[a] & by[b] or left[find(a)] <= 9 or not fits(a, b):
            continue
        for k in list(by[a]):
            t = live[k]
            if b in t[:3]:
                for i in t[:3]:
                    by[i].discard(k)
                del live[k]
                left[find(a)] -= 1
            else:
                live[k] = tuple(b if i == a else i for i in t[:3]) + (t[3],)
                by[b].add(k)
        Q[b] = [x + y for x, y in zip(Q[a], Q[b])]
        del stamp[a]
        stamp[b] += 1
        offer(b)
    f = into or Mesh(name, "far version")
    f.tone = m.tone
    for mat in materials:
        for t in live.values():
            if t[3] == mat:
                f.face([pts[i] for i in t[:3]], material=mat, scale=scale)
    return f
