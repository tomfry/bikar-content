#!/usr/bin/env python3
"""The Thames east of Blackfriars and the City's bridges, for the City Loop.

    tools/london/.venv/bin/python tools/london/river.py            # write london.json and the Thames in map.json
    tools/london/.venv/bin/python tools/london/river.py --check    # only print what it would do

The city file's first build (refine.py) has the Thames as one ring that stops at x = 2042 m, a cap across the river by
Blackfriars, with its centreline to 2334 m: enough for the London Loop, which crosses at Waterloo. The City Loop
crosses at London Bridge and Tower Bridge, so the river has to go on east to the city box's edge. This:

- keeps every vertex of the first build's ring west of its cap as it is (the other courses' banks, and the bridges
  baked over them, stay where they are), and replaces the cap with the river's outline from there to the box's east
  edge, from OpenStreetMap's two Thames multipolygons (cached whole in fabric-rel.json and fabric-east-rel.json). The
  water is one ring: the world's distance field fills rings even-odd and takes every edge as a bank, so two rings
  meeting at a seam would put a bank across the river there. The outline is the multipolygons' outer rings filled on a
  1 m grid east of the cap, traced, and thinned to within 0.6 m;
- carries the centreline on east (london.json's `thamesCentre`, and the pack's river, map.json's world.rivers), the
  middle of the water every 30 m, smoothed;
- adds the bridges the City Loop rides and sees to london.json's `bridges` (a deck line each, from the bridge-tagged
  ways of that name: Tower Bridge and London Bridge ridden; Southwark Bridge, Blackfriars Bridge and the Millennium
  Bridge not), replacing any of those names already there.

Run it again after course.py moves the box. Data © OpenStreetMap contributors (ODbL)."""
import glob, json, math, os, re, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # its neighbours, under python3 -I too
import areas
import mapjson

HERE = os.path.dirname(os.path.abspath(__file__))
CITY = areas.path('city')
MAP = areas.path('map')
LAT0, LON0 = areas.origin()
KX = math.cos(math.radians(LAT0)) * 111320
KY = 110574
THAMES = (28934, 70347)                 # the river's multipolygons, upstream and downstream of London Bridge
CAP_X = 2042.4                          # where the first build's ring stops
CELL = 1.0
BRIDGES = [                             # name, kind, ridden, the ways to take
    ('Tower Bridge', 'road', True, ('trunk', 'primary')),
    ('London Bridge', 'road', True, ('trunk', 'primary')),
    ('Southwark Bridge', 'road', False, ('trunk', 'primary')),
    ('Blackfriars Bridge', 'road', False, ('trunk', 'primary')),
    ('Millennium Bridge', 'foot', False, ('footway', 'pedestrian')),
]


def xy(p):
    return ((p['lon'] - LON0) * KX, (LAT0 - p['lat']) * KY)


def latlon(x, y):
    return (LAT0 - y / KY, LON0 + x / KX)


def relations():
    out = {}
    for path in sorted(glob.glob(os.path.join(areas.cache(), 'fabric-*rel.json'))):
        for e in json.load(open(path))['elements']:
            if e['type'] == 'relation' and e['id'] in THAMES and e['id'] not in out:
                out[e['id']] = e
    missing = [r for r in THAMES if r not in out]
    if missing:
        sys.exit(f'river: the Thames relations {missing} are not in the cache (fetch.py fabric-strip …)')
    return out.values()


def rings(rel, role='outer'):
    """A multipolygon's rings of one role, its member ways joined end to end."""
    ways = [[(round(q['lat'], 7), round(q['lon'], 7)) for q in m['geometry']]
            for m in rel['members'] if m['type'] == 'way' and m.get('role') == role and m.get('geometry')]
    out = []
    while ways:
        ring = ways.pop()
        while ring[0] != ring[-1]:
            for i, w in enumerate(ways):
                if w[0] == ring[-1]:
                    ring += w[1:]
                elif w[-1] == ring[-1]:
                    ring += w[::-1][1:]
                elif w[-1] == ring[0]:
                    ring = w[:-1] + ring
                elif w[0] == ring[0]:
                    ring = w[::-1][:-1] + ring
                else:
                    continue
                ways.pop(i)
                break
            else:
                break                    # left open: not a ring
        if ring[0] == ring[-1] and len(ring) > 3:
            out.append([((lon - LON0) * KX, (LAT0 - lat) * KY) for lat, lon in ring[:-1]])
    return out


def fill(polys, x0, y0, w, h):
    """Cells (row, column) inside any of `polys` (each even-odd), on a grid of CELL from (x0, y0)."""
    grid = np.zeros((h, w), bool)
    for poly in polys:
        P = np.array(poly)
        A, B = P, np.roll(P, -1, axis=0)
        mine = np.zeros((h, w), bool)
        for j in range(h):
            y = y0 + (j + 0.5) * CELL
            c = (A[:, 1] > y) != (B[:, 1] > y)
            if not c.any():
                continue
            xs = np.sort(A[c, 0] + (B[c, 0] - A[c, 0]) * (y - A[c, 1]) / (B[c, 1] - A[c, 1]))
            for a, b in zip(xs[0::2], xs[1::2]):
                i0 = max(int(math.ceil((a - x0) / CELL - 0.5)), 0)
                i1 = min(int(math.floor((b - x0) / CELL - 0.5)), w - 1)
                if i1 >= i0:
                    mine[j, i0:i1 + 1] ^= True
        grid |= mine
    return grid


def trace(grid, x0, y0):
    """The outline of the water touching the grid's west edge, as corners of the cells (metres), clockwise on the
    page (the ring's area positive in x east, y south, as the first build's)."""
    h, w = grid.shape
    g = np.zeros((h + 2, w + 2), bool)
    g[1:-1, 1:-1] = grid
    # Keep the one body of water that meets the west edge (the river at the cap), not docks or ponds.
    from collections import deque
    seen = np.zeros_like(g)
    starts = [(j, 1) for j in range(1, h + 1) if g[j, 1]]
    if not starts:
        sys.exit('river: no water at the cap')
    q = deque(starts)
    for s in starts:
        seen[s] = True
    while q:
        j, i = q.popleft()
        for dj, di in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            n = (j + dj, i + di)
            if g[n] and not seen[n]:
                seen[n] = True
                q.append(n)
    g = seen
    # Boundary edges between water and dry cells, as directed edges with the water on the right (y down).
    nxt = {}
    H, W = g.shape
    for j in range(1, H - 1):
        row, up, down = g[j], g[j - 1], g[j + 1]
        for i in np.nonzero(row)[0]:
            if not up[i]:
                nxt.setdefault((i, j), []).append((i + 1, j))           # top edge, west to east
            if not g[j, i + 1]:
                nxt.setdefault((i + 1, j), []).append((i + 1, j + 1))   # east edge, north to south
            if not down[i]:
                nxt.setdefault((i + 1, j + 1), []).append((i, j + 1))   # bottom edge, east to west
            if not g[j, i - 1]:
                nxt.setdefault((i, j + 1), []).append((i, j))           # west edge, south to north
    start = min(nxt)                     # the westmost, northmost corner: on the outer ring
    ring, cur, prev = [start], start, None
    while True:
        outs = nxt[cur]
        if len(outs) == 1:
            nx = outs.pop()
        else:                            # a pinch: turn right, keeping to the same body of water
            d = (cur[0] - prev[0], cur[1] - prev[1])
            order = [(-d[1], d[0]), d, (d[1], -d[0])]
            nx = next(cur_o for o in order for cur_o in outs if (cur_o[0] - cur[0], cur_o[1] - cur[1]) == o)
            outs.remove(nx)
        if not outs:
            del nxt[cur]
        prev, cur = cur, nx
        if cur == start:
            break
        ring.append(cur)
    return [(x0 + (i - 1) * CELL, y0 + (j - 1) * CELL) for i, j in ring]


def thin(pts, tol):
    """Douglas-Peucker on a closed ring."""
    def dp(a, b, seg):
        if len(seg) < 3:
            return [seg[0]]
        (ax, ay), (bx, by) = seg[0], seg[-1]
        L = math.hypot(bx - ax, by - ay) or 1e-9
        k, dmax = 0, -1
        for i in range(1, len(seg) - 1):
            px, py = seg[i]
            d = abs((bx - ax) * (ay - py) - (ax - px) * (by - ay)) / L
            if d > dmax:
                k, dmax = i, d
        if dmax <= tol:
            return [seg[0]]
        return dp(a, a + k, seg[:k + 1]) + dp(a + k, b, seg[k:])
    far = max(range(len(pts)), key=lambda i: math.dist(pts[0], pts[i]))
    return dp(0, far, pts[:far + 1]) + dp(far, len(pts), pts[far:] + [pts[0]])


def area(r):
    return sum(r[i][0] * r[(i + 1) % len(r)][1] - r[(i + 1) % len(r)][0] * r[i][1] for i in range(len(r))) / 2


def river(city):
    old = city['thames'][0]
    # The first build's ring up to its cap: from the cap's north end round the west to its south end.
    cap = [i for i, p in enumerate(old) if abs(p[0] - CAP_X) < 0.05]
    if len(cap) != 2 or (cap[1] - cap[0]) % len(old) != 1:
        # Run before: the ring already goes on east. Start again from the first build's, saved the first time.
        base = os.path.join(areas.cache(), 'thames.first-build.json')
        old = json.load(open(base))
        cap = [i for i, p in enumerate(old) if abs(p[0] - CAP_X) < 0.05]
    else:
        base = os.path.join(areas.cache(), 'thames.first-build.json')
        if not os.path.exists(base):
            json.dump(old, open(base, 'w'))
    a, b = cap                            # a: the cap's north end (y smaller), b: its south end
    if old[a][1] > old[b][1]:
        a, b = b, a
    west = old[b:] + old[:a + 1] if b > a else old[b:a + 1]    # south end, round the west, to the north end
    lo, size = city['box'][:2], city['box'][2]
    east_edge = lo[0] + size + 40
    outers = [r for rel in relations() for r in rings(rel)]
    pts = [p for r in outers for p in r if CAP_X <= p[0] <= east_edge]
    y0 = math.floor(min(p[1] for p in pts)) - 20
    y1 = math.ceil(max(p[1] for p in pts)) + 20
    x0 = CAP_X
    w = int((east_edge - x0) / CELL)
    h = int((y1 - y0) / CELL)
    grid = fill(outers, x0, y0, w, h)
    outline = thin(trace(grid, x0, y0), 0.6)
    # The traced outline's own cap is on x = x0, clockwise: up its west side from south to north. Take the rest:
    # from its northmost point on x0 round the east to its southmost.
    on = [i for i, p in enumerate(outline) if abs(p[0] - x0) < 1e-6]
    n_i = min(on, key=lambda i: outline[i][1])
    s_i = max(on, key=lambda i: outline[i][1])
    east = (outline[n_i:] + outline[:s_i + 1]) if s_i < n_i else outline[n_i:s_i + 1]
    ring = west + [[round(p[0], 1), round(p[1], 1)] for p in east[1:-1]]
    if area(ring) < 0:
        sys.exit('river: the joined ring turned inside out')
    return ring, grid, (x0, y0)


def centre(city, grid, origin):
    """The centreline on east of the first build's: the middle of the widest water across each column, every 30 m,
    smoothed over five."""
    x0, y0 = origin
    old = [p for p in city['thamesCentre'] if p[0] <= 2334.6]
    out = []
    x = old[-1][0] + 30
    while True:
        i = int((x - x0) / CELL)
        if i >= grid.shape[1]:
            break
        col = grid[:, i]
        runs, j = [], 0
        while j < len(col):
            if col[j]:
                k = j
                while k < len(col) and col[k]:
                    k += 1
                runs.append((k - j, j, k))
                j = k
            else:
                j += 1
        if runs:
            _, j0, j1 = max(runs)
            out.append([x, y0 + (j0 + j1) / 2 * CELL])
        x += 30
    sm = []
    for i in range(len(out)):
        win = out[max(0, i - 2):i + 3]
        sm.append([round(out[i][0], 1), round(sum(p[1] for p in win) / len(win), 1)])
    return old + sm


def ahead(a, b, c, d):
    """Whether the step c-d carries on the way a-b goes, and starts ahead of b."""
    u = (b[0] - a[0], b[1] - a[1]); v = (d[0] - c[0], d[1] - c[1]); g = (c[0] - b[0], c[1] - b[1])
    nu, nv = math.hypot(*u) or 1, math.hypot(*v) or 1
    return (u[0] * v[0] + u[1] * v[1]) / (nu * nv) > 0.95 and (u[0] * g[0] + u[1] * g[1]) / nu > 0


def bridges():
    found = {}
    for path in sorted(glob.glob(os.path.join(areas.cache(), 'fabric-*.json'))):
        if path.endswith('-rel.json'):
            continue
        for e in json.load(open(path))['elements']:
            t = e.get('tags', {})
            if e['type'] == 'way' and t.get('bridge') and 'geometry' in e:
                found.setdefault(t.get('name'), {})[e['id']] = (t.get('highway') or t.get('railway'), [xy(q) for q in e['geometry']])
    out = []
    for name, kind, ridden, classes in BRIDGES:
        ways = [g for c, g in found.get(name, {}).values() if c in classes]
        if not ways:
            print(f'river: no {name} in the tiles')
            continue
        # The longest chain of ways end to end: one carriageway, abutment to abutment.
        best = []
        for k0, w0 in enumerate(ways):
            chain = list(w0)
            used = {k0}
            grew = True
            while grew:
                grew = False
                for k1, w1 in enumerate(ways):
                    if k1 in used:
                        continue
                    # End to end, or across a gap going the same way (Tower Bridge's road isn't tagged a bridge where
                    # it passes through the towers, about 20 m).
                    gap_on, gap_back = math.dist(w1[0], chain[-1]), math.dist(w1[-1], chain[0])
                    if gap_on < 0.5 or gap_on < 30 and ahead(chain[-2], chain[-1], w1[0], w1[-1]):
                        chain += w1 if gap_on >= 0.5 else w1[1:]; used.add(k1); grew = True
                    elif gap_back < 0.5 or gap_back < 30 and ahead(w1[0], w1[-1], chain[0], chain[1]):
                        chain = (w1 if gap_back >= 0.5 else w1[:-1]) + chain; used.add(k1); grew = True
            if sum(math.dist(a, b) for a, b in zip(chain, chain[1:])) > sum(math.dist(a, b) for a, b in zip(best, best[1:])):
                best = chain
        out.append({'n': name, 'k': kind, 'p': [[round(x, 1), round(y, 1)] for x, y in best], 'ridden': ridden})
    return out


def map_thames(J, cl):
    """The pack's river (map.json's world.rivers, the Thames): the first build's points to 2335 m, then the new
    centreline's, every 60 m, each at its latitude and longitude to six places in the map's metres (world.geo), as the
    first build's are."""
    river = J['world']['rivers'][0]
    keep = [p for p in river['points'] if p[0] <= 2335.5]
    add = [mapjson.metres_on_earth(J['world']['geo']['origin'], *(float(f'{v:.6f}') for v in latlon(x, y)))
           for x, y in cl if x > 2335.5][::2]
    river['points'] = keep + [list(p) for p in add]
    return len(keep), len(add)


def main():
    check = '--check' in sys.argv
    city = json.load(open(CITY))
    ring, grid, origin = river(city)
    cl = centre(city, grid, origin)
    br = bridges()
    xs = [p[0] for p in ring]
    print(f'river: {len(ring)} points, x {min(xs):.0f} to {max(xs):.0f}, {area(ring) / 1e6:.2f} km² of water')
    print(f'centreline: {len(cl)} points, to x {cl[-1][0]:.0f}')
    for b in br:
        L = sum(math.dist(p, q) for p, q in zip(b['p'], b['p'][1:]))
        print(f"bridge: {b['n']} ({b['k']}{', ridden' if b['ridden'] else ''}): {len(b['p'])} points, {L:.0f} m, from {b['p'][0]} to {b['p'][-1]}")
    J = mapjson.load(MAP)
    kept, added = map_thames(J, cl)
    print(f"the pack's Thames: {kept} points kept, {added} added")
    if check:
        return
    city['thames'] = [ring]
    city['thamesCentre'] = cl
    names = {b['n'] for b in br}
    city['bridges'] = [b for b in city['bridges'] if b['n'] not in names] + br
    open(CITY, 'w').write(json.dumps(city, separators=(',', ':')))
    mapjson.save(MAP, J)
    print(f'wrote {CITY} and {MAP}')


if __name__ == '__main__':
    main()
