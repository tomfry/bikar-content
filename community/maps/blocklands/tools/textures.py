"""The Blocklands' textures: pixel art drawn here pixel by pixel, in the map's own palette and patterns (no picture is
copied, traced or colour-picked from anywhere). Each tiles: what runs off one edge comes back on the other.

One pixel size for everything: a block is a metre, and a metre is 16 pixels. The ground's pictures are 64 px over the
4 m of a ground block, drawn as sixteen blocks of a metre, so its big steps read as stacks of the same blocks that the
trees and cottages are built of. Run make_map.py to write them.

- turf-top: four greens scattered pixel by pixel over a slow noise, each metre a shade of its own, a yellow-green seed
  head here and there.
- earth-turf (the ground's sides) and earth-side (the crags' and the falls'): a warm brown earth in five tones with
  pebbles, each metre's block a shade of its own; along the top a lip of turf hanging 3 to 6 px.
- rock-block, stone: grey-blue rock in short level flakes, lighter above and darker below; dressed stone in courses.
- cobbles: stones of uneven sizes grown outwards from scattered middles, dark between them.
- planks: four boards to the metre, their ends staggered, each its own shade.
- leaves, needles, blossom, bark, birch-bark: the plants' own pixels, laid on them in the world's metres (`project`).
  Dark gaps are drawn in, not cut out, so a crown never shimmers.
- road-earth: packed earth in tan with gravel, worn paler where the wheels run."""

import math

from kit import Canvas, rng, shade, write_png


def lerp(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(len(a)))


def noise_field(size, cells, seed):
    """Smooth noise that tiles, 0-1: a `cells` x `cells` lattice of random values, blended (wraps at the edges)."""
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


def scatter(c, x0, y0, w, h, tones, r, weights=None):
    """Fills a patch with single pixels drawn from `tones`."""
    for y in range(y0, y0 + h):
        for x in range(x0, x0 + w):
            c.set(x, y, r.choices(tones, weights)[0] + (255,))


def metres(size, seed, spread):
    """A shade for each metre of a picture `size` px wide (16 px a metre): neighbouring blocks differ a little."""
    r = rng(seed)
    n = size // 16
    k = [[1 + r.uniform(-spread, spread) for _ in range(n)] for _ in range(n)]
    return lambda x, y: k[y % size // 16][x % size // 16]


TURF = [(92, 176, 52), (104, 190, 58), (80, 160, 46), (118, 204, 66)]
EARTH = [(140, 98, 64), (124, 86, 56), (156, 112, 74), (110, 76, 50), (168, 124, 84)]
ROCK = [(134, 138, 148), (122, 126, 137), (146, 150, 159), (110, 114, 126)]


def turf_top(path, s=64):
    r, slow, own = rng(201), noise_field(s, 8, 202), metres(s, 204, 0.045)
    c = Canvas(s)
    for y in range(s):
        for x in range(s):
            v = slow(x, y) * 0.5 + r.random() * 0.62
            px = TURF[2] if v < 0.3 else TURF[0] if v < 0.58 else TURF[1] if v < 0.9 else TURF[3]
            if r.random() < 0.012:
                px = (170, 214, 84)
            # Each metre's own shade, its far edges a touch darker, so the grid can just be read.
            k = own(x, y) * (0.93 if x % 16 == 15 or y % 16 == 15 else 1.0)
            c.set(x, y, shade(px + (255,), k))
    c.save(path)


def earth(c, s, seed):
    r, own = rng(seed), metres(s, seed + 1, 0.07)
    for y in range(s):
        for x in range(s):
            px = r.choices(EARTH, (36, 26, 20, 12, 6))[0]
            k = own(x, y) * (0.86 if y % 16 == 15 else 0.93 if x % 16 == 15 else 1.05 if y % 16 == 0 else 1.0)
            c.set(x, y, shade(px + (255,), k))
    for _ in range(s * s // 220):       # pebbles: two or three pixels, lit above
        x, y = r.randrange(s), r.randrange(s)
        for dx, dy, k in ((0, 0, 1.12), (1, 0, 1.0), (0, 1, 0.8))[:r.choice((2, 3))]:
            c.set(x + dx, y + dy, shade((158, 146, 130, 255), k))


def earth_turf(path, seed=213, s=64):
    """Earth under a lip of turf, its depth wandering column by column."""
    c, r = Canvas(s), rng(seed)
    earth(c, s, seed + 1)
    for x in range(s):
        d = r.choice((3, 3, 4, 4, 5)) + (1 if r.random() < 0.18 else 0)
        for y in range(d):
            c.set(x, y, shade(r.choices(TURF, (30, 30, 24, 16))[0] + (255,), 1.0 if y < d - 1 else 0.84))
        c.set(x, d, shade(EARTH[3] + (255,), 0.82))
    c.save(path)


def rock_block(path, s=64):
    """Bare rock: level flakes 3 to 9 px long, each lit above and dark below, each metre a shade of its own."""
    r, own, c = rng(251), metres(s, 252, 0.06), Canvas(s)
    scatter(c, 0, 0, s, s, ROCK, r, (44, 30, 18, 8))
    for _ in range(s * s // 34):
        x, y, w = r.randrange(s), r.randrange(s), r.randrange(3, 10)
        for q in range(w):
            c.set(x + q, y, (160, 164, 172, 255) if q < w - 1 else (146, 150, 159, 255))
            if q:
                c.set(x + q, y + 1, (98, 102, 114, 255))
    for y in range(s):
        for x in range(s):
            c.set(x, y, shade(c.get(x, y), own(x, y) * (0.84 if y % 16 == 15 else 0.92 if x % 16 == 15 else 1.0)))
    c.save(path)


def stone(path, s=32):
    """Dressed stone for what's built: courses 8 px high, stones 16 px long set half over one another, a dark joint."""
    r, c = rng(221), Canvas(s)
    for row in range(4):
        for col in range(2):
            k = r.uniform(0.93, 1.07)
            for y in range(8):
                for x in range(16):
                    px = shade(r.choices(ROCK, (50, 24, 24, 4))[0] + (255,), k)
                    if y == 7 or x == 15:
                        px = (86, 90, 102, 255)
                    elif y == 0 or x == 0:
                        px = shade((166, 170, 178, 255), k)
                    c.set(col * 16 + x + (8 if row % 2 else 0), row * 8 + y, px)
    c.save(path)


def cobbles(path, s=32):
    """Rubble: every pixel belongs to the nearest of a scatter of stones; dark where two are as near as each other."""
    r, c = rng(106), Canvas(s)
    seeds = []
    for j in range(6):
        for i in range(5):
            seeds.append(((i + r.uniform(0.15, 0.85)) * s / 5, (j + r.uniform(0.15, 0.85)) * s / 6, r.uniform(0.86, 1.14)))

    def far(a, b):
        d = abs(a - b) % s
        return min(d, s - d)
    for y in range(s):
        for x in range(s):
            near = sorted((math.hypot(far(x, q[0]), far(y, q[1]) * 1.15), i) for i, q in enumerate(seeds))
            (d0, i), (d1, _) = near[:2]
            q = seeds[i]
            if d1 - d0 < 0.95:
                px = (78, 80, 90)
            else:
                up = ((y - q[1] + s / 2) % s) - s / 2 + 0.6 * (((x - q[0] + s / 2) % s) - s / 2)
                px = shade((144, 146, 154, 255), q[2] * (1.13 if up < -1.6 else 0.84 if up > 1.6 else 1.0) * r.uniform(0.97, 1.03))[:3]
            c.set(x, y, px + (255,))
    c.save(path)


def sand(path, s=64):
    r, slow, own = rng(231), noise_field(s, 8, 232), metres(s, 233, 0.03)
    c = Canvas(s)
    for y in range(s):
        for x in range(s):
            v = slow(x, y) * 0.4 + r.random() * 0.6
            px = (238, 222, 160) if v > 0.62 else (228, 210, 146) if v > 0.3 else (214, 194, 130)
            c.set(x, y, shade(px + (255,), own(x, y) * (0.95 if x % 16 == 15 or y % 16 == 15 else 1.0)))
    c.save(path)


def road_earth(path, s=128):
    """The road, 128 px over 8 m (v runs along it): packed earth and gravel, paler where the wheels run."""
    r, slow = rng(241), noise_field(s, 8, 242)
    tones = [(196, 158, 104), (184, 146, 94), (208, 172, 118), (170, 134, 86)]
    c = Canvas(s)
    for y in range(s):
        for x in range(s):
            v = slow(x, y) * 0.55 + r.random() * 0.5
            px = tones[3] if v < 0.22 else tones[1] if v < 0.42 else tones[0] if v < 0.74 else tones[2]
            wheel = min(abs(x - 34), abs(x - 94))
            c.set(x, y, shade(px + (255,), 1.05 if wheel < 7 else 1.0))
    for _ in range(300):
        x, y = r.randrange(s), r.randrange(s)
        c.set(x, y, (164, 156, 144, 255))
        c.set(x + 1, y, (186, 178, 164, 255))
        c.set(x, y + 1, (134, 112, 82, 255))
    c.save(path)


def planks(path, base=(202, 156, 94), seed=104, s=32):
    """Boards 4 px wide, eight to the picture: a dark line under each, its end staggered from its neighbours'."""
    r, c = rng(seed), Canvas(s)
    ends = [5, 21, 12, 29, 2, 18, 9, 25]
    for row in range(8):
        k = r.uniform(0.94, 1.06)
        for x in range(s):
            for y in range(4):
                px = shade(base + (255,), k * r.choice((0.97, 1.0, 1.0, 1.04)))
                if y == 3:
                    px = shade(base + (255,), 0.66)
                elif x == ends[row]:
                    px = shade(base + (255,), 0.72)
                elif y == 0:
                    px = shade(px, 1.07)
                c.set(x, row * 4 + y, px)
        for _ in range(3):              # a streak of grain
            x, y = r.randrange(s), r.choice((1, 2))
            for q in range(r.randrange(3, 7)):
                c.set(x + q, row * 4 + y, shade(base + (255,), 0.86))
    c.save(path)


def log(path, base=(118, 82, 50), seed=108, s=32):
    """A log's bark for posts and beams: ridges running along it (u), broken here and there."""
    r, c = rng(seed), Canvas(s)
    for y in range(s):
        x, k = 0, 1.0
        while x < s:
            n = r.randrange(3, 9)
            k = r.choice((0.7, 0.86, 1.0, 1.0, 1.14)) if y % 2 else r.choice((0.86, 1.0, 1.1, 1.18))
            for q in range(n):
                c.set(x + q, y, shade(base + (255,), k))
            x += n
    c.save(path)


def window(path, s=16):
    """A pane a metre square: pale glass in a thin timber frame, crossed by one bar, two slanting glints."""
    c = Canvas(s)
    for y in range(s):
        for x in range(s):
            px = (112, 184, 232)
            if (x + y) in (9, 10, 13) or (x + y) in (22, 23):
                px = (196, 230, 250)
            if x in (0, 15) or y in (0, 15):
                px = (122, 84, 50)
            elif y == 8:
                px = (146, 104, 64)
            elif x == 1 or y == 1:
                px = (84, 148, 200)
            c.set(x, y, px + (255,))
    c.save(path)


def door(path, s=32):
    """A door a metre wide and two tall, in the picture's left half: four upright boards in teal, a porthole of glass
    high in it, an iron band across. Its right half is the same teal for shutters."""
    r, c = rng(112), Canvas(s)
    teal = (38, 122, 122, 255)
    for y in range(s):
        for x in range(s):
            px = shade(teal, r.choice((0.95, 1.0, 1.0, 1.06)) * (0.92 if x // 4 % 2 else 1.0))
            if x % 4 == 3:
                px = shade(teal, 0.62)
            if x in (0, 15) or y in (0, 31):
                px = shade(teal, 0.5)
            c.set(x, y, px)
    c.rect(5, 4, 6, 6, (24, 70, 74, 255))
    c.rect(6, 5, 4, 4, (128, 196, 236, 255))
    c.rect(6, 5, 2, 1, (214, 240, 252, 255))
    for y in (14, 26):
        c.rect(1, y, 14, 2, (66, 68, 80, 255))
        c.rect(1, y, 14, 1, (98, 102, 116, 255))
    c.rect(12, 18, 2, 2, (240, 200, 84, 255))
    c.save(path)


def lamp(path, s=16):
    """A block lantern's side: a bright square of light in an iron frame with one bar down it."""
    r, c = rng(116), Canvas(s)
    for y in range(s):
        for x in range(s):
            d = max(abs(x - 7.5), abs(y - 7.5))
            px = (255, 246, 196) if d < 3 else (255, 220, 120) if d < 5 else (246, 178, 66)
            px = shade(px + (255,), r.choice((0.95, 1.0, 1.0)))
            if d > 6 or x in (7, 8) and d > 4:
                px = (52, 48, 58, 255) if (x + y) % 5 else (74, 70, 82, 255)
            c.set(x, y, px)
    c.save(path)


# MARK: The plants' own pixels (32 px over 2 m, each drawn 8 px square: they're laid in the world, smoothed)

def big(c, path, k=8):
    s = c.size
    write_png(path, [[c.px[y // k][x // k] for x in range(s * k)] for y in range(s * k)], s * k)


def foliage(path, seed, tones, weights, gap, gaps, s=32):
    """Leaves: pixels in a few tones, with dark gaps two or three pixels across between them."""
    r, c = rng(seed), Canvas(s)
    scatter(c, 0, 0, s, s, tones, r, weights)
    for _ in range(gaps):
        x, y = r.randrange(s), r.randrange(s)
        for dx, dy in r.choice((((0, 0), (1, 0)), ((0, 0), (0, 1)), ((0, 0), (1, 0), (1, 1)), ((0, 0), (0, 1), (1, 1)), ((0, 0),))):
            c.set(x + dx, y + dy, gap + (255,))
        c.set(x, y - 1, tones[-1] + (255,))     # a lit leaf over each gap
    big(c, path)


def needles(path, s=32):
    """Needles: short upright strokes, dark between them."""
    r, c = rng(124), Canvas(s)
    scatter(c, 0, 0, s, s, [(120, 120, 120), (136, 136, 136), (104, 104, 104)], r)
    for _ in range(86):
        x, y, n = r.randrange(s), r.randrange(s), r.randrange(2, 5)
        k = r.choice((44, 58, 176, 196))
        for q in range(n):
            c.set(x, y + q, (k, k, k, 255))
    big(c, path)


def bark(path, s=32):
    """Bark: ridges two or three pixels wide running up it, their edges wandering."""
    r, c = rng(126), Canvas(s)
    for x in range(s):
        k, y = r.choice((0.62, 0.9, 1.0, 1.16)) if x % 3 else 0.6, 0
        while y < s:
            n = r.randrange(3, 10)
            v = 128 * k * r.choice((0.88, 1.0, 1.0, 1.14))
            for q in range(n):
                c.set(x, y + q, (v, v, v, 255))
            y += n
    big(c, path)


def hay(path, s=32):
    """Straw, 32 px over 2 m: short strokes lying across it in five yellows, two bands of twine down it."""
    r, c = rng(130), Canvas(s)
    tones = [(228, 190, 78), (242, 208, 100), (212, 170, 62), (196, 152, 52), (250, 224, 130)]
    for y in range(s):
        x = 0
        while x < s:
            n, px = r.randrange(2, 7), r.choices(tones, (34, 26, 22, 12, 6))[0]
            for q in range(n):
                c.set(x + q, y, px + (255,))
            x += n
    for x in (7, 24):
        for y in range(s):
            c.set(x, y, (158, 84, 48, 255) if y % 4 else (120, 60, 36, 255))
    c.save(path)


def birch_bark(path, s=32):
    """A birch's bark: pale, with short dark dashes across it."""
    r, c = rng(127), Canvas(s)
    scatter(c, 0, 0, s, s, [(222, 222, 222), (234, 234, 234), (208, 208, 208)], r)
    for _ in range(34):
        x, y, n = r.randrange(s), r.randrange(s), r.randrange(2, 6)
        for q in range(n):
            c.set(x + q, y, (58, 54, 54, 255))
        c.set(x + n // 2, y + 1, (96, 92, 92, 255))
    big(c, path)


def stone_pixels(path, s=32):
    r, c = rng(129), Canvas(s)
    scatter(c, 0, 0, s, s, [(128, 128, 128), (140, 140, 140), (114, 114, 114)], r)
    for _ in range(36):
        x, y, w = r.randrange(s), r.randrange(s), r.randrange(2, 7)
        for q in range(w):
            c.set(x + q, y, (164, 164, 164, 255))
            c.set(x + q + 1, y + 1, (86, 86, 86, 255))
    big(c, path)


def sky_clouds(path):
    """The sky picture (1024 x 128, a strip round the horizon): far-off flat clouds, each a few long slabs in squares of
    8 px, white with a cool underside; clear sky between (transparent)."""
    w, h, r = 1024, 128, rng(110)
    cell = 8
    cols, rows = w // cell, h // cell
    filled = [[False] * cols for _ in range(rows)]
    for _ in range(15):
        cx, base, length = r.randrange(cols), r.randrange(5, 12), r.randrange(6, 17)
        for i in range(length):
            filled[base][(cx + i) % cols] = True
            if 1 < i < length - 2 and length > 7:
                filled[base - 1][(cx + i) % cols] = True
    px = []
    for y in range(h):
        line, row = [], y // cell
        for x in range(w):
            col = x // cell
            if not filled[row][col]:
                line.append((0, 0, 0, 0))
            else:
                line.append((255, 255, 255, 236) if row + 1 >= rows or filled[row + 1][col] else (222, 234, 250, 230))
        px.append(line)
    write_png(path, px, w, h)


def snow_top(path, s=64):
    r, own, c = rng(261), metres(s, 262, 0.012), Canvas(s)
    for y in range(s):
        for x in range(s):
            px = r.choices([(244, 248, 252), (252, 254, 255), (230, 238, 248)], (60, 25, 15))[0]
            c.set(x, y, shade(px + (255,), own(x, y) * (0.975 if x % 16 == 15 or y % 16 == 15 else 1.0)))
    c.save(path)


def snow_side(path, s=64):
    """Earth under a lip of snow 4 to 7 px deep."""
    r, c = rng(271), Canvas(s)
    earth(c, s, 272)
    for x in range(s):
        d = r.choice((4, 5, 5, 6, 7))
        for y in range(d):
            c.set(x, y, (244, 248, 252, 255) if y < d - 1 else (214, 226, 242, 255))
    c.save(path)


def banner(path):
    """The start's banner, 64 px: BLOCK in its upper half and LANDS in its lower, in the map's own blocky letters (a
    5 x 7 font drawn here), cream on cobalt between two rows of yellow checks. 16 pixels a metre, as everything."""
    font = {
        "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
        "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
        "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
        "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
        "C": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
        "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
        "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
        "D": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
        "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    }
    s = 64
    blue = (36, 78, 184, 255)
    c = Canvas(s, blue)
    for top, word in ((0, "BLOCK"), (32, "LANDS")):
        for y in (0, 1, 2, 3, 28, 29, 30, 31):
            for x in range(s):
                c.set(x, top + y, (252, 212, 60, 255) if (x // 4 + y // 4 + top // 32) % 2 else blue)
        for n, ch in enumerate(word):
            for j, row in enumerate(font[ch]):
                for i, bit in enumerate(row):
                    if bit == "1":
                        c.rect(3 + n * 12 + i * 2 + 1, top + 9 + j * 2 + 1, 2, 2, (20, 40, 110, 255))
            for j, row in enumerate(font[ch]):
                for i, bit in enumerate(row):
                    if bit == "1":
                        c.rect(3 + n * 12 + i * 2, top + 9 + j * 2, 2, 2, (252, 246, 226, 255))
    c.save(path)


def jersey(path, colours, seed, emblem):
    """A rider's jersey art (512 px, AGENTS.md "Jerseys"): a band of big pixel squares round the chest and back in the
    team's colours, the sleeves in a chequer, and the team's emblem (a block, drawn as three faces) on the back. The
    rest is clear, so the skin's own colour is the cloth."""
    s, r = 512, rng(seed)
    clear = (0, 0, 0, 0)
    px = [[clear for _ in range(s)] for _ in range(s)]
    cell = 32
    for y in range(176, 272, cell):
        for x in range(0, s, cell):
            col = colours[r.randrange(len(colours))] + (255,)
            for yy in range(y, y + cell):
                for xx in range(x, x + cell):
                    edge = (yy - y) in (0, cell - 1) or (xx - x) in (0, cell - 1)
                    px[yy][xx] = tuple(int(v * 0.7) for v in col[:3]) + (255,) if edge else col
    for y in range(61, 141):
        for x in range(s):
            if ((x // 16) + (y // 16)) % 2 == 0:
                px[y][x] = colours[0] + (255,)
    cx, cy, k = 256, 312, 10
    top, left, right = emblem
    for j in range(-4, 5):
        for i in range(-4, 5):
            if abs(i) + abs(j) <= 4:
                for yy in range(k):
                    for xx in range(k):
                        px[cy - 40 + j * k // 2 + yy][cx + i * k + xx] = top + (255,)
    for j in range(0, 4):
        for i in range(-4, 0):
            for yy in range(k):
                for xx in range(k):
                    px[cy - 16 + j * k + abs(i) * 2 + yy][cx + i * k + xx] = left + (255,)
        for i in range(0, 4):
            for yy in range(k):
                for xx in range(k):
                    px[cy - 16 + j * k + (i + 1) * 2 + yy][cx + i * k + xx] = right + (255,)
    write_png(path, px, s)


def make_all(folder):
    t = folder + "/textures/"
    turf_top(t + "turf-top.png")
    earth_turf(t + "earth-turf.png")
    earth_turf(t + "earth-side.png", seed=218)
    stone(t + "stone.png")
    sand(t + "sand.png")
    rock_block(t + "rock-block.png")
    snow_top(t + "snow-top.png")
    snow_side(t + "snow-side.png")
    road_earth(t + "road-earth.png")
    planks(t + "planks.png")
    planks(t + "planks-roof.png", base=(158, 84, 58), seed=105)
    log(t + "log.png")
    cobbles(t + "cobbles.png")
    window(t + "window.png")
    door(t + "door.png")
    lamp(t + "lamp.png")
    hay(t + "hay.png")
    foliage(t + "leaves.png", 121, [(118, 118, 118), (136, 136, 136), (98, 98, 98), (166, 166, 166)], (38, 30, 28, 4), (30, 34, 34), 70)
    foliage(t + "blossom.png", 122, [(196, 196, 196), (214, 214, 214), (176, 176, 176), (238, 238, 238)], (38, 30, 28, 4), (104, 84, 96), 46)
    needles(t + "needles.png")
    bark(t + "bark.png")
    birch_bark(t + "birch-bark.png")
    stone_pixels(t + "stone-pixels.png")
    banner(t + "banner.png")
    sky_clouds(t + "sky-clouds.png")
    jersey(t + "jersey-meadow.png", [(70, 160, 60), (110, 196, 80), (230, 210, 90)], 121, ((140, 214, 100), (70, 150, 60), (50, 110, 44)))
    jersey(t + "jersey-cobble.png", [(150, 150, 164), (110, 112, 128), (200, 200, 210)], 122, ((210, 210, 220), (150, 150, 164), (100, 100, 116)))
    jersey(t + "jersey-lantern.png", [(250, 200, 60), (40, 84, 190), (250, 236, 180)], 123, ((255, 220, 90), (230, 170, 40), (190, 130, 30)))
    jersey(t + "jersey-orchard.png", [(220, 70, 60), (250, 140, 60), (250, 220, 120)], 124, ((250, 120, 90), (210, 60, 50), (160, 40, 40)))
