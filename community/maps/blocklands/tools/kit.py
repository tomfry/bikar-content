"""Small tools The Blocklands' scripts use: a PNG writer, an OBJ mesh builder (with blocks whose faces are shaded pixel by
pixel in vertex colours) and the route's geometry. Started from Inferno Run's (community/maps/inferno-run/tools/kit.py).

Plain Python 3 (no packages to install), so anyone can run `python3 tools/make_map.py` in the map's folder and get
the same files. See make_map.py for what's made and AGENTS.md (in the repository's root) for the formats.
"""

import json
import math
import random
import struct
import zlib


# MARK: PNG

def write_png(path, pixels, size, height=None):
    """Writes `pixels` (rows of (r, g, b, a), 0-255) as an RGBA PNG, `size` px wide (and `height` tall: square if None)."""
    raw = b"".join(b"\x00" + bytes(c for px in row for c in px) for row in pixels)

    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", size, height or size, 8, 6, 0, 0, 0))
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
        self.material = None
        # The vertex colour new corners take (sRGB 0-1), or None for none.
        self.colour = None
        # Shade baked into every corner, or None: light(point, out) -> a number its colour is multiplied by (the dark at
        # a wall's foot and under its eaves).
        self.light = None
        self.plain = set()
        self.parts = []

    def use(self, material):
        if not self.groups or self.groups[-1][0] != material:
            self.groups.append((material, []))
        self.material = material

    def _v(self, p):
        p = tuple(round(x, 4) for x in p)
        self.v.append(p + tuple(round(c, 3) for c in self.colour) if self.colour else p)
        if self.material in ("water", "falls"):
            self.plain.add(len(self.v))  # (drawn as the world's own water: no colour of theirs)
        return len(self.v)

    def part(self, name, pivot=None, opens=None):
        """Starts a named part (`o name`, AGENTS.md "Named parts"): what follows is in it, its pivot at `pivot`."""
        self.parts.append((name, pivot, opens, len(self.groups)))
        self.groups.append((self.material or "default", []))

    def pixel_face(self, corners, out, n, colour, rnd, spread=0.12, material=None, edge=0.82):
        """A flat four-cornered face cut into n x n squares, each its own shade of `colour` (sRGB 0-255), its rim a
        little darker: pixel art in vertex colours, so the model needs no texture. `corners`: a, b, c, d in order."""
        if material:
            self.use(material)
        a, b, c, d = corners
        for j in range(n):
            for i in range(n):
                def at(u, v):
                    top = [a[k] + (b[k] - a[k]) * u for k in range(3)]
                    bot = [d[k] + (c[k] - d[k]) * u for k in range(3)]
                    return tuple(top[k] + (bot[k] - top[k]) * v for k in range(3))
                k = 1 + rnd.uniform(-spread, spread)
                if n > 2 and (i in (0, n - 1) or j in (0, n - 1)):
                    k *= edge
                self.colour = tuple(min(1.0, max(0.0, colour[q] * k / 255)) for q in range(3))
                self.face([at(i / n, j / n), at((i + 1) / n, j / n), at((i + 1) / n, (j + 1) / n), at(i / n, (j + 1) / n)],
                          out, [(0, 0), (1, 0), (1, 1), (0, 1)])
        self.colour = None

    def pixel_box(self, lo, hi, colour, rnd, n=None, sides="xXYzZ", top=None, spread=0.12, material=None, per=1.0, edge=0.82):
        """A block from `lo` to `hi` whose faces are pixel art in vertex colours: each face cut into squares of about
        `per` metres (or `n` a side), `top` the colour of its top if it differs. No bottom unless `sides` has `y`."""
        x0, y0, z0 = lo
        x1, y1, z1 = hi
        f = {
            "x": ([(x0, y1, z0), (x0, y1, z1), (x0, y0, z1), (x0, y0, z0)], (-1, 0, 0), (z1 - z0, y1 - y0)),
            "X": ([(x1, y1, z1), (x1, y1, z0), (x1, y0, z0), (x1, y0, z1)], (1, 0, 0), (z1 - z0, y1 - y0)),
            "y": ([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], (0, -1, 0), (x1 - x0, z1 - z0)),
            "Y": ([(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)], (0, 1, 0), (x1 - x0, z1 - z0)),
            "z": ([(x1, y1, z0), (x0, y1, z0), (x0, y0, z0), (x1, y0, z0)], (0, 0, -1), (x1 - x0, y1 - y0)),
            "Z": ([(x0, y1, z1), (x1, y1, z1), (x1, y0, z1), (x0, y0, z1)], (0, 0, 1), (x1 - x0, y1 - y0)),
        }
        for s in sides:
            pts, out, (w, h) = f[s]
            cuts = n or max(1, min(4, round(max(w, h) / per)))
            self.pixel_face(pts, out, cuts, top if (s == "Y" and top) else colour, rnd, spread, material, edge)

    def flat_box(self, lo, hi, colour, sides="xXYzZ", top=None, material=None, shade=(0.86, 0.86, 1.0, 0.7, 0.92, 0.92)):
        """A block in vertex colours, one per face (lightly shaded by side), for far versions."""
        x0, y0, z0 = lo
        x1, y1, z1 = hi
        f = {
            "x": ([(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)], (-1, 0, 0), 0),
            "X": ([(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], (1, 0, 0), 1),
            "Y": ([(x0, y1, z0), (x0, y1, z1), (x1, y1, z1), (x1, y1, z0)], (0, 1, 0), 2),
            "y": ([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], (0, -1, 0), 3),
            "z": ([(x0, y0, z0), (x0, y1, z0), (x1, y1, z0), (x1, y0, z0)], (0, 0, -1), 4),
            "Z": ([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], (0, 0, 1), 5),
        }
        if material:
            self.use(material)
        for s in sides:
            pts, out, k = f[s]
            c = top if (s == "Y" and top) else colour
            self.colour = tuple(min(1.0, c[q] / 255 * shade[k]) for q in range(3))
            self.face(pts, out, [(0, 0), (1, 0), (1, 1), (0, 1)])
        self.colour = None

    def _t(self, u, v, w=None):
        self.vt.append((round(u, 4), round(v, 4)) if w is None else (round(u, 4), round(v, 4), round(w, 4)))
        return len(self.vt)

    def face(self, pts, out=None, uvs=None, material=None, colours=None):
        """A face of 3-8 corners. `out`: the way it should face (its corners are turned round if they don't).
        `uvs`: a texture coordinate per corner ((u, v) or (u, v, w)); none: planar, a texture copy every 2 m.
        `colours`: a colour per corner (sRGB 0-1) in place of the mesh's `colour`."""
        if material:
            self.use(material)
        pts = list(pts)
        uvs = list(uvs) if uvs else None
        colours = list(colours) if colours else None
        if out is not None:
            n = normal(pts)
            if dot(n, out) < 0:
                pts.reverse()
                if uvs:
                    uvs.reverse()
                if colours:
                    colours.reverse()
        if uvs is None:
            uvs = planar(pts, 2.0)
        if colours is None and self.light:
            base = self.colour or (1.0, 1.0, 1.0)
            colours = [tuple(min(1.0, c * self.light(p, out or (0, 1, 0))) for c in base) for p in pts]
        if colours:
            kept, vi = self.colour, []
            for p, c in zip(pts, colours):
                self.colour = c
                vi.append(self._v(p))
            self.colour = kept
        else:
            vi = [self._v(p) for p in pts]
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

    def triangles(self):
        return sum(len(f) - 2 for _, faces in self.groups for f in faces)

    def write(self, path):
        lines = [f"# {self.name}: {self.about}" if self.about else f"# {self.name}",
                 "# Made by tools/make_map.py for The Blocklands (CC-BY-4.0).",
                 f"# {self.triangles()} triangles"]
        # (Once any corner has a colour, every corner is given one: white shows the material as it is.)
        coloured = any(len(p) > 3 for p in self.v)
        # Corners alike are written once.
        def once(rows):
            seen = {}
            return seen, [seen.setdefault(r, len(seen) + 1) for r in rows]
        vs, vat = once("v " + " ".join("%g" % x for x in (p if len(p) > 3 or not coloured or i in self.plain else (*p, 1, 1, 1)))
                       for i, p in enumerate(self.v, 1))
        ts, tat = once(("vt %g %g" % t) if len(t) == 2 else ("vt %g %g %g" % t) for t in self.vt)
        lines += [*vs, *ts]
        starts = {at: (name, pivot, opens) for name, pivot, opens, at in self.parts}
        for gi, (mat, faces) in enumerate(self.groups):
            if gi in starts:
                name, pivot, opens = starts[gi]
                lines.append(f"o {name}")
                if pivot:
                    lines.append("# pivot %g %g %g" % tuple(pivot))
                if opens:
                    lines.append("# opens " + opens)
            if not faces:
                continue
            lines.append(f"usemtl {mat}")
            for f in faces:
                lines.append("f " + " ".join(f"{vat[v - 1]}/{tat[t - 1]}" for v, t in f))
        with open(path, "w") as fh:
            fh.write("\n".join(lines) + "\n")


# MARK: Blocks of blocks

DIRS = {
    # face: (its way out, the two axes across it)
    "x": ((-1, 0, 0), 2, 1), "X": ((1, 0, 0), 2, 1), "y": ((0, -1, 0), 0, 2), "Y": ((0, 1, 0), 0, 2),
    "z": ((0, 0, -1), 0, 1), "Z": ((0, 0, 1), 0, 1),
}
FACE_LIGHT = {"x": 0.92, "X": 0.94, "y": 0.66, "Y": 1.0, "z": 0.97, "Z": 0.9}


class Blocks:
    """A shape made of blocks on a grid: `cells` holds each block, (i, j, k) -> its colour (sRGB 0-255); only the faces
    that show are drawn, each corner darker where other blocks close in on it (so ledges and creases read), each block
    one shade all over. The grid's lines are at `xs`, `ys`, `zs` (metres), so blocks needn't all be one size."""

    def __init__(self, xs, ys, zs):
        self.lines = (list(xs), list(ys), list(zs))
        self.cells = {}

    @staticmethod
    def grid(lo, size, count):
        """Blocks of one size (a number or three) from the corner `lo`, `count` of them each way."""
        s = size if isinstance(size, (tuple, list)) else (size,) * 3
        return Blocks(*[[lo[a] + s[a] * i for i in range(count[a] + 1)] for a in range(3)])

    def middle(self, c):
        return tuple((self.lines[a][c[a]] + self.lines[a][c[a] + 1]) / 2 for a in range(3))

    def showing(self, skip=""):
        """The faces that show: (cell, side)."""
        for c in sorted(self.cells):
            for s, (out, _, _) in DIRS.items():
                if s in skip and (s != "y" or self.lines[1][c[1]] < 0.05):  # (undersides are left out only on the ground)
                    continue
                if (c[0] + out[0], c[1] + out[1], c[2] + out[2]) not in self.cells:
                    yield c, s

    def corner(self, c, s, a, b):
        """How closed in a corner of a face is, 0 (open) to 3."""
        out, ua, va = DIRS[s]
        n = [c[q] + out[q] for q in range(3)]

        def full(du, dv):
            p = list(n)
            p[ua] += du
            p[va] += dv
            return tuple(p) in self.cells
        du, dv = (1 if a else -1), (1 if b else -1)
        e, f = full(du, 0), full(0, dv)
        return 3 if e and f else int(e) + int(f) + int(full(du, dv))

    def quad(self, c, s):
        """A face's corners in order round it, and how closed in each is."""
        out, ua, va = DIRS[s]
        pts, dark = [], []
        for a, b in ((0, 0), (1, 0), (1, 1), (0, 1)):
            p = [0, 0, 0]
            for q in range(3):
                p[q] = self.lines[q][c[q] + (1 if out[q] > 0 else 0)]
            p[ua] = self.lines[ua][c[ua] + a]
            p[va] = self.lines[va][c[va] + b]
            pts.append(tuple(p))
            dark.append(self.corner(c, s, a, b))
        # The quad is split from its first corner to its third: turned so that the shade runs evenly over it.
        if dark[0] + dark[2] > dark[1] + dark[3]:
            pts, dark = pts[1:] + pts[:1], dark[1:] + dark[:1]
        return pts, dark

    def draw(self, m, material=None, skip="", deep=0.14, shade=None, faces=FACE_LIGHT):
        """Draws the blocks in vertex colours; `deep` how dark a crease gets, `shade(point)` a further shade."""
        if material:
            m.use(material)
        for c, s in self.showing(skip):
            pts, dark = self.quad(c, s)
            col = self.cells[c]
            cols = []
            for p, d in zip(pts, dark):
                k = faces[s] * (1 - deep * d) * (shade(p) if shade else 1.0)
                cols.append(tuple(min(1.0, max(0.0, v * k / 255)) for v in col[:3]))
            m.face(pts, DIRS[s][0], [(0, 0), (1, 0), (1, 1), (0, 1)], colours=cols)

    def finer(self, rnd, wear=0.3, grow=0.0, keep=None):
        """The same shape in blocks half the size, for the most detailed version: its corners and edges worn away here
        and there (`wear`), a few blocks standing proud (`grow`), each a shade of its own."""
        def halves(line):
            out = []
            for a, b in zip(line, line[1:]):
                out += [a, (a + b) / 2]
            return [2 * line[0] - out[1]] + out + [line[-1], line[-1] + (line[-1] - line[-2]) / 2]
        f = Blocks(*[halves(l) for l in self.lines])
        for (i, j, k), col in sorted(self.cells.items()):
            for d in range(8):
                g = 1 + rnd.uniform(-0.09, 0.09)
                f.cells[(2 * i + 1 + (d & 1), 2 * j + 1 + (d >> 1 & 1), 2 * k + 1 + (d >> 2))] = tuple(v * g for v in col[:3])
        whole = dict(f.cells)
        for c in sorted(whole):
            open_ = sum((c[0] + o[0], c[1] + o[1], c[2] + o[2]) not in whole for o, _, _ in DIRS.values())
            if open_ >= 2 and rnd.random() < wear * (open_ - 1) and not (keep and keep(f.middle(c))):
                del f.cells[c]
            elif open_ == 1 and rnd.random() < grow:
                for o, _, _ in DIRS.values():
                    n = (c[0] + o[0], c[1] + o[1], c[2] + o[2])
                    if n not in whole and all(0 < n[q] < len(f.lines[q]) - 2 for q in range(3)):
                        f.cells[n] = whole[c]
        return f

    def mean(self, skip="y"):
        """The colour the shape has from a distance: its showing faces' mean, in light (far versions are drawn in it)."""
        total, area = [0.0] * 3, 0.0
        for c, s in self.showing(skip):
            pts, dark = self.quad(c, s)
            _, ua, va = DIRS[s]
            size = abs(pts[2][ua] - pts[0][ua]) * abs(pts[2][va] - pts[0][va])
            k = 1 - 0.14 * sum(dark) / 4
            for q in range(3):
                total[q] += (self.cells[c][q] * k / 255) ** 2.2 * size
            area += size
        return tuple(255 * (t / area) ** (1 / 2.2) for t in total)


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
    """Texture coordinates projected onto the face's own plane: a copy every `scale` metres, upright on walls."""
    n = normal(pts)
    ax = [abs(x) for x in n]
    if ax[1] >= ax[0] and ax[1] >= ax[2]:
        return [(p[0] / scale, p[2] / scale) for p in pts]
    if ax[0] >= ax[2]:
        return [(p[2] / scale, p[1] / scale) for p in pts]
    return [(p[0] / scale, p[1] / scale) for p in pts]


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
