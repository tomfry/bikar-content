"""Velora's height grid as plain arrays: heights.png (16-bit, map.json's world.terrain.base) to and from raw
little-endian 32-bit floats in metres, the form Content/tools/velora/natural/land.swift reads and writes."""
import array, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(HERE, "..", "jezero"))
import bake  # read_png, write_png

def png_to_f32(png, low, high, out):
    w, h, px = bake.read_png(png)
    q = (high - low) / 65535
    a = array.array("f", (low + v * q for v in px))
    if sys.byteorder != "little": a.byteswap()
    with open(out, "wb") as f: a.tofile(f)
    return w, h

def f32_to_png(src, w, h, png, low=None, high=None):
    a = array.array("f")
    with open(src, "rb") as f: a.fromfile(f, w * h)
    if sys.byteorder != "little": a.byteswap()
    lo = min(a) if low is None else low
    hi = max(a) if high is None else high
    lo = float(int(lo) - 1) if low is None else lo
    hi = float(int(hi) + 2) if high is None else hi
    q = 65535 / (hi - lo)
    px = array.array("H", (min(max(int(round((v - lo) * q)), 0), 65535) for v in a))
    bake.write_png(png, w, h, px)
    return lo, hi

if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "tof32":
        m = json.load(open(sys.argv[2]))["world"]["terrain"]["base"]
        print(png_to_f32(sys.argv[3], m["low"], m["high"], sys.argv[4]))
    elif cmd == "topng":
        print(f32_to_png(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]))
