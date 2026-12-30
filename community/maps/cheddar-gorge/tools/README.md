# How Cheddar Gorge was made

1. `route.py` routed the loop over OpenStreetMap's roads (Overpass data, Dijkstra with Bikar Maps' road costs) through
   waypoints: up the B3135 through the gorge, across the Mendip plateau by Charterhouse, Velvet Bottom and Tynings Lane,
   down Longbottom to Shipham and Shipham Road into Cheddar. It wrote `cheddar-loop.gpx`.
2. `bikar map from-gpx cheddar-loop.gpx … --name "Cheddar Gorge" --back loop --heights terrain --osm all --author "Bikar Maps"`
   made the map. Overpass was busy, so the road names were added by hand (the climbs' names and `streets`).
3. `fix_cheddar.py` replaced a false 10% descent at 2.85 km: the terrain data fills the narrow gorge with a flat plateau
   from 1.9 to 2.8 km. The gorge floor either side is real, so that stretch now climbs steadily between them, and
   `heights.png` was eased round the road to match. The gorge is one timed climb from the bottom to the top.

Published 15 November 2026 as `cheddar-gorge-1.bikarwad` (map ID 32d482c12450…), unsigned.

## Version 2: the surveyed ground and photographed textures

4. `lidar.py fetch` saved the Environment Agency's 1 m LIDAR (the composite DTM, Open Government Licence v3.0) for
   every 1 km tile within 1.5 km of the route, and `lidar.py build` rewrote `heights.png` at 5 m cells: the survey
   wherever it reaches, eased into the old 10 m grid over 250 m where it doesn't. It put the road on the survey too:
   each leg keeps its length, name and kind and takes its grade from the surveyed ground along it (no leg over 12%),
   so `fix_cheddar.py`'s steady climb is now the gorge as surveyed. The lakes sit 2 m under their new shores.
5. `theme.json`'s `ground.layers` draws the ground in ambientCG's CC0 photographs (Grass004, Rocks006, Rock030, at
   1024 px, with their DirectX normal maps): meadow on the level, limestone scree from 60° as drawn (about 41° real)
   and limestone cliffs from 67° (about 50° real), which on the survey's ground is the gorge's real cliffs.

## Version 4: fields, cliffs, woods and gardens

6. `theme.json` gives the ground only its rock now (`ground.kinds.rock`: the limestone and the scree together, from 48° as
   drawn), in place of step 5's layers, whose meadow painted over every field, wood and verge. The rest is the country's
   own: fields with their crops and hedges, the woods' floor, gravel at the road's edge.
7. `planting.py` gave the woods trees of a wood's height, further apart and off the cliffs, the town gardens and hedges,
   and the plateau's lanes hawthorns, hedges and fingerposts. It reads the `props.json` that from-gpx wrote; to run it
   again, put version 3's back first.
8. `roadside.json` and `scenes/` are Box Hill's farms, folds, cattle and troughs, without its woods' scenes.
   `villages.json` says how the Mendips build, for the farms and cottages the ride sets by the road: limestone rubble,
   some render and brick, under pantiles, tiles and slate.

## The buildings and side roads, built up

`Tools/models/gen/community_cheddar.py` (in the app's repository) reads the generator's own `models/osm-*.obj` (keep them:
`git show` the files as `bikar map from-gpx` wrote them into a folder) and writes them again with the same footprints and
heights: walls in brick, stone, render, boards or cladding, eaves, chimneys, windows and doors, and roads with worn edges.
It seats each one by `heights.png`: run it again if the ground changes.
Its `--materials` file holds what their materials are, for `materials.json`.
