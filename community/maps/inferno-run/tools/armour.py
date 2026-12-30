#!/usr/bin/env python3
"""Inferno Run's trooper armour: a battered sci-fi kit of our own for the riders, worn over Bikar's rider as skin
attachments (AGENTS.md, "Armour: models worn on the rider"), in seven colourways: one for you, one for each of the cast.

    python3 tools/armour.py            (in the map's folder, or from anywhere; tools/creatures.py runs it too)

writes the pieces into models/ (each with a .far.obj and a .distant.obj), the bodysuit's jersey pictures into textures/, and the pieces'
own materials into materials.json (only keys named `trooper-…/…`). It writes the map's skins too (skins/: `COLOURWAYS`,
and no others). `--skins` writes only those. Plain Python 3, nothing to install.

The pieces sit on Bikar's rider, base:rider (Base/models/riders/rider.obj), in the frames the attachments use:
the helmet, torso, shoulders and forearms in the rider's own frame (metres, forward -z, up +y, the origin on the road
between the wheels); the shins in each shin's own frame (origin at the knee, +y down the shin to the ankle, +z to the
calf). Their colours are the skin's: `kit` its colour (the plates), `paint` its helmet colour (the helmet's shell),
`accent` its accent (worn-steel trim, edges and rivets), `skin` its skin colour (the dark bodysuit's sleeves; the
trooper's face is under the helmet). The helmet's visor slit and the power cell's lamps glow amber. The rider's own
helmet stays under the trooper's, so the shell encloses it. Armour takes no textures: the look is in the vertex
colours (darker under and in the folds) and the bodysuit's jersey pictures.

The pieces (an armoured trooper of our own, nobody's marine):
- trooper-helmet: a full shell, one piece from crown to jaw, a single glowing visor slit sunk in a dark band under a
  heavy brow, a low steel crest from brow to nape, raised cheek guards, round ear pods and a stub antenna on the left;
- trooper-torso: a back carapace of three overlapping plates (the back is what the riders behind see), a spine ridge,
  a power cell between the shoulder blades with amber lamps and a pair of flasks, a striped tail plate, a steel
  collar, side straps and a chest plate;
- trooper-shoulder-left/-right: a domed pauldron with a rolled steel rim and rivets over two lames and a sleeve;
- trooper-forearm-left/-right: forearm guards over a sleeve, an elbow cop, a steel cuff and a gauntlet of overlapping
  lames back over the hand on the hood;
- trooper-shin-left/-right: ridged shin guards with knee cops and calf straps, moving with the pedalling legs.
"""

import json
import math
import os
import sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
MAP = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)

from creatures import (Model, add, apply, centroid, cross, dot, flat, grey, length, lerp, lit,  # noqa: E402
                       mul, norm, normal, rot_x, rot_z, sub, tube, write_png)

# MARK: The rider (base:rider), measured

HEAD = (0.0, 1.505, -0.425)      # the head's centre; the head is tipped 0.22 rad chin-down
HEAD_TIP = -math.degrees(0.22)  # rot_x angle that tips a model's front (-z) chin-down
ELBOW = (0.243, 1.064, -0.305)
WRIST = (0.227, 0.953, -0.55)
UPPER = ((0.185, 1.405, -0.25), (0.234, 1.105, -0.297))   # the upper arm's line, shoulder to elbow
HAND = (0.225, 0.918, -0.603)
HAND_TIP, HAND_ROLL = -34, -42   # how far the back of the hand slopes down towards the fingers, and faces outwards

# The rider's back (the top of the torso, leaning forward): the spine's height at each z, and how far it falls at the
# torso's sides (x 0.16), from base:rider's jersey.
SPINE = [(-0.34, 1.442), (-0.30, 1.469), (-0.25, 1.477), (-0.20, 1.466), (-0.15, 1.444), (-0.10, 1.428),
         (-0.05, 1.416), (0.0, 1.388), (0.05, 1.37), (0.10, 1.333), (0.15, 1.312), (0.20, 1.274)]
CHEST = [(-0.34, 1.305), (-0.30, 1.26), (-0.25, 1.237), (-0.20, 1.22), (-0.15, 1.204), (-0.10, 1.188)]
# The shin's front (-z) and half-width at each distance down from the knee, from base:rider's shin.
SHIN = [(0.0, -0.065, 0.055), (0.05, -0.063, 0.055), (0.10, -0.050, 0.055), (0.15, -0.045, 0.057),
        (0.20, -0.042, 0.052), (0.25, -0.036, 0.042), (0.30, -0.034, 0.038), (0.35, -0.031, 0.033),
        (0.40, -0.030, 0.032)]


def interp(table, x):
    """Linear interpolation in a table of (x, y…) rows, held at its ends."""
    if x <= table[0][0]:
        return table[0][1:]
    for a, b in zip(table, table[1:]):
        if a[0] <= x <= b[0]:
            t = (x - a[0]) / (b[0] - a[0])
            return tuple(a[i] + (b[i] - a[i]) * t for i in range(1, len(a)))
    return table[-1][1:]


def back_y(x, z):
    """The top of the rider's back at (x, z): the spine's height, falling towards the sides."""
    (h,) = interp(SPINE, z)
    return h - 0.055 * (x / 0.16) ** 2


# MARK: Colours and tools

PLATE = lit(grey(0.96), 0.6)       # times the skin's colour (`kit`) or helmet colour (`paint`)
EDGE = lit(grey(0.95), 0.6)        # steel: the skin's accent
DARK = lit("#2c2c32", 0.5)
AMBER = (1.0, 0.62, 0.12)
SUIT = lit(grey(0.95), 0.6)        # times the skin's `skin` (the bodysuit)


def crease(m, most=38.0):
    """Shades a model's faces round where they meet at less than `most` degrees, and leaves every sharper edge hard."""
    keep = math.cos(math.radians(most))
    for part in m.parts:
        at = {}
        rows = []
        for f in part["faces"]:
            n = normal(f[1])
            k = [tuple(round(x, 4) for x in p) for p in f[1]]
            rows.append((f, n, norm(n), k))
            for q in k:
                at.setdefault(q, []).append((n, norm(n)))
        done = []
        for (mat, pts, cols, uvs, _), n, u, keys in rows:
            ns = []
            for q in keys:
                s = (0.0, 0.0, 0.0)
                for a, b in at[q]:
                    if dot(b, u) > keep:
                        s = add(s, a)
                ns.append(norm(s) if length(s) > 1e-12 else u)
            done.append((mat, pts, cols, uvs, ns))
        part["faces"] = done


def grid(m, at, us, vs, material, colour, out, skip=None):
    """A sheet of four-cornered faces: `at(u, v)` at every pair of `us` and `vs`. `material` and `colour`: one, or a
    function of the cell (its middle u and v). `out`: the way it faces at a place."""
    for u0, u1 in zip(us, us[1:]):
        for v0, v1 in zip(vs, vs[1:]):
            um, vm = (u0 + u1) / 2, (v0 + v1) / 2
            if skip and skip(um, vm):
                continue
            q = [at(u0, v0), at(u1, v0), at(u1, v1), at(u0, v1)]
            mat = material(um, vm) if callable(material) else material
            m.face(q, mat, EDGE if mat == "accent" else DARK if mat == "dark" else colour, out=out(centroid(q)))


def lip(m, line, inward, thick, out, material="accent"):
    """A plate's edge: its thickness along `line`, going in by `thick` the way `inward(p)` says."""
    for a, b in zip(line, line[1:]):
        q = [a, b, add(b, mul(norm(inward(b)), thick)), add(a, mul(norm(inward(a)), thick))]
        m.face(q, material, flat(grey(0.62)) if material == "accent" else DARK, out=out(centroid(q)))


def slab(m, ring, n, height, inset, material, colour=None, edge=None):
    """A raised plate on a surface: its outline `ring`, its top `height` up along `n` and drawn in by `inset` (a
    share), its sides sloped."""
    n = norm(n)
    c = centroid(ring)
    top = [add(lerp(p, c, inset), mul(n, height)) for p in ring]
    m.face(top, material, colour or PLATE, out=n)
    for i in range(len(ring)):
        k = (i + 1) % len(ring)
        q = [ring[i], ring[k], top[k], top[i]]
        m.face(q, edge or material, EDGE if edge == "accent" else colour or PLATE, out=add(sub(centroid(q), c), mul(n, 0.2 * length(sub(ring[i], c)))))
    return top


def rivet(m, at, n, size=0.007, sides=4):
    """A rivet head: a low pyramid, its foot in the plate."""
    n = norm(n)
    e = norm(cross(n, (0, 1, 0) if abs(n[1]) < 0.9 else (1, 0, 0)))
    f = cross(n, e)
    ring = [add(at, add(mul(n, -0.001), add(mul(e, size * math.cos(a)), mul(f, size * math.sin(a))))) for a in (2 * math.pi * k / sides for k in range(sides))]
    for i in range(sides):
        m.face([ring[i], ring[(i + 1) % sides], add(at, mul(n, size * 0.6))], "accent", grey(1.0), out=add(n, sub(lerp(ring[i], ring[(i + 1) % sides], 0.5), at)))


# MARK: The helmet

def to_head(q):
    """A point in the head's own frame (centre at the origin, front -z, up +y, untipped) in the rider's frame."""
    return add(HEAD, apply(rot_x(HEAD_TIP), q))


SHELL = ((0.0, 0.02, 0.006), (0.15, 0.16, 0.182))   # the shell's centre and radii in the head's frame
VISOR = 62      # degrees round from the front the visor's band reaches


def turned_to_head(d):
    return apply(rot_x(HEAD_TIP), d)


def shell_at(lat, lon, out=0.0):
    """A point on the helmet's shell: latitude up from its middle, longitude from the front (0) round by the left."""
    (cx, cy, cz), (rx, ry, rz) = SHELL
    la, lo = math.radians(lat), math.radians(lon)
    d = (-math.sin(lo) * math.cos(la), math.sin(la), -math.cos(lo) * math.cos(la))
    t = max(0.0, min(1.0, (-12 - lat) / 46)) * max(0.0, math.cos(lo)) ** 2  # the jaw, out to a square chin
    return to_head((cx + (rx + out) * d[0], cy + (ry + out) * d[1] - 0.012 * t, cz + (rz + out) * d[2] - 0.05 * t))


def rim(lon):
    """The shell's lowest latitude at a longitude: under the chin at the front, high at the nape (clear of the back)."""
    return -58 + 40 * ((1 - math.cos(math.radians(lon))) / 2) ** 1.1


def helmet(level):
    m = Model("trooper-helmet" + ("" if level == "near" else "." + level),
              "the trooper's helmet: one shell from crown to jaw, a glowing visor slit sunk under its brow, a steel "
              "crest, cheek guards, ear pods and a stub antenna; it encloses the rider's own helmet", "tools/armour.py")
    middle = to_head(SHELL[0])
    out = lambda p: sub(p, middle)  # noqa: E731
    if level != "near":
        n, rows = (10, [0.0, 0.5, 1.0, 24, 58, 90]) if level == "far" else (6, [0.0, 1.0, 40, 90])
        at = lambda u, v: shell_at(rim(u) + (-6 - rim(u)) * v if v <= 1 else v, u, 0.012 if v < 30 else 0.004)  # noqa: E731
        grid(m, at, [360 * (k + 0.5) / n - 180 for k in range(n + 1)], rows, "paint", PLATE, out)
        w = (-54, -18, 18, 54) if level == "far" else (-30, 30)  # on the shell's own corners
        for a, b in zip(w, w[1:]):
            q = [shell_at(-4, a, 0.019), shell_at(-4, b, 0.019), shell_at(8, b, 0.021), shell_at(8, a, 0.021)]
            m.face(q, "glowing", AMBER, out=out(centroid(q)))
        if level == "far":
            for s in (-1, 1):
                q = [shell_at(-38, 62 * s, 0.024), shell_at(-34, 112 * s, 0.024), shell_at(2, 116 * s, 0.024), shell_at(2, 66 * s, 0.024)]
                m.face(q, "kit", PLATE, out=out(centroid(q)))
            for a, b in ((16, 60), (60, 120), (120, 164)):
                p, q = (shell_at(x if x <= 90 else 180 - x, 0 if x <= 90 else 180, 0.0) for x in (a, b))
                u, v = (shell_at(x if x <= 90 else 180 - x, 0 if x <= 90 else 180, 0.03) for x in (a, b))
                for s in (-1, 1):
                    w = (0.012 * s, 0, 0)
                    m.face([add(p, w), add(q, w), v, u], "accent", EDGE, out=(s, 0, 0))
        return m
    # Rows from the rim up: the jaw, the visor's sill, its sunk band, the brow standing out over it, the crown.
    rows = [("rim", 0.0, 0.008), ("rim", 0.42, 0.014), ("rim", 0.8, 0.017), (-13, None, 0.018), (-10, None, 0.004), (7, None, 0.004),
            (11, None, 0.022), (22, None, 0.012), (45, None, 0.002), (68, None, 0.0), (90, None, 0.0)]
    half = [0, 21, 42, VISOR, VISOR + 5, 92, 118, 146, 180]
    lons = [-x for x in reversed(half[1:])] + half

    def at(lon, j):
        la, k, o = rows[int(j)]
        if la == "rim":
            la = rim(lon) + (-13 - rim(lon)) * k
        if abs(lon) > VISOR and 3 <= j <= 7:  # past the visor's ends the shell runs smooth
            o = 0.013
        if abs(lon) > 100:
            o *= 0.5
        return shell_at(la, lon, o)

    front = lambda u: abs(u) < VISOR  # noqa: E731
    grid(m, at, lons, list(range(len(rows))), lambda u, v: "dark" if front(u) and 3 < v < 6 or VISOR < abs(u) < VISOR + 5 and 4 < v < 5 else "paint", PLATE, out)
    lip(m, [at(u, 0) for u in lons], lambda p: sub(to_head((0, -0.05, 0.02)), p), 0.03, lambda p: turned_to_head((0, -1, 0)), "dark")
    # The slit, glowing, a shallow ridge along the middle of the band.
    def band(lon, v, o):  # on the band's own flat faces, `v` of the way up it
        i = max(k for k, x in enumerate(lons[:-1]) if x <= lon)
        t = (lon - lons[i]) / (lons[i + 1] - lons[i])
        p = lerp(lerp(at(lons[i], 4), at(lons[i + 1], 4), t), lerp(at(lons[i], 5), at(lons[i + 1], 5), t), v)
        return add(p, mul(norm(out(p)), o))

    marks = (-55, -42, -21, 0, 21, 42, 55)
    for a, b in zip(marks, marks[1:]):
        for v0, v1, o0, o1 in ((0.22, 0.5, 0.0008, 0.006), (0.5, 0.78, 0.006, 0.0008)):
            q = [band(a, v0, o0), band(b, v0, o0), band(b, v1, o1), band(a, v1, o1)]
            m.face(q, "glowing", AMBER, out=out(centroid(q)))
    for s in (-1, 1):
        # Cheek guards: bevelled plates from the visor's ends back under the ears.
        ring = [shell_at(-40, 38 * s, 0.013), shell_at(-42, 74 * s, 0.013), shell_at(-34, 112 * s, 0.01), shell_at(-14, 112 * s, 0.01), shell_at(-15, 60 * s, 0.014), shell_at(-22, 40 * s, 0.014)]
        slab(m, ring, out(centroid(ring)), 0.016, 0.14, "kit", edge="accent")
        # Ear pods: a stepped round housing.
        c = shell_at(2, 94 * s, 0.0)
        n = turned_to_head((s, 0, 0))
        e, f = turned_to_head((0, 1, 0)), turned_to_head((0, 0, 1))
        rings = [[add(add(c, mul(n, h)), add(mul(e, r * math.cos(a)), mul(f, r * math.sin(a)))) for a in (2 * math.pi * k / 8 for k in range(8))]
                 for r, h in ((0.046, 0.0), (0.043, 0.027), (0.027, 0.03), (0.024, 0.022))]
        for j, (a, b) in enumerate(zip(rings, rings[1:])):
            for k in range(8):
                q = [a[k], a[(k + 1) % 8], b[(k + 1) % 8], b[k]]
                o = sub(centroid(q), c)
                m.face(q, "kit" if j == 0 else "accent", PLATE if j == 0 else EDGE, out=o if j == 0 else n if j == 1 else sub(n, mul(norm(o), 0.4)))
        m.face(rings[-1], "dark", DARK, out=n)
        for la in (-34, -42, -50):  # vents in the jaw
            q = [shell_at(la - 2, 8 * s, 0.017), shell_at(la - 2, 24 * s, 0.017), shell_at(la + 2, 24 * s, 0.017), shell_at(la + 2, 8 * s, 0.017)]
            m.face(q, "dark", grey(0.06), out=out(centroid(q)))
    # The crest: a low steel ridge from the brow over the crown to the nape.
    path = [14, 32, 52, 72, 92, 112, 132, 152, 168]
    pt = lambda x, o: shell_at(x if x <= 90 else 180 - x, 0 if x <= 90 else 180, o)  # noqa: E731
    high = [0.012, 0.028, 0.032, 0.032, 0.032, 0.032, 0.03, 0.024, 0.004]
    for i in range(len(path) - 1):
        a, b, c, d = pt(path[i], -0.002), pt(path[i + 1], -0.002), pt(path[i + 1], high[i + 1]), pt(path[i], high[i])
        for s in (-1, 1):
            m.face([add(a, (0.017 * s, 0, 0)), add(b, (0.017 * s, 0, 0)), add(c, (0.008 * s, 0, 0)), add(d, (0.008 * s, 0, 0))], "accent", EDGE, out=(s, 0, 0))
        m.face([add(d, (-0.008, 0, 0)), add(d, (0.008, 0, 0)), add(c, (0.008, 0, 0)), add(c, (-0.008, 0, 0))], "accent", grey(1.0), out=out(d))
    # A stub antenna on the left, out of its ear pod.
    base = shell_at(8, 97, 0.018)
    tube(m, [base, add(base, turned_to_head((-0.004, 0.045, 0.008))), add(base, turned_to_head((-0.004, 0.05, 0.009))), add(base, turned_to_head((-0.01, 0.15, 0.03)))],
         [0.012, 0.011, 0.005, 0.003], "dark", DARK, sides=5, caps=(False, True))
    return m


# MARK: The torso

def back_at(z0, z1, l0, l1, half=0.175):
    """One plate of the back carapace: across (u, -1 to 1) and along it (v, 0 at its front to 1), standing `l0` to `l1`
    off the back (each plate's tail lies over the next one's front), its sides wrapped down, its corners cut back."""
    def at(u, v):
        x = half * u
        side = max(0.0, abs(u) - 0.72) / 0.28
        zm = (z0 + z1) / 2
        z = zm + (z0 + (z1 - z0) * v - zm) * (1 - 0.16 * side * side)
        return (x, back_y(min(abs(x), 0.15), z) + l0 + (l1 - l0) * v - 0.055 * side * side - 0.012 * side, z)

    return at


PLATES = [(-0.335, -0.135, 0.046, 0.046), (-0.16, 0.035, 0.036, 0.05), (0.01, 0.212, 0.038, 0.044)]


def torso(level):
    m = Model("trooper-torso" + ("" if level == "near" else "." + level),
              "the trooper's vest: a back carapace of three overlapping plates with a spine ridge, a power cell with "
              "amber lamps, a striped tail plate, a steel collar, side straps and a chest plate", "tools/armour.py")
    up = lambda p: (p[0] * 2.5, 1, 0)  # noqa: E731
    down = lambda p: (-p[0] * 2, -1, 0)  # noqa: E731
    if level != "near":
        far = level == "far"
        us = [-1, -0.75, 0, 0.75, 1]
        for z0, z1, l0, l1 in (PLATES if far else [(-0.335, -0.11, 0.06, 0.066), (-0.11, 0.212, 0.066, 0.05)]):
            at = back_at(z0, z1, l0, l1, 0.175 if far else 0.19)  # (up the road, clear of the rider under it)
            grid(m, at, us, [0, 1], "kit", PLATE, up)
            if far:
                lip(m, [at(u, 1) for u in us], down, 0.02, lambda p: (0, 0, 1))
        c = (0, back_y(0, -0.215) + 0.07, -0.215)
        slab(m, [add(c, (x, -0.1, z)) for x, z in ((-0.075, -0.075), (0.075, -0.075), (0.075, 0.075), (-0.075, 0.075))], (0, 1, 0), 0.15, 0.2, "dark", DARK)
        if far:
            m.face([add(c, (x, y, z)) for x, y, z in ((-0.05, 0.012, 0.074), (0.05, 0.012, 0.074), (0.05, 0.036, 0.07), (-0.05, 0.036, 0.07))], "glowing", AMBER, out=(0, 0.2, 1))
            ch = lambda u, v: (0.11 * u, interp(CHEST, -0.335 + 0.13 * v)[0] - 0.024 + 0.03 * u * u, -0.335 + 0.13 * v)  # noqa: E731
            grid(m, ch, [-1, 0, 1], [0, 1], "kit", PLATE, lambda p: (0, -1, -0.3))
        return m
    us = [-1, -0.85, -0.5, 0, 0.5, 0.85, 1]
    for i, (z0, z1, l0, l1) in enumerate(PLATES):
        at = back_at(z0, z1, l0, l1)
        grid(m, at, us, [0, 0.5, 0.92, 1], lambda u, v: "accent" if v > 0.92 else "kit", PLATE, up)  # a steel band along its tail
        for v, s in ((0, -1), (1, 1)):
            lip(m, [at(u, v) for u in us], down, 0.016, lambda p, s=s: (0, -0.2, s))
        for u in (-1, 1):
            lip(m, [at(u, v) for v in (0, 0.5, 1)], down, 0.014, lambda p, u=u: (u, 0, 0))
        # The spine's ridge, and rivets by the plate's front corners.
        r = [at(-0.09, 0.14), at(0.09, 0.14), at(0.09, 0.88), at(-0.09, 0.88)]
        if i:
            slab(m, r, (0, 1, 0), 0.014, 0.3, "kit")
        for u in (-0.85, 0.85):  # on the sheet's own corners, so none stands off it
            for v in (0.5, 0.92):
                p = at(u, v)
                rivet(m, p, up(p))
    # Chevrons along the tail plate's edge, what the riders behind see first.
    at = back_at(*PLATES[2])
    for k in range(6):
        a, b = -0.6 + 0.2 * k, -0.48 + 0.2 * k
        q = [add(at(u + d, 1), (0, y, 0.002)) for u, d, y in ((a, 0, -0.015), (b, 0, -0.015), (b, 0.08, -0.001), (a, 0.08, -0.001))]
        m.face(q, "dark", grey(0.05), out=(0, 0, 1))
    # The power cell between the shoulder blades: a bevelled case, fins on its top, lamps at its back, a flask each side.
    tip = rot_x(8)
    cz = -0.225
    c = (0, back_y(0, cz) + 0.045, cz)
    P = lambda x, y, z: add(c, apply(tip, (x, y, z)))  # noqa: E731
    oct_ = lambda hx, hz, k, y: [P(x, y, z) for x, z in ((-hx + k, -hz), (hx - k, -hz), (hx, -hz + k), (hx, hz - k), (hx - k, hz), (-hx + k, hz), (-hx, hz - k), (-hx, -hz + k))]  # noqa: E731
    rings = [oct_(0.074, 0.076, 0.016, -0.01), oct_(0.074, 0.076, 0.016, 0.044), oct_(0.062, 0.064, 0.014, 0.058)]
    for a, b in zip(rings, rings[1:]):
        for k in range(8):
            q = [a[k], a[(k + 1) % 8], b[(k + 1) % 8], b[k]]
            m.face(q, "dark", DARK, out=add(sub(centroid(q), P(0, 0.02, 0)), (0, 0.001, 0)))
    m.face(rings[-1], "dark", DARK, out=(0, 1, 0))
    for x in (-0.036, 0.0, 0.036):
        slab(m, [P(x + a, 0.057, b) for a, b in ((-0.012, -0.05), (0.012, -0.05), (0.012, 0.05), (-0.012, 0.05))], apply(tip, (0, 1, 0)), 0.012, 0.25, "kit")
    for x in (-0.03, 0.03):
        m.face([P(x + a, y, 0.0775) for a, y in ((-0.02, 0.014), (0.02, 0.014), (0.02, 0.032), (-0.02, 0.032))], "glowing", AMBER, out=(0, 0, 1))
    for s in (-1, 1):
        line = [P(0.1 * s, 0.02, z) for z in (-0.066, -0.056, 0.046, 0.058)]
        tube(m, line, [0.014, 0.026, 0.026, 0.014], "accent", EDGE, sides=7, caps=(True, True))
        tube(m, [P(0.1 * s, 0.024, 0.056), P(0.1 * s, 0.03, 0.082), P(0.066 * s, 0.03, 0.09), P(0.052 * s, 0.024, 0.07)], [0.007] * 4, "dark", DARK, sides=4)
    # A raised collar round the neck at the carapace's front.
    arc = [(-0.125, -0.315), (-0.09, -0.345), (-0.04, -0.36), (0.04, -0.36), (0.09, -0.345), (0.125, -0.315)]
    pts = [[(x, back_y(x, -0.33) + 0.03 + y, z + dz) for y, dz in ((0.0, 0.0), (0.034, 0.008), (0.036, 0.02), (0.01, 0.026))] for x, z in arc]
    for a, b in zip(pts, pts[1:]):
        for k, o in enumerate(((0, 0.1, -1), (0, 1, 0), (0, 0.1, 1))):
            m.face([a[k], b[k], b[k + 1], a[k + 1]], "accent", EDGE, out=o)
    # The chest plate under the sternum, clear of the knees at the top of the stroke: two pectorals and a keel.
    def chest(u, v):
        z = -0.338 + 0.133 * v
        (yb,) = interp(CHEST, z)
        return (0.115 * u * (1 - 0.18 * v * v), yb - 0.022 + 0.03 * u * u - 0.012 * math.sin(math.pi * min(1, abs(u))) * math.sin(math.pi * v), z)

    cu, cv = [-1, -0.75, -0.4, 0, 0.4, 0.75, 1], [0, 0.35, 0.7, 1]
    grid(m, chest, cu, cv, "kit", PLATE, lambda p: (0, -1, -0.3))
    lip(m, [chest(u, 1) for u in cu], lambda p: (0, 1, 0), 0.016, lambda p: (0, 0, 1))
    lip(m, [chest(u, 0) for u in cu], lambda p: (0, 1, 0), 0.016, lambda p: (0, 0, -1))
    for u in (-1, 1):
        lip(m, [chest(u, v) for v in cv], lambda p: (0, 1, 0), 0.016, lambda p, u=u: (u, 0, 0))
        # The straps that hold back and chest together, round the ribs under the arms.
        a, b = back_at(*PLATES[0])(u, 0.62), chest(u, 0.62)
        line = [add(a, (0, -0.004, 0)), (0.182 * u, lerp(a, b, 0.42)[1], -0.225), add(b, (0, 0.006, 0))]
        for p, q in zip(line, line[1:]):
            m.face([add(p, (0, 0, -0.02)), add(q, (0, 0, -0.02)), add(q, (0, 0, 0.02)), add(p, (0, 0, 0.02))], "dark", DARK, out=(u, 0, 0))
    return m


# MARK: Shoulders

def shoulder(side, level):
    """A pauldron over one shoulder: a domed cap tipped outwards, a rolled steel rim, rivets, two lames below it on the
    outside of the arm. `side`: -1 left, 1 right."""
    s = side
    m = Model("trooper-shoulder-" + ("left" if s < 0 else "right") + ("" if level == "near" else "." + level),
              "a domed pauldron with a rolled rim and rivets over two lames, over the " + ("left" if s < 0 else "right") + " shoulder", "tools/armour.py")
    c = (0.214 * s, 1.392, -0.262)
    rot = rot_z(-32 * s)
    (a0, a1) = [(p[0] * s, p[1], p[2]) for p in UPPER]

    def dome(lo, la, grow=0.0):
        a, b = math.radians(lo), math.radians(la)
        k = 1 + 0.05 * math.cos(b) * max(0.0, math.cos(a) * s)  # fuller on the outside
        return add(c, apply(rot, ((0.108 * k + grow) * math.cos(b) * math.cos(a), (0.08 + grow) * math.sin(b), (0.124 + grow) * math.cos(b) * math.sin(a))))

    out = lambda p: sub(p, c)  # noqa: E731
    n = {"near": 10, "far": 5, "distant": 5}[level]
    round_ = [360 * k / n for k in range(n + 1)]
    if level != "near":
        grid(m, dome, round_, [-14, 35, 90] if level == "far" else [-14, 90], "kit", PLATE, out)
        tube(m, [a0, a1], [0.07, 0.064] if level == "far" else [0.078, 0.074], "skin", SUIT, sides=4)
        return m
    # The sleeve over the upper arm, from under the cap to the elbow: the bodysuit (the skin's `skin`).
    tube(m, [a0, lerp(a0, a1, 0.5), a1], [0.066, 0.068, 0.062], "skin", SUIT, sides=6)
    grid(m, dome, round_, [-6, 18, 45, 90], "kit", PLATE, out)
    # Its rim, rolled out and under.
    prof = [(-6, 0.0), (-9, 0.008), (-17, 0.008), (-20, -0.004)]
    grid(m, lambda u, v: dome(u, prof[int(v)][0], prof[int(v)][1]), round_, [0, 1, 2, 3], "accent", EDGE, out)
    # A keel over the top of the cap, front to back.
    w = apply(rot, (0.014, 0, 0))
    for lo in (90, 270):  # along the middle of the cap's own faces, so it sits on them
        line = [lerp(dome(lo - 18, la), dome(lo + 18, la), 0.5) for la in (18, 45, 90)]
        nn = [norm(sub(x, c)) for x in line]
        for i in (0, 1):
            t0, t1 = add(line[i], mul(nn[i], 0.012 if i else 0.0)), add(line[i + 1], mul(nn[i + 1], 0.012))
            m.face([sub(t0, mul(w, 0.6)), add(t0, mul(w, 0.6)), add(t1, mul(w, 0.6)), sub(t1, mul(w, 0.6))], "accent", EDGE, out=nn[i + 1])
            for e in (-1, 1):
                m.face([add(line[i], mul(w, e)), add(line[i + 1], mul(w, e)), add(t1, mul(w, 0.6 * e)), add(t0, mul(w, 0.6 * e))], "accent", EDGE, out=mul(w, e))
    # Two lames below on the arm's outside, each a curved strip tucked under the one above.
    for y0, r in ((1.292, 0.099), (1.238, 0.093)):
        def lame(u, v, y0=y0, r=r):
            a = math.radians(u)
            k = r * (0.93 + 0.07 * v)
            return (s * (0.2 + k * math.cos(a)), y0 + 0.05 - 0.066 * v - 0.012 * (abs(u) / 78) ** 2, -0.265 + 1.05 * k * math.sin(a))

        us = [-78, -40, 0, 40, 78]
        side_ = lambda p: (p[0] - 0.2 * s, 0.1, p[2] + 0.265)  # noqa: E731
        grid(m, lame, us, [0, 0.8, 1], lambda u, v: "accent" if v > 0.8 else "kit", PLATE, side_)
        lip(m, [lame(u, 1) for u in us], lambda p: mul(side_(p), -1), 0.012, lambda p: (0, -1, 0))
    for lo in (90 + 54 * s, 270 - 54 * s):
        p = dome(lo, 6)
        rivet(m, p, sub(p, c), 0.008)
    return m


# MARK: Forearms

def forearm(side, level):
    """A forearm guard from the elbow to the wrist on its outer side, an elbow cop, a cuff, and a gauntlet of lames
    back over the hand on the hood. `side`: -1 left, 1 right."""
    s = side
    m = Model("trooper-forearm-" + ("left" if s < 0 else "right") + ("" if level == "near" else "." + level),
              "a forearm guard with an elbow cop and cuff, and a gauntlet of overlapping lames back over the " +
              ("left" if s < 0 else "right") + " hand", "tools/armour.py")
    E, W, H = ((p[0] * s, p[1], p[2]) for p in (ELBOW, WRIST, HAND))
    t = norm(sub(W, E))
    outer = norm(sub((s, 0.7, 0.15), mul(t, dot((s, 0.7, 0.15), t))))
    other = norm(cross(t, outer))
    L = length(sub(W, E))

    def roll(p):
        return apply(rot_z(HAND_ROLL * s), p)

    def turned(p):
        return roll(apply(rot_x(HAND_TIP), p))

    if level != "near":
        tube(m, [add(E, mul(t, -0.05)), add(W, mul(t, 0.005))], [0.074, 0.058] if level == "far" else [0.08, 0.066], "kit", PLATE, sides=5 if level == "far" else 4,
             caps=(True, False))
        g = add(H, roll((0, 0.034, 0.012)))
        slab(m, [add(g, turned((x, 0, z))) for x, z in ((-0.042, -0.055), (0.042, -0.055), (0.042, 0.05), (-0.042, 0.05))], turned((0, 1, 0)), 0.02, 0.2,
             "kit") if level == "far" else m.face([add(g, turned((x, 0.015, z))) for x, z in ((-0.04, -0.05), (0.04, -0.05), (0.04, 0.05), (-0.04, 0.05))], "kit", PLATE, out=turned((0, 1, 0)))
        return m

    def round_arm(a, d, r):
        a = math.radians(a)
        return add(add(E, mul(t, d * L)), add(mul(outer, r * math.cos(a)), mul(other, r * math.sin(a))))

    def out(p):
        q = sub(p, E)
        return sub(q, mul(t, dot(q, t)))

    # The sleeve, elbow to wrist, under the guard, round at the elbow where it meets the upper one.
    tube(m, [add(E, mul(t, -0.058)), add(E, mul(t, -0.03)), add(E, mul(t, 0.03)), add(W, mul(t, 0.005))], [0.03, 0.06, 0.064, 0.05], "skin", SUIT, sides=6, caps=(True, False))
    # The guard: a shell round the forearm's outer side, fullest over the muscle, a rib raised down it.
    fat = lambda d: 0.0755 + 0.004 * math.sin(math.pi * min(1, d * 1.6)) - 0.018 * d  # noqa: E731
    arc = [-118, -84, -50, -16, 16, 50, 84, 118]
    grid(m, lambda u, v: round_arm(u, v, fat(v)), arc, [0.1, 0.42, 0.88], "kit", PLATE, out)
    for v, e in ((0.1, -1), (0.88, 1)):
        lip(m, [round_arm(u, v, fat(v)) for u in arc], lambda p: mul(out(p), -1), 0.014, lambda p, e=e: mul(t, e))
    for u in (-118, 118):
        lip(m, [round_arm(u, v, fat(v)) for v in (0.1, 0.42, 0.88)], lambda p: mul(out(p), -1), 0.012, lambda p, u=u: mul(other, u))
    slab(m, [round_arm(u, v, fat(v) - 0.001) for u, v in ((-15, 0.2), (15, 0.2), (15, 0.8), (-15, 0.8))], outer, 0.013, 0.2, "accent", EDGE)
    # The elbow cop: a dish over the elbow, drawn out to a blunt point.
    back = norm((0.5 * s, 0.2, 0.85))
    b = add(E, mul(back, 0.03))
    tube(m, [b, add(b, mul(back, 0.012)), add(b, mul(back, 0.036)), add(b, mul(back, 0.062))], [0.06, 0.058, 0.036, 0.0], "kit", PLATE, sides=6)
    # The steel cuff at the wrist, flared.
    tube(m, [add(W, mul(t, -0.045)), add(W, mul(t, -0.03)), add(W, mul(t, 0.012))], [0.05, 0.063, 0.057], "accent", EDGE, sides=7, caps=(False, True))
    # The gauntlet back: three lames over the hand, each over the one before, and a steel ridge over the knuckles.
    for k, (z, w, y) in enumerate(((0.034, 0.041, 0.043), (0.004, 0.043, 0.041), (-0.027, 0.043, 0.037))):
        ring = [add(H, add(roll((0, y - 0.008, 0.004)), turned((x, 0, z + d)))) for x, d in ((-w, -0.021), (w, -0.021), (w * 0.96, 0.021), (-w * 0.96, 0.021))]
        slab(m, ring, turned((0, 1, 0)), 0.016, 0.18, "kit")
    ring = [add(H, add(roll((0, 0.028, 0.004)), turned((x, 0, -0.057 + d)))) for x, d in ((-0.042, -0.012), (0.042, -0.012), (0.042, 0.012), (-0.042, 0.012))]
    slab(m, ring, turned((0, 1, -0.25)), 0.02, 0.2, "accent", EDGE)
    return m


# MARK: Shins

def shin(side, level):
    """A shin guard down the front of the shin (its own frame: origin at the knee, +y down to the ankle, +z to the
    calf), with a knee cop and straps round the calf. The same shape on both legs (their frames aren't mirrored)."""
    m = Model("trooper-shin-" + ("left" if side < 0 else "right") + ("" if level == "near" else "." + level),
              "a ridged shin guard with a knee cop and calf straps, moving with the " + ("left" if side < 0 else "right") + " shin", "tools/armour.py")

    def guard(u, y, o=0.0):
        front, half = interp(SHIN, y)
        a = math.radians(u)
        keel = 0.010 * max(0.0, math.cos(a)) ** 6
        return ((half + 0.017 + o) * math.sin(a), y, -(-front + 0.017 + o + keel) * math.cos(a))

    out = lambda p: (p[0], 0, p[2] * 0.8)  # noqa: E731
    if level != "near":
        far = level == "far"
        us = [-105, -52, 0, 52, 105] if far else [-95, 0, 95]
        grid(m, guard, us, [0.05, 0.2, 0.36] if far else [0.02, 0.36], "kit", PLATE, out)
        if far:
            slab(m, [(x, y, -0.055) for x, y in ((-0.05, -0.04), (0.05, -0.04), (0.05, 0.045), (-0.05, 0.045))], (0, 0, -1), 0.045, 0.4, "kit")
        return m
    us = [-108, -70, -28, 0, 28, 70, 108]
    ys = [0.045, 0.062, 0.15, 0.25, 0.345, 0.362]
    grid(m, guard, us, ys, lambda u, y: "accent" if y < 0.06 or y > 0.35 else "kit", PLATE, out)
    for y, e in ((ys[0], -1), (ys[-1], 1)):
        lip(m, [guard(u, y) for u in us], lambda p: mul(out(p), -1), 0.011, lambda p, e=e: (0, e, 0))
    for u in (us[0], us[-1]):
        lip(m, [guard(u, y) for y in (0.045, 0.15, 0.25, 0.362)], lambda p: mul(out(p), -1), 0.011, lambda p: (0, 0, 1))
    for y in (0.12, 0.27):  # straps round the calf, from one edge of the guard to the other
        _, half = interp(SHIN, y)
        back = 0.075 if y < 0.2 else 0.052
        line = [guard(108, y, -0.004), (0.75 * half + 0.008, 0, back * 0.72), (0.0, 0, back + 0.006), (-0.75 * half - 0.008, 0, back * 0.72), guard(-108, y, -0.004)]
        for a, b in zip(line, line[1:]):
            q = [(a[0], y - 0.013, a[2]), (b[0], y - 0.013, b[2]), (b[0], y + 0.013, b[2]), (a[0], y + 0.013, a[2])]
            m.face(q, "dark", DARK, out=(a[0] + b[0], 0, a[2] + b[2]))
    # The knee cop: a round dish with a steel rim and a boss.
    prof = [(1.06, -0.052, "accent"), (1.04, -0.066, "accent"), (0.93, -0.074, "kit"), (0.62, -0.098, "kit"), (0.26, -0.108, "accent"), (0.18, -0.115, "accent")]
    p = lambda r, z, q: (0.06 * r * math.sin(q), 0.004 - 0.058 * r * math.cos(q), z)  # noqa: E731
    for (r0, z0, mat), (r1, z1, _) in zip(prof, prof[1:]):
        for k in range(8):
            a, b = 2 * math.pi * k / 8, 2 * math.pi * (k + 1) / 8
            q = [p(r0, z0, a), p(r0, z0, b), p(r1, z1, b), p(r1, z1, a)]
            c = centroid(q)
            m.face(q, mat, EDGE if mat == "accent" else PLATE, out=(c[0], c[1], -0.03))
    boss = [p(0.18, -0.115, 2 * math.pi * k / 8) for k in range(8)]
    m.face(boss, "accent", grey(1.0), out=(0, 0, -1))
    return m


# MARK: The undersuit (the jersey under the armour)

def undersuit_tint(path, size=512):
    """The undersuit's cloth (a skin's `jerseyTint`): red the skin's colour, green its accent, the rest black. A dark
    padded suit (a deep shade of the colour, quilted in darker seams), accent piping at the collar, cuffs and
    hem, and a band of the accent down each side."""
    px = []
    for y in range(size):
        row = []
        for x in range(size):
            r, g = 70, 0
            # Quilting: diagonal seams every 24 px.
            if (x + y) % 24 in (0, 1) or (x - y) % 24 in (0, 1):
                r = 40
            # Accent piping: collar, sleeve cuffs (the sleeve rows 61–140 end at 140), hem.
            if y < 10 or 134 <= y <= 140 or 340 <= y <= 353:
                r, g = 0, 255
            # Side bands under the arms (x 128 and 384).
            if abs(x - 128) < 6 or abs(x - 384) < 6:
                r, g = 0, 200
            row.append((r, g, 0, 255))
        px.append(row)
    write_png(path, px)


# A pixel font for the unit number on the back.
DIGITS = {"0": ["111", "101", "101", "101", "111"], "1": ["010", "110", "010", "010", "111"],
          "3": ["111", "001", "011", "001", "111"], "7": ["111", "001", "010", "010", "010"]}


def undersuit_art(path, size=512, number="07"):
    """The undersuit's art (a skin's `jerseyTexture`): clear but for a stencilled unit number between the shoulder
    blades (the back, x 256) and small hazard chevrons on the sleeves."""
    clear = (0, 0, 0, 0)
    px = [[clear for _ in range(size)] for _ in range(size)]
    # The number: 2 digits, each 3x5 cells of 10 px, centred on the back at y 160–210.
    x0 = 256 - 35
    for k, ch in enumerate(number):
        rows = DIGITS[ch]
        for r, line in enumerate(rows):
            for c, on in enumerate(line):
                if on == "1":
                    for yy in range(160 + r * 10, 170 + r * 10):
                        for xx in range(x0 + k * 40 + c * 10, x0 + k * 40 + c * 10 + 10):
                            px[yy][xx] = (214, 206, 190, 255)
    # Chevrons on each sleeve (the sleeve rows 61–140 go round the arm: x 128 and 384 are its outsides).
    for cx in (128, 384):
        for k in range(3):
            for i in range(-14, 15):
                y = 90 + k * 12 + abs(i) // 2
                for t in range(3):
                    if 0 <= y + t < size:
                        px[y + t][cx + i] = (190, 194, 188, 255)
    write_png(path, px)


# MARK: Writing

PIECES = {
    "trooper-helmet": lambda level: helmet(level),
    "trooper-torso": lambda level: torso(level),
    "trooper-shoulder-left": lambda level: shoulder(-1, level),
    "trooper-shoulder-right": lambda level: shoulder(1, level),
    "trooper-forearm-left": lambda level: forearm(-1, level),
    "trooper-forearm-right": lambda level: forearm(1, level),
    "trooper-shin-left": lambda level: shin(-1, level),
    "trooper-shin-right": lambda level: shin(1, level),
}

LEVELS = ("near", "far", "distant")

ATTACH = {"helmet": "trooper-helmet", "torso": "trooper-torso",
          "shoulder-left": "trooper-shoulder-left", "shoulder-right": "trooper-shoulder-right",
          "forearm-left": "trooper-forearm-left", "forearm-right": "trooper-forearm-right",
          "shin-left": "trooper-shin-left", "shin-right": "trooper-shin-right"}

# The colourways: the plates (`kit`, the skin's colour), the helmet's shell (`paint`, its helmet colour) and the trim and
# edges (`accent`) over a dark bodysuit (`skin`, the skin's skin colour: the trooper's face is under the helmet, so the
# rider's skin shows only as the suit on arms and legs). Everyone on the map wears one: you olive (theme.json's
# `youWear`), each of the cast their own (cast.json), and anyone else who rides here one of the cast's. Their names show in
# the brighter of colour and accent, so the trim is a light shade of the plates' colour where those are dark.
COLOURWAYS = {
    "trooper-olive": {"name": "Olive Trooper", "color": "#646238", "accent": "#9a9c98", "helmet": "#5c5a34",
                      "shorts": "#22231c", "socks": "#22231c", "shoes": "#141410", "bike": "#2c2d24",
                      "skin": "#2e3026"},
    "trooper-forest": {"name": "Forest Trooper", "color": "#2c5a36", "accent": "#90b48c", "helmet": "#264e2e",
                       "shorts": "#161c16", "socks": "#161c16", "shoes": "#0e120e", "bike": "#1e241e",
                       "skin": "#242a24"},
    "trooper-rust": {"name": "Rust Trooper", "color": "#863424", "accent": "#d8946a", "helmet": "#742a1c",
                     "shorts": "#221614", "socks": "#221614", "shoes": "#14100e", "bike": "#2e1e1a",
                     "skin": "#302220"},
    "trooper-ember": {"name": "Ember Trooper", "color": "#2c2c30", "accent": "#ff7a1c", "helmet": "#222226",
                      "shorts": "#141416", "socks": "#141416", "shoes": "#0e0e10", "bike": "#1c1c20",
                      "skin": "#1e1e22"},
    "trooper-navy": {"name": "Navy Trooper", "color": "#2c4670", "accent": "#92b6dc", "helmet": "#243c62",
                     "shorts": "#141822", "socks": "#141822", "shoes": "#0e1016", "bike": "#1c222e",
                     "skin": "#222834"},
    "trooper-tan": {"name": "Desert Trooper", "color": "#b48a4a", "accent": "#5a4630", "helmet": "#a87e42",
                    "shorts": "#2a2218", "socks": "#2a2218", "shoes": "#18140e", "bike": "#3a3022",
                    "skin": "#3a3022"},
    "trooper-bone": {"name": "Bone Trooper", "color": "#c6c4bc", "accent": "#6c7078", "helmet": "#d4d2ca",
                     "shorts": "#1e1e20", "socks": "#1e1e20", "shoes": "#121214", "bike": "#2a2a2c",
                     "skin": "#2c2c2e"},
}


def skins():
    """The skin JSON for each colourway."""
    out = {}
    for key, c in COLOURWAYS.items():
        s = dict(c)
        s["jerseyTexture"] = "trooper-undersuit.png"
        s["jerseyTint"] = "trooper-undersuit-tint.png"
        s["attach"] = dict(ATTACH)
        out[key] = s
    return out


def write_skins(folder=MAP):
    """The map's skins: every rider here is a trooper."""
    d = os.path.join(folder, "skins")
    os.makedirs(d, exist_ok=True)
    for name in os.listdir(d):
        os.remove(os.path.join(d, name))
    for name, skin in skins().items():
        with open(os.path.join(d, name + ".json"), "w") as f:
            f.write(json.dumps(skin, ensure_ascii=False) + "\n")


def materials():
    m = {"trooper-helmet/glowing": {"color": "#ffffff", "glow": 2.2},
         "trooper-torso/glowing": {"color": "#ffffff", "glow": 2.0}}
    return m


def build(folder=MAP):
    """Writes the armour's models; returns its materials."""
    models = os.path.join(folder, "models")
    os.makedirs(models, exist_ok=True)
    total = dict.fromkeys(LEVELS, 0)
    for name, make in PIECES.items():
        counts = []
        for level in LEVELS:
            model = make(level)
            crease(model)
            model.write(os.path.join(models, name + ("" if level == "near" else "." + level) + ".obj"))
            counts.append(model.triangles())
            total[level] += model.triangles()
        print(f"{name:24s} near {counts[0]}, far {counts[1]}, distant {counts[2]}")
    print(f"{'the whole set':24s} near {total['near']}, far {total['far']}, distant {total['distant']} (at most 2500, 500, 250)")
    return materials()


def main(folder=MAP):
    build(folder)
    write_skins(folder)
    textures = os.path.join(folder, "textures")
    os.makedirs(textures, exist_ok=True)
    undersuit_tint(os.path.join(textures, "trooper-undersuit-tint.png"))
    undersuit_art(os.path.join(textures, "trooper-undersuit.png"))
    path = os.path.join(folder, "materials.json")
    book = {"materials": {}}
    if os.path.exists(path):
        with open(path) as f:
            book = json.load(f)
    mats = {k: v for k, v in book.get("materials", {}).items() if not k.startswith("trooper-")}
    mats.update(materials())
    book["materials"] = mats
    with open(path, "w") as f:
        json.dump(book, f, indent=2)
        f.write("\n")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--skins"]:
        write_skins(*sys.argv[2:3])
    else:
        main(sys.argv[1] if len(sys.argv) > 1 else MAP)
