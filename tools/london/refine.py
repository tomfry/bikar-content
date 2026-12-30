#!/usr/bin/env python3
"""Refines Cities/London/london.json from OpenStreetMap layers fetched by fetch.py (tools/london/cache).

    python3 tools/london/fetch.py          # once, or to refresh the cache
    python3 tools/london/refine.py [--area richmond] [--dry] [--steps trees,landuse,frontages,additions,backdrop]

Works on one area's city file (areas.py): london.json, or an area of its own such as Richmond Park's, which
course.py starts as an empty city round its course and this fills.

London's city file starts from a base layer (the "first build" below), whose own script isn't in the repository: it has
no railway, few trees and no gardens, some badly merged footprints, and a few buildings across streets. This adds and
repairs those, in place, and can be run again: every step either owns its key outright (rails, platforms, gardens,
paved) or is idempotent (trees are deduped, buildings are only ever dropped or classified). `--steps` runs only the
steps it names (rails, trees, landuse, buildings, frontages, additions, backdrop) on the file as it stands; the heights
and the trim always follow.

  rails      every surface railway line with its height above the ground at each point: viaducts and bridges 7 m
             up (another 5 m per extra layer), embankments 4.5 m, the rest joined to them at a railway's gradient.
  platforms  station platforms (rings) with the height of the tracks beside them.
  trees      every tree: the boroughs' surveyed trees with their species (the GLA's public realm trees), the map's
             own trees, and a tree under every crown the Environment Agency's LIDAR saw that has no trunk yet
             (canopy.py), each with its height, its crown's reach and its kind. Without the LIDAR: every mapped
             tree, plus woods and scrub filled and tree rows planted, kept off paths, water and pitches.
  greens     gardens, grass, pitches, allotments, woods added to the parks already there: a park mapped as a relation
             (Regent's Park) whole, less the holes in it (its zoo), and clipped to the box.
  gardens    residential land (back gardens are grass), paved land (industrial, commercial, schools, parking).
  heights    each building's walls as high as the LIDAR survey found its roof (heights.py), where it can be trusted.
             A podium its own towers stand on keeps its mapped height: the survey sees the towers.
  frontages  the buildings beside a course that the steps above lost, whole.
  additions  what the map or its cache hasn't got (additions.json): a site newer than they are, or still being built.
  backdrop   the buildings beyond the frontages, out to where the streets stop, as plain blocks (backdrop.py).
  buildings  duplicates and parts that overlap a wall dropped or lifted onto their base; buildings a street runs
             through, or that stand under a viaduct, dropped; houses and terraces (k 1: walls to the eaves, a
             pitched roof) and churches (k 2) marked from OSM building types where those were fetched.

Data © OpenStreetMap contributors (ODbL). Contains public sector information licensed under the Open Government
Licence v3.0 (Environment Agency LIDAR; Greater London Authority tree data)."""
import heapq, json, math, os, random, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # its neighbours, under python3 -I too
import areas
import mapjson  # tools/mapjson.py (areas.py finds it)
import looks

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
OUT = areas.path('city')
CACHE = areas.cache()

J = json.load(open(OUT))
# The heights step's changes are undone on the way in (each building keeps what the map said in `o`), so every other
# step sees the mapped buildings and decides the same way on every run; main applies the survey again at the end.
for _b in J['buildings']:
    if 'o' in _b:
        _b['h'], _b['r'] = _b.pop('o')
# What the first build made, kept in the cache the first time this runs, so the steps that add to a list add to that.
_base_path = os.path.join(CACHE, 'london.base.json' if areas.NAME == 'london' else areas.NAME + '.base.json')
if not os.path.exists(_base_path):
    os.makedirs(CACHE, exist_ok=True)
    open(_base_path, 'w').write(json.dumps(J))
BASE = json.load(open(_base_path))
STEPS = None                # --steps: only these (None: all of them)
for _i, _a in enumerate(sys.argv):
    if _a == '--steps' and _i + 1 < len(sys.argv):
        STEPS = set(sys.argv[_i + 1].split(','))
MAX_TREES = 200_000         # the map format's limit (Packages/BikarCore/Sources/BikarCore/Maps/MapValidation.swift cityTrees)


LATER = areas.get('later')  # courses the first build doesn't cover: corridor_step brings their streets, buildings and water


def course_lines(later=None):
    """The area's courses as lines in metres. By default the ones the first build covers (in London the London Loop from
    the data and the Clapham Common Loop from map.json; an area of its own has none); `later=True` the others;
    `later='all'` every course."""
    R = areas.routes()
    first = ([[tuple(p) for p in J['route']]] + [R[k] for k in areas.get('first')]) if areas.get('first') else []
    more = [R[k] + R[k][:1] for k in LATER if k in R]
    return more if later is True else (first + more if later == 'all' else first)
LAT0, LON0 = J['origin']
KX = math.cos(math.radians(LAT0)) * 111320
BOX_LO = (J['box'][0], J['box'][1])
BOX_SIZE = J['box'][2]


def xy(p):
    return ((p['lon'] - LON0) * KX, (LAT0 - p['lat']) * 110574)


def load(name):
    path = os.path.join(CACHE, name + '.json')
    if not os.path.exists(path):
        print(f'(no {name}.json in the cache: run fetch.py {name})')
        return None
    return json.load(open(path))


def in_box(p, margin=0):
    return (BOX_LO[0] - margin <= p[0] <= BOX_LO[0] + BOX_SIZE + margin and
            BOX_LO[1] - margin <= p[1] <= BOX_LO[1] + BOX_SIZE + margin)


# ---------------------------------------------------------------- geometry

def area(r):
    return sum(r[i][0] * r[(i + 1) % len(r)][1] - r[(i + 1) % len(r)][0] * r[i][1] for i in range(len(r))) / 2


def centroid(r):
    a = area(r)
    if abs(a) < 1e-6:
        return (sum(p[0] for p in r) / len(r), sum(p[1] for p in r) / len(r))
    cx = cy = 0
    for i in range(len(r)):
        x1, y1 = r[i]
        x2, y2 = r[(i + 1) % len(r)]
        f = x1 * y2 - x2 * y1
        cx += (x1 + x2) * f
        cy += (y1 + y2) * f
    return (cx / (6 * a), cy / (6 * a))


def inside(p, r):
    x, y = p
    c = False
    n = len(r)
    for i in range(n):
        x1, y1 = r[i]
        x2, y2 = r[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            c = not c
    return c


def seg_dist(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L))
    return math.hypot(p[0] - a[0] - dx * t, p[1] - a[1] - dy * t)


def bbox(r):
    xs = [p[0] for p in r]
    ys = [p[1] for p in r]
    return (min(xs), min(ys), max(xs), max(ys))


def ring_of(e):
    """A closed way's ring (without the repeated last point), or None."""
    g = e.get('geometry')
    if not g or len(g) < 4 or (g[0]['lat'], g[0]['lon']) != (g[-1]['lat'], g[-1]['lon']):
        return None
    return [xy(p) for p in g[:-1]]


RELATIONS = {}              # by id: the relations the cache has whole, filled the first time one is asked for


def rings_of_relation(e):
    """A relation's outer rings, each with its holes cut out of it. Where the layer lists the relation without its
    members, they come from the fabric tiles' relation files."""
    if 'members' not in e:
        if not RELATIONS:
            RELATIONS.update({f['id']: f for f in fabric() if f['type'] == 'relation' and f.get('members')})
        e = RELATIONS.get(e['id'], e)
    holes = stitched(e, 'inner')
    return [with_holes(r, [h for h in holes if inside(h[0], r) and inside(centroid(h), r)]) for r in stitched(e, 'outer')]


def with_holes(ring, holes):
    """One ring round an area with holes in it: out to each hole along a line, round it, and back along the same line,
    so a point in a hole is outside the ring by the even-odd rule every reader of the city file uses."""
    ring = list(ring)
    for h in sorted(holes, key=lambda h: -max(p[0] for p in h)):
        i, j = min(((i, j) for i in range(len(ring)) for j in range(len(h))), key=lambda k: math.dist(ring[k[0]], h[k[1]]))
        ring = ring[:i + 1] + h[j:] + h[:j + 1] + ring[i:]
    return ring


def clipped(ring):
    """The part of a ring inside the box."""
    x0, y0, x1, y1 = BOX_LO[0], BOX_LO[1], BOX_LO[0] + BOX_SIZE, BOX_LO[1] + BOX_SIZE
    for o, n in (((x0, y0), (1, 0)), ((x0, y0), (0, 1)), ((x1, y1), (-1, 0)), ((x1, y1), (0, -1))):
        ring = clip_half(ring, o, n) if ring else ring
    return ring


def cover(ring, test, least=0.5, across=40):
    """The share of a ring's area where `test` holds, sampled on a grid."""
    bb = bbox(ring)
    step = max((bb[2] - bb[0]) / across, (bb[3] - bb[1]) / across, least)
    n = hit = 0
    y = bb[1] + step / 2
    while y < bb[3]:
        x = bb[0] + step / 2
        while x < bb[2]:
            if inside((x, y), ring):
                n += 1
                hit += bool(test((x, y)))
            x += step
        y += step
    return hit / max(n, 1)


class Grid:
    """Items bucketed by bounding box, for 'what's near this point'."""

    def __init__(self, cell=40):
        self.cell = cell
        self.b = collections.defaultdict(list)

    def add(self, item, box):
        c = self.cell
        for gx in range(int(box[0] // c), int(box[2] // c) + 1):
            for gy in range(int(box[1] // c), int(box[3] // c) + 1):
                self.b[(gx, gy)].append(item)

    def near(self, p, r=0):
        c = self.cell
        seen = set()
        for gx in range(int((p[0] - r) // c), int((p[0] + r) // c) + 1):
            for gy in range(int((p[1] - r) // c), int((p[1] + r) // c) + 1):
                for it in self.b.get((gx, gy), ()):
                    if id(it) not in seen:
                        seen.add(id(it))
                        yield it


def r1(v):
    return round(v, 1)


# ---------------------------------------------------------------- indexes over the existing data

def street_index(min_w=0.0):
    g = Grid(30)
    for s in J['streets']:
        if s['w'] < min_w:
            continue
        for a, b in zip(s['p'], s['p'][1:]):
            g.add((a, b, s['w']), (min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])))
    return g


def near_street(gi, p, extra):
    """Whether p is on a street (within its half width plus `extra`)."""
    for a, b, w in gi.near(p, 12):
        if seg_dist(p, a, b) < w + extra:
            return True
    return False


def poly_index(rings, cell=60):
    g = Grid(cell)
    for r in rings:
        g.add(r, bbox(r))
    return g


def in_any(gi, p):
    for r in gi.near(p):
        bb = bbox(r)
        if bb[0] <= p[0] <= bb[2] and bb[1] <= p[1] <= bb[3] and inside(p, r):
            return True
    return False


# ---------------------------------------------------------------- rails

GRADE = 0.012          # a main line's gradient onto and off its viaducts


def rails_step(R):
    lines = []
    for e in R['elements']:
        if e['type'] != 'way' or 'geometry' not in e:
            continue
        t = e.get('tags', {})
        if t.get('railway') not in ('rail', 'light_rail', 'narrow_gauge', 'preserved'):
            continue
        if t.get('tunnel') in ('yes', 'building_passage', 'culvert') or t.get('location') == 'underground':
            continue
        try:
            layer = int(t.get('layer', '0'))
        except ValueError:
            layer = 0
        if layer < 0:
            continue
        bridge = t.get('bridge') not in (None, 'no')
        emb = t.get('embankment') == 'yes'
        target = (7.0 + 5.0 * max(layer - 1, 0)) if bridge else (4.5 if emb else 0.0)
        pts = [xy(p) for p in e['geometry']]
        # Keep the parts inside the box.
        run = []
        for p in pts:
            if in_box(p, -5):
                run.append(p)
            else:
                if len(run) >= 2:
                    lines.append(dict(pts=run, target=target, bridge=bridge, service=bool(t.get('service'))))
                run = []
        if len(run) >= 2:
            lines.append(dict(pts=run, target=target, bridge=bridge, service=bool(t.get('service'))))

    # Densify to 12 m so the ramps between levels have points to live on.
    for ln in lines:
        out = [ln['pts'][0]]
        for a, b in zip(ln['pts'], ln['pts'][1:]):
            L = math.dist(a, b)
            n = max(1, int(math.ceil(L / 12)))
            for k in range(1, n + 1):
                out.append((a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n))
        ln['pts'] = out

    # A graph on shared points (OSM ways meet at shared nodes, so their coordinates match exactly).
    def key(p):
        return (round(p[0], 2), round(p[1], 2))
    target = {}
    nbrs = collections.defaultdict(list)
    for ln in lines:
        ks = [key(p) for p in ln['pts']]
        ln['keys'] = ks
        for k in ks:
            target[k] = max(target.get(k, -1e9), ln['target'])
        for a, b, pa, pb in zip(ks, ks[1:], ln['pts'], ln['pts'][1:]):
            d = math.dist(pa, pb)
            nbrs[a].append((b, d))
            nbrs[b].append((a, d))
    # Each point at least as high as its own tagging, and no more than a gradient below a higher neighbour.
    rise = dict(target)
    heap = [(-v, k) for k, v in rise.items()]
    heapq.heapify(heap)
    while heap:
        v, k = heapq.heappop(heap)
        v = -v
        if v < rise[k]:
            continue
        for nb, d in nbrs[k]:
            c = v - GRADE * d
            if c > rise[nb] + 1e-3:
                rise[nb] = c
                heapq.heappush(heap, (-c, nb))

    out = []
    for ln in lines:
        out.append({'p': [[r1(p[0]), r1(p[1])] for p in ln['pts']],
                    'z': [r1(max(rise[k], 0.0)) for k in ln['keys']],
                    'b': 1 if ln['bridge'] else 0,
                    's': 1 if ln['service'] else 0})
    J['rails'] = out
    up = sum(1 for ln in out for z in ln['z'] if z > 3)
    total = sum(len(ln['z']) for ln in out)
    length = sum(math.dist(a, b) for ln in out for a, b in zip(ln['p'], ln['p'][1:]))
    print(f'rails: {len(out)} lines, {length / 1000:.1f} km of track, {100 * up / max(total, 1):.0f}% raised')

    # Platforms: rings beside the tracks, at their height.
    pidx = Grid(30)
    for ln in out:
        for p, z in zip(ln['p'], ln['z']):
            pidx.add((p, z), (p[0], p[1], p[0], p[1]))
    plats = []
    for e in R['elements']:
        t = e.get('tags', {})
        if e['type'] != 'way' or t.get('railway') != 'platform' or t.get('tunnel') == 'yes':
            continue
        if t.get('location') == 'underground' or t.get('level', '0').startswith('-') or t.get('layer', '0').startswith('-'):
            continue
        ring = ring_of(e)
        if not ring or not all(in_box(p) for p in ring):
            continue
        c = centroid(ring)
        best = (1e9, 0.0)
        for p, z in pidx.near(c, 30):
            d = math.dist(p, c)
            if d < best[0]:
                best = (d, z)
        if best[0] > 30:
            continue
        plats.append({'p': [[r1(p[0]), r1(p[1])] for p in ring], 'z': r1(best[1]), 'c': 1 if t.get('covered') == 'yes' else 0})
    J['platforms'] = plats
    print(f'platforms: {len(plats)}')


# ---------------------------------------------------------------- trees: kinds and sizes

TREE_KINDS = ['plane', 'broadleaf', 'ornamental', 'columnar', 'birch', 'conifer', 'heavy broadleaf', 'willow']
GENUS_KIND = {'Platanus': 0, 'Populus': 3, 'Betula': 4, 'Salix': 7}
GENUS_KIND.update({g: 2 for g in ('Prunus Malus Pyrus Crataegus Sorbus Amelanchier Magnolia Cercis Laburnum Ilex Ligustrum '
                                  'Cotoneaster Sambucus Syringa Photinia Laurus Arbutus Koelreuteria Lagerstroemia Olea Ficus '
                                  'Cornus Mespilus Cydonia Euonymus Viburnum Tamarix Acacia Albizia').split()})
GENUS_KIND.update({g: 5 for g in ('Pinus Cedrus Cupressus Cuprocyparis Cupressocyparis Chamaecyparis Taxus Picea Abies Larix '
                                  'Sequoia Sequoiadendron Metasequoia Taxodium Thuja Juniperus Araucaria Pseudotsuga Tsuga').split()})
GENUS_KIND.update({g: 6 for g in 'Quercus Aesculus Fagus Castanea'.split()})
# By kind: a usual height, and how far the crown reaches for its height.
KIND_HEIGHT = [18, 11, 5, 14, 9, 10, 14, 9]
KIND_REACH = [0.38, 0.33, 0.40, 0.14, 0.25, 0.22, 0.40, 0.50]


def load_list(name):
    path = os.path.join(CACHE, name + '.json')
    if not os.path.exists(path):
        print(f'(no {name}.json in the cache: run canopy.py)')
        return None
    return json.load(open(path))


def canopy_merge(trees, have, crowns, plant, streets, buildings, water, canopy_at):
    """Gives each trunk the height and spread of the crown the LIDAR saw over it, and plants a tree under every crown
    that has no trunk (parks the boroughs don't survey, back gardens, railway banks). Returns how many it planted."""
    tops = Grid(10)
    for c in crowns:
        c.append(0)                                # how many trunks stand under it
        tops.add(c, (c[0], c[1], c[0], c[1]))
    # Each trunk's crown: the nearest top within the crown's own reach (a survey's positions are a few metres out).
    under = {}
    for t in trees:
        best, bd = None, 1e9
        for c in tops.near(t, 16):
            d = math.dist(c[:2], t[:2])
            if d <= max(c[3], 3.0) + 2.0 and d < bd:
                best, bd = c, d
        if best is not None:
            best[4] += 1
            under[id(t)] = best
    # The survey is flown in winter: how much narrower a bare crown reads than the spread the boroughs measured.
    ratios = sorted(t[3] / under[id(t)][3] for t in trees if id(t) in under and t[3] > 0 and under[id(t)][4] == 1 and under[id(t)][3] >= 1.5)
    grow = min(max(ratios[len(ratios) // 2], 1.0), 1.8) if len(ratios) > 200 else 1.25
    print(f'canopy: {len(crowns)} crowns; {len(under)} of {len(trees)} trunks stand under one; crowns in leaf are {grow:.2f} times the winter reading ({len(ratios)} pairs)')
    for t in trees:
        c = under.get(id(t))
        if c is None:
            # No crown of its own in the canopy survey, which misses a good half of the street trees (bare thin
            # crowns over a road). The borough's own measurements stand; failing those, the canopy at the trunk (it
            # stands under a bigger neighbour's flank); failing that, a youngish tree of its kind.
            if t[2] <= 0:
                seen = canopy_at.get(id(t), 0)
                t[2] = seen if seen >= 3 else -0.6
            continue
        t[2] = c[2]
        if c[4] == 1 and t[3] <= 0:
            t[3] = c[3] * grow
        elif c[4] > 1 and t[3] <= 0:
            t[3] = -1                              # several trunks under one canopy: each sized by its kind
    planted = 0
    for c in crowns:
        if c[4] or c[2] < 4.0 or c[2] > 38.0:      # hedges; and cranes and masts the survey took for trees
            continue
        p = (c[0], c[1])
        if in_any(buildings, p) or in_any(water, p):
            continue
        # A top over the carriageway is a street tree leaning out: its trunk is at the kerb.
        for a, b, w in streets.near(p, 12):
            d = seg_dist(p, a, b)
            if d < w - 1.0:
                ab = (b[0] - a[0], b[1] - a[1])
                L2 = ab[0] ** 2 + ab[1] ** 2 or 1e-9
                u = min(max(((p[0] - a[0]) * ab[0] + (p[1] - a[1]) * ab[1]) / L2, 0), 1)
                foot = (a[0] + ab[0] * u, a[1] + ab[1] * u)
                n = (p[0] - foot[0], p[1] - foot[1])
                nl = math.hypot(*n)
                if nl < 0.3:
                    n, nl = (-ab[1], ab[0]), math.sqrt(L2)
                p = (foot[0] + n[0] / nl * (w + 0.6), foot[1] + n[1] / nl * (w + 0.6))
                break
        if in_any(buildings, p) or not in_box(p):
            continue
        if plant(p, max(2.5, c[3] * 0.6), h=c[2], r=c[3] * grow):
            planted += 1
    return planted


def finish_tree(t, measured, wild=False):
    """Settles a tree's kind, and its height and crown radius where nothing measured them. `wild`: it stands in open
    parkland (Richmond Park), where a big tree nobody surveyed is an old oak, not a London plane."""
    x, y, h, r, kind, genus = t
    jitter = 0.85 + ((int(x * 7919 + y * 104729) * 2654435761) % 1000) / 1000 * 0.3
    if kind is None:
        kind = GENUS_KIND.get(genus)
    if kind is None and wild and not genus:
        roll = (int(x * 7919 + y * 104729) * 2654435761) % 100
        kind = 6 if h >= 12 or h <= 0 else (4 if roll < 25 else (2 if h < 7 else 1))   # oak; birch, hawthorn, other
    if kind is None:
        if genus:
            kind = 1
        elif not measured or h <= 0:
            kind = 0                               # nothing known: a plane, the game's usual street tree
        else:
            kind = 0 if (h >= 16 and (r >= 4.5 or r < 0)) else (2 if h < 7 else 1)
    if not measured and h <= 0:
        t[2:5] = [0.0, 0.0, kind]                  # no survey: the game picks a size
        del t[5]
        return
    if h <= 0:
        h = KIND_HEIGHT[kind] * jitter * (-h if h < 0 else 1)     # a negative height is a share of the usual one
    if r <= 0:
        r = h * KIND_REACH[kind] * jitter
    # A narrow crown on a tall broadleaf is a fastigiate tree if it's a kind planted as one (a street pear, an upright
    # hornbeam). On any other it's a crown the survey split from its neighbours': the tree keeps its kind, and at
    # least most of its kind's usual reach.
    if kind in (1, 2) and h >= 8 and r < 0.16 * h:
        if genus in ('Carpinus', 'Pyrus'):
            kind = 3
        else:
            r = 0.7 * KIND_REACH[kind] * h
    t[2:5] = [min(max(h, 2.5), 42.0), min(max(r, 0.8), 14.0), kind]
    del t[5]


# ---------------------------------------------------------------- trees, greens, gardens

def trees_step(A):
    rnd = random.Random(1909)
    streets = street_index()
    buildings = poly_index([b['p'] for b in J['buildings']])
    water = poly_index([l['p'] for l in J['lakes']] + J['thames'])
    no_trees = []
    woods, scrub, rows = [], [], []
    greens_new, greens_whole = [], []
    for e in A['elements']:
        t = e.get('tags', {})
        rings = []
        if e['type'] == 'way':
            r = ring_of(e)
            if r:
                rings = [r]
        elif e['type'] == 'relation':
            rings = rings_of_relation(e)
        nat, lu, le = t.get('natural'), t.get('landuse'), t.get('leisure')
        if e['type'] == 'way' and nat == 'tree_row' and 'geometry' in e:
            rows.append([xy(p) for p in e['geometry']])
            continue
        green = (le in ('garden', 'pitch', 'park', 'common', 'nature_reserve') or nat in ('wood', 'scrub') or
                 lu in ('forest', 'grass', 'allotments', 'cemetery', 'meadow', 'recreation_ground', 'village_green'))
        for r in rings:
            if not all(in_box(p) for p in r):
                if green and any(in_box(p) for p in r):
                    greens_whole.append(clipped(r))
                continue
            if green:
                (greens_whole if e['type'] == 'relation' else greens_new).append(r)
            if nat == 'wood' or lu == 'forest':
                woods.append(r)
            elif nat == 'scrub':
                scrub.append(r)
            if le in ('pitch', 'track', 'playground') or nat == 'water':
                no_trees.append(r)
    blocked = poly_index(no_trees)

    def free(p, path_margin):
        return (not near_street(streets, p, path_margin) and not in_any(buildings, p) and
                not in_any(water, p) and not in_any(blocked, p))

    base = [tuple(t[:2]) for t in BASE['trees']]
    J.pop('treesBase', None)
    gla, crowns = load_list('gla-trees'), load_list('canopy-trees')
    have = Grid(10)
    # A tree is [x, y, height, crown radius, kind]; height 0 until something measures it.
    trees = []

    def plant(p, spacing, genus='', h=0.0, r=0.0, kind=None):
        for q in have.near(p, spacing):
            if math.dist(q[:2], p) < spacing:
                return None
        t = [p[0], p[1], h, r, kind, genus]
        have.add(t, (p[0], p[1], p[0], p[1]))
        trees.append(t)
        return t

    # Trunks, best position first: the boroughs' own survey, then the map's trees, then what the first build had.
    # Open ground in front of a landmark, as it is in life: (lat, lon) of its middle, then metres east and south to the
    # far end of the clearing, and its half width. The Albert Memorial's steps run down to Kensington Gore.
    clearings = [((51.502372, -0.177697), (0, 95), 30)]
    cleared = [(xy({'lat': c[0], 'lon': c[1]}), d, hw) for c, d, hw in clearings]

    def in_clearing(p):
        for a, d, hw in cleared:
            if seg_dist(p, a, (a[0] + d[0], a[1] + d[1])) < hw:
                return True
        return False

    surveyed = 0
    canopy_at = {}                                 # by trunk: the canopy the LIDAR saw right there
    for x, y, genus, h, spread, land, canopy in gla or []:
        if not in_any(buildings, (x, y)) and not in_any(water, (x, y)):
            t = plant((x, y), 1.5, genus, h, spread / 2)
            if t:
                canopy_at[id(t)] = canopy
                surveyed += 1
    mapped = 0
    for e in A['elements']:
        t = e.get('tags', {})
        if e['type'] == 'node' and t.get('natural') == 'tree':
            p = xy(e)
            genus = t.get('genus') or (t.get('species') or t.get('taxon') or '').split(' ')[0]
            kind = 5 if t.get('leaf_type') == 'needleleaved' and not genus else None
            if in_box(p) and not in_any(buildings, p) and plant(p, 3.0, genus.capitalize(), kind=kind):
                mapped += 1
    kept_base = sum(1 for p in base if plant(p, 3.0))

    def fill(rings, spacing, margin):
        n = 0
        for r in rings:
            bb = bbox(r)
            y = bb[1] + rnd.random() * spacing
            while y < bb[3]:
                x = bb[0] + rnd.random() * spacing
                while x < bb[2]:
                    p = (x + (rnd.random() - 0.5) * spacing * 0.8, y + (rnd.random() - 0.5) * spacing * 0.8)
                    if inside(p, r) and free(p, margin) and plant(p, spacing * 0.6):
                        n += 1
                    x += spacing
                y += spacing
        return n

    w = s = rowed = seen = 0
    if crowns is None:
        # No canopy survey: woods and scrub filled, tree rows planted, as the map draws them.
        w = fill(woods, 8.5, 1.8)
        s = fill(scrub, 12.0, 1.5)
        for line in rows:
            for a, b in zip(line, line[1:]):
                L = math.dist(a, b)
                for k in range(int(L // 8) + 1):
                    p = (a[0] + (b[0] - a[0]) * k * 8 / max(L, 1e-6), a[1] + (b[1] - a[1]) * k * 8 / max(L, 1e-6))
                    if in_box(p) and free(p, 1.2) and plant(p, 4.0):
                        rowed += 1
    else:
        seen = canopy_merge(trees, have, crowns, plant, streets, buildings, water, canopy_at)
    park = poly_index(J['parkland'], 400) if J.get('parkland') else None
    for t in trees:
        finish_tree(t, measured=crowns is not None, wild=bool(park) and in_any(park, (t[0], t[1])))
    # The map format allows 200,000 trees: all of them within reach of a course, and an even share of the rest.
    routes = Grid(60)
    for line in course_lines('all'):
        for a, b in zip(line, line[1:]):
            routes.add((a, b), (min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])))
    def reach(p):
        best = 1e9
        for a, b in routes.near(p, 300):
            best = min(best, seg_dist(p, a, b))
        return best
    near = [p for p in trees if reach(p) < 300]
    far = [p for p in trees if reach(p) >= 300]
    room = max(MAX_TREES - len(near), 0)
    if len(far) > room:
        # Over the limit: the far trees nearest a course stay, and the cut falls on the box's far edges. Distances to the
        # courses on a 50 m grid, spread from the courses' cells.
        cell = 50.0
        dist = {}
        frontier = []
        for line in course_lines('all'):
            for a, b in zip(line, line[1:]):
                for k in range(int(math.dist(a, b) // cell) + 1):
                    t = k * cell / max(math.dist(a, b), 1e-6)
                    c = (int((a[0] + (b[0] - a[0]) * t) // cell), int((a[1] + (b[1] - a[1]) * t) // cell))
                    if c not in dist:
                        dist[c] = 0
                        frontier.append(c)
        while frontier:
            nxt = []
            for c in frontier:
                for d in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    q = (c[0] + d[0], c[1] + d[1])
                    if q not in dist and abs(q[0] * cell - BOX_LO[0] - BOX_SIZE / 2) < BOX_SIZE and abs(q[1] * cell - BOX_LO[1] - BOX_SIZE / 2) < BOX_SIZE:
                        dist[q] = dist[c] + 1
                        nxt.append(q)
            frontier = nxt
        far.sort(key=lambda p: (dist.get((int(p[0] // cell), int(p[1] // cell)), 1 << 20), (int(p[0] * 7919 + p[1] * 104729) * 2654435761) % 4294967296))
        far = far[:room]
    kept = near + far
    kept = [t for t in kept if not in_clearing(t)]
    J['trees'] = [[r1(t[0]), r1(t[1]), r1(t[2]), r1(t[3]), t[4]] for t in kept]
    kinds = collections.Counter(t[4] for t in kept)
    print(f'trees: {len(kept)} kept of {len(trees)} ({len(base)} before; {surveyed} surveyed by the boroughs, {mapped} mapped, '
          f'{kept_base} of the first build\'s, {seen} seen only from the air, {w} in woods, {s} in scrub, {rowed} in rows; '
          f'{len(near)} within 300 m of a course)')
    print('trees by kind: ' + ', '.join(f'{TREE_KINDS[k]} {kinds[k]}' for k in sorted(kinds)))

    # Greens: what isn't already inside a green. A small one is if its middle is; a park mapped as a relation, or a big
    # one, only if nearly all of it is (Regent's Park holds dozens of small lawns, one of them at its middle), the
    # biggest first.
    old = BASE['greens']
    J.pop('greensBase', None)
    gidx = poly_index([g['p'] for g in old])
    added = []
    for r in greens_new:
        c = centroid(r)
        if in_any(gidx, c):
            if abs(area(r)) > 20000:
                greens_whole.append(r)
            continue
        added.append({'p': [[r1(p[0]), r1(p[1])] for p in r]})
    all_greens = poly_index([g['p'] for g in old + added], 200)
    whole = 0
    for r in sorted(greens_whole, key=lambda r: -abs(area(r))):
        if len(r) < 3 or abs(area(r)) < 100 or cover(r, lambda p: in_any(all_greens, p)) >= 0.9:
            continue
        g = {'p': [[r1(p[0]), r1(p[1])] for p in r]}
        added.append(g)
        all_greens.add(g['p'], bbox(g['p']))
        whole += 1
    J['greens'] = old + added
    print(f'greens: {len(old)} + {len(added)} ({whole} of them parks mapped as relations, or over smaller greens)')


def parks_check():
    """Says which named parks over 5 ha the city file leaves mostly bare: a hole in the greens shows as paving."""
    greens = poly_index([g['p'] for g in J['greens']], 200)
    water = poly_index([l['p'] for l in J['lakes']] + J['thames'], 200)
    lines = Grid(200)
    for line in course_lines('all'):
        for a, b in zip(line, line[1:]):
            lines.add((a, b), (min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])))
    for e in fabric():
        t = e.get('tags', {})
        if t.get('leisure') not in ('park', 'common') or not t.get('name'):
            continue
        for r in ([ring_of(e)] if e['type'] == 'way' else rings_of_relation(e)):
            if not r or abs(area(r)) < 50_000 or not all(in_box(p) for p in r):
                continue
            if not any(seg_dist(p, a, b) < 400 for p in r[::4] for a, b in lines.near(p, 400)):
                continue
            green = cover(r, lambda p: in_any(greens, p) or in_any(water, p))
            if green < 0.8:
                print(f'WARNING: {t["name"]} ({abs(area(r)) / 1e4:.0f} ha) is only {100 * green:.0f}% green in the city file')


def landuse_step(L):
    resid, paved = [], []
    for e in L['elements']:
        t = e.get('tags', {})
        rings = [ring_of(e)] if e['type'] == 'way' else rings_of_relation(e)
        for r in rings:
            if not r or len(r) < 3:
                continue
            if not any(in_box(p) for p in r):
                continue
            rr = [[r1(p[0]), r1(p[1])] for p in r]
            if t.get('landuse') == 'residential':
                resid.append(rr)
            else:
                paved.append(rr)
    J['gardens'] = resid
    J['paved'] = paved
    print(f'land: {len(resid)} residential (gardens behind the houses), {len(paved)} paved')


# ---------------------------------------------------------------- buildings

def add_missing_buildings(A):
    """Every OSM building within 60 m of a course that the first build left out (it missed some whole stretches of
    Queenstown Road), with a height and style from its tags."""
    B = J['buildings']
    routes = Grid(60)
    for line in course_lines():
        for a, b in zip(line, line[1:]):
            routes.add((a, b), (min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])))
    have = Grid(40)
    for b in B:
        have.add(b['p'], bbox(b['p']))
    added = 0
    for e in A['elements']:
        t = e.get('tags', {})
        if e['type'] != 'way' or 'building' not in t or t.get('building') in ('no', 'roof', 'construction'):
            continue
        if t.get('location') == 'underground' or t.get('layer', '0').startswith('-') or t.get('building:part'):
            continue
        r = ring_of(e)
        if not r or abs(area(r)) < 12 or not all(in_box(p) for p in r):
            continue
        c = centroid(r)
        if min((seg_dist(c, a, b) for a, b in routes.near(c, 70)), default=1e9) > 60:
            continue
        # Already there (the same footprint, or a merged block that covers it)?
        if any(inside(c, o) or inside(o[0], r) for o in have.near(c, 30) if bbox(o)[0] - 1 <= c[0] <= bbox(o)[2] + 1 or True):
            continue
        kind = t['building']
        try:
            lv = float(t.get('building:levels'))
        except (TypeError, ValueError):
            lv = None
        try:
            h = float(t.get('height', '').split()[0])
        except (ValueError, IndexError):
            h = None
        style = 1
        if kind in ('apartments', 'residential') and (lv or 0) >= 6:
            style = 8
        elif kind in ('commercial', 'retail', 'office', 'supermarket', 'hotel'):
            style = 4
        elif kind in ('industrial', 'warehouse', 'garage', 'garages', 'shed', 'service'):
            style = 6
        elif kind in ('church', 'chapel'):
            style = 5
        elif kind == 'train_station':
            style = 7
        if h is None:
            h = (lv * 3.2 + 1) if lv else {6: 7.0, 4: 12.0, 8: 22.0}.get(style, 12.0 if kind not in ('house', 'terrace', 'semidetached_house') else 9.6)
        nb = {'p': [[r1(p[0]), r1(p[1])] for p in r], 'h': r1(h), 's': style, 'r': 0}
        if t.get('name'):
            nb['n'] = t['name']
        B.append(nb)
        have.add(nb['p'], bbox(nb['p']))
        added += 1
    print(f'buildings: {added} added from OSM within 60 m of a course')


def fill_frontages():
    """OSM misses some rows of houses that face the courses (the west side of Queenstown Road south of the church is
    the backs of another street's gardens in OSM, but houses in fact). Where residential land runs beside a course
    with houses behind it but nothing at the roadside for 16 m or more, a terrace (k 1, flagged g 1) is laid along the
    road: pavement and a small front garden, ten metres deep, stopping short of side streets."""
    B = [b for b in J['buildings'] if not b.get('g')]
    resid = poly_index(J.get('gardens', []), 120)
    avoid = poly_index([g['p'] for g in J['greens']] + J.get('paved', []) + [l['p'] for l in J['lakes']] + J['thames'], 120)
    bidx = Grid(40)
    for b in B:
        bidx.add(b['p'], bbox(b['p']))
    streets = street_index(2.0)
    rails = Grid(40)
    for ln in J.get('rails', []):
        for a, b in zip(ln['p'], ln['p'][1:]):
            rails.add((a, b), (min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])))

    def in_building(q, margin=1.5):
        for r in bidx.near(q, margin + 2):
            bb = bbox(r)
            if bb[0] - margin <= q[0] <= bb[2] + margin and bb[1] - margin <= q[1] <= bb[3] + margin:
                if inside(q, r) or min(seg_dist(q, r[i], r[(i + 1) % len(r)]) for i in range(len(r))) < margin:
                    return True
        return False

    def street_half(q):
        best = (1e9, 4.0)
        for a, b, w in streets.near(q, 15):
            d = seg_dist(q, a, b)
            if d < best[0]:
                best = (d, w)
        return best

    made = []
    for line in course_lines():
        # Even spacing along the line.
        pts = []
        for a, b in zip(line, line[1:]):
            L = math.dist(a, b)
            n = max(1, int(L / 4))
            for k in range(n):
                pts.append(((a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n), ((b[0] - a[0]) / max(L, 1e-6), (b[1] - a[1]) / max(L, 1e-6))))
        for side in (1, -1):
            run = []

            def flush():
                if len(run) >= 4:
                    # Houses behind it (within 60 m) say it's a street of houses, not a yard.
                    mid = run[len(run) // 2]
                    behind = any(in_building((mid[0][0] + mid[2][0] * o, mid[0][1] + mid[2][1] * o), 0.5) for o in range(mid[3] + 12, mid[3] + 60, 4))
                    if behind:
                        front = [(q[0] + nn[0] * f, q[1] + nn[1] * f) for q, _, nn, f in run]
                        back = [(q[0] + nn[0] * (f + 10), q[1] + nn[1] * (f + 10)) for q, _, nn, f in run]
                        made.append(front + back[::-1])
                run.clear()

            for q, d in pts:
                nn = (-d[1] * side, d[0] * side)
                hd, hw = street_half(q)
                # The front line: the street's edge (or the course's tarmac, which is wider), pavement, front garden.
                f = int(math.ceil(max(hw, 7.2) + 4.5))
                cells = [(q[0] + nn[0] * o + d[0] * a, q[1] + nn[1] * o + d[1] * a) for o in (f, f + 5, f + 10) for a in (-2, 2)]
                ok = all(resid and in_any(resid, c) and not in_any(avoid, c) and not in_building(c) for c in cells)
                if ok:
                    # No side street or path through it, and no railway.
                    for c in cells:
                        for a, b, w in streets.near(c, 12):
                            if seg_dist(c, a, b) < w + 2.5 and abs(seg_dist(q, a, b) - hd) > 0.5:
                                ok = False
                                break
                        if not ok or any(seg_dist(c, a, b) < 8 for a, b in rails.near(c, 10)):
                            ok = False
                            break
                if ok:
                    run.append((q, d, nn, f))
                else:
                    flush()
            flush()
    out = []
    for r in made:
        # Thin the points (they're every 4 m) to the corners.
        keep = [r[0]]
        for k in range(1, len(r) - 1):
            a, b, c = keep[-1], r[k], r[k + 1]
            if abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])) > 0.6:
                keep.append(b)
        keep.append(r[-1])
        if len(keep) >= 4 and abs(area(keep)) > 200:
            out.append({'p': [[r1(p[0]), r1(p[1])] for p in keep], 'h': 9.6, 's': 1, 'r': 0, 'k': 1, 'g': 1})
    J['buildings'] = B + out
    print(f'buildings: {len(out)} terraces filled in along the courses where OSM has a gap '
          f'({sum(abs(area(b["p"])) for b in out) / 1000:.1f}k m²)')
    return out


# ---------------------------------------------------------------- a later course's corridor

STREET_WIDTH = {'motorway': 7.5, 'trunk': 7.5, 'primary': 7.0, 'secondary': 6.0, 'tertiary': 5.5, 'unclassified': 5.0,
                'residential': 4.0, 'living_street': 4.0, 'pedestrian': 4.5, 'service': 2.6, 'trunk_link': 4.5,
                'primary_link': 4.5, 'secondary_link': 4.5, 'tertiary_link': 4.5, 'road': 4.0, 'busway': 4.0}
CORRIDOR_BUILDINGS = 2000   # the most a later course adds: the frontages you ride past, nearest first
# How far from the road a later course's buildings and lakes are brought in. In an open park you see further: Richmond
# Park's lodges and the houses beyond its wall, and the Pen Ponds in the middle of the park.
CORRIDOR_REACH = 250 if areas.NAME == 'richmond' else 120
LAKE_REACH = 2500 if areas.NAME == 'richmond' else 300
# Open parkland (CityData.parkland): the named parks whose roads are park roads, with grass to the tarmac's edge and no
# pavements, lamps or street life; their roads are drawn at a park road's width.
PARKLAND = {'richmond': ['Richmond Park']}.get(areas.NAME, [])
PARK_ROAD_HALF_WIDTH = 3.2


def fabric():
    """Every element of the fabric tiles (fetch.py fabric, and the strips fetched for a bigger box), once each."""
    import glob
    seen, out = set(), []
    # The relation files first (fabric-rel.json, and each strip's fabric-<name>-rel.json): they have the relations
    # whole, where the tiles list them without their members.
    for path in sorted(glob.glob(os.path.join(CACHE, 'fabric-*.json')), key=lambda f: (not f.endswith('-rel.json'), f)):
        for e in json.load(open(path))['elements']:
            k = (e['type'], e['id'])
            if k not in seen:
                seen.add(k)
                out.append(e)
    return out


def stitched(e, role):
    """A relation's rings of one role, its member ways joined end to end."""
    parts = [[(p['lat'], p['lon']) for p in m['geometry']] for m in e.get('members', []) if m.get('role') == role and m.get('geometry')]
    rings = []
    while parts:
        ring = parts.pop(0)
        while ring[0] != ring[-1]:
            for k, q in enumerate(parts):
                if q[0] == ring[-1]:
                    ring += q[1:]
                elif q[-1] == ring[-1]:
                    ring += q[-2::-1]
                else:
                    continue
                del parts[k]
                break
            else:
                break
        if ring[0] == ring[-1] and len(ring) >= 4:
            rings.append([xy({'lat': a, 'lon': b}) for a, b in ring[:-1]])
    return rings


def clip_half(ring, o, n):
    """The part of a ring on the side of the line through `o` that `n` points to."""
    out = []
    for i, a in enumerate(ring):
        b = ring[(i + 1) % len(ring)]
        da, db = (a[0] - o[0]) * n[0] + (a[1] - o[1]) * n[1], (b[0] - o[0]) * n[0] + (b[1] - o[1]) * n[1]
        if da >= 0:
            out.append(a)
        if (da >= 0) != (db >= 0):
            t = da / (da - db)
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    return out


def corridor_style(t, c, near):
    """A look for a building on a later course, from its tags and where it stands (c in metres)."""
    kind, mat = t.get('building', 'yes'), t.get('building:material', '')
    lat, lon = LAT0 - c[1] / 110574, LON0 + c[0] / KX
    try:
        lv = float(t.get('building:levels'))
    except (TypeError, ValueError):
        lv = 0
    if kind in ('church', 'chapel', 'cathedral'):
        return 5
    if mat == 'glass' or lv >= 16:
        return 3
    if kind == 'train_station':
        return 7
    if mat in ('brick',):
        return 1
    if mat in ('stone', 'limestone', 'sandstone'):
        return 2
    if areas.NAME == 'richmond':
        # Richmond Park's lodges are brick, but for the painted Georgian houses; the houses beyond the wall brick too.
        return 0 if t.get('name') in ('Pembroke Lodge', 'White Lodge', 'Thatched House Lodge', 'Holly Lodge') else 1
    if 51.5215 <= lat <= 51.5380 and -0.1680 <= lon <= -0.1420:
        # Regent's Park: Nash's cream stucco terraces and villas all round the Outer Circle (Hanover, Sussex Place, York,
        # Chester, Cumberland), and the zoo's houses in brick.
        return 1 if (lat >= 51.5330 and -0.1600 <= lon <= -0.1480) else 0
    if lat > 51.5112 and lon < -0.1590:
        return 0                                    # Bayswater Road: stucco terraces facing the park
    if lon < -0.1500 and lat < 51.5030:
        return 1                                    # Knightsbridge and Kensington Gore: red brick mansion blocks
    if -0.1590 <= lon <= -0.1500 and lat < 51.5125:
        return 4 if lv >= 9 else 2                  # Park Lane: hotels
    if kind in ('commercial', 'office', 'hotel') and lv >= 10:
        return 4
    return 2 if near < 45 else 1                    # the West End: Portland stone on the great streets, brick behind


def corridor_step():
    """What a course the first build doesn't cover needs along its road, from the fabric tiles: the streets within
    700 m (those within 650 m drawn as tarmac), the buildings whose frontages it passes (within 120 m, and towers
    within 500 m, which show across a park), and the lakes it rides beside: parted where it crosses them on land,
    whole where it crosses on a bridge."""
    lines = course_lines(later=True)
    if not lines:
        return
    F = fabric()
    parkland = poly_index([p for p in J.get('parkland', [])], 400) if J.get('parkland') else None
    routes = Grid(80)
    for line in lines:
        for a, b in zip(line, line[1:]):
            routes.add((a, b), (min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])))

    def reach(p, within):
        return min((seg_dist(p, a, b) for a, b in routes.near(p, within)), default=1e9)

    # Streets.
    have = street_index()
    added = lit = 0
    for st in J['streets']:
        if not st.get('n') and any(reach(p, 660) < 650 for p in st['p']):
            st['n'] = 1
            lit += 1
    for e in F:
        t = e.get('tags', {})
        w = STREET_WIDTH.get(t.get('highway'))
        if w is not None and parkland and t.get('highway') in ('unclassified', 'pedestrian', 'service', 'tertiary', 'secondary') and 'geometry' in e:
            mid = xy(e['geometry'][len(e['geometry']) // 2])
            if in_any(parkland, mid):
                w = min(w, PARK_ROAD_HALF_WIDTH)
        if e['type'] != 'way' or w is None or 'geometry' not in e or t.get('area') == 'yes' or t.get('tunnel') == 'yes':
            continue
        pts = [xy(p) for p in e['geometry']]
        if len(pts) < 2 or not all(in_box(p) for p in pts):
            continue
        d = min(reach(p, 710) for p in pts)
        if d > 700:
            continue
        probe = [pts[0], pts[len(pts) // 2], pts[-1]]
        if all(any(seg_dist(q, a, b) < 4 for a, b, _ in have.near(q, 6)) for q in probe):
            continue
        st = {'p': [[r1(p[0]), r1(p[1])] for p in pts], 'w': w}
        if d < 650:
            st['n'] = 1
        J['streets'].append(st)
        for a, b in zip(st['p'], st['p'][1:]):
            have.add((a, b, w), (min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])))
        added += 1
    print(f'corridor: {added} streets added, {lit} more drawn as tarmac')

    # Buildings.
    B = J['buildings']
    there = Grid(40)
    for b in B:
        there.add(b['p'], bbox(b['p']))
    cand = []
    parks = poly_index([g['p'] for g in J['greens'] if abs(area(g['p'])) > 20000], 200)
    for e in F:
        t = e.get('tags', {})
        if 'building' not in t or t['building'] in ('no', 'roof', 'construction') or t.get('building:part'):
            continue
        if t.get('location') == 'underground' or t.get('layer', '0').startswith('-'):
            continue
        rings = [ring_of(e)] if e['type'] == 'way' else (stitched(e, 'outer') if e['type'] == 'relation' else [])
        for r in rings:
            if not r or abs(area(r)) < 20 or not all(in_box(p) for p in r):
                continue
            c = centroid(r)
            try:
                h = float(t.get('height', '').split()[0])
            except (ValueError, IndexError):
                h = None
            try:
                lv = float(t.get('building:levels'))
            except (TypeError, ValueError):
                lv = None
            guess = h is None and not lv
            if h is None:
                # Unmeasured: a West End block, or a lodge or a cafe if it stands in a park.
                h = lv * 3.4 + 1 if lv else (5.0 if in_any(parks, c) else 16.0)
            near = min(reach(c, 510), min(reach(p, 130) for p in r))
            if near > CORRIDOR_REACH and not (h >= 45 and near <= 500):
                continue
            cand.append((near if h < 45 else 0, r, c, t, h, guess))
    cand.sort(key=lambda x: x[0])
    made = skipped = 0
    for near, r, c, t, h, guess in cand:
        if any(inside(c, o) or inside(o[0], r) for o in there.near(c, 30)):
            continue
        if made >= CORRIDOR_BUILDINGS:
            skipped += 1
            continue
        nb = {'p': [[r1(p[0]), r1(p[1])] for p in r], 'h': r1(h), 's': corridor_style(t, c, near), 'r': 0}
        if t.get('name'):
            nb['n'] = t['name']
        if guess:
            nb['d'] = 1                             # its height is a guess: the survey's reading stands, whatever it is
        B.append(nb)
        there.add(nb['p'], bbox(nb['p']))
        made += 1
    print(f'corridor: {made} buildings added within {CORRIDOR_REACH} m of the road (and towers within 500 m); {skipped} left out over the limit')

    # Lakes beside the road. The first build's lakes stand; the ones this step adds are made afresh on every run. Where
    # the road crosses one on land (a causeway) the water is parted 11 m either side of it; where it crosses on a
    # bridge the water runs on under the arches as the map draws it (the Serpentine Bridge: the Long Water reaches
    # under the road to meet the Serpentine, leaving the abutments dry).
    first = {l.get('n') for l in BASE['lakes']}
    first_islands = {json.dumps(i) for i in BASE.get('islands', [])}
    J['lakes'] = [l for l in J['lakes'] if not l.get('n') or l['n'] in first]
    J['islands'] = [i for i in J.get('islands', []) if json.dumps(i) in first_islands]
    lakes = poly_index([l['p'] for l in J['lakes']])
    spans = Grid(40)
    for e in F:
        t = e.get('tags', {})
        if e['type'] == 'way' and t.get('highway') and t.get('bridge', 'no') != 'no' and 'geometry' in e:
            pts = [xy(p) for p in e['geometry']]
            for a, b in zip(pts, pts[1:]):
                spans.add((a, b), (min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])))

    def bridged(p):
        return any(seg_dist(p, a, b) < 6 for a, b in spans.near(p, 8))

    new = whole = 0
    for e in F:
        t = e.get('tags', {})
        # Named water, and the canals (the Regent's Canal by the zoo is an unnamed polygon): the rivers are the Thames's.
        name = t.get('name') or ('Canal' if t.get('water') == 'canal' else None)
        if t.get('natural') != 'water' or t.get('water') in ('river', 'fountain') or not name or name in first:
            continue
        fresh = False
        outers = [ring_of(e)] if e['type'] == 'way' else stitched(e, 'outer')
        for r in outers:
            if not r or abs(area(r)) < 2000 or not all(in_box(p) for p in r) or in_any(lakes, centroid(r)):
                continue
            if min(reach(p, LAKE_REACH + 10) for p in r) > LAKE_REACH:
                continue
            parts = [r]
            for line in lines:
                # Each stretch of road over the water: (middle, direction) of its segments.
                runs, run = [], []
                for a, b in zip(line, line[1:]):
                    m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                    if inside(m, r):
                        run.append((m[0], m[1], b[0] - a[0], b[1] - a[1]))
                    elif run:
                        runs.append(run)
                        run = []
                if run:
                    runs.append(run)
                for over in runs:
                    if any(bridged(o[:2]) for o in over):
                        whole += 1
                        continue
                    mx, my = sum(o[0] for o in over) / len(over), sum(o[1] for o in over) / len(over)
                    dx, dy = sum(o[2] for o in over), sum(o[3] for o in over)
                    L = math.hypot(dx, dy) or 1
                    n = (-dy / L, dx / L)
                    parts = [q for p in parts for q in (clip_half(p, (mx + n[0] * 11, my + n[1] * 11), n),
                                                         clip_half(p, (mx - n[0] * 11, my - n[1] * 11), (-n[0], -n[1])))]
            for q in parts:
                if len(q) >= 3 and abs(area(q)) > 500:
                    J['lakes'].append({'p': [[r1(p[0]), r1(p[1])] for p in q], 'n': name})
                    new += 1
                    fresh = True
        if fresh and e['type'] == 'relation':
            J.setdefault('islands', []).extend([[r1(p[0]), r1(p[1])] for p in i] for i in stitched(e, 'inner') if abs(area(i)) > 60)
    print(f'corridor: {new} lakes added; {whole} crossings on a bridge left with the water running under')


# Not a building to raise a block for: what a landmark, a railway or the river draws itself, or isn't built yet.
NO_BLOCK = ('no', 'roof', 'construction', 'viaduct', 'bridge', 'houseboat')
FRONTAGE = 60.0             # how near a course a building's wall is to be one you ride past


def course_index():
    """Every course's segments, for how far a point or an outline is from the road."""
    g = Grid(80)
    for line in course_lines('all'):
        for a, b in zip(line, line[1:]):
            g.add((a, b), (min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])))
    return g


def ring_reach(courses, ring, within):
    """How far a building's walls are from the nearest course, or 0 where one runs through it."""
    best = 1e9
    for a, b in zip(ring, ring[1:] + ring[:1]):
        n = max(1, int(math.dist(a, b) // 4))
        for k in range(n):
            p = (a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n)
            best = min(best, min((seg_dist(p, *e) for e in courses.near(p, within)), default=1e9))
    c, bb = centroid(ring), bbox(ring)
    if any(inside(e[0], ring) for e in courses.near(c, max(bb[2] - bb[0], bb[3] - bb[1]) / 2)):
        return 0.0
    return best if best <= within else 1e9


def frontages_step():
    """The buildings a course rides past that the other steps lost: a department store with an arcade through it (a
    street "through" the building), a block with a kiosk already in it, a station over its own tracks. Each stands as
    mapped, unless a landmark stands there or most of it's built already; the ride cuts off what reaches over the road."""
    B = J['buildings']
    courses = course_index()
    there = poly_index([b['p'] for b in B], 40)
    water = poly_index(J['thames'] + [l['p'] for l in J['lakes']], 60)
    drawn = poly_index([f['p'] for f in J['footprints']], 60)
    spots = landmark_spots()
    made = 0
    for e in fabric():
        t = e.get('tags', {})
        if t.get('building', 'no') in NO_BLOCK or t.get('location') == 'underground' or t.get('layer', '0').startswith('-'):
            continue
        for r in ([ring_of(e)] if e['type'] == 'way' else stitched(e, 'outer')):
            if not r or abs(area(r)) < 150 or not all(in_box(p) for p in r):
                continue
            c = centroid(r)
            near = ring_reach(courses, r, FRONTAGE)
            if near > FRONTAGE or near < 2 or in_any(water, c) or in_any(drawn, c) or any(inside(p, r) for p in spots):
                continue
            if cover(r, lambda p: in_any(there, p)) >= 0.25:
                continue
            try:
                h, guess = float(t.get('height', '').split()[0]), False
            except (ValueError, IndexError):
                try:
                    h, guess = float(t.get('building:levels')) * 3.4 + 1, False
                except (TypeError, ValueError):
                    h, guess = 16.0, True
            nb = {'p': [[r1(p[0]), r1(p[1])] for p in r], 'h': r1(h), 's': corridor_style(t, c, near), 'r': 0}
            if t.get('name') and not (t.get('shop') or t.get('brand')):
                nb['n'] = t['name']
            if guess:
                nb['d'] = 1
            B.append(nb)
            there.add(nb['p'], bbox(nb['p']))
            made += 1
    print(f'frontages: {made} buildings within {FRONTAGE:.0f} m of a course put back')


def parkland_step():
    """The named parks whose roads are park roads (PARKLAND), as rings: their outer edges from the fabric tiles."""
    if not PARKLAND:
        J.pop('parkland', None)
        return
    rings = []
    for e in fabric():
        t = e.get('tags', {})
        if t.get('name') not in PARKLAND or t.get('leisure') not in ('park', 'nature_reserve'):
            continue
        outers = [ring_of(e)] if e['type'] == 'way' else (stitched(e, 'outer') if e['type'] == 'relation' else [])
        rings += [r for r in outers if r and abs(area(r)) > 100_000]
    # The biggest of each park's rings (a park mapped as a way and as a relation gives two of the same).
    rings.sort(key=lambda r: -abs(area(r)))
    kept = []
    for r in rings:
        if not any(inside(centroid(r), k) for k in kept):
            kept.append(r)
    J['parkland'] = [[[r1(p[0]), r1(p[1])] for p in r] for r in kept]
    print(f'parkland: {len(kept)} rings ({", ".join(PARKLAND)}), {sum(abs(area(r)) for r in kept) / 1e6:.2f} km²')


# What can be seen from a course (areas whose box is much bigger than their courses' corridor): the box-wide layers
# (trees, greens, gardens, paved land, streets, railways and platforms) are kept only this near a course. The ride
# draws the city in full within 380 m of the camera and keeps two trees in five beyond 450 m of the road; past 800 m a
# course sees the city only over a park or the river, and the home map's table has the map image under it. Kept whole
# across London's 10.2 km square, these layers are more than a 4 GB iPad can hold.
# Buildings are kept whole: they're already the ones within sight of a course. Richmond Park's box is its park, seen
# across from the road, so it keeps everything.
VISIBLE_REACH = {'london': 800.0}.get(areas.NAME)
RAIL_REACH = 600.0


def trim_step():
    """Drops what no course can see: every box-wide layer's items further than VISIBLE_REACH from every course."""
    if VISIBLE_REACH is None:
        return
    lines = course_lines('all')
    grid = Grid(200)
    for line in lines:
        for a, b in zip(line, line[1:]):
            grid.add((a, b), (min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])))
    memo = {}

    def near(p, reach):
        key = (int(p[0] // 25), int(p[1] // 25), reach)
        if key not in memo:
            c = ((key[0] + 0.5) * 25, (key[1] + 0.5) * 25)
            memo[key] = any(seg_dist(c, a, b) < reach for a, b in grid.near(c, reach + 20))
        return memo[key]

    def any_near(pts, reach):
        step = max(1, len(pts) // 12)
        return any(near(p, reach) for p in list(pts[::step]) + [pts[-1]])

    before = {k: len(J.get(k, [])) for k in ('trees', 'greens', 'gardens', 'paved', 'streets', 'rails', 'platforms')}
    J['trees'] = [t for t in J['trees'] if near(t, VISIBLE_REACH)]
    J['greens'] = [g for g in J['greens'] if any_near(g['p'], VISIBLE_REACH)]
    J['gardens'] = [g for g in J.get('gardens', []) if any_near(g, VISIBLE_REACH)]
    J['paved'] = [g for g in J.get('paved', []) if any_near(g, VISIBLE_REACH)]
    J['streets'] = [st for st in J['streets'] if any_near(st['p'], VISIBLE_REACH)]
    J['rails'] = [r for r in J.get('rails', []) if any_near(r['p'], RAIL_REACH)]
    J['platforms'] = [p for p in J.get('platforms', []) if any_near(p['p'], RAIL_REACH)]
    print('trim: within ' + f'{VISIBLE_REACH:.0f} m of a course (railways {RAIL_REACH:.0f} m): ' +
          ', '.join(f'{k} {before[k]} -> {len(J.get(k, []))}' for k in before))


def heights_step():
    """Building heights from the LIDAR survey (heights.py): each building's walls as high as the survey found its
    roof, where the survey can be trusted. `h` keeps its meaning (a house's eaves; the top of any other building's
    walls), and parts that start above the ground (`m`), churches and the tallest towers' tagged heights are left.
    A changed building keeps what the map said in `o` ([h, r]), which the game ignores."""
    H = load_list('building-heights')
    if H is None:
        return
    near = collections.defaultdict(list)           # measurements by whole metre, matched to footprints by centroid
    for m in H:
        near[(round(m[0]), round(m[1]))].append(m)

    def measured(c):
        best, bd = None, 0.3
        for gx in (-1, 0, 1):
            for gy in (-1, 0, 1):
                for m in near.get((round(c[0]) + gx, round(c[1]) + gy), ()):
                    d = math.dist(c, m[:2])
                    if d < bd:
                        best, bd = m, d
        return best
    changed = up = down = flattened = kept = 0
    doubt = []
    raised = Grid(40)
    for b in J['buildings']:
        if b.get('m', 0) >= 0.5:
            raised.add(b, bbox(b['p']))

    def podium(b, tall, mid):
        """Whether a building is the base towers stand on: raised parts that start by its roof cover at least two
        fifths of its plan and come most of the way to `tall`, the survey's reading over it. OpenStreetMap has the
        outline and the parts of a stepped tower, and the outline's own height is its lowest storeys': raised to the
        survey's reading, which is of the towers, it would bury them in one box. So is a big building, or one with a
        part, whose own height is what the survey finds over most of it (`mid`), with something far taller on the rest."""
        bb = bbox(b['p'])
        parts = [q for q in raised.near(((bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2), max(bb[2] - bb[0], bb[3] - bb[1]) / 2)
                 if q['m'] <= b['h'] + 0.5 and inside(centroid(q['p']), b['p'])]
        if tall >= 2.5 * mid and abs(mid - b['h']) <= max(3.5, 0.25 * b['h']) and (parts or abs(area(b['p'])) >= 3000):
            return True
        if not parts or tall <= min(q['m'] for q in parts) + 1 or max(q['h'] for q in parts) < 0.7 * tall:
            return False
        return cover(b['p'], lambda p: any(inside(p, q['p']) for q in parts)) >= 0.4

    given = {json.dumps(b['p']) for site in additions() for b in site.get('buildings', [])}     # built since it flew
    for b in J['buildings']:
        c = centroid(b['p'])
        m = None if json.dumps(b['p']) in given else measured(c)
        if m is None or b.get('m', 0) > 0 or b.get('k', 0) == 2:
            continue
        cells, seen, lo, mid, hi, top, walls = m[2:9]
        roof = b['r']
        # A roof the map calls hipped that the survey finds level (the stucco terraces' shallow roofs behind their
        # parapets): a flat roof at that level.
        if roof == 1 and b.get('k', 0) == 0 and top - mid < 1.2:
            roof, walls = 0, hi
        if seen < 0.6 or cells < 8:
            continue
        old = b['h']
        # Nothing standing when the survey flew (built since), or a third the height the map gives: the footprint and
        # the survey are of different buildings. And a tower's tagged height is better than a reading off its crown.
        if b.get('d'):
            if hi < 2.5:
                continue
        elif hi < 3.5 or walls < 0.35 * old:
            doubt.append((old, walls, c))
            continue
        if old >= 60 and abs(walls - old) < 0.2 * old:
            continue
        new = max(r1(walls), 3.0)
        if abs(new - old) <= 1.5 and roof == b['r']:
            continue
        if podium(b, new, mid):
            kept += 1
            if b['r'] == 1:                         # flat under what stands on it
                b['o'], b['r'] = [old, 1], 0
            continue
        b['o'] = [old, b['r']]
        b['h'], b['r'] = (new if abs(new - old) > 1.5 else old), roof
        flattened += roof != b['o'][1]
        changed += 1
        up += b['h'] > old
        down += b['h'] < old
    # A shed or a pavilion in a park the survey says nothing of, whose height corridor_step guessed without knowing it
    # stands in one: a storey, not a street's five.
    parks = poly_index([g['p'] for g in J['greens'] if abs(area(g['p'])) > 20000], 200)
    for b in J['buildings']:
        if b.get('d') and 'o' not in b and b['h'] == 16.0 and in_any(parks, centroid(b['p'])):
            b['h'] = 5.0
    doubt.sort(reverse=True)
    print(f'heights: {changed} buildings re-measured from the LIDAR ({up} taller, {down} lower, {flattened} hipped roofs found flat); {kept} podiums kept under their towers; {len(doubt)} left as mapped '
          f'because the survey shows something else there (the tallest: ' +
          ', '.join(f'{o:.0f} m at {c[0]:.0f}, {c[1]:.0f}' for o, w, c in doubt[:4]) + ')')


# ---------------------------------------------------------------- what the map hasn't got, and what stands further off

def additions():
    """The area's sites in additions.json."""
    path = os.path.join(HERE, 'additions.json')
    return json.load(open(path)).get(areas.NAME, []) if os.path.exists(path) else []


def additions_step():
    """What the area's additions.json gives: buildings, greens, gardens and trees for sites the map or its cache
    hasn't got. Each goes in once, where nothing the file already has stands; a site's `clear` is a ring the file's own
    buildings are taken out of first (the map had it half built)."""
    sites = additions()
    for site in sites:
        if 'clear' in site:
            J['buildings'] = [b for b in J['buildings'] if not inside(centroid(b['p']), site['clear'])]
    there = Grid(40)
    for b in J['buildings']:
        there.add(b['p'], bbox(b['p']))
    trunks = Grid(10)
    for t in J['trees']:
        trunks.add(t, (t[0], t[1], t[0], t[1]))
    built = planted = laid = 0
    greens = {json.dumps(g['p']) for g in J['greens']}
    for site in sites:
        for b in site.get('buildings', []):
            c = centroid(b['p'])
            if any(inside(c, o) or inside(centroid(o), b['p']) for o in there.near(c, 60)):
                continue
            J['buildings'].append({**b, 'r': b.get('r', 0)})
            there.add(b['p'], bbox(b['p']))
            built += 1
        for g in site.get('greens', []):
            if json.dumps(g) not in greens:
                J['greens'].append({'p': g})
                laid += 1
        for t in site.get('trees', []):
            if not any(math.dist(q[:2], t[:2]) < 3 for q in trunks.near(t, 3)):
                J['trees'].append(t)
                trunks.add(t, (t[0], t[1], t[0], t[1]))
                planted += 1
    print(f'additions: {built} buildings, {laid} greens and {planted} trees on {len(sites)} sites')


def landmark_spots():
    """Where the map stands its landmarks: the ground there is theirs."""
    return [m['at'] for m in mapjson.load(areas.path('map'))['world'].get('landmarks', []) if 'at' in m]


def backdrop_step():
    """The buildings beyond the frontages, out to where the streets stop, as backdrop.py made them: plain blocks,
    less any that stands where the file has a building or the map a landmark (the Walkie-Talkie's own tower would box in
    its model), and any another block hides (a part inside its building's outline: two roofs at one height flicker).
    Without its file in the cache the city file's own stay."""
    blocks = load_list('backdrop')
    if blocks is None:
        return
    there = poly_index([b['p'] for b in J['buildings']], 40)
    spots = landmark_spots()
    blocks = [b for b in blocks if not in_any(there, centroid(b['p'])) and not any(inside(p, b['p']) for p in spots)]

    def top(b):
        return b['h'] + 2 * b.get('r', 0)           # a pitched roof stands above its walls

    kept, hidden = Grid(40), 0
    J['backdrop'] = []
    for i in sorted(range(len(blocks)), key=lambda i: (-top(blocks[i]), -abs(area(blocks[i]['p'])), i)):      # the tallest first
        b, bb = blocks[i], bbox(blocks[i]['p'])
        over = {id(o): o for o in kept.near(((bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2), max(bb[2] - bb[0], bb[3] - bb[1]) / 2)}
        if any(cover(b['p'], lambda p: inside(p, o['p']), across=12) >= (0.5 if top(o) - top(b) < 1 else 0.9) for o in over.values()):
            hidden += 1
            continue
        kept.add(b, bb)
        J['backdrop'].append((i, b))
    J['backdrop'] = [b for _, b in sorted(J['backdrop'], key=lambda k: k[0])]       # nearest a course first, as they came
    print(f'backdrop: {len(J["backdrop"])} blocks ({hidden} inside another left out)')


def blanks_check():
    """Lists the bare ground beside the courses: patches over 5,000 m2 within 150 m of one with no building, green,
    garden, street, railway or water on them, which the ride draws as empty paving. Look each up on a map: a yard is
    a yard; a site newer than the map goes in additions.json."""
    cell, reach = 12.0, 150.0
    solid = poly_index([b['p'] for b in J['buildings']] + [b['p'] for b in J.get('backdrop', [])] + [g['p'] for g in J['greens']] +
                       [l['p'] for l in J['lakes']] + [f['p'] for f in J['footprints']] + J['thames'] + J.get('gardens', []) +
                       [p['p'] for p in J.get('platforms', [])], 100)
    streets = street_index()
    rails = Grid(40)
    for ln in J.get('rails', []):
        for a, b in zip(ln['p'], ln['p'][1:]):
            rails.add((a, b), (min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])))
    lines = course_lines('all')
    cells = {}
    n = int(reach // cell) + 1
    for line in lines:
        for a, b in zip(line, line[1:]):
            for k in range(int(math.dist(a, b) // cell) + 1):
                f = min(k * cell / max(math.dist(a, b), 1e-6), 1)
                gx, gy = int((a[0] + (b[0] - a[0]) * f) // cell), int((a[1] + (b[1] - a[1]) * f) // cell)
                for i in range(gx - n, gx + n + 1):
                    for j in range(gy - n, gy + n + 1):
                        d = math.hypot(i - gx, j - gy) * cell
                        if d <= reach and d < cells.get((i, j), 1e9):
                            cells[(i, j)] = d
    bare = set()
    for i, j in cells:
        p = ((i + 0.5) * cell, (j + 0.5) * cell)
        if not (near_street(streets, p, 3) or in_any(solid, p) or any(seg_dist(p, a, b) < 6 for a, b in rails.near(p, 6))):
            bare.add((i, j))
    found = []
    while bare:
        patch, todo = [], [bare.pop()]
        while todo:
            c = todo.pop()
            patch.append(c)
            for d in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                q = (c[0] + d[0], c[1] + d[1])
                if q in bare:
                    bare.remove(q)
                    todo.append(q)
        if len(patch) * cell * cell >= 5000:
            m = min(patch, key=lambda c: sum(math.dist(c, q) for q in patch[::max(len(patch) // 40, 1)]))
            found.append((len(patch) * cell * cell, (m[0] + 0.5) * cell, (m[1] + 0.5) * cell, min(cells[c] for c in patch)))
    for size, x, y, d in sorted(found, reverse=True):
        print(f'bare ground: {size:,.0f} m2 round [{x:.0f}, {y:.0f}] ({LAT0 - y / 110574:.4f}, {LON0 + x / KX:.4f}), {d:.0f} m from a course')


def buildings_step(A):
    if A:
        add_missing_buildings(A)
    fill_frontages()
    corridor_step()
    B = J['buildings']
    for b in B:
        if b['p'][0] == b['p'][-1]:
            b['p'] = b['p'][:-1]
    rings = [b['p'] for b in B]
    areas = [abs(area(r)) for r in rings]
    boxes = [bbox(r) for r in rings]
    idx = Grid(50)
    for i, bb in enumerate(boxes):
        idx.add(i, bb)
    drop = set()

    def frac_inside(i, j):
        """How much of building i lies inside building j (by sampling)."""
        bb = boxes[i]
        n = hit = 0
        sx = max((bb[2] - bb[0]) / 8, 0.5)
        sy = max((bb[3] - bb[1]) / 8, 0.5)
        y = bb[1] + sy / 2
        while y < bb[3]:
            x = bb[0] + sx / 2
            while x < bb[2]:
                if inside((x, y), rings[i]):
                    n += 1
                    if inside((x, y), rings[j]):
                        hit += 1
                x += sx
            y += sy
        return hit / max(n, 1)

    lifted = merged = 0
    order = sorted(range(len(B)), key=lambda i: areas[i])
    for i in order:
        if i in drop:
            continue
        bi = boxes[i]
        for j in idx.near(((bi[0] + bi[2]) / 2, (bi[1] + bi[3]) / 2), max(bi[2] - bi[0], bi[3] - bi[1])):
            if j == i or j in drop or areas[j] < areas[i]:
                continue
            bj = boxes[j]
            if bj[0] > bi[2] or bj[2] < bi[0] or bj[1] > bi[3] or bj[3] < bi[1]:
                continue
            f = frac_inside(i, j)
            if f < 0.5:
                continue
            hi, hj = B[i]['h'], B[j]['h']
            mi, mj = B[i].get('m', 0) or 0, B[j].get('m', 0) or 0
            if hi > hj + 1.5 and mj < 0.5:
                # A taller part standing on a lower base: its walls start at the base's roof, not alongside its walls.
                B[i]['m'] = max(mi, hj)
                lifted += 1
            elif mi >= hj - 0.5:
                pass   # already on top
            else:
                drop.add(i)
                merged += 1
            break

    # A street that runs right through a building (more than a few metres inside it): the building goes.
    streets = street_index(4.0)
    crossing = 0
    for i, b in enumerate(B):
        if i in drop or (b.get('m', 0) or 0) > 3:
            continue
        bb = boxes[i]
        segs = set()
        for a, c, w in streets.near(((bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2), max(bb[2] - bb[0], bb[3] - bb[1]) / 2 + 5):
            segs.add((tuple(a), tuple(c), w))
        run = 0.0
        for a, c, w in segs:
            L = math.dist(a, c)
            n = max(1, int(L))
            inside_len = 0.0
            for k in range(n + 1):
                p = (a[0] + (c[0] - a[0]) * k / n, a[1] + (c[1] - a[1]) * k / n)
                if bb[0] <= p[0] <= bb[2] and bb[1] <= p[1] <= bb[3] and inside(p, rings[i]):
                    inside_len += L / n
            run = max(run, inside_len)
        if run > 6:
            drop.add(i)
            crossing += 1

    # Under a viaduct: the arches are drawn with the railway.
    rails = Grid(30)
    for ln in J.get('rails', []):
        for (a, b, za, zb) in zip(ln['p'], ln['p'][1:], ln['z'], ln['z'][1:]):
            if min(za, zb) > 3:
                rails.add((a, b), (min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])))
    under = 0
    for i, b in enumerate(B):
        if i in drop:
            continue
        c = centroid(rings[i])
        close = [seg_dist(c, a, e) for a, e in rails.near(c, 10)]
        if close and min(close) < 4.5:
            drop.add(i)
            under += 1

    # Kinds from OSM's building types (where they were fetched): houses and terraces get eaves and a pitched roof.
    kinds = collections.Counter()
    if A:
        osm = []
        for e in A['elements']:
            t = e.get('tags', {})
            if 'building' not in t:
                continue
            r = ring_of(e) if e['type'] == 'way' else None
            if not r:
                continue
            osm.append((centroid(r), t))
        oidx = Grid(40)
        for c, t in osm:
            oidx.add((c, t), (c[0], c[1], c[0], c[1]))
        for i, b in enumerate(B):
            if i in drop:
                continue
            bb = boxes[i]
            votes = collections.Counter()
            levels = []
            church = False
            for c, t in oidx.near(((bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2), max(bb[2] - bb[0], bb[3] - bb[1]) / 2 + 2):
                if not (bb[0] <= c[0] <= bb[2] and bb[1] <= c[1] <= bb[3] and inside(c, rings[i])):
                    continue
                votes[t['building']] += 1
                if t.get('building') in ('church', 'chapel', 'cathedral') or t.get('amenity') == 'place_of_worship':
                    church = True
                try:
                    levels.append(float(t.get('building:levels')))
                except (TypeError, ValueError):
                    pass
            if not votes:
                continue
            top = votes.most_common(1)[0][0]
            lv = max(levels) if levels else None
            if church and b['s'] in (5, 1, 0, 2, 4, 7, 8) and abs(area(rings[i])) > 150:
                b['k'] = 2
                b['s'] = 5
                kinds['church'] += 1
                continue
            obb_depth = min(bb[2] - bb[0], bb[3] - bb[1])
            house = top in ('house', 'terrace', 'semidetached_house', 'detached', 'semi', 'terraced')
            if not house and top in ('yes', 'residential') and (lv is None or lv <= 3) and b.get('n') is None:
                # Untyped, unnamed, no taller than three storeys, and as narrow as a row of houses.
                house = abs(area(rings[i])) / max(_long_side(rings[i]), 1) < 15 and b['h'] <= 14.7
            if house and (b.get('m', 0) or 0) < 0.5:
                lv = lv or 3
                b['k'] = 1
                b['h'] = r1(lv * 3.0 + 0.6)        # the eaves: storeys of 3 m over a raised ground floor
                if b['s'] not in (0, 1):
                    b['s'] = 1
                kinds['house'] += 1

    # Walls that still lie in one plane, facing the same way (two footprints overlapping along a wall): the smaller
    # building steps in by 10 cm so the two never fight over the same pixels.
    stepped = 0
    for i, j in coplanar_pairs([rings[k] if k not in drop else [] for k in range(len(B))]):
        k = i if areas[i] < areas[j] else j
        r = inset(rings[k], 0.1)
        if r:
            B[k]['p'] = [[r1(p[0] * 100) / 100, r1(p[1] * 100) / 100] for p in r]
            rings[k] = B[k]['p']
            stepped += 1

    J['buildings'] = [b for i, b in enumerate(B) if i not in drop]
    print(f'buildings: {len(B)} → {len(J["buildings"])}: {merged} duplicates dropped, {lifted} parts lifted onto their base, '
          f'{crossing} across a street, {under} under a viaduct, {stepped} stepped off a shared wall; kinds {dict(kinds)}')


def coplanar_pairs(rings):
    """Pairs of buildings with a wall in the same line, facing the same way, overlapping by more than half a metre."""
    grid = collections.defaultdict(set)
    edges = []
    for i, r in enumerate(rings):
        if len(r) < 3:
            continue
        rr = r if area(r) > 0 else r[::-1]
        for k in range(len(rr)):
            a, b = rr[k], rr[(k + 1) % len(rr)]
            if math.dist(a, b) < 0.5:
                continue
            edges.append((i, a, b))
            e = len(edges) - 1
            for gx in range(int(min(a[0], b[0]) // 40), int(max(a[0], b[0]) // 40) + 1):
                for gy in range(int(min(a[1], b[1]) // 40), int(max(a[1], b[1]) // 40) + 1):
                    grid[(gx, gy)].add(e)
    pairs = set()
    for es in grid.values():
        es = list(es)
        for x in range(len(es)):
            i, a, b = edges[es[x]]
            L = math.dist(a, b)
            ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
            for y in range(x + 1, len(es)):
                j, c, e = edges[es[y]]
                if j == i or (min(i, j), max(i, j)) in pairs:
                    continue
                M = math.dist(c, e)
                vx, vy = (e[0] - c[0]) / M, (e[1] - c[1]) / M
                if ux * vx + uy * vy < 0.995:
                    continue
                d1 = abs((c[0] - a[0]) * uy - (c[1] - a[1]) * ux)
                d2 = abs((e[0] - a[0]) * uy - (e[1] - a[1]) * ux)
                if max(d1, d2) > 0.25:
                    continue
                t0 = (c[0] - a[0]) * ux + (c[1] - a[1]) * uy
                t1 = (e[0] - a[0]) * ux + (e[1] - a[1]) * uy
                if min(L, max(t0, t1)) - max(0, min(t0, t1)) > 0.5:
                    pairs.add((min(i, j), max(i, j)))
    return sorted(pairs)


def inset(r, d):
    """The ring moved inwards by d (each edge offset, corners mitred); None if it would fold."""
    rr = r if area(r) > 0 else r[::-1]
    n = len(rr)
    lines = []
    for k in range(n):
        a, b = rr[k], rr[(k + 1) % n]
        L = math.dist(a, b)
        if L < 1e-6:
            return None
        nx, ny = -(b[1] - a[1]) / L, (b[0] - a[0]) / L       # left of a→b is inside for a counter-clockwise ring
        lines.append(((a[0] + nx * d, a[1] + ny * d), ((b[0] - a[0]) / L, (b[1] - a[1]) / L)))
    out = []
    for k in range(n):
        (p, u), (q, v) = lines[k - 1], lines[k]
        den = u[0] * v[1] - u[1] * v[0]
        if abs(den) < 1e-4:
            out.append(q)
            continue
        t = ((q[0] - p[0]) * v[1] - (q[1] - p[1]) * v[0]) / den
        x = (p[0] + u[0] * t, p[1] + u[1] * t)
        if math.dist(x, rr[k]) > d * 6:
            return None
        out.append(x)
    if area(out) <= 0 or abs(area(out)) < abs(area(rr)) * 0.5:
        return None
    return out


def _long_side(r):
    return max(math.dist(r[i], r[(i + 1) % len(r)]) for i in range(len(r)))


# ---------------------------------------------------------------- main

if __name__ == '__main__':
    dry = '--dry' in sys.argv
    def on(step):
        return STEPS is None or step in STEPS

    A = load('area') if on('trees') or on('buildings') else None
    parkland_step()                 # first: the trees step plants parkland's own trees
    if on('rails') and (R := load('rail')):
        rails_step(R)
    if on('trees') and A:
        trees_step(A)
    if on('landuse') and (L := load('landuse')):
        landuse_step(L)
    if on('buildings'):
        buildings_step(A)
    if on('frontages'):
        frontages_step()
    if on('additions'):
        additions_step()
    heights_step()
    looks.looks_step(J)             # after the heights, which put back a height it sets
    if on('backdrop'):
        backdrop_step()
    trim_step()
    parks_check()
    blanks_check()
    if not dry:
        s = json.dumps(J, separators=(',', ':'))
        open(OUT, 'w').write(s)
        print(f'wrote {OUT} ({len(s) // 1024} KB)')
