"""The Col du Géant, after Alpe d'Huez: its roads' lines and heights, for roads.py.

The climbing side copies Alpe d'Huez's shape (not its names): 13.8 km at 8.1% from the valley floor at G2 (150 m) to
the col (GC, about 1,271 m), 21 numbered hairpins at the real climb's distances, the real kilometre gradients (10.4%
in the first, easing through the middle and gentler into the station). Sources: en.wikipedia (13.8 km, 8.1%, 1,120 m,
21 bends), fr.wikipedia "Montée de l'Alpe d'Huez" (the first km 10.4%; bend 16 at La Garde; bend 7 near km 7.5; the
last 2 km about 5%), sport-passion.fr (bend 21 after 750 m; 2 km at nearly 11%; La Garde km 2.5 at 995 m; Saint-Ferréol
1,390 m; 9-10% over 1.5 km after Huez; the end gentle), pjammcycling (steepest km 10.7%, steepest 500 m 11%, final
1.8 km 3.6%, Huez about km 8.5), climbfinder (14 km, 1,122 m, steepest 100 m 11.3%; turns 3 to 1 in the last 2 km).

It is drawn as a ladder of rungs climbing north up the Velora Alps from the foot west of Valle, its upper half leaning
west onto the massif, then the run into the station curving north to the col. The crest road from Cima Corona joins it
at G3, 150 m short of hairpin 12 (about 620 m). From the col the north side steps east along the massif's north flank,
thirteen hairpins down to G4 above the lake, and the Glacier Road takes it on to G5.
"""
import math

# The real climb, per kilometre from the foot (%), the last figure for its final 0.8 km.
KM = [10.4, 10.2, 9.4, 7.8, 8.8, 7.6, 8.4, 8.6, 7.4, 9.0, 8.6, 7.0, 5.2, 4.6]
# Its 21 hairpins, km from the foot (21 first, 1 last).
PINS = [0.75, 1.25, 1.60, 1.95, 2.35, 2.65, 3.40, 4.00, 4.60, 5.20, 5.70, 6.30, 6.85, 7.40, 8.00, 8.70, 9.75, 10.40,
        11.00, 11.50, 12.00]
LENGTH = 13800.0
FOOT = 150.0
# Steeper ramps in the first kilometres (from km, to km, extra %), each taken back from the rest of its kilometre.
RAMPS = [(0.55, 0.70, 0.3), (1.30, 1.46, 0.8), (2.12, 2.28, 0.9)]
# Where the crest road from Cima Corona joins: on the way into hairpin 12 (east end).
JUNCTION_KM = 5.05

G2 = (-3650.0, 1650.0)        # the foot, on the valley floor
GC_TARGET = (-4700.0, -2000.0)
GC_ARRIVE = (-0.5, -0.866)    # the run into the col arrives heading north-north-west
G4_HEIGHT = 300.0


def smooth(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def cumulative(pts):
    cum = [0.0]
    for i in range(1, len(pts)): cum.append(cum[-1] + math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]))
    return cum


# ---------------------------------------------------------------------------------------------------------------
# Heights

def gradient():
    """The climb's gradient every 10 m (%): the kilometre figures with the ramps added (and taken back from the rest of
    their kilometre), eased in off the valley floor over 80 m and out onto the col over 150 m (each kilometre keeping its
    mean), and run through a 60 m mean so kilometre boundaries aren't steps."""
    n = int(LENGTH / 10)
    g = [KM[min(int((i + 0.5) * 10 // 1000), len(KM) - 1)] for i in range(n)]
    def km_cells(k): return range(int(k * 100), int(min((k + 1) * 1000, LENGTH) / 10))
    for a, b, extra in RAMPS:
        cells = list(km_cells(int(a)))
        ins = [i for i in cells if a * 1000 <= (i + 0.5) * 10 < b * 1000]
        outs = [i for i in cells if i not in ins]
        for i in ins: g[i] += extra
        for i in outs: g[i] -= extra * len(ins) / len(outs)
    def ease(idx, f):
        cells = list(km_cells(int(idx[0] * 10 // 1000)))
        lost = 0.0
        for i, t in zip(idx, f):
            lost += g[i] * (1 - t)
            g[i] *= t
        rest = [i for i in cells if i not in idx]
        for i in rest: g[i] += lost / len(rest)
    ease(list(range(0, 8)), [smooth((i + 0.5) / 8) for i in range(8)])
    last = list(range(n - 15, n))
    ease(last, [smooth((n - i - 0.5) / 15) for i in last])
    out = []
    for i in range(n):
        lo, hi = max(i - 3, 0), min(i + 3, n - 1)
        out.append(sum(g[lo:hi + 1]) / (hi - lo + 1))
    return out


def climb_heights(pts):
    """Heights along the drawn climb from the gradient profile (stretched to the drawn length)."""
    g = gradient()
    acc = [0.0]
    for x in g: acc.append(acc[-1] + x / 100 * 10)
    cum = cumulative(pts)
    out = []
    for s in cum:
        x = s / cum[-1] * len(g)
        i = min(int(x), len(g) - 1)
        out.append(FOOT + acc[i] + (acc[i + 1] - acc[i]) * (x - i))
    return out


# ---------------------------------------------------------------------------------------------------------------
# Lines

def frame(origin, deg):
    t = math.radians(deg)
    U = (math.cos(t), math.sin(t)); V = (-U[1], U[0])
    return lambda p: (origin[0] + U[0] * p[0] + V[0] * p[1], origin[1] + U[1] * p[0] + V[1] * p[1])


def bent_frame(origin, a0, a1, u0, u1):
    """A frame whose axis turns from heading a0 (degrees) to a1 between u0 and u1, so the ladder leans as it climbs."""
    step = 5.0
    axis = [(origin[0], origin[1])]
    def angle(u): return math.radians(a0 + (a1 - a0) * min(max((u - u0) / (u1 - u0), 0), 1))
    def at(u):
        while len(axis) * step <= u + step:
            k = len(axis) - 1
            a = angle(k * step)
            axis.append((axis[-1][0] + math.cos(a) * step, axis[-1][1] + math.sin(a) * step))
        k = int(max(u, 0) // step)
        a = angle(u)
        r = u - k * step
        return axis[k][0] + math.cos(a) * r, axis[k][1] + math.sin(a) * r, a
    def W(p):
        x, y, a = at(p[0])
        return (x - math.sin(a) * p[1], y + math.cos(a) * p[1])
    return W


def ladder(start, legs, du, rad, d0, bow=8.0):
    """A stack of rungs in a local (u, v) frame: from `start` travelling d0 (+1/-1 in v) into the first hairpin; rung k
    (road length legs[k] apex to apex, u-advance du[k]) joins hairpin k to k+1, each hairpin a half circle of radius
    rad(k); each rung bowed a few metres, alternately, so the stack isn't ruled."""
    pts = []
    u, v = start
    d = d0
    for k in range(len(legs) + 1):
        rk = rad(k)
        for i in range(1, 12):
            a = math.pi * i / 12
            pts.append((u + rk - rk * math.cos(a), v + d * rk * math.sin(a)))
        u += 2 * rk
        pts.append((u, v))
        d = -d
        if k == len(legs): break
        rn = rad(k + 1)
        drift = du[k] - 2 * rn
        l = legs[k] - math.pi * (rk + rn) / 2
        across = math.sqrt(max(l * l - drift * drift, 100))
        u2, v2 = u + drift, v + d * across
        n = max(int(l / 20), 2)
        b = bow * (1 if k % 2 else -1)
        for i in range(1, n + 1):
            t = i / n
            pts.append((u + (u2 - u) * t + b * math.sin(math.pi * t) ** 2, v + (v2 - v) * t))
        u, v = u2, v2
    return pts


def bezier(p0, d0, p3, d3, L, n=60):
    p1 = (p0[0] + d0[0] * L, p0[1] + d0[1] * L)
    p2 = (p3[0] - d3[0] * L, p3[1] - d3[1] * L)
    out = []
    for i in range(1, n + 1):
        t = i / n
        a, b, c, e = (1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t * t, t ** 3
        out.append((a * p0[0] + b * p1[0] + c * p2[0] + e * p3[0], a * p0[1] + b * p1[1] + c * p2[1] + e * p3[1]))
    return out


# The climbing side's ladder: the approach west along the foot of the wall into hairpin 21; odd hairpins at the west
# end, even at the east; tight on the wall (21 to 16), the traverse to 15, wider above; the axis leaning from heading
# -97 degrees to -108 as it climbs.
APPROACH = [(0, 0), (10, -150), (34, -330), (66, -490), (95, -610), (118, -690)]
RUNG_DU = [100, 100, 100, 100, 100, 200, 190, 190, 190, 135, 135, 135, 135, 135, 135, 140, 140, 135, 135, 135]
def RUNG_RADIUS(k): return 23 if k <= 5 else (24 if k <= 14 else 25)
BEND = (-97.0, -108.0, 1200.0, 2800.0)
LEG_SCALE = 1.0117            # the drawn ladder relaxes a little round its bends; this puts the hairpins on their marks
FINAL_LENGTH = 1800.0         # hairpin 1 to the col


def climb(resample, relax):
    """The climbing side, G2 to the col: a point every 10 m."""
    W = bent_frame(G2, *BEND)
    legs = [(PINS[i + 1] - PINS[i]) * 1000 * LEG_SCALE for i in range(len(PINS) - 1)]
    uv = list(APPROACH) + ladder(APPROACH[-1], legs, RUNG_DU, RUNG_RADIUS, -1)
    world = [W(p) for p in uv]
    a, b = world[-2], world[-1]
    l = math.hypot(b[0] - a[0], b[1] - a[1])
    d0 = ((b[0] - a[0]) / l, (b[1] - a[1]) / l)
    lo, hi = 50.0, 3000.0
    for _ in range(40):
        L = (lo + hi) / 2
        if cumulative([b] + bezier(b, d0, GC_TARGET, GC_ARRIVE, L))[-1] < FINAL_LENGTH: lo = L
        else: hi = L
    world += bezier(b, d0, GC_TARGET, GC_ARRIVE, (lo + hi) / 2)
    return resample(relax(resample(world, 4.0), passes=6), 10.0)


# The north side: off the col north, then a stack of north-south rungs stepping east (a touch south of east), shortest
# near the col where the coast is closest, longest above the lake.
NORTH_ANGLE = 4.0
NORTH_LEGS = [420, 470, 530, 590, 650, 700, 750, 790, 820, 840, 860, 870, 880, 880]
NORTH_DU = 118
NORTH_OUT = [(0, 0), (-60, -100), (-85, -210), (-80, -320), (-50, -420), (0, -480)]
# Its gradient by pitch (end of pitch as a fraction, relative steepness), like the island's other mountain roads.
NORTH_PITCHES = [(0.12, 0.85), (0.30, 1.05), (0.45, 0.95), (0.62, 1.07), (0.80, 0.98), (0.92, 1.04), (1.0, 0.9)]


def north(GC, resample, relax):
    W = frame(GC, NORTH_ANGLE)
    uv = list(NORTH_OUT) + ladder(NORTH_OUT[-1], NORTH_LEGS, [NORTH_DU] * len(NORTH_LEGS), lambda k: 22, -1)
    return resample(relax(resample([W(p) for p in uv], 4.0), passes=6), 10.0)


def glacier(G4, G5, resample, catmull):
    """The Glacier Road: off the north side's last hairpin and south above Lago (clear of the village's houses, 400 m
    from its square) to the Foothill Road at G5."""
    return resample(catmull([G4, (G4[0] + 90, G4[1] + 40), (-2855, -2380), (-2800, -2140), (-2720, -1920), (-2730, -1720), G5]))


def hairpins(p):
    """HairpinSigns' rule: where the heading 55 m before a point and 35 m after it are nearly opposite. (cum s, point)"""
    c = cumulative(p)
    def at(s):
        lo, hi = 0, len(c) - 1
        while lo < hi - 1:
            m = (lo + hi) // 2
            if c[m] <= s: lo = m
            else: hi = m
        f = (s - c[lo]) / max(c[hi] - c[lo], 1e-6)
        return (p[lo][0] + (p[hi][0] - p[lo][0]) * f, p[lo][1] + (p[hi][1] - p[lo][1]) * f)
    def heading(s):
        if s < 0 or s + 20 > c[-1]: return None
        a, b = at(s), at(s + 20)
        l = math.hypot(b[0] - a[0], b[1] - a[1])
        return ((b[0] - a[0]) / l, (b[1] - a[1]) / l)
    out, run = [], []
    for i in range(len(p)):
        a, b = heading(c[i] - 55), heading(c[i] + 35)
        if a and b and a[0] * b[0] + a[1] * b[1] < -0.8: run.append(i)
        elif run: out.append(run[len(run) // 2]); run = []
    if run: out.append(run[len(run) // 2])
    return [(c[i], p[i]) for i in out]
