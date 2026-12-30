#!/usr/bin/env python3
"""Inferno Run's creatures: the scenery and spectators of its Hell, every one an original design for Bikar.

    python3 tools/creatures.py            (in the map's folder, or from anywhere)

writes each creature's models into models/ (the full version, a .far.obj and, for the crowd, a .mid.obj) and its
materials into materials.json (only the keys named `<creature>/<material>`; the rest of the file is left as it is).
It writes no textures: the creatures wear the map's own (tools/textures.py): a scaled `hide` and a ringed `horn`, pale
and tinted by their vertex colours, `bonestone` and `runes`. Their bodies are one skin each (tools/skin.py), thinned to
the triangles each level can have. Plain Python 3, nothing to install. AGENTS.md (in the repository's root) is the
format: metres, +x east, +y up, +z south, the front towards -z, the origin on the ground where a copy stands.

The creatures (new words, new shapes; the genre's moods, nobody's monsters):

- cinderhulk: a hunched brute of cracked basalt hide, its head low between its shoulders, horns swept back like a
  ram's turned the wrong way, knuckles near its knees. The crowd's big cheerers: its hide is the `skin` tint (one
  colour per copy from a palette), its arms `arm-left` and `arm-right` hang from their shoulders for the crowd to
  raise and pump, and its cracks glow.
- sootling: a small pot-bellied imp with a round head, wide bat ears, two horn nubs, a whip tail with a burning tuft
  and an ember cupped in its right hand. In the crowd (`skin` tint, arm parts), and `sootling-perch` sits on a
  girder's edge with its legs and tail hanging, holding its ember up beside its face.
- gloamjelly: a floating bell like a jellyfish's, dark plum with glowing spots round its rim, three eyes in a triangle
  on its front and eight long tendrils trailing under it (`flutter`). Its origin is its lowest tendril's tip.
- skrawk: a bat-winged flier with a single swept-back crest, a pointed snout and a forked whip tail, its wings
  three-fingered (`flutter`, beating together). `skrawk-flock` is five of them in a loose skein, for a mover to
  circle. Their origin is the middle of the (leading) body.
- clatterling: a scuttling crawler in an ochre shell of five overlapping plates, six spindly legs, two raised scythe
  arms and a curled hooked tail; two red eye-pits under its face plate. A creature of shell, not a skeleton.
- ashgaunt: a gaunt, stooped giant sixty metres tall on the skyline, arms hanging to its knees, a branching crown of
  horns, lava veins and two eye-fires that show through the haze.
- vigilith: a stone warden crouched on a rune-cut plinth, wings folded up over its shoulders like a cloak, claws over
  the plinth's edge, its runes and eyes burning.
"""

import json
import math
import os
import struct
import sys
import zlib

TOOLS = os.path.dirname(os.path.abspath(__file__))
MAP = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)

from skin import Figure  # noqa: E402


# MARK: Vectors

def add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def mul(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def length(a):
    return math.sqrt(dot(a, a))


def norm(a):
    n = length(a)
    return a if n < 1e-12 else mul(a, 1 / n)


def lerp(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(len(a)))


def centroid(pts):
    s = (0.0, 0.0, 0.0)
    for p in pts:
        s = add(s, p)
    return mul(s, 1 / len(pts))


def normal(pts):
    n = (0.0, 0.0, 0.0)
    for i in range(1, len(pts) - 1):
        n = add(n, cross(sub(pts[i], pts[0]), sub(pts[i + 1], pts[0])))
    return n


def rot_x(deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return ((1, 0, 0), (0, c, -s), (0, s, c))


def rot_y(deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return ((c, 0, s), (0, 1, 0), (-s, 0, c))


def rot_z(deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return ((c, -s, 0), (s, c, 0), (0, 0, 1))


def mat_mul(a, b):
    return tuple(tuple(sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)) for i in range(3))


def apply(m, p):
    return (dot(m[0], p), dot(m[1], p), dot(m[2], p))


I3 = ((1, 0, 0), (0, 1, 0), (0, 0, 1))


# MARK: Colours

def hexc(h):
    h = h.lstrip("#")
    return (int(h[0:2], 16) / 255, int(h[2:4], 16) / 255, int(h[4:6], 16) / 255)


def grey(k):
    return (k, k, k)


def times(c, k):
    return (min(1.0, c[0] * k), min(1.0, c[1] * k), min(1.0, c[2] * k))


def flat(c):
    """One colour for every corner."""
    col = hexc(c) if isinstance(c, str) else c
    return lambda p, n: col


def lit(c, low=0.62):
    """A colour, darker underneath: a corner's by the way it faces."""
    col = hexc(c) if isinstance(c, str) else c
    return lambda p, n: times(col, low + (1 - low) * (0.5 + 0.5 * n[1]))


def along(c0, c1, a, b, low=0.7):
    """One colour at `a` running to another at `b`, darker underneath."""
    c0, c1 = (hexc(c) if isinstance(c, str) else c for c in (c0, c1))
    d = sub(b, a)

    def colour(p, n):
        t = max(0.0, min(1.0, dot(sub(p, a), d) / dot(d, d)))
        return times(lerp(c0, c1, t), low + (1 - low) * (0.5 + 0.5 * n[1]))

    return colour


# MARK: Models

class Model:
    """An OBJ model being built (AGENTS.md, "Models"): faces in materials, in parts, a colour and a normal per corner
    (`v x y z r g b`, sRGB; `vn`). A part (`o name`) is written in its own frame, about its pivot (`# pivot x y z`);
    faces are given in the model's frame and moved into it."""

    def __init__(self, name, about, by="tools/creatures.py"):
        self.name, self.about, self.by = name, about, by
        self.parts = [{"name": None, "pivot": (0.0, 0.0, 0.0), "faces": []}]
        self.cur = self.parts[0]

    def part(self, name, pivot):
        self.cur = {"name": name, "pivot": pivot, "faces": []}
        self.parts.append(self.cur)

    def body(self):
        self.cur = self.parts[0]

    def face(self, pts, material, colour, out=None, uvw=None, normals=None):
        """A face of 3-8 corners. `colour`: one, one per corner, or a function of (place, normal). `out`: the way it
        should face (its corners are turned round if it doesn't). `uvw`: a texture coordinate per corner, (u, v) or
        (u, v, w). `normals`: one per corner, for a face shaded round."""
        rows = []
        for i, p in enumerate(pts):  # corners that meet (a pole) count once
            if not rows or length(sub(p, rows[-1][1])) > 1e-6:
                rows.append((i, p))
        while len(rows) > 1 and length(sub(rows[0][1], rows[-1][1])) < 1e-6:
            rows.pop()
        if len(rows) < 3:
            return
        n = normal([p for _, p in rows])
        if length(n) < 1e-12:
            return
        if out is not None and dot(n, out) < 0:
            rows.reverse()
            n = mul(n, -1)
        n = norm(n)
        ns = [norm(normals[i]) if normals else n for i, _ in rows]
        cols = [colour(p, q) if callable(colour) else colour[i] if isinstance(colour, list) else colour
                for (i, p), q in zip(rows, ns)]
        self.cur["faces"].append((material, [p for _, p in rows], cols, [uvw[i] for i, _ in rows] if uvw else None, ns))

    def triangles(self):
        return sum(len(f[1]) - 2 for p in self.parts for f in p["faces"])

    def write(self, path):
        vs, ts, ns, body = {}, {}, {}, []

        def index(book, key):
            return book.setdefault(key, len(book) + 1)

        for part in self.parts:
            if not part["faces"]:
                continue
            if part["name"]:
                body.append(f"o {part['name']}")
                body.append("# pivot %s %s %s" % tuple(num(x) for x in part["pivot"]))
            for mat in dict.fromkeys(f[0] for f in part["faces"]):
                body.append(f"usemtl {mat}")
                for m, pts, cols, uvs, nors in part["faces"]:
                    if m != mat:
                        continue
                    words = []
                    own = f"  # {len(ts)}" if mat == "runes" else ""  # make_scenery.py moves these onto its atlas: never shared
                    for k, (p, c, n) in enumerate(zip(pts, cols, nors)):
                        q = sub(p, part["pivot"])
                        v = index(vs, "v %s %s %s %s %s %s" % (*(num(x) for x in q), *(num(x, 2) for x in c)))
                        t = index(ts, "vt " + " ".join(num(x) for x in uvs[k]) + own) if uvs else ""
                        words.append(f"{v}/{t}/{index(ns, 'vn ' + ' '.join(num(x, 3) for x in n))}")
                    body.append("f " + " ".join(words))
        with open(path, "w") as fh:
            fh.write("\n".join([f"# {self.name}: {self.about}", f"# Made by {self.by} for Inferno Run (CC-BY-4.0).",
                                f"# {self.triangles()} triangles", *vs, *(t.split("  #")[0] for t in ts), *ns, *body]) + "\n")


def num(x, places=4):
    s = ("%." + str(places) + "f") % x
    s = s.rstrip("0").rstrip(".") if "." in s else s
    return "0" if s in ("-0", "") else s


# MARK: Shapes

def laid(pts, n, scale):
    """A face's corners on a texture, a copy every `scale` metres, laid from the side it faces most."""
    ax = [abs(x) for x in n]
    if ax[1] > 1.2 * max(ax[0], ax[2]):
        return [(p[0] / scale, -p[2] / scale) for p in pts]
    if ax[0] >= ax[2]:
        return [(-p[2] / scale if n[0] > 0 else p[2] / scale, p[1] / scale) for p in pts]
    return [(-p[0] / scale if n[2] < 0 else p[0] / scale, p[1] / scale) for p in pts]


def skin(m, f, lo, hi, h, count, material, colour, scale=1.0, reach=0.2, care=None):
    """A `Figure`'s skin, `count` triangles of it, its folds in the dark: returns what lays it into the model, as it
    is or (-1) its mirror image (a left arm from a right one)."""
    pts, tris = f.mesh(lo, hi, h, count, care)
    f.laid = [tuple(pts[i] for i in t) for t in tris]
    ns = [f.normal(p) for p in pts]
    cols = [times(colour(p, n), f.shade(p, n, reach)) for p, n in zip(pts, ns)]

    def lay(s=1):
        for t in tris:
            q, nq = [pts[i] for i in t], [ns[i] for i in t]
            fn = norm(normal(q))
            nq = [n if dot(n, fn) > 0.2 else fn for n in nq]
            uv = laid(q, norm(add(fn, centroid(nq))), scale)
            if s < 0:
                q, nq = [(-x, y, z) for x, y, z in q], [(-x, y, z) for x, y, z in nq]
                fn = (-fn[0], fn[1], fn[2])
            m.face(q, material, [cols[i] for i in t], out=fn, uvw=uv, normals=nq)

    return lay


def blob(m, c, r, material, colour, seg=8, rings=6, rot=I3, lat=(-90.0, 90.0), uv=None):
    """An ellipsoid (or a band of one, `lat` in degrees) round `c`, radii `r`, turned by `rot`, shaded round. `uv`:
    metres a copy of the texture covers."""
    r = (r, r, r) if isinstance(r, (int, float)) else r

    def at(i, j):
        la = math.radians(lat[0] + (lat[1] - lat[0]) * i / rings)
        lo = 2 * math.pi * ((j % seg) + 0.5 * (i % 2)) / seg
        d = (math.cos(la) * math.cos(lo), math.sin(la), math.cos(la) * math.sin(lo))
        return add(c, apply(rot, (r[0] * d[0], r[1] * d[1], r[2] * d[2]))), norm(apply(rot, (d[0] / r[0], d[1] / r[1], d[2] / r[2])))

    for i in range(rings):
        for j in range(seg):
            a, b, e, f = at(i, j), at(i, j + 1), at(i + 1, j + 1), at(i + 1, j)
            for q in ((a, b, e), (a, e, f)) if i % 2 else ((a, b, f), (b, e, f)):
                pts = [p for p, _ in q]
                out = centroid([n for _, n in q])
                m.face(pts, material, colour, out=out, normals=[n for _, n in q], uvw=laid(pts, out, uv) if uv else None)


def frames(pts, up=(0, 1, 0)):
    """A frame (tangent, normal, binormal) at each point of a polyline, turned as little as it can be."""
    n = len(pts)
    ts = [norm(sub(pts[min(i + 1, n - 1)], pts[max(i - 1, 0)])) for i in range(n)]
    ref = up if abs(dot(up, ts[0])) < 0.9 else (0, 0, 1) if abs(ts[0][2]) < 0.9 else (1, 0, 0)
    nn = norm(sub(ref, mul(ts[0], dot(ref, ts[0]))))
    out = []
    for t in ts:
        nn = norm(sub(nn, mul(t, dot(nn, t))))
        out.append((t, nn, cross(t, nn)))
    return out


def tube(m, pts, radii, material, colour, sides=6, caps=(False, False), squash=1.0, up=(0, 1, 0), uvw=None, uv=None,
         smooth=True):
    """A tube along `pts` (a horn, a claw, a tail), its radius at each point (0: a point), shaded round. `squash`
    flattens it along its frame's normal (a blade). `uvw`: a texture coordinate from a corner's place (`flutter`);
    `uv`: (copies round it, metres a copy covers along it)."""
    fr = frames(pts, up)
    rings, far = [], [0.0]
    for a, b in zip(pts, pts[1:]):
        far.append(far[-1] + length(sub(b, a)))
    for i, (p, r, (t, nn, bb)) in enumerate(zip(pts, radii, fr)):
        i0, i1 = max(i - 1, 0), min(i + 1, len(pts) - 1)
        slope = (radii[i0] - radii[i1]) / (far[i1] - far[i0] or 1)
        ring = []
        for k in range(sides + 1):
            a = 2 * math.pi * (k % sides) / sides
            d = add(mul(nn, squash * math.cos(a)), mul(bb, math.sin(a)))
            n = norm(add(add(mul(nn, math.cos(a)), mul(bb, squash * math.sin(a))), mul(t, slope)))
            q = add(p, mul(d, r))
            ring.append((q, n, uvw(q) if uvw else (k / sides * uv[0], far[i] / uv[1]) if uv else None))
        rings.append(ring)
    for i in range(len(pts) - 1):
        for k in range(sides):
            q = [rings[i][k], rings[i][k + 1], rings[i + 1][k + 1], rings[i + 1][k]]
            mid = lerp(pts[i], pts[i + 1], 0.5)
            m.face([x[0] for x in q], material, colour, out=sub(centroid([x[0] for x in q]), mid),
                   uvw=[x[2] for x in q] if q[0][2] else None, normals=[x[1] for x in q] if smooth else None)
    for end, i, s in ((caps[0], 0, -1), (caps[1], -1, 1)):
        if end and radii[i] > 1e-6:
            q = rings[i][:-1]
            m.face([x[0] for x in q], material, colour, out=mul(fr[i][0], s), uvw=[x[2] for x in q] if q[0][2] else None)


def sheet(m, at, nu, nv, material, colour, out, uv=None, around=False, smooth=True, both=None):
    """A sheet `at(i, j)`, i to `nu` and j to `nv`, shaded round, facing `out` (a function of a place). `uv(i, j)`:
    its texture coordinates; `around`: its last column is its first; `both`: a colour for a back to it as well."""
    g = {(i, j): at(i % nu if around else i, j) for i in range(nu + 1) for j in range(nv + 1)}
    cells = [(i, j) for i in range(nu) for j in range(nv)]
    ns = {k: (0.0, 0.0, 0.0) for k in g}
    for i, j in cells:
        c = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
        n = add(cross(sub(g[c[1]], g[c[0]]), sub(g[c[3]], g[c[0]])), cross(sub(g[c[3]], g[c[2]]), sub(g[c[1]], g[c[2]])))
        if dot(n, out(centroid([g[k] for k in c]))) < 0:
            n = mul(n, -1)
        for k in c:
            ns[k] = add(ns[k], n)
    if around:
        for j in range(nv + 1):
            ns[0, j] = ns[nu, j] = add(ns[0, j], ns[nu, j])
    for i, j in cells:
        c = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
        p = [g[k] for k in c]
        o = centroid([ns[k] for k in c])
        t = [uv(*k) for k in c] if uv else None
        if length(sub(p[0], p[2])) <= length(sub(p[1], p[3])):
            two = ((0, 1, 2), (0, 2, 3))
        else:
            two = ((1, 2, 3), (1, 3, 0))
        for q in two:
            m.face([p[k] for k in q], material, colour, out=o, uvw=[t[k] for k in q] if t else None,
                   normals=[ns[c[k]] for k in q] if smooth else None)
            if both:
                m.face([p[k] for k in q], material, both, out=mul(o, -1), uvw=[t[k] for k in q] if t else None,
                       normals=[mul(ns[c[k]], -1) for k in q] if smooth else None)


def box(m, c, size, material, colour, rot=I3, sides="xXyYzZ", uv=None):
    """A box of `size` round `c`, turned by `rot`; `sides` which of its faces (x -x, X +x, y -y…)."""
    hx, hy, hz = size[0] / 2, size[1] / 2, size[2] / 2
    f = {
        "x": ([(-hx, -hy, -hz), (-hx, -hy, hz), (-hx, hy, hz), (-hx, hy, -hz)], (-1, 0, 0)),
        "X": ([(hx, -hy, -hz), (hx, hy, -hz), (hx, hy, hz), (hx, -hy, hz)], (1, 0, 0)),
        "y": ([(-hx, -hy, -hz), (hx, -hy, -hz), (hx, -hy, hz), (-hx, -hy, hz)], (0, -1, 0)),
        "Y": ([(-hx, hy, -hz), (-hx, hy, hz), (hx, hy, hz), (hx, hy, -hz)], (0, 1, 0)),
        "z": ([(-hx, -hy, -hz), (-hx, hy, -hz), (hx, hy, -hz), (hx, -hy, -hz)], (0, 0, -1)),
        "Z": ([(-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)], (0, 0, 1)),
    }
    for s in sides:
        local, out = f[s]
        pts = [add(c, apply(rot, p)) for p in local]
        o = apply(rot, out)
        m.face(pts, material, colour, out=o, uvw=laid(pts, o, uv) if uv else None)


def over(f, p, n, reach):
    """How far the skin laid on a figure stands out from `p` along `n` (its flat triangles cut the corners)."""
    best = 0.0
    for a, b, c in f.laid:
        e1, e2 = sub(b, a), sub(c, a)
        h = cross(n, e2)
        d = dot(e1, h)
        if abs(d) < 1e-12:
            continue
        s = sub(p, a)
        u, q = dot(s, h) / d, cross(s, e1)
        v, t = dot(n, q) / d, dot(e2, q) / d
        if u >= 0 and v >= 0 and u + v <= 1 and best < t < reach:
            best = t
    return best


def seam(m, f, pts, width, material="glowing", colours=None, lift=0.012, toward=None):
    """A crack glowing in a figure's skin: a low ridge along `pts`, each put on the surface (looking along `toward`,
    or straight in from where it is), pointed at both ends, its edges under the skin so it never stands off it."""
    on = []
    for p in pts:
        q = f.cast(sub(p, mul(toward, 5 * f.wide)), toward, 10 * f.wide) if toward else None
        if q is None:
            q = p
            for _ in range(12):
                q = sub(q, mul(f.normal(q), 0.8 * f.at(q)))
        on.append((q, f.normal(q)))
    up = [over(f, q, n, 6 * lift) for q, n in on]
    for i in range(len(on) - 1):  # and halfway along each length
        mid, n = lerp(on[i][0], on[i + 1][0], 0.5), norm(add(on[i][1], on[i + 1][1]))
        k = over(f, mid, n, 8 * lift) - (up[i] + up[i + 1]) / 2
        if k > 0:
            up[i], up[i + 1] = up[i] + k, up[i + 1] + k
    on = [(add(q, mul(n, k)), n) for (q, n), k in zip(on, up)]
    rows = []
    for i, (q, n) in enumerate(on):
        d = norm(sub(on[min(i + 1, len(on) - 1)][0], on[max(i - 1, 0)][0]))
        s = norm(cross(n, d))
        w = 0.0 if i in (0, len(on) - 1) else width / 2
        rows.append((add(q, mul(s, -w)), add(q, mul(n, lift)), add(q, mul(s, w)), n))
    hot = colours or CRACK
    for i, (a, b) in enumerate(zip(rows, rows[1:])):
        for k in (0, 1):
            m.face([a[k], b[k], b[k + 1], a[k + 1]], material, [hot[1 - k], hot[1 - k], hot[k], hot[k]], out=a[3])


def halo(m, centre, size, material="halo-glow"):
    """A glow that faces you at night (AGENTS.md's `halo`): one quad, its corners at its middle, `size` metres."""
    w = size / 100
    m.cur["faces"].append((material, [centre] * 4, [(1, 1, 1)] * 4, [(0, 0, w), (1, 0, w), (1, 1, w), (0, 1, w)], [(0, 0, -1)] * 4))


# MARK: PNG

def write_png(path, pixels):
    size = len(pixels)
    raw = b"".join(b"\x00" + bytes(v for px in row for v in px) for row in pixels)

    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


# MARK: Cinderhulk

CRACK = [(1.0, 0.62, 0.16), (1.0, 0.34, 0.05)]
HULK = lit(grey(1.0), 0.7)  # times the copy's `skin`
HULK_HORN = ("#8a7460", "#2e241e")


def cinderhulk(level):
    """The hunched brute. `level`: "near", "mid" (the crowd's back rows) or "far"."""
    near, far = level == "near", level == "far"
    m = Model("cinderhulk" + ("" if near else "." + level),
              "a hunched brute of cracked basalt hide, horns swept back, knuckles near its knees; "
              "its hide is the `skin` tint, its arms `arm-left` and `arm-right` hang from its shoulders")
    f = Figure(0.07, floor=0.0)
    f.ball((0, 1.0, 0.07), (0.38, 0.24, 0.29)).ball((0, 1.27, -0.12), (0.43, 0.36, 0.36), soft=0.12)
    f.ball((0.2, 1.62, -0.2), (0.27, 0.23, 0.24), soft=0.05).ball((0, 1.83, 0.12), (0.62, 0.3, 0.4), soft=0.1)
    f.ball((0.56, 1.84, 0.0), (0.2, 0.18, 0.24), soft=0.1).limb([(0, 1.3, 0.3), (0, 1.75, 0.45), (0, 2.02, 0.2)], [0.1, 0.1, 0.12], soft=0.12)
    f.limb([(0.27, 0.98, 0.07), (0.37, 0.56, -0.1), (0.345, 0.15, 0.05)], [0.235, 0.165, 0.115])
    f.ball((0.37, 0.38, 0.05), (0.13, 0.2, 0.14)).ball((0.345, 0.06, -0.08), (0.16, 0.1, 0.24), soft=0.05)
    for k in (-1, 0, 1):
        f.ball((0.345 + 0.1 * k, 0.05, -0.28 + 0.03 * abs(k)), (0.052, 0.06, 0.08), soft=0.02)
    # The head, low and forward between the shoulders: a heavy brow, a jutting jaw, deep sockets.
    f.limb([(0, 1.78, -0.1), (0, 1.84, -0.42)], [0.27, 0.19], soft=0.08).ball((0, 1.87, -0.47), (0.2, 0.19, 0.22))
    f.limb([(0, 1.955, -0.675), (0.17, 1.985, -0.6)], [0.055, 0.05], soft=0.03).ball((0, 1.72, -0.6), (0.17, 0.085, 0.15), soft=0.04)
    f.limb([(0.17, 1.72, -0.6), (0.19, 1.8, -0.42)], [0.06, 0.08], soft=0.04).ball((0, 1.85, -0.7), (0.05, 0.045, 0.05), soft=0.03)
    f.ball((0.095, 1.895, -0.72), (0.062, 0.036, 0.07), soft=0.015, scoop=True).ball((0, 1.795, -0.76), (0.13, 0.014, 0.08), soft=0.012, scoop=True)
    count = {"near": 276, "mid": 116, "far": 66}[level]
    if far:  # so few triangles lose its head: one laid over it
        blob(m, (0, 1.88, -0.4), (0.22, 0.21, 0.34), "skin", lambda p, n: times(HULK(p, n), 0.75 + 0.25 * n[1]), 5, 3, uv=0.8)
    skin(m, f, (-0.9, -0.05, -0.85), (0.9, 2.2, 0.62), 0.045, count, "skin", HULK, 0.8, 0.3,
         lambda p: 5.0 if p[2] < -0.4 and p[1] > 1.6 else 1.0)()
    for s in (-1, 1):
        blob(m, (0.095 * s, 1.895, -0.665), (0.05, 0.03, 0.035) if not far else (0.055, 0.04, 0.05), "glowing", flat(EYE_GOLD), 4 if far else 5, 2)
        path = hulk_horn(s)
        n = {"near": 5, "mid": 4, "far": 3}[level]
        tube(m, path if near else path[::2], [0.1, 0.092, 0.075, 0.048, 0.0] if near else [0.1, 0.075, 0.0], "horn",
             along(*HULK_HORN, path[0], path[-1]), n, uv=(2, 0.4))
        if near:
            tube(m, [(0.12 * s, 1.74, -0.71), (0.145 * s, 1.84, -0.75), (0.13 * s, 1.93, -0.74)], [0.034, 0.024, 0.0], "horn",
                 flat("#d8c8a4"), 3, uv=(1, 0.3))
            for k in (-1, 0, 1):
                b = (0.345 * s + 0.1 * k, 0.06, -0.33 + 0.03 * abs(k))
                tube(m, [b, (b[0], 0.0, -0.44)], [0.042, 0.0], "horn", flat("#4a3a2e"), 3, uv=(1, 0.3))
    if near:  # slabs of basalt grown through the hump
        for x, y, z, a, r in ((-0.36, 2.08, 0.1, 22, 0.17), (0.38, 2.06, 0.14, -24, 0.16), (0.02, 2.13, 0.3, 4, 0.14)):
            blob(m, (x, y, z), (r, 0.075, r * 1.15), "basalt", lit("#b8aeb0"), 5, 2, rot=mat_mul(rot_z(a), rot_x(18)), uv=1.0)
    cracks = [([(0.05, 1.7), (0.11, 1.55), (0.02, 1.4), (0.08, 1.22), (0.03, 1.08)], 0.06), ([(0.09, 1.56), (0.22, 1.5), (0.3, 1.36)], 0.045),
              ([(0.03, 1.4), (-0.13, 1.36), (-0.2, 1.22)], 0.045)]
    back = [([(-0.16, 1.95), (-0.04, 1.7), (-0.12, 1.48), (-0.02, 1.25)], 0.06), ([(-0.05, 1.7), (0.18, 1.62), (0.24, 1.45)], 0.045)]
    f.wide = 0.5
    if not far:
        for (path, w), z in [(c, 1) for c in cracks[:3 if near else 1]] + [(c, -1) for c in back[:2 if near else 1]]:
            seam(m, f, [(x, y, -0.3 if z > 0 else 0.3) for x, y in (path if near else (path[0], path[len(path) // 2], path[-1]))], w * (1 if near else 1.3), toward=(0, 0, z), lift=0.02)
    # Arms: long, hanging from the shoulders, the fists by the knees. The crowd turns them up about the pivots.
    a = Figure(0.05, both=False)
    a.ball((0.67, 1.75, -0.07), (0.17, 0.2, 0.19)).limb([(0.69, 1.7, -0.08), (0.79, 1.3, -0.1)], [0.15, 0.115])
    a.limb([(0.79, 1.3, -0.1), (0.825, 1.05, -0.17), (0.82, 0.8, -0.23)], [0.12, 0.155, 0.1]).ball((0.82, 0.71, -0.26), (0.13, 0.12, 0.13))
    for k in (-1, 0, 1):
        a.limb([(0.82 + 0.08 * k, 0.7, -0.35), (0.82 + 0.075 * k, 0.6, -0.33)], [0.048, 0.044], soft=0.015)
    a.limb([(0.73, 0.74, -0.33), (0.74, 0.65, -0.39)], [0.045, 0.04], soft=0.02)
    lay = skin(m, a, (0.4, 0.45, -0.55), (1.1, 2.05, 0.25), 0.04, {"near": 96, "mid": 30, "far": 12}[level], "skin", HULK, 0.8, 0.2,
               lambda p: 7.0 if p[1] < 0.84 else 1.0)
    for s, name in ((-1, "arm-left"), (1, "arm-right")):
        m.part(name, (0.66 * s, 1.78, -0.08))
        lay(s)
        if near:
            b = Figure(0.05, both=False)
            b.laid = [tuple((x * s, y, z) for x, y, z in t) for t in a.laid]
            b.pieces = [((lambda p, d=d: d((abs(p[0]), p[1], p[2]))), k, (c[0] * s, c[1], c[2]), r) for d, k, c, r in a.pieces]
            seam(m, b, [(0.74 * s, 1.56, -0.2), (0.86 * s, 1.36, -0.22), (0.8 * s, 1.18, -0.32), (0.9 * s, 0.98, -0.28)], 0.05, lift=0.018)
        m.body()
    return m


EYE_GOLD = (1.0, 0.86, 0.3)


def hulk_horn(s):
    return [(0.15 * s, 2.0, -0.42), (0.36 * s, 2.1, -0.36), (0.51 * s, 2.2, -0.13), (0.55 * s, 2.32, 0.13),
            (0.5 * s, 2.52, 0.33)]


# MARK: Sootling

IMP = lit(grey(1.0), 0.66)
EMBER = [(1.0, 0.62, 0.12), (1.0, 0.78, 0.25), (1.0, 0.5, 0.08)]


def imp_place(hc, tilt):
    rot = rot_x(tilt)
    return lambda p: add(hc, apply(rot, p))


def imp_skull(f, at, tilt):
    """The sootling's head on a figure: round, wide in the cheek, a snub nose, brows drawn down over deep sockets."""
    t = (tilt, 0, 0)
    f.ball(at((0, 0.01, 0.0)), (0.185, 0.165, 0.18), turn=t).ball(at((0.1, -0.06, -0.09)), (0.085, 0.07, 0.08), turn=t)
    f.limb([at((0.015, 0.05, -0.185)), at((0.15, 0.105, -0.11))], [0.026, 0.032], soft=0.025).ball(at((0, -0.012, -0.195)), 0.032, soft=0.02)
    f.ball(at((0, -0.12, -0.1)), (0.08, 0.045, 0.07), turn=t)
    f.ball(at((0.08, 0.018, -0.195)), (0.058, 0.03, 0.05), turn=(tilt, 0, 16), soft=0.012, scoop=True)


def imp_head(m, level, at, tilt):
    """What the skull carries: bat ears, horn nubs, slanted eyes and a grin full of the fire inside."""
    near, far = level == "near", level == "far"
    rot = rot_x(tilt)
    turn = lambda d: apply(rot, d)  # noqa: E731
    for s in (-1, 1):
        # Ears: cupped, out sideways and a little up and back, a ragged notch in the lower edge.
        rim = [(0.13, 0.1, 0.0), (0.3, 0.165, 0.04), (0.475, 0.17, 0.12), (0.33, 0.05, 0.1), (0.14, -0.05, 0.04)]
        if far:
            rim = [rim[0], rim[2], rim[4]]
        rim = [at((x * s, y, z)) for x, y, z in rim]
        deep = at((0.2 * s, 0.045, 0.1))
        fwd, back = turn((0.25 * s, 0.1, -1)), turn((-0.1 * s, 0, 1))
        if far:
            m.face(rim, "skin", grey(0.8), out=fwd, uvw=laid(rim, fwd, 0.5))
            thick = [add(rim[0], turn((0, 0, 0.05))), rim[1], add(rim[2], turn((0, 0, 0.05)))]
            m.face(thick, "skin", grey(0.55), out=back, uvw=laid(thick, back, 0.5))
        else:
            for i in range(len(rim)):
                p, q = rim[i], rim[(i + 1) % len(rim)]
                m.face([p, q, deep], "hide", [hexc("#a8503a"), hexc("#a8503a"), hexc("#3a100a")], out=fwd, uvw=laid([p, q, deep], fwd, 0.5))
            hump = add(deep, turn((0, 0, 0.035)))
            for i in range(len(rim) - 1):
                p, q = rim[i], rim[i + 1]
                m.face([p, q, hump], "skin", [grey(0.95), grey(0.95), grey(0.6)], out=back, uvw=laid([p, q, hump], back, 0.5))
        if near:
            tube(m, [at((0.075 * s, 0.135, -0.05)), at((0.105 * s, 0.215, -0.045)), at((0.1 * s, 0.275, 0.0))], [0.036, 0.024, 0.0], "horn",
                 along("#7a6654", "#2a201c", at((0.08 * s, 0.13, -0.05)), at((0.1 * s, 0.27, 0))), 4, uv=(1, 0.15))
        blob(m, at((0.08 * s, 0.017, -0.163)), (0.052, 0.024, 0.024) if near else (0.055, 0.03, 0.035), "glowing",
             flat((1.0, 0.92, 0.35)), 4 if far else 5, 2, rot=mat_mul(rot, rot_z(16 * s)))
    return turn


def imp_grin(m, f, at):
    """A crooked grin, lit from inside, a fang at each end of it."""
    f.wide = 0.3
    rot = norm(sub(at((0, 0, 1)), at((0, 0, 0))))
    seam(m, f, [at((x, y, -0.3)) for x, y in ((-0.115, -0.05), (-0.06, -0.082), (0, -0.09), (0.06, -0.082), (0.115, -0.05))], 0.032,
         colours=[(1.0, 0.66, 0.16), (0.9, 0.3, 0.04)], lift=0.008, toward=rot)


def imp_claws(m, wrist, toward, spread):
    """Three hooked claws from a hand at `wrist`, pointing along `toward`, side by side along `spread`."""
    for k in (-1, 0, 1):
        b = add(wrist, mul(spread, 0.028 * k))
        tube(m, [b, add(add(b, mul(norm(toward), 0.105)), mul(spread, 0.012 * k))], [0.018, 0.0], "horn", flat("#5a483a"), 3, uv=(1, 0.2))


def fire(m, c, w, h, cards=2):
    """The map's flame sprite on crossed cards, its root at `c`."""
    for k in range(cards):
        d = apply(rot_y(180 * k / cards + 25), (w / 2, 0, 0))
        a, b = (0.02, 0.98) if k % 2 else (0.98, 0.02)
        m.face([sub(c, d), add(c, d), add(add(c, d), (0, h, 0)), add(sub(c, d), (0, h, 0))], "fire", (1, 1, 1),
               out=(d[2], 0, -d[0]), uvw=[(a, 0.02), (b, 0.02), (b, 0.97), (a, 0.97)])


def imp_ember(m, level, at):
    """The ember a sootling holds: a glowing coal with a flicker of flame over it, and a halo at night."""
    if level == "far":
        blob(m, add(at, (0, 0.04, 0)), (0.07, 0.11, 0.07), "glowing", flat(EMBER[1]), 4, 2)
        return
    blob(m, at, 0.06, "glowing", lambda p, n: EMBER[1] if n[1] > 0.2 else EMBER[2], 5 if level == "near" else 4, 2)
    fire(m, add(at, (0, 0.0, 0)), 0.17, 0.24, 2 if level == "near" else 1)
    if level == "near":
        halo(m, add(at, (0, 0.05, 0)), 1.6)


def imp_tail(m, level, pts):
    """A whip of a tail, a tuft of fire at its end."""
    if level != "near":
        pts = pts[::2]
    n = len(pts)
    tube(m, pts, [0.045 - 0.032 * i / (n - 1) for i in range(n)], "skin", IMP, 4 if level == "near" else 3, uv=(1, 0.4))
    if level != "far":
        blob(m, pts[-1], 0.034, "glowing", flat(EMBER[2]), 4, 2)
        fire(m, add(pts[-1], (0, -0.02, 0)), 0.13, 0.19, 2 if level == "near" else 1)


def imp_arm(sh, elbow, wrist, hand):
    a = Figure(0.025, both=False)
    a.ball(sh, 0.062).limb([sh, elbow, wrist], [0.05, 0.034, 0.03]).ball(lerp(elbow, wrist, 0.3), 0.041)
    return a.ball(hand, (0.046, 0.044, 0.05))


def around(pts, r):
    return tuple(min(p[i] for p in pts) - r for i in range(3)), tuple(max(p[i] for p in pts) + r for i in range(3))


def sootling(level):
    """The small imp standing, for the crowd: arms hanging (the crowd raises them), an ember in its right hand."""
    near = level == "near"
    m = Model("sootling" + ("" if near else "." + level),
              "a small pot-bellied imp, bat ears, horn nubs, a burning tail tuft and an ember in its right hand; "
              "its hide is the `skin` tint, its arms `arm-left` and `arm-right` hang from its shoulders")
    f = Figure(0.04, floor=0.0)
    f.fine = 0.002
    f.ball((0, 0.58, 0.04), (0.14, 0.12, 0.12)).ball((0, 0.735, -0.045), (0.185, 0.185, 0.18), soft=0.07)
    f.ball((0, 0.9, 0.015), (0.17, 0.11, 0.12), soft=0.05).ball((0.17, 0.955, 0.0), 0.055).limb([(0, 0.95, 0.0), (0, 1.05, -0.05)], [0.085, 0.085])
    f.limb([(0.1, 0.56, 0.04), (0.155, 0.35, -0.09), (0.135, 0.17, 0.08), (0.12, 0.055, -0.01)], [0.085, 0.052, 0.036, 0.036], soft=0.02)
    f.limb([(0.12, 0.035, 0.01), (0.125, 0.03, -0.12)], [0.038, 0.042], soft=0.02)
    for k in (-1, 0, 1):
        f.limb([(0.125, 0.03, -0.11), (0.125 + 0.045 * k, 0.018, -0.21 + 0.015 * abs(k))], [0.026, 0.016], soft=0.01)
    at = imp_place((0, 1.1, -0.08), 0)
    imp_skull(f, at, 0)
    skin(m, f, (-0.35, -0.02, -0.4), (0.35, 1.35, 0.25), 0.026, {"near": 440, "mid": 116, "far": 60}[level], "skin", IMP, 0.5, 0.12,
         lambda p: 6.0 if p[1] > 1.0 and p[2] < -0.1 else 1.0)()
    imp_head(m, level, at, 0)
    if near:
        imp_grin(m, f, at)
    imp_tail(m, level, [(0, 0.58, 0.12), (0, 0.48, 0.32), (0.05, 0.46, 0.5), (0.12, 0.56, 0.64), (0.16, 0.74, 0.68)])
    pts = [(0.2, 0.97, 0.0), (0.285, 0.775, 0.01), (0.292, 0.605, -0.095), (0.29, 0.555, -0.125)]
    a = imp_arm(*pts)
    lay = skin(m, a, *around(pts, 0.1), 0.02, {"near": 44, "mid": 20, "far": 10}[level], "skin", IMP, 0.5, 0.08)
    for s, name in ((-1, "arm-left"), (1, "arm-right")):
        m.part(name, (0.2 * s, 0.97, 0.0))
        lay(s)
        if near:
            imp_claws(m, (0.29 * s, 0.535, -0.14), (0, -0.7, -0.7), (1, 0, 0))
        if s == 1:
            imp_ember(m, level, (0.29, 0.53, -0.2))
        m.body()
    return m


def sootling_perch(level):
    """A sootling sitting on a girder's edge (its origin the seat, on the girder's top), legs and tail hanging over
    the front, one hand on its knee and its ember held up beside its face."""
    near = level == "near"
    m = Model("sootling-perch" + ("" if near else "." + level),
              "a sootling sitting on an edge, legs and tail hanging, its ember held up beside its face; "
              "the origin is its seat (stand it on a girder's top, its front to the drop)")
    f = Figure(0.04)
    f.fine = 0.002
    f.ball((0, 0.11, 0.02), (0.15, 0.115, 0.13)).ball((0, 0.26, -0.05), (0.185, 0.18, 0.175), soft=0.07)
    f.ball((0, 0.42, -0.04), (0.17, 0.11, 0.12), soft=0.05).ball((0.17, 0.47, -0.06), 0.055).limb([(0, 0.47, -0.06), (0, 0.56, -0.13)], [0.085, 0.085])
    f.limb([(0.1, 0.085, 0.0), (0.16, 0.085, -0.25), (0.14, -0.2, -0.29), (0.13, -0.34, -0.35)], [0.085, 0.052, 0.036, 0.036], soft=0.02)
    f.limb([(0.13, -0.34, -0.34), (0.13, -0.405, -0.46)], [0.038, 0.042], soft=0.02)
    for k in (-1, 0, 1):
        f.limb([(0.13, -0.4, -0.45), (0.13 + 0.045 * k, -0.455, -0.53)], [0.026, 0.016], soft=0.01)
    at = imp_place((0, 0.6, -0.16), -10)
    imp_skull(f, at, -10)
    skin(m, f, (-0.35, -0.55, -0.62), (0.35, 0.86, 0.25), 0.026, {"near": 380, "far": 50}[level], "skin", IMP, 0.5, 0.12,
         lambda p: 6.0 if p[1] > 0.5 and p[2] < -0.15 else 1.0)()
    imp_head(m, level, at, -10)
    if near:
        imp_grin(m, f, at)
    imp_tail(m, level, [(0, 0.08, 0.12), (0.02, -0.06, 0.2), (0.05, -0.32, 0.17), (0.08, -0.58, 0.1), (0.04, -0.78, 0.04)])
    # Left arm on the knee; right arm up, the ember before its face.
    for pts, claw, spread in (([(-0.19, 0.48, -0.06), (-0.29, 0.29, -0.08), (-0.18, 0.155, -0.22), (-0.165, 0.145, -0.265)], (0, -0.5, -0.8), (1, 0, 0)),
                              ([(0.19, 0.48, -0.06), (0.34, 0.3, -0.16), (0.32, 0.44, -0.35), (0.31, 0.49, -0.39)], (-0.4, 0.8, -0.5), (0.8, 0.5, 0))):
        skin(m, imp_arm(*pts), *around(pts, 0.1), 0.02, 64 if near else 10, "skin", IMP, 0.5, 0.08)()
        if near:
            imp_claws(m, pts[3], claw, spread)
    imp_ember(m, level, (0.28, 0.56, -0.43))
    return m


# MARK: Gloamjelly

SPOT = (0.25, 1.0, 0.75)
JELLY_EYE = (0.92, 1.0, 0.38)
BELL = [(1.26, 3.12), (1.36, 3.24), (1.4, 3.45), (1.33, 3.8), (1.13, 4.17), (0.8, 4.46), (0.42, 4.63), (0.0, 4.68)]


def bell(a, t):
    """The bell's skin at an angle and a share of the way up its section (0-1): ten soft lobes, deepest at the rim."""
    x = t * (len(BELL) - 1)
    i = min(int(x), len(BELL) - 2)
    r, y = (BELL[i][k] + (BELL[i + 1][k] - BELL[i][k]) * (x - i) for k in (0, 1))
    w = max(0.0, 1 - t * 1.25)
    c = math.cos(10 * a)
    r *= 1 + 0.045 * w * c
    return (r * math.cos(a), y - 0.09 * w * w * c, r * math.sin(a))


def gloamjelly(level):
    """The floating fiend: a bell, three eyes on its front, a frill, eight tendrils. Origin: its tendrils' tips."""
    near = level == "near"
    m = Model("gloamjelly" + ("" if near else "." + level),
              "a floating plum-dark bell with three eyes in a triangle, glowing spots round its rim and eight trailing "
              "tendrils (`flutter`); the origin is its lowest tendril's tip")

    def plum(p, n):  # paler at the rim and along the lobes, dark at the crown
        t = max(0.0, min(1.0, (p[1] - 3.1) / 1.5))
        a = math.atan2(p[2], p[0])
        k = 1 + 0.22 * (1 - t) * math.cos(10 * a)
        return times(lerp(hexc("#c070b4"), hexc("#4e2048"), t ** 0.6), k * (0.72 + 0.28 * (0.5 + 0.5 * n[1])))

    nu = 40 if near else 8
    rows = [0, 1 / 7, 2 / 7, 3 / 7, 4 / 7, 5 / 7, 6 / 7, 1] if near else [0, 0.4, 0.75, 1]
    out = lambda p: (p[0], p[1] - 3.3, p[2])  # noqa: E731
    uv = lambda i, j: (8 * i / nu, 2.5 * rows[j])  # noqa: E731
    sheet(m, lambda i, j: bell(2 * math.pi * i / nu, rows[j]), nu, len(rows) - 1, "jelly", plum, out, uv, around=True)
    # Its underside: a lip, then a hollow going up into the dark, and a glowing heart seen from below.
    under = [(1.0, None), (0.8, 3.36), (0.4, 3.62), (0.0, 3.7)] if near else [(1.0, None), (0.0, 3.7)]
    nx = 20 if near else 8

    def hollow(i, j):
        a = 2 * math.pi * i / nx
        x, y, z = bell(a, 0)
        k, h = under[j]
        return (x * k, y if h is None else h, z * k)

    sheet(m, hollow, nx, len(under) - 1, "jelly", lambda p, n: lerp(hexc("#120410"), hexc("#7a3a70"), min(1.0, math.hypot(p[0], p[2]) / 1.3) ** 2),
          lambda p: (0, -1, 0), lambda i, j: (4 * i / nx, j * 0.5), around=True)
    if near:
        blob(m, (0, 3.52, 0), (0.42, 0.22, 0.42), "glowing", lambda p, n: lerp((0.1, 0.5, 0.4), (0.3, 1.0, 0.8), 0.5 - 0.5 * n[1]), 9, 4)

    def turned(a, y):  # a place on the bell at a height, and the frame there: along, up, out
        lo, hi = 2 / 7, 1.0
        for _ in range(24):
            t = (lo + hi) / 2
            lo, hi = (t, hi) if bell(a, t)[1] < y else (lo, t)
        p = bell(a, lo)
        e = 0.01
        d = norm(cross(sub(bell(a, lo + e), p), sub(bell(a + e, lo), p)))
        d = d if dot(d, p) > 0 else mul(d, -1)
        x = norm(cross((0, 1, 0), d))
        return p, ((x[0], cross(d, x)[0], d[0]), (x[1], cross(d, x)[1], d[1]), (x[2], cross(d, x)[2], d[2])), d

    # Glowing spots, one on each lobe (not on the front, where the eyes are).
    for k in range(10 if near else 0):
        a = 2 * math.pi * k / 10
        if abs((math.degrees(a) - 270 + 180) % 360 - 180) < 40:
            continue
        for y, r in ((3.46, 0.075), (3.72, 0.045)):
            p, rot, d = turned(a, y)
            blob(m, p, (r, r * 1.25, 0.03), "glowing", flat(SPOT), 6, 1, rot=mat_mul(rot, rot_x(90)), lat=(0, 90))
    # Three eyes in a triangle on its front (-z): a heavy lid all round, a glowing ball in it, a slit.
    for th, y, r in ((270, 4.0, 0.16), (249, 3.62, 0.14), (291, 3.62, 0.14)):
        p, rot, d = turned(math.radians(th), y)
        if not near:
            t = norm(cross((0, 1, 0), d))
            c = add(p, mul(d, 0.1))
            m.face([add(c, mul(t, -r)), add(c, (0, -r, 0)), add(c, mul(t, r)), add(c, (0, r, 0))], "glowing", JELLY_EYE, out=d)
            continue
        ring = [add(p, apply(rot, (r * 1.18 * math.cos(2 * math.pi * k / 10), r * 0.95 * math.sin(2 * math.pi * k / 10), 0.02))) for k in range(10)]
        lid = {(k, j): add(ring[k], apply(rot, (0.3 * r * math.cos(b) * math.cos(2 * math.pi * k / 10), 0.3 * r * math.cos(b) * math.sin(2 * math.pi * k / 10), 0.42 * r * math.sin(b) - 0.02)))
               for k in range(10) for j, b in enumerate((0.0, math.pi / 2, math.pi))}
        sheet(m, lambda i, j, lid=lid: lid[i, j], 10, 2, "jelly", lit("#8a4a80", 0.5), lambda q, d=d: d, lambda i, j: (i * 0.2, j * 0.2), around=True)
        blob(m, add(p, mul(d, -0.035)), (r * 0.98, r * 0.8, r * 0.75), "glowing", flat(JELLY_EYE), 8, 3, rot=rot)
        blob(m, add(p, mul(d, r * 0.62)), (0.017, r * 0.55, 0.035), "jelly", flat("#0c0208"), 4, 2, rot=rot)
    # A frill of lobes hanging from the rim, rippling.
    if near:
        for k in range(20):
            a = [2 * math.pi * (k + t) / 20 for t in (0, 0.5, 1)]
            top = [bell(x, 0) for x in a]
            low = add(mul(sub(top[1], (0, top[1][1], 0)), 1.03), (0, top[1][1] - (0.34 if k % 2 else 0.24), 0))
            u = k / 20
            for q in ((top[0], top[1], low), (top[1], top[2], low)):
                m.face(list(q), "flutter-frill", [hexc("#84407a"), hexc("#84407a"), hexc("#d8a0e0")], out=(top[1][0], 0, top[1][2]),
                       uvw=[(u, 0, 0), (u, 0, 0), (u, 1, 0.3)])
    # Tendrils: long tapering cords, three-sided, weighted to wave more towards the tips; and, between them, four
    # ruffled arms, broad at the root.
    drops = (0.0, 0.42, 0.18, 0.55, 0.3, 0.08, 0.5, 0.25)
    for k in range(8 if near else 4):
        a = 2 * math.pi * (k + 0.3) / (8 if near else 4)
        r0 = 0.6 + 0.35 * (k % 2)
        n = 8 if near else 1
        pts = []
        for j in range(n + 1):
            t = j / n
            rr = r0 * (1 - 0.35 * t) + 0.22 * math.sin(t * 5.0 + k) * t
            pts.append((rr * math.cos(a + 0.35 * t), 3.45 + (drops[k] - 3.45) * t, rr * math.sin(a + 0.35 * t)))
        u = (k * 0.37) % 1
        wave = lambda q, u=u, y1=drops[k]: (u, 0, 0.98 * max(0.0, min(1.0, (3.45 - q[1]) / (3.45 - y1))))  # noqa: E731
        fade = along("#7a3470", "#e8b8f0", pts[0], pts[-1], 0.8)
        if near:
            tube(m, pts, [0.085 * (1 - 0.8 * j / n) + (0.02 if j == n - 1 else 0) for j in range(n)] + [0.0], "flutter-tendril", fade, 3, uvw=wave)
        else:
            d = (0.1 * math.cos(a + 1.57), 0, 0.1 * math.sin(a + 1.57))
            q = [sub(pts[0], d), add(pts[0], d), pts[1]]
            m.face(q, "flutter-tendril", fade, out=(math.cos(a), 0, math.sin(a)), uvw=[wave(x) for x in q])
    for k in range(4 if near else 0):
        a, n = 2 * math.pi * (k + 0.5) / 4, 7
        rows = []
        for j in range(n + 1):
            t = j / n
            w = 0.2 * (1 - 0.7 * t)
            c = (0.34 * (1 - 0.2 * t) * math.cos(a + 0.9 * t), 3.55 - 2.2 * t, 0.34 * (1 - 0.2 * t) * math.sin(a + 0.9 * t))
            d = (math.cos(a + 0.9 * t), 0, math.sin(a + 0.9 * t))
            e = (-d[2], 0, d[0])
            rows.append([add(c, add(mul(d, w), mul(e, 0.07 * (-1) ** j))), c, add(c, add(mul(d, -0.6 * w), mul(e, -0.07 * (-1) ** j)))])
        for j in range(n):
            for i in (0, 1):
                q = [rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i]]
                m.face(q, "flutter-arm", along("#b070a8", "#f0c8f4", (0, 3.55, 0), (0, 1.3, 0)), out=(-math.sin(a), 0, math.cos(a)), normals=[norm((-math.sin(a), 0.2, math.cos(a)))] * 4,
                       uvw=[(k / 4, 0, 0.6 * (3.55 - min(3.55, p[1])) / 2.2) for p in q])
    if near:
        halo(m, (0, 3.5, 0), 5.0)
    return m


# MARK: Skrawk

def skrawk_body(level):
    f = Figure(0.04)
    f.fine = 0.002
    f.ball((0, 0, -0.06), (0.12, 0.115, 0.22)).ball((0, -0.01, 0.12), (0.085, 0.08, 0.2)).ball((0.09, 0.05, -0.12), (0.06, 0.05, 0.1))
    f.limb([(0, 0.02, -0.2), (0, 0.045, -0.34)], [0.075, 0.065]).ball((0, 0.05, -0.38), (0.078, 0.075, 0.1))
    f.limb([(0, 0.035, -0.44), (0, -0.005, -0.62)], [0.05, 0.014], soft=0.03).limb([(0, 0.0, -0.4), (0, -0.03, -0.54)], [0.035, 0.014], soft=0.015)
    f.limb([(0.02, 0.09, -0.46), (0.07, 0.1, -0.38)], [0.018, 0.02], soft=0.015)
    f.limb([(0, 0.0, 0.25), (0, 0.02, 0.6)], [0.05, 0.028])
    f.ball((0.06, 0.07, -0.44), (0.03, 0.017, 0.035), soft=0.008, scoop=True)
    pts, tris = f.mesh((-0.2, -0.16, -0.68), (0.2, 0.18, 0.68), 0.02, {"near": 170, "flock": 130, "far": 14}[level],
                       lambda p: 4.0 if p[2] < -0.3 else 1.0)
    return [(p, f.normal(p), f.shade(p, f.normal(p), 0.08)) for p in pts], tris


def skrawk_into(m, body, level, at=(0, 0, 0), bank=0.0, phase=0.0):
    """One skrawk at `at`, banked `bank` degrees, its wings beating with phase `phase` (their `vt` u)."""
    far = level == "far"
    rot = rot_z(bank)
    P = lambda p: add(at, apply(rot, p))  # noqa: E731
    N = lambda n: apply(rot, n)  # noqa: E731
    pts, tris = body
    coat = along("#8a5a44", "#54362a", (0, 0, -0.5), (0, 0, 0.6), 0.45)
    for t in tris:
        q = [pts[i] for i in t]
        n = normal([x[0] for x in q])
        m.face([P(x[0]) for x in q], "hide", [times(coat(x[0], x[1]), x[2]) for x in q], out=N(n), uvw=laid([x[0] for x in q], norm(n), 0.35),
               normals=[N(x[1]) for x in q])
    for s in (-1, 1):
        if far:
            continue
        blob(m, P((0.05 * s, 0.069, -0.44)), (0.02, 0.016, 0.03), "glowing", flat((1.0, 0.5, 0.15)), 4, 2, rot=rot)
        tube(m, [P((0.05 * s, -0.06, 0.12)), P((0.07 * s, -0.13, 0.2)), P((0.08 * s, -0.12, 0.33))], [0.032, 0.02, 0.0], "horn", flat("#5a4436"), 3, uv=(1, 0.2))
    if not far:  # the crest, a swept blade; the tail's whip and its barbed fork
        tube(m, [P((0, 0.1, -0.42)), P((0, 0.17, -0.29)), P((0, 0.215, -0.14)), P((0, 0.225, 0.0))], [0.045, 0.04, 0.025, 0.0], "horn",
             along("#a0785a", "#4a2a1c", P((0, 0.1, -0.42)), P((0, 0.22, 0))), 4, squash=0.4, up=N((1, 0, 0)), uv=(1, 0.2))
        tube(m, [P((0, 0.018, 0.57)), P((0, -0.03, 0.93)), P((0, 0.0, 1.22))], [0.029, 0.018, 0.009], "hide", flat("#54362a"), 4, uv=(1, 0.35))
    a = (0, 0.0, 1.18)
    for s in (-1, 1):
        for o in (1, -1):
            q = [(0, 0.006 * o, 0.45) if far else a[:1] + (0.006 * o,) + a[2:], (0.13 * s, 0, 1.36), (0.02 * s, 0.003 * o, 1.27)]
            m.face([P(x) for x in q], "hide", hexc("#6a4030" if o > 0 else "#3a2018"), out=N((0, o, 0)), uvw=[(x[0], x[2]) for x in q])
    # Wings: an arm to the wrist, three long fingers from it, and the skin between them cambered, scalloped along its
    # trailing edge, all beating together (`flutter`: each corner by how far it is from the shoulder).
    for s in (-1, 1):
        weigh = lambda x: (phase, 0, min(0.98, max(0.0, abs(x) - 0.11) / 1.25 * 0.98))  # noqa: E731
        sh, el, wr = (0.1 * s, 0.05, -0.12), (0.34 * s, 0.13, -0.02), (0.58 * s, 0.18, -0.12)
        tips = [(1.36 * s, 0.3, -0.12), (1.2 * s, 0.2, 0.3), (0.8 * s, 0.09, 0.47)]
        rear = (0.08 * s, -0.01, 0.28)
        if far:
            q = [sh, (0.58 * s, 0.18, -0.13), tips[0], tips[1], tips[2], rear]
            m.face([P(x) for x in q], "flutter-wing", hexc("#7e2a1c"), out=N((0, 1, 0)), uvw=[weigh(x[0]) for x in q])
            continue

        def cord(line, radii):
            uv = [weigh(x[0]) for x in line]
            fr = frames([P(x) for x in line])
            ring = [[(add(P(p), add(mul(nn, r * math.cos(c)), mul(bb, r * math.sin(c)))), add(mul(nn, math.cos(c)), mul(bb, math.sin(c))))
                     for c in (0.5, 0.5 + 2 * math.pi / 3, 0.5 + 4 * math.pi / 3)] for p, r, (_, nn, bb) in zip(line, radii, fr)]
            for i in range(len(line) - 1):
                for k in range(3):
                    x = [ring[i][k], ring[i][(k + 1) % 3], ring[i + 1][(k + 1) % 3], ring[i + 1][k]]
                    m.face([y[0] for y in x], "flutter-wing", lit("#4a2c22", 0.5), out=add(x[0][1], x[1][1]), uvw=[uv[i], uv[i], uv[i + 1], uv[i + 1]],
                           normals=[y[1] for y in x])

        bend = lambda q, t: add(lerp(wr, q, t), (0, 0.05 * math.sin(math.pi * t), 0))  # noqa: E731
        cord([sh, el, wr], [0.036, 0.026, 0.026])
        for q in tips:
            cord([wr, bend(q, 0.5), q], [0.018, 0.013, 0.0])
        tube(m, [P(wr), P(add(wr, (0.02 * s, 0.05, -0.08)))], [0.016, 0.0], "flutter-wing", flat("#c8b090"), 3, uvw=lambda q: weigh(wr[0]))
        skin_ = along("#8e2e1e", "#5a1812", P(wr), P((1.1 * s, 0.2, 0.3)), 0.7)

        def web(a, b, root, dip):  # the skin between two fingers (or the arm and the flank): slack, its edge drawn in
            rows = []
            for j in range(4):
                t = j / 3
                pa, pb = a(t), b(t)
                c = lerp(pa, pb, 0.5)
                c = add(lerp(c, root, dip * t), (0, -0.045 * math.sin(math.pi * min(1, t * 1.1)) if t else 0, 0))
                rows.append([pa, c, pb])
            for j in range(3):
                for i in (0, 1):
                    q = [rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i]]
                    m.face([P(x) for x in q], "flutter-wing", [times(skin_(P(x), N((0, 1, 0))), 1.12 if (y in (1, 2)) == (i == 0) else 0.8) for y, x in enumerate(q)],
                           out=N((0, 1, 0)), uvw=[weigh(x[0]) for x in q])

        web(lambda t: bend(tips[0], t), lambda t: bend(tips[1], t), wr, 0.2)
        web(lambda t: bend(tips[1], t), lambda t: bend(tips[2], t), wr, 0.2)
        web(lambda t: bend(tips[2], t), lambda t: lerp(el, lerp(tips[2], rear, 0.5), t), wr, 0.06)
        web(lambda t: lerp(el, lerp(tips[2], rear, 0.5), t), lambda t: lerp(sh, rear, t), el, 0.0)


def skrawk(level):
    m = Model("skrawk" + ("" if level == "near" else "." + level),
              "a bat-winged flier: a swept-back crest, a pointed snout, a forked whip tail, three-fingered wings "
              "(`flutter`); the origin is the middle of its body, its front -z")
    skrawk_into(m, skrawk_body(level), level)
    return m


FLOCK = [((0, 0, 0), 0, 0.0), ((-3.2, 0.8, 2.6), 12, 0.21), ((3.4, -0.5, 2.2), -10, 0.43),
         ((-1.4, 1.7, 5.2), 6, 0.64), ((2.2, 1.2, 5.8), -14, 0.86)]


def skrawk_flock(level):
    m = Model("skrawk-flock" + ("" if level == "near" else "." + level),
              "five skrawks in a loose skein, banked as if turning, each beating in its own time; for a mover to "
              "circle; the origin is the leader's body")
    body = skrawk_body("flock" if level == "near" else "far")
    for at, bank, phase in FLOCK:
        skrawk_into(m, body, level, at, bank, phase)
    return m


# MARK: Clatterling

SHELL = "#d8bc86"
SHELL_DARK = "#6a5644"


def clatterling(level):
    near = level == "near"
    m = Model("clatterling" + ("" if near else "." + level),
              "a scuttling crawler in an ochre shell of overlapping plates, six spindly legs, two raised scythe "
              "arms and a curled hooked tail, red eye-pits under its face plate")
    shell, dark = lit(SHELL, 0.5), lit(SHELL_DARK, 0.5)
    # The body under the shell, and a wedge of a head: a brow over the eye-pits, cheeks, a cleft jaw.
    f = Figure(0.04)
    f.fine = 0.003
    f.ball((0, 0.32, 0.05), (0.33, 0.13, 0.6)).ball((0, 0.31, -0.6), (0.19, 0.105, 0.13)).limb([(0.03, 0.4, -0.68), (0.19, 0.4, -0.6)], [0.035, 0.045], soft=0.02)
    f.ball((0.11, 0.245, -0.67), (0.07, 0.05, 0.07)).ball((0.1, 0.335, -0.73), (0.06, 0.032, 0.05), soft=0.015, scoop=True)
    for z in (-0.3, 0.05, 0.4):
        f.ball((0.3, 0.3, z), (0.1, 0.075, 0.085), soft=0.03)
    skin(m, f, (-0.45, 0.15, -0.85), (0.45, 0.52, 0.72), 0.03, 260 if near else 36, "hide", lambda p, n: lerp(hexc(SHELL), hexc(SHELL_DARK), max(0.0, min(1.0, (p[2] + 0.6) * 5))),
         0.5, 0.1, lambda p: 4.0 if p[2] < -0.5 else 0.6)()
    for s in (-1, 1):
        blob(m, (0.1 * s, 0.33, -0.69), (0.045, 0.024, 0.024), "glowing", flat((1.0, 0.28, 0.1)), 5 if near else 4, 2, rot=rot_z(-14 * s))
    # The shell: plates overlapping back over each other as a woodlouse's do, each ridged down the middle, flared to a
    # thick lip and drawn out to a point at each side.
    plates = [(-0.62, -0.3, 0.33, 0.17), (-0.4, -0.06, 0.41, 0.225), (-0.16, 0.2, 0.44, 0.25), (0.1, 0.44, 0.41, 0.225), (0.34, 0.68, 0.33, 0.17)]
    if not near:
        plates = [(-0.62, -0.06, 0.41, 0.21), (-0.16, 0.68, 0.43, 0.24)]
    nu = 10 if near else 4
    for z0, z1, w, h in plates:
        rows = [(0.0, 0.8, 0.0), (0.45, 0.95, 0.0), (0.92, 1.03, 0.0), (1.0, 1.03, 0.035)] if near else [(0.0, 0.85, 0), (1.0, 1.03, 0)]

        def at(i, j):
            v, k, under = rows[j]
            u = 2 * i / nu - 1
            a = u * 1.75
            r = k * (1 - 0.02 * (i % 2)) + (0.07 * k if i == nu / 2 else 0) - under
            return (w * r * math.sin(a), 0.36 + h * r * math.cos(a) + (0.012 if j == 2 else 0), z0 + (z1 - z0) * v + 0.1 * abs(u) ** 4 * v)

        sheet(m, at, nu, len(rows) - 1, "hide", lambda p, n, z0=z0, z1=z1: times(shell(p, n), 0.62 + 0.38 * max(0.0, min(1.0, (p[2] - z0) / (z1 - z0)))),
              lambda p: (p[0], p[1] - 0.25, 0.02), lambda i, j: (i * 0.2, j * 0.35))
        if near:  # its spine
            y = 0.36 + h * 1.08
            tube(m, [(0, y - 0.02, z1 - 0.12), (0, y + 0.05, z1 - 0.05), (0, y + 0.085, z1 + 0.05)], [0.04, 0.026, 0.0], "horn", flat("#b09468"), 4, uv=(1, 0.2))
    if near:
        for s in (-1, 1):  # hooked mandibles, and feelers
            tube(m, [(0.13 * s, 0.24, -0.7), (0.16 * s, 0.2, -0.83), (0.09 * s, 0.17, -0.94), (0.01 * s, 0.17, -0.95)], [0.036, 0.034, 0.022, 0.0], "horn", flat("#5e4836"), 5, uv=(1, 0.2))
            tube(m, [(0.06 * s, 0.42, -0.7), (0.16 * s, 0.56, -0.9), (0.3 * s, 0.56, -1.12)], [0.014, 0.01, 0.0], "horn", flat("#5e4836"), 3, uv=(1, 0.2))
    # Six legs: out from a socket and up to the knee, a barbed shin down to a point.
    for s in (-1, 1):
        for z, spread in ((-0.3, -0.25), (0.05, 0.0), (0.4, 0.3)):
            hip, knee, foot = (0.32 * s, 0.3, z), (0.78 * s, 0.6, z + spread * 0.6), (1.0 * s, 0.0, z + spread)
            if not near:
                tube(m, [hip, knee, foot], [0.045, 0.045, 0.0], "hide", dark, 3, uv=(1, 0.5))
                continue
            c = lerp(hip, knee, 0.25)
            tube(m, [hip, c, lerp(hip, knee, 0.32), lerp(hip, knee, 0.7), knee], [0.05, 0.055, 0.034, 0.048, 0.034], "hide", along(SHELL_DARK, SHELL, hip, knee, 0.6), 6, uv=(1, 0.4))
            d = sub(foot, knee)
            tube(m, [sub(knee, mul(norm(d), 0.03)), add(knee, mul(d, 0.08)), add(knee, mul(d, 0.2)), add(knee, mul(d, 0.7)), foot], [0.022, 0.046, 0.034, 0.02, 0.0],
                 "hide", along(SHELL, "#4a3a2e", knee, foot, 0.6), 6, uv=(1, 0.4))
            b = add(knee, mul(d, 0.42))
            tube(m, [b, add(b, (0.09 * s, 0.03, 0))], [0.018, 0.0], "horn", flat("#5e4836"), 3, uv=(1, 0.2))
    # Scythe arms, raised: up from under the face plate to the elbow, a notched blade down and forward.
    for s in (-1, 1):
        base, elbow, tip = (0.2 * s, 0.3, -0.52), (0.34 * s, 0.86, -0.7), (0.3 * s, 0.5, -1.06)
        if not near:
            tube(m, [base, elbow], [0.05, 0.04], "hide", shell, 3, uv=(1, 0.5))
            tube(m, [elbow, tip], [0.06, 0.0], "horn", dark, 3, uv=(1, 0.5))
            continue
        tube(m, [base, lerp(base, elbow, 0.15), lerp(base, elbow, 0.55), lerp(base, elbow, 0.92), elbow], [0.05, 0.045, 0.07, 0.042, 0.048], "hide", shell, 7,
             caps=(False, True), uv=(1, 0.4))
        blob(m, elbow, 0.055, "hide", shell, 6, 4, uv=0.4)
        mid = [elbow, (0.345 * s, 0.86, -0.86), (0.335 * s, 0.75, -0.985), (0.315 * s, 0.62, -1.045), tip]
        wide = [0.05, 0.085, 0.075, 0.045, 0.0]
        fr = frames(mid, (1, 0, 0))
        edge = [(add(p, mul(bb, w)), add(p, mul(bb, -w)), add(p, mul(nn, 0.02)), add(p, mul(nn, -0.02))) for p, w, (_, nn, bb) in zip(mid, wide, fr)]
        for i, (a, b) in enumerate(zip(edge, edge[1:])):
            for side in (2, 3):
                for e in (0, 1):
                    q = [a[e], a[side], b[side], b[e]]
                    m.face(q, "horn", [hexc("#e8dcc0"), hexc("#6a5442"), hexc("#6a5442"), hexc("#e8dcc0")], out=sub(a[side], mid[i]), uvw=[(0, i * 0.5), (0.3, i * 0.5), (0.3, i * 0.5 + 0.5), (0, i * 0.5 + 0.5)])
        for i in (1, 2, 3):  # teeth along its inner edge
            inner = min(edge[i][:2], key=lambda p: length(sub(p, base)))
            o = norm(sub(inner, mid[i]))
            tube(m, [lerp(mid[i], inner, 0.7), add(inner, mul(o, 0.035))], [0.022, 0.0], "horn", flat("#e8dcc0"), 3, uv=(1, 0.2))
    # The tail: knuckled segments curling up, ending in a sting.
    line = [(0, 0.33, 0.6), (0, 0.33, 0.78), (0, 0.38, 0.94), (0, 0.48, 1.06), (0, 0.61, 1.1), (0, 0.73, 1.05)]
    if near:
        pts, rad = [], []
        for i, (a, b) in enumerate(zip(line, line[1:])):
            r = 0.115 - 0.016 * i
            pts += [lerp(a, b, 0.06), lerp(a, b, 0.4), lerp(a, b, 0.86)]
            rad += [r * 0.62, r, r * 0.84]
        tube(m, pts, rad, "hide", shell, 7, caps=(False, True), uv=(2, 0.3))
        tube(m, [line[-1], (0, 0.8, 0.98), (0, 0.8, 0.87), (0, 0.74, 0.79)], [0.05, 0.04, 0.022, 0.0], "horn", flat("#4a382c"), 5, uv=(1, 0.2))
    else:
        tube(m, [line[0], line[3], (0, 0.8, 0.85)], [0.11, 0.07, 0.0], "hide", shell, 3, uv=(1, 0.5))
    return m


# MARK: Ashgaunt

def ashgaunt(level):
    near = level == "near"
    m = Model("ashgaunt" + ("" if near else "." + level),
              "a gaunt, stooped giant sixty metres tall: arms hanging to its knees, a branching crown of horns, lava "
              "veins and two eye-fires; for the skyline")
    f = Figure(1.0, floor=0.0)
    f.fine, f.wide = 0.08, 12.0
    # Hips, a hollow belly, a cage of ribs hung from a bent spine, collar bones, shoulders like a yoke.
    f.ball((0, 26.5, 1.0), (4.6, 2.4, 2.8)).limb([(0, 26, 1.6), (0, 31, 2.0), (0, 37, 2.8), (0, 42, 2.0)], [2.4, 1.9, 2.6, 2.4], soft=2.0)
    f.ball((0, 36.5, -0.2), (4.7, 5.0, 3.6), turn=(-12, 0, 0), soft=1.6).ball((0, 41.4, 1.2), (7.4, 1.9, 3.0), turn=(-10, 0, 0), soft=1.4)
    for k in range(5):
        y = 33.2 + 1.75 * k
        r = (3.9, 4.5, 4.9, 4.9, 4.4)[k]
        f.limb([(0.7, y - 0.9, -3.75 + 0.1 * k), (r * 0.75, y - 0.2, -2.7), (r + 0.25, y + 0.9, 0.2), (r * 0.6, y + 1.8, 3.2)], [0.42, 0.5, 0.5, 0.42], soft=0.35)
    f.limb([(0.6, 41.6, -2.9), (4.5, 42.6, -1.9), (7.4, 41.8, 0.3)], [0.55, 0.6, 0.9], soft=0.5)
    for k in range(6):
        f.ball((0, 30 + 2.2 * k, 4.0 + 0.16 * k + (0.7 if 1 < k < 5 else 0)), (0.5, 0.75, 0.8), soft=0.6)
    # Legs and long feet, knees like burls.
    f.limb([(3.3, 26.5, 0.8), (4.4, 20, 0.0), (4.7, 13.4, -1.4), (4.4, 7, 0.4), (4.2, 1.6, 0.8)], [2.3, 1.6, 1.35, 1.25, 1.0])
    f.ball((4.7, 13.4, -1.9), (1.45, 1.8, 1.4)).ball((4.5, 9.4, 0.8), (1.2, 2.8, 1.3)).ball((4.25, 0.8, -0.6), (1.35, 0.9, 2.4))
    for k in (-1, 0, 1):
        f.limb([(4.3 + 0.7 * k, 0.8, -1.8), (4.45 + 1.15 * k, 0.35, -3.9 + 0.4 * abs(k))], [0.6, 0.35], soft=0.3)
    # Arms to the knees, huge hands.
    f.ball((7.4, 41.0, 0.6), (1.6, 1.7, 1.7)).limb([(7.5, 41, 0.6), (8.9, 34, 1.3), (9.6, 27, 1.2), (9.9, 21, -0.1), (9.9, 15.4, -1.0)], [1.3, 0.95, 0.95, 0.95, 0.62])
    f.ball((9.55, 27.2, 1.5), 1.15).ball((9.8, 23.4, 0.4), (1.1, 2.4, 1.1)).ball((9.9, 14.2, -1.1), (0.85, 1.3, 1.15))
    # Neck and head, thrust forward: a long skull, cheekbones, a hollow cheek, a jaw hanging open.
    f.limb([(0, 42.0, 0.2), (0, 44.2, -3.6)], [1.6, 1.25]).ball((0, 45.4, -5.4), (1.9, 2.0, 2.4), turn=(20, 0, 0)).ball((0, 43.4, -6.6), (1.25, 1.9, 1.35), turn=(12, 0, 0))
    f.limb([(0.2, 46.2, -7.6), (1.7, 46.0, -6.6)], [0.5, 0.55], soft=0.35).limb([(0.7, 44.3, -7.5), (1.75, 44.7, -6.2)], [0.36, 0.5], soft=0.35)
    f.ball((0, 41.6, -6.6), (0.95, 0.75, 1.1), turn=(15, 0, 0), soft=0.5)
    f.ball((0.85, 45.25, -8.0), (0.72, 0.5, 0.9), soft=0.2, scoop=True).ball((0, 42.45, -7.9), (0.7, 0.5, 1.1), soft=0.25, scoop=True)
    ash = along("#8a7264", "#4e3e36", (0, 46, 0), (0, 0, 0), 0.5)
    skin(m, f, (-13, -0.5, -9.5), (13, 49, 7.5), 0.62, 1700 if near else 170, "hide", ash, 9.0, 3.0, lambda p: 6.0 if p[1] > 41 and p[2] < -4 else 5.0 if not near and p[0] > 7.5 and p[1] < 22 else 1.0)()
    for s in (-1, 1):
        blob(m, (0.85 * s, 45.25, -7.15), (0.62, 0.42, 0.45) if near else (0.8, 0.55, 1.0), "glowing", flat((1.0, 0.95, 0.6)), 6 if near else 4, 3 if near else 2)
        # The crown: antlers, each branching.
        for k, (spread, rise, lean) in enumerate(((2.8, 15.0, 1.5), (4.8, 11.5, -0.5), (1.2, 9.5, 2.5))):
            if not near and k == 2:
                continue
            root = (0.7 * s * (1 + k * 0.5), 46.6, -5.2 + k * 0.6)
            tip = (root[0] + spread * s, root[1] + rise, root[2] + lean)
            line = [root, add(lerp(root, tip, 0.25), (1.1 * s, -0.3, -0.7)), add(lerp(root, tip, 0.55), (0.9 * s, 0, 0.2)), add(lerp(root, tip, 0.82), (0.2 * s, 0, 0.3)), tip]
            tone = along("#7a6250", "#c8a884", root, tip, 0.5)
            if not near:
                tube(m, [line[0], line[2], line[4]], [0.6, 0.4, 0.0], "horn", tone, 3, uv=(2, 3.0))
                continue
            tube(m, line, [0.66, 0.52, 0.38, 0.22, 0.0], "horn", tone, 6, uv=(2, 3.0))
            for j, (dx, dy, dz) in ((1, (1.6, 2.6, -1.4)), (2, (2.0, 2.4, 0.8)), (3, (-1.2, 1.8, -0.8))):
                a, d = line[j], (dx * s, dy, dz)
                tube(m, [a, add(a, add(mul(d, 0.5), (0.25 * s, -0.25, 0))), add(a, d)], [0.32, 0.22, 0.0], "horn", tone, 4, uv=(1, 2.0))
        for k in (-1, 0, 1) if near else (0,):  # long fingers, and a thumb
            a = (9.9 * s + 0.55 * k, 13.4, -1.5)
            line = [a, (a[0] + 0.35 * k, 11.2, -2.3), (a[0] + 0.4 * k, 9.4, -2.2), (a[0] + 0.3 * k, 8.0, -1.4)]
            tube(m, line if near else [add(a, (0, 4.0, 0.7)), line[3]], [0.4, 0.33, 0.24, 0.0] if near else [1.0, 0.0], "hide", flat("#5a483e"), 5 if near else 3, uv=(1, 6.0))
        if near:
            a = (9.2 * s, 14.4, -1.8)
            tube(m, [a, (8.8 * s, 12.8, -2.7), (8.9 * s, 11.4, -2.7)], [0.42, 0.3, 0.0], "hide", flat("#5a483e"), 5, uv=(1, 6.0))
    halo(m, (0, 45.0, -8.4), 14.0)
    # Lava in its cracks: down the breastbone and belly, the thighs, the arms and the back.
    front = [([(0.2, 41.2), (-0.5, 39.2), (0.5, 37.2), (-0.3, 35.0), (0.5, 33.0), (-0.4, 30.4), (0.3, 28.2)], 1.0),
             ([(0.4, 37.4), (2.2, 36.4), (3.4, 37.2)], 0.7), ([(-0.3, 35.2), (-2.2, 34.0), (-3.4, 34.6)], 0.7),
             ([(3.6, 25.5), (4.6, 22.5), (4.0, 19.8), (4.9, 16.8)], 0.8), ([(-4.4, 23.5), (-3.8, 20.6), (-4.8, 18.0)], 0.8),
             ([(-4.9, 11.6), (-4.2, 9.0), (-4.7, 6.2), (-4.1, 3.6)], 0.7), ([(4.2, 10.6), (4.7, 8.2), (4.1, 5.6)], 0.7),
             ([(8.2, 38.6), (8.9, 35.8), (8.6, 33.0)], 0.6), ([(-9.5, 25.2), (-10.0, 22.6), (-9.6, 19.6)], 0.6), ([(9.5, 24.4), (10.0, 21.6), (9.6, 18.4)], 0.6), ([(-8.3, 38.4), (-8.9, 34.8)], 0.0)]
    back = [([(0.7, 42.6), (1.3, 39.6), (0.8, 36.6), (1.4, 33.6), (0.9, 30.2)], 0.9), ([(-1.0, 41.4), (-2.6, 39.0), (-2.2, 36.4)], 0.8),
            ([(4.2, 24.0), (4.8, 20.0), (4.4, 16.0)], 0.8), ([(-4.3, 11.4), (-4.7, 8.6), (-4.2, 5.4)], 0.7)]
    for z, seams in ((1, front), (-1, back)):
        for k, (path, w) in enumerate(seams):
            if w and (near or k in (0, 3, 5) and z > 0):
                seam(m, f, [(x, y, -2.0 * z) for x, y in (path if near else (path[0], path[len(path) // 2], path[-1]))], w * (0.8 if near else 1.5), toward=(0, 0, z),
                     lift=0.28 if near else 0.7)
    return m


# MARK: Vigilith

def prism(m, rows, cut, material, colour, uv, top=False):
    """A square moulding round the upright: `rows` of (half its width, y) from the bottom up, corners cut back."""
    def ring(h, y):
        q = h - cut
        return [(-q, y, -h), (q, y, -h), (h, y, -q), (h, y, q), (q, y, h), (-q, y, h), (-h, y, q), (-h, y, -q)]

    rs = [ring(*r) for r in rows]
    for a, b, (h0, y0), (h1, y1) in zip(rs, rs[1:], rows, rows[1:]):
        for i in range(8):
            k = (i + 1) % 8
            o = add(a[i], a[k])
            q = [a[i], a[k], b[k], b[i]]
            d = norm((o[0], 0, o[2]))
            out = norm(add(mul(d, y1 - y0), (0, h0 - h1, 0)))
            m.face(q, material, colour, out=out, uvw=laid(q, out if abs(out[1]) > 0.9 else d, uv))
    if top:
        m.face(rs[-1], material, colour, out=(0, 1, 0), uvw=laid(rs[-1], (0, 1, 0), uv))


def vigilith(level):
    near = level == "near"
    m = Model("vigilith" + ("" if near else "." + level),
              "a stone warden crouched on a rune-cut plinth, wings folded up over its shoulders, claws over the "
              "edge, its runes and eyes burning; 4.9 m to its wingtips")

    def stone(p, n):  # weathered: dark at the foot and under every ledge
        k = 0.6 + 0.4 * (0.5 + 0.5 * n[1])
        return grey(min(1.0, k * (0.72 + 0.28 * min(1.0, p[1] / 1.2)) * 1.05))

    # The plinth: a stepped base, a shaft with a rune plate let into it front and back, a moulded capstone.
    if near:
        prism(m, [(1.0, -0.1), (1.0, 0.26), (0.95, 0.32), (0.95, 0.42), (0.86, 0.5), (0.8, 0.56), (0.8, 2.42), (0.84, 2.5), (0.92, 2.6), (0.975, 2.64),
                  (0.975, 2.84), (0.94, 2.88)], 0.07, "bonestone", stone, 2.0, top=True)
    else:
        prism(m, [(1.0, 0), (0.95, 0.42), (0.8, 0.5), (0.8, 2.5), (0.97, 2.62), (0.97, 2.88)], 0.001, "bonestone", stone, 2.0, top=True)
    for s in (-1, 1):
        z = 0.81 * s
        if near:  # its frame
            for x0, x1, y0, y1 in ((-0.63, -0.55, 0.67, 2.33), (0.55, 0.63, 0.67, 2.33), (-0.55, 0.55, 0.67, 0.75), (-0.55, 0.55, 2.25, 2.33)):
                box(m, ((x0 + x1) / 2, (y0 + y1) / 2, z + 0.005 * s), (x1 - x0, y1 - y0, 0.09), "bonestone", stone, sides="xXyY" + ("z" if s < 0 else "Z"), uv=2.0)
        q = [(-0.55, 0.75, z), (0.55, 0.75, z), (0.55, 2.25, z), (-0.55, 2.25, z)]
        # The map's runes.png is six runes, three across and two down: each plate shows one column of two.
        m.face(q, "runes", (1, 1, 1), out=(0, 0, s), uvw=[(1 / 3, 0), (0, 0), (0, 1), (1 / 3, 1)] if s < 0 else
               [(1 / 3, 0), (2 / 3, 0), (2 / 3, 1), (1 / 3, 1)])
    # The warden: crouched, haunches folded, leaning out over its hands.
    t = 2.88
    f = Figure(0.05, floor=t - 0.02)
    f.ball((0, t + 0.42, 0.24), (0.27, 0.24, 0.25)).limb([(0, t + 0.5, 0.2), (0, t + 0.85, 0.12), (0, t + 1.15, 0.0)], [0.25, 0.27, 0.27], soft=0.1)
    f.ball((0.13, t + 1.08, -0.18), (0.17, 0.14, 0.12)).ball((0.3, t + 1.18, 0.0), (0.15, 0.14, 0.15)).ball((0, t + 0.78, -0.12), (0.2, 0.2, 0.14))
    f.limb([(0.2, t + 0.36, 0.26), (0.42, t + 0.52, -0.22)], [0.21, 0.14]).limb([(0.42, t + 0.5, -0.22), (0.4, t + 0.12, -0.2)], [0.12, 0.085])
    f.ball((0.4, t + 0.3, -0.14), (0.1, 0.14, 0.11)).limb([(0.4, t + 0.08, -0.22), (0.38, t + 0.07, -0.62)], [0.09, 0.075], soft=0.03)
    f.limb([(0.33, t + 1.14, -0.04), (0.4, t + 0.72, -0.24), (0.21, t + 0.2, -0.6)], [0.12, 0.085, 0.07]).ball((0.33, t + 0.5, -0.42), (0.085, 0.14, 0.085))
    f.ball((0.19, t + 0.08, -0.68), (0.09, 0.065, 0.11), soft=0.03)
    for k in (-1, 0, 1):
        f.limb([(0.38 + 0.05 * k, t + 0.05, -0.66), (0.38 + 0.09 * k, t + 0.045, -0.86)], [0.045, 0.038], soft=0.015)
        f.limb([(0.18 + 0.045 * k, t + 0.06, -0.72), (0.17 + 0.075 * k, t + 0.04, -0.9)], [0.036, 0.03], soft=0.012)
    f.limb([(0, t + 1.2, -0.05), (0, t + 1.44, -0.22)], [0.17, 0.14]).ball((0, t + 1.54, -0.26), (0.165, 0.165, 0.19))
    f.limb([(0, t + 1.51, -0.4), (0, t + 1.45, -0.62)], [0.1, 0.07], soft=0.05).limb([(0, t + 1.41, -0.34), (0, t + 1.37, -0.56)], [0.075, 0.05], soft=0.02)
    f.limb([(0.02, t + 1.6, -0.47), (0.15, t + 1.655, -0.37)], [0.035, 0.042], soft=0.02).ball((0.035, t + 1.49, -0.68), 0.035, soft=0.02)
    f.ball((0.08, t + 1.555, -0.47), (0.05, 0.03, 0.055), soft=0.012, scoop=True)
    skin(m, f, (-0.65, t - 0.1, -1.0), (0.65, t + 1.8, 0.6), 0.035, 1150 if near else 130, "carved", stone, 0.8, 0.22,
         lambda p: (4.0 if near else 14.0) if p[1] > t + 1.3 else 1.0)()
    if not near:  # so few triangles lose its head: one laid over it
        blob(m, (0, t + 1.54, -0.3), (0.18, 0.18, 0.3), "carved", stone, 5, 3, uv=0.8)
    for s in (-1, 1):
        blob(m, (0.08 * s, t + 1.552, -0.44), (0.042, 0.023, 0.025) if near else (0.05, 0.035, 0.05), "glowing", flat((1.0, 0.62, 0.15)), 5 if near else 4, 2)
        horn = [(0.1 * s, t + 1.66, -0.2), (0.2 * s, t + 1.82, -0.08), (0.27 * s, t + 1.92, 0.14), (0.27 * s, t + 1.94, 0.38), (0.21 * s, t + 1.88, 0.58)]
        tube(m, horn if near else horn[::2], [0.075, 0.066, 0.052, 0.032, 0.0] if near else [0.07, 0.05, 0.0], "carved", stone, 6 if near else 3, uv=(1, 0.5))
        if near:
            for x, y, z, d in [(0.38 + 0.09 * k, t + 0.05, -0.87, 0.26) for k in (-1, 0, 1)] + [(0.17 + 0.075 * k, t + 0.045, -0.9, 0.2) for k in (-1, 0, 1)]:
                tube(m, [(x * s, y, z), (x * s, y - 0.03, z - 0.105), (x * s, y - d, z - 0.1)], [0.038, 0.032, 0.0], "carved", stone, 4, uv=(1, 0.4))
            tube(m, [(0.13 * s, t + 1.6, -0.18), (0.25 * s, t + 1.66, -0.1), (0.31 * s, t + 1.62, 0.02)], [0.05, 0.035, 0.0], "carved", stone, 4, squash=0.45, uv=(1, 0.4))
        # Wings folded up over its shoulders: the wrists standing above its head, the cloak of them down its back,
        # ribbed by the long fingers, scalloped between their tips.
        sh, wrist = (0.28 * s, t + 1.22, 0.16), (0.56 * s, t + 2.02, 0.42)
        tips = [(0.78 * s, t + 0.2, 0.34), (0.68 * s, t + 0.1, 0.56), (0.42 * s, t + 0.12, 0.68), (0.14 * s, t + 0.62, 0.52)]
        if not near:
            for o in (1, -1):
                q = [add(p, (0.02 * s * o, 0, 0.01 * o)) for p in (sh, wrist, tips[0], tips[2])]
                m.face(q, "carved", stone, out=(s * o, 0, -0.2 * o), uvw=laid(q, (s, 0, 0), 0.8))
            continue
        arc = lambda q, k, s=s, wrist=wrist: add(lerp(wrist, q, k), (0.07 * s * math.sin(math.pi * k), 0.02, 0.07 * math.sin(math.pi * k)))  # noqa: E731
        for a, b in zip(tips, tips[1:]):
            def web(i, j, a=a, b=b):
                k, u = j / 4, i / 2
                p = lerp(arc(a, k), arc(b, k), u)
                if i == 1:  # slack between the fingers, its hem drawn up
                    p = add(lerp(p, wrist, 0.14 * k * k), mul(norm((0.6 * s, 0, 0.8)), -0.045 * math.sin(math.pi * min(1.0, k * 0.9))))
                return p

            for o, off in ((1, 0.0), (-1, -0.045)):
                sheet(m, lambda i, j, web=web, off=off: add(web(i, j), mul(norm((0.6 * s, 0, 0.8)), off if 0 < j else 0)), 2, 4, "carved",
                      (lambda p, n: times(stone(p, n), 0.95)) if o > 0 else (lambda p, n: times(stone(p, n), 0.6)),
                      lambda p, o=o: (0.6 * s * o, 0, 0.8 * o), lambda i, j: (i * 0.3, j * 0.5))
            for i in (0, 1):  # the hem's thickness
                p, q = web(i, 4), web(i + 1, 4)
                d = mul(norm((0.6 * s, 0, 0.8)), -0.045)
                m.face([p, q, add(q, d), add(p, d)], "carved", grey(0.55), out=(0, -1, 0), uvw=[(0, 0), (0.2, 0), (0.2, 0.05), (0, 0.05)])
        for q in tips:
            tube(m, [arc(q, k) for k in (0, 0.33, 0.66)] + [add(q, (0, -0.05, 0))], [0.05, 0.04, 0.032, 0.0], "carved", stone, 5, uv=(1, 0.5))
        el = (0.62 * s, t + 1.45, 0.5)
        tube(m, [sh, el, wrist], [0.1, 0.075, 0.06], "carved", stone, 6, uv=(1, 0.5))
        tube(m, [add(wrist, (0, -0.05, 0)), add(wrist, (0.0, 0.07, -0.05)), add(wrist, (-0.03 * s, 0.09, -0.17))], [0.055, 0.045, 0.0], "carved", stone, 5, uv=(1, 0.5))
    # Its tail, round the capstone's corner and over the side.
    tail = [(0, t + 0.2, 0.42), (0.36, t + 0.07, 0.72), (0.72, t + 0.06, 0.74), (0.97, t + 0.03, 0.5), (1.04, t - 0.2, 0.22), (1.05, t - 0.52, 0.02), (1.04, t - 0.72, -0.12)]
    tube(m, tail if near else tail[::3], [0.12, 0.1, 0.08, 0.066, 0.052, 0.04, 0.03] if near else [0.12, 0.08, 0.0], "carved", stone, 6 if near else 3, uv=(1, 0.5))
    if near:
        tube(m, [tail[-1], (1.04, t - 0.8, -0.17), (1.035, t - 1.0, -0.3)], [0.03, 0.085, 0.0], "carved", stone, 4, squash=0.4, up=(1, 0, 0), uv=(1, 0.4))
        halo(m, (0, 1.5, -0.95), 2.4)
    return m


# MARK: Materials

def materials():
    m = {"hide": {"texture": "hide.png", "roughness": 0.85}, "horn": {"texture": "horn.png", "roughness": 0.6},
         "jelly": {"texture": "jelly.png", "roughness": 0.35}, "vigilith/carved": {"texture": "concrete.png", "color": "#fff6e2", "roughness": 0.95}}
    tinted = {"cinderhulk": "#6a4438", "sootling": "#5c524c", "sootling-perch": "#5c524c"}
    for name, colour in tinted.items():
        m[f"{name}/skin"] = {"color": colour, "texture": "hide.png"}
    for name, glow in (("cinderhulk", 2.0), ("sootling", 2.2), ("sootling-perch", 2.2), ("gloamjelly", 1.8),
                       ("skrawk", 2.0), ("skrawk-flock", 2.0), ("clatterling", 2.2), ("ashgaunt", 2.8),
                       ("vigilith", 2.2)):
        m[f"{name}/glowing"] = {"color": "#ffffff", "glow": glow}
    for name, colour, glow in (("sootling", "#ff9a30", 1.2), ("sootling-perch", "#ff9a30", 1.2),
                               ("gloamjelly", "#40ffc0", 1.0), ("ashgaunt", "#ffc860", 1.6),
                               ("vigilith", "#ff8a30", 1.2)):
        m[f"{name}/halo-glow"] = {"color": colour, "glow": glow}
    return m


CREATURES = {
    "cinderhulk": (cinderhulk, ("near", "mid", "far")),
    "sootling": (sootling, ("near", "mid", "far")),
    "sootling-perch": (sootling_perch, ("near", "far")),
    "gloamjelly": (gloamjelly, ("near", "far")),
    "skrawk": (skrawk, ("near", "far")),
    "skrawk-flock": (skrawk_flock, ("near", "far")),
    "clatterling": (clatterling, ("near", "far")),
    "ashgaunt": (ashgaunt, ("near", "far")),
    "vigilith": (vigilith, ("near", "far")),
}

PREFIXES = tuple(n + "/" for n in CREATURES)


def build(folder=MAP):
    """Writes the creatures' models and the armour's; returns their materials (`<creature>/<material>`)."""
    models = os.path.join(folder, "models")
    os.makedirs(models, exist_ok=True)
    for name, (make, levels) in CREATURES.items():
        counts = []
        for level in levels:
            model = make(level)
            suffix = "" if level == "near" else "." + level
            model.write(os.path.join(models, name + suffix + ".obj"))
            counts.append(f"{level} {model.triangles()}")
        print(f"{name:16s} " + ", ".join(counts))
    import armour
    return dict(materials(), **armour.build(folder))


def main(folder=MAP):
    build(folder)
    # The textures this script once drew (the vigilith's own), gone now it wears the map's.
    for old in ("vigilith-stone.png", "vigilith-runes.png"):
        path = os.path.join(folder, "textures", old)
        if os.path.exists(path):
            os.remove(path)
    # materials.json: this script's keys (`<creature>/<material>`) replaced, everything else kept as it is.
    path = os.path.join(folder, "materials.json")
    book = {"materials": {}}
    if os.path.exists(path):
        with open(path) as f:
            book = json.load(f)
    mats = {k: v for k, v in book.get("materials", {}).items() if not k.startswith(PREFIXES)}  # and its own hide and horn, below
    mats.update(materials())
    book["materials"] = mats
    with open(path, "w") as f:
        json.dump(book, f, indent=2)
        f.write("\n")
    print("materials.json: %d creature materials" % len(materials()))
    # The riders' trooper armour (tools/armour.py): its pieces, the bodysuit's pictures and its materials.
    import armour
    armour.main(folder)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else MAP)
