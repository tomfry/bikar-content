#!/usr/bin/env python3
"""The shop fronts of a town's plain blocks: sixteen shops a sheet, a sheet for each kind of street.

    python3 tools/streets/shopfronts.py [velora] [london]     # needs Pillow and a Mac's own fonts

Writes Maps/<map>/textures/shopfronts.png (1,024 px, four shops by four, as you'd read them from the pavement) and
shopfronts-lit.png (512 px: the same windows and signs lit at night, black round them), with a sheet beside them for each
other kind of street (shopfronts-<street>.png), and puts them into the map's city-kit.json as its facades `shopfront` and
`shopfront-<street>`, with each shop's trade and what stands outside it (`shops`: awning, colours, tables).

Every name is made up for Bikar, and so is every record sleeve, book, box and cabinet in the windows: no real shop,
brand or design. Each shop is drawn in metres (a bay is 5.5 m by 4.2 m) at 200 px a metre, then brought down."""
import json, math, os, random, re, sys
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
W, H, K, CELL = 5.5, 4.2, 200, 256
F = '/System/Library/Fonts/Supplemental/'
FONTS = {'futura': (F+'Futura.ttc', 4), 'clarendon': (F+'SuperClarendon.ttc', 4), 'phosphate': (F+'Phosphate.ttc', 1), 'painter': (F+'SignPainter.ttc', 1),
         'brush': (F+'Brush Script.ttf', 0), 'avenir': ('/System/Library/Fonts/Avenir Next.ttc', 8), 'gill': (F+'GillSans.ttc', 5), 'rockwell': (F+'Rockwell.ttc', 2),
         'rounded': (F+'Arial Rounded Bold.ttf', 0), 'bodoni': (F+'Bodoni 72.ttc', 2), 'copper': (F+'Copperplate.ttc', 2), 'typewriter': (F+'AmericanTypewriter.ttc', 1),
         'din': (F+'DIN Condensed Bold.ttf', 0), 'impact': (F+'Impact.ttf', 0), 'georgia': (F+'Georgia Bold.ttf', 0)}
CREAM, INK = '#f4ead2', '#1d1b1c'
GAY = ['#e8503f', '#f2b134', '#2f8fa3', '#f4ead2', '#e86f9a', '#3f7f5c', '#6a4a9a', '#f08a3c', '#2f4f8f', '#9ad0c2']

def rgb(c): return tuple(int(c[i:i+2], 16) for i in (1, 3, 5)) if isinstance(c, str) else tuple(int(v) for v in c)
def shade(c, k): return tuple(max(0, min(255, int(v*k))) for v in rgb(c))
def mix(a, b, t): return tuple(int(x+(y-x)*t) for x, y in zip(rgb(a), rgb(b)))

class Layer:
    """A picture of a bay, drawn in metres from its top left."""
    def __init__(s): s.im = Image.new('RGBA', (int(W*K), int(H*K)), (0, 0, 0, 0)); s.d = ImageDraw.Draw(s.im)
    def p(s, *q): return [(x*K, y*K) for x, y in q]
    def box(s, x0, y0, x1, y1, c, r=0):
        q = [min(x0, x1)*K, min(y0, y1)*K, max(x0, x1)*K, max(y0, y1)*K]
        s.d.rounded_rectangle(q, r*K, fill=rgb(c)) if r else s.d.rectangle(q, fill=rgb(c))
    def oval(s, x, y, rx, ry, c): s.d.ellipse([(x-rx)*K, (y-ry)*K, (x+rx)*K, (y+ry)*K], fill=rgb(c))
    def ring(s, x, y, r, w, c): s.d.ellipse([(x-r)*K, (y-r)*K, (x+r)*K, (y+r)*K], outline=rgb(c), width=max(1, int(w*K)))
    def poly(s, c, *q): s.d.polygon(s.p(*q), fill=rgb(c))
    def line(s, c, w, *q): s.d.line(s.p(*q), fill=rgb(c), width=max(1, int(w*K)), joint='curve')
    def fade(s, x0, y0, x1, y1, a, b, n=24):
        for i in range(n): s.box(x0, y0+(y1-y0)*i/n, x1, y0+(y1-y0)*(i+1)/n, mix(a, b, i/(n-1)))
    def text(s, words, font, c, x, y, width, height, track=0):
        """`words` in the middle of a box `width` by `height` metres at (x, y), as big as fits it."""
        path, i = FONTS[font]; size = 400
        f = ImageFont.truetype(path, size, index=i); gap = track*size
        w = sum(f.getlength(ch)+gap for ch in words)-gap if track else f.getlength(words)
        b = f.getbbox(words); size = max(8, int(size*min(width*K/w, height*K/(b[3]-b[1]))))
        f = ImageFont.truetype(path, size, index=i); gap = track*size; b = f.getbbox(words)
        w = sum(f.getlength(ch)+gap for ch in words)-gap if track else f.getlength(words)
        X, Y = x*K-w/2, y*K-(b[1]+b[3])/2
        if not track: s.d.text((X, Y), words, font=f, fill=rgb(c)); return
        for ch in words: s.d.text((X, Y), ch, font=f, fill=rgb(c)); X += f.getlength(ch)+gap

# ---- what's in the windows: each draws between x0 and x1, its floor at y
def cloth(g, R, x, y, c, long=False, legs=None):
    """A dressed mannequin, its feet at y."""
    s = R.choice(('#d9b08c', '#efe6da', '#8a5c40', '#e6c3a2')); d = shade(c, .72)
    g.box(x-.16, y-.03, x+.16, y, INK); g.box(x-.012, y-.7, x+.012, y, '#8a8a8a')
    if legs: g.poly(legs, (x-.15, y-.92), (x+.15, y-.92), (x+.13, y-.06), (x+.02, y-.06), (x, y-.8), (x-.02, y-.06), (x-.13, y-.06))
    if long: g.poly(c, (x-.13, y-1.0), (x+.13, y-1.0), (x+.3, y-.35), (x-.3, y-.35)); g.poly(d, (x+.02, y-1.0), (x+.13, y-1.0), (x+.3, y-.35), (x+.1, y-.35))
    g.poly(c, (x-.21, y-1.42), (x+.21, y-1.42), (x+.15, y-.9), (x-.15, y-.9)); g.poly(d, (x+.06, y-1.42), (x+.21, y-1.42), (x+.15, y-.9), (x+.06, y-.9))
    for k in (-1, 1): g.poly(shade(c, .86), (x+k*.17, y-1.42), (x+k*.24, y-1.38), (x+k*.30, y-1.02), (x+k*.22, y-1.0))
    g.box(x-.04, y-1.5, x+.04, y-1.4, s); g.oval(x, y-1.59, .085, .115, s)

def shelf(g, x0, x1, y, c='#6b4a30'): g.box(x0, y, x1, y+.045, c); g.box(x0, y+.045, x1, y+.07, shade(c, .5))

def clothes(g, R, x0, x1, y, C):
    n = 4
    g.box(x0, y-1.75, x1, y-1.735, '#c9b070')
    for i in range(n):
        x = x0+(i+.5)*(x1-x0)/n; c = C[i % len(C)]
        cloth(g, R, x, y, c, long=i % 2 == 0, legs=None if i % 2 == 0 else R.choice(('#2f4f8f', INK, CREAM)))
    g.box(x0, y-.16, x0+.4, y, C[-1])

def records(g, R, x0, x1, y, C):
    w = .33; n = int((x1-x0)/(w+.05))
    for r in range(3):
        top = y-1.95+r*.42; shelf(g, x0, x1, top+.36, '#3a2a24')
        for i in range(n):
            x = x0+.04+i*(x1-x0-.04)/n; a, b, c = R.sample(GAY, 3); g.box(x, top, x+w, top+w, a); k = R.randrange(4)
            if k == 0: g.oval(x+w/2, top+w/2, .11, .11, b); g.oval(x+w/2, top+w/2, .05, .05, c)
            elif k == 1:
                for j in range(3): g.box(x, top+.05+j*.09, x+w, top+.09+j*.09, b if j % 2 else c)
            elif k == 2: g.poly(b, (x, top+w), (x+w, top+w), (x+w, top+.08))
            else: g.box(x+.05, top+.05, x+w-.05, top+w-.1, b); g.box(x+.05, top+w-.07, x+w-.08, top+w-.04, c)
    for i in range(5):                          # the bins below, sleeves on edge
        a = x0+i*(x1-x0)/5; b = a+(x1-x0)/5-.06; g.box(a, y-.62, b, y, '#a9774a'); g.box(a+.03, y-.55, b-.03, y-.06, '#8a5c36')
        for j in range(9): q = a+.05+j*(b-a-.1)/9; g.box(q, y-.72, q+.05, y-.6, R.choice(GAY))

def bread(g, R, x0, x1, y, C):
    for r in range(3):
        s = y-.35-r*.55; shelf(g, x0, x1, s)
        x = x0+.12
        while x < x1-.35:
            k = R.randrange(4); c = R.choice(('#d9974a', '#c67f38', '#e8b56a', '#a9622a'))
            if k == 0: g.oval(x+.15, s-.10, .17, .11, c); g.line(shade(c, 1.25), .02, (x+.06, s-.13), (x+.13, s-.17)); g.line(shade(c, 1.25), .02, (x+.15, s-.12), (x+.22, s-.16)); x += .40
            elif k == 1:                        # baguettes in a basket
                for j in range(4): g.line(shade(c, .9+.08*j), .06, (x+.05+j*.06, s-.08), (x+.10+j*.07, s-.45))
                g.box(x, s-.2, x+.34, s, '#9a6a3a'); x += .42
            elif k == 2: g.box(x, s-.05, x+.32, s, CREAM); g.box(x+.03, s-.2, x+.29, s-.05, R.choice(('#f7c6d3', '#fff3dc', '#7a4630'))); g.oval(x+.16, s-.23, .035, .035, '#d02a3a'); x += .40
            else:
                for j in range(3): g.oval(x+.07+j*.12, s-.055, .065, .055, c)
                g.oval(x+.13, s-.14, .065, .055, c); g.oval(x+.25, s-.14, .065, .055, shade(c, 1.1)); x += .42

def gelato(g, R, x0, x1, y, C):
    g.box(x0, y-.95, x1, y, '#f7f1e6'); g.box(x0, y-.9, x1, y-.84, C[0]); n = 9
    for i in range(int((x1-x0)/.2)): g.box(x0+i*.2, y-.5, x0+i*.2+.1, y, C[0])
    F_ = ['#f7b7c9', '#fff3dc', '#8a5538', '#bfe3b4', '#f5d25c', '#e86f8a', '#cfa06a', '#b59ad0', '#f59a52']
    for i in range(n):
        a = x0+.05+i*(x1-x0-.1)/n; b = a+(x1-x0-.1)/n-.05; g.box(a, y-1.04, b, y-.93, '#c9ced2'); g.oval((a+b)/2, y-1.07, (b-a)/2, .10, F_[i]); g.oval((a+b)/2-.05, y-1.12, .07, .05, mix(F_[i], '#ffffff', .4))
    for i, c in enumerate(('#f7b7c9', '#fff3dc', '#bfe3b4')):   # cones, as big as the glass will take
        x = x0+.55+i*(x1-x0-1.1)/2; g.poly('#d9a05a', (x-.14, y-1.5), (x+.14, y-1.5), (x, y-1.16)); g.oval(x, y-1.56, .17, .13, c); g.oval(x, y-1.72, .12, .10, mix(c, '#ffffff', .3)); g.oval(x, y-1.83, .035, .035, '#d02a3a')

def surf(g, R, x0, x1, y, C):
    n = 7
    for i in range(n):
        x = x0+(i+.5)*(x1-x0)/n; c, b = GAY[(i*3) % 10], GAY[(i*3+4) % 10]; h = 1.85-.12*(i % 3)
        P = [(x+k*.21*math.sin(math.pi*min(1, t*.94+.05))**.6, y-h*(1-t)) for k, ts in ((1, range(0, 21)), (-1, range(20, -1, -1))) for t in [j/20 for j in ts]]
        g.poly(c, *P); g.box(x-.19, y-h*.55, x+.19, y-h*.45, b); g.box(x-.19, y-h*.40, x+.19, y-h*.37, b); g.box(x-.008, y-h*.97, x+.008, y-.05, shade(c, .6))

def bicycle(g, x, y, c, s=1.0, tyre='#24262a'):
    r = .33*s; a, b = (x-.5*s, y-r), (x+.5*s, y-r); bb, seat, head = (x-.07*s, y-.29*s), (x-.22*s, y-.80*s), (x+.33*s, y-.80*s)
    for q in (a, b):
        g.ring(*q, r, .035*s, tyre); g.ring(*q, r*.9, .012*s, '#c9ced2')
        for k in range(9): t = k*math.pi/9; g.line('#aeb4b8', .004, (q[0]-r*.88*math.cos(t), q[1]-r*.88*math.sin(t)), (q[0]+r*.88*math.cos(t), q[1]+r*.88*math.sin(t)))
    for u, v in ((a, bb), (bb, seat), (seat, a), (bb, (head[0]+.02, head[1]+.1)), (seat, head), (head, b)): g.line(c, .036*s, u, v)
    g.line('#c9ced2', .022, seat, (seat[0]-.03*s, seat[1]-.13*s)); g.box(seat[0]-.15*s, seat[1]-.18*s, seat[0]+.11*s, seat[1]-.13*s, INK, .02)
    g.line(INK, .032, head, (head[0]-.01, head[1]-.12*s), (head[0]+.13*s, head[1]-.12*s), (head[0]+.17*s, head[1]-.02*s), (head[0]+.08*s, head[1]+.05*s)); g.ring(*bb, .085*s, .02, '#c9ced2')

def cycles(g, R, x0, x1, y, C):
    m = (x1-x0)
    bicycle(g, x0+m*.21, y, C[0], .98); bicycle(g, x0+m*.72, y, C[1], .98)
    bicycle(g, x0+m*.45, y-1.05, C[2], .82); shelf(g, x0+m*.22, x0+m*.68, y-1.05)
    for i in range(3): g.ring(x1-.28, y-1.30-i*.0, .30-i*.08, .03, INK)
    for i in range(4): c = GAY[i*2]; g.oval(x0+.18+i*.0, y-1.25-i*.17, .13, .075, c); g.box(x0+.05, y-1.24-i*.17, x0+.31, y-1.21-i*.17, shade(c, .5))

def flowers(g, R, x0, x1, y, C):
    for r, (n, lift) in enumerate(((7, 1.0), (8, .5), (7, 0))):
        if lift: shelf(g, x0, x1, y-lift, '#8a8f86')
        for i in range(n):
            x = x0+(i+.5+.15*(r % 2))*(x1-x0)/(n+.3); b = y-lift; c = R.choice(('#e8406a', '#ffd23c', '#ffffff', '#f2738c', '#ff8a3c', '#a86bd0', '#d02a3a', '#f7b7c9'))
            for j in range(20): a = R.uniform(-1, 1); u = R.uniform(.2, 1); g.oval(x+a*.21*u, b-.24-.24*u*math.sqrt(1-a*a*.7), .055, .04, R.choice(('#3f7f3c', '#5a9a48', '#2f6a38')))
            for j in range(13): a = R.uniform(-1, 1); u = R.uniform(.35, 1); X, Y = x+a*.20*u, b-.27-.24*u*math.sqrt(1-a*a*.7); g.oval(X, Y, .043, .043, c); g.oval(X-.008, Y-.008, .017, .017, mix(c, '#fff2b0', .6))
            g.poly(('#c2cbd0', '#8fa9a4', '#b5623e')[r], (x-.14, b-.25), (x+.14, b-.25), (x+.10, b), (x-.10, b)); g.poly(('#9aa5ab', '#6f8a86', '#94482c')[r], (x+.03, b-.25), (x+.14, b-.25), (x+.10, b), (x+.03, b))

def screens(g, R, x0, x1, y, C):
    n = 5
    for i in range(n):                          # arcade cabinets, their screens lit
        a = x0+.04+i*(x1-x0)/n; b = a+(x1-x0)/n-.12; c = C[i % len(C)]; s = R.choice(('#0c1540', '#1a0c3a', '#08262e'))
        g.box(a, y-1.8, b, y, c); g.box(a, y-1.8, a+.05, y, shade(c, .6)); g.box(b-.05, y-1.8, b, y, shade(c, .6)); g.box(a+.06, y-1.74, b-.06, y-1.52, '#ffe27a'); g.box(a+.06, y-1.60, b-.06, y-1.56, '#ff5a8a')
        g.box(a+.09, y-1.44, b-.09, y-.92, s); u = (b-a-.18)/9
        for j in range(16): X, Y = a+.09+R.randrange(9)*u, y-1.42+R.randrange(6)*.08; g.box(X, Y, X+u*.8, Y+.05, R.choice(('#4dff9a', '#ff5ac8', '#ffe14a', '#5ad8ff')))
        g.poly('#2a2a30', (a+.02, y-.86), (b-.02, y-.86), (b+.02, y-.70), (a-.02, y-.70)); g.oval(a+.17, y-.82, .035, .035, '#e8202a')
        for j in range(3): g.oval(b-.13-j*.08, y-.78, .024, .018, ('#ffe14a', '#5ad8ff', '#4dff9a')[j])
        for j in range(3): g.poly(('#ff5a8a', '#ffb03c', '#36d0d8')[j], (a+.05, y-.50+j*.12), (b-.05, y-.62+j*.12), (b-.05, y-.54+j*.12), (a+.05, y-.42+j*.12))

def fish(g, R, x0, x1, y, C):
    for r in range(3):
        s = y-.10-r*.42; g.poly('#e9f3f6', (x0, s), (x1, s), (x1-.05, s-.36), (x0+.05, s-.36)); g.box(x0, s, x1, s+.07, '#b9c6cc')
        for j in range(60): g.box(*(lambda X, Y: (X, Y, X+.05, Y+.03))(R.uniform(x0+.08, x1-.12), R.uniform(s-.34, s-.03)), R.choice(('#ffffff', '#cfe2ea', '#dbeaf0')))
        x = x0+.18
        while x < x1-.45:
            c = R.choice(('#8fa3b0', '#e8876a', '#6f8894', '#d9a06a', '#c2ccd2')); g.oval(x+.18, s-.17, .19, .075, c); g.oval(x+.18, s-.145, .16, .04, mix(c, '#ffffff', .55)); g.poly(c, (x+.33, s-.17), (x+.45, s-.26), (x+.45, s-.08)); g.oval(x+.06, s-.18, .014, .014, INK); x += .52
        for j in range(4): X = x0+.55+j*(x1-x0-.8)/3; g.poly('#f2d23c', (X, s-.02), (X+.09, s-.02), (X+.045, s-.10)); g.oval(X+.2, s-.05, .06, .03, '#4f9a4a')
    for i in range(5): x = x0+.4+i*(x1-x0-.8)/4; g.box(x-.12, y-1.75, x+.12, y-1.45, '#22363e'); g.line('#ffffff', .016, (x-.08, y-1.66), (x+.08, y-1.66)); g.line('#ffe27a', .016, (x-.08, y-1.56), (x+.04, y-1.56))

def books(g, R, x0, x1, y, C):
    for r in range(4):
        s = y-.05-r*.46; shelf(g, x0, x1, s, '#5a3a24'); x = x0+.03
        while x < x1-.12:
            if R.random() < .14 and x < x1-.4: c = R.choice(GAY); g.box(x+.03, s-.36, x+.30, s, c); g.box(x+.06, s-.30, x+.27, s-.24, CREAM); g.oval(x+.165, s-.12, .06, .06, R.choice(GAY)); x += .34; continue
            w, h = R.uniform(.035, .075), R.uniform(.24, .36); c = R.choice(GAY+['#7a2430', '#22405e', '#8a6a3a', '#2f5a44']); g.box(x, s-h, x+w, s, c); g.box(x, s-h+.05, x+w, s-h+.07, mix(c, '#ffe9b0', .6)); x += w+.006

def tapes(g, R, x0, x1, y, C):
    for r in range(4):
        s = y-.05-r*.45; shelf(g, x0, x1, s, '#2c2c34'); n = 15
        for i in range(n):
            a = x0+.03+i*(x1-x0-.05)/n; b = a+(x1-x0-.05)/n-.03; p, q, z = R.sample(GAY, 3); g.box(a, s-.36, b, s, p); g.box(a, s-.36, a+.03, s, INK); m = (a+b)/2+.015
            if i % 3 == 0: g.oval(m, s-.20, .065, .065, q)
            elif i % 3 == 1: g.poly(q, (a+.03, s-.08), (b, s-.08), (m, s-.29))
            else: g.box(m-.05, s-.28, m+.05, s-.10, q)
            g.box(a+.05, s-.06, b-.02, s-.03, z)

def bar(g, R, x0, x1, y, C):
    g.box(x0, y-1.95, x1, y-.8, mix(C[0], INK, .55))
    for r in range(2):
        s = y-1.0-r*.42; shelf(g, x0, x1, s, '#a9743c'); x = x0+.06
        while x < x1-.1:
            c = R.choice(('#2f7a4a', '#c9862a', '#8a2430', '#e8e2c8', '#3a6f94', '#d8502a')); g.box(x, s-.24, x+.07, s, c, .01); g.box(x+.022, s-.34, x+.048, s-.22, c); g.box(x, s-.16, x+.07, s-.07, CREAM); x += .105
    g.box(x0, y-.75, x1, y-.68, '#c98f4e'); g.box(x0, y-.68, x1, y, C[1])
    for i in range(6): a = x0+i*(x1-x0)/6; g.box(a+.04, y-.6, a+(x1-x0)/6-.04, y-.08, shade(C[1], .75))
    for i in range(4): x = x0+.45+i*(x1-x0-.9)/3; g.oval(x, y-.50, .17, .05, '#d8323a'); g.box(x-.015, y-.48, x+.015, y, '#d5d9dc')

def watches(g, R, x0, x1, y, C):
    for r in range(3):
        s = y-.18-r*.58; shelf(g, x0, x1, s, '#4a2f3a'); n = 7-r
        for i in range(n):
            x = x0+(i+.5)*(x1-x0)/n
            if (i+r) % 3 == 2: g.box(x-.11, s-.36, x+.11, s, '#8a5c34', .02); g.poly('#8a5c34', (x-.14, s-.34), (x+.14, s-.34), (x, s-.48)); rr = .085; Y = s-.2
            else: g.oval(x, s-.02, .13, .03, '#d9c0c8'); g.box(x-.045, s-.44, x+.045, s-.03, R.choice(('#7a4a2c', INK, '#a83a3a', '#2f4f6f'))); rr = .115; Y = s-.23
            g.oval(x, Y, rr+.02, rr+.02, '#e2bc5c'); g.oval(x, Y, rr, rr, '#fffdf4'); g.line(INK, .012, (x, Y), (x, Y-rr*.7)); g.line(INK, .014, (x, Y), (x+rr*.5, Y+rr*.15))

def pharmacy(g, R, x0, x1, y, C):
    for r in range(3):
        s = y-.45-r*.45; shelf(g, x0, x1, s, '#dfe8e4'); x = x0+.06
        while x < x1-.2:
            k = R.randrange(3); c = R.choice(('#2fa08a', '#f7f7f2', '#f2b7c4', '#5aa0d0', '#f2d06a'))
            if k: w = R.uniform(.09, .2); h = R.uniform(.14, .3); g.box(x, s-h, x+w, s, c); g.box(x, s-h*.62, x+w, s-h*.42, R.choice(('#1f6f60', '#ffffff', '#c84a5a')))
            else: w = .1; g.box(x, s-.22, x+w, s, c, .02); g.box(x+.025, s-.29, x+w-.025, s-.22, '#ffffff')
            x += w+.03
    for i, c in enumerate(('#2fae78', '#e84a6a', '#3a8fd0')): x = x0+.6+i*(x1-x0-1.2)/2; g.oval(x, y-.17, .16, .17, c); g.oval(x-.05, y-.23, .04, .05, mix(c, '#ffffff', .6)); g.box(x-.05, y-.42, x+.05, y-.32, '#e2bc5c')

def toys(g, R, x0, x1, y, C):
    for r in range(3):
        s = y-.05-r*.62; shelf(g, x0, x1, s, '#d9a25a'); n = 5
        for i in range(n):
            x = x0+(i+.5)*(x1-x0)/n; k = (i+r*2) % 5; c = GAY[(i*2+r*3) % 10]
            if k == 0: g.oval(x, s-.17, .14, .16, '#b07a44'); g.oval(x, s-.39, .115, .105, '#b07a44'); g.oval(x-.09, s-.48, .04, .04, '#b07a44'); g.oval(x+.09, s-.48, .04, .04, '#b07a44'); g.oval(x, s-.36, .05, .04, '#e6c08a'); g.oval(x-.04, s-.42, .012, .012, INK); g.oval(x+.04, s-.42, .012, .012, INK)
            elif k == 1: g.oval(x, s-.18, .18, .18, c); g.poly(mix(c, '#ffffff', .7), (x-.17, s-.23), (x+.17, s-.23), (x+.17, s-.13), (x-.17, s-.13))
            elif k == 2: g.box(x-.24, s-.2, x+.05, s-.06, c); g.box(x+.05, s-.32, x+.22, s-.06, shade(c, .8)); g.box(x-.18, s-.32, x-.12, s-.2, INK); [g.oval(x+q, s-.05, .055, .05, INK) for q in (-.17, -.02, .13)]
            elif k == 3: [g.box(x-.18+a*.12, s-.12-b*.12, x-.07+a*.12, s-.01-b*.12, GAY[(a+b*2+i) % 10]) for a in range(3) for b in range(3-a)]
            else: g.poly(c, (x, s-.52), (x+.14, s-.12), (x-.14, s-.12)); g.oval(x, s-.32, .045, .045, '#cfe8f2'); g.poly('#e8503f', (x-.2, s), (x-.1, s-.22), (x-.05, s-.1)); g.poly('#e8503f', (x+.2, s), (x+.1, s-.22), (x+.05, s-.1))

def shoes(g, R, x0, x1, y, C):
    for r in range(4):
        s = y-.06-r*.45; shelf(g, x0, x1, s, '#caa06a'); n = 6
        for i in range(n):
            x = x0+(i+.5)*(x1-x0)/n; c = R.choice(('#5a3220', INK, '#a86a34', '#8a2430', CREAM, '#2f4f6f'))
            for o in (.07, -.05): g.poly(shade(c, 1 if o < 0 else .7), (x-.2+o, s-.02), (x-.2+o, s-.2), (x-.08+o, s-.2), (x+.02+o, s-.11), (x+.17+o, s-.09), (x+.2+o, s-.02)); g.box(x-.2+o, s-.03, x+.2+o, s, INK)
            if r % 2 and i % 2: g.box(x-.2, s-.32, x+.18, s-.21, R.choice(GAY))

def brollies(g, R, x0, x1, y, C):
    for i in range(5):
        x = x0+(i+.5)*(x1-x0)/5; Y = y-1.28-.22*(i % 2); c, b = GAY[(i*3) % 10], GAY[(i*3+5) % 10]
        for k in range(6): a0, a1 = math.pi*k/6, math.pi*(k+1)/6; g.poly(c if k % 2 else b, (x, Y-.38), (x-.42*math.cos(a0), Y-.30*math.sin(a0)*1.0), (x-.42*math.cos(a1), Y-.30*math.sin(a1)))
        g.line('#6b4a30', .02, (x, Y-.05), (x, Y+.42)); g.ring(x+.04, Y+.42, .05, .018, '#6b4a30')
    for i in range(16): x = x0+.15+i*(x1-x0-.3)/15; c = GAY[(i*7) % 10]; g.poly(c, (x-.05, y-.62), (x+.05, y-.62), (x+.008, y-.08), (x-.008, y-.08)); g.line('#8a5c34', .02, (x, y-.62), (x, y-.76))
    g.box(x0, y-.24, x1, y, '#5a3a28')

def sweets(g, R, x0, x1, y, C):
    for r in range(3):
        s = y-.25-r*.55; shelf(g, x0, x1, s, '#f4ead2'); n = 9
        for i in range(n):
            x = x0+(i+.5)*(x1-x0)/n; c = GAY[(i*3+r) % 10]; g.box(x-.15, s-.36, x+.15, s, mix('#dfeef0', c, .25), .04); g.box(x-.13, s-.30, x+.13, s-.01, c, .03)
            for j in range(14): g.oval(x+R.uniform(-.11, .11), s-R.uniform(.03, .28), .022, .022, mix(c, R.choice(('#ffffff', INK, '#ffe27a')), .45))
            g.box(x-.11, s-.43, x+.11, s-.35, '#c8323a' if i % 2 else '#e2bc5c')

def antiques(g, R, x0, x1, y, C):
    g.box(x0, y-.12, x1, y, '#4a2a22'); m = x1-x0
    g.box(x0+.1, y-1.85, x0+.65, y-.12, '#7a4a2a', .04); g.oval(x0+.375, y-1.5, .19, .19, '#e2bc5c'); g.oval(x0+.375, y-1.5, .165, .165, '#fffdf4'); g.line(INK, .014, (x0+.375, y-1.5), (x0+.375, y-1.62)); g.line(INK, .014, (x0+.375, y-1.5), (x0+.45, y-1.46)); g.box(x0+.24, y-1.15, x0+.51, y-.35, '#2a1a14'); g.oval(x0+.375, y-.55, .08, .08, '#e2bc5c')
    for i in range(3): a = x0+m*.27+i*.72; c = GAY[i*3]; g.box(a, y-1.85, a+.6, y-1.2, '#c99a48'); g.box(a+.07, y-1.78, a+.53, y-1.27, ('#8fb6c8', '#d8c08a', '#6f8a5a')[i]); g.poly(('#4a7a5a', '#9a5a3a', '#3a5a3a')[i], (a+.07, y-1.27), (a+.07, y-1.45), (a+.3, y-1.6), (a+.53, y-1.42), (a+.53, y-1.27))
    a = x0+m*.30; g.box(a, y-.75, a+1.1, y-.66, '#a83a4a'); g.box(a, y-1.1, a+.14, y-.66, '#8a2a3a'); g.box(a, y-.66, a+1.1, y-.45, '#c84a5a', .04); [g.box(a+q, y-.45, a+q+.06, y-.12, '#6b4a30') for q in (.03, 1.0)]
    for i in range(4): x = x1-1.5+i*.42; c = ('#3a6f94', '#e8e2d0', '#b8623a', '#3f7f5c')[i]; g.oval(x, y-.36, .13, .2, c); g.box(x-.05, y-.68, x+.05, y-.5, c); g.box(x-.12, y-.40, x+.12, y-.35, mix(c, '#ffffff', .6))
    x = x1-.35; g.box(x-.02, y-1.4, x+.02, y-.12, '#e2bc5c'); g.poly('#ffe2a0', (x-.12, y-1.75), (x+.12, y-1.75), (x+.26, y-1.38), (x-.26, y-1.38))

def cafe(g, R, x0, x1, y, C):
    g.box(x0, y-1.95, x1, y-.0, mix('#7a4a30', C[0], .25)); g.box(x0+.2, y-1.85, x0+1.7, y-1.15, '#22302c')
    for j in range(5): g.line(CREAM, .022, (x0+.32, y-1.72+j*.12), (x0+.95+.12*(j % 3), y-1.72+j*.12)); g.line('#ffd86a', .022, (x0+1.38, y-1.72+j*.12), (x0+1.56, y-1.72+j*.12))
    shelf(g, x0+1.95, x1-.1, y-1.35); [(g.oval(x0+2.12+i*.23, y-1.40, .075, .05, GAY[i % 10]), g.box(x0+2.05+i*.23, y-1.44, x0+2.19+i*.23, y-1.39, GAY[i % 10])) for i in range(int((x1-x0-2.2)/.23))]
    a = x0+2.05; g.box(a, y-1.12, a+1.0, y-.72, '#c9ced2', .04); g.box(a+.05, y-1.18, a+.95, y-1.10, '#b8323a'); [g.oval(a+.2+i*.3, y-.93, .06, .06, INK) for i in range(3)]
    g.box(x0, y-.72, x1, y-.64, '#e6c48a'); g.box(x0, y-.64, x1, y, C[1]); [g.box(x0+i*.3, y-.64, x0+i*.3+.15, y, shade(C[1], .82)) for i in range(int((x1-x0)/.3))]
    for i in range(3): x = x0+.45+i*.55; g.oval(x, y-.80, .16, .12, ('#d9974a', '#f7c6d3', '#7a4630')[i]); g.box(x-.2, y-.73, x+.2, y-.71, '#ffffff')

def lamps(g, x0, x1, y, c, n=3):
    for i in range(n): x = x0+(x1-x0)*(i+.5)/n; g.line(INK, .015, (x, 1.6), (x, y)); g.poly(c, (x-.05, y), (x+.05, y), (x+.17, y+.13), (x-.17, y+.13)); g.oval(x, y+.14, .06, .03, '#fff6d8')
def person(g, x, y, top, legs, skin, up=0):
    """Someone dancing, their feet at y, one arm or both up."""
    g.line(legs, .10, (x-.10, y), (x-.03, y-.62)); g.line(legs, .10, (x+.14, y-.03), (x+.03, y-.62)); g.box(x-.13, y-1.08, x+.13, y-.58, top, .05)
    g.line(skin, .06, (x-.11, y-1.02), (x-.32, y-(1.42 if up else .82))); g.line(skin, .06, (x+.11, y-1.02), (x+.30, y-1.40)); g.oval(x, y-1.22, .095, .12, skin); g.oval(x, y-1.30, .12, .08, INK)
def club(g, R, x0, x1, y, C):
    g.fade(x0, 1.6, x1, y, C[0], '#1a1030'); m = (x0+x1)/2
    for i, c in enumerate(('#ff4fd8', '#22d4f0', '#ffb52e', '#7a4cff')): x = x0+(x1-x0)*(i+.5)/4; g.poly(mix(C[0], c, .45), (m-.04, 1.75), (m+.04, 1.75), (x+.3, y), (x-.3, y))
    for i in range(8):
        for j in range(3): g.box(x0+(x1-x0)*i/8, y-.27+j*.09, x0+(x1-x0)*(i+1)/8-.02, y-.19+j*.09, ('#ff4fd8', '#22d4f0', '#ffe14a', '#8a5cff')[(i+j*3) % 4])
    for i in range(4): person(g, x0+.35+(x1-x0-.7)*i/3, y-.10+.05*(i % 2), ('#22d4f0', '#ffe14a', '#ff4f8a', '#f4ead2')[i], ('#f4ead2', '#6a2a8a', '#2a4a9a', '#e8503f')[i], ('#d9b08c', '#8a5c40', '#e6c3a2', '#b07a54')[i], i % 2)
    g.oval(m, 1.86, .20, .20, '#cfd6e6')
    for i in range(-2, 3): g.line('#8a94b0', .012, (m-.19, 1.86+i*.07), (m+.19, 1.86+i*.07)); g.line('#8a94b0', .012, (m+i*.07, 1.67), (m+i*.07, 2.05))
def dining(g, R, x0, x1, y, C):
    g.box(x0, 1.6, x1, y-.75, mix(C[0], '#f0d8b0', .25)); g.box(x0, y-1.05, x1, y-1.0, C[0]); lamps(g, x0, x1, 1.95, C[1], 3)
    for i in range(2): x = x0+(x1-x0)*(.3+.42*i); g.box(x-.28, 2.18, x+.28, 2.50, '#5a3a24'); g.box(x-.24, 2.22, x+.24, 2.46, GAY[(i*3+5) % 10]); g.poly('#f4ead2', (x-.24, 2.46), (x-.02, 2.30), (x+.24, 2.46))
    n = 2 if x1-x0 < 3 else 3
    for i in range(n):
        x = x0+(x1-x0)*(i+.5)/n
        for k in (-1, 1): g.box(x+k*.50-.04, y-.98, x+k*.50+.04, y, '#5a3420'); g.box(min(x+k*.50, x+k*.26), y-.48, max(x+k*.50, x+k*.26), y-.42, '#5a3420'); g.box(x+k*.27-.02, y-.42, x+k*.27+.02, y, '#5a3420')
        g.poly(C[1], (x-.36, y-.74), (x+.36, y-.74), (x+.40, y-.34), (x-.40, y-.34)); g.box(x-.36, y-.76, x+.36, y-.72, '#ffffff'); g.box(x-.03, y-.34, x+.03, y, INK)
        g.box(x-.03, y-.95, x+.03, y-.76, '#3a6a4a'); g.oval(x, y-1.0, .03, .05, '#ffd060'); g.oval(x-.2, y-.78, .10, .025, '#f4f4f4'); g.oval(x+.2, y-.78, .10, .025, '#f4f4f4')
def pizza(g, R, x0, x1, y, C):
    m = x1-.75; dining(g, R, x0, x1-1.45, y, C) if x1-x0 > 2.9 else None; g.box(x1-1.4, 1.65, x1, y, '#b8573a')
    for j in range(8): g.line('#d98a5e', .012, (x1-1.4, 1.8+j*.22), (x1, 1.8+j*.22))
    g.oval(m, 2.62, .48, .40, '#3a1c14'); g.box(m-.48, 2.62, m+.48, 2.84, '#3a1c14'); g.oval(m, 2.76, .34, .16, '#ff8a2a'); g.oval(m, 2.80, .20, .10, '#ffe07a'); g.box(m-.6, 2.84, m+.6, 2.92, '#e6d9bb'); g.oval(m, 3.12, .26, .10, '#e8b45a'); g.oval(m, 3.11, .21, .075, '#d8402c'); [g.oval(m-.12+i*.08, 3.10+.03*(i % 2), .03, .015, '#f7ecd0') for i in range(4)]
def counter(g, R, x0, x1, y, C):
    """A takeaway: its menus lit over the counter."""
    g.box(x0, 1.65, x1, y, mix(C[0], '#ffffff', .25)); n = max(2, int((x1-x0)/.85))
    for i in range(n):
        a = x0+(x1-x0)*i/n+.04; b = x0+(x1-x0)*(i+1)/n-.04; g.box(a, 1.72, b, 2.18, '#fff0c0'); g.box(a, 1.72, b, 1.80, C[1]); g.oval((a+b)/2-.12, 1.98, .11, .10, GAY[i*3 % 10])
        for j in range(3): g.line('#7a5a40', .016, ((a+b)/2+.04, 1.90+j*.09), (b-.06, 1.90+j*.09))
    g.box(x0, y-.98, x1, y-.90, '#c9ced2'); g.box(x0, y-.90, x1, y, C[0]); [g.box(x0+i*.36, y-.90, x0+i*.36+.18, y-.72, '#ffffff') for i in range(int((x1-x0)/.36))]
    for i in range(int((x1-x0)/.6)): x = x0+.3+i*.6; g.box(x-.16, y-1.12, x+.16, y-.98, ('#b8573a', '#f2b134', '#e8dcc0')[i % 3], .04); g.line('#ffffff', .016, (x-.06, y-1.2), (x-.03, y-1.32), (x-.07, y-1.42))
def pub(g, R, x0, x1, y, C):
    g.box(x0, 1.6, x1, y, mix('#4a2a18', C[0], .3)); shelf(g, x0, x1, 2.15); shelf(g, x0, x1, 1.88)
    for i in range(int((x1-x0)/.16)): x = x0+.1+i*.16; g.box(x-.035, 1.95, x+.035, 2.15, GAY[(i*7) % 10]); g.oval(x, 1.82, .05, .055, '#f0e6cc')
    g.box(x0, y-1.05, x1, y-.97, '#8a5a34'); g.box(x0, y-.97, x1, y, '#5a3018'); [g.box(x0+.08+i*.5, y-.85, x0+.46+i*.5, y-.12, '#6e3e20') for i in range(int((x1-x0)/.5))]
    for i in range(3): x = x0+(x1-x0)*(.24+.24*i); g.box(x-.05, y-1.42, x+.05, y-1.05, '#e2bc5c', .03); g.box(x-.045, y-1.62, x+.045, y-1.42, GAY[i*2], .03)
    for i in range(2): x = x0+(x1-x0)*(.36+.26*i); g.box(x-.055, y-1.23, x+.055, y-1.05, '#e0902a'); g.box(x-.06, y-1.27, x+.06, y-1.21, '#fff6e2')
def grocer(g, R, x0, x1, y, C):
    kinds = ('#d8342e', '#f08a3c', '#5a9a3c', '#f2c83a', '#7a3a7a', '#8ac04a', '#c8502a', '#e8d8a0')
    for j in range(3):
        n = max(2, int((x1-x0)/.62)); Y = y-.18-j*.46
        for i in range(n):
            a = x0+(x1-x0)*i/n+.02; b = x0+(x1-x0)*(i+1)/n-.02; c = kinds[(i*3+j*5) % 8]
            for q in range(14): g.oval(a+.07+(b-a-.14)*((q*.37) % 1), Y-.07-.10*((q*.61) % 1), .062, .06, shade(c, .85+.3*((q*.7) % 1)))
            g.box(a, Y-.05, b, Y+.13, '#b8864a'); g.box(a, Y+.03, b, Y+.045, '#8a5e30'); g.box((a+b)/2-.09, Y-.02, (a+b)/2+.09, Y+.07, '#ffffff')
    for i in range(int((x1-x0)/.42)): x = x0+.22+i*.42; g.line('#5a7a3a', .02, (x, 1.6), (x, 1.75)); [g.oval(x+dx, 1.80+dy, .055, .055, ('#c8a0d0', '#e8dcc0', '#c8402a')[i % 3]) for dx, dy in ((-.05, 0), (.05, .02), (0, .09), (-.03, .17), (.04, .18))]
def tea(g, R, x0, x1, y, C):
    g.box(x0, 1.6, x1, y, mix(C[0], '#fff4e4', .72)); [g.box(x0+i*.34, 1.6, x0+i*.34+.05, y, mix(C[0], '#ffffff', .5)) for i in range(int((x1-x0)/.34)+1)]
    for j in range(2):
        shelf(g, x0+.08, x1-.08, 2.02+j*.40, '#9a6a44')
        for i in range(int((x1-x0-.3)/.34)):
            x = x0+.28+i*.34; c = GAY[(i*3+j*4) % 10]; Y = 2.02+j*.40
            if (i+j) % 2: g.box(x-.10, Y-.24, x+.10, Y, c, .02); g.box(x-.07, Y-.17, x+.07, Y-.07, CREAM)
            else: g.oval(x, Y-.10, .11, .10, c); g.line(c, .03, (x+.09, Y-.10), (x+.17, Y-.18)); g.oval(x, Y-.21, .03, .025, c)
    m = (x0+x1)/2; g.box(x0+.2, y-.62, x1-.2, y-.56, '#ffffff'); g.poly('#ffffff', (x0+.2, y-.56), (x1-.2, y-.56), (x1-.14, y-.2), (x0+.14, y-.2)); g.line(C[0], .02, (x0+.17, y-.28), (x1-.17, y-.28))
    g.box(m-.01, y-1.12, m+.01, y-.62, '#c9ced2')
    for j, r in enumerate((.34, .26, .17)): g.box(m-r, y-.66-j*.17, m+r, y-.64-j*.17, '#e9edf0'); [g.oval(m-r+.07+i*.13, y-.70-j*.17, .05, .045, ('#e86f9a', '#d9974a', '#f7ecd0', '#7a4630')[(i+j) % 4]) for i in range(int(r*2/.13))]
    for k in (-1, 1): g.oval(m+k*.62, y-.68, .10, .06, C[1]); g.box(m+k*.62-.13, y-.63, m+k*.62+.13, y-.61, C[1])
def deli(g, R, x0, x1, y, C):
    for i in range(int((x1-x0)/.24)): x = x0+.14+i*.24; g.line('#e8dcc0', .012, (x, 1.6), (x, 1.72)); g.oval(x, 1.88, .06 if i % 2 else .085, .17 if i % 2 else .13, '#a8402c' if i % 2 else '#f2d88a')
    for j in range(2):
        shelf(g, x0, x1, 2.52+j*.42)
        for i in range(int((x1-x0)/.32)): x = x0+.18+i*.32; Y = 2.52+j*.42; g.oval(x, Y-.10, .13, .10, ('#f0c040', '#e8b030', '#f7ecc8')[(i+j) % 3]) if (i+j) % 3 else g.box(x-.07, Y-.24, x+.07, Y, ('#d8342e', '#5a7a3a', '#e8a030')[i % 3], .02)
    g.box(x0, y-.42, x1, y-.38, '#ffffff'); g.box(x0, y-.38, x1, y, C[0])
def bank(g, R, x0, x1, y, C):
    g.box(x0, 1.6, x1, y, '#e8e0cc'); m = (x0+x1)/2; g.oval(m, 2.05, .24, .24, C[0]); g.ring(m, 2.05, .19, .02, '#e2bc5c'); g.box(m-.02, 1.92, m+.02, 2.06, '#e2bc5c'); g.box(m, 2.04, m+.10, 2.07, '#e2bc5c')
    g.box(x0, y-1.0, x1, y-.92, '#6a3a24'); g.box(x0, y-.92, x1, y, C[0]); n = 3
    for i in range(n+1): x = x0+(x1-x0)*i/n; g.box(x-.03, y-1.62, x+.03, y-1.0, '#e2bc5c')
    g.box(x0, y-1.66, x1, y-1.60, '#e2bc5c')
    for k in (0, 1): x = x0+.22 if k == 0 else x1-.22; g.box(x-.12, y-.26, x+.12, y, '#b8573a'); [g.poly('#3f7f4c', (x, y-.26), (x+dx, y-.80), (x+dx+.09, y-.72)) for dx in (-.26, -.12, .04, .18)]
def hotel(g, R, x0, x1, y, C):
    g.box(x0, 1.6, x1, y, mix(C[0], '#fff0d8', .6)); a = x0+.1; b = x0+(x1-x0)*.58; g.box(a, 1.80, b, 2.44, '#6a3a24')
    for j in range(3):
        for i in range(6): X = a+(b-a)*(i+.5)/6; g.box(X-.07, 1.85+j*.20, X+.07, 1.99+j*.20, '#3a1c14'); g.oval(X, 1.90+j*.20, .02, .025, '#e2bc5c'); g.box(X-.01, 1.92+j*.20, X+.01, 1.97+j*.20, '#e2bc5c')
    g.box(a-.05, y-.98, b+.1, y-.90, '#f4ead2'); g.box(a-.05, y-.90, b+.1, y, C[1]); g.oval(b-.15, y-1.01, .08, .05, '#e2bc5c'); g.box(a+.2, y-1.14, a+.5, y-.98, '#ffffff')
    x = b+.36; g.box(x-.11, y-.30, x+.11, y, '#e6d9bb'); [g.line('#3f8a54', .05, (x, y-.30), (x+dx*.5, y-1.0), (x+dx, y-.86)) for dx in (-.34, -.18, .02, .18, .32)]; g.box(b+.62, y-.44, x1, y-.10, C[0], .06); g.box(b+.62, y-.74, x1, y-.40, shade(C[0], .85), .08)
def boats(g, R, x0, x1, y, C):
    g.box(x0, 1.6, x1, y, '#dcebe8')
    for i in range(int((x1-x0)/.42)): x = x0+.2+i*.42; g.line('#c89a5a', .035, (x, 1.7), (x, 3.0)); g.oval(x, 1.88, .07, .20, ('#e8503f', '#1f6fa8', '#f2b134')[i % 3])
    m = (x0+x1)/2; w = (x1-x0)/2-.06; g.poly(C[0], (m-w, y-.62), (m+w, y-.62), (m+w*.78, y-.14), (m-w*.80, y-.14)); g.poly('#ffffff', (m-w, y-.62), (m+w, y-.62), (m+w*.96, y-.52), (m-w*.97, y-.52)); g.box(m-w*.6, y-.14, m-w*.5, y, '#8a5e30'); g.box(m+w*.5, y-.14, m+w*.6, y, '#8a5e30')
    for i in range(2): X = x0+.45+i*(x1-x0-.9); g.ring(X, 2.52, .20, .085, '#e8502c'); [g.box(X+dx-.03, 2.52+dy-.03, X+dx+.03, 2.52+dy+.03, '#ffffff') for dx, dy in ((-.15, 0), (.15, 0), (0, -.15), (0, .15))]
def chandler(g, R, x0, x1, y, C):
    for i in range(int((x1-x0)/.55)): x = x0+.28+i*.55; [g.ring(x, 1.98, r, .035, ('#e8dcc0', '#d8a24a', '#2f6fb8')[i % 3]) for r in (.08, .13, .18)]
    for j in range(2):
        shelf(g, x0, x1, 2.62+j*.42)
        for i in range(int((x1-x0)/.36)): x = x0+.2+i*.36; Y = 2.62+j*.42; g.box(x-.08, Y-.20, x+.08, Y, '#c88a3a' if (i+j) % 2 else '#c8322e', .02); g.oval(x, Y-.22, .05, .05, '#ffe9a0' if (i+j) % 2 else '#e9edf0')
    x = (x0+x1)/2; g.line('#5a6068', .05, (x, y-.42), (x, y-.04)); g.line('#5a6068', .05, (x-.18, y-.14), (x-.10, y-.05), (x, y-.03), (x+.10, y-.05), (x+.18, y-.14)); g.line('#5a6068', .04, (x-.10, y-.34), (x+.10, y-.34))
def tyres(g, R, x0, x1, y, C):
    g.box(x0, 1.6, x1, y, '#8a8f94'); g.box(x0, 1.6, x1, 1.9, C[0]); [g.box(x0+i*.4, 1.72, x0+i*.4+.2, 1.80, '#ffffff') for i in range(int((x1-x0)/.4))]
    for i in range(int((x1-x0)/.62)):
        x = x0+.32+i*.62; n = 5 if i % 2 else 7
        if i % 3 == 1: g.oval(x, 2.35, .26, .26, '#22242a'); g.oval(x, 2.35, .15, .15, '#c9ced2'); [g.line('#6a7078', .03, (x, 2.35), (x+.14*math.cos(a), 2.35+.14*math.sin(a))) for a in (0, 1.26, 2.51, 3.77, 5.03)]
        for j in range(n if i % 3 != 1 else 4): g.box(x-.26, y-.17*(j+1)+.015, x+.26, y-.17*j, '#22242a', .05); g.box(x-.22, y-.17*(j+1)+.07, x+.22, y-.17*(j+1)+.085, '#4a4e58')
def garage(g, R, x0, x1, y, C):
    """A workshop: a car up on its lift, the tools behind."""
    g.box(x0, 1.6, x1, y, '#b8bcc0'); g.box(x0, y-.5, x1, y, '#80868c'); m = (x0+x1)/2; w = min(1.15, (x1-x0)/2-.12)
    for i in range(int((x1-x0)/.2)): x = x0+.1+i*.2; g.line('#5a6068', .03, (x, 1.70), (x, 1.88+.08*(i % 3))); g.oval(x, 1.70, .035, .035, ('#c8322e', '#c9ced2')[i % 2])
    g.box(m-w*.62, 2.86, m-w*.52, y, '#f2b134'); g.box(m+w*.52, 2.86, m+w*.62, y, '#f2b134'); g.box(m-w, 2.80, m+w, 2.87, '#4a4e58')
    g.poly(C[0], (m-w, 2.68), (m-w, 2.42), (m-w*.55, 2.38), (m-w*.30, 2.12), (m+w*.40, 2.12), (m+w*.62, 2.38), (m+w, 2.42), (m+w, 2.68)); g.poly('#dff0f6', (m-w*.46, 2.38), (m-w*.27, 2.17), (m+.0, 2.17), (m+.0, 2.38)); g.poly('#dff0f6', (m+.05, 2.38), (m+.05, 2.17), (m+w*.36, 2.17), (m+w*.52, 2.38))
    for k in (-1, 1): g.oval(m+k*w*.60, 2.68, .16, .16, '#22242a'); g.oval(m+k*w*.60, 2.68, .08, .08, '#c9ced2')
    g.box(x0+.08, y-.62, x0+.50, y, '#c8322e'); [g.box(x0+.12, y-.56+i*.15, x0+.46, y-.46+i*.15, '#e86a5a') for i in range(4)]; g.box(x1-.36, y-.5, x1-.08, y, '#2f6fb8', .04)
def tools(g, R, x0, x1, y, C):
    g.box(x0, 1.62, x1, 2.75, '#d8b47a'); [g.oval(x0+.1+i*.16, 1.70+j*.16, .012, .012, '#8a6438') for i in range(int((x1-x0)/.16)) for j in range(7)]
    for i in range(int((x1-x0)/.30)):
        x = x0+.18+i*.30; k = i % 4; c = GAY[i % 10]
        if k == 0: g.box(x-.02, 1.86, x+.02, 2.40, '#a8703a'); g.box(x-.11, 1.78, x+.11, 1.90, '#5a6068')
        elif k == 1: g.poly('#c9ced2', (x-.05, 1.80), (x+.09, 1.80), (x+.02, 2.30), (x-.05, 2.30)); g.box(x-.08, 2.28, x+.08, 2.44, c, .03)
        elif k == 2: g.box(x-.05, 1.78, x+.05, 1.98, c, .03); g.box(x-.015, 1.98, x+.015, 2.38, '#8a8f94')
        else: g.line('#5a6068', .045, (x, 1.90), (x, 2.36)); g.ring(x, 1.86, .07, .035, '#5a6068')
    for i in range(int((x1-x0)/.32)): x = x0+.18+i*.32; [(g.box(x-.12, y-.02-.27*(j+1), x+.12, y-.03-.27*j, '#e9edf0', .02), g.box(x-.12, y-.02-.27*j-.19, x+.12, y-.02-.27*j-.08, GAY[(i*3+j) % 10])) for j in range(2)]
def timber(g, R, x0, x1, y, C):
    g.box(x0, 1.6, x1, y, '#c8b890'); [g.box(x0+.06+i*.13, 1.75+.12*(i % 4), x0+.16+i*.13, y-.52, shade('#d8a860', .8+.08*(i % 5))) for i in range(int((x1-x0)*.55/.13))]
    for i in range(4): a = x1-.95; [g.box(a+k*.30+(.12 if i % 2 else 0), y-.60-.13*i, a+k*.30+.27+(.12 if i % 2 else 0), y-.49-.13*i, '#b8573a') for k in range(2)]
    for i in range(int((x1-x0)/.6)): x = x0+.32+i*.6; g.box(x-.26, y-.42, x+.26, y-.24, '#d8d2c4', .05); g.box(x-.26, y-.22, x+.26, y-.03, '#c8c2b4', .05); g.box(x-.12, y-.38, x+.12, y-.28, C[0])

GOODS = {f.__name__: f for f in (club, dining, pizza, counter, pub, grocer, tea, deli, bank, hotel, boats, chandler, tyres, garage, tools, timber,
         clothes, records, bread, gelato, surf, cycles, flowers, screens, fish, books, tapes, bar, watches, pharmacy, toys, shoes, brollies, sweets, antiques, cafe)}

# ---- the shops: name, lettering, board, letters, frame, light, goods and their colours, door (left, right or middle),
# awning (its two colours, or none), what stands outside (the kit's parts `shop.<word>`), trade, and (where it has one) which
# of the base's neon signs it lights. One sheet a kind of street, so a zone's shops are its own (the kit's `zones`).
VELORA = [
 ('SALTY SPROCKET', 'clarendon', '#12385c', '#ffe9b8', '#f2ead6', '#ffdca0', 'cafe', ['#e8503f', '#1f5f7a'], 'r', ('#e8503f', CREAM), 'cafe', 'cafe'),
 ('SCARPE LEGGERE', 'gill', '#7c1a3a', '#ffe9d0', '#4a1c2c', '#fff0cc', 'shoes', GAY, 'l', None, None, 'shoes'),
 ('SECOND WIND BREAD', 'rockwell', '#5a2f1c', '#ffdf9a', '#e9d3a8', '#ffd48a', 'bread', GAY, 'r', ('#d9862e', CREAM), 'bread', 'baker'),
 ('ORTO DI NINO', 'painter', '#3f7f3c', '#fff4d0', '#f0e6c8', '#fff4d8', 'grocer', GAY, 'l', ('#3f8a44', '#ffffff'), None, 'greengrocer'),
 ('DERAILLEUR BOOKS', 'georgia', '#234d3c', '#f6dfa0', '#173428', '#ffe2a8', 'books', GAY, 'r', ('#234d3c', '#d9c08a'), 'books', 'books'),
 ('LA TEIERA BLU', 'brush', '#cfe6ea', '#1f4f86', '#ffffff', '#fff0d2', 'tea', ['#3f7fb8', '#2f5f9a'], 'r', ('#3f7fb8', '#ffffff'), 'cafe', 'tea'),
 ('MODA VELORA', 'bodoni', '#1b1a1f', '#ffc9da', '#e2bc5c', '#ffe6ea', 'clothes', ['#ff5a8a', '#36b8c0', '#f2b134', '#7a4aa8'], 'm', None, None, 'clothes'),
 ('Blooming Cadence', 'brush', '#2f6a4c', '#ffe3ec', '#efe6d0', '#fff2d0', 'flowers', GAY, 'r', ('#2f7a54', CREAM), 'flowers', 'florist'),
 ('FARMACIA SOL', 'rounded', '#f7f7f2', '#12805c', '#12805c', '#f0fff6', 'pharmacy', GAY, 'l', None, None, 'chemist'),
 ('GELATO VELA', 'futura', '#ff8fae', '#ffffff', '#ffffff', '#fff4e4', 'gelato', ['#ff8fae'], 'l', ('#ff8fae', '#ffffff'), 'gelato', 'gelato'),
 ('TICK & CRANK', 'typewriter', '#efe3c8', '#5a2a3a', '#5a2a3a', '#fff0d0', 'watches', GAY, 'r', None, None, 'watches'),
 ('DISPENSA CONTI', 'copper', '#7a2a1c', '#f7dfa8', '#e6d3a8', '#ffe0a0', 'deli', ['#7a2a1c'], 'r', ('#b8402c', CREAM), None, 'deli'),
 ('TEETOTUM TOYS', 'rounded', '#ffcf3a', '#c8322e', '#2f6fb8', '#fff2c8', 'toys', GAY, 'r', ('#c8322e', '#ffcf3a'), None, 'toys'),
 ('CHAINRING CYCLES', 'avenir', '#c8322e', '#ffffff', '#22262e', '#fff6e2', 'cycles', ['#f2b134', '#2f8fa3', '#e86f9a'], 'l', ('#22304e', '#ffffff'), None, 'cycles'),
 ('BANCA DEL FARO', 'copper', '#1f3f5c', '#f0d48a', '#2a4a66', '#fff4dc', 'bank', ['#1f3f5c'], 'm', None, None, 'bank'),
 ('DOLCE VOLATA', 'clarendon', '#f7dfe6', '#a8284a', '#a8284a', '#fff0e4', 'sweets', GAY, 'l', ('#d84a72', '#ffffff'), None, 'sweets')]
VELORA_NIGHT = [
 ('CLUB AZZURRO', 'phosphate', '#101a4a', '#5ad8ff', '#0c1230', '#b0b8ff', 'club', ['#1a2a7a'], 'l', None, None, 'club', 6),
 ('TRATTORIA LUNA', 'clarendon', '#5a1a24', '#ffe2a0', '#3a1a18', '#ffc070', 'dining', ['#8a3a2a', '#d8342e'], 'r', ('#8a2430', CREAM), 'cafe', 'restaurant'),
 ('PIXEL PIER', 'phosphate', '#2a1758', '#5af0ff', '#14102a', '#c9a0ff', 'screens', ['#ff4f9a', '#2fb8d0', '#f2a02e', '#6a4ad0'], 'r', None, None, 'arcade', 0),
 ('BAR BIDON', 'gill', '#7a1c34', '#ffd9a0', '#3a1a20', '#ffb85a', 'bar', ['#8a2a4a', '#3a5a4a'], 'r', ('#7a1c34', '#f2c9a0'), 'cafe', 'bar'),
 ('PIZZERIA STELLA', 'painter', '#1f6a44', '#ffffff', '#f4ead2', '#ffd08a', 'pizza', ['#2f7a4c', '#d8342e'], 'l', ('#d8342e', '#ffffff'), 'cafe', 'restaurant', 7),
 ('Backpedal Records', 'painter', '#f2b134', '#1d1b1c', '#1d1b1c', '#fff0cc', 'records', GAY, 'r', None, None, 'records'),
 ('DISCO MERIDIANA', 'futura', '#4a1060', '#ff8fe8', '#1e0a2c', '#ffa8f0', 'club', ['#6a1a7a'], 'm', None, None, 'club', 6),
 ('RAMEN RIVIERA', 'impact', '#c8322e', '#ffe9b8', '#2a1c1c', '#ffd890', 'counter', ['#a82a28', '#2a1c1c'], 'l', ('#a82a28', '#f2c9a0'), None, 'late-food', 4),
 ('THE LAST LAP', 'gill', '#16382a', '#e2bc5c', '#12281e', '#ffc46a', 'pub', ['#1f4a38'], 'r', None, None, 'pub'),
 ('VIDEO VELA', 'impact', '#e8452f', '#ffe14a', '#1d2a5a', '#e8f0ff', 'tapes', GAY, 'l', None, None, 'video', 5),
 ('OSTERIA NOTTURNA', 'bodoni', '#22284a', '#f7dfa8', '#22284a', '#ffc880', 'dining', ['#2a3a6a', '#f0d48a'], 'r', ('#22305c', '#f0d48a'), 'cafe', 'restaurant'),
 ('COCKTAIL LAMPARA', 'phosphate', '#0f5a60', '#ffb8d8', '#0a3a40', '#ffb0c8', 'bar', ['#0f7a80', '#d84a8a'], 'l', None, None, 'bar'),
 ('PANINI NOTTE', 'rockwell', '#f2a02e', '#3a1a14', '#3a1a14', '#ffe0a0', 'counter', ['#d8762c', '#7a2a1c'], 'r', ('#c8502a', '#ffe2a0'), None, 'late-food', 3),
 ('SALA GIOCHI TILT', 'impact', '#16184a', '#ffe14a', '#0e1030', '#a8c0ff', 'screens', ['#f2b134', '#ff4f9a', '#3fd8a0', '#2fb8d0'], 'm', None, None, 'arcade', 0),
 ('BIRRERIA TANDEM', 'clarendon', '#6a3a1a', '#ffe2a0', '#4a2814', '#ffc870', 'pub', ['#8a4a24'], 'l', ('#8a4a24', CREAM), 'cafe', 'pub'),
 ('TAVOLA ARGENTO', 'futura', '#c9ced2', '#c8203c', '#5a6068', '#ffe8d0', 'counter', ['#c8324c', '#2f8fa3'], 'r', None, None, 'late-food', 1)]
VELORA_QUAY = [
 ("NEPTUNE'S LARDER", 'copper', '#e9f3f2', '#0f4f78', '#17486a', '#e4faff', 'fish', GAY, 'l', ('#1f6fa8', '#ffffff'), 'fish', 'fishmonger'),
 ('HOTEL BELVEDERE', 'bodoni', '#f7ecd0', '#8a2430', '#c8a050', '#ffe6b8', 'hotel', ['#b8402c', '#8a2430'], 'r', ('#a82a38', CREAM), None, 'hotel'),
 ('KNOCKABOUT SURF', 'phosphate', '#0f8f95', '#fff2c0', '#0b4a52', '#d8fff4', 'surf', GAY, 'r', None, 'surf', 'surf'),
 ('RISTORANTE AL MOLO', 'clarendon', '#1f5f94', '#ffffff', '#f4f0e4', '#ffd8a0', 'dining', ['#3f7fa8', '#1f6fa8'], 'l', ('#1f6fa8', '#ffffff'), 'cafe', 'seafood'),
 ('NOLEGGIO BARCHE', 'din', '#ffffff', '#1f5fa8', '#1f5fa8', '#f0faff', 'boats', ['#d8402c'], 'r', None, None, 'boat-hire'),
 ('GELATI ONDA', 'rounded', '#7fd0d8', '#ffffff', '#ffffff', '#fff4e4', 'gelato', ['#5ab8c8'], 'l', ('#5ab8c8', '#ffffff'), 'gelato', 'gelato'),
 ('VELERIA SCOTTA', 'avenir', '#22304e', '#ffd860', '#22304e', '#f4f8ff', 'chandler', ['#22304e'], 'r', None, None, 'chandler'),
 ('LA SPIGOLA', 'brush', '#0f6a6a', '#fff0c8', '#0f4a4c', '#ffd8a0', 'dining', ['#2f8f8a', '#f4ead2'], 'r', ('#148a86', CREAM), 'cafe', 'seafood'),
 ('PENSIONE GABBIANO', 'gill', '#2f7fb8', '#ffffff', '#1f5080', '#ffe6b8', 'hotel', ['#3f8fc0', '#1f5f94'], 'l', ('#2f7fb8', '#ffffff'), None, 'hotel'),
 ('PESCHERIA NANNI', 'painter', '#d8402c', '#ffffff', '#f4f0e4', '#e4faff', 'fish', GAY, 'r', ('#d8402c', '#ffffff'), 'fish', 'fishmonger'),
 ('CAFFÈ DEL PORTO', 'futura', '#e8a83a', '#4a2414', '#5a2c18', '#ffdca0', 'cafe', ['#c8502a', '#7a3a1c'], 'l', ('#d8842c', CREAM), 'cafe', 'cafe'),
 ('DIVING CORALLO', 'phosphate', '#f2603c', '#ffffff', '#22405c', '#e0f8ff', 'boats', ['#f2b134'], 'r', None, None, 'boat-hire'),
 ('COPPA DI MARE', 'brush', '#fff0f4', '#d8406a', '#f7a8bc', '#fff4e4', 'gelato', ['#f7a8bc'], 'r', ('#f07a9a', '#ffffff'), 'gelato', 'gelato'),
 ('LOCANDA AURORA', 'copper', '#f2b48a', '#5a1f2c', '#7a2c38', '#ffe0b0', 'hotel', ['#d8705a', '#7a2c38'], 'm', None, None, 'hotel'),
 ('FRITTO & VIA', 'rockwell', '#ffe14a', '#1f4f8a', '#1f4f8a', '#fff0b8', 'counter', ['#1f6fa8', '#1f4f8a'], 'l', ('#1f6fa8', '#ffe14a'), None, 'seafood'),
 ('TUTTO MARE', 'impact', '#1f8fc0', '#ffe14a', '#f4f0e4', '#f0faff', 'surf', GAY, 'l', ('#1f8fc0', '#ffe14a'), 'surf', 'surf')]
VELORA_WORKS = [
 ('OFFICINA TORNANTE', 'din', '#f2b134', '#1d1b1c', '#2a3a5a', '#f4f8ff', 'garage', ['#c8322e'], 'l', None, None, 'garage'),
 ('FERRAMENTA OTTONE', 'rockwell', '#2f5a3c', '#ffe2a0', '#24402c', '#fff4d8', 'tools', GAY, 'r', None, None, 'hardware'),
 ('GOMME VOLPE', 'impact', '#1d1b1c', '#ffb52e', '#c8322e', '#f4f8ff', 'tyres', ['#f2b134'], 'r', None, None, 'tyres'),
 ('EDILE ROCCA', 'din', '#c8502a', '#ffffff', '#5a5c62', '#fff4d8', 'timber', ['#c8502a'], 'l', None, None, 'builder'),
 ('TIPOGRAFIA LAMPO', 'phosphate', '#1f4f9a', '#ffffff', '#1f3560', '#f4f8ff', 'books', GAY, 'r', None, None, 'printer'),
 ('FALEGNAMERIA PINO', 'clarendon', '#7a4a24', '#ffe6b0', '#5a3420', '#ffe6b8', 'timber', ['#7a4a24'], 'r', None, None, 'joiner'),
 ('RICAMBI TURBO', 'impact', '#d8342e', '#ffe14a', '#22262e', '#f4f8ff', 'tyres', ['#d8342e'], 'l', None, None, 'car-parts'),
 ('COLORI ARCOBALENO', 'rounded', '#ffffff', '#2f6fb8', '#d8406a', '#fff8e8', 'tools', GAY, 'l', None, None, 'paint'),
 ('ELETTRAUTO GRILLO', 'avenir', '#3f8a3c', '#ffffff', '#1d2a1e', '#f4f8ff', 'garage', ['#f2b134'], 'l', None, None, 'car-parts'),
 ('IDRAULICA GOCCIA', 'gill', '#1f8fa8', '#ffffff', '#1f5068', '#f0faff', 'tools', GAY, 'r', None, None, 'plumber'),
 ('LEGNAMI BOSCO', 'rockwell', '#4a6a34', '#fff0c8', '#3a4a28', '#fff0d0', 'timber', ['#4a6a34'], 'm', None, None, 'builder'),
 ('PNEUMATICI ROTONDO', 'din', '#f4f0e4', '#c8322e', '#3a3c44', '#f4f8ff', 'tyres', ['#2f6fb8'], 'r', None, None, 'tyres'),
 ('ELETTRO SCINTILLA', 'phosphate', '#ffe14a', '#22304e', '#22304e', '#fff8d8', 'tools', GAY, 'l', None, None, 'electrician'),
 ('BATTERIE SCOSSA', 'impact', '#22262e', '#5af0a0', '#2a5a44', '#f4fff8', 'tyres', ['#3fa06a'], 'r', None, None, 'car-parts'),
 ('VETRERIA CHIARA', 'futura', '#d8ecf0', '#1f5f80', '#3f7f98', '#f0fcff', 'timber', ['#3f8fa8'], 'l', None, None, 'glazier'),
 ('AUTOFFICINA NARDI', 'avenir', '#5a2a6a', '#ffd860', '#2a1c34', '#f4f8ff', 'garage', ['#f08a3c'], 'r', None, None, 'garage')]
LONDON = [
 ('TOWPATH TEA ROOMS', 'clarendon', '#1f4a3c', '#f6e2b0', '#17362c', '#ffe2a8', 'cafe', ['#3f7f5c', '#1f4a3c'], 'r', ('#1f5a44', CREAM), None, 'cafe'),
 ('Fogbank Records', 'painter', '#d8a024', '#1b1b1d', '#1b1b1d', '#fff0cc', 'records', GAY, 'l', None, None, 'records'),
 ('CRANK & COLLAR', 'bodoni', '#1b1b1f', '#f0d48a', '#26262c', '#fff0d0', 'clothes', ['#3a4a6a', '#8a2a34', '#5a6a4a', '#a88a5a'], 'm', None, None, 'clothes'),
 ('PIGEON LANE BOOKS', 'georgia', '#143a5c', '#f7ecd0', '#0f2a44', '#ffe2a8', 'books', GAY, 'r', ('#143a5c', CREAM), None, 'books'),
 ('Lamplight Flowers', 'brush', '#2f4f3a', '#ffe0ea', '#e9e2d0', '#fff2d0', 'flowers', GAY, 'l', ('#2f6a48', CREAM), None, 'florist'),
 ('LOOSE LACE SHOES', 'gill', '#7c1a24', '#ffffff', '#4a1c1c', '#fff0cc', 'shoes', GAY, 'r', None, None, 'shoes'),
 ('MUDGUARD BAKERY', 'rockwell', '#5a3420', '#ffdf9a', '#e9dcc0', '#ffd48a', 'bread', GAY, 'r', ('#8a4a24', CREAM), None, 'baker'),
 ('TANGERINE TOYS', 'rounded', '#e8762c', '#ffffff', '#22406a', '#fff2c8', 'toys', GAY, 'l', None, None, 'toys'),
 ('TUMBLEDOWN CYCLES', 'avenir', '#0c6c70', '#ffffff', '#1d2a2e', '#f4f8ff', 'cycles', ['#c8322e', '#e9e2d0', '#2f6fb8'], 'r', None, None, 'cycles'),
 ('BARLEY & BLOOM', 'copper', '#3f5a34', '#f7ecd0', '#2a3f24', '#fff4d8', 'grocer', GAY, 'r', ('#3f6a3a', '#ffffff'), None, 'greengrocer'),
 ('PUDDLE & BROLLY', 'typewriter', '#3d2f74', '#ffe9b0', '#2a2050', '#fff0e0', 'brollies', GAY, 'm', None, None, 'umbrellas'),
 ('HALFPENNY SWEETS', 'clarendon', '#f2dce2', '#a8203c', '#a8203c', '#fff4e4', 'sweets', GAY, 'l', ('#c8324c', '#ffffff'), None, 'sweets'),
 ('GASLAMP ANTIQUES', 'copper', '#2a2a26', '#d9b45a', '#3a2a20', '#ffcf80', 'antiques', GAY, 'r', None, None, 'antiques'),
 ('THE CLOCKWORK TEAPOT', 'gill', '#7a3a5a', '#ffe9d0', '#4a2438', '#fff0d2', 'tea', ['#8a4a6a', '#5a2c44'], 'r', ('#7a3a5a', CREAM), None, 'tea'),
 ('COG LANE CHEMIST', 'futura', '#f4f4ee', '#0f6a50', '#0f6a50', '#f2fff8', 'pharmacy', GAY, 'l', None, None, 'chemist'),
 ('BIG SMOKE VIDEO', 'impact', '#b8262c', '#ffffff', '#1b1b1d', '#eaf0ff', 'tapes', GAY, 'r', None, None, 'video')]
LONDON_LATE = [
 ('THE SPARE INNER', 'gill', '#16281e', '#e2bc5c', '#16281e', '#ffc46a', 'pub', ['#2a4a38'], 'r', None, None, 'pub'),
 ('SALTMARSH & CO', 'bodoni', '#22304a', '#f0dcb0', '#22304a', '#ffd090', 'dining', ['#3a4a6a', '#f4ead2'], 'l', ('#22304a', CREAM), None, 'restaurant'),
 ('BOWSPRIT FISH BAR', 'copper', '#e6eff0', '#123f66', '#1c3a58', '#ecfaff', 'counter', ['#1f5f94', '#123f66'], 'r', ('#1f5f94', '#ffffff'), None, 'takeaway'),
 ('THE VELVET SPROCKET', 'clarendon', '#5a1a38', '#ffd0dc', '#34101f', '#ffb0a8', 'bar', ['#8a2a4a', '#5a1a38'], 'l', None, None, 'bar'),
 ('LANTERN CURRY HOUSE', 'rockwell', '#a8401f', '#ffe6a8', '#5a2414', '#ffc878', 'dining', ['#a8502a', '#f0b040'], 'r', ('#a8401f', '#ffe6a8'), None, 'restaurant'),
 ('THE PUNCTURED BARREL', 'typewriter', '#6a2020', '#f7dfa8', '#3f1414', '#ffc46a', 'pub', ['#7a2a24'], 'm', None, None, 'pub'),
 ('PIZZA PARAPET', 'painter', '#1f5a3c', '#ffffff', '#173f2c', '#ffd08a', 'pizza', ['#2f6a4c', '#c8322e'], 'l', ('#c8322e', '#ffffff'), None, 'restaurant'),
 ('NOODLE SIGNAL', 'futura', '#1b1b1f', '#ff7a5a', '#1b1b1f', '#ffe0b0', 'counter', ['#c8402c', '#1b1b1f'], 'r', None, None, 'takeaway'),
 ('BLUE HOUR BAR', 'futura', '#14305a', '#8fe0ff', '#0f2040', '#c0d8ff', 'bar', ['#1f4a8a', '#3a7ac0'], 'r', None, None, 'bar'),
 ('OXBOW BISTRO', 'georgia', '#4a5a34', '#fff0d0', '#34402a', '#ffd8a0', 'dining', ['#5a6a3a', '#ffffff'], 'l', ('#4a5a34', CREAM), None, 'restaurant'),
 ('ARCHWAY MOTORS', 'din', '#c8322e', '#ffffff', '#2a2c34', '#f4f8ff', 'garage', ['#2f6fb8'], 'l', None, None, 'garage'),
 ('LONG REACH TYRES', 'impact', '#1b1b1d', '#ffc83a', '#3a3c44', '#f4f8ff', 'tyres', ['#e8b030'], 'r', None, None, 'tyres'),
 ('DOVETAIL JOINERY', 'clarendon', '#5a3a24', '#ffe2b0', '#3f2818', '#ffe6b8', 'timber', ['#5a3a24'], 'r', None, None, 'joiner'),
 ('BRASS TACKS HARDWARE', 'rockwell', '#24503c', '#ffe2a0', '#1c3a2c', '#fff4d8', 'tools', GAY, 'l', None, None, 'hardware'),
 ('VIADUCT AUTO REPAIRS', 'avenir', '#1f4f8a', '#ffffff', '#1f3050', '#f4f8ff', 'garage', ['#c8a02c'], 'r', None, None, 'garage'),
 ('SMITHY LANE GLASS', 'gill', '#dcecec', '#1f5a6a', '#3a6a78', '#f0fcff', 'timber', ['#3a7a8a'], 'l', None, None, 'glazier')]
DOORS = {'r': (3.94, 4.96), 'l': (.54, 1.56), 'm': (2.24, 3.26)}
PIER = {'velora': ['#efe4cc', '#e6d9bb', '#f3ead6'], 'london': ['#e6ddc8', '#dcd0b6', '#e9e0ca']}

def shop(i, S, pier):
    name, font, board, ink, frame, light, goods, C, door, awning, *_ = S
    R = random.Random(9001+i*17); g, f, lit = Layer(), Layer(), Layer(); G0, G1, floor = 1.575, 3.72, 3.50
    dark = mix(light, '#3a2c26', .74)
    g.fade(.30, G0-.06, 5.20, G1+.05, mix(dark, light, .40), mix(dark, INK, .25)); g.box(.30, floor, 5.20, G1+.05, mix(frame, '#8a6a4a', .5)); g.box(.30, floor, 5.20, floor+.03, mix(frame, '#ffffff', .35))
    a, b = DOORS[door]; spans = [(.44, a-.08), (b+.08, 5.06)]
    for q in range(6): x = .7+q*.82; g.oval(x, G0+.03, .11, .035, '#fffbe8'); g.poly(mix(dark, light, .62), (x-.09, G0+.05), (x+.09, G0+.05), (x+.30, G0+.55), (x-.30, G0+.55))
    for x0, x1 in spans:
        if x1-x0 > 1.2: GOODS[goods](g, R, x0+.06, x1-.06, floor, C)
    g.fade(a, G0, b, G1+.05, mix(dark, light, .5), mix(dark, INK, .55)); g.box(a+.2, G0+.75, b-.2, G1-.6, mix(dark, light, .62)); g.box(a+.2, G1-.62, b-.2, G1-.2, mix(dark, INK, .3))   # into the shop
    # The front: a cornice, the board and its letters, the frame, the door, a panelled riser, the piers either side.
    # (Over the board, two courses of dressed stone, wide joints and a light top edge to each block: stone, not planks.)
    f.box(0, 0, W, .70, shade(pier[1], .80))
    for r in range(2):
        for q in range(-1, 6): o = r*W/12; x = q*W/6+o; c = shade(pier[(q*2+r) % 3 if 0 <= q < 5 else 0], .98); f.box(x+.012, r*.35+.012, x+W/6-.012, r*.35+.338, c); f.box(x+.012, r*.35+.012, x+W/6-.012, r*.35+.03, shade(c, 1.05))
    f.box(0, .70, W, .80, shade(pier[2], 1.04)); f.box(0, .80, W, .845, shade(pier[0], .46))
    for x0, x1 in ((0, .33), (W-.33, W)):
        f.box(x0, .845, x1, H, pier[0]); f.box(x0, .845, x1, .90, shade(pier[0], .8)); f.box(x0, 3.9, x1, H, shade(pier[0], .82)); f.box(x0, 3.88, x1, 3.91, shade(pier[0], .55))
        f.box(x0+.08, 1.62, x1-.08, 3.7, shade(pier[0], .92)); f.box(x0+.08, 1.62, x1-.08, 1.645, shade(pier[0], .66))
    f.box(.33, .861, 5.17, 1.533, board); f.box(.33, .861, 5.17, .885, mix(board, '#ffffff', .35)); f.box(.33, 1.505, 5.17, 1.533, shade(board, .5))
    if i % 3 == 0: f.d.rectangle([.41*K, .93*K, 5.09*K, 1.465*K], outline=rgb(mix(board, ink, .75)), width=4)
    if i % 3 == 1:
        for k in (-1, 1): f.oval(2.75+k*2.2, 1.197, .07, .07, ink)
    words = name; tall = .40 if name.isupper() else .56
    room = 4.35 if i % 3 != 1 else 3.95
    f.text(words, font, shade(board, .45), 2.768, 1.215, room, tall, .02 if name.isupper() else 0); f.text(words, font, ink, 2.75, 1.197, room, tall, .02 if name.isupper() else 0)
    lum = lambda c: sum(a*b for a, b in zip((.3, .59, .11), rgb(c)))
    if lum(ink) < lum(board): lit.box(.33, .861, 5.17, 1.533, shade(board, .62))      # a pale board is lit, its letters dark
    lit.text(words, font, ink, 2.75, 1.197, room, tall, .02 if name.isupper() else 0)
    f.box(.33, 1.533, 5.17, G0+.02, frame); f.box(.33, G0+.0, .44, H, frame); f.box(5.06, G0+.0, 5.17, H, frame); f.box(.33, G0+.02, 5.17, G0+.04, shade(frame, .5))
    for x0, x1 in spans:
        n = 2 if x1-x0 > 2.2 else 1
        for q in range(1, n): x = x0+(x1-x0)*q/n; f.box(x-.03, G0, x+.03, G1, frame); f.box(x+.03, G0, x+.045, G1, shade(frame, .5))
        f.box(x0-.02, G1, x1+.02, H, frame); f.box(x0-.02, G1, x1+.02, G1+.04, mix(frame, '#ffffff', .3)); m = max(1, round((x1-x0)/1.2))
        for q in range(m): p0, p1 = x0+q*(x1-x0)/m+.08, x0+(q+1)*(x1-x0)/m-.08; f.box(p0, G1+.13, p1, H-.10, shade(frame, .72)); f.box(p0, G1+.16, p1-.03, H-.10, mix(frame, board, .35))
    for x in (a, b): f.box(x-.09, G0, x+.0 if x == a else x+.09, H, frame)
    if a > 1: f.box(b, G0, b+.09, H, frame)
    f.box(a, G0+.42, b, G0+.49, frame); f.box(a, G0+.49, a+.09, H, frame); f.box(b-.09, G0+.49, b, H, frame); f.box(a, G0+.49, b, G0+.57, frame); f.box(a, H-.42, b, H-.06, frame); f.box(a+.12, H-.36, b-.12, H-.12, mix(frame, board, .4)); f.box(a, H-.05, b, H, '#b8b0a0')
    f.box(b-.075 if door != 'l' else a+.03, 2.62, b-.03 if door != 'l' else a+.075, 3.12, '#e2bc5c'); f.box(a+.32, 2.42, b-.32, 2.58, CREAM); f.box(a+.36, 2.46, b-.36, 2.54, '#c8322e')
    day = Image.new('RGBA', g.im.size, rgb(pier[0])+(255,)); day.alpha_composite(g.im); day.alpha_composite(f.im); day = day.convert('RGB')
    # At night: what's inside by its own lamps, the letters shining a little onto their board; the rest dark.
    warm = Image.new('RGB', g.im.size, rgb(light)); ins = Image.new('RGB', g.im.size); ins.paste(g.im.convert('RGB'), (0, 0), g.im.split()[3]); night = ImageChops.multiply(ins, warm); night = ImageChops.add(night, Image.blend(Image.new('RGB', night.size), night, .55))
    night.paste((0, 0, 0), (0, 0), f.im.split()[3])
    glow = Image.new('RGB', night.size); glow.paste(lit.im.convert('RGB'), (0, 0), lit.im.split()[3]); soft = glow.filter(ImageFilter.GaussianBlur(14))
    night = ImageChops.add(night, Image.blend(Image.new('RGB', night.size), soft, .45)); night = ImageChops.lighter(night, Image.blend(Image.new('RGB', night.size), glow, .85))
    return day, night

def pane(i, S):
    """A named shop's window (3 m by 2.1 m), its goods alone: the city data has the name."""
    _, _, _, _, frame, light, goods, C, *_ = S; R = random.Random(4007+i*31); g = Layer(); G0, G1, floor = 1.575, 3.675, 3.48; dark = mix(light, '#3a2c26', .74)
    g.fade(0, G0, 3, G1, mix(dark, light, .40), mix(dark, INK, .25)); g.box(0, floor, 3, G1, mix(frame, '#8a6a4a', .5)); g.box(0, floor, 3, floor+.03, mix(frame, '#ffffff', .35))
    for x in (.4, 1.13, 1.87, 2.6): g.oval(x, G0+.03, .11, .035, '#fffbe8'); g.poly(mix(dark, light, .62), (x-.09, G0+.05), (x+.09, G0+.05), (x+.30, G0+.55), (x-.30, G0+.55))
    GOODS[goods](g, R, .08, 2.92, floor, C)
    im = g.im.convert('RGB').crop((0, round(G0*K), 3*K, round(G1*K))); night = ImageChops.multiply(im, Image.new('RGB', im.size, rgb(light)))
    return im, ImageChops.add(night, Image.blend(Image.new('RGB', im.size), night, .55))

def panes(shops):
    """London's `shop-window`: sixteen windows for the shops its data names."""
    path = os.path.join(ROOT, 'Maps/london/city-kit.json'); text = open(path).read(); day, night = Image.new('RGB', (1024, 1024)), Image.new('RGB', (512, 512))
    for i, S in enumerate(shops):
        d, n = pane(i, S); day.paste(d.resize((256, 256), Image.LANCZOS), (i % 4*256, i//4*256)); night.paste(n.resize((128, 128), Image.LANCZOS), (i % 4*128, i//4*128))
    out = os.path.join(ROOT, 'Maps/london/textures'); day.resize((512, 512), Image.LANCZOS).save(os.path.join(out, 'shop-windows.png'), optimize=True); night.resize((256, 256), Image.LANCZOS).save(os.path.join(out, 'shop-windows-lit.png'), optimize=True)
    at = re.search(r'\n( +)"shop-window": (?=\{)', text); f, end = json.JSONDecoder().raw_decode(text, at.end())
    for k in ('courses', 'lights', 'lit', 'fine'): f.pop(k, None)
    f.update(cells=4, pixels=512, day=.3, picture='shop-windows.png', night='shop-windows-lit.png', shops=[{'door': .5, 'trade': S[11]} for S in shops], parts=[{'at': [0, 0, 1, 1], 'colors': ['#8c8c80'], 'foot': '#2c2320', 'glass': True}])
    open(path, 'w').write(text[:at.end()]+json.dumps(f, indent=2, ensure_ascii=False).replace('\n', '\n'+at.group(1))+text[end:])

def sheet(which, shops, file='shopfronts'):
    day, night = Image.new('RGB', (CELL*4, CELL*4)), Image.new('RGB', (CELL*2, CELL*2))
    for i, S in enumerate(shops):
        d, n = shop(i, S, PIER[which]); x, y = i % 4, i//4
        day.paste(d.resize((CELL, CELL), Image.LANCZOS).filter(ImageFilter.UnsharpMask(1, 45, 0)), (x*CELL, y*CELL)); night.paste(n.resize((CELL//2, CELL//2), Image.LANCZOS), (x*CELL//2, y*CELL//2))
    out = os.path.join(ROOT, 'Maps', which, 'textures'); os.makedirs(out, exist_ok=True)
    day.save(os.path.join(out, file+'.png'), optimize=True); night.save(os.path.join(out, file+'-lit.png'), optimize=True)
    return day, night

def kit(which, sheets):
    """The map's kit with its facades `shopfront…` changed to the sheets, the rest of the file as it was: the one rectangle
    left is where the glass is."""
    path = os.path.join(ROOT, 'Maps', which, 'city-kit.json'); text = open(path).read(); step = 1 if which == 'velora' else 2
    find = lambda key: re.search(r'\n( +)"%s": (?=\{)' % key, text); hexed = lambda c: c if isinstance(c, str) else '#%02x%02x%02x' % tuple(c)
    at = find('shopfront'); first, end = json.JSONDecoder().raw_decode(text, at.end())
    for k in ('courses', 'lights', 'lit'): first.pop(k, None)
    for key, (file, shops) in reversed(sheets.items()):
        f = dict(first); f.update(cells=4, pixels=512, fine=1024, day=.3, picture=file+'.png', night=file+'-lit.png', shops=[
            dict({'door': round(sum(DOORS[S[8]])/2/W, 3)}, **({'awning': [hexed(c) for c in S[9]]} if S[9] else {}), **({'outside': 'shop.'+S[10]} if S[10] else {}), trade=S[11], **({'neon': S[12]} if len(S) > 12 else {})) for S in shops])
        f['parts'] = [{'at': [.08, .375, .92, .885], 'colors': ['#8c8c80'], 'foot': '#2c2320', 'glass': True}]
        new = json.dumps(f, indent=step, ensure_ascii=False).replace('\n', '\n'+at.group(1)); old = find(key)
        if old: end = json.JSONDecoder().raw_decode(text, old.end())[1]; text = text[:old.end()]+new+text[end:]
        else: end = json.JSONDecoder().raw_decode(text, find('shopfront').end())[1]; text = text[:end]+',\n'+at.group(1)+'"%s": ' % key+new+text[end:]
    open(path, 'w').write(text)

SHEETS = {'velora': {'shopfront': ('shopfronts', VELORA), 'shopfront-night': ('shopfronts-night', VELORA_NIGHT), 'shopfront-quay': ('shopfronts-quay', VELORA_QUAY),
                     'shopfront-works': ('shopfronts-works', VELORA_WORKS)},
          'london': {'shopfront': ('shopfronts', LONDON), 'shopfront-late': ('shopfronts-late', LONDON_LATE)}}
# A named shop's window, by what it sells: London's shops and, in place of four of them, somewhere to eat, drink and bank.
BANK = ('', 'gill', '#2a4a66', '#ffffff', '#2a4a66', '#fff4dc', 'bank', ['#2a4a66'], 'r', None, None, 'bank')
PANES = [{5: LONDON_LATE[0], 7: LONDON_LATE[1], 9: BANK, 10: LONDON_LATE[2], 15: LONDON_LATE[3]}.get(i, S) for i, S in enumerate(LONDON)]

if __name__ == '__main__':
    for which, sheets in SHEETS.items():
        if len(sys.argv) > 1 and which not in sys.argv[1:]: continue
        for file, shops in sheets.values(): assert len(shops) == 16; sheet(which, shops, file)
        kit(which, sheets); print(which, 'written')
        if which == 'london': panes(PANES)
