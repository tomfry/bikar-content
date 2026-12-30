"""The Blocklands, a map for Bikar built of blocks: run `python3 tools/make_map.py` in the map's folder (plain Python 3,
nothing to install) and it writes every file of the map from this script and its helpers (textures.py, models.py, and
the characters' people.py when it's there): map.json (three courses, the country, the lakes and hills), theme.json (the
look: the ground built of blocks, turf on top and earth on the sides, and the map's own plants), props.json and scenes/
(what stands along the roads and out in the country), materials.json, models/, textures/, life.json (the clouds),
skins/, crowds.json and cast.json (the riders). preview.png is a picture of the ride, kept as it is.

Inspired by block-built worlds, and made new for Bikar: every name, picture and model here is the map's own. See
AGENTS.md (in the repository's root) for the formats."""

import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from kit import Route, heading, rng  # noqa: E402
import models  # noqa: E402
import textures  # noqa: E402

FOLDER = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLOCK = 4  # metres a block, as theme.json's ground.blocks.size


def write_json(path, value, indent=1, sort_keys=False):
    with open(os.path.join(FOLDER, path), "w") as f:
        json.dump(value, f, indent=indent, ensure_ascii=False, sort_keys=sort_keys)
        f.write("\n")


def whole(v):
    """Whole numbers written without their `.0`, as Bikar writes a map.json."""
    if isinstance(v, dict):
        return {k: whole(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [whole(x) for x in v]
    return int(v) if isinstance(v, float) and v.is_integer() else v


# MARK: The roads

# Blocklands Loop: rolling farmland. East along Lantern Lane past the farms, up the Staircase on the fields' east side, along
# the ridge under the Stacks, down through Cubewood and back east to the Brickyard Sprint and the line.
LOOP = [(0, 900), (500, 950), (1000, 900), (1450, 700), (1700, 350), (1750, -50), (1600, -450), (1300, -750), (900, -950),
        (400, -1050), (-100, -1000), (-600, -850), (-1000, -600), (-1300, -250), (-1400, 150), (-1300, 550), (-1000, 850),
        (-500, 950)]
LOOP = [(round(x * 1.12), round(y * 1.12)) for (x, y) in LOOP]

# Lantern Lake: flat, fast and short, round the lake in the middle of the vale.
LAKE_LAP = [(-800, 430), (0, 410), (800, 430), (1020, 260), (1020, -260), (800, -520), (0, -580), (-800, -520),
            (-1020, -260), (-1020, 260)]

# Crag Pass: the mountain lap. North from Long Water up the switchbacks of the Pass through the crags, under the stone
# arch at the top, west along the High Cols, down past the falls, and home flat along Long Water.
_PASS = [(-2300, -2000), (-2300, -2600), (-2350, -3000), (-2200, -3300), (-2500, -3500), (-2200, -3700), (-2500, -3900),
         (-2250, -4150), (-2400, -4450), (-2800, -4700), (-3300, -4800), (-3800, -4700), (-4300, -4500), (-4700, -4100),
         (-4900, -3600), (-4900, -3100), (-4700, -2700), (-4600, -2000), (-4100, -1850), (-3600, -1800), (-3100, -1850),
         (-2700, -1900)]
PASS = [(round(-2300 + 1.4 * (x + 2300)), round(-1900 + 1.4 * (y + 1900))) for (x, y) in _PASS]

# Each profile: (metres, gradient %, name, kind); a None length takes what's left of the lap, and the one marked
# "balance" is set so the lap climbs exactly what it descends.
LOOP_PROFILE = [(0.075, 0, None, None), (0.065, 1.5, None, None), (0.15, 4.0, "The Staircase", None), (0.055, 5.5, None, None),
                (0.10, 0.5, None, None), (0.08, -4.0, None, None), (0.08, -5.0, None, None), (0.08, 0, None, None),
                (0.05, 4.5, "Pine Stack", None), (0.06, -3.5, None, None), (0.07, "balance", None, None),
                (0.045, 0, "Brickyard Sprint", "sprint"), (None, 0, None, None)]
LAKE_PROFILE = [(0.14, 0, None, None), (0.10, 3.0, "Jetty Rise", None), (0.10, -3.0, None, None), (0.28, 0, None, None),
                (0.08, 2.5, "Cobble Kick", None), (0.08, "balance", None, None), (0.08, 0, "Lantern Sprint", "sprint"),
                (None, 0, None, None)]
# The Pass's in metres, laid on its geometry: the climb from the foot (point 1) to the top (point 8), the High Cols, the
# drop past the falls, the Pillar Kick, and the flat run home along Long Water with its sprint.
PASS_PROFILE = [(850, 1.0, None, None), (900, 5.0, "Crag Pass", None), (900, 6.5, None, None), (900, 7.5, None, None),
                (900, 6.0, None, None), (2100, -0.5, None, None), (1000, -6.0, None, None), (1000, -7.5, None, None),
                (1000, -6.5, None, None), (630, 4.5, "Pillar Kick", None), (1000, "balance", None, None),
                (1900, 0, None, None), (400, 0, "Riverside Sprint", "sprint"), (None, 0, None, None)]


def legs(profile, length):
    """The legs of a profile for a lap `length` metres long (shares of it, or metres): whole metres that add up to it,
    climbing what they descend."""
    out, used = [], 0
    for share, grade, name, kind in profile:
        n = 0 if share is None else (round(share * length) if share < 1 else share)
        out.append({"length": n, "grade": grade})
        if name:
            out[-1]["name"] = name
        if kind:
            out[-1]["kind"] = kind
        used += n
    out[-1]["length"] = round(length) - (used - out[-1]["length"])
    rise = sum(l["length"] * l["grade"] for l in out if l["grade"] != "balance")
    bal = next(l for l in out if l["grade"] == "balance")
    bal["grade"] = round(-rise / bal["length"], 4)
    return out


# MARK: The lakes

# Shores in steps of whole blocks (corners on the map's 4 m grid), so the water's edge runs along the blocks.
def stepped(points):
    """A shore's corners from its steps' ends: from each point along x (east or west), then along y to the next."""
    out = []
    for i, (x, y) in enumerate(points):
        nx, _ = points[(i + 1) % len(points)]
        for q in ((x, y), (nx, y)):
            if not out or out[-1] != q:
                out.append(q)
    return out[:-1] if out[0] == out[-1] else out


# Lantern Lake's shore, clockwise from its north-west: each step's start, its y held until the next. Bays (where the
# water comes out) and headlands (where the land does), 4 to 20 m a step.
LANTERN_LAKE = stepped([
    (-620, -172), (-600, -204), (-564, -228), (-548, -256), (-508, -284), (-460, -300),
    # The north shore, along Mill Lane: a headland at -300, a bay at -40 and another at 330.
    (-416, -316), (-364, -308), (-324, -292), (-272, -304), (-228, -324), (-152, -336), (-92, -348), (-12, -340), (52, -324),
    (120, -308), (180, -316), (248, -332), (300, -344), (368, -328), (420, -308), (464, -288),
    (512, -264), (548, -236), (568, -208), (596, -176),
    (624, -120), (616, -120), (616, -64), (624, -64), (624, 56), (612, 56), (612, 128), (620, 128),
    # The east end, then the south shore along Shore Road, westwards: a headland at 100, bays at 260 and -300.
    (620, 180), (588, 204), (564, 236), (540, 264), (500, 288), (460, 304), (416, 316), (360, 336), (296, 348), (208, 340),
    (152, 324), (120, 304), (56, 296), (4, 308), (-60, 324), (-124, 332), (-196, 340), (-252, 352), (-348, 340), (-404, 320),
    (-456, 304), (-504, 280), (-548, 252), (-572, 220), (-604, 188),
    (-624, 120), (-616, 120), (-616, 44), (-624, 44), (-624, -60), (-612, -60), (-612, -128),
])
GLIMMER_POND = [(-1500, 60), (-1432, 60), (-1432, 100), (-1396, 100), (-1396, 220), (-1432, 220), (-1432, 260), (-1500, 260)]


def long_water():
    """Long Water: a river-like lake beside the Pass's run home, 2.2 km long and 80-130 m wide, its banks stepping in
    and out a few blocks at a time."""
    r = rng(401)
    north, south = [], []
    x = -5200
    while x <= -3000:
        wob = r.choice([-8, -4, 0, 0, 4, 8])
        north.append((x, -1688 + wob))
        south.append((x, -1600 + r.choice([0, 4, 8, 12, 20, 28])))
        x += 100
    pts = []
    for i, (x, y) in enumerate(north):
        pts.append((x, y))
        if i + 1 < len(north):
            pts.append((north[i + 1][0], y))
    back = []
    for i, (x, y) in enumerate(south):
        back.append((x, y))
        if i + 1 < len(south):
            back.append((south[i + 1][0], y))
    pts += back[::-1]
    # Keep the corners where steps meet, and only those.
    out = []
    for p in pts:
        if not out or out[-1] != p:
            out.append(p)
    return out


FALLS = {}  # the waterfall's pool and cliff, worked out from the Pass's road (falls_site)


def falls_site():
    """The waterfall: a pool 70 m in from the Pass's road on its way down (the loop's inside), the cliff behind it facing
    the road."""
    r = ROUTES["crag-pass"]
    f = 8350 / r.length
    (x, y), (dx, dy) = r.at(f)
    lx, ly = dy, -dx  # left of the way the road runs (the loop's inside)
    cx, cy = x + lx * 78, y + ly * 78
    gx, gy = round(cx / BLOCK) * BLOCK, round(cy / BLOCK) * BLOCK
    FALLS["pool"] = [(gx - 20, gy - 16), (gx + 20, gy - 16), (gx + 20, gy + 16), (gx - 20, gy + 16)]
    # The cliff's face (its front, -z) turned to the road, 15 m behind the pool's middle, so the falls land in it.
    FALLS["cliff"] = (round(cx + lx * 15, 1), round(cy + ly * 15, 1))
    FALLS["yaw"] = round(heading((-lx, -ly)), 1)


ROUTES = {}


def route_json(rid, name, points, profile, blurb, streets, scenery=None):
    r = Route({"points": [list(p) for p in points]})
    ROUTES[rid] = r
    out = {
        "id": rid,
        "name": name,
        "blurb": blurb.replace("{km}", f"{r.length / 1000:.1f}"),
        "points": [list(p) for p in points],
        "startAt": 0,
        "labels": True,
        "legs": legs(profile, r.length),
        "streets": [{"name": n, "start": s} for (n, s) in streets],
    }
    if scenery:
        out["scenery"] = scenery
    return out


def map_json():
    routes = [
        route_json("blocklands-loop", "Blocklands Loop", LOOP, LOOP_PROFILE,
                   "{km} km of rolling farmland: Lantern Lane past the farms and the hamlet, the Staircase up to the ridge "
                   "under the Stacks, down through Cubewood, the Pine Stack kick and the Brickyard Sprint to the line.",
                   [("Lantern Lane", 0), ("The Staircase", 0.14), ("Stacks Ridge", 0.345), ("Cubewood Drop", 0.445),
                    ("Pine Stack", 0.685), ("Farm Track", 0.795), ("Brickyard", 0.865), ("Lantern Lane", 0.955)]),
        route_json("lantern-lake", "Lantern Lake", LAKE_LAP, LAKE_PROFILE,
                   "{km} km, flat and fast, round Lantern Lake: past the jetties and the sand, over Jetty Rise and the "
                   "Cobble Kick, and a sprint between the lanterns.",
                   [("Shore Road", 0), ("Jetty Rise", 0.14), ("Mill Lane", 0.34), ("Cobble Kick", 0.62), ("Lantern Row", 0.78)]),
        route_json("crag-pass", "Crag Pass", PASS, PASS_PROFILE,
                   "{km} km in the mountains: the Pass's switchbacks climb 3.6 km at up to 7.5% through the crags and "
                   "under the stone arch, the High Cols, a fast drop past the falls, the Pillar Kick, and home flat "
                   "along Long Water to the Riverside Sprint.",
                   [("Blossom Road", 0), ("Crag Pass", 0.06), ("High Cols", 0.31), ("Falls Drop", 0.455),
                    ("Pillar Kick", 0.68), ("Long Water", 0.78)]),
    ]
    falls_site()
    return {
        "format": 2,
        "id": "blocklands",
        "name": "The Blocklands",
        "blurb": ("A sunny world built of blocks: turf over earth on every step, crags of stone, sand at the lakes, "
                  "square trees and slab clouds. Three courses: the Blocklands Loop's rolling farmland, the flat and fast Lantern "
                  "Lake, and Crag Pass, up through the crags and under a stone arch, past a waterfall and home along "
                  "Long Water. Its own riders race you in pixel kit. Every block drawn for Bikar, inspired by "
                  "block-built worlds: copy it, change it, make your own."),
        # One more each time the map's shared again; the key is the maintainer's (`bikar map sign` checks it's there).
        "version": 4,
        "created": "2026-11-14",
        "author": {"name": "Bikar Maps", "key": "9833ac799e04f8ac4249c74b7f6a53260e80baffb60a00e005bdbe06048c43bb"},
        "license": "CC-BY-4.0",
        "credits": "Made for Bikar, an example map: copy it, change it, make it yours.",
        "world": {
            "box": {"origin": [-6200, -6200], "size": 9000},
            "followRegions": True,
            "regions": [
                {"name": "Flower Meadows", "biome": "village", "centre": [900, 1150], "radius": 900, "flavour": "temperate"},
                {"name": "Greenstep Meadows", "biome": "alpine", "centre": [2000, -150], "radius": 1300, "flavour": "alpine"},
                {"name": "Lantern Shore", "biome": "village", "centre": [0, 0], "radius": 950, "flavour": "temperate"},
                {"name": "Cubewood", "biome": "forest", "centre": [-1700, 100], "radius": 1300},
                {"name": "The Stacks", "biome": "alpine", "centre": [300, -2700], "radius": 1500, "flavour": "alpine"},
                {"name": "Crag Highlands", "biome": "alpine", "centre": [-4100, -4100], "radius": 2300, "flavour": "alpine"},
                {"name": "Blossom Dell", "biome": "village", "centre": [-2100, -2500], "radius": 500, "flavour": "temperate"},
                {"name": "Long Water", "biome": "village", "centre": [-4000, -1750], "radius": 900, "flavour": "temperate"},
            ],
            "terrain": {
                # Snow only on the peaks above the top of Crag Pass (234 m), not on the pass's own plateau.
                "snowline": 270,
                "hills": [
                    {"centre": [620, -1560], "sigma": [380, 220], "height": 46},
                    {"centre": [2450, 250], "sigma": [320, 520], "height": 40},
                    {"centre": [-2350, 300], "sigma": [380, 600], "height": 44},
                    {"centre": [0, 1750], "sigma": [900, 320], "height": 30},
                    {"centre": [0, -860], "sigma": [520, 110], "height": 12},
                    {"centre": [1300, 60], "sigma": [140, 260], "height": 14},
                    {"centre": [-1350, -200], "sigma": [130, 200], "height": 10},
                    {"centre": [-1650, -3600], "sigma": [260, 500], "height": 60},
                    {"centre": [-4000, -1250], "sigma": [900, 160], "height": 26},
                ],
                # Lantern Lake and Long Water fall away gently, so a few blocks round them lie low enough for sand: a beach.
                # Their beds are shallow (`depth`), so the lowest of those blocks still stand over the water.
                "lakes": [
                    {"name": "Lantern Lake", "points": [list(p) for p in LANTERN_LAKE], "level": -1.5, "bank": 36, "depth": 0.8},
                    {"name": "Glimmer Pond", "points": [list(p) for p in GLIMMER_POND], "level": -1.5, "bank": 12},
                    {"name": "Long Water", "points": [list(p) for p in long_water()], "level": -1.5, "bank": 26, "depth": 0.8},
                    {"name": "Falls Pool", "points": [list(p) for p in FALLS["pool"]], "level": 60},
                ],
            },
        },
        "routes": routes,
    }


# MARK: The look

PLANTS = {
    "pine": "cube-spruce", "fir": "cube-spruce", "pine-snow": "cube-spruce", "cypress": "cube-spruce",
    "broadleaf-tree": "cube-oak", "willow": "cube-oak", "autumn-tree": "cube-oak-big", "birch": "cube-birch",
    "poplar": "cube-birch", "olive": "cube-berry-bush",
    "bush": "cube-bush", "fern": "cube-tufts", "reeds": "cube-reeds", "hay-bale": "cube-flowers",
    "rock": "cube-mossy-rock", "boulder": "cube-rock", "snow-rock": "cube-rock",
    "mars-rock": "cube-rock", "mars-boulder": "cube-rock",
    "palm": "none", "cactus": "none", "dead-tree": "none", "deer": "none",
}


def theme_json():
    return {
        "time": "day",
        "weather": "clear",
        "pixelArt": True,
        "sky": {"zenith": "#3a7bff", "horizon": "#9fcbff", "clouds": 0, "stars": False, "texture": "sky-clouds.png", "height": 18},
        "sun": {"color": "#fff6e0", "strength": 1.05, "height": 46, "from": 150, "square": True},
        "ambient": {"color": "#dce8ff", "strength": 0.75},
        "fog": {"color": "#aed4ff", "near": 600, "far": 5200},
        # Blocks in their textures' own colours (turf on top, earth under a turf lip on the sides), and blocks of stone
        # on the steep and down the cliffs, sand at the lakes, snow above the snow line.
        "ground": {"texture": "turf-top.png", "tile": 4,
                   # The farmland's fields show their crops through the turf (`fields`).
                   "blocks": {"size": BLOCK, "side": "earth-turf.png", "own": True, "whole": True, "fields": 0.8,
                              "stone": {"top": "rock-block.png", "steep": 0.5, "deep": 8},
                              "sand": {"top": "sand.png", "above": 3},
                              "snow": {"top": "snow-top.png", "side": "snow-side.png"}}},
        "road": {"color": "#c2b29a", "edge": "#6e5034", "texture": "road-earth.png", "tile": 8},
        "water": {"color": "#2468f0", "flow": 0.8},
        "music": "bright",
        "plants": dict(PLANTS),
    }


MATERIALS = {
    "planks": {"texture": "planks.png"},
    "roof-planks": {"texture": "planks-roof.png"},
    "cobbles": {"texture": "cobbles.png"},
    "rock": {"texture": "stone.png"},
    "turf": {"texture": "turf-top.png"},
    "earth": {"texture": "earth-side.png"},
    "sand": {"texture": "sand.png"},
    "window": {"texture": "window.png"},
    "door": {"texture": "door.png"},
    "banner": {"texture": "banner.png", "doubleSided": True},
    "lamp": {"texture": "lamp.png", "glow": 1.3},
    "iron": {"color": "#4a4a58", "roughness": 0.5},
    "wood": {"color": "#8a5a34", "roughness": 0.9},
    "fence": {"color": "#a8764a", "roughness": 0.9},
    "sail": {"color": "#f2ecda", "doubleSided": True},
    "cloud": {"color": "#ffffff", "glow": 0.35},
    "flutter-flag": {"color": "#2f5cc4"},
}


# MARK: What stands along the roads and out in the country

def along(model, route, frm, to, side, offset, every=None, bend=False, yaw=0, vary=None, clear=None, scene=False):
    a = {"route": route, "from": round(frm, 4), "to": round(to, 4), "side": side, "offset": offset}
    if every:
        a["every"] = every
    if bend:
        a["bend"] = True
    p = {("scene" if scene else "model"): model, "along": a}
    if yaw:
        p["yaw"] = yaw
    if vary:
        p["vary"] = vary
    if clear:
        p["clear"] = clear
    return p


def beside(route, f, side, offset, ahead=0.0):
    """A spot `offset` metres to the `side` (1 right, -1 left) of a route at fraction `f`, and the road's heading there."""
    r = ROUTES[route]
    (x, y), (dx, dy) = r.at(f)
    rx, ry = -dy, dx
    return (round(x + rx * offset * side + dx * ahead, 1), round(y + ry * offset * side + dy * ahead, 1)), heading((dx, dy))


def facing_road(route, f, side, offset):
    """A spot beside the road and the yaw that turns a model's front (-z) to face the road."""
    at, h = beside(route, f, side, offset)
    return at, round((h + (90 if side < 0 else -90)) % 360, 1)


_GRID = {}


def road_distance(p):
    """How far a map point is from the nearest of the three courses' roads (to 400 m; further is 400)."""
    if not _GRID:
        for r in ROUTES.values():
            for q in r.pts:
                _GRID.setdefault((int(q[0] // 100), int(q[1] // 100)), []).append(q)
    gx, gy = int(p[0] // 100), int(p[1] // 100)
    best = 400.0
    for i in range(gx - 4, gx + 5):
        for j in range(gy - 4, gy + 5):
            for q in _GRID.get((i, j), ()):
                best = min(best, math.hypot(p[0] - q[0], p[1] - q[1]))
    return best


def inside(p, poly):
    x, y = p
    c = False
    for i in range(len(poly)):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % len(poly)]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


def edge_distance(p, poly):
    best = 1e18
    for i in range(len(poly)):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % len(poly)]
        dx, dy = x2 - x1, y2 - y1
        t = max(0, min(1, ((p[0] - x1) * dx + (p[1] - y1) * dy) / max(dx * dx + dy * dy, 1e-9)))
        best = min(best, math.hypot(p[0] - (x1 + dx * t), p[1] - (y1 + dy * t)))
    return best


def block_middle(p):
    """The middle of the ground's block a spot is on (blocks of 4 m, laid from the map's [0, 0])."""
    return [math.floor(p[0] / 4) * 4 + 2, math.floor(p[1] / 4) * 4 + 2]


def grove(models, centre, radius, count, seed, keep):
    """Copies in a circle that keep to the ground's grid: each in the middle of its own block, a quarter turn at a time,
    `keep` metres off every road."""
    r, taken, out = rng(seed), set(), []
    for _ in range(count * 6):
        if len(out) == count:
            break
        a, d = r.random() * 2 * math.pi, radius * math.sqrt(r.random())
        at = block_middle((centre[0] + d * math.cos(a), centre[1] + d * math.sin(a)))
        if tuple(at) in taken or road_distance(at) < keep:
            continue
        taken.add(tuple(at))
        out.append({"model": models[len(out) % len(models)], "at": at, "yaw": 90 * r.randrange(4)})
    return out


def rows_on_grid(model, rid, frm, to, offset, every, seed):
    """Copies down both sides of a stretch of road, as `along` spaces them, but each on the ground's grid."""
    r, out, taken = rng(seed), [], set()
    n = int((to - frm) * ROUTES[rid].length / every)
    for k in range(n):
        for side in (-1, 1):
            at = block_middle(beside(rid, frm + (to - frm) * k / n, side, offset)[0])
            if tuple(at) in taken or road_distance(at) < offset - 3:
                continue
            taken.add(tuple(at))
            out.append({"model": model, "at": at, "yaw": 90 * r.randrange(4)})
    return out


def sand_caps(poly, out_band=8, in_band=4):
    """Sand on every block within `out_band` metres outside a lake's shore and `in_band` inside it (under the water, a
    sandy shallow), one cap at each block's middle on the map's grid."""
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    caps = []
    for i in range(int(min(xs) - out_band) // BLOCK - 1, int(max(xs) + out_band) // BLOCK + 2):
        for j in range(int(min(ys) - out_band) // BLOCK - 1, int(max(ys) + out_band) // BLOCK + 2):
            c = (i * BLOCK + BLOCK / 2, j * BLOCK + BLOCK / 2)
            d = edge_distance(c, poly)
            if (inside(c, poly) and d < in_band) or (not inside(c, poly) and d < out_band):
                if road_distance(c) > 9:
                    caps.append({"model": "sand-cap", "at": [c[0], c[1]]})
    return caps


def clear_spots(region, n, radius, seed, near=(60, 400), keep=150):
    """`n` spots in a circle (`region`: centre, radius) at least `near[0]` and at most `near[1]` metres from any road,
    `keep` metres apart: where herds graze and crags stand, in sight of the road but clear of it."""
    r = rng(seed)
    (cx, cy), rad = region
    spots = []
    for _ in range(4000):
        if len(spots) >= n:
            break
        a, d = r.uniform(0, 2 * math.pi), rad * math.sqrt(r.random())
        p = (cx + math.cos(a) * d, cy + math.sin(a) * d)
        rd = road_distance(p)
        if not (near[0] + radius <= rd <= near[1]):
            continue
        if any(math.hypot(p[0] - q[0], p[1] - q[1]) < keep for q in spots):
            continue
        if any(inside(p, l) or edge_distance(p, l) < radius + 10 for l in LAKES()):
            continue
        spots.append((round(p[0], 1), round(p[1], 1)))
    return spots


def LAKES():
    return [LANTERN_LAKE, GLIMMER_POND, long_water(), FALLS["pool"]]


ANIMALS = []  # from people.py: [{"model", "size", "where", "count"}, ...]


def animal_props():
    """The characters' animals: herds in the fields and meadows, the forest's animals at the woods' edges, all well
    clear of the roads (the farm's own are in the farm scenes)."""
    p = []
    herds = [a for a in ANIMALS if a.get("where") in ("fields", "meadow")]
    wild = [a for a in ANIMALS if a.get("where") == "forest-edge"]
    meadows = [((900, 1150), 900), ((2000, -150), 1300), ((0, 0), 950), ((-4000, -1750), 900), ((-2100, -2500), 500)]
    woods = [((-1700, 100), 1300), ((-4100, -4100), 2300)]
    for k, spot in enumerate(s for region in meadows for s in clear_spots(region, 3, 20, 501 + len(p), near=(45, 260))):
        if not herds:
            break
        a = herds[k % len(herds)]
        lo, hi = a.get("count") or [3, 7]
        herd = {"model": a["model"], "scatter": {"centre": list(spot), "radius": 20, "count": lo + k % (hi - lo + 1),
                                                 "seed": 600 + k, "scale": [0.95, 1.05]}}
        if a.get("vary"):
            herd["vary"] = a["vary"]  # each copy's coat from the animal's own palettes
        p.append(herd)
    for k, spot in enumerate(s for region in woods for s in clear_spots(region, 6, 14, 701 + k, near=(30, 180), keep=220)):
        if not wild:
            break
        a = wild[k % len(wild)]
        lo, hi = a.get("count") or [1, 3]
        p.append({"model": a["model"], "scatter": {"centre": list(spot), "radius": 14, "count": lo + k % (hi - lo + 1),
                                                   "seed": 800 + k, "scale": [0.95, 1.05]}})
    return p


def fields(p, route, spots):
    """Fields of crops (scenes/crop-field.json) beside a route at each (fraction, side): their near edge 19 m out."""
    for (f, side) in spots:
        at, yaw = facing_road(route, f, side, 26)
        p.append({"scene": "crop-field", "at": list(at), "yaw": yaw, "clear": 24})


def props_json():
    p = []
    for rid in ROUTES:
        # Studs under the road every 8 m: their clearings keep Bikar's own roadside off this map's roads.
        # (7 m each: at the crowd barriers' 6.1 m out the circles leave gaps too short for one, so none stands alone.)
        p.append(along("road-stud", rid, 0, 1, "right", 0, every=8, clear=7.0))
        # Tufts and flowers along every verge.
        p.append(along("cube-tufts", rid, 0, 1, "both", 9.5, every=11))
        p.append(along("cube-flowers", rid, 0.003, 1, "both", 12.5, every=17))

    # Blocklands Loop: farms, the hamlet, windmills, the ridge's towers, Cubewood.
    r = "blocklands-loop"
    at, h = beside(r, 0.012, 1, 0)
    p.append({"model": "arch", "at": list(at), "yaw": round(h, 1), "clear": 16})
    p.append(along("lantern", r, 0.0, 1.0, "left", 7.2, every=72))
    p.append(along("lantern", r, 0.005, 1.0, "right", 7.2, every=72))
    for (frm, to) in ((0.02, 0.135), (0.83, 0.99)):
        p.append(along("fence", r, frm, to, "both", 8.6, bend=True))
    at, yaw = facing_road(r, 0.045, 1, 34)
    p.append({"scene": "hamlet", "at": list(at), "yaw": yaw, "clear": 34})
    for k, (f, side) in enumerate([(0.10, -1), (0.875, 1), (0.93, -1), (0.965, 1)]):
        at, yaw = facing_road(r, f, side, 24)
        p.append({"scene": "farmstead" if k % 2 == 0 else "farmstead-tall", "at": list(at), "yaw": yaw, "clear": 18})
    # Two more farms and fields of crops along the lane's level stretches, between the hamlet and the farms.
    for k, (f, side) in enumerate([(0.029, 1), (0.066, -1)]):
        at, yaw = facing_road(r, f, side, 27)
        p.append({"scene": "farmstead-tall" if k % 2 == 0 else "farmstead", "at": list(at), "yaw": yaw, "clear": 18})
    fields(p, r, [(0.019, -1), (0.036, -1), (0.053, -1), (0.0655, 1), (0.889, 1), (0.9445, -1), (0.9815, 1)])
    for (f, side) in ((0.115, 1), (0.905, -1)):
        at, yaw = facing_road(r, f, side, 52)
        p.append({"model": "windmill", "at": list(at), "yaw": yaw, "clear": 14})
    for (f, side) in ((0.33, -1), (0.385, 1), (0.43, -1)):
        at, yaw = facing_road(r, f, side, 21)
        p.append({"model": "tower", "at": list(at), "yaw": yaw, "clear": 12})
    p += rows_on_grid("cube-rock", r, 0.33, 0.44, 12, 37, 31)
    p += rows_on_grid("cube-mossy-rock", r, 0.47, 0.8, 11, 61, 32)
    at, yaw = facing_road(r, 0.6, -1, 26)
    p.append({"scene": "woodcutter", "at": list(at), "yaw": yaw, "clear": 16})
    p.append({"model": "jetty", "at": [-1466, 52], "yaw": 180, "clear": 6})
    for (f, side, model) in ((0.25, 1, "crag-wide"), (0.37, -1, "crag-pillar"), (0.41, 1, "crag-spire")):
        at, yaw = facing_road(r, f, side, 70)
        p.append({"model": model, "at": list(at), "yaw": yaw, "clear": 24})

    # Lantern Lake: lanterns, jetties, sand round the lake, cottages, a cherry corner.
    r = "lantern-lake"
    p.append(along("lantern", r, 0.0, 1.0, "left", 7.0, every=40))
    p.append(along("lantern", r, 0.0, 1.0, "right", 7.0, every=40))
    p.append(along("fence", r, 0.42, 0.6, "right", 8.6, bend=True))
    for (x, y, yaw) in ((-300, 360, 0), (240, 356, 0), (-200, -332, 180), (320, -352, 180), (632, 0, 270), (-632, 0, 90)):
        p.append({"model": "jetty", "at": [x, y], "yaw": yaw, "clear": 6})
    for (x, y, yaw, scene) in ((-560, 372, 180, "farmstead"), (420, 372, 180, "farmstead-tall"), (-120, -430, 0, "farmstead-tall"),
                               (560, -420, 0, "farmstead")):
        p.append({"scene": scene, "at": [x, y], "yaw": yaw, "clear": 18})
    # Two more farms and fields of crops on Mill Lane's level, and one field by Shore Road.
    for k, f in enumerate((0.43, 0.555)):
        at, yaw = facing_road(r, f, 1, 27)
        p.append({"scene": "farmstead" if k % 2 == 0 else "farmstead-tall", "at": list(at), "yaw": yaw, "clear": 18})
    fields(p, r, [(0.045, 1), (0.365, 1), (0.405, 1), (0.46, 1), (0.525, 1), (0.585, 1)])
    # Views of the water: studs under the ground whose clearings keep the trees off between the road and the shore.
    for (x, y, clear) in ((-430, 380, 25), (-190, 378, 24), (70, 366, 25), (300, 382, 22), (110, -400, 25), (150, -450, 25),
                          (-420, -400, 25), (-450, -450, 25)):
        p.append({"model": "road-stud", "at": [x, y], "clear": clear})
    p.append({"model": "tower", "at": [790, 40], "yaw": 270, "clear": 12})
    p.append({"model": "windmill", "at": [-800, -60], "yaw": 90, "clear": 14})
    p += grove(["cube-cherry"], (-830, 240), 70, 14, 11, 9.5)
    p += grove(["cube-petals"], (-830, 240), 75, 60, 12, 8)

    # Crag Pass: the cherry dell at its foot, crags up the Pass, the stone arch at the top, the falls on the way down,
    # sand along Long Water.
    r = "crag-pass"
    L = ROUTES[r].length
    at, h = beside(r, 0.004, 1, 0)
    p.append({"model": "arch", "at": list(at), "yaw": round(h, 1), "clear": 16})
    p.append(along("lantern", r, 0.0, 0.06, "both", 7.2, every=60))
    p.append(along("lantern", r, 0.77, 1.0, "both", 7.2, every=80))
    p += grove(["cube-cherry"], (-2080, -2480), 190, 70, 21, 9.5)
    p += grove(["cube-petals"], (-2080, -2480), 200, 300, 22, 8)
    at, h = beside(r, 4900 / L, 1, 0)
    p.append({"model": "rock-arch", "at": list(at), "yaw": round(h, 1), "clear": 26})
    crags = ["crag-pillar", "crag-spire", "crag-wide"]
    for k, (d, side, off) in enumerate([(1250, 1, 46), (1650, -1, 60), (2150, 1, 52), (2700, -1, 44), (3250, 1, 70),
                                        (3800, -1, 58), (4300, 1, 48), (5200, -1, 66), (5900, 1, 54), (7000, -1, 80),
                                        (7700, 1, 62), (9300, -1, 70), (9900, 1, 56), (10500, -1, 64)]):
        at, yaw = facing_road(r, d / L, side, off)
        if road_distance(at) > 30:
            p.append({"model": crags[k % 3], "at": list(at), "yaw": (yaw + 37 * k) % 360, "clear": 22})
    p.append({"model": "falls-cliff", "at": list(FALLS["cliff"]), "yaw": FALLS["yaw"], "clear": 30})
    p += rows_on_grid("cube-spruce", r, 0.06, 0.31, 15, 23, 33)
    p += rows_on_grid("cube-rock", r, 0.06, 0.66, 11, 41, 34)
    for x in (-4600, -3800):
        p.append({"model": "jetty", "at": [x, -1700], "yaw": 180, "clear": 6})

    p += animal_props()
    return {"props": p}


def scenes():
    """The scenes, with the characters' farm animals in the farmyards and the hamlet when there are any."""
    farm = [a for a in ANIMALS if a.get("where") in ("farm", "village")]
    out = json.loads(json.dumps(SCENES))
    for n, name in enumerate(("farmstead", "farmstead-tall", "hamlet")):
        r = rng(901 + n)
        k = 0
        for a in farm:
            lo, hi = a.get("count") or [1, 1]
            for _ in range(r.randint(lo, hi)):
                # The yard behind the house (+y is towards the back of a scene facing the road), a few metres apart.
                x, y = -7 + (k % 5) * 3.4 + r.uniform(-0.6, 0.6), 7 + (k // 5) * 3 + r.uniform(-0.6, 0.6)
                piece = {"model": a["model"], "at": [round(x, 1), round(y, 1)], "yaw": r.randrange(0, 360, 15)}
                tints = (a.get("vary") or {}).get("tint") or {}
                if tints:
                    # A scene piece can't vary, so each one takes its own colours from the animal's palettes.
                    piece["tint"] = {m: r.choice(cs) for m, cs in sorted(tints.items())}
                out[name]["pieces"].append(piece)
                k += 1
    return out


SCENES = {
    "farmstead": {"pieces": [
        {"model": "cottage", "at": [0, 0]},
        {"model": "well", "at": [7, -2]},
        {"model": "cube-hay", "at": [-7, 1], "yaw": 90},
        {"model": "cube-hay", "at": [-7, 3.2], "yaw": 90},
        {"model": "cube-hay", "at": [-7, 2.1], "yaw": 90, "lift": 1.5, "flat": True},
        {"model": "cube-flowers", "at": [2.5, -4.6]},
        {"model": "cube-flowers", "at": [-2.5, -4.6]},
        {"model": "cube-berry-bush", "at": [5.5, 4]},
        {"model": "lantern", "at": [1.6, -6.5]},
        {"model": "path", "at": [0, -9], "yaw": 0},
    ]},
    "farmstead-tall": {"pieces": [
        {"model": "cottage-tall", "at": [0, 0]},
        {"model": "cube-oak", "at": [-7.5, 3]},
        {"model": "cube-bush", "at": [5.5, -2]},
        {"model": "cube-flowers", "at": [-2.4, -4.8]},
        {"model": "cube-flowers", "at": [2.4, -4.8]},
        {"model": "cube-hay", "at": [6, 4], "yaw": 90},
        {"model": "path", "at": [0, -9], "yaw": 0},
    ]},
    # A field: six crop plots, two deep, a fence along its back and hay at its corner. Each piece stands on its own ground.
    "crop-field": {"pieces": [
        *({"model": "crop-plot", "at": [x, y]} for y in (0, 12.8) for x in (-12.8, 0, 12.8)),
        *({"model": "field-fence", "at": [x, 21.4], "yaw": 90} for x in range(20, -20, -4)),
        {"model": "cube-hay", "at": [-21.6, 17]},
        {"model": "cube-hay", "at": [-21.6, 15.3]},
        {"model": "cube-hay", "at": [21.8, -3], "yaw": 90},
        {"model": "cube-flowers", "at": [-9, -8]},
        {"model": "cube-flowers", "at": [10, -8]},
    ]},
    "woodcutter": {"pieces": [
        {"model": "cottage-tall", "at": [0, 0]},
        {"model": "cube-spruce", "at": [-7, 4]},
        {"model": "cube-spruce", "at": [7, 5]},
        {"model": "cube-mossy-rock", "at": [5, -4]},
        {"model": "lantern", "at": [-1.6, -5.5]},
    ]},
    # A hamlet: three cottages round a well, a crop plot with its water channel, earth paths between them.
    "hamlet": {"pieces": [
        {"model": "cottage", "at": [-12, 4], "yaw": 20},
        {"model": "cottage-tall", "at": [10, 6], "yaw": -15},
        {"model": "cottage", "at": [-2, 18], "yaw": 180},
        {"model": "well", "at": [0, 4]},
        {"model": "crop-plot", "at": [22, 20]},
        {"model": "crop-plot", "at": [-24, 20]},
        {"model": "path", "at": [0, -6], "yaw": 0},
        {"model": "path", "at": [-6, 6], "yaw": 70},
        {"model": "path", "at": [6, 6], "yaw": -70},
        {"model": "path", "at": [0, 12], "yaw": 0},
        {"model": "lantern", "at": [-3, -10]},
        {"model": "lantern", "at": [3, -10]},
        {"model": "cube-hay", "at": [14, -4], "yaw": 90},
        {"model": "cube-cherry", "at": [-16, -6]},
        {"model": "cube-flowers", "at": [-6, -2]},
        {"model": "cube-flowers", "at": [6, -2]},
    ]},
}


def life_json():
    """Slab clouds in a layer over the world, drifting slowly the same way, each on its own wander."""
    movers = []
    r = rng(301)
    for k in range(34):
        x, y = r.uniform(-6000, 2600), r.uniform(-6000, 2600)
        movers.append({
            "name": f"cloud-{k + 1}", "model": "cloud-long" if k % 3 == 0 else "cloud",
            "height": {"clear": 190 + r.randrange(0, 40), "least": 230},
            "drift": {"centre": [round(x), round(y)], "reach": [r.randrange(260, 520), r.randrange(60, 140)], "rise": 2,
                      "periods": [r.randrange(1800, 3000), 900, r.randrange(1600, 2600)],
                      "phases": [round(r.random(), 3), 0, round(r.random(), 3)]},
            "facing": 90,
        })
    return {"movers": movers}


# MARK: The riders

SKINS = {
    "meadow-guild": {"name": "Meadow Guild", "pattern": "checker", "color": "#4ca03c", "accent": "#e8d45c",
                     "helmet": "#2f6e2a", "shorts": "#24401f", "socks": "#e8d45c", "shoes": "#24401f", "bike": "#3a6a30",
                     "skin": "#e0b48c", "jerseyTexture": "jersey-meadow.png"},
    "cobble-crew": {"name": "Cobble Crew", "pattern": "checker", "color": "#8e8ea0", "accent": "#d4d4de",
                    "helmet": "#5a5a6c", "shorts": "#33333e", "socks": "#d4d4de", "shoes": "#33333e", "bike": "#4a4a58",
                    "skin": "#c89a72", "jerseyTexture": "jersey-cobble.png"},
    "lantern-club": {"name": "Lantern Club", "pattern": "checker", "color": "#2f5cc4", "accent": "#f6c83c",
                     "helmet": "#f6c83c", "shorts": "#1c2c5c", "socks": "#f6c83c", "shoes": "#1c2c5c", "bike": "#2f5cc4",
                     "skin": "#8a5a3c", "jerseyTexture": "jersey-lantern.png"},
    "orchard-riders": {"name": "Orchard Riders", "pattern": "checker", "color": "#d6463a", "accent": "#f6a040",
                       "helmet": "#a83228", "shorts": "#4a1c18", "socks": "#f6a040", "shoes": "#4a1c18", "bike": "#d6463a",
                       "skin": "#f0c8a0", "jerseyTexture": "jersey-orchard.png"},
}

CAST = {"riders": [
    {"id": "boxley", "name": "Boxley", "emoji": "🧱", "skin": "cobble-crew", "specialty": "rouleur", "personality": "friendly",
     "strength": 1.0, "aggression": 0.4, "chattiness": 0.6,
     "bio": "Builds a ride the way he'd build a wall: one steady course at a time, all of them square.",
     "lines": {"start": ["Morning, {user}. Lovely day for laying down some kilometres."],
               "passedYou": ["Sorry, coming through. Mind the corners, they're very square here."],
               "halfway": ["Halfway round. Every block of it level, apart from the ones that aren't."],
               "lostToYou": ["Well ridden, {user}. Built like a good wall, that."]}},
    {"id": "tessel", "name": "Tessel", "emoji": "🟩", "skin": "meadow-guild", "specialty": "climber", "personality": "coach",
     "strength": 1.04, "aggression": 0.65, "chattiness": 0.6,
     "bio": "Counts the Staircase in blocks, not metres. There are a lot of blocks.",
     "lines": {"climbAhead": ["The Staircase is coming. One step at a time, {user}: they're all the same height.",
                              "Climb ahead at {grade} percent. Sit down, spin, count the steps."],
               "attack": ["Up the steps! Stay on my wheel."],
               "cracked": ["Ran out of steps. Or legs. One of those."]}},
    {"id": "vox", "name": "Vox", "emoji": "🔷", "skin": "lantern-club", "specialty": "sprinter", "personality": "hype",
     "strength": 1.03, "aggression": 0.75, "chattiness": 0.8,
     "bio": "Lives for the Brickyard Sprint. Talks in capitals, rides in the top gear.",
     "lines": {"start": ["LET'S STACK SOME WATTS!"],
               "leadOut": ["Brickyard's coming, {user}! Line up behind me!"],
               "segmentTaken": ["Sprint taken! Somebody put that on a banner!"],
               "beatYou": ["Pixel perfect, {user}! Again tomorrow?"]}},
    {"id": "dottie", "name": "Dottie", "emoji": "🟥", "skin": "orchard-riders", "specialty": "puncheur", "personality": "chaotic",
     "strength": 1.0, "aggression": 0.8, "chattiness": 0.65,
     "bio": "Small, square and first up every kick. Has never once braked for a corner, there being only right angles here.",
     "lines": {"attack": ["Kick! Kick! Kick!", "Pine Stack's mine, {user}."],
               "idle": ["Do you think the clouds know they're square?", "Counted the lanterns. Lost count. Starting again."],
               "powerUp": ["Power-up! Tastes like blueberries."]}},
    {"id": "basalt", "name": "Basalt", "emoji": "🪨", "skin": "cobble-crew", "specialty": "diesel", "personality": "deadpan",
     "strength": 0.97, "aggression": 0.3, "chattiness": 0.45,
     "bio": "Never attacks. Never stops. Has the conversation of a paving slab and the pace of one rolling downhill.",
     "lines": {"youPassed": ["Noted."], "trailing": ["{gap} back. Still rolling."],
               "finalKm": ["One kilometre. About two hundred and fifty blocks."]}},
    {"id": "pip-pixel", "name": "Pip Pixel", "emoji": "🌼", "skin": "meadow-guild", "specialty": "breakaway", "personality": "philosopher",
     "strength": 0.99, "aggression": 0.6, "chattiness": 0.55,
     "bio": "Rides off the front to have a better look at the clouds. They're square here, which raises questions.",
     "lines": {"leading": ["Out here alone, every block is a thought."],
               "warmup": ["If a tree is made of cubes, is it still a tree? Discuss while we spin."],
               "trailing": ["Being behind is only being ahead, facing the other way."]}},
]}


# MARK: The characters (tools/people.py, from the characters' own script)

def people_parts():
    """What tools/people.py brings, if it's there: it writes its own models (models/rider-*, villager-*, animal-*) and
    textures when asked (`make(folder)`), and `parts()` says what goes in the map's files:
      "attach":    the riders' armour, {part: model} for every skin, or {skin: {part: model}} skin by skin;
      "crowds":    crowds.json's content;
      "youWear":   the skin you ride in on this map;
      "skins":     skins of its own, {name: skin} (optional);
      "materials": materials of its own (optional);
      "animals":   [{"model", "size": [w, h, l], "where": "fields" | "meadow" | "farm" | "village" | "forest-edge",
                     "count": [least, most] (optional), "deer": true for the scatter's deer (optional)}, ...].
    Missing keys are left out. This script never deletes or rewrites people.py's own models."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "people.py")
    if not os.path.exists(path):
        return {}
    import people  # noqa: E402
    if hasattr(people, "make"):
        people.make(FOLDER)
    return people.parts() if hasattr(people, "parts") else {}


BODY_PARTS = {"helmet", "torso", "shoulder-left", "shoulder-right", "forearm-left", "forearm-right",
              "thigh-left", "thigh-right", "shin-left", "shin-right"}


def kept(path, key):
    """A field another script put in one of the map's files (a skin's attach, the theme's youWear), to keep."""
    try:
        with open(os.path.join(FOLDER, path)) as f:
            return json.load(f).get(key)
    except (OSError, ValueError):
        return None


def main():
    for sub in ("models", "textures", "scenes", "skins"):
        os.makedirs(os.path.join(FOLDER, sub), exist_ok=True)
    textures.make_all(FOLDER)
    count = 0
    for m in models.all_models():
        if m.triangles() == 0:
            continue
        m.write(os.path.join(FOLDER, "models", m.name + ".obj"))
        count += 1
    parts = people_parts()
    ANIMALS[:] = parts.get("animals") or []
    write_json("map.json", whole(map_json()), indent=2, sort_keys=True)
    theme = theme_json()
    you = parts.get("youWear") or kept("theme.json", "youWear")
    if you:
        theme["youWear"] = you
    deer = next((a["model"] for a in ANIMALS if a.get("deer")), None) or next(
        (a["model"] for a in ANIMALS if a.get("model", "").startswith("animal-deer")), None)
    if deer:
        theme["plants"]["deer"] = deer
    write_json("theme.json", theme)
    write_json("materials.json", {"materials": {**MATERIALS, **models.MATERIALS, **(parts.get("materials") or {})}})
    write_json("props.json", props_json(), indent=None)
    for name, scene in scenes().items():
        write_json(f"scenes/{name}.json", scene)
    life = life_json()
    if parts.get("moving"):
        # The characters' grazing animals (life.json `moving`), after the map's own.
        life["moving"] = (life.get("moving") or []) + parts["moving"]
    write_json("life.json", life)
    attach = parts.get("attach") or {}
    skins = {**SKINS, **(parts.get("skins") or {})}
    for name, skin in skins.items():
        skin = dict(skin)
        own = attach if attach and set(attach) <= BODY_PARTS else attach.get(name)
        own = own or kept(f"skins/{name}.json", "attach")
        if own:
            skin["attach"] = own
        # Fields the characters put on every skin (`hides`), unless the skin already says otherwise.
        for key, value in (parts.get("skin") or {}).items():
            skin.setdefault(key, value)
        write_json(f"skins/{name}.json", skin)
    if parts.get("crowds"):
        write_json("crowds.json", parts["crowds"])
    write_json("cast.json", CAST)
    # What earlier versions of this script made and this one doesn't (never people.py's own).
    stale = {"textures": ["block-top", "block-side", "road-slabs", "roof-red", "roof-blue", "stone-bricks", "flag"],
             "models": [*(f"{n}.hi" for n in ("cube-oak", "cube-oak-big", "cube-birch", "cube-cherry", "cube-spruce", "cube-bush",
                                              "cube-berry-bush", "cube-rock", "cube-mossy-rock", "cube-tufts", "cube-flowers",
                                              "cube-reeds")), "cube-autumn", "cube-poplar", "cube-pine", "cube-pine-snow", "cube-snow-rock", "rider-thigh", "rider-shin"]}
    for sub, names in stale.items():
        for n in names:
            for ext in ((".png",) if sub == "textures" else (".obj", ".far.obj", ".distant.obj")):
                path = os.path.join(FOLDER, sub, n + ext)
                if os.path.exists(path):
                    os.remove(path)
    for rid, r in ROUTES.items():
        print(f"{rid}: {r.length:.0f} m")
    print(f"{count} model files")


if __name__ == "__main__":
    main()
