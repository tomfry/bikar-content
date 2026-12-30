"""Draws Velora's coastlines, roads and villages from above, from its pack's map.json (a quick look before building the
app).
   python3 tools/velora/preview.py Maps/velora/map.json out.png [size]"""
import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from png import write_png

w = json.load(open(sys.argv[1]))["world"]
d = {"coasts": w["terrain"]["coasts"],
     "roads": [{"k": r["kind"], "p": r["points"]} for r in w["network"]["roads"]],
     "villages": [{"c": v["centre"]} for v in w["villages"]]}
N = int(sys.argv[3]) if len(sys.argv) > 3 else 700
lo, size = w["box"]["origin"], w["box"]["size"]
px = bytearray([30, 60, 110] * N * N)
def to(p): return (p[0] - lo[0]) / size * N, (p[1] - lo[1]) / size * N
for ring in d["coasts"]:
    pts = [to(p) for p in ring]
    ys = [p[1] for p in pts]
    for y in range(max(int(min(ys)), 0), min(int(max(ys)) + 1, N)):
        yc = y + 0.5
        xs = []
        for i in range(len(pts)):
            (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % len(pts)]
            if (y0 <= yc < y1) or (y1 <= yc < y0):
                xs.append(x0 + (yc - y0) * (x1 - x0) / (y1 - y0))
        xs.sort()
        for a, b in zip(xs[0::2], xs[1::2]):
            for x in range(max(int(a + 0.5), 0), min(int(b + 0.5), N)):
                i = (y * N + x) * 3; px[i:i + 3] = bytes([120, 170, 90])
for r in d["roads"]:
    for k in range(len(r["p"]) - 1):
        (x0, y0), (x1, y1) = to(r["p"][k]), to(r["p"][k + 1])
        steps = int(max(abs(x1 - x0), abs(y1 - y0)) * 2) + 1
        for s in range(steps + 1):
            x, y = int(x0 + (x1 - x0) * s / steps), int(y0 + (y1 - y0) * s / steps)
            if 0 <= x < N and 0 <= y < N:
                i = (y * N + x) * 3; px[i:i + 3] = bytes([45, 45, 50]) if r["k"] not in ("bridge", "tunnel") else bytes([200, 200, 210])
for v in d["villages"]:
    x, y = map(int, to(v["c"]))
    for dx in range(-2, 3):
        for dy in range(-2, 3):
            if 0 <= x + dx < N and 0 <= y + dy < N:
                i = ((y + dy) * N + x + dx) * 3; px[i:i + 3] = bytes([230, 120, 60])
write_png(sys.argv[2], N, N, px)
