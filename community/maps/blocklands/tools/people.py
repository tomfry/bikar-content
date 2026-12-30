"""The Blocklands' people and animals, built of blocks: the riders' blocky kit (skin armour worn over Bikar's rider), the
villagers who stand and cheer at the climbs, sprints, start and finish (the map's own crowd), and the animals of the
fields, farms, woods and village. Plain Python 3, nothing to install.

make_map.py calls `make(folder)` (writes models/rider-*, villager-* and animal-*, with their lighter versions) and
`parts()` (what goes into the skins, crowds.json, theme.json and materials.json, and the animals to place). Run it on
its own to write the models and print each one's triangles: `python3 tools/people.py [folder]`.

Everything is drawn here, in vertex colours on boxes whose faces are cut into pixels: no textures. Inspired by the
block-built worlds of games, and made new for Bikar: every character, face and animal here is the map's own. See
AGENTS.md (in the repository's root): "Models", "Armour: models worn on the rider", "crowds.json".
"""

import math
import os
import random
import sys

FOLDER = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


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


def unit(a):
    n = math.sqrt(dot(a, a))
    return (a[0] / n, a[1] / n, a[2] / n)


def hexc(h):
    """'#rrggbb' as sRGB 0-1."""
    h = h.lstrip("#")
    return tuple(int(h[k:k + 2], 16) / 255 for k in (0, 2, 4))


def times(c, k):
    """A colour times a number, or times another colour, kept in 0-1."""
    if isinstance(k, tuple):
        return tuple(min(1.0, max(0.0, c[q] * k[q])) for q in range(3))
    return tuple(min(1.0, max(0.0, c[q] * k)) for q in range(3))


WHITE = (1.0, 1.0, 1.0)


class Frame:
    """Where a box's own axes lie: local (x, y, z) goes to origin + x X + y Y + z Z (a proper rotation, so faces keep
    their winding). Boxes are built in the usual model axes: x to the right, y up, the front at -z."""

    def __init__(self, origin=(0, 0, 0), X=(1, 0, 0), Y=(0, 1, 0), Z=(0, 0, 1)):
        self.o, self.X, self.Y, self.Z = origin, X, Y, Z

    def at(self, p):
        return add(self.o, add(mul(self.X, p[0]), add(mul(self.Y, p[1]), mul(self.Z, p[2]))))

    @staticmethod
    def up_along(origin, up, across=(1, 0, 0)):
        """A frame at `origin` whose y runs along `up` and whose x is as near `across` as it can be."""
        Y = unit(up)
        X = unit(sub(across, mul(Y, dot(across, Y))))
        return Frame(origin, X, Y, cross(X, Y))

    @staticmethod
    def back_along(origin, back, across=(1, 0, 0)):
        """A frame at `origin` whose z (its back) runs along `back` and whose x is as near `across` as it can be."""
        Z = unit(back)
        X = unit(sub(across, mul(Z, dot(across, Z))))
        return Frame(origin, X, cross(Z, X), Z)


IDENTITY = Frame()


# MARK: OBJ

class Model:
    """An OBJ model being built: parts (`o`, with a pivot), each with its faces by material, every corner its own
    vertex colour (sRGB 0-1). A face's corners are given counter-clockwise seen from outside."""

    def __init__(self, name, about=""):
        self.name, self.about = name, about
        self.parts = [["body", None, {}]]  # [name, pivot, {material: [[(p, colour), ...], ...]}]
        self.current, self.offset = 0, (0, 0, 0)
        # An animal's head: boxes whose middles fall in (lo, hi) go into a part `head` turning at `pivot` (`abox`).
        self.head = None
        # Shade baked into every corner, or None: light(point, out) -> a number its colour is multiplied by.
        self.light = None

    def part(self, name, pivot):
        """Starts a new part: what follows is in it, its corners already in the part's own frame."""
        self.parts.append([name, pivot, {}])
        self.current, self.offset = len(self.parts) - 1, (0, 0, 0)

    def to_part(self, name, pivot=None):
        """Puts what follows in the part `name` (made if it's new), its corners given in the model's frame and moved
        into the part's (relative to its pivot)."""
        for i, (n, _, _) in enumerate(self.parts):
            if n == name:
                self.current = i
                break
        else:
            self.parts.append([name, pivot, {}])
            self.current = len(self.parts) - 1
        p = self.parts[self.current][1]
        self.offset = mul(p, -1) if p else (0, 0, 0)

    def face(self, corners, material, colour):
        n = cross(sub(corners[1], corners[0]), sub(corners[2], corners[0]))
        cols = [times(colour, self.light(p, unit(n))) if self.light else colour for p in corners]
        self.parts[self.current][2].setdefault(material, []).append([(add(p, self.offset), c) for p, c in zip(corners, cols)])

    def triangles(self):
        return sum(len(f) - 2 for _, _, mats in self.parts for fs in mats.values() for f in fs)

    def size(self):
        """Width, height and length of everything in it (metres), with each part at its pivot."""
        pts = [add(p, pivot or (0, 0, 0)) for _, pivot, mats in self.parts for fs in mats.values() for f in fs for p, _ in f]
        if not pts:
            return (0, 0, 0)
        return tuple(round(max(p[k] for p in pts) - min(p[k] for p in pts), 2) for k in range(3))

    def text(self):
        out = [f"# {self.name}: {self.triangles()} triangles. {self.about}".rstrip(),
               "# Made by tools/people.py (The Blocklands' people and animals): change it there."]
        seen = {}
        for name, pivot, mats in self.parts:
            if not mats:
                continue
            out.append(f"o {name}")
            if pivot is not None:
                out.append("# pivot %s %s %s" % tuple(num(c) for c in pivot))
            for material in sorted(mats):
                faces = mats[material]
                idx = []
                for f in faces:
                    ids = []
                    for p, c in f:
                        line = "v %s %s %s %s %s %s" % (num(p[0]), num(p[1]), num(p[2]), num(c[0], 3), num(c[1], 3), num(c[2], 3))
                        if line not in seen:         # (corners alike are written once)
                            seen[line] = len(seen) + 1
                            out.append(line)
                        ids.append(seen[line])
                    idx.append(ids)
                out.append(f"usemtl {material}")
                out.extend("f " + " ".join(str(i) for i in ids) for ids in idx)
        return "\n".join(out) + "\n"

    def write(self, folder):
        with open(os.path.join(folder, "models", self.name + ".obj"), "w") as f:
            f.write(self.text())


def num(x, places=4):
    s = f"{x:.{places}f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


# MARK: Pixel boxes

# Each face of a box: the axis it faces along and which way, and which way is up in its picture. Seen from outside,
# a face's picture runs left to right along up x out (columns i) and top to bottom down `up` (rows j).
FACES = {
    "front": (2, -1, (0, 1, 0)),
    "back": (2, 1, (0, 1, 0)),
    "right": (0, 1, (0, 1, 0)),
    "left": (0, -1, (0, 1, 0)),
    "top": (1, 1, (0, 0, -1)),
    "bottom": (1, -1, (0, 0, 1)),
}


def axis_of(v):
    return max(range(3), key=lambda k: abs(v[k]))


def box(model, lo, hi, paint, cell=0.04, frame=IDENTITY, skip=(), noise=0.0, seed=0, cells=None, chance=0.34):
    """A block from `lo` to `hi` (its own axes, mapped by `frame`), each face cut into pixels about `cell` metres a
    side (or `cells[face]` = (columns, rows)) and painted by `paint(face, i, j, W, H, p)` -> (material, colour) or
    (material, colour, noise), p the pixel's middle in the box's own axes. Pixels of one material and colour that
    make a rectangle are drawn as one quad. `noise`: each pixel's shade varies by up to this much (as a block game's
    textures do), the same every time for a `seed`."""
    rnd = random.Random(seed)
    for face, (k, sign, up) in FACES.items():
        if face in skip:
            continue
        n = [0, 0, 0]
        n[k] = sign
        n = tuple(n)
        right = cross(up, n)
        a, b = axis_of(right), axis_of(up)
        wm, hm = hi[a] - lo[a], hi[b] - lo[b]
        if cells and face in cells:
            W, H = cells[face]
        else:
            W, H = max(1, round(wm / cell)), max(1, round(hm / cell))
        cw, ch = wm / W, hm / H
        tl = [0, 0, 0]
        tl[k] = hi[k] if sign > 0 else lo[k]
        tl[a] = lo[a] if right[a] > 0 else hi[a]
        tl[b] = hi[b] if up[b] > 0 else lo[b]
        tl = tuple(tl)
        grid = []
        for j in range(H):
            row = []
            for i in range(W):
                p = add(tl, add(mul(right, (i + 0.5) * cw), mul(up, -(j + 0.5) * ch)))
                key = paint(face, i, j, W, H, p)
                level = 1.0
                amp = noise if len(key) == 2 else key[2]
                r = rnd.random()
                if amp > 0:
                    level = 1 - amp if r < chance * 0.53 else (1 + amp * 0.7 if r > 1 - chance * 0.47 else 1.0)
                row.append((key[0], tuple(round(c, 3) for c in times(key[1], level))))
            grid.append(row)
        for (i0, j0, w, h, key) in greedy(grid, W, H):
            t = add(tl, add(mul(right, i0 * cw), mul(up, -j0 * ch)))
            tr = add(t, mul(right, w * cw))
            bl = add(t, mul(up, -h * ch))
            br = add(tr, mul(up, -h * ch))
            model.face([frame.at(t), frame.at(bl), frame.at(br), frame.at(tr)], key[0], key[1])


def greedy(grid, W, H):
    """The rectangles of equal pixels a grid of keys is made of (largest first along rows)."""
    used = [[False] * W for _ in range(H)]
    out = []
    for j in range(H):
        for i in range(W):
            if used[j][i]:
                continue
            key = grid[j][i]
            w = 1
            while i + w < W and not used[j][i + w] and grid[j][i + w] == key:
                w += 1
            h = 1
            while j + h < H and all(not used[j + h][i + q] and grid[j + h][i + q] == key for q in range(w)):
                h += 1
            for jj in range(j, j + h):
                for ii in range(i, i + w):
                    used[jj][ii] = True
            out.append((i, j, w, h, key))
    return out


def under(ground, belly, deep=0.68, reach=0.16):
    """An animal's shade: its legs dark up under its belly (`belly` its height), its underside darkest, its feet a
    little dusty."""
    def light(p, out):
        k = 1.0
        if p[1] < belly - 1e-6 and abs(out[1]) < 0.5:
            k = 1 - (1 - deep) * max(0.0, 1 - (belly - p[1]) / reach)
        if out[1] < -0.5:
            k *= 0.8
        return k * (0.9 if p[1] <= ground + 1e-6 else 1.0) * (0.95 if abs(out[0]) > 0.5 else 0.97 if out[2] > 0.5 else 1.0)
    return light


def solid(material, colour, shades=None):
    """A painter of one colour, each face a little lighter or darker (`shades` by face) so the block reads in flat light."""
    shades = shades or {}

    def paint(face, i, j, W, H, p):
        return (material, times(colour, shades.get(face, 1.0)))
    return paint


def from_grid(rows, legend, mirror=False):
    """A painter from a picture: rows of characters, each a key in `legend` -> (material, colour[, noise]); the
    picture is stretched over the face (`mirror` flips it left to right)."""
    def paint(face, i, j, W, H, p):
        r = rows[min(len(rows) - 1, j * len(rows) // H)]
        c = r[min(len(r) - 1, i * len(r) // W)] if not mirror else r[len(r) - 1 - min(len(r) - 1, i * len(r) // W)]
        return legend[c]
    return paint


def by_face(painters, default=None):
    def paint(face, i, j, W, H, p):
        return (painters.get(face) or default)(face, i, j, W, H, p)
    return paint


# Untinted faces: a material that isn't in materials.json or a tint draws its vertex colours as they are.
PLAIN = "people-plain"


# MARK: The rider (skin armour and gear, AGENTS.md "Armour")

# One pixel, a sixteenth of a block: the same on the riders, the villagers, the big animals and everything built of blocks.
PX = 0.0625

# Bikar's rider (base:rider), in its own frame (metres; forward -z, up +y, origin on the road between the wheels).
HIP = (0.0, 1.10, 0.245)              # between the hip joints
BACK = math.radians(28)               # the back lies 28 degrees above level
HEAD = (0.0, 1.615, -0.545)           # the head's middle: held level, looking up the road
SHOULDER = (0.345, 1.43, -0.33)       # the top of an arm (right side; the left is mirrored)
HAND = (0.275, 0.915, -0.665)         # its end, the fist on the bars
SLEEVE = 5                            # pixels of arm above the elbow
LEG = (0.045, 0.22)                   # a leg, from its inner side to its outer, across the rider
SHIN = (0.05, 0.214)                  # (a hair inside the thigh, so the two never share a face)

KIT, ACCENT, SKIN, HELMET = "kit", "accent", "skin", "paint"
# The skin's own shorts and socks colours (its `shorts` and `socks`; Bikar's kit's where it gives none).
SHORTS, SOCKS = "shorts", "socks"
GLOVE = hexc("#2b2d33")
STRAP = hexc("#26262c")
LENS = hexc("#2f9fc0")
LENS_HI = hexc("#a6ecf6")
FRAME = hexc("#1d1e22")
TAIL_LIGHT = hexc("#e0402e")
SHOE = hexc("#26262b")
TYRE = hexc("#25262b")
STEEL = hexc("#b9c0c8")
GREY = hexc("#6d747e")


def level_tag(far, distant):
    return ".distant" if distant else ".far" if far else ""


def pbox(m, lo, hi, paint, origin=(0, 0, 0), **k):
    """A block given in pixels from `origin` (metres)."""
    box(m, mul(lo, PX), mul(hi, PX), paint, cell=k.pop("cell", PX), frame=Frame(origin), **k)


def torso_frame():
    U = (0, math.sin(BACK), -math.cos(BACK))
    N = (0, math.cos(BACK), math.sin(BACK))
    return Frame(HIP, (1, 0, 0), U, N)


# The distant versions (beyond 60 m): each face in two blocks of colour, top and bottom.
DISTANT = {"front": (1, 2), "back": (1, 2), "left": (1, 2), "right": (1, 2), "top": (1, 1), "bottom": (1, 1)}


def rider_head(far=False, distant=False):
    """The head: a cube eight pixels a side with a flat pixel face (wraparound shades, a grin, a chinstrap), under a
    helmet half a pixel bigger all round, striped in the accent, vented, with a peak and a tail light."""
    m = Model("rider-head" + level_tag(far, distant), "The Blocklands' rider: the head and helmet.")
    L = {
        "P": (HELMET, WHITE), "p": (HELMET, (0.7,) * 3), "v": (HELMET, (0.4,) * 3, 0),
        "a": (ACCENT, WHITE), "S": (SKIN, WHITE), "s": (SKIN, (0.85, 0.83, 0.83)), "C": (SKIN, (1.0, 0.78, 0.74), 0),
        "M": (SKIN, (0.5, 0.26, 0.25), 0), "W": (PLAIN, hexc("#f6f1e6"), 0), "G": (PLAIN, FRAME, 0),
        "L": (PLAIN, LENS, 0), "l": (PLAIN, LENS_HI, 0), "T": (PLAIN, STRAP, 0), "R": (PLAIN, TAIL_LIGHT, 0),
    }
    if distant:
        pbox(m, (-4, -4, -4), (4, 1, 4), solid(SKIN, WHITE), HEAD, cells={f: (1, 1) for f in FACES}, skip=("top", "bottom"))
        pbox(m, (-4.5, 1, -4.5), (4.5, 4.5, 4.5), solid(HELMET, WHITE), HEAD, cells={f: (1, 1) for f in FACES})
        return m
    front = ["SSSSSSSS", "SSSSSSSS", "SSSSSSSS", "GlLGGlLG", "GLLSSLLG", "SCSSSSCS", "SSMWWMSS", "SSTTTTSS"]
    side = ["SSSSSSSS", "SSSSSSSS", "SSSSSSSS", "TTTTGGGG", "SSSsTSSG", "SSSsTSSS", "SSSSTSSS", "SSSSTTTT"]
    back = ["SSSSSSSS"] * 5 + ["ssssssss", "SSSSSSSS", "SSSSSSSS"]
    if far:
        front = ["SSSS", "GLLG", "SSSS", "SMMS"]
        side = ["SSSS", "TTGG", "SSSS", "SSSS"]
        back = ["SSSS"]
    paint = by_face({"front": from_grid(front, L), "back": from_grid(back, L), "right": from_grid(side, L),
                     "left": from_grid(side, L, mirror=True), "bottom": from_grid(["s"], L)})
    pbox(m, (-4, -4, -4), (4, 4, 4), paint, HEAD, cell=PX * (2 if far else 1), noise=0 if far else 0.05, seed=11,
         chance=0.2, skip=("top",))
    # The helmet: over the top three rows, a row lower behind.
    if far:
        shell = {"front": ["PaaP"], "back": ["PaaP"], "right": ["P"], "top": ["PaaP"], "bottom": ["p"]}
    else:
        shell = {"front": ["PPPaaPPP", "PPPaaPPP", "pppppppp"],
                 "back": ["PPPaaPPP", "PPPaaPPP", "PPPaaPPP"],
                 "right": ["PPPPPPPP", "PvvPvvPP", "pppppppp"],
                 "top": ["PPPaaPPP", "PvPaaPvP", "PvPaaPvP", "PPPaaPPP", "PvPaaPvP", "PvPaaPvP", "PvPaaPvP", "PPPaaPPP"],
                 "bottom": ["p"]}
    pics = {f: from_grid(r, L) for f, r in shell.items()}
    pics["left"] = from_grid(shell["right"], L, mirror=True)
    cells = {f: (4, 1) if f in ("front", "back") else (4, 1) if f == "top" else (1, 1) for f in FACES} if far else \
        {f: (8, 8) if f in ("top", "bottom") else (8, 3) for f in FACES}
    pbox(m, (-4.5, 1.2, -4.5), (4.5, 4.5, 4.5), by_face(pics), HEAD, noise=0 if far else 0.06, seed=12, chance=0.2, cells=cells)
    low = {"back": ["PPPaaPPP", "ppRRRRpp"] if not far else ["P"], "*": ["P"], "bottom": ["p"]}
    pbox(m, (-4.5, -0.8, 1.5), (4.5, 1.2, 4.5), by_face({f: from_grid(low.get(f, low["*"]), L) for f in FACES}), HEAD,
         skip=("top", "bottom") if far else ("top",), cells={f: (8, 2) if f == "back" and not far else (1, 1) for f in FACES})
    if not far:   # the peak
        pbox(m, (-4.5, 1.2, -6), (4.5, 1.9, -4.5), solid(HELMET, (0.82,) * 3, {"bottom": 0.6}), HEAD, cell=1, skip=("back",))
    return m


def rider_torso(far=False, distant=False):
    """The torso: a flat block along the rider's back, eight pixels wide, twelve long and four deep: the jersey (the
    skin's colour) with an accent yoke, a band of checks and three back pockets; the skin's shorts below."""
    m = Model("rider-torso" + level_tag(far, distant), "The Blocklands' rider: the jersey and shorts.")
    L = {"K": (KIT, WHITE), "k": (KIT, (0.72,) * 3, 0), "A": (ACCENT, WHITE, 0), "T": (SHORTS, WHITE), "q": (KIT, (0.86,) * 3)}
    back = ["AAAAAAAA", "KAAAAAAK", "KKKKKKKK", "KKKKKKKK", "AKAKAKAK", "KAKAKAKA", "KKKKKKKK", "kKkkKkkK".replace("K", "q"),
            "KKqKKqKK", "KKqKKqKK", "AAAAAAAA", "TTTTTTTT"]
    front = ["AAAAAAAA", "KKKkKKKK", "KKKkKKKK", "KKKkKKKK", "AKAkAKAK", "KAKkKAKA"] + ["KKKkKKKK"] * 4 + ["AAAAAAAA", "TTTTTTTT"]
    side = ["AAAA", "KKKK", "KKKK", "KKKK", "AKAK", "KAKA"] + ["KKKK"] * 4 + ["AAAA", "TTTT"]
    if far:
        back = front = side = ["A", "K", "A", "K", "K", "T"]
    paint = by_face({"back": from_grid(back, L), "front": from_grid(front, L), "right": from_grid(side, L),
                     "left": from_grid(side, L), "top": from_grid(["A"], L), "bottom": from_grid(["T"], L)})
    cells = DISTANT if distant else {f: (1, 1) if f in ("top", "bottom") else (1, 6) for f in FACES} if far else None
    if distant:
        paint = by_face({"bottom": solid(SHORTS, WHITE)}, solid(KIT, WHITE))
    box(m, mul((-4, -1, -2), PX), mul((4, 11, 2), PX), paint, cell=PX, frame=torso_frame(), noise=0 if far or distant else 0.05,
        seed=13, chance=0.2, cells=cells)
    return m


def arm_frame(side):
    sh, hd = (SHOULDER[0] * side, SHOULDER[1], SHOULDER[2]), (HAND[0] * side, HAND[1], HAND[2])
    return Frame.up_along(sh, sub(sh, hd)), math.dist(sh, hd)


def rider_upper_arm(side, far=False, distant=False):
    """The top of a straight block arm, three pixels wide: the sleeve, its accent cuff, a pixel of bare arm."""
    tag = "left" if side < 0 else "right"
    m = Model(f"rider-shoulder-{tag}" + level_tag(far, distant), f"The Blocklands' rider: the {tag} sleeve.")
    fr, _ = arm_frame(side)
    L = {"K": (KIT, WHITE), "A": (ACCENT, WHITE), "k": (KIT, (0.9,) * 3)}
    rows = ["KKK", "KKK", "KKK", "AAA", "KKK"]
    pics = {f: from_grid(rows, L) for f in FACES}
    pics["top"] = from_grid(["K"], L)
    if far or distant:
        pics = {f: from_grid(["K"], L) for f in FACES}
    box(m, mul((-1.5, -SLEEVE, -1.5), PX), mul((1.5, 1, 1.5), PX), by_face(pics), cell=PX, frame=fr,
        noise=0 if far or distant else 0.05, seed=14 + side, chance=0.2, skip=("bottom",),
        cells={f: (1, 1) for f in FACES} if far or distant else {"top": (3, 3)} | {f: (3, 5) for f in ("front", "back", "left", "right")})
    return m


def rider_forearm(side, far=False, distant=False):
    """The rest of the arm, straight on from the sleeve: bare to the wrist, then the dark glove on the bars."""
    tag = "left" if side < 0 else "right"
    m = Model(f"rider-forearm-{tag}" + level_tag(far, distant), f"The Blocklands' rider: the {tag} forearm and glove.")
    fr, length = arm_frame(side)
    end = length / PX + 0.8
    L = {"S": (SKIN, WHITE), "s": (SKIN, (0.88,) * 3), "G": (PLAIN, GLOVE, 0), "g": (PLAIN, times(GLOVE, 1.4), 0), "A": (ACCENT, WHITE, 0)}
    rows = ["SSS", "SSS", "AAA", "GGG", "gGg"] if not far else ["S", "G"]
    pics = {f: from_grid(rows, L) for f in FACES}
    pics["bottom"] = pics["top"] = from_grid(["G"], L)
    box(m, mul((-1.44, -end, -1.44), PX), mul((1.44, -SLEEVE, 1.44), PX), by_face(pics), cell=PX, frame=fr,
        noise=0 if far or distant else 0.05, seed=16 + side, chance=0.2, skip=("top",),
        cells={f: (1, 2) for f in FACES} if far or distant else {"bottom": (1, 1)} | {f: (3, 5) for f in ("front", "back", "left", "right")})
    return m


def leg_frame():
    """Bikar's leg bones run +y down the bone, +z to the back of the limb and +x to the rider's left; a block built
    upright (y up, front -z, x as the world's) goes into one turned half round about z."""
    return Frame((0, 0, 0), (-1, 0, 0), (0, -1, 0), (0, 0, 1))


def leg_box(m, side, across, lo, hi, depth, rows, L, far, distant, seed):
    """A length of leg, `lo` to `hi` metres down its bone: its inner and outer sides `across` the rider, 0.088 its hip."""
    x0, x1 = sorted(((across[0] - 0.088) * side, (across[1] - 0.088) * side))
    pics = {f: from_grid(rows, L) for f in FACES}
    pics["top"], pics["bottom"] = from_grid([rows[0][:1]], L), from_grid([rows[-1][:1]], L)
    n = 1 if distant else 3 if far else len(rows)
    if far or distant:
        pick = [rows[min(len(rows) - 1, round((k + 0.5) * len(rows) / n - 0.5))][:1] for k in range(n)]
        for f in ("front", "back", "left", "right"):
            pics[f] = from_grid(pick, L)
    cells = {f: (1, 1) if f in ("top", "bottom") else (1, n) if far or distant else (3 if f in ("front", "back") else 4, n) for f in FACES}
    box(m, (x0, -hi, -depth), (x1, -lo, depth), by_face(pics), frame=leg_frame(), noise=0 if far or distant else 0.05,
        seed=seed, chance=0.2, cells=cells)


def rider_thigh(side, far=False, distant=False):
    """A thigh, three pixels wide and four deep: the shorts, an accent gripper, the knee."""
    tag = "left" if side < 0 else "right"
    m = Model(f"rider-thigh-{tag}" + level_tag(far, distant), f"The Blocklands' rider: the {tag} thigh.")
    L = {"T": (SHORTS, WHITE), "A": (ACCENT, WHITE, 0), "S": (SKIN, WHITE)}
    leg_box(m, side, LEG, -0.06, 0.54, 0.125, ["TTTT"] * 6 + ["AAAA"] + ["SSSS"] * 3, L, far, distant, 17)
    return m


def rider_shin(side, far=False, distant=False):
    """A shin: bare calf, then the skin's socks under a band in the jersey's colour."""
    tag = "left" if side < 0 else "right"
    m = Model(f"rider-shin-{tag}" + level_tag(far, distant), f"The Blocklands' rider: the {tag} shin.")
    L = {"S": (SKIN, WHITE), "K": (KIT, WHITE, 0), "O": (SOCKS, WHITE)}
    leg_box(m, side, SHIN, -0.115, 0.46, 0.119, ["SSSS"] * 5 + ["KKKK"] + ["OOOO"] * 3, L, far, distant, 18)
    return m


# MARK: The bike (the skins' gear)

def sprite(m, cells, half, x=0.0, middle=(0.0, 0.0), size=PX, edges=True):
    """A picture given thickness: `cells` {(z, y): (material, colour)}, each a square `size` across round
    `middle` + (z, y) x size, `half` metres thick either side of `x`. Its two sides' equal squares are drawn as
    rectangles, its rim a quad for each run."""
    if not cells:
        return
    z0, z1 = min(c[0] for c in cells), max(c[0] for c in cells)
    y0, y1 = min(c[1] for c in cells), max(c[1] for c in cells)
    W, H = z1 - z0 + 1, y1 - y0 + 1
    def z(k): return middle[0] + (k - 0.5) * size
    def y(k): return middle[1] + (k - 0.5) * size
    grid = [[cells.get((z0 + i, y0 + j)) for i in range(W)] for j in range(H)]
    for i, j, w, h, key in greedy(grid, W, H):
        if key is None:
            continue
        a, b, c, d = z(z0 + i), z(z0 + i + w), y(y0 + j), y(y0 + j + h)
        m.face([(x + half, c, b), (x + half, c, a), (x + half, d, a), (x + half, d, b)], *key[:2])
        m.face([(x - half, c, a), (x - half, c, b), (x - half, d, b), (x - half, d, a)], *key[:2])
    if not edges:
        return
    def shade(key, k): return (key[0], times(key[1], k))
    for dy in (-1, 1):          # tops and undersides, in runs along z
        for j in range(y0, y1 + 1):
            i = z0
            while i <= z1:
                key = cells.get((i, j))
                if key is None or (i, j + dy) in cells:
                    i += 1
                    continue
                e = i
                while cells.get((e + 1, j)) == key and (e + 1, j + dy) not in cells:
                    e += 1
                a, b, h = z(i), z(e + 1), y(j + (dy > 0))
                q = [(x - half, h, b), (x + half, h, b), (x + half, h, a), (x - half, h, a)]
                m.face(q if dy > 0 else q[::-1], *shade(key, 1 if dy > 0 else 0.75))
                i = e + 1
    for dz in (-1, 1):          # fronts and backs, in runs up y
        for i in range(z0, z1 + 1):
            j = y0
            while j <= y1:
                key = cells.get((i, j))
                if key is None or (i + dz, j) in cells:
                    j += 1
                    continue
                e = j
                while cells.get((i, e + 1)) == key and (i + dz, e + 1) not in cells:
                    e += 1
                a, b, d = y(j), y(e + 1), z(i + (dz > 0))
                q = [(x - half, a, d), (x + half, a, d), (x + half, b, d), (x - half, b, d)]
                m.face(q if dz > 0 else q[::-1], *shade(key, 0.88))
                j = e + 1


def stairs(a, b):
    """The squares from `a` to `b`, each sharing a side with the next."""
    (x, y), out = a, [a]
    dx, dy = abs(b[0] - x), abs(b[1] - y)
    sx, sy = (1 if b[0] > x else -1), (1 if b[1] > y else -1)
    ix = iy = 0
    while (x, y) != b:
        if dy == 0 or (dx and (ix + 0.5) / dx < (iy + 0.5) / dy):
            x, ix = x + sx, ix + 1
        else:
            y, iy = y + sy, iy + 1
        out.append((x, y))
    return out


AXLE = 0.34            # the wheels' middles above the road
REAR = 0.5             # the rear one's behind the rider's origin; the front one is 16 pixels ahead of it, near enough


def bike(far=False, distant=False):
    """The bike: its frame a pixel picture in the plane of the wheels, a pixel and a bit thick, with a block saddle and
    wide flat bars. Squares count forward (-) from the rear axle and up from it."""
    m = Model("block-bike" + level_tag(far, distant), "The Blocklands' bike: frame, fork, saddle and bars.")
    P, p, A, D = (HELMET, WHITE), (HELMET, (0.72,) * 3), (ACCENT, WHITE), (PLAIN, STRAP)
    cells = {}
    one = {f: (1, 1) for f in FACES}
    if distant:                  # squares two pixels a side
        for c in ((0, 0), (-1, 0), (-2, 0), (-3, 0), (-3, 1), (-3, 2), (-3, 3), (-4, 3), (-5, 3), (-6, 3), (-4, 1), (-5, 2)):
            cells[c] = P
        cells.update({c: D for c in ((-7, 3), (-7, 2), (-7, 1), (-8, 1), (-8, 0), (-7, 4))})
        sprite(m, cells, 0.04, middle=(REAR, AXLE), size=2 * PX, edges=False)
        box(m, (-0.32, 0.87, -0.66), (0.32, 0.93, -0.6), solid(*D), cells=one, skip=("bottom", "left", "right"))
        return m

    def line(a, b, key, also=()):
        for c in stairs(a, b):
            for d in ((0, 0),) + tuple(also):
                cells[(c[0] + d[0], c[1] + d[1])] = key
    line((0, 0), (-7, -1), p)                                  # chain stay
    line((-1, 1), (-5, 6), p)                                  # seat stay
    line((-7, -1), (-5, 9), D)                                 # seat post
    line((-7, -1), (-5, 6), P)                                 # seat tube
    line((-5, 7), (-13, 7), P)                                 # top tube
    line((-8, -1), (-13, 5), P, also=((0, 1),))                # down tube
    line((-14, 5), (-14, 8), P)                                # head tube
    line((-14, 4), (-16, 0), D)                                # fork
    line((-14, 9), (-15, 9), D)                                # stem
    for c in ((-10, 2), (-10, 3), (-11, 3), (-11, 4)):
        cells[c] = A
    sprite(m, cells, 0.04, middle=(REAR, AXLE), edges=not far)
    dark = solid(PLAIN, STRAP, {"top": 1.5})
    box(m, (-0.09, 0.93, 0.05), (0.09, 0.985, 0.36), dark, cells=one)                                     # saddle
    bar = solid(PLAIN, GREY, {"bottom": 0.7})
    box(m, (-0.32, 0.87, -0.66), (0.32, 0.93, -0.6), solid(PLAIN, hexc("#33363d")), cells=one)             # the bars
    if not far:
        box(m, (-0.031, 0.87, -0.6), (0.031, 0.93, -0.47), bar, cells=one)                               # and their stem
        box(m, (-0.05, 0.75, 0.262), (0.05, 0.85, 0.30), solid(PLAIN, TAIL_LIGHT), cells=one)
        for s in (-1, 1):                                                                                   # brake levers
            a, b = sorted((s * 0.18, s * 0.31))
            box(m, (a, 0.85, -0.74), (b, 0.89, -0.7), bar, cells=one)
    return m


def wheel(far=False, distant=False):
    """A wheel eleven pixels across: a square-cut tyre, a bright rim inside it, four spokes and a hub."""
    m = Model("block-wheel" + level_tag(far, distant), "The Blocklands' wheel, turning about its origin.")
    T, R, H = (PLAIN, TYRE), (PLAIN, STEEL), (ACCENT, WHITE)
    cells = {}
    if far or distant:           # five squares across
        for i in range(-2, 3):
            for j in range(-2, 3):
                if max(abs(i), abs(j)) == 2 and abs(i) + abs(j) < 4:
                    cells[(i, j)] = T
                elif far and (i == 0 or j == 0):
                    cells[(i, j)] = R
        sprite(m, cells, 0.026, size=11 * PX / 5, edges=False)
        return m
    for i in range(-5, 6):
        for j in range(-5, 6):
            r = math.hypot(i, j)
            if 4.4 < r < 5.6:
                cells[(i, j)] = T
            elif i == 0 or j == 0:
                cells[(i, j)] = R
    cells[(0, 0)] = H
    sprite(m, cells, 0.028)
    return m


def crank(far=False, distant=False):
    """The crank: a chunky chainring and two arms with block pedals, the right one up."""
    m = Model("block-crank" + level_tag(far, distant), "The Blocklands' crank: chainring, arms and pedals.")
    arm = solid(PLAIN, GREY)
    one = {f: (1, 1) for f in FACES}
    if not distant:
        ring = {(i, j): (PLAIN, STEEL if (i, j) != (0, 0) else GREY) for i in range(-1, 2) for j in range(-1, 2)}
        if not far:
            ring |= {(i * a, j * a): (PLAIN, STEEL) for a in (1,) for i, j in ((2, 0), (-2, 0), (0, 2), (0, -2))}
        sprite(m, ring, 0.006, x=0.047, size=PX * 0.8, edges=not far)
    for s in (-1, 1):
        a, b = sorted((s * 0.042, s * 0.08))
        lo, hi = sorted((0, s * 0.19))
        box(m, (a, lo, -0.03), (b, hi, 0.03), arm, cells=one)
        if not (far or distant):
            a, b = sorted((s * 0.05, s * 0.2))
            box(m, (a, s * 0.17 - 0.02, -0.05), (b, s * 0.17 + 0.012, 0.05), solid(PLAIN, STRAP), cells=one)
    return m


def shoe(far=False, distant=False):
    """A shoe, a block five pixels long: the same on both pedals."""
    m = Model("block-shoe" + level_tag(far, distant), "The Blocklands' shoe, its origin on the pedal.")
    L = {"D": (PLAIN, SHOE), "A": (ACCENT, WHITE, 0), "W": (PLAIN, hexc("#e9e4d8"), 0)}
    rows = {"right": ["DDDDD", "DDADD", "WWWWW"], "left": ["DDDDD", "DDADD", "WWWWW"], "front": ["DDD", "DDD", "WWW"],
            "back": ["DDD", "AAA", "WWW"], "top": ["D"], "bottom": ["D"]}
    if far or distant:
        rows = {f: ["D"] for f in FACES}
    box(m, (-0.082, -0.01, -0.12), (0.082, 0.16, 0.2), by_face({f: from_grid(r, L) for f, r in rows.items()}),
        cells={f: (1, 1) if far or distant or f in ("top", "bottom") else (3 if f in ("front", "back") else 5, 3) for f in FACES})
    return m


def rider_models():
    out = []
    for lod in ((False, False), (True, False), (False, True)):
        out += [rider_head(*lod), rider_torso(*lod), bike(*lod), wheel(*lod), crank(*lod), shoe(*lod)]
        for side in (-1, 1):
            out += [rider_upper_arm(side, *lod), rider_forearm(side, *lod), rider_thigh(side, *lod), rider_shin(side, *lod)]
    return out


ATTACH = {
    "helmet": "rider-head", "torso": "rider-torso",
    "shoulder-left": "rider-shoulder-left", "shoulder-right": "rider-shoulder-right",
    "forearm-left": "rider-forearm-left", "forearm-right": "rider-forearm-right",
    "thigh-left": "rider-thigh-left", "thigh-right": "rider-thigh-right",
    "shin-left": "rider-shin-left", "shin-right": "rider-shin-right",
}
GEAR = {"bike": "block-bike", "wheel": "block-wheel", "crank": "block-crank", "shoe": "block-shoe"}

# The skin you ride in on this map (theme.json's youWear): your own, a deep green-teal top over charcoal shorts, with
# cream trim and a coral helmet, socks and bike.
YOU_WEAR = "blocklands-teal"
SKINS = {
    "blocklands-teal": {"name": "Blocklands Teal", "pattern": "solid", "color": "#0c7a6e", "accent": "#f4ead2", "helmet": "#e8835a",
                  "shorts": "#2b2e33", "socks": "#e8835a", "shoes": "#2a2a33", "bike": "#e8835a", "skin": "#e8b98f",
                  "hides": "rider"},
}


# MARK: The villagers (the map's crowd, AGENTS.md "crowds.json")

VPX = PX      # a villager's pixel: 28 of them tall, 1.75 m
CLOTHES, LEGS, HAIR = "clothes", "clothes-legs", "hair"


def vlegend(**own):
    """The villagers' shared picture keys, and a trade's own on top."""
    L = {
        "S": (SKIN, WHITE), "s": (SKIN, (0.84, 0.82, 0.82)), "r": (SKIN, (1.0, 0.74, 0.7), 0),
        "n": (SKIN, (0.78, 0.74, 0.72), 0), "m": (SKIN, (0.55, 0.3, 0.28), 0), "E": (PLAIN, hexc("#271f1b"), 0),
        "H": (HAIR, WHITE), "h": (HAIR, (0.72, 0.72, 0.72)),
        "K": (CLOTHES, WHITE), "k": (CLOTHES, (0.74, 0.74, 0.74)), "q": (CLOTHES, (0.56, 0.56, 0.56), 0),
        "T": (LEGS, WHITE), "t": (LEGS, (0.76, 0.76, 0.76)),
        "B": (PLAIN, hexc("#3b2b20")), "b": (PLAIN, hexc("#4c3424")), "g": (PLAIN, hexc("#d8bc58"), 0),
    }
    L.update(own)
    return L


def vbox(model, lo, hi, faces, legend, mid=False, frame=IDENTITY, skip=(), noise=0.0, seed=0, cell=1.0, chance=0.045, cells=None):
    """A villager's block, `lo`-`hi` in pixels, its faces painted from pictures (`faces[face]`: rows of keys; a face
    left out takes `faces["*"]`; the left side is the right side's picture mirrored unless it has its own)."""
    if model.parts[model.current][0] == "body":       # the pictures' 32 rows (12 of legs, 12 of body, 8 of head) in 28 pixels
        lo, hi = ((q[0], q[1] - 4 if q[1] > 24 else q[1] * 10 / 12, q[2]) for q in (lo, hi))
    pics = {}
    for f in FACES:
        rows = faces.get(f)
        if rows is None and f == "left" and "right" in faces:
            pics[f] = from_grid(faces["right"], legend, mirror=True)
            continue
        rows = rows or faces.get("*") or [r[:1] for r in next(iter(faces.values()))[-1:]]
        pics[f] = from_grid(rows, legend)
    box(model, mul(lo, VPX), mul(hi, VPX), by_face(pics), cell=VPX * (2 if mid else 1) * cell, frame=frame, skip=skip,
        noise=0 if mid else noise, seed=seed, chance=chance, cells=cells)


# A head's pictures: the face and the hair round it, 8 x 8 (rows from the top; the side's left edge at the back).
FACE = ["HHHHHHHH",
        "HSSSSSSH",
        "SSSSSSSS",
        "SSESSESS",
        "SSESSESS",
        "SrSnnSrS",
        "SSSmmSSS",
        "SSSSSSSS"]
SIDE_SHORT = ["HHHHHHHH",
              "HHHHHHHS",
              "HHHHHSSS",
              "HHHHSSSS",
              "HHHSsSSS",
              "HHSSsSSS",
              "HSSSSSSS",
              "SSSSSSSS"]
SIDE_LONG = ["HHHHHHHH",
             "HHHHHHHS",
             "HHHHHSSS",
             "HHHHSSSS",
             "HHHHsSSS",
             "HHHHsSSS",
             "HHHHSSSS",
             "HHHSSSSS"]
BACK_SHORT = ["HHHHHHHH"] * 5 + ["hHHHHHHh", "SSSSSSSS", "SSSSSSSS"]
BACK_LONG = ["HHHHHHHH"] * 7 + ["hHHHHHHh"]
TOP_HAIR = ["HHHHHHHH"] * 8
UNDER = ["ssssssss"] * 8


def rows_of(faces, share, whole):
    """The part of each face's picture between two shares of its height (0 its top, 1 its foot); its top and bottom as
    they are."""
    out = {}
    for f, rows in faces.items():
        if f in ("top", "bottom"):
            out[f] = rows
            continue
        n = len(rows)
        out[f] = rows[round(share[0] * n):round(share[1] * n)] or rows[-1:]
    return out


def villager_core(m, legend, head, body, legs, arm, mid, seed):
    """What every villager is built of: two block legs, a block body, a cube of a head with a flat pixel face, and two
    straight arms, each its own part turning at the shoulder (`arm-left`, `arm-right`) so the crowd can raise and wave
    them."""
    m.light = lambda p, out: ((0.8 if out[1] < -0.5 else 1.0) * (0.95 if abs(out[0]) > 0.5 else 1.0)
                              * (0.82 if p[1] < 0.01 and m.parts[m.current][0] == "body" else 1.0))
    if mid:
        vbox(m, (-4, 0, -2), (4, 12, 2), legs, legend, mid, seed=seed + 1, skip=("top",))
    else:
        for s in (-1, 1):
            half = {f: ([r[:len(r) // 2] if s < 0 else r[len(r) // 2:] for r in rows] if f in ("front", "back", "*") else rows)
                    for f, rows in legs.items()}
            half["back"] = half.get("back", half.get("*"))
            a, b = sorted((s * 0.12, s * 3.95))
            vbox(m, (a, 0, -1.95), (b, 12, 1.95), half, legend, mid, seed=seed + 1, skip=("top",),
                 cells={f: (4, 1) if f == "bottom" else (4, 10) for f in FACES})
    vbox(m, (-4, 12, -2), (4, 24, 2), body, legend, mid, seed=seed + 2, skip=("bottom",), noise=0.05)
    vbox(m, (-4, 24, -4), (4, 32, 4), head, legend, mid, seed=seed + 3, noise=0.05)
    for side, name in ((1, "arm-right"), (-1, "arm-left")):
        m.part(name, (5.6 * side * VPX, 18 * VPX, 0))
        vbox(m, (-1.5, -8, -1.5), (1.5, 1.9, 1.5), arm, legend, mid, seed=seed + 5 + side,
             cells=None if mid else {f: (3, 3) if f in ("top", "bottom") else (3, 10) for f in FACES})
        m.part("body", None)


def apron(rows_body, cols, key, base):
    """A picture with an apron (key) over columns `cols` of rows `rows_body` of `base`."""
    out = []
    for j, r in enumerate(base):
        if j in rows_body:
            r = "".join(key if i in cols else c for i, c in enumerate(r))
        out.append(r)
    return out


def villager_farmer(mid=False):
    """The farmer: a wide straw hat with a red band, dungarees over her shirt, long hair under the hat, boots."""
    m = Model("villager-farmer" + (".mid" if mid else ""), "The Blocklands' farmer: straw hat, dungarees.")
    L = vlegend(Y=(PLAIN, hexc("#dcbc62")), y=(PLAIN, hexc("#b8963e")), R=(PLAIN, hexc("#b8382c"), 0))
    face = ["HHHHHHHH", "HHSSSSHH"] + FACE[2:]
    head = {"front": face, "right": SIDE_LONG, "back": BACK_LONG, "top": TOP_HAIR, "bottom": UNDER}
    shirt = ["KKKKKKKK"] * 12
    body_front = ["KTKKKKTK", "KTKKKKTK", "KTKKKKTK", "KgTTTTgK"] + ["KTTTTTTK"] * 3 + ["KTTqqTTK"] + ["TTTTTTTT"] * 4
    body_back = ["KTKKKKTK"] * 3 + ["KKTKKTKK", "KKKTTKKK"] + ["KTTTTTTK"] * 3 + ["TTTTTTTT"] * 4
    body = {"front": body_front, "back": body_back, "right": ["KKKK"] * 8 + ["TTTT"] * 4, "top": ["KKKKKKKK"] * 4,
            "*": shirt}
    legs = {"*": ["TTTTTTTT"] * 4 + ["TTTtTTTT"] * 6 + ["BBBBBBBB"] * 2, "front": ["TTTtTTTT"] * 10 + ["BBBBBBBB"] * 2,
            "right": ["TTTT"] * 10 + ["BBBB"] * 2, "top": ["TTTTTTTT"], "bottom": ["bbbbbbbb"]}
    arm = {"*": ["KKKK"] * 8 + ["kkkk"] + ["SSSS"] * 3, "top": ["KKKK"], "bottom": ["ssss"]}
    villager_core(m, L, head, body, legs, arm, mid, seed=100)
    # The hat: a brim over the hair, a crown with a red band.
    brim = {"*": ["yyyyyyyyyyyy"], "top": ["YYYYYYYYYYYY", "yyyyyyyyyyyy"] * 6, "bottom": ["yyyyyyyyyyyy"]}
    vbox(m, (-6.5, 31, -6.5), (6.5, 32, 6.5), brim, L, mid, seed=105)
    crown = {"*": ["YyYYyYYy", "YyYYyYYy", "RRRRRRRR"], "top": ["YYYYYYYY", "yyyyyyyy"] * 4, "bottom": ["y"]}
    vbox(m, (-4, 32, -4), (4, 35, 4), crown, L, mid, seed=106, skip=("bottom",))
    return m


def villager_farmhand(mid=False):
    """The farmhand: a brown flat cap, a shirt with its sleeves rolled up, a waistcoat, green wellies, a grin."""
    m = Model("villager-farmhand" + (".mid" if mid else ""), "The Blocklands' farmhand: flat cap, rolled sleeves, wellies.")
    L = vlegend(F=(PLAIN, hexc("#7a5f40")), f=(PLAIN, hexc("#5e4730"), 0), V=(PLAIN, hexc("#4a3b2e")),
                v=(PLAIN, hexc("#3a2e24"), 0), G=(PLAIN, hexc("#2e4a34")), j=(PLAIN, hexc("#24392a")))
    face = ["FFFFFFFF", "HSSSSSSH", "SSSSSSSS", "SSESSESS", "SSESSESS", "SrSnnSrS", "SmSSSSmS", "SSmmmmSS"]
    head = {"front": face, "right": ["FFFFFFFF"] + SIDE_SHORT[1:], "back": ["FFFFFFFF"] + BACK_SHORT[1:],
            "top": ["FfFFfFFf", "FFfFFfFF"] * 4, "bottom": UNDER}
    body = {"front": ["KKKSSKKK", "KVVKKVVK", "KVVKKVVK", "KVVKKVVK", "KVvKKvVK", "KVVKKVVK", "KVVKKVVK", "KVVgVVVK",
                      "KVVVVVVK", "KVVgVVVK", "bbbbbbbb", "KKKKKKKK"],
            "back": ["KKKKKKKK", "KVVVVVVK"] + ["KVVVVVVK"] * 8 + ["bbbbbbbb", "KKKKKKKK"],
            "*": ["KKKK"] * 10 + ["bbbb", "KKKK"], "top": ["KKKKKKKK"] * 4}
    legs = {"*": ["TTTtTTTT"] * 7 + ["GGGGGGGG", "GjGGGGjG", "GGGGGGGG", "GGGGGGGG", "jjjjjjjj"],
            "right": ["TTTT"] * 7 + ["GGGG"] * 5, "bottom": ["jjjjjjjj"]}
    arm = {"*": ["KKKK"] * 3 + ["kkkk"] + ["SSSS"] * 8, "top": ["KKKK"], "bottom": ["ssss"]}
    villager_core(m, L, head, body, legs, arm, mid, seed=200)
    # The cap's peak.
    vbox(m, (-4, 31, -6), (4, 31.6, -4), {"*": ["ffffffff"], "top": ["FFFFFFFF"] * 2}, L, mid, skip=("back",), noise=0)
    return m


def villager_rambler(mid=False):
    """The rambler: a bobble hat, a green gilet over a shirt, a small rucksack with straps, walking trousers and boots."""
    m = Model("villager-rambler" + (".mid" if mid else ""), "The Blocklands' rambler: bobble hat, gilet, rucksack, boots.")
    L = vlegend(Q=(PLAIN, hexc("#2e8a86")), q=(PLAIN, hexc("#226664"), 0), W=(PLAIN, hexc("#efe6d2")),
                V=(PLAIN, hexc("#3d6b45")), v=(PLAIN, hexc("#2c5033"), 0), z=(PLAIN, hexc("#c9c2a8"), 0),
                R=(PLAIN, hexc("#b5532e")), r=(PLAIN, hexc("#8e3e22"), 0), D=(PLAIN, hexc("#2a2622")),
                B=(PLAIN, hexc("#5b3c24")), l=(PLAIN, hexc("#d8c69c"), 0),
                c=(SKIN, (1.0, 0.74, 0.7), 0))
    face = ["QqQqQqQq", "WWWWWWWW", "SSSSSSSS", "SSESSESS", "SSESSESS", "ScSnnScS", "SSSmmSSS", "SSSSSSSS"]
    side = ["QqQqQqQq", "WWWWWWWW", "HHHHHSSS", "HHHHSSSS", "HHHSsSSS", "HHSSsSSS", "HSSSSSSS", "SSSSSSSS"]
    head = {"front": face, "right": side, "back": ["QqQqQqQq", "WWWWWWWW"] + ["HHHHHHHH"] * 4 + ["SSSSSSSS"] * 2,
            "top": ["QqQqQqQq", "qQqQqQqQ"] * 4, "bottom": UNDER}
    body = {"front": ["KKKzzKKK", "VDVVzVDV", "VDVVzVDV", "VDVVzVDV", "VDvVzVDV", "VDVVzVvV", "VDVVzVDV", "VDVVzVDV",
                      "VVVVzVVV", "VvVVzVVV", "DDDDDDDD", "VVVVzVVV"],
            "back": ["KVVVVVVK"] * 10 + ["DDDDDDDD", "VVVVVVVV"],
            "*": ["VVVV"] * 10 + ["DDDD", "VVVV"], "top": ["KVVKKVVK"] * 4}
    legs = {"*": ["TTTtTTTT"] * 4 + ["tTTtTTTt"] + ["TTTtTTTT"] * 4 + ["BlBBBBlB", "BBBBBBBB", "DDDDDDDD"],
            "right": ["TTTT"] * 9 + ["BBBB", "BBBB", "DDDD"], "bottom": ["DDDDDDDD"]}
    arm = {"*": ["KKKK"] * 9 + ["SSSS"] * 3, "top": ["KKKK"], "bottom": ["ssss"]}
    villager_core(m, L, head, body, legs, arm, mid, seed=700)
    # The bobble on the hat, and the rucksack on the back with its flap.
    vbox(m, (-1.2, 32, -1.2), (1.2, 34, 1.2), {"*": ["W", "w"], "top": ["W"]}, dict(L, w=(PLAIN, hexc("#d6ccb4"), 0)), mid,
         skip=("bottom",))
    vbox(m, (-3, 14, 2), (3, 22, 4.5), {"*": ["RRRRRR", "rrrrrr"] + ["RRRRRR"] * 5 + ["rrrrrr"], "back": ["rrrrrr"] + ["RRRRRR"] * 2
                                         + ["RRrrRR"] + ["RRRRRR"] * 3 + ["rrrrrr"], "top": ["rrrrrr"]}, L, mid, skip=("front",))
    return m


def villager_fisher(mid=False):
    """The fisher: a ribbed navy beanie, a beard, a yellow oilskin, tall green boots."""
    m = Model("villager-fisher" + (".mid" if mid else ""), "The Blocklands' fisher: beanie, beard, oilskin, boots.")
    L = vlegend(N=(PLAIN, hexc("#2c3858")), o=(PLAIN, hexc("#3e4c72"), 0), Y=(PLAIN, hexc("#e4b52e")),
                y=(PLAIN, hexc("#b88c1e"), 0), G=(PLAIN, hexc("#2e4a34")), j=(PLAIN, hexc("#24392a")))
    face = ["NoNoNoNo", "NNNNNNNN", "SSSSSSSS", "SSESSESS", "SSESSESS", "HrSnnSrH", "HHHmmHHH", "HHHHHHHH"]
    side = ["NoNoNoNo", "NNNNNNNN", "HHHHSSSS", "HHHHSSSS", "HHHSsSSH", "HHSSsSHH", "HSSSHHHH", "SSSHHHHH"]
    head = {"front": face, "right": side, "back": ["NoNoNoNo", "NNNNNNNN"] + ["HHHHHHHH"] * 4 + ["SSSSSSSS"] * 2,
            "top": ["NoNoNoNo", "oNoNoNoN"] * 4, "bottom": ["HHHHHHHH"] * 3 + ["ssssssss"] * 5}
    body = {"front": ["YYyYYyYY", "YYYyyYYY", "YYYyYYYY", "YyYyYYYY"] + ["YYYyYYYY"] * 3 + ["YyYyYYyY"]
            + ["YYYyYYYY"] * 3 + ["yyyyyyyy"],
            "*": ["YYYYYYYY"] * 11 + ["yyyyyyyy"], "right": ["YYYY"] * 11 + ["yyyy"], "top": ["YYYYYYYY"] * 4}
    legs = {"*": ["TTTtTTTT"] * 4 + ["GGGGGGGG", "GjGGGGjG"] + ["GGGGGGGG"] * 6, "right": ["TTTT"] * 4 + ["GGGG"] * 8,
            "bottom": ["jjjjjjjj"]}
    arm = {"*": ["YYYY"] * 8 + ["yyyy"] + ["SSSS"] * 3, "top": ["YYYY"], "bottom": ["ssss"]}
    villager_core(m, L, head, body, legs, arm, mid, seed=300)
    return m


def villager_smith(mid=False):
    """The smith: hair tied up in a bun, a leather apron with a pocket, sleeves rolled to the elbow, thick gloves."""
    m = Model("villager-smith" + (".mid" if mid else ""), "The Blocklands' smith: leather apron, rolled sleeves, gloves.")
    L = vlegend(A=(PLAIN, hexc("#6d4529")), a=(PLAIN, hexc("#553520"), 0), d=(PLAIN, hexc("#8a5a36"), 0),
                G=(PLAIN, hexc("#4b3423")), u=(SKIN, (0.62, 0.6, 0.6), 0))
    face = ["HHHHHHHH", "HSSSSSSH", "SSSSSSSS", "SSESSESS", "SSESSESS", "SrSnnSuS", "SSSmmSSS", "SSSSSSSS"]
    head = {"front": face, "right": SIDE_SHORT, "back": BACK_SHORT, "top": TOP_HAIR, "bottom": UNDER}
    body = {"front": ["KKAKKAKK", "KKAKKAKK", "KAAAAAAK", "KAAAAAAK", "KAaaaaAK", "KAadaaAK", "KAaaaaAK", "KAAAAAAK",
                      "KAAAAAAK", "KAAAAAAK", "KAAAAAAK", "KAAAAAAK"],
            "back": ["KKAKKAKK", "KKKAAKKK", "KKAKKAKK"] + ["KKKKKKKK"] * 6 + ["AAAAAAAA", "KKKKKKKK", "KKKKKKKK"],
            "*": ["KKKK"] * 9 + ["AAAA"] + ["KKKK"] * 2, "top": ["KKKKKKKK"] * 4}
    legs = {"front": ["TAAAAAAT"] * 7 + ["TTTtTTTT"] * 3 + ["BBBBBBBB"] * 2,
            "*": ["TTTtTTTT"] * 10 + ["BBBBBBBB"] * 2, "right": ["TTTT"] * 10 + ["BBBB"] * 2, "bottom": ["bbbbbbbb"]}
    arm = {"*": ["KKKK"] * 4 + ["kkkk"] + ["SSSS"] * 4 + ["GGGG"] * 3, "top": ["KKKK"], "bottom": ["GGGG"]}
    villager_core(m, L, head, body, legs, arm, mid, seed=400)
    # The bun at the back of the head.
    vbox(m, (-1.5, 28, 4), (1.5, 31, 5.5), {"*": ["HHH", "hHH", "HHh"]}, L, mid, skip=("front",), seed=405)
    return m


def villager_shepherd(mid=False):
    """The shepherd: a tweed flat cap, a beard, a woollen cloak over the shoulders, a crook planted at his side."""
    m = Model("villager-shepherd" + (".mid" if mid else ""), "The Blocklands' shepherd: flat cap, cloak, crook.")
    L = vlegend(F=(PLAIN, hexc("#6e6a58")), f=(PLAIN, hexc("#57533f"), 0), W=(PLAIN, hexc("#e6dcc4")),
                w=(PLAIN, hexc("#cdbf9f"), 0), D=(PLAIN, hexc("#8a6038")), d=(PLAIN, hexc("#6a4826"), 0))
    face = ["FFFFFFFF", "HSSSSSSH", "SSSSSSSS", "SSESSESS", "SSESSESS", "HrSnnSrH", "HHHmmHHH", "HHHHHHHH"]
    side = ["FFFFFFFF", "HHHHHHHS", "HHHHHSSS", "HHHHSSSS", "HHHSsSSH", "HHSSsSHH", "HSSSHHHH", "SSSHHHHH"]
    head = {"front": face, "right": side, "back": ["FFFFFFFF"] + BACK_SHORT[1:], "top": ["FfFFfFFf", "FFfFFfFF"] * 4,
            "bottom": ["HHHHHHHH"] * 3 + ["ssssssss"] * 5}
    cloak = ["WwWWwWWW", "WWWwWWwW", "wWWWWwWW", "WWwWWWWw", "WWWWwWWW", "wwwwwwww"]
    body = {"front": cloak + ["KKKKKKKK"] * 5 + ["bbbbbbbb"], "back": cloak + ["KKKKKKKK"] * 5 + ["bbbbbbbb"],
            "right": ["WwWW", "WWwW", "wWWW", "WWWw", "WwWW", "wwww"] + ["KKKK"] * 5 + ["bbbb"],
            "top": ["WWwWWWwW", "wWWWwWWW", "WWWwWWWw", "WwWWWwWW"]}
    legs = {"*": ["TTTtTTTT"] * 10 + ["BBBBBBBB"] * 2, "right": ["TTTT"] * 10 + ["BBBB"] * 2, "bottom": ["bbbbbbbb"]}
    arm = {"*": ["WWwW", "wWWW", "WWWw", "wwww"] + ["KKKK"] * 5 + ["SSSS"] * 3, "top": ["WwWW"], "bottom": ["ssss"]}
    villager_core(m, L, head, body, legs, arm, mid, seed=500)
    # The cap's peak, out over the brow.
    vbox(m, (-4, 31, -6), (4, 31.6, -4), {"*": ["ffffffff"], "top": ["FFFFFFFF"] * 2}, L, mid, skip=("back",), noise=0)
    # The crook, planted beside his left hand: a staff and its hook.
    vbox(m, (-9.2, 0, -3.4), (-8.4, 31, -2.6), {"*": ["DdDDdDDDdDDDdDDDdDDDdDD"], "top": ["D"], "bottom": ["d"]},
         L, mid, cell=1.0, noise=0, seed=506)
    vbox(m, (-9.2, 31, -3.4), (-6.0, 31.8, -2.6), {"*": ["DDDDd"]}, L, mid, noise=0, skip=("bottom",))
    vbox(m, (-6.8, 29.2, -3.4), (-6.0, 31, -2.6), {"*": ["D", "d"]}, L, mid, noise=0, skip=("top",))
    return m


def villager_woodcutter(mid=False):
    """The woodcutter: a checked shirt, braces, a red headband and a ponytail, sturdy boots."""
    m = Model("villager-woodcutter" + (".mid" if mid else ""), "The Blocklands' woodcutter: checked shirt, braces.")
    L = vlegend(R=(PLAIN, hexc("#b0352a")), D=(PLAIN, hexc("#3e2a1e")))

    def check(w, h, braces=()):
        rows = []
        for j in range(h):
            rows.append("".join("D" if i in braces and not mid else
                                ("q" if (i // 2 + j // 2) % 2 == 0 and not mid else "K") for i in range(w)))
        return rows
    face = ["HHHHHHHH", "RRRRRRRR", "SSSSSSSS", "SSESSESS", "SSESSESS", "SrSnnSrS", "SSSmmSSS", "SSSSSSSS"]
    side = ["HHHHHHHH", "RRRRRRRR"] + SIDE_SHORT[2:]
    head = {"front": face, "right": side, "back": ["HHHHHHHH", "RRRRRRRR"] + ["HHHHHHHH"] * 4 + ["hHHHHHHh", "SSSSSSSS"],
            "top": TOP_HAIR, "bottom": UNDER}
    body = {"front": check(8, 11, braces=(1, 6)) + ["bbbbbbbb"], "back": check(8, 11, braces=(2, 5)) + ["bbbbbbbb"],
            "right": check(4, 11) + ["bbbb"], "top": check(8, 4)}
    legs = {"*": ["TTTtTTTT"] * 9 + ["BBBBBBBB"] * 3, "right": ["TTTT"] * 9 + ["BBBB"] * 3, "bottom": ["bbbbbbbb"]}
    arm = {"*": check(4, 9) + ["SSSS"] * 3, "top": ["qKqK"], "bottom": ["ssss"]}
    villager_core(m, L, head, body, legs, arm, mid, seed=600)
    # The ponytail.
    vbox(m, (-1, 23, 4), (1, 29, 5.2), {"*": ["HHHHHh"], "top": ["H"]}, L, mid, skip=("front",), seed=605)
    return m


VILLAGERS = [villager_farmer, villager_farmhand, villager_rambler, villager_fisher, villager_smith, villager_shepherd,
             villager_woodcutter]
# The crowd draws each spectator from its list evenly: the farmer and the farmhand are listed twice, so the Blocklands' crowd
# is mostly farming folk.
CROWD_WEIGHTS = {"villager-farmer": 2, "villager-farmhand": 2}


def villager_models():
    return [f(mid) for f in VILLAGERS for mid in (False, True)]


# The crowd's colours: shirts, trousers, complexions and hair, drawn for each villager (their trade's own things,
# the hats, aprons, oilskin, gilet and cloak, keep their colours).
CROWD_VARY = {
    "tint": {
        "clothes": ["#b83a2e", "#3d6db5", "#4f8a3c", "#d6a63a", "#7a4a8c", "#e6dece", "#8a5a3a", "#4a4a54", "#c8682a",
                    "#2e6a5a", "#a84a6a"],
        "clothes-legs": ["#3a3a44", "#5a4232", "#2f3d5c", "#6a6a4e", "#8a7a5a", "#4a3a5a", "#2e2e30"],
        "skin": ["#f3d3b3", "#e8b98f", "#d6a074", "#b47c52", "#8c5a3a", "#6a4028", "#4e2e1e"],
        "hair": ["#2a1c14", "#4e3220", "#7a5230", "#c89a52", "#e0c27a", "#a4462a", "#8e8a86", "#d8d6d0", "#1a1a1e"],
    },
}


def crowds_json():
    names = [f(False).name for f in VILLAGERS]
    listed = [n for n in names for _ in range(CROWD_WEIGHTS.get(n, 1))]
    return {"crowds": {"all": {"models": listed, "flags": 0.12, "vary": CROWD_VARY}}}


# MARK: The animals

COAT, MARK = "paint", "accent"     # tints: a copy's coat and its markings (props.json's vary, a scene piece's tint)
LODS = (1.0, 2.5, 5.0)             # pixel size: in full, far, distant


def abox(m, lo, hi, paint, cell, lod=0, skip=(), legend=None, cells=None):
    """An animal's block in metres: `paint` a painter, or pictures by face (as a villager's) with `legend`."""
    if isinstance(paint, dict):
        pics = {}
        for f in FACES:
            rows = paint.get(f)
            if rows is None and f == "left" and "right" in paint:
                pics[f] = from_grid(paint["right"], legend, mirror=True)
                continue
            pics[f] = from_grid(rows or paint.get("*") or ["?"], legend)
        paint = by_face(pics)
    if lod:
        skip = tuple(skip) + ("bottom",)
    # A block of the head (its middle in the model's head region) goes into the part `head`, to dip as it grazes.
    mid = mul(add(lo, hi), 0.5)
    head = m.head if lod == 0 and m.head and all(m.head[0][k] <= mid[k] <= m.head[1][k] for k in range(3)) else None
    if head:
        m.to_part("head", head[2])
    box(m, lo, hi, paint, cell=cell * LODS[lod], skip=skip, cells=cells if lod == 0 else None)
    if head:
        m.to_part("body")


def grazing_head(m, lod, lo, hi, pivot):
    """Gives an animal's full version a `head` part: the blocks whose middles fall between `lo` and `hi`, turning at
    `pivot` (the top of its neck), for life.json's `graze` to dip."""
    if lod == 0:
        m.head = (lo, hi, pivot)


def spots(seed, lo, hi, count, size):
    """Blobs for a coat's markings: ellipsoids round random points in a box, `size` (smallest, largest) metres."""
    rnd = random.Random(seed)
    out = []
    for _ in range(count):
        c = tuple(rnd.uniform(lo[k], hi[k]) for k in range(3))
        r = tuple(rnd.uniform(*size) for _ in range(3))
        out.append((c, r))
    return out


def surface_spots(seed, lo, hi, count, size, faces=("left", "right", "top", "back", "front")):
    """Blobs for a coat's markings centred on a block's faces (so each shows), `size` (smallest, largest) metres."""
    rnd = random.Random(seed)
    out = []
    for _ in range(count):
        f = rnd.choice(faces)
        k, sign, _ = FACES[f]
        c = [rnd.uniform(lo[q], hi[q]) for q in range(3)]
        c[k] = hi[k] if sign > 0 else lo[k]
        out.append((tuple(c), tuple(rnd.uniform(*size) for _ in range(3))))
    return out


def in_spots(p, blobs):
    return any(sum(((p[k] - c[k]) / r[k]) ** 2 for k in range(3)) < 1 for c, r in blobs)


def coat(base, mark=None, blobs=(), under=None, shades=None):
    """A coat painter: `base` with `mark` where the blobs are, `under` on the bottom face, faces shaded by `shades`."""
    shades = shades or {"bottom": 0.8}

    def paint(face, i, j, W, H, p):
        if under is not None and face == "bottom":
            return under
        key = mark if mark is not None and in_spots(p, blobs) else base
        k = shades.get(face, 1.0)
        return (key[0], times(key[1], k)) + tuple(key[2:])
    return paint


def legs4(m, xs, zs, w, d, top, paint, cell, lod):
    if lod == 2:
        for z in zs:
            abox(m, (xs[0] - w / 2, 0, z - d / 2), (xs[1] + w / 2, top, z + d / 2), paint, cell, lod, skip=("top",))
        return
    for x in xs:
        for z in zs:
            abox(m, (x - w / 2, 0, z - d / 2), (x + w / 2, top, z + d / 2), paint, cell, lod, skip=("top",))


def hooved(base, hoof, h, blobs=(), mark=None):
    def paint(face, i, j, W, H, p):
        if p[1] < h:
            return hoof
        return mark if mark is not None and in_spots(p, blobs) else base
    return paint


DARK = (PLAIN, hexc("#2a221c"), 0)
EYE_WHITE = (PLAIN, hexc("#f2ede2"), 0)


def animal_cow(lod=0):
    """A cow, 1.42 m at the withers: a coat (paint) with its own blobs of markings (accent), a pale muzzle, a blaze,
    short horns, an udder. One file makes black-and-white, brown, cream and red cows."""
    m = Model("animal-cow" + ("", ".far", ".distant")[lod], "The Blocklands' cow (coat: paint, markings: accent).")
    grazing_head(m, lod, (-0.5, 1.0, -1.3), (0.5, 1.8, -0.78), (0, 1.32, -0.8))
    c = PX if lod == 0 else 0.1
    P, A = (COAT, WHITE), (MARK, WHITE)
    blobs = surface_spots(71, (-0.4, 0.6, -0.8), (0.4, 1.42, 0.82), 10, (0.16, 0.34)) + \
        spots(72, (-0.3, 1.0, -1.3), (0.3, 1.6, -0.8), 1, (0.2, 0.26))
    hoof = (PLAIN, hexc("#3a2e26"))
    m.light = under(0, 0.6)
    legs4(m, (-0.26, 0.26), (-0.55, 0.6), 0.2, 0.2, 0.62, hooved(P, hoof, 0.1, blobs, A), c, lod)
    hide = coat(P, A, blobs, under=(COAT, (0.82,) * 3))
    m.light = under(0, 0.6)
    abox(m, (-0.4, 0.6, -0.8), (0.4, 1.42, 0.82), hide, c, lod)
    L = {"P": P, "A": A, "M": (PLAIN, hexc("#e8c7b4")), "n": (PLAIN, hexc("#9a6a62"), 0), "E": DARK, "W": EYE_WHITE,
         "p": (COAT, (0.85,) * 3)}
    head = {"front": ["PPAAPP", "PPAAPP", "PPAAPP", "PPAAPP", "MMMMMM", "MnMMnM"],
            "right": ["PPPPP", "PPPPP", "PPPWE", "PPPPP", "PPPPM", "PPPMM"],
            "top": ["PPAAPP"] * 5, "*": ["p"]}
    if lod == 2:
        head = {"front": ["PAP", "MMM"], "*": ["P"]}
    abox(m, (-0.22, 1.02, -1.25), (0.22, 1.52, -0.8), head, c, lod, legend=L,
         cells={"front": (6, 6), "right": (5, 6), "left": (5, 6), "top": (6, 5)})
    if lod == 0:
        abox(m, (-0.14, 0.46, 0.3), (0.14, 0.6, 0.6), solid(PLAIN, hexc("#e6a7a0"), {"bottom": 0.85}), c, lod, skip=("top",))
        for x in (-0.09, 0.09):
            for z in (0.36, 0.54):
                abox(m, (x - 0.025, 0.4, z - 0.025), (x + 0.025, 0.46, z + 0.025), solid(PLAIN, hexc("#cf8a84")), c, lod, skip=("top",))
        # Her muzzle stands out of her face, over a chin; a forelock between the horns.
        abox(m, (-0.17, 1.03, -1.33), (0.17, 1.2, -1.25), {"front": ["MMMM", "nMMn"], "*": ["M"]}, c, lod, legend=L, skip=("back",),
             cells={"front": (6, 3)})
        abox(m, (-0.13, 0.98, -1.29), (0.13, 1.03, -1.0), solid(PLAIN, hexc("#d9b5a2")), c, lod, skip=("top",))
        abox(m, (-0.12, 1.52, -1.2), (0.12, 1.57, -0.9), solid(MARK, WHITE), c, lod, skip=("bottom",))
        horn = solid(PLAIN, hexc("#e6dac0"))
        for s in (-1, 1):
            abox(m, (min(s * 0.13, s * 0.2), 1.52, -1.06), (max(s * 0.13, s * 0.2), 1.58, -0.98), horn, c, lod)
            abox(m, (min(s * 0.2, s * 0.26), 1.54, -1.06), (max(s * 0.2, s * 0.26), 1.66, -0.98),
                 solid(PLAIN, hexc("#cbbb98")), c, lod)
            ear = {"front": ["N"], "*": ["P"]}
            abox(m, (min(s * 0.22, s * 0.36), 1.36, -1.0), (max(s * 0.22, s * 0.36), 1.44, -0.92), ear, c, lod,
                 legend={"N": (PLAIN, hexc("#d99a90")), "P": P})
        abox(m, (-0.04, 0.82, 0.82), (0.04, 1.4, 0.88), solid(COAT, WHITE), c, lod, skip=("front",))
        abox(m, (-0.06, 0.66, 0.8), (0.06, 0.82, 0.9), solid(PLAIN, hexc("#3a2e26")), c, lod)
    return m


def animal_pig(lod=0):
    """A pig, 0.78 m tall: a narrow head under big forward-flopping ears, a round stepped snout with two slits, a curl
    of tail. Coat paint (pink, ginger, black), spots accent."""
    m = Model("animal-pig" + ("", ".far", ".distant")[lod], "The Blocklands' pig (coat: paint, spots: accent).")
    grazing_head(m, lod, (-0.3, 0.35, -0.95), (0.3, 0.8, -0.5), (0, 0.62, -0.5))
    c = PX if lod == 0 else 0.08
    P, A = (COAT, WHITE), (MARK, WHITE)
    blobs = surface_spots(73, (-0.28, 0.28, -0.5), (0.28, 0.78, 0.55), 5, (0.1, 0.18))
    m.light = under(0, 0.28, reach=0.1)
    legs4(m, (-0.17, 0.17), (-0.32, 0.38), 0.14, 0.14, 0.3, hooved(P, (PLAIN, hexc("#4a3a34")), 0.05, blobs, A), c, lod)
    abox(m, (-0.28, 0.28, -0.5), (0.28, 0.78, 0.55), coat(P, A, blobs), c, lod)
    L = {"P": P, "E": DARK, "p": (COAT, (0.86,) * 3), "S": (PLAIN, hexc("#e48f8c")), "s": (PLAIN, hexc("#b8605e"), 0)}
    head = {"front": ["PPPPP", "PEPEP", "PPPPP", "PPPPP", "PPPPP"], "right": ["PPPP", "PPEP", "PPPP", "PPPP"],
            "*": ["p"], "top": ["P"]}
    abox(m, (-0.2, 0.36, -0.82), (0.2, 0.74, -0.5), head, c, lod, legend=L,
         cells={"front": (5, 5), "right": (4, 4), "left": (4, 4)})
    snout = {"front": ["SSSSS", "SsSsS", "SsSsS", "SSSSS"], "*": ["S"]}
    abox(m, (-0.1, 0.44, -0.9), (0.1, 0.55, -0.82), snout, c, lod, legend=L, skip=("back",), cells={"front": (5, 4)})
    if lod == 0:
        abox(m, (-0.075, 0.42, -0.88), (0.075, 0.57, -0.82), solid(PLAIN, hexc("#d98282")), c, lod, skip=("back", "front"))
        for s in (-1, 1):
            abox(m, (min(s * 0.04, s * 0.19), 0.72, -0.78), (max(s * 0.04, s * 0.19), 0.76, -0.58), solid(COAT, WHITE),
                 c, lod)
            abox(m, (min(s * 0.08, s * 0.19), 0.64, -0.84), (max(s * 0.08, s * 0.19), 0.76, -0.78),
                 solid(COAT, (0.9,) * 3), c, lod)
        curl = solid(COAT, (0.92,) * 3)
        abox(m, (-0.025, 0.62, 0.55), (0.025, 0.68, 0.6), curl, c, lod, skip=("front",))
        abox(m, (0.0, 0.66, 0.58), (0.05, 0.72, 0.62), curl, c, lod)
        abox(m, (-0.04, 0.7, 0.58), (0.01, 0.74, 0.61), curl, c, lod)
    return m


def animal_sheep(lod=0):
    """A sheep, 1.0 m tall: a lumpy fleece (paint) with tufts on top and a woolly cap, a face and legs of their own
    colour (accent: dark, brown or white), ears out sideways."""
    m = Model("animal-sheep" + ("", ".far", ".distant")[lod], "The Blocklands' sheep (fleece: paint, face and legs: accent).")
    grazing_head(m, lod, (-0.3, 0.6, -0.8), (0.3, 1.0, -0.44), (0, 0.86, -0.46))
    c = PX if lod == 0 else 0.08
    A = (MARK, WHITE)

    def wool(face, i, j, W, H, p):
        if lod == 2:
            return (COAT, WHITE)
        h = (int(p[0] / 0.16 + 9) * 7 + int(p[1] / 0.16 + 9) * 13 + int(p[2] / 0.16 + 9) * 5) % 5
        k = (0.86, 1.0, 0.93, 1.0, 0.9)[h] * (0.82 if face == "bottom" else 1.0)
        return (COAT, (k, k, k))
    m.light = under(0, 0.38, reach=0.14)
    legs4(m, (-0.18, 0.18), (-0.3, 0.36), 0.09, 0.09, 0.42, hooved(A, (PLAIN, hexc("#2a2420")), 0.05), c, lod)
    abox(m, (-0.36, 0.38, -0.5), (0.36, 0.95, 0.56), wool, c, lod)
    L = {"A": A, "E": (PLAIN, hexc("#c99a3c"), 0), "n": (MARK, (0.55,) * 3, 0), "a": (MARK, (0.85,) * 3), "W": (COAT, WHITE)}
    head = {"front": ["AAAA", "EAAE", "AAAA", "AnnA"], "right": ["AAAA", "AAEA", "AAAA", "AAAa"], "*": ["a"]}
    abox(m, (-0.14, 0.62, -0.78), (0.14, 0.92, -0.46), head, c, lod, legend=L, skip=("back",),
         cells={"front": (4, 4), "right": (4, 4), "left": (4, 4)})
    abox(m, (-0.16, 0.9, -0.72), (0.16, 0.99, -0.44), wool, c, lod)
    if lod == 0:
        for lo, hi in (((-0.25, 0.95, -0.36), (-0.03, 1.03, -0.1)), ((0.04, 0.95, -0.02), (0.28, 1.04, 0.3)),
                       ((-0.22, 0.95, 0.22), (0.08, 1.01, 0.46))):
            abox(m, lo, hi, wool, c, lod, skip=("bottom",))
        # The fleece bulges over its rump and at its chest.
        abox(m, (-0.24, 0.5, 0.55), (0.24, 0.84, 0.63), wool, c, lod, skip=("front",))
        abox(m, (-0.2, 0.44, -0.58), (0.2, 0.7, -0.5), wool, c, lod, skip=("back",))
        abox(m, (-0.1, 0.63, -0.82), (0.1, 0.74, -0.78), {"front": ["AnnA"], "*": ["a"]}, c, lod, legend=L, skip=("back",), cells={"front": (4, 2)})
        for s in (-1, 1):
            abox(m, (min(s * 0.14, s * 0.26), 0.82, -0.66), (max(s * 0.14, s * 0.26), 0.87, -0.58), solid(MARK, WHITE), c, lod)
        abox(m, (-0.05, 0.66, 0.56), (0.05, 0.9, 0.62), wool, c, lod, skip=("front",))
    return m


def animal_hen(lod=0):
    """A hen, 0.5 m to the top of her comb: a plump body and tail (paint, flecked with accent), a red comb and wattle,
    a yellow beak and legs."""
    m = Model("animal-hen" + ("", ".far", ".distant")[lod], "The Blocklands' hen (feathers: paint, flecks: accent).")
    grazing_head(m, lod, (-0.08, 0.28, -0.25), (0.08, 0.55, -0.06), (0, 0.32, -0.1))
    c = 0.03
    P = (COAT, WHITE)
    blobs = spots(79, (-0.13, 0.12, -0.2), (0.13, 0.45, 0.25), 7, (0.025, 0.045))
    yellow, red = solid(PLAIN, hexc("#d9a43a")), solid(PLAIN, hexc("#c7322a"))
    for x in (-0.05, 0.05):
        abox(m, (x - 0.0125, 0.0, 0.005), (x + 0.0125, 0.13, 0.03), yellow, c, lod, skip=("top",))
        if lod == 0:
            abox(m, (x - 0.025, 0.0, -0.04), (x + 0.025, 0.015, 0.03), yellow, c, lod, skip=("bottom",))
    abox(m, (-0.11, 0.12, -0.12), (0.11, 0.32, 0.17), coat(P, (MARK, WHITE), blobs), c, lod)
    abox(m, (-0.06, 0.24, 0.13), (0.06, 0.43, 0.23), coat((COAT, (0.85,) * 3), (MARK, WHITE), blobs), c, lod)
    L = {"P": P, "E": DARK, "p": (COAT, (0.9,) * 3)}
    abox(m, (-0.06, 0.28, -0.19), (0.06, 0.44, -0.07), {"right": ["PPPP", "PPEP", "PPPP", "PPPP"], "*": ["P"]}, c, lod,
         legend=L, cells={"right": (4, 4), "left": (4, 4)})
    abox(m, (-0.02, 0.36, -0.235), (0.02, 0.395, -0.19), solid(PLAIN, hexc("#e0a030")), c, lod, skip=("back",))
    abox(m, (-0.015, 0.44, -0.18), (0.015, 0.49, -0.09), red, c, lod, skip=("bottom",))
    if lod == 0:
        abox(m, (-0.015, 0.49, -0.165), (0.015, 0.515, -0.135), red, c, lod, skip=("bottom",))
        abox(m, (-0.015, 0.31, -0.215), (0.015, 0.36, -0.19), red, c, lod, skip=("top", "back"))
        for q, (y0, y1, z0, z1, x) in enumerate(((0.4, 0.47, 0.2, 0.25, 0.045), (0.33, 0.44, 0.23, 0.27, 0.035), (0.43, 0.5, 0.16, 0.21, 0.025))):
            abox(m, (-x, y0, z0), (x, y1, z1), solid(MARK if q else COAT, (0.9,) * 3), c, lod)
        abox(m, (-0.08, 0.16, -0.15), (0.08, 0.3, -0.12), coat((COAT, (1.0,) * 3), (MARK, WHITE), blobs), c, lod, skip=("back",))
        for x in (-0.05, 0.05):
            for dx in (-0.02, 0.0, 0.02):
                abox(m, (x + dx - 0.006, 0.0, -0.065), (x + dx + 0.006, 0.012, -0.04), yellow, c, lod, skip=("bottom",))
        wing = coat((COAT, (0.8,) * 3), (MARK, (0.9,) * 3), blobs)
        for s in (-1, 1):
            abox(m, (min(s * 0.11, s * 0.14), 0.17, -0.08), (max(s * 0.11, s * 0.14), 0.29, 0.1), wing, c, lod)
            abox(m, (min(s * 0.09, s * 0.12), 0.2, 0.1), (max(s * 0.09, s * 0.12), 0.27, 0.19), wing, c, lod)
    return m


# The wild animals' own colours (the scatter's deer can't be tinted, so the wild ones are drawn in vertex colours).
DEER = {"coat": hexc("#9c5c34"), "shade": hexc("#7e4626"), "belly": hexc("#dcbc92"), "rump": hexc("#efe4d0"),
        "muzzle": hexc("#4a3426"), "antler": hexc("#d9c9a2"), "base": hexc("#8a7656")}


def deer(name, about, stag, lod):
    m = Model(name + ("", ".far", ".distant")[lod], about)
    k = 1.0 if stag else 0.9
    grazing_head(m, lod, (-0.4 * k, 1.33 * k, -1.2 * k), (0.4 * k, 2.4, -0.55 * k), (0, 1.34 * k, -0.62 * k))
    col = dict(DEER)
    if not stag:
        col["coat"], col["shade"] = hexc("#ad7446"), hexc("#8c5a34")
    c = 0.08 * k
    C, S, B, R = (PLAIN, col["coat"]), (PLAIN, col["shade"]), (PLAIN, col["belly"]), (PLAIN, col["rump"])

    def s3(v):
        return tuple(x * k for x in v)

    def legp(face, i, j, W, H, p):
        if p[1] < 0.06 * k:
            return DARK
        return S if p[1] < 0.3 * k else C
    m.light = under(0, 0.75 * k, reach=0.2)
    legs4(m, (-0.13 * k, 0.13 * k), (-0.42 * k, 0.4 * k), 0.09 * k, 0.1 * k, 0.8 * k, legp, c, lod)

    def bodyp(face, i, j, W, H, p):
        if face == "bottom":
            return B
        if face == "back" and p[1] > 0.85 * k and abs(p[0]) < 0.15 * k:
            return R
        if face == "top" and abs(p[0]) < 0.05 * k and lod < 2:
            return S
        if face in ("left", "right") and p[1] < 0.84 * k and lod < 2:
            return B
        return C
    abox(m, s3((-0.2, 0.75, -0.58)), s3((0.2, 1.22, 0.52)), bodyp, c, lod)
    if lod == 0:
        for s in (-1, 1):
            for z in (-0.42, 0.4):  # knees, a hand wider than the leg
                abox(m, s3((min(s * 0.075, s * 0.185), 0.36, z - 0.06)), s3((max(s * 0.075, s * 0.185), 0.45, z + 0.06)), solid(*C), c, lod)
        if stag:  # his mane, hanging under his throat
            abox(m, s3((-0.09, 0.94, -0.86)), s3((0.09, 1.28, -0.8)), solid(*S), c, lod, skip=("back",))
            abox(m, s3((-0.13, 0.9, -0.7)), s3((0.13, 1.0, -0.58)), solid(*S), c, lod, skip=("top",))
    mane = S if stag else C
    abox(m, s3((-0.12, 1.0, -0.8)), s3((0.12, 1.32, -0.48)), solid(*mane), c, lod)
    abox(m, s3((-0.1, 1.32, -0.82)), s3((0.1, 1.55, -0.6)), solid(*C), c, lod)
    L = {"C": C, "E": DARK, "W": EYE_WHITE, "B": B, "M": (PLAIN, col["muzzle"]), "N": DARK}
    head = {"right": ["CCCCC", "CCWEC", "CCCCC", "BBCCC"], "front": ["CCCC", "CCCC", "BCCB"], "*": ["C"]}
    abox(m, s3((-0.11, 1.46, -1.0)), s3((0.11, 1.7, -0.68)), head, c, lod, legend=L,
         cells={"right": (5, 4), "left": (5, 4), "front": (4, 3)})
    abox(m, s3((-0.07, 1.46, -1.12)), s3((0.07, 1.6, -1.0)), {"front": ["MMM", "NNN"], "*": ["M"]}, c, lod, legend=L,
         skip=("back",), cells={"front": (3, 2)})
    if lod == 0 or (lod == 1 and not stag):
        ear = {"front": ["B"], "*": ["C"]}
        ex = (0.24 if stag else 0.27) * k
        for s in (-1, 1):
            abox(m, s3((min(s * 0.1, s * ex / k), 1.6 if stag else 1.62, -0.82)),
                 s3((max(s * 0.1, s * ex / k), 1.68 if stag else 1.74, -0.76)), ear, c, lod, legend=L)
    if lod == 0:
        abox(m, s3((-0.045, 1.0, 0.52)), s3((0.045, 1.16, 0.57)), {"back": ["C", "R"], "*": ["R"]}, c, lod,
             legend={"C": S, "R": R}, skip=("front",))
    if stag:
        an, ab = solid(PLAIN, col["antler"]), solid(PLAIN, col["base"])
        for s in (-1, 1):
            def bx(x0, y0, z0, x1, y1, z1, paint=an):
                abox(m, (min(s * x0, s * x1), y0, z0), (max(s * x0, s * x1), y1, z1), paint, c, lod)
            if lod == 2:
                bx(0.06, 1.7, -0.8, 0.26, 2.15, -0.75)
                continue
            bx(0.04, 1.7, -0.8, 0.09, 1.92, -0.75, ab)
            bx(0.09, 1.88, -0.8, 0.27, 1.93, -0.75)
            bx(0.22, 1.93, -0.8, 0.27, 2.2, -0.75)
            if lod == 0:
                bx(0.13, 1.93, -0.8, 0.17, 2.08, -0.75)
                bx(0.05, 1.78, -0.94, 0.09, 1.82, -0.8)
                bx(0.27, 2.1, -0.8, 0.32, 2.14, -0.75)
    return m


def animal_deer(lod=0):
    """A red deer stag, 1.22 m at the shoulder, with block antlers: the one the ground's own deer become (theme.json
    plants.deer), so drawn in its own colours."""
    return deer("animal-deer", "The Blocklands' stag (red deer, block antlers).", True, lod)


def animal_doe(lod=0):
    """A doe: smaller, lighter, big ears, no antlers."""
    return deer("animal-doe", "The Blocklands' doe.", False, lod)


def animal_fox(lod=0):
    """A fox, 0.42 m at the shoulder: russet, a white chest, cheeks and tail tip, black socks and ear backs."""
    m = Model("animal-fox" + ("", ".far", ".distant")[lod], "The Blocklands' fox.")
    c = 0.04
    O, o, W, K = (PLAIN, hexc("#cf6a2a")), (PLAIN, hexc("#a8521e")), (PLAIN, hexc("#f0e8dc")), (PLAIN, hexc("#2a221e"))
    m.light = under(0, 0.22, reach=0.08)
    legs4(m, (-0.07, 0.07), (-0.22, 0.24), 0.05, 0.05, 0.25, solid(*K), c, lod)

    def bodyp(face, i, j, W_, H_, p):
        if face == "bottom" or (face == "front" and p[1] < 0.34):
            return W
        return o if face == "top" and abs(p[0]) < 0.03 else O
    abox(m, (-0.1, 0.22, -0.3), (0.1, 0.42, 0.32), bodyp, c, lod)
    if lod == 0:  # his ruff
        abox(m, (-0.075, 0.24, -0.34), (0.075, 0.36, -0.3), solid(*W), c, lod, skip=("back",))
    L = {"O": O, "W": W, "E": DARK, "K": K}
    head = {"front": ["OOOOO", "OEOEO", "WOOOW", "WWOWW"], "right": ["OOOOO", "OOOEO", "OOOOW", "WWWWW"],
            "*": ["O"], "bottom": ["W"]}
    abox(m, (-0.1, 0.32, -0.48), (0.1, 0.5, -0.3), head, c, lod, legend=L,
         cells={"front": (5, 4), "right": (5, 4), "left": (5, 4)})
    abox(m, (-0.05, 0.32, -0.6), (0.05, 0.4, -0.48), {"front": ["OKO", "WWW"], "right": ["OOO", "WWW"], "top": ["O"],
                                                      "*": ["W"]}, c, lod, legend=L, skip=("back",),
         cells={"front": (3, 2), "right": (3, 2), "left": (3, 2)})
    for s in (-1, 1):
        abox(m, (min(s * 0.035, s * 0.09), 0.5, -0.41), (max(s * 0.035, s * 0.09), 0.56, -0.36),
             {"back": ["K"], "front": ["W"], "*": ["O"]}, c, lod, legend=L, skip=("bottom",))
        if lod == 0:
            abox(m, (min(s * 0.05, s * 0.075), 0.56, -0.41), (max(s * 0.05, s * 0.075), 0.6, -0.37), solid(*K), c, lod,
                 skip=("bottom",))

    def tailp(face, i, j, W_, H_, p):
        return W if p[2] > 0.62 else O
    if lod:
        abox(m, (-0.07, 0.16, 0.32), (0.07, 0.32, 0.74), tailp, c, lod, skip=("front",))
    else:  # a brush: thin at its root, full in its middle, a white tip
        abox(m, (-0.035, 0.27, 0.31), (0.035, 0.35, 0.4), solid(*o), c, lod, skip=("front",))
        abox(m, (-0.075, 0.18, 0.38), (0.075, 0.34, 0.63), tailp, c, lod)
        abox(m, (-0.05, 0.18, 0.63), (0.05, 0.3, 0.75), solid(*W), c, lod, skip=("front",))
    return m


def animal_boar(lod=0):
    """A wild boar, 0.9 m at the shoulder: a dark bristly coat, a hump and a ridge of bristles, a long snout, tusks."""
    m = Model("animal-boar" + ("", ".far", ".distant")[lod], "The Blocklands' wild boar.")
    grazing_head(m, lod, (-0.3, 0.35, -1.1), (0.3, 0.9, -0.6), (0, 0.66, -0.56))
    c = PX if lod == 0 else 0.08
    C, S, T = (PLAIN, hexc("#4e3d31")), (PLAIN, hexc("#3a2d24")), (PLAIN, hexc("#6e5a48"))

    def bristle(face, i, j, W, H, p):
        if lod == 2:
            return C
        if face == "bottom":
            return S
        if face == "top":
            return T if i % 3 == 1 else C
        return S if j % 3 == 2 else (T if j == 0 else C)
    m.light = under(0, 0.3, reach=0.12)
    legs4(m, (-0.16, 0.16), (-0.36, 0.4), 0.12, 0.12, 0.32, hooved(S, DARK, 0.05), c, lod)
    abox(m, (-0.26, 0.3, -0.55), (0.26, 0.82, 0.6), bristle, c, lod)
    abox(m, (-0.24, 0.82, -0.55), (0.24, 0.92, 0.05), bristle, c, lod, skip=("bottom",))
    if lod:
        abox(m, (-0.05, 0.92, -0.5), (0.05, 0.99, 0.0), solid(*S), c, lod, skip=("bottom",))
    else:  # its ridge of bristles, uneven
        for q, h in enumerate((0.96, 1.0, 0.98, 1.0, 0.97, 0.95)):
            abox(m, (-0.045, 0.92, -0.52 + q * 0.09), (0.045, h, -0.45 + q * 0.09), solid(*(T if q % 2 else S)), c, lod, skip=("bottom",))
    L = {"C": C, "S": S, "E": DARK, "N": (PLAIN, hexc("#8a6a60")), "n": DARK}
    abox(m, (-0.18, 0.36, -0.86), (0.18, 0.78, -0.55), {"front": ["CCCC", "ECCE", "CCCC", "SSSS"],
                                                        "right": ["CCCC", "CCEC", "CCCC", "SSSS"], "*": ["C"]}, c, lod,
         legend=L, cells={"front": (4, 4), "right": (4, 4), "left": (4, 4)})
    abox(m, (-0.1, 0.36, -1.02), (0.1, 0.52, -0.86), {"front": ["NNNN", "NnnN", "NNNN"], "*": ["S"]}, c, lod, legend=L,
         skip=("back",), cells={"front": (4, 3)})
    if lod == 0:
        tusk = solid(PLAIN, hexc("#eee4cc"))
        for s in (-1, 1):
            abox(m, (min(s * 0.1, s * 0.13), 0.46, -0.98), (max(s * 0.1, s * 0.13), 0.56, -0.92), tusk, c, lod)
            abox(m, (min(s * 0.1, s * 0.17), 0.78, -0.66), (max(s * 0.1, s * 0.17), 0.87, -0.61), solid(*S), c, lod)
        abox(m, (-0.02, 0.5, 0.6), (0.02, 0.78, 0.63), solid(*S), c, lod, skip=("front",))
    return m


def animal_squirrel(lod=0):
    """A red squirrel sitting up, 0.26 m to the top of its tail: tufted ears, a cream front, paws held up."""
    m = Model("animal-squirrel" + ("", ".far", ".distant")[lod], "The Blocklands' red squirrel.")
    c = 0.02
    R, r, W = (PLAIN, hexc("#b55a2a")), (PLAIN, hexc("#8e4420")), (PLAIN, hexc("#eedcbc"))
    abox(m, (-0.05, 0.0, -0.02), (0.05, 0.06, 0.07), solid(*R), c, lod)
    abox(m, (-0.04, 0.03, -0.05), (0.04, 0.15, 0.04), by_face({"front": solid(*W)}, solid(*R)), c, lod)
    L = {"R": R, "W": W, "E": DARK}
    abox(m, (-0.035, 0.14, -0.08), (0.035, 0.2, -0.01), {"front": ["RRR", "ERE", "WWW"], "right": ["RRR", "REW", "WWW"],
                                                         "*": ["R"]}, c, lod, legend=L,
         cells={"front": (3, 3), "right": (3, 3), "left": (3, 3)})
    abox(m, (-0.025, 0.09, -0.075), (0.025, 0.11, -0.05), solid(*r), c, lod)
    for s in (-1, 1):
        abox(m, (min(s * 0.012, s * 0.032), 0.2, -0.04), (max(s * 0.012, s * 0.032), 0.235, -0.025), solid(*r), c, lod,
             skip=("bottom",))
    if lod:
        abox(m, (-0.035, 0.02, 0.07), (0.035, 0.22, 0.12), solid(*R), c, lod)
        abox(m, (-0.035, 0.2, 0.0), (0.035, 0.26, 0.12), solid(*r), c, lod)
    else:
        # The tail: up behind its back, over, and curled out at the end, paler down its middle.
        plume = by_face({"back": from_grid(["RwR"], {"R": R, "w": (PLAIN, hexc("#d08a52"))})}, solid(*R))
        abox(m, (-0.02, 0.01, 0.06), (0.02, 0.05, 0.11), solid(*r), c, lod)
        abox(m, (-0.035, 0.03, 0.08), (0.035, 0.14, 0.135), plume, c, lod)
        abox(m, (-0.04, 0.12, 0.065), (0.04, 0.23, 0.125), plume, c, lod)
        abox(m, (-0.035, 0.21, 0.085), (0.035, 0.27, 0.15), plume, c, lod)
        abox(m, (-0.025, 0.22, 0.15), (0.025, 0.255, 0.175), solid(PLAIN, hexc("#d08a52")), c, lod, skip=("front",))
        for s in (-1, 1):
            a, b = sorted((s * 0.018, s * 0.055))
            abox(m, (a, 0.0, -0.075), (b, 0.022, -0.02), solid(*r), c, lod)                        # feet
            a, b = sorted((s * 0.04, s * 0.07))
            abox(m, (a, 0.012, -0.015), (b, 0.075, 0.055), solid(*R), c, lod)                      # haunches
            a, b = sorted((s * 0.034, s * 0.05))
            abox(m, (a, 0.085, -0.055), (b, 0.115, -0.005), solid(*R), c, lod)                     # arms
        abox(m, (-0.018, 0.1, -0.095), (0.018, 0.13, -0.07), solid(PLAIN, hexc("#7a5a34")), c, lod)  # a nut
        abox(m, (-0.012, 0.15, -0.09), (0.012, 0.165, -0.08), solid(*DARK[:2]), c, lod, skip=("back",))
    return m


def animal_rabbit(lod=0):
    """A wild rabbit, 0.31 m to its ear tips: brown-grey, a pale belly, tall ears pink inside, a white scut."""
    m = Model("animal-rabbit" + ("", ".far", ".distant")[lod], "The Blocklands' rabbit.")
    grazing_head(m, lod, (-0.1, 0.09, -0.15), (0.1, 0.35, -0.03), (0, 0.13, -0.05))
    c = 0.025
    G, g, W = (PLAIN, hexc("#8c7458")), (PLAIN, hexc("#6e5a44")), (PLAIN, hexc("#ebe0cc"))
    abox(m, (-0.07, 0.0, -0.06), (0.07, 0.13, 0.13), by_face({"bottom": solid(*W), "top": solid(*g)}, solid(*G)), c, lod)
    if lod:
        abox(m, (-0.05, 0.0, -0.1), (0.05, 0.04, -0.06), solid(*G), c, lod, skip=("back",))
    else:
        for s in (-1, 1):
            a, b = sorted((s * 0.012, s * 0.05))
            abox(m, (a, 0.0, -0.115), (b, 0.022, -0.05), solid(*W), c, lod)                       # forepaws
            abox(m, (a, 0.02, -0.095), (b, 0.09, -0.055), solid(*G), c, lod, skip=("bottom",))     # forelegs
            a, b = sorted((s * 0.045, s * 0.095))
            abox(m, (a, 0.014, 0.0), (b, 0.1, 0.12), solid(*G), c, lod)                            # haunches
            a, b = sorted((s * 0.035, s * 0.08))
            abox(m, (a, 0.0, -0.045), (b, 0.02, 0.09), solid(*W), c, lod)                          # hind feet
        abox(m, (-0.045, 0.06, -0.085), (0.045, 0.1, -0.06), solid(*W), c, lod, skip=("back",))
    L = {"G": G, "E": DARK, "W": W, "N": (PLAIN, hexc("#c99590"))}
    abox(m, (-0.055, 0.09, -0.14), (0.055, 0.19, -0.04), {"front": ["GGGG", "EGGE", "GNNG", "WWWW"],
                                                          "right": ["GGGG", "GGEG", "GGGG", "WWWW"], "*": ["G"]}, c, lod,
         legend=L, cells={"front": (4, 4), "right": (4, 4), "left": (4, 4)})
    for s in (-1, 1):
        abox(m, (min(s * 0.01, s * 0.035), 0.19, -0.085), (max(s * 0.01, s * 0.035), 0.31, -0.06),
             {"front": ["N"], "*": ["G"]}, c, lod, legend=L, skip=("bottom",))
    abox(m, (-0.03, 0.04, 0.13), (0.03, 0.09, 0.16), solid(PLAIN, hexc("#f4f0e8")), c, lod, skip=("front",))
    return m


def animal_dog(lod=0):
    """A sheepdog, 0.54 m at the shoulder: a coat (paint) with white markings (accent: blaze, ruff, socks, tail tip),
    a red collar, ears half up."""
    m = Model("animal-dog" + ("", ".far", ".distant")[lod], "The Blocklands' sheepdog (coat: paint, markings: accent).")
    c = 0.04
    P, A = (COAT, WHITE), (MARK, WHITE)
    m.light = under(0, 0.28, reach=0.09)
    legs4(m, (-0.08, 0.08), (-0.2, 0.24), 0.07, 0.07, 0.3, hooved(P, A, 0.14), c, lod)
    if lod == 0:
        for s in (-1, 1):
            for z in (-0.2, 0.24):
                abox(m, (s * 0.08 - 0.038, 0, z - 0.06), (s * 0.08 + 0.038, 0.04, z - 0.03), solid(*A), c, lod, skip=("back",))
        abox(m, (-0.022, 0.455, -0.615), (0.022, 0.48, -0.55), solid(PLAIN, hexc("#d8706c")), c, lod)  # his tongue
    abox(m, (-0.12, 0.28, -0.3), (0.12, 0.54, 0.34), by_face({"bottom": solid(*A)}, solid(*P)), c, lod)
    abox(m, (-0.15, 0.36, -0.35), (0.15, 0.58, -0.23), {"front": ["RRRRRR", "AAAAAA", "AAAAAA", "AAAAAA"],
                                                       "right": ["RRR", "PAA", "PAA", "AAA"], "*": ["A"],
                                                       "top": ["P"]}, c, lod,
         legend={"R": (PLAIN, hexc("#c0302a")), "A": A, "P": P}, cells={"front": (6, 4), "right": (3, 4), "left": (3, 4)})
    L = {"P": P, "A": A, "E": DARK, "K": DARK}
    abox(m, (-0.1, 0.48, -0.5), (0.1, 0.68, -0.3), {"front": ["PPAPP", "PEAEP", "PPAPP", "PAAAP"],
                                                    "right": ["PPPPP", "PPPEP", "PPPPP", "PPPPA"], "*": ["P"],
                                                    "top": ["PPAPP"]}, c, lod, legend=L,
         cells={"front": (5, 4), "right": (5, 4), "left": (5, 4), "top": (5, 5)})
    abox(m, (-0.055, 0.48, -0.62), (0.055, 0.57, -0.5), {"front": ["AKA", "AAA"], "*": ["A"]}, c, lod, legend=L,
         skip=("back",), cells={"front": (3, 2)})
    for s in (-1, 1):
        abox(m, (min(s * 0.045, s * 0.1), 0.68, -0.43), (max(s * 0.045, s * 0.1), 0.74, -0.36), solid(*P), c, lod,
             skip=("bottom",))
        if lod == 0:
            abox(m, (min(s * 0.05, s * 0.095), 0.71, -0.46), (max(s * 0.05, s * 0.095), 0.74, -0.43),
                 solid(COAT, (0.85,) * 3), c, lod)
    if lod:
        abox(m, (-0.03, 0.26, 0.34), (0.03, 0.5, 0.4), hooved(P, A, 0.34), c, lod, skip=("front",))
    else:  # a feathered tail, down and curling out
        abox(m, (-0.03, 0.38, 0.33), (0.03, 0.5, 0.39), solid(*P), c, lod, skip=("front",))
        abox(m, (-0.04, 0.26, 0.36), (0.04, 0.42, 0.42), solid(*P), c, lod)
        abox(m, (-0.03, 0.25, 0.41), (0.03, 0.33, 0.47), solid(*A), c, lod)
    return m


def animal_dog_small(lod=0):
    """A small wiry terrier, 0.42 m to its ears: a coat (paint) with a saddle (accent), a beard, a perky tail."""
    m = Model("animal-dog-small" + ("", ".far", ".distant")[lod], "The Blocklands' terrier (coat: paint, saddle: accent).")
    c = 0.03
    P, A = (COAT, WHITE), (MARK, WHITE)
    m.light = under(0, 0.14, reach=0.05)
    legs4(m, (-0.055, 0.055), (-0.12, 0.14), 0.05, 0.05, 0.16, solid(*P), c, lod)
    if lod == 0:
        for s in (-1, 1):
            for z in (-0.12, 0.14):
                abox(m, (s * 0.055 - 0.028, 0, z - 0.045), (s * 0.055 + 0.028, 0.03, z - 0.02), solid(COAT, (0.9,) * 3), c, lod, skip=("back",))
            a, b = sorted((s * 0.045, s * 0.08))
            abox(m, (a, 0.42, -0.27), (b, 0.45, -0.22), solid(MARK, WHITE), c, lod, skip=("bottom",))
            abox(m, (a, 0.33, -0.34), (b, 0.36, -0.3), solid(COAT, (0.9,) * 3), c, lod)       # eyebrows and beard
        abox(m, (-0.082, 0.24, -0.19), (0.082, 0.27, -0.155), solid(PLAIN, hexc("#2f6db0")), c, lod)  # his collar
        abox(m, (-0.035, 0.235, -0.385), (0.035, 0.256, -0.33), solid(COAT, (0.7,) * 3), c, lod)

    def bodyp(face, i, j, W, H, p):
        if face == "bottom":
            return (COAT, (0.8,) * 3)
        if p[1] > 0.245 and -0.12 < p[2] < 0.16 and face != "front":
            return A
        return P
    abox(m, (-0.08, 0.14, -0.18), (0.08, 0.3, 0.2), bodyp, c, lod)
    L = {"P": P, "E": DARK, "b": (COAT, (0.78,) * 3)}
    abox(m, (-0.07, 0.26, -0.32), (0.07, 0.4, -0.17), {"front": ["PPPP", "EPPE", "PPPP"], "right": ["PPPP", "PPEP", "PPPP"],
                                                      "*": ["P"]}, c, lod, legend=L,
         cells={"front": (4, 3), "right": (4, 3), "left": (4, 3)})
    abox(m, (-0.045, 0.255, -0.4), (0.045, 0.33, -0.32), {"front": ["bKb", "bbb"], "*": ["b"], "top": ["P"]}, c, lod,
         legend={"b": (COAT, (0.78,) * 3), "K": DARK, "P": P}, skip=("back",), cells={"front": (3, 2)})
    for s in (-1, 1):
        abox(m, (min(s * 0.04, s * 0.075), 0.39, -0.28), (max(s * 0.04, s * 0.075), 0.42, -0.21), solid(*A), c, lod)
    abox(m, (-0.015, 0.28, 0.17), (0.015, 0.41, 0.2), solid(*P), c, lod, skip=("bottom",))
    return m


ANIMALS = [
    # (maker, where, count, the scatter's deer, the copies' colours (vary), default colours (materials), placing)
    (animal_cow, "meadow", [3, 6], False,
     {"paint": ["#f2eee6", "#8a5634", "#e2cfa6", "#2c2724", "#a5532c"], "accent": ["#2c2724", "#f2eee6", "#6a4028"]},
     {"paint": "#f2eee6", "accent": "#2c2724"},
     "herds of 3-6 in the meadows and the fields by the farms, 45-260 m off the road; 4-6 herds a lap"),
    (animal_sheep, "meadow", [5, 9], False,
     {"paint": ["#ece6d6", "#f4f0e6", "#ddd3bf", "#5a4a3e", "#8e8a84"], "accent": ["#2a2422", "#ece6d6", "#6a4a36"]},
     {"paint": "#ece6d6", "accent": "#2a2422"},
     "flocks of 5-9 on the higher meadows (Greenstep, under the Stacks) and the hillsides; the odd black one"),
    (animal_pig, "farm", [2, 3], False,
     {"paint": ["#efb8ab", "#e8a898", "#3a302e", "#b8683a"], "accent": ["#3a302e", "#efb8ab", "#e8a898"]},
     {"paint": "#efb8ab", "accent": "#3a302e"},
     "2-3 in a farmyard pen beside a cottage; not every farm"),
    (animal_hen, "farm", [3, 6], False,
     {"paint": ["#a8642e", "#f0ead8", "#2a2a2e", "#c88a3a", "#7a3a1e"], "accent": ["#4a2a18", "#2a2a2e", "#d8c8a8"]},
     {"paint": "#a8642e", "accent": "#4a2a18"},
     "3-6 scattered round each farmyard and the hamlet's green, a metre or two apart"),
    (animal_dog, "farm", [1, 1], False,
     {"paint": ["#2a2624", "#7a4a2a", "#c88a4a", "#5a5a5e"], "accent": ["#f2eee6"]},
     {"paint": "#2a2624", "accent": "#f2eee6"},
     "one at a farm gate facing the road, or with a flock on the meadow"),
    (animal_dog_small, "village", [1, 2], False,
     {"paint": ["#d8c0a0", "#f0ece4", "#8a8680", "#b8844c"], "accent": ["#3a3430", "#8a5a34", "#f0ece4"]},
     {"paint": "#d8c0a0", "accent": "#3a3430"},
     "one or two in the hamlet's lane and by the jetties, alone"),
    (animal_rabbit, "fields", [2, 4], False, None, None,
     "small groups of 2-4 at the field edges and on the verges' far side, 20-80 m off the road"),
    (animal_deer, "forest-edge", [1, 1], True, None, None,
     "the ground's own deer become this stag (theme.json plants.deer); also one alone at a woods' edge"),
    (animal_doe, "forest-edge", [2, 3], False, None, None,
     "2-3 together at the edge of Cubewood and the clearings, near a stag"),
    (animal_fox, "forest-edge", [1, 1], False, None, None,
     "one alone at a woods' edge or a field corner"),
    (animal_boar, "forest-edge", [1, 3], False, None, None,
     "1-3 in the woods, a sounder well back from the road"),
    (animal_squirrel, "forest-edge", [1, 2], False, None, None,
     "one or two at the foot of trees by the road through Cubewood (they're small: 15-40 m off the road to be seen)"),
]


def animal_models():
    out = []
    for maker, *_ in ANIMALS:
        out += [maker(0), maker(1)]
        if maker in (animal_deer, animal_doe):
            out.append(maker(2))
    return out


# MARK: What make_map.py asks for

PREFIXES = ("rider-", "villager-", "animal-")


def all_models():
    return rider_models() + villager_models() + animal_models()


def make(folder=FOLDER):
    """Writes every model of ours into the map's models/ (and takes away any of ours this script no longer makes)."""
    os.makedirs(os.path.join(folder, "models"), exist_ok=True)
    made = set()
    for m in all_models():
        m.write(folder)
        made.add(m.name + ".obj")
    for f in os.listdir(os.path.join(folder, "models")):
        if f.startswith(PREFIXES) and f.endswith(".obj") and f not in made:
            os.remove(os.path.join(folder, "models", f))


def animals():
    """The animals for make_map.py to place: each one's model, kind, size [w, h, l] (metres), where it belongs, how
    many together, whether it's the one the ground's deer become, the colours its copies vary in, and how to place it."""
    out = []
    for maker, where, count, is_deer, vary, _, placing in ANIMALS:
        m = maker(0)
        w, h, l = m.size()
        a = {"model": m.name, "kind": m.name[len("animal-"):], "size": [w, h, l], "where": where, "count": count,
             "placing": placing}
        if is_deer:
            a["deer"] = True
        if vary:
            a["vary"] = {"tint": vary}
        out.append(a)
    return out


def materials():
    """Default colours for the animals' tints (when a copy is placed without its own: a scene piece or a single
    placement), and the plain material our untinted faces use (vertex colours as they are)."""
    out = {PLAIN: {"color": "#ffffff"}}
    for maker, *_rest in ANIMALS:
        defaults = _rest[4]
        if defaults:
            name = maker(0).name
            for tint, colour in defaults.items():
                out[f"{name}/{tint}"] = {"color": colour}
    return out


# How each grazing animal wanders (life.json's `moving`, `graze`): metres round where it stands, its pace (metres a
# second), how long it stands between walks ([least, most] seconds) and how far its head dips to graze (degrees). The
# farmyard's pigs and hens keep to a small circle so they stay in their yard.
GRAZING = {
    "animal-cow": {"radius": 5, "pace": 0.4, "pause": [10, 40], "dip": 50},
    "animal-sheep": {"radius": 4, "pace": 0.35, "pause": [8, 30], "dip": 45},
    "animal-pig": {"radius": 2, "pace": 0.3, "pause": [6, 20], "dip": 35},
    "animal-hen": {"radius": 1.5, "pace": 0.3, "pause": [2, 8], "dip": 60},
    "animal-deer": {"radius": 4, "pace": 0.5, "pause": [8, 25], "dip": 55},
    "animal-doe": {"radius": 4, "pace": 0.5, "pause": [8, 25], "dip": 55},
    "animal-boar": {"radius": 3, "pace": 0.4, "pause": [6, 18], "dip": 40},
    "animal-rabbit": {"radius": 1.5, "pace": 0.6, "pause": [4, 14], "dip": 30},
}

# What every skin of the map takes as well as its armour: the armour stands in for Bikar's rider (`hides`), so nothing
# of it shows under the blocks, and the blocks' own bike and shoes for his.
SKIN_FIELDS = {"hides": "rider", "gear": dict(GEAR)}


def parts():
    return {
        "attach": dict(ATTACH),
        "skin": dict(SKIN_FIELDS),
        "skins": {name: dict(skin) for name, skin in SKINS.items()},
        "crowds": crowds_json(),
        "youWear": YOU_WEAR,
        "materials": materials(),
        "animals": animals(),
        "moving": [{"model": name, "graze": dict(g)} for name, g in GRAZING.items()],
    }


def report():
    worn = {}
    for m in rider_models():
        worn[m.name] = m.triangles()
    full = sum(worn.get(v, 0) for v in ATTACH.values())
    far = sum(worn.get(v + ".far", 0) for v in ATTACH.values())
    distant = sum(worn.get(v + ".distant", 0) for v in ATTACH.values())
    for lod, most in (("", 2000), (".far", 400), (".distant", 160)):
        gear = sum(worn[v + lod] * (2 if k in ("wheel", "shoe") else 1) for k, v in GEAR.items())
        print(f"rider gear{lod}: {gear} triangles (at most {most:,})")
    print(f"rider armour as worn: {full} triangles in full (at most 2,500), {far} far (at most 500), {distant} distant (at most 250)")
    for m in all_models():
        print(f"  {m.name:28s} {m.triangles():5d}  {m.size()}")


if __name__ == "__main__":
    folder = sys.argv[1] if len(sys.argv) > 1 else FOLDER
    make(folder)
    report()
