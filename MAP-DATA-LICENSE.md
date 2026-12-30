# Map data licence

Bikar's code is under the [Apache License 2.0](LICENSE). Some of its map data comes from OpenStreetMap, whose licence
asks that databases made from it stay open under the same terms, so that data is licensed separately.

## OpenStreetMap-derived data: ODbL 1.0

These files are databases derived from OpenStreetMap and are made available under the
[Open Database License (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Any rights in individual contents of
the database are licensed under the [Database Contents License](https://opendatacommons.org/licenses/dbcl/1-0/).

- `Cities/London/` (`london.json`, `london-detail.json` and the rest of the folder)
- `Cities/Richmond/` (`richmond.json` and the rest of the folder)
- `Maps/london/` and `Maps/richmond/`: the maps' own files made from that data
- `community/maps/box-hill/` and `community/maps/cheddar-gorge/`, and the same maps packed in `ExampleMaps/`
- Map files exported from them (`bikar map export london`, `bikar map export richmond`), which carry
  `"license": "ODbL-1.0"` and their credits

Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright).

If you publish a database made from these files, it must be under the ODbL too, with the same credit. Images and
rides made with the maps (screenshots, videos, recorded rides) are "produced works": they only need the credit.

The same files also hold heights and trees from public sector sources, used under the
[Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/):

- Contains public sector information licensed under the Open Government Licence v3.0: Environment Agency LIDAR (ground
  heights and tree canopy) and Greater London Authority tree data.
  Box Hill's and Cheddar Gorge's heights are Environment Agency LIDAR too.
  © Environment Agency copyright and/or database right.
- Produced using Copernicus data and information funded by the European Union: EU-DEM heights.

Cheddar Gorge's heights beyond the LIDAR are from [Terrain Tiles](https://registry.opendata.aws/terrain-tiles/) (AWS Open
Data), whose sources ask for [their own credits](https://github.com/tilezen/joerd/blob/master/docs/attribution.md).

## Everything else

- The Velora island and its maps (`Maps/velora/`) and the workouts are made by the Bikar authors and are under the
  Apache License 2.0, like the code. The ground of Velora's Mars is from a public domain elevation model of Jezero crater
  (USGS Astrogeology, Mars 2020 CTX DEM mosaic).
- The example maps Inferno Run and The Blocklands are under CC BY 4.0, as their `map.json` files say.
- Most of the 3D models and some of the textures are made by the Bikar authors, under the Apache License 2.0. The rest are
  adapted from others' work under CC BY 4.0, CC BY 3.0 or CC0: [NOTICE](NOTICE) credits each model, and
  `Base/textures/CREDITS.md` each texture.

## Credits in the app

The app shows these credits under **Settings > Credits**, and a map's own `credits` line wherever that map is chosen.
Keep both when you change or fork the app.
