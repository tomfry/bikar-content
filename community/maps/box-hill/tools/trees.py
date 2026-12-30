"""Box Hill Circuit, version 3: the woods' trees as Bikar's forest trees, at their own size.

  python3 trees.py     (after make_scenery.py and fill_woods.py; plain Python 3, reads and writes ../props.json)

Versions 1 and 2 stood in for beeches with Bikar's roadside tree, 6 m tall, drawn two to four times its size, which made
its trunk nearly 3 m across, and for yews with its bush at three times its size. Here:

- the beeches are Bikar's forest beech (24 m) at 0.72 to 1.05 of its size, one in seven a forest oak (20 m);
- their crowns are 12 to 18 m across, so they stand further apart: one by one at least 11 m from trunk to trunk, and
  a little over a third as many in each 30 m clump, which still closes the canopy (the ride grows the understorey between
  them: AGENTS.md, props.json, "Woods") and keeps the whole map's trees within a phone's budget;
- by the road a crown reaches as far as the road's edge and no further, and none stands with its trunk in a house's
  garden or its crown through a wall;
- the bushes are the size of the hill's box and holly, up to 2 m, and the birches stay as they are.

Running it again changes nothing: it only changes the roadside trees and the big bushes, and leaves none.
"""
import json, math, os, random

HERE = os.path.dirname(os.path.abspath(__file__))
MAP = os.path.dirname(HERE)
OLD, BEECH, OAK, BUSH = "base:broadleaf-tree", "base:forest-beech", "base:forest-oak", "base:bush"
# How far each one's crown reaches at its own size, metres, and the sizes it's given.
CROWN = {BEECH: 8.5, OAK: 9.5}
SIZES = {BEECH: (0.72, 1.05), OAK: (0.8, 1.1)}
APART = 11
ROAD = 5.0                  # the drawn road's half width
FEWER = 0.36                # of a clump's trees, how many are kept
TALLEST_BUSH = 1.6


def road_points():
    P = json.load(open(os.path.join(MAP, "map.json")))["routes"][0]["points"]
    out = []
    for (ax, ay), (bx, by) in zip(P, P[1:] + P[:1]):
        n = max(1, int(math.hypot(bx - ax, by - ay) / 3))
        out += [(ax + (bx - ax) * k / n, ay + (by - ay) * k / n) for k in range(n)]
    return out


class Near:
    """Points in 40 m squares, for "how far is the nearest?" up to 40 m."""

    def __init__(self, points=()):
        self.cells = {}
        for p in points:
            self.add(p)

    def add(self, p):
        self.cells.setdefault((int(p[0] // 40), int(p[1] // 40)), []).append(p)

    def around(self, p):
        i, j = int(p[0] // 40), int(p[1] // 40)
        return (q for di in (-1, 0, 1) for dj in (-1, 0, 1) for q in self.cells.get((i + di, j + dj), ()))

    def distance(self, p):
        return min((math.hypot(q[0] - p[0], q[1] - p[1]) for q in self.around(p)), default=40.0)


def main():
    path = os.path.join(MAP, "props.json")
    book = json.load(open(path))
    props = book["props"]
    rng = random.Random(2412)
    road = Near(road_points())
    # Every house and scene, with the ground it keeps clear.
    built = Near((*p["at"], p.get("clear", 10)) for p in props
                 if "at" in p and p.get("model") not in (OLD, BEECH, OAK, BUSH, "base:birch"))
    old = [p for p in props if p.get("model") == OLD]
    singles = sorted((p for p in old if "at" in p), key=lambda p: road.distance(p["at"]))
    stood, dropped = Near(p["at"] for p in props if p.get("model") in (BEECH, OAK) and "at" in p), set()
    for p in singles:
        kind = OAK if rng.random() < 0.14 else BEECH
        size = rng.uniform(*SIZES[kind])
        # Its crown over the verge at the most.
        size = min(size, (road.distance(p["at"]) - ROAD + 0.5) / CROWN[kind])
        close = any(math.hypot(q[0] - p["at"][0], q[1] - p["at"][1]) < q[2] + CROWN[kind] * size * 0.6 for q in built.around(p["at"]))
        if size < 0.6 or close or stood.distance(p["at"]) < APART:
            dropped.add(id(p))
            continue
        stood.add(p["at"])
        p["model"], p["scale"] = kind, round(size, 2)
    for p in old:
        if "scatter" in p:
            s = p["scatter"]
            kind = OAK if rng.random() < 0.14 else BEECH
            p["model"] = kind
            s["count"] = max(3, round(s["count"] * FEWER))
            low, high = SIZES[kind]
            most = max((road.distance(s["centre"]) - s["radius"] - ROAD + 0.5) / CROWN[kind], 0.6)
            s["scale"] = [round(min(low, most * 0.85), 2), round(min(high, most), 2)]
    for p in props:
        if p.get("model") == BUSH:
            if p.get("scale", 1) > TALLEST_BUSH:
                p["scale"] = round(p["scale"] / 2, 2)
            s = p.get("scatter", {})
            if s.get("scale", [0, 0])[1] > TALLEST_BUSH:
                s["scale"] = [round(v / 2, 2) for v in s["scale"]]
    book["props"] = [p for p in props if id(p) not in dropped]
    with open(path, "w") as f:
        json.dump(book, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(f"{len(singles) - len(dropped)} beeches and oaks one by one ({len(dropped)} too close together left out), "
          f"{sum(p['scatter']['count'] for p in old if 'scatter' in p)} in clumps")


if __name__ == "__main__":
    main()
