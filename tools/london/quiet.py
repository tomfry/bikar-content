#!/usr/bin/env python3
"""Small scenes beside Richmond Park's road (Maps/richmond/scenes, placed by its props.json): one every 250 m or so,
where the park's own trees, water, paths and buildings leave room for it, behind the race's barriers.

    python3 tools/london/quiet.py          (from the content repository) writes Maps/richmond/props.json"""
import json, math, os
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, '..', '..')
EVERY, KERB = 250, 5.0
# Each scene's reach (m), and how far its middle stands from the edge of the road.
KINDS = {'rug-picnic': 2.6, 'riders-resting': 3.4, 'puncture': 2.2, 'camper': 3.2, 'deer-watch': 2.4, 'puncture-b': 2.2}
ORDER = ('rug-picnic', 'riders-resting', 'puncture', 'deer-watch', 'camper', 'puncture-b', 'rug-picnic', 'deer-watch', 'riders-resting', 'puncture-b', 'rug-picnic', 'puncture', 'riders-resting')


def near(p, line):
    best = 1e9
    for a, b in zip(line, line[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]; l = dx * dx + dy * dy
        t = max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l)) if l else 0
        best = min(best, math.hypot(p[0] - a[0] - dx * t, p[1] - a[1] - dy * t))
    return best


def inside(p, poly):
    hit = False
    for a, b in zip(poly, poly[1:] + poly[:1]):
        if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < (b[0] - a[0]) * (p[1] - a[1]) / (b[1] - a[1]) + a[0]: hit = not hit
    return hit


def main():
    city = json.load(open(os.path.join(ROOT, 'Cities/Richmond/richmond.json'))); m = json.load(open(os.path.join(ROOT, 'Maps/richmond/map.json')))
    route = m['routes'][0]; P = route['points'] + route['points'][:1]
    trees, cell = {}, 12
    for t in city['trees']: trees.setdefault((int(t[0] // cell), int(t[1] // cell)), []).append(t)
    polys = [x['p'] for x in city['buildings'] + city['lakes']]; ways = [(x['p'], x['w'] / 2) for x in city['streets']]
    marks = [x['at'] for x in m['world']['landmarks']]
    def room(p, r):
        i, j = int(p[0] // cell), int(p[1] // cell)
        if any(math.hypot(t[0] - p[0], t[1] - p[1]) < r + .7 for a in (-1, 0, 1) for b in (-1, 0, 1) for t in trees.get((i + a, j + b), [])): return False
        if any(math.dist(p, k) < r + 30 for k in marks) or near(p, P) < KERB + r + 2.6: return False
        if any(math.dist(p, q[0]) < 150 and (inside(p, q) or near(p, q + q[:1]) < r + 1) for q in polys): return False
        return not any(near(p, q) < w + r + .5 for q, w in ways if min(math.dist(p, c) for c in q) < 120 and near(p, q) > .1)
    s, stops = 0.0, []
    for a, b in zip(P, P[1:]):
        l = math.dist(a, b); u = ((b[0] - a[0]) / l, (b[1] - a[1]) / l); k = 0
        while k < l: stops.append((s + k, (a[0] + u[0] * k, a[1] + u[1] * k), u)); k += 4
        s += l
    out, last, n = [], -120.0, 0
    for at, p, u in stops:
        if at - last < EVERY * (.8 + .4 * (n * 7 % 11) / 10) or at < 90 or at > s - 90: continue
        name = ORDER[n % len(ORDER)]; r = KINDS[name]; found = None
        for side in ((1, -1) if n % 2 else (-1, 1)):
            for out_by in (KERB + r + 3.2, KERB + r + 4.6):
                q = (p[0] - u[1] * side * out_by, p[1] + u[0] * side * out_by)          # y is south: the right of the way it goes
                if found is None and room(q, r): found = (q, side)
        if not found: continue
        (x, y), side = found; yaw = math.degrees(math.atan2(u[0], -u[1])) + (0 if side > 0 else 180)
        out.append({'scene': name, 'at': [round(x, 1), round(y, 1)], 'yaw': round(yaw % 360, 1), 'clear': round(r + 1, 1)}); last = at; n += 1
        print('%5d m  %-15s %s' % (at, name, 'right' if side > 0 else 'left'))
    with open(os.path.join(ROOT, 'Maps/richmond/props.json'), 'w') as f: f.write('{ "props": [\n' + ',\n'.join('  ' + json.dumps(x) for x in out) + '\n] }\n')


if __name__ == '__main__': main()
