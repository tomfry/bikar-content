"""Bodies for the creatures' script: one unbroken skin over a figure built of balls and tapering limbs.

A figure is a field (`Figure`): how far any point is from its surface, the balls and limbs run together with soft
joints, sockets and gashes scooped out. `mesh` lays a fine net over the surface and then takes corners away, the ones
that say least about the shape first, until it's down to the number of triangles asked for (Garland and Heckbert's
error quadrics). So a crowd's brute, its back-row version and its far one are the same body at three weights. Each
corner has the surface's own normal, and a shade: dark where the body folds. Plain Python 3, nothing to install.
"""

import heapq
import math


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _mul(a, k):
    return (a[0] * k, a[1] * k, a[2] * k)


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _len(a):
    return math.sqrt(_dot(a, a))


def _unit(a):
    n = _len(a) or 1.0
    return (a[0] / n, a[1] / n, a[2] / n)


class Figure:
    """The field. `both`: the figure is the same left and right (give its right half, x over 0). `soft`: how far (m)
    two pieces run together where they meet, unless a piece says otherwise."""

    def __init__(self, soft=0.06, both=True, floor=None):
        self.soft, self.both, self.floor = soft, both, floor
        self.pieces, self.scoops = [], []

    def ball(self, c, r, turn=None, soft=None, scoop=False):
        """An ellipsoid at `c`, radii `r` (a number: a sphere), turned by `turn` (degrees about x, y, z in turn)."""
        r = (r, r, r) if isinstance(r, (int, float)) else r
        rows = None
        if turn:
            x, y, z = (math.radians(a) for a in turn)
            cx, sx, cy, sy, cz, sz = math.cos(x), math.sin(x), math.cos(y), math.sin(y), math.cos(z), math.sin(z)
            m = ((cy * cz, sx * sy * cz - cx * sz, cx * sy * cz + sx * sz),
                 (cy * sz, sx * sy * sz + cx * cz, cx * sy * sz - sx * cz), (-sy, sx * cy, cx * cy))
            rows = tuple((m[0][i], m[1][i], m[2][i]) for i in range(3))
        least = min(r)

        def d(p):
            q = (p[0] - c[0], p[1] - c[1], p[2] - c[2])
            if rows:
                q = (_dot(rows[0], q), _dot(rows[1], q), _dot(rows[2], q))
            a, b, e = q[0] / r[0], q[1] / r[1], q[2] / r[2]
            k0 = math.sqrt(a * a + b * b + e * e)
            a, b, e = a / r[0], b / r[1], e / r[2]
            k1 = math.sqrt(a * a + b * b + e * e)
            return k0 * (k0 - 1.0) / k1 if k1 > 1e-9 else -least

        (self.scoops if scoop else self.pieces).append((d, self.soft if soft is None else soft, c, max(r)))
        return self

    def limb(self, pts, radii, soft=None, scoop=False):
        """Tapering limbs from point to point, a radius at each."""
        for a, b, ra, rb in zip(pts, pts[1:], radii, radii[1:]):
            ab = _sub(b, a)
            l2 = _dot(ab, ab) or 1e-9

            def d(p, a=a, ab=ab, l2=l2, ra=ra, rb=rb):
                q = (p[0] - a[0], p[1] - a[1], p[2] - a[2])
                t = _dot(q, ab) / l2
                t = 0.0 if t < 0 else 1.0 if t > 1 else t
                x, y, z = q[0] - ab[0] * t, q[1] - ab[1] * t, q[2] - ab[2] * t
                return math.sqrt(x * x + y * y + z * z) - (ra + (rb - ra) * t)

            mid = _mul(_add(a, b), 0.5)
            (self.scoops if scoop else self.pieces).append((d, self.soft if soft is None else soft, mid, max(ra, rb) + math.sqrt(l2) / 2))
        return self

    def at(self, p):
        """How far `p` is from the surface (under 0: inside)."""
        if self.both and p[0] < 0:
            p = (-p[0], p[1], p[2])
        v = None
        for d, k, c, r in self.pieces:
            if v is not None:  # too far off to matter
                x, y, z = p[0] - c[0], p[1] - c[1], p[2] - c[2]
                lim = v + k + r
                if lim > 0 and x * x + y * y + z * z > lim * lim * 1.2:
                    continue
            e = d(p)
            if v is None:
                v = e
            elif k <= 0:
                v = min(v, e)
            else:
                h = k - abs(v - e)
                v = min(v, e) - (h * h / (4 * k) if h > 0 else 0.0)
        for d, k, c, r in self.scoops:
            e = -d(p)
            h = k - abs(v - e)
            v = max(v, e) + (h * h / (4 * k) if h > 0 and k > 0 else 0.0)
        return v

    def normal(self, p, e=None):
        e = e or self.fine
        return _unit((self.at((p[0] + e, p[1], p[2])) - self.at((p[0] - e, p[1], p[2])),
                      self.at((p[0], p[1] + e, p[2])) - self.at((p[0], p[1] - e, p[2])),
                      self.at((p[0], p[1], p[2] + e)) - self.at((p[0], p[1], p[2] - e))))

    fine = 0.004  # metres: small beside anything on it
    wide = 1.0    # metres: half its width, about

    def shade(self, p, n, reach):
        """How open the surface is at `p`, 0.45 (deep in a fold) to 1."""
        k = 0.0
        for d, w in ((reach * 0.3, 0.5), (reach, 0.5)):
            k += w * max(0.0, min(1.0, self.at((p[0] + n[0] * d, p[1] + n[1] * d, p[2] + n[2] * d)) / d))
        return 0.42 + 0.58 * k

    def cast(self, p, d, far=100.0):
        """Where a ray from `p` along `d` meets the surface, or None."""
        d, t = _unit(d), 0.0
        for _ in range(200):
            q = _add(p, _mul(d, t))
            v = self.at(q)
            if v < self.fine * 0.2:
                return q
            t += v * 0.8
            if t > far:
                return None
        return None

    def net(self, lo, hi, h):
        """The fine net: corners and triangles over the box `lo`-`hi`, cells `h` across. A figure the same both sides
        has its right half laid, its edge on x 0."""
        if self.both:
            lo = (-h / 2, lo[1], lo[2])
        n = [int(math.ceil((hi[i] - lo[i]) / h)) + 1 for i in range(3)]
        val = {}
        near = h * 1.8  # a cell's reach: beyond it nothing can cross
        big = 4

        def point(i, j, k):
            return (lo[0] + i * h, lo[1] + j * h, lo[2] + k * h)

        live = []
        for i in range(0, n[0], big):
            for j in range(0, n[1], big):
                for k in range(0, n[2], big):
                    c = point(i + big / 2, j + big / 2, k + big / 2)
                    if abs(self.at(c)) < h * big * 1.0 + near:
                        live.append((i, j, k))

        def f(i, j, k):
            key = (i, j, k)
            v = val.get(key)
            if v is None:
                v = val[key] = self.at(point(i, j, k))
            return v

        corner, tris, pts = {}, [], []
        cells = [(i + a, j + b, k + c) for i, j, k in live for a in range(big) for b in range(big) for c in range(big)]
        edges = [((0, 0, 0), (1, 0, 0)), ((0, 1, 0), (1, 1, 0)), ((0, 0, 1), (1, 0, 1)), ((0, 1, 1), (1, 1, 1)),
                 ((0, 0, 0), (0, 1, 0)), ((1, 0, 0), (1, 1, 0)), ((0, 0, 1), (0, 1, 1)), ((1, 0, 1), (1, 1, 1)),
                 ((0, 0, 0), (0, 0, 1)), ((1, 0, 0), (1, 0, 1)), ((0, 1, 0), (0, 1, 1)), ((1, 1, 0), (1, 1, 1))]
        for i, j, k in cells:
            s, m = [0.0, 0.0, 0.0], 0
            for a, b in edges:
                va, vb = f(i + a[0], j + a[1], k + a[2]), f(i + b[0], j + b[1], k + b[2])
                if (va < 0) != (vb < 0):
                    t = va / (va - vb)
                    for x in range(3):
                        s[x] += a[x] + (b[x] - a[x]) * t
                    m += 1
            if m:
                p = point(i + s[0] / m, j + s[1] / m, k + s[2] / m)
                for _ in range(2):  # onto the surface itself
                    g = self.normal(p, h * 0.1)
                    d = max(-h / 2, min(h / 2, self.at(p)))
                    p = _sub(p, _mul(g, d))
                if self.both and i == 0:
                    p = (0.0, p[1], p[2])
                if self.floor is not None and p[1] < self.floor:
                    p = (p[0], self.floor, p[2])
                corner[i, j, k] = len(pts)
                pts.append(p)
        for (i, j, k) in list(corner):
            v = f(i, j, k)
            for axis in range(3):
                q = [i, j, k]
                q[axis] += 1
                w = f(*q)
                if (v < 0) == (w < 0):
                    continue
                u, o = [(1, 2), (2, 0), (0, 1)][axis]
                ring = []
                for du, do in ((0, 0), (1, 0), (1, 1), (0, 1)):
                    c = [i, j, k]
                    c[u] -= du
                    c[o] -= do
                    ring.append(corner.get(tuple(c)))
                if None in ring:
                    continue
                if v > 0:
                    ring.reverse()
                a, b, c, d = ring
                if _len(_sub(pts[a], pts[c])) <= _len(_sub(pts[b], pts[d])):
                    tris += [(a, b, c), (a, c, d)]
                else:
                    tris += [(b, c, d), (b, d, a)]
        return pts, tris

    def mesh(self, lo, hi, h, count, care=None):
        """The skin at `count` triangles (the whole figure's). `care`: a function of a place, how much more its shape
        matters there than elsewhere (a face: 4). Returns its corners and triangles, both halves."""
        pts, tris = whole(*self.net(lo, hi, h))
        pts, tris = thin(pts, tris, count // 2 if self.both else count, care, self.both)
        if self.both:
            other = {}
            for i, p in enumerate(list(pts)):
                if abs(p[0]) < 1e-6:
                    other[i] = i
                else:
                    other[i] = len(pts)
                    pts.append((-p[0], p[1], p[2]))
            tris = tris + [(other[c], other[b], other[a]) for a, b, c in tris]
        return pts, tris


def whole(pts, tris):
    """The net without its crumbs: scraps of skin joined to nothing much."""
    root = list(range(len(pts)))

    def find(i):
        while root[i] != i:
            root[i] = root[root[i]]
            i = root[i]
        return i

    for a, b, c in tris:
        root[find(b)] = find(a)
        root[find(c)] = find(a)
    many = {}
    for t in tris:
        many[find(t[0])] = many.get(find(t[0]), 0) + 1
    return pts, [t for t in tris if many[find(t[0])] > 0.03 * len(tris)]


def thin(pts, tris, count, care=None, edge0=False):
    """Takes corners away until `count` triangles are left, keeping the shape as near as it can."""
    pts = list(pts)
    faces = {i: t for i, t in enumerate(tris) if len(set(t)) == 3}
    around = [set() for _ in pts]
    for i, t in faces.items():
        for v in t:
            around[v].add(i)
    size = max(_len(_sub(pts[t[0]], pts[t[1]])) for t in faces.values())
    Q = [[0.0] * 10 for _ in pts]
    box = [(min(p[i] for p in pts), max(p[i] for p in pts)) for i in range(3)]

    def plane(n, d, w):
        a, b, c = n
        return [w * x for x in (a * a, a * b, a * c, a * d, b * b, b * c, b * d, c * c, c * d, d * d)]

    def put(v, q):
        Q[v] = [x + y for x, y in zip(Q[v], q)]

    def area(t):
        a, b, c = (pts[v] for v in t)
        return _cross(_sub(b, a), _sub(c, a))

    for t in faces.values():
        x = area(t)
        l = _len(x)
        if l < 1e-15:
            continue
        n = _mul(x, 1 / l)
        for v in t:
            w = l * (care(pts[v]) if care else 1.0)
            put(v, plane(n, -_dot(n, pts[t[0]]), w))
    rim = [edge0 and abs(p[0]) < 1e-9 for p in pts]
    for v, r in enumerate(rim):
        if r:
            put(v, plane((1.0, 0.0, 0.0), 0.0, 40 * size * size))

    def cost(q, p):
        x, y, z = p
        return (q[0] * x * x + 2 * q[1] * x * y + 2 * q[2] * x * z + 2 * q[3] * x + q[4] * y * y + 2 * q[5] * y * z
                + 2 * q[6] * y + q[7] * z * z + 2 * q[8] * z + q[9])

    def best(a, b):
        q = [x + y for x, y in zip(Q[a], Q[b])]
        pa, pb = pts[a], pts[b]
        l = _len(_sub(pa, pb))
        mid = _mul(_add(pa, pb), 0.5)
        options = [mid, pa, pb]
        m = ((q[0], q[1], q[2]), (q[1], q[4], q[5]), (q[2], q[5], q[7]))
        c0 = _cross(m[1], m[2])
        det = _dot(m[0], c0)
        tr = q[0] + q[4] + q[7]
        if abs(det) > 1e-5 * tr * tr * tr:
            r = (-q[3], -q[6], -q[8])
            c1, c2 = _cross(m[2], m[0]), _cross(m[0], m[1])
            o = tuple((r[0] * c0[i] + r[1] * c1[i] + r[2] * c2[i]) / det for i in range(3))
            if _len(_sub(o, mid)) < l * 0.9:
                options.append(tuple(max(lo, min(hi, x)) for x, (lo, hi) in zip(o, box)))
        if rim[a] or rim[b]:
            options = [(0.0, o[1], o[2]) for o in options]
            if not rim[a]:
                options = [pb]
            elif not rim[b]:
                options = [pa]
        p = min(options, key=lambda o: cost(q, o))
        return max(0.0, cost(q, p)) + 1e-5 * l * l * tr + 1e-12 * l, p, q

    def ring(v):
        return {u for f in around[v] for u in faces[f]} - {v}

    stamp = [0] * len(pts)
    heap = []

    def push(a, b):
        if a > b:
            a, b = b, a
        c, p, _ = best(a, b)
        heapq.heappush(heap, (c, a, b, stamp[a], stamp[b], p))

    seen = set()
    for t in faces.values():
        for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
            if (min(a, b), max(a, b)) not in seen:
                seen.add((min(a, b), max(a, b)))
                push(a, b)
    while len(faces) > count and heap:
        c, a, b, sa, sb, p = heapq.heappop(heap)
        if stamp[a] != sa or stamp[b] != sb or not around[a] or not around[b]:
            continue
        shared = around[a] & around[b]
        if not shared or len(ring(a) & ring(b)) != len(shared) or (rim[a] and rim[b] and len(shared) != 1):
            continue
        if len(faces) <= 8:
            break
        after = [frozenset(a if u == b else u for u in faces[f]) for f in (around[a] | around[b]) - shared]
        bad = len(set(after)) < len(after)
        for v in (a, b):
            for f in around[v] - shared:
                t = faces[f]
                was = area(t)
                q = [p if u == v else pts[u] for u in t]
                e1, e2, e3 = _sub(q[1], q[0]), _sub(q[2], q[0]), _sub(q[2], q[1])
                now = _cross(e1, e2)
                ln = _len(now)
                if _dot(was, now) < 0.25 * _len(was) * ln or ln < 0.06 * max(_dot(e1, e1), _dot(e2, e2), _dot(e3, e3)):
                    bad = True
                    break
            if bad:
                break
        if bad:
            continue
        for f in shared:
            for v in faces[f]:
                around[v].discard(f)
            del faces[f]
        for f in around[b]:
            faces[f] = tuple(a if u == b else u for u in faces[f])
            around[a].add(f)
        around[b] = set()
        Q[a] = [x + y for x, y in zip(Q[a], Q[b])]
        pts[a] = p
        rim[a] = rim[a] or rim[b]
        stamp[a] += 1
        stamp[b] += 1
        for u in ring(a):
            push(a, u)
    same = {}  # corners all but on top of each other are one
    for v in {v for t in faces.values() for v in t}:
        for u in ring(v):
            if u < v and _len(_sub(pts[u], pts[v])) < 0.04 * size:
                same[v] = same.get(u, u)
    faces = {i: tuple(same.get(v, v) for v in t) for i, t in faces.items()}
    faces = {frozenset(t): t for t in faces.values() if len(set(t)) == 3}
    keep = {}
    out = []
    for t in faces.values():
        out.append(tuple(keep.setdefault(v, len(keep)) for v in t))
    return [pts[v] for v in keep], out
