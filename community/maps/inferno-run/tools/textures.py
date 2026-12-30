"""Inferno Run's textures (version 3): chunky pixel art at 64 and 128 px, drawn here pixel by pixel. Nothing is
copied or traced from anywhere: every panel, rune, crate marking and skyline is made up for Bikar, in the general
look of 90s shooters (hard pixels, a small palette), never any game's own pictures. Each tiles: what runs off one edge
comes back on the other. Run make_scenery.py to write them.

Two countries: the outpost (a techbase on a grey-ochre waste: plate, computer walls, light panels, hazard stripes,
crates, drums, grating, slime) and Hell (red rock, brimstone, cracked earth, scorched brick, bone-white stone with
runes of our own, iron bars, lava), and a skyline for each."""

import math

from kit import Canvas, mix, rng, shade


def value_noise(size, cells, seed):
    """Smooth noise that tiles: a `cells` x `cells` grid of random values, blended (wraps at the edges)."""
    r = rng(seed)
    g = [[r.random() for _ in range(cells)] for _ in range(cells)]

    def at(x, y):
        fx, fy = x / size * cells, y / size * cells
        x0, y0 = int(math.floor(fx)) % cells, int(math.floor(fy)) % cells
        x1, y1 = (x0 + 1) % cells, (y0 + 1) % cells
        tx, ty = fx - math.floor(fx), fy - math.floor(fy)
        tx, ty = tx * tx * (3 - 2 * tx), ty * ty * (3 - 2 * ty)
        a = g[y0][x0] + (g[y0][x1] - g[y0][x0]) * tx
        b = g[y1][x0] + (g[y1][x1] - g[y1][x0]) * tx
        return a + (b - a) * ty

    return at


def cells(size, points, seed):
    """A tiling Voronoi: for each pixel, (distance to the edge between its two nearest cells, its cell's number)."""
    r = rng(seed)
    pts = [(r.random() * size, r.random() * size) for _ in range(points)]
    out = {}
    for y in range(size):
        for x in range(size):
            ds = []
            for i, (px, py) in enumerate(pts):
                dx = min(abs(x - px), size - abs(x - px))
                dy = min(abs(y - py), size - abs(y - py))
                ds.append((dx * dx + dy * dy, i))
            ds.sort()
            out[(x, y)] = (math.sqrt(ds[1][0]) - math.sqrt(ds[0][0]), ds[0][1])
    return out


def grain(c, r, amount, seed_noise=None, k=(0.82, 0.3)):
    """Per-pixel jitter and a broad grime over the whole canvas."""
    s = c.size
    for y in range(s):
        for x in range(s):
            px = shade(c.get(x, y), 1 + r.uniform(-amount, amount))
            if seed_noise:
                px = shade(px, k[0] + k[1] * seed_noise(x, y))
            c.set(x, y, (px[0], px[1], px[2], c.get(x, y)[3]))


def bevel_rect(c, x0, y0, w, h, base, hi=1.25, lo=0.62, edge=None):
    """A raised rectangle: lit top and left, shaded bottom and right, a dark line round it if `edge`."""
    for y in range(h):
        for x in range(w):
            px = base
            if edge and (x == 0 or y == 0 or x == w - 1 or y == h - 1):
                px = edge
            elif y <= 1 or x <= 1:
                px = shade(base, hi)
            elif y >= h - 2 or x >= w - 2:
                px = shade(base, lo)
            c.set(x0 + x, y0 + y, px)


def rivet(c, x, y):
    c.set(x, y, (196, 192, 182, 255))
    c.set(x + 1, y, (120, 116, 108, 255))
    c.set(x, y + 1, (120, 116, 108, 255))
    c.set(x + 1, y + 1, (34, 32, 30, 255))


# A 3 x 5 pixel stencil font for the outpost's markings (letters and digits only; the words are our own).
FONT = {
    "0": "111101101101111", "1": "010110010010111", "2": "111001111100111", "3": "111001011001111",
    "4": "101101111001001", "5": "111100111001111", "6": "111100111101111", "7": "111001010010010",
    "8": "111101111101111", "9": "111101111001111", "A": "111101111101101", "B": "110101110101110",
    "C": "111100100100111", "D": "110101101101110", "E": "111100110100111", "F": "111100110100100",
    "G": "111100101101111", "H": "101101111101101", "I": "111010010010111", "K": "101110100110101",
    "L": "100100100100111", "M": "101111111101101", "N": "111101101101101", "O": "111101101101111",
    "P": "111101111100100", "R": "111101110101101", "S": "111100111001111", "T": "111010010010010",
    "U": "101101101101111", "V": "101101101101010", "W": "101101111111101", "X": "101101010101101",
    "Y": "101101010010010", "-": "000000111000000", " ": "000000000000000", ".": "000000000000010",
}


def stencil(c, x, y, text, colour, scale=1):
    for ch in text:
        g = FONT.get(ch, FONT[" "])
        for j in range(5):
            for i in range(3):
                if g[j * 3 + i] == "1":
                    c.rect(x + i * scale, y + j * scale, scale, scale, colour)
        x += 4 * scale


# MARK: The outpost

def steel_plate(path):
    """The base's walls: riveted steel plates of a grey-olive steel, in courses of different heights, rivets along
    every seam, a weld bead, rust running from the odd rivet."""
    s, r = 64, rng(201)
    c = Canvas(s)
    grime = value_noise(s, 4, 202)
    steel = [(104, 104, 96, 255), (96, 98, 92, 255), (112, 110, 100, 255), (90, 92, 88, 255)]
    # Courses: top 0-23, middle 24-43, bottom 44-63; seams at different places in each.
    courses = [(0, 24, [0, 36]), (24, 20, [12, 44]), (44, 20, [0, 26, 50])]
    for (y0, h, xs) in courses:
        for k, x0 in enumerate(xs):
            x1 = xs[k + 1] if k + 1 < len(xs) else xs[0] + s
            base = steel[r.randrange(len(steel))]
            for y in range(h):
                for x in range(x0, x1):
                    px = shade(base, 1 + r.uniform(-0.05, 0.05))
                    # Brushed: faint streaks along the plate.
                    if (y * 7 + x // 9) % 11 == 0:
                        px = shade(px, 1.06)
                    if y == 0 or x == x0:
                        px = (26, 26, 24, 255)
                    elif y == 1 or x == x0 + 1:
                        px = shade(px, 1.3)
                    elif y == h - 1 or x == x1 - 1:
                        px = shade(px, 0.6)
                    c.set(x, y0 + y, px)
            # Rivets a few pixels in from each edge.
            for x in range(x0 + 3, x1 - 2, 6):
                rivet(c, x, y0 + 3)
                rivet(c, x, y0 + h - 4)
    # A weld bead across the middle course.
    for x in range(14, 42):
        y = 34 + (1 if x % 4 < 2 else 0)
        c.set(x, y, (140, 134, 120, 255))
        c.set(x, y + 1, (60, 58, 52, 255))
    grain(c, r, 0.03, grime, (0.82, 0.3))
    # Rust run from a few rivets.
    for (x, y) in ((39, 7), (17, 27), (29, 47)):
        for k in range(r.randrange(5, 11)):
            c.set(x, y + 2 + k, mix(c.get(x, y + 2 + k), (120, 62, 30, 255), 0.6 - k * 0.04))
    c.save(path)


def computer_wall(path):
    """A computer bank: a dark steel cabinet with two screens (dark glass with a green bevel: the glow comes from the
    monitor faces set into them), a strip of lamps, a grid of keys, a vent and a label plate. 4 m across, 4 m high."""
    s, r = 64, rng(211)
    c = Canvas(s, (54, 56, 60, 255))
    bevel_rect(c, 0, 0, 64, 64, (58, 60, 66, 255), edge=(18, 18, 20, 255))
    # Two screen bays (their glass: monitor.png is drawn over them).
    for x0 in (5, 35):
        bevel_rect(c, x0, 6, 24, 18, (30, 32, 34, 255), hi=0.5, lo=1.5)
        c.rect(x0 + 2, 8, 20, 14, (8, 22, 12, 255))
    # A strip of lamps: red, green, amber, in a dark channel.
    c.rect(4, 28, 56, 5, (14, 14, 16, 255))
    for k, x in enumerate(range(6, 58, 4)):
        col = [(220, 40, 30, 255), (60, 220, 90, 255), (240, 170, 30, 255), (60, 220, 90, 255)][(k * 7 + k // 3) % 4]
        c.rect(x, 29, 2, 2, col)
        c.set(x, 29, shade(col, 1.3))
    # Keys: a grid of small raised keys.
    for j in range(3):
        for i in range(7):
            bevel_rect(c, 6 + i * 4, 37 + j * 4, 3, 3, (90, 92, 98, 255), hi=1.3, lo=0.7)
    # A vent: slots.
    for j in range(5):
        c.rect(38, 37 + j * 3, 20, 1, (16, 16, 18, 255))
        c.rect(38, 38 + j * 3, 20, 1, (84, 86, 92, 255))
    # A label plate, "DECK 7", and hazard ticks at the foot.
    c.rect(6, 52, 22, 7, (176, 170, 150, 255))
    stencil(c, 8, 53, "DK-7", (30, 28, 26, 255))
    for x in range(34, 60):
        for y in range(54, 60):
            c.set(x, y, (230, 176, 30, 255) if ((x + y) // 3) % 2 == 0 else (26, 24, 22, 255))
    grain(c, r, 0.03)
    c.save(path)


def monitor(path):
    """The screens' glass, lit (it glows): green readouts, a scrolling graph and an amber warning line on black."""
    s, r = 64, rng(221)
    c = Canvas(s, (4, 12, 6, 255))
    # Left half: text lines; right half: a graph and bars.
    for row in range(3, 60, 4):
        x = 2
        while x < 30:
            w = r.randrange(2, 6)
            if r.random() < 0.78:
                col = (70, 236, 120, 255) if r.random() < 0.85 else (240, 200, 60, 255)
                c.rect(x, row, w, 2, col)
            x += w + 1
    c.rect(32, 0, 1, 64, (14, 40, 20, 255))
    y = 30.0
    for x in range(35, 62):
        y = max(6, min(28, y + r.uniform(-3, 3)))
        c.rect(x, int(y), 1, 30 - int(y), (24, 90, 44, 255))
        c.set(x, int(y), (120, 255, 160, 255))
    for i in range(6):
        h = r.randrange(6, 26)
        c.rect(36 + i * 4, 60 - h, 3, h, (90, 255, 150, 255) if h < 20 else (255, 120, 50, 255))
    for x in range(0, 64):
        if x % 2 == 0:
            for y in range(0, 64, 2):
                c.set(x, y, shade(c.get(x, y), 0.88))
    c.save(path)


def hazard(path):
    """Hazard stripes: amber and black on the diagonal, chipped down to bare steel, between rails."""
    s, r = 64, rng(231)
    c = Canvas(s)
    grime = value_noise(s, 4, 232)
    for y in range(s):
        for x in range(s):
            amber = ((x + y) // 8) % 2 == 0
            px = (236, 174, 26, 255) if amber else (30, 27, 24, 255)
            if r.random() < 0.035:
                px = (120, 118, 110, 255)
            c.set(x, y, px)
    for y in (0, 1, 62, 63):
        for x in range(s):
            c.set(x, y, (70, 70, 66, 255) if y in (1, 62) else (22, 22, 20, 255))
    grain(c, r, 0.05, grime, (0.8, 0.3))
    c.save(path)


def light_panel(path):
    """A ceiling light: four frosted cells in a dark grid (it glows: the frame stays dark)."""
    s = 64
    c = Canvas(s, (20, 20, 22, 255))
    for (x0, y0) in ((3, 3), (34, 3), (3, 34), (34, 34)):
        for y in range(27):
            for x in range(27):
                t = abs(x - 13) / 13 + abs(y - 13) / 13
                px = mix((255, 252, 236, 255), (206, 214, 222, 255), min(t * 0.6, 1))
                if x in (0, 26) or y in (0, 26):
                    px = (120, 124, 130, 255)
                elif (x + y) % 6 == 0:
                    px = shade(px, 0.94)
                c.set(x0 + x, y0 + y, px)
    c.save(path)


def signs(path):
    """The blast doors' signs, four rows of 16 px: amber stencil on dark steel between hazard edges (it glows: the
    letters are lit)."""
    s, r = 64, rng(245)
    c = Canvas(s, (26, 26, 28, 255))
    for row, text in enumerate(["OUTPOST 7", "CRAG YARD", "DEEP WING", "RETURN"]):
        y0 = row * 16
        for y in range(y0, y0 + 16):
            for x in range(s):
                if y - y0 < 2 or y - y0 > 13:
                    c.set(x, y, (200, 140, 20, 255) if ((x + y) // 3) % 2 == 0 else (22, 20, 18, 255))
                else:
                    c.set(x, y, shade((24, 24, 28, 255), 1 + r.uniform(-0.08, 0.08)))
        w = len(text) * 4 - 1
        stencil(c, (s - w) // 2, y0 + 5, text, (255, 186, 40, 255), 1)
    c.save(path)


def crate(path):
    """A steel crate's side: olive panels in a raised frame, a diagonal brace, corner bolts, stencilled with an arrow
    and a stock code of our own."""
    s, r = 64, rng(241)
    c = Canvas(s)
    bevel_rect(c, 0, 0, 64, 64, (92, 96, 70, 255), edge=(30, 32, 22, 255))
    bevel_rect(c, 6, 6, 52, 52, (78, 82, 58, 255), hi=0.7, lo=1.25)
    for k in range(52):
        for w in range(-2, 3):
            x, y = 6 + k, 57 - k + w
            if 6 <= y < 58:
                c.set(x, y, shade((96, 100, 72, 255), 1.2 if w < 0 else (0.7 if w == 2 else 1.0)))
    for (x, y) in ((2, 2), (60, 2), (2, 60), (60, 60)):
        rivet(c, x, y)
    stencil(c, 10, 10, "B7", (222, 214, 190, 255), 2)
    for k in range(6):
        c.rect(46 - k, 12 + k, 2 * k + 1, 1, (222, 214, 190, 255))
    c.rect(45, 18, 3, 8, (222, 214, 190, 255))
    stencil(c, 34, 48, "40-2", (222, 214, 190, 255))
    grain(c, r, 0.05, value_noise(s, 4, 242))
    c.save(path)


def barrel(path):
    """A drum's side, wrapped once round it: rust-red paint, two rolled ribs, a pale label with a made-up warning sign
    (three dots in a ring), worn at the rims."""
    s, r = 64, rng(251)
    c = Canvas(s)
    wear = value_noise(s, 8, 252)
    for y in range(s):
        for x in range(s):
            px = shade((150, 60, 34, 255), 0.9 + 0.2 * math.cos(x / 64 * 2 * math.pi * 2))
            if y in (20, 21, 42, 43):
                px = shade(px, 1.3 if y in (20, 42) else 0.55)
            if y < 3 or y > 60:
                px = (70, 66, 60, 255)
            if wear(x, y) > 0.68 and (y < 10 or y > 54):
                px = (96, 90, 82, 255)
            c.set(x, y, shade(px, 1 + r.uniform(-0.05, 0.05)))
    for y in range(26, 39):
        for x in range(22, 42):
            c.set(x, y, (226, 214, 176, 255))
    for k in range(32):
        a = 2 * math.pi * k / 32
        c.set(int(32 + 5 * math.cos(a)), int(32 + 5 * math.sin(a)), (28, 24, 22, 255))
    for a in (0, 2.09, 4.19):
        c.rect(int(31 + 2.5 * math.cos(a - 1.57)), int(31 + 2.5 * math.sin(a - 1.57)), 2, 2, (28, 24, 22, 255))
    c.save(path)


def grating(path):
    """Walkway grating: bars on edge with dark gaps, cross bars every 16 px, slime's green glimmering far below."""
    s, r = 64, rng(261)
    c = Canvas(s)
    for y in range(s):
        for x in range(s):
            if y % 16 in (0, 1):
                px = (96, 98, 100, 255) if y % 16 == 0 else (50, 52, 54, 255)
            elif x % 4 == 0:
                px = (110, 112, 114, 255)
            elif x % 4 == 1:
                px = (70, 72, 74, 255)
            else:
                px = (10, 26, 10, 255) if r.random() < 0.85 else (40, 120, 30, 255)
            c.set(x, y, shade(px, 1 + r.uniform(-0.06, 0.06)))
    c.save(path)


def slime(path):
    """Toxic slime: bands of acid green swirling, with bubbles (it glows)."""
    s, r = 64, rng(271)
    c = Canvas(s)
    n1, n2 = value_noise(s, 4, 272), value_noise(s, 8, 273)
    for y in range(s):
        for x in range(s):
            k = math.sin((n1(x, y) * 3 + n2(x, y)) * math.pi * 2)
            if k > 0.6:
                px = (190, 255, 90, 255)
            elif k > 0.1:
                px = (80, 214, 40, 255)
            elif k > -0.5:
                px = (36, 150, 26, 255)
            else:
                px = (18, 88, 16, 255)
            c.set(x, y, px)
    for _ in range(14):
        x, y, rad = r.randrange(s), r.randrange(s), r.choice([1.5, 2, 2.5, 3])
        for k in range(20):
            a = 2 * math.pi * k / 20
            c.set(int(x + rad * math.cos(a)), int(y + rad * math.sin(a)), (220, 255, 150, 255))
    c.save(path)


def floor_plate(path):
    """The base's floor (the road indoors): dark tread plate, raised dashes turned alternately, big panels with rivets
    at their corners and a worn line where the wheels run."""
    s, r = 64, rng(281)
    c = Canvas(s)
    for y in range(s):
        for x in range(s):
            px = shade((58, 60, 62, 255), 1 + r.uniform(-0.05, 0.05))
            cx, cy = x % 8, y % 8
            flip = ((x // 8) + (y // 8)) % 2
            on = (cx - cy if not flip else cx + cy - 7)
            if abs(on) <= 0 and 1 <= cx <= 6:
                px = (98, 100, 104, 255)
            elif abs(on) == 1 and 1 <= cx <= 6:
                px = (38, 40, 42, 255) if on > 0 else (82, 84, 88, 255)
            if x % 32 == 0 or y % 32 == 0:
                px = (18, 18, 20, 255)
            elif x % 32 == 1 or y % 32 == 1:
                px = (84, 86, 90, 255)
            c.set(x, y, px)
    for (x, y) in ((3, 3), (35, 3), (3, 35), (35, 35)):
        rivet(c, x, y)
    grain(c, r, 0.02, value_noise(s, 4, 282), (0.85, 0.25))
    c.save(path)


def dust(path):
    """The outpost's waste: grey-ochre dust, mottled, cracked here and there, with pebbles and the odd dark stain."""
    s, r = 128, rng(291)
    c = Canvas(s)
    n1, n2, n3 = value_noise(s, 4, 292), value_noise(s, 16, 293), value_noise(s, 32, 294)
    cr = cells(s, 14, 295)
    for y in range(s):
        for x in range(s):
            k = 0.45 * n1(x, y) + 0.35 * n2(x, y) + 0.2 * n3(x, y)
            px = mix((104, 96, 80, 255), (150, 138, 108, 255), k)
            px = shade(px, 1 + r.uniform(-0.07, 0.07))
            if cr[(x, y)][0] < 0.9 and n1(x, y) > 0.45:
                px = shade(px, 0.62)
            c.set(x, y, px)
    for _ in range(180):
        x, y = r.randrange(s), r.randrange(s)
        g = r.choice([(170, 160, 136, 255), (88, 82, 72, 255), (130, 122, 104, 255)])
        c.rect(x, y, 2, 2, g)
        c.set(x + 1, y + 1, shade(g, 0.6))
    c.save(path)


def concrete(path):
    """The outpost's roads outside: pale concrete slabs, joints, oil stains, darker where the wheels run."""
    s, r = 64, rng(301)
    c = Canvas(s)
    stain = value_noise(s, 4, 302)
    for y in range(s):
        for x in range(s):
            px = shade((132, 128, 118, 255), 1 + r.uniform(-0.06, 0.06))
            if x % 32 == 0 or y % 64 == 0:
                px = (46, 44, 40, 255)
            elif x % 32 == 1 or y % 64 == 1:
                px = shade(px, 1.15)
            # The wheels' darker lines along the slab (v runs along the road).
            if 10 <= x % 32 <= 14 or 18 <= x % 32 <= 22:
                px = shade(px, 0.92)
            if stain(x, y) > 0.7:
                px = mix(px, (60, 58, 54, 255), (stain(x, y) - 0.7) * 2)
            c.set(x, y, px)
    c.save(path)


def crag_rock(path):
    """The outpost's crags: grey rock in tilted layers, fractured, with pale edges."""
    s, r = 64, rng(311)
    c = Canvas(s)
    n = value_noise(s, 4, 312)
    cr = cells(s, 10, 313)
    for y in range(s):
        for x in range(s):
            band = math.sin((y + x * 0.35 + n(x, y) * 10) / 64 * 2 * math.pi * 4)
            px = mix((84, 82, 78, 255), (124, 120, 110, 255), 0.5 + 0.5 * band)
            d, k = cr[(x, y)]
            px = shade(px, 0.9 + (k % 5) * 0.05)
            if d < 1.0:
                px = (40, 38, 36, 255)
            elif d < 2.0:
                px = shade(px, 1.25)
            c.set(x, y, shade(px, 1 + r.uniform(-0.06, 0.06)))
    c.save(path)


# MARK: Hell

def red_rock(path):
    """Hell's rock: red strata, kinked, fractured, darker in the joints, the odd glint of brimstone."""
    s, r = 128, rng(401)
    c = Canvas(s)
    n1, n2 = value_noise(s, 4, 402), value_noise(s, 8, 403)
    cr = cells(s, 16, 404)
    layers = [(132, 40, 26, 255), (160, 62, 36, 255), (110, 32, 24, 255), (176, 84, 48, 255), (122, 44, 30, 255),
              (92, 26, 20, 255), (150, 54, 32, 255), (138, 70, 42, 255)]
    for y in range(s):
        for x in range(s):
            v = (y + n1(x, y) * 18 + n2(x, y) * 6) / s * len(layers) * 2
            px = layers[int(v) % len(layers)]
            d, _ = cr[(x, y)]
            if d < 1.1:
                px = (46, 14, 12, 255)
            elif d < 2.2:
                px = shade(px, 1.18)
            c.set(x, y, shade(px, 1 + r.uniform(-0.07, 0.07)))
    # Crusts of brimstone in the joints: sulphur-yellow lumps, browned at their edges.
    br = cells(s, 40, 405)
    patch = value_noise(s, 4, 406)
    for y in range(s):
        for x in range(s):
            if patch(x, y) > 0.72 and cr[(x, y)][0] < 4.0:
                d, k = br[(x, y)]
                base = [(214, 176, 60, 255), (196, 150, 46, 255), (226, 192, 84, 255)][k % 3]
                c.set(x, y, (60, 30, 12, 255) if d < 0.9 else (mix((150, 90, 34, 255), base, min(1, (d - 0.9) / 1.4))))
    for _ in range(30):
        c.set(r.randrange(s), r.randrange(s), (230, 180, 70, 255))
    c.save(path)


def brimstone(path):
    """Brimstone: sulphur-yellow crust broken into lumps, browned at their edges, dark between them."""
    s, r = 64, rng(411)
    c = Canvas(s)
    cr = cells(s, 22, 412)
    for y in range(s):
        for x in range(s):
            d, k = cr[(x, y)]
            base = [(210, 170, 56, 255), (196, 150, 46, 255), (180, 124, 40, 255), (220, 186, 80, 255)][k % 4]
            if d < 1.0:
                px = (48, 26, 12, 255)
            elif d < 2.5:
                px = mix((140, 80, 30, 255), base, (d - 1.0) / 1.5)
            else:
                px = base
            c.set(x, y, shade(px, 1 + r.uniform(-0.07, 0.07)))
    c.save(path)


def cracked_earth(path):
    """Hell's ground: tan and brown earth baked into plates, deep dark cracks between them, ash in the hollows."""
    s, r = 128, rng(421)
    c = Canvas(s)
    cr = cells(s, 26, 422)
    n = value_noise(s, 8, 423)
    for y in range(s):
        for x in range(s):
            d, k = cr[(x, y)]
            base = [(200, 156, 104, 255), (178, 132, 86, 255), (214, 172, 118, 255), (162, 116, 76, 255), (190, 144, 96, 255)][k % 5]
            px = shade(base, 0.88 + 0.24 * n(x, y))
            if d < 1.2:
                px = (58, 32, 22, 255)
            elif d < 2.2:
                px = shade(px, 0.7)
            elif d > 7 and (x * 3 + y) % 13 == 0:
                px = shade(px, 1.12)
            c.set(x, y, shade(px, 1 + r.uniform(-0.06, 0.06)))
    c.save(path)


def scorched_brick(path):
    """Scorched brick: dark red bricks in courses, black mortar, soot climbing from below and blotched over them."""
    s, r = 64, rng(431)
    c = Canvas(s)
    soot = value_noise(s, 4, 432)
    for row in range(8):
        off = 8 if row % 2 else 0
        for col in range(4):
            base = shade((126, 46, 32, 255), r.uniform(0.8, 1.1))
            x0, y0 = col * 16 + off, row * 8
            for y in range(8):
                for x in range(16):
                    px = shade(base, 1 + r.uniform(-0.08, 0.08))
                    if y == 7 or x == 15:
                        px = (28, 20, 18, 255)
                    elif y == 0 or x == 0:
                        px = shade(px, 1.2)
                    elif y == 6:
                        px = shade(px, 0.7)
                    c.set(x0 + x, y0 + y, px)
    for y in range(s):
        for x in range(s):
            k = soot(x, y) + (y / s) * 0.35
            if k > 0.7:
                c.set(x, y, shade(c.get(x, y), max(0.25, 1.4 - k)))
    for _ in range(14):
        x, y = r.randrange(s), r.randrange(s)
        c.rect(x, y, 2, 1, (60, 30, 24, 255))
    c.save(path)


# Runes made up for Bikar: strokes on a 4 x 6 grid with rings and dots. Not any alphabet's letters, no cross, star or
# any real sign, and nothing that reads as a figure.
RUNES = [
    # A bracket round a dot.
    [((0, 0), (3, 0)), ((3, 0), (3, 6)), ((3, 6), (0, 6)), ("dot", (1.2, 3))],
    # A zigzag with a dot at its foot.
    [((0, 0), (4, 2)), ((4, 2), (0, 4)), ((0, 4), (4, 6)), ("dot", (0.6, 5.6))],
    # A peak with a ring inside it.
    [((0, 6), (2, 0)), ((2, 0), (4, 6)), ("ring", (2, 4.4))],
    # A six-sided hook open on its left, a bar through it.
    [((0, 1), (2, 0)), ((2, 0), (4, 1)), ((4, 1), (4, 5)), ((4, 5), (2, 6)), ((2, 6), (0, 5)), ((1, 3), (3, 3))],
    # A squared spiral.
    [((0, 0), (4, 0)), ((4, 0), (4, 6)), ((4, 6), (1, 6)), ((1, 6), (1, 2)), ((1, 2), (3, 2)), ((3, 2), (3, 4))],
    # A comb with a dot.
    [((0, 0), (4, 0)), ((0, 0), (0, 4)), ((2, 0), (2, 6)), ((4, 0), (4, 3)), ("dot", (4, 4.6))],
]


def draw_rune(plot, ox, oy, strokes, sx=4.5, sy=4.0):
    for st in strokes:
        if st[0] == "ring":
            (gx, gy) = st[1]
            for k in range(28):
                a = 2 * math.pi * k / 28
                plot(ox + gx * sx + 3.0 * math.cos(a), oy + gy * sy + 3.0 * math.sin(a))
        elif st[0] == "dot":
            (gx, gy) = st[1]
            plot(ox + gx * sx, oy + gy * sy)
        else:
            (a, b) = st
            for i in range(25):
                t = i / 24
                plot(ox + (a[0] + (b[0] - a[0]) * t) * sx, oy + (a[1] + (b[1] - a[1]) * t) * sy)


def bone_stone(path):
    """Bone-white stone: big pale blocks, each with a rune of our own cut into it (shadowed below, lit above)."""
    s, r = 64, rng(441)
    c = Canvas(s)
    for row in range(2):
        for col in range(2):
            base = shade((214, 204, 178, 255), r.uniform(0.9, 1.05))
            x0, y0 = col * 32 + (16 if row else 0), row * 32
            for y in range(32):
                for x in range(32):
                    px = shade(base, 1 + r.uniform(-0.05, 0.05))
                    if y == 31 or x == 31:
                        px = (70, 62, 52, 255)
                    elif y == 0 or x == 0:
                        px = shade(px, 1.08)
                    elif y == 30 or x == 30:
                        px = shade(px, 0.72)
                    c.set(x0 + x, y0 + y, px)
            cut = set()
            draw_rune(lambda px, py: cut.add((int(px), int(py))), x0 + 7, y0 + 4, RUNES[(row * 2 + col + 1) % len(RUNES)])
            for (x, y) in cut:
                c.set(x, y, (92, 80, 64, 255))
                if (x, y + 1) not in cut:
                    c.set(x, y + 1, (238, 230, 210, 255))
    n = value_noise(s, 4, 442)
    grain(c, r, 0.02, n, (0.86, 0.22))
    c.save(path)


def runes(path):
    """Glowing runes cut in black stone: six signs made up for Bikar, burning orange (it glows: the stone stays dark).
    Two rows of three, 21 px apart (u 0-1 across, v halves)."""
    s, r = 64, rng(461)
    c = Canvas(s)
    for y in range(s):
        for x in range(s):
            px = shade((26, 19, 19, 255), 1 + r.uniform(-0.12, 0.12))
            if y % 32 == 0:
                px = (10, 7, 7, 255)
            c.set(x, y, px)

    def burn(x, y):
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                if c.get(int(x) + dx, int(y) + dy)[0] < 120:
                    c.set(int(x) + dx, int(y) + dy, (150, 34, 10, 255))
        c.set(int(x), int(y), (255, 128, 30, 255))

    for i, strokes in enumerate(RUNES):
        draw_rune(burn, (i % 3) * 21 + 3, (i // 3) * 32 + 5, strokes, 3.4, 3.6)
    c.save(path)


def iron_bars(path):
    """Iron bars for the cages: square bars with clear gaps between (cut out), a band top and bottom, rust."""
    s, r = 64, rng(471)
    c = Canvas(s, (0, 0, 0, 0))
    for y in range(s):
        for x in range(s):
            if y < 5 or y > 58:
                px = (60, 52, 50, 255) if y not in (0, 63, 4, 59) else (24, 20, 20, 255)
            elif x % 16 in (6, 7, 8, 9):
                px = [(40, 36, 36, 255), (92, 84, 80, 255), (70, 64, 60, 255), (34, 30, 30, 255)][x % 16 - 6]
            else:
                continue
            if r.random() < 0.08:
                px = (118, 58, 30, 255)
            c.set(x, y, px)
    c.save(path)


def lava(path):
    """Lava: molten orange-yellow, a crust of dark red plates drifting on it in jagged shapes (it glows)."""
    s, r = 64, rng(481)
    c = Canvas(s)
    cr = cells(s, 9, 482)
    n = value_noise(s, 8, 483)
    for y in range(s):
        for x in range(s):
            d, k = cr[(x, y)]
            heat = 1 - min(d / 7, 1) + 0.25 * n(x, y)
            if heat > 0.95:
                px = (255, 240, 150, 255)
            elif heat > 0.7:
                px = (255, 180, 40, 255)
            elif heat > 0.45:
                px = (238, 92, 18, 255)
            elif heat > 0.3:
                px = (150, 30, 10, 255)
            else:
                px = shade((60, 16, 12, 255), 0.85 + 0.3 * n(x, y))
            c.set(x, y, shade(px, 1 + r.uniform(-0.04, 0.04)))
    c.save(path)


def hell_road(path):
    """Hell's road: blackened flagstones, joints of ember that glimmer, the stones worn smooth in the middle."""
    s, r = 64, rng(491)
    c = Canvas(s)
    wear = value_noise(s, 4, 492)
    slabs = [(0, 0, 32, 24), (32, 0, 32, 24), (16, 24, 32, 20), (48, 24, 32, 20), (0, 44, 24, 20), (24, 44, 40, 20)]
    for (x0, y0, w, h) in slabs:
        base = shade((104, 80, 68, 255), r.uniform(0.82, 1.1))
        for y in range(h):
            for x in range(w):
                px = shade(base, 1 + r.uniform(-0.07, 0.07))
                if x < 1 or y < 1:
                    px = (120, 36, 14, 255) if r.random() < 0.35 else (24, 14, 12, 255)
                elif x == 1 or y == 1:
                    px = shade(px, 1.25)
                elif x == w - 1 or y == h - 1:
                    px = shade(px, 0.65)
                c.set(x0 + x, y0 + y, px)
    for y in range(s):
        for x in range(s):
            c.set(x, y, shade(c.get(x, y), 0.85 + 0.3 * wear(x, y)))
    c.save(path)


def fire(path):
    """A flame, for crossed cards (a 90s sprite): three tongues licking up from a white-hot root, in hard bands of
    yellow, orange and red; transparent round it (it glows, and its clear pixels are cut out)."""
    s, r = 64, rng(121)
    c = Canvas(s, (0, 0, 0, 0))
    for y in range(s):
        up = (s - 1 - y) / (s - 1)
        for x in range(s):
            dx = (x - 31.5) / 31.5
            best = 0.0
            for (cx, tip, w0) in ((0.0, 0.98, 0.62), (-0.36, 0.7, 0.36), (0.38, 0.78, 0.34)):
                if up > tip:
                    continue
                wob = 0.07 * math.sin(up * 9 + cx * 5)
                width = w0 * (1 - up / tip) ** 0.75 * (1 + 0.4 * (1 - up))
                d = abs(dx - cx - wob) / max(width, 1e-3)
                if d < 1:
                    best = max(best, (1 - d) * (1 - 0.55 * up / tip))
            if best <= 0:
                continue
            heat = best + r.uniform(-0.05, 0.05)
            if heat > 0.62:
                px = (255, 246, 190, 255)
            elif heat > 0.42:
                px = (255, 200, 60, 255)
            elif heat > 0.22:
                px = (255, 120, 24, 255)
            else:
                px = (200, 40, 12, 255)
            c.set(x, y, px)
    c.save(path)


def banner(path):
    """A banner of the keep: crimson cloth, a gold border, a made-up crest (a crowned flame over a bar), a
    swallowtail foot."""
    s = 64
    c = Canvas(s, (0, 0, 0, 0))
    for y in range(s):
        for x in range(s):
            if y > 50 and abs(x - 31.5) < (y - 50) * 2.4:
                continue
            fold = 0.82 + 0.25 * (0.5 + 0.5 * math.cos(x / 64 * math.pi * 6))
            px = shade((110, 12, 14, 255), fold)
            if x < 3 or x > 60 or y < 3:
                px = (180, 130, 40, 255)
            c.set(x, y, px)
    gold, dark = (226, 170, 48, 255), (110, 70, 20, 255)
    flame = ["....#.....", "...##..#..", "...###.##.", "..####.##.", "#.#####.#.", "##.######.",
             "##.#####.#", ".####.####", ".###...###", "..##...##.", "...##.##..", "....###..."]
    for j, line in enumerate(flame):
        for i, ch in enumerate(line):
            if ch == "#":
                c.rect(12 + i * 4, 6 + j * 3, 4, 3, gold)
                c.set(12 + i * 4 + 3, 6 + j * 3 + 2, dark)
    c.rect(10, 45, 44, 3, gold)
    c.save(path)


# MARK: The Ashfall (version 4)

def ash(path):
    """The Ashfall's ground: grey ash in drifts, pale on their crests and dark in their troughs, cinders in it and the
    odd ember still glowing."""
    s, r = 128, rng(701)
    c = Canvas(s)
    n1, n2, n3 = value_noise(s, 4, 702), value_noise(s, 8, 703), value_noise(s, 32, 704)
    for y in range(s):
        for x in range(s):
            k = 0.5 * n1(x, y) + 0.3 * n2(x, y) + 0.2 * n3(x, y)
            ripple = 0.5 + 0.5 * math.sin((y + 9 * n1(x, y)) / 128 * 2 * math.pi * 6)
            px = mix((86, 82, 80, 255), (158, 152, 146, 255), 0.65 * k + 0.35 * ripple)
            c.set(x, y, shade(px, 1 + r.uniform(-0.06, 0.06)))
    for _ in range(160):
        x, y = r.randrange(s), r.randrange(s)
        c.rect(x, y, 2, 1, r.choice([(40, 38, 40, 255), (60, 56, 56, 255)]))
    for _ in range(20):
        x, y = r.randrange(s), r.randrange(s)
        c.set(x, y, (240, 110, 30, 255))
        c.set(x + 1, y, (150, 50, 20, 255))
    c.save(path)


def obsidian_road(path):
    """The Ashfall's road: flagstones of black glass, sheen streaking them, joints dark between."""
    s, r = 64, rng(711)
    c = Canvas(s)
    slabs = [(0, 0, 32, 20), (32, 0, 32, 20), (0, 20, 20, 24), (20, 20, 24, 24), (44, 20, 20, 24), (0, 44, 32, 20), (32, 44, 32, 20)]
    for (x0, y0, w, h) in slabs:
        base = shade((50, 46, 56, 255), r.uniform(0.85, 1.15))
        for y in range(h):
            for x in range(w):
                px = shade(base, 1 + r.uniform(-0.05, 0.05))
                if (x + 2 * y) % 13 == 0 and 2 < x < w - 2:
                    px = (104, 98, 118, 255)
                if x < 1 or y < 1:
                    px = (16, 14, 18, 255)
                elif x == 1 or y == 1:
                    px = shade(px, 1.4)
                elif x == w - 1 or y == h - 1:
                    px = shade(px, 0.6)
                c.set(x0 + x, y0 + y, px)
    c.save(path)


# MARK: Version 6: the metals, woods, hides and big rock faces that were plain colours or repeated too soon

def forged_iron(path):
    """Forged iron: near-black steel, hammered, with a mill scale's blue bloom, bright scuffs and freckles of rust."""
    s, r = 64, rng(601)
    c = Canvas(s)
    n1, n2 = value_noise(s, 4, 602), value_noise(s, 16, 603)
    for y in range(s):
        for x in range(s):
            k = int((n1(x, y) * 0.6 + n2(x, y) * 0.4) * 5) / 5
            px = mix((46, 45, 50, 255), (92, 91, 96, 255), k)
            if n2(x, y) > 0.86:
                px = (112, 110, 112, 255)
            if n1((x + 20) % s, y) > 0.76 and n2(x, (y + 9) % s) > 0.6:
                px = mix(px, (124, 66, 36, 255), 0.6)
            c.set(x, y, shade(px, 1 + r.uniform(-0.06, 0.06)))
    for _ in range(9):
        x, y, l = r.randrange(s), r.randrange(s), r.randrange(3, 9)
        for k in range(l):
            c.set(x + k // 2, y + k, (142, 140, 140, 255))
    c.save(path)


def rust_pipe(path):
    """A pipe's old orange paint: flaking in ragged patches to brown rust and a little bare steel, streaked down."""
    s, r = 64, rng(611)
    c = Canvas(s)
    n1, n2 = value_noise(s, 8, 612), value_noise(s, 16, 613)
    for y in range(s):
        for x in range(s):
            k = n1(x, y) * 0.65 + n2(x, y) * 0.35
            if k > 0.62:
                px = (92, 48, 30, 255) if n2(x, y) > 0.45 else (70, 38, 28, 255)
            elif k > 0.57:
                px = (196, 128, 84, 255)
            else:
                px = (168, 92, 52, 255) if n2(y, x) > 0.4 else (150, 80, 46, 255)
            if n2(x, (y + 30) % s) > 0.9:
                px = (124, 120, 114, 255)
            c.set(x, y, shade(px, 1 + r.uniform(-0.06, 0.06)))
    c.save(path)


def dead_bark(path):
    """Dead bark, pale, to be tinted: long ropes of grain running up it, deep black splits between, a knot or two."""
    s, r = 64, rng(621)
    c = Canvas(s)
    n = value_noise(s, 4, 622)
    fine = value_noise(s, 16, 623)
    for y in range(s):
        for x in range(s):
            v = math.sin((x + 5 * math.sin((y + 9 * n(x, y)) / 64 * 2 * math.pi)) / 64 * 2 * math.pi * 7)
            if v < -0.72:
                px = (52, 48, 46, 255)
            elif v < -0.3:
                px = (128, 122, 116, 255)
            elif v < 0.55:
                px = (190, 184, 176, 255)
            else:
                px = (240, 234, 224, 255)
            px = shade(px, 0.86 + 0.24 * fine(x, y))
            c.set(x, y, shade(px, 1 + r.uniform(-0.06, 0.06)))
    for (kx, ky) in ((18, 20), (46, 50)):
        for y in range(-6, 7):
            for x in range(-4, 5):
                d = math.hypot(x / 4, y / 6)
                if d < 1:
                    c.set(kx + x, ky + y, [(60, 54, 50, 255), (150, 144, 138, 255), (96, 90, 84, 255)][min(2, int(d * 3))])
    c.save(path)


def obsidian(path):
    """Obsidian: black-violet glass in long curved flakes, each with a hard bright edge where it catches the sky."""
    s, r = 64, rng(631)
    c = Canvas(s)
    cr = cells(s, 13, 632)
    n = value_noise(s, 4, 633)
    for y in range(s):
        for x in range(s):
            d, k = cr[(x, y)]
            base = [(34, 27, 44, 255), (24, 19, 32, 255), (46, 38, 60, 255), (29, 24, 38, 255)][k % 4]
            ripple = math.sin(d * 1.9 + k)
            px = shade(base, 1.0 + 0.22 * (ripple > 0.5))
            if d < 1.0:
                px = (150, 140, 176, 255) if n(x, y) > 0.5 else (76, 66, 96, 255)
            elif d < 2.0:
                px = shade(base, 1.6)
            c.set(x, y, shade(px, 1 + r.uniform(-0.05, 0.05)))
    c.save(path)


def hide(path):
    """A beast's hide, pale, to be tinted: thick pebbled scales in three shades, dark between, scarred."""
    s, r = 64, rng(641)
    c = Canvas(s)
    cr = cells(s, 46, 642)
    n = value_noise(s, 4, 643)
    for y in range(s):
        for x in range(s):
            d, k = cr[(x, y)]
            base = (196, 208, 222, 214)[k % 4]
            if d < 0.8:
                v = 148
            elif d < 1.8:
                v = base * 0.88
            else:
                v = base * (1.1 if (k * 7) % 3 == 0 else 1.0)
            v *= 0.84 + 0.26 * n(x, y)
            c.set(x, y, shade((v, v, v, 255), 1 + r.uniform(-0.05, 0.05)))
    for (x0, y0, l) in ((12, 8, 12), (44, 38, 9), (28, 52, 8)):
        for k in range(l):
            c.set(x0 + k, y0 + k // 2, (120, 120, 120, 255))
            c.set(x0 + k, y0 + k // 2 + 1, (250, 250, 250, 255))
    c.save(path)


def jelly(path):
    """A jellyfish's skin, pale, to be tinted: soft streaks running up it, flecks and rings like a leopard's in them."""
    s, r = 64, rng(655)
    c = Canvas(s)
    n1, n2 = value_noise(s, 8, 656), value_noise(s, 4, 657)
    for y in range(s):
        for x in range(s):
            k = 0.86 + 0.1 * math.sin(2 * math.pi * (x * 4 / s + 0.12 * math.sin(2 * math.pi * y / s))) + 0.12 * (n1(x, y) - 0.5) + 0.1 * (n2(x, y) - 0.5)
            k = round(k * 14) / 14 + r.uniform(-0.015, 0.015)
            c.set(x, y, shade((236, 230, 240, 255), k))
    for _ in range(15):
        x0, y0, d = r.randrange(s), r.randrange(s), r.uniform(1.5, 4.0)
        for y in range(-6, 7):
            for x in range(-6, 7):
                q = math.hypot(x, y * 0.8)
                if q < d:
                    c.set(x0 + x, y0 + y, shade(c.get(x0 + x, y0 + y), 0.72 if q > d - 1.2 else 1.12))
    c.save(path)


def horn(path):
    """Horn and bone, pale, to be tinted: growth rings across it, worn smooth, cracked lengthways."""
    s, r = 64, rng(651)
    c = Canvas(s)
    n = value_noise(s, 8, 652)
    for y in range(s):
        for x in range(s):
            v = ((y + 3 * n(x, y)) % 8)
            k = 0.62 if v < 1 else (1.0 if v < 3 else (0.92 if v < 6 else 0.8))
            c.set(x, y, shade((236, 232, 222, 255), k * (0.9 + 0.14 * n(y, x)) * (1 + r.uniform(-0.04, 0.04))))
    for x0 in (9, 30, 51):
        x = x0
        for y in range(r.randrange(20), 50):
            x += r.choice((-1, 0, 0, 0, 1))
            c.set(x, y, (96, 88, 78, 255))
    c.save(path)


def hell_cliff(path):
    """Hell's great cliffs, 256 px so they don't repeat soon: red-rock's colours in thick broken beds, deep joints,
    ledges lit from above, and only here and there a seam of brimstone."""
    s, r = 256, rng(661)
    c = Canvas(s)
    n1, n2, n3 = value_noise(s, 4, 662), value_noise(s, 16, 663), value_noise(s, 8, 664)
    cr = cells(s, 34, 665)
    layers = [(132, 40, 26, 255), (156, 58, 35, 255), (108, 32, 24, 255), (166, 74, 44, 255), (120, 42, 29, 255),
              (92, 27, 21, 255), (146, 52, 32, 255), (128, 58, 38, 255), (102, 34, 26, 255), (150, 66, 40, 255), (112, 36, 26, 255)]
    edges, y0 = [], 0
    while y0 < s:
        h = r.choice((9, 14, 18, 24, 30))
        edges.append((y0, layers[r.randrange(len(layers))]))
        y0 += h
    for y in range(s):
        for x in range(s):
            d, k = cr[(x, y)]
            # Each block between joints has slipped a little, so the beds break across them.
            v = (y + n1(x, y) * 26 + n2(x, y) * 5 + (k * 37 % 11) - 5) % s
            i = max(j for j, e in enumerate(edges) if e[0] <= v)
            top = v - edges[i][0]
            px = shade(edges[i][1], 0.9 + (k * 13 % 5) * 0.05)
            if top < 1.2:
                px = shade(px, 1.35)
            nxt = edges[i + 1][0] if i + 1 < len(edges) else s
            if nxt - v < 2.2:
                px = shade(px, 0.55)
            if d < 1.3:
                px = (44, 14, 12, 255)
            elif d < 2.6:
                px = shade(px, 1.16)
            if n3(x, y) > 0.9 and d < 3:
                px = mix((150, 90, 34, 255), (206, 164, 60, 255), n2(x, y))
            c.set(x, y, shade(px, 1 + r.uniform(-0.06, 0.06)))
    c.save(path)


def keep_brick(path):
    """The keep's brick, scorched-brick's own bricks in a 128 px bond that doesn't repeat for 4 m: the odd bricks
    burnt black or paler, a few chipped, soot only faintly (the models' own shading climbs their walls)."""
    s, r = 128, rng(671)
    c = Canvas(s)
    n = value_noise(s, 4, 672)
    for row in range(16):
        off = 8 if row % 2 else 0
        for col in range(8):
            q = r.random()
            base = shade((126, 46, 32, 255), r.uniform(0.82, 1.12))
            if q < 0.1:
                base = (66, 32, 28, 255)
            elif q > 0.9:
                base = (150, 74, 50, 255)
            chip = r.randrange(3, 12) if r.random() < 0.22 else -9
            x0, y0 = col * 16 + off, row * 8
            for y in range(8):
                for x in range(16):
                    px = shade(base, 1 + r.uniform(-0.08, 0.08))
                    if y == 7 or x == 15:
                        px = (30, 21, 19, 255)
                    elif y == 0 or x == 0:
                        px = shade(px, 1.22)
                    elif y == 6:
                        px = shade(px, 0.7)
                    if abs(x - chip) + (6 - y) < 3 and y < 7:
                        px = (44, 24, 20, 255)
                    c.set(x0 + x, y0 + y, px)
    for y in range(s):
        for x in range(s):
            c.set(x, y, shade(c.get(x, y), 0.78 + 0.34 * n(x, y)))
    c.save(path)


def controls(path):
    """A control panel's face: two dials, a row of switches, a keypad, a slot and a stencilled number."""
    s, r = 64, rng(681)
    c = Canvas(s)
    bevel_rect(c, 0, 0, 64, 64, (92, 94, 92, 255), edge=(18, 18, 20, 255))
    for (cx, cy) in ((16, 16), (44, 16)):
        for y in range(-11, 12):
            for x in range(-11, 12):
                d = math.hypot(x, y)
                if d < 11:
                    c.set(cx + x, cy + y, (40, 40, 42, 255) if d > 9 else (214, 206, 180, 255))
        for k in range(7):
            a = math.pi * (0.85 + 1.3 * k / 6)
            c.set(int(cx + 7 * math.cos(a)), int(cy + 7 * math.sin(a)), (30, 28, 26, 255) if k < 5 else (200, 40, 24, 255))
        for k in range(7):
            c.set(cx + (k * (1 if cx < 30 else -1)) // 2, cy - k, (190, 40, 26, 255))
    for k in range(6):
        c.rect(5 + k * 9, 31, 6, 9, (30, 30, 33, 255))
        c.rect(7 + k * 9, 32 + (k * 5 % 3) * 2, 2, 4, (196, 192, 182, 255))
    for j in range(3):
        for i in range(4):
            bevel_rect(c, 5 + i * 6, 44 + j * 5, 5, 4, (150, 146, 130, 255) if (i, j) != (3, 2) else (190, 54, 34, 255))
    c.rect(34, 45, 24, 3, (12, 12, 14, 255))
    stencil(c, 36, 52, "MK-9", (230, 176, 30, 255))
    grain(c, r, 0.04, value_noise(s, 4, 682))
    c.save(path)


def grille(path):
    """A louvred grille, cut out between its slats."""
    s, r = 64, rng(691)
    c = Canvas(s, (0, 0, 0, 0))
    for y in range(s):
        for x in range(s):
            if x < 4 or x > 59 or y < 4 or y > 59 or x in (31, 32):
                px = (84, 82, 80, 255) if x not in (0, 63) and y not in (0, 63) else (30, 28, 28, 255)
            elif y % 8 < 4:
                px = [(120, 116, 110, 255), (86, 84, 80, 255), (66, 64, 62, 255), (36, 34, 34, 255)][y % 8]
            else:
                continue
            c.set(x, y, shade(px, 1 + r.uniform(-0.07, 0.07)))
    c.save(path)


def drawn(fn):
    """The canvas a texture's function draws, without writing it (for the atlases)."""
    got = []
    save = Canvas.save
    Canvas.save = lambda self, path: got.append(self)
    try:
        fn(None)
    finally:
        Canvas.save = save
    return got[0]


def atlas(path, quarters, fill=(0, 0, 0, 255)):
    """Four 64 px pictures in one 128 px texture (top left, top right, bottom left, bottom right; None leaves a quarter
    empty). Every texture a map's models use is a material the ride updates each frame, so the small ones share."""
    c = Canvas(128, fill)
    for q, fn in enumerate(quarters):
        if fn is None:
            continue
        src = drawn(fn)
        ox, oy = (q % 2) * 64, (q // 2) * 64
        for y in range(64):
            for x in range(64):
                c.px[oy + y][ox + x] = src.px[y][x]
    c.save(path)


def kit(path):
    """The outpost's kit, lit: a computer cabinet, a crate's side, a drum's side and a control panel."""
    atlas(path, [computer_wall, crate, barrel, controls])


def glows(path):
    """Everything small that glows: the screens, a ceiling light, the runes, the doors' signs."""
    atlas(path, [monitor, light_panel, runes, signs])


def cutouts(path):
    """Cut-outs seen from both sides: iron bars, the keep's banner and a louvred grille (clear between)."""
    atlas(path, [iron_bars, banner, grille, None], fill=(0, 0, 0, 0))


ALL = {
    # The outpost.
    "steel-plate.png": steel_plate, "hazard.png": hazard, "kit.png": kit, "glows.png": glows, "cutouts.png": cutouts,
    "grating.png": grating, "slime.png": slime, "floor-plate.png": floor_plate, "dust.png": dust,
    "concrete.png": concrete, "crag-rock.png": crag_rock,
    # Hell (red rock with its crusts of brimstone).
    "red-rock.png": red_rock, "cracked-earth.png": cracked_earth, "scorched-brick.png": scorched_brick,
    "bone-stone.png": bone_stone, "lava.png": lava, "hell-road.png": hell_road, "fire.png": fire,
    # The Ashfall.
    "ash.png": ash, "obsidian-road.png": obsidian_road,
    # Version 6.
    "forged-iron.png": forged_iron, "rust-pipe.png": rust_pipe, "dead-bark.png": dead_bark, "obsidian.png": obsidian,
    "hide.png": hide, "jelly.png": jelly, "horn.png": horn, "hell-cliff.png": hell_cliff, "keep-brick.png": keep_brick,
    # The riders' kit.
}


# MARK: The skylines (theme.json's sky pictures: a strip wrapped once round the horizon, left edge north, running
# clockwise; the bottom row on the horizon, the top row 45 degrees up)
#
# Version 5 draws them at 2,048 x 512, each pixel 0.18 degrees across and 0.09 up. Version 4's were 1,024 x 128, and
# close to (Street View, a phone held up to the sky) each of their pixels was a block on the screen: the slopes were
# stairs and the smoke a mosaic. The ranges are version 4's, from the same seeds, laid out in its units (V4_W columns
# across, V4_H rows up) and drawn at the new size: their edges anti-aliased against the sky so a slope reads as a line,
# with the detail a finer picture can carry (lit and shaded faces, gullies, strata, ledges, broken ridgelines), and the
# smoke, ash and cloud drawn soft. Still hard pixels in the ride (`pixelArt`), just much smaller ones.

SKY_W, SKY_H = 2048, 512
V4_W, V4_H = 1024, 128
SX, SY = SKY_W / V4_W, SKY_H / V4_H  # new pixels to one of version 4's: 2 across, 4 up


class Strip:
    """A wide picture, SKY_W x SKY_H, wrapping across. Drawn by column `x` and row `k` above the horizon (k = 0 is the
    bottom row, on the horizon), in colours of floating-point r, g, b, a (0-255)."""

    def __init__(self, w=SKY_W, h=SKY_H):
        self.w, self.h = w, h
        self.px = [[(0.0, 0.0, 0.0, 0.0)] * w for _ in range(h)]

    def put(self, x, k, c):
        """Sets a pixel to an opaque colour (r, g, b)."""
        y = self.h - 1 - k
        if 0 <= y < self.h:
            self.px[y][x % self.w] = (c[0], c[1], c[2], 255.0)

    def over(self, x, k, c, a):
        """Lays colour `c` (r, g, b) at opacity `a` (0-1) over a pixel."""
        y = self.h - 1 - k
        if a <= 0.0 or not 0 <= y < self.h:
            return
        a = min(a, 1.0)
        x %= self.w
        r, g, b, d = self.px[y][x]
        f = d / 255 * (1 - a)
        out = a + f
        self.px[y][x] = ((c[0] * a + r * f) / out, (c[1] * a + g * f) / out, (c[2] * a + b * f) / out, out * 255)

    def get(self, x, k):
        return self.px[self.h - 1 - k][x % self.w]

    def save(self, path):
        """An RGBA PNG, each row filtered whichever way packs it smallest (none, Sub or Up)."""
        import struct
        import zlib

        def byte(v):
            return 0 if v <= 0 else 255 if v >= 255 else int(v + 0.5)

        clear = (0, 0, 0, 0)
        data, prev = [], bytes(self.w * 4)
        for row in self.px:
            cur = bytes(byte(v) for p in row for v in (p if p[3] >= 0.5 else clear))
            sub = bytes((a - b) & 255 for a, b in zip(cur, bytes(4) + cur[:-4]))
            up = bytes((a - b) & 255 for a, b in zip(cur, prev))
            kind, best = min(((0, cur), (1, sub), (2, up)), key=lambda t: sum(v if v < 128 else 256 - v for v in t[1]))
            data.append(bytes([kind]) + best)
            prev = cur

        def chunk(kind, body):
            return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)

        png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", self.w, self.h, 8, 6, 0, 0, 0))
        png += chunk(b"IDAT", zlib.compress(b"".join(data), 9)) + chunk(b"IEND", b"")
        with open(path, "wb") as f:
            f.write(png)


def blend(a, b, t):
    """Colour `a` moved `t` of the way to `b` (r, g, b)."""
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


def times(c, k):
    return (c[0] * k, c[1] * k, c[2] * k)


def smoothstep(a, b, x):
    t = 0.0 if x <= a else 1.0 if x >= b else (x - a) / (b - a)
    return t * t * (3 - 2 * t)


def hash01(*n):
    """A number in [0, 1) from whole numbers, the same every run."""
    h = 2166136261
    for v in n:
        h = ((h ^ (v & 0xFFFFFFFF)) * 16777619) & 0xFFFFFFFF
    h ^= h >> 16
    h = (h * 0x7FEB352D) & 0xFFFFFFFF
    h ^= h >> 15
    h = (h * 0x846CA68B) & 0xFFFFFFFF
    h ^= h >> 16
    return h / 4294967296.0


def wave(n, cell, seed, octaves=3):
    """Smooth noise (about -1 to 1) for each of `n` columns, wrapping round: knots every `cell` columns, and finer
    octaves at half the spacing and half the size."""
    out = [0.0] * n
    amp, total = 1.0, 0.0
    for o in range(octaves):
        knots = max(1, round(n / cell))
        vals = [hash01(seed, o, i) * 2 - 1 for i in range(knots)]
        for x in range(n):
            t = x / n * knots
            i = int(t)
            f = t - i
            f = f * f * (3 - 2 * f)
            a, b = vals[i % knots], vals[(i + 1) % knots]
            out[x] += amp * (a + (b - a) * f)
        total += amp
        amp *= 0.5
        cell /= 2
    return [v / total for v in out]


class Mottle:
    """Smooth noise over the picture (about -1 to 1): a lattice of knots `cx` columns by `cy` rows apart, wrapping
    across."""

    def __init__(self, cx, cy, seed):
        self.nx = max(1, round(SKY_W / cx))
        self.cx, self.cy = SKY_W / self.nx, cy
        r = rng(seed)
        self.g = [[r.uniform(-1, 1) for _ in range(self.nx)] for _ in range(int(SKY_H / cy) + 3)]

    def __call__(self, x, k):
        tx, ty = (x % SKY_W) / self.cx, max(k, 0) / self.cy
        i, j = int(tx), int(ty)
        fx, fy = tx - i, ty - j
        fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
        r0, r1, i1 = self.g[j], self.g[j + 1], (i + 1) % self.nx
        top = r0[i] + (r0[i1] - r0[i]) * fx
        return top + (r1[i] + (r1[i1] - r1[i]) * fx - top) * fy


# Version 4's ranges, replayed: the same random draws in the same order, so the same peaks, buttes and ridges, in its
# units (columns of V4_W round the strip, rows of V4_H up).

def v4_peaks(seed, count, lo, hi, width):
    """Pointed peaks: (middle, height, reach to the left, reach to the right). Version 4 drew a pixel of grit for each
    column of each peak as it went; those draws are made and dropped, so the peaks after them come out the same."""
    r = rng(seed)
    out = []
    for _ in range(count):
        cx, h, hw = r.uniform(0, V4_W), r.uniform(lo, hi), r.uniform(width * 0.5, width * 1.5)
        skew = r.uniform(0.6, 1.4)
        out.append((cx, h, hw * skew, hw * (2 - skew)))
        for dx in range(-int(hw * 2), int(hw * 2) + 1):
            if h * (1 - abs(dx) / max(hw * (skew if dx < 0 else 2 - skew), 1)) > 0:
                r.choice([0, 0, 1])
    return out


def v4_mesas(seed, count, lo, hi, width):
    """Flat-topped buttes: (middle, height, half-width)."""
    r = rng(seed)
    return [(r.uniform(0, V4_W), r.uniform(lo, hi), r.uniform(width * 0.5, width * 1.5)) for _ in range(count)]


def v4_ridge(seed, base, jag, steps):
    """A low ridge's knots, `steps` of them evenly round the strip."""
    r = rng(seed)
    return [base + r.uniform(-jag, jag) for _ in range(steps)]


def wrapped(u, cx):
    """How far column `u` is from `cx` round the strip, in version 4's columns (negative: to its left)."""
    return (u - cx + V4_W / 2) % V4_W - V4_W / 2


class Range:
    """A range on the skyline: its height above the horizon in each column (new pixels, fractional), and which of its
    shapes is highest there (its shading follows that one's faces)."""

    def __init__(self):
        self.h = [0.0] * SKY_W
        self.owner = [None] * SKY_W
        self.peaks, self.mesas = [], []

    def lift(self, x, v, who):
        x %= SKY_W
        if v > self.h[x]:
            self.h[x], self.owner[x] = v, who

    def add_peaks(self, specs):
        base = len(self.peaks)
        self.peaks += specs
        for i, (cx, h, left, right) in enumerate(specs):
            for x in range(int((cx - left) * SX) - 1, int((cx + right) * SX) + 2):
                du = wrapped((x + 0.5) / SX, cx)
                v = h * (1 - abs(du) / (left if du < 0 else right))
                if v > 0:
                    self.lift(x, v * SY, ("peak", base + i))

    def add_ridge(self, knots, scale=1.0):
        n = len(knots)
        for x in range(SKY_W):
            t = (x + 0.5) / SX / V4_W * n
            i = int(t)
            a, b = knots[i % n], knots[(i + 1) % n]
            self.lift(x, max(0.0, (a + (b - a) * (t - i)) * scale * SY), ("ridge", 0))

    def add_mesas(self, specs, tiers=()):
        """Buttes with steep sides leaning in a little to a top bevelled at its edge, and a concave skirt of scree;
        `tiers`, the indexes of those that carry a narrower second tier 7 of version 4's rows higher."""
        base = len(self.mesas)
        self.mesas += specs

        def cliff(a, hw, top, foot, lean):
            """Its height `a` from its middle: the top, bevelled, then the face down to the scree at `hw`."""
            if a <= hw - lean:
                return top - smoothstep(hw - lean - 2, hw - lean, a)
            return top - 1 - (top - 1 - foot) * ((a - hw + lean) / lean) ** 0.6

        for i, (cx, h, hw) in enumerate(specs):
            for x in range(int((cx - hw - h) * SX) - 1, int((cx + hw + h) * SX) + 2):
                du = wrapped((x + 0.5) / SX, cx)
                a = abs(du)
                if a <= hw:
                    v, part = cliff(a, hw, h, h * 0.45, 0.07 * h), "cliff"
                    if i in tiers and a <= hw * 0.5:
                        v, part = max(v, cliff(a, hw * 0.5, h + 7, h - 1, 0.6)), "tier"
                else:
                    v, part = h * 0.45 * max(0.0, 1 - (a - hw) / h) ** 1.3, "skirt"
                if v > 0:
                    self.lift(x, v * SY, (part, base + i))

    def roughen(self, cell, amp, seed, fade=40.0):
        """Breaks the lines with rock: noise `amp` pixels at most (less on the low ground, `fade` pixels up)."""
        n = wave(SKY_W, cell, seed, 4)
        for x in range(SKY_W):
            if self.h[x] > 0:
                self.h[x] = max(0.0, self.h[x] + amp * n[x] * min(1.0, self.h[x] / fade))


def paint(c, heights, colour_at, rim=None, rim_depth=3.0):
    """Fills each column from the horizon up to its height. `colour_at(x, k, top)` colours each pixel; the topmost,
    part-covered pixel is laid over what's behind by how much of it the range covers, so a slope is a clean line
    against the sky (or the range behind). `rim`: a lit edge along the top, `rim_depth` pixels deep and fading, deeper
    where the slope is steep, so it stays one line down a slope rather than a row of beads."""
    for x in range(SKY_W):
        t = heights[x]
        if t <= 0.02:
            continue
        full = int(t)
        depth = max(rim_depth, abs(heights[(x + 1) % SKY_W] - heights[x - 1]) / 2 + 1)
        for k in range(full):
            col = colour_at(x, k, t)
            if rim is not None:
                d = t - (k + 1)  # how far the pixel's top is under the edge
                if d < depth:
                    col = blend(col, rim, 1.0 if d < depth - rim_depth + 1 else (depth - d) / rim_depth)
            c.put(x, k, col)
        part = t - full
        if part > 0.02:
            c.over(x, full, rim if rim is not None else colour_at(x, full, t), part)


def faces(rg, colour, light, seed, lit=1.07, dark=0.84, gullies=4, mottle=0.05, speckle=0.03, ledges=0):
    """A colour for each pixel of a range of peaks: lighter towards the top (version 4's ramp), the face towards the
    left lit and the other in shade (their crest a slanting, wandering line down from each summit), gullies running
    down from the summits, a mottle and a speckle of grit; `ledges`, rock benches across the faces that many pixels
    apart (a lip of light over a line of shadow)."""
    m = Mottle(4, 20, seed)
    r = rng(seed)
    looks = [(r.uniform(-0.3, 0.3), [r.uniform(0.18, 0.92) * r.choice((-1, 1)) for _ in range(gullies)])
             for _ in rg.peaks]
    lip = wave(SKY_W, 16, seed + 1, 3)
    breaks = Mottle(14, 6, seed + 2)

    def at(x, k, t):
        base = blend(colour, light, (k / t) ** 2 * 0.6)
        n = m(x, k)
        f = 1.0 + mottle * n
        who = rg.owner[x]
        if who is not None and who[0] == "peak":
            cx, h, left, right = rg.peaks[who[1]]
            du = wrapped((x + 0.5) / SX, cx)
            v = k / SY
            if v < h:
                q = du / max((left if du < 0 else right) * (1 - v / h), 1e-6)
                slant, gl = looks[who[1]]
                f *= lit if q < slant * (1 - v / h) + 0.08 * n else dark
                if v < h * 0.88:
                    for g in gl:
                        if abs(q + 0.06 * n - g) < 0.024 * (1 + abs(g)):
                            f *= 0.88
                            break
            else:
                f *= lit
        if ledges and breaks(x, k) > -0.15:
            b = (k + 5 * lip[x] + 2 * n) % ledges
            if b >= ledges - 1:
                f *= 1.09
            elif b < 1.2:
                f *= 0.88
        if hash01(x, k, seed) < speckle:
            f *= 1.08
        return times(base, f)

    return at


def mesa_faces(rg, colour, light, seed, band=12):
    """A colour for each pixel of a range of buttes: version 4's ramp and its strata (bands `band` pixels deep,
    alternately darker, now wavy, each with a lip of light along its top), the cliffs' corners lit on the left and
    shaded on the right, cracks down the cliffs from their tops, and scree on the skirts."""
    m = Mottle(6, 12, seed)
    wav = wave(SKY_W, 40, seed + 1, 3)
    thick = Mottle(30, 9, seed + 2)
    r = rng(seed)
    cracks = [[(r.uniform(-hw * 0.85, hw * 0.85), r.uniform(0.15, 0.5), r.uniform(0, 6.283))
               for _ in range(1 + int(hw / 14))] for _, _, hw in rg.mesas]

    def at(x, k, t):
        base = blend(colour, light, (k / t) ** 2 * 0.6)
        n = m(x, k)
        f = 1.0 + 0.05 * n
        who = rg.owner[x]
        part, i = who if who is not None else ("skirt", -1)
        if part == "skirt":
            du = wrapped((x + 0.5) / SX, rg.mesas[i][0]) if i >= 0 else 0
            f *= (0.95 if du < 0 else 0.8) * (1.1 if hash01(x, k, seed) < 0.08 else 1.0)
        else:
            cx, h, hw = rg.mesas[i]
            du = wrapped((x + 0.5) / SX, cx)
            b = (k + 4 * wav[x] + 3 * thick(x, k)) / band
            if int(b) % 2 == 1:
                f *= 0.9
            if b - int(b) > 1 - 1.2 / band and thick(x + 400, k) > -0.3:
                f *= 1.1
            edge = (hw * 0.5 if part == "tier" else hw) - abs(du)
            if edge < 0.08 * h + 0.8:
                f *= 1.12 if du < 0 else 0.78
            for cu, depth, ph in cracks[i]:
                if abs(du - cu - 0.5 * math.sin(k / 6 + ph)) < 0.22 and k > t - depth * t:
                    f *= 0.8
                    break
            if hash01(x, k, seed) < 0.03:
                f *= 1.08
        return times(base, f)

    return at


def ramp(top_colour, bottom_colour, mottle=0.06, seed=0, speckle=0.04, lines=0):
    """A plain colour for each pixel, lighter towards the top; `lines`, faint bands that many pixels apart (drifts of
    ash)."""
    m = Mottle(8, 6, seed)
    wav = wave(SKY_W, 60, seed + 1, 3)

    def at(x, k, t):
        f = 1.0 + mottle * m(x, k)
        if lines and (k + 4 * wav[x]) % lines < 1:
            f *= 1.1
        if hash01(x, k, seed) < speckle:
            f *= 1.08
        return times(blend(bottom_colour, top_colour, (k / t) ** 2 * 0.6), f)

    return at


def ridge_detail(rg, knots, scale, seed, amp=3.0):
    """A low ridge in front: version 4's knots, joined by lines broken by rock (its grit, a pixel of version 4 tall,
    gone)."""
    rg.add_ridge(knots, scale)
    rg.roughen(16, amp, seed, fade=8)


def haze(c, colour):
    """The haze over the lowest rows (version 4's three: four-fifths, then half), now graded over twenty."""
    for k in range(20):
        t = 0.8 if k < 3 else 0.8 - 0.3 * (k - 3) / 7 if k < 10 else 0.5 * (1 - (k - 10) / 10)
        for x in range(SKY_W):
            r, g, b, a = c.get(x, k)
            c.px[c.h - 1 - k][x] = (r + (colour[0] - r) * t, g + (colour[1] - g) * t, b + (colour[2] - b) * t,
                                    a + (255 - a) * t)


def soft(c, x0, k0, rx, ry, colour, alpha):
    """A soft glow, an ellipse `rx` by `ry` pixels, strongest at its middle."""
    for k in range(int(k0 - ry) - 1, int(k0 + ry) + 2):
        for x in range(int(x0 - rx) - 1, int(x0 + rx) + 2):
            d = ((x + 0.5 - x0) / rx) ** 2 + ((k + 0.5 - k0) / ry) ** 2
            if d < 1:
                c.over(x, k, colour, alpha * (1 - d) ** 2)


def plume(c, x0, k0, rise, colour, alpha, spread, widen, lean, seed, glow=None, lit=None):
    """Smoke or ash rising from (x0, k0): `rise` rows tall, leaning `lean` columns a row and meandering, `spread` +
    `widen` a row pixels to either side, billowing; `alpha` at its foot thinning to nothing at the top, its edges
    thinner than its middle, its opacity in twelve steps (a painted, not a sprayed, plume). `glow`: the crater's light
    on its foot; `lit`: the colour its left edge catches."""
    m = Mottle(5, 8, seed)
    edge = Mottle(12, 20, seed + 1)
    ph = rng(seed).uniform(0, 6.283)
    for j in range(int(rise)):
        s = j / rise
        mid = x0 + lean * j + 5 * math.sin(j / 23 + ph) * s
        hw = (spread + widen * j) * (1.3 + 0.25 * math.sin(j / 11 + ph * 1.7) + 0.12 * math.sin(j / 4.3 + ph))
        a_row = alpha * (1 - s) ** 0.9
        k = int(k0) + j
        for x in range(int(mid - hw * 1.2) - 1, int(mid + hw * 1.2) + 2):
            d = abs(x + 0.5 - mid) / hw + 0.3 * edge(x, k)
            dens = a_row * (1 - smoothstep(0.4, 1.05, d)) * (0.72 + 0.28 * m(x, k))
            dens = round(dens * 12) / 12
            if dens <= 0:
                continue
            col = colour
            if lit is not None and x + 0.5 < mid:
                col = blend(col, lit, min(1.0, (mid - x - 0.5) / hw) * 0.5)
            if glow is not None and j < 40:
                col = blend(col, glow, (1 - j / 40) ** 2 * 0.75)
            c.over(x, k, col, dens)


def vein(c, x, k, inside, out, r, hot, warm, cool, crust, length=1.0):
    """A thread of lava running down a slope from (x, k): drifting `out` (1 right, -1 left) and meandering, kept
    `inside(x, k)` the slope, glowing hot at its head and cooling as it runs, patched with crust; it may fork once."""
    rate, amp, per, ph = r.uniform(0.1, 0.28), r.uniform(0.6, 1.8), r.uniform(16, 38), r.uniform(0, 6.283)
    fork = r.uniform(0.25, 0.6) if r.random() < 0.35 else None
    crusting = r.randrange(1 << 30)
    k = int(k)
    top, x0 = k, x
    end = max(6, int(k * (1 - length)))
    while k > end:
        j = top - k
        x = x0 + out * rate * j + amp * (math.sin(2 * math.pi * j / per + ph) - math.sin(ph))
        x = inside(x, k)
        s = j / max(top, 1)
        col = blend(hot, warm, min(1.0, s / 0.08)) if s < 0.08 else blend(warm, cool, min(1.0, (s - 0.08) / 0.7))
        if hash01(crusting, j // 3) < 0.22 and s > 0.12:
            col = crust
        for px in range(int(x - 2), int(x + 3)):
            cover = max(0.0, min(px + 1, x + 0.65) - max(px, x - 0.65))
            if cover > 0:
                c.over(px, k, col, cover)
            elif abs(px + 0.5 - x) < 1.8:
                c.over(px, k, warm, 0.14 * (1 - s))
        if fork is not None and s >= fork:
            vein(c, x, k, inside, -out if r.random() < 0.5 else out, r, warm, warm, cool, crust, length=r.uniform(0.3, 0.7))
            fork = None
        k -= 1


def volcano(c, cx, ht, half, crater, body, light, hot, warm, cool, crust, veins, seed):
    """A volcano on the skyline (version 4's: centre `cx`, height `ht`, `half` its half-width at the foot, `crater`
    the half-width of its glowing top, in its units): a cone, a little concave, shaded and ribbed, its crater glowing,
    lava running down from it (`veins`: where each starts, in version 4's columns from the middle). Returns where the
    crater is (column, row), for its plume."""
    x0, rr, cc, hp = cx * SX, half * SX, crater * SX, ht * SY
    n = wave(SKY_W, 10, seed, 3)
    rg = Range()
    for x in range(int(x0 - rr) - 1, int(x0 + rr) + 2):
        d = abs(x + 0.5 - x0)
        if d <= cc:
            v = hp - 1.5 * (1 - (d / cc) ** 2)
        elif d < rr:
            v = hp * ((rr - d) / (rr - cc)) ** 1.12 + 1.5 * n[x % SKY_W] * min(1.0, (rr - d) / 30)
        else:
            continue
        rg.lift(x, max(0.0, v), ("cone", 0))
    m = Mottle(4, 20, seed)
    rr0 = rng(seed)
    ribs = [rr0.uniform(0.12, 0.95) * s for s in (-1, 1) for _ in range(3)]

    def at(x, k, t):
        q = (x + 0.5 - x0) / max(cc + (rr - cc) * (1 - k / hp), 1)
        nn = m(x, k)
        f = (1.06 if q < 0.05 * nn else 0.82) * (1 + 0.045 * nn)
        if any(abs(q + 0.05 * nn - g) < 0.025 for g in ribs) and k < hp * 0.9:
            f *= 0.86
        if hash01(x, k, seed) < 0.03:
            f *= 1.1
        return times(blend(body, light, k / hp), f)

    paint(c, rg.h, at)
    # The crater: its top rows glowing (version 4's two, hot over warm), hottest at the top, and a glow over it.
    for x in range(int(x0 - cc * 1.15), int(x0 + cc * 1.15) + 1):
        t = rg.h[x % SKY_W]
        full = int(t)
        for k in range(max(0, full - 6), full):
            c.put(x, k, hot if k >= full - 2 else warm)
        if t - full > 0.02:
            c.over(x, full, hot, t - full)
    soft(c, x0, hp + 3, cc * 1.9, 16, warm, 0.5)

    def inside(x, k):
        w = cc + (rr - cc) * (1 - (k / hp) ** (1 / 1.12)) - 3
        return min(max(x, x0 - w), x0 + w)

    r = rng(seed + 7)
    for dx in veins:
        x = x0 + dx * SX
        vein(c, x, rg.h[int(x) % SKY_W] - 2.5, inside, 1 if dx > 0 else -1, r, hot, warm, cool, crust)
    return x0, hp


def streaks(c, seed, count, rows, lengths, colour, fringe, alpha):
    """Long thin streaks of cloud, tapered at their ends, patchy along their length, some with a fainter one beside."""
    r = rng(seed)
    m = Mottle(10, 4, seed)
    for _ in range(count):
        x0, k0, ln = r.uniform(0, SKY_W), r.uniform(*rows), r.uniform(*lengths)
        thick, sag = r.uniform(1.2, 3.4), r.uniform(-5, 5)
        lanes = [(0.0, 1.0)] + ([(r.choice((-1, 1)) * r.uniform(3, 7), 0.5)] if r.random() < 0.6 else [])
        for off, strength in lanes:
            for i in range(int(ln)):
                s = i / ln
                taper = math.sin(math.pi * s) ** 0.7
                kc = k0 + off + sag * math.sin(math.pi * s)
                th = thick * taper * (0.7 if off else 1.0)
                x = int(x0 + i)
                a = alpha * strength * taper * (0.55 + 0.45 * (m(x, kc) + 1) / 2)
                for k in range(int(kc - th) - 1, int(kc + th) + 2):
                    d = abs(k + 0.5 - kc)
                    cover = max(0.0, min(1.0, th + 0.5 - d))
                    if cover > 0:
                        c.over(x, k, colour if d < th * 0.5 else fringe, round(a * cover * 12) / 12)


def line(c, a, b, colour, alpha):
    """A thin straight line from `a` to `b` (column, row), steeper than it's wide, each row's pixel shared between
    the two columns it falls across."""
    (xa, ka), (xb, kb) = a, b
    if ka > kb:
        (xa, ka), (xb, kb) = (xb, kb), (xa, ka)
    for k in range(int(ka), int(kb) + 1):
        x = xa + (xb - xa) * (k - ka) / max(kb - ka, 1e-6)
        i, f = int(math.floor(x)), x - math.floor(x)
        c.over(i, k, colour, alpha * (1 - f))
        c.over(i + 1, k, colour, alpha * f)


def mast(c, x, base, seed):
    """One of the outpost's relay masts on a ridge (version 4's were a pixel wide and 16 tall): a lattice tower 64
    pixels tall, two wide, with a crossbar, guy wires down to the ground either side, a whip aerial and its red
    beacon."""
    dark, lit = (40, 38, 36), (66, 62, 56)
    top = base + 56
    for k in range(base - 2, top):
        c.put(x, k, lit)
        c.put(x + 1, k, dark)
        if (k - base) % 6 == 0:
            c.over(x - 1, k, dark, 0.7)
            c.over(x + 2, k, dark, 0.7)
    for dx in range(-3, 5):
        c.put(x + dx, base + 40, dark)
    for k in range(top, top + 8):
        c.put(x, k, dark)
    for side in (-1, 1):
        line(c, (x + 0.5 + side * 20, base - 3), (x + 0.5 + side, base + 38), dark, 0.45)
    c.put(x, top + 8, (255, 40, 30))
    c.put(x + 1, top + 8, (255, 40, 30))
    c.put(x, top + 9, (255, 120, 100))
    soft(c, x + 1, top + 9, 4, 7, (255, 40, 30), 0.45)


def hell_skyline(path):
    """Hell's skyline: far jagged peaks in the red haze, flat-topped mesas nearer, a low black ridge in front with
    lava glowing between, two volcanoes smoking and glowing at their craters, dark streaks of cloud. Transparent
    above, so the sky's own colours show."""
    c = Strip()
    streaks(c, 601, 34, (268, 480), (60, 280), (40, 6, 6), (60, 10, 8), 0.5)
    vast = Range()
    vast.add_peaks(v4_peaks(609, 12, 50, 84, 60))
    vast.roughen(48, 7, 611)
    vast.roughen(8, 2, 616, fade=30)
    paint(c, vast.h, faces(vast, (150, 26, 16), (170, 36, 20), 610, lit=1.05, dark=0.9, gullies=5))
    far = Range()
    far.add_peaks(v4_peaks(602, 34, 22, 60, 30))
    far.roughen(32, 4, 612)
    far.roughen(6, 2.2, 617, fade=30)
    paint(c, far.h, faces(far, (98, 14, 10), (130, 26, 14), 603), rim=(196, 58, 24))
    # Two volcanoes in the far range: a cone, a glowing crater, lava down its flanks, smoke above.
    for cx, ht, seed in ((300, 50, 620), (790, 42, 630)):
        x0, top = volcano(c, cx, ht, 40, 4, (96, 16, 12), (124, 26, 16), (255, 200, 80), (255, 120, 30),
                          (200, 50, 14), (120, 26, 10), (-3, 2, -2, 3, 1), seed)
        plume(c, x0, top + 2, 150, (34, 8, 8), 0.8, 4, 1 / 5, 1 / 8, seed + 1, glow=(150, 50, 18))
    mid = Range()
    mid.add_mesas(v4_mesas(604, 14, 14, 30, 22), tiers=range(0, 14, 2))
    mid.roughen(12, 1.6, 613, fade=20)
    paint(c, mid.h, mesa_faces(mid, (56, 8, 8), (84, 16, 12), 605), rim=(150, 40, 18), rim_depth=2.5)
    # The near ridge, and lava glowing in its gaps, in front of the mesas.
    near = Range()
    ridge_detail(near, v4_ridge(606, 6, 4, 90), 1.0, 614)
    crust = Mottle(6, 3, 615)
    gaps = [near.h[x] < 4 * SY for x in range(SKY_W)]
    for x in range(SKY_W):
        if gaps[x]:
            for k in range(12):
                col = (255, 150, 40) if k < 3 else (255, 105, 22)
                if crust(x, k) > 0.45:
                    col = (170, 40, 12)
                c.put(x, k, col)
            for k in range(12, 18):
                c.over(x, k, (255, 90, 20), 0.35 * (18 - k) / 6)
    reach = [min((abs(d) for d in range(-10, 11) if gaps[(x + d) % SKY_W]), default=99) for x in range(SKY_W)]
    dark = ramp((36, 8, 6), (24, 4, 4), 0.06, 607, 0.05)

    def near_at(x, k, t):
        col = dark(x, k, t)
        return blend(col, (255, 90, 20), 0.35 * (1 - reach[x] / 10) * (1 - k / 14)) if reach[x] < 10 and k < 14 else col

    paint(c, near.h, near_at)
    haze(c, (176, 46, 18))
    c.save(path)


def crag_skyline(path):
    """The outpost's skyline: grey crags in three ranges fading into the ochre dusk, the far one pale and broken, the
    middle one stepped into ledges, the near one dark, with the odd relay mast of the outpost's blinking red.
    Transparent above."""
    c = Strip()
    far = Range()
    far.add_peaks(v4_peaks(701, 30, 18, 46, 34))
    far.add_ridge(v4_ridge(702, 16, 8, 50), 0.8)
    far.roughen(28, 6, 711)
    far.roughen(8, 3, 714, fade=20)
    paint(c, far.h, faces(far, (116, 106, 90), (136, 124, 104), 703, lit=1.05, dark=0.9), rim=(160, 146, 118))
    mid = Range()
    mid.add_peaks(v4_peaks(704, 46, 10, 30, 18))
    mid.roughen(20, 3, 712)
    # Crags: the slopes stepped into ledges (version 4 cut them every three of its rows, as stairs; now benches).
    step = 3 * SY
    for x in range(SKY_W):
        v = mid.h[x]
        q = v / step
        mid.h[x] = 0.55 * step * (int(q) + (q - int(q)) ** 3.5) + 0.45 * v
    paint(c, mid.h, faces(mid, (78, 72, 64), (96, 88, 78), 705, lit=1.1, dark=0.82, ledges=9), rim=(116, 106, 90),
          rim_depth=2)
    near = Range()
    ridge_detail(near, v4_ridge(706, 6, 3, 120), 1.0, 713)
    paint(c, near.h, ramp((56, 52, 46), (44, 40, 36), 0.06, 707, 0.05))
    r = rng(708)
    for _ in range(5):
        x = r.randrange(V4_W) * 2
        mast(c, x, int(max(far.h[x], mid.h[x])) - 1, 709)
    haze(c, (166, 140, 100))
    c.save(path)


def ash_skyline(path):
    """The Ashfall's skyline: black volcanoes against the burnt-orange glow, lava down their flanks, plumes of ash
    rising grey from their craters; low ridges of ash in front. Transparent above."""
    c = Strip()
    far = Range()
    far.add_peaks(v4_peaks(722, 22, 20, 52, 40))
    far.roughen(36, 4, 731)
    far.roughen(6, 1.5, 733, fade=30)
    paint(c, far.h, faces(far, (60, 44, 40), (80, 58, 50), 723), rim=(150, 80, 40))
    for i, (cx, ht) in enumerate(((140, 64), (470, 76), (760, 58))):
        seed = 740 + 10 * i
        x0, top = volcano(c, cx, ht, 56, 5, (20, 16, 16), (34, 26, 24), (255, 190, 80), (255, 120, 30),
                          (190, 56, 18), (90, 30, 14), (-3, 2, 4), seed)
        plume(c, x0, top + 2, 192, (96, 90, 88), 0.82, 6, 1 / 6, 1 / 6, seed + 1, glow=(200, 110, 60),
              lit=(150, 140, 132))
    near = Range()
    ridge_detail(near, v4_ridge(724, 7, 3, 110), 1.0, 732, amp=2.0)
    paint(c, near.h, ramp((96, 92, 88), (70, 66, 64), 0.05, 725, 0.04, lines=5))
    haze(c, (122, 90, 70))
    c.save(path)


SKYLINES = {"hell-skyline.png": hell_skyline, "crag-skyline.png": crag_skyline, "ash-skyline.png": ash_skyline}
