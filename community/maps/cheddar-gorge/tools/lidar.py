#!/usr/bin/env python3
"""Cheddar Gorge's ground from the Environment Agency's LIDAR (the 1 m composite DTM, Open Government Licence v3.0).

    tools/london/.venv/bin/python community/maps/cheddar-gorge/tools/lidar.py fetch    # the 1 km tiles near the route
    tools/london/.venv/bin/python community/maps/cheddar-gorge/tools/lidar.py build    # heights.png, map.json

(From this repository's root, bikar-content: Content/ in a Bikar checkout.) `fetch` saves the DTM's 1 km tiles within
1.5 km of the route into tools/london/cache/lidar/dtm (shared with London's tools). `build` writes heights.png at 5 m cells over the map's box: the survey where it has the ground, eased into the
old grid (from terrain tiles, 10 m) over 250 m where it hasn't. Then it puts the road on the survey: each of the route's
legs keeps its length, name and kind, and takes its grade from the survey's ground along the road (smoothed over 30 m,
no leg over 12%); `startHeight` is the survey's at the start line. The lakes' levels are set 2 m under their shores.
It replaces fix_cheddar.py's steady climb: the survey has the gorge's floor where the terrain tiles had a plateau.

Needs the tool environment: python3 -m venv tools/london/.venv && tools/london/.venv/bin/pip install -r tools/london/requirements.txt
"""
import io, json, math, os, struct, subprocess, sys, tempfile, time, urllib.request, zlib
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
MAP = os.path.dirname(HERE)
# This repository (bikar-content), whose tools/london has the OS grid and the LIDAR cache.
CONTENT = os.path.normpath(os.path.join(MAP, '..', '..', '..'))
sys.path.insert(0, os.path.join(CONTENT, 'tools', 'london'))
import grid  # noqa: E402  (tools/london/grid.py: the OS grid, the shared LIDAR cache)

WCS = ('https://environment.data.gov.uk/spatialdata/lidar-composite-digital-terrain-model-dtm-1m/wcs?service=WCS'
       '&version=2.0.1&request=GetCoverage&CoverageId=13787b9a-26a4-4775-8523-806d13af58fc__Lidar_Composite_Elevation_DTM_1m'
       '&format=image/tiff&subset=E({e0},{e1})&subset=N({n0},{n1})')
CELL = 5.0          # the new grid's cell, metres
REACH = 1500.0      # tiles this near the route
FEATHER = 250.0     # metres over which the survey eases into the old grid
SMOOTH = 30.0       # the road's heights are averaged over this many metres
MAX_GRADE = 12.0


def load_map():
    return json.load(open(os.path.join(MAP, 'map.json')))


def frame(m):
    w = m['world']
    lat, lon = w['geo']['origin']
    ox, oy = w['box']['origin']
    return grid.Frame({'origin': [lat, lon], 'box': [ox, oy, w['box']['size']]})


def road(m, step=5.0):
    """The route's road as points every `step` metres along its control points (closed), and their distances."""
    pts = np.array(m['routes'][0]['points'], float)
    pts = np.vstack([pts, pts[:1]])
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    cum = np.concatenate([[0], np.cumsum(seg)])
    d = np.arange(0, cum[-1], step)
    x = np.interp(d, cum, pts[:, 0])
    y = np.interp(d, cum, pts[:, 1])
    return x, y, d, cum[-1]


def tiles_near(m, f):
    x, y, _, _ = road(m, 50)
    e, n = f.to_osgb(x, y)
    want = set()
    for ei, ni in zip(e, n):
        for ek in range(int((ei - REACH) // 1000), int((ei + REACH) // 1000) + 1):
            for nk in range(int((ni - REACH) // 1000), int((ni + REACH) // 1000) + 1):
                cx = min(max(ei, ek * 1000), ek * 1000 + 1000)
                cy = min(max(ni, nk * 1000), nk * 1000 + 1000)
                if math.hypot(cx - ei, cy - ni) <= REACH:
                    want.add((ek, nk))
    return sorted(want)


def fetch():
    import tifffile
    m = load_map()
    f = frame(m)
    os.makedirs(os.path.join(grid.LIDAR, 'dtm'), exist_ok=True)
    tiles = tiles_near(m, f)
    todo = [t for t in tiles if not os.path.exists(grid.tile_path('dtm', *t))]
    print(f'dtm: {len(todo)} of {len(tiles)} tiles to fetch', flush=True)
    for i, (ek, nk) in enumerate(todo):
        url = WCS.format(e0=ek * 1000, e1=ek * 1000 + 1000, n0=nk * 1000, n1=nk * 1000 + 1000)
        wait = 10
        for attempt in range(10):
            try:
                req = urllib.request.Request(url, headers={'User-Agent': 'bikar-map-tools'})
                body = urllib.request.urlopen(req, timeout=180).read()
                a = tifffile.imread(io.BytesIO(body)).astype(np.float32)
                if a.shape != (1000, 1000):
                    raise ValueError(f'shape {a.shape}')
                a[~np.isfinite(a) | (a < -500) | (a > 2000)] = grid.NODATA
                np.savez_compressed(grid.tile_path('dtm', ek, nk), a=a)
                time.sleep(1.5)
                break
            except Exception as e:
                print(f'dtm {ek}_{nk}: failed ({str(e)[:80]}); retrying in {wait} s', flush=True)
                time.sleep(wait)
                wait = min(wait * 2, 120)
        else:
            sys.exit(f'dtm {ek}_{nk}: gave up')
        if i % 10 == 9:
            print(f'dtm: {i + 1} of {len(todo)}', flush=True)
    print('dtm: done', flush=True)


# --- PNG, 16-bit greyscale, without a library ---------------------------------------------------------------------

def read_png16(path):
    """heights.png as a float array of its samples (0–65535), via sips's TIFF (tifffile reads that)."""
    import tifffile
    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, 'h.tif')
        subprocess.run(['sips', '-s', 'format', 'tiff', path, '--out', out], check=True, capture_output=True)
        a = tifffile.imread(out)
    if a.ndim == 3:
        a = a[..., 0]
    return a.astype(np.float64)


def write_png16(path, a):
    h, w = a.shape
    raw = b''.join(b'\x00' + row.astype('>u2').tobytes() for row in a)
    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xFFFFFFFF)
    png = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 16, 0, 0, 0, 0))
    png += chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b'')
    open(path, 'wb').write(png)


# --- The survey ------------------------------------------------------------------------------------------------------

class Survey:
    """The fetched DTM tiles, averaged to 2.5 m cells, sampled bilinearly in map metres (NaN where there's none)."""
    K = 4   # 1 m cells averaged 4 by 4

    def __init__(self, f, tiles):
        self.f = f
        es = [t[0] for t in tiles]; ns = [t[1] for t in tiles]
        self.e0, self.e1, self.n0, self.n1 = min(es), max(es) + 1, min(ns), max(ns) + 1
        side = 1000 // self.K
        self.a = np.full(((self.n1 - self.n0) * side, (self.e1 - self.e0) * side), np.nan, np.float32)
        for ek, nk in tiles:
            t = grid.tile('dtm', ek, nk)
            if t is None:
                continue
            t = np.where(t == grid.NODATA, np.nan, t)
            b = t.reshape(side, self.K, side, self.K)
            with np.errstate(invalid='ignore'):
                b = np.nanmean(b, axis=(1, 3)) if np.isnan(t).any() else b.mean(axis=(1, 3))
            r = (self.n1 - 1 - nk) * side
            c = (ek - self.e0) * side
            self.a[r:r + side, c:c + side] = b

    def at(self, x, y):
        from scipy.ndimage import map_coordinates
        e, n = self.f.to_osgb(np.asarray(x, float).ravel(), np.asarray(y, float).ravel())
        e, n = np.asarray(e), np.asarray(n)
        col = (e - self.e0 * 1000) / self.K - 0.5
        row = (self.n1 * 1000 - n) / self.K - 0.5
        filled = np.nan_to_num(self.a, nan=-9999.0)
        v = map_coordinates(filled, [row, col], order=1, mode='constant', cval=-9999.0)
        v[v < -500] = np.nan
        return v.reshape(np.shape(x))


def build():
    from scipy.ndimage import distance_transform_edt, uniform_filter1d
    m = load_map()
    f = frame(m)
    w = m['world']
    base = w['terrain']['base']
    tiles = [t for t in tiles_near(m, f) if os.path.exists(grid.tile_path('dtm', *t))]
    if not tiles:
        sys.exit('no tiles: run fetch first')
    survey = Survey(f, tiles)

    # The old grid, as it stands, for the ground the survey doesn't reach.
    old = read_png16(os.path.join(MAP, 'heights.png'))
    old_m = base['low'] + old / 65535.0 * (base['high'] - base['low'])
    ox, oy = base['origin']
    ocell = base['cell']

    size = w['box']['size']
    bx, by = w['box']['origin']
    n = int(round(size / CELL)) + 1
    xs = bx + np.arange(n) * CELL
    ys = by + np.arange(n) * CELL
    X, Y = np.meshgrid(xs, ys)
    print(f'grid: {n} x {n} at {CELL:g} m', flush=True)
    new = np.empty((n, n), np.float64)
    for r0 in range(0, n, 256):           # in strips, to keep the projection's arrays small
        new[r0:r0 + 256] = survey.at(X[r0:r0 + 256], Y[r0:r0 + 256])
    from scipy.ndimage import map_coordinates
    oldv = map_coordinates(old_m, [(Y - oy) / ocell, (X - ox) / ocell], order=1, mode='nearest')
    have = np.isfinite(new)
    # How far inside the survey each sample is: 1 from FEATHER metres in, easing to 0 at its edge.
    inside = distance_transform_edt(have) * CELL
    k = np.clip(inside / FEATHER, 0, 1)
    k = k * k * (3 - 2 * k)
    h = np.where(have, k * np.nan_to_num(new) + (1 - k) * oldv, oldv)
    print(f'survey covers {have.mean() * 100:.0f}% of the box; heights {h.min():.1f} to {h.max():.1f} m', flush=True)

    low = math.floor(h.min() - 1)
    high = math.ceil(h.max() + 1)
    q = np.clip(np.round((h - low) / (high - low) * 65535), 0, 65535).astype(np.uint16)
    write_png16(os.path.join(MAP, 'heights.png'), q)
    w['terrain']['base'] = {'cell': CELL, 'high': high, 'low': low, 'origin': [bx, by]}

    # The road on the survey: each leg's grade from the ground along it.
    r = m['routes'][0]
    x, y, d, total = road(m, 5.0)
    hr = survey.at(x, y)
    if np.isnan(hr).any():
        hr = np.where(np.isnan(hr), map_coordinates(old_m, [(y - oy) / ocell, (x - ox) / ocell], order=1, mode='nearest'), hr)
    win = int(round(SMOOTH / 5.0)) | 1
    hr = uniform_filter1d(np.concatenate([hr[-win:], hr, hr[:win]]), win)[win:-win]   # round the loop
    legs = r['legs']
    lens = np.array([l['length'] for l in legs], float)
    scale = total / lens.sum()
    ends = np.concatenate([[0], np.cumsum(lens)]) * scale
    hz = np.interp(ends, np.concatenate([d, [total]]), np.concatenate([hr, hr[:1]]))
    rise = np.diff(hz)
    carry = 0.0
    old_grades = [l['grade'] for l in legs]
    for i, l in enumerate(legs):
        want = rise[i] + carry
        g = max(-MAX_GRADE, min(MAX_GRADE, want / l['length'] * 100))
        g = round(g, 2)
        carry = want - g / 100 * l['length']
        l['grade'] = g
    # Whatever's left (rounding, a clamp) goes into the legs with the most room, so the lap climbs as it descends.
    for _ in range(200):
        if abs(carry) < 0.01:
            break
        sign = 1 if carry > 0 else -1
        def room(j):
            return (MAX_GRADE - sign * legs[j]['grade']) / 100 * legs[j]['length']
        i = max(range(len(legs)), key=room)
        before = legs[i]['grade']
        step = sign * min(room(i), abs(carry))
        legs[i]['grade'] = round(before + step / legs[i]['length'] * 100, 2)
        carry -= (legs[i]['grade'] - before) / 100 * legs[i]['length']
    net = sum(l['length'] * l['grade'] / 100 for l in legs)
    r['startHeight'] = round(float(hz[0]), 1)
    climb = sum(l['length'] * l['grade'] / 100 for l in legs if l['grade'] > 0)
    print(f'road: start {r["startHeight"]} m, climbs {climb:.0f} m a lap, net {net:+.2f} m; steepest leg '
          f'{max(l["grade"] for l in legs):.1f}% (was {max(old_grades):.1f}%)', flush=True)
    for l in legs:
        if l.get('name'):
            print(f'  {l["name"]}: {l["grade"]}% over {l["length"]:.0f} m', flush=True)

    # Lakes 2 m under their shores (the check keeps them 1.4 to 4 m under).
    for lake in w['terrain'].get('lakes', []):
        p = np.array(lake['points'], float)
        g = map_coordinates(h, [(p[:, 1] - by) / CELL, (p[:, 0] - bx) / CELL], order=1, mode='nearest')
        lake['level'] = round(float(min(np.median(g) - 2.0, g.min() - 1.5)), 1)

    json.dump(m, open(os.path.join(MAP, 'map.json'), 'w'), indent=2, sort_keys=True, ensure_ascii=False)
    print('wrote heights.png and map.json', flush=True)


if __name__ == '__main__':
    what = sys.argv[1] if len(sys.argv) > 1 else ''
    if what == 'fetch':
        fetch()
    elif what == 'build':
        build()
    else:
        sys.exit(__doc__)
