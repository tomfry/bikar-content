#!/usr/bin/env python3
"""Downloads the OpenStreetMap layers refine.py adds to london.json, into tools/london/cache (not committed).

    python3 tools/london/fetch.py [--area richmond] [rail|area|landuse|fabric ...]
    python3 tools/london/fetch.py [--area richmond] fabric-strip <name> <south,west,north,east> [tiles]
    tools/london/.venv/bin/python tools/london/fetch.py [--area richmond] [lidar|vom|dtm|dsm-first|dsm-last]    # see grid.py
    python3 tools/london/fetch.py gla-trees

The OpenStreetMap layers go into the area's own cache folder (areas.py); the LIDAR tiles and the GLA's tree list are
shared by every area.

Uses the public Overpass API with backoff when it's busy. Data © OpenStreetMap contributors (ODbL). The LIDAR layers
(Environment Agency) and the tree list (Greater London Authority) contain public sector information licensed under
the Open Government Licence v3.0."""
import json, os, sys, time, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # its neighbours, under python3 -I too
import areas

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = areas.cache()
SHARED = areas.SHARED


def table_box():
    """The area's whole square (its city file's `box`) as south, west, north, east, with a small margin."""
    import math
    J = json.load(open(areas.path('city')))
    lat0, lon0 = J['origin']
    kx = math.cos(math.radians(lat0)) * 111320
    x0, y0, size = J['box']
    m = 60
    return (lat0 - (y0 + size + m) / 110574, lon0 + (x0 - m) / kx, lat0 - (y0 - m) / 110574, lon0 + (x0 + size + m) / kx)


# The whole data box (the area's square plus a margin), and where buildings get OSM types: in London, Battersea and
# the Queenstown Road streets; in an area of its own, all of it.
BOX = ','.join(f'{v:.4f}' for v in table_box()) if os.path.exists(areas.path('city')) else '0,0,0,0'
SOUTH = '51.462,-0.172,51.486,-0.136' if areas.NAME == 'london' else BOX
ENDPOINTS = ['https://overpass-api.de/api/interpreter', 'https://overpass.kumi.systems/api/interpreter',
             'https://overpass.private.coffee/api/interpreter', 'https://maps.mail.ru/osm/tools/overpass/api/interpreter']
# BIKAR_OVERPASS=<url> sends every query to that server (when the public ones are full).
if os.environ.get('BIKAR_OVERPASS'):
    ENDPOINTS = [os.environ['BIKAR_OVERPASS']]

QUERIES = {
    'rail': f'''[out:json][timeout:170];
(
  way["railway"~"^(rail|light_rail|subway|narrow_gauge|preserved)$"]({BOX});
  way["railway"="platform"]({BOX});
  way["public_transport"="platform"]["train"="yes"]({BOX});
  way["building"="train_station"]({BOX});
  node["railway"="station"]({BOX});
  way["railway"="station"]({BOX});
);
out tags geom;''',
    'area': f'''[out:json][timeout:270];
(
  way["building"]({SOUTH});
  relation["building"]({SOUTH});
  way["building:part"]({SOUTH});
  way["natural"~"^(wood|scrub|tree_row|water)$"]({BOX});
  way["landuse"~"^(forest|grass|allotments|cemetery|meadow|recreation_ground|village_green)$"]({BOX});
  way["leisure"~"^(park|garden|pitch|track|playground|common|nature_reserve)$"]({BOX});
  relation["leisure"~"^(park|garden|common)$"]({BOX});
  relation["natural"="wood"]({BOX});
  node["natural"="tree"]({BOX});
);
out geom;''',
    'landuse': f'''[out:json][timeout:270];
(
  way["landuse"~"^(residential|industrial|commercial|retail|railway|construction|brownfield|garages)$"]({BOX});
  relation["landuse"~"^(residential|industrial|commercial|retail|railway|construction|brownfield)$"]({BOX});
  way["amenity"~"^(parking|school|hospital|university|college|bus_station|fuel)$"]({BOX});
);
out geom;''',
}


def fabric_query(s, w, n, e):
    b = f'{s:.5f},{w:.5f},{n:.5f},{e:.5f}'
    return f'''[out:json][timeout:240];
(
  way["building"]({b});
  relation["building"]({b});
  way["highway"]({b});
  way["leisure"~"^(park|garden|pitch|playground|common|nature_reserve|recreation_ground|golf_course)$"]({b});
  way["landuse"~"^(grass|forest|recreation_ground|cemetery|allotments|meadow|village_green)$"]({b});
  way["natural"~"^(wood|scrub|heath|grassland|water)$"]({b});
  way["railway"~"^(rail|light_rail)$"]({b});
  relation["leisure"~"^(park|common)$"]({b});
  relation["natural"~"^(water|wood)$"]({b});
  relation["landuse"~"^(forest|grass|recreation_ground)$"]({b});
);
out tags geom;'''


def fetch_fabric(tiles=3):
    """Everything the 2D map image needs, over the map's whole square, in tiles (fabric-i-j.json), and the
    multipolygons (big buildings with courtyards, parks, water) with their member ways in one go (fabric-rel.json)."""
    s, w, n, e = table_box()
    if not os.path.exists(os.path.join(CACHE, 'fabric-rel.json')):
        b = f'{s:.5f},{w:.5f},{n:.5f},{e:.5f}'
        QUERIES['fabric-rel'] = f'''[out:json][timeout:240];
(
  relation["building"]({b});
  relation["leisure"~"^(park|common|garden|recreation_ground)$"]({b});
  relation["natural"~"^(water|wood|scrub)$"]({b});
  relation["landuse"~"^(forest|grass|recreation_ground)$"]({b});
);
out geom;'''
        fetch('fabric-rel')
    for j in range(tiles):
        for i in range(tiles):
            name = f'fabric-{i}-{j}'
            if os.path.exists(os.path.join(CACHE, name + '.json')):
                continue
            QUERIES[name] = fabric_query(s + (n - s) * j / tiles, w + (e - w) * i / tiles, s + (n - s) * (j + 1) / tiles, w + (e - w) * (i + 1) / tiles)
            fetch(name)


def fetch_fabric_strip(name, box, cols=1):
    """A margin the map's square grew into, as `cols` tiles side by side (fabric-<name>-<i>.json): `box` is
    'south,west,north,east' in degrees. The tiles keep their place in the cache, so a strip is fetched once. With
    `cols` 0, only the strip's relations (whole, with their members: fabric-<name>-rel.json)."""
    s, w, n, e = (float(v) for v in box.split(','))
    # The tiles list relations without their members; this has them whole, as fabric-rel.json has the first box's.
    if not os.path.exists(os.path.join(CACHE, f'fabric-{name}-rel.json')):
        QUERIES[f'fabric-{name}-rel'] = f'''[out:json][timeout:240];
(
  relation["building"]({box});
  relation["leisure"~"^(park|common|garden|recreation_ground)$"]({box});
  relation["natural"~"^(water|wood|scrub)$"]({box});
  relation["landuse"~"^(forest|grass|recreation_ground)$"]({box});
);
out geom;'''
        fetch(f'fabric-{name}-rel')
    for i in range(cols):
        tile = f'fabric-{name}-{i}' if cols > 1 else f'fabric-{name}'
        if os.path.exists(os.path.join(CACHE, tile + '.json')):
            continue
        QUERIES[tile] = fabric_query(s, w + (e - w) * i / cols, n, w + (e - w) * (i + 1) / cols)
        fetch(tile)


def fetch(name):
    data = urllib.parse.urlencode({'data': QUERIES[name]}).encode()
    wait = 15
    for attempt in range(8):
        url = ENDPOINTS[attempt % len(ENDPOINTS)]
        try:
            req = urllib.request.Request(url, data=data, headers={'User-Agent': 'bikar-map-tools'})
            body = urllib.request.urlopen(req, timeout=300).read()
            json.loads(body)            # an error page isn't JSON
            path = os.path.join(CACHE, name + '.json')
            open(path, 'wb').write(body)
            print(f'{name}: {len(body) // 1024} KB from {url}')
            return
        except Exception as e:
            print(f'{name}: {url} failed ({str(e)[:80]}); retrying in {wait} s', flush=True)
            time.sleep(wait)
            wait = min(wait * 2, 240)
    sys.exit(f'{name}: gave up')


# Environment Agency LIDAR (Open Government Licence v3.0), 1 m cells, from the Defra web coverage services.
WCS = 'https://environment.data.gov.uk/spatialdata/{service}/wcs?service=WCS&version=2.0.1&request=GetCoverage&CoverageId={cov}&format=image/tiff&subset=E({e0},{e1})&subset=N({n0},{n1})'
LIDAR_LAYERS = {
    # canopy height above the ground, vegetation only (over 2.5 m), buildings masked out
    'vom': ('vegetation-object-model', 'ecae3bef-1e1d-4051-887b-9dc613c928ec__Vegetation_Object_Model_Elevation_2022'),
    # the bare ground
    'dtm': ('lidar-composite-digital-terrain-model-dtm-1m', '13787b9a-26a4-4775-8523-806d13af58fc__Lidar_Composite_Elevation_DTM_1m'),
    # the surface with everything on it: first return (tree tops) and last return (roofs through the leaves)
    'dsm-first': ('lidar-composite-digital-surface-model-first-return-dsm-1m', 'df4e3ec3-315e-48aa-aaaf-b5ae74d7b2bb__Lidar_Composite_Elevation_FZ_DSM_1m'),
    'dsm-last': ('lidar-composite-digital-surface-model-last-return-dsm-1m', '9ba4d5ac-d596-445a-9056-dae3ddec0178__Lidar_Composite_Elevation_LZ_DSM_1m'),
}


GLA_TREES = 'https://data.london.gov.uk/download/2r45m/e62a6a1f-390d-4193-ae32-3aabd9846f36/Borough_tree_list_2025Nov.csv'


def fetch_gla_trees():
    """The GLA's public realm trees (every borough's surveyed trees, with species and sizes; Open Government Licence
    v3.0), all of London in one 200 MB CSV. canopy.py keeps the ones in the map's box."""
    path = os.path.join(SHARED, 'gla-trees-2025.csv')
    req = urllib.request.Request(GLA_TREES, headers={'User-Agent': 'bikar-map-tools'})
    with urllib.request.urlopen(req, timeout=600) as r, open(path + '.part', 'wb') as f:
        while chunk := r.read(1 << 20):
            f.write(chunk)
    os.replace(path + '.part', path)
    print(f'gla-trees: {os.path.getsize(path) >> 20} MB')


def fetch_lidar(layers):
    """The map's box as 1 km tiles of each layer, into cache/lidar/<layer>/ (needs the tool environment: grid.py)."""
    import io, logging
    import numpy as np, tifffile
    import grid
    logging.getLogger('tifffile').setLevel(logging.CRITICAL)      # the no-data tag isn't a float32; we handle it
    e0, n0, e1, n1 = grid.Frame().osgb_box()
    for layer in layers:
        service, cov = LIDAR_LAYERS[layer]
        os.makedirs(os.path.join(grid.LIDAR, layer), exist_ok=True)
        todo = [(ek, nk) for nk in range(n0, n1) for ek in range(e0, e1) if not os.path.exists(grid.tile_path(layer, ek, nk))]
        print(f'{layer}: {len(todo)} of {(e1 - e0) * (n1 - n0)} tiles to fetch', flush=True)
        for ek, nk in todo:
            url = WCS.format(service=service, cov=cov, e0=ek * 1000, e1=ek * 1000 + 1000, n0=nk * 1000, n1=nk * 1000 + 1000)
            wait = 10
            for attempt in range(10):
                try:
                    req = urllib.request.Request(url, headers={'User-Agent': 'bikar-map-tools'})
                    body = urllib.request.urlopen(req, timeout=45).read()
                    a = tifffile.imread(io.BytesIO(body)).astype(np.float32)
                    if a.shape != (1000, 1000):
                        raise ValueError(f'shape {a.shape}')
                    a[~np.isfinite(a) | (a < -500) | (a > 2000)] = grid.NODATA
                    np.savez_compressed(grid.tile_path(layer, ek, nk), a=a)
                    time.sleep(1.5)            # the service turns away anything faster
                    break
                except Exception as e:
                    print(f'{layer} {ek}_{nk}: failed ({str(e)[:80]}); retrying in {wait} s', flush=True)
                    time.sleep(wait)
                    wait = min(wait * 2, 120)
            else:
                sys.exit(f'{layer} {ek}_{nk}: gave up')
        print(f'{layer}: done', flush=True)


if __name__ == '__main__':
    os.makedirs(CACHE, exist_ok=True)
    args = sys.argv[1:] or list(QUERIES) + ['fabric']
    if 'lidar' in args:            # every layer; or name them: vom dtm dsm-first dsm-last
        args = [a for a in args if a != 'lidar'] + list(LIDAR_LAYERS)
    lidar = [a for a in args if a in LIDAR_LAYERS]
    if lidar:
        fetch_lidar(lidar)
    if args and args[0] == 'fabric-strip':          # fabric-strip <name> <south,west,north,east> [tiles]
        fetch_fabric_strip(args[1], args[2], int(args[3]) if len(args) > 3 else 1)
        sys.exit(0)
    for n in [a for a in args if a not in LIDAR_LAYERS]:
        if n == 'fabric':
            fetch_fabric()
        elif n == 'gla-trees':
            fetch_gla_trees()
        else:
            fetch(n)
