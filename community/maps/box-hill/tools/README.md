# How Box Hill Circuit is made

Everything in this folder but `tools/` is the map. These scripts make it from open data, so anyone can make it again
or change it. Each script is plain Python 3 with numpy, Pillow, pyproj and tifffile.

1. **The roads.** `fetch_osm.py <work>` downloads from OpenStreetMap's Overpass API:
   - every highway in `51.235,-0.35,51.305,-0.25`, into `<work>/osm/roads.json`;
   - the land (woods, rivers, buildings, viewpoints and cafés), into `<work>/osm/land.json`;
   - the wood multipolygons, into `<work>/osm/woodrel.json`.

   `route.py <work>/osm/roads.json <work>/work/route.json` finds the lap through its waypoints on the circuit's own roads:
   - Zig Zag Road;
   - Boxhill Road;
   - the B2033 through Headley (Headley Common Road, Leech Lane, Mill Way);
   - the A24 south from Leatherhead past Mickleham to the Burford Bridge roundabout;
   - 300 m of Old London Road (B2209) to the foot of the climb.

   These are the roads in the Government Olympic Executive's 2010 route listing for the race (A24, Zig Zag Road,
   Boxhill Road, B2033, B2209).
2. **The ground.** `fetch_dem.py road <work>/work/route.json <work>/dem/road` downloads the Environment Agency's LIDAR
   Composite DTM at 1 m along the road. `fetch_dem.py area <work>/dem/area` downloads it at 2 m over the whole map. Both
   come from the Defra Data Services Platform's WCS, in British National Grid.
3. **The lap and the grid.** `make_map.py <work>` does the following:
   - draws the road as the app does (a centripetal Catmull-Rom through points every 5–10 m);
   - samples the LIDAR along it;
   - turns the profile into legs within 35 cm of the ground, with no leg steeper than 11%;
   - writes `heights.png`, an 8 m grid with the road's own height pressed into the cells beside it.
4. **The rest.** `make_scenery.py <work>` (with `BIKAR_REPO` set to a Bikar checkout, for the roadside scenes it
   borrows from Velora) writes the following:
   - `map.json`, with the country as an 800 m grid of regions, forest where OpenStreetMap's woods are, and the River Mole;
   - `theme.json`;
   - `props.json`: the viewpoint, the café stop, beeches and yews on the hanger, and Bikar's base cottages on the real
     buildings near the road;
   - `villages.json`: how Surrey builds, for those cottages and the ones the ride sets by the road: brick, flint, render
     and tile-hung walls under clay tiles;
   - `structures.json`: the Zig Zag's numbered bends;
   - `roadside.json` and `scenes/`.

5. **The woods.** `fill_woods.py <work>` fills OpenStreetMap's woods within 180 m of the road, and `trees.py` turns the
   woods' trees into Bikar's forest beeches and oaks at their own size, spaced for their crowns.

Then run `bikar map check .`, `bikar map preview . --card` and `bikar map pack .`.

Map data © OpenStreetMap contributors (ODbL). Contains Environment Agency information © Environment Agency and/or
database right, under the Open Government Licence v3.0.
