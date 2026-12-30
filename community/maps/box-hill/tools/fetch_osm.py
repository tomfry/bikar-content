"""Box Hill Circuit: download what the map is made from in OpenStreetMap, through the Overpass API.

  python3 fetch_osm.py <work-dir>     writes <work-dir>/osm/roads.json, land.json and woodrel.json

Map data © OpenStreetMap contributors (ODbL).
"""
import os, sys, time, urllib.parse, urllib.request

BBOX = "51.235,-0.35,51.305,-0.25"
QUERIES = {
    "roads.json": f'[out:json][timeout:90];(way["highway"]({BBOX}););out body;>;out skel qt;',
    "land.json": (f'[out:json][timeout:90];(way["waterway"="river"]({BBOX});way["natural"="water"]({BBOX});'
                  f'way["landuse"~"forest|meadow|grass|farmland|residential"]({BBOX});way["natural"~"wood|grassland|heath|scrub"]({BBOX});'
                  f'way["building"](51.24,-0.335,51.29,-0.26);node["tourism"="viewpoint"]({BBOX});'
                  f'node["amenity"~"cafe|pub"]({BBOX});way["amenity"~"cafe|pub"]({BBOX}););out body;>;out skel qt;'),
    "woodrel.json": f'[out:json][timeout:120];(relation["natural"~"wood|scrub"]({BBOX});relation["landuse"="forest"]({BBOX}););out geom;',
}
SERVERS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]
out = os.path.join(sys.argv[1], "osm")
os.makedirs(out, exist_ok=True)
for name, q in QUERIES.items():
    for attempt in range(6):
        url = SERVERS[attempt % len(SERVERS)]
        data = urllib.parse.urlencode({"data": q}).encode()
        try:
            body = urllib.request.urlopen(urllib.request.Request(url, data=data, headers={"User-Agent": "map-maker/1.0"}), timeout=180).read()
            if body.lstrip().startswith(b"{"):
                open(os.path.join(out, name), "wb").write(body); print(name, len(body), "bytes"); break
        except Exception as ex:
            print("retry", name, ex)
        time.sleep(10 * (attempt + 1))
    else:
        raise SystemExit("couldn't download " + name)
