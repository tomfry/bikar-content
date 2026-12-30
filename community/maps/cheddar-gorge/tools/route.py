"""Routes a loop through waypoints over OSM roads (Dijkstra, RoadRouter's costs) and writes a GPX.
   python3 -I route.py roads.json <name> out.gpx"""
import json, sys, math, heapq, collections

LAT0, LON0 = 51.2794, -2.7421
KX = math.cos(math.radians(LAT0)) * 111320; KY = 111320
def xy(lat, lon): return ((lon - LON0) * KX, (LAT0 - lat) * KY)   # x east, y south
def ll(x, y): return (LAT0 - y / KY, LON0 + x / KX)

COST = {'trunk': 1.6, 'trunk_link': 1.6, 'primary': 1.15, 'primary_link': 1.15}
ROUTES = {
    # A: up the gorge, along the B3135, down New Road (Draycott Steep) to Draycott, the A371 back to Cheddar.
    'A': [(51.2797, -2.7731), (51.2875, -2.7442), (51.2769, -2.7251), (51.2700, -2.7098), (51.2647, -2.7030),
          (51.2600, -2.7300), (51.2568, -2.7518), (51.2650, -2.7650), (51.2737, -2.7748), (51.2797, -2.7731)],
    # B1: up the gorge, the B3371 and the lanes to Charterhouse, Tynings Lane and Longbottom to Shipham, Shipham Road down.
    'B1': [(51.2797, -2.7731), (51.2875, -2.7442), (51.2769, -2.7251), (51.2839, -2.7065), (51.2940, -2.7132),
           (51.2992, -2.7160), (51.2985, -2.7216), (51.3044, -2.7481), (51.3049, -2.7615), (51.3028, -2.7637),
           (51.3068, -2.7762), (51.3059, -2.7969), (51.2998, -2.7916), (51.2875, -2.7902), (51.2797, -2.7731)],
    # B2: as B1 to Tynings Lane, then Warrens Hill Road straight down into Cheddar.
    'B2': [(51.2797, -2.7731), (51.2875, -2.7442), (51.2769, -2.7251), (51.2839, -2.7065), (51.2940, -2.7132),
           (51.2992, -2.7160), (51.2985, -2.7216), (51.3044, -2.7481), (51.3049, -2.7615), (51.3028, -2.7637),
           (51.2984, -2.7698), (51.2977, -2.7743), (51.2797, -2.7731)],
}

def load(path):
    j = json.load(open(path))
    nodes = {}; pos = []; adj = collections.defaultdict(list)
    def nid(p):
        k = (round(p['lat'], 7), round(p['lon'], 7))
        if k not in nodes: nodes[k] = len(pos); pos.append(xy(*k))
        return nodes[k]
    for w in j['elements']:
        if w['type'] != 'way' or 'geometry' not in w: continue
        t = w['tags']; c = COST.get(t['highway'], 1.0)
        if t.get('access') in ('private', 'no') or t.get('bicycle') == 'no': continue
        ow = 0
        v = t.get('oneway:bicycle') or t.get('oneway') or ('yes' if t.get('junction') == 'roundabout' else 'no')
        if v in ('yes', 'true', '1'): ow = 1
        elif v in ('-1', 'reverse'): ow = -1
        label = t.get('name') or t.get('ref') or t['highway']
        ids = [nid(p) for p in w['geometry']]
        for a, b in zip(ids, ids[1:]):
            d = math.dist(pos[a], pos[b])
            if ow >= 0: adj[a].append((b, d * c, label, t.get('ref', ''), t['highway']))
            if ow <= 0: adj[b].append((a, d * c, label, t.get('ref', ''), t['highway']))
    return pos, adj

def nearest(pos, adj, p):
    return min((i for i in adj), key=lambda i: math.dist(pos[i], p))

def dijkstra(pos, adj, s, t, banned=frozenset()):
    dist = {s: 0}; prev = {}; q = [(0, s)]
    while q:
        d, u = heapq.heappop(q)
        if u == t: break
        if d > dist[u]: continue
        for v, w, label, ref, hw in adj[u]:
            if (u, v) in banned: w *= 50
            nd = d + w
            if nd < dist.get(v, 1e18): dist[v] = nd; prev[v] = (u, label, ref, hw); heapq.heappush(q, (nd, v))
    path = [t]; labels = []
    while path[-1] != s:
        u, label, ref, hw = prev[path[-1]]; labels.append((label, ref, hw)); path.append(u)
    return path[::-1], labels[::-1]

def main():
    pos, adj = load(sys.argv[1]); name = sys.argv[2]
    wps = [nearest(pos, adj, xy(*p)) for p in ROUTES[name]]
    full = [wps[0]]; labs = []; used = set()
    for a, b in zip(wps, wps[1:]):
        p, l = dijkstra(pos, adj, a, b, frozenset(used))
        for u, v in zip(p, p[1:]): used.add((v, u))   # discourage riding straight back along a road
        full += p[1:]; labs += l
    pts = [pos[i] for i in full]
    total = 0; segs = []
    for (a, b), lab in zip(zip(pts, pts[1:]), labs):
        d = math.dist(a, b); total += d
        if segs and segs[-1][0] == lab: segs[-1][1] += d
        else: segs.append([lab, d, total - d])
    print('%s: %.2f km' % (name, total / 1000))
    for lab, d, at in segs:
        if d > 60: print('   %6.0f m  %-24s %-6s %-12s %5.0f m' % (at, lab[0][:24], lab[1], lab[2], d))
    # Revisits (the same edge both ways) say the route doubles back.
    seen = set(); back = 0
    for u, v in zip(full, full[1:]):
        if (v, u) in seen: back += math.dist(pos[u], pos[v])
        seen.add((u, v))
    print('   ridden twice: %.0f m' % back)
    with open(sys.argv[3], 'w') as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<gpx version="1.1" creator="bikar-route" xmlns="http://www.topografix.com/GPX/1/1">\n')
        f.write('<trk><name>Cheddar Gorge</name><trkseg>\n')
        last = None
        for p in pts:
            if last is not None and math.dist(p, last) < 0.5: continue
            la, lo = ll(*p); f.write('<trkpt lat="%.7f" lon="%.7f"/>\n' % (la, lo)); last = p
        f.write('</trkseg></trk></gpx>\n')

main()
