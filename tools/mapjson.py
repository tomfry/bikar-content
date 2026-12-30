"""A map's map.json, read and written as Bikar writes it (BikarCore's `JSONValue.prettyData`): keys sorted, two spaces an
indent, short lists of numbers (a point, a box's origin) on one line, numbers as ECMAScript writes them, strings with
only the escapes JSON needs. Read a file and write it again and it's the same, byte for byte, so a tool that changes
one route leaves every other line as it was.

The built-in maps' map.json (Maps/<pack>/map.json) are their source: the London and Velora tools change them here, in
place, keeping every field they don't write.

    import mapjson
    J = mapjson.load(path)
    mapjson.route(J, 'hydepark')['legs'] = [...]
    mapjson.save(path, J)

Plain python3, nothing to install."""
import json, math, os

PACKS = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'Maps')


def pack(name):
    """A built-in pack's map.json (Maps/<name>/map.json) as a path."""
    return os.path.normpath(os.path.join(PACKS, name, 'map.json'))


def load(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def save(path, value):
    """Writes `value` as Bikar writes a map.json, and says whether the file changed."""
    data = dumps(value).encode('utf-8')
    old = open(path, 'rb').read() if os.path.exists(path) else None
    if old == data:
        return False
    tmp = path + '.tmp'
    with open(tmp, 'wb') as f:
        f.write(data)
    os.replace(tmp, path)
    return True


def route(J, rid):
    """The route with this id in a map.json."""
    for r in J['routes']:
        if r['id'] == rid:
            return r
    raise KeyError(f'no route {rid!r} in this map')


# ---------------------------------------------------------------- writing

def number(x):
    """A number as ECMAScript's Number.prototype.toString writes it (RFC 8785): the shortest digits that read back as
    the same double, whole numbers without a decimal point, exponents only below 1e-6 or from 1e21."""
    x = float(x)
    if not math.isfinite(x):
        raise ValueError('map files never hold NaN or infinities')
    if x == 0:
        return '0'
    if x == math.floor(x) and abs(x) < 1e15:
        return str(int(x))
    text = repr(abs(x))
    exponent = 0
    if 'e' in text:
        text, e = text.split('e')
        exponent = int(e)
    whole, _, frac = text.partition('.')
    digits = whole + frac
    n = len(whole) + exponent          # the value is 0.d1d2... x 10^n
    while digits.startswith('0'):
        digits = digits[1:]
        n -= 1
    digits = digits.rstrip('0')
    k = len(digits)
    if k <= n <= 21:
        out = digits + '0' * (n - k)
    elif 0 < n <= 21:
        out = digits[:n] + '.' + digits[n:]
    elif -6 < n <= 0:
        out = '0.' + '0' * (-n) + digits
    else:
        e = n - 1
        es = f'-{-e}' if e < 0 else f'+{e}'
        out = (digits if k == 1 else digits[0] + '.' + digits[1:]) + 'e' + es
    return '-' + out if x < 0 else out


_ESCAPES = {'"': '\\"', '\\': '\\\\', '\b': '\\b', '\t': '\\t', '\n': '\\n', '\f': '\\f', '\r': '\\r'}


def string(s):
    out = ['"']
    for c in s:
        if c in _ESCAPES:
            out.append(_ESCAPES[c])
        elif ord(c) < 0x20:
            out.append(f'\\u{ord(c):04x}')
        else:
            out.append(c)
    out.append('"')
    return ''.join(out)


def _keys(o):
    # Sorted by UTF-16 code units, as Swift sorts them.
    return sorted(o, key=lambda k: k.encode('utf-16-be'))


def _is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _canonical(v):
    if v is None:
        return 'null'
    if v is True:
        return 'true'
    if v is False:
        return 'false'
    if _is_number(v):
        return number(v)
    if isinstance(v, str):
        return string(v)
    if isinstance(v, (list, tuple)):
        return '[' + ','.join(_canonical(x) for x in v) + ']'
    if isinstance(v, dict):
        return '{' + ','.join(string(k) + ':' + _canonical(v[k]) for k in _keys(v)) + '}'
    raise TypeError(f'not a JSON value: {v!r}')


def _pretty(v, indent, out):
    if isinstance(v, (list, tuple)) and v and not (len(v) <= 4 and all(_is_number(x) for x in v)):
        out.append('[')
        for k, x in enumerate(v):
            if k:
                out.append(',')
            out.append('\n' + '  ' * (indent + 1))
            _pretty(x, indent + 1, out)
        out.append('\n' + '  ' * indent + ']')
    elif isinstance(v, dict) and v:
        out.append('{')
        for k, key in enumerate(_keys(v)):
            if k:
                out.append(',')
            out.append('\n' + '  ' * (indent + 1) + string(key) + ': ')
            _pretty(v[key], indent + 1, out)
        out.append('\n' + '  ' * indent + '}')
    else:
        out.append(_canonical(v))


def dumps(value):
    out = []
    _pretty(value, 0, out)
    out.append('\n')
    return ''.join(out)


# ---------------------------------------------------------------- places

def metres_on_earth(origin, lat, lon):
    """A latitude and longitude as metres east and south of `origin` (world.geo's): the flat-earth step Bikar uses
    (110,574 m a degree of latitude, 111,320 x cos(latitude) of longitude), worked as BikarCore works it
    (MapFile.Geo.metres), operation for operation, so the same place gives the same metres to the bit."""
    lat0, lon0 = origin
    return ((lon - lon0) * math.cos(lat0 * math.pi / 180) * 111320, (lat0 - lat) * 110574)


def _round(x):
    # Swift's rounded(): to the nearest, halves away from zero.
    a = abs(x)
    f = math.floor(a)
    r = f + 1 if a - f >= 0.5 else f
    return math.copysign(r, x)


def _component(u, o, size):
    back = lambda m: (m - o) / size
    m0 = u * size + o
    scale = 1.0
    for _ in range(10):
        r = _round(m0 * scale) / scale
        if back(r) == u:
            return r, True
        scale *= 10
    if back(m0) == u:
        return m0, True
    up = down = m0
    for _ in range(64):
        up = math.nextafter(up, math.inf)
        down = math.nextafter(down, -math.inf)
        if back(up) == u:
            return up, True
        if back(down) == u:
            return down, True
    return m0, False


def from_unit(u, box):
    """A point given as a fraction of a map's `box` (0 to 1 across its side, from its north-west corner) in the box's
    metres, as map.json writes it: the shortest decimals that read back to exactly that fraction."""
    (ox, oy), size = box['origin'], box['size']
    return [_component(u[0], ox, size)[0], _component(u[1], oy, size)[0]]


def point(p, box):
    """A point as map.json writes it, in a map's `box` ({"origin": [x, y], "size": s}): the shortest decimals that the
    app reads back to exactly the same place in the box (BikarCore's Box.metres(exactly:)), so a file reads well and
    a course written again lands where it was, to the bit."""
    (ox, oy), size = box['origin'], box['size']
    ux, uy = (p[0] - ox) / size, (p[1] - oy) / size
    return [_component(ux, ox, size)[0], _component(uy, oy, size)[0]]


if __name__ == '__main__':
    # python3 tools/mapjson.py [--write] [map.json ...]: says whether each file reads and writes back byte for byte (the
    # packs' by default); --write lays out those that don't (a hand edit's), as Bikar writes them.
    import sys
    write = '--write' in sys.argv
    paths = [a for a in sys.argv[1:] if a != '--write'] or [pack(p) for p in ('velora', 'london', 'richmond')]
    bad = 0
    for p in paths:
        same = open(p, 'rb').read() == dumps(load(p)).encode('utf-8')
        if not same and write:
            save(p, load(p))
            print(f'{os.path.relpath(p)}: laid out as Bikar writes it')
            continue
        bad += not same
        print(f'{os.path.relpath(p)}: {"writes back byte for byte" if same else "DOES NOT write back the same (--write lays it out)"}')
    sys.exit(1 if bad else 0)
