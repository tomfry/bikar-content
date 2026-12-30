#!/usr/bin/env python3
"""The London map's metres and the Ordnance Survey grid, and the LIDAR rasters fetch.py saves.

Needs the tool environment (once):

    python3 -m venv tools/london/.venv && tools/london/.venv/bin/pip install -r tools/london/requirements.txt

The map's coordinates are metres east and south of the area's city file's `origin` (london.json for London). The
rasters are 1 m cells on the OS National Grid (EPSG:27700), kept as 1 km tiles in
tools/london/cache/lidar/<layer>/<E km>_<N km>.npz.
Contains public sector information licensed under the Open Government Licence v3.0 (Environment Agency)."""
import json, math, os
import numpy as np
import pyproj
import areas

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
CITY = areas.path('city')                       # the area's city file (areas.py: --area or BIKAR_AREA)
LIDAR = os.path.join(areas.SHARED, 'lidar')     # every area's tiles, on the one OS grid
NODATA = -1000.0

pyproj.network.set_network_enabled(True)        # the OSTN15 grid, so the two agree to centimetres, not metres
_to_wgs = pyproj.Transformer.from_crs(27700, 4326, always_xy=True)
_to_osgb = pyproj.Transformer.from_crs(4326, 27700, always_xy=True)


class Frame:
    """The area's origin and box (its city file's `origin` and `box`): map metres to and from the OS grid."""
    def __init__(self, J=None):
        J = J or json.load(open(areas.path('city')))
        self.lat0, self.lon0 = J['origin']
        self.kx = math.cos(math.radians(self.lat0)) * 111320
        self.x0, self.y0, self.size = J['box']

    def to_map(self, e, n):
        """OS eastings and northings (arrays or numbers) to map metres."""
        lon, lat = _to_wgs.transform(e, n)
        return (np.asarray(lon) - self.lon0) * self.kx, (self.lat0 - np.asarray(lat)) * 110574

    def to_osgb(self, x, y):
        lon, lat = np.asarray(x) / self.kx + self.lon0, self.lat0 - np.asarray(y) / 110574
        return _to_osgb.transform(lon, lat)

    def osgb_box(self, margin=40):
        """The box on the OS grid as whole kilometres: (e0, n0, e1, n1) in km, e1 and n1 exclusive."""
        xs = [self.x0 - margin, self.x0 + self.size + margin]
        ys = [self.y0 - margin, self.y0 + self.size + margin]
        E, N = zip(*[self.to_osgb(x, y) for x in xs for y in ys])
        return (int(min(E) // 1000), int(min(N) // 1000), int(max(E) // 1000) + 1, int(max(N) // 1000) + 1)


def tile_path(layer, ek, nk):
    return os.path.join(LIDAR, layer, f'{ek}_{nk}.npz')


def tile(layer, ek, nk):
    """A 1 km tile as a 1000 x 1000 array, row 0 the northern edge, NODATA where the survey has nothing."""
    p = tile_path(layer, ek, nk)
    if not os.path.exists(p):
        return None
    return np.load(p)['a'].astype(np.float32)


def mosaic(layer, e0, n0, e1, n1):
    """Tiles e0..e1, n0..n1 (km, exclusive ends) as one array, row 0 the northern edge; missing tiles are NODATA."""
    out = np.full(((n1 - n0) * 1000, (e1 - e0) * 1000), NODATA, np.float32)
    for nk in range(n0, n1):
        for ek in range(e0, e1):
            a = tile(layer, ek, nk)
            if a is not None:
                r = (n1 - 1 - nk) * 1000
                c = (ek - e0) * 1000
                out[r:r + 1000, c:c + 1000] = a
    return out
