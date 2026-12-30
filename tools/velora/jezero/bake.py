#!/usr/bin/env python3
"""Lays Jezero's real ground into Velora's height grid (Maps/velora/heights.png), where Mars is. Plain Python,
nothing to install.

    python3 tools/velora/jezero/bake.py

Every cell north of the channel is the crater's own height (the USGS 20 m mosaic, read bilinear, lifted as network.py
lifts it), out to the new coast (network.py's `inland`): within a few hundred metres of the shore the ground comes down
to the sea (further where it's higher, so the rim's high ground meets the sea as a cliff, not a wall), and beyond it the
sea bed is the grid's own. The ground then meets every one of Jezero's roads, and the warp tunnels where they come up on
Mars, as the island's own bake makes it meet its roads: within 8 m of a road's middle it's the road's height, and the
difference eases out over a bank three times as long as it's high (30 to 150 m). The rest of the island is left exactly
as it is, but for any land of SOURCE's Mars beyond this coast, which goes back to sea bed.

It starts from SOURCE's grid, the ground without Jezero, so it can be rerun. `lay` lays a grid of any place and
size.

BikarTests/TerrainBake.swift bakes the rest of the grid from the island's generator: run this after it, if it's run.
"""
import array, json, math, os, struct, sys, zlib
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))       # bikar-content
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
from network import X0, Y0, LIFT, inland, ease, VELORA
from dem import row, STRIP

HEIGHTS = os.path.join(ROOT, "Maps", "velora", "heights.png")
# The grid, as map.json's world.terrain.base says (and TerrainBakeGrid).
ORIGIN = (-7800.0, -10600.0); CELL = 8.0; LOW, HIGH = -49.0, 1419.0
SEA = -47.0            # the sea bed in the channel, as the grid has it
# The box of cells this rewrites: everything north of the channel's middle.
I1, J1 = 1700, 800     # x up to 5800, y up to -4200
# The map without Jezero, whose grid every run starts from.
SOURCE = os.path.join(HERE, "source")

def read_png(path):
    raw = open(path, "rb").read()
    pos, idat, w, h = 8, b"", 0, 0
    while pos < len(raw):
        n = struct.unpack(">I", raw[pos:pos + 4])[0]; t = raw[pos + 4:pos + 8]; c = raw[pos + 8:pos + 8 + n]
        if t == b"IHDR":
            w, h, bits, ctype = struct.unpack(">IIBB", c[:10])
            assert bits == 16 and ctype == 0 and c[12] == 0, "expected a 16-bit greyscale PNG, not interlaced"
        if t == b"IDAT": idat += c
        pos += 12 + n
    dat = zlib.decompress(idat)
    stride = w * 2
    out = array.array("H", bytes(w * h * 2))
    prev = bytearray(stride); p = 0
    for j in range(h):
        f = dat[p]; line = bytearray(dat[p + 1:p + 1 + stride]); p += 1 + stride
        if f == 1:
            for i in range(2, stride): line[i] = (line[i] + line[i - 2]) & 255
        elif f == 2:
            for i in range(stride): line[i] = (line[i] + prev[i]) & 255
        elif f == 3:
            for i in range(stride): line[i] = (line[i] + (((line[i - 2] if i >= 2 else 0) + prev[i]) >> 1)) & 255
        elif f == 4:
            for i in range(stride):
                a = line[i - 2] if i >= 2 else 0; b = prev[i]; c = prev[i - 2] if i >= 2 else 0
                pp = a + b - c; pa = abs(pp - a); pb = abs(pp - b); pc = abs(pp - c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        row16 = array.array("H", bytes(line)); row16.byteswap()
        out[j * w:(j + 1) * w] = row16
        prev = line
    return w, h, out

def write_png(path, w, h, px):
    rows = []
    for j in range(h):
        r = array.array("H", px[j * w:(j + 1) * w]); r.byteswap()
        b = r.tobytes()
        # Filter 1 (sub), as the grid was written.
        f = bytearray(len(b)); f[0:2] = b[0:2]
        for i in range(2, len(b)): f[i] = (b[i] - b[i - 2]) & 255
        rows.append(b"\x01" + bytes(f))
    def chunk(t, d): return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    data = zlib.compress(b"".join(rows), 9)
    open(path, "wb").write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 16, 0, 0, 0, 0)) + chunk(b"IDAT", data) + chunk(b"IEND", b""))

def lay(px, w, h, origin, cell, low, high, box, roads, ext=VELORA, old_land_box=None):
    """Lays the crater's ground into a grid `px` (16-bit samples, w × h, from `origin` every `cell` metres, `low` to
    `high` metres), over its first box[0] × box[1] cells: the ground to the coast `ext` (network.py's), the sea beyond,
    the roads met. Where the grid had land that's now out at sea and in `old_land_box` (x0, y0, x1, y1), it's sea bed."""
    W, H = min(box[0], w), min(box[1], h)
    # The crater's rows this needs, read once.
    c0, r0, _, _ = STRIP
    rlo = int((origin[1] - Y0) / 20) - 2; rhi = int((origin[1] + H * cell - Y0) / 20) + 2
    clo = int((origin[0] - X0) / 20) - 2; chi = int((origin[0] + W * cell - X0) / 20) + 2
    rlo, clo = max(rlo, -r0), max(clo, -c0)
    dem = {}
    for r in range(rlo, rhi + 1):
        line = row(r0 + r)
        dem[r] = line[c0 + clo:c0 + chi + 1]
    def ground(x, y):
        c = (x - X0) / 20 - clo; r = (y - Y0) / 20
        i = int(math.floor(c)); j = int(math.floor(r)); fx = c - i; fy = r - j
        a, b = dem.get(j), dem.get(j + 1)
        if a is None or b is None or i < 0 or i + 1 >= len(a): return SEA
        return (a[i] * (1 - fx) + a[i + 1] * fx) * (1 - fy) + (b[i] * (1 - fx) + b[i + 1] * fx) * fy + LIFT
    q = 65535 / (high - low)
    # 1. The crater's ground, out to its coast; beyond it the sea.
    grid = {}
    for j in range(H):
        y = origin[1] + j * cell
        for i in range(W):
            x = origin[0] + i * cell
            d = inland(x, y, ext)
            if d >= 0:
                g = ground(x, y)
                fade = 300 + 0.6 * max(g, 0)        # the higher the ground at the coast, the longer it takes to come down
                grid[j * w + i] = g * ease(d / fade)
            elif d > -260:
                grid[j * w + i] = SEA * ease(-d / 250)
            elif old_land_box and old_land_box[0] < x < old_land_box[2] and old_land_box[1] < y < old_land_box[3] and low + px[j * w + i] / q > SEA + 1:
                grid[j * w + i] = SEA                 # the old Mars's land beyond the coast, now sea (islets elsewhere stay)
    # 2. The ground meets the roads (and the tunnels where they're under Mars's ground).
    near = {}   # cell -> (distance to the nearest road's middle, that road's height there)
    for r in roads:
        tunnel = r["k"] == "tunnel"
        reach = 8 + (150 if tunnel else 60)
        pts = r["p"]
        for (ax, ay, ah), (bx, by, bh) in zip(pts, pts[1:]):
            n = max(int(math.hypot(bx - ax, by - ay) / 6), 1)
            for k in range(n + (1 if (bx, by) == tuple(pts[-1][:2]) else 0)):
                t = k / n
                x, y, hr = ax + (bx - ax) * t, ay + (by - ay) * t, ah + (bh - ah) * t
                if tunnel and inland(x, y, ext) < 0: continue
                ci, cj = (x - origin[0]) / cell, (y - origin[1]) / cell
                rr = int(reach / cell) + 1
                for jj in range(max(int(cj) - rr, 0), min(int(cj) + rr + 2, H)):
                    dy = (origin[1] + jj * cell) - y
                    if abs(dy) > reach: continue
                    for ii in range(max(int(ci) - rr, 0), min(int(ci) + rr + 2, W)):
                        dx = (origin[0] + ii * cell) - x
                        dd = dx * dx + dy * dy
                        if dd > reach * reach: continue
                        c = jj * w + ii
                        old = near.get(c)
                        if old is None or dd < old[0]: near[c] = (dd, hr, reach)
    met = 0
    for c, (dd, hr, reach) in near.items():
        if c not in grid: continue
        g = grid[c]; d = math.sqrt(dd)
        bank = min(max(3 * abs(hr - g), 30), 150)
        wgt = 1.0 if d <= 8 else (1 - ease((d - 8) / bank)) if d < 8 + bank else 0.0
        if wgt > 0: grid[c] = g + (hr - g) * wgt; met += 1
    # 3. Into the grid.
    changed, top = 0, -1e9
    for c, hh in grid.items():
        top = max(top, hh)
        v = min(max(int(round((hh - low) * q)), 0), 65535)
        if px[c] != v: px[c] = v; changed += 1
    assert top < high, "the ground reaches %.0f m, over the grid's top (%.0f m)" % (top, high)
    return met, changed, top

def main():
    w, h, px = read_png(os.path.join(SOURCE, "heights.png"))
    print("heights.png %d x %d (without Jezero)" % (w, h))
    import roads as R, mapjson
    roads = [r for r in R.island(mapjson.load(R.MAP))["roads"] if r["a"].startswith("J") or r["b"].startswith("J")]
    # (The old Mars, Olympus's, stood north of the channel: whatever land it left beyond the new coast goes.)
    met, changed, top = lay(px, w, h, ORIGIN, CELL, LOW, HIGH, (I1, J1), roads, VELORA, old_land_box=(-9000, -12000, 6000, -5100))
    print("%d cells meet a road" % met)
    write_png(HEIGHTS, w, h, px)
    print("%d cells changed; Mars reaches %.0f m; wrote %s (%.1f MB)" % (changed, top, os.path.relpath(HEIGHTS, ROOT), os.path.getsize(HEIGHTS) / 1e6))

if __name__ == "__main__":
    main()
