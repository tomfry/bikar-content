#!/usr/bin/env python3
"""Puts Jezero (network.py's network.json) into Velora's pack as its Mars. Rerunnable: each run takes out whatever
Mars it finds and puts Jezero in. Plain python3, nothing to install.

    python3 tools/velora/jezero/network.py    # first: the roads (network.json)
    python3 tools/velora/jezero/apply.py      # then: the pack (map.json, maps.json, life, landmarks, structures, chart)
    python3 tools/velora/jezero/bake.py       # then: the ground (heights.png)

What it changes (Maps/velora/map.json is the island's one source, as for tools/velora/roads.py, whose island and
routes it works with)
  world.network   the junctions and roads of the Mars it finds out; Jezero's in, its roads in the old ones' places in
                  the list (a road's place seeds its roadside, so nothing else on the island moves)
  world.regions   Mars's three, the first in the old Olympus's place, the others after the rest
  world.terrain   Mars's coast (the second ring) and no hills of the old Mars
  routes          Olympus Rim and Mars Warp out, Jezero Delta and Jezero Rim in where Olympus Rim stood; the Tour of
                  Velora's stretch from the north shore's west portal to its east one through Jezero, and not raced
  Maps/maps.json  the calendar's tour: Olympus Rim and Mars Warp out, Jezero Delta and Jezero Rim in, the Tour of Velora
                  out (it isn't raced), Regent's Park on
  and the pack's life.json, landmarks.json, structures.json and chart.json: the base and the Starship on Jezero's floor,
  the retired routes out of every list
"""
import json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))       # bikar-content
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import roads as R
import mapjson
from network import coast_ring

MAP = R.MAP
INDEX = os.path.join(ROOT, "Maps", "maps.json")
NET = json.load(open(os.path.join(HERE, "network.json")))

# The regions of Mars country, far enough north that the main island's north shore (and the warp portals on it) stay in
# their own country: the crater floor and the delta.
REGIONS = [("Jezero Crater", (3000.0, -8100.0), 2600.0), ("Jezero Delta", (-1200.0, -8100.0), 2600.0)]
# The junctions of Velora's Mars, the portals' too: the delta and the floor round it. (With the rim and Neretva Vallis
# Mars would be too big beside the rest of the island.)
VELORA_NODES = {"JS", "JK", "JD", "JC", "JN", "JW", "JE", "PN1", "PN2"}

# Every Mars course's legs follow its road to within this (metres: roads.make_legs), so the ground baked to meet the
# roads (bake.py) meets every course that rides them, and the Tour's too.
WITHIN = 0.2

# Numbers 26 and 27: built-in routes have 1 to 31 (five bits of a race code), every one its own for ever (Olympus Rim's 10
# and Mars Warp's 12 are retired, never to be used again; 23 to 25 are London's and Richmond Park's).
ROUTES = [
    dict(id="jezero", index=26, name="Jezero Delta",
         blurb="Jezero crater on Mars, true to its maps: from the base on the crater floor west under Kodiak butte, up the "
               "delta front's scarp, round Belva crater on top of the delta and down its north edge to the floor.",
         suits=[".rolling", ".flat", ".intervals", ".timeTrial"],
         nodes=["JS", "JK", "JD", "JC", "JN", "JS"], sprint=("Jezero Floor", "Kodiak Sprint", 0),
         climbs={"Delta Front": "Delta Front", "Belva Road": "Delta Front", "Jezero Floor": "Kodiak Rise"}, within=WITHIN),
]
# Routes taken out. Their numbers (Jezero Rim's was 27) are never to be used again.
RETIRED = ("olympus", "marswarp", "jezerorim")
# The Tour of Velora's way through Mars, from the west portal to the east one: under Kodiak's south side to the base,
# the delta's loop, and back into the tunnel at the base.
TOUR = dict(id="tour", nodes=["PN1", "JW", "JE", "JS", "JK", "JD", "JC", "JN", "JS", "PN2"],
            climbs={"Delta Front": "Delta Front", "Belva Road": "Delta Front", "Jezero Floor": "Kodiak Rise"}, within=WITHIN)
# The Tour's heights everywhere else are the ground's (the grid was baked to them), and they're its legs closed round the
# lap (MapLap.close tilts the flats by what the lap climbs). So its way through Mars has to climb what SOURCE's Tour
# (below) does there, 0.766 m down between the portals as its legs read before the closing, or every flat of the lap
# would tilt and the whole island's roads lift off their ground. It reaches the west portal 1.35 m over the network's
# portal (its own heights, closed, against the network's): the tunnel there comes down those 1.35 m, so on Mars it rides
# the network's heights (the ground's, and Jezero's courses'), and the tunnel home makes up the rest. (Both measured
# with lap.py.)
TOUR_RISE, TOUR_ENTRY = -0.7660, 1.3506
# The map without Jezero, whose Tour every run splices afresh: splicing the file's own Tour again would
# stretch its other legs a little further each time, and take its heights off the ground baked to them.
SOURCE = os.path.join(HERE, "source")

def mars_node(k, nodes_new):
    return k == "MC" or re.fullmatch(r"M\d+", k) is not None or k in nodes_new

# ---------------------------------------------------------------------------------------------------------------
# The island: its network, regions and coast

def update_island(data):
    all_nodes = NET["nodes"]
    new_nodes = {k: v for k, v in all_nodes.items() if k in VELORA_NODES}
    new_roads = [r for r in NET["roads"] if r["a"] in VELORA_NODES and r["b"] in VELORA_NODES]
    slots = [i for i, r in enumerate(data["roads"]) if mars_node(r["a"], all_nodes) or mars_node(r["b"], all_nodes)]
    assert len(slots) >= len(new_roads), "%d places for %d roads" % (len(slots), len(new_roads))
    # A road that's there already keeps its place (a road's place in the list seeds its roadside); a tunnel keeps its
    # portal's; a new road takes a free place.
    place = {}
    for i in slots:
        r = data["roads"][i]
        place[(r["a"], r["b"])] = i
        if r["k"] == "tunnel": place[("tunnel", r["a"] if r["a"].startswith("PN") else r["b"])] = i
    free = list(slots)
    put = {}
    for r in new_roads:
        i = place.get((r["a"], r["b"])) if r["k"] != "tunnel" else place.get(("tunnel", r["a"]))
        if i is not None and i in free: put[i] = r; free.remove(i)
    for r in new_roads:
        if any(r is x for x in put.values()): continue
        put[free.pop(0)] = r
    for i, r in put.items(): data["roads"][i] = r
    # Places left over (where the Mars it found had more roads): the list's last roads move into them, so no other road
    # on the island moves (only those few, and their roadsides, change places).
    for i in sorted(free):
        while len(data["roads"]) - 1 in free and len(data["roads"]) - 1 > i:
            free.remove(len(data["roads"]) - 1); data["roads"].pop()
        if len(data["roads"]) - 1 > i: data["roads"][i] = data["roads"].pop()
        elif len(data["roads"]) - 1 == i: data["roads"].pop()
    for k in [k for k in data["nodes"] if mars_node(k, all_nodes)]: del data["nodes"][k]
    for k, v in new_nodes.items(): data["nodes"][k] = v
    # Regions: the first Mars region takes the old Olympus's place, the others go at the end (roads.py puts its own back
    # where they stood, so these stay after them).
    names = {n for n, _, _ in REGIONS} | {"Olympus", "Jezero Rim"}
    first = next(i for i, r in enumerate(data["regions"]) if r["n"] in names)
    rest = [r for r in data["regions"] if r["n"] not in names]
    mk = lambda n, c, rad: {"b": "mars", "c": [c[0], c[1]], "n": n, "r": rad}
    data["regions"] = rest[:first] + [mk(*REGIONS[0])] + rest[first:] + [mk(*x) for x in REGIONS[1:]]
    # The coast: Mars's ring is the one north of the main island.
    k = next(i for i, ring in enumerate(data["coasts"]) if max(p[1] for p in ring) < -4800 or i == 1)
    data["coasts"][k] = [[p[0], p[1]] for p in coast_ring()]
    return data

def update_world(J, data):
    R.update_map(J, data)
    terrain = J["world"]["terrain"]
    terrain["coasts"] = data["coasts"]
    # The old Mars's hills (Olympus Mons and its shoulder).
    terrain["hills"] = [h for h in terrain["hills"] if h["centre"] != [1000, -7100]]

# ---------------------------------------------------------------------------------------------------------------
# The routes

def update_routes(J, data):
    """Jezero Delta and Jezero Rim where Olympus Rim stood (in place, if they're there already), Mars Warp out."""
    infos, outs = [], []
    for route in ROUTES:
        out, info = R.route_json(data, route)
        outs.append(out); infos.append(info)
    ids = [r["id"] for r in J["routes"]]
    if "olympus" in ids:
        at = ids.index("olympus")
        J["routes"][at:at + 1] = [{**out, "multiplayer": True} for out in outs]
    J["routes"] = [r for r in J["routes"] if r["id"] not in RETIRED]
    for out in outs: R.put_route(J, out)
    return infos

def original_tour():
    text = open(os.path.join(SOURCE, "map.json")).read()
    return mapjson.route(json.loads(text), TOUR["id"])

def splice_tour(data, tour):
    """The Tour (its pre-Jezero self) with its stretch between the two warp portals rebuilt from the roads, as roads.py
    splices the Col du Géant's: its points and legs there, its forks', winds' and streets' places on the lap after it."""
    lo, size = data["lo"], data["size"]
    nodes = data["nodes"]
    # Its forks on the old Mars go with it.
    tour["forks"] = [f for f in tour.get("forks", []) if all(n in nodes for n in f.get("nodes", []))]
    unit = [R.unit_of(data, p, 4) for p in tour["points"]]
    def curve(u):
        c = R.spline_points(u)
        return c, R.cumulative(c)
    def at(c, cum, p):
        q = ((p[0] - lo[0]) / size, (p[1] - lo[1]) / size)
        i = min(range(len(c)), key=lambda k: (c[k][0] - q[0]) ** 2 + (c[k][1] - q[1]) ** 2)
        return cum[i] * size
    first, last = TOUR["nodes"][0], TOUR["nodes"][-1]
    c0, cum0 = curve(unit)
    total0 = round(cum0[-1] * size / 10) * 10
    s1, s5 = at(c0, cum0, nodes[first]), at(c0, cum0, nodes[last])
    pts, names = R.open_stretch(data, TOUR["nodes"])
    new_unit = [R.unit_of(data, p, 5) for p in R.open_control_points(pts)]
    i1 = min(range(len(unit)), key=lambda k: (unit[k][0] - new_unit[0][0]) ** 2 + (unit[k][1] - new_unit[0][1]) ** 2)
    i5 = min(range(len(unit)), key=lambda k: (unit[k][0] - new_unit[-1][0]) ** 2 + (unit[k][1] - new_unit[-1][1]) ** 2)
    assert i1 < i5, (i1, i5)
    unit1 = unit[:i1] + new_unit + unit[i5 + 1:]
    c1, cum1 = curve(unit1)
    total1 = round(cum1[-1] * size / 10) * 10
    t1, t5 = at(c1, cum1, nodes[first]), at(c1, cum1, nodes[last])
    shift = (t5 - t1) - (s5 - s1)
    def moved(u):
        s = u * total0
        return (s if s <= s1 else s + shift) / total1
    legs = [R.leg_of(l) for l in tour["legs"]]
    k = total0 / sum(l[0] for l in legs)
    for l in legs: l[0] *= k
    before, after, at_s = [], [], 0.0
    for l in legs:
        a, b = at_s, at_s + l[0]
        if b <= s1 + 0.05: before.append(l)
        elif a >= s5 - 0.05: after.append(l)
        else:
            if a < s1: before.append([s1 - a, l[1], l[2], l[3]])
            if b > s5: after.append([b - s5, l[1], l[2], None if l[2] == "road" else l[3]])
        at_s = b
    mid, _, _ = R.make_legs(pts, names, dict(climbs=TOUR["climbs"], within=TOUR["within"]))
    mid = R.stretched(mid, t5 - t1)
    # The tunnels take the steps (TOUR_RISE): the first comes down to the network's heights, the last makes up the rest.
    into, home = [], []
    for l in mid:
        if l[2] != "road" or l[4] != "Mars Warp Tunnel": break
        into.append(l)
    for l in reversed(mid):
        if l[2] != "road" or l[4] != "Mars Warp Tunnel": break
        home.append(l)
    assert into and home and not set(map(id, into)) & set(map(id, home)), "the stretch starts and ends in its tunnels"
    def lift(legs, by):
        m = sum(l[0] for l in legs)
        for l in legs: l[1] += by / m * 100
    rise = sum(l[0] * l[1] / 100 for l in mid)
    lift(into, -TOUR_ENTRY)
    lift(home, TOUR_RISE - rise + TOUR_ENTRY)
    mid = [l[:4] for l in R.settle(mid)]
    legs1 = before + mid + after
    # (Laid in the route to four places, as its other points are.)
    tour["points"] = [mapjson.from_unit((round(u[0], 4), round(u[1], 4)), R.box_of(data)) for u in unit1]
    tour["legs"] = [R.leg_json(l) for l in legs1]
    for f in tour["forks"]:
        f["start"] = float("%.4f" % (at(c1, cum1, nodes[f["nodes"][0]]) / total1))
        f["end"] = float("%.4f" % (at(c1, cum1, nodes[f["nodes"][-1]]) / total1))
    # Winds in the stretch go; the others move with it.
    tour["wind"] = [w for w in tour.get("wind", []) if not (w["end"] * total0 > s1 and w["start"] * total0 < s5)]
    for w in tour["wind"]:
        w["start"], w["end"] = float("%.2f" % moved(w["start"])), float("%.2f" % moved(w["end"]))
    if not tour["wind"]: tour.pop("wind")
    spans = [(moved(st["start"]), st["name"]) for st in tour.get("streets", []) if st["start"] * total0 < s1 - 5 or st["start"] * total0 > s5 - 5]
    cum = R.cumulative(pts)
    for i, nm in enumerate(names):
        u = (t1 + cum[max(i - 1, 0)] / cum[-1] * (t5 - t1)) / total1 if i else t1 / total1
        spans.append((u, nm))
    spans.sort()
    merged = []
    for u, n in spans:
        if not merged or merged[-1][1] != n: merged.append((u, n))
    tour["streets"] = [{"start": float("%.4f" % u), "name": n} for u, n in merged]
    # Its junctions: the stretch's in place of the old.
    ids = tour["nodes"]
    a, b = ids.index(first), ids.index(last)
    tour["nodes"] = ids[:a] + TOUR["nodes"] + ids[b + 1:]
    # It isn't raced (a private race doesn't offer it, nor the calendar): it rides through Mars and the Neon Quarter.
    tour["racing"] = False
    return dict(old=total0, new=total1, stretch_old=s5 - s1, stretch_new=t5 - t1, legs=len(legs1))

# ---------------------------------------------------------------------------------------------------------------
# Maps/maps.json: the calendar

def update_calendar(index):
    ids = index["calendar"]["tour"]
    # Jezero Delta where Olympus Rim was (after the Neon Circuit).
    out = [i for i in ids if i not in RETIRED + ("tour", "jezero")]
    out.insert(out.index("neon") + 1, "jezero")
    # Twenty-three maps on the tour: it visits its maps in turn twelve times a day, and 23 (prime to 12) shares them out
    # evenly, a race on each at least every two and a half days. Regent's Park (in place of the Tour of Velora, which
    # isn't raced) and City Loop (in place of Mars Warp) make up the 23.
    for extra in ("regents", "city"):
        if extra not in out: out.append(extra)
    index["calendar"]["tour"] = out

# ---------------------------------------------------------------------------------------------------------------
# The pack's own files: the base and the Starship moved to Jezero's floor, the retired routes out of every list.

PACK = os.path.join(ROOT, "Maps", "velora")
BASE = dict(at=[3800, -6380], yaw=250)     # on the floor 160 m east of the start, facing it
STARSHIP = [4350, -6950]                   # 800 m beyond the base, for safety

def update_pack():
    # life.json (it round-trips through json): the Starship's launch at one place for every route; flocks and anything
    # else kept to the retired routes alone go, and the retired ids leave every other list.
    path = os.path.join(PACK, "life.json")
    life = json.load(open(path))
    for t in life.get("timelines", []):
        if t.get("name") == "rocket":
            t.pop("places", None); t["at"] = STARSHIP
    for key in ("movers", "flocks", "moving", "timelines"):
        kept = []
        for x in life.get(key, []):
            if "routes" in x:
                x["routes"] = [r for r in x["routes"] if r not in RETIRED]
                if not x["routes"]: continue
            kept.append(x)
        if key in life: life[key] = kept
    open(path, "w").write(json.dumps(life, indent=2, ensure_ascii=False, separators=(",", ": ")) + "\n")
    # landmarks.json (hand laid out): the base's site.
    path = os.path.join(PACK, "landmarks.json")
    src = open(path).read()
    src, n = re.subn(r'(\{ *"kind": "marsbase", "at": \[)[-\d.]+, [-\d.]+(\], "lift": [-\d.]+, "yaw": )[-\d.]+',
                     lambda m: "%s%s, %s%s%s" % (m.group(1), BASE["at"][0], BASE["at"][1], m.group(2), BASE["yaw"]), src)
    assert n == 1, "the base's site wasn't found in landmarks.json"
    open(path, "w").write(src)
    # structures.json (hand laid out): the retired ids out of its route lists.
    path = os.path.join(PACK, "structures.json")
    src = open(path).read()
    for r in RETIRED: src = src.replace('"%s", ' % r, "").replace(', "%s"' % r, "")
    open(path, "w").write(src)
    # chart.json: the base's badge.
    path = os.path.join(PACK, "chart.json")
    src = open(path).read().replace('"Olympus Base"', '"Jezero Base"')
    open(path, "w").write(src)

def main():
    J = mapjson.load(MAP)
    data = R.island(J)
    update_island(data)
    update_world(J, data)
    infos = update_routes(J, data)
    tour = json.loads(json.dumps(original_tour()))
    tinfo = splice_tour(data, tour)
    current = mapjson.route(J, TOUR["id"])
    for k in [k for k in current if k not in tour]: current.pop(k)
    current.update(tour)
    for i in infos:
        print("%-10s drawn %6.0f m, legs %6.0f m (%+.1f%%), net %+.1f m, +%.0f m, steepest %.1f%%, %d points, %d legs, sprint %s, climbs %s, %s" % (
            i["id"], i["drawn"], i["legs"], (i["legs"] / i["drawn"] - 1) * 100, i["net"], i["ascent"], i["steepest"], i["points"],
            i["nlegs"], i["sprint"], i["kom"], " ".join(i["locked"])))
        if i["turns"]: print("           turns: " + ", ".join(i["turns"]))
    print("tour       %.0f m -> %.0f m (the Mars stretch %.0f m -> %.0f m), %d legs" % (tinfo["old"], tinfo["new"], tinfo["stretch_old"], tinfo["stretch_new"], tinfo["legs"]))
    changed = mapjson.save(MAP, J)
    index = mapjson.load(INDEX)
    update_calendar(index)
    changed_index = mapjson.save(INDEX, index)
    update_pack()
    print("%s map.json, %s maps.json; the pack's life, landmarks, structures and chart brought up to date" %
          ("wrote" if changed else "no change to", "wrote" if changed_index else "no change to"))

if __name__ == "__main__":
    main()
