"""Puts Velora's reshaped coastlines (Coastline.swift's rings) into the pack's map.json (world.terrain.coasts), each
point to a tenth of a metre, keeping everything else in the file as it is.
   python3 tools/velora/coasts.py /tmp/coasts.json"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import mapjson  # noqa: E402

if len(sys.argv) != 2:
    sys.exit(__doc__)
rings = json.load(open(sys.argv[1]))
path = os.environ.get("BIKAR_VELORA_MAP") or mapjson.pack("velora")
J = mapjson.load(path)
J["world"]["terrain"]["coasts"] = [[[round(x, 1), round(y, 1)] for x, y in ring] for ring in rings]
print("%s %s: coasts %s" % ("wrote" if mapjson.save(path, J) else "no change to", os.path.relpath(path), [len(r) for r in rings]))
