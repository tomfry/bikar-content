"""Box Hill Circuit: download the Environment Agency's LIDAR Composite DTM (1 m, England, Open Government Licence v3.0)
for the map, from the Defra Data Services Platform's WCS, as GeoTIFF tiles in British National Grid (EPSG:27700).

  python3 fetch_dem.py area <out-dir>             2 m tiles (server-scaled from 1 m) over the whole map box
  python3 fetch_dem.py road <route.json> <out-dir> 1 m tiles along the lap's road (40 m either side)

Contains Environment Agency information © Environment Agency and/or database right.
"""
import json, math, os, sys, time, urllib.request
from pyproj import Transformer

GEO = (51.2674, -0.2980)                     # map.json world.geo.origin
BOX = (-3200.0, -3200.0, 6400.0)              # world.box: origin x, y and size, metres
COV = "13787b9a-26a4-4775-8523-806d13af58fc__Lidar_Composite_Elevation_DTM_1m"
URL = "https://environment.data.gov.uk/spatialdata/lidar-composite-digital-terrain-model-dtm-1m/wcs"
to_bng = Transformer.from_crs("EPSG:4326", "EPSG:27700", always_xy=True)

def latlon(x, y):
    lat = GEO[0] - y / 110574
    return lat, GEO[1] + x / (111320 * math.cos(math.radians(GEO[0])))

def fetch(e0, n0, size, scale, path):
    if os.path.exists(path) and os.path.getsize(path) > 1000:
        return
    q = (f"{URL}?service=WCS&version=2.0.1&request=GetCoverage&coverageId={COV}&format=image/tiff"
         f"&subset=E({e0},{e0 + size})&subset=N({n0},{n0 + size})" + (f"&SCALEFACTOR={scale}" if scale != 1 else ""))
    time.sleep(1.5)                           # the service limits request rates
    for attempt in range(6):
        try:
            req = urllib.request.Request(q, headers={"User-Agent": "map-maker/1.0"})
            data = urllib.request.urlopen(req, timeout=120).read()
            if data[:2] in (b"II", b"MM"):
                open(path, "wb").write(data); return
            raise RuntimeError(data[:200])
        except Exception as ex:
            print("retry", path, ex); time.sleep(20 * 2 ** attempt)
    raise SystemExit("couldn't fetch " + path)

mode = sys.argv[1]
if mode == "area":
    out = sys.argv[2]; os.makedirs(out, exist_ok=True)
    ox, oy, size = BOX
    corners = [to_bng.transform(*reversed(latlon(x, y))) for x in (ox - 100, ox + size + 100) for y in (oy - 100, oy + size + 100)]
    e_lo, e_hi = min(c[0] for c in corners), max(c[0] for c in corners)
    n_lo, n_hi = min(c[1] for c in corners), max(c[1] for c in corners)
    tiles = [(e, n) for e in range(int(e_lo // 1000) * 1000, int(e_hi) + 1, 1000) for n in range(int(n_lo // 1000) * 1000, int(n_hi) + 1, 1000)]
    for i, (e, n) in enumerate(tiles):
        fetch(e, n, 1000, 0.5, f"{out}/a2m_{e}_{n}.tif"); print(f"{i + 1}/{len(tiles)}", end="\r", flush=True)
    print(len(tiles), "tiles of 2 m")
else:
    route, out = sys.argv[2], sys.argv[3]; os.makedirs(out, exist_ok=True)
    pts = json.load(open(route))["points"]
    need = set()
    for p in pts:
        e, n = to_bng.transform(p["lon"], p["lat"])
        for de in (-40, 0, 40):
            for dn in (-40, 0, 40):
                need.add((int((e + de) // 500) * 500, int((n + dn) // 500) * 500))
    # also between sparse points
    for a, b in zip(pts, pts[1:] + pts[:1]):
        ea, na = to_bng.transform(a["lon"], a["lat"]); eb, nb = to_bng.transform(b["lon"], b["lat"])
        steps = int(math.hypot(eb - ea, nb - na) // 20) + 1
        for k in range(steps):
            e, n = ea + (eb - ea) * k / steps, na + (nb - na) * k / steps
            for de in (-40, 40):
                for dn in (-40, 40):
                    need.add((int((e + de) // 500) * 500, int((n + dn) // 500) * 500))
    need = sorted(need)
    for i, (e, n) in enumerate(need):
        fetch(e, n, 500, 1, f"{out}/r1m_{e}_{n}.tif"); print(f"{i + 1}/{len(need)}", end="\r", flush=True)
    print(len(need), "tiles of 1 m")
