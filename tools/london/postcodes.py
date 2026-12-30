#!/usr/bin/env python3
"""The postcode district of every street London's courses ride, for its street signs: London's nameplate form, the name
in black and the district in red ("ABBEY ROAD NW8").

    python3 tools/london/postcodes.py            # write the districts into Maps/london/signs.json (`areas`)
    python3 tools/london/postcodes.py --check    # only print them

A street's district is read from the buildings beside it where the course rides it: OpenStreetMap's `addr:postcode`
on the buildings within 100 m of the course along that street (in the cached fabric tiles), those addressed to the
street itself first, the commonest district winning. Only the district goes on the sign (EC3N 4AB is EC3, SW1A 2AA is
SW1), as London's nameplates show it. The same name in two places (York Road by the London Eye, SE1, and York Road in
Battersea, SW11) takes the district of the stretch the courses ride. A street with no addressed building near it gets
no district, and its sign shows the name alone. The plate's look is the sign kit's `street` style, which this keeps.

Data © OpenStreetMap contributors (ODbL)."""
import collections, glob, json, math, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # its neighbours, under python3 -I too
import areas
import mapjson

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
SIGNS = os.path.join(ROOT, 'Maps', areas.NAME, 'signs.json')
LAT0, LON0 = areas.origin()
KX = math.cos(math.radians(LAT0)) * 111320
DISTRICT = re.compile(r'^([A-Z]{1,2}\d{1,2})[A-Z]?\s*\d[A-Z]{2}$')
REACH = 100.0
CELL = 100.0
STYLE = {'plate': '#f7f5ef', 'edge': '#151517', 'ink': '#151517', 'area': '#c8102e', 'corners': 'notched'}


def addressed():
    """Every addressed thing in the tiles: (x, y, its street, its district)."""
    out, seen = [], set()
    for path in sorted(glob.glob(os.path.join(areas.cache(), 'fabric-*.json'))):
        for e in json.load(open(path)).get('elements', []):
            t = e.get('tags', {})
            pc = t.get('addr:postcode')
            if not pc or (e['type'], e['id']) in seen:
                continue
            m = DISTRICT.match(pc.strip().upper())
            if not m:
                continue
            g = e.get('geometry') or ([{'lat': e['lat'], 'lon': e['lon']}] if 'lat' in e else None)
            if e['type'] == 'relation':
                g = [q for mm in e.get('members', []) if mm.get('role') == 'outer' for q in mm.get('geometry', [])]
            if not g:
                continue
            seen.add((e['type'], e['id']))
            x = sum((q['lon'] - LON0) * KX for q in g) / len(g)
            y = sum((LAT0 - q['lat']) * 110574 for q in g) / len(g)
            out.append((x, y, t.get('addr:street', ''), m.group(1)))
    return out


def course_streets():
    """Every course's streets, each as the points of the course along it: {(course, name): [(x, y)]}."""
    out = collections.defaultdict(list)
    for r in mapjson.load(areas.path('map'))['routes']:
        enum, line = r['id'], [tuple(p) for p in r['points']]
        spans = [(s['start'], s['name']) for s in r.get('streets', [])]
        if not line or not spans:
            continue
        cum = [0.0]
        for a, b in zip(line, line[1:] + line[:1]):
            cum.append(cum[-1] + math.dist(a, b))
        lap = cum[-1]
        for k, (u, name) in enumerate(spans):
            u1 = spans[k + 1][0] if k + 1 < len(spans) else 1.0
            s0, s1 = u * lap, u1 * lap
            for i, p in enumerate(line):
                if s0 <= cum[i] < s1:
                    out[(enum, name)].append(p)
    return out


def main():
    things = addressed()
    grid = collections.defaultdict(list)
    for t in things:
        grid[(int(t[0] // CELL), int(t[1] // CELL))].append(t)
    found = {}
    votes = collections.defaultdict(collections.Counter)
    for (course, name), pts in sorted(course_streets().items()):
        own, any_ = collections.Counter(), collections.Counter()
        seen = set()
        for p in pts:
            cx, cy = int(p[0] // CELL), int(p[1] // CELL)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for t in grid[(cx + dx, cy + dy)]:
                        if id(t) in seen or math.dist(p, t[:2]) > REACH:
                            continue
                        seen.add(id(t))
                        any_[t[3]] += 1
                        if t[2] == name:
                            own[t[3]] += 1
        pick = own or any_
        if pick:
            d, n = pick.most_common(1)[0]
            votes[name][d] += n
            found[(course, name)] = (d, 'its own addresses' if own else 'the addresses beside it', dict(pick.most_common(3)))
    out = {}
    for name, c in sorted(votes.items()):
        d = c.most_common(1)[0][0]
        out[name] = d
        if len(c) > 1:
            print(f'{name}: {dict(c)} -> {d} (different stretches disagree; the one most ridden past wins)')
    for (course, name), (d, how, c) in sorted(found.items()):
        print(f'{course:9s} {name:32s} {d:5s} from {how} {c}')
    missing = sorted({n for (_, n) in course_streets()} - set(out))
    print(f'{len(out)} streets with a district; none near: {missing}')
    if '--check' in sys.argv:
        return
    # Only the kit's `street` and `areas` are this tool's: the rest of signs.json stays as it's written.
    text = open(SIGNS).read()
    kit = json.loads(text)
    body = text[:text.rindex('}')].rstrip()
    for key in ('areas', 'street'):
        if key in kit:
            body = body[:body.index(f'"{key}":')].rstrip().rstrip(',')
    street = kit.get('street', STYLE)
    rows = [f'    {json.dumps(n, ensure_ascii=False)}: {json.dumps(d)}' for n, d in sorted(out.items())]
    text = (body + ',\n  "street": ' + json.dumps(street, ensure_ascii=False) + ',\n  "areas": {\n' + ',\n'.join(rows) + '\n  }\n}\n')
    json.loads(text)
    open(SIGNS, 'w').write(text)
    print(f'wrote {os.path.relpath(SIGNS, ROOT)}: {len(out)} districts')


if __name__ == '__main__':
    main()
