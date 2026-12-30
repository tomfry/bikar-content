#!/usr/bin/env python3
"""Velora's animals along the road (docs/velora-terrain.md): scenes of Bikar's own animals (Base/models/animals)
that the roadside sets down by its decks (Maps/velora/roadside.json), and where they go. Plain Python; rerun it to
write them again (the same every time: each scene is laid out from its own seed).

    python3 tools/velora/natural/wildlife.py

It writes Maps/velora/scenes/<name>.json for each scene below, puts each into roadside.json's `scenes` (its ground and
setback) and adds it to the decks it's dealt from, with how often. Everything else in roadside.json stays as it is.
"""
import json, math, os, random, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
PACK = os.path.join(ROOT, "Maps", "velora")

def scatter(rng, n, radius, keep=2.4, inner=0.0):
    """`n` spots spread over a disc of `radius` metres (none nearer than `keep` to another)."""
    out = []
    while len(out) < n:
        a = rng.uniform(0, 2 * math.pi); r = radius * math.sqrt(rng.uniform(inner, 1))
        p = (r * math.cos(a), r * math.sin(a))
        if all(math.hypot(p[0] - q[0], p[1] - q[1]) >= keep for q in out): out.append(p)
    return out

def piece(model, p, yaw, **kw):
    out = {"model": model, "at": [round(p[0], 3), round(p[1], 3)], "yaw": round(yaw, 1)}
    out.update({k: v for k, v in kw.items() if v is not None})
    return out

def flock(seed, white, black, radius, dog=True):
    """Sheep loose on a hillside, most of them grazing, heads all roughly one way (a flock drifts uphill into the wind),
    and the dog at the edge watching them."""
    rng = random.Random(seed)
    spots = scatter(rng, white + black, radius, keep=1.9)
    drift = rng.uniform(0, 360)
    out = []
    for k, p in enumerate(spots):
        dark = k >= white
        grazing = rng.random() < 0.65
        model = "base:sheep%s%s" % ("-black" if dark else "", "-grazing" if grazing else "")
        out.append(piece(model, p, drift + rng.uniform(-70, 70), scale=round(rng.uniform(0.9, 1.08), 2)))
    if dog:
        a = rng.uniform(0, 2 * math.pi)
        out.append(piece("base:dog", (math.cos(a) * (radius + 3), math.sin(a) * (radius + 3)), math.degrees(a) + 90))
    return {"pieces": out}

def herd(seed, models, n, radius, keep=3.4, scale=(0.92, 1.08), extra=()):
    rng = random.Random(seed)
    spots = scatter(rng, n, radius, keep=keep)
    drift = rng.uniform(0, 360)
    out = [piece(rng.choice(models), p, drift + rng.uniform(-80, 80), scale=round(rng.uniform(*scale), 2)) for p in spots]
    return {"pieces": out + list(extra)}

def boulders(seed, n, radius):
    rng = random.Random(seed)
    return [piece("base:boulder", p, rng.uniform(0, 360), scale=round(rng.uniform(0.6, 1.4), 2)) for p in scatter(rng, n, radius, keep=4)]

COWS = ["base:cow-black", "base:cow-black-grazing", "base:cow-friesian", "base:cow-friesian-grazing", "base:cow-jersey",
        "base:cow-jersey-grazing", "base:cow-chestnut-and-white", "base:cow-chestnut-and-white-grazing"]

def scenes():
    out = {}
    out["flock-hillside"] = flock(31, 9, 3, 15)
    out["flock-small"] = flock(37, 5, 2, 9, dog=False)
    out["cows-meadow"] = herd(41, COWS, 6, 15, keep=4.2)
    out["cows-alpine"] = herd(43, ["base:cow-chestnut-and-white", "base:cow-chestnut-and-white-grazing", "base:cow-jersey", "base:cow-jersey-grazing"], 5, 13, keep=4.2)
    out["deer-glade"] = herd(47, ["base:deer"], 5, 9, keep=2.8, scale=(0.88, 1.15))
    out["ibex-herd"] = herd(53, ["base:ibex"], 4, 9, keep=3, scale=(0.9, 1.15), extra=boulders(54, 4, 10))
    out["hens-verge"] = herd(59, ["base:hen"], 7, 4.5, keep=0.8, scale=(0.9, 1.1), extra=[piece("base:trough", (3.2, -1.5), 30)])
    # By the water, built level with it (a scene by a lake or the sea: its spots are metres above the water): a heron or
    # two standing in the shallows.
    rng = random.Random(61)
    out["herons"] = {"pieces": [piece("base:heron", (0, 2.2), rng.uniform(0, 360), lift=-0.18, flat=True),
                                piece("base:heron", (4.5, 3.4), rng.uniform(0, 360), lift=-0.22, flat=True, scale=0.92)]}
    # The rest of the farms' and the wild animals, the last few by the water.
    out["horses"] = herd(67, ["base:horse", "base:horse-grazing", "base:horse-grazing"], 4, 14, keep=5, extra=[piece("base:trough", (9, -6), 70)])
    out["donkeys"] = herd(71, ["base:donkey", "base:donkey-grazing"], 2, 4, keep=2.6)
    out["goats"] = herd(73, ["base:goat", "base:goat-grazing", "base:goat-grazing"], 6, 10, keep=2.2, extra=boulders(74, 3, 11))
    out["pigs"] = {"pieces": [piece("base:pig", (0, 0), 30), piece("base:trough", (2.4, 1.2), 80)]
                   + herd(79, ["base:piglet"], 4, 2.6, keep=0.7, scale=(0.85, 1.1))["pieces"]}
    out["fox"] = herd(83, ["base:fox"], 1, 1, keep=1)
    out["boar"] = herd(89, ["base:boar"], 1, 1, keep=1)
    out["hares"] = herd(97, ["base:hare"], 2, 5, keep=2)
    rng = random.Random(101)
    out["ducks"] = {"pieces": [piece("base:mallard", p, rng.uniform(0, 360), lift=-0.06, flat=True, scale=round(rng.uniform(0.9, 1.1), 2))
                               for p in scatter(rng, 5, 3.4, keep=0.8)]}
    out["swan"] = {"pieces": [piece("base:swan", (0, 2.4), rng.uniform(0, 360), lift=-0.05, flat=True)]}
    out["stork"] = {"pieces": [piece("base:stork", (0, 1.6), rng.uniform(0, 360), lift=-0.2, flat=True)]}
    out["flamingos"] = {"pieces": [piece("base:flamingo", p, 200 + rng.uniform(-50, 50), lift=-0.3, flat=True, scale=round(rng.uniform(0.9, 1.08), 2))
                                   for p in scatter(rng, 9, 7, keep=1.4)]}
    return out

# Each scene as roadside.json's `scenes` has it (the ground it takes, how far from the road, how steep it may stand).
KINDS = {
    "flock-hillside": dict(radius=18, setback=[6, 16], rise=7, step=6, big=True, open=True),
    "flock-small": dict(radius=11, setback=[4, 12], rise=5, step=5),
    "cows-meadow": dict(radius=17, setback=[6, 14], rise=4.5, step=3.5, big=True, open=True),
    "cows-alpine": dict(radius=15, setback=[5, 14], rise=6, step=5, big=True, open=True),
    "deer-glade": dict(radius=11, setback=[8, 22], rise=5, step=4.5, big=True),
    "ibex-herd": dict(radius=12, setback=[8, 24], rise=14, step=12, big=True, slopeAbove=4),
    "hens-verge": dict(radius=5, setback=[3, 6], rise=1.5, step=1.5),
    "herons": dict(radius=6, setback=[5, 5], rise=99, step=99, water="lake", big=True),
    "horses": dict(radius=16, setback=[6, 14], rise=4, step=3.5, big=True, open=True),
    "donkeys": dict(radius=6, setback=[4, 9], rise=2.5, step=2.5),
    "goats": dict(radius=12, setback=[6, 18], rise=10, step=9, big=True),
    "pigs": dict(radius=5, setback=[4, 8], rise=1.5, step=1.5),
    "fox": dict(radius=2, setback=[6, 14], rise=3, step=3),
    "boar": dict(radius=2.5, setback=[8, 18], rise=3, step=3),
    "hares": dict(radius=6, setback=[5, 14], rise=3, step=3),
    "ducks": dict(radius=5, setback=[5, 5], rise=99, step=99, water="lake"),
    "swan": dict(radius=4, setback=[5, 5], rise=99, step=99, water="lake"),
    "stork": dict(radius=3, setback=[5, 5], rise=99, step=99, water="lake"),
    "flamingos": dict(radius=9, setback=[6, 6], rise=99, step=99, water="sea", big=True),
}

# Which decks deal them, and how often (each deck is matched by its biome and, where it has one, flavour or snow).
DEALS = [
    (dict(biome=["village"], flavour=["mediterranean"]), "big", [("flock-hillside", 2), ("cows-meadow", 1), ("horses", 2), ("goats", 2)]),
    (dict(biome=["village"], flavour=["mediterranean"]), "small", [("hens-verge", 2), ("flock-small", 1), ("donkeys", 2), ("pigs", 1), ("hares", 1), ("fox", 1)]),
    (dict(biome=["village"], flavour=["alpine"]), "big", [("flock-hillside", 2), ("cows-alpine", 3), ("horses", 1), ("goats", 2)]),
    (dict(biome=["village"], flavour=["alpine"]), "small", [("hens-verge", 1), ("flock-small", 2), ("pigs", 1), ("hares", 1)]),
    (dict(biome=["village"]), "big", [("flock-hillside", 2), ("cows-meadow", 2), ("horses", 2)]),
    (dict(biome=["village"]), "small", [("hens-verge", 2), ("flock-small", 1), ("pigs", 2), ("donkeys", 1), ("hares", 2), ("fox", 1)]),
    (dict(biome=["coast"]), "big", [("flock-hillside", 1), ("herons", 1), ("goats", 1), ("flamingos", 2)]),
    (dict(biome=["coast"]), "small", [("donkeys", 1), ("stork", 1)]),
    (dict(biome=["forest"]), "big", [("deer-glade", 3), ("herons", 2)]),
    (dict(biome=["forest"]), "small", [("fox", 2), ("boar", 2), ("ducks", 2), ("swan", 1), ("stork", 1)]),
    (dict(biome=["alpine"], snowy=False), "big", [("ibex-herd", 3), ("cows-alpine", 3), ("flock-hillside", 2), ("goats", 2)]),
    (dict(biome=["alpine"], snowy=False), "small", [("flock-small", 2), ("hares", 1)]),
    (dict(biome=["alpine", "snow"]), "big", [("ibex-herd", 2)]),
]

HEADERS = {
    ("village", "mediterranean"): '    { "biome": ["village"], "flavour": ["mediterranean"],',
    ("village", "alpine"): '    { "biome": ["village"], "flavour": ["alpine"],',
    ("village", None): '    { "biome": ["village"],',
    ("coast", None): '    { "biome": ["coast"],',
    ("forest", None): '    { "biome": ["forest"],',
    ("alpine", "snowless"): '    { "biome": ["alpine"], "snowy": false,',
    ("alpine snow", None): '    { "biome": ["alpine", "snow"],',
}

def header(want):
    b = " ".join(want["biome"])
    if "flavour" in want: return HEADERS[(b, want["flavour"][0])]
    if want.get("snowy") is False: return HEADERS[(b, "snowless")]
    return HEADERS[(b, None)]

def kind_text(name, k):
    """A scene kind written as roadside.json's are: its rules on one line, its variants under them."""
    rules = ", ".join("\"%s\": %s" % (key, json.dumps(v)) for key, v in k.items())
    head = '    "%s": { ' % name
    return head + rules + ",\n" + " " * len(head) + '"variants": [ { "scenes": ["%s"] } ] }' % name

def main():
    sc = scenes()
    for name, s in sc.items():
        path = os.path.join(PACK, "scenes", name + ".json")
        lines = ["{ \"pieces\": ["] + ["    " + json.dumps(p, ensure_ascii=False) + ("," if i < len(s["pieces"]) - 1 else "") for i, p in enumerate(s["pieces"])] + ["] }"]
        open(path, "w").write("\n".join(lines) + "\n")
    path = os.path.join(PACK, "roadside.json")
    text = open(path).read()
    lines = text.split("\n")
    # The kinds: this tool's block at the end of `scenes` (taken out first, so it can be rerun).
    mark = "    // wildlife.py"
    lines = [l for l in lines if not any(l.startswith('    "%s": {' % n) or l.startswith(" " * (len('    "%s": { ' % n)) + '"variants": [ { "scenes": ["%s"] }' % n) for n in KINDS)]
    d = lines.index('  "decks": [')
    end = d - 1
    while lines[end].strip() != "},": end -= 1
    last = end - 1
    while not lines[last].strip(): last -= 1
    if not lines[last].rstrip().endswith(","): lines[last] = lines[last].rstrip() + ","
    block = [""] + ",\n".join(kind_text(n, k) for n, k in KINDS.items()).split("\n")
    lines = lines[:last + 1] + block + lines[end:]
    # The decks: each deal at the end of its deck's list (any earlier deal of the same scene taken out first).
    for want, which, deals in DEALS:
        h = lines.index(header(want))
        i = h
        while not lines[i].lstrip().startswith('"%s": [' % which) and not ('"%s": [' % which) in lines[i]:
            i += 1
            if i > h + 3: raise SystemExit("no %s list in %s" % (which, header(want)))
        line = lines[i]
        a = line.index('"%s": [' % which) + len('"%s": [' % which)
        b = line.index("]]", a) + 1
        items = json.loads("[" + line[a:b] + "]")
        items = [x for x in items if x[0] not in dict(deals)] + [[n, w] for n, w in deals]
        lines[i] = line[:a] + ", ".join(json.dumps(x) for x in items) + line[b:]
    out = "\n".join(lines)
    json.loads(out)   # still JSON
    open(path, "w").write(out)
    print("wrote %d scenes and roadside.json" % len(sc))

if __name__ == "__main__":
    main()
