#!/usr/bin/env python3
"""London's billboards, on the sides of buildings, under railway bridges and on stands of their own, where OpenStreetMap
has them near the courses, written into the pack's props.json as `billboard` placements (AGENTS.md, "Billboards"). Each
board shows one of the pack's `billboards/` pictures, chosen by where it stands, so pictures dropped into that folder
come up on the boards.

    python3 tools/london/billboards.py            # write Maps/london/props.json
    python3 tools/london/billboards.py --check    # only say what it would place

Where they go, along every London course (a board is only worth it where riders see it):
- **The real ones**: OpenStreetMap's `advertising=billboard` within 100 m of a course (cache/advertising.json, fetched
  by `fetch.py advertising`), on a wall if it's `support=wall_mounted`, otherwise on its own stand, facing the road.
- **On railway bridges**: where a railway crosses a course on a bridge (london.json's `rails`, 4 m or more above the
  road), a board on the face of the bridge the riders come towards, over the road, on the girder.
- **On end walls**: a building's end wall that faces the riders coming (within 35° of straight at them), 7–35 m from
  the road, at least 7 m long and 9 m tall, with nothing built in front of it for 30 m (a gable over a corner, a side
  wall over a lower neighbour): a 48-sheet (6.1 × 3.05 m) or, on a long tall wall, a 96-sheet (12.2 × 3.05 m).
- **On stands**: at the corners where a course turns sharply (a junction), on open ground 10–16 m out, clear of
  buildings, streets, water and parks: a two-sided 48-sheet on legs, angled to the riders coming.
Kept apart: a board every 180 m at most along each course, and never two within 25 m.

Data © OpenStreetMap contributors (ODbL)."""
import collections, json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # its neighbours, under python3 -I too
import areas

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
CITY = areas.path('city')
OUT = os.path.join(ROOT, 'Maps', areas.NAME, 'props.json')
ADVERTS = os.path.join(areas.cache(), 'advertising.json')
LAT0, LON0 = areas.origin()
KX = math.cos(math.radians(LAT0)) * 111320
HALF_ROAD = 5.0
SHEET48 = (6.1, 3.05)
SHEET96 = (12.2, 3.05)


def xy(lat, lon):
    return ((lon - LON0) * KX, (LAT0 - lat) * 110574)


def bearing(n):
    """The bearing (degrees clockwise from north) of a direction in x east, y south."""
    return (math.degrees(math.atan2(n[0], -n[1])) + 360) % 360


def norm(v):
    l = math.hypot(*v) or 1
    return (v[0] / l, v[1] / l)


def inside(poly, p):
    c = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > p[1]) != (y2 > p[1]) and p[0] < (x2 - x1) * (p[1] - y1) / (y2 - y1) + x1:
            c = not c
    return c


class Grid:
    """Things by the 50 m cells their bounds touch."""
    def __init__(self, items, bounds, cell=50.0):
        self.cell, self.cells = cell, collections.defaultdict(list)
        for i, it in enumerate(items):
            x0, y0, x1, y1 = bounds(it)
            for gx in range(int(x0 // cell), int(x1 // cell) + 1):
                for gy in range(int(y0 // cell), int(y1 // cell) + 1):
                    self.cells[(gx, gy)].append(i)

    def near(self, p, r=0.0):
        out = set()
        for gx in range(int((p[0] - r) // self.cell), int((p[0] + r) // self.cell) + 1):
            for gy in range(int((p[1] - r) // self.cell), int((p[1] + r) // self.cell) + 1):
                out.update(self.cells.get((gx, gy), ()))
        return out


class Course:
    """A course's line, with the distance along it, for the nearest point and the way it runs there."""
    def __init__(self, name, line):
        self.name, self.line = name, line
        self.cum = [0.0]
        for a, b in zip(line, line[1:] + line[:1]):
            self.cum.append(self.cum[-1] + math.dist(a, b))
        self.length = self.cum[-1]
        self.grid = Grid(list(range(len(line))), lambda i: self._bounds(i), cell=60)

    def _bounds(self, i):
        a, b = self.line[i], self.line[(i + 1) % len(self.line)]
        return min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])

    def nearest(self, p, within=200.0):
        """(distance, s, direction, side) of the nearest point, side +1 right of the riders, -1 left."""
        best = None
        for i in self.grid.near(p, within):
            a, b = self.line[i], self.line[(i + 1) % len(self.line)]
            dx, dy = b[0] - a[0], b[1] - a[1]
            L2 = dx * dx + dy * dy or 1e-9
            t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2))
            q = (a[0] + t * dx, a[1] + t * dy)
            d = math.dist(p, q)
            if best is None or d < best[0]:
                L = math.sqrt(L2)
                cross = dx * (p[1] - a[1]) - dy * (p[0] - a[0])
                best = (d, self.cum[i] + t * L, (dx / L, dy / L), 1 if cross > 0 else -1)
        return best

    def at(self, s):
        s %= self.length
        i = max(0, min(len(self.line) - 1, next((k for k in range(len(self.cum) - 1) if self.cum[k + 1] >= s), 0)))
        a, b = self.line[i], self.line[(i + 1) % len(self.line)]
        L = max(math.dist(a, b), 1e-6)
        t = (s - self.cum[i]) / L
        return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t), ((b[0] - a[0]) / L, (b[1] - a[1]) / L)


def board(kind, at, facing, size, mount, lift, sides=1, lit=False, note=''):
    return {'kind': kind, 'at': at, 'facing': facing, 'size': size, 'mount': mount, 'lift': lift, 'sides': sides, 'lit': lit, 'note': note}


def osm_boards(courses):
    if not os.path.exists(ADVERTS):
        print(f'billboards: no {os.path.relpath(ADVERTS, ROOT)} (fetch.py advertising): the real ones are left out')
        return []
    out = []
    for e in json.load(open(ADVERTS))['elements']:
        t = e.get('tags', {})
        if t.get('advertising') != 'billboard':
            continue
        g = e.get('geometry') or [{'lat': e['lat'], 'lon': e['lon']}]
        pts = [xy(q['lat'], q['lon']) for q in g]
        c = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
        found = [(cs.nearest(c, 120), cs) for cs in courses]
        found = [(h, cs) for h, cs in found if h]
        if not found:
            continue
        (d, s, dirn, side), cs = min(found, key=lambda x: x[0][0])
        if d > 100:
            continue
        # Facing the road and the riders coming.
        right = (-dirn[1], dirn[0])
        face = norm((-right[0] * side - dirn[0] * 0.7, -right[1] * side - dirn[1] * 0.7))
        wall = t.get('support') == 'wall_mounted'
        out.append(board('osm', c, face, SHEET48, 'wall' if wall else 'stand', 3.5 if wall else 2.4, sides=1, lit=t.get('lit') == 'yes',
                         note=f'OpenStreetMap {e["type"]} {e["id"]}'))
    return out


def bridge_boards(courses, rails):
    out = []
    for cs in courses:
        hits = []
        for r in rails:
            p, z = r['p'], r.get('z') or [6.5] * len(r['p'])
            for i in range(len(p) - 1):
                a, b = p[i], p[i + 1]
                for j in cs.grid.near(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), math.dist(a, b) / 2 + 5):
                    c, d = cs.line[j], cs.line[(j + 1) % len(cs.line)]
                    den = (b[0] - a[0]) * (d[1] - c[1]) - (b[1] - a[1]) * (d[0] - c[0])
                    if abs(den) < 1e-9:
                        continue
                    t = ((c[0] - a[0]) * (d[1] - c[1]) - (c[1] - a[1]) * (d[0] - c[0])) / den
                    u = ((c[0] - a[0]) * (b[1] - a[1]) - (c[1] - a[1]) * (b[0] - a[0])) / den
                    if 0 <= t <= 1 and 0 <= u <= 1:
                        h = z[i] + (z[i + 1] - z[i]) * t
                        if h >= 4.0:
                            q = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
                            s = cs.cum[j] + u * math.dist(c, d)
                            hits.append((s, q, norm((b[0] - a[0], b[1] - a[1])), h))
        hits.sort()
        # The tracks of one bridge together; the board on the face of its first track the riders reach.
        groups = []
        for hit in hits:
            if groups and hit[0] - groups[-1][-1][0] < 30:
                groups[-1].append(hit)
            else:
                groups.append([hit])
        for g in groups:
            s, q, r, h = g[0]
            _, d = cs.at(s)
            n = (-r[1], r[0])
            if n[0] * -d[0] + n[1] * -d[1] < 0:
                n = (-n[0], -n[1])
            if abs(n[0] * d[0] + n[1] * d[1]) < 0.5:
                continue                # crossing at a slant: the face isn't towards the riders
            at = (q[0] + n[0] * 2.45, q[1] + n[1] * 2.45)
            out.append(board('bridge', at, n, (min(8.0, 2 * HALF_ROAD + 1), 2.1), 'bridge', round(h - 1.35, 2),
                             note=f'{cs.name} railway bridge at {s:.0f} m, {h:.1f} m up'))
    return out


def wall_boards(courses, buildings, bgrid):
    out = []
    for bi, bd in enumerate(buildings):
        poly, h = bd['p'], bd.get('h', 0)
        if h < 9 or len(poly) < 3:
            continue
        cx, cy = sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly)
        for cs in courses:
            near = cs.nearest((cx, cy), 80)
            if not near or near[0] > 70:
                continue
            for a, b in zip(poly, poly[1:] + poly[:1]):
                L = math.dist(a, b)
                if L < 7:
                    continue
                m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                e = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
                n = (e[1], -e[0])
                if inside(poly, (m[0] + n[0] * 0.5, m[1] + n[1] * 0.5)):
                    n = (-n[0], -n[1])
                hit = cs.nearest(m, 40)
                if not hit or not (7 <= hit[0] <= 35):
                    continue
                d = hit[2]
                facing = n[0] * -d[0] + n[1] * -d[1]
                if facing < 0.82:
                    continue
                # Nothing built in front of it for 30 m.
                clear = True
                for k in range(2, 31, 2):
                    p = (m[0] + n[0] * k, m[1] + n[1] * k)
                    for j in bgrid.near(p):
                        if j != bi and inside(buildings[j]['p'], p):
                            clear = False
                            break
                    if not clear:
                        break
                if not clear:
                    continue
                size = SHEET96 if L >= 15 and h >= 14 else SHEET48
                if size[0] > L - 1:
                    continue
                lift = round(min(4.0, h - size[1] - 1.0), 2)
                out.append((hit[1], facing, cs, board('wall', (m[0] + n[0] * 0.08, m[1] + n[1] * 0.08), n, size, 'wall', lift,
                                                      note=f'{cs.name} end wall at {hit[1]:.0f} m, {h:.0f} m tall')))
    return out


def stand_boards(courses, bgrid, buildings, streets, sgrid, water, greens, ggrid):
    out = []
    for cs in courses:
        s = 0.0
        while s < cs.length:
            _, d0 = cs.at(s - 20)
            p, d1 = cs.at(s + 20)
            turn = math.degrees(math.atan2(d0[0] * d1[1] - d0[1] * d1[0], d0[0] * d1[0] + d0[1] * d1[1]))
            if abs(turn) > 50:
                q, d = cs.at(s - 35)
                side = 1 if turn < 0 else -1          # the outside of the bend
                right = (-d[1], d[0])
                for lateral in (11, 13, 15):
                    c = (q[0] + right[0] * side * lateral, q[1] + right[1] * side * lateral)
                    if any(inside(buildings[j]['p'], (c[0] + dx, c[1] + dy)) for j in bgrid.near(c, 5) for dx, dy in ((0, 0), (4, 0), (-4, 0), (0, 4), (0, -4))):
                        continue
                    if any(dist_poly(streets[k]['p'], c) < streets[k].get('w', 6) / 2 + 2.5 for k in sgrid.near(c, 20)):
                        continue
                    if any(inside(g, c) for g in water) or any(inside(greens[k], c) for k in ggrid.near(c)):
                        continue
                    if any((o.nearest(c, 30) or (99,))[0] < HALF_ROAD + 5 for o in courses):
                        continue
                    face = norm((-d[0] - right[0] * side * 0.45, -d[1] - right[1] * side * 0.45))
                    out.append((s, cs, board('stand', c, face, SHEET48, 'stand', 2.4, sides=2, lit=True,
                                             note=f'{cs.name} junction at {s:.0f} m')))
                    break
                s += 120
            else:
                s += 10
    return out


def dist_poly(line, p):
    best = 1e9
    for a, b in zip(line, line[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        L2 = dx * dx + dy * dy or 1e-9
        t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2))
        best = min(best, math.hypot(a[0] + t * dx - p[0], a[1] + t * dy - p[1]))
    return best


def main():
    city = json.load(open(CITY))
    courses = [Course(k, v) for k, v in areas.routes().items()]
    buildings = [b for b in city['buildings'] if b.get('p')]
    bgrid = Grid(buildings, lambda b: (min(p[0] for p in b['p']), min(p[1] for p in b['p']), max(p[0] for p in b['p']), max(p[1] for p in b['p'])))
    streets = [s for s in city['streets'] if len(s.get('p', [])) >= 2]
    sgrid = Grid(streets, lambda s: (min(p[0] for p in s['p']), min(p[1] for p in s['p']), max(p[0] for p in s['p']), max(p[1] for p in s['p'])))
    water = [r for r in city['thames']] + [l['p'] if isinstance(l, dict) else l for l in city.get('lakes', [])]
    greens = [g['p'] if isinstance(g, dict) else g for g in city.get('greens', [])]
    greens = [g for g in greens if g and isinstance(g[0], list)]
    ggrid = Grid(greens, lambda g: (min(p[0] for p in g), min(p[1] for p in g), max(p[0] for p in g), max(p[1] for p in g)))

    chosen = []
    def free(at, gap=25.0):
        return all(math.dist(at, c['at']) >= gap for c in chosen)
    for b in osm_boards(courses) + bridge_boards(courses, city['rails']):
        if free(b['at'], 8):
            chosen.append(b)
    # Walls and stands, the best first, a board every 180 m at most along each course.
    used = collections.defaultdict(list)
    for b in chosen:
        found = [(cs.nearest(b['at'], 120), cs.name) for cs in courses]
        found = [(h, n) for h, n in found if h]
        if found:
            h, n = min(found, key=lambda x: x[0][0])
            used[n].append(h[1])
    def spaced(cs, s):
        return all(min(abs(s - t), cs.length - abs(s - t)) >= 180 for t in used[cs.name])
    for s, facing, cs, b in sorted(wall_boards(courses, buildings, bgrid), key=lambda x: -x[1]):
        if spaced(cs, s) and free(b['at']):
            chosen.append(b)
            used[cs.name].append(s)
    for s, cs, b in stand_boards(courses, bgrid, buildings, streets, sgrid, water, greens, ggrid):
        if spaced(cs, s) and free(b['at']):
            chosen.append(b)
            used[cs.name].append(s)

    counts = collections.Counter(b['kind'] for b in chosen)
    print(f'billboards: {len(chosen)} ({dict(counts)})')
    for b in chosen[:400]:
        print(f"  {b['kind']:6s} {b['mount']:6s} {b['size'][0]:4.1f}×{b['size'][1]:.2f} m at ({b['at'][0]:7.1f}, {b['at'][1]:7.1f}) facing {bearing(b['facing']):5.1f}°  {b['note']}")
    if '--check' in sys.argv:
        return
    props = []
    for b in chosen:
        bb = {'size': [b['size'][0], b['size'][1]], 'mount': b['mount']}
        if b['sides'] == 2:
            bb['sides'] = 2
        if b['lit']:
            bb['lit'] = True
        props.append({'billboard': bb, 'at': [round(b['at'][0], 2), round(b['at'][1], 2)], 'yaw': round(bearing(b['facing']), 1), 'lift': b['lift']})
    # What else the pack places (its stalls and phone boxes) stays as it is, after them.
    if os.path.exists(OUT):
        with open(OUT) as f:
            props += [p for p in json.load(f)['props'] if 'billboard' not in p]
    lines = ['{', '  "props": [']
    lines += ['    ' + json.dumps(p, separators=(', ', ': ')) + (',' if i < len(props) - 1 else '') for i, p in enumerate(props)]
    lines += ['  ]', '}', '']
    open(OUT, 'w').write('\n'.join(lines))
    print(f'wrote {os.path.relpath(OUT, ROOT)}: {len(props)} billboards')


if __name__ == '__main__':
    main()
