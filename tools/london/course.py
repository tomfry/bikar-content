#!/usr/bin/env python3
"""Traces a London course along the real streets and writes it into its map's map.json.

    python3 tools/london/course.py hydepark [--write]
    python3 tools/london/course.py relegs [london clapham …] [--write]

A course is a list of waypoints (a street's name and a point near it); the road between each pair is the shortest
way along OpenStreetMap's streets (the cached fabric tiles: fetch.py fabric), so every bend is a real bend. Prints
the streets it took and their lengths; with the LIDAR terrain fetched (fetch.py dtm) and the tool environment
(grid.py), `--write` also reads the road's real heights, makes the legs and writes the course into its area's map.json
(Maps/london/map.json for the city: the route with its id, in place, or added after the others the first time; every
field it doesn't write, and every other route, stays as it is) and the area's city file's box. Each course names its
data area (areas.py); a course in an area of its own (Richmond Park) starts that area's city file, empty round the
course, the first time, for refine.py to fill (the area's pack, Maps/<area>/map.json with its world.geo, comes first).

`relegs` measures a course's heights again along the points its map.json has (its line, streets, sprint and named
climbs as they are), and with `--write` puts the new legs in: a course whose legs already are its LIDAR's (the Hyde Park
Loop, Regent's Park, the City Loop) comes out as it was, byte for byte. The London Loop's and Clapham's sprint banners
are snapped to the legs either side on every run, so their legs (and their races' physics hashes) change each time:
relegs them only to change them. Run from anywhere; the paths are the content repository's.

Data © OpenStreetMap contributors (ODbL)."""
import glob, heapq, json, math, os, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # its neighbours, under python3 -I too
import areas
import mapjson

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = areas.ROOT
LAT0, LON0 = areas.origin()
KX = math.cos(math.radians(LAT0)) * 111320


def use_area(name):
    """Measures from that area's origin and reads its tiles from then on."""
    global LAT0, LON0, KX
    areas.select(name)
    LAT0, LON0 = areas.origin()
    KX = math.cos(math.radians(LAT0)) * 111320

RIDEABLE = {'motorway', 'trunk', 'primary', 'secondary', 'tertiary', 'unclassified', 'residential', 'living_street',
            'service', 'trunk_link', 'primary_link', 'secondary_link', 'tertiary_link', 'road', 'busway', 'pedestrian'}

COURSES = {
    # Hyde Park and the West End, clockwise: along the south of the park to the Albert Memorial and round the Albert
    # Hall, up through the park over the Serpentine, along its north side to Marble Arch, then Oxford Street, Regent
    # Street, Piccadilly Circus and Piccadilly back to Hyde Park Corner.
    'hydepark': {
        'index': 16, 'name': 'Hyde Park Loop',
        'blurb': "Hyde Park and the West End: South Carriage Drive, the Albert Memorial and round the Royal Albert Hall, over the Serpentine, Marble Arch, the length of Oxford Street, down Regent Street to Piccadilly Circus, and Piccadilly back to Hyde Park Corner. Every street and building real. City only.",
        'suits': ['crit', 'flat', 'rolling'],
        'wind': [(0.44, 0.52, 4, 240)],
        'sprint': (6230, 300, 'Regent Street Sprint'),
        'climbs': [(3150, 'West Carriage Drive')],
        # Rennie's bridge over the Serpentine rises to the middle of its five arches. The LIDAR has its road only 0.3 m
        # higher there than at its ends; a little more is laid on so it's felt on the trainer and seen from the saddle
        # (the game's own profile smoothing leaves about two thirds of it, a crest of about 1.2 m).
        'humps': [('Serpentine Bridge', 1.8)],
        'waypoints': [
            ('South Carriage Drive', 51.5031, -0.1560),
            ('South Carriage Drive', 51.5022, -0.1680),
            ('Kensington Gore', 51.5016, -0.1770),
            ('Kensington Gore', 51.5009, -0.1787),
            ('Prince Consort Road', 51.4998, -0.1770),
            ('Exhibition Road', 51.5008, -0.1744),
            ('West Carriage Drive', 51.5050, -0.1735),
            ('West Carriage Drive', 51.5105, -0.1722),
            ('North Carriage Drive', 51.5118, -0.1650),
            ('Oxford Street', 51.5140, -0.1540),
            ('Oxford Street', 51.5145, -0.1490),
            ('Oxford Street', 51.5150, -0.1450),
            ('Oxford Street', 51.5153, -0.1425),
            ('Regent Street', 51.5125, -0.1400),
            ('Regent Street', 51.5103, -0.1360),
            ('Piccadilly Circus', 51.5099, -0.1347),
            ('Piccadilly', 51.5085, -0.1380),
            ('Piccadilly', 51.5050, -0.1460),
        ],
    },
    # Regent's Park's Outer Circle, clockwise from the east side: down past Chester Terrace to Park Square, west along
    # the south side past York Gate and Clarence Gate, up the west side past Sussex Place, Hanover Terrace and the
    # mosque at Hanover Gate, east along the north side past the zoo, and down from Gloucester Gate past Cumberland
    # Terrace to the line.
    'regents': {
        'index': 23, 'name': "Regent's Park",
        'blurb': "The Outer Circle, London's club laps road: the Nash terraces in cream stucco (Chester, York, Hanover and Cumberland Terraces), the London Central Mosque's golden dome by Hanover Gate, London Zoo and the Regent's Canal on the north side, Primrose Hill beyond. Nearly flat, made for chain gangs and sprints. City only.",
        'suits': ['crit', 'flat', 'intervals', 'recovery'],
        'wind': [(0.60, 0.78, 4, 240)],
        # Along the north side, straight and level, past London Zoo.
        'sprint': (2950, 300, 'London Zoo Sprint'),
        'climbs': [],
        # OpenStreetMap names the carriageway at the Park Square West junction Ulster Terrace for 75 m: the road sign
        # stays on the Outer Circle.
        'junction': 80,
        'waypoints': [
            ('Outer Circle', 51.5290, -0.1457),
            ('Outer Circle', 51.5251, -0.1462),
            ('Outer Circle', 51.5245, -0.1495),
            ('Outer Circle', 51.5239, -0.1535),
            ('Outer Circle', 51.5238, -0.1560),
            ('Outer Circle', 51.5250, -0.1588),
            ('Outer Circle', 51.5274, -0.1617),
            ('Outer Circle', 51.5287, -0.1638),
            ('Outer Circle', 51.5306, -0.1651),
            ('Outer Circle', 51.5325, -0.1641),
            ('Outer Circle', 51.5341, -0.1627),
            ('Outer Circle', 51.5351, -0.1587),
            ('Outer Circle', 51.5365, -0.1527),
            ('Outer Circle', 51.5362, -0.1495),
            ('Outer Circle', 51.5352, -0.1481),
            ('Outer Circle', 51.5320, -0.1466),
        ],
    },
    # Richmond Park's road, anticlockwise (the direction that climbs Sawyer's Hill and Dark Hill), on a data area of its
    # own (areas.py). The line is on the flat east side, below Roehampton Gate; the lap climbs Sawyer's Hill from Sheen
    # Cross to Richmond Gate, runs along the top past Pembroke Lodge, drops down Queens Road to Ham Cross, runs down
    # Queen's Road to Kingston Gate, climbs Dark Hill, descends Broomfield Hill to Robin Hood Gate and runs back up the
    # east side to the line.
    'richmond': {
        'area': 'richmond',
        'index': 24, 'name': 'Richmond Park',
        'blurb': "The park road, anticlockwise through the gates: Roehampton Gate, up Sawyer's Hill to Richmond Gate, Pembroke Lodge, down to Ham Cross and Kingston Gate, up Dark Hill, down Broomfield Hill to Robin Hood Gate. Open parkland, old oaks, the Pen Ponds and the deer. City only.",
        'suits': ['rolling', 'hilly', 'intervals', 'granFondo'],
        'wind': [(0.0, 0.08, 5, 240), (0.30, 0.40, 5, 240)],
        # Queen's Road from Ham Cross towards Kingston Gate: long, straight and level.
        'sprint': (5760, 300, "Queen's Road Sprint"),
        'climbs': [(2400, "Sawyer's Hill"), (7000, 'Dark Hill')],
        # The park's real hills, pitch by pitch: the 1 m LIDAR terrain every 2 m along the road, smoothed only over
        # 20 m (no dips to take out: no underpasses), and legs from 60 m long within 0.2 m of it. 150 m smoothing and
        # 150 m legs would flatten Broomfield Hill's steepest 100 m to 8.4% (the LIDAR has 11.7%; the climb databases
        # 11.1-11.6%). Legs of 60 m keep the gradient's change within what the ride's own smoothing turns
        # into a gentle curve (1% in 10 m at most, after RoadProfile's twice-65 m mean).
        'profile': {'step': 2.0, 'closing': 0.0, 'smooth': 20.0},
        'legs': {'shortest': 60.0, 'cut': 10.0, 'tolerance': 0.2},
        # Dark Hill climbs 28 m in 480 m by the LIDAR (24.0 m at Kingston Gate's dip, 52.4 m at 7.30 km), then levels
        # out; the game makes a KOM of 500 m of climbing, so its last pitch and summit plateau are taken together.
        'koms': [(6800, 7420)],
        'waypoints': [
            ('', 51.4470, -0.2559, 'Road to Roehampton Gate'),
            ('', 51.4528, -0.2562, 'Road to Sheen Cross'),
            ('', 51.4531, -0.2593, 'Road to Sheen Cross'),
            ("Sawyer's Hill", 51.4512, -0.2730),
            ("Sawyer's Hill", 51.4505, -0.2850),
            ('Queens Road', 51.4480, -0.2948),
            ('Queens Road', 51.4433, -0.2929),
            ('Queens Road', 51.4380, -0.2900),
            ("Queen's Road", 51.4280, -0.2868),
            ('Dark Hill', 51.4240, -0.2815),
            ('Broomfield Hill', 51.4300, -0.2725),
            ('Broomfield Hill', 51.4350, -0.2625),
            ('', 51.4400, -0.2571, 'Road to Roehampton Gate'),
        ],
    },
    # The City of London, clockwise, through the City and over Tower Bridge: the line on Tower Bridge Road between
    # Tooley Street and the bridge, so every lap starts and ends over it; north over Tower Bridge
    # past the Tower of London to Aldgate, west along Leadenhall Street (the Gherkin, Lloyd's, the Leadenhall Building)
    # and Cornhill to Bank (the Royal Exchange, the Bank of England, Mansion House), Poultry and Cheapside, round St
    # Paul's by its north side, west front and south side, down Cannon Street and King William Street past the
    # Monument, south over London Bridge under the Shard, and along Tooley Street past HMS Belfast to Tower Bridge Road.
    # Waypoints only where the trace needs them: one on Tower Hill, Aldgate High Street, King William Street or Borough
    # High Street snaps to a spur or the far carriageway and turns the road back on itself.
    'city': {
        'index': 25, 'name': 'City Loop',
        'blurb': "The Square Mile: over Tower Bridge, past the Tower of London to Aldgate, Leadenhall Street under the Gherkin, Lloyd's and the Leadenhall Building, Bank junction, Cheapside, round St Paul's, Cannon Street past the Monument, back over London Bridge under the Shard and along Tooley Street. City only.",
        'suits': ['crit', 'flat', 'intervals'],
        'wind': [(0.55, 0.70, 4, 240)],
        # Cannon Street, east from St Paul's: the lap's longest straight.
        'sprint': (3350, 300, 'Cannon Street Sprint'),
        'climbs': [],
        # Short names between two stretches of another are the trace crossing a junction, for the road sign: Aldgate's
        # 78 m, Mansion House Street's 57 m, and the 92 m slip road from Tooley Street up to Tower Bridge Road, which
        # OpenStreetMap names Queen Elizabeth Street.
        'junction': 95,
        'waypoints': [
            ('Tower Bridge Road', 51.5041, -0.0759),
            ('Tower Bridge', 51.5049, -0.0755),
            ('Tower Bridge Approach', 51.5080, -0.0752),
            ('Minories', 51.5120, -0.0740),
            ('Leadenhall Street', 51.5135, -0.0790),
            ('Leadenhall Street', 51.5132, -0.0815),
            ('Cornhill', 51.5133, -0.0860),
            ('Poultry', 51.5135, -0.0905),
            ('Cheapside', 51.5140, -0.0940),
            ("St Paul's Churchyard", 51.5146, -0.0985),
            ("St Paul's Churchyard", 51.5139, -0.1001),
            ("St Paul's Churchyard", 51.5129, -0.0985),
            ('Cannon Street', 51.5122, -0.0950),
            ('Cannon Street', 51.5112, -0.0890),
            ('London Bridge', 51.5080, -0.0877),
            ('Tooley Street', 51.5052, -0.0850),
            ('Tooley Street', 51.5040, -0.0790),
        ],
    },
}


def xy(lat, lon):
    return ((lon - LON0) * KX, (LAT0 - lat) * 110574)


def latlon(p):
    return (LAT0 - p[1] / 110574, LON0 + p[0] / KX)


class Streets:
    """The street graph: a node per mapped point (ways share their junction points), an edge per step."""

    def __init__(self):
        self.adj = collections.defaultdict(list)       # node -> [(node, metres, name)]
        self.at = {}                                   # node -> (x, y)
        self.named = collections.defaultdict(set)      # name -> nodes
        seen = set()
        for path in sorted(glob.glob(os.path.join(areas.cache(), 'fabric-*.json'))):
            if path.endswith('-rel.json'):
                continue
            for e in json.load(open(path))['elements']:
                t = e.get('tags', {})
                if e['type'] != 'way' or t.get('highway') not in RIDEABLE or 'geometry' not in e or e['id'] in seen:
                    continue
                if t.get('area') == 'yes' or t.get('tunnel') in ('yes', 'building_passage') and t.get('highway') == 'service':
                    continue
                seen.add(e['id'])
                name = t.get('name', '')
                # A named main road is preferred to a back street or a service road of the same length.
                cost = {'service': 1.6, 'residential': 1.15, 'living_street': 1.4, 'pedestrian': 1.5}.get(t['highway'], 1.0) * (1.0 if name else 1.25)
                keys = [(round(g['lat'], 7), round(g['lon'], 7)) for g in e['geometry']]
                for k in keys:
                    self.at.setdefault(k, xy(*k))
                    if name:
                        self.named[name].add(k)
                for a, b in zip(keys, keys[1:]):
                    d = math.dist(self.at[a], self.at[b])
                    self.adj[a].append((b, d, d * cost, name))
                    self.adj[b].append((a, d, d * cost, name))

    def nearest(self, name, lat, lon):
        p = xy(lat, lon)
        # A waypoint on a road OpenStreetMap leaves unnamed (Richmond Park's east side) names none: any road's point.
        pool = self.named.get(name) if name else self.at.keys()
        if not pool:
            close = sorted(n for n in self.named if name.split()[0] in n)[:12]
            sys.exit(f'no street called {name!r} in the tiles (like it: {close})')
        return min(pool, key=lambda k: math.dist(self.at[k], p))

    def path(self, a, b):
        best = {a: 0.0}
        came = {}
        heap = [(0.0, a)]
        while heap:
            d, n = heapq.heappop(heap)
            if n == b:
                break
            if d > best.get(n, 1e18):
                continue
            for m, metres, cost, name in self.adj[n]:
                nd = d + cost
                if nd < best.get(m, 1e18):
                    best[m] = nd
                    came[m] = (n, name)
                    heapq.heappush(heap, (nd, m))
        if b not in came and a != b:
            sys.exit(f'no way from {a} to {b}')
        out = []
        n = b
        while n != a:
            p, name = came[n]
            out.append((n, name))
            n = p
        return out[::-1]


def trace(course):
    """The course's line through its waypoints. A waypoint is (street, lat, lon) or (street, lat, lon, label): the
    label names the unnamed roads from it to the next waypoint, for the road sign."""
    g = Streets()
    stops = [g.nearest(*w[:3]) for w in course['waypoints']]
    labels = [w[3] if len(w) > 3 else '' for w in course['waypoints']]
    nodes, names = [stops[0]], ['']
    for i, (a, b) in enumerate(zip(stops, stops[1:] + stops[:1])):
        for n, name in g.path(a, b):
            nodes.append(n)
            names.append(name or labels[i])
    names[0] = names[1]
    nodes.pop(); last = names.pop()                    # the loop closes on its first point
    pts = [g.at[n] for n in nodes]
    return nodes, pts, names


def spans(pts, names):
    """The streets in order: [(start metres, name, length)], and the lap's length."""
    out, s = [], 0.0
    for i, p in enumerate(pts):
        q = pts[(i + 1) % len(pts)]
        name = names[(i + 1) % len(pts)] or (out[-1][1] if out else '')
        if not out or out[-1][1] != name:
            out.append([s, name, 0.0])
        d = math.dist(p, q)
        out[-1][2] += d
        s += d
    return out, s


def tidy(pts, names):
    """Drops the kinks where the trace hops between the two carriageways of one road (a turn of more than 110
    degrees between steps under 25 m)."""
    pts, names = list(pts), list(names)
    changed = True
    while changed:
        changed = False
        for i in range(len(pts)):
            a, b, c = pts[i - 1], pts[i], pts[(i + 1) % len(pts)]
            v1, v2 = (b[0] - a[0], b[1] - a[1]), (c[0] - b[0], c[1] - b[1])
            l1, l2 = math.hypot(*v1), math.hypot(*v2)
            if l1 < 0.5 or (l1 < 25 and l2 < 25 and (v1[0] * v2[0] + v1[1] * v2[1]) / (l1 * l2) < -0.34):
                del pts[i], names[i]
                changed = True
                break
    return pts, names


# London's streets, one rule for every course in the city, so its hills keep their real steepness: the 1 m LIDAR every
# 2 m; bridges carried across from the ground 100 m out either side (the terrain model has the water under a bridge, and
# the street under an approach viaduct: King William Street over Lower Thames Street to London Bridge); dips under 60 m
# taken out (a road under a railway bridge, an underpass beside the road); a street ridden both ways given one height;
# smoothed over 30 m; and legs from 50 m long within 0.2 m of it. Cedars Road's steep start (6.9% over 25 m, 6.3% over
# 100 m on the terrain model) is then about 6% as ridden, after the ride's own twice-65 m mean (the terrain itself,
# ridden, is 6.2%); 150 m smoothing and 150 m legs would make it 5.2%.
CITY_PROFILE = {'step': 2.0, 'closing': 60.0, 'smooth': 30.0, 'reach': 100.0}
CITY_LEGS = {'shortest': 50.0, 'cut': 10.0, 'tolerance': 0.2}


def both_ways(xs, ys, h, step, apart=150.0, near=12.0, run=60.0):
    """Where the lap rides one street twice (out and back up Cedars Road, along either side of it), each pass's
    height is the two passes' mean: their carriageways read the terrain a few metres apart and would disagree.
    Points `near` metres apart, at least `apart` metres apart along the lap, running alongside (parallel or
    antiparallel) for `run` metres or more."""
    import numpy as np
    n = len(h)
    pos = np.stack([xs, ys], axis=1)
    d = np.roll(pos, -1, axis=0) - np.roll(pos, 1, axis=0)
    d /= np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]
    cell = near
    keys = np.floor(pos / cell).astype(int)
    buckets = collections.defaultdict(list)
    for i, k in enumerate(map(tuple, keys)):
        buckets[k].append(i)
    gap = int(apart / step)
    mate = np.full(n, -1)
    for i in range(n):
        kx, ky = keys[i]
        best, bd = -1, near
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for j in buckets.get((kx + dx, ky + dy), ()):
                    along = abs(i - j)
                    if min(along, n - along) < gap or abs(float(d[i] @ d[j])) < 0.9:
                        continue
                    dist = float(np.linalg.norm(pos[i] - pos[j]))
                    if dist < bd:
                        best, bd = j, dist
        mate[i] = best
    # Only stretches running alongside for `run` metres: not a junction brushed past.
    keep = np.zeros(n, bool)
    i = 0
    while i < n:
        if mate[i] < 0:
            i += 1
            continue
        j = i
        while j < n and mate[j] >= 0:
            j += 1
        if (j - i) * step >= run:
            keep[i:j] = True
        i = j
    out = h.copy()
    for i in np.nonzero(keep)[0]:
        out[i] = (h[i] + h[mate[i]]) / 2
    return out, int(keep.sum())


def profile(pts, names, step=2.0, closing=60.0, smooth=30.0, reach=100.0):
    """The road's height every `step` metres round the lap, from the LIDAR terrain: bridges carried level across from
    the ground `reach` metres out (the terrain model has the water under them, and the street under an approach
    viaduct), dips under `closing` metres long taken out (underpass ramps beside the road), a street ridden both ways
    given one height (`both_ways`), then smoothed over `smooth` metres. A city street wants all of that (CITY_PROFILE);
    a park road over real hills (Richmond Park) keeps its pitches: 2 m samples, no dips to take out, 20 m smoothing."""
    import numpy as np
    from scipy import ndimage
    import grid
    f = grid.Frame()
    e0, n0, e1, n1 = f.osgb_box(margin=400)
    D = grid.mosaic('dtm', e0, n0, e1, n1)
    P = pts + pts[:1]
    S = [0.0]
    for a, b in zip(P, P[1:]):
        S.append(S[-1] + math.dist(a, b))
    ss = np.arange(0, S[-1], step)
    xs, ys = np.interp(ss, S, [p[0] for p in P]), np.interp(ss, S, [p[1] for p in P])
    E, N = f.to_osgb(xs, ys)
    col, row = (np.asarray(E) - e0 * 1000).astype(int), (n1 * 1000 - np.asarray(N)).astype(int)
    h = D[row, col].astype(float)
    bad = h < -500
    seg = np.clip(np.searchsorted(S, ss, side='right'), 1, len(pts)) % len(pts)
    bridge = np.array(['Bridge' in (names[k] or '') for k in seg])
    grow = int(reach / step)
    bridge = ndimage.binary_dilation(bridge, iterations=grow)
    good = ~(bad | bridge)
    idx = np.arange(len(h))
    h = np.interp(idx, idx[good], h[good], period=len(h))
    h, shared = both_ways(xs, ys, h, step)
    if shared:
        print(f'  {shared * step:.0f} m of the lap ride a street both ways: each pass at the two passes\' mean')
    if closing > 0:
        h = ndimage.grey_closing(h, size=int(closing / step), mode='wrap')
    h = ndimage.uniform_filter1d(h, max(int(smooth / step), 1), mode='wrap')
    return ss, h, S[-1]


def legs_of(ss, h, lap, sprint=None, climbs=(), tolerance=0.2, shortest=50.0, cut=10.0, koms=()):
    """Straight legs through the profile: breaks where the road's slope changes (tried every `cut` metres), none
    shorter than `shortest` metres, each within `tolerance` metres of the profile (CITY_LEGS unless the course says: a
    short steep pitch needs short legs and a close fit, or it's averaged into the road either side). `sprint`
    is (start metres, length, name); `climbs` name the leg at a distance; `koms` are (start, end) metres of named
    climbs that must stay whole KOMs."""
    import numpy as np
    n = len(h)
    step = lap / n
    cuts = [0]
    i = 0
    while i < n:
        j = min(i + int(shortest / step), n)
        while j < n:
            k = min(j + int(cut / step), n)
            line = np.linspace(h[i], h[k % n], k - i + 1)[:-1]
            if np.abs(line - h[i:k]).max() > tolerance or (k - i) * step > 1000:
                break
            j = k
        if n - j < int(shortest / step):
            j = n
        cuts.append(j)
        i = j
    out = []
    for a, b in zip(cuts, cuts[1:]):
        length = (b - a) * step
        out.append([a * step, length, (h[b % n] - h[a]) / length * 100, None, 'road'])
    if sprint:
        # A level stretch for the banner: the legs it covers are cut back to it, and a stub under 60 m joins it.
        s0, sl, name = sprint
        s1 = s0 + sl
        for leg in out:
            a, b = leg[0], leg[0] + leg[1]
            if a < s0 < b and s0 - a < 60:
                s0 = a
            if a < s1 < b and b - s1 < 60:
                s1 = b
        cut = []
        for leg in out:
            a, b = leg[0], leg[0] + leg[1]
            if b <= s0 or a >= s1:
                cut.append(leg)
                continue
            if a < s0:
                cut.append([a, s0 - a, leg[2], leg[3], 'road'])
            if not any(c[4] == 'sprint' for c in cut):
                cut.append([s0, s1 - s0, 0.0, name, 'sprint'])
            if b > s1:
                cut.append([s1, b - s1, leg[2], None, 'road'])
        out = cut
    for a, b in koms:
        # A named climb the game must take as a KOM (every leg over 1.5%, 500 m or more): a near-flat leg inside it is
        # averaged with its steeper neighbour, keeping their rise (Dark Hill's last pitch with its summit plateau).
        while True:
            inside = [k for k, l in enumerate(out) if l[4] == 'road' and l[0] >= a - 1 and l[0] + l[1] <= b + 1]
            low = [k for k in inside if out[k][2] <= 1.6]
            if not low:
                break
            k = low[0]
            best = None
            for j in (k - 1, k + 1):
                if j in inside:
                    rise = out[k][1] * out[k][2] + out[j][1] * out[j][2]
                    g = rise / (out[k][1] + out[j][1])
                    if best is None or g > best[1]:
                        best = (j, g)
            if best is None or best[1] <= 1.6:
                break
            j, g = best
            i0, i1 = min(j, k), max(j, k)
            out[i0:i1 + 1] = [[out[i0][0], out[i0][1] + out[i1][1], g, out[i0][3] or out[i1][3], 'road']]
    for at, name in climbs:
        for leg in out:
            if leg[0] <= at < leg[0] + leg[1] and leg[4] == 'road':
                leg[3] = name
    # The lap closes: what the legs climb, they descend (the sprint's level stretch shifts it a little).
    net = sum(l[1] * l[2] for l in out) / sum(l[1] for l in out if l[4] == 'road')
    for l in out:
        if l[4] == 'road':
            l[2] -= net
    return out


def humped(legs, sp, humps):
    """A hump laid on the legs after they're made (the smoothing and the legs' minimum length would flatten it):
    each named street (a bridge) gets a rise of `height` metres to its middle and back down, over its length and
    10 m beyond each end, cut into the leg it lies on; that leg keeps its own grade either side, and the hump keeps
    its net rise. Lengths are whole metres, as the legs are written."""
    out = [list(l) for l in legs]
    for name, height in humps:
        span = next(((s, l) for s, n, l in sp if n == name), None)
        if span is None:
            sys.exit(f'no street called {name!r} on the course for its hump')
        a, b = round(span[0] - 10), round(span[0] + span[1] + 10)
        m = round((a + b) / 2)
        k = next((i for i, l in enumerate(out) if l[0] <= a and b <= l[0] + l[1] and l[4] == 'road'), None)
        if k is None:
            sys.exit(f'the hump on {name} straddles two legs')
        s0, length, g, label, kind = out[k]
        up, down = height / (m - a) * 100, height / (b - m) * 100
        pieces = [[s0, a - s0, g, label, kind], [a, m - a, g + up, None, 'road'], [m, b - m, g - down, None, 'road'],
                  [b, s0 + length - b, g, None, 'road']]
        out[k:k + 1] = [p for p in pieces if p[1] > 0.5]
    return out


def leg_json(l):
    """A leg as map.json has it: whole metres, its grade to a tenth of a percent (`kind` only for a sprint, a name only
    on a climb: a descent is never named)."""
    s, length, g, name, kind = l
    m = float(f'{length:.0f}')
    if kind == 'sprint':
        return {'length': m, 'grade': 0, 'name': name, 'kind': 'sprint'}
    if abs(g) < 0.6 and not name:
        return {'length': m, 'grade': float(f'{g:.1f}')}
    if g > 0:
        return {'length': m, 'grade': float(f'{g:.1f}'), **({'name': name} if name else {})}
    return {'length': m, 'grade': -float(f'{abs(g):.1f}')}


def leg_of(j):
    """A map.json leg as (kind, length, grade, name)."""
    if j.get('kind') == 'sprint':
        return ('sprint', j['length'], 0.0, j.get('name'))
    g = j['grade']
    return ('up' if g > 0 else 'down' if g < 0 else 'flat', j['length'], g, j.get('name'))


EMPTY_CITY = ['thames', 'thamesCentre', 'lakes', 'buildings', 'greens', 'trees', 'bridges', 'rails', 'footprints',
              'stations', 'walls', 'islands', 'streets', 'platforms', 'gardens', 'paved']


def box_of(points):
    """Every point's extent and a tenth more, square: [x, y, size] (the north-west corner and the side)."""
    lo = (min(p[0] for p in points), min(p[1] for p in points))
    hi = (max(p[0] for p in points), max(p[1] for p in points))
    size = max(hi[0] - lo[0], hi[1] - lo[1]) * 1.1
    return [lo[0] - (size - (hi[0] - lo[0])) / 2, lo[1] - (size - (hi[1] - lo[1])) / 2, size]


def holds(box, b, slack=0.001):
    """Whether map.json's box holds the box [x, y, size] (to a millimetre)."""
    (x, y), size = box['origin'], box['size']
    return x <= b[0] + slack and y <= b[1] + slack and x + size >= b[0] + b[2] - slack and y + size >= b[1] + b[2] - slack


def grow_box(cid, pts, J):
    """The area's box: every course's extent (this one's as it will be written, the others' as the map has them) and
    a tenth more, square. Written into the city file before the heights are read, since grid.Frame reads the LIDAR over
    that box. The map's own box (map.json's world.box: its routes' points are laid in it, and its chart picture covers
    it) stays as it is while it holds that, and becomes it when a course reaches beyond. An area's city file that
    doesn't exist yet is started: its origin and box, this course's line, and every list empty for refine.py to fill.
    Returns the city file's old box and its new one."""
    P = [p for r in J['routes'] if r['id'] != cid for p in r['points']] + list(pts)
    exact = box_of(P)
    box = [round(v, 2) for v in exact]
    if 'box' not in J['world'] or not holds(J['world']['box'], exact):
        J['world']['box'] = {'origin': [exact[0], exact[1]], 'size': exact[2]}
    city = areas.path('city')
    if os.path.exists(city):
        C = json.load(open(city))
    else:
        os.makedirs(os.path.dirname(city), exist_ok=True)
        C = {'origin': [LAT0, LON0], 'lap': 0.0, 'box': None, 'route': [], **{k: [] for k in EMPTY_CITY}}
    old = C['box']
    C['box'] = box
    if not C['route']:
        lap = sum(math.dist(a, b) for a, b in zip(pts, pts[1:] + pts[:1]))
        C['route'], C['lap'] = [[round(p[0], 1), round(p[1], 1)] for p in pts], round(lap, 1)
    if old != box or not os.path.exists(city):
        open(city, 'w').write(json.dumps(C, separators=(',', ':')))
    return old, box


def write(cid, c, pts, names):
    path = areas.path('map')
    if not os.path.exists(path):
        sys.exit(f'no {os.path.relpath(path, ROOT)}: make the area\'s pack first (its world.geo, its box and its landmarks)')
    J = mapjson.load(path)
    # The points as map.json keeps a course: each node's latitude and longitude to six places (about 10 cm), in the
    # map's metres exactly as the app works them out (world.geo), written in the shortest decimals that land on the same
    # spot in the map's box.
    ll = [tuple(float(f'{v:.6f}') for v in latlon(p)) for p in pts]
    ms = [mapjson.metres_on_earth(J['world']['geo']['origin'], la, lo) for la, lo in ll]
    old, box = grow_box(cid, ms, J)
    pf = {**CITY_PROFILE, **c.get('profile', {})}
    ss, h, lap = profile(pts, names, pf['step'], pf['closing'], pf['smooth'], pf['reach'])
    lg = {**CITY_LEGS, **c.get('legs', {})}
    legs = legs_of(ss, h, lap, c.get('sprint'), c.get('climbs', ()), lg['tolerance'], lg['shortest'], lg['cut'], c.get('koms', ()))
    sp, _ = spans(pts, names)
    legs = humped(legs, sp, c.get('humps', ()))
    # Streets: a name of under 40 m (or the course's `junction`) between two stretches of another is the trace crossing
    # a junction.
    streets = []
    for s, name, length in sp:
        if not name or (length < c.get('junction', 40) and streets):
            continue
        if streets and streets[-1][1] == name:
            continue
        streets.append((s / lap, name))
    route = {
        'id': cid, 'index': c['index'], 'name': c['name'], 'blurb': c['blurb'],
        'scenery': ['city'], 'suits': list(c['suits']),
        'points': [mapjson.point(m, J['world']['box']) for m in ms],
        'legs': [leg_json(l) for l in legs],
        'streets': [{'start': float(f'{u:.4f}'), 'name': n} for u, n in streets],
    }
    if c.get('wind'):
        route['wind'] = [{'start': a, 'end': b, 'speed': v, 'from': d} for a, b, v, d in c['wind']]
    try:
        mapjson.route(J, cid).update(route)
    except KeyError:
        # A new course: after the area's others (riders race by its id and index, so give it the next free index).
        J['routes'].append({**route, 'multiplayer': True})
    changed = mapjson.save(path, J)
    climb = sum(l[1] * l[2] / 100 for l in legs if l[2] > 0)
    print(f'{"wrote" if changed else "no change to"} {cid} in {os.path.relpath(path, ROOT)}: {lap / 1000:.2f} km, {len(legs)} legs, '
          f'{climb:.0f} m of climbing, {len(streets)} streets; city box {old} -> {box}')
    for l in legs:
        print(f'  {l[0] / 1000:5.2f} km  {l[1]:5.0f} m  {l[2]:+.1f}%  {l[3] or ""} {l[4] if l[4] != "road" else ""}')


# London's courses in its map.json. The London Loop and Clapham have no waypoints here to trace from, so they're only
# measured again from the points they have (`relegs`).
LONDON_ROUTES = ['london', 'clapham', 'hydepark', 'regents', 'city']


def relegs(cid, write_it=False):
    """A course's profile and legs measured again from the LIDAR by the city's rule (CITY_PROFILE, CITY_LEGS, and the
    course's own in COURSES), along the points its map.json has: its line, streets, sprint and named climbs stay as they
    are (the sprint and the climbs' names read from its legs now, its humps and KOMs from COURSES). `write_it` puts the
    new legs into the map.json."""
    c = COURSES.get(cid, {})
    use_area(c.get('area', 'london'))
    path = areas.path('map')
    J = mapjson.load(path)
    r = mapjson.route(J, cid)
    pts = [tuple(p) for p in r['points']]
    old = [leg_of(l) for l in r['legs']]
    streets = [(s['start'], s['name']) for s in r.get('streets', [])]
    P = pts + pts[:1]
    S = [0.0]
    for p, q in zip(P, P[1:]):
        S.append(S[-1] + math.dist(p, q))
    L = S[-1]

    def street(u):
        name = streets[0][1] if streets else ''
        for su, sn in streets:
            if su <= u + 1e-9:
                name = sn
        return name
    # Each point named for the step that arrives at it, as trace() names them.
    names = [street(((S[k - 1] + S[k]) / 2 if k else (S[len(pts) - 1] + L) / 2) / L) for k in range(len(pts))]
    # The sprint and the named climbs where its legs have them now.
    at, sprint, climbs = 0.0, None, []
    for kind, length, g, name in old:
        if kind == 'sprint':
            sprint = (at, length, name)
        elif name:
            climbs.append((at + min(10.0, length / 2), name))
        at += length
    pf = {**CITY_PROFILE, **c.get('profile', {})}
    lg = {**CITY_LEGS, **c.get('legs', {})}
    print(f'{cid}: {L / 1000:.2f} km, {len(pts)} points, {len(old)} legs now')
    ss, h, lap = profile(pts, names, pf['step'], pf['closing'], pf['smooth'], pf['reach'])
    legs = legs_of(ss, h, lap, sprint, climbs, lg['tolerance'], lg['shortest'], lg['cut'], c.get('koms', ()))
    sp, _ = spans(pts, names)
    legs = humped(legs, sp, c.get('humps', ()))
    climb = sum(l[1] * l[2] / 100 for l in legs if l[2] > 0)
    was = sum(l[1] * l[2] / 100 for l in old if l[2] > 0)
    steep = max(legs, key=lambda l: abs(l[2]))
    print(f'  {len(legs)} legs, {climb:.0f} m of climbing (was {was:.0f}); steepest leg {steep[2]:+.1f}% over {steep[1]:.0f} m '
          f'at {steep[0] / 1000:.2f} km ({street(steep[0] / lap)}), was {max(abs(l[2]) for l in old):.1f}%')
    for l in legs:
        if l[3]:
            print(f'  {l[3]} at {l[0] / 1000:.2f} km{" (sprint)" if l[4] == "sprint" else ""}')
    if not write_it:
        return
    r['legs'] = [leg_json(l) for l in legs]
    changed = mapjson.save(path, J)
    print(f'  {"wrote" if changed else "no change to"} {cid}\'s legs in {os.path.relpath(path, ROOT)}')


if __name__ == '__main__':
    if sys.argv[1:2] == ['relegs']:
        # python3 tools/london/course.py relegs [london clapham …] [--write]: every London course by default.
        ids = [a for a in sys.argv[2:] if not a.startswith('-')] or LONDON_ROUTES
        for cid in ids:
            relegs(cid, '--write' in sys.argv)
        sys.exit(0)
    cid = next((a for a in sys.argv[1:] if not a.startswith('-')), 'hydepark')
    use_area(COURSES[cid].get('area', 'london'))
    nodes, pts, names = trace(COURSES[cid])
    pts, names = tidy(pts, names)
    sp, lap = spans(pts, names)
    print(f'{cid}: {lap / 1000:.2f} km, {len(pts)} points')
    for s, name, length in sp:
        print(f'  {s / 1000:6.2f} km  {name or "(unnamed)"}  {length:.0f} m')
    lats = [n[0] for n in nodes]; lons = [n[1] for n in nodes]
    print(f'  extent {min(lats):.4f}..{max(lats):.4f}, {min(lons):.4f}..{max(lons):.4f}')
    if '--write' in sys.argv:
        write(cid, COURSES[cid], pts, names)
