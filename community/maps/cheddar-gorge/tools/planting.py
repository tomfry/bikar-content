"""Cheddar Gorge, version 4: the woods at a wood's height, the town's gardens, the plateau's hedges and thorns.

  python3 planting.py     (plain Python 3; reads ../map.json, ../heights.png, ../models/osm-*.obj and
                          ../props.json, and rewrites props.json)

`bikar map from-gpx` had filled OpenStreetMap's woods with Bikar's roadside tree at its own size, 6 m, spaced for full
crowns: every wood was an orchard of round bushes on a lawn, and the town, which has no mapped trees, was bare. Here:

- in the woods the trees are Bikar's forest ones, oak and beech for the Mendips' ash woods at 13 to 20 m, pines in the
  plantations at 15 to 21 m, birches at 11 to 15 m, further apart to suit their crowns (the ride grows the understorey
  between them: AGENTS.md, props.json, "Woods"); lone trees and those along the lanes are oaks of 9 to 14 m;
- the gorge's cliffs are bare: where the ground, as drawn, is steeper than 52 degrees nothing stands but scrub on the odd
  ledge;
- a crown reaches the road's edge at the most, and none stands within its reach of a building: a small tree there instead;
- in Cheddar and Shipham a garden tree to every other house, and a hedge along some fronts;
- on the plateau, hawthorns along the lanes and lengths of hedge, open at every side road;
- a fingerpost at the plateau's three junctions.

It works from the props.json that from-gpx wrote (as version 3 had it) and leaves the models it places alone. Run on its
own work it does nothing.
"""
import json, math, os, random, struct, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
MAP = os.path.dirname(HERE)
OAK, BEECH, PINE, BIRCH, SMALL, BUSH = ("base:forest-oak", "base:forest-beech", "base:forest-pine", "base:birch",
                                        "base:broadleaf-tree", "base:bush")
# Each one's height and its crown's reach at its own size, metres.
HEIGHT = {OAK: 20.2, BEECH: 24.2, PINE: 26.2, BIRCH: 7.6, SMALL: 6.2}
REACH = {OAK: 9.5, BEECH: 8.5, PINE: 4.8, BIRCH: 2.1, SMALL: 2.4}
WOOD = {OAK: (13, 18), BEECH: (15, 20), PINE: (15, 21), BIRCH: (11, 15)}
LONE = (9, 14)
APART = {OAK: 12.5, BEECH: 12.5, PINE: 8, BIRCH: 5.5}
CLIFF = 52                  # degrees, as the ride draws the ground (twice as tall as it is)
HALF_ROAD = 5.0             # the ride's road's half width


class Near:
    """Things at points, in 40 m squares: for what's within 40 m of a spot."""

    def __init__(self):
        self.cells = {}

    def add(self, x, y, *what):
        self.cells.setdefault((int(x // 40), int(y // 40)), []).append((x, y, *what))

    def around(self, x, y):
        i, j = int(x // 40), int(y // 40)
        return (q for di in (-1, 0, 1) for dj in (-1, 0, 1) for q in self.cells.get((i + di, j + dj), ()))

    def distance(self, x, y):
        return min((math.hypot(q[0] - x, q[1] - y) for q in self.around(x, y)), default=40.0)


class Ground:
    """The map's ground (heights.png, as map.json's world.terrain.base lays it): how steep it is at a spot."""

    def __init__(self, base):
        data, at, packed = open(os.path.join(MAP, "heights.png"), "rb").read(), 8, b""
        while at < len(data):
            n, what = struct.unpack(">I4s", data[at:at + 8])
            if what == b"IHDR":
                self.w, self.h, bits = struct.unpack(">IIB", data[at + 8:at + 17])
            elif what == b"IDAT":
                packed += data[at + 8:at + 8 + n]
            at += n + 12
        raw, step = zlib.decompress(packed), bits // 8
        stride, self.rows = self.w * step, []
        last = bytearray(stride)
        for j in range(self.h):
            how, row = raw[j * (stride + 1)], bytearray(raw[j * (stride + 1) + 1:(j + 1) * (stride + 1)])
            if how == 1:
                for i in range(step, stride):
                    row[i] = (row[i] + row[i - step]) & 255
            elif how == 2:
                row = bytearray((a + b) & 255 for a, b in zip(row, last))
            elif how == 3:
                for i in range(stride):
                    row[i] = (row[i] + ((row[i - step] if i >= step else 0) + last[i]) // 2) & 255
            elif how == 4:
                for i in range(stride):
                    a, b, c = (row[i - step], last[i], last[i - step]) if i >= step else (0, last[i], 0)
                    pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                    row[i] = (row[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
            self.rows.append(struct.unpack(f">{self.w}{'H' if step == 2 else 'B'}", bytes(row)))
            last = row
        self.origin, self.cell = base["origin"], base["cell"]
        self.unit = (base["high"] - base["low"]) / (2 ** bits - 1)

    def steep(self, x, y):
        """Degrees from level, as the ride draws it."""
        i = min(max(round((x - self.origin[0]) / self.cell), 1), self.w - 2)
        j = min(max(round((y - self.origin[1]) / self.cell), 1), self.h - 2)
        dx, dy = self.rows[j][i + 1] - self.rows[j][i - 1], self.rows[j + 1][i] - self.rows[j - 1][i]
        return math.degrees(math.atan(2 * math.hypot(dx, dy) * self.unit / (2 * self.cell)))


def curve(P, steps=12):
    """The road as the ride draws it through its control points: a closed centripetal Catmull-Rom."""
    out = []
    for k in range(len(P)):
        a, b, c, d = P[k - 1], P[k], P[(k + 1) % len(P)], P[(k + 2) % len(P)]
        t = [0.0]
        for p, q in ((a, b), (b, c), (c, d)):
            t.append(t[-1] + math.sqrt(max(math.dist(p, q), 1e-6)))
        for s in range(steps):
            x = t[1] + (t[2] - t[1]) * s / steps

            def between(p, q, u, v):
                return tuple(p[i] * (v - x) / (v - u) + q[i] * (x - u) / (v - u) for i in (0, 1))
            ab, bc, cd = between(a, b, t[0], t[1]), between(b, c, t[1], t[2]), between(c, d, t[2], t[3])
            out.append(between(between(ab, bc, t[0], t[2]), between(bc, cd, t[1], t[3]), t[1], t[2]))
    return out


def lap(points, step=3.0):
    """The lap a point every `step` metres or so: (x, y, dx, dy, metres from the start)."""
    out, s, points = [], 0.0, curve(points)
    for (ax, ay), (bx, by) in zip(points, points[1:] + points[:1]):
        l = math.hypot(bx - ax, by - ay)
        n = max(1, round(l / step))
        out += [(ax + (bx - ax) * k / n, ay + (by - ay) * k / n, (bx - ax) / l, (by - ay) / l, s + l * k / n) for k in range(n)]
        s += l
    return out, s


def parts(path):
    """An OBJ's parts, each (its pivot, its corners in its own frame)."""
    out = []
    for line in open(path):
        q = line.split()
        if line.startswith("o "):
            out.append([(0.0, 0.0, 0.0), []])
        elif line.startswith("# pivot"):
            out[-1][0] = tuple(map(float, q[2:5]))
        elif line.startswith("v ") and out:
            out[-1][1].append(tuple(map(float, q[1:4])))
    return out


def main():
    path = os.path.join(MAP, "props.json")
    props = json.load(open(path))["props"]
    if any(p.get("model") == OAK for p in props):
        print("already planted")
        return
    rng = random.Random(3135)
    about = json.load(open(os.path.join(MAP, "map.json")))
    road, length = lap(about["routes"][0]["points"])
    ground = Ground(about["world"]["terrain"]["base"])
    ride = Near()
    for r in road:
        ride.add(*r)

    # The buildings (each its footprint's box, as a middle and a reach) and the side roads (a point every corner).
    houses, built, lanes = [], Near(), Near()
    for p in props:
        name = p.get("model", "")
        if not name.startswith("osm-") or name == "osm-clear":
            continue
        for pivot, corners in parts(os.path.join(MAP, "models", name + ".obj")):
            at = [(p["at"][0] + pivot[0] + c[0], p["at"][1] + pivot[2] + c[2]) for c in corners]
            if name.startswith("osm-roads"):
                # Two corners a step: the ribbon's middle and half its width.
                for a, b in zip(at[::2], at[1::2]):
                    lanes.add((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, math.hypot(a[0] - b[0], a[1] - b[1]) / 2)
            elif at:
                xs, ys = [a[0] for a in at], [a[1] for a in at]
                x, y = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
                reach = max(math.hypot(a - x, b - y) for a, b in at)
                houses.append((x, y, reach))
                built.add(x, y, reach)

    def clear(x, y, reach, trunk=1.0):
        """Whether a tree fits: its trunk off the lanes, its crown off the walls."""
        return (all(math.hypot(q[0] - x, q[1] - y) > q[2] + trunk for q in lanes.around(x, y))
                and all(math.hypot(q[0] - x, q[1] - y) > q[2] * 0.8 + reach for q in built.around(x, y)))

    keep, trees = [], []
    for p in props:
        m = p.get("model", "")
        (trees if m in (SMALL, BIRCH, BUSH, "base:pine", "base:poplar") else keep).append(p)
    crowd = Near()
    for p in trees:
        if "at" in p and p["model"] != BUSH:
            crowd.add(*p["at"])
        elif "scatter" in p:
            for k in range(p["scatter"]["count"]):
                a = k * 2.4
                r = p["scatter"]["radius"] * math.sqrt((k + 0.5) / p["scatter"]["count"])
                crowd.add(p["scatter"]["centre"][0] + math.cos(a) * r, p["scatter"]["centre"][1] + math.sin(a) * r)

    def kind(m):
        return BIRCH if m == BIRCH else PINE if m == "base:pine" else OAK if rng.random() < 0.6 else BEECH

    planted, stood, out = 0, Near(), []

    def stand(k, x, y, low, high, wood=True):
        """Plants one if there's room for it, smaller where the road or a wall is near; returns whether it did."""
        nonlocal planted
        if ground.steep(x, y) > CLIFF:
            return False
        d = ride.distance(x, y)
        size = rng.uniform(low, high) / HEIGHT[k]
        if k in (OAK, BEECH, PINE):
            size = min(size, (d - HALF_ROAD + 0.5) / REACH[k])
        if k in (OAK, BEECH, PINE) and (size * HEIGHT[k] < low * 0.7 or not clear(x, y, REACH[k] * size)):
            k, size = SMALL, rng.uniform(0.9, 1.25)
        if d < HALF_ROAD + 1.5 + REACH[k] * size * 0.5 or not clear(x, y, REACH[k] * size):
            return False
        apart = APART.get(k, 4.5) if wood else 4
        if any(math.hypot(q[0] - x, q[1] - y) < min(apart, q[2]) for q in stood.around(x, y)):
            return False
        stood.add(x, y, apart)
        out.append({"model": k, "at": [round(x, 1), round(y, 1)], "yaw": rng.randrange(360), "scale": round(size, 2)})
        planted += 1
        return True

    # What was there, the nearest the road first.
    for p in sorted((p for p in trees if "at" in p), key=lambda p: ride.distance(*p["at"])):
        x, y = p["at"]
        cliff = ground.steep(x, y) > CLIFF
        if cliff and rng.random() < 0.3:
            out.append({"model": BUSH, "at": p["at"], "yaw": p.get("yaw", 0), "scale": round(rng.uniform(0.9, 1.7), 2)})
        if cliff:
            continue
        if p["model"] == BUSH:
            out.append(dict(p, scale=round(min(max(p.get("scale", 1) * 1.35, 0.9), 1.8), 2)))
            continue
        wooded = sum(math.hypot(q[0] - x, q[1] - y) < 15 for q in crowd.around(x, y)) >= 5
        if p["model"] == "base:poplar" and not wooded:
            out.append(dict(p, scale=round(rng.uniform(1.0, 1.35), 2)))
        elif wooded:
            k = kind(p["model"])
            stand(k, x, y, *WOOD[k])
        else:
            stand(p["model"] if p["model"] == BIRCH else PINE if p["model"] == "base:pine" else OAK, x, y,
                  *((8, 12) if p["model"] == BIRCH else LONE), wood=False)
    for p in (p for p in trees if "scatter" in p):
        s = p["scatter"]
        k = kind(p["model"])
        # A small clump's crowns reach past it: thinned to what its ground holds.
        many = max(1, round(math.pi * (s["radius"] + 2) ** 2 / (APART[k] ** 2)))
        # And of that, what isn't cliff.
        spots = [(s["centre"][0] + math.cos(a) * s["radius"] * r, s["centre"][1] + math.sin(a) * s["radius"] * r)
                 for a in (0, 1.26, 2.51, 3.77, 5.03) for r in (0.4, 0.85)]
        green = sum(ground.steep(*q) <= CLIFF for q in spots) / len(spots)
        if green < 0.5:
            continue
        many = max(1, round(many * green))
        # The nearest of them to the road with its crown over the verge at the most, as one by one.
        room = (ride.distance(*s["centre"]) - s["radius"] - HALF_ROAD + 0.5) / REACH[k]
        if room * HEIGHT[k] < WOOD[k][0] * 0.7:
            k, room = SMALL, 9
        low, high = WOOD.get(k, (5, 8))
        size = [round(min(h / HEIGHT[k], room), 2) for h in (low if room * HEIGHT[k] > low else low * 0.7, high)]
        out.append({"model": k, "scatter": dict(s, count=min(many, s["count"])), "vary": {"scale": size}})

    # The town's gardens: a tree behind or beside every other house near the ride, and a hedge along some fronts.
    gardens, hedges = 0, 0
    for (x, y, reach) in sorted(houses, key=lambda h: ride.distance(h[0], h[1])):
        near = [q for q in built.around(x, y) if 0 < math.hypot(q[0] - x, q[1] - y) < 40]
        if not 4 < reach < 12 or len(near) < 4 or gardens > 620:
            continue
        if rng.random() < 0.6:
            for _ in range(6):
                a, r = rng.uniform(0, 2 * math.pi), reach + rng.uniform(3.5, 7)
                k = rng.choice((SMALL, SMALL, BIRCH, OAK))
                size = {SMALL: (5, 8), BIRCH: (6, 9), OAK: (8, 11)}[k]
                if stand(k, x + math.cos(a) * r, y + math.sin(a) * r, *size, wood=False):
                    gardens += 1
                    break
        # The nearest lane: a hedge at its edge, across the house's front.
        lane = min(lanes.around(x, y), key=lambda q: math.hypot(q[0] - x, q[1] - y), default=None)
        if lane and hedges < 700 and rng.random() < 0.4:
            dx, dy = lane[0] - x, lane[1] - y
            l = math.hypot(dx, dy)
            if reach + 2 < l - lane[2] < 30:
                dx, dy, off = dx / l, dy / l, l - lane[2] - 1.0
                for k in range(-3, 4):
                    if k == 0:
                        continue                                  # the gate
                    hx, hy = x + dx * off - dy * k * 1.5, y + dy * off + dx * k * 1.5
                    if ride.distance(hx, hy) > HALF_ROAD + 3 and clear(hx, hy, 0.8, trunk=0.6):
                        out.append({"model": BUSH, "at": [round(hx, 1), round(hy, 1)], "yaw": rng.randrange(360),
                                    "scale": round(rng.uniform(0.75, 1.0), 2)})
                        hedges += 1

    # The plateau's lanes, from the top of the gorge to the woods above Shipham: hawthorns, and lengths of hedge.
    def open_side(r, side, off):
        """A spot beside the ride's road, or None where a lane, a building or another stretch of road is in the way."""
        x, y = r[0] - r[3] * side * off, r[1] + r[2] * side * off
        return (x, y) if ride.distance(x, y) > off - 1 and clear(x, y, 1.5, trunk=3) else None

    # A fingerpost where the ride turns onto the B3371, Mendip Forest Road and Tynings Lane.
    posts = 0
    for f in (0.2794, 0.3639, 0.4909):
        for ahead in (-14, 14, -22, 22, -30, 30):
            r = road[int((f + ahead / length) * len(road)) % len(road)]
            spot = next((q for q in (open_side(r, side, 8.2) for side in (1, -1)) if q), None)
            if spot:
                yaw = math.degrees(math.atan2(r[2], -r[3])) % 360
                out.append({"scene": "fingerpost", "at": [round(spot[0], 1), round(spot[1], 1)], "yaw": round(yaw), "clear": 3})
                stood.add(*spot, 3)
                posts += 1
                break

    thorns, s = 0, 4900.0
    while s < 13900:
        side = rng.choice((-1, 1))
        run, gap = rng.uniform(70, 220), rng.uniform(60, 260)
        t = s
        while t < s + run:
            r = road[min(int(t / length * len(road)), len(road) - 1)]
            spot = open_side(r, side, 9.4 + rng.uniform(-0.3, 0.3))
            if spot and stood.distance(*spot) > 3:
                out.append({"model": BUSH, "at": [round(spot[0], 1), round(spot[1], 1)], "yaw": rng.randrange(360),
                            "scale": round(rng.uniform(1.0, 1.5), 2)})
                hedges += 1
            t += 1.9
        # Hawthorns stand in and beyond the hedge, a few together or alone, leaning in no line.
        t = s
        while t < s + run + gap:
            r = road[min(int(t / length * len(road)), len(road) - 1)]
            spot = open_side(r, rng.choice((-1, 1)), rng.uniform(11, 24))
            if spot and stand(SMALL, *spot, 3.4, 5.4, wood=False):
                thorns += 1
            t += rng.uniform(28, 75)
        s += run + gap

    def text(v):
        if isinstance(v, dict):
            return "{ " + ", ".join(json.dumps(k) + ": " + text(x) for k, x in v.items()) + " }"
        if isinstance(v, list):
            return "[" + ", ".join(text(x) for x in v) + "]"
        return json.dumps(int(v) if isinstance(v, float) and v == int(v) else v, ensure_ascii=False)

    with open(path, "w") as f:
        f.write('{ "props": [\n  ' + ",\n  ".join(text(p) for p in keep + out) + "\n] }\n")
    clumps = sum(p["scatter"]["count"] for p in out if "scatter" in p)
    print(f"{planted} trees one by one ({gardens} in gardens, {thorns} thorns), {clumps} in clumps, "
          f"{hedges} lengths of hedge, {posts} fingerposts; {len(keep) + len(out)} placements")


if __name__ == "__main__":
    main()
