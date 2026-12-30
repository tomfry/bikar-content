#!/usr/bin/env python3
"""Draws London's station sign plates: textures/sign-tube.png and textures/sign-rail.png (the sign kit, signs.json).

    cd Maps/london && python3 tools/make_signs.py

Plain Python 3, nothing to install (as the kit's jerseys, Bikar/Resources/Kit/tools/make_jerseys.py). The plates are
Bikar's own: no operator's mark, colours or lettering. The app writes each station's name on its plate as signs.json
says, so a plate is drawn without one, leaving its band clear.

- The underground's plate (512 x 428 at the top left of a 512 px texture): a bottle-green enamel plate with a cream
  rule round it, a train's front in a tunnel's arch above the name, and a length of track below it.
- The railway's plate (512 x 205 at the top left of a 512 px texture): a cream plate edged in green, the same train
  on its track in a green tile at the left, the name to its right in near black.

Outside a plate the texture is clear (signs are cut out where their pictures are clear)."""

import math
import os
import struct
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "textures")

S = 2  # drawn at twice the size, then halved: smooth edges

GREEN = (0x1F, 0x4B, 0x3D, 255)
CREAM = (0xF2, 0xEA, 0xD3, 255)
PAPER = (0xF7, 0xF3, 0xE8, 255)
CLEAR = (0, 0, 0, 0)


class Layer:
    """One picture being drawn at twice its size, in RGBA. Coordinates are the picture's own pixels."""

    def __init__(self, w, h, fill=CLEAR):
        self.w, self.h = w, h
        self.W, self.H = w * S, h * S
        self.buf = bytearray(bytes(fill) * (self.W * self.H))

    def span(self, y, x0, x1, c):
        x0, x1 = max(x0, 0), min(x1, self.W)
        if y < 0 or y >= self.H or x1 <= x0:
            return
        row = y * self.W * 4
        self.buf[row + x0 * 4: row + x1 * 4] = bytes(c) * (x1 - x0)

    def rect(self, x, y, w, h, c):
        for yy in range(max(round(y * S), 0), min(round((y + h) * S), self.H)):
            self.span(yy, round(x * S), round((x + w) * S), c)

    def poly(self, pts, c):
        """A filled polygon (even-odd)."""
        p = [(x * S, y * S) for x, y in pts]
        ys = [q[1] for q in p]
        edges = list(zip(p, p[1:] + p[:1]))
        for yy in range(max(0, math.floor(min(ys))), min(self.H, math.ceil(max(ys)))):
            yc = yy + 0.5
            xs = sorted(ax + (yc - ay) * (bx - ax) / (by - ay) for (ax, ay), (bx, by) in edges
                        if (ay <= yc < by) or (by <= yc < ay))
            for i in range(0, len(xs) - 1, 2):
                self.span(yy, math.ceil(xs[i] - 0.5), math.ceil(xs[i + 1] - 0.5), c)

    def circle(self, cx, cy, r, c):
        self.poly([(cx + r * math.cos(t * math.pi / 24), cy + r * math.sin(t * math.pi / 24)) for t in range(48)], c)

    def rounded(self, x0, y0, x1, y1, r, c):
        """A rectangle from (x0, y0) to (x1, y1) with rounded corners."""
        pts = []
        for (ax, ay, start) in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
            for k in range(10):
                t = math.radians(start + k * 10)
                pts.append((ax + r * math.cos(t), ay + r * math.sin(t)))
        self.poly(pts, c)

    def frame(self, x0, y0, x1, y1, r, width, c, inside):
        """A rounded rectangle's edge, `width` wide, the inside filled with `inside`."""
        self.rounded(x0, y0, x1, y1, r, c)
        self.rounded(x0 + width, y0 + width, x1 - width, y1 - width, max(r - width, 1), inside)

    def arch(self, cx, top, half, bottom, c):
        """A tunnel's mouth: a half circle `half` wide either side of cx, its crown at `top`, down to `bottom`."""
        cy = top + half
        pts = [(cx - half * math.cos(t * math.pi / 32), cy - half * math.sin(t * math.pi / 32)) for t in range(33)]
        self.poly(pts + [(cx + half, bottom), (cx - half, bottom)], c)

    def halved(self):
        """The picture at its own size: each pixel's alpha the mean of four, its colour the mean of the opaque ones."""
        out = bytearray(self.w * self.h * 4)
        stride = self.W * 4
        for y in range(self.h):
            r0 = self.buf[(2 * y) * stride: (2 * y + 1) * stride]
            r1 = self.buf[(2 * y + 1) * stride: (2 * y + 2) * stride]
            row = bytearray(self.w * 4)
            alphas = [a + b + c + d for a, b, c, d in zip(r0[3::8], r0[7::8], r1[3::8], r1[7::8])]
            row[3::4] = bytes((s + 2) >> 2 for s in alphas)
            for k in range(3):
                row[k::4] = bytes(
                    0 if s == 0 else min(255, (a * aa + b * ab + c * ac + d * ad + s // 2) // s)
                    for a, b, c, d, aa, ab, ac, ad, s in
                    zip(r0[k::8], r0[k + 4::8], r1[k::8], r1[k + 4::8], r0[3::8], r0[7::8], r1[3::8], r1[7::8], alphas))
            out[y * self.w * 4: (y + 1) * self.w * 4] = row
        return out


def write_png(path, data, w, h, side):
    """The w x h picture at the top left of a clear `side` px square (textures are square)."""
    rows = []
    for y in range(side):
        line = bytes(data[y * w * 4: (y + 1) * w * 4]) + bytes(4 * (side - w)) if y < h else bytes(4 * side)
        rows.append(b"\x00" + line)
    raw = b"".join(rows)

    def chunk(kind, body):
        c = kind + body
        return struct.pack(">I", len(body)) + c + struct.pack(">I", zlib.crc32(c) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", side, side, 8, 6, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


# MARK: The marks

def train(a, cx, top, s, body, light):
    """A train's front, `s` times its size (60 wide, 70 high): the cab, its windscreen and its two lamps."""
    a.rounded(cx - 30 * s, top, cx + 30 * s, top + 70 * s, 14 * s, body)
    a.rounded(cx - 22 * s, top + 10 * s, cx + 22 * s, top + 32 * s, 5 * s, light)
    a.rect(cx - 1.5 * s, top + 10 * s, 3 * s, 22 * s, body)
    a.circle(cx - 17 * s, top + 50 * s, 5 * s, light)
    a.circle(cx + 17 * s, top + 50 * s, 5 * s, light)
    a.rounded(cx - 9 * s, top + 46 * s, cx + 9 * s, top + 54 * s, 3 * s, light)


def track(a, x0, x1, y, s, c, every=26):
    """A length of track as a map draws it: a rail, with sleepers across it."""
    a.rect(x0, y - 3 * s, x1 - x0, 6 * s, c)
    x = x0 + every * s / 2
    while x < x1:
        a.rect(x - 2.5 * s, y - 15 * s, 5 * s, 30 * s, c)
        x += every * s


# MARK: The plates

def tube():
    w, h = 512, 428
    a = Layer(w, h)
    a.frame(0, 0, w, h, 40, 14, GREEN, CREAM)
    a.rounded(20, 20, w - 20, h - 20, 26, GREEN)
    # The mark: a train in a tunnel's mouth.
    a.arch(256, 30, 70, 160, CREAM)
    train(a, 256, 72, 1.0, GREEN, CREAM)
    # Rules above and below the name (written at y 214).
    a.rect(52, 168, w - 104, 4, CREAM)
    a.rect(52, 256, w - 104, 4, CREAM)
    # Track along the foot.
    track(a, 76, w - 76, 338, 1.0, CREAM)
    return a, w, h, 512


def rail():
    w, h = 512, 205
    a = Layer(w, h)
    a.frame(0, 0, w, h, 21, 7, GREEN, PAPER)
    # The mark: the train on its track, in a green tile.
    a.rounded(24, 30, 168, 174, 16, GREEN)
    train(a, 96, 46, 1.08, CREAM, GREEN)
    track(a, 42, 150, 146, 0.6, CREAM, every=24)
    return a, w, h, 512


def main():
    for name, make in (("sign-tube.png", tube), ("sign-rail.png", rail)):
        layer, w, h, side = make()
        write_png(os.path.join(OUT, name), layer.halved(), w, h, side)
        print(f"wrote textures/{name} ({w} x {h} in {side} px)")


if __name__ == "__main__":
    main()
