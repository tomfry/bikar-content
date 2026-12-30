#!/usr/bin/env python3
"""Finds every tree crown in the Environment Agency's canopy raster and trims the borough tree list to the map.

    tools/london/.venv/bin/python tools/london/fetch.py vom        # the canopy raster (and gla-trees: see below)
    tools/london/.venv/bin/python tools/london/canopy.py [--area richmond]

Writes two files into the area's cache folder (tools/london/cache for London) for refine.py's trees step:

  canopy-trees.json   [[x, y, height, crown radius], ...] in map metres: one per crown the LIDAR saw. A crown is a
                      local high point of the canopy (the search widens with height, so a big plane is one tree, not
                      five), and its radius is the canopy that's nearer to it than to any other top.
  gla-trees.json      [[x, y, genus, height or 0, spread or 0, kind of land, canopy], ...]: the GLA's public realm
                      trees (cache/gla-trees-2025.csv, from the London Datastore) inside the map's box, each with
                      the highest canopy the LIDAR saw within 3 m of its trunk (0 where it saw none).

The survey is flown in winter, so a bare crown reads narrower than it is in leaf; refine.py scales the radii to
the spreads the boroughs measured.

Contains public sector information licensed under the Open Government Licence v3.0 (Environment Agency; GLA)."""
import csv, json, os, re, sys
import numpy as np
from scipy import ndimage
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # its neighbours, under python3 -I too
import grid

import areas
CACHE = areas.cache()                   # canopy-trees.json and gla-trees.json are the area's own
MIN_HEIGHT = 3.0        # the raster starts at 2.5 m; under 3 m it's hedges and shrubs
MARGIN = 40             # cells of the neighbouring tiles read round each tile, so crowns on a seam are whole


def crowns(frame):
    e0, n0, e1, n1 = frame.osgb_box()
    out = []
    missing = 0
    for nk in range(n0, n1):
        for ek in range(e0, e1):
            if grid.tile('vom', ek, nk) is None:
                missing += 1
                continue
            # This tile with a margin from its neighbours: rows run north to south.
            block = grid.mosaic('vom', ek - 1, nk - 1, ek + 2, nk + 2)
            a = block[1000 - MARGIN:2000 + MARGIN, 1000 - MARGIN:2000 + MARGIN]
            h = np.where(a > 0, a, 0).astype(np.float32)
            if not (h >= MIN_HEIGHT).any():
                continue
            smooth = ndimage.gaussian_filter(h, 1.0)
            # A top is the highest cell within a reach that grows with the tree: 2 m for a small tree, 5 m for a plane.
            top = np.zeros(h.shape, bool)
            for lo, hi, reach in [(MIN_HEIGHT, 7, 2), (7, 12, 3), (12, 18, 4), (18, 999, 5)]:
                size = 2 * reach + 1
                yy, xx = np.ogrid[-reach:reach + 1, -reach:reach + 1]
                disc = (xx * xx + yy * yy) <= reach * reach
                peak = ndimage.maximum_filter(smooth, footprint=disc) == smooth
                top |= peak & (smooth >= lo) & (smooth < hi)
            top &= h >= MIN_HEIGHT
            # Flat crowns give runs of equal cells: one top per run.
            lab, n = ndimage.label(top, structure=np.ones((3, 3)))
            if n == 0:
                continue
            idx = np.arange(1, n + 1)
            cy, cx = np.array(ndimage.center_of_mass(top, lab, idx)).T
            ty, tx = np.clip(np.rint(cy).astype(int), 0, h.shape[0] - 1), np.clip(np.rint(cx).astype(int), 0, h.shape[1] - 1)
            height = ndimage.maximum(h, lab, idx)
            # Each canopy cell belongs to its nearest top (if it's within 12 m and at least a third of that top's height).
            seeds = np.zeros(h.shape, np.int32)
            seeds[ty, tx] = idx
            dist, (iy, ix) = ndimage.distance_transform_edt(seeds == 0, return_indices=True)
            owner = seeds[iy, ix]
            mine = (h >= 2.5) & (dist <= 12) & (h >= height[owner - 1] / 3)
            area = np.bincount(owner[mine], minlength=n + 1)[1:]
            radius = np.sqrt(np.maximum(area, 1) / np.pi)
            core = (ty >= MARGIN) & (ty < MARGIN + 1000) & (tx >= MARGIN) & (tx < MARGIN + 1000)
            # Cell centres on the OS grid: the block's top left corner is ((ek - 1) km, (nk + 2) km).
            east = ek * 1000 - MARGIN + cx + 0.5
            north = (nk + 1) * 1000 + MARGIN - cy - 0.5
            x, y = frame.to_map(east[core], north[core])
            inside = (x >= frame.x0) & (x <= frame.x0 + frame.size) & (y >= frame.y0) & (y <= frame.y0 + frame.size)
            for X, Y, H, R in zip(x[inside], y[inside], height[core][inside], radius[core][inside]):
                out.append([round(float(X), 1), round(float(Y), 1), round(float(H), 1), round(float(R), 1)])
    if missing:
        print(f'canopy: {missing} tiles not fetched yet (fetch.py vom)')
    return out


def metres(s):
    """'8 m', '05 to 10 m', '7.5 m', 'Not recorded' -> metres (the middle of a range), or 0."""
    v = [float(n) for n in re.findall(r'\d+(?:\.\d+)?', s or '')]
    if not v or 'm' not in s:
        return 0.0
    return round(sum(v[:2]) / len(v[:2]), 1)


def gla(frame):
    path = os.path.join(areas.SHARED, 'gla-trees-2025.csv')
    if not os.path.exists(path):
        print('canopy: no gla-trees-2025.csv in the cache (fetch.py gla-trees)')
        return None
    out = []
    with open(path, encoding='utf-8-sig', newline='') as f:
        for r in csv.DictReader(f):
            try:
                lat, lon = float(r['lat']), float(r['lon'])
            except ValueError:
                continue
            x, y = (lon - frame.lon0) * frame.kx, (frame.lat0 - lat) * 110574
            if not (frame.x0 <= x <= frame.x0 + frame.size and frame.y0 <= y <= frame.y0 + frame.size):
                continue
            genus = r['taxon_genus'] if r['taxon_genus'] not in ('NA', '') else ''
            out.append([round(x, 1), round(y, 1), genus, metres(r['height_m']), metres(r['canopy_m']), r['location']])
    # The canopy the LIDAR saw right at each trunk (the highest cell within 3 m; 0 where it saw none).
    e0, n0, e1, n1 = frame.osgb_box()
    canopy = grid.mosaic('vom', e0, n0, e1, n1)
    high = ndimage.maximum_filter(np.where(canopy > 0, canopy, 0), size=7)
    E, N = frame.to_osgb(np.array([t[0] for t in out]), np.array([t[1] for t in out]))
    col = np.clip((np.asarray(E) - e0 * 1000).astype(int), 0, high.shape[1] - 1)
    row = np.clip((n1 * 1000 - np.asarray(N)).astype(int), 0, high.shape[0] - 1)
    for t, v in zip(out, high[row, col]):
        t.append(round(float(v), 1))
    return out


if __name__ == '__main__':
    frame = grid.Frame()
    g = gla(frame)
    if g is not None:
        json.dump(g, open(os.path.join(CACHE, 'gla-trees.json'), 'w'), separators=(',', ':'))
        print(f'gla-trees: {len(g)} in the box; {sum(1 for t in g if t[3] > 0)} with a height, {sum(1 for t in g if t[4] > 0)} with a spread')
    c = crowns(frame)
    json.dump(c, open(os.path.join(CACHE, 'canopy-trees.json'), 'w'), separators=(',', ':'))
    hs = np.array([t[2] for t in c]) if c else np.zeros(1)
    print(f'canopy-trees: {len(c)} crowns; height median {np.median(hs):.1f} m, 90% under {np.percentile(hs, 90):.1f} m, tallest {hs.max():.1f} m')
