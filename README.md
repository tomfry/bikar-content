# Bikar's content

What [Bikar](https://www.bikar.app) draws and rides: its own models and textures, its built-in maps, the cities' data,
and the community maps. Nothing here is code the app runs: it's data, read by Bikar's engine (BikarEngine) and its
map format (BikarCore), and checked as it's read.

Bikar takes this repository in as the submodule `Content/` (`git submodule update --init` in a Bikar checkout).

| Folder | What it is | In the app |
|---|---|---|
| `Base/` | Bikar's own models (OBJ, in folders by kind, with their lighter and detailed versions, beside the USDZ files Blender writes for the authored ones; of those the app reads only the rider's), textures, `materials.json` and its books: theme, country, forests, houses, crowds, flocks, herds, outfits. A map places them as `base:<name>`. | `Base/` |
| `Maps/` | The built-in maps (Velora, London, Richmond Park), each a map folder as AGENTS.md in Bikar describes, and `maps.json`, the index of packs, calendar and worlds. Each pack's `map.json` is its source: its world and its routes are written there and nowhere else. | `Maps/` |
| `Cities/` | The cities' data: streets, buildings, bridges, parks, water and trees for London and Richmond Park. | loose at the top |
| `tools/` | The scripts that make the built-in maps: `tools/london` (the courses, the cities' data, the street detail, the map pictures), `tools/velora` (the island's roads, routes and coastline, the Col du Géant's line, the starship) and `tools/velora/jezero` (Mars: Jezero crater's real ground, roads and courses), and `tools/mapjson.py`, which reads and writes a pack's `map.json` as Bikar writes it. | — |
| `community/maps/` | The community maps' folders (Box Hill, Cheddar Gorge, Inferno Run, The Blocklands), with the scripts that made them in each one's `tools/`. | — |
| `ExampleMaps/` | The community maps Bikar carries, packed as `.bikarwad` (each exactly its folder in `community/maps/`). | loose at the top |

## Bikar's own maps: how they're made

A built-in pack's `map.json` is the map: the app reads it, `bikar map check` checks it, and the tools below change it
in place, keeping every field and route they don't write, and writing the file as Bikar does (keys sorted, two spaces
an indent), so a run that changes nothing leaves it byte for byte as it was. Riders race by each route's `id`, its
`index` and its lap's physics hash: a change to a route's legs, forks, winds or banners is a change to its race, so
check `bikar maps` before and after (Bikar's `BuiltInPacksTests` holds every route's hash).

Run the tools from this repository's root (`Content/` in a Bikar checkout):

- **London and Richmond Park** (`tools/london`, `areas.py` for the two areas): `course.py <id> [--write]` traces a
  course along OpenStreetMap's streets and writes it into `Maps/<area>/map.json` (its points, legs from the
  Environment Agency's LIDAR, and its street names); `course.py relegs <id> --write` measures an existing course's legs
  again; `river.py` carries the Thames on (`world.rivers`); `fetch.py`, `refine.py`, `detail.py`, `canopy.py` and
  `heights.py` build the cities' data in `Cities/`; `shop_names.py` gives the chains and brands on its shop fronts
  made-up names; `billboards.py` and `postcodes.py` write the packs' books, and `Fabric.swift` the map pictures.
  `refine.py` also puts in the plain blocks behind the streets (made by `backdrop.py`) and the sites OpenStreetMap
  doesn't have (`additions.json`); its `--steps` runs only the steps you name. `detail.py` puts in those sites' walls
  and hedges; its `--clear`, which works offline, does only that and moves mapped walls, fences and hedges off the
  streets.
  `python3 tools/london/areas.py <lat> <lon>` gives a place in the map's metres (a landmark's `at` in
  `world.landmarks`). The numerical tools need their environment:
  `python3 -m venv tools/london/.venv && tools/london/.venv/bin/pip install -r tools/london/requirements.txt`. Their
  downloads go in `tools/london/cache` (not committed; it's shared by every area and by Cheddar Gorge's `lidar.py`).
- **Velora** (`tools/velora`): `natural/natural.py build <work> --write` builds the island (docs/velora-terrain.md
  in the app's repository): its ground, coasts, lakes and islands, its roads laid over the ground, and every course,
  into `Maps/velora` (`heights.png`, `map.json`, `structures.json`), its choices in `natural/design.py`;
  `natural/wildlife.py` places the animals along the roads. `roads.py` is the route builder it uses; `geant.py` gives
  the Col du Géant its lines and heights, after Alpe d'Huez's; `preview.py` draws the island from its map.json;
  `starship_launch.py` writes the starship on its pad, in the parts its launch in `life.json` moves
  (`Maps/velora/models/starship-launch.obj`).
- **Mars** (`tools/velora/jezero`, plain Python): Jezero crater from the USGS's 20 m elevation model, which isn't in
  the repository (`dem.py` says where to fetch it). `network.py` lays Mars's roads on the real ground, `apply.py` puts
  them, its regions, coast and courses into the pack, `bake.py` lays the ground into `Maps/velora/heights.png`,
  `base.py` builds the base, and `lap.py` works out a route's ridden heights as the app does, to check against. (The
  crowds' buggy is made in the app's repository, by `Tools/models/gen/vehicles.py`.)
- **Streets** (`tools/streets`): the shop fronts and windows the villages and towns wear (`shopfronts.py`, `windows.py`,
  `windows_town.py`). They need the same environment, and the shop fronts' lettering needs a Mac's fonts.
- Anything else in a pack (its landmarks, its world's fields, a route's blurb or winds) is edited in `map.json` itself.
  Check every change with `bikar map check Maps/<pack>`.

## Adding a map

Make it as Bikar's `AGENTS.md` says, check it with `bikar map check`, and open a pull request adding its folder under
`community/maps/`. A maintainer or a curator rides it, signs it and lists it in the gallery.

How to contribute anything else, and how to report a security problem privately, is in Bikar's
[CONTRIBUTING.md](https://github.com/tomfry/bikar/blob/main/CONTRIBUTING.md) and
[SECURITY.md](https://github.com/tomfry/bikar/blob/main/SECURITY.md).

## Licences

- Map data from OpenStreetMap (London's and Richmond Park's, and every community map made from it) is © OpenStreetMap
  contributors, under the Open Database License: `MAP-DATA-LICENSE.md`.
- A community map's own licence and credits are in its `map.json` (`license`, `credits`).
- The pictures on Piccadilly's video boards (`Maps/london/textures/board-1.png` to `board-4.png`) are Bikar's own.
- The textures' sources and authors are in `Base/textures/CREDITS.md`, the maps' own pictures in `Maps/CREDITS.md`, and
  the models and data made by others in `NOTICE`.
- Everything else is under Bikar's licence, Apache 2.0 (`LICENSE`).
