#!/usr/bin/env python3
"""The windows of a city's plain blocks: eight kinds of storey, eight bays of each, on one sheet a wall.

    python3 tools/streets/windows.py [london]     # needs Pillow

Writes Maps/london/textures/windows-brick.png and windows-stone.png (1,024 px, eight bays by eight storeys as you'd see
them from the street) and windows-lit.png (512 px: the rooms of both with the lights on, black round them), and puts them into
the map's city-kit.json as its facades `windows-brick` and `windows-stone`: which rows have which kind of window
(`kinds`), and where the glass and the painted frames are (`parts`).

The wall round the windows is drawn in greys, for a building's own colour to go over; no two of a row's rooms are
dressed the same. Each bay is 2.6 m by 3.3 m, drawn at 160 px a metre and brought down."""
import json, math, os, random, re, sys
from PIL import Image, ImageDraw

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
W, H, K, N, CELL = 2.6, 3.3, 160, 8, 128
CREAM, INK = '#f1ead8', '#26282c'

def rgb(c): return tuple(int(c[i:i+2], 16) for i in (1, 3, 5)) if isinstance(c, str) else tuple(int(v) for v in c)
def shade(c, k): return tuple(max(0, min(255, int(v*k))) for v in rgb(c))
def mix(a, b, t): return tuple(int(x+(y-x)*t) for x, y in zip(rgb(a), rgb(b)))
def grey(v): return tuple([max(0, min(255, int(v*255)))]*3)

# ---- the kinds: the rows they're on, their openings (left, top, right, bottom, in metres), the round head's height, the
# glazing bars across and up each, the frame's colour
SASH, SILL = (.72, .62, 1.88, 2.50), .14
KINDS = {
    'sash':   dict(rows=[0, 1], open=[SASH], arch=0, bars=(1, 3), frame=CREAM),
    'arched': dict(rows=[2], open=[(.72, .46, 1.88, 2.50)], arch=.58, bars=(1, 3), frame=CREAM),
    'paired': dict(rows=[3], open=[(.36, .62, 1.20, 2.50), (1.40, .62, 2.24, 2.50)], arch=0, bars=(0, 1), frame=CREAM),
    'tall':   dict(rows=[4], open=[(.68, .52, 1.92, 3.06)], arch=0, bars=(1, 3), frame=CREAM),
    'small':  dict(rows=[5], open=[(.76, .72, 1.84, 2.02)], arch=0, bars=(1, 1), frame=CREAM),
    'wide':   dict(rows=[6], open=[(.32, .58, .82, 2.48), (.96, .58, 1.64, 2.48), (1.78, .58, 2.28, 2.48)], arch=0, bars=(0, 1), frame=CREAM),
    'works':  dict(rows=[7], open=[(.30, .52, 2.30, 2.74)], arch=.24, bars=(4, 4), frame='#2f3a3a')}

class Sheet:
    def __init__(s, fill): s.im = Image.new('RGB', (int(W*K*N), int(H*K*N)), rgb(fill)); s.d = ImageDraw.Draw(s.im); s.x = s.y = 0
    def at(s, i, j): s.x, s.y = i*W, j*H; return s
    def box(s, x0, y0, x1, y1, c):
        if x1 > x0 and y1 > y0: s.d.rectangle([(s.x+x0)*K, (s.y+y0)*K, (s.x+x1)*K-1, (s.y+y1)*K-1], fill=rgb(c))
    def oval(s, x, y, rx, ry, c): s.d.ellipse([(s.x+x-rx)*K, (s.y+y-ry)*K, (s.x+x+rx)*K, (s.y+y+ry)*K], fill=rgb(c))
    def poly(s, c, *q): s.d.polygon([((s.x+x)*K, (s.y+y)*K) for x, y in q], fill=rgb(c))
    def line(s, c, w, *q): s.d.line([((s.x+x)*K, (s.y+y)*K) for x, y in q], fill=rgb(c), width=max(1, int(w*K)))

# ---- the wall
def bricks(s, R):
    rows, across = 30, 10
    h, w = H/rows, W/across
    for j in range(N):
        for r in range(rows):
            off = w/2 if r % 2 else 0
            tones = [R.choice((.93, .97, 1.0, .90, .95, .86, .99)) for _ in range(across*N)]
            for q in range(across*N+1): s.at(0, j).box(q*w-off, r*h, q*w-off+w-.012, r*h+h-.014, grey(tones[q % (across*N)]))

def blocks(s, R):
    rows, across = 8, 4
    h, w = H/rows, W/across
    for j in range(N):
        for r in range(rows):
            off = w/2 if r % 2 else 0
            tones = [R.choice((.89, .93, .98, .95, .91, .94)) for _ in range(across*N)]
            for q in range(across*N+1):
                g = tones[q % (across*N)]; s.at(0, j).box(q*w-off, r*h, q*w-off+w-.014, r*h+h-.016, grey(g)); s.box(q*w-off, r*h, q*w-off+w-.014, r*h+.012, grey(min(1, g+.05)))

def storeys(s, stone):
    """What tells one storey from the next far off, on the sash windows' two rows: a string course between each pair of
    storeys, and a panel under each upper window."""
    for i in range(N):
        s.at(i, 0); s.box(0, 0, W, .05, grey(.62)); s.box(0, .05, W, .27, grey(1)); s.box(0, .27, W, .36, grey(.55))
        s.box(.60, 2.78, 2.00, 3.24, grey(.60)); s.box(.64, 2.83, 1.96, 3.24, grey(.98 if stone else .90))
        if stone: s.at(i, 1); s.box(0, 3.10, W, 3.14, grey(.66)); s.box(0, 3.14, W, 3.30, grey(.97))

# ---- a room behind a pane, by day and with its lights on
GLASS = ['#5f93b8', '#4c80a8', '#6fa2c0', '#416f94', '#7ba8b8', '#557f9c', '#86aebc']
DRAPES = ['#efe4cb', '#d8c08e', '#b8604c', '#7f9cab', '#f4efe2', '#7d8f6a', '#a8485a', '#4f6a8c', '#c98a4a']
LIGHTS = ['#ffd08a', '#ffbc66', '#ffe2ac', '#ffb060', '#fff0d0', '#ffc670', '#ffe6b8']

class Room:
    """What one bay's room has in its windows: drawn alike by day (`d`) and lit (`n`)."""
    def __init__(r, R, i, kind):
        r.R, r.glass, r.kind = R, GLASS[(i*3+R.randrange(2)) % len(GLASS)], kind
        r.lit = R.random() < (.55 if kind == 'works' else .4)
        r.light = R.choice(LIGHTS); r.bright = R.uniform(.55, 1)
        if R.random() < .06: r.light, r.bright = R.choice((('#7fb4ff', .55), ('#ff8fd0', .8)))       # a television; a pink lamp
        r.dress = 'desks' if kind == 'works' and R.random() < .7 else R.choice(('drapes', 'drapes', 'blind', 'blind', 'nets', 'slats', 'shutters', 'bare', 'half'))
        r.colour = R.choice(DRAPES); r.down = R.uniform(.18, .62); r.extra = R.choice(('plant', 'lamp', 'books', 'vase', 'cat', None, None, None, 'person', 'picture'))
        r.roofs = [R.uniform(.44, .66) for _ in range(5)]

    def paint(r, day, night, x0, y0, x1, y1):
        w, h = x1-x0, y1-y0; dark = '#14222f'
        def both(c, f):                              # a thing in the room: its colour by day, and by the lamp
            f(day, mix(c, dark, .10))
            if r.lit: f(night, tuple(a*b/255*r.bright for a, b in zip(rgb(c), rgb(r.light))))
        strips = 20
        for k in range(strips):
            t = k/(strips-1); a, b = y0+h*k/strips, y0+h*(k+1)/strips
            day.box(x0, a, x1, b, mix(r.glass, dark, min(1, .12+t*.95)))
            if r.lit: night.box(x0, a, x1, b, shade(r.light, r.bright*(1-.5*t)))
        # The roofs across the street in the glass: darker below a broken line, each window another piece of it.
        for k, q in enumerate(r.roofs): day.box(x0+w*k/5, y0+h*q, x0+w*(k+1)/5, y1, mix(mix(r.glass, dark, .72), '#6a5a58', .12+.06*(k % 2)))
        e = r.extra; m = x0+w*(.32 if len(r.roofs) % 2 else .6)
        if e == 'picture': both('#c9a062', lambda s, c: s.box(x0+w*.55, y0+h*.36, x0+w*.86, y0+h*.60, c)); both('#7f9f8a', lambda s, c: s.box(x0+w*.60, y0+h*.39, x0+w*.81, y0+h*.57, c))
        if e == 'books':
            for k in range(9): both(r.R.choice(DRAPES), lambda s, c, k=k: s.box(x0+w*(.1+.09*k), y1-h*.42, x0+w*(.17+.09*k), y1-h*.24, c))
            both('#8a5c36', lambda s, c: s.box(x0+w*.06, y1-h*.24, x1-w*.06, y1-h*.21, c))
        if e == 'person': both('#3a3f58', lambda s, c: s.box(m-.15, y1-.62, m+.15, y1, c)); both('#d8a27c', lambda s, c: s.oval(m, y1-.74, .085, .11, c))
        if e == 'lamp': both('#fff0c0', lambda s, c: s.poly(c, (m-.10, y1-.62), (m+.10, y1-.62), (m+.17, y1-.36), (m-.17, y1-.36))); both('#b08a50', lambda s, c: s.box(m-.02, y1-.36, m+.02, y1-.1, c))
        if r.dress == 'desks':
            for k in range(4): both('#e9efe8', lambda s, c, k=k: s.box(x0+w*(.06+.25*k), y0+h*.10, x0+w*(.24+.25*k), y0+h*.125, c))
            both('#5c4a3c', lambda s, c: s.box(x0, y1-h*.30, x1, y1-h*.26, c))
            for k in range(3): both(('#c9b48a', '#8fa6b0', '#b8604c')[k], lambda s, c, k=k: s.box(x0+w*(.10+.32*k), y1-h*.42, x0+w*(.24+.32*k), y1-h*.30, c))
        c0 = r.colour
        if r.dress == 'nets':
            both('#eef0ee', lambda s, c: s.box(x0, y0, x1, y1, mix(c, r.glass if s is day else c, .25)))
            for k in range(7): both('#cfd6d6', lambda s, c, k=k: s.box(x0+w*(k+.3)/7, y0, x0+w*(k+.55)/7, y1, c))
        if r.dress in ('drapes', 'half'):
            for side in ((0, 1) if r.dress == 'drapes' else (r.R.randrange(2),)):
                q = w*(.24 if r.dress == 'drapes' else .42)
                a, b = (x0, x0+q) if side == 0 else (x1-q, x1)
                both(c0, lambda s, c: s.box(a, y0, b, y1, c))
                for k in range(3): both(shade(c0, .78), lambda s, c, k=k: s.box(a+(b-a)*(k+.55)/3, y0, a+(b-a)*(k+.85)/3, y1, c))
        if r.dress == 'blind':
            both(mix(c0, '#f4ead0', .55), lambda s, c: s.box(x0, y0, x1, y0+h*r.down, c)); both('#8a7a62', lambda s, c: s.box(x0, y0+h*r.down-.03, x1, y0+h*r.down, c))
        if r.dress == 'slats':
            k = 0
            while k*.075 < h*max(r.down, .4): both('#e6e2d6', lambda s, c, k=k: s.box(x0, y0+k*.075, x1, y0+k*.075+.045, c)); k += 1
        if r.dress == 'shutters':
            for a, b in ((x0, x0+w*.2), (x1-w*.2, x1)): both('#f2eee2', lambda s, c, a=a, b=b: s.box(a, y0, b, y1, c)); both('#b8b2a4', lambda s, c, a=a, b=b: s.box(a+.02, y0+h*.1, b-.02, y0+h*.46, c)); both('#b8b2a4', lambda s, c, a=a, b=b: s.box(a+.02, y0+h*.54, b-.02, y0+h*.9, c))
        if e == 'plant':
            for k in range(9): both(('#3f7f3c', '#5a9a48', '#2f6a38')[k % 3], lambda s, c, k=k: s.oval(m+.045*(k-4), y1-.24-.10*math.sin(k*1.3), .07, .10, c))
            both('#b5623e', lambda s, c: s.poly(c, (m-.10, y1-.18), (m+.10, y1-.18), (m+.07, y1), (m-.07, y1)))
        if e == 'vase': both('#3a7f9a', lambda s, c: s.oval(m, y1-.11, .07, .11, c)); both('#e8607a', lambda s, c: s.oval(m-.05, y1-.30, .06, .06, c)); both('#ffd060', lambda s, c: s.oval(m+.05, y1-.33, .06, .06, c))
        if e == 'cat': both('#2a2a2e', lambda s, c: s.oval(m, y1-.11, .10, .12, c)); both('#2a2a2e', lambda s, c: s.oval(m+.05, y1-.25, .06, .06, c)); both('#2a2a2e', lambda s, c: s.poly(c, (m, y1-.27), (m+.02, y1-.35), (m+.04, y1-.29)))

# ---- a storey's bay
def head(x0, y0, x1, arch, g=0, n=14):
    """The outline of an opening's round head from its left springing to its right, `g` out from it."""
    cx, rx = (x0+x1)/2, (x1-x0)/2+g
    return [(cx-rx*math.cos(math.pi*k/n), y0+arch-(arch+g)*math.sin(math.pi*k/n)) for k in range(n+1)]

def bay(day, night, R, kind, i, stone, row):
    k = KINDS[kind]; o = k['open']; x0, y0, x1, y1 = o[0][0], o[0][1], o[-1][2], o[0][3]; arch = k['arch']; frame = k['frame']; cut = R.random() < .12
    trim = grey(1) if stone else rgb('#efe6d2'); under = grey(.56) if stone else rgb('#8c8274')
    if stone and kind == 'sash' and row == 1:          # in stone, the lower of each pair has a little pediment, every other one round
        m, w, y = (x0+x1)/2, (x1-x0)/2+.24, y0-.13
        for c, e in ((.55, 0), (1, .05)):
            if i % 2: day.poly(grey(c), *[(m-w*math.cos(math.pi*q/12), y-e-.24*math.sin(math.pi*q/12)) for q in range(13)])
            else: day.poly(grey(c), (m-w, y-e), (m, y-e-.30), (m+w, y-e))
    # What's round it: a moulded surround and a sill in stone; in brick, an arch of rubbed bricks and a stone sill.
    if stone:
        g = .13
        if arch: day.poly(grey(1), (x0-g, y1), *head(x0, y0, x1, arch, g), (x1+g, y1)); day.box(x0-g, y0+arch, x1+g, y1, grey(1))
        else: day.box(x0-g, y0-g, x1+g, y1, grey(1))
        if kind in ('sash', 'tall', 'wide'): day.box(x0-g-.10, y0-g-.12, x1+g+.10, y0-g, grey(1)); day.box(x0-g-.06, y0-g, x1+g+.06, y0-g+.045, grey(.62))
        if arch: day.box((x0+x1)/2-.09, y0-.24, (x0+x1)/2+.09, y0+.01, grey(.90))
    elif kind in ('tall', 'wide', 'paired'):
        day.box(x0-.12, y0-.26, x1+.12, y0, trim); day.box(x0-.12, y0-.04, x1+.12, y0, under)
        if kind == 'tall': day.box(x0-.12, y0, x0, y1, shade(trim, .96)); day.box(x1, y0, x1+.12, y1, shade(trim, .96))
        if kind == 'wide': day.box(x0, y0, x1, y1, trim)
    elif arch and kind == 'arched':
        for a, c in ((.25, .80), (.23, .97)): day.poly(grey(c), *head(x0, y0, x1, arch, a), (x1, y0+arch), (x0, y0+arch))
        P, Q = head(x0, y0, x1, arch, .23), head(x0, y0, x1, arch, 0)
        for a, b in zip(P, Q): day.line(grey(.74), .012, a, b)
    else:
        n = int((x1-x0+.2)/.085)
        for q in range(n): a = x0-.1+(x1-x0+.2)*q/n; day.box(a, y0-.26, a+(x1-x0+.2)/n-.012, y0+arch*.7, grey(.98 if q % 2 else .90))
    # The openings: dark reveal, frame, room, bars.
    room = Room(R, i, kind); extra, one = room.extra, R.randrange(len(o))
    for n, (a, t, b, f) in enumerate(o):
        def shape(s, g, c):
            if arch: s.poly(c, *head(a+g, t+g, b-g, max(arch-g*.5, .05), 0), (b-g, f-g), (a+g, f-g))
            else: s.box(a+g, t+g, b-g, f-g, c)
        shape(day, 0, '#2c2724'); shape(day, .035, frame)
        g = .095 if kind != 'works' else .06
        keep = day.im.copy().crop((int((day.x+a-.02)*K), int((day.y+t-.02)*K), int((day.x+b+.02)*K), int((day.y+t+arch+.1)*K))) if arch else None
        room.extra = extra if n == one else None
        room.paint(day, night, a+g, t+g, b-g, f-g)
        if arch:                                    # the round head's corners put back over the room's
            box = (int((day.x+a-.02)*K), int((day.y+t-.02)*K)); m = Image.new('L', keep.size, 255); d = ImageDraw.Draw(m)
            q = [((day.x+x)*K-box[0], (day.y+y)*K-box[1]) for x, y in head(a+g, t+g, b-g, max(arch-g*.5, .05))+[(b-g, f), (a+g, f)]]
            d.polygon(q, fill=0); day.im.paste(keep, box, m)
            if room.lit: black = Image.new('RGB', keep.size); night.im.paste(black, box, m)
        bx, by = k['bars']; w, h = b-a, f-t; th = .026 if kind != 'works' else .03
        def bars(s, c):
            for q in range(bx): u = a+g+(w-2*g)*(q+1)/(bx+1); s.box(u-th/2, t+g, u+th/2, f-g, c)
            for q in range(by): v = t+g+(h-2*g)*(q+1)/(by+1); e = .032 if by % 2 and q == by//2 else th/2; s.box(a+g, v-e, b-g, v+e, c)
        bars(day, frame)
        if room.lit: bars(night, '#0a0806')
        if not arch: day.box(a+g, t+g, b-g, t+g+.05, '#1a1a20')      # the head's shade on the glass
        if cut and kind in ('sash', 'arched') and n == 0: day.box(a+g, f-.50, b-g, f-g-.02, '#191c22'); day.box(a+g, f-.54, b-g, f-.50, frame)     # its lower sash up
    if kind == 'tall':                              # an iron rail across it, on its own sill
        for q in range(12): u = x0-.10+(x1-x0+.2)*q/11; day.box(u-.013, 2.12, u+.013, 3.05, INK); night.box(u-.013, 2.12, u+.013, 3.05, '#000000')
        for v in (2.10, 2.32, 2.96): day.box(x0-.12, v, x1+.12, v+.035, INK); night.box(x0-.12, v, x1+.12, v+.035, '#000000')
        day.box(x0-.18, 3.06, x1+.18, 3.18, trim); day.box(x0-.18, 3.18, x1+.18, 3.225, under)
    else:
        day.box(x0-.13, y1, x1+.13, y1+SILL, trim); day.box(x0-.13, y1+SILL, x1+.13, y1+SILL+.05, under)
        if R.random() < .16 and kind in ('sash', 'arched', 'small'):          # a window box
            day.box(x0, y1-.14, x1, y1, '#7a4a30')
            for q in range(16): day.oval(x0+.05+(x1-x0-.1)*q/15, y1-.19-.03*(q % 3), .055, .055, ('#3f7f3c', '#e8406a', '#5a9a48', '#ffd23c', '#3f7f3c', '#f7b7c9')[q % 6])

def parts(stone):
    """Where the glass is and what's in its own colours, for the shader, in shares of the bay."""
    out = []
    def part(rows, a, t, b, f, **more): out.append({'at': [round(a/W, 4), round(t/H, 4), round(b/W, 4), round(f/H, 4)], 'colors': ['#4c80a8'], 'rows': rows, **more})
    for kind, k in KINDS.items():
        o, rows, arch = k['open'], k['rows'], k['arch']; a, t, b, f = o[0][0], o[0][1], o[-1][2], o[0][3]
        head = {'arch': round(arch/(f-t), 4)} if arch else {}
        if stone:
            for q in o: part(rows, *q, own=True, **head)
        else:
            if kind in ('wide', 'tall', 'paired'): part(rows, a-.12, t-.26, b+.12, t, own=True)
            if kind == 'tall': part(rows, a-.12, t, b+.12, f, own=True)
            elif kind == 'wide': part(rows, a, t, b, f, own=True)
            else:
                for q in o: part(rows, *q, own=True, **head)
            low = (3.06, 3.225) if kind == 'tall' else (f, f+SILL+.05); e = .18 if kind == 'tall' else .13
            part(rows, a-e, low[0], b+e, low[1], own=True)
        for q in o: part(rows, q[0]+.09, q[1]+.09, q[2]-.09, (2.10 if kind == 'tall' else q[3]-.09), own=True, glass=True, **head)
    return out

def box(k):
    o = k['open']; low = 3.06 if k is KINDS['tall'] else o[0][3]
    return [round(v, 4) for v in (o[0][0]/W, o[0][1]/H, o[-1][2]/W, low/H)]

def sheet(name, stone):
    R = random.Random(4099); day, night = Sheet('#b4b4b4' if stone else '#c8c8c8'), Sheet('#000000')
    (blocks if stone else bricks)(day, random.Random(77+stone))
    storeys(day, stone)
    for kind, k in KINDS.items():
        for j in k['rows']:
            for i in range(N): day.at(i, j); night.at(i, j); bay(day, night, R, kind, i, stone, j)
    T = os.path.join(ROOT, 'Maps/london/textures'); size = N*CELL
    day.im.resize((size, size), Image.LANCZOS).save(os.path.join(T, name+'.png'), optimize=True)
    night.im.resize((size//2, size//2), Image.LANCZOS).save(os.path.join(T, 'windows-lit.png'), optimize=True)
    return {'bay': W, 'storey': H, 'cells': N, 'pixels': 512, 'fine': 1024, 'depth': .2 if stone else .16, 'wall': ['#f2f2f2'], 'parts': parts(stone),
            'kinds': [{'name': n, 'rows': k['rows'], 'at': box(k)} for n, k in KINDS.items()], 'reflect': .2, 'picture': name+'.png', 'night': 'windows-lit.png'}

def flat(v, step=2, at=0):
    """JSON with lists of plain values on one line."""
    pad = ' '*(at+step)
    if isinstance(v, dict) and v and ('at' in v or 'part' in v): return json.dumps(v, ensure_ascii=False)
    if isinstance(v, dict) and v: return '{\n'+',\n'.join(pad+json.dumps(k)+': '+flat(x, step, at+step) for k, x in v.items())+'\n'+' '*at+'}'
    if isinstance(v, list) and any(isinstance(x, (dict, list)) for x in v): return '[\n'+',\n'.join(pad+flat(x, step, at+step) for x in v)+'\n'+' '*at+']'
    return json.dumps(v, ensure_ascii=False)

if __name__ == '__main__':
    path = os.path.join(ROOT, 'Maps/london/city-kit.json'); text = open(path).read(); kit = json.loads(text)
    for name, stone in (('windows-brick', False), ('windows-stone', True)):
        f = flat(sheet(name, stone), 2, 4); at = re.search(r'^    "%s": ' % name, text, re.M)
        if at: end = at.end()+json.JSONDecoder().raw_decode(text[at.end():])[1]; text = text[:at.end()]+f+text[end:]
        else: at = re.search(r'^  "facades": \{\n', text, re.M); text = text[:at.end()]+'    "%s": %s,\n' % (name, f)+text[at.end():]
    json.loads(text); open(path, 'w').write(text)
