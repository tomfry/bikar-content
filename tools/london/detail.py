#!/usr/bin/env python3
"""The small things along London's ridden roads, from OpenStreetMap: street furniture, railings and walls, pitches,
shop fronts and pubs.

    python3 tools/london/detail.py            # download what isn't cached, write london-detail.json
    python3 tools/london/detail.py --refetch  # download everything again
    python3 tools/london/detail.py --stats    # only print what the cached data holds
    python3 tools/london/detail.py --area richmond   # another data area (areas.py): richmond-detail.json
    python3 tools/london/detail.py --clear    # only move the file's walls, fences and hedges off the streets,
                                              # and add additions.json's (offline)

Reads the courses (london.json's `route` and every route in Maps/london/map.json) and london.json's
buildings and streets, read-only; downloads its own layers from Overpass in tiles (cached as cache/detail-*.json) and
writes Cities/London/london-detail.json: everything within reach of a course, in metres east/south of the
map's origin, to one decimal place. Run it again whenever a course changes. Plain python3, nothing to install.

Chains and brands over the shop fronts get the names Bikar made up for them (shop_names.py: no real brand's name over
a door); it lists any brand-tagged shop it doesn't know yet, to add there.

Data © OpenStreetMap contributors (ODbL)."""
import http.client, json, math, os, re, sys, time, urllib.request, urllib.parse, urllib.error
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # its neighbours, under python3 -I too
import areas
import shop_names

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
CACHE = areas.SHARED                # the Overpass tiles, on a fixed grid of degrees, serve every area
CITY = areas.path('city')
OUT = areas.path('detail')
LAT0, LON0 = areas.origin()
KX = math.cos(math.radians(LAT0)) * 111320
KY = 110574
SERVERS = ['https://overpass-api.de/api/interpreter', 'https://overpass.kumi.systems/api/interpreter',
           'https://maps.mail.ru/osm/tools/overpass/api/interpreter']
if os.environ.get('BIKAR_OVERPASS'):            # one server for every query (when the public ones are full)
    SERVERS = [os.environ['BIKAR_OVERPASS']]
# Tiles on a fixed grid of degrees, so a course that grows only adds tiles.
TLAT, TLON = 0.015, 0.024

# How far from a course each kind of thing is kept (metres).
REACH_FURNITURE = 35
REACH_BARRIER = 60
REACH_PITCH = 90
REACH_SHOP = 25        # from the shop's wall to the course
REACH_SHOP_NODE = 45   # from where the shop is mapped (inside its building)
REACH_MAX = 95

QUERY = """[out:json][timeout:180];
(
  node[highway~"^(traffic_signals|crossing|bus_stop|street_lamp)$"]({b});
  node[amenity~"^(post_box|bench|bicycle_parking|waste_basket|fountain|clock|telephone|bicycle_rental|drinking_water)$"]({b});
  way[amenity~"^(bicycle_parking|fountain)$"]({b});
  node[barrier=bollard]({b});
  way[barrier~"^(wall|fence|hedge|railing|retaining_wall)$"]({b});
  node[man_made~"^(street_cabinet|flagpole)$"]({b});
  nw[historic~"^(memorial|statue|monument)$"]({b});
  nw[tourism=artwork]({b});
  nw[shop]({b});
  nw[amenity~"^(pub|cafe|restaurant|bar|fast_food|bank|pharmacy)$"]({b});
  way[leisure~"^(pitch|playground|bandstand)$"]({b});
  node[leisure=bandstand]({b});
  nw[building=kiosk]({b});
);
out tags geom qt;
"""


def metres(lat, lon):
    return ((lon - LON0) * KX, (LAT0 - lat) * KY)


def courses():
    """Every course's line, in metres: the city file's own and every route in the area's map.json."""
    out = {}
    city = json.load(open(CITY))
    out[os.path.basename(CITY)] = [tuple(p) for p in city['route']]
    for rid, pts in areas.routes().items():
        if len(pts) > 1:
            out[rid] = pts
    return out, city


class Segments:
    """Line segments in a grid, for nearest-segment questions."""

    def __init__(self, cell=60.0):
        self.cell = cell
        self.grid = {}
        self.segs = []

    def add(self, a, b, tag=None):
        i = len(self.segs)
        self.segs.append((a, b, tag))
        c = self.cell
        for gx in range(int(math.floor(min(a[0], b[0]) / c)), int(math.floor(max(a[0], b[0]) / c)) + 1):
            for gy in range(int(math.floor(min(a[1], b[1]) / c)), int(math.floor(max(a[1], b[1]) / c)) + 1):
                self.grid.setdefault((gx, gy), []).append(i)

    def near(self, p, radius):
        """Indices of segments that may be within `radius` of p."""
        c = self.cell
        seen = set()
        for gx in range(int(math.floor((p[0] - radius) / c)), int(math.floor((p[0] + radius) / c)) + 1):
            for gy in range(int(math.floor((p[1] - radius) / c)), int(math.floor((p[1] + radius) / c)) + 1):
                for i in self.grid.get((gx, gy), ()):
                    seen.add(i)
        return seen

    def nearest(self, p, radius, ok=None):
        """(distance, foot point, segment index) of the nearest segment within `radius`, or None."""
        best = None
        for i in self.near(p, radius):
            a, b, tag = self.segs[i]
            if ok and not ok(tag):
                continue
            q = foot(p, a, b)
            d = math.hypot(q[0] - p[0], q[1] - p[1])
            if d <= radius and (best is None or d < best[0]):
                best = (d, q, i)
        return best


def foot(p, a, b):
    abx, aby = b[0] - a[0], b[1] - a[1]
    l2 = abx * abx + aby * aby
    t = 0 if l2 < 1e-9 else max(0, min(1, ((p[0] - a[0]) * abx + (p[1] - a[1]) * aby) / l2))
    return (a[0] + abx * t, a[1] + aby * t)


def fetch(query):
    data = urllib.parse.urlencode({'data': query}).encode()
    wait = 5
    for attempt in range(10):
        url = SERVERS[attempt % len(SERVERS)]
        try:
            req = urllib.request.Request(url, data=data, headers={'User-Agent': 'osm-detail-tool/1.0'})
            with urllib.request.urlopen(req, timeout=240) as r:
                body = json.loads(r.read().decode())
            if 'elements' in body and not (body.get('remark') and 'error' in body['remark']):
                return body
            raise RuntimeError(body.get('remark', 'no elements'))
        except (urllib.error.URLError, http.client.HTTPException, RuntimeError, ValueError, TimeoutError, OSError) as e:
            print(f'    {url.split("/")[2]}: {e}; waiting {wait}s', flush=True)
            time.sleep(wait)
            wait = min(wait * 2, 90)
    raise SystemExit('Overpass would not answer; run again later (what was downloaded is cached).')


PARKS = """[out:json][timeout:180];
(
  way[leisure~"^(park|garden)$"][name]({b});
  relation[leisure~"^(park|garden)$"][name]({b});
);
out tags geom qt;
"""
# Open ground with no railings round it, and grounds that have their own wall.
UNFENCED = re.compile(r'Common|Playground|Palace Garden|Hotel|Churchyard|Go Ape|Woods', re.I)


def park_edges(lines, refetch=False, offline=False):
    """The edges of the named parks and garden squares round the courses, as lines: (name, points)."""
    path = os.path.join(areas.cache(), 'detail-parks.json')
    if refetch or not os.path.exists(path):
        if offline:
            return []
        xs = [p[0] for l in lines for p in l]
        ys = [p[1] for l in lines for p in l]
        s, n = LAT0 - (max(ys) + 150) / KY, LAT0 - (min(ys) - 150) / KY
        w, e = LON0 + (min(xs) - 150) / KX, LON0 + (max(xs) + 150) / KX
        print('  parks', flush=True)
        body = fetch(PARKS.replace('{b}', f'{s:.5f},{w:.5f},{n:.5f},{e:.5f}'))
        with open(path, 'w') as f:
            json.dump(body, f)
    out = []
    for e in json.load(open(path))['elements']:
        name = (e.get('tags') or {}).get('name', '')
        if not name or UNFENCED.search(name):
            continue
        ways = [e.get('geometry')] if e['type'] == 'way' else [m.get('geometry') for m in e.get('members', []) if m.get('type') == 'way']
        for g in ways:
            line = [metres(q['lat'], q['lon']) for q in (g or []) if q]
            if len(line) >= 2:
                out.append((name, line))
    return out


def tiles_for(lines):
    """The grid tiles within reach of any course."""
    want = set()
    pad_lat, pad_lon = REACH_MAX / KY, REACH_MAX / KX
    for line in lines:
        for i in range(len(line) - 1):
            a, b = line[i], line[i + 1]
            n = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1]) / 40))
            for k in range(n + 1):
                x, y = a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n
                lat, lon = LAT0 - y / KY, LON0 + x / KX
                for dl in (-pad_lat, 0, pad_lat):
                    for dn in (-pad_lon, 0, pad_lon):
                        want.add((int(math.floor((lat + dl) / TLAT)), int(math.floor((lon + dn) / TLON))))
    return sorted(want)


def load(lines, refetch=False, offline=False):
    os.makedirs(CACHE, exist_ok=True)
    elements = {}
    tiles = tiles_for(lines)
    for n, (ti, tj) in enumerate(tiles):
        path = os.path.join(CACHE, f'detail-{ti}-{tj}.json')
        if refetch or not os.path.exists(path):
            if offline:
                continue
            s, w = ti * TLAT, tj * TLON
            print(f'  tile {n + 1}/{len(tiles)} ({ti}, {tj})', flush=True)
            body = fetch(QUERY.replace('{b}', f'{s:.5f},{w:.5f},{s + TLAT:.5f},{w + TLON:.5f}'))
            with open(path, 'w') as f:
                json.dump(body, f)
            time.sleep(2)
        for e in json.load(open(path))['elements']:
            elements[(e['type'], e['id'])] = e
    return list(elements.values())


# MARK: geometry

def area(ring):
    return sum(ring[i][0] * ring[(i + 1) % len(ring)][1] - ring[(i + 1) % len(ring)][0] * ring[i][1] for i in range(len(ring))) / 2


def centroid(ring):
    a = area(ring)
    if abs(a) < 1e-3:
        return (sum(p[0] for p in ring) / len(ring), sum(p[1] for p in ring) / len(ring))
    cx = cy = 0
    for i in range(len(ring)):
        p, q = ring[i], ring[(i + 1) % len(ring)]
        f = p[0] * q[1] - q[0] * p[1]
        cx += (p[0] + q[0]) * f
        cy += (p[1] + q[1]) * f
    return (cx / (6 * a), cy / (6 * a))


def inside(p, ring):
    hit = False
    j = len(ring) - 1
    for i in range(len(ring)):
        a, b = ring[i], ring[j]
        if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < (b[0] - a[0]) * (p[1] - a[1]) / (b[1] - a[1]) + a[0]:
            hit = not hit
        j = i
    return hit


def obb(ring):
    """The smallest box round a ring that lies along one of its edges: centre, half length, half width, angle (degrees)."""
    best = None
    for i in range(len(ring)):
        a, b = ring[i], ring[(i + 1) % len(ring)]
        l = math.hypot(b[0] - a[0], b[1] - a[1])
        if l < 0.5:
            continue
        ux, uy = (b[0] - a[0]) / l, (b[1] - a[1]) / l
        us = [p[0] * ux + p[1] * uy for p in ring]
        vs = [-p[0] * uy + p[1] * ux for p in ring]
        hu, hv = (max(us) - min(us)) / 2, (max(vs) - min(vs)) / 2
        if best is None or hu * hv < best[0]:
            cu, cv = (max(us) + min(us)) / 2, (max(vs) + min(vs)) / 2
            c = (cu * ux - cv * uy, cu * uy + cv * ux)
            if hu >= hv:
                best = (hu * hv, c, hu, hv, math.degrees(math.atan2(uy, ux)))
            else:
                best = (hu * hv, c, hv, hu, math.degrees(math.atan2(ux, -uy)))
    return best and best[1:]


def simplify(line, tol):
    """Douglas–Peucker."""
    if len(line) < 3:
        return line
    keep = [False] * len(line)
    keep[0] = keep[-1] = True
    stack = [(0, len(line) - 1)]
    while stack:
        i, j = stack.pop()
        worst, at = 0, -1
        for k in range(i + 1, j):
            q = foot(line[k], line[i], line[j])
            d = math.hypot(q[0] - line[k][0], q[1] - line[k][1])
            if d > worst:
                worst, at = d, k
        if worst > tol:
            keep[at] = True
            stack += [(i, at), (at, j)]
    return [p for p, k in zip(line, keep) if k]


def r1(v):
    return round(v, 1)


def pt(p):
    return [r1(p[0]), r1(p[1])]


# MARK: build

SHOP_KIND = {'pub': 1, 'cafe': 2, 'restaurant': 3, 'bar': 4, 'fast_food': 5, 'bank': 6, 'pharmacy': 7}
SPORT = {'tennis': 1, 'soccer': 2, 'football': 2, 'cricket': 3, 'basketball': 4, 'netball': 4, 'rugby': 5, 'rugby_union': 5,
         'rugby_league': 5, 'hockey': 2, 'field_hockey': 2, 'multi': 6, 'bowls': 7, 'boules': 7, 'cricket_nets': 0}
SURFACE = {'grass': 0, 'asphalt': 1, 'concrete': 1, 'paved': 1, 'tartan': 2, 'acrylic': 2, 'clay': 3, 'artificial_turf': 4,
           'sand': 5, 'paving_stones': 1}
BARRIER = {'wall': 0, 'fence': 1, 'hedge': 2, 'railing': 3, 'retaining_wall': 4}


# Brand-tagged shops shop_names.py doesn't know (printed after a build, to give each an invented name there).
UNKNOWN_BRANDS = set()


# How thick each kind of barrier is built (CityStreetDetail.swift), metres: walls, fences, hedges, retaining walls.
# Railings (3) aren't here: the ride opens them where a street goes through (a park's gates).
THICK = {0: 0.32, 1: 0.09, 2: 0.9, 4: 0.32}
KERB = 0.5             # the kerb the ride lays each side of a street, outside its half width
STEP = 1.0             # a barrier is tested every so many metres
TAPER = 5              # and eases back to its mapped line over so many steps past the stretch that moved


def resample(line):
    """The line with a point at least every STEP metres, its own points kept."""
    out = [tuple(line[0])]
    for a, b in zip(line, line[1:]):
        n = max(1, int(math.ceil(math.dist(a, b) / STEP)))
        out += [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(1, n + 1)]
    return out


def landmark_boxes():
    """The ground the pack's landmarks take up (landmarks.json's `footprint`s where map.json stands them): each a
    middle, its axes and its half sizes."""
    path = areas.path('map')
    book = json.load(open(os.path.join(os.path.dirname(path), 'landmarks.json')))['landmarks']
    out = []
    for m in json.load(open(path))['world'].get('landmarks', []):
        if 'at' not in m:
            continue
        a = math.radians(m.get('yaw', 0))
        u, v = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
        for x, z, w, d in book.get(m['kind'], {}).get('footprint', []):
            out.append(((m['at'][0] + u[0] * x + v[0] * z, m['at'][1] + u[1] * x + v[1] * z), u, v, w, d))
    return out


def lone_slab(b, boxes):
    """Whether a barrier is a short, tall piece of wall by a landmark (a monument's own stones, a gate pier), which would
    stand there as a plain slab: under 10 m long, over 3 m high, within 30 m of the landmark's ground."""
    if b['k'] != 0 or b.get('h', 0) <= 3 or sum(math.dist(u, v) for u, v in zip(b['p'], b['p'][1:])) >= 10:
        return False
    for p in b['p']:
        for c, u, v, w, d in boxes:
            x, z = ((p[0] - c[0]) * e[0] + (p[1] - c[1]) * e[1] for e in (u, v))
            if math.hypot(max(abs(x) - w, 0), max(abs(z) - d, 0)) < 30:
                return True
    return False


def clear_streets(barriers, city):
    """The walls, fences and hedges off the streets as the ride draws them. A street is drawn at its data's width, wider
    than many a real lane, so what's mapped beside one can lie on its tarmac: a stretch that runs along the street moves
    out past its kerb, to the side it's on, all of it by as much as its worst point needs and easing back to its own line
    at each end; one that crosses the street opens there. Nothing moves into a building or on to another street, and what's
    left shorter than 2 m goes. A second run changes next to nothing."""
    boxes = landmark_boxes()
    barriers = [b for b in barriers if not lone_slab(b, boxes)]
    streets, walls = Segments(40.0), Segments(40.0)
    for st in city['streets']:
        for a, b in zip(st['p'], st['p'][1:]):
            if a != b:
                streets.add(a, b, st['w'])
    for i, b in enumerate(city['buildings']):
        for j in range(len(b['p'])):
            walls.add(b['p'][j - 1], b['p'][j], i)

    def built(p):
        return any(inside(p, city['buildings'][i]['p']) for i in {walls.segs[k][2] for k in walls.near(p, 60)})

    def worst(p, reach):
        """The street `p` lies on most, within `reach` of its tarmac: (how far in, its foot there, its direction, half width)."""
        best = None
        for i in streets.near(p, 14):
            a, b, w = streets.segs[i]
            q = foot(p, a, b)
            deep = w + reach - math.dist(p, q)
            if deep > 0.15 and (best is None or deep > best[0]):
                l = math.dist(a, b)
                best = (deep, q, ((b[0] - a[0]) / l, (b[1] - a[1]) / l), w)
        return best

    out, moved, opened = [], 0, 0
    for b in barriers:
        half = THICK.get(b['k'], 0) / 2
        pts = resample(b['p'])
        if not half or len(pts) < 2 or not any(worst(p, half) for p in pts):
            out.append(b)
            continue
        # Each point: clear (0), or how far to go and which way, or crossing (None).
        push = []
        for i, p in enumerate(pts):
            on = worst(p, half)
            if not on:
                push.append((0.0, 0.0))
                continue
            a, e = pts[max(i - 1, 0)], pts[min(i + 1, len(pts) - 1)]
            l = math.dist(a, e) or 1
            t = ((e[0] - a[0]) / l, (e[1] - a[1]) / l)
            n = (-t[1], t[0])
            side = (p[0] - on[1][0]) * n[0] + (p[1] - on[1][1]) * n[1]
            if abs(t[0] * on[2][0] + t[1] * on[2][1]) < 0.7:
                push.append(None)
            else:
                push.append((on[0] + KERB + 0.05, 1.0 if side >= 0 else -1.0))
        # Each stretch between two openings.
        i = 0
        while i < len(pts):
            if push[i] is None:
                opened += 1
                i += 1
                continue
            j = i
            while j < len(pts) and push[j] is not None:
                j += 1
            run, go = pts[i:j], push[i:j]
            i = j
            signs = [s for d, s in go if d > 0]
            if signs:
                sign = 1.0 if sum(signs) >= 0 else -1.0
                far = [d if s == sign else 0.0 for d, s in go]
                need = [0.0] * len(far)
                k = 0
                while k < len(far):               # each stretch on a street by its worst point, bridging short gaps
                    if far[k] <= 0:
                        k += 1
                        continue
                    m = last = k
                    while m < len(far) and m - last <= 2 * TAPER:
                        if far[m] > 0:
                            last = m
                        m += 1
                    for q in range(k, last + 1):
                        need[q] = max(far[k:last + 1])
                    k = last + 1
                ease = [max(need[q] * (1 - abs(q - k) / (TAPER + 1)) for q in range(max(0, k - TAPER), min(len(need), k + TAPER + 1)))
                        for k in range(len(need))]
                shifted = []
                for k, p in enumerate(run):
                    a, e = run[max(k - 2, 0)], run[min(k + 2, len(run) - 1)]
                    l = math.dist(a, e) or 1
                    shifted.append((p[0] - (e[1] - a[1]) / l * sign * ease[k], p[1] + (e[0] - a[0]) / l * sign * ease[k]))
                moved += sum(1 for d in ease if d > 0)
            else:
                ease, shifted = [0.0] * len(run), run
            # What still lies on a street, or has moved into a building, goes.
            piece = []
            for k in range(len(shifted) + 1):
                p = shifted[k] if k < len(shifted) else None
                if p and not worst(p, half) and not (ease[k] > 0 and built(p) and not built(run[k])):
                    piece.append(p)
                    continue
                if p:
                    opened += 1
                if len(piece) >= 2:
                    s = [pt(q) for q in simplify(piece, 0.12)]
                    if sum(math.dist(u, v) for u, v in zip(s, s[1:])) >= 2:
                        out.append({**b, 'p': s})
                piece = []
    print(f'  barriers off the streets: {moved} m moved to the kerb, {opened} m opened')
    return out


def added_barriers():
    """The barriers of the area's sites in additions.json (what's set out by hand where the map has a building site)."""
    path = os.path.join(HERE, 'additions.json')
    sites = json.load(open(path)).get(areas.NAME, []) if os.path.exists(path) else []
    return [b for site in sites for b in site.get('barriers', [])]


def clear_file():
    """The file's own barriers off the streets, with any of additions.json's it hasn't got; everything else in it left
    as it stands."""
    text = open(OUT).read()
    doc, city = json.loads(text), json.load(open(CITY))
    dump = lambda v: json.dumps(v, separators=(',', ':'), ensure_ascii=False)
    old = '"barriers":' + dump(doc['barriers'])
    new = '"barriers":' + dump(clear_streets(doc['barriers'] + [b for b in added_barriers() if b not in doc['barriers']], city))
    if text.count(old) != 1:
        sys.exit(f"{OUT}'s barriers aren't as this tool writes them")
    if new != old:
        with open(OUT, 'w') as f:
            f.write(text.replace(old, new))
    print(f'  {len(doc["barriers"])} barriers before, {len(json.loads(new[11:]))} now')


def build(elements, lines, city, parks=()):
    route = Segments(60)
    for line in lines:
        for i in range(len(line) - 1):
            route.add(line[i], line[i + 1])

    def reach(p, r):
        return route.nearest(p, r)

    streets = Segments(60)
    for s in city.get('streets', []):
        for i in range(len(s['p']) - 1):
            streets.add(tuple(s['p'][i]), tuple(s['p'][i + 1]), s['w'])
    walls = Segments(40)
    rings = []
    for bi, b in enumerate(city['buildings']):
        ring = [tuple(p) for p in b['p']]
        if len(ring) > 1 and ring[0] == ring[-1]:
            ring = ring[:-1]
        if len(ring) < 3 or b.get('m', 0) > 0.5:
            rings.append(None)
            continue
        if area(ring) < 0:
            ring.reverse()
        rings.append(ring)
        for i in range(len(ring)):
            walls.add(ring[i], ring[(i + 1) % len(ring)], (bi, i))

    names = []
    name_index = {}

    def name_id(s):
        s = ' '.join((s or '').split())
        if not s:
            return -1
        if len(s) > 30:
            cut = s[:30].rsplit(' ', 1)[0]
            s = cut if len(cut) >= 12 else s[:30]
        if s not in name_index:
            name_index[s] = len(names)
            names.append(s)
        return name_index[s]

    def street_dir(p):
        """Direction (degrees) and half width of the street through p: the widest of the near ones."""
        best = None
        for i in streets.near(p, 14):
            a, b, w = streets.segs[i]
            q = foot(p, a, b)
            d = math.hypot(q[0] - p[0], q[1] - p[1])
            if d > 12 or math.hypot(b[0] - a[0], b[1] - a[1]) < 0.3:
                continue
            score = d - min(w, 6) * 1.2
            if best is None or score < best[0]:
                best = (score, math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])), w)
        return (best[1], best[2]) if best else (None, 3.5)

    out = {
        'signals': [], 'crossings': [], 'stops': [], 'postboxes': [], 'benches': [], 'bollards': [], 'bikeParking': [],
        'bins': [], 'cabinets': [], 'lamps': [], 'flagpoles': [], 'clocks': [], 'phones': [], 'fountains': [], 'hire': [],
        'statues': [], 'barriers': [], 'pitches': [], 'playgrounds': [], 'bandstands': [], 'kiosks': [], 'shops': [],
    }
    shops = []
    for e in elements:
        t = e.get('tags') or {}
        if e['type'] == 'node':
            p = metres(e['lat'], e['lon'])
            ring = None
        else:
            g = e.get('geometry') or []
            line = [metres(q['lat'], q['lon']) for q in g if q]
            if len(line) < 2:
                continue
            closed = len(line) > 3 and line[0] == line[-1]
            ring = line[:-1] if closed else None
            p = centroid(ring) if ring else line[len(line) // 2]
        hw = t.get('highway')
        am = t.get('amenity')

        # Barriers: clipped to the stretches within reach of a course.
        if e['type'] == 'way' and t.get('barrier') in BARRIER:
            kind = BARRIER[t['barrier']]
            # Iron railings are mapped as fences of a type.
            if kind == 1 and t.get('fence_type') in ('railing', 'bars', 'metal_bars', 'metal'):
                kind = 3
            try:
                height = float(str(t.get('height', '0')).split()[0])
            except ValueError:
                height = 0
            run = []

            def flush():
                if len(run) >= 2:
                    s = simplify(run, 0.25)
                    if sum(math.hypot(s[i + 1][0] - s[i][0], s[i + 1][1] - s[i][1]) for i in range(len(s) - 1)) >= 1.5:
                        b = {'k': kind, 'p': [pt(q) for q in s]}
                        if height > 0:
                            b['h'] = r1(min(height, 6))
                        out['barriers'].append(b)
                run.clear()
            # Walk the line in steps of 6 m or less, keeping what's near a course.
            for i in range(len(line) - 1):
                a, b = line[i], line[i + 1]
                l = math.hypot(b[0] - a[0], b[1] - a[1])
                n = max(1, int(math.ceil(l / 6)))
                for k in range(n + (1 if i == len(line) - 2 else 0)):
                    q = (a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n)
                    if reach(q, REACH_BARRIER):
                        run.append(q)
                    else:
                        flush()
            flush()
            continue

        if e['type'] == 'way' and t.get('leisure') == 'pitch' and ring and reach(p, REACH_PITCH):
            box = obb(ring)
            if box and box[1] >= 4 and box[2] >= 2:
                sport = SPORT.get((t.get('sport') or '').split(';')[0], 0)
                out['pitches'].append([r1(box[0][0]), r1(box[0][1]), r1(box[1]), r1(box[2]), r1(box[3]), sport,
                                       SURFACE.get(t.get('surface', ''), 0 if sport in (2, 3, 5) else 1)])
            continue
        if e['type'] == 'way' and t.get('leisure') == 'playground' and ring and reach(p, REACH_BARRIER):
            out['playgrounds'].append({'p': [pt(q) for q in simplify(ring + [ring[0]], 0.5)[:-1]]})
            continue
        if t.get('leisure') == 'bandstand' and reach(p, REACH_PITCH):
            radius = 5.0
            if ring:
                radius = max(3.0, min(8.0, math.sqrt(abs(area(ring)) / math.pi)))
            out['bandstands'].append([r1(p[0]), r1(p[1]), r1(radius)])
            continue
        if t.get('building') == 'kiosk' and not t.get('shop') and not am:
            if reach(p, REACH_BARRIER):
                out['kiosks'].append(pt(p))
            continue

        # Shops and places to eat and drink: a front on the nearest wall that faces the road.
        kind = SHOP_KIND.get(am) if am in SHOP_KIND else (0 if t.get('shop') and t['shop'] not in ('vacant', 'no') else None)
        if kind is not None:
            label = t.get('name') or t.get('brand') or ''
            if label and reach(p, REACH_SHOP_NODE):
                shops.append((p, kind, shop_names.invent(label, t, UNKNOWN_BRANDS), ring))
            continue

        if not reach(p, REACH_FURNITURE):
            continue
        if hw == 'traffic_signals':
            d, w = street_dir(p)
            if d is not None:
                out['signals'].append([r1(p[0]), r1(p[1]), r1(d), r1(w)])
        elif hw == 'crossing':
            c = t.get('crossing', '')
            marks = t.get('crossing:markings', '')
            if c == 'zebra' or marks.startswith('zebra') or t.get('crossing_ref') == 'zebra':
                k = 0
            elif c == 'traffic_signals' or t.get('crossing:signals') == 'yes':
                k = 1
            elif c in ('marked',) or marks in ('yes', 'lines', 'dashes', 'dots', 'surface'):
                k = 2
            else:
                continue
            d, w = street_dir(p)
            if d is not None:
                out['crossings'].append([r1(p[0]), r1(p[1]), r1(d), r1(w), k])
        elif hw == 'bus_stop':
            out['stops'].append([r1(p[0]), r1(p[1]), 0 if t.get('shelter') == 'no' else 1, name_id(shop_names.STOPS.get(t.get('name'), t.get('name')))])
        elif hw == 'street_lamp':
            out['lamps'].append(pt(p))
        elif am == 'post_box':
            out['postboxes'].append(pt(p))
        elif am == 'bench':
            out['benches'].append(pt(p))
        elif am == 'waste_basket':
            out['bins'].append(pt(p))
        elif am == 'bicycle_parking':
            try:
                cap = int(t.get('capacity', '6'))
            except ValueError:
                cap = 6
            out['bikeParking'].append([r1(p[0]), r1(p[1]), max(2, min(cap, 20))])
        elif am == 'bicycle_rental':
            try:
                cap = int(t.get('capacity', '18'))
            except ValueError:
                cap = 18
            label = (t.get('name') or '').split(',')[0]
            out['hire'].append([r1(p[0]), r1(p[1]), max(6, min(cap, 30)), name_id(label)])
        elif am in ('fountain', 'drinking_water'):
            out['fountains'].append([r1(p[0]), r1(p[1]), 0 if am == 'drinking_water' else 1])
        elif am == 'clock':
            if t.get('support') in (None, 'pole', 'pedestal', 'ground'):
                out['clocks'].append(pt(p))
        elif am == 'telephone':
            red = 1 if re.match(r'^K\d', t.get('booth', '')) or t.get('colour') == 'red' or t.get('listed_status') else 0
            out['phones'].append([r1(p[0]), r1(p[1]), red])
        elif t.get('barrier') == 'bollard':
            out['bollards'].append(pt(p))
        elif t.get('man_made') == 'street_cabinet':
            out['cabinets'].append(pt(p))
        elif t.get('man_made') == 'flagpole':
            out['flagpoles'].append(pt(p))
        elif t.get('historic') in ('memorial', 'statue', 'monument') or t.get('tourism') == 'artwork':
            mem = t.get('memorial', '')
            art = t.get('artwork_type', '')
            if t.get('historic') == 'statue' or mem == 'statue' or art == 'statue':
                k = 0
            elif mem in ('war_memorial', 'obelisk', 'column', 'cross') or t.get('historic') == 'monument' or art in ('obelisk', 'column'):
                k = 1
            elif mem == 'bust' or art == 'bust':
                k = 2
            elif mem in ('stone', 'sculpture') or art in ('sculpture', 'stone', 'installation'):
                k = 3
            elif t.get('historic') == 'memorial' and mem == '' and e['type'] == 'way':
                k = 1
            else:
                continue     # plaques, benches, murals, blue plaques
            out['statues'].append([r1(p[0]), r1(p[1]), k, name_id(t.get('name'))])

    # Park railings. The map has the parks' edges but seldom the railings along them: every named park and garden
    # square gets black iron railings along the stretches of its edge near a course, except where a wall, fence or
    # hedge is mapped there already.
    mapped = Segments(30)
    for e in elements:
        t = e.get('tags') or {}
        if e['type'] == 'way' and t.get('barrier') in BARRIER:
            line = [metres(q['lat'], q['lon']) for q in (e.get('geometry') or []) if q]
            for i in range(len(line) - 1):
                mapped.add(line[i], line[i + 1])
    derived = 0.0
    for name, line in parks:
        run = []

        def flush_run():
            nonlocal derived
            if len(run) >= 2:
                s = simplify(run, 0.25)
                length = sum(math.hypot(s[i + 1][0] - s[i][0], s[i + 1][1] - s[i][1]) for i in range(len(s) - 1))
                if length >= 4:
                    out['barriers'].append({'k': 3, 'p': [pt(q) for q in s]})
                    derived += length
            run.clear()
        for i in range(len(line) - 1):
            a, b = line[i], line[i + 1]
            l = math.hypot(b[0] - a[0], b[1] - a[1])
            n = max(1, int(math.ceil(l / 4)))
            for k in range(n + (1 if i == len(line) - 2 else 0)):
                q = (a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n)
                if reach(q, REACH_BARRIER) and not mapped.nearest(q, 5):
                    run.append(q)
                else:
                    flush_run()
        flush_run()
    print(f'  park railings worked out from park edges: {derived / 1000:.2f} km')

    # Shop fronts: each on the wall it belongs to, sharing a wall without overlapping.
    by_wall = {}
    for p, kind, label, ring in shops:
        road = route.nearest(p, REACH_SHOP_NODE + 5)
        if not road:
            continue
        best = None
        for i in walls.near(p, 16):
            a, b, (bi, ei) = walls.segs[i]
            l = math.hypot(b[0] - a[0], b[1] - a[1])
            if l < 2.2:
                continue
            q = foot(p, a, b)
            d = math.hypot(q[0] - p[0], q[1] - p[1])
            if d > 15:
                continue
            # Outward normal of a counter-clockwise ring (in x east, y south: area > 0), and which way the road is.
            nx, ny = (b[1] - a[1]) / l, -(b[0] - a[0]) / l
            f = route.nearest(q, REACH_SHOP)
            if not f:
                continue
            tx, ty = f[1][0] - q[0], f[1][1] - q[1]
            tl = math.hypot(tx, ty)
            if tl < 0.5 or (nx * tx + ny * ty) / tl < 0.55:
                continue
            # A wall with another building's wall right in front of it isn't a front.
            score = d + (0 if rings[bi] and inside(p, rings[bi]) else 3) + tl * 0.15
            if best is None or score < best[0]:
                best = (score, i, q, l)
        if not best:
            continue
        _, wi, q, l = best
        a = walls.segs[wi][0]
        by_wall.setdefault(wi, []).append((math.hypot(q[0] - a[0], q[1] - a[1]), kind, label))
    for wi, items in by_wall.items():
        a, b, _ = walls.segs[wi]
        l = math.hypot(b[0] - a[0], b[1] - a[1])
        ux, uy = (b[0] - a[0]) / l, (b[1] - a[1]) / l
        nx, ny = uy, -ux
        items.sort()
        room = l - 0.6
        keep = items[:max(1, int(room / 2.6))]
        width = min(7.0 if len(keep) == 1 else 6.0, room / len(keep))
        if width < 2.2:
            continue
        # Each centred on its own spot, then pushed along so none overlap and all stay on the wall.
        starts = [max(0.3, t - width / 2) for t, _, _ in keep]
        for i in range(1, len(starts)):
            starts[i] = max(starts[i], starts[i - 1] + width)
        over = starts[-1] + width - (l - 0.3)
        if over > 0:
            starts[-1] -= over
            for i in range(len(starts) - 2, -1, -1):
                starts[i] = min(starts[i], starts[i + 1] - width)
        for s, (t, kind, label) in zip(starts, keep):
            c = (a[0] + ux * (s + width / 2), a[1] + uy * (s + width / 2))
            out['shops'].append([r1(c[0]), r1(c[1]), r1(math.degrees(math.atan2(ny, nx))), r1(width - 0.3), kind, name_id(label)])

    out['names'] = names
    out['barriers'] = clear_streets(out['barriers'] + added_barriers(), city)
    return out


def main():
    if '--clear' in sys.argv:
        return clear_file()
    lines_by_name, city = courses()
    lines = list(lines_by_name.values())
    for name, line in lines_by_name.items():
        length = sum(math.hypot(line[i + 1][0] - line[i][0], line[i + 1][1] - line[i][1]) for i in range(len(line) - 1))
        print(f'course {name}: {len(line)} points, {length / 1000:.2f} km')
    elements = load(lines, refetch='--refetch' in sys.argv, offline='--stats' in sys.argv)
    print(f'{len(elements)} OpenStreetMap elements')
    parks = park_edges(lines, refetch='--refetch' in sys.argv, offline='--stats' in sys.argv)
    out = build(elements, lines, city, parks)
    for k, v in out.items():
        print(f'  {k}: {len(v)}')
    if UNKNOWN_BRANDS:
        # A brand's real name never goes over a door (AGENTS.md, "Rules for content"): give each an invented name in
        # shop_names.py (or, for a pub whose brand tag is only its owner's, keep its own in KEEP) and run again.
        sys.exit(f'brands with no invented name yet (add them to shop_names.py): {sorted(UNKNOWN_BRANDS)}')
    if '--stats' in sys.argv:
        return
    doc = {'v': 1, 'origin': [LAT0, LON0], 'attribution': '© OpenStreetMap contributors (ODbL)'}
    doc.update(out)
    with open(OUT, 'w') as f:
        json.dump(doc, f, separators=(',', ':'), ensure_ascii=False)
    print(f'wrote {OUT} ({os.path.getsize(OUT) / 1024:.0f} KB)')


if __name__ == '__main__':
    main()
