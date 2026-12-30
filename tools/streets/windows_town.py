#!/usr/bin/env python3
"""The windows of Velora's town over its shops: seven kinds of storey, eight bays of each, on one sheet.

    python3 tools/streets/windows_town.py     # needs Pillow

Writes Maps/velora/textures/windows-town.png (1,024 px) and windows-town-lit.png (512 px, the rooms with their lights
on), and puts them into the map's city-kit.json as its facade `windows-town`. The rooms are windows.py's; what's round
them is a seaside town's: louvred shutters, striped blinds, washing, balconies, loggias, picture windows over flower
boxes.

The wall is plaster in greys, for a block's own colour to go over; whatever has a colour in it keeps it (`greys`). Each
bay is 2.8 m by 3.1 m."""
import json, math, os, random, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import windows as w
from windows import Sheet, Room, grey, shade, mix, head, flat, K, N, CELL, ROOT
from PIL import Image, ImageDraw
W, H = w.W, w.H = 2.8, 3.1
CREAM, WHITE, RAIL = '#f5ecd6', '#fbf6ea', '#f7f2e6'

# The kinds: their rows, their opening (left, top, right, bottom), its round head, its bars across and up.
KINDS = {
    'green':   dict(rows=[0], open=(.93, .56, 1.87, 2.42), arch=0, bars=(1, 2), leaf='#3f7a66'),
    'blue':    dict(rows=[1], open=(.93, .56, 1.87, 2.42), arch=0, bars=(1, 2), leaf='#3d6f96'),
    'blinds':  dict(rows=[2], open=(.62, 1.06, 2.18, 2.44), arch=0, bars=(1, 0)),
    'washing': dict(rows=[3], open=(.86, .40, 1.94, 1.72), arch=0, bars=(1, 0)),
    'balcony': dict(rows=[4], open=(.58, .42, 2.22, 2.96), arch=0, bars=(1, 0)),
    'loggia':  dict(rows=[5], open=(.44, .40, 2.36, 2.62), arch=.86, bars=(2, 0)),
    'wide':    dict(rows=[6], open=(.22, .62, 2.58, 1.96), arch=0, bars=(2, 0)),
    'attic':   dict(rows=[7], open=(.98, .92, 1.82, 1.76), arch=.42, bars=(1, 0))}
FLOWERS = ('#4d8a48', '#e85a6a', '#6aa652', '#f2c84a', '#4d8a48', '#f0a0b4')
CLOTHS = ['#f4f0e4', '#e8836a', '#7db7c4', '#f0c860', '#fbf7ee', '#c9607a', '#8fb69a', '#5f7fa8', '#efe0c0']
STRIPES = [('#e0705a', CREAM), ('#4f9aa0', CREAM), ('#e8b050', CREAM), ('#d86a86', CREAM)]

def plaster(s, R):
    """Limewash: broad soft clouds of tone, a few hairline cracks and stains."""
    small = Image.new('L', (8*N, 8*N)); small.putdata([int(255*R.uniform(.93, 1)) for _ in range(64*N*N)])
    fine = Image.new('L', (64*N, 64*N)); fine.putdata([int(255*R.uniform(.96, 1)) for _ in range(4096*N*N)])
    a = small.resize(s.im.size, Image.BICUBIC); b = fine.resize(s.im.size, Image.BILINEAR)
    s.im.paste(Image.blend(a, b, .4).convert('RGB')); s.d = ImageDraw.Draw(s.im)

def flowers(s, R, x0, x1, y, box='#b5623e'):
    s.box(x0, y-.16, x1, y, box); n = int((x1-x0)/.075)
    for q in range(n+1): s.oval(x0+(x1-x0)*q/n, y-.20-.035*(q % 3), .062, .062, FLOWERS[(q*5+R.randrange(2)) % 6])

def leaf(s, x0, x1, y0, y1, c):
    """A louvred shutter's leaf."""
    s.box(x0+.03, y0+.05, x1+.05, y1+.05, grey(.60)); s.box(x0, y0, x1, y1, c)
    for a, b in ((y0+.07, (y0+y1)/2-.04), ((y0+y1)/2+.04, y1-.07)):
        v = a
        while v < b-.02: s.box(x0+.06, v, x1-.06, v+.028, shade(c, .66)); s.box(x0+.06, v+.028, x1-.06, v+.045, shade(c, 1.18)); v += .075

def washing(s, R, y):
    s.line('#5c5850', .014, (.18, y), (1.4, y+.06), (2.62, y)); x = .30
    while x < 2.3:
        c, k = R.choice(CLOTHS), R.randrange(4); a = x+(.44 if k else .60); t = y+.05*(1-abs((x+a)/2-1.4)/1.3)
        if k == 0: q = R.uniform(.62, .80); s.box(x+.03, t+.04, a+.03, t+q+.04, grey(.70)); s.box(x, t, a, t+q, c); s.box(x, t+q*.75, a, t+q*.82, shade(c, .8))      # a towel
        elif k == 1: s.poly(c, (x, t+.03), (x+.12, t), (a-.12, t), (a, t+.03), (a-.02, t+.22), (a-.09, t+.20), (a-.09, t+.56), (x+.09, t+.56), (x+.09, t+.20), (x+.02, t+.22))   # a shirt
        elif k == 2: s.poly(c, (x+.05, t), (a-.05, t), (a-.02, t+.62), (x+.27, t+.62), (x+.22, t+.2), (x+.17, t+.62), (x+.02, t+.62))                               # trousers
        else: s.poly(c, (x+.10, t), (a-.10, t), (a, t+.60), (x, t+.60)); s.box(x+.02, t+.50, a-.02, t+.54, shade(c, 1.15))                                       # a skirt
        for p in (x+.08, a-.08): s.box(p-.012, t-.05, p+.012, t+.03, '#c89a5a')
        x = a+R.uniform(.06, .30)

def bay(day, night, R, kind, i):
    k = KINDS[kind]; x0, y0, x1, y1 = k['open']; arch = k['arch']; g = .08; B = '#0a0806'
    # What's round it: a plaster band, and the shade its head throws.
    e = .10
    if arch: day.poly(grey(1), (x0-e, y1), *head(x0, y0, x1, arch, e), (x1+e, y1))
    else: day.box(x0-e, y0-e, x1+e, y1, grey(1))
    def shape(s, q, c):
        if arch: s.poly(c, *head(x0+q, y0+q, x1-q, arch-q*.5, 0), (x1-q, y1-q), (x0+q, y1-q))
        else: s.box(x0+q, y0+q, x1-q, y1-q, c)
    shape(day, 0, '#4a4038'); shape(day, .03, WHITE)
    box = (int((day.x+x0-.02)*K), int((day.y+y0-.02)*K)); keep = day.im.crop((*box, int((day.x+x1+.02)*K), int((day.y+y0+arch+.1)*K))) if arch else None
    room = Room(R, i, kind)
    if room.dress == 'shutters': room.dress = 'nets'
    if kind == 'balcony' and room.dress == 'blind': room.dress = 'drapes'
    room.lit = R.random() < (.55 if kind in ('balcony', 'wide', 'loggia') else .4)
    room.paint(day, night, x0+g, y0+g, x1-g, y1-g)
    if arch:
        m = Image.new('L', keep.size, 255)
        ImageDraw.Draw(m).polygon([((day.x+x)*K-box[0], (day.y+y)*K-box[1]) for x, y in head(x0+g, y0+g, x1-g, arch-g*.5)+[(x1-g, y1), (x0+g, y1)]], fill=0)
        day.im.paste(keep, box, m)
        if room.lit: night.im.paste(Image.new('RGB', keep.size), box, m)
    bx, by = k['bars']
    for s, c in ((day, WHITE), (night, B)):
        if s is night and not room.lit: continue
        for q in range(bx): u = x0+g+(x1-x0-2*g)*(q+1)/(bx+1); s.box(u-.03, y0+g, u+.03, y1-g, c)
        for q in range(by): v = y0+g+(y1-y0-2*g)*(q+1)/(by+1); s.box(x0+g, v-.018, x1-g, v+.018, c)
    if not arch: day.box(x0+g, y0+g, x1-g, y0+g+.07, '#1a1a20')
    if kind not in ('balcony', 'loggia'): day.box(x0-.14, y1, x1+.14, y1+.10, grey(1)); day.box(x0-.14, y1+.10, x1+.14, y1+.15, grey(.62))
    if kind in ('green', 'blue'):
        c = k['leaf']; wide = .47
        if i % 8 == 5:                                                         # closed for the siesta
            for a in (x0, (x0+x1)/2+.01): leaf(day, a, a+(x1-x0)/2-.01, y0, y1, c); night.box(a, y0, a+(x1-x0)/2, y1, B)
        else:
            leaf(day, x0-wide-.02, x0-.02, y0, y1, c)
            if i % 8 == 2: leaf(day, (x0+x1)/2, x1, y0, y1, c); night.box((x0+x1)/2, y0, x1, y1, B)                         # one leaf to
            else: leaf(day, x1+.02, x1+wide+.02, y0, y1, c)
        if i % 8 in (0, 3, 6): flowers(day, R, x0-.04, x1+.04, y1)
        if i % 8 == 4: day.box(1.05, y1+.17, 1.75, y1+.55, '#e4e2da'); day.oval(1.28, y1+.36, .15, .15, '#8c9090'); day.oval(1.28, y1+.36, .05, .05, '#d8d8d2'); day.box(1.50, y1+.24, 1.70, y1+.27, '#a8aaa6')    # an air conditioner
    if kind == 'blinds':
        a, b = STRIPES[0 if i % 4 != 3 else 1]; t0, t1, o = .44, 1.18 if i % 5 != 4 else .60, .16
        day.box(x0-.02, t1, x1+.14, t1+.22, '#3a3630') if t1 > 1 else None
        n = 9
        for q in range(n):
            u0, u1 = x0-.06+(x1-x0+.12)*q/n, x0-.06+(x1-x0+.12)*(q+1)/n; d0, d1 = x0-.06-o+(x1-x0+.12+2*o)*q/n, x0-.06-o+(x1-x0+.12+2*o)*(q+1)/n
            c = (a, b)[q % 2]; day.poly(c, (u0, t0), (u1, t0), (d1, t1), (d0, t1)); day.box(d0, t1, d1, t1+.09, shade(c, .84)); day.oval((d0+d1)/2, t1+.09, (d1-d0)/2, .05, shade(c, .84))
        day.box(x0-.10, t0-.07, x1+.10, t0, grey(.95)); night.box(x0-.3, y0, x1+.3, max(y0, t1+.13), B)
        if i % 3 == 1: flowers(day, R, x0-.04, x1+.04, y1)
    if kind == 'washing':
        if i % 8 in (0, 2, 3, 5, 7): washing(day, R, 2.02)
        elif i % 8 == 4: flowers(day, R, x0-.05, x1+.05, y1)
        elif i % 8 == 6:                                                       # an aerial's wire and a dish of plants
            for q in range(3): day.box(.95+.36*q, 2.40, 1.17+.36*q, 2.60, '#b5623e'); [day.oval(1.06+.36*q+.05*(z-1), 2.32-.05*(z % 2), .08, .11, FLOWERS[(z*2+q) % 6]) for z in range(3)]
            day.box(.80, 2.60, 2.02, 2.65, grey(.72))
    if kind == 'balcony':
        c = (None, '#e8836a', None, '#4f9aa0', None, '#f0c860', None, None)[i % 8]
        if i % 8 in (1, 4): day.poly('#3f7f3c', (.62, 2.9), (.58, 2.2), (.75, 1.75), (.90, 2.2), (.86, 2.9)); night.poly(B, (.62, 2.9), (.58, 2.2), (.75, 1.75), (.90, 2.2), (.86, 2.9))
        if i % 8 == 6: day.poly('#f4f0e4', (1.6, 1.45), (2.5, 1.45), (2.05, 1.12)); day.poly('#e8836a', (1.85, 1.45), (2.25, 1.45), (2.05, 1.12)); day.box(2.035, 1.45, 2.065, 2.9, '#c89a5a')
        for s, r in ((day, RAIL), (night, B)):
            for q in range(17): u = .16+2.48*q/16; s.box(u-.014, 2.04, u+.014, 2.96, r)
            s.box(.12, 2.00, 2.68, 2.05, r); s.box(.12, 2.88, 2.68, 2.92, r)
        if c: day.box(1.50, 2.02, 2.10, 2.62, c); [day.box(1.50, 2.10+.16*q, 2.10, 2.16+.16*q, WHITE) for q in range(3)]; night.box(1.50, 2.02, 2.10, 2.62, B)
        day.box(.06, 2.94, 2.74, 3.06, grey(1)); day.box(.06, 3.06, 2.74, 3.10, grey(.55)); night.box(.06, 2.94, 2.74, 3.1, B)
    if kind == 'loggia':
        for s, r in ((day, None), (night, B)):
            for q in range(8): u = x0+.12+(x1-x0-.24)*q/7; s.poly(r or grey(.98), (u-.045, 2.58), (u-.07, 2.38), (u-.035, 2.12), (u+.035, 2.12), (u+.07, 2.38), (u+.045, 2.58))
            s.box(x0-.06, 2.02, x1+.06, 2.12, r or grey(1)); s.box(x0-.06, 2.56, x1+.06, 2.70, r or grey(1))
        day.box(x0-.06, 2.70, x1+.06, 2.75, grey(.6))
        for a in (.10, 2.70): day.box(a-.07, 1.20, a+.07, 2.6, grey(1)); day.box(a-.11, 1.10, a+.11, 1.20, grey(.9))
    if kind == 'wide':
        for q, c in enumerate(('#e8836a', '#f0c860', '#5fa8ac')): day.box(0, 2.62+.11*q, W, 2.67+.11*q, c)                 # a deco front's speed lines
        if i % 2 == 0: flowers(day, R, x0+.02, x1-.02, y1, grey(.98))
        day.box(0, .38, W, .46, grey(1)); day.box(0, .46, W, .51, grey(.66))
    if kind == 'attic':
        day.box(0, 2.22, W, 2.30, grey(1)); day.box(0, 2.30, W, 2.35, grey(.62))
        for q in range(8): day.box(.07+.35*q, 2.46, .28+.35*q, 2.67, ('#4f9aa0', '#e8b050')[q % 2]); day.box(.12+.35*q, 2.51, .23+.35*q, 2.62, CREAM)      # a band of tiles

def parts():
    """Where the glass is, for the shader, in shares of the bay."""
    out = []
    for kind, k in KINDS.items():
        a, t, b, f = k['open']; low = {'balcony': 1.98, 'loggia': 2.0, 'wide': f-.28}.get(kind, f-.08); high = 1.36 if kind == 'blinds' else t+.08
        out.append({'at': [round((a+.08)/W, 4), round(high/H, 4), round((b-.08)/W, 4), round(low/H, 4)], 'colors': ['#4c80a8'], 'rows': k['rows'], 'own': True, 'glass': True,
                    **({'arch': round((k['arch']-.04)/(low-high), 4)} if k['arch'] else {})})
    return out

def sheet():
    R = random.Random(1986); day, night = Sheet('#c8c8c8'), Sheet('#000000'); plaster(day, random.Random(5))
    for kind, k in KINDS.items():
        for j in k['rows']:
            for i in range(N): day.at(i, j); night.at(i, j); bay(day, night, R, kind, i)
    T = os.path.join(ROOT, 'Maps/velora/textures'); size = N*CELL
    day.im.resize((size, size), Image.LANCZOS).save(os.path.join(T, 'windows-town.png'), optimize=True)
    night.im.resize((size//2, size//2), Image.LANCZOS).save(os.path.join(T, 'windows-town-lit.png'), optimize=True)
    return {'bay': W, 'storey': H, 'cells': N, 'pixels': 512, 'fine': 1024, 'depth': .2, 'wall': ['#f2f2f2'], 'parts': parts(),
            'kinds': [{'name': n, 'rows': k['rows'], 'at': [round(v, 4) for v in (k['open'][0]/W, k['open'][1]/H, k['open'][2]/W, k['open'][3]/H)]} for n, k in KINDS.items()],
            'reflect': .2, 'picture': 'windows-town.png', 'night': 'windows-town-lit.png', 'greys': True}

if __name__ == '__main__':
    path = os.path.join(ROOT, 'Maps/velora/city-kit.json'); text = open(path).read(); f = flat(sheet(), 1, 2)
    at = re.search(r'^  "windows-town": ', text, re.M)
    if at: end = at.end()+json.JSONDecoder().raw_decode(text[at.end():])[1]; text = text[:at.end()]+f+text[end:]
    else: at = re.search(r'^ "facades": \{\n', text, re.M); text = text[:at.end()]+'  "windows-town": %s,\n' % f+text[at.end():]
    json.loads(text); open(path, 'w').write(text)
