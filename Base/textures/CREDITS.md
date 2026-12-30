# Bikar's own tiling surfaces

Bikar's own tiling surfaces for its models' materials (`base:<name>.png`). Each is a colour picture, `<name>.png`, and
a DirectX normal map (green down), `<name>-n.png`: 512 px square, 8-bit sRGB PNGs (the normal maps of the six laid in
the world's metres, below, are 256 px), made by `Tools/textures/fetch_base_textures.sh`. The script downloads each
source below at 1K, checks it's the file chosen, and resizes it. `checker.png` is drawn by
`Tools/textures/make_checker.py`: an 8 × 8 checkerboard of two greys with an arrow up each square, the arrow's right
half dark, for checking a projected texture's scale, direction and mirroring.

Every picture runs the same way. Wood grain, boards, bark furrows, thatch reeds and corrugated iron's ridges run up the
picture. Brick, stone, slate and roof-tile courses run across it, with the picture's top up the wall or up the roof's
slope.

All the sources are [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) (public domain). Credit isn't
required, but it's given here.

| Files | Source | Author | Licence | One copy covers |
|---|---|---|---|---|
| `timber.png`, `timber-n.png` | ambientCG [Wood092](https://ambientcg.com/a/Wood092) | Lennart Demes / ambientCG | CC0 1.0 | 0.8 m (ambientCG) |
| `planks-weathered.png`, `planks-weathered-n.png` | Poly Haven [brown_planks_03](https://polyhaven.com/a/brown_planks_03) | Rob Tuytel | CC0 1.0 | 1 m (Poly Haven) |
| `stone-wall.png`, `stone-wall-n.png` | Poly Haven [stone_wall](https://polyhaven.com/a/stone_wall) | Dario Barresi (processing), Charlotte Baglioni (photography) | CC0 1.0 | 2 m (Poly Haven) |
| `brick.png`, `brick-n.png` | Poly Haven [red_brick_03](https://polyhaven.com/a/red_brick_03) | Rob Tuytel | CC0 1.0 | 1 m (Poly Haven): 75 mm courses |
| `bark.png`, `bark-n.png` | ambientCG [Bark014](https://ambientcg.com/a/Bark014) | Lennart Demes / ambientCG | CC0 1.0 | 1.2 m (ambientCG) |
| `thatch.png`, `thatch-n.png` | Poly Haven [thatch_roof_angled](https://polyhaven.com/a/thatch_roof_angled) | Rob Tuytel (processing), Dimitrios Savva (photography) | CC0 1.0 | 0.54 m (Poly Haven) |
| `render.png`, `render-n.png` | ambientCG [Plaster006](https://ambientcg.com/a/Plaster006) | Lennart Demes / ambientCG | CC0 1.0 | about 1.5 m (estimated: trowel strokes) |
| `rust-metal.png`, `rust-metal-n.png` | ambientCG [Rust009](https://ambientcg.com/a/Rust009) | Lennart Demes / ambientCG | CC0 1.0 | about 1 m (estimated) |
| `painted-metal.png`, `painted-metal-n.png` | ambientCG [Metal028](https://ambientcg.com/a/Metal028) | Lennart Demes / ambientCG | CC0 1.0 | about 0.5 m (estimated: a powder coat's orange peel) |
| `gravel.png`, `gravel-n.png` | ambientCG [Gravel035](https://ambientcg.com/a/Gravel035) | Lennart Demes / ambientCG | CC0 1.0 | 1.9 m (ambientCG) |
| `kerb.png`, `kerb-n.png` | ambientCG [Concrete025](https://ambientcg.com/a/Concrete025) | Lennart Demes / ambientCG | CC0 1.0 | about 0.5 m (estimated) |
| `roof-tiles.png`, `roof-tiles-n.png` | Poly Haven [roof_09](https://polyhaven.com/a/roof_09) | Rob Tuytel | CC0 1.0 | 4 m (Poly Haven)* |

\* At 4 m a copy, roof_09's tiles are about 0.36 m wide with 0.6 m courses, which is long for clay tiles. 2.5 to 3 m a
copy may look truer.

## Scenes, street furniture and country props

Added for Bikar's scenes, street furniture and country props (Tools/textures/surfaces-world.json). Poly Haven's real
sizes are its own. Each picture runs as the ones above: the boards and the corrugations up it.

| Files | Source | Author | Licence | One copy covers |
|---|---|---|---|---|
| `cobbles.png`, `cobbles-n.png` | Poly Haven [cobblestone_floor_08](https://polyhaven.com/a/cobblestone_floor_08) | Rob Tuytel | CC0 1.0 | 2 m (Poly Haven) |
| `concrete.png`, `concrete-n.png` | Poly Haven [concrete_wall_008](https://polyhaven.com/a/concrete_wall_008) | Dario Barresi (processing), Charlotte Baglioni (photography) | CC0 1.0 | 2.71 m (Poly Haven) |
| `corrugated.png`, `corrugated-n.png` | Poly Haven [corrugated_iron_02](https://polyhaven.com/a/corrugated_iron_02) | Jenelle van Heerden (processing), Sergej Majboroda (photography) | CC0 1.0 | 2.7 m (Poly Haven): galvanised, corrugations up the picture |
| `painted-planks.png`, `painted-planks-n.png` | Poly Haven [distressed_painted_planks](https://polyhaven.com/a/distressed_painted_planks) | Rob Tuytel | CC0 1.0 | 1.6 m (Poly Haven): boards up the picture |
| `stone-mossy.png`, `stone-mossy-n.png` | Poly Haven [mossy_stone_wall](https://polyhaven.com/a/mossy_stone_wall) | Amal Kumar | CC0 1.0 | 2 m (Poly Haven) |

## Vehicles, buildings and landmarks

Added for the vehicles, boats, aircraft, race furniture, buildings and the built-in maps' landmarks
(Tools/textures/surfaces-machines.json). Fabric036 is a grey photograph, written in RGB as every picture here is. The
slates' and the stone blocks' courses run across the picture, as the roof tiles' do.

| Files | Source | Author | Licence | One copy covers |
|---|---|---|---|---|
| `stone-blocks.png`, `stone-blocks-n.png` | Poly Haven [medieval_blocks_03](https://polyhaven.com/a/medieval_blocks_03) | Rob Tuytel | CC0 1.0 | 2 m (Poly Haven): ashlar in courses about 0.4 m high |
| `slates.png`, `slates-n.png` | Poly Haven [grey_roof_tiles_02](https://polyhaven.com/a/grey_roof_tiles_02) | Rob Tuytel | CC0 1.0 | 1.5 m (Poly Haven): courses about 0.12 m |
| `metal-plates.png`, `metal-plates-n.png` | ambientCG [MetalPlates001](https://ambientcg.com/a/MetalPlates001) | Lennart Demes / ambientCG | CC0 1.0 | about 2 m (estimated): riveted plates about 0.5 m high |
| `rubber.png`, `rubber-n.png` | ambientCG [Rubber004](https://ambientcg.com/a/Rubber004) | Lennart Demes / ambientCG | CC0 1.0 | 0.75 m (ambientCG) |
| `canvas.png`, `canvas-n.png` | ambientCG [Fabric036](https://ambientcg.com/a/Fabric036) | Lennart Demes / ambientCG | CC0 1.0 | about 0.3 m (estimated) |

## Variants

Variants of the most used surfaces, so a village or a city doesn't show the same timber, boards, brick, stone, plaster,
roof and paint everywhere, and worn versions of `painted-metal` and `corrugated` for the things meant to look old
(docs/textures.md, "Variants, and what a ride loads"). Each
runs as the ones above: grain, boards and corrugations up the picture; brick, stone, slate, tile and shingle courses
across it.

| Files | Source | Author | Licence | One copy covers |
|---|---|---|---|---|
| `painted-metal-worn.png`, `painted-metal-worn-n.png` | ambientCG [PaintedMetal012](https://ambientcg.com/a/PaintedMetal012) | Lennart Demes / ambientCG | CC0 1.0 | about 0.5 m (estimated) |
| `corrugated-rusty.png`, `corrugated-rusty-n.png` | Poly Haven [worn_corrugated_iron](https://polyhaven.com/a/worn_corrugated_iron) | Jenelle van Heerden (processing), Dimitrios Savva (photography) | CC0 1.0 | 1.8 m (Poly Haven): corrugations up the picture |
| `timber-weathered.png`, `timber-weathered-n.png` | Poly Haven [rough_wood](https://polyhaven.com/a/rough_wood) | Rob Tuytel | CC0 1.0 | 0.5 m (Poly Haven): grey, split along the grain |
| `planks-dark.png`, `planks-dark-n.png` | Poly Haven [weathered_planks](https://polyhaven.com/a/weathered_planks) | Dario Barresi (processing), Dimitrios Savva (photography) | CC0 1.0 | 2 m (Poly Haven): boards about 0.18 m wide |
| `brick-yellow.png`, `brick-yellow-n.png` | Poly Haven [yellow_brick](https://polyhaven.com/a/yellow_brick) | Rob Tuytel | CC0 1.0 | 2 m (Poly Haven): yellow stock brick |
| `brick-old.png`, `brick-old-n.png` | Poly Haven [medieval_red_brick](https://polyhaven.com/a/medieval_red_brick) | Rob Tuytel | CC0 1.0 | 2 m (Poly Haven): old thin red brick |
| `render-rough.png`, `render-rough-n.png` | Poly Haven [white_plaster_02](https://polyhaven.com/a/white_plaster_02) | Rob Tuytel | CC0 1.0 | 1 m (Poly Haven): rough-cast render |
| `plaster-old.png`, `plaster-old-n.png` | Poly Haven [white_rough_plaster](https://polyhaven.com/a/white_rough_plaster) | Rob Tuytel | CC0 1.0 | 1 m (Poly Haven): limewash flaking off |
| `granite.png`, `granite-n.png` | ambientCG [Granite005A](https://ambientcg.com/a/Granite005A) | Lennart Demes / ambientCG | CC0 1.0 | about 1 m (estimated: grains of 5–10 mm) |
| `roof-shingles.png`, `roof-shingles-n.png` | ambientCG [WoodSiding011](https://ambientcg.com/a/WoodSiding011) | Lennart Demes / ambientCG | CC0 1.0 | 1.4 m (ambientCG): wooden shingles, courses about 0.15 m |
| `roof-tiles-old.png`, `roof-tiles-old-n.png` | Poly Haven [roof_tiles_14](https://polyhaven.com/a/roof_tiles_14) | Rob Tuytel | CC0 1.0 | 1.5 m (Poly Haven): old clay tiles |
| `stone-coursed.png`, `stone-coursed-n.png` | Poly Haven [stone_wall_04](https://polyhaven.com/a/stone_wall_04) | Amal Kumar | CC0 1.0 | 1.7 m (Poly Haven): flat stones laid in courses |
| `stone-rustic.png`, `stone-rustic-n.png` | Poly Haven [sandstone_blocks_05](https://polyhaven.com/a/sandstone_blocks_05) | Rob Tuytel | CC0 1.0 | 3 m (Poly Haven): rock-faced blocks in courses |
| `hull-plates.png`, `hull-plates-n.png` | Poly Haven [blue_metal_plate](https://polyhaven.com/a/blue_metal_plate) | Rob Tuytel | CC0 1.0 | 2.5 m (Poly Haven): painted steel plates, welded |

## The road

| Files | Source | Author | Licence | One copy covers |
|---|---|---|---|---|
| `road-tarmac.png`, `road-tarmac-n.png` | Poly Haven [asphalt_02](https://polyhaven.com/a/asphalt_02) | Rob Tuytel | CC0 1.0 | 1.2 m: a crack-free piece of it, evened out and made to repeat (`Tools/textures/make_road.py`) |
| `road-cracks.png` | Bikar's own, drawn by `Tools/textures/make_road.py` | Bikar | CC0 1.0 | 5 m: cracks (red), bitumen seals (green), lost stone (blue) |

The roads' gravel, setts, planks and concrete are `gravel`, `cobbles`, `timber-weathered` and `kerb`, above.

## Trees' bark, rocks and the crowd's clothes

Laid in the world's metres (`"project": "world"`, docs/textures.md), where the atlas draws a copy in 240 px: their normal
maps are 256 px. Bark furrows and the palm's rings run as the trunk does (up the picture, rings across it); the cliff's
strata run across it; the knit's columns of stitches run up it. `rock` and `cliff` are the scenes' rocks too (box
projected: grey boulders and stepping stones, and the desert's red ones). `rock-cracked` is Mars's: its rocks and
boulders, and the sample cache's rocks (box projected), its cracks and pits laid over their own dark red.

| Files | Source | Author | Licence | One copy covers |
|---|---|---|---|---|
| `bark-oak.png`, `bark-oak-n.png` | Poly Haven [bark_willow_02](https://polyhaven.com/a/bark_willow_02) | Charlotte Baglioni | CC0 1.0 | 2.15 m (Poly Haven) |
| `bark-palm.png`, `bark-palm-n.png` | Poly Haven [palm_bark](https://polyhaven.com/a/palm_bark) | Charlotte Baglioni | CC0 1.0 | 1.86 m (Poly Haven) |
| `rock.png`, `rock-n.png` | ambientCG [Rock028](https://ambientcg.com/a/Rock028) | Lennart Demes / ambientCG | CC0 1.0 | about 2 m (estimated) |
| `cliff.png`, `cliff-n.png` | Poly Haven [cliff_side](https://polyhaven.com/a/cliff_side) | James Ray Cock and Dario Barresi (photography), Jenelle van Heerden (processing) | CC0 1.0 | 1.83 m (Poly Haven) |
| `rock-cracked.png`, `rock-cracked-n.png` | Poly Haven [rock_boulder_cracked](https://polyhaven.com/a/rock_boulder_cracked) | Dimitrios Savva (photography), Dario Barresi (processing) | CC0 1.0 | 1.39 m (Poly Haven) |
| `knit.png`, `knit-n.png` | ambientCG [Fabric019](https://ambientcg.com/a/Fabric019) | Lennart Demes / ambientCG | CC0 1.0 | about 0.2 m (estimated: 3 mm stitches; a grey photograph, written in RGB) |
| `denim.png`, `denim-n.png` | ambientCG [Fabric069](https://ambientcg.com/a/Fabric069) | Lennart Demes / ambientCG | CC0 1.0 | about 0.25 m (estimated) |

## The crowd's faces: `faces.png`

Drawn for Bikar by `Tools/textures/make_faces.py` (plain Python, nothing taken from anywhere else): four faces of
256 px in a 512 px square (at rest, smiling, heavier brows with a shaved beard's shadow, and shouting), every one laid
out the same, so `Tools/models/people.py` maps each of the crowd's heads onto it (the material `skin-face`). Its colours
multiply the person's own skin, so one picture suits every complexion; where its alpha is under 1 it is also a colour of
its own (the whites of the eyes, the irises, teeth), which the crowd's shader shows whatever the skin. No normal map.

## The crowd's clothes: `crowd-prints.png`

Drawn for Bikar by `Tools/textures/make_crowd_prints.py` (plain Python, nothing taken from anywhere else): twelve squares of
128 px in a 512 px picture: a top's folds, collar and hem, eight prints of the eighties, and three pairs of trousers with
their seams, pockets and fades. Its colours multiply the clothes' own, and its alpha says what `faces.png`'s does. On
Spectacular and Ultra. No normal map.

## A jersey's cloth: `jersey-cloth.png`

Drawn for Bikar by `Tools/textures/make_jersey_cloth.py` (plain Python, nothing taken from anywhere else): a 512 px grey
picture of how a cycling jersey takes the light, its back pockets, seams, zip and folds, laid on the rider by coordinates
of its own (`Tools/models/rider.py`). It multiplies whatever design a rider wears, on Spectacular and Ultra. No normal map.

## The sky's cumulus: `sky-cumulus.png`

Drawn for Bikar by `Tools/textures/make_clouds.py` (Python with numpy, nothing taken from anywhere else): a third of the way
round the sky by 60 degrees up, 2,048 x 1,024 px, of clouds worked out as volumes with the light followed through them.
Its red, green and blue are numbers for the sky's shader (light from a high sun, light from the right, cover), not
colours. The two lower graphics levels read it at half the size. No normal map.

## The tumbleweed's twigs: `tumbleweed.png`

Drawn for Bikar by `Tools/textures/make_tumbleweed.py` (plain Python, nothing taken from anywhere else): a 512 px
tangle of thin dry twigs, cut out, for the curved patches `base:tumbleweed` is made of, with a strip of plain wood down
its left and right edges for the twigs that are modelled. Pale, so a copy's tint makes its straw. No normal map.

## Ground

The ground of Bikar's own worlds in photographs, by kind (Base/theme.json's `ground.kinds`, AGENTS.md "The ground in
photographs by kind"): three grasses, three forest floors, two earths, a road's shoulder in gravel and in dirt, two
sands and snow. Laid flat over the ground (rock and paving, the library's `rock`, `cliff` and `concrete`, are reused),
a copy every metre or two, so their normal maps are 256 px. Each is drawn as detail over the country's own colours, so
its own colour matters less than its grain. Base/theme.json sets the metres each copy is drawn at; the sizes below are
the photographs'. `ground-dirt` has had its broad light and dark bands evened out (`Tools/textures/make_ground.py`): they
drew stripes across the ground, copy after copy.

| Files | Source | Author | Licence | One copy covers |
|---|---|---|---|---|
| `ground-grass-lush.png`, `ground-grass-lush-n.png` | ambientCG [Grass004](https://ambientcg.com/a/Grass004) | Lennart Demes / ambientCG | CC0 1.0 | 1.4 m (ambientCG) |
| `ground-grass-dry.png`, `ground-grass-dry-n.png` | Poly Haven [grass_ground](https://polyhaven.com/a/grass_ground) | Charlotte Baglioni | CC0 1.0 | 2.51 m (Poly Haven) |
| `ground-grass-worn.png`, `ground-grass-worn-n.png` | ambientCG [Ground003](https://ambientcg.com/a/Ground003) | Lennart Demes / ambientCG | CC0 1.0 | about 2 m (estimated) |
| `ground-litter.png`, `ground-litter-n.png` | ambientCG [Ground023](https://ambientcg.com/a/Ground023) | Lennart Demes / ambientCG | CC0 1.0 | about 2 m (estimated: oak and beech leaves) |
| `ground-needles.png`, `ground-needles-n.png` | Poly Haven [forest_leaves_04](https://polyhaven.com/a/forest_leaves_04) | Rob Tuytel | CC0 1.0 | 1.5 m (Poly Haven) |
| `ground-moss.png`, `ground-moss-n.png` | ambientCG [Moss001](https://ambientcg.com/a/Moss001) | Lennart Demes / ambientCG | CC0 1.0 | 0.45 m (ambientCG) |
| `ground-soil.png`, `ground-soil-n.png` | Poly Haven [farm_soil](https://polyhaven.com/a/farm_soil) | Amal Kumar | CC0 1.0 | 2 m (Poly Haven) |
| `ground-soil-dry.png`, `ground-soil-dry-n.png` | Poly Haven [brown_mud_dry](https://polyhaven.com/a/brown_mud_dry) | Rob Tuytel | CC0 1.0 | 1.3 m (Poly Haven) |
| `ground-gravel.png`, `ground-gravel-n.png` | Poly Haven [sandy_gravel_02](https://polyhaven.com/a/sandy_gravel_02) | Dario Barresi | CC0 1.0 | 2.53 m (Poly Haven) |
| `ground-dirt.png`, `ground-dirt-n.png` | Poly Haven [rocky_trail_02](https://polyhaven.com/a/rocky_trail_02) | Amal Kumar | CC0 1.0 | 2 m (Poly Haven) |
| `ground-sand.png`, `ground-sand-n.png` | ambientCG [Ground080](https://ambientcg.com/a/Ground080) | Lennart Demes / ambientCG | CC0 1.0 | about 2 m (estimated: wind ripples) |
| `ground-sand-pebbly.png`, `ground-sand-pebbly-n.png` | Poly Haven [coast_sand_03](https://polyhaven.com/a/coast_sand_03) | Rob Tuytel | CC0 1.0 | 3 m (Poly Haven) |
| `ground-paving.png`, `ground-paving-n.png` | drawn by `Tools/textures/make_ground.py` from `concrete` above | Bikar | CC0 1.0 | 2.4 m: slabs in courses of 0.6 m |
| `ground-snow.png`, `ground-snow-n.png` | ambientCG [Snow002](https://ambientcg.com/a/Snow002) | Lennart Demes / ambientCG | CC0 1.0 | about 3 m (estimated) |

## What was changed

Each source's 1K colour JPG and its 1K DirectX normal JPG (ambientCG's `NormalDX`, Poly Haven's `nor_dx`) was resized
from 1,024 px to 512 px (or 256 px) and written as a PNG with `sips`; a grey one in RGB. Nothing was rotated, recoloured
or cropped; every source already ran the way above. The estimated sizes come from the pictures themselves: trowel
strokes, paint chips, rivets, stitches and the concrete's aggregate.

## The houses' atlas: `build-photos.png` and `build-photos-n.png`

One photograph for each building material the village houses are built of (docs/textures.md, "Houses"), laid out by
`Tools/textures/build_atlas.swift` from `Tools/textures/build-atlas.json`: 4 × 4 tiles of 256 px, each a 240 px repeat
with 8 px of the same picture wrapped round it, and the same for their DirectX normal maps. Four tiles are the surfaces
above (`brick`, `stone-wall` for rubble, `planks-weathered` for battens, `kerb` for screed); flint keeps its drawn
pattern. `Tools/textures/fetch_build_photos.sh` downloads the other eleven (checking each one's SHA-256):

| Material | Source | Author | Licence | One copy covers |
|---|---|---|---|---|
| ashlar | Poly Haven [stone_block_wall](https://polyhaven.com/a/stone_block_wall) | Amal Kumar | CC0 1.0 | 2.1 m |
| render | Poly Haven [red_plaster_weathered](https://polyhaven.com/a/red_plaster_weathered) | Amal Kumar | CC0 1.0 | 2 m |
| limewash | Poly Haven [plaster_grey_04](https://polyhaven.com/a/plaster_grey_04) | Rob Tuytel | CC0 1.0 | 1.5 m |
| weatherboard | ambientCG [WoodSiding009](https://ambientcg.com/a/WoodSiding009) | Lennart Demes / ambientCG | CC0 1.0 | about 2.1 m (estimated: seven boards a metre) |
| logs | Poly Haven [beam_wall_01](https://polyhaven.com/a/beam_wall_01) | Rob Tuytel | CC0 1.0 | 1 m (laid at 1.6 m, for logs a cabin's size) |
| adobe | Poly Haven [patterned_clay_plaster](https://polyhaven.com/a/patterned_clay_plaster) | Amal Kumar | CC0 1.0 | 2 m |
| pantile | ambientCG [RoofingTiles006](https://ambientcg.com/a/RoofingTiles006) | Lennart Demes / ambientCG | CC0 1.0 | 3.2 m |
| slate | Poly Haven [grey_roof_tiles_02](https://polyhaven.com/a/grey_roof_tiles_02) | Rob Tuytel | CC0 1.0 | 1.5 m (laid at 2.5 m, for full-size slates) |
| shingle | ambientCG [WoodSiding011](https://ambientcg.com/a/WoodSiding011) | Lennart Demes / ambientCG | CC0 1.0 | 1.4 m |
| stone-slab | Poly Haven [roof_slates_02](https://polyhaven.com/a/roof_slates_02) | Rob Tuytel | CC0 1.0 | 3 m (laid at 4.5 m, for heavier slabs) |
| plain-tile | Poly Haven [roof_tiles](https://polyhaven.com/a/roof_tiles) | Stephan Seeliger | CC0 1.0 | 2 m (laid at 3.5 m) |

**What was changed:** each source's 1K colour JPG and 1K DirectX normal JPG was shrunk to 240 px with Core Graphics and
wrapped into its tile. WoodSiding009 is 1,024 × 512 px, so it's repeated down itself once first, to make it square.
Nothing was rotated or recoloured. Where a copy is laid bigger than the source's size, Base/theme.json's `tile` says so.

## The windows and the shade under a bike

`window-wall.png` (1024 px: 16 by 16 windows in a wall of greys), `window-wall-lit.png` (512 px: the same windows' light
at night, on black) and `tyre-contact.png` (96 by 192 px: the shade under a bike, darkest at each tyre) are Bikar's own,
drawn in code and exported. The engine picks a house's lit windows by their place in the lit
picture (`RetroTextures.windowLitCells`), so a new one must light the same windows.

`rider-shadow.png` (256 px: the shadow a rider throws where the sun's own shadows aren't drawn, 2.4 m of the bike's length by
2 m up) is Bikar's own rider model seen from the side, drawn by `Tools/textures/make_rider_shadow.py`, and so is
`rider-shadow-low.png`, the same with the bike filled in, for a low sun's long shadow.

## The leaves: `leaves.png`

Bikar's own, made for Bikar: `Tools/textures/make_leaves.py` models the leaves, twigs and needles in Blender and draws them
from above (nothing downloaded). 1,024 × 1,024 px, four sprays: dense broadleaf, light and open, bush, a conifer's bough.
Red is how light each leaf is and alpha cuts it out; every `leaves` card shows a quarter of it, in the card's own colour.

## The grasses: `grasses.png`

Bikar's own, made for Bikar: `Tools/textures/make_grasses.py` draws every blade (nothing downloaded). 1,024 × 1,024 px, four
pictures standing on their bottom edge: low sward, tall hay in seed, a bunch grass, broad-leaved herbs. Red is how light
each blade is and alpha cuts it out; every `leaves-grass` card shows one of them, in the card's own colour.

## The sheep's wool: `wool.png`

Drawn for Bikar by `Tools/models/gen/animals_wool.py` (nothing taken from anywhere else): a fleece's locks, with its
normal map `wool-n.png`, for `base:sheep` and `base:sheep-black`.

## The sponsors' boards and the neon: `sponsor-boards.png`, `neon-signs.png`

Drawn for Bikar by `Tools/textures/make_boards.py` (nothing taken from anywhere else): eight boards (1,024 x 1,024 px) and
eight neon shop signs (512 x 1,024 px, on black), one above another, in lettering of its own. Every name on them is made up.
