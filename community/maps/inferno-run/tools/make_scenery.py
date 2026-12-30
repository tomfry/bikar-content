#!/usr/bin/env python3
"""Makes Inferno Run's scenery (version 7), the way anyone can make a map's: plain files beside its map.json.

Version 5 redraws the three skylines at 2,048 x 512 (textures.py: the same ranges, four times finer up and twice
across, their slopes clean lines and their smoke soft) and stands the far ashgaunt's feet on the ground
(creatures.py). Version 7 puts every rider in the troopers' armour, each in a colourway of their own (armour.py; the
cast's names and lines are cast.json's, written by hand). Everything else is version 4's.

    cd community/maps/inferno-run && python3 tools/make_scenery.py && bikar map check . && bikar map pack .

Three routes from one outpost:
- Inferno Run (8.1 km), a story: out of the outpost's yard on Reactor Row, in through a blast door to the base's
  corridors and its Control Deck, across the Crag Yard, into the Slime Hall and the Gate Room, through the gate into
  Hell (the Molten Stair, Cinder Crest, the keep and its Hall of Pillars, Vent Road), and out through Hell's gatehouse
  down the Return Ramp to the line. `PLAN` holds where each stretch is.
- The Reactor Ring (2.1 km), a floodlit crit round the coolant pool: the Coolant Ramp's KOM, the Turbine Hall, the
  sprint in front of the crew.
- The Ashfall Ascent (17.4 km), the long one: the South Depot, Hell's Glass Flats, Cinderhold's switchbacks and lava
  tube to the Caldera Rim, the Ashfall's long descent, the Burning Shore sprint and the Long Road Home. `ROUTE3` and
  `PLAN3` hold its road, its profile and its stretches; `update_map` writes it, the grown world and the crit's KOM
  into map.json.

Writes map.json's world and routes (update_map), textures/*.png (textures.py), models/*.obj and their far versions
(models.py: version 2's pieces kept in Hell; outpost.py: the base's halls, doors and yard; hell.py: Hell's trees,
cages, huts, arches, mesas and peaks; ashfall.py: the third route's country; creatures.py and armour.py: the creatures
and the troopers' armour), materials.json, scenes/*.json, props.json, theme.json (with its zones), life.json and the
skins. Every shape, picture and name is made for Bikar. Nothing here is code the app runs: it reads only the files
this writes (AGENTS.md is their specification).
"""

import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True  # nothing left in tools/ but the scripts

import ashfall  # noqa: E402
import hell  # noqa: E402
import models  # noqa: E402
import outpost  # noqa: E402
import textures  # noqa: E402
from kit import heading, load_routes, rng  # noqa: E402

MAP = os.path.dirname(HERE)
M, C, A = "inferno-run", "reactor-ring", "ashfall-ascent"

# Where each stretch of the main route is, as fractions of its lap (8,104 m drawn).
PLAN = {
    "door-1": 0.036,            # blast door into the base
    "deck": (0.070, 0.105),     # the Control Deck (the computer room)
    "airlock": 0.136,           # out into the Crag Yard
    "door-2": 0.210,            # back in
    "slime": (0.215, 0.262),    # the Slime Hall
    "gate-room": (0.285, 0.300),
    "gate-in": 0.300,           # the gate into Hell
    "stair": (0.309, 0.623),    # the Molten Stair (the KOM)
    "crest": (0.623, 0.660),    # Cinder Crest
    "keep": (0.660, 0.784),     # Keep Approach
    "hall": (0.784, 0.846),     # Hall of Pillars (the sprint)
    "vents": (0.846, 0.905),    # Vent Road
    "gate-out": 0.905,          # Hell's gatehouse, the gate out
    "door-3": 0.909,            # into the Return Ramp
    "door-4": 0.965,            # out onto Reactor Row
}
# The Ashfall Ascent (version 4), in metres round its 17.4 km lap: out of the outpost's South Depot through a gate
# into Hell, across the Glass Flats, up Cinderhold's switchbacks (the KOM) and through its lava tube to the Caldera Rim,
# through the Caldera Gate into the Ashfall and down its long run to the Burning Shore (the sprint), and home through
# Hell's gatehouse along the Long Road Home.
ROUTE3 = {
    "points": [(1750, 1250), (1750, 1700), (1760, 2150), (1720, 2450), (1560, 2800), (1250, 3050), (850, 3250), (450, 3480),
               (1050, 3680), (200, 3870), (1050, 4070), (200, 4270), (1050, 4470), (200, 4670), (1050, 4870), (350, 5080),
               (0, 5300), (-400, 5420), (-800, 5350), (-1050, 5120),
               (-1350, 4650), (-1550, 4100), (-1500, 3500), (-1350, 2950),
               (-1200, 2400), (-950, 1950), (-450, 1720), (150, 1650), (800, 1570), (1300, 1430), (1600, 1320)],
    # (length, grade, name, kind): the climbs and descents balance (346.5 m each way).
    "legs": [(250, 0), (900, 0), (200, 0), (500, 2), (500, -2), (550, 0),
             (1000, 4, "Cinderhold"), (1500, 5), (1500, 5.5), (1500, 5), (1200, 4.5), (800, 2.5),
             (600, 0), (800, -8), (1000, -10), (800, -11), (600, -9), (500, -8.1),
             (100, 0), (400, 0, "Burning Shore", "sprint"), (600, 1), (600, -1), (1026, 0)],
}
PLAN3 = {  # metres
    "door-in": 250, "door-out": 1150, "gate-hell": 1300, "climb": (2900, 9600), "tube": (9600, 10400),
    "rim": (10400, 11000), "gate-ash": 10600, "ashfall": (11000, 14700), "gate-shore": 14700, "sprint": (14800, 15200),
    "gate-home": 15500,
}
CINDERHOLD = (-420, 4950)
BURNING_SEA = [(-1330, 2050), (-1180, 1830), (-1380, 1600), (-1800, 1500), (-2250, 1750), (-2400, 2300), (-2250, 2900),
               (-1850, 3250), (-1600, 3000), (-1480, 2550)]

INDOORS = [(PLAN["door-1"], PLAN["airlock"]), (PLAN["door-2"], PLAN["gate-in"]), (PLAN["door-3"], PLAN["door-4"])]
HELL = (PLAN["gate-in"], PLAN["gate-out"])

MATERIALS = {
    # The outpost: textured (the map's own pixel art: textures/).
    "plate": {"texture": "steel-plate.png"},
    "plate-dark": {"texture": "steel-plate.png", "color": "#8a8780"},
    "plate-roof": {"texture": "steel-plate.png", "color": "#a0988a"},
    "plate-slimed": {"texture": "steel-plate.png", "color": "#86a678"},
    "door-plate": {"texture": "steel-plate.png", "color": "#d0c098"},
    "hazard": {"texture": "hazard.png"},
    # The small ones share a texture each (an atlas: tools/textures.py), the models' faces moved onto their quarter
    # as they're written (ATLAS, below).
    "kit": {"texture": "kit.png"},
    "glows": {"texture": "glows.png", "glow": 1.8},
    "cutouts": {"texture": "cutouts.png", "doubleSided": True},
    "crag": {"texture": "crag-rock.png"},
    # Textured and glowing: the picture's dark parts stay dark, its bright parts shine.
    "drape-slime": {"texture": "slime.png", "glow": 1.3},
    # Hell.
    "brick": {"texture": "keep-brick.png"},
    "basalt": {"texture": "red-rock.png", "color": "#806a66"},
    "redrock": {"texture": "red-rock.png"},
    "cliff": {"texture": "hell-cliff.png"},
    "redrock-far": {"texture": "hell-cliff.png", "color": "#c8908a"},
    "bonestone": {"texture": "bone-stone.png"},
    "lava": {"texture": "lava.png", "glow": 1.7},
    "fire": {"texture": "fire.png", "glow": 1.8, "doubleSided": True},
    "iron": {"texture": "forged-iron.png", "roughness": 0.5},
    "rustpipe": {"texture": "rust-pipe.png", "roughness": 0.8},
    "bone": {"texture": "horn.png", "color": "#e0d2b2", "roughness": 0.85},
    "deadwood": {"texture": "dead-bark.png", "color": "#5a4640", "roughness": 0.95},
    "ashwood": {"texture": "dead-bark.png", "color": "#9c948a", "roughness": 0.95},
    "obsidian": {"texture": "obsidian.png", "roughness": 0.2},
    # Plain colours.
    "drape-lava": {"texture": "lava.png", "glow": 1.6},
    "drape-crust": {"texture": "red-rock.png", "color": "#5c4846"},
    "socket": {"color": "#120c0c"},
    "ember": {"color": "#ff5a16", "glow": 2.0},
    "conduit": {"color": "#ff7020", "glow": 2.2},
    "core": {"color": "#3cc4ff", "glow": 0.9},
    "lamp-red": {"color": "#ff2c1c", "glow": 2.6},
    "lamp-green": {"color": "#3dff7a", "glow": 2.4},
    "lamp-amber": {"color": "#ffb020", "glow": 2.4},
    # The Slime Hall's handrail runs the length of the hall: at a lamp's glow it's a thick bar of light across the view.
    "slime-hall/lamp-amber": {"color": "#c8861c", "glow": 0.5},
    "lamp-door": {"color": "#ff8a34", "glow": 1.3},
    # Drawn the game's own way (AGENTS.md): glows that face you, falling lava, where the lamps light the road from.
    "halo-fire": {"color": "#ff8a34", "glow": 1.6},
    "halo-blue": {"color": "#4cc8ff", "glow": 2.4},
    "halo-red": {"color": "#ff3a20", "glow": 1.5},
    "halo-green": {"color": "#40ff80", "glow": 1.2},
    "halo-amber": {"color": "#ffb030", "glow": 1.4},
    "halo-gate": {"color": "#ff6a20", "glow": 2.0},
}

SCENES = {
    # Hell's gatehouse, the gate out: two towers either side of the road, the lintel between them, banners and fires.
    "gatehouse": [
        {"model": "gate-tower", "at": [-11.6, 0]},
        {"model": "gate-tower", "at": [11.6, 0]},
        {"model": "gate-arch", "at": [0, 0], "flat": True},
        {"model": "wall-banner", "at": [-11.6, -3.62], "lift": 9.5},
        {"model": "wall-banner", "at": [11.6, -3.62], "lift": 9.5},
        {"model": "wall-banner", "at": [-11.6, 3.62], "lift": 9.5, "yaw": 180},
        {"model": "wall-banner", "at": [11.6, 3.62], "lift": 9.5, "yaw": 180},
        {"model": "brazier", "at": [-7.2, -7]},
        {"model": "brazier", "at": [7.2, -7]},
        {"model": "fire-cage", "at": [-17.5, -6]},
        {"model": "fire-cage", "at": [17.5, -6]},
        {"model": "rampart", "at": [-15.2, -6], "yaw": 90},
        {"model": "rampart", "at": [27.2, -6], "yaw": 90},
    ],
    # The outpost's reactor in its coolant pool: the core, four masts round it, pipes to it.
    "reactor": [
        {"model": "reactor-core", "at": [0, 0]},
        {"model": "pylon", "at": [-34, 0]},
        {"model": "pylon", "at": [34, 0]},
        {"model": "pylon", "at": [0, -34]},
        {"model": "pylon", "at": [0, 34]},
        {"model": "pipes", "at": [10, -1], "yaw": 90},
        {"model": "pipes", "at": [-20, 1], "yaw": 90},
        {"model": "pipes", "at": [-1, 10]},
        {"model": "pipes", "at": [1, -20]},
    ],
    # A corner of the yard: crates and drums, a radar mast, a console.
    "yard": [
        {"model": "cargo", "at": [0, 0]},
        {"model": "cargo", "at": [6.5, 1.5], "yaw": 80},
        {"model": "crate", "at": [-4, 3], "yaw": 20},
        {"model": "crate", "at": [-4, 3], "yaw": 35, "lift": 1.6, "flat": True},
        {"model": "radar-mast", "at": [3, 12]},
        {"model": "console", "at": [-7, -1], "yaw": 180},
    ],
}


# Materials drawn from a quarter of an atlas: (the atlas's material, the quarter's lower-left u and v).
ATLAS = {
    "computer": ("kit", 0.0, 0.5), "crate": ("kit", 0.5, 0.5), "drum": ("kit", 0.0, 0.0),
    "controls": ("kit", 0.5, 0.0), "grille": ("cutouts", 0.0, 0.0),
    "monitor": ("glows", 0.0, 0.5), "light-panel": ("glows", 0.5, 0.5), "runes": ("glows", 0.0, 0.0),
    "signs": ("glows", 0.5, 0.0), "bars": ("cutouts", 0.0, 0.5), "banner": ("cutouts", 0.5, 0.5),
    "brimstone": ("redrock", None, None), "floor": ("plate-dark", None, None), "grating": ("iron", None, None),
}


def onto_atlas(mesh):
    """Moves the faces of each material in ATLAS onto its quarter of the atlas: each face's texture coordinates
    brought into 0-1 (less whole copies; a face that spans more than one copy is squeezed into one) and scaled into
    the quarter, half a texel in from its edges."""
    for gi, (mat, faces) in enumerate(mesh.groups):
        if mat not in ATLAS:
            continue
        to, u0, v0 = ATLAS[mat]
        mesh.groups[gi] = (to, faces)
        if u0 is None:
            continue
        for f in faces:
            uv = [mesh.vt[t - 1] for _, t in f]
            lo_u, lo_v = math.floor(min(c[0] for c in uv) + 1e-6), math.floor(min(c[1] for c in uv) + 1e-6)
            span_u = max(max(c[0] for c in uv) - lo_u, 1.0)
            span_v = max(max(c[1] for c in uv) - lo_v, 1.0)
            for (_, t), c in zip(f, uv):
                u = (c[0] - lo_u) / span_u
                v = (c[1] - lo_v) / span_v
                rest = tuple(c[2:])
                mesh.vt[t - 1] = (round(u0 + 1 / 128 + u * (0.5 - 2 / 128), 4), round(v0 + 1 / 128 + v * (0.5 - 2 / 128), 4)) + rest
    # Groups now sharing a material stay separate groups: the file just says `usemtl` again.


def onto_atlas_file(path):
    """onto_atlas for a model file written elsewhere (tools/creatures.py): its faces in ATLAS's materials moved onto
    their quarter, their `usemtl` renamed. (Each face's texture coordinates are its own in those files.)"""
    lines = open(path).read().split("\n")
    vts = [i for i, l in enumerate(lines) if l.startswith("vt ")]
    cur, todo = None, {}
    for i, l in enumerate(lines):
        if l.startswith("usemtl "):
            cur = l.split()[1]
            if cur in ATLAS:
                lines[i] = "usemtl " + ATLAS[cur][0]
        elif l.startswith("f ") and cur in ATLAS and ATLAS[cur][1] is not None:
            todo.setdefault(cur, []).append([int(c.split("/")[1]) for c in l.split()[1:] if len(c.split("/")) > 1 and c.split("/")[1]])
    for mat, faces in todo.items():
        _, u0, v0 = ATLAS[mat]
        for f in faces:
            uv = [list(map(float, lines[vts[t - 1]].split()[1:])) for t in f]
            lo_u, lo_v = math.floor(min(c[0] for c in uv) + 1e-6), math.floor(min(c[1] for c in uv) + 1e-6)
            su, sv = max(max(c[0] for c in uv) - lo_u, 1.0), max(max(c[1] for c in uv) - lo_v, 1.0)
            for t, c in zip(f, uv):
                u, v = (c[0] - lo_u) / su, (c[1] - lo_v) / sv
                rest = " ".join("%g" % x for x in c[2:])
                lines[vts[t - 1]] = ("vt %g %g " % (round(u0 + 1 / 128 + u * (0.5 - 2 / 128), 4),
                                                   round(v0 + 1 / 128 + v * (0.5 - 2 / 128), 4)) + rest).strip()
    open(path, "w").write("\n".join(lines))


def update_map():
    """map.json (version 7): the world grown to hold the Ashfall Ascent (its box, regions, Cinderhold and its crater,
    the Burning Sea), the Reactor Ring's Coolant Ramp long enough to be a KOM, and the third route itself."""
    path = f"{MAP}/map.json"
    m = json.load(open(path))
    m["version"] = 7
    m["blurb"] = ("Three rides from an outpost on a grey waste into Hell. Inferno Run goes through the base and its gate, up "
                  "the Molten Stair and back through the keep; the Reactor Ring is a floodlit crit round the coolant pool; "
                  "the Ashfall Ascent climbs Cinderhold's switchbacks and its lava tube to the crater's rim and runs down "
                  "through the ash to the Burning Shore. Creatures cheer; its own riders race you. Pixel art drawn for "
                  "Bikar in the spirit of 90s shooters: copy it, change it, make your own.")
    w = m["world"]
    w["box"] = {"origin": [-2700, -1400], "size": 7400}
    w["regions"] = [
        {"biome": "mars", "centre": [200, 400], "name": "The Waste", "radius": 3000},
        {"biome": "mars", "centre": [900, 2900], "name": "The Glass Flats", "radius": 1300},
        {"biome": "mars", "centre": list(CINDERHOLD), "name": "Cinderhold", "radius": 1400},
        {"biome": "mars", "centre": [-1300, 3600], "name": "The Ashfall", "radius": 1200},
        {"biome": "mars", "centre": [-1850, 2350], "name": "The Burning Sea", "radius": 900},
    ]
    t = w["terrain"]
    # Cinderhold: a cone inside the Ashfall Ascent's loop, a crater in its top.
    t["hills"] = [{"centre": list(CINDERHOLD), "sigma": [380, 380], "height": 260},
                  {"centre": list(CINDERHOLD), "sigma": [120, 120], "height": -110}]
    t["lakes"] = [l for l in t["lakes"] if l["name"] != "The Burning Sea"] + [
        {"level": -2, "name": "The Burning Sea", "points": [list(p) for p in BURNING_SEA]}]
    crit = next(r for r in m["routes"] if r["id"] == C)
    crit["blurb"] = ("A 2.1 km crit under the floodlights round the outpost's coolant pool: the Coolant Ramp's KOM each lap, "
                     "through the Turbine Hall, and a sprint for the line in front of the crew.")
    crit["legs"] = [{"grade": 0, "length": 400}, {"grade": 4, "length": 500, "name": "Coolant Ramp"},
                    {"grade": -4, "length": 500}, {"grade": 0, "length": 300},
                    {"grade": 0, "kind": "sprint", "length": 200, "name": "Reactor Sprint"}, {"grade": 0, "length": 200}]
    crit["streets"] = [{"name": "Reactor Row", "start": 0}, {"name": "Coolant Ramp", "start": 0.19},
                       {"name": "Turbine Lane", "start": 0.43}, {"name": "Turbine Hall", "start": 0.672},
                       {"name": "Reactor Row", "start": 0.81}]
    L3 = sum(l[0] for l in ROUTE3["legs"])
    legs = []
    for l in ROUTE3["legs"]:
        leg = {"grade": l[1], "length": l[0]}
        if len(l) > 2:
            leg["name"] = l[2]
        if len(l) > 3:
            leg["kind"] = l[3]
        legs.append(leg)
    streets = [("South Gate", 0), ("South Depot", 250), ("Glass Flats", 1350), ("Cinderhold", 2900), ("The Lava Tube", 9600),
               ("Caldera Rim", 10400), ("Ashfall Run", 11000), ("Burning Shore", 14700), ("Long Road Home", 15500)]
    third = {"id": A, "name": "Ashfall Ascent",
             "blurb": ("17.4 km: out through the South Depot and the gate, Cinderhold's switchbacks and its lava tube (7.5 km "
                       "at 4 to 5.5%) to the Caldera Rim, down the Ashfall at up to 11%, the Burning Shore sprint and the long "
                       "road home."),
             "points": [list(p) for p in ROUTE3["points"]], "legs": legs,
             "streets": [{"name": n, "start": round(m_ / L3, 4)} for n, m_ in streets],
             "wind": [{"start": round(14700 / L3, 4), "end": round(15500 / L3, 4), "from": 240, "speed": 6}]}
    m["routes"] = [r for r in m["routes"] if r["id"] != A] + [third]
    with open(path, "w") as f:
        json.dump(m, f, indent=2, ensure_ascii=False)
        f.write("\n")


def write_json(path, value, compact=False):
    with open(path, "w") as f:
        json.dump(value, f, indent=None if compact else 2, ensure_ascii=False)
        f.write("\n")


def along(model, route, frm, to, side, offset, every=None, bend=False, yaw=0, lift=0, vary=None, clear=None, scale=None):
    p = {"model": model, "along": {"route": route, "from": round(frm, 4), "to": round(to, 4), "side": side, "offset": offset}}
    if every is not None:
        p["along"]["every"] = every
    if bend:
        p["along"]["bend"] = True
    for k, v in (("yaw", yaw), ("lift", lift)):
        if v:
            p[k] = v
    if vary:
        p["vary"] = vary
    if clear:
        p["clear"] = clear
    if scale and abs(scale - 1) > 1e-4:
        p["scale"] = round(scale, 4)
    return p


def run(route, model, length, frm, to, clear=None):
    """A run of a hall's bent segments filling the road from `frm` to `to` exactly: each `length` m long, all
    stretched a little (scale) so a whole number of them fit, centred on the road."""
    L = route.length
    s0, s1 = frm * L, to * L
    if s1 <= s0:
        s1 += L
    n = max(1, round((s1 - s0) / length))
    scale = (s1 - s0) / (n * length)
    step = length * scale
    end = ((s0 + (n - 0.5) * step) / L) % 1.0
    rid = next(k for k, v in ROUTES.items() if v is route)
    return along(model, rid, frm, end, "right", 0, bend=True, clear=clear, scale=scale)


def spot(route, f, model=None, scene=None, facing="riders", offset=0.0, clear=None, extra=None):
    """One copy at a fraction of the lap, across the road (`offset` m to the right), its front facing the riders
    coming (`riders`) or the way they go (`ahead`)."""
    (x, y), d = route.at(f)
    rx, ry = -d[1], d[0]
    yaw = heading(d) + (180 if facing == "riders" else 0)
    p = {"model": model} if model else {"scene": scene}
    p["at"] = [round(x + rx * offset, 2), round(y + ry * offset, 2)]
    p["yaw"] = round(yaw % 360, 1)
    if clear:
        p["clear"] = clear
    if extra:
        p.update(extra)
    return p


def slime_segment(route):
    """Where the Slime Hall's girders are: each segment's last metre (its z from 1 to 0), the first and last as
    fractions of the lap (a hair in from the girder's edge that faces the riders coming), and the step between them."""
    L = route.length
    s0, s1 = PLAN["slime"][0] * L, PLAN["slime"][1] * L
    n = max(1, round((s1 - s0) / 12))
    scale = (s1 - s0) / (n * 12)
    step = 12 * scale
    first = s0 + (12 - 1 + 0.05) * scale
    return {"first": round(first / L, 5), "last": round((first + step * (n - 1) + 0.5) / L, 5), "step": step, "scale": scale}


def life():
    """life.json: gloamjellies drifting and bobbing over Hell's lava, skrawks wheeling over the Molten Stair and Cinder
    Crest."""
    movers = []
    for i, (c, n) in enumerate((((-1310, 540), 3), ((-860, 140), 1), ((410, -250), 2))):
        for k in range(n):
            movers.append({"name": f"gloamjelly-{i + 1}-{k + 1}", "model": "gloamjelly", "scale": round(0.8 + 0.2 * ((i + k) % 3), 2),
                           "height": {"surface": 2 + 2 * k},
                           "drift": {"centre": [c[0] + 18 * k, c[1] - 30 * k], "reach": [30, 24 + 20 * (n > 2)], "rise": 1,
                                     "periods": [97 + 11 * k, 13 + k, 131 - 9 * k], "phases": [0.3 * k, 0.1 * i, 0.2 * k]},
                           "bob": {"height": 0.5, "period": 6.5 + 0.7 * k}})
    for (name, c, radii, period, phase, cw) in (("skrawks-stair", (-850, 520), (220, 160), 95, 0.0, True),
                                                ("skrawks-crest", (-940, 90), (170, 130), 80, 0.4, False),
                                                ("skrawks-keep", (-200, -260), (260, 150), 120, 0.7, True)):
        movers.append({"name": name, "model": "skrawk-flock", "height": {"clear": 55, "least": 60},
                       "circuit": {"centre": list(c), "radii": list(radii), "period": period, "phase": phase, "clockwise": cw},
                       "bob": {"height": 2, "period": 9}, "lean": {"angle": 14 if cw else -14, "sway": 0.2}})
    # Version 4: gloamjellies over the Burning Sea, skrawks wheeling over Cinderhold and the Glass Flats.
    for k in range(4):
        movers.append({"name": f"gloamjelly-sea-{k + 1}", "model": "gloamjelly", "scale": round(0.9 + 0.15 * (k % 3), 2),
                       "height": {"surface": 2 + 1.5 * k},
                       "drift": {"centre": [-1700 + 90 * k, 2150 + 160 * k], "reach": [60, 50], "rise": 1.5,
                                 "periods": [113 + 9 * k, 14 + k, 149 - 7 * k], "phases": [0.2 * k, 0.15 * k, 0.3]},
                       "bob": {"height": 0.6, "period": 6.8 + 0.5 * k}})
    for (name, c, radii, period, phase, cw) in (("skrawks-cinderhold", CINDERHOLD, (420, 340), 140, 0.2, True),
                                                ("skrawks-flats", (900, 3000), (300, 220), 110, 0.6, False)):
        movers.append({"name": name, "model": "skrawk-flock", "height": {"clear": 60, "least": 70},
                       "circuit": {"centre": list(c), "radii": list(radii), "period": period, "phase": phase, "clockwise": cw},
                       "bob": {"height": 2, "period": 9}, "lean": {"angle": 14 if cw else -14, "sway": 0.2}})
    # (The clatterlings stand still: making every placed copy pop up out of the cinders cost a phone 10 fps.)
    return {"movers": movers}


def in_hell(f):
    return HELL[0] <= f < HELL[1]


def country(rid, f):
    """The country a route runs through at a fraction of its lap: outpost, hell or (the Ashfall Ascent's) ashfall."""
    if rid == M:
        return "hell" if in_hell(f) else "outpost"
    if rid == A:
        m_ = f * ROUTES[A].length
        if m_ < PLAN3["gate-hell"] or m_ >= PLAN3["gate-home"]:
            return "outpost"
        if PLAN3["gate-ash"] <= m_ < PLAN3["gate-shore"]:
            return "ashfall"
        return "hell"
    return "outpost"


def zone_at(q):
    """Which country a point is in: that of the nearest road, and how far that road is."""
    best = (1e18, "outpost")
    for rid, route in ROUTES.items():
        f, dist = route.nearest(q)
        if dist < best[0]:
            best = (dist, country(rid, f))
    return best[1], best[0]


def strewn(seed, count, box, zone, least, most=1e9, tries=40):
    """Points strewn over `box` (x0, y0, x1, y1) in `zone`, at least `least` m from every road (and at most `most`)."""
    r = rng(seed)
    out = []
    for _ in range(count * tries):
        if len(out) >= count:
            break
        q = (r.uniform(box[0], box[2]), r.uniform(box[1], box[3]))
        z, d = zone_at(q)
        if z == zone and least <= d <= most:
            out.append((q, r))
    return out


def placements():
    main, crit = ROUTES[M], ROUTES[C]
    out = []
    P = PLAN

    # MARK: The outpost, outside: Reactor Row and the start (0.965 round to 0.036). Hazard barriers both sides; on
    # the right, plated blocks with sliding doors, consoles and switches; on the left, masts, and beyond them the
    # reactor in its coolant pool; the yard's cargo.
    out.append(along("barrier", M, 0.968, 0.034, "both", 5.6, bend=True))
    out.append(along("bulkhead", M, 0.972, 0.026, "right", 19, every=48, clear=24))
    out.append(along("console", M, 0.974, 0.027, "right", 9.5, every=48))
    out.append(along("switch", M, 0.976, 0.028, "right", 7.4, every=24))
    out.append(along("pylon", M, 0.968, 0.03, "left", 15, every=90))
    out.append({"scene": "reactor", "at": [1725, 640], "scale": 1.8, "clear": 120})
    out.append(spot(main, 0.985, scene="yard", offset=-26, facing="ahead", clear=18))
    out.append(spot(main, 0.012, scene="yard", offset=30, facing="riders", clear=18))

    # MARK: The base. Its first wing (A): the blast door, a corridor round the corner, the Control Deck, a corridor
    # and the airlock out to the Crag Yard.
    out.append(spot(main, P["door-1"], model="blast-door", clear=30))
    out.append(spot(main, P["door-1"], model="sign-outpost"))
    out.append(run(main, "corridor", 12, P["door-1"], P["deck"][0], clear=12))
    out.append(spot(main, P["deck"][0], model="deck-end", facing="ahead"))
    out.append(run(main, "control-deck", 12, P["deck"][0], P["deck"][1], clear=14))
    out.append(spot(main, P["deck"][1], model="deck-end", facing="ahead"))
    out.append(run(main, "corridor", 12, P["deck"][1], P["airlock"], clear=12))
    out.append(spot(main, P["airlock"], model="blast-door", facing="ahead", clear=30))
    out.append(spot(main, P["airlock"], model="sign-crag", facing="ahead"))
    # The Control Deck's consoles, both sides, facing the road; crates, drums and switches along the corridors.
    out.append(along("console", M, P["deck"][0] + 0.002, P["deck"][1] - 0.001, "both", 7.6, every=12))
    for (a, b) in ((P["door-1"] + 0.004, P["deck"][0] - 0.002), (P["deck"][1] + 0.002, P["airlock"] - 0.003)):
        out.append(along("crate", M, a, b, "left", 6.1, every=29, vary={"scale": [0.8, 1.0]}))
        out.append(along("drum", M, a + 0.001, b, "right", 6.2, every=37, vary={"scale": [0.9, 1.05]}))
        out.append(along("switch", M, a + 0.002, b, "right", 6.4, every=36))
        out.append(along("wall-terminal", M, a + 0.003, b, "left", 6.98, every=44))

    # The Crag Yard: out under the dusk between the wings, over the ridge: barriers, cargo, masts.
    a, b = P["airlock"] + 0.003, P["door-2"] - 0.003
    out.append(along("barrier", M, a, b, "both", 5.6, bend=True))
    out.append(along("pylon", M, a, b, "left", 15, every=110))
    out.append(along("cargo", M, a + 0.01, b, "right", 13, every=95, vary={"scale": [0.8, 1.1]}))
    out.append(spot(main, (a + b) / 2, scene="yard", offset=-34, facing="ahead", clear=18))

    # The second wing (B): a blast door, the Slime Hall (a walkway over slime), a corridor, the Gate Room, the gate.
    out.append(spot(main, P["door-2"], model="blast-door", clear=30))
    out.append(spot(main, P["door-2"], model="sign-deep"))
    out.append(run(main, "corridor", 12, P["door-2"], P["slime"][0], clear=12))
    out.append(spot(main, P["slime"][0], model="hall-end", facing="ahead"))
    out.append(run(main, "slime-hall", 12, P["slime"][0], P["slime"][1], clear=20))
    out.append(spot(main, P["slime"][1], model="hall-end", facing="ahead"))
    out.append(run(main, "corridor", 12, P["slime"][1], P["gate-room"][0], clear=12))
    out.append(along("wall-crack", M, P["slime"][1] + 0.004, P["gate-room"][0] - 0.002, "both", 6.95, every=23))
    out.append(along("switch", M, P["slime"][1] + 0.003, P["gate-room"][0] - 0.002, "left", 6.4, every=40))
    out.append(spot(main, P["gate-room"][0], model="hall-end", facing="ahead"))
    out.append(run(main, "gate-hall", 12, P["gate-room"][0], P["gate-room"][1], clear=20))
    out.append(spot(main, P["gate-in"], model="gate-frame", clear=25))
    # Hell's rock heaped round the gate's far side, so the base behind it reads as a cliff from Hell.
    for (df, off, sc) in ((0.0012, -17, 6.5), (0.0012, 17, 6.0), (0.0005, -24, 7.5), (0.0005, 25, 7.0), (0.0025, -14, 4.0), (0.0025, 15, 4.5)):
        out.append(spot(main, P["gate-in"] + df, model="lava-boulder", offset=off, extra={"scale": sc, "yaw": round(off * 7 % 360)}))

    # MARK: Hell. The Molten Stair: switchbacks over the magma, lava falls on the outside of each hairpin, fires
    # up both sides, iron stakes, dead trees and fire cages.
    for f in (0.365, 0.432, 0.497, 0.566):
        (px, py), d = main.at(f)
        (qx, qy), _ = main.at(f - 0.01)
        (rx, ry), _ = main.at(f + 0.01)
        mx, my = (qx + rx) / 2, (qy + ry) / 2
        ox, oy = px - mx, py - my
        n = math.hypot(ox, oy) or 1
        ox, oy = ox / n, oy / n
        cx, cy = px + ox * 42, py + oy * 42
        out.append({"model": "lava-fall", "at": [round(cx, 1), round(cy, 1)], "yaw": round(heading((-ox, -oy)), 1), "clear": 30})
        # A fire cage at the inside of each hairpin.
        out.append({"model": "fire-cage", "at": [round(px - ox * 12, 1), round(py - oy * 12, 1)], "yaw": 0})
    s0, s1 = P["stair"]
    out.append(along("brazier", M, s0 + 0.003, s1, "both", 7.6, every=70))
    out.append(along("stake", M, s0 + 0.02, s1, "left", 8.5, every=26, vary={"scale": [0.85, 1.25]}))
    out.append(along("dead-tree", M, s0 + 0.008, s1, "right", 13, every=61, vary={"scale": [0.8, 1.3]}))
    out.append(along("dead-tree", M, s0 + 0.03, s1, "left", 17, every=83, vary={"scale": [0.8, 1.2]}))

    # Cinder Crest: the summit under three bone-white arches, between rune obelisks and stakes.
    c0, c1 = P["crest"]
    for f in (c0 + 0.004, (c0 + c1) / 2, c1 - 0.006):
        out.append(spot(main, f, model="bone-arch", facing="ahead", clear=14))
    out.append(along("obelisk", M, c0 + 0.003, c1, "both", 12.5, every=55, clear=15))
    out.append(along("stake", M, c0 + 0.001, c1, "both", 8.2, every=11, vary={"scale": [0.9, 1.2]}))

    # The Keep Approach: past ruined huts and cages, then between the keep's walls and towers, fires at their feet.
    k0, k1 = P["keep"]
    out.append(along("brick-hut", M, k0 + 0.006, 0.70, "right", 18, every=110, vary={"scale": [0.9, 1.15]}, clear=10))
    out.append(along("brick-hut", M, k0 + 0.012, 0.70, "left", 22, every=140, vary={"scale": [0.85, 1.1]}, clear=10))
    out.append(along("fire-cage", M, k0 + 0.004, 0.70, "left", 8.6, every=90))
    out.append(along("dead-tree", M, k0 + 0.002, 0.70, "both", 15, every=70, vary={"scale": [0.8, 1.2]}))
    out.append(along("rampart", M, 0.70, k1 - 0.002, "both", 9.4, bend=True, clear=12))
    out.append(along("tower", M, 0.71, k1 - 0.004, "both", 17, every=190, clear=20))
    out.append(along("brazier", M, 0.70, k1 - 0.004, "both", 7.6, every=60))

    # The Hall of Pillars (the sprint): a double row of pillars under a roof, fires between them, banners on the
    # walls behind.
    h0, h1 = P["hall"]
    out.append(along("pillar", M, h0 + 0.002, h1 - 0.001, "both", 8.2, every=14))
    out.append(along("hall-roof", M, h0 + 0.002, h1 - 0.001, "right", 0, bend=True, clear=14))
    out.append(along("rampart", M, h0, h1, "both", 14, bend=True))
    out.append(along("brazier", M, h0 + 0.0028, h1 - 0.001, "both", 6.6, every=28))
    out.append(along("wall-banner", M, h0 + 0.005, h1 - 0.001, "both", 13.6, every=28, yaw=90))

    # Vent Road: down out of the keep past the stacks and the vents, cages and dead trees.
    v0, v1 = P["vents"]
    out.append(along("vent", M, v0 + 0.004, v1 - 0.01, "left", 8.4, every=60))
    out.append(along("chimney", M, v0 + 0.004, v1 - 0.01, "both", 34, every=170, clear=10))
    out.append(along("fire-cage", M, v0 + 0.01, v1 - 0.01, "right", 9, every=95))
    out.append(along("dead-tree", M, v0 + 0.006, v1 - 0.012, "right", 16, every=75, vary={"scale": [0.8, 1.2]}))

    # Hell's gatehouse: the gate out.
    out.append(spot(main, P["gate-out"], scene="gatehouse", facing="ahead", clear=40))

    # MARK: The Return Ramp (C): a blast door, a tunnel down into the outpost, a blast door out onto Reactor Row.
    out.append(spot(main, P["door-3"], model="blast-door", clear=30))
    out.append(spot(main, P["door-3"], model="sign-return"))
    for side in (-1, 1):
        out.append(spot(main, P["door-3"] - 0.0015, model="lava-boulder", offset=side * 24, extra={"scale": 5.5}))
    out.append(run(main, "corridor", 12, P["door-3"], P["door-4"], clear=12))
    out.append(along("crate", M, P["door-3"] + 0.004, P["door-4"] - 0.004, "right", 6.1, every=41, vary={"scale": [0.8, 1.0]}))
    out.append(along("wall-terminal", M, P["door-3"] + 0.006, P["door-4"] - 0.004, "left", 6.98, every=52))
    out.append(along("wall-crack", M, P["door-3"] + 0.003, P["door-3"] + 0.02, "both", 6.95, every=31))
    out.append(spot(main, P["door-4"], model="blast-door", facing="ahead", clear=30))
    out.append(spot(main, P["door-4"], model="sign-outpost", facing="ahead"))

    # MARK: The Reactor Ring (the crit): round the coolant pool between hazard barriers, plated blocks and consoles
    # on the outside, masts on the inside.
    out.append(along("barrier", C, 0, 1, "both", 5.6, bend=True))
    out.append(along("bulkhead", C, 0.02, 0.98, "right", 19, every=110, clear=24))
    out.append(along("console", C, 0.04, 0.98, "right", 9.5, every=110))
    out.append(along("switch", C, 0, 1, "right", 7.4, every=55))
    out.append(along("pylon", C, 0, 1, "left", 15, every=140))
    out.append(along("cargo", C, 0.1, 0.9, "right", 12.5, every=160, vary={"scale": [0.85, 1.1]}))

    # MARK: The creatures (tools/creatures.py). Crowds of cinderhulks and sootlings cheering on the Molten Stair's top
    # bends, packed along Cinder Crest and at the sprint's line, facing the road; stone wardens either side of both
    # gates; sootlings perched on the Slime Hall's girders; clatterlings at the road's edge; the ashgaunt wading in the
    # lava beyond the Molten Stair.
    # Mid-tone hides (rust, ochre, bronze, ash-grey, deep red), so the glowing cracks and eyes show on a body that
    # reads against both the tan earth and the red sky.
    hulks = {"skin": ["#9a4a2a", "#a87a3a", "#8a6a3a", "#7a7470", "#8a2a20", "#946048"]}
    imps = {"skin": ["#b05a2a", "#9a8058", "#a04030", "#787480", "#a8803e"]}
    out.append(along("cinderhulk", M, 0.535, s1 - 0.004, "left", 7.4, every=32, yaw=270, vary={"scale": [0.92, 1.08], "tint": hulks}))
    out.append(along("sootling", M, 0.541, s1 - 0.004, "right", 6.8, every=26, yaw=270, vary={"scale": [0.9, 1.1], "tint": imps}))
    out.append(along("cinderhulk", M, c0 + 0.001, c1 - 0.002, "both", 7.6, every=12, yaw=270, vary={"scale": [0.92, 1.08], "tint": hulks}))
    out.append(along("sootling", M, c0 + 0.0016, c1 - 0.002, "both", 6.6, every=12, yaw=270, vary={"scale": [0.9, 1.1], "tint": imps}))
    out.append(along("sootling", M, 0.832, h1 - 0.0005, "both", 6.2, every=7, yaw=270, vary={"scale": [0.9, 1.1], "tint": imps}))
    out.append(along("cinderhulk", M, 0.8325, h1 - 0.0005, "both", 10.6, every=9, yaw=270, vary={"scale": [0.92, 1.08], "tint": hulks}))
    out.append(along("clatterling", M, k0 + 0.004, 0.70, "both", 7.5, every=71, yaw=270))
    out.append(along("clatterling", M, v0 + 0.006, v1 - 0.006, "both", 7.5, every=83, yaw=270))
    for (f, off) in ((P["gate-in"] + 0.0053, 8.5), (P["gate-out"] - 0.0035, 10.5)):
        for side in (-1, 1):
            out.append(spot(main, f, model="vigilith", facing="riders" if f < 0.5 else "ahead", offset=side * off, clear=6))
    # The ashgaunt wades in the lava beyond the Magma Basin, facing the Molten Stair's west hairpins (330 m off), seen
    # ahead on every leg that climbs west.
    out.append({"model": "ashgaunt", "at": [-1440, 470], "yaw": 90, "scale": 2.0})
    # Sootlings on every other girder of the Slime Hall (each girder is the last metre of its segment), over the
    # walkway and the slime, facing the riders coming.
    seg = slime_segment(main)
    for (off, side) in ((2.6, "right"), (8.4, "right"), (5.8, "left")):
        out.append(along("sootling-perch", M, seg["first"], seg["last"], side, off, every=round(seg["step"] * 2, 3),
                         yaw=180 if side == "right" else 0, lift=round(10.1 * seg["scale"], 2),
                         vary={"tint": imps}))

    # MARK: The outpost's crew (Bikar's own people in hi-vis), at the lines.
    crew = {"clothes": ["#ff7a10", "#f0d020", "#ff5020", "#e8e8e0", "#ffa020"], "clothes-legs": ["#2a2e38", "#3a3a3a", "#1e2430", "#4a4438"],
            "skin": ["#f0c8a8", "#d8a07a", "#a8704a", "#6a4430", "#c88a60"], "hair": ["#2a1a10", "#5a3a20", "#c8a060", "#1a1a1a", "#8a8a8a"]}
    for model, off in (("base:man", 7.6), ("base:woman", 8.4)):
        out.append(along(model, M, 0.986, 0.004, "both", off, every=14, yaw=270, vary={"scale": [0.95, 1.05], "tint": crew}))
        out.append(along(model, C, 0.86, 0.995, "both", off, every=12, yaw=270, vary={"scale": [0.95, 1.05], "tint": crew}))
        out.append(along(model, A, 0.988, 0.004, "both", off, every=14, yaw=270, vary={"scale": [0.95, 1.05], "tint": crew}))

    # MARK: The Reactor Ring (version 4): floodlights round it, and the Turbine Hall over Turbine Lane's end.
    out.append(along("floodlight", C, 0.03, 0.97, "right", 11.5, every=150))
    out.append(spot(crit, 0.672, model="blast-door", clear=20))
    out.append(run(crit, "depot-hall", 12, 0.672, 0.805, clear=16))
    out.append(along("console", C, 0.676, 0.80, "both", 9.5, every=24))
    out.append(along("pipes", C, 0.676, 0.80, "left", 10.5, bend=True))
    out.append(spot(crit, 0.805, model="blast-door", facing="ahead", clear=20))

    # MARK: The Ashfall Ascent (version 4).
    third = ROUTES[A]
    L3 = third.length
    F = lambda m_: m_ / L3  # noqa: E731
    P3 = PLAN3
    # The South Gate: the start in the outpost's south yard, barriers, masts, floodlights; the South Depot's shed.
    out.append(along("barrier", A, 0.975, F(P3["door-in"]) - 0.002, "both", 5.6, bend=True))
    out.append(along("floodlight", A, 0.96, F(P3["door-in"]) - 0.003, "right", 11.5, every=110))
    out.append(along("pylon", A, 0.9, 0.99, "left", 15, every=150))
    out.append(spot(third, F(P3["door-in"]), model="blast-door", clear=30))
    out.append(spot(third, F(P3["door-in"]), model="sign-outpost"))
    out.append(run(third, "depot-hall", 12, F(P3["door-in"]), F(P3["door-out"]), clear=16))
    out.append(along("cargo", A, F(P3["door-in"]) + 0.002, F(P3["door-out"]) - 0.002, "both", 9.8, every=42, vary={"scale": [0.85, 1.1]}))
    out.append(along("console", A, F(P3["door-in"]) + 0.004, F(P3["door-out"]) - 0.002, "left", 7.6, every=60))
    out.append(spot(third, F(P3["door-out"]), model="blast-door", facing="ahead", clear=30))
    out.append(spot(third, F(P3["gate-hell"]), model="gate-frame", clear=25))
    # The Glass Flats: obsidian shards standing in Hell's red earth.
    out.append(along("obsidian-spire", A, F(1400), F(2850), "both", 22, every=95, vary={"scale": [0.5, 1.2]}))
    out.append(along("dead-tree", A, F(1450), F(2850), "right", 14, every=120, vary={"scale": [0.8, 1.2]}))
    # Cinderhold's switchbacks (the KOM): fires up both sides, lava falls off the outside of the east hairpins, fire
    # cages inside them, ember vents, the outpost's magma drill on the flank, sootlings at the hairpins.
    c0, c1 = P3["climb"]
    out.append(along("brazier", A, F(c0 + 60), F(c1 - 40), "both", 7.6, every=90))
    out.append(along("ember-vent", A, F(c0 + 200), F(c1 - 100), "left", 24, every=170))
    out.append(along("dead-tree", A, F(c0 + 100), F(c1), "right", 15, every=110, vary={"scale": [0.8, 1.3]}))
    for (k, pt) in enumerate(ROUTE3["points"][8:15]):
        f, _ = third.nearest(pt)
        (px, py), d = third.at(f)
        (qx, qy), _ = third.at(f - 0.004)
        (rx, ry), _ = third.at(f + 0.004)
        mx, my = (qx + rx) / 2, (qy + ry) / 2
        ox, oy = px - mx, py - my
        n = math.hypot(ox, oy) or 1
        ox, oy = ox / n, oy / n
        if pt[0] > 600:
            out.append({"model": "lava-fall", "at": [round(px + ox * 44, 1), round(py + oy * 44, 1)],
                        "yaw": round(heading((-ox, -oy)), 1), "clear": 30})
        out.append({"model": "fire-cage", "at": [round(px - ox * 13, 1), round(py - oy * 13, 1)], "yaw": 0})
        if k in (2, 4, 6):
            out.append(along("sootling", A, f - 0.003, f + 0.003, "both", 7.2, every=8, yaw=270,
                             vary={"scale": [0.9, 1.1], "tint": imps}))
    (dx, dy), dd = third.at(F(6600))
    out.append({"model": "drill-rig", "at": [round(dx - dd[1] * 70, 1), round(dy + dd[0] * 70, 1)], "yaw": 30, "clear": 30})
    # The lava tube through Cinderhold's flank.
    t0, t1 = P3["tube"]
    out.append(spot(third, F(t0), model="tube-mouth", clear=40))
    out.append(run(third, "lava-tube", 12, F(t0), F(t1), clear=24))
    out.append(spot(third, F(t1), model="tube-mouth", facing="ahead", clear=40))
    # The Caldera Rim (the KOM's top): the crowd, rune obelisks, the Caldera Gate (a bone arch round the gate into
    # the Ashfall), the lava in the crater beside the road.
    r0, r1 = P3["rim"]
    out.append(along("cinderhulk", A, F(r0 + 20), F(r1 - 20), "both", 7.6, every=11, yaw=270, vary={"scale": [0.92, 1.08], "tint": hulks}))
    out.append(along("sootling", A, F(r0 + 25), F(r1 - 20), "both", 6.6, every=11, yaw=270, vary={"scale": [0.9, 1.1], "tint": imps}))
    out.append(along("obelisk", A, F(r0 + 10), F(r1), "both", 12.5, every=70, clear=15))
    out.append(spot(third, F(P3["gate-ash"]), model="bone-arch", facing="ahead", clear=14, extra={"scale": 1.2}))
    for side in (-1, 1):
        out.append(spot(third, F(P3["gate-ash"]) - 0.0008, model="vigilith", offset=side * 9.5, clear=6))
    out.append({"model": "crater-lava", "at": list(CINDERHOLD), "yaw": 0, "clear": 150})
    # The Ashfall: petrified trees, obsidian shards and ember vents in the grey ash.
    a0, a1 = P3["ashfall"]
    out.append(along("ash-tree", A, F(a0), F(a1), "both", 16, every=75, vary={"scale": [0.8, 1.3]}))
    out.append(along("obsidian-spire", A, F(a0 + 50), F(a1), "left", 26, every=130, vary={"scale": [0.6, 1.3]}))
    out.append(along("ember-vent", A, F(a0 + 80), F(a1), "right", 22, every=190))
    # The Burning Shore (the sprint): out of the Ashfall between wardens, along the lava sea, the crowd at its end.
    for side in (-1, 1):
        out.append(spot(third, F(P3["gate-shore"]), model="obelisk", offset=side * 11, clear=10))
        out.append(spot(third, F(P3["gate-shore"]) + 0.0006, model="vigilith", facing="ahead", offset=side * 9.5, clear=6))
    s0_, s1_ = P3["sprint"]
    out.append(along("brazier", A, F(P3["gate-shore"] + 30), F(P3["gate-home"] - 40), "both", 7.4, every=45))
    out.append(along("sootling", A, F(s1_ - 200), F(s1_ + 20), "both", 6.4, every=8, yaw=270, vary={"scale": [0.9, 1.1], "tint": imps}))
    out.append(along("cinderhulk", A, F(s1_ - 200), F(s1_ + 20), "both", 10.4, every=10, yaw=270, vary={"scale": [0.92, 1.08], "tint": hulks}))
    out.append({"model": "ashgaunt", "at": [-1650, 2380], "yaw": 70, "scale": 2.4})
    # Home: through Hell's gatehouse onto the Long Road Home, the outpost's masts and barriers to the line.
    out.append(spot(third, F(P3["gate-home"]), scene="gatehouse", facing="ahead", clear=40))
    out.append(along("pylon", A, F(P3["gate-home"] + 200), 0.97, "left", 15, every=200))
    out.append(along("barrier", A, F(16800), 0.999, "both", 5.6, bend=True))

    # MARK: The countries. Rocks standing off the road every 600 m keep the base scenery of the regions (Mars's
    # habitats, rovers and marker lights, its rocks and its crowd) away for 480 m round: red boulders in Hell, black
    # shards in the Ashfall, grey crags in the outpost.
    for rid in (M, C, A):
        route = ROUTES[rid]
        n = max(4, round(route.length / 600))
        for k in range(n):
            f = (k + 0.5) / n
            (px, py), d = route.at(f)
            side = 1 if k % 2 else -1
            nx, ny = -d[1] * side, d[0] * side
            q = [round(px + nx * 40, 1), round(py + ny * 40, 1)]
            land = country(rid, f)
            if land == "hell":
                out.append({"model": "lava-boulder", "at": q, "yaw": (k * 47) % 360, "scale": 2.2, "clear": 480})
            elif land == "ashfall":
                out.append({"model": "obsidian-spire", "at": q, "yaw": (k * 47) % 360, "scale": 0.5, "clear": 480})
            else:
                out.append({"model": "crag", "at": q, "yaw": (k * 47) % 360, "scale": 0.3, "clear": 480})

    box = (-2690, -1390, 4690, 5990)
    # Hell's ground: boulders, stakes, dead trees and brimstone vents strewn over it; mesas and red peaks off the road.
    for (q, r) in strewn(3, 240, box, "hell", 14, 900):
        out.append({"model": "boulder", "at": [round(q[0], 1), round(q[1], 1)], "yaw": round(r.uniform(0, 360)), "scale": round(r.uniform(0.7, 2.6), 2)})
    for (q, r) in strewn(5, 50, box, "hell", 12, 600):
        out.append({"model": "stake", "at": [round(q[0], 1), round(q[1], 1)], "yaw": round(r.uniform(0, 360)), "scale": round(r.uniform(0.85, 1.3), 2)})
    for (q, r) in strewn(9, 100, box, "hell", 18, 600):
        out.append({"model": "dead-tree", "at": [round(q[0], 1), round(q[1], 1)], "yaw": round(r.uniform(0, 360)), "scale": round(r.uniform(0.8, 1.5), 2)})
    for (q, r) in strewn(11, 18, box, "hell", 30, 400):
        out.append({"model": "brick-hut", "at": [round(q[0], 1), round(q[1], 1)], "yaw": round(r.uniform(0, 360)), "scale": round(r.uniform(0.9, 1.2), 2)})
    for (q, r) in strewn(13, 18, box, "hell", 150, 450):
        out.append({"model": "mesa", "at": [round(q[0], 1), round(q[1], 1)], "yaw": round(r.uniform(0, 360)), "scale": round(r.uniform(0.7, 1.4), 2)})
    for (q, r) in strewn(17, 8, box, "hell", 320, 700):
        out.append({"model": "peak", "at": [round(q[0], 1), round(q[1], 1)], "yaw": round(r.uniform(0, 360)), "scale": round(r.uniform(0.9, 1.6), 2)})
    # The Ashfall's: shards, petrified trees, ember vents.
    for (q, r) in strewn(31, 50, box, "ashfall", 30, 500):
        out.append({"model": "obsidian-spire", "at": [round(q[0], 1), round(q[1], 1)], "yaw": round(r.uniform(0, 360)), "scale": round(r.uniform(0.6, 1.6), 2)})
    for (q, r) in strewn(33, 70, box, "ashfall", 18, 500):
        out.append({"model": "ash-tree", "at": [round(q[0], 1), round(q[1], 1)], "yaw": round(r.uniform(0, 360)), "scale": round(r.uniform(0.8, 1.5), 2)})
    for (q, r) in strewn(35, 24, box, "ashfall", 25, 300):
        out.append({"model": "ember-vent", "at": [round(q[0], 1), round(q[1], 1)], "yaw": round(r.uniform(0, 360)), "scale": round(r.uniform(0.8, 1.4), 2)})
    # The outpost's waste: grey crags and toxic pools, and the odd cargo dump.
    for (q, r) in strewn(21, 64, box, "outpost", 45, 900):
        out.append({"model": "crag", "at": [round(q[0], 1), round(q[1], 1)], "yaw": round(r.uniform(0, 360)), "scale": round(r.uniform(0.6, 1.8), 2)})
    for (q, r) in strewn(23, 22, box, "outpost", 26, 500):
        out.append({"model": "toxic-pool", "at": [round(q[0], 1), round(q[1], 1)], "yaw": round(r.uniform(0, 360)), "scale": round(r.uniform(0.7, 1.5), 2)})
    for (q, r) in strewn(29, 14, box, "outpost", 30, 300):
        out.append({"model": "cargo", "at": [round(q[0], 1), round(q[1], 1)], "yaw": round(r.uniform(0, 360))})
    return out


def f3(m_):
    """A place on the Ashfall Ascent, in metres, as a fraction of its lap."""
    return round(m_ / ROUTES[A].length, 4)


def theme():
    """theme.json: Hell at the top level (so the lava falls fall as lava: a model's `falls` take the top level's
    water); the outpost as a zone of each route (the main route's from Hell's gatehouse round through the start to the
    gate, with a gate at each end; the whole Reactor Ring), and the base's insides as zones within it."""
    P = PLAN
    indoor = {"light": "#aeb8c0", "strength": 0.8, "lamps": "#dfe8ff", "ceiling": 7, "width": 14, "clear": 30}
    floor = {"texture": "floor-plate.png", "tile": 4, "color": "#ffffff", "edge": "#f0c020", "lines": "#ffb040"}
    gloom = {"color": "#0a0c0e", "near": 30, "far": 220}
    outpost = {
        "sky": {"zenith": "#34323a", "horizon": "#d2aa6a", "stars": False, "texture": "crag-skyline.png", "height": 45},
        "sun": {"color": "#ffc890", "strength": 0.85, "height": 12, "from": 250},
        "ambient": {"color": "#a09080", "strength": 0.95},
        "fog": {"color": "#a68c64", "near": 200, "far": 1600},
        "ground": {"color": "#ffffff", "texture": "dust.png", "tile": 12},
        "road": {"color": "#ffffff", "edge": "#d8b040", "lines": "#d8a830", "texture": "concrete.png", "tile": 6},
        "water": {"color": "#46e830", "glow": 0.9},
        "music": "driving",
    }
    return {
        "time": "night",
        "weather": "clear",
        "pixelArt": True,
        "sky": {"zenith": "#6a0806", "horizon": "#e8301a", "stars": False, "texture": "hell-skyline.png", "height": 45},
        "sun": {"color": "#ffb878", "strength": 0.95, "height": 28, "from": 200},
        "ambient": {"color": "#c8907a", "strength": 0.9},
        "fog": {"color": "#b03018", "near": 220, "far": 1700},
        "ground": {"color": "#ffffff", "texture": "cracked-earth.png", "tile": 10},
        "road": {"color": "#ffffff", "edge": "#ff4a14", "lines": "#d0401c", "texture": "hell-road.png", "tile": 5},
        "water": {"color": "#ff5a00", "glow": 1.6, "flow": 0.3},
        "music": "dark",
        # Everyone wears the outpost's trooper armour here: you olive (a setting lets you keep your own kit).
        "youWear": "trooper-olive",
        "zones": [
            dict({"route": M, "from": HELL[1], "to": HELL[0], "blend": 6,
                  "gate": {"at": "both", "color": "#ff5a1c", "accent": "#ffc040", "radius": 6, "flash": 0.8}}, **outpost),
            dict({"route": C, "from": 0, "to": 1, "blend": 0}, **outpost),
            # The base's insides: its first wing, the Control Deck within it (wider and higher), its second wing, the
            # Slime Hall and the Gate Room within that, and the Return Ramp.
            {"route": M, "from": P["door-1"], "to": P["airlock"], "blend": 12, "indoors": dict(indoor), "fog": gloom, "road": floor},
            {"route": M, "from": P["deck"][0], "to": P["deck"][1], "blend": 12,
             "indoors": dict(indoor, ceiling=8.5, width=18, light="#a8c4b8")},
            {"route": M, "from": P["door-2"], "to": P["gate-in"], "blend": 12, "indoors": dict(indoor), "fog": gloom, "road": floor},
            {"route": M, "from": P["slime"][0], "to": P["slime"][1], "blend": 12,
             "indoors": dict(indoor, ceiling=11, width=32, light="#9cc8a0", lamps="#e0ffe0"),
             "fog": {"color": "#08180a", "near": 40, "far": 260},
             "road": {"texture": "grating.png", "tile": 4, "color": "#ffffff", "edge": "#f0c020", "lines": "#ffb040"}},
            {"route": M, "from": P["gate-room"][0], "to": P["gate-in"], "blend": 10,
             "indoors": dict(indoor, ceiling=14, width=24, light="#d09878", lamps="#ffd0a8"),
             "fog": {"color": "#1c0a06", "near": 40, "far": 240}},
            {"route": M, "from": P["door-3"], "to": P["door-4"], "blend": 12, "indoors": dict(indoor), "fog": gloom, "road": floor},
            # The Reactor Ring's Turbine Hall (version 4).
            {"route": C, "from": 0.672, "to": 0.805, "blend": 12, "indoors": dict(indoor, ceiling=12, width=26), "fog": gloom,
             "road": floor},
            # The Ashfall Ascent (version 4): the outpost from Hell's gatehouse round to the South Depot's gate, the
            # depot's shed, the lava tube, and the Ashfall from the Caldera Gate to the Burning Shore.
            dict({"route": A, "from": f3(PLAN3["gate-home"]), "to": f3(PLAN3["gate-hell"]), "blend": 6,
                  "gate": {"at": "both", "color": "#ff5a1c", "accent": "#ffc040", "radius": 6, "flash": 0.8}}, **outpost),
            {"route": A, "from": f3(PLAN3["door-in"]), "to": f3(PLAN3["door-out"]), "blend": 12,
             "indoors": dict(indoor, ceiling=12, width=26), "fog": gloom, "road": floor},
            {"route": A, "from": f3(PLAN3["tube"][0]), "to": f3(PLAN3["tube"][1]), "blend": 12,
             "indoors": {"light": "#d07040", "strength": 0.85, "lamps": "#ffb070", "ceiling": 12, "width": 19, "clear": 30},
             "fog": {"color": "#2a0a04", "near": 30, "far": 200}},
            {"route": A, "from": f3(PLAN3["gate-ash"]), "to": f3(PLAN3["gate-shore"]), "blend": 6,
             "gate": {"at": "both", "color": "#d8d0c8", "accent": "#ff8030", "radius": 6, "flash": 0.7},
             "sky": {"zenith": "#241c1a", "horizon": "#d06028", "stars": False, "texture": "ash-skyline.png", "height": 45},
             "sun": {"color": "#ffa060", "strength": 0.75, "height": 15, "from": 240},
             "ambient": {"color": "#a89080", "strength": 0.9},
             "fog": {"color": "#8a6650", "near": 200, "far": 1500},
             "ground": {"color": "#ffffff", "texture": "ash.png", "tile": 12},
             "road": {"color": "#ffffff", "edge": "#ff6a20", "lines": "#ff8030", "texture": "obsidian-road.png", "tile": 5},
             "water": {"color": "#ff5a00", "glow": 1.6},
             "music": "dark"},
        ],
    }


def crowds():
    """crowds.json: the ride's own crowd (the climbs', the sprints', the finish's) is the map's creatures too, as the
    placed ones beside them are: three sootlings to every cinderhulk, in the same hides, few with a flag."""
    hides = ["#b05a2a", "#9a8058", "#a04030", "#787480", "#a8803e", "#9a4a2a", "#8a6a3a", "#8a2a20"]
    return {"crowds": {"mars": {"models": ["sootling", "sootling", "sootling", "cinderhulk"], "flags": 0.05,
                                "vary": {"scale": [0.9, 1.1], "tint": {"skin": hides}}}}}


def write_models(tris):
    """The scenery's models (models.py, outpost.py, hell.py, ashfall.py), full and far."""
    for book in (models.ALL, outpost.ALL, hell.ALL, ashfall.ALL):
        for name, make in book.items():
            full, far = make()
            onto_atlas(full)
            if far is not None:
                onto_atlas(far)
            full.write(f"{MAP}/models/{name}.obj")
            tris[name] = (full.triangles(), far.triangles() if far else 0)
            if far is not None:
                far.write(f"{MAP}/models/{name}.far.obj")


def main_models(pending=None):
    """`--models [pending.json]`: draws the textures and builds the models, the creatures' and the armour's too, and
    leaves every other file of the map alone. What they need that materials.json hasn't got (or has otherwise) goes in
    `pending`, as `model/material` keys, to be merged by hand."""
    for name, draw in textures.ALL.items():
        draw(f"{MAP}/textures/{name}")
    tris = {}
    write_models(tris)
    import creatures
    book = dict(MATERIALS, **creatures.build(MAP))
    for name in sorted(os.listdir(f"{MAP}/models")):
        onto_atlas_file(f"{MAP}/models/{name}")
    now = json.load(open(f"{MAP}/materials.json"))["materials"]
    want = {}
    for name in sorted(os.listdir(f"{MAP}/models")):
        model = name.split(".")[0]
        for line in open(f"{MAP}/models/{name}"):
            if line.startswith("usemtl "):
                mat = line.split()[1]
                key = f"{model}/{mat}"
                new = book.get(key, book.get(mat))
                if new != now.get(key, now.get(mat)):
                    want[key] = new
    if pending:
        with open(pending + ".tmp", "w") as f:
            json.dump({"inferno-run": want}, f, indent=1, sort_keys=True)
        os.replace(pending + ".tmp", pending)
    print(f"{len(tris)} models, {len(want)} pending materials")


def main():
    global ROUTES
    update_map()
    ROUTES = load_routes(MAP)
    # Every file in these is made here (or by creatures.py), so start them afresh: nothing stale is left behind.
    for d in ("textures", "models", "scenes"):
        os.makedirs(f"{MAP}/{d}", exist_ok=True)
        for name in os.listdir(f"{MAP}/{d}"):
            os.remove(f"{MAP}/{d}/{name}")
    for name, draw in textures.ALL.items():
        draw(f"{MAP}/textures/{name}")
    for name, draw in textures.SKYLINES.items():
        draw(f"{MAP}/textures/{name}")
    tris = {}
    write_models(tris)
    write_json(f"{MAP}/materials.json", {"materials": MATERIALS})
    for name, pieces in SCENES.items():
        write_json(f"{MAP}/scenes/{name}.json", {"pieces": pieces})
    props = placements()
    write_json(f"{MAP}/props.json", {"props": props})
    write_json(f"{MAP}/theme.json", theme())
    write_json(f"{MAP}/life.json", life())
    write_json(f"{MAP}/crowds.json", crowds())
    # The creatures (tools/creatures.py) and the troopers' armour (tools/armour.py, which it runs): their models,
    # textures, the riders' skins and their own materials (`<creature>/…`, `trooper-…/`).
    import creatures
    creatures.main(MAP)
    for name in sorted(os.listdir(f"{MAP}/models")):
        onto_atlas_file(f"{MAP}/models/{name}")
    print(f"{len(textures.ALL) + len(textures.SKYLINES)} textures, {len(tris)} models "
          f"({sum(t for t, _ in tris.values())} triangles in all, one each), {len(SCENES)} scenes, {len(props)} placements")
    for name in sorted(tris):
        print(f"  {name:14} {tris[name][0]:5} triangles, far {tris[name][1]}")


ROUTES = load_routes(MAP)

if __name__ == "__main__":
    import sys
    if sys.argv[1:2] == ["--models"]:
        main_models(*sys.argv[2:3])
    else:
        main()
