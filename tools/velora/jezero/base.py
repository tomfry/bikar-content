#!/usr/bin/env python3
"""Jezero's base round the landmark book's `marsbase` (three domes, a mast, tanks and solar arrays): a hab block, a
hangar with the buggies out front, a greenhouse, a comms tower, two more domes, a landing pad and a tank farm, on the
base's grid. Plain Python, nothing to install.

    python3 tools/velora/jezero/base.py

Writes Maps/velora/models/jezero-<building>.obj and their far versions, and Maps/velora/props.json, which places them
with ground kept clear round each (`clear`: no rocks, nothing of the roadside's); adds the materials they use to
Maps/velora/materials.json where it hasn't got them. Every face that faces up has Mars's dust on it (objkit), and each
building stands on a plinth reaching 2 m into the ground, so it never floats where the floor falls away (the world draws
the ground's relief twice as tall as it is). Model frame: metres, +x east, +y up, front to the north (-z).
"""
import json, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))       # bikar-content
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import objkit as K

PACK = os.path.join(ROOT, "Maps", "velora")
MODELS = os.path.join(PACK, "models")

# Colours (sRGB 0-1, as vertex colours): a white shell, a pale grey, the dark of a doorway, steel, concrete.
SHELL = (0.92, 0.91, 0.88)
PALE = (0.80, 0.80, 0.78)
DARK = (0.16, 0.16, 0.18)
STEEL = (0.62, 0.63, 0.66)
CONCRETE = (0.72, 0.68, 0.62)
WARM = (1.0, 0.86, 0.62)          # windows, lit
GREEN = (0.70, 0.95, 0.66)        # the greenhouse's panes, lit by its lamps
RED = (1.0, 0.25, 0.18)
AMBER = (1.0, 0.72, 0.25)

# The materials they use that Velora's materials.json may not have yet (its own: plating, metalwork, glow…).
MATERIALS = {
    "shell": {"texture": "base:painted-metal-worn.png", "project": "box", "normal": "base:painted-metal-worn-n.png", "tile": 3, "contrast": 0.35, "bump": 0.5},
    "concrete": {"texture": "base:concrete.png", "project": "box", "normal": "base:concrete-n.png", "tile": 3, "contrast": 0.5},
    "corrugated": {"texture": "base:corrugated.png", "project": "box", "normal": "base:corrugated-n.png", "tile": 1.6, "contrast": 0.5},
    "drape-concrete": {"texture": "base:concrete.png", "project": "box", "normal": "base:concrete-n.png", "tile": 4, "contrast": 0.5},
    "drape-marking": {"color": "#e0c040"},
}

def plinth(o, x0, z0, x1, z1, top=0.5):
    o.box((x0, -2.0, z0), (x1, top, z1), CONCRETE, "concrete")

def window_strip(o, x, y, z0, z1, side):
    """A lit strip along a wall at x, facing +x (side 1) or -x (side -1)."""
    o.use("glow-1.2")
    x += 0.08 * side        # (off the wall: a centimetre or two shimmers against it from far off)
    if side > 0: o.quad((x, y, z0), (x, y + 0.45, z0), (x, y + 0.45, z1), (x, y, z1), WARM)
    else: o.quad((x, y, z1), (x, y + 0.45, z1), (x, y + 0.45, z0), (x, y, z0), WARM)

# ---------------------------------------------------------------------------------------------------------------------

def habs():
    o = K.Obj()
    plinth(o, -14, -13, 14, 12)
    for x in (-9.0, 0.0, 9.0):
        o.cylinder((x, 3.4, 0), 2.6, 20, "z", n=18, colour=SHELL, mat="shell")
        for z in (-7, -2.5, 2.5, 7):
            o.box((x - 2.0, 0.5, z - 0.4), (x + 2.0, 1.4, z + 0.4), STEEL, "plating")
        window_strip(o, x + 2.6, 3.4, -7.5, 7.5, 1)
        window_strip(o, x - 2.6, 3.4, -7.5, 7.5, -1)
        # An airlock at the south end, its door lit.
        o.box((x - 1.4, 0.5, 10.0), (x + 1.4, 3.6, 12.0), PALE, "shell")
        o.use("glow-1.5"); o.quad((x - 0.6, 0.6, 12.07), (x + 0.6, 0.6, 12.07), (x + 0.6, 2.6, 12.07), (x - 0.6, 2.6, 12.07), WARM)
        # Radiators on its back.
        o.box((x - 1.6, 6.0, -5.0), (x + 1.6, 6.15, 5.0), STEEL, "metalwork")
    # The corridor across them, at the north end.
    o.cylinder((0, 3.0, -8.5), 1.4, 22, "x", n=12, colour=PALE, mat="shell")
    # A mast on the middle one, its light red.
    o.beam((0, 6.0, 4.0), (0, 11.1, 4.0), 0.12, STEEL, "metalwork")
    o.use("glow-2"); o.box((-0.15, 11.0, 3.85), (0.15, 11.3, 4.15), RED)
    return o

def habs_far():
    o = K.Obj(); plinth(o, -14, -13, 14, 12)
    for x in (-9.0, 0.0, 9.0): o.cylinder((x, 3.4, 0), 2.6, 20, "z", n=6, colour=SHELL, mat="shell")
    return o

def hangar():
    o = K.Obj()
    plinth(o, -9, -12, 9, 13, top=0.4)
    # The vault, corrugated, open to the north.
    steps = 14
    R, L = 8.0, 24.0
    for k in range(steps):
        a0, a1 = -math.pi / 2 + math.pi * k / steps, -math.pi / 2 + math.pi * (k + 1) / steps
        p = lambda a, z, r=R: (r * math.sin(a), 0.4 + r * math.cos(a), z)
        o.quad(p(a0, L / 2), p(a1, L / 2), p(a1, -L / 2), p(a0, -L / 2), PALE, "corrugated")
        # Its inside, dark: 0.3 m in from the skin (a projected material draws both its sides, so a lining in the same
        # place would flicker against it).
        o.quad(p(a0, -L / 2 + 0.05, R - 0.3), p(a1, -L / 2 + 0.05, R - 0.3), p(a1, L / 2 - 0.3, R - 0.3), p(a0, L / 2 - 0.3, R - 0.3), DARK, "plain")
    # The back wall, and the doorway's frame and lamps.
    back = [(R * math.sin(-math.pi / 2 + math.pi * k / steps), 0.4 + R * math.cos(-math.pi / 2 + math.pi * k / steps), L / 2) for k in range(steps + 1)]
    o.face((back + [(0, 0.4, L / 2)])[::-1], PALE, "corrugated")
    o.face([(0, 0.4, L / 2 - 0.3)] + [(q[0] * (R - 0.3) / R, 0.4 + (q[1] - 0.4) * (R - 0.3) / R, L / 2 - 0.3) for q in back], DARK, "plain")
    for k in range(steps):
        a = -math.pi / 2 + math.pi * k / steps; b = a + math.pi / steps
        o.beam((R * math.sin(a), 0.4 + R * math.cos(a), -L / 2), (R * math.sin(b), 0.4 + R * math.cos(b), -L / 2), 0.35, STEEL, "metalwork")
    o.use("glow-1.6")
    for z in (-8, 0, 8): o.box((-2.0, 7.6, z - 0.2), (2.0, 7.8, z + 0.2), WARM)
    # The apron before it, on the ground.
    o.use("drape-concrete"); o.quad((-9, 0.05, -26), (-9, 0.05, -12), (9, 0.05, -12), (9, 0.05, -26), CONCRETE)
    o.use("drape-marking")
    for z in (-24, -20, -16): o.quad((-0.2, 0.17, z), (-0.2, 0.17, z + 2), (0.2, 0.17, z + 2), (0.2, 0.17, z), (1, 1, 1))
    return o

def hangar_far():
    o = K.Obj(); plinth(o, -9, -12, 9, 13, top=0.4)
    o.cylinder((0, 0.4, 0), 8.0, 24, "z", n=8, colour=PALE, mat="corrugated", arc=(-90, 90))
    return o

def greenhouse():
    o = K.Obj()
    plinth(o, -10.5, -17, 10.5, 19, top=0.8)
    R, L = 4.5, 30.0
    for x in (-5.0, 5.0):
        # Panes, lit from inside: a vault of glowing glass on its ribs.
        o.cylinder((x, 0.8, 0), R, L, "z", n=16, colour=GREEN, mat="glow-0.6", arc=(-90, 90))
        for z in range(-15, 16, 3):
            for k in range(8):
                a = -math.pi / 2 + math.pi * k / 8; b = a + math.pi / 8
                o.beam((x + (R + 0.05) * math.sin(a), 0.8 + (R + 0.05) * math.cos(a), z), (x + (R + 0.05) * math.sin(b), 0.8 + (R + 0.05) * math.cos(b), z), 0.14, STEEL, "metalwork")
        o.beam((x, 0.8 + R + 0.06, -L / 2), (x, 0.8 + R + 0.06, L / 2), 0.16, STEEL, "metalwork")
    # The plant room at its south end.
    o.box((-10, 0.8, 15), (10, 5.0, 19), SHELL, "shell")
    o.box((-3, 5.0, 16), (3, 6.2, 18.5), PALE, "metalwork")
    window_strip(o, 10.0, 2.4, 15.5, 18.5, 1)
    return o

def greenhouse_far():
    o = K.Obj(); plinth(o, -10.5, -17, 10.5, 19, top=0.8)
    for x in (-5.0, 5.0): o.cylinder((x, 0.8, 0), 4.5, 30, "z", n=6, colour=GREEN, mat="glow-0.6", arc=(-90, 90))
    o.box((-10, 0.8, 15), (10, 5.0, 19), SHELL, "shell")
    return o

def tower():
    o = K.Obj()
    plinth(o, -3, -3, 3, 3, top=0.4)
    H = 26.0
    legs = [(sx, sz) for sx in (-1, 1) for sz in (-1, 1)]
    at = lambda sx, sz, y: (sx * (2.2 - 1.5 * y / H), y, sz * (2.2 - 1.5 * y / H))
    for sx, sz in legs: o.beam(at(sx, sz, 0.4), at(sx, sz, H), 0.22, STEEL, "metalwork")
    for y0 in range(2, int(H), 4):
        y1 = min(y0 + 4, H)
        for (ax, az), (bx, bz) in zip(legs, legs[1:] + legs[:1]):
            if (ax, az) == (1, -1) and (bx, bz) == (-1, 1): continue
            o.beam(at(ax, az, y0), at(bx, bz, y1), 0.08, STEEL, "metalwork")
    # Its platform, and the dish on it looking up to the east.
    o.box((-1.6, 20.0, -1.6), (1.6, 20.3, 1.6), STEEL, "plating")
    n, r = 14, 3.0
    c = (2.6, 22.5, 0.0)
    rim = [(c[0] + 1.0 * math.cos(2 * math.pi * k / n) * 0.5, c[1] + r * math.sin(2 * math.pi * k / n) * 0.8, c[2] + r * math.cos(2 * math.pi * k / n)) for k in range(n)]
    back = (c[0] - 1.2, c[1], c[2])
    for k in range(n):
        o.face([back, rim[(k + 1) % n], rim[k]], PALE, "shell")     # (one face: its material draws both sides)
    o.beam((0.8, 20.3, 0), back, 0.2, STEEL, "metalwork")
    o.use("glow-2"); o.box((-0.2, H, -0.2), (0.2, H + 0.4, 0.2), RED)
    return o

def tower_far():
    o = K.Obj()
    o.beam((0, 0.4, 0), (0, 26, 0), 1.6, STEEL, "metalwork")
    o.box((1.4, 20, -2.4), (2.6, 25, 2.4), PALE, "shell")
    return o

def domes():
    o = K.Obj()
    plinth(o, -17, -10, 18, 10, top=0.4)
    for cx, r, h in ((-7.0, 9.0, 7.0), (10.5, 6.5, 5.0)):
        o.cylinder((cx, 0.4 + 0.6, 0), r + 0.3, 1.2, "y", n=24, colour=STEEL, mat="plating")
        o.dome((cx, 1.6, 0), r, h, n=24, rings=7, colour=SHELL, mat="shell", band=(1, 2, WARM, "glow-1.2"))
    o.cylinder((1.6, 2.4, 0), 1.3, 6.0, "x", n=12, colour=PALE, mat="shell")
    o.box((-8.5, 0.4, 8.6), (-5.5, 3.4, 10.2), PALE, "shell")
    o.use("glow-1.5"); o.quad((-7.6, 0.5, 10.27), (-6.4, 0.5, 10.27), (-6.4, 2.6, 10.27), (-7.6, 2.6, 10.27), WARM)
    return o

def domes_far():
    o = K.Obj(); plinth(o, -17, -10, 18, 10, top=0.4)
    for cx, r, h in ((-7.0, 9.0, 7.0), (10.5, 6.5, 5.0)): o.dome((cx, 1.6, 0), r, h, n=8, rings=3, colour=SHELL, mat="shell")
    return o

def pad():
    o = K.Obj()
    o.disc((0, 0, 0), 16, n=32, colour=CONCRETE, mat="drape-concrete", y=0.06)
    # Its markings: a ring and a cross.
    n = 32
    for k in range(n):
        if k % 2: continue
        a, b = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        p = lambda ang, r: (r * math.sin(ang), 0.18, r * math.cos(ang))
        o.face([p(a, 12.5), p(b, 12.5), p(b, 13.3), p(a, 13.3)][::-1], (1, 1, 1), "drape-marking")
    o.use("drape-marking")
    o.quad((-0.4, 0.18, -6), (-0.4, 0.18, 6), (0.4, 0.18, 6), (0.4, 0.18, -6), (1, 1, 1))
    o.quad((-6, 0.18, -0.4), (-6, 0.18, -0.4 + 0.0) if False else (-6, 0.18, 0.4), (6, 0.18, 0.4), (6, 0.18, -0.4), (1, 1, 1))
    # Its lights round the edge, and a blast wall on its west side with the control hut behind it.
    for k in range(12):
        a = 2 * math.pi * k / 12
        o.use("glow-2"); o.box((15.2 * math.sin(a) - 0.2, 0, 15.2 * math.cos(a) - 0.2), (15.2 * math.sin(a) + 0.2, 0.35, 15.2 * math.cos(a) + 0.2), AMBER)
    for k in range(7):
        a0, a1 = math.radians(200 + 20 * k), math.radians(220 + 20 * k)
        p = lambda a: (18.5 * math.sin(a), 0, 18.5 * math.cos(a))
        q0, q1 = p(a0), p(a1)
        o.box((min(q0[0], q1[0]) - 0.4, -1.0, min(q0[2], q1[2]) - 0.4), (max(q0[0], q1[0]) + 0.4, 3.0, max(q0[2], q1[2]) + 0.4), CONCRETE, "concrete")
    o.box((-25, -1.5, -3), (-20, 3.2, 3), SHELL, "shell")
    window_strip(o, -20.0, 1.8, -2.2, 2.2, 1)
    return o

def pad_far():
    o = K.Obj(); o.disc((0, 0, 0), 16, n=12, colour=CONCRETE, mat="drape-concrete", y=0.06)
    o.box((-25, -1.5, -3), (-20, 3.2, 3), SHELL, "shell")
    return o

def tanks():
    o = K.Obj()
    plinth(o, -9, -6, 9, 6, top=0.4)
    for x in (-6.0, -2.0, 2.0, 6.0):
        o.cylinder((x, 2.3, 0), 1.6, 9.0, "z", n=14, colour=SHELL, mat="shell")
        for z in (-3, 3): o.box((x - 1.3, 0.4, z - 0.3), (x + 1.3, 1.2, z + 0.3), STEEL, "plating")
        o.beam((x, 3.9, 4.5), (x, 3.9, 5.5), 0.25, STEEL, "metalwork")
    o.beam((-6, 3.9, 5.5), (6, 3.9, 5.5), 0.3, STEEL, "metalwork")
    o.beam((6, 3.9, 5.5), (8.5, 0.4, 5.5), 0.3, STEEL, "metalwork")
    return o

def tanks_far():
    o = K.Obj(); plinth(o, -9, -6, 9, 6, top=0.4)
    o.box((-7.6, 0.7, -4.5), (7.6, 3.9, 4.5), SHELL, "shell")
    return o

# ---------------------------------------------------------------------------------------------------------------------
# Where they stand: on the base's grid (it faces 250°), round it to the north, east and south, clear of the roads that
# meet at the start 160 m to its west (the closest, the tank farm, 70 m from Delta Top's run in).

BUILDINGS = [
    # name, full, far, at, yaw, clear
    ("habs", habs, habs_far, (3905, -6455), 250, 22),
    ("greenhouse", greenhouse, greenhouse_far, (3975, -6385), 250, 26),
    ("domes", domes, domes_far, (3850, -6262), 250, 22),
    ("tanks", tanks, tanks_far, (3700, -6470), 250, 14),
    ("tower", tower, tower_far, (3790, -6505), 0, 8),
    ("pad", pad, pad_far, (4070, -6450), 0, 30),
    ("hangar", hangar, hangar_far, (3765, -6282), None, 22),     # facing the Landing Road
]
# The buggies parked on the hangar's apron, in its frame (x across, z out to the north), turned from it.
BUGGIES = [((-4.5, -18.5), 25), ((4.0, -21.0), -15)]

def towards_road(at):
    """The way from `at` to the nearest point of Mars's roads (degrees clockwise from north)."""
    import roads as R, mapjson
    J = mapjson.load(R.MAP)
    best = None
    for r in J["world"]["network"]["roads"]:
        if r["kind"] == "tunnel" or not (r["from"].startswith("J") or r["to"].startswith("J")): continue
        for p in r["points"]:
            d = math.hypot(p[0] - at[0], p[1] - at[1])
            if best is None or d < best[0]: best = (d, p)
    dx, dy = best[1][0] - at[0], best[1][1] - at[1]
    return math.degrees(math.atan2(dx, -dy)) % 360, best[0]

def place(at, yaw, local):
    """A point in a building's frame (x, z) in the map's metres (x east, y south)."""
    t = math.radians(yaw)
    x, z = local
    return (at[0] + x * math.cos(t) - z * math.sin(t), at[1] + x * math.sin(t) + z * math.cos(t))

def main():
    head = "# Jezero's base: %s (tools/velora/jezero/base.py writes it: change it there). Front to the north (-z).\n"
    props = []
    for name, full, far, at, yaw, clear in BUILDINGS:
        if yaw is None:
            yaw, d = towards_road(at)
            yaw = round(yaw)
            print("%-11s faces the road %.0f m off at %d°" % (name, d, yaw))
        t = full().write(os.path.join(MODELS, "jezero-%s.obj" % name), head % name)
        tf = far().write(os.path.join(MODELS, "jezero-%s.far.obj" % name), head % (name + ", far off"))
        print("%-11s %5d triangles (far %d) at (%d, %d), facing %d°, %d m kept clear" % (name, t, tf, at[0], at[1], yaw, clear))
        props.append({"model": "jezero-%s" % name, "at": list(at), "yaw": yaw, "clear": clear})
        if name == "hangar":
            for local, turn in BUGGIES:
                p = place(at, yaw, local)
                props.append({"model": "mars-buggy", "at": [round(p[0], 1), round(p[1], 1)], "yaw": (yaw + 180 + turn) % 360})
    open(os.path.join(PACK, "props.json"), "w").write(json.dumps({"props": props}, indent=2, ensure_ascii=False) + "\n")
    # Their materials, where Velora's materials.json hasn't got them (kept in its layout: one material a line).
    path = os.path.join(PACK, "materials.json")
    text = open(path).read()
    have = json.loads(text)["materials"]
    lines = text.split("\n")
    for k, v in sorted(MATERIALS.items()):
        if k in have: continue
        new = "    %s: %s," % (json.dumps(k), json.dumps(v, ensure_ascii=False).replace("{", "{ ").replace("}", " }").replace('":', '":').replace(', "', ', "'))
        idx = [i for i, l in enumerate(lines) if l.startswith('    "')]
        at = next((i for i in idx if lines[i] > new), idx[-1])
        lines.insert(at, new)
    text = "\n".join(lines); json.loads(text)
    open(path, "w").write(text)
    print("wrote %d buildings, props.json and the materials" % len(BUILDINGS))

if __name__ == "__main__":
    main()
