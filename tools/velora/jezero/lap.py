"""A route's ridden heights as the app works them out (MapLap: the legs stretched to the drawn lap, rounded to 10 m, and
closed by tilting the flat legs), from its route in Maps/velora/map.json. Plain Python.

    import lap
    L = lap.lap(route, data)      # route: map.json's; data: roads.island(map.json)
    lap.height(L, 1500.0)         # metres above the sea, 1.5 km into the lap
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import roads as R

def legs_of(route):
    return [R.leg_of(l) for l in route["legs"]]

def unit_of(route, data):
    return [R.unit_of(data, p, 5) for p in route["points"]]

def lap(route, data):
    """(target length, [(start, metres, grade)] after MapLap's stretch and close, start height)."""
    legs = legs_of(route)
    drawn = R.spline_length(unit_of(route, data)) * data["size"]
    target = round(drawn / 10) * 10
    total = sum(l[0] for l in legs)
    legs = [[l[0] * target / total, l[1], l[2]] for l in legs]
    rise = sum(l[1] / 100 * l[0] for l in legs)
    flats = [i for i, l in enumerate(legs) if abs(l[1]) < 1.5 and l[2] == "road"]
    flat = sum(legs[i][0] for i in flats)
    if flat > 0:
        for i in flats: legs[i][1] += -rise / flat * 100
    out, s = [], 0.0
    for l in legs:
        out.append((s, l[0], l[1])); s += l[0]
    return target, out, float(route["startHeight"])

def height(laps, s):
    target, legs, h0 = laps
    h = h0
    for a, m, g in legs:
        if s <= a: break
        h += g / 100 * min(m, s - a)
    return h
