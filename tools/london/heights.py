#!/usr/bin/env python3
"""Measures every building in the area's city file (london.json) against the Environment Agency's LIDAR, for refine.py's
heights step.

    tools/london/.venv/bin/python tools/london/fetch.py dtm dsm-last
    tools/london/.venv/bin/python tools/london/heights.py [--area richmond]

For each footprint (a metre in from its walls, so the neighbours and the street don't count): the roof's height above
the ground round it, from the last-return surface (which sees roofs through bare branches) less the terrain. Writes
building-heights.json in the area's cache folder (tools/london/cache for London): [[x, y, cells, cover, low, mid,
high, top, walls], ...] with the footprint's centroid, how many 1 m cells it has and the share of them with a reading,
the roof's height at its 15th, 50th, 80th and 92nd percentile, and `walls`: the height to give the building (`h`) so
the game draws its roof where the roof is. A flat-roofed block's walls stop at its main roof level (the 80th percentile,
under the plant rooms). Where
the game adds a roof of its own (a house's pitched roof, a hipped roof: CityBuild.house and .building), the walls
stop that roof's rise under the ridge (the 92nd percentile, under the chimneys).

Contains public sector information licensed under the Open Government Licence v3.0 (Environment Agency)."""
import json, os
import numpy as np
from scipy import ndimage
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # its neighbours, under python3 -I too
import areas, grid


def centroid(r):
    a = cx = cy = 0.0
    for (x1, y1), (x2, y2) in zip(r, r[1:] + r[:1]):
        f = x1 * y2 - x2 * y1
        a += f
        cx += (x1 + x2) * f
        cy += (y1 + y2) * f
    if abs(a) < 1e-6:
        return (sum(p[0] for p in r) / len(r), sum(p[1] for p in r) / len(r))
    return (cx / (3 * a), cy / (3 * a))


def obb(ring):
    """Half extents (along, across) of the box along the longest edge, as CityBuild.obb has them: long side first."""
    best, u = -1.0, (1.0, 0.0)
    for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
        l = np.hypot(x2 - x1, y2 - y1)
        if l > best:
            best, u = l, ((x2 - x1) / l, (y2 - y1) / l)
    a = [p[0] * u[0] + p[1] * u[1] for p in ring]
    b = [-p[0] * u[1] + p[1] * u[0] for p in ring]
    hu, hv = (max(a) - min(a)) / 2, (max(b) - min(b)) / 2
    return (max(hu, hv), min(hu, hv))


def area(ring):
    return abs(sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]))) / 2


def walls(b, ring, mid, hi, top):
    """The wall height that puts the game's roof for this building at the surveyed ridge."""
    half = obb(ring)
    fill = area(ring) / max(4 * half[0] * half[1], 1)
    if b.get('k', 0) == 1:
        rise = min(2 * half[1], 10.5) / 2 * 0.62 if half[0] > 2 else 0         # CityBuild.house
    elif (b['o'][1] if 'o' in b else b.get('r', 0)) == 1 and fill > 0.7 and half[1] > 2:      # as mapped (refine.py keeps it in `o`)
        rise = half[1] * 0.6 + 0.6                                             # Landmarks.hipRoof, as .building calls it
    else:
        return hi
    # Never lower than the middle of the roof less a storey: a big roof on low walls is a barn, not a London house.
    return max(top - rise, mid - 3.0, 0.6 * top)


def mask(cols, rows, w, h):
    """Cells of a w x h window whose centres are inside the ring (even-odd), the ring in cell coordinates."""
    yy, xx = np.mgrid[0:h, 0:w]
    px, py = xx + 0.5, yy + 0.5
    inside = np.zeros((h, w), bool)
    n = len(cols)
    for i in range(n):
        x1, y1, x2, y2 = cols[i], rows[i], cols[(i + 1) % n], rows[(i + 1) % n]
        if y1 == y2:
            continue
        cross = ((y1 > py) != (y2 > py)) & (px < x1 + (py - y1) * (x2 - x1) / (y2 - y1))
        inside ^= cross
    return inside


if __name__ == '__main__':
    J = json.load(open(grid.CITY))
    frame = grid.Frame(J)
    e0, n0, e1, n1 = frame.osgb_box()
    roof = grid.mosaic('dsm-last', e0, n0, e1, n1)
    ground = grid.mosaic('dtm', e0, n0, e1, n1)
    out = []
    for b in J['buildings']:
        ring = [tuple(p) for p in b['p']]
        E, N = frame.to_osgb(np.array([p[0] for p in ring]), np.array([p[1] for p in ring]))
        cols, rows = np.asarray(E) - e0 * 1000, n1 * 1000 - np.asarray(N)
        c0, r0 = int(cols.min()) - 3, int(rows.min()) - 3
        w, h = int(cols.max()) + 4 - c0, int(rows.max()) + 4 - r0
        c = centroid(ring)
        if c0 < 0 or r0 < 0 or c0 + w > roof.shape[1] or r0 + h > roof.shape[0]:
            continue
        m = mask(cols - c0, rows - r0, w, h)
        inner = ndimage.binary_erosion(m)
        if inner.sum() >= 12:
            m = inner
        if m.sum() < 4:
            continue
        R, G = roof[r0:r0 + h, c0:c0 + w], ground[r0:r0 + h, c0:c0 + w]
        # The ground round the building: the terrain under and beside it (the terrain model is smoothed under roofs).
        near = ndimage.binary_dilation(m, iterations=3) & (G > grid.NODATA + 1)
        if not near.any():
            continue
        g = float(np.median(G[near]))
        ok = m & (R > grid.NODATA + 1)
        cover = ok.sum() / m.sum()
        if ok.sum() < 4:
            continue
        v = R[ok] - g
        lo, mid, hi, top = np.percentile(v, [15, 50, 80, 92])
        out.append([round(c[0], 1), round(c[1], 1), int(m.sum()), round(float(cover), 2),
                    round(float(lo), 1), round(float(mid), 1), round(float(hi), 1), round(float(top), 1),
                    round(float(walls(b, ring, mid, hi, top)), 1)])
    json.dump(out, open(os.path.join(areas.cache(), 'building-heights.json'), 'w'), separators=(',', ':'))
    print(f'building-heights: {len(out)} of {len(J["buildings"])} buildings measured')
