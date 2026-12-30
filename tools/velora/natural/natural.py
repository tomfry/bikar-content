#!/usr/bin/env python3
"""Velora's island (docs/velora-terrain.md): builds the island from its natural ground and writes it into
the pack. Plain Python and a Swift tool (land.swift), nothing to install.

    python3 tools/velora/natural/natural.py shape  <work>     the coast, islands, lake and erosion → <work>/ground.f32
    python3 tools/velora/natural/natural.py build  <work> [--write]   the whole island (shape, roads, press, courses),
                                                              into the pack with --write
    python3 tools/velora/natural/natural.py preview <work> <grid.f32> <out.png> [x0 y0 x1 y1 metres-a-pixel]

<work> is a scratch folder holding natural.f32 and rough.f32 (TerrainBake's bakeNatural) and the land tool (`land`,
built from land.swift with swiftc -O). Every design choice is in design.py.

The last press meets the roads as the engine draws them: after a build that changes the roads, export them into
<work>/lines.json (TerrainBake's bakeLines, from the pack just written) and build again; the roads come out the same,
and the grid meets each one where it's drawn, at its drawn height (ReliefTests). Without lines.json, or with one from
other roads, the press follows the network's own roads.
"""
import json, math, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(HERE, "..", ".."))
import design as D
import grid as G
import mapjson

MAP = os.path.join(ROOT, "Maps", "velora", "map.json")
# The hand-drawn island this one is shaped from (its map.json and heights.png): every run starts from them, so it can be
# run again; it writes back only what it makes (OWNED_WORLD and the courses), every other field of map.json staying as it is.
SOURCE = os.path.join(HERE, "source")
OWNED_WORLD = ("network", "terrain", "villages", "regions")

def source_map():
    """The island's map.json it's shaped from (SOURCE), with today's other world fields."""
    text = open(os.path.join(SOURCE, "map.json")).read()
    J = json.loads(text)
    now = mapjson.load(MAP)
    for k, v in now["world"].items():
        if k not in OWNED_WORLD: J["world"][k] = v
    return J

def original_heights(out):
    """SOURCE's heights.png as raw floats (old.f32)."""
    J = json.load(open(os.path.join(SOURCE, "map.json")))
    b = J["world"]["terrain"]["base"]
    G.png_to_f32(os.path.join(SOURCE, "heights.png"), b["low"], b["high"], out)

def land_tool(work, cmd, job):
    path = os.path.join(work, "job-%s.json" % cmd)
    json.dump(job, open(path, "w"))
    subprocess.run([os.path.join(work, "land"), cmd, path], check=True)

def base_job(work):
    return {"w": D.W, "h": D.H, "origin": list(D.ORIGIN), "cell": D.CELL}

def protected(J):
    """Places the shore keeps to: the villages on the water, the landmarks by the sea, the bridges' ends and the
    junctions of the roads that are kept."""
    w = J["world"]
    out = []
    for v in w["villages"]:
        if v["kind"] in ("fishing", "harbour"): out.append({"at": v["centre"], "r": min(v.get("square", 120), 180)})
    kept = [r for r in w["network"]["roads"] if r["name"] in D.KEEP_ROADS]
    for r in kept:
        if r["kind"] in ("bridge", "tunnel"):
            for p in (r["points"][0], r["points"][-1]): out.append({"at": p[:2], "r": 90 if r["kind"] == "bridge" else 160})
    # … and the roads up to them: the last 300 m of every laid road that reaches a bridge's or a tunnel's end (a tunnel's
    # mouth on a spit of land keeps its spit).
    ends = {r[k] for r in kept if r["kind"] in ("bridge", "tunnel") for k in ("from", "to")}
    nodes = {n["id"]: n["at"] for n in w["network"]["nodes"]}
    for r in w["network"]["roads"]:
        if r["name"] in D.KEEP_ROADS: continue
        for end in (r["from"], r["to"]):
            if end not in ends: continue
            for q in r["points"][::4]:
                if math.hypot(q[0] - nodes[end][0], q[1] - nodes[end][1]) < 300: out.append({"at": q[:2], "r": 50})
    book = json.load(open(os.path.join(ROOT, "Maps", "velora", "landmarks.json")))
    for s in book.get("sites", []):
        if s["kind"] in ("lighthouse", "harbour"): out.append({"at": s["at"], "r": 160})
    return out

def leg_kept(r):
    """One road of a name kept as it was, ground and all (design.KEEP_ROAD_LEGS)."""
    return (r["name"], r["from"], r["to"]) in D.KEEP_ROAD_LEGS

def mapjson_num(x):
    return ("%.1f" % x).rstrip("0").rstrip(".")

def circle(c, r, n=28):
    return [[c[0] + r * math.cos(2 * math.pi * k / n), c[1] + r * math.sin(2 * math.pi * k / n)] for k in range(n)]

def landmark_ground():
    """The ground the landmarks stand on, kept as it is (design.LANDMARK_GROUND: metres round each kind; a cable car's
    stations too, at its ropes' ends)."""
    book = json.load(open(os.path.join(ROOT, "Maps", "velora", "landmarks.json")))
    out = []
    for s in book.get("sites", []):
        r = D.LANDMARK_GROUND.get(s["kind"], D.LANDMARK_GROUND["*"])
        if r: out.append(circle(s["at"], r))
        for path in s.get("paths", {}).values():
            for q in (path[0], path[-1]):
                out.append(circle((s["at"][0] + q[0], s["at"][1] + q[2]), 70))
    return out

def hairpins(pts, span=3, turn=140):
    """The hairpins of a road (its points every 20 m): where it turns back on itself by more than `turn` degrees over
    `span` points either side, one apex each (the sharpest point)."""
    def head(a, b): return math.atan2(b[1] - a[1], b[0] - a[0])
    found = []
    for i in range(span, len(pts) - span):
        d = abs((head(pts[i], pts[i + span]) - head(pts[i - span], pts[i]) + math.pi) % (2 * math.pi) - math.pi)
        if math.degrees(d) > turn: found.append((i, math.degrees(d)))
    apexes = []
    for i, d in found:
        if apexes and i - apexes[-1][0] <= span * 2:
            if d > apexes[-1][1]: apexes[-1] = (i, d)
        else: apexes.append((i, d))
    return [pts[i] for i, _ in apexes]

def shape(work):
    J = source_map()
    t = J["world"]["terrain"]
    old = os.path.join(work, "old.f32")
    if not os.path.exists(old): original_heights(old)
    job = base_job(work)
    job.update({
        "natural": os.path.join(work, "natural.f32"), "old": old,
        **({"rough": os.path.join(work, "rough.f32")} if os.path.exists(os.path.join(work, "rough.f32")) else {}),
        "coasts": [t["coasts"][i] for i in D.SHAPED_COASTS],
        "keep": [[list(p) for p in r] for r in D.KEEP] + landmark_ground(), "keepBlend": 120,
        "keepLines": [{"points": [q[:2] for q in r["points"]], "r": D.KEEP_CORRIDOR} for r in J["world"]["network"]["roads"]
                      if r["name"] in D.KEEP_GROUND_ROADS or leg_kept(r)],
        "protect": protected(J),
        "wet": [{"points": [q[:2] for q in r["points"]], "r": 40} for r in J["world"]["network"]["roads"] if r["kind"] == "bridge"],
        "coast": D.COAST,
        "islands": [dict(at=list(i["at"]), length=i["length"], width=i["width"], angle=i.get("angle", 0), bend=i.get("bend", 0),
                         height=i["height"], ragged=i.get("ragged", 0.25), seed=17 * n + 5) for n, i in enumerate(D.ISLANDS)],
        "lakes": [dict(name=l["name"], level=l["level"], depth=l["depth"], ragged=l["ragged"], seed=l["seed"], tolerance=l.get("tolerance", 2.5),
                       bones=[dict(a=list(b["a"]), b=list(b["b"]), r=b["r"]) for b in l["bones"]]) for l in D.LAKES],
        "erosion": {"droplets": 450000, "seed": 11, "strength": 1.0},
        "islandArea": 300000, "tolerance": 3,
        "out": os.path.join(work, "ground.f32"), "shores": os.path.join(work, "shores.json"),
    })
    land_tool(work, "shape", job)

def preview(work, grid, out, box=None, px=12, extra=None):
    J = mapjson.load(MAP)
    lines = []
    shores = os.path.join(work, "shores.json")
    if os.path.exists(shores):
        s = json.load(open(shores))
        lines += [{"points": r, "colour": [255, 255, 255], "width": 1, "closed": True} for r in s["coasts"]]
        lines += [{"points": l["points"], "colour": [60, 140, 255], "width": 2, "closed": True} for l in s["lakes"]]
    for r in (extra or []): lines.append(r)
    job = base_job(work)
    job.update({"grid": grid, "pixel": px, "lines": lines, "out": out + ".bmp"})
    if box: job["box"] = box
    land_tool(work, "preview", job)
    subprocess.run(["sips", "-s", "format", "png", out + ".bmp", "--out", out], check=True, capture_output=True)
    os.remove(out + ".bmp")

def main():
    cmd, work = sys.argv[1], sys.argv[2]
    if cmd == "shape": shape(work)
    elif cmd == "build": build(work, write="--write" in sys.argv)
    elif cmd == "preview":
        box = [float(v) for v in sys.argv[5:9]] if len(sys.argv) > 8 else None
        preview(work, sys.argv[3], sys.argv[4], box, float(sys.argv[9]) if len(sys.argv) > 9 else 12)

# ---------------------------------------------------------------------------------------------------------------
# The roads laid afresh

import array
import roads as R

def load_f32(path):
    a = array.array("f")
    with open(path, "rb") as f: a.fromfile(f, D.W * D.H)
    if sys.byteorder != "little": a.byteswap()
    return a

class Ground:
    """A grid of heights (metres) read bilinear, in the map's metres."""
    def __init__(self, path): self.a = load_f32(path)
    def at(self, x, y):
        gx = min(max((x - D.ORIGIN[0]) / D.CELL, 0), D.W - 1.001); gy = min(max((y - D.ORIGIN[1]) / D.CELL, 0), D.H - 1.001)
        i, j = int(gx), int(gy); fx, fy = gx - i, gy - j; a = self.a; w = D.W
        return (a[j * w + i] * (1 - fx) + a[j * w + i + 1] * fx) * (1 - fy) + (a[(j + 1) * w + i] * (1 - fx) + a[(j + 1) * w + i + 1] * fx) * fy
    def soft(self, x, y, r=24):
        return sum(self.at(x + dx, y + dy) for dx in (-r, 0, r) for dy in (-r, 0, r)) / 9

def kind_of(name, a=None, b=None):
    """A road's kind (design.ROAD_KINDS): by its stretch (`Name|From|To`) if that's given one, else by its name."""
    for n, k in D.ROAD_KINDS:
        if n in ("%s|%s|%s" % (name, a, b), "%s|%s|%s" % (name, b, a)): return k
    for n, k in D.ROAD_KINDS:
        if n == name: return k
    return "lane"

def rank(r):
    keys = [n for n, _ in D.ROAD_KINDS]
    for key in ("%s|%s|%s" % (r["name"], r["from"], r["to"]), "%s|%s|%s" % (r["name"], r["to"], r["from"]), r["name"]):
        if key in keys: return keys.index(key)
    return 999

def chaikin(p, passes=3):
    for _ in range(passes):
        q = [p[0]]
        for a, b in zip(p, p[1:]):
            q.append((a[0] * 0.75 + b[0] * 0.25, a[1] * 0.75 + b[1] * 0.25)); q.append((a[0] * 0.25 + b[0] * 0.75, a[1] * 0.25 + b[1] * 0.75))
        q.append(p[-1]); p = q
    return p

def profile(pts, ground, h0, h1, limit, window=3, ends=(0.03, 0.03), land=(0.0, 0.0), aim=(0.0, 0.0)):
    """The road's heights: the ground's along it, evened out over ~140 m (a road is cut and filled), its ends at the
    junctions' heights, and no 20 m steeper than `limit`."""
    n = len(pts)
    e = [ground.soft(x, y) for x, y in pts]
    e[0], e[-1] = h0, h1
    for _ in range(3):
        e = [e[0]] + [sum(e[max(i - window, 0):min(i + window + 1, n)]) / len(e[max(i - window, 0):min(i + window + 1, n)]) for i in range(1, n - 1)] + [e[-1]]
        e[0], e[-1] = h0, h1
    cum = R.cumulative(pts)
    ds = [cum[i + 1] - cum[i] for i in range(n - 1)]
    for _ in range(4000):
        worst = 0
        for i in range(n - 1):
            g = (e[i + 1] - e[i]) / max(ds[i], 1e-6)
            if abs(g) > limit + 1e-4:
                over = (abs(g) - limit) * ds[i] / 2 * (1 if g > 0 else -1)
                if i > 0: e[i] += over
                else: e[i + 1] -= over
                if i + 1 < n - 1: e[i + 1] -= over
                else: e[i] += over
                worst = max(worst, abs(g))
        if worst == 0: break
    return curves(e, ds, limit, ends=ends, land=land, aim=aim)

def curves(e, ds, limit, bend=0.012, ends=(0.03, 0.03), land=(0.0, 0.0), aim=(0.0, 0.0)):
    """Vertical curves: the gradient changes by no more than `bend` from one 20 m piece to the next (a crest or a dip
    rounded over a hundred metres or more, as a road is built, and as the ride eases from one gradient to the next), and
    the road comes into each junction no steeper than `ends`, so two roads meeting there never make a sharp V; still
    within `limit`, and still from one junction's height to the other's. The road's gradients are smoothed (a 1-2-1
    filter, again and again) until they hold; the heights move by the cut and fill that takes, and the ground is pressed
    to the road after. `land` (metres, each end): a landing, that far of the road at the end's gradient or gentler (a
    fork's junction, where two roads part or meet: both come in level, so neither leaves the other with a kink), or
    within `ends` of `aim` (the gradient, along the road, of a kept road it meets there)."""
    n = len(e)
    if n < 4: return e
    m = n - 1
    g = [(e[k + 1] - e[k]) / ds[k] for k in range(m)]
    # The pieces of each landing (the end piece at least; at most a third of the road).
    def pieces(metres, order):
        out, at = [], 0.0
        for k in order:
            if out and (at >= metres or len(out) >= max(m // 3, 1)): break
            out.append(k); at += ds[k]
        return out
    head, tail = pieces(land[0], range(m)), pieces(land[1], range(m - 1, -1, -1))
    clamp = {k: (aim[0] - ends[0], aim[0] + ends[0]) for k in head}
    for k in tail:
        lo, hi = aim[1] - ends[1], aim[1] + ends[1]
        if k in clamp: lo, hi = max(lo, clamp[k][0]), min(hi, clamp[k][1])
        clamp[k] = (lo, max(hi, lo))
    free = [k for k in range(m) if k not in clamp] or list(range(1, m - 1))
    rise, inner = e[-1] - e[0], sum(ds[k] for k in free) or 1.0
    def settle():
        err = rise - sum(g[k] * ds[k] for k in range(m))
        for k in free: g[k] += err / inner
    for _ in range(400):
        for k, (lo, hi) in clamp.items(): g[k] = max(lo, min(hi, g[k]))
        for k in range(m): g[k] = max(-limit, min(limit, g[k]))
        settle()
        if max(abs(g[k + 1] - g[k]) for k in range(m - 1)) <= bend + 1e-6 and all(lo - 1e-6 <= g[k] <= hi + 1e-6 for k, (lo, hi) in clamp.items()):
            break
        g = [(g[max(k - 1, 0)] + 2 * g[k] + g[min(k + 1, m - 1)]) / 4 for k in range(m)]
    out = [e[0]]
    for k in range(m): out.append(out[-1] + g[k] * ds[k])
    out[-1] = e[-1]
    return out

def fork_aims(J, roads):
    """Where a fork's two roads meet at a junction (the main road's and the other's, both coming in or both going out)
    and only one of them is laid now, the gradient the laid one takes away from the junction: the other's, so the two
    come in (or go out) together. {((name, from, to), junction): gradient away from it}."""
    net = J["world"]["network"]; laying = {id(r) for r in roads}
    def find(a, b):
        for r in net["roads"]:
            if (r["from"], r["to"]) in ((a, b), (b, a)): return r
    def away(r, n, metres=60.0):
        pts = r["points"] if r["from"] == n else list(reversed(r["points"]))
        s, i = 0.0, 0
        while i < len(pts) - 1 and s < metres: s += R.dist(pts[i][:2], pts[i + 1][:2]); i += 1
        return (pts[i][2] - pts[0][2]) / max(s, 1e-6) if len(pts[0]) > 2 else None
    out = {}
    for route in J["routes"]:
        seq = route["nodes"]
        for f in route.get("forks", []):
            fn = f["nodes"]
            if fn[0] not in seq or fn[-1] not in seq: continue
            k0, k1 = seq.index(fn[0]), seq.index(fn[-1])
            for n, other, main in ((fn[0], fn[1], seq[k0 + 1]), (fn[-1], fn[-2], seq[k1 - 1] if k1 > 0 else seq[-2])):
                rb, rm = find(n, other), find(n, main)
                if rb is None or rm is None or rb is rm: continue
                for mine, theirs in ((rm, rb), (rb, rm)):
                    if id(mine) in laying and id(theirs) not in laying:
                        g = away(theirs, n)
                        if g is not None: out[((mine["name"], mine["from"], mine["to"]), n)] = g
    return out

def lay(work, J, roads, kept, shores, ground, tag="route"):
    """Lays `roads` (map.json's) afresh over the ground, keeping off `kept` (and each other, in order): each found road
    smoothed, a point every 20 m, with its profile between its junctions' heights."""
    w = J["world"]; nodes = {n["id"]: n for n in w["network"]["nodes"]}
    forks = {f["nodes"][k] for route in J["routes"] for f in route.get("forks", []) for k in (0, -1)}
    aims = fork_aims(J, roads)
    book = json.load(open(os.path.join(ROOT, "Maps", "velora", "landmarks.json")))
    avoid = [{"at": s["at"], "r": 55} for s in book.get("sites", []) if s["kind"] != "marsbase"]
    jobs = []
    for r in roads:
        old = [p[:2] for p in r["points"]]
        a, b = nodes[r["from"]]["at"], nodes[r["to"]]["at"]
        way = [a]
        cum = R.cumulative(old)
        for v in w["villages"]:
            k = min(range(len(old)), key=lambda i: R.dist(old[i], v["centre"]))
            if R.dist(old[k], v["centre"]) < min(140, v["radius"] * 0.6) and 200 < cum[k] < cum[-1] - 200:
                way.append((k, old[k]))
        for q in D.ROAD_VIA.get((r["name"], r["from"], r["to"]), []):
            way.append((min(range(len(old)), key=lambda i: R.dist(old[i], q)), tuple(q)))
        way = [a] + [p for _, p in sorted(way[1:])] + [b]
        jobs.append(dict(name="%s|%s|%s" % (r["name"], r["from"], r["to"]), way=[list(p) for p in way],
                         **{k: v for k, v in D.KINDS[kind_of(r["name"], r["from"], r["to"])].items()}))
    job = base_job(work)
    out = os.path.join(work, "%s.json" % tag)
    job.update({"ground": os.path.join(work, "ground.f32"), "step": 2, "seaEdge": 0.9,
                "lakes": [l["points"] for l in shores["lakes"]], "avoid": avoid,
                "kept": [[p[:2] for p in r["points"]] for r in kept], "roads": jobs, "out": out})
    land_tool(work, "route", job)
    found = {r["name"]: r for r in json.load(open(out))["roads"]}
    failed = [n for n, r in found.items() if r.get("failed")]
    if failed: print("!! no road found for: %s" % ", ".join(failed))
    for r in roads:
        f = found.get("%s|%s|%s" % (r["name"], r["from"], r["to"]))
        if not f or f.get("failed"): continue
        p = R.resample([tuple(q) for q in chaikin([tuple(q) for q in f["points"]])], 20.0)
        lim = D.KINDS[kind_of(r["name"], r["from"], r["to"])]["limit"] * 0.92
        # (Into a fork's junctions nearly level, so the fork's two roads leave and meet the main road at its gradient;
        # beside a road not laid here, at that road's gradient.)
        ends = tuple(0.003 if r[k] in forks else 0.03 for k in ("from", "to"))
        land = tuple(60.0 if r[k] in forks else 0.0 for k in ("from", "to"))
        key = (r["name"], r["from"], r["to"])
        along = (aims.get((key, r["from"]), 0.0), -aims.get((key, r["to"]), 0.0))
        e = profile(p, ground, nodes[r["from"]]["height"], nodes[r["to"]]["height"], lim, ends=ends, land=land, aim=along)
        if (r["name"], r["from"], r["to"]) in D.STEADY_ROADS:     # a steady gradient between its junctions, cut and filled
            cum = R.cumulative(p)
            e = [nodes[r["from"]]["height"] + (nodes[r["to"]]["height"] - nodes[r["from"]]["height"]) * c / cum[-1] for c in cum]
        r["points"] = [[round(q[0], 1), round(q[1], 1), round(z, 2)] for q, z in zip(p, e)]

def relay(work, apply=False):
    J = source_map()
    w = J["world"]
    net = w["network"]
    shores = json.load(open(os.path.join(work, "shores.json")))
    ground = Ground(os.path.join(work, "ground.f32"))
    nodes = {n["id"]: n for n in net["nodes"]}
    net["roads"] = [r for r in net["roads"] if r["name"] not in D.DROP_ROADS]
    def is_kept(r): return r["name"] in D.KEEP_ROADS or leg_kept(r) or r["kind"] in ("bridge", "tunnel")
    kept = [r for r in net["roads"] if is_kept(r)]
    laid = [r for r in net["roads"] if not is_kept(r)]
    fixed = {r[k] for r in kept for k in ("from", "to")}
    # Junctions: those of kept roads stay; the others keep their places unless the water took them, then move to the
    # nearest dry ground; their heights are the ground's.
    moved = []
    for nid in {r[k] for r in laid for k in ("from", "to")} - fixed:
        n = nodes[nid]
        if nid in D.NODE_AT:
            n["at"] = list(D.NODE_AT[nid]); moved.append(nid)
        x, y = n["at"]
        if ground.at(x, y) < 1.2:
            best = None
            for rr in range(16, 400, 16):
                for a in range(0, 360, 10):
                    q = (x + rr * math.cos(math.radians(a)), y + rr * math.sin(math.radians(a)))
                    if ground.at(*q) > 2.5 and min(ground.at(q[0] + dx, q[1] + dy) for dx in (-30, 30) for dy in (-30, 30)) > 1.2:
                        best = q; break
                if best: break
            if best: n["at"] = [round(best[0], 1), round(best[1], 1)]; moved.append(nid)
        n["height"] = round(ground.soft(*n["at"]), 2)
    print("junctions moved off the water: %s" % (", ".join(sorted(moved)) or "none"))
    # The island's roads, main roads first; then the new islands' crossings from the shore roads as they now run, and
    # their own roads.
    laid.sort(key=lambda r: (rank(r), net["roads"].index(r)))
    lay(work, J, laid, kept, shores, ground)
    # Junctions on a ledge: where a course turns back on itself at a junction (its two roads leaving it the same way, as
    # a road laid on its own will where the junction stands at the tip of a spur or a bay's edge), the junction moves out
    # to where the two roads part, and its roads are laid again (twice, for those that move on).
    for _ in range(2):
        moved = unhook(J, is_kept, ground)
        if not moved: break
        again = [r for r in net["roads"] if not is_kept(r) and (r["from"] in moved or r["to"] in moved)]
        lay(work, J, again, [r for r in net["roads"] if r not in again], shores, ground, tag="route-unhook")
    before = list(net["roads"])
    J["_stage3"] = stage3(J, shores, ground)
    fresh = [r for r in net["roads"] if not is_kept(r) and len(r["points"]) == 2]
    lay(work, J, fresh, [r for r in net["roads"] if r not in fresh], shores, ground, tag="route3")
    ease_forks(J, is_kept)
    laid = [r for r in net["roads"] if not is_kept(r)]
    kept = [r for r in net["roads"] if is_kept(r)]
    return J, laid, kept

def unhook(J, is_kept, ground, sharp=110.0, apart=30.0):
    """The junctions where a course turns back on itself (by more than `sharp` degrees) between two laid roads, moved to
    where those two roads part (`apart` metres between them), clear of the water; their ids."""
    net = J["world"]["network"]; nodes = {n["id"]: n for n in net["nodes"]}
    def find(a, b):
        for r in net["roads"]:
            if (r["from"], r["to"]) == (a, b): return r, [q[:2] for q in r["points"]]
            if (r["from"], r["to"]) == (b, a): return r, [q[:2] for q in reversed(r["points"])]
        return None, None
    def along(pts, d):
        s = 0.0
        for i in range(1, len(pts)):
            L = R.dist(pts[i], pts[i - 1])
            if s + L >= d: f = (d - s) / max(L, 1e-9); return (pts[i - 1][0] + (pts[i][0] - pts[i - 1][0]) * f, pts[i - 1][1] + (pts[i][1] - pts[i - 1][1]) * f)
            s += L
        return tuple(pts[-1])
    def head(pts, d=40):
        q = along(pts, d); v = (q[0] - pts[0][0], q[1] - pts[0][1]); L = math.hypot(*v) or 1.0; return (v[0] / L, v[1] / L)
    moved = {}
    # Kept roads' ends stay, and so do the courses' start lines: a start's sharp turns are its design (the Trefoil's hub,
    # where each leaf comes home beside the next one's way out).
    fixed = {r[k] for r in net["roads"] if is_kept(r) for k in ("from", "to")} | {route["nodes"][0] for route in J["routes"]}
    for route in J["routes"]:
        seq = route["nodes"]
        for k in range(len(seq)):
            a, n, b = seq[k - 1] if k > 0 else seq[-2], seq[k], seq[k + 1] if k + 1 < len(seq) else seq[1]
            if n in moved or n in fixed or a == n or b == n: continue
            ra, pa = find(n, a); rb, pb = find(n, b)
            if ra is None or rb is None or is_kept(ra) or is_kept(rb) or ra is rb: continue
            ha, hb = head(pa), head(pb)
            turn = 180 - math.degrees(math.acos(max(-1.0, min(1.0, ha[0] * hb[0] + ha[1] * hb[1]))))
            if turn <= sharp: continue
            d = 10.0
            while d < 300 and R.dist(along(pa, d), along(pb, d)) < apart: d += 10
            if d >= 300 or d <= 10: continue
            qa, qb = along(pa, d - 10), along(pb, d - 10)
            at = [round((qa[0] + qb[0]) / 2, 1), round((qa[1] + qb[1]) / 2, 1)]
            if ground.at(*at) < 2.5: continue
            nodes[n]["at"] = at; nodes[n]["height"] = round(ground.soft(*at), 2); moved[n] = (turn, d - 10)
    if moved: print("junctions moved to where their roads part: " + ", ".join("%s (a %.0f° turn, %.0f m)" % (k, t, d) for k, (t, d) in sorted(moved.items())))
    return set(moved)

def ease_forks(J, is_kept, most=40.0, reach=160.0):
    """A fork's other road leaves the main road, and comes back onto it, as a slip road: within `most` degrees of the
    main road's way through the junction (between the way it comes in and the way it goes on), curving onto its own
    line over its first (or last) `reach` metres, its heights unchanged. (Laid each on its own, a fork's road can
    leave at a right angle, or back the way the main road came.)"""
    net = J["world"]["network"]
    def find(a, b):
        for r in net["roads"]:
            if (r["from"], r["to"]) == (a, b): return r, False
            if (r["from"], r["to"]) == (b, a): return r, True
        return None, False
    def way(a, b, end):
        """The way along the road from a to b, over its first (end False) or last (end True) 30 m."""
        r, back = find(a, b)
        pts = [q[:2] for q in (reversed(r["points"]) if back else r["points"])]
        if end: pts = list(reversed(pts))
        s, i = 0.0, 1
        while i < len(pts) - 1 and s + R.dist(pts[i], pts[i - 1]) < 30: s += R.dist(pts[i], pts[i - 1]); i += 1
        v = (pts[i][0] - pts[0][0], pts[i][1] - pts[0][1]); d = math.hypot(*v) or 1.0
        return (-v[0] / d, -v[1] / d) if end else (v[0] / d, v[1] / d)
    def unit(v): d = math.hypot(*v) or 1.0; return (v[0] / d, v[1] / d)
    def angle(u, v): return math.degrees(math.acos(max(-1.0, min(1.0, u[0] * v[0] + u[1] * v[1]))))
    def turn(u, v, by):
        """u turned towards v by `by` degrees."""
        a = math.radians(by) * (1 if u[0] * v[1] - u[1] * v[0] > 0 else -1)
        return (u[0] * math.cos(a) - u[1] * math.sin(a), u[0] * math.sin(a) + u[1] * math.cos(a))
    def ease(a, b, through, at_end):
        """The road from a to b eased at a (at_end False) or at b (True) to within `most` of `through`."""
        r, back = find(a, b)
        if r is None or is_kept(r): return None
        pts = [list(q) for q in (reversed(r["points"]) if back else r["points"])]
        if at_end: pts = list(reversed(pts))
        here = unit((pts[2][0] - pts[0][0], pts[2][1] - pts[0][1])) if len(pts) > 2 else None
        if here is None: return None
        ref = through if not at_end else (-through[0], -through[1])
        off = angle(ref, here)
        if off <= most: return None
        cum = R.cumulative([q[:2] for q in pts])
        if cum[-1] < reach * 1.6: return None
        k = next(i for i in range(len(pts)) if cum[i] >= reach)
        t = turn(ref, here, most)
        dk = unit((pts[k + 1][0] - pts[k][0], pts[k + 1][1] - pts[k][1]))
        # Straight along the slip road's way for its first 40 m, then curving onto the road's own line.
        p0, p3 = pts[0][:2], pts[k][:2]
        q0 = (p0[0] + t[0] * 40, p0[1] + t[1] * 40)
        p1 = (q0[0] + t[0] * reach * 0.35, q0[1] + t[1] * reach * 0.35)
        p2 = (p3[0] - dk[0] * reach * 0.3, p3[1] - dk[1] * reach * 0.3)
        def bez(u):
            return [(1 - u) ** 3 * q0[c] + 3 * (1 - u) ** 2 * u * p1[c] + 3 * (1 - u) * u * u * p2[c] + u ** 3 * p3[c] for c in (0, 1)]
        curve = [list(p0), [(p0[0] + q0[0]) / 2, (p0[1] + q0[1]) / 2]] + [bez(i / 40) for i in range(41)]
        curve = R.resample([tuple(q) for q in curve], 20.0)
        ccum = R.cumulative(curve)
        zs = [q[2] for q in pts[:k + 1]]
        def z_at(f):
            s = f * cum[k]; i = max(min(next((i for i in range(1, k + 1) if cum[i] >= s), k), k), 1)
            u = (s - cum[i - 1]) / max(cum[i] - cum[i - 1], 1e-9); return zs[i - 1] + (zs[i] - zs[i - 1]) * u
        new = [[round(q[0], 1), round(q[1], 1), round(z_at(c / ccum[-1]), 2)] for q, c in zip(curve, ccum)]
        new[0][2], new[-1][2] = pts[0][2], pts[k][2]
        pts = new[:-1] + pts[k:]
        if at_end: pts = list(reversed(pts))
        r["points"] = list(reversed(pts)) if back else pts
        return off
    done = set()
    for route in J["routes"]:
        nodes = route["nodes"]
        for f in route.get("forks", []):
            if f["name"] in D.DROP_ROADS: continue
            fn = f["nodes"]
            for at_end, split, other in ((False, fn[0], fn[1]), (True, fn[-1], fn[-2])):
                i = nodes.index(split)
                before = nodes[i - 1] if i > 0 else nodes[-2]
                after = nodes[i + 1] if i + 1 < len(nodes) else nodes[1]
                through = unit(tuple(x + y for x, y in zip(way(before, split, True), way(split, after, False))))
                key = (other, split)
                if key in done: continue
                off = ease(other, split, through, True) if at_end else ease(split, other, through, False)
                if off: done.add(key); print("fork %s: %s eased at %s (it met the main road at %.0f°)" % (f["name"], find(split, other)[0]["name"], split, off))


# ---------------------------------------------------------------------------------------------------------------
# The new islands' roads, villages and courses (design.STAGE3)

def centroid(r): return (sum(p[0] for p in r) / len(r), sum(p[1] for p in r) / len(r))

def inland(p, ring, by=45):
    c = centroid(ring); d = math.hypot(c[0] - p[0], c[1] - p[1]) or 1
    return [round(p[0] + (c[0] - p[0]) / d * by, 1), round(p[1] + (c[1] - p[1]) / d * by, 1)]

def expand(net, seq, island):
    """A course's junctions with each "~" filled in: the shortest way by road between its neighbours, keeping off the
    new island's own junctions."""
    import heapq
    adj = {}
    for r in net["roads"]:
        L = sum(math.hypot(q[0] - p[0], q[1] - p[1]) for p, q in zip(r["points"], r["points"][1:])) or 1
        adj.setdefault(r["from"], []).append((r["to"], L)); adj.setdefault(r["to"], []).append((r["from"], L))
    out = []
    for i, x in enumerate(seq):
        if x != "~": out.append(x); continue
        a, b = seq[i - 1], seq[i + 1]
        dist, prev, pq = {a: 0}, {}, [(0, a)]
        while pq:
            d, u = heapq.heappop(pq)
            if u == b: break
            for v, L in adj.get(u, []):
                if v in island and v != b: continue
                if d + L < dist.get(v, 1e18): dist[v] = d + L; prev[v] = u; heapq.heappush(pq, (d + L, v))
        path = [b]
        while path[-1] != a: path.append(prev[path[-1]])
        out += path[::-1][1:-1]
    return out

def stage3(J, shores, ground):
    """design.STAGE3 into the network: each new island's crossings (straight, their decks a little above the water),
    its junctions, its roads (laid afresh with the rest), its village and its region; returns the courses' specs."""
    w = J["world"]; net = w["network"]
    rings = [[tuple(p) for p in r] for r in shores["coasts"]]
    def ring_of(p): return next((r for r in rings if inside(p, r)), None)
    ids = {n["id"] for n in net["nodes"]}
    specs = []
    for st in D.STAGE3:
        isl = next(i for i in D.ISLANDS if i["name"] == st["island"])
        home = ring_of(st["home_at"]); new = ring_of(isl["at"])
        if not home or not new: raise SystemExit("stage 3: no shore for %s or %s" % (st["home"], st["island"]))
        made = {}
        splits = {}
        for link in st["links"]:
            lo, hi = link["band"]
            cand = [a for a in home if lo <= a[1] <= hi]
            d, a, b = min((math.hypot(a[0] - b[0], a[1] - b[1]), a, b) for a in cand for b in new[::2])
            made[link["b"]] = inland(b, new)
            splits[link["a"]] = a
        for pl in st["places"]:
            q = min(new, key=lambda p: math.hypot(p[0] - pl["toward"][0], p[1] - pl["toward"][1]))
            made[pl["id"]] = inland(q, new, 60)
        for nid, at in made.items():
            if nid in ids: continue
            net["nodes"].append({"id": nid, "at": at, "height": round(max(ground.soft(*at), 2.5), 2)}); ids.add(nid)
        # The home side: on the road that runs nearest each landing (an island's shore road), which it splits, one
        # after the other (two landings can split one road).
        for nid, a in splits.items():
            if nid in ids: continue
            best = None
            for r in net["roads"]:
                if r["name"] in D.KEEP_ROADS or leg_kept(r) or r["kind"] in ("bridge", "tunnel"): continue
                for k in range(2, len(r["points"]) - 2):
                    q = r["points"][k]
                    dd = math.hypot(q[0] - a[0], q[1] - a[1])
                    if best is None or dd < best[0]: best = (dd, r, k)
            dd, r, k = best
            at = [round(r["points"][k][0], 1), round(r["points"][k][1], 1)]
            net["nodes"].append({"id": nid, "at": at, "height": round(r["points"][k][2], 2)}); ids.add(nid)
            i = net["roads"].index(r)
            one = dict(r, to=nid, points=r["points"][:k + 1]); two = dict(r, **{"from": nid}, points=r["points"][k:])
            net["roads"][i:i + 1] = [one, two]
            for route in J["routes"]:
                for seq in [route["nodes"]] + [f["nodes"] for f in route.get("forks", [])]:
                    for j in range(len(seq) - 1, 0, -1):
                        if {seq[j - 1], seq[j]} == {r["from"], r["to"]}: seq.insert(j, nid)
        nodes = {n["id"]: n for n in net["nodes"]}
        names = {r["name"] for r in net["roads"]}
        for link in st["links"]:
            if link["name"] in names: continue
            a, b = nodes[link["a"]], nodes[link["b"]]
            L = math.hypot(b["at"][0] - a["at"][0], b["at"][1] - a["at"][1]); n = max(int(L / 20), 2)
            deck = 2.6 if link.get("surface") == "boardwalk" else 6.5
            pts = []
            for k in range(n + 1):
                t = k / n
                ends = a["height"] * (1 - t) + b["height"] * t
                # The deck rises from each shore over 90 m to stand `deck` metres above the water (a gentle ramp).
                rise = R.smooth(min(t, 1 - t) * L / 90)
                pts.append([round(a["at"][0] + (b["at"][0] - a["at"][0]) * t, 1), round(a["at"][1] + (b["at"][1] - a["at"][1]) * t, 1),
                            round(ends + max(deck - ends, 0) * rise, 2)])
            road = {"from": link["a"], "to": link["b"], "kind": "bridge", "name": link["name"], "points": pts}
            if link.get("surface"): road["surface"] = link["surface"]
            net["roads"].append(road)
        for a, b, name in st["roads"]:
            if any(r["name"] == name and {r["from"], r["to"]} == {a, b} for r in net["roads"]): continue
            net["roads"].append({"from": a, "to": b, "kind": "tarmac", "name": name, "points": [nodes[a]["at"] + [nodes[a]["height"]], nodes[b]["at"] + [nodes[b]["height"]]]})
        v = st["village"]
        if not any(x["name"] == v["name"] for x in w["villages"]):
            at = inland(nodes[v["at"]]["at"], new, 120)
            w["villages"].append({"name": v["name"], "kind": v["kind"], "centre": at, "radius": v["radius"], "square": v["square"]})
        g = st["region"]
        if not any(x["name"] == g["name"] for x in w["regions"]):
            c = centroid(new)
            reg = {"name": g["name"], "biome": g["biome"], "centre": [round(c[0]), round(c[1])], "radius": g["radius"]}
            if g.get("flavour"): reg["flavour"] = g["flavour"]
            w["regions"].append(reg)
        specs.append(dict(st["route"], nodes=expand(net, st["route"]["nodes"], {x for l in st["links"] for x in (l["a"], l["b"])} | {p["id"] for p in st["places"]}),
                          within=0.4, piece=40, climbMin=800, climbRise=30, uniqueClimbs=True))
        print("stage 3: %s, its crossings %s" % (st["island"], ", ".join("%s %.0f m" % (l["name"], math.hypot(nodes[l["a"]]["at"][0] - nodes[l["b"]]["at"][0], nodes[l["a"]]["at"][1] - nodes[l["b"]]["at"][1])) for l in st["links"])))
    return specs

# ---------------------------------------------------------------------------------------------------------------
# The courses, from the new roads

KEEP_ROUTES = {"neon", "harbour", "jezero"}     # every road theirs is kept: their laps stay exactly as they are

def street_at(route, u):
    st = route["streets"]
    name = st[0]["name"]
    for s in st:
        if s["start"] <= u + 1e-9: name = s["name"]
    return name

def spec_of(route):
    """A route of map.json as roads.py builds one: its junctions, its sprint (the road it's on, its title, which run of
    that road), its climbs' names by the road each climbs, its forks and its winds, all read off it as it is."""
    total = sum(l["length"] for l in route["legs"])
    s, sprint, climbs = 0.0, None, {}
    for l in route["legs"]:
        u = s / total
        road = street_at(route, u + 0.0005)
        if l.get("kind") == "sprint":
            runs = [i for i, st in enumerate(route["streets"]) if st["name"] == road]
            here = max(i for i, st in enumerate(route["streets"]) if st["start"] <= u + 1e-6)
            which = sum(1 for i in runs if i < here)
            sprint = (road, l["name"], which)
        elif l.get("name"):
            climbs.setdefault(road, l["name"])
        s += l["length"]
    spec = dict(id=route["id"], index=route["index"], name=route["name"], blurb=D.BLURBS.get(route["id"], route["blurb"]),
                suits=["." + x for x in route.get("suits", [])], nodes=route["nodes"], climbs=climbs, within=0.4, piece=40,
                climbMin=800, climbRise=D.CLIMB_RISE.get(route["id"], 30), uniqueClimbs=True, climbSkip=D.CLIMB_SKIP.get(route["id"], []))
    if sprint: spec["sprint"] = sprint
    if route["id"] in D.SPRINT_NEAR: spec["sprintNear"] = D.SPRINT_NEAR[route["id"]]
    if route.get("wind"):
        spec["wind"] = [(street_at(route, (wd["start"] + wd["end"]) / 2), wd["speed"], wd["from"]) for wd in route["wind"]]
    if route.get("forks"):
        spec["splits"] = [dict(nodes=f["nodes"], name=f["name"], climbs={}) for f in route["forks"] if f["name"] not in D.DROP_ROADS]
        if not spec["splits"]: del spec["splits"]
    return spec

def courses(J):
    """Every route but the kept ones, built afresh from the network as it now is."""
    data = R.island(J)
    out = []
    new = {spec["id"] for spec in J.get("_stage3", [])}
    for route in J["routes"]:
        if route["id"] in KEEP_ROUTES or route["id"] in new: continue
        spec = spec_of(route)
        o, info = R.route_json(data, spec)
        out.append((o, info))
        print("%-9s %5.1f km (was %5.1f), +%4.0f m, steepest %4.1f%%, %4d legs, sprint %s, climbs %s" % (
            info["id"], info["drawn"] / 1000, sum(l["length"] for l in route["legs"]) / 1000, info["ascent"], info["steepest"],
            info["nlegs"], info["sprint"][1] if info["sprint"] else "-", ", ".join(info["kom"]) or "-"))
    for spec in J.get("_stage3", []):
        if any(r["id"] == spec["id"] for r in J["routes"]) and spec["id"] not in [o["id"] for o, _ in out]: pass
        o, info = R.route_json(data, spec)
        out.append((o, info))
        print("%-9s %5.1f km (new),    +%4.0f m, steepest %4.1f%%, %4d legs, sprint %s, climbs %s" % (
            info["id"], info["drawn"] / 1000, info["ascent"], info["steepest"], info["nlegs"],
            info["sprint"][1] if info["sprint"] else "-", ", ".join(info["kom"]) or "-"))
    return out

# ---------------------------------------------------------------------------------------------------------------
# The new ground into the pack

def inside(p, ring):
    x, y = p; c = False
    for (ax, ay), (bx, by) in zip(ring, ring[1:] + ring[:1]):
        if (ay > y) != (by > y) and x < ax + (y - ay) / (by - ay) * (bx - ax): c = not c
    return c

def terrain(J, work, final, lo, hi):
    """map.json's world.terrain for the new ground: the grid's range, the shores traced from it (the kept places'
    rings as they were), the lakes, the islets (the old ones still at sea and the new small islands) and the rocks
    still at sea; no roughness (the grid carries it)."""
    t = J["world"]["terrain"]
    shores = json.load(open(os.path.join(work, "shores.json")))
    keep_rings = [t["coasts"][i] for i in range(len(t["coasts"])) if i not in D.SHAPED_COASTS]
    def kept_place(ring):
        cx = sum(p[0] for p in ring) / len(ring); cy = sum(p[1] for p in ring) / len(ring)
        return any(inside((cx, cy), [tuple(p) for p in k]) for k in D.KEEP[:2])
    rings = [r for r in shores["coasts"] if not kept_place(r)]
    # In the island's own order: each old ring's place taken by the new ring round its middle (the kept rings stay as
    # they were), then the new islands', biggest first.
    old = t["coasts"]
    def middle(ring): return (sum(p[0] for p in ring) / len(ring), sum(p[1] for p in ring) / len(ring))
    ordered, left = [], list(rings)
    for i, ring in enumerate(old):
        if i not in D.SHAPED_COASTS: ordered.append(ring); continue
        c = middle(ring)
        k = next((k for k, r in enumerate(left) if inside(c, [tuple(q) for q in r])), None)
        if k is not None: ordered.append(left.pop(k))
    t["coasts"] = ordered + left
    t["base"] = {"origin": list(D.ORIGIN), "cell": D.CELL, "low": lo, "high": hi}
    t.pop("roughness", None)
    old_lake = t["lakes"][0]
    design = {l["name"]: l for l in D.LAKES}
    def lake_json(l):
        out = {k: v for k, v in old_lake.items() if k not in ("points", "level", "name")}
        if l["name"] != old_lake["name"]: out.update(bank=14, depth=design[l["name"]]["depth"], shore="#8f8a80")
        else: out["bank"] = 22      # (its shore road keeps 30 m or so off the water: the bank falls into it inside that)
        return {**out, "name": l["name"], "level": l["level"], "points": l["points"]}
    t["lakes"] = [lake_json(l) for l in shores["lakes"]]
    def on_land(p): return any(inside(p, [tuple(q) for q in r]) for r in t["coasts"])
    t["islets"] = [i for i in t["islets"] if final.at(*i["at"]) > 0.5 and not on_land(i["at"])]
    for isl in D.ISLANDS:
        if on_land(isl["at"]): continue
        n = max(int(math.ceil(isl["length"] / (isl["width"] * 1.3))), 1)
        a = math.radians(isl.get("angle", 0))
        for k in range(n):
            u = (k + 0.5) / n - 0.5
            p = (isl["at"][0] + math.cos(a) * u * isl["length"] * 0.8, isl["at"][1] + math.sin(a) * u * isl["length"] * 0.8)
            if final.at(*p) > 1:
                t["islets"].append({"at": [round(p[0], 1), round(p[1], 1)], "radius": round(isl["width"] * 0.55, 1),
                                    "height": round(max(final.at(*p), 4), 1), "wooded": isl.get("wooded", True)})
    t["rocks"] = [r for r in t["rocks"] if final.at(*r["at"]) < 0.5 and not on_land(r["at"])]
    # Islets and rocks stand in open water, clear of the roads and the coast (ReliefTests): an islet 320 m from every
    # road and its radius and 110 m off the coast, breaking the surface by 6 m; a rock 210 m from the roads, 70 m off.
    near = {}
    for r in J["world"]["network"]["roads"] + J["routes"]:
        for q in r["points"]: near.setdefault((int(q[0] // 400), int(q[1] // 400)), []).append(q[:2])
    def road_dist(p):
        cx, cy = int(p[0] // 400), int(p[1] // 400)
        return min((R.dist(p, q) for dx in (-1, 0, 1) for dy in (-1, 0, 1) for q in near.get((cx + dx, cy + dy), [])), default=1e9)
    def seg(p, a, b):
        dx, dy = b[0] - a[0], b[1] - a[1]; L = dx * dx + dy * dy or 1e-9
        u = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L)); return math.hypot(p[0] - a[0] - u * dx, p[1] - a[1] - u * dy)
    def shore_dist(p): return min(seg(p, c[i], c[i - 1]) for c in t["coasts"] for i in range(len(c)))
    before = (len(t["islets"]), len(t["rocks"]))
    t["islets"] = [i for i in t["islets"] if road_dist(i["at"]) >= 320 and shore_dist(i["at"]) >= i["radius"] + 110 and final.at(*i["at"]) > 6]
    t["rocks"] = [r for r in t["rocks"] if road_dist(r["at"]) >= 210 and shore_dist(r["at"]) >= 70]
    print("islets and rocks too near a road or the coast, or awash: %d and %d left out" % (before[0] - len(t["islets"]), before[1] - len(t["rocks"])))
    print("terrain: %d coasts, %d lakes, %d islets, %d rocks, %.0f to %.0f m" % (len(t["coasts"]), len(t["lakes"]), len(t["islets"]), len(t["rocks"]), lo, hi))

def structures(J):
    """Cima Corona's numbered bends from its new road (structures.json), foot to summit; the Col du Géant's are its own."""
    path = os.path.join(ROOT, "Maps", "velora", "structures.json")
    st = json.load(open(path))
    road = next(r for r in J["world"]["network"]["roads"] if r["name"] == "Cima Corona")
    pts = road["points"] if road["points"][0][2] < road["points"][-1][2] else list(reversed(road["points"]))
    bends = [[round(p[0], 1), round(p[1], 1)] for p in hairpins(pts)]
    for c in st["bends"]["climbs"]:
        if c["name"] == "Cima Corona": c["bends"] = bends
    J["_structures"] = st
    words = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split()
    D.BLURBS = {k: v.replace("{bends}", words[len(bends)] if len(bends) < len(words) else str(len(bends))) for k, v in D.BLURBS.items()}
    print("Cima Corona: %d numbered bends" % len(bends))

def drawn_lines(work, J, near=20.0):
    """<work>/lines.json (TerrainBake's bakeLines: the roads as the engine draws them, in runs off the bridges and
    tunnels), as press runs, if it was made from these roads: every point within `near` metres of one of them. A stale
    file (the roads laid again since) is left out, with a word."""
    path = os.path.join(work, "lines.json")
    if not os.path.exists(path): return None
    runs = json.load(open(path))["lines"]
    grid = {}
    for r in J["world"]["network"]["roads"]:
        for q in r["points"]: grid.setdefault((int(q[0] // 40), int(q[1] // 40)), []).append(q)
    def close(x, y):
        i, j = int(x // 40), int(y // 40)
        return any(R.dist((x, y), q[:2]) < near for di in (-1, 0, 1) for dj in (-1, 0, 1) for q in grid.get((i + di, j + dj), ()))
    pts = [q for run in runs for q in run]
    off = sum(1 for q in pts[::7] if not close(q[0], q[1]))
    if off > len(pts[::7]) * 0.002:
        print("lines.json is from other roads (%d of %d points off them): pressing the network's roads" % (off, len(pts[::7])))
        return None
    print("pressing the roads as drawn (lines.json, %d runs)" % len(runs))
    return [{"points": run} for run in runs]

def uncovered(J, drawn, near=8.0):
    """The network's roads (but bridges and tunnels) where no drawn line runs, in runs."""
    grid = {}
    for run in drawn:
        for q in run["points"]: grid.setdefault((int(q[0] // 20), int(q[1] // 20)), []).append(q)
    def covered(x, y):
        i, j = int(x // 20), int(y // 20)
        return any(R.dist((x, y), q[:2]) < near for di in (-1, 0, 1) for dj in (-1, 0, 1) for q in grid.get((i + di, j + dj), ()))
    out = []
    for r in J["world"]["network"]["roads"]:
        if r["kind"] in ("bridge", "tunnel"): continue
        run = []
        for q in r["points"]:
            if not covered(q[0], q[1]): run.append(q)
            else:
                if len(run) >= 2: out.append({"points": run})
                run = []
        if len(run) >= 2: out.append({"points": run})
    if out: print("and the network's own roads where none is drawn: %d runs" % len(out))
    return out

def benches(J, runs, within=0.8, flat=30.0):
    """Press runs, the stretches through a village (within `within` of its reach) level with the road `flat` metres
    either side: its houses' plots."""
    vs = [(v["centre"], v["radius"] * within) for v in J["world"]["villages"]]
    def inside(q): return any(R.dist(q[:2], c) < r for c, r in vs)
    out = []
    for run in runs:
        pts = run["points"]
        if len(pts) < 2: continue
        flags = [inside(q) for q in pts]
        k = 0
        while k < len(pts) - 1:
            j = k
            while j + 1 < len(pts) and flags[j + 1] == flags[k]: j += 1
            piece = pts[k:j + 2]          # one point into the next stretch, so the pieces meet
            if len(piece) >= 2: out.append({"points": piece, **({"flat": flat} if flags[k] else {})})
            k = j + 1
    return out

def build(work, write=False):
    """The whole new island: the ground shaped, the roads laid and pressed in, the courses built, and (with `write`)
    all of it into the pack: heights.png and map.json."""
    shape(work)
    J, laid, kept = relay(work)
    # Pressed in: every road but the bridges and tunnels; and their ends where they come to land, 80 m in, the ground
    # meeting a bridge's deck (an abutment) and coming up to a tunnel's (never cut down into the hill its mouth goes into).
    roads = [{"points": r["points"]} for r in J["world"]["network"]["roads"] if r["kind"] not in ("bridge", "tunnel")]
    drawn = drawn_lines(work, J)
    if drawn:
        # The roads as the engine draws them (TerrainBake's bakeLines): where it draws a road, the grid meets it there, at
        # its drawn height; the network's own roads only where none is drawn.
        roads = drawn + uncovered(J, drawn)
    roads = benches(J, roads)
    shaped = Ground(os.path.join(work, "ground.f32"))
    for r in J["world"]["network"]["roads"]:
        if r["kind"] not in ("bridge", "tunnel"): continue
        cum = R.cumulative([q[:2] for q in r["points"]])
        for end in (lambda c: c <= 80, lambda c: c >= cum[-1] - 80):
            run = []
            for q, c in zip(r["points"], cum):
                g = shaped.at(q[0], q[1])
                if end(c) and g > 0.3 and (r["kind"] == "bridge" or g < q[2]): run.append(q)
                elif run: break
            if len(run) >= 2: roads.append({"points": run})
    job = base_job(work)
    job.update({"ground": os.path.join(work, "ground.f32"), "roads": roads, "out": os.path.join(work, "final.f32")})
    land_tool(work, "press", job)
    # How far each road is from the ground it runs over (the cut or fill it needs), the worst first.
    gr = Ground(os.path.join(work, "ground.f32"))
    worst = sorted(((max(abs(q[2] - gr.soft(q[0], q[1])) for q in r["points"]), r["name"], r["from"], r["to"]) for r in J["world"]["network"]["roads"]
                    if r["kind"] not in ("bridge", "tunnel")), reverse=True)[:6]
    print("deepest cuts and fills: " + "; ".join("%s %s-%s %.0f m" % (n, a, b, d) for d, n, a, b in worst))
    structures(J)
    built = courses(J)
    final = Ground(os.path.join(work, "final.f32"))
    lo = math.floor(min(final.a)) - 1.0; hi = math.ceil(max(final.a)) + 1.0
    terrain(J, work, final, lo, hi)
    for o, info in built: R.put_route(J, o)
    st = J.pop("_structures"); J.pop("_stage3", None)
    now = mapjson.load(MAP)
    for k in OWNED_WORLD: now["world"][k] = J["world"][k]
    now["world"]["network"]["nodes"].sort(key=lambda n: n["id"])     # by id, as the road builder's layout keeps them
    now["routes"] = J["routes"]
    J = now
    if write:
        path = os.path.join(ROOT, "Maps", "velora", "structures.json")
        text = open(path).read()
        bends = next(c["bends"] for c in st["bends"]["climbs"] if c["name"] == "Cima Corona")
        i = text.index('"name": "Cima Corona"'); a0 = text.index('"bends": [', i) + len('"bends": ')
        a1 = text.index("]]", a0) + 2
        text = text[:a0] + "[" + ", ".join("[%s, %s]" % (mapjson_num(p[0]), mapjson_num(p[1])) for p in bends) + "]" + text[a1:]
        json.loads(text)
        open(path, "w").write(text)
        G.f32_to_png(os.path.join(work, "final.f32"), D.W, D.H, os.path.join(ROOT, "Maps", "velora", "heights.png"), lo, hi)
        print("wrote heights.png and %s" % ("map.json" if mapjson.save(MAP, J) else "no change to map.json"))
    else:
        mapjson.save(os.path.join(work, "map.json"), J)
        print("(a dry run: map.json written to %s)" % work)
    return J

if __name__ == "__main__":
    main()
