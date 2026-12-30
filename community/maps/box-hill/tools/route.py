"""Box Hill Circuit: the lap's road from OpenStreetMap.

Reads osm/roads.json (an Overpass download of every highway in 51.235,-0.35,51.305,-0.25) and finds the 2012
road-race circuit through its waypoints by the shortest legal path on the drivable roads, keeping to the circuit's own
roads: Zig Zag Road, Boxhill Road, the B2033 (Headley Common Road, Leech Lane, Mill Way), the A24 back south past Mickleham to
Burford Bridge, and 300 m of the B2209 (Old London Road) to the foot of the climb. Writes work/route.json: the lap as [lat, lon] points with each point's road
name. Map data © OpenStreetMap contributors (ODbL).

Usage: python3 route.py <roads.json> <out.json>
"""
import heapq, json, math, sys
from collections import defaultdict

roads, out = sys.argv[1], sys.argv[2]
d = json.load(open(roads))
nodes = {e["id"]: (e["lat"], e["lon"]) for e in d["elements"] if e["type"] == "node"}
ways = [e for e in d["elements"] if e["type"] == "way"]
DRIVE = {"trunk", "primary", "secondary", "tertiary", "unclassified", "residential", "trunk_link", "primary_link",
         "secondary_link", "tertiary_link"}
CIRCUIT_NAMES = {"Zig Zag Road", "Boxhill Road", "Old London Road", "Headley Common Road", "Leech Lane", "Mill Way",
                 "Mickleham Bypass", "Leatherhead By-Pass", "Beaverbrook Roundabout", "Givons Grove Roundabout",
                 "Burford Bridge Roundabout"}
CIRCUIT_REFS = {"B2033", "B2209", "A24"}

def dist(a, b):
    la = math.radians((a[0] + b[0]) / 2)
    return math.hypot((a[0] - b[0]) * 110574, (a[1] - b[1]) * 111320 * math.cos(la))

graph = defaultdict(list)   # node -> [(next node, metres, cost, way)]
for w in ways:
    t = w.get("tags", {})
    if t.get("highway") not in DRIVE:
        continue
    on_circuit = t.get("name") in CIRCUIT_NAMES or t.get("ref") in CIRCUIT_REFS or t.get("junction") == "roundabout"
    factor = 1 if on_circuit else 25          # keep to the circuit's roads
    oneway = t.get("oneway") == "yes" or t.get("junction") == "roundabout"
    ns = w["nodes"]
    for a, b in zip(ns, ns[1:]):
        m = dist(nodes[a], nodes[b])
        graph[a].append((b, m, m * factor, w))
        if not oneway:
            graph[b].append((a, m, m * factor, w))

road_of = defaultdict(set)   # node -> the names and refs of the ways through it
for w in ways:
    t = w.get("tags", {})
    if t.get("highway") in DRIVE:
        for n in w["nodes"]:
            road_of[n].update(v for v in (t.get("name"), t.get("ref"), "way/%d" % w["id"]) if v)

def nearest(lat, lon, road):
    """The nearest node on a way of that name or ref."""
    return min((n for n in graph if road in road_of[n]), key=lambda n: dist(nodes[n], (lat, lon)))

def path(a, b):
    q, seen, prev = [(0, a)], {a: 0}, {}
    while q:
        c, n = heapq.heappop(q)
        if n == b:
            break
        if c > seen.get(n, 1e18):
            continue
        for m, metres, cost, w in graph[n]:
            if c + cost < seen.get(m, 1e18):
                seen[m] = c + cost; prev[m] = (n, w); heapq.heappush(q, (c + cost, m))
    out, n = [], b
    while n != a:
        p, w = prev[n]; out.append((n, w)); n = p
    return list(reversed(out))

# The circuit's waypoints, in riding order (checked against OSM's own junctions).
WAYPOINTS = [
    ("foot of Zig Zag Road", 51.2579, -0.3228, "Zig Zag Road"),
    ("Zig Zag Road, the top", 51.2497, -0.3129, "Zig Zag Road"),
    ("Zig Zag Road meets Boxhill Road", 51.2481, -0.2997, "Boxhill Road"),
    ("Box Hill village", 51.2547, -0.2765, "Boxhill Road"),
    ("Boxhill Road meets Headley Common Road", 51.2631, -0.2660, "Headley Common Road"),
    ("Headley", 51.2730, -0.2731, "Leech Lane"),
    ("Leech Lane meets Mill Way", 51.2755, -0.2823, "Mill Way"),
    ("B2033 at the A24", 51.2865, -0.3108, "Beaverbrook Roundabout"),
    ("Givons Grove roundabout", 51.2800, -0.3180, "Givons Grove Roundabout"),
    ("the A24 past Mickleham, southbound", 51.2620, -0.3270, "way/29696105"),
    ("Burford Bridge roundabout", 51.2545, -0.3225, "Burford Bridge Roundabout"),
    ("Old London Road", 51.2560, -0.3222, "Old London Road"),
]
ids = [nearest(lat, lon, road) for _, lat, lon, road in WAYPOINTS]
lap = []
for a, b in zip(ids, ids[1:] + ids[:1]):
    lap += path(a, b)
pts, total = [], 0.0
prev = nodes[lap[-1][0]]
for n, w in lap:
    t = w["tags"]
    total += dist(prev, nodes[n]); prev = nodes[n]
    pts.append({"lat": nodes[n][0], "lon": nodes[n][1], "road": t.get("name") or t.get("ref") or "", "ref": t.get("ref", ""),
                "highway": t["highway"], "way": w["id"]})
json.dump({"points": pts, "length": total}, open(out, "w"), indent=0)
print(f"{len(pts)} points, {total:.0f} m")
s, prevp = 0.0, pts[-1]
seg = []
for p in pts:
    s += dist((prevp["lat"], prevp["lon"]), (p["lat"], p["lon"])); prevp = p
    key = (p["road"], p["ref"], p["highway"])
    if not seg or seg[-1][0] != key:
        seg.append([key, s])
for k, s0 in seg:
    print(f"{s0:7.0f} m  {k}")
