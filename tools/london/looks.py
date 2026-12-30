"""How a city file's buildings look: which of its building kit's styles (`city-kit.json`, by name) each wears, where the
map's data leaves it wrong or all alike. The last of refine.py's building steps (`refine.py` runs it after the heights),
and a tool of its own for the file as it stands, needing nothing from the cache:

    python3 looks.py [--area richmond] [--dry]

Run again it changes nothing. What it does, in order:

- `special`: the buildings the data has badly wrong, found by a point inside them: the block over Cannon Street station
  (mapped with its platforms as one 45 m ring that runs down into the Thames, which the game can't stand on the ground),
  the National Gallery, whose front is a model's, and the Star and Garter at Richmond Gate (red brick and stone, tagged
  as plain brick).
- `stones`: the City's churches with their steeples, and the Tower of London's walls as a castle's.
- `towers`: a stepped tower mapped as a podium and parts, each tagged with a material of its own, is one building: its
  raised parts take one style, glass if a fifth of their walls are, or else the one with the most wall. Only the parts
  that start at the podium's roof and touch or overlap, so a station with an office over one end keeps its own.
- `offices`: stone and brick blocks of 25 m and more (all over 35 m, two in three under) in the kit's office fronts, by
  where they stand; the period terraces and mansion blocks keep their sashes, and so do the old buildings in `KEEP`.

It lists the buildings near a course that reach into the river, so none is lost without a word."""
import json, math, sys

import areas
import mapjson  # tools/mapjson.py (areas.py finds it)

OFFICES = {'portland-stone': ('stone-office',), 'brick': ('stock-office', 'stock-office', 'brick-office')}
PARENT = {'stone-office': 'portland-stone', 'brick-office': 'brick', 'stock-office': 'brick'}
# Old buildings, by name, whose windows are sashes however tall they stand.
KEEP = {'Banqueting House', 'Royal Exchange', 'Bank of England', 'The Monument to the Great Fire of London', "Fishmongers' Hall",
        'Victoria Tower', "Queen's Tower", 'The Ritz London', 'Mandarin Oriental Hyde Park', 'Savoy Hotel', 'South Africa House',
        'Albert Hall Mansions (1-30)', 'Albert Hall Mansions (31-48)', 'Albert Hall Mansions (49-86)', 'Albert Court', 'Cambridge House',
        'Devonshire Club', "Boodle's Chambers & Flats", 'Lambeth Palace Library', 'Royal College of Music', 'Anchor Brewhouse',
        'Institution of Civil Engineers', 'St Augustine, Watling Street', 'Conway Hall', 'Butlers Wharf West', "Hay's Galleria"}
SPECIAL = {
    # A point inside; its style and height; and how much of it is a building: so far back from the wall `a`–`b`.
    'london': [{'at': (2950.0, -1790.0), 'style': 'glass', 'h': 35.0, 'back': ((2935.2, -1831.0), (3001.4, -1811.5), 83.0)},
               # The National Gallery behind its front, which is the Trafalgar Square model's.
               {'at': (313.1, -1555.6), 'style': 'portland-stone', 'h': 19.1, 'back': ((221.4, -1593.4), (263.9, -1604.7), 86.3)},
               {'name': 'Waterloo Block', 'style': 'portland-stone'}],
    'richmond': [{'name': 'The Star and Garter', 'style': 'dressed-brick'}],
}
# Churches with a tower or a steeple that the city file has as plain blocks (their OpenStreetMap types aren't in it):
# the generator's church, a nave under a steep roof with its spire at the street.
STEEPLES = {'london': {
    "St James's Church", 'St Barnabas', "St Cyprian's", "St. Peter's Church Vere Street", 'Christ Church', 'St Katharine Cree',
    'St Peter-upon-Cornhill Church', 'St. Mary-Le-Bow', "St Michael's Cornhill", 'Saint Andrew Undershaft', "St Botolph's Aldgate",
    'St Vedast', 'St Mary Aldermary', 'St Mary Abchurch', 'St Clements Church', 'St Magnus the Martyr', 'St Mary Woolnoth',
    'St Stephen Walbrook', 'St Michael Paternoster Royal', 'Saint Edmund King and Martyr', 'Saint Nicholas Cole Abbey',
    'St. James Garlickhythe', 'The Church Of St Martin Within Ludgate'}}
# Castle walls and towers, by a ring round them: rough stone with arrow slits and battlements, no windows or shops in
# them (but for HOUSES).
CASTLES = {'london': [((3835, -1560), (4050, -1560), (4050, -1335), (3835, -1335))]}
HOUSES = {'Waterloo Block', 'New Armouries', 'Royal Regiment of Fusiliers Headquarters'}


# Squares paved by their landmark's own model: the footpaths of the city's data that cross them, drawn as strips of
# tarmac, are cut away. Trafalgar Square, from its kerb to the National Gallery's front.
SQUARES = {'london': [((351.4, -1410.6), 345.2, [(-52, 3), (-51, 8.4), (-26.7, 17), (1, 21), (29, 15.6), (50.5, 7.4), (52, 3), (52, -101), (-52, -101)])]}


def area(r):
    return sum(r[i][0] * r[(i + 1) % len(r)][1] - r[(i + 1) % len(r)][0] * r[i][1] for i in range(len(r))) / 2


def centroid(r):
    a = area(r)
    if abs(a) < 1e-6:
        return (sum(p[0] for p in r) / len(r), sum(p[1] for p in r) / len(r))
    x = y = 0
    for p, q in zip(r, r[1:] + r[:1]):
        f = p[0] * q[1] - q[0] * p[1]
        x += (p[0] + q[0]) * f
        y += (p[1] + q[1]) * f
    return (x / (6 * a), y / (6 * a))


def inside(p, r):
    c = False
    for a, b in zip(r, r[1:] + r[:1]):
        if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < a[0] + (p[1] - a[1]) * (b[0] - a[0]) / (b[1] - a[1]):
            c = not c
    return c


def around(r):
    return sum(math.dist(a, b) for a, b in zip(r, r[1:] + r[:1]))


def seg_dist(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    l = dx * dx + dy * dy
    t = 0 if l == 0 else max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l))
    return math.hypot(p[0] - a[0] - dx * t, p[1] - a[1] - dy * t)


def cut(ring, o, n):
    """The part of a ring on the side of the line through `o` that `n` points to."""
    out = []
    for a, b in zip(ring, ring[1:] + ring[:1]):
        da, db = ((p[0] - o[0]) * n[0] + (p[1] - o[1]) * n[1] for p in (a, b))
        if da >= -0.06:
            out.append(a)
        if (da > 0.06 and db < -0.06) or (da < -0.06 and db > 0.06):
            t = da / (da - db)
            out.append([round(a[0] + (b[0] - a[0]) * t, 1), round(a[1] + (b[1] - a[1]) * t, 1)])
    return out


def outside(line, ring):
    """A street's line less what runs through a building: its stretches outside it, to its walls."""
    pts = []
    for a, b in zip(line, line[1:]):
        n = max(1, math.ceil(math.dist(a, b)))
        pts += [([a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n], k == 0) for k in range(n)]
    pts.append((line[-1], True))
    runs, run = [], []
    for p, corner in pts:
        if inside(p, ring):
            if run:
                runs.append(run)
            run = []
        else:
            run.append((p, corner))
    if run:
        runs.append(run)
    out = []
    for run in runs:
        keep = [[round(p[0], 1), round(p[1], 1)] for i, (p, corner) in enumerate(run) if corner or i in (0, len(run) - 1)]
        if len(keep) > 1 and sum(math.dist(a, b) for a, b in zip(keep, keep[1:])) >= 3:
            out.append(keep)
    return out


def special(J, styles):
    n = 0
    for s in SPECIAL.get(areas.NAME, []):
        found = [b for b in J['buildings'] if (b.get('n') == s['name'] if 'name' in s else b.get('m', 0) < 0.5 and inside(s['at'], b['p']))]
        if len(found) != 1:
            print(f'  looks: {len(found)} buildings where one was meant: {s}')
            continue
        b, before = found[0], json.dumps(found[0])
        b['s'] = styles[s['style']]
        if 'h' in s:
            b['h'] = s['h']
            b.pop('o', None)
            b.pop('d', None)
        if 'back' in s:
            a, e, deep = s['back']
            l = math.dist(a, e)
            back = ((e[1] - a[1]) / l, -(e[0] - a[0]) / l)             # out of one side of the wall…
            c = centroid(b['p'])
            if (c[0] - a[0]) * back[0] + (c[1] - a[1]) * back[1] < 0:  # …the building's
                back = (-back[0], -back[1])
            b['p'] = cut(b['p'], (a[0] + back[0] * deep, a[1] + back[1] * deep), (-back[0], -back[1]))
            streets = []
            for t in J['streets']:
                if t['w'] < 4 and any(inside([(p[0] + q[0]) / 2, (p[1] + q[1]) / 2], b['p']) for p, q in zip(t['p'], t['p'][1:])):
                    streets += [{**t, 'p': q} for q in outside(t['p'], b['p'])]
                else:
                    streets.append(t)
            n += streets != J['streets']
            J['streets'] = streets
        n += json.dumps(b) != before
    return n


def stones(J, styles):
    """The churches of `STEEPLES` as churches, and the castles' stone walls without windows."""
    n = 0
    for b in J['buildings']:
        before = json.dumps(b)
        if b.get('n') in STEEPLES.get(areas.NAME, ()):
            if 'o' in b:
                b['h'], b['r'] = b.pop('o')
            b['k'] = 2
        elif b['s'] == styles['portland-stone'] and b.get('n') not in HOUSES and any(inside(centroid(b['p']), r) for r in CASTLES.get(areas.NAME, ())):
            b['s'] = styles['castle']
        n += json.dumps(b) != before
    return n


def squares(J):
    n = 0
    for at, yaw, ring in SQUARES.get(areas.NAME, ()):
        c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        ring = [(at[0] + x * c - z * s, at[1] + x * s + z * c) for x, z in ring]
        streets = []
        for t in J['streets']:
            if t['w'] <= 4 and any(inside([p[k] + (q[k] - p[k]) * i / 10 for k in (0, 1)], ring) for p, q in zip(t['p'], t['p'][1:]) for i in range(11)):
                streets += [{**t, 'p': q} for q in outside(t['p'], ring)]
                n += 1
            else:
                streets.append(t)
        J['streets'] = streets
        lakes = [l for l in J['lakes'] if not inside(centroid(l['p']), ring)]      # and its fountains' ponds: the model has its own
        n += len(J['lakes']) - len(lakes)
        J['lakes'] = lakes
    return n


def stacks(B):
    """The podiums and the parts that stand on each: [(podium, [parts])], by index."""
    ground = [i for i, b in enumerate(B) if b.get('m', 0) < 0.5]
    box = {i: (min(p[0] for p in B[i]['p']), min(p[1] for p in B[i]['p']), max(p[0] for p in B[i]['p']), max(p[1] for p in B[i]['p'])) for i in ground}
    on = {}
    for i, b in enumerate(B):
        if b.get('m', 0) < 0.5:
            continue
        c = centroid(b['p'])
        under = [j for j in ground if box[j][0] <= c[0] <= box[j][2] and box[j][1] <= c[1] <= box[j][3] and inside(c, B[j]['p'])]
        if under:
            on.setdefault(min(under, key=lambda j: (abs(area(B[j]['p'])), j)), []).append(i)
    return sorted(on.items())


def masses(B, podium, parts):
    """The parts on a podium by the masses they make: those that start at its roof and overlap or touch, tier by tier."""
    left, out = [i for i in parts if abs(B[i]['m'] - B[podium]['h']) <= 0.5], []

    def touch(a, b):
        return (any(inside(p, b) for p in a + [centroid(a)]) or any(inside(p, a) for p in b + [centroid(b)])
                or any(seg_dist(p, c, d) < 1.5 for p in a for c, d in zip(b, b[1:] + b[:1]))
                or any(seg_dist(p, c, d) < 1.5 for p in b for c, d in zip(a, a[1:] + a[:1])))
    while left:
        mass, new = [], [left.pop(0)]
        while new:
            i = new.pop()
            mass.append(i)
            near = [j for j in left if touch(B[i]['p'], B[j]['p'])]
            left = [j for j in left if j not in near]
            new += near
        out.append(sorted(mass))
    return out


def towers(B, groups, styles):
    n = 0
    for podium, parts in groups:
        for mass in masses(B, podium, parts) if len(set(B[i]['s'] for i in parts)) > 1 else []:
            wall = {}
            for i in mass:
                b = B[i]
                wall[b['s']] = wall.get(b['s'], 0) + around(b['p']) * (b['h'] - b['m'])
            if len(wall) < 2 or max(B[i]['h'] for i in mass) < 25:
                continue
            glass = styles['glass']                       # with a fifth of it in glass, it's a glass tower
            style = glass if wall.get(glass, 0) >= 0.2 * sum(wall.values()) else max(sorted(wall), key=lambda s: wall[s])
            for i in mass:
                n += B[i]['s'] != style
                B[i]['s'] = style
    return n


def dice(p):
    """A number from where a building stands: the same every time."""
    h = (round(p[0]) * 73856093 ^ round(p[1]) * 19349663) & 0xffffffff
    h = (h ^ h >> 13) * 1274126177 & 0xffffffff
    return h ^ h >> 16


def offices(B, groups, styles, kit):
    names = {v: k for k, v in styles.items()}
    low, high = kit['numbers']['period.low'], kit['numbers']['period.high']
    deep, long = kit['numbers']['period.depth'], kit['numbers']['period.length']

    def period(b):
        # As the game tells one (CityWorld's `isPeriod`), with a little to spare.
        if b.get('k', 0) or b.get('n') or b.get('m', 0) > 0 or not kit['styles'][b['s']].get('period') or not low <= b['h'] <= high:
            return False
        ring = b['p']
        turn = max(((q[0] - p[0], q[1] - p[1]) for p, q in zip(ring, ring[1:] + ring[:1])), key=lambda d: math.hypot(*d))
        l = math.hypot(*turn)
        u = (turn[0] / l, turn[1] / l)
        along, across = ([p[0] * x + p[1] * y for p in ring] for x, y in (u, (-u[1], u[0])))
        span = max(max(along) - min(along), max(across) - min(across))
        return span >= long - 0.5 and abs(area(ring)) / span <= deep + 1

    def tall(top, c):
        return top >= 35 or (top >= 25 and dice(c) % 3 != 0)

    def dress(b, c):
        fronts = OFFICES.get(names.get(b['s']))
        if not fronts or b.get('k', 0) or b.get('n') in KEEP:
            return 0
        b['s'] = styles[fronts[(dice(c) >> 8) % len(fronts)]]
        return 1

    n, done = 0, set()
    for podium, parts in groups:
        done.update([podium], parts)
        c, b = centroid(B[podium]['p']), B[podium]
        if b.get('n') in KEEP or any(B[i].get('n') in KEEP for i in parts) or period(b):
            continue
        whole, left = [podium], sorted(parts, key=lambda i: (B[i]['m'], i))
        for i in left:                               # what stands on it, tier on tier (not an office at a station's end)
            if any(abs(B[i]['m'] - B[j]['h']) <= 2.1 for j in whole):
                whole.append(i)
        if tall(max(B[i]['h'] for i in whole), c):
            n += sum(dress(B[i], c) for i in whole)
    for i, b in enumerate(B):
        c = centroid(b['p'])
        if i not in done and b.get('m', 0) < 0.5 and abs(area(b['p'])) >= 100 and not period(b) and tall(b['h'], c):
            n += dress(b, c)
    return n


def in_river(J, lines, near=60):
    """The buildings within `near` of a course with a corner in the river: the game stands them by their corners on land."""
    banks = J.get('thames') or []
    out = []
    for i, b in enumerate(J['buildings']):
        wet = sum(any(inside(p, r) for r in banks) for p in b['p'])
        if not wet:
            continue
        d = min(seg_dist(p, a, e) for p in b['p'] for l in lines for a, e in zip(l, l[1:]))
        if d <= near:
            out.append((i, b.get('n') or '-', round(d), wet, len(b['p'])))
    return out


def looks_step(J):
    kit = json.load(open(areas.path('map').rsplit('/', 1)[0] + '/city-kit.json'))
    styles = {s['name']: i for i, s in enumerate(kit['styles'])}
    B = J['buildings']
    a = special(J, styles) + stones(J, styles) + squares(J)
    groups = stacks(B)
    b = towers(B, groups, styles)
    c = offices(B, groups, styles, kit)
    print(f'looks: {a} buildings and paths put right, {b} parts of towers in their tower\'s style, {c} blocks in office fronts')
    lines = [r['points'] + r['points'][:1] for r in mapjson.load(areas.path('map'))['routes']]
    for i, name, d, wet, n in in_river(J, lines):
        print(f'  in the river: building {i} ({name}), {d} m from a course, {wet} of its {n} corners')


if __name__ == '__main__':
    path = areas.path('city')
    J = json.load(open(path))
    looks_step(J)
    if '--dry' not in sys.argv:
        s = json.dumps(J, separators=(',', ':'))
        if s != open(path).read():
            open(path, 'w').write(s)
            print(f'wrote {path} ({len(s) // 1024} KB)')
