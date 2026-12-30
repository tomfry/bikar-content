"""The data areas the London tools build: the city box (`london`) and areas of their own for courses too far from it
to share it. Richmond Park is 10 km south-west of the city box; stretching that box over it would bloat london.json,
the city's map image and its street list with the miles between, so it has its own origin, box, city file, street
detail and map image.

Every tool works on one area at a time: `--area <name>` on its command line (taken out of sys.argv here), or
BIKAR_AREA in the environment; London if neither. course.py takes the area from the course.

What's shared between areas: the LIDAR tiles (cache/lidar, on the Ordnance Survey grid), the GLA's tree list
(cache/gla-trees-2025.csv) and detail.py's Overpass tiles (cache/detail-*.json, on a fixed grid of degrees). What
each area has of its own: its OpenStreetMap layers and everything worked out from them, in its `cache` folder."""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))      # the content repository (Bikar's Content/)
SHARED = os.path.join(HERE, 'cache')
sys.path.insert(0, os.path.dirname(HERE))
import mapjson  # noqa: E402  (tools/mapjson.py: the packs' map.json, read and written as Bikar writes them)

AREAS = {
    'london': {
        'name': 'London',
        # Metres east and south of this point (the flat-earth step: 110,574 m a degree of latitude, 111,320 x cos(lat)
        # of longitude), as the pack's world.geo and RideTrack's MapGeo have it.
        'origin': (51.4950, -0.1330),
        'city': 'Cities/London/london.json',
        'detail': 'Cities/London/london-detail.json',
        'image': 'Maps/london/chart.jpg',
        'map': 'Maps/london/map.json',  # the pack: its box, its landmarks, the Thames and the courses (map.json's routes)
        'cache': 'cache',
        # `first`: the courses the city file's base layer was built round (its own route, the London Loop, and the
        # Clapham Common Loop). `later`: those traced with course.py, whose corridors refine.py fills from the fabric
        # tiles.
        'first': ['clapham'],
        'later': ['hydepark', 'regents', 'city'],
    },
    'richmond': {
        'name': 'Richmond Park',
        'origin': (51.4440, -0.2750),
        'city': 'Cities/Richmond/richmond.json',
        'detail': 'Cities/Richmond/richmond-detail.json',
        'image': 'Maps/richmond/chart.jpg',
        'map': 'Maps/richmond/map.json',
        'cache': 'cache/richmond',
        'first': [],
        'later': ['richmond'],
    },
}


def _pick():
    name = os.environ.get('BIKAR_AREA', 'london')
    for i, a in enumerate(sys.argv):
        if a == '--area' and i + 1 < len(sys.argv):
            name = sys.argv[i + 1]
            del sys.argv[i:i + 2]
            break
        if a.startswith('--area='):
            name = a.split('=', 1)[1]
            del sys.argv[i]
            break
    if name not in AREAS:
        sys.exit(f'no area called {name!r} (areas: {", ".join(AREAS)})')
    return name


NAME = _pick()


def select(name):
    """Switches to another area (course.py, before it reads anything)."""
    global NAME
    if name not in AREAS:
        sys.exit(f'no area called {name!r}')
    NAME = name
    os.environ['BIKAR_AREA'] = name


def get(key, area=None):
    return AREAS[area or NAME][key]


def path(key, area=None):
    """An area's file (city, detail, image, map) as an absolute path."""
    return os.path.join(ROOT, get(key, area))


def cache(area=None):
    """The area's own cache folder (created on first use)."""
    d = os.path.join(HERE, get('cache', area))
    os.makedirs(d, exist_ok=True)
    return d


def origin(area=None):
    return get('origin', area)


def routes(area=None):
    """The area's courses as its map.json has them, by id: each a line in metres (the map's own points, as the app
    reads them)."""
    J = mapjson.load(path('map', area))
    return {r['id']: [tuple(p) for p in r['points']] for r in J['routes']}


def metres(lat, lon, area=None):
    """A latitude and longitude in the area's metres, exactly as the app works them out (MapFile.Geo.metres)."""
    return mapjson.metres_on_earth(origin(area), lat, lon)


if __name__ == '__main__':
    # python3 tools/london/areas.py [--area richmond] <lat> <lon>: a place in the area's metres, for map.json (a
    # landmark's `at`, world.landmarks).
    if len(sys.argv) != 3:
        sys.exit('usage: python3 tools/london/areas.py [--area richmond] <latitude> <longitude>')
    x, y = metres(float(sys.argv[1]), float(sys.argv[2]))
    print(f'{NAME}: [{mapjson.number(x)}, {mapjson.number(y)}]')
