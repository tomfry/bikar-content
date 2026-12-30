#!/usr/bin/env python3
"""Mars's dust on the tops of the models that stand on Mars: a slight oranging of every face that faces up (roofs,
ledges, the tops of tanks and panels), more the flatter it lies, none on walls (objkit's `dusted`), written into the
faces' vertex colours. Lights, glass and what lies on the ground (objkit's CLEAN) stay clean. Plain Python.

    python3 tools/velora/jezero/dust.py            # dust every model in MODELS not dusted yet
    python3 tools/velora/jezero/dust.py --check    # say which are dusted and how many faces each would take

A model is dusted once (its header says so); base.py's buildings are dusted as they're written. Which way a part's faces
point is worked out from the part itself (Bikar's own exported models are wound the other way round from an OBJ's), so
a roof is a face whose outside faces up.
"""
import math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))       # bikar-content
sys.path.insert(0, HERE)
import objkit as K

MARK = "# Mars's dust on its tops: tools/velora/jezero/dust.py"
# The models that stand on Mars: the base (Velora's) and the roadside's Mars scenes (Bikar's own).
MODELS = ["Maps/velora/models/olympus-base.obj"] + [
    "Base/models/scenes/scene-%s%s.obj" % (n, lod) for n in ("landing-pad", "cargo-yard", "dish-cluster", "greenhouse", "pipe-run",
                                                             "weather-station", "sample-cache", "rover-tracks")
    for lod in ("", ".far", ".mid", ".distant")]
# (Not the roadside's habitat, base:mars-habitat: its file is proved against the app's code by its tests,
# ModelExportOBJ.swift, so it has to stay as exported.)

def dust(path, write=True):
    lines = open(path).read().split("\n")
    if any(l.startswith(MARK) for l in lines): return None
    verts = []        # (line index, position, colour)
    faces = []        # (part, material, [vertex indices])
    part, mat = 0, None
    for i, l in enumerate(lines):
        t = l.split("#")[0].split()
        if not t: continue
        if t[0] == "v":
            verts.append([i, tuple(map(float, t[1:4])), tuple(map(float, t[4:7])) if len(t) >= 7 else (1.0, 1.0, 1.0)])
        elif t[0] == "o": part += 1
        elif t[0] == "usemtl": mat = t[1]
        elif t[0] == "f":
            idx = []
            for c in t[1:]:
                k = int(c.split("/")[0])
                idx.append(k - 1 if k > 0 else len(verts) + k)
            faces.append((part, mat, idx))
    # Which way each part is wound: its faces' normals against the way out from its middle, area-weighted.
    middle, out = {}, {}
    for p, _, idx in faces:
        for k in idx:
            m = middle.setdefault(p, [0.0, 0.0, 0.0, 0])
            for a in range(3): m[a] += verts[k][1][a]
            m[3] += 1
    for p, m in middle.items(): middle[p] = tuple(m[a] / m[3] for a in range(3))
    for p, _, idx in faces:
        pts = [verts[k][1] for k in idx]
        n = K.normal(pts)
        area = math.sqrt(sum(x * x for x in K.cross(K.sub(pts[1], pts[0]), K.sub(pts[2], pts[0]))))
        c = tuple(sum(q[a] for q in pts) / len(pts) for a in range(3))
        out[p] = out.get(p, 0.0) + area * sum(n[a] * (c[a] - middle[p][a]) for a in range(3))
    # Each vertex takes its faces' dust (a vertex shared by a roof and a wall, the average of theirs).
    take = {}
    dusted = 0
    for p, m, idx in faces:
        if K.clean(m): continue
        ny = K.normal([verts[k][1] for k in idx])[1] * (1 if out.get(p, 1) >= 0 else -1)
        if ny > 0.25: dusted += 1
        for k in idx: take.setdefault(k, []).append(ny)
    for k, nys in take.items():
        ny = sum(nys) / len(nys)
        verts[k][2] = K.dusted(verts[k][2], ny)
    if write:
        for i, pos, col in verts:
            lines[i] = "v %s %s %s %.4f %.4f %.4f" % (fmt(pos[0]), fmt(pos[1]), fmt(pos[2]), col[0], col[1], col[2])
        at = next((i for i, l in enumerate(lines) if not l.startswith("#")), 0)
        lines.insert(at, MARK + " (%d faces)." % dusted)
        open(path, "w").write("\n".join(lines))
    return dusted, len(faces), sum(1 for v in out.values() if v < 0), len(out)

def fmt(x):
    s = ("%.4f" % x).rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s

def main():
    check = "--check" in sys.argv
    for rel in MODELS:
        path = os.path.join(ROOT, rel)
        if not os.path.exists(path): continue
        r = dust(path, write=not check)
        if r is None: print("%-52s dusted already" % rel); continue
        print("%-52s %4d of %4d faces dusted (%d of %d parts wound the other way)%s" % (rel, r[0], r[1], r[2], r[3], "" if check else ": written"))

if __name__ == "__main__":
    main()
