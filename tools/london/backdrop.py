#!/usr/bin/env python3
"""The city beyond the frontages: every building within sight of a course that the city file leaves out, as plain
blocks, for refine.py's backdrop step.

    tools/london/.venv/bin/python tools/london/fetch.py fabric dtm dsm-last
    tools/london/.venv/bin/python tools/london/backdrop.py [--area richmond]
    python3 tools/london/refine.py --steps backdrop          # puts them in the city file

The city file's `buildings` are the frontages a course passes (refine.py's corridor step). The streets and trees run
on to 800 m, and over a park, the river or a low street the ride looks out on them, so they need something along them.
This takes the rest of the fabric tiles' buildings out to there and makes blocks of them: a row of houses that touch, face
the same way and are about as tall is one block, as is any building that nearly fills its box; an odd-shaped one keeps
its outline, to eight corners at most. Each is as high as the LIDAR survey found its roof, or as its tags say.

Writes backdrop.json in the area's cache folder: [{p, h, s, r?}, ...], a ring in whole metres, its height, its style
(CityData.Building's) and 1 where its roof is pitched. Nearest a course first.

Data © OpenStreetMap contributors (ODbL). Contains public sector information licensed under the Open Government
Licence v3.0 (Environment Agency)."""
import json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # its neighbours, under python3 -I too
import numpy as np
import areas, grid, heights
import refine as R

REACH = 800.0           # as far as the streets and trees go (refine.py's VISIBLE_REACH)
NEAR = 400.0            # nearer than this a small house counts; further out, only what's big enough to see
SMALLEST = (60.0, 110.0)
FILL = (0.80, 0.68)     # how much of its box a block fills to be drawn as the box
TOUCH = (1.0, 4.5)      # how far apart two buildings of a row may stand: further out, a street of semis is a row
LONGEST = (90.0, 130.0)  # a merged row's length: a longer terrace is two
CORNERS = (8, 6)
CAP = 11000             # blocks in all, nearest a course first


def box_along(points, u):
    """The box round some points with one side along `u`: its corners and its area."""
    v = (-u[1], u[0])
    a = [p[0] * u[0] + p[1] * u[1] for p in points]
    b = [p[0] * v[0] + p[1] * v[1] for p in points]
    a0, a1, b0, b1 = min(a), max(a), min(b), max(b)
    ring = [(u[0] * s + v[0] * t, u[1] * s + v[1] * t) for s, t in ((a0, b0), (a1, b0), (a1, b1), (a0, b1))]
    return ring, (a1 - a0) * (b1 - b0), max(a1 - a0, b1 - b0), min(a1 - a0, b1 - b0)


def way_of(ring):
    """The direction of a ring's longest wall."""
    i = max(range(len(ring)), key=lambda k: math.dist(ring[k], ring[(k + 1) % len(ring)]))
    a, b = ring[i], ring[(i + 1) % len(ring)]
    d = math.dist(a, b) or 1
    return ((b[0] - a[0]) / d, (b[1] - a[1]) / d)


def turned(u, v):
    """How far apart two walls' directions are, a quarter turn counting as none (degrees)."""
    a = math.degrees(math.atan2(u[1], u[0]) - math.atan2(v[1], v[0])) % 90
    return min(a, 90 - a)


def simpler(ring, corners):
    """The ring with its least corners taken out (the smallest triangle first) until it has `corners`, or until taking
    another would change its shape by more than a wall's thickness where it already has few enough."""
    r = list(ring)
    while len(r) > 4:
        size, k = min((abs((r[i - 1][0] - r[i][0]) * (r[(i + 1) % len(r)][1] - r[i][1]) -
                           (r[(i + 1) % len(r)][0] - r[i][0]) * (r[i - 1][1] - r[i][1])) / 2, i) for i in range(len(r)))
        if len(r) <= corners and size > 6:
            break
        del r[k]
    return r


class Roofs:
    """The LIDAR's roof heights over a footprint (heights.py measures the frontages the same way)."""
    def __init__(self):
        self.frame = grid.Frame(R.J)
        self.e0, n0, e1, self.n1 = self.frame.osgb_box()
        self.roof = grid.mosaic('dsm-last', self.e0, n0, e1, self.n1)
        self.ground = grid.mosaic('dtm', self.e0, n0, e1, self.n1)

    def height(self, ring):
        E, N = self.frame.to_osgb(np.array([p[0] for p in ring]), np.array([p[1] for p in ring]))
        cols, rows = np.asarray(E) - self.e0 * 1000, self.n1 * 1000 - np.asarray(N)
        c0, r0 = int(cols.min()) - 1, int(rows.min()) - 1
        w, h = int(cols.max()) + 2 - c0, int(rows.max()) + 2 - r0
        if c0 < 0 or r0 < 0 or c0 + w > self.roof.shape[1] or r0 + h > self.roof.shape[0]:
            return None
        m = heights.mask(cols - c0, rows - r0, w, h)
        top, low = self.roof[r0:r0 + h, c0:c0 + w], self.ground[r0:r0 + h, c0:c0 + w]
        ok = m & (top > grid.NODATA + 1) & (low > grid.NODATA + 1)
        if ok.sum() < 12 or ok.sum() < 0.6 * m.sum():
            return None
        return float(np.percentile((top - low)[ok], 75))


def tagged(t):
    try:
        return float(t.get('height', '').split()[0])
    except (ValueError, IndexError):
        pass
    try:
        return float(t.get('building:levels')) * 3.2 + 1
    except (TypeError, ValueError):
        return None


def main():
    lines = R.course_lines('all')
    course = R.Grid(100)
    for line in lines:
        for a, b in zip(line, line[1:]):
            course.add((a, b), (min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])))

    def reach(p):
        return min((R.seg_dist(p, a, b) for a, b in course.near(p, REACH)), default=1e9)

    courses = R.course_index()
    there = R.poly_index([b['p'] for b in R.J['buildings']], 40)
    keep_off = R.poly_index([f['p'] for f in R.J['footprints']] + R.J['thames'] + [l['p'] for l in R.J['lakes']], 60)
    streets = R.street_index(2.0)
    roofs = Roofs()

    # What the city file hasn't got, each with its middle, its distance from a course, its height and its look.
    found = []
    for e in R.fabric():
        t = e.get('tags', {})
        if t.get('building', 'no') in R.NO_BLOCK:
            continue
        if t.get('location') == 'underground' or t.get('layer', '0').startswith('-'):
            continue
        for r in ([R.ring_of(e)] if e['type'] == 'way' else R.stitched(e, 'outer')):
            if not r or abs(R.area(r)) < 20 or not all(R.in_box(p) for p in r):
                continue
            c = R.centroid(r)
            d = reach(c)
            if d > REACH or R.in_any(keep_off, c):
                continue
            probes = [c] + [(c[0] + (p[0] - c[0]) * 0.8, c[1] + (p[1] - c[1]) * 0.8) for p in r]
            if any(R.in_any(there, p) for p in probes) or any(R.inside(o[0], r) for o in there.near(c, 40)):
                continue
            h = roofs.height(r)
            mapped = tagged(t)
            if h is None or h < 2.5:                     # no survey, or built since it flew
                h = mapped or (9.0 if h is None or mapped else 0)
            elif mapped and mapped >= 60:
                h = mapped                               # a tower's tag is better than a reading off its crown
            if h < 3:
                continue
            found.append({'r': r, 'c': c, 'd': d, 'h': h, 's': R.corridor_style(t, c, 999), 'a': abs(R.area(r)), 'u': way_of(r)})
    print(f'backdrop: {len(found)} buildings within {REACH:.0f} m of a course that the city file leaves out')

    # Rows: neighbours that touch, face the same way and are about as tall, as long as the box round them is mostly
    # building. Each group is its points, its area and its way; the largest leads.
    group = list(range(len(found)))
    members = {i: [i] for i in group}
    near = R.Grid(40)
    for i, f in enumerate(found):
        near.add(i, R.bbox(f['r']))

    def far(f):
        """Which of the two sets of limits a building goes by: near a course, or further out."""
        return f['d'] > NEAR

    def touching(f, g):
        a, b, t = R.bbox(f['r']), R.bbox(g['r']), TOUCH[far(f)]
        if a[0] - t > b[2] or b[0] - t > a[2] or a[1] - t > b[3] or b[1] - t > a[3]:
            return False
        return any(R.seg_dist(p, y[k], y[(k + 1) % len(y)]) < t for x, y in ((f['r'], g['r']), (g['r'], f['r'])) for p in x for k in range(len(y)))

    def points(k):
        return [p for i in members[k] for p in found[i]['r']]

    def whole(ks):
        """The box round several groups, if they fill it: (ring, length, depth), else None."""
        lead = max((i for k in ks for i in members[k]), key=lambda i: found[i]['a'])
        ring, size, length, depth = box_along([p for k in ks for p in points(k)], found[lead]['u'])
        size_in = sum(found[i]['a'] for k in ks for i in members[k])
        return (ring, length, depth) if size_in >= FILL[far(found[lead])] * size else None

    order = sorted(range(len(found)), key=lambda i: -found[i]['a'])
    for _ in range(4):                                   # pairs, then pairs of pairs...
        joined = 0
        for i in order:
            for j in near.near(found[i]['c'], 30):
                gi, gj = group[i], group[j]
                f, g = found[i], found[j]
                if gi == gj or abs(f['h'] - g['h']) > 3.5 or turned(f['u'], g['u']) > 8 or f['s'] != g['s'] or not touching(f, g):
                    continue
                w = whole((gi, gj))
                if w is None or w[1] > LONGEST[far(f)] or any(R.near_street(streets, p, -1) for p in w[0]):
                    continue
                for k in members[gj]:
                    group[k] = gi
                members[gi] += members.pop(gj)
                joined += 1
        if not joined:
            break

    out = []
    for k, ms in members.items():
        size = sum(found[i]['a'] for i in ms)
        d = min(found[i]['d'] for i in ms)
        if size < SMALLEST[d > NEAR]:
            continue
        w = whole((k,))
        lead = found[max(ms, key=lambda i: found[i]['a'])]
        ring = w[0] if w else simpler(lead['r'], CORNERS[d > NEAR])
        if d < 200 and R.ring_reach(courses, ring, 60) < 12:     # over a course, or right on it: not a plain block's place
            continue
        ring = [[round(p[0]), round(p[1])] for p in ring]
        ring = [p for i, p in enumerate(ring) if p != ring[i - 1]]
        if len(ring) < 3 or abs(R.area(ring)) < 30:
            continue
        h = sum(found[i]['h'] * found[i]['a'] for i in ms) / size
        block = {'p': ring, 'h': round(h), 's': lead['s']}
        # A row of houses or a mansion block of a few storeys: a pitched roof.
        if w and h < 16 and w[2] < 15 and lead['s'] in (0, 1):
            block['r'] = 1
            block['h'] = max(round(h - 1.5), 3)          # the walls: the survey's reading is part way up the slope
        out.append((d, block))
    out.sort(key=lambda x: x[0])
    print(f'backdrop: {len(out)} blocks ({sum(len(b["p"]) for _, b in out) / max(len(out), 1):.1f} corners each), '
          f'{sum(1 for d, _ in out if d <= NEAR)} within {NEAR:.0f} m; {max(len(out) - CAP, 0)} left out over the limit')
    out = [b for _, b in out[:CAP]]
    path = os.path.join(areas.cache(), 'backdrop.json')
    json.dump(out, open(path, 'w'), separators=(',', ':'))
    print(f'wrote {path} ({os.path.getsize(path) // 1024} KB)')


if __name__ == '__main__':
    main()
