"""Box Hill Circuit, version 2: fills OpenStreetMap's woods near the road with trees, so the ride grows them as woods.

  python3 fill_woods.py <work-dir>     reads <work-dir>/osm/land.json and woodrel.json (fetch_osm.py), adds to props.json

Version 1 placed trees only on the Zig Zag's hanger; the rest of the woods were the country's regions, too coarse for
the woods' real edges. This adds Bikar's beeches, yews and birches in clumps (props.json `scatter`, a 30 m cell each)
wherever OpenStreetMap has wood within 180 m of the road: a tree every 7 m by the road, 9 m further in, 12 m beyond, as
`bikar map from-gpx` fills woods. Where they stand thick, the ride grows a wood's understorey round them (AGENTS.md,
props.json, "Woods"). Open fields stay open. Kept off the road, the houses and the scenes, and out of cells that already
have trees (the hanger), within a budget of copies so the map stays smooth on a phone.

Map data © OpenStreetMap contributors (ODbL).
"""
import json, math, os, random, sys
import numpy as np

WORK = sys.argv[1]
HERE = os.path.dirname(os.path.abspath(__file__))
MAP = os.path.dirname(HERE)
GEO = (51.2674, -0.2980)
COSLAT = math.cos(math.radians(GEO[0]))
CELL, REACH, ROAD_GAP, BUDGET = 30.0, 180.0, 13.0, 30_000
TREES = ("base:broadleaf-tree", "base:bush", "base:birch")


def m(lat, lon):
    return [(lon - GEO[1]) * COSLAT * 111320, (GEO[0] - lat) * 110574]


def inside(x, y, ring):
    """Ray casting for points (x, y), arrays, in a ring of [x, y] rows."""
    res = np.zeros(np.shape(x), bool)
    a, b = ring, np.roll(ring, -1, axis=0)
    for (ax, ay), (bx, by) in zip(a, b):
        res ^= ((ay > y) != (by > y)) & (x < (bx - ax) * (y - ay) / ((by - ay) or 1e-9) + ax)
    return res


# The woods: closed ways, and the multipolygons' outer rings joined end to end (as make_scenery.py reads them).
land = json.load(open(f"{WORK}/osm/land.json"))
nodes = {e["id"]: (e["lat"], e["lon"]) for e in land["elements"] if e["type"] == "node"}
rings = []
for w in (e for e in land["elements"] if e["type"] == "way"):
    t = w.get("tags", {})
    if (t.get("natural") in ("wood", "scrub") or t.get("landuse") == "forest") and len(w["nodes"]) >= 4 and w["nodes"][0] == w["nodes"][-1]:
        if all(n in nodes for n in w["nodes"]):
            rings.append(np.array([m(*nodes[n]) for n in w["nodes"]]))
if os.path.exists(f"{WORK}/osm/woodrel.json"):
    for rel in json.load(open(f"{WORK}/osm/woodrel.json"))["elements"]:
        parts = [[(g["lat"], g["lon"]) for g in mm["geometry"]] for mm in rel.get("members", []) if mm.get("role") == "outer" and mm.get("geometry")]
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
print(f"{len(rings)} woods")

# The road: the route's points, a point every 4 m along it.
mapj = json.load(open(os.path.join(MAP, "map.json")))
P = np.array(mapj["routes"][0]["points"], float)
road = []
for a, b in zip(P, np.roll(P, -1, axis=0)):
    n = max(1, int(np.hypot(*(b - a)) / 4))
    road += [a + (b - a) * k / n for k in range(n)]
road = np.array(road)


def road_dist(pts):
    pts = np.atleast_2d(pts)
    out = np.empty(len(pts))
    for i in range(0, len(pts), 2000):
        c = pts[i:i + 2000]
        out[i:i + 2000] = np.sqrt(((c[:, None, :] - road[None, :, :]) ** 2).sum(-1)).min(1)
    return out


# What's there already: trees (the hanger), and the houses and scenes the trees keep clear of.
props_path = os.path.join(MAP, "props.json")
props = json.load(open(props_path))
existing_trees, keep_clear = [], []
for p in props["props"]:
    if "at" not in p:
        continue
    if p.get("model") in TREES:
        existing_trees.append(p["at"])
    elif "billboard" not in p:
        keep_clear.append((p["at"], max(p.get("clear", 0), 14 if "scene" in p else 10)))
existing_trees = np.array(existing_trees) if existing_trees else np.zeros((0, 2))

# The cells near the road that are in a wood.
lo, hi = road.min(0) - REACH, road.max(0) + REACH
xs = np.arange(lo[0], hi[0], CELL) + CELL / 2
ys = np.arange(lo[1], hi[1], CELL) + CELL / 2
gx, gy = np.meshgrid(xs, ys)
centres = np.stack([gx.ravel(), gy.ravel()], 1)
d = road_dist(centres)
near = d <= REACH
centres, d = centres[near], d[near]
wooded = np.zeros(len(centres), bool)
for ring in rings:
    x0, y0 = ring.min(0); x1, y1 = ring.max(0)
    sel = (centres[:, 0] >= x0) & (centres[:, 0] <= x1) & (centres[:, 1] >= y0) & (centres[:, 1] <= y1) & ~wooded
    if sel.any():
        wooded[sel] |= inside(centres[sel, 0], centres[sel, 1], ring)
centres, d = centres[wooded], d[wooded]
print(f"{len(centres)} wooded cells within {REACH:.0f} m of the road")

rng = random.Random(2012)
added, copies = [], 0
r = CELL * 0.56
for (x, y), dist in sorted(zip(centres.tolist(), d.tolist()), key=lambda t: t[1]):
    if copies >= BUDGET:
        break
    # Cells that have trees already (the hanger) keep theirs; the houses and scenes keep their ground.
    if len(existing_trees) and (np.hypot(existing_trees[:, 0] - x, existing_trees[:, 1] - y) < CELL * 0.6).sum() >= 2:
        continue
    if any(math.hypot(x - a, y - b) < c + r for (a, b), c in keep_clear):
        continue
    spacing = 7 if dist < 60 else (9 if dist < 140 else 12)
    n = max(1, round(CELL * CELL / (spacing * spacing)))
    u = rng.random()
    model, scale = ("base:broadleaf-tree", [2.2, 3.2]) if u < 0.7 else (("base:bush", [2.4, 3.2]) if u < 0.9 else ("base:birch", [1.4, 2.0]))
    if dist - r >= ROAD_GAP:
        # A clump over the whole cell (the ride keeps any copy off a road).
        added.append({"model": model, "scatter": {"centre": [round(x, 1), round(y, 1)], "radius": round(r, 1), "count": n,
                                                  "seed": rng.randrange(1, 1 << 30), "scale": scale}})
        copies += n
    else:
        # By the road: one by one, each far enough from it.
        pts = np.array([[x + rng.uniform(-CELL / 2, CELL / 2), y + rng.uniform(-CELL / 2, CELL / 2)] for _ in range(n)])
        for (px, py), pd in zip(pts.tolist(), road_dist(pts).tolist()):
            if pd >= ROAD_GAP:
                added.append({"model": model, "at": [round(px, 1), round(py, 1)], "yaw": round(rng.uniform(0, 360), 1),
                              "scale": round(rng.uniform(*scale), 2)})
                copies += 1
print(f"{len(added)} placements, {copies} trees")

props["props"] += added
with open(props_path, "w") as f:
    json.dump(props, f, indent=2, ensure_ascii=False)
    f.write("\n")
