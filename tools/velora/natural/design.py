"""Velora's island, as designed (docs/velora-terrain.md): what the coast keeps, the smaller islands, the lake's
basin, and which roads are kept and which are laid afresh. natural.py reads this; change it here.

All places are in the map's metres (x east, y south), as map.json's."""

# The grid (map.json's world.terrain.base, TerrainBakeGrid): 2300 × 2430 cells of 8 m from the north-west corner.
W, H, ORIGIN, CELL = 2300, 2430, (-7800.0, -10600.0), 8.0

# Places whose ground stays exactly as it is, blended in over 120 m: Mars and the channel to it (y < -4900), the Neon
# Quarter's island, and the harbour city (its streets, quays and dredged basin).
KEEP = [
    [(-9400, -11000), (11000, -11000), (11000, -4900), (-9400, -4900)],
    [(2350, 4750), (5250, 4750), (5250, 7300), (2350, 7300)],
    [(-1350, 2900), (1650, 2900), (1650, 4750), (-1350, 4750)],
]

# The coasts the shore is drawn afresh from (map.json's world.terrain.coasts, by index): every ring but Mars's (1) and
# the Neon Quarter's (2), which are kept.
SHAPED_COASTS = [0, 3, 4, 5, 6, 7, 8]

# How far the shore moves (metres): kilometre bays and headlands, the ridges' pull (metres of shore per metre a spur
# stands above the country round it), 150 m coves and 30 m rocky points.
COAST = dict(bay=1100, ridge=3.0, cove=150, point=26)

# New islands, in chains as a drowned ridge leaves them (each a kilometre or so inside the grid's edge and the map's
# box, which the sea bed falls away to deep water to meet): `length` along `angle` (degrees clockwise from east), `width`
# across, `bend` (a crescent: its ends swept that many widths aside), `height` of its spine, `ragged` (0–1).
ISLANDS = [
    # The western rocks, off the Alps' sea cliffs: bare and steep.
    dict(name="Scogli del Géant", at=(-6750, -2550), length=520, width=190, angle=75, height=34, ragged=0.35, wooded=False),
    dict(name="Isola del Falco", at=(-6800, -1200), length=900, width=280, angle=100, bend=0.3, height=58, ragged=0.3, wooded=False),
    dict(name="Lo Scoglio", at=(-6850, 350), length=380, width=150, angle=60, height=26, ragged=0.4, wooded=False),
    dict(name="Isola Sorella", at=(-6750, 1550), length=640, width=230, angle=115, bend=-0.25, height=36, ragged=0.3, wooded=True),
    # The south-west chain, on from Isola Ponente: one long island with a road and a village, and its outliers.
    dict(name="Isola Lunga", at=(-6300, 6450), length=2700, width=680, angle=62, bend=0.45, height=78, ragged=0.22, wooded=True, road=True),
    dict(name="Isola Piccola", at=(-6800, 7750), length=720, width=260, angle=20, bend=0.3, height=24, ragged=0.3, wooded=True),
    dict(name="Lo Sperone", at=(-5450, 7950), length=520, width=190, angle=-10, height=18, ragged=0.35, wooded=False),
    dict(name="Isola dei Gabbiani", at=(-4550, 7850), length=430, width=170, angle=35, height=16, ragged=0.3, wooded=True),
    dict(name="Secca Ponente", at=(-6950, 4900), length=420, width=150, angle=-40, height=26, ragged=0.4, wooded=False),
    # The eastern chain, beyond Isola Bianca: a second island with a road, reached by bridge, and its outliers
    # trailing south towards the Neon Quarter.
    dict(name="Isola Corvo", at=(9000, 1550), length=2100, width=620, angle=-75, bend=-0.4, height=64, ragged=0.24, wooded=True, road=True),
    dict(name="Isola Vela", at=(6900, 5450), length=640, width=230, angle=-30, height=28, ragged=0.3, wooded=True),
    dict(name="I Fratelli", at=(7700, 4500), length=560, width=200, angle=-100, bend=0.3, height=22, ragged=0.35, wooded=False),
    dict(name="Isola Cala", at=(8650, 3150), length=420, width=170, angle=20, height=18, ragged=0.3, wooded=True),
    dict(name="Scoglio Rosso", at=(8250, -1000), length=380, width=150, angle=60, height=20, ragged=0.4, wooded=False),
]

# Lake Velora's basin: a body and arms (bones, each from `a` to `b` with a `r` reach), ragged, its water at `level`.
LAKES = [
    dict(name="Lake Velora", level=38, depth=9, ragged=0.42, seed=7, bones=[
        dict(a=(-2080, -2440), b=(-1520, -2360), r=330),    # the west basin, below Lago
        dict(a=(-1180, -2700), b=(-660, -2610), r=360),     # the east basin
        dict(a=(-1520, -2400), b=(-1180, -2660), r=135),    # the narrows between them (a peninsula to the north)
        dict(a=(-760, -2850), b=(-320, -3290), r=150),      # an arm north-east, up the valley towards the North Road
        dict(a=(-1640, -2620), b=(-1780, -3080), r=115),    # a long arm north, beyond the peninsula
        dict(a=(-1980, -2230), b=(-2260, -1990), r=120),    # a bay up the Lago valley
        dict(a=(-700, -2480), b=(-360, -2150), r=140),      # a bay south-east, to Boathouse
    ]),
    # A tarn in the cirque above Cima Corona, where the ground already holds a hollow 30 m deep, filled a third of the
    # way up it. (The other hollow the cirque seemed to have is a valley head: its water would run away south.)
    dict(name="Lago della Corona", level=828, depth=7, ragged=0.35, seed=19, tolerance=2, bones=[
        dict(a=(-4060, -760), b=(-3940, -850), r=120)]),
]

# Roads laid afresh (by name, map.json's world.network roads): every road but these, which keep their shape.
KEEP_ROADS = {
    "Jezero Floor", "Delta Front", "Belva Road", "Delta Top", "Séítah Road", "Landing Road", "Mars Warp Tunnel",
    "Warp Tunnel", "Neon Boulevard", "Pulse Avenue", "Circuit Street", "Arcade Row", "Volt Street", "Amp Street",
    "Dock Road", "Quayside", "Crane Street", "Market Hill", "Seafront",
    "Col du Géant",
    "Ponte Levante", "Ponte di Mezzo", "Ponte Lungo", "Ponte Ponente", "Ponte Bianco", "Passerella Bianca",
    "Shore Road", "Dune Road",
}

# How each road is laid (land.swift's route): `target` the gradient it climbs at easily, `limit` the steepest 16 m it
# may take, `turn` what a bend costs (metres of road a half turn is worth: a main road sweeps, a lane twists), `hairpin`
# what a hairpin costs on top, `side` how much a side slope costs, and `shore` keeps it by the water (`setback` metres
# from the edge, `pull` how hard).
KINDS = {
    "main":     dict(target=0.05, limit=0.10, turn=300, hairpin=1400, side=1.4, wander=0.25),
    "highway":  dict(target=0.04, limit=0.08, turn=520, hairpin=4000, side=1.0, wander=0.06),
    "lane":     dict(target=0.07, limit=0.13, turn=70, hairpin=320, side=1.2, wander=0.4),
    "mountain": dict(target=0.088, limit=0.125, turn=90, hairpin=220, side=1.6, margin=1400, wander=0.45),
    "coast":    dict(target=0.05, limit=0.10, turn=200, hairpin=1200, side=1.4, shore=dict(setback=45, pull=1.1), wander=0.2),
    "isle":     dict(target=0.06, limit=0.12, turn=110, hairpin=600, side=1.3, shore=dict(setback=35, pull=1.4), wander=0.25),
    "lake":     dict(target=0.05, limit=0.10, turn=160, hairpin=900, side=1.4, shore=dict(setback=32, pull=1.4, lake=1), wander=0.2),
    # The islets' climbs: up and over each island's hill, winding (1.2 km a side, under 9%).
    "salita":   dict(target=0.065, limit=0.095, turn=90, hairpin=260, side=1.4, wander=0.35),
}

# Each laid road's kind, by name (the rest are lanes), in the order they're laid: the main roads first, then those
# that join them.
ROAD_KINDS = [
    ("Desert Highway", "highway"), ("Corniche", "coast"), ("South Shore", "coast"), ("North Road", "main"),
    ("Lakeside", "lake"), ("Valley Road", "main"), ("Alpine Approach", "main"), ("Ridge Road", "main"),
    ("Harbour Lane", "main"), ("Salt Road", "main"), ("Mill Lane", "main"), ("Foothill Road", "main"),
    ("Glacier Road", "mountain"), ("Saddle Road", "mountain"), ("Cima Corona", "mountain"), ("Cresta", "mountain"),
    ("Shore Road", "coast"), ("Dune Road", "main"), ("Lighthouse Road", "main"),
    ("Lungomare Levante", "isle"), ("Lungomare Mezzo", "isle"), ("Lungomare Ponente", "isle"), ("Lungomare Bianca", "isle"),
    ("Lungomare di Lunga", "isle"), ("Strada del Ponente", "isle"), ("Giro del Corvo", "isle"),
    ("Salita Levante", "salita"), ("Salita Mezzo", "salita"), ("Salita Ponente", "salita"),
]

# Junctions moved (each to a new spot, metres): where the new shore or the lake's arms left a junction on a ledge its
# roads could only reach from one side, so they doubled back on each other: L4, on the cliff between Lake Velora's
# north-east arm and the sea, comes down to where the lake road turns south; D3, on the north shore's new bay, inland.
# (natural.py's `unhook` moves the others that a course turns back at, to where their roads part.)
NODE_AT = {"L4": (-125, -2830), "D3": (4750, -3700)}

# Roads laid through points of their own as well as through the villages' hearts (metres): the First Leaf out of the
# Trefoil's hub up the middle of Trefoglio, and the Third Leaf home beside it, rather than the two side by side.
ROAD_VIA = {("First Leaf", "T0", "T1"): [(569, -395), (518, -525)], ("Third Leaf", "T9", "T0"): [(417, -389), (506, -344)]}

# Roads held to a steady gradient between their junctions (the ground cut and filled to meet them): the Valley Road out
# of the Col du Géant's start, and up the valley to the foot of Cima Corona, so those courses' first climbs are the Col
# and Cima Corona (their calendar hill climbs measure the rise to the first summit), not bumps in the valley.
STEADY_ROADS = {("Valley Road", "G1", "G2"), ("Valley Road", "G6", "G1")}
# Sprints laid at the start of their road rather than its middle: Cima Corona's, so its steady valley runs on unbroken
# into the climb.
SPRINT_NEAR = {"corona": "start"}

# Climbs a course doesn't name, and the rise a climb needs before a course names it (30 m, but for those here): the
# Tour is a day out over the whole island, so it names only the big ones, and not its first rise out of Harbour City,
# so its named climbs begin with the Col.
CLIMB_SKIP = {"tour": ["Ridge Road"]}
CLIMB_RISE = {"tour": 50}

# Single roads kept as they were, with the ground round them: the Figure of Eight's two crossing roads, whose X in the
# middle of the Eight Hills is its flyover (laid afresh, each road keeps off the other, and the eight is a loop).
KEEP_ROAD_LEGS = {("Eight", "E3", "E4"), ("Eight", "E6", "E1")}

# Kept roads whose ground is kept too, within KEEP_CORRIDOR metres: among them the Col du Géant's climb, whose numbered
# hairpins are laid into the ground as it is.
KEEP_GROUND_ROADS = {"Col du Géant", "Shore Road", "Dune Road"}
KEEP_CORRIDOR = 260

# Roads left out: Boathouse Rise, the fork over the hills north of the lake (Lakeside Loop's and the Grand Tour Loop's),
# has no room beside the lake's arms (it would have to cross the Shore Road to the tunnel, and only a course crossing
# itself gets a bridge).
DROP_ROADS = {"Boathouse Rise"}

# The ground kept round each landmark (metres; "*" for any kind not named), so it stands as it was designed: the
# lighthouse on its cliff, the waterfall in its gorge; a cable car's stations keep theirs too.
LANDMARK_GROUND = {"*": 90, "lighthouse": 170, "waterfall": 200, "harbour": 0, "windfarm": 0, "marsbase": 0, "spire": 0}

# The new islands' roads and courses. Each island is joined by two crossings (`links`: from the island the
# course comes from to the new one, each where the two shores face each other within `band`, a junction 45 m inland at
# each end), so its course is a loop; `roads` are laid like any other (their kinds above, in ROAD_KINDS order);
# `places` are junctions on the new island's own shore (`toward` a point, 45 m inland).
STAGE3 = [
    dict(island="Isola Lunga", home="Isola Ponente", home_at=(-4500, 6000),
         links=[dict(a="PL1", b="LU1", name="Diga di Lunga", band=(5300, 6150), surface="boardwalk"),
                dict(a="PL2", b="LU2", name="Ponte di Lunga", band=(6450, 7300))],
         places=[dict(id="LU4", toward=(-7700, 5400)), dict(id="LU3", toward=(-6300, 8300))],
         roads=[("LU1", "LU4", "Lungomare di Lunga"), ("LU4", "LU3", "Strada del Ponente"), ("LU3", "LU2", "Lungomare di Lunga")],
         village=dict(name="Borgo Lungo", kind="fishing", at="LU1", radius=300, square=110),
         region=dict(name="Isola Lunga", biome="village", radius=1300, flavour="mediterranean"),
         route=dict(id="lunga", index=28, name="Isola Lunga",
                    blurb="Out along Isola Ponente's shore and over the Diga di Lunga to the long island, round its northern point above Borgo Lungo, down the wild western shore on the Strada del Ponente, and back up the eastern shore to the Ponte di Lunga.",
                    suits=[".flat", ".rolling", ".timeTrial"], nodes=["PL1", "LU1", "LU4", "LU3", "LU2", "PL2", "~", "PL1"],
                    sprint=("Strada del Ponente", "Lunga Sprint", 0), climbs={})),
    dict(island="Isola Corvo", home="Isola Bianca", home_at=(7400, 1800),
         links=[dict(a="CB1", b="CO1", name="Ponte Corvo", band=(700, 1550)),
                dict(a="CB2", b="CO2", name="Passerella Corvo", band=(2100, 2900), surface="boardwalk")],
         places=[dict(id="CO4", toward=(9700, 200)), dict(id="CO3", toward=(8800, 3000))],
         roads=[("CO1", "CO4", "Giro del Corvo"), ("CO4", "CO3", "Giro del Corvo"), ("CO3", "CO2", "Giro del Corvo")],
         village=dict(name="Corvo", kind="fishing", at="CO1", radius=240, square=90),
         region=dict(name="Isola Corvo", biome="coast", radius=1100),
         route=dict(id="corvo", index=29, name="Isola Corvo",
                    blurb="Over the Ponte Bianco to Isola Bianca, across the Ponte Corvo to the crow's island, round its northern point and down its rocky outer shore, and home over the boardwalk and the Passerella Bianca to the Corniche.",
                    suits=[".flat", ".rolling", ".crit", ".recovery"], nodes=["C4", "I1", "~", "CB1", "CO1", "CO4", "CO3", "CO2", "CB2", "~", "I2", "C3", "C4"],
                    sprint=("Giro del Corvo", "Corvo Sprint", 0), climbs={})),
]

# Courses whose descriptions the new island changes ({bends}: Cima Corona's numbered bends, in words).
BLURBS = {
    "lakeside": "Round Lake Velora under the pines, in and out along its shore by the bays and arms, past the boathouse and through Lago.",
    "corona": "Out of Valle on the valley floor, then the wall: {bends} numbered hairpins to Cima Corona, along the crest to the Col du Géant and down its nine steepest bends to the valley.",
}
