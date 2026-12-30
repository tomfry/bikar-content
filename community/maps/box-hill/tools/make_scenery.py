"""Box Hill Circuit: writes map.json, theme.json, materials.json, props.json, structures.json, roadside.json and
scenes/*.json from what make_map.py measured (work/lap.json) and OpenStreetMap's land (osm/land.json).

  python3 make_scenery.py <work-dir>

- The country (regions): an 800 m grid of regions over the map, each forest where OpenStreetMap's woods cover most of
  it and countryside elsewhere, so the woods on Box Hill's slopes, Headley Heath and Norbury Park are where they are.
- The River Mole: OpenStreetMap's centreline.
- The houses of Box Hill village, Headley and the edge of Leatherhead: Bikar's base cottages, one on each real
  building's footprint near the road, built as Surrey builds (brick, flint and clay tiles: villages.json, below).
- The top: the viewpoint over the Mole valley, and the café's tables, benches and bike racks by the visitor centre,
  a fingerpost; beeches along the Zig Zag Road's hanger.

Map data © OpenStreetMap contributors (ODbL).
"""
import json, math, os, random, sys
import numpy as np

WORK = sys.argv[1]
HERE = os.path.dirname(os.path.abspath(__file__))
MAP = os.path.dirname(HERE)
GEO = (51.2674, -0.2980)
BOX = (-3200.0, -3200.0, 6400.0)
COSLAT = math.cos(math.radians(GEO[0]))
ROUTE = "box-hill"


def m(lat, lon):
    return [(lon - GEO[1]) * COSLAT * 111320, (GEO[0] - lat) * 110574]


def r1(v):
    return round(float(v), 1)


def canon(v):
    """RFC 8785 for the values this writes: sorted keys, no spaces, integral numbers without a point."""
    if isinstance(v, dict):
        return "{" + ",".join(json.dumps(k, ensure_ascii=False) + ":" + canon(v[k]) for k in sorted(v)) + "}"
    if isinstance(v, (list, tuple)):
        return "[" + ",".join(canon(x) for x in v) + "]"
    if isinstance(v, bool) or v is None:
        return json.dumps(v)
    if isinstance(v, float):
        if v == int(v) and abs(v) < 1e15:
            return str(int(v))
        return repr(v)
    if isinstance(v, int):
        return str(v)
    return json.dumps(v, ensure_ascii=False)


def write(name, value, canonical=False):
    path = os.path.join(MAP, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(canon(value) if canonical else json.dumps(value, indent=2, ensure_ascii=False) + "\n")


lap = json.load(open(f"{WORK}/work/lap.json"))
land = json.load(open(f"{WORK}/osm/land.json"))
nodes = {e["id"]: (e["lat"], e["lon"]) for e in land["elements"] if e["type"] == "node" and "lat" in e}
ways = [e for e in land["elements"] if e["type"] == "way"]
T = lap["length"]
road = np.array([[p[0], p[1]] for p in lap["road"]])                 # every 5 m: x, y
road_h = np.array([p[2] for p in lap["road"]])
road_s = np.arange(len(road)) * 5.0


def poly(w):
    return np.array([m(*nodes[n]) for n in w["nodes"] if n in nodes])


def dist_to_road(p):
    d = np.hypot(road[:, 0] - p[0], road[:, 1] - p[1])
    i = int(np.argmin(d))
    return d[i], i


def inside(px, py, ring):
    x, y = ring[:, 0], ring[:, 1]
    x2, y2 = np.roll(x, -1), np.roll(y, -1)
    res = np.zeros(px.shape, bool)
    for a, b, c, d in zip(x, y, x2, y2):
        cross = ((b > py) != (d > py)) & (px < (c - a) * (py - b) / np.where(d - b == 0, 1e-9, d - b) + a)
        res ^= cross
    return res


# ---------------------------------------------------------------- the country: regions from the woods

STEP, CELLS = 25.0, int(BOX[2] / 25.0)
gx, gy = np.meshgrid(BOX[0] + STEP * (np.arange(CELLS) + 0.5), BOX[1] + STEP * (np.arange(CELLS) + 0.5))
wood = np.zeros(gx.shape, bool)
rings = []
for w in ways:
    t = w.get("tags", {})
    if t.get("natural") in ("wood", "scrub") or t.get("landuse") == "forest":
        if len(w["nodes"]) >= 4 and w["nodes"][0] == w["nodes"][-1]:
            rings.append(poly(w))
# The bigger woods are multipolygons (osm/woodrel.json: their outer rings, joined end to end).
if os.path.exists(f"{WORK}/osm/woodrel.json"):
    for rel in json.load(open(f"{WORK}/osm/woodrel.json"))["elements"]:
        parts = [[(g["lat"], g["lon"]) for g in mm["geometry"]] for mm in rel.get("members", [])
                 if mm.get("role") == "outer" and mm.get("geometry")]
        while parts:
            ring = parts.pop(0)
            grown = True
            while ring[0] != ring[-1] and grown:
                grown = False
                for k, q in enumerate(parts):
                    if q[0] == ring[-1]:
                        ring += q[1:]; parts.pop(k); grown = True; break
                    if q[-1] == ring[-1]:
                        ring += q[::-1][1:]; parts.pop(k); grown = True; break
            if len(ring) >= 4:
                rings.append(np.array([m(la, lo) for la, lo in ring]))
for ring in rings:
        x0, y0 = ring.min(0); x1, y1 = ring.max(0)
        i0, i1 = max(int((x0 - BOX[0]) / STEP), 0), min(int((x1 - BOX[0]) / STEP) + 1, CELLS)
        j0, j1 = max(int((y0 - BOX[1]) / STEP), 0), min(int((y1 - BOX[1]) / STEP) + 1, CELLS)
        if i1 <= i0 or j1 <= j0:
            continue
        sub = inside(gx[j0:j1, i0:i1], gy[j0:j1, i0:i1], ring)
        wood[j0:j1, i0:i1] |= sub
print(f"woods cover {100 * wood.mean():.0f}% of the box")

PLACES = [  # names for the regions, by the nearest real place
    ("Box Hill", 51.2500, -0.3120), ("Burford Spur", 51.2540, -0.3190), ("Juniper Bottom", 51.2580, -0.3080),
    ("Box Hill Village", 51.2550, -0.2770), ("Headley Heath", 51.2640, -0.2830), ("Headley", 51.2740, -0.2740),
    ("Mill Way", 51.2800, -0.2930), ("Cherkley", 51.2800, -0.3050), ("Leatherhead Downs", 51.2860, -0.3100),
    ("Mickleham", 51.2680, -0.3220), ("Norbury Park", 51.2700, -0.3380), ("Mole Valley", 51.2600, -0.3260),
    ("Ranmore", 51.2480, -0.3320), ("Walton Heath", 51.2600, -0.2600), ("Brockham", 51.2420, -0.2900),
    ("Givons Grove", 51.2820, -0.3250),
]
P = [(nm, m(la, lo)) for nm, la, lo in PLACES]
regions, n = [], 8
size = BOX[2] / n
for j in range(n):
    for i in range(n):
        c = (BOX[0] + size * (i + 0.5), BOX[1] + size * (j + 0.5))
        frac = wood[j * (CELLS // n):(j + 1) * (CELLS // n), i * (CELLS // n):(i + 1) * (CELLS // n)].mean()
        name = min(P, key=lambda p: math.hypot(p[1][0] - c[0], p[1][1] - c[1]))[0]
        regions.append({"name": f"{name} {'Woods' if frac >= 0.45 else 'Fields'}", "biome": "forest" if frac >= 0.45 else "village",
                        "flavour": "temperate", "centre": [r1(c[0]), r1(c[1])], "radius": r1(size * 0.95)})
seen = {}
for g in regions:                                                    # unique names: "Headley Fields 2"
    k = g["name"]; seen[k] = seen.get(k, 0) + 1
    if seen[k] > 1:
        g["name"] = f"{k} {seen[k]}"
print(f"{sum(g['biome'] == 'forest' for g in regions)} forest regions, {sum(g['biome'] == 'village' for g in regions)} countryside")

# ---------------------------------------------------------------- the River Mole

mole = [w for w in ways if w.get("tags", {}).get("waterway") == "river" and w["tags"].get("name") == "River Mole"]
chains = [list(w["nodes"]) for w in mole]
merged = True
while merged and len(chains) > 1:                                  # join the ways end to end
    merged = False
    for a in range(len(chains)):
        for b in range(len(chains)):
            if a != b and chains[a][-1] == chains[b][0]:
                chains[a] += chains[b][1:]; del chains[b]; merged = True; break
        if merged:
            break
river = max(chains, key=len)
rpts = np.array([m(*nodes[q]) for q in river if q in nodes])
inbox = (rpts[:, 0] > BOX[0] - 300) & (rpts[:, 0] < BOX[0] + BOX[2] + 300) & (rpts[:, 1] > BOX[1] - 300) & (rpts[:, 1] < BOX[1] + BOX[2] + 300)
rpts = rpts[inbox]
keep = [0]
for i in range(1, len(rpts)):
    if np.hypot(*(rpts[i] - rpts[keep[-1]])) >= 15:
        keep.append(i)
rpts = rpts[keep]
closest = min(dist_to_road(p)[0] for p in rpts)
print(f"River Mole: {len(rpts)} points, {np.sum(np.hypot(*np.diff(rpts, axis=0).T)):.0f} m in the box, {closest:.0f} m from the road at its closest")

# ---------------------------------------------------------------- map.json

route = {
    "id": ROUTE,
    "name": "Box Hill Circuit",
    "blurb": ("17 km of the 2012 road-race circuit: up the Zig Zag Road's hairpins through the box and yew woods to the "
              "viewpoint, along the top through Box Hill village to Headley, down Mill Way to Leatherhead and back along "
              "the Mole valley to the foot of the climb."),
    "points": lap["points"],
    "startHeight": lap["startHeight"],
    "legs": lap["legs"],
    "streets": [{"start": round(s / T, 4), "name": nm} for s, nm in lap["streets"]],
    "suits": ["hilly", "rolling", "hillRepeats"],
}
mapjson = {
    "format": 2,
    "id": "box-hill",
    "name": "Box Hill Circuit",
    "blurb": ("Surrey's most-ridden climb, on the circuit the 2012 road races lapped. Up the Zig Zag Road's hairpins, "
              "along the top past the viewpoint and the café stop, through Box Hill village and Headley, down Mill Way "
              "to Leatherhead and back along the River Mole. The roads are OpenStreetMap's and the ground is the "
              "Environment Agency's LIDAR, so every bend and every metre of climbing is where it is."),
    "version": 3,
    "created": "2026-11-14",
    "author": {"name": "Bikar Maps"},
    "license": "ODbL-1.0",
    "credits": ("Map data © OpenStreetMap contributors (ODbL). Contains Environment Agency information © Environment "
                "Agency and/or database right, under the Open Government Licence v3.0 (LIDAR Composite DTM)."),
    "world": {
        "box": {"origin": [BOX[0], BOX[1]], "size": BOX[2]},
        "geo": {"origin": [GEO[0], GEO[1]]},
        "regions": regions,
        "followRegions": True,
        "terrain": {"base": json.load(open(f"{WORK}/work/base.json"))},
        "rivers": [{"name": "River Mole", "points": [[r1(x), r1(y)] for x, y in rpts], "width": 14}],
    },
    "routes": [route],
}
write("map.json", mapjson, canonical=True)

theme = {
    "time": "any",
    "weather": "any",
    "music": "bright",
}
write("theme.json", theme)

# ---------------------------------------------------------------- the Zig Zag's numbered bends

write("structures.json", {"bends": {"climbs": [{"name": "Zig Zag Road", "routes": [ROUTE], "bends": lap["apexes"]}]}})

# ---------------------------------------------------------------- where things are on the lap

streets = lap["streets"]
def street_span(name):
    for k, (s, nm) in enumerate(streets):
        if nm == name:
            return s / T, (streets[k + 1][0] if k + 1 < len(streets) else T) / T
    raise KeyError(name)

zz0, zz1 = street_span("Zig Zag Road")
climb_end = None
at = 0
for l in lap["legs"]:
    if l.get("name") == "Zig Zag Road":
        climb_start = at
        run = 0
        for l2 in lap["legs"][lap["legs"].index(l):]:
            if l2["grade"] <= 1.5:
                break
            run += l2["length"]
        climb_end = (climb_start + run) / T
        break
    at += l["length"]
print(f"Zig Zag Road from {zz0:.3f} to {zz1:.3f} of the lap; the climb ends at {climb_end:.3f}")

props = []
rng = random.Random(2012)
# (No spectators here: the ride's own crowd lines the climb, and moves; a placed figure stands still.)


def place_at(lat, lon, model=None, scene=None, yaw=0.0, clear=None, **kw):
    p = {"at": [r1(v) for v in m(lat, lon)], "yaw": round(yaw, 1)}
    p["model" if model else "scene"] = model or scene
    if clear:
        p["clear"] = clear
    p.update(kw)
    props.append(p)


def facing_road(xy):
    """The yaw that turns a thing's front (−z, north at yaw 0) towards the nearest bit of road."""
    d, i = dist_to_road(xy)
    dx, dy = road[i][0] - xy[0], road[i][1] - xy[1]
    return math.degrees(math.atan2(dx, -dy)) % 360, d


# The viewpoint (Salomons' memorial over the Mole valley and Dorking): benches looking south, the memorial stone.
def by_the_road(lat, lon, off):
    """A spot off metres from the road's middle, on the side the real place is, facing the road."""
    real = m(lat, lon)
    d, i = dist_to_road(real)
    k = np.array(real) - road[i]
    spot = road[i] + k / max(np.linalg.norm(k), 1e-6) * off
    yaw, _ = facing_road(spot)
    return spot, yaw, d


# The viewpoint (Salomons' memorial over the Mole valley and Dorking) and the café by the visitor centre stand
# back from the road behind trees; they're brought to the roadside so riders see them, on their real side.
vp, yaw_vp, d_vp = by_the_road(51.24750, -0.31113, 17)
props.append({"scene": "viewpoint", "at": [r1(vp[0]), r1(vp[1])], "yaw": round(yaw_vp + 180, 1), "clear": 22})
cafe, yaw_cafe, d_cafe = by_the_road(51.24890, -0.31335, 16)
props.append({"scene": "cafe-stop", "at": [r1(cafe[0]), r1(cafe[1])], "yaw": round(yaw_cafe, 1), "clear": 26})
print(f"café {d_cafe:.0f} m from the road in fact, placed 16 m out; viewpoint {d_vp:.0f} m, placed 17 m out")

# Beeches and yews on the Zig Zag's hanger: the woods within 260 m of the climb, 13 m or more off the road.
zz_pts = road[(road_s >= zz0 * T) & (road_s <= zz1 * T)]
cand = []
for _ in range(60000):
    x = rng.uniform(zz_pts[:, 0].min() - 260, zz_pts[:, 0].max() + 260)
    y = rng.uniform(zz_pts[:, 1].min() - 260, zz_pts[:, 1].max() + 260)
    i, j = int((x - BOX[0]) / STEP), int((y - BOX[1]) / STEP)
    if not (0 <= i < CELLS and 0 <= j < CELLS) or not wood[j, i]:
        continue
    dz = np.min(np.hypot(zz_pts[:, 0] - x, zz_pts[:, 1] - y))
    if dz > 260 or dist_to_road((x, y))[0] < 13 or math.hypot(x - cafe[0], y - cafe[1]) < 30 or math.hypot(x - vp[0], y - vp[1]) < 28:
        continue
    if any(math.hypot(x - a, y - b) < 9 for a, b, _ in cand[-80:]):
        continue
    cand.append((x, y, dz))
    if len(cand) >= 700:
        break
for x, y, dz in cand:
    yew = rng.random() < 0.22
    # Yews: dark, low and round (Bikar's bush, three times its size); beeches: Bikar's broadleaf tree at full height.
    props.append({"model": "base:bush" if yew else "base:broadleaf-tree", "at": [r1(x), r1(y)], "yaw": round(rng.uniform(0, 360), 1),
                  "scale": round(rng.uniform(2.6, 3.4) if yew else rng.uniform(2.6, 3.6), 2)})
print(f"{len(cand)} beeches and yews on the hanger")

# Houses: Bikar's base cottages on the real buildings near the road (Box Hill village, Headley, Mickleham's edge,
# Leatherhead's edge), turned to their footprint and facing the road.
HOUSES = [  # model, frontage (x) and depth (z) in metres
    ("base:cottage-gable-low", 7.6, 6.0), ("base:cottage-b-gable-low", 8.6, 6.0), ("base:cottage-hip-low", 7.6, 6.0),
    ("base:stone-cottage-gable-low", 9.0, 7.0), ("base:townhouse-2-gable-low", 8.0, 9.0),
    ("base:farmhouse-gable-low", 12.0, 8.0), ("base:villa-gable-low", 13.6, 12.0)]
# On the steepest banks a real building's spot leaves its model on six to ten metres of bare wall (the ground is drawn
# twice as tall as it is): moved to better ground a few metres off, or left out where there's none
# (HouseSeatingTests.theMapsHousesKeepToTheirGround finds them).
RESEATED = {
    (1209.5, -863.8): (1205.0, -856.0),
    (-1513.0, -714.2): (-1510.0, -714.2),
    (-823.9, -2077.4): (-819.4, -2069.6),
    (-798.5, -2078.0): (-797.0, -2075.4),
    (-1477.9, -529.5): (-1470.1, -534.0),
    (-1513.3, -439.1): (-1513.3, -424.1),
    (-1528.8, -450.1): None,
    (-1507.9, -467.4): None,
}
found = []
for w in ways:
    t = w.get("tags", {})
    if "building" not in t or len(w["nodes"]) < 4:
        continue
    if t.get("building") in ("garage", "garages", "shed", "greenhouse", "roof", "carport", "hut", "barn", "stable"):
        continue
    ring = poly(w)[:-1]
    if len(ring) < 3:
        continue
    c = ring.mean(0)
    d, _ = dist_to_road(c)
    if d > 110 or d < 14:
        continue
    found.append((d, ring, c))
found.sort(key=lambda f: f[0])
houses = 0
for d, ring, c in found[:320]:                                        # the nearest 320: enough to be the villages
    area = 0.5 * abs(np.dot(ring[:, 0], np.roll(ring[:, 1], 1)) - np.dot(ring[:, 1], np.roll(ring[:, 0], 1)))
    if area < 40 or area > 700:
        continue
    edges = np.roll(ring, -1, 0) - ring
    long = edges[int(np.argmax(np.hypot(edges[:, 0], edges[:, 1])))]
    along = math.degrees(math.atan2(long[1], long[0]))                # the frontage, clockwise from east (y is south)
    face, _ = facing_road(c)
    # Model x runs east at yaw 0 and yaw turns it clockwise: yaw = along lays x along the frontage. Of the two ways
    # round, take the one whose front (−z) faces the road.
    yaw_a, yaw_b = along % 360, (along + 180) % 360
    yaw = min((yaw_a, yaw_b), key=lambda a: abs((a - face + 180) % 360 - 180))
    if area < 75:
        model = HOUSES[0] if rng.random() < 0.6 else HOUSES[2]
    elif area < 130:
        model = HOUSES[1] if rng.random() < 0.5 else HOUSES[3]
    elif area < 260:
        model = HOUSES[4] if rng.random() < 0.4 else HOUSES[5]
    else:
        model = HOUSES[6]
    sc = max(0.8, min(1.35, math.sqrt(area / (model[1] * model[2]))))
    spot = RESEATED.get((r1(c[0]), r1(c[1])), (r1(c[0]), r1(c[1])))
    if spot is None:
        continue
    props.append({"model": model[0], "at": list(spot), "yaw": round(yaw, 1), "scale": round(sc, 2), "clear": round(max(model[1], model[2]) * sc * 0.6, 1)})
    houses += 1
print(f"{houses} houses on real buildings")

# A fingerpost where the Zig Zag Road meets Boxhill Road at the top: 8 m from the middle of the road, on the side the real
# one is (the ride's road is wider than the real one, whose verge is under its edge).
post, _, _ = by_the_road(51.24825, -0.29945, 8)
props.append({"scene": "fingerpost", "at": [r1(post[0]), r1(post[1])], "yaw": 45, "clear": 3})

write("props.json", {"props": props})

# ---------------------------------------------------------------- materials: flint, brick and clay tiles

MATS = {
    "paint-wall": {"color": "#e4ddd0", "build": {"wall": "flint", "roof": "plain-tile", "seed": 0.21}},
    "paint-wall-wf": {"color": "#e4ddd0", "build": {"wall": "flint", "roof": "plain-tile", "seed": 0.21}},
    "paint-roof": {"color": "#a65a3e", "build": {"wall": "brick", "roof": "plain-tile", "seed": 0.43}},
    "paint-roof-wrb": {"color": "#a65a3e", "build": {"wall": "brick", "roof": "plain-tile", "seed": 0.43}},
    "paint-chimney": {"color": "#9a4c36", "build": {"wall": "brick", "roof": "plain-tile", "seed": 0.6}},
    "paint-socle": {"color": "#9a4c36", "build": {"wall": "brick", "roof": "plain-tile", "seed": 0.7}},
    "paint-socle-stone": {"color": "#9a4c36", "build": {"wall": "brick", "roof": "plain-tile", "seed": 0.7}},
    "paint-socle-wrb": {"color": "#9a4c36", "build": {"wall": "brick", "roof": "plain-tile", "seed": 0.7}},
    "paint-shutter": {"color": "#e4ddd0", "build": {"wall": "flint", "roof": "plain-tile", "seed": 0.21}},
    "paint-trim": {"color": "#f4f1ea"},
    # Brick for the bigger houses and the townhouses, render for the villas: Surrey's mix.
    "cottage-b-gable-low/paint-wall": {"color": "#b0583e", "build": {"wall": "brick", "roof": "plain-tile", "seed": 0.33}},
    "cottage-b-gable-low/paint-shutter": {"color": "#b0583e", "build": {"wall": "brick", "roof": "plain-tile", "seed": 0.33}},
    "townhouse-2-gable-low/paint-wall": {"color": "#a8543c", "build": {"wall": "brick", "roof": "plain-tile", "seed": 0.52}},
    "townhouse-2-gable-low/paint-shutter": {"color": "#a8543c", "build": {"wall": "brick", "roof": "plain-tile", "seed": 0.52}},
    "farmhouse-gable-low/paint-wall": {"color": "#b4603f", "build": {"wall": "brick", "roof": "plain-tile", "seed": 0.12}},
    "farmhouse-gable-low/paint-shutter": {"color": "#b4603f", "build": {"wall": "brick", "roof": "plain-tile", "seed": 0.12}},
    "villa-gable-low/paint-wall": {"color": "#efe9dc", "build": {"wall": "render", "roof": "plain-tile", "seed": 0.8}},
    "villa-gable-low/paint-shutter": {"color": "#efe9dc", "build": {"wall": "render", "roof": "plain-tile", "seed": 0.8}},
}
write("materials.json", {"materials": MATS})

# ---------------------------------------------------------------- villages.json: how Surrey builds

# Every house on the map (the placed ones, and the farms and cottages the ride sets by the road) is one of these ways:
# red brick under clay tiles for the most part, with knapped flint, white render and tile-hung or boarded walls among it,
# and slate on a few roofs.
write("villages.json", {
    "styles": {
        "surrey": {
            "walls": [{"material": "brick", "colours": ["#9a4e38", "#a65a40", "#8e4833", "#b4603f"]}],
            "odd": [{"material": "flint", "colours": ["#8a8880", "#7e7c76"]},
                    {"material": "render", "colours": ["#efe9dc", "#e8e0cf"]},
                    {"material": "plain-tile", "colours": ["#a05640", "#94503c"]},
                    {"material": "weatherboard", "colours": ["#efece2", "#3c3a38"]}],
            "oddChance": 0.42,
            "roofs": [{"material": "plain-tile", "colours": ["#8e4a36", "#9a5440", "#a65a3e", "#7e4434"]},
                      {"material": "plain-tile", "colours": ["#864634", "#925040"]},
                      {"material": "slate", "colours": ["#565a62", "#4e535c"]}],
            "flat": {"material": "screed", "colours": ["#8a8a86"]},
            "socle": {"material": "brick", "colours": ["#7e4232", "#8a4a38"]},
            "socleChance": 0.5,
            "trim": ["#f2f0ea", "#ece8dc"],
            "surrounds": True,
            "forms": ["gable", "gable", "hip"],
            "pitch": [0.75, 0.95],
            "eaves": 0.35,
            "chimney": {"material": "brick", "colours": ["#8c4634", "#9a4e38"]},
            "roof": "steep",
        },
    },
    "styleOf": {"otherwise": "surrey"},
})

# ---------------------------------------------------------------- scenes: the viewpoint, the café, the roadside's

PEOPLE = [("base:man", {"clothes": "#2e5a9a", "clothes-legs": "#2a2a30"}), ("base:woman", {"clothes": "#c8322e", "clothes-legs": "#3a4a6a"}),
          ("base:child", {"clothes": "#e8b820", "clothes-legs": "#2a2a30"}), ("base:man", {"clothes": "#3a7a48", "clothes-legs": "#5a5048"}),
          ("base:woman", {"clothes": "#f2f2ee", "clothes-legs": "#1f2a3a"})]
viewpoint = {"pieces": [
    {"model": "base:cairn", "at": [0, -2], "scale": 1.6},
    {"model": "base:village-bench", "at": [-4, -0.5], "yaw": 90},
    {"model": "base:village-bench", "at": [4, -0.5], "yaw": 90},
    {"model": "base:village-bench", "at": [0, 2.5], "yaw": 90},
    {"model": PEOPLE[0][0], "at": [-1.4, -3.2], "yaw": 10, "tint": PEOPLE[0][1]},
    {"model": PEOPLE[1][0], "at": [-0.6, -3.4], "yaw": -8, "tint": PEOPLE[1][1]},
    {"model": PEOPLE[2][0], "at": [1.8, -3.0], "yaw": 20, "tint": PEOPLE[2][1]},
    {"model": "base:dog", "at": [2.6, -2.2], "yaw": 70},
]}
write("scenes/viewpoint.json", viewpoint)

cafe_scene = {"pieces": [
    {"model": "base:cottage-b-gable-low", "at": [0, 6], "yaw": 0},
    {"model": "base:kiosk", "at": [7.5, 4], "yaw": 0},
]}
for k, (x, z) in enumerate([(-5, -2), (-1.5, -2.5), (2, -2), (-3.5, -6), (0.5, -6.5), (4, -5.5)]):
    cafe_scene["pieces"].append({"model": "base:cafe-table", "at": [x, z], "yaw": 15 * k, "tint": {"paint": ["#2e5a3a", "#f2f2ee", "#c8322e"][k % 3]}})
for k, x in enumerate([-9.5, -8.0, 9.0]):
    cafe_scene["pieces"].append({"model": "base:bike-rack", "at": [x, -4], "yaw": 0})
KITS = [{"kit": "#c8322e", "accent": "#f2f2ee"}, {"kit": "#1f2a3a", "accent": "#e8b820"}, {"kit": "#2e8a5a", "accent": "#f2f2ee"},
        {"kit": "#f2f2ee", "accent": "#2e5a9a"}, {"kit": "#e8b820", "accent": "#1f2a3a"}]
for k, (x, z, yaw) in enumerate([(-9.8, -6.5, 0), (-8.4, -6.8, 4), (8.6, -6.2, -6), (-6.5, -9, 80), (6.0, -9.5, 100)]):
    cafe_scene["pieces"].append({"model": "base:rider", "at": [x, z], "yaw": yaw, "tint": KITS[k]})
for k, (x, z, yaw) in enumerate([(-4.2, -0.8, 160), (1.0, -1.2, 200), (-2.2, -4.6, 30), (3.0, -7.4, 300), (-0.8, -8.2, 90)]):
    mdl, tint = PEOPLE[k % len(PEOPLE)]
    cafe_scene["pieces"].append({"model": mdl, "at": [x, z], "yaw": yaw, "tint": tint})
cafe_scene["pieces"].append({"model": "base:village-bench", "at": [-6.5, 1.5], "yaw": 0})
cafe_scene["pieces"].append({"model": "base:village-bench", "at": [5.5, 1.5], "yaw": 0})
write("scenes/cafe-stop.json", cafe_scene)

# The roadside's scenes, borrowed from Bikar's own island (all of them Bikar's base models): farms, sheep and cows in
# the fields, timber and stumps in the woods, a cairn on top of the climb, a fingerpost.
VELORA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../../Maps/velora")
BORROW = ["farmstead", "sheep-fold", "cow-pasture", "hay-cart", "trough-gate", "scarecrow", "orchard",
          "timber-landing", "stumps", "mushroom-bank", "forestry-sign", "summit", "fingerpost"]
vr = json.load(open(os.path.join(VELORA, "roadside.json")))
for name in BORROW:
    write(f"scenes/{name}.json", json.load(open(os.path.join(VELORA, "scenes", f"{name}.json"))))
kinds = {}
for name in BORROW:
    k = dict(vr["scenes"][name])
    k["variants"] = [v for v in k["variants"] if "flavour" not in v and "biome" not in v] or [{"scenes": [name]}]
    kinds[name] = k
roadside = {
    "scenes": kinds,
    "decks": [
        {"biome": ["village"], "big": [["farmstead", 3], ["sheep-fold", 3], ["cow-pasture", 2], ["hay-cart", 2], ["orchard", 1]],
         "small": [["trough-gate", 3], ["scarecrow", 1]]},
        {"biome": ["forest"], "big": [["timber-landing", 2]], "small": [["stumps", 3], ["mushroom-bank", 2], ["forestry-sign", 1]]},
    ],
    "spacing": {"village": [380, 170], "forest": [420, 120]},
    "summits": "summit",
    "farDetail": 25,
}
write("roadside.json", roadside)
print(f"wrote map.json, theme.json, structures.json, props.json ({len(props)} placements), materials.json, villages.json, roadside.json, scenes")
