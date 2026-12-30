"""Box Hill Circuit: writes map.json, heights.png and structures.json from the real road and the real ground.

  python3 make_map.py <work-dir>

<work-dir> holds what route.py and fetch_dem.py made:
  work/route.json   the lap's road from OpenStreetMap (route.py)
  dem/road/*.tif    the Environment Agency's 1 m LIDAR DTM along the road (fetch_dem.py road)
  dem/area/*.tif    the same, 2 m, over the whole map box (fetch_dem.py area)

The road's points are OpenStreetMap's, lightly smoothed. The lap's legs are the LIDAR ground sampled along the road as
the app draws it (MapLap: a closed centripetal Catmull-Rom through the points), so the legs add up to the drawn loop
and the profile is the real one. The ground (heights.png, 8 m) is the LIDAR's, with the road's own height pressed into
the cells beside it, so the grid and the road agree.

Map data © OpenStreetMap contributors (ODbL). Contains Environment Agency information © Environment Agency and/or
database right (Open Government Licence v3.0).
"""
import glob, json, math, os, sys
import numpy as np
from PIL import Image
from pyproj import Transformer

WORK = sys.argv[1]
MAP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GEO = (51.2674, -0.2980)                     # world.geo.origin: the map's (0, 0)
BOX = (-3200.0, -3200.0, 6400.0)              # world.box
CELL = 8.0                                     # heights.png's cell, metres
COSLAT = math.cos(math.radians(GEO[0]))
to_bng = Transformer.from_crs("EPSG:4326", "EPSG:27700", always_xy=True)


def to_m(lat, lon):
    return np.stack([(np.asarray(lon) - GEO[1]) * COSLAT * 111320, (GEO[0] - np.asarray(lat)) * 110574], -1)


def to_ll(xy):
    xy = np.asarray(xy)
    return GEO[0] - xy[..., 1] / 110574, GEO[1] + xy[..., 0] / (111320 * COSLAT)


def bng(xy):
    lat, lon = to_ll(xy)
    e, n = to_bng.transform(lon, lat)
    return np.asarray(e), np.asarray(n)


class Mosaic:
    """LIDAR tiles (GeoTIFF, British National Grid, pixel-is-area) as one array; gaps are NaN."""

    def __init__(self, paths):
        import tifffile
        tiles = []
        for p in paths:
            with tifffile.TiffFile(p) as t:
                page = t.pages[0]
                m = page.tags["ModelTransformationTag"].value
                a = page.asarray().astype(np.float64)
            a[a < -1e30] = np.nan
            tiles.append((m[3], m[7], m[0], a))           # west, north, pixel size, heights
        self.res = tiles[0][2]
        self.w = min(t[0] for t in tiles)
        self.n = max(t[1] for t in tiles)
        e = max(t[0] + t[3].shape[1] * self.res for t in tiles)
        s = min(t[1] - t[3].shape[0] * self.res for t in tiles)
        self.a = np.full((int(round((self.n - s) / self.res)), int(round((e - self.w) / self.res))), np.nan)
        for w, n, r, a in tiles:
            r0, c0 = int(round((self.n - n) / r)), int(round((w - self.w) / r))
            self.a[r0:r0 + a.shape[0], c0:c0 + a.shape[1]] = a

    def blur(self, k):
        """A k × k box average (NaN-aware), for sampling a fine raster at a coarser cell."""
        a = np.nan_to_num(self.a, nan=0.0); m = np.isfinite(self.a).astype(float)
        def box(x):
            c = np.cumsum(np.cumsum(np.pad(x, ((k // 2 + 1, k // 2), (k // 2 + 1, k // 2))), 0), 1)
            return c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]
        with np.errstate(invalid="ignore"):
            self.a = box(a) / box(m)

    def at(self, e, n):
        c = (np.asarray(e) - self.w) / self.res - 0.5
        r = (self.n - np.asarray(n)) / self.res - 0.5
        c0, r0 = np.floor(c).astype(int), np.floor(r).astype(int)
        fc, fr = c - c0, r - r0
        H, W = self.a.shape
        def g(rr, cc):
            return self.a[np.clip(rr, 0, H - 1), np.clip(cc, 0, W - 1)]
        return (g(r0, c0) * (1 - fc) * (1 - fr) + g(r0, c0 + 1) * fc * (1 - fr)
                + g(r0 + 1, c0) * (1 - fc) * fr + g(r0 + 1, c0 + 1) * fc * fr)


def catmull_rom_closed(p, samples=1600):
    """MapLibrary.catmullRom(closed: true): centripetal (α = 0.5), max(samples / n, 4) points a span."""
    n = len(p)
    per = max(samples // n, 4)
    p0, p1, p2, p3 = np.roll(p, 1, 0), p, np.roll(p, -1, 0), np.roll(p, -2, 0)
    def dt(a, b):
        return np.sqrt(np.maximum(np.linalg.norm(b - a, axis=1), 1e-9))
    t0 = np.zeros(n); t1 = t0 + dt(p0, p1); t2 = t1 + dt(p1, p2); t3 = t2 + dt(p2, p3)
    out = []
    for k in range(per):
        tt = (t1 + (t2 - t1) * k / per)[:, None]
        def lerp(a, b, ta, tb):
            ta, tb = ta[:, None], tb[:, None]
            d = tb - ta
            return np.where(d < 1e-9, a, a + (b - a) * ((tt - ta) / np.where(d < 1e-9, 1, d)))
        a1, a2, a3 = lerp(p0, p1, t0, t1), lerp(p1, p2, t1, t2), lerp(p2, p3, t2, t3)
        b1, b2 = lerp(a1, a2, t0, t2), lerp(a2, a3, t1, t3)
        out.append(lerp(b1, b2, t1, t2))
    pts = np.stack(out, 1).reshape(-1, 2)          # span by span, k within each span
    pts = np.vstack([pts, pts[:1]])
    cum = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])
    return pts, cum


def resample(pts, cum, step):
    s = np.arange(0, cum[-1], step)
    return np.stack([np.interp(s, cum, pts[:, 0]), np.interp(s, cum, pts[:, 1])], -1), s


def smooth_loop(y, half):
    """A moving average over ±half samples, round a closed loop."""
    k = 2 * half + 1
    yy = np.concatenate([y[-half:], y, y[:half]])
    c = np.cumsum(np.concatenate([[0], yy]))
    return (c[k:] - c[:-k]) / k


def douglas_peucker(s, h, tol, keep):
    """Breakpoints (indices) of a piecewise-linear profile within tol metres of h, keeping the indices in keep."""
    marks = sorted(set([0, len(s) - 1] + list(keep)))
    out = set(marks)
    stack = list(zip(marks, marks[1:]))
    while stack:
        a, b = stack.pop()
        if b - a < 2:
            continue
        line = h[a] + (h[b] - h[a]) * (s[a + 1:b] - s[a]) / (s[b] - s[a])
        d = np.abs(h[a + 1:b] - line)
        i = int(np.argmax(d))
        if d[i] > tol:
            m = a + 1 + i
            out.add(m); stack += [(a, m), (m, b)]
    return sorted(out)


# ---------------------------------------------------------------- the road, from OpenStreetMap

route = json.load(open(f"{WORK}/work/route.json"))["points"]
raw = to_m([p["lat"] for p in route], [p["lon"] for p in route])
names = [p["road"] or p["ref"] for p in route]
keep = [0] + [i for i in range(1, len(raw)) if np.linalg.norm(raw[i] - raw[i - 1]) > 0.3]
raw, names = raw[keep], [names[i] for i in keep]
loop = np.vstack([raw, raw[:1]])
cum = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(loop, axis=0), axis=1))])
dense, ds = resample(loop, cum, 2.0)                                  # every 2 m
seg = np.clip(np.searchsorted(cum, ds, side="right"), 1, len(names)) % len(names)
dense_names = [names[i] for i in seg]                                 # each segment is its end point's way
dense = np.stack([smooth_loop(dense[:, 0], 2), smooth_loop(dense[:, 1], 2)], -1)   # ±4 m: OSM's kinks

# The line: on the A24 southbound past Mickleham, 650 m before the Burford Bridge roundabout, so the lap ends with a
# sprint down the bypass, and starts with the roundabout, 300 m of Old London Road and the Zig Zag Road.
bb = dense_names.index("Burford Bridge Roundabout")
start = (bb - 325) % len(dense)
dense = np.roll(dense, -start, 0); dense_names = dense_names[start:] + dense_names[:start]

# Control points every 10 m (5 m through the Zig Zag's bends), as the app's spline will draw them.
heading = np.unwrap(np.arctan2(np.gradient(dense[:, 1]), np.gradient(dense[:, 0])))
turn = np.abs(np.gradient(heading)) / 2.0                              # radians a metre
ctrl, acc = [0], 0.0
for i in range(1, len(dense)):
    acc += 2.0
    if acc >= (5.0 if turn[i] > 1 / 40 else 10.0):
        ctrl.append(i); acc = 0.0
ctrl_pts = dense[ctrl]
ctrl_names = [dense_names[i] for i in ctrl]
drawn, dcum = catmull_rom_closed(ctrl_pts)
L = dcum[-1]
T = round(L / 10) * 10
print(f"OSM loop {cum[-1]:.0f} m, {len(ctrl_pts)} control points, drawn loop {L:.1f} m, lap {T} m")

# Names along the drawn road: each drawn span belongs to its control point's road.
per = max(1600 // len(ctrl_pts), 4)
span_of = np.minimum(np.arange(len(drawn) - 1) // per, len(ctrl_pts) - 1)

# ---------------------------------------------------------------- heights along the road, from the LIDAR

road = Mosaic(sorted(glob.glob(f"{WORK}/dem/road/*.tif")))
xy2, s2 = resample(drawn, dcum, 2.0)
e, n = bng(xy2)
h = road.at(e, n)
bad = ~np.isfinite(h)
if bad.any():
    print(f"{bad.sum()} road samples have no LIDAR; filled in")
    h[bad] = np.interp(s2[bad], s2[~bad], h[~bad])
spike = h - smooth_loop(h, 12)
print(f"profile: {h.min():.1f} to {h.max():.1f} m; largest bump against ±24 m: {np.abs(spike).max():.2f} m at {s2[np.argmax(np.abs(spike))]:.0f} m")
hs = smooth_loop(h, 3)                                                # ±6 m

# ---------------------------------------------------------------- the legs

SPRINT = 450                                                          # metres before the line
sprint_i = int(np.searchsorted(s2, L - SPRINT * L / T))
s_loop = np.concatenate([s2, [L]])
h_loop = np.concatenate([hs, [hs[0]]])
cuts = douglas_peucker(s_loop, h_loop, 0.35, [sprint_i])
scale = T / L
marks = [int(round(s_loop[i] * scale)) for i in cuts]
pairs = [(m, h_loop[i]) for m, i in zip(marks, cuts)]
clean = [pairs[0]]
for m, hh in pairs[1:]:
    if m - clean[-1][0] >= 4 or m == T:
        clean.append((m, hh))
if clean[-1][0] != T:
    clean[-1] = (T, clean[-1][1])
clean[-1] = (T, clean[0][1])                                          # a loop ends where it starts
sprint_at = int(round(s_loop[sprint_i] * scale))


def grade(k):
    return 100 * (clean[k + 1][1] - clean[k][1]) / (clean[k + 1][0] - clean[k][0])


# No leg steeper than 11% (the format's limit is 12): a steeper one joins its gentler neighbour. The Zig Zag's
# hairpins are steep on the inside line, and the drawn road takes them a little tighter than the real one.
while True:
    gs = [grade(k) for k in range(len(clean) - 1)]
    k = int(np.argmax(np.abs(gs)))
    if abs(gs[k]) <= 11:
        break
    prev_g = abs(gs[k - 1]) if k > 0 else 1e9
    next_g = abs(gs[k + 1]) if k + 1 < len(gs) else 1e9
    drop = k if prev_g < next_g else k + 1                            # the breakpoint between them
    if clean[drop][0] in (0, T, sprint_at):
        drop = k + 1 if drop == k else k
    del clean[drop]

# A climb's short level bits (a hairpin's flatter middle) join the climb, so the Zig Zag is one climb, as it's ridden.
changed = True
while changed:
    changed = False
    gs = [grade(k) for k in range(len(clean) - 1)]
    for k in range(1, len(gs) - 1):
        length = clean[k + 1][0] - clean[k][0]
        if gs[k] <= 1.5 and length <= 60 and gs[k - 1] > 1.5 and gs[k + 1] > 1.5 and gs[k] > -1:
            if clean[k + 1][0] != sprint_at:
                del clean[k + 1]; changed = True; break
legs, y = [], clean[0][1]
for k, ((a, ha), (b, hb)) in enumerate(zip(clean, clean[1:])):
    length = b - a
    last = k == len(clean) - 2
    g = 100 * ((clean[0][1] if last else hb) - y) / length
    g = round(g, 4) if last else round(g, 2)
    y += g * length / 100
    legs.append({"length": length, "grade": g})
rise = sum(l["length"] * l["grade"] / 100 for l in legs)
steep = max(abs(l["grade"]) for l in legs)
print(f"{len(legs)} legs, {sum(l['length'] for l in legs)} m, net rise {rise:.4f} m, steepest {steep:.2f}%, start {clean[0][1]:.2f} m")

# The sprint: the last 450 m.
at = 0
for l in legs:
    if at >= T - SPRINT - 1:
        l["kind"] = "sprint"; l["name"] = "Mickleham Sprint"
    at += l["length"]

# Names at each lap fraction, from the drawn road.
def road_at(m):
    i = int(np.searchsorted(dcum, m / scale)) - 1
    return ctrl_names[span_of[max(0, min(i, len(span_of) - 1))]]

# Climbs: runs of legs over 1.5% at least 500 m long averaging 2.5% or more are the app's KOMs; name each by its road.
CLIMB_NAMES = {"Zig Zag Road": "Zig Zag Road", "Boxhill Road": "Box Hill Village", "Headley Common Road": "Headley Common",
               "Leech Lane": "Headley", "Old London Road": "Zig Zag Road", "Burford Bridge Roundabout": "Zig Zag Road"}
runs, at, cur = [], 0, None
for i, l in enumerate(legs):
    if l["grade"] > 1.5 and l.get("kind") != "sprint":
        if cur is None:
            cur = [i, at, 0, 0.0]
        cur[2] += l["length"]; cur[3] += l["length"] * l["grade"] / 100
    elif cur is not None:
        runs.append(cur); cur = None
    at += l["length"]
if cur is not None:
    runs.append(cur)
zig_named = False
for i, a, length, climb in runs:
    if length >= 500 and climb / length >= 0.025:
        where = road_at(a + 20)
        name = CLIMB_NAMES.get(where, where)
        if name == "Zig Zag Road":
            name = "Box Hill" if zig_named else name                  # the rise along the top, after the café
            zig_named = True
        legs[i]["name"] = name
        print(f"climb {legs[i]['name']}: from {a} m, {length} m at {100 * climb / length:.1f}%, +{climb:.0f} m (starts on {where})")

# Street names round the lap.
streets, last = [], None
FRIENDLY = {"B2033": "B2033", "B2209": "Old London Road", "": None}
for m in range(0, T, 10):
    nm = road_at(m)
    nm = FRIENDLY.get(nm, nm)
    if nm and nm != last:
        streets.append([m, nm]); last = nm
merged = []
for i, (m, nm) in enumerate(streets):
    nxt = streets[i + 1][0] if i + 1 < len(streets) else T
    if nxt - m < 40 and merged:
        continue                                                     # slivers at junctions
    if merged and merged[-1][1] == nm:
        continue
    merged.append([m, nm])
for m, nm in merged:
    print(f"  {m:6d} m  {nm}")
if os.environ.get("PROFILE_ONLY"):
    at = 0
    for l in legs:
        if abs(l["grade"]) >= 9 or l.get("name"):
            print(f"  leg at {at:6d} m on {road_at(at + l['length'] / 2)}: {l['length']} m at {l['grade']}% {l.get('name', '')}")
        at += l["length"]
    sys.exit(0)

# ---------------------------------------------------------------- the ground: heights.png

area = Mosaic(sorted(glob.glob(f"{WORK}/dem/area/*.tif")))
area.blur(3)                                                          # 6 m: about one 8 m cell
N = int(BOX[2] / CELL) + 1
gx, gy = np.meshgrid(BOX[0] + CELL * np.arange(N), BOX[1] + CELL * np.arange(N))
ge, gn = bng(np.stack([gx, gy], -1))
grid = area.at(ge, gn)
if not np.isfinite(grid).all():
    print(f"{(~np.isfinite(grid)).sum()} grid cells have no LIDAR; filled with their neighbours")
    good = np.isfinite(grid)
    grid[~good] = np.nanmean(grid)

# The road's height as the app makes it: the legs' gradients from the start height, sampled every 5 m and smoothed
# twice over ±30 m (RoadProfile).
prof_s = np.arange(0, T, 5.0)
edges = np.cumsum([0] + [l["length"] for l in legs])
grades = np.array([l["grade"] for l in legs])
gi = np.clip(np.searchsorted(edges, prof_s, side="right") - 1, 0, len(legs) - 1)
prof = clean[0][1] + np.concatenate([[0], np.cumsum(grades[gi][:-1] * 5.0 / 100)])
prof = smooth_loop(smooth_loop(prof, 6), 6)
road_xy = np.stack([np.interp(prof_s / scale, dcum, drawn[:, 0]), np.interp(prof_s / scale, dcum, drawn[:, 1])], -1)
road_h_at_lidar = road.at(*bng(road_xy))
print(f"the legs' road against the LIDAR road: mean {np.nanmean(prof - road_h_at_lidar):+.2f} m, "
      f"worst {np.nanmax(np.abs(prof - road_h_at_lidar)):.2f} m")

# Press the road into the grid: within 7 m of its middle the ground is the road's height, easing out by 22 m.
dense_road = np.stack([np.interp(np.arange(0, T, 2.0) / scale, dcum, drawn[:, 0]),
                       np.interp(np.arange(0, T, 2.0) / scale, dcum, drawn[:, 1])], -1)
dense_h = np.interp(np.arange(0, T, 2.0), prof_s, prof)
best_d = np.full(grid.shape, np.inf); best_h = np.zeros(grid.shape)
R = 24.0
for (x, y), hh in zip(dense_road, dense_h):
    i0, i1 = int((x - R - BOX[0]) // CELL), int((x + R - BOX[0]) // CELL) + 1
    j0, j1 = int((y - R - BOX[1]) // CELL), int((y + R - BOX[1]) // CELL) + 1
    i0, j0 = max(i0, 0), max(j0, 0); i1, j1 = min(i1, N - 1), min(j1, N - 1)
    d = np.hypot(gx[j0:j1 + 1, i0:i1 + 1] - x, gy[j0:j1 + 1, i0:i1 + 1] - y)
    win = d < best_d[j0:j1 + 1, i0:i1 + 1]
    best_d[j0:j1 + 1, i0:i1 + 1][win] = d[win]
    best_h[j0:j1 + 1, i0:i1 + 1][win] = hh
t = np.clip((best_d - 7.0) / (22.0 - 7.0), 0, 1)
w = 1 - t * t * (3 - 2 * t)
lidar_grid = grid.copy()
grid = w * best_h + (1 - w) * grid
near = best_d < 6
print(f"grid cells pressed to the road: {(w > 0).sum()}, moved by up to {np.abs(grid - lidar_grid).max():.2f} m "
      f"(mean {np.abs(grid - lidar_grid)[near].mean():.2f} m beside the road)")
low, high = math.floor(grid.min() - 2), math.ceil(grid.max() + 2)
png = np.round((grid - low) / (high - low) * 65535).astype(np.uint16)
Image.fromarray(png).save(f"{MAP}/heights.png")
print(f"heights.png {N} × {N}, {low} to {high} m")
json.dump({"origin": [BOX[0], BOX[1]], "cell": CELL, "low": low, "high": high}, open(f"{WORK}/work/base.json", "w"))

# ---------------------------------------------------------------- the Zig Zag's hairpins (structures.json)

zz = [i for i, nm in enumerate(ctrl_names) if nm == "Zig Zag Road"]
apexes = []
pts_zz = ctrl_pts[zz]
hd = np.unwrap(np.arctan2(np.diff(pts_zz[:, 1]), np.diff(pts_zz[:, 0])))
cs = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts_zz, axis=0), axis=1))])
i = 0
while i < len(hd):
    j = int(np.searchsorted(cs, cs[i] + 90))                         # the road turning back within 90 m
    j = min(j, len(hd) - 1)
    if abs(hd[j] - hd[i]) > math.radians(130):
        k = i + int(np.argmax(np.abs(np.diff(hd[i:j + 1])))) if j > i else i
        seg_ = range(i, j + 1)
        apex = max(seg_, key=lambda q: abs(hd[min(q + 1, len(hd) - 1)] - hd[max(q - 1, 0)]))
        apexes.append([round(float(pts_zz[apex][0]), 1), round(float(pts_zz[apex][1]), 1)])
        i = j + 1
    else:
        i += 1
print(f"Zig Zag hairpins: {apexes}")

json.dump({"legs": legs, "streets": merged, "points": [[round(float(x), 1), round(float(y), 1)] for x, y in ctrl_pts],
           "startHeight": round(float(clean[0][1]), 2), "length": T, "apexes": apexes,
           "road": [[round(float(x), 1), round(float(y), 1), round(float(hh), 2)] for (x, y), hh in zip(road_xy, prof)]},
          open(f"{WORK}/work/lap.json", "w"))
