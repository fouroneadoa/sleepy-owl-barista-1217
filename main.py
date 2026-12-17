#!/usr/bin/env python3
"""Brewed to Perfection: a sleepy owl barista's first latte art.

Pure-stdlib illustration renderer. Draws at 2x supersampling (2048x2048)
with scanline span fills, then box-downscales to a 1024x1024 PNG.
One visual world: a warm golden morning cafe, light from a window on
the left, cream / caramel / sage / terracotta palette, hand-drawn grain.
No text anywhere in the image.
"""
import math
import os
import random
import struct
import zlib

SS = 2
W = 1024 * SS
H = 1024 * SS

# palette (cream / caramel / sage / terracotta, warm morning)
CREAM = (250, 238, 210)
CREAM_D = (240, 219, 176)
WALL = (246, 226, 183)
WALL_R = (214, 219, 182)      # pale sage wall, right side
SAGE = (138, 168, 132)
SAGE_D = (96, 128, 96)
SAGE_XD = (66, 92, 70)
TERRA = (196, 102, 66)
TERRA_D = (160, 76, 48)
CARAMEL = (176, 118, 66)
CARAMEL_D = (138, 86, 44)
CARAMEL_XD = (102, 60, 30)
WOOD = (150, 102, 60)
WOOD_D = (116, 76, 42)
WOOD_L = (184, 136, 86)
TEAL = (52, 128, 128)
TEAL_D = (36, 98, 102)
TEAL_L = (96, 170, 164)
COFFEE = (96, 54, 28)
COFFEE_L = (140, 88, 46)
FOAM = (252, 240, 214)
INK = (58, 36, 22)
WHITE = (255, 252, 244)
SUN = (255, 214, 120)
SKY_T = (255, 224, 150)
SKY_B = (255, 190, 110)
PINK = (244, 160, 140)
STEEL = (196, 204, 208)
STEEL_D = (138, 150, 156)
SHADOW = (90, 56, 30)


class Canvas:
    def __init__(self):
        self.buf = bytearray(W * H * 3)
        self._tables = {}

    def _table(self, channel_value, alpha):
        key = (channel_value, round(alpha, 3))
        t = self._tables.get(key)
        if t is None:
            a = alpha
            t = bytes(min(255, int(v * (1.0 - a) + channel_value * a + 0.5))
                      for v in range(256))
            self._tables[key] = t
        return t

    def span(self, y, x0, x1, color, alpha=1.0):
        """Fill horizontal span on supersampled row y (1024-space coords)."""
        yy = int(y * SS)
        if yy < 0 or yy >= H:
            return
        xa = max(0, int(x0 * SS))
        xb = min(W - 1, int(x1 * SS))
        if xb < xa:
            return
        base = yy * W * 3
        if alpha >= 0.999:
            pat = bytes(color) * (xb - xa + 1)
            self.buf[base + xa * 3: base + (xb + 1) * 3] = pat
        else:
            for c in range(3):
                s = base + xa * 3 + c
                e = base + xb * 3 + c + 1
                seg = bytes(self.buf[s:e:3])
                self.buf[s:e:3] = seg.translate(self._table(color[c], alpha))

    def vgrad(self, y0, y1, top, bottom, x0=0, x1=1024):
        steps = max(1, int(y1 - y0))
        for i in range(steps + 1):
            t = i / steps
            col = tuple(int(top[c] + (bottom[c] - top[c]) * t) for c in range(3))
            # two supersampled rows per unit row
            self.span(y0 + i, x0, x1, col)
            self.span(y0 + i + 0.5, x0, x1, col)

    def ellipse(self, cx, cy, rx, ry, color, alpha=1.0, y_from=None, y_to=None):
        y0 = cy - ry if y_from is None else max(cy - ry, y_from)
        y1 = cy + ry if y_to is None else min(cy + ry, y_to)
        steps = int((y1 - y0) * SS)
        for i in range(steps + 1):
            y = y0 + i / SS
            t = (y - cy) / ry
            if abs(t) >= 1.0:
                continue
            dx = rx * math.sqrt(1.0 - t * t)
            self.span(y, cx - dx, cx + dx, color, alpha)

    def ring(self, cx, cy, rx, ry, width, color, alpha=1.0):
        steps = int(ry * 2 * SS)
        for i in range(steps + 1):
            y = cy - ry + i / SS
            t = (y - cy) / ry
            if abs(t) >= 1.0:
                continue
            dx = rx * math.sqrt(1.0 - t * t)
            irx, iry = rx - width, ry - width * ry / rx
            ti = (y - cy) / iry if iry > 0 else 2.0
            if abs(ti) < 1.0:
                idx = irx * math.sqrt(1.0 - ti * ti)
                self.span(y, cx - dx, cx - idx, color, alpha)
                self.span(y, cx + idx, cx + dx, color, alpha)
            else:
                self.span(y, cx - dx, cx + dx, color, alpha)

    def polygon(self, pts, color, alpha=1.0):
        ys = [p[1] for p in pts]
        y0, y1 = min(ys), max(ys)
        steps = int((y1 - y0) * SS)
        n = len(pts)
        for i in range(steps + 1):
            y = y0 + i / SS
            xs = []
            for j in range(n):
                x_a, y_a = pts[j]
                x_b, y_b = pts[(j + 1) % n]
                if (y_a <= y < y_b) or (y_b <= y < y_a):
                    xs.append(x_a + (y - y_a) * (x_b - x_a) / (y_b - y_a))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                self.span(y, xs[k], xs[k + 1], color, alpha)

    def rrect(self, x, y, w, h, r, color, alpha=1.0):
        pts = []
        for cx, cy, a0 in ((x + w - r, y + r, -90), (x + w - r, y + h - r, 0),
                           (x + r, y + h - r, 90), (x + r, y + r, 180)):
            for k in range(9):
                a = math.radians(a0 + k * 11.25)
                pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        self.polygon(pts, color, alpha)

    def stroke(self, pts, width, color, alpha=1.0):
        """Polyline stroke: stamp discs along the path (round caps/joins)."""
        r = width / 2.0
        for j in range(len(pts) - 1):
            x_a, y_a = pts[j]
            x_b, y_b = pts[j + 1]
            dist = math.hypot(x_b - x_a, y_b - y_a)
            n = max(1, int(dist / max(1.0, r * 0.3)))
            for k in range(n + 1):
                t = k / n
                self.ellipse(x_a + (x_b - x_a) * t, y_a + (y_b - y_a) * t,
                             r, r, color, alpha)

    def bezier(self, p0, p1, p2, p3, width, color, alpha=1.0, taper=0.0):
        n = 60
        prev = None
        for k in range(n + 1):
            t = k / n
            mt = 1.0 - t
            x = (mt ** 3 * p0[0] + 3 * mt * mt * t * p1[0]
                 + 3 * mt * t * t * p2[0] + t ** 3 * p3[0])
            y = (mt ** 3 * p0[1] + 3 * mt * mt * t * p1[1]
                 + 3 * mt * t * t * p2[1] + t ** 3 * p3[1])
            wdt = width * (1.0 - taper * t)
            if prev is not None:
                self.stroke([prev, (x, y)], wdt, color, alpha)
            prev = (x, y)


def heart_points(cx, cy, size, squash, crook):
    """Crooked latte heart: fat left lobe, tiny right lobe, tip bent
    sideways like a question mark. crook 0..1 scales the deformity."""
    pts = []
    for k in range(120):
        t = 2.0 * math.pi * k / 120.0
        x = 16.0 * math.sin(t) ** 3
        y = (13.0 * math.cos(t) - 5.0 * math.cos(2 * t)
             - 2.0 * math.cos(3 * t) - math.cos(4 * t))
        # deform: left side swells, right side shrinks and rides up
        if x < 0:
            x *= 1.0 + 0.38 * crook
            y *= 1.0 + 0.10 * crook
        else:
            x *= 1.0 - 0.45 * crook
            y = y * (1.0 - 0.18 * crook) + 3.2 * crook
        # tip (bottom, y very negative in heart space) curls right
        depth = max(0.0, (-y - 4.0) / 13.0)
        x += crook * 9.0 * depth * depth
        pts.append((cx + x * size / 16.0, cy - y * size / 16.0 * squash))
    return pts


def arch_pts(x, y, w, h):
    pts = []
    for k in range(25):
        a = math.radians(180 - k * 7.5)
        pts.append((x + w / 2 + (w / 2) * math.cos(a), y + w / 2 - (w / 2) * math.sin(a)))
    pts += [(x + w, y + h), (x, y + h)]
    return pts


def draw_background(cv, rng):
    # warm cream wall, sage wash on the right
    cv.vgrad(0, 1024, WALL, CREAM_D)
    cv.polygon([(600, 0), (1024, 0), (1024, 1024), (760, 1024)],
               WALL_R, alpha=0.55)
    # ---- arched window, left: the one light source ----
    wx, wy, ww, wh = 36, 54, 300, 560
    cv.polygon(arch_pts(wx - 16, wy - 12, ww + 32, wh + 26), WOOD_D)
    cv.polygon(arch_pts(wx - 9, wy - 16, ww + 18, wh + 18), WOOD)
    cv.polygon(arch_pts(wx, wy, ww, wh), SKY_B)
    for i in range(300):  # sky gradient clipped to the arch
        yy = wy + i
        t = i / 300.0
        col = tuple(int(SKY_T[c] + (SKY_B[c] - SKY_T[c]) * t) for c in range(3))
        if yy < wy + ww / 2:
            half = (ww / 2) * math.sqrt(max(0.0, 1 - ((yy - wy - ww / 2) / (ww / 2)) ** 2))
        else:
            half = ww / 2
        cv.span(yy, wx + ww / 2 - half, wx + ww / 2 + half, col)
        cv.span(yy + 0.5, wx + ww / 2 - half, wx + ww / 2 + half, col)
    cv.ellipse(wx + 96, wy + 150, 86, 86, SUN, alpha=0.35)
    cv.ellipse(wx + 96, wy + 150, 46, 46, (255, 232, 160))
    cv.polygon([(wx + 4, wy + 430), (wx + 90, wy + 350), (wx + 180, wy + 420),
                (wx + ww - 4, wy + 370), (wx + ww - 4, wy + wh - 6),
                (wx + 4, wy + wh - 6)], (168, 186, 140), alpha=0.8)
    cv.polygon([(wx + 20, wy + 470), (wx + 80, wy + 420), (wx + 140, wy + 470),
                (wx + 140, wy + wh - 6), (wx + 20, wy + wh - 6)], TERRA, alpha=0.55)
    cv.polygon([(wx + 170, wy + 490), (wx + 230, wy + 440), (wx + 292, wy + 490),
                (wx + 292, wy + wh - 6), (wx + 170, wy + wh - 6)], TERRA_D, alpha=0.45)
    cv.polygon([(wx + ww / 2 - 7, wy + 10), (wx + ww / 2 + 7, wy + 10),
                (wx + ww / 2 + 7, wy + wh), (wx + ww / 2 - 7, wy + wh)], WOOD)
    cv.polygon([(wx + 4, wy + 268), (wx + ww - 4, wy + 268),
                (wx + ww - 4, wy + 282), (wx + 4, wy + 282)], WOOD)
    cv.rrect(wx - 22, wy + wh + 2, ww + 44, 22, 8, WOOD_L)
    # curtains, terracotta, wavy inner edge
    for side, x_edge, sign in (("l", wx - 2, 1), ("r", wx + ww + 2, -1)):
        pts = [(x_edge, wy + 72)]
        for k in range(13):
            yy = wy + 72 + k * (wh * 0.6) / 12.0
            pts.append((x_edge + sign * (34 + 16 * math.sin(k * 1.7)), yy))
        pts.append((x_edge, wy + 72 + wh * 0.6))
        cv.polygon(pts, TERRA)
        pts2 = [(x_edge + sign * 8, wy + 72)]
        for k in range(13):
            yy = wy + 72 + k * (wh * 0.6) / 12.0
            pts2.append((x_edge + sign * (26 + 13 * math.sin(k * 1.7 + 0.6)), yy))
        pts2.append((x_edge + sign * 8, wy + 72 + wh * 0.6))
        cv.polygon(pts2, TERRA_D, alpha=0.55)
    # diagonal sun rays from window toward lower right
    for (x0, y0, x1, y1, wd) in ((120, 130, 760, 640, 90), (90, 300, 860, 820, 130),
                                 (200, 90, 900, 560, 60)):
        cv.stroke([(x0, y0), (x1, y1)], wd, SUN, alpha=0.10)
    # ---- shelves right with muted cups and jars (atmospheric) ----
    for sy in (168, 292):
        cv.rrect(676, sy, 322, 16, 6, WOOD_D)
        cv.rrect(676, sy - 4, 322, 10, 5, WOOD_L)
    muted = [(206, 170, 140), (170, 186, 160), (214, 164, 138), (188, 196, 190)]
    for i, sx in enumerate((706, 786, 862, 934)):
        col = muted[i % len(muted)]
        cv.rrect(sx, 108, 46, 56, 10, col)                              # jar
        cv.rrect(sx + 4, 98, 38, 14, 6, WOOD_D)                         # lid
        cv.ellipse(sx + 23, 140, 13, 16, COFFEE, alpha=0.35)            # beans hint
    for i, sx in enumerate((700, 772, 844, 916)):
        col = muted[(i + 2) % len(muted)]
        cv.polygon([(sx, 244), (sx + 52, 244), (sx + 46, 288), (sx + 6, 288)], col)
        cv.ring(sx + 58, 264, 13, 15, 6, col)                           # handle
    # ---- hanging lamp ----
    cv.stroke([(852, 0), (852, 92)], 6, INK)
    cv.ellipse(852, 178, 120, 66, SUN, alpha=0.20)
    cv.polygon([(788, 168), (916, 168), (876, 92), (828, 92)], TERRA)
    cv.polygon([(788, 168), (852, 168), (852, 92), (828, 92)], TERRA_D, alpha=0.5)
    cv.ellipse(852, 172, 30, 16, (255, 236, 180))
    # ---- chalk menu, small, right: chalk smudges + a drawn heart, no letters ----
    cv.rrect(742, 336, 252, 168, 12, WOOD_D)
    cv.rrect(754, 348, 228, 144, 8, SAGE_XD)
    for i, ly in enumerate((382, 414, 446)):
        pts = [(776 + k * 18, ly + rng.uniform(-2.5, 2.5)) for k in range(7)]
        cv.stroke(pts, 6, WHITE, alpha=0.34)
        cv.ellipse(952, ly, 12, 9, WHITE, alpha=0.4)
    cv.polygon(heart_points(800, 466, 17, 0.9, 0.5), WHITE, alpha=0.75)
    pts = [(838 + k * 16, 472 + rng.uniform(-2, 2)) for k in range(6)]
    cv.stroke(pts, 6, WHITE, alpha=0.32)
    # ---- counter: top plane + front ----
    cv.polygon([(0, 716), (1024, 680), (1024, 1024), (0, 1024)], WOOD_L)
    cv.polygon([(0, 716), (1024, 680), (1024, 724), (0, 762)], WOOD)
    for i in range(5):                                                  # plank seams
        yy = 792 + i * 52
        cv.stroke([(0, yy + 18), (1024, yy - 18)], 4, WOOD_D, alpha=0.45)
    for i in range(26):                                                 # wood grain strokes
        gx, gy = rng.uniform(0, 1000), rng.uniform(740, 1000)
        cv.stroke([(gx, gy), (gx + rng.uniform(40, 130), gy - rng.uniform(0, 6))],
                  3, WOOD_D, alpha=0.22)
    cv.polygon([(0, 716), (1024, 680), (1024, 692), (0, 728)], (255, 230, 180),
               alpha=0.5)                                              # lit back edge
    # potted plant on the counter, far left (fills the third layer)
    cv.ellipse(72, 728, 52, 12, SHADOW, alpha=0.3)
    for i, ang in enumerate((-52, -28, -6, 18, 42)):
        a = math.radians(ang - 90)
        tip = (72 + 74 * math.cos(a), 676 + 74 * math.sin(a))
        cv.bezier((72, 680), (72 + 40 * math.cos(a), 680 + 44 * math.sin(a)),
                  (tip[0] - 14 * math.cos(a), tip[1] - 10 * math.sin(a)), tip,
                  15 - i % 2 * 4, SAGE_D if i % 2 else SAGE, taper=0.75)
    cv.polygon([(38, 676), (106, 676), (96, 728), (48, 728)], TERRA)
    cv.rrect(34, 664, 76, 18, 7, TERRA_D)


def draw_books(cv):
    """Stack of three books the tiny owl stands on (height gag)."""
    cv.ellipse(345, 938, 215, 30, SHADOW, alpha=0.35)
    books = [  # x, y, w, h, cover, pages offset
        (150, 866, 372, 62, TERRA_D),
        (172, 812, 330, 56, SAGE_D),
        (196, 762, 286, 52, TEAL_D),
    ]
    for x, y, w, h, cover in books:
        cv.rrect(x + 8, y + 8, w, h, 10, SHADOW, alpha=0.30)
        cv.rrect(x, y, w, h, 10, cover)
        cv.rrect(x + 14, y + 9, w - 26, h - 18, 6, CREAM)               # pages
        for i in range(3):
            cv.stroke([(x + 24, y + 18 + i * 12), (x + w - 24, y + 18 + i * 12)],
                      3, CREAM_D)
        cv.rrect(x, y, 34, h, 10, cover)                                # spine
        cv.rrect(x + 6, y + 8, 5, h - 16, 2, CREAM, alpha=0.7)
        cv.polygon(heart_points(x + 17, y + h / 2 + 2, 9, 0.95, 0.2), CREAM,
                   alpha=0.85)


def draw_owl(cv, rng):
    """Sleepy owl barista, centre-left. Ear tips ~y155, feet on books ~y762."""
    cx = 322
    # soft cast shadow on wall/counter, falling right-down (window light)
    cv.ellipse(cx + 84, 540, 185, 280, SHADOW, alpha=0.09)
    # tail feathers peeking left
    for i, ang in enumerate((-38, -18, 2)):
        a = math.radians(ang + 180)
        tip = (cx - 150 + 66 * math.cos(a), 712 + 66 * math.sin(a) * -1)
        cv.polygon([(cx - 118, 668 + i * 26), tip, (cx - 104, 706 + i * 24)],
                   CARAMEL_D)
    # body
    cv.ellipse(cx, 582, 168, 206, CARAMEL)
    cv.ellipse(cx - 52, 540, 128, 190, (196, 138, 82), alpha=0.55)      # lit side
    cv.ellipse(cx + 96, 620, 92, 168, CARAMEL_D, alpha=0.45)            # shade side
    # ruffled feather edge around body silhouette
    for k in range(46):
        a = math.radians(18 + k * 7.6)
        ex = cx + 166 * math.cos(a)
        ey = 582 + 204 * math.sin(a)
        if ey < 470:
            continue
        cv.ellipse(ex, ey, 13 + 5 * math.sin(k * 2.3), 10, CARAMEL_D, alpha=0.28)
    # belly
    cv.ellipse(cx - 6, 640, 112, 140, CREAM)
    cv.ellipse(cx - 40, 606, 76, 108, WHITE, alpha=0.5)
    # belly feather scallops
    for row in range(5):
        for col in range(4):
            sx = cx - 78 + col * 44 + (22 if row % 2 else 0)
            sy = 566 + row * 40
            if ((sx - cx + 6) / 104) ** 2 + ((sy - 640) / 132) ** 2 > 0.92:
                continue
            arc = [(sx + 19 * math.cos(math.radians(d)),
                    sy + 13 * math.sin(math.radians(d))) for d in range(15, 170, 15)]
            cv.stroke(arc, 4, CREAM_D)
    # ---- head ----
    cv.ellipse(cx, 372, 172, 158, CARAMEL)
    cv.ellipse(cx - 58, 332, 128, 128, (198, 140, 84), alpha=0.55)
    cv.ellipse(cx + 104, 420, 86, 116, CARAMEL_D, alpha=0.4)
    # ear tufts: many uneven ruffled spikes
    for side in (-1, 1):
        bx = cx + side * 118
        for i in range(7):
            t = i / 6.0
            tipx = bx + side * (44 * t - 8) + rng.uniform(-5, 5)
            tipy = 252 - 96 * math.sin(t * math.pi * 0.72) - rng.uniform(0, 14)
            basex = bx - side * 52 + side * 96 * t
            cv.polygon([(basex - 20, 300 - 34 * t), (tipx, tipy),
                        (basex + 22, 306 - 30 * t)],
                       CARAMEL_D if i % 2 else CARAMEL)
    # crown fluff
    for i in range(9):
        fx = cx - 88 + i * 22
        cv.ellipse(fx, 232 - 26 * math.sin(i / 8.0 * math.pi), 17, 13, CARAMEL)
    # face disc: two cream lobes (owl facial heart)
    cv.ellipse(cx - 66, 382, 86, 96, CREAM)
    cv.ellipse(cx + 66, 382, 86, 96, CREAM)
    cv.polygon([(cx - 66, 452), (cx + 66, 452), (cx, 532)], CREAM)
    cv.ellipse(cx - 66, 382, 86, 96, WHITE, alpha=0.35)
    # brow ridges, sleepy
    cv.bezier((cx - 128, 330), (cx - 92, 306), (cx - 44, 304), (cx - 14, 326),
              13, CARAMEL_D)
    cv.bezier((cx + 14, 322), (cx + 52, 300), (cx + 100, 302), (cx + 128, 330),
              13, CARAMEL_D)
    # RIGHT eye (viewer right): wide open, proud, big highlight
    ex, ey = cx + 66, 384
    cv.ellipse(ex, ey, 41, 46, WHITE)
    cv.ellipse(ex + 3, ey + 2, 34, 39, (122, 72, 30))
    cv.ellipse(ex + 4, ey + 3, 21, 25, INK)
    cv.ellipse(ex - 9, ey - 15, 11, 13, WHITE)
    cv.ellipse(ex + 13, ey + 14, 5, 6, WHITE, alpha=0.9)
    cv.ring(ex, ey, 41, 46, 5, CARAMEL_XD)
    # LEFT eye: lid drooped 70%, lashes, sleepy crescent of iris
    ex, ey = cx - 66, 384
    cv.ellipse(ex, ey, 41, 46, WHITE)
    cv.ellipse(ex - 2, ey + 4, 33, 38, (122, 72, 30))
    cv.ellipse(ex - 2, ey + 6, 20, 24, INK)
    cv.ellipse(ex - 13, ey - 8, 8, 9, WHITE, alpha=0.85)
    # drooping lid covers top ~70%: crescent following the eye outline,
    # sagging lower edge, so only a sleepy crescent of iris shows
    lid = [(ex + 42 * math.cos(math.radians(d)),
            ey + 47 * math.sin(math.radians(d))) for d in range(180, 361, 10)]
    lid += [(ex + 40 - k * 8, ey + 16 + 7 * math.sin(k / 10.0 * math.pi))
            for k in range(11)]
    cv.polygon(lid, (198, 142, 86))
    for lift in (16, 30):                                               # lid creases
        crease = [(ex + 34 - k * 6.8,
                   ey + 16 - lift + 6 * math.sin(k / 10.0 * math.pi))
                  for k in range(11)]
        cv.stroke(crease, 4, CARAMEL_D, alpha=0.55)
    lid_arc = [(ex + 40 - k * 8, ey + 16 + 7 * math.sin(k / 10.0 * math.pi))
               for k in range(11)]
    cv.stroke(lid_arc, 7, CARAMEL_XD)
    for dx in (-26, 0, 26):                                             # lashes
        cv.stroke([(ex + dx, ey + 21 - abs(dx) * 0.1),
                   (ex + dx * 1.14, ey + 34 - abs(dx) * 0.08)], 6, CARAMEL_XD)
    # cheeks
    cv.ellipse(cx - 118, 452, 30, 18, PINK, alpha=0.65)
    cv.ellipse(cx + 118, 452, 30, 18, PINK, alpha=0.65)
    # beak: small orange, slightly open with proud smile
    cv.polygon([(cx - 24, 440), (cx + 24, 440), (cx, 478)], (238, 140, 52))
    cv.polygon([(cx - 24, 440), (cx, 478), (cx, 440)], (248, 168, 84))
    cv.bezier((cx - 34, 486), (cx - 12, 500), (cx + 16, 500), (cx + 36, 484),
              6, CARAMEL_XD)
    # ---- apron (sage) over belly ----
    cv.bezier((cx - 60, 536), (cx - 40, 508), (cx + 40, 508), (cx + 58, 536),
              11, SAGE_D)                                               # neck loop
    apron = [(cx - 82, 532), (cx + 78, 532), (cx + 104, 640),
             (cx + 112, 716), (cx + 58, 746), (cx - 64, 746),
             (cx - 112, 716), (cx - 104, 640)]
    cv.polygon(apron, SAGE)
    cv.polygon([(cx + 26, 532), (cx + 78, 532), (cx + 104, 640),
                (cx + 112, 716), (cx + 58, 746), (cx + 20, 746)],
               SAGE_D, alpha=0.45)
    cv.stroke([(cx - 82, 532), (cx + 78, 532)], 10, SAGE_D)             # bib top
    cv.stroke([(cx - 104, 636), (cx + 104, 636)], 8, SAGE_D, alpha=0.7)  # waist seam
    cv.stroke([(cx - 112, 660), (cx - 190, 694)], 12, SAGE_D)           # waist ties
    cv.bezier((cx - 190, 694), (cx - 220, 658), (cx - 208, 634), (cx - 186, 642),
              10, SAGE_D)
    # pocket + terracotta heart patch + spoon peeking out
    cv.rrect(cx - 58, 652, 104, 78, 14, SAGE_D)
    cv.rrect(cx - 58, 652, 104, 20, 10, SAGE_XD)
    cv.stroke([(cx + 26, 656), (cx + 44, 606)], 9, STEEL_D)
    cv.ellipse(cx + 47, 596, 13, 17, STEEL)
    cv.polygon(heart_points(cx - 26, 698, 21, 0.95, 0.25), TERRA)
    # stitch dashes around apron hem
    for k in range(15):
        t = k / 14.0
        sx = cx - 98 + t * 200
        cv.stroke([(sx, 728 - 12 * math.sin(t * math.pi)),
                   (sx + 8, 728 - 12 * math.sin(t * math.pi))], 4, CREAM,
                  alpha=0.8)
    # right wing reaching up to the pitcher handle (mug drawn over its base)
    cv.polygon([(cx + 104, 556), (cx + 168, 462), (cx + 214, 448),
                (cx + 206, 502), (cx + 150, 588), (cx + 112, 600)], CARAMEL_D)
    cv.polygon([(cx + 112, 552), (cx + 170, 472), (cx + 202, 462),
                (cx + 196, 500), (cx + 150, 576), (cx + 120, 586)],
               CARAMEL, alpha=0.75)
    for i in range(3):
        cv.bezier((cx + 150 + i * 18, 560), (cx + 176 + i * 14, 516),
                  (cx + 192 + i * 8, 488), (cx + 204 + i * 4, 466),
                  6, CARAMEL_XD, alpha=0.55)
    # left wing (viewer left): braced down on the books, feather fingers
    cv.polygon([(cx - 140, 540), (cx - 196, 640), (cx - 188, 748),
                (cx - 140, 762), (cx - 104, 664), (cx - 108, 560)], CARAMEL_D)
    cv.polygon([(cx - 140, 540), (cx - 172, 640), (cx - 166, 730),
                (cx - 140, 740), (cx - 112, 650), (cx - 116, 560)],
               CARAMEL, alpha=0.7)
    for i in range(4):
        cv.bezier((cx - 168 + i * 16, 700), (cx - 176 + i * 18, 736),
                  (cx - 170 + i * 18, 752), (cx - 156 + i * 18, 764),
                  7, CARAMEL_XD, alpha=0.65)
    # feet on the top book
    for fx in (cx - 66, cx + 52):
        for toe in (-24, 0, 24):
            cv.ellipse(fx + toe, 764, 15, 10, (238, 140, 52))
            cv.stroke([(fx + toe, 758), (fx + toe, 772)], 4, TERRA_D, alpha=0.6)


MUG_CX, MUG_CY, MUG_RX, MUG_RY = 628, 612, 300, 128   # mouth ellipse
MUG_BOTTOM = 972


def draw_mug(cv, heart_size, crook):
    """Giant foreground mug; the crooked cream heart is the payoff."""
    cv.ellipse(MUG_CX + 42, MUG_BOTTOM + 16, 300, 36, SHADOW, alpha=0.38)
    # handle (right), behind body edge
    cv.ring(MUG_CX + 306, 782, 86, 118, 40, TEAL_D)
    cv.ring(MUG_CX + 298, 774, 86, 118, 34, TEAL)
    cv.ring(MUG_CX + 288, 762, 80, 108, 16, TEAL_L, alpha=0.8)
    # body: tapered ceramic, lit left / shaded right
    body = []
    for k in range(25):                                  # left wall down
        t = k / 24.0
        body.append((MUG_CX - MUG_RX + 58 * t * t, MUG_CY + t * (MUG_BOTTOM - 64 - MUG_CY)))
    for k in range(17):                                  # bottom curve
        a = math.radians(180 - k * 11.25)
        body.append((MUG_CX + 242 * math.cos(a),
                      MUG_BOTTOM - 64 + 64 * abs(math.sin(a)) ** 0.8))
    for k in range(24, -1, -1):                          # right wall up
        t = k / 24.0
        body.append((MUG_CX + MUG_RX - 58 * t * t, MUG_CY + t * (MUG_BOTTOM - 64 - MUG_CY)))
    cv.polygon(body, TEAL)
    shade = [(MUG_CX + 120, MUG_CY + 30)]
    for k in range(25):
        t = k / 24.0
        shade.append((MUG_CX + MUG_RX - 58 * t * t, MUG_CY + t * (MUG_BOTTOM - 64 - MUG_CY)))
    shade += [(MUG_CX + 180, MUG_BOTTOM - 6), (MUG_CX + 90, MUG_BOTTOM - 30)]
    cv.polygon(shade, TEAL_D, alpha=0.55)
    lite = [(MUG_CX - MUG_RX + 26, MUG_CY + 46), (MUG_CX - 150, MUG_CY + 60),
            (MUG_CX - 168, MUG_BOTTOM - 90), (MUG_CX - 226, MUG_BOTTOM - 60)]
    cv.polygon(lite, TEAL_L, alpha=0.5)
    # terracotta band + cream dots near base (hand-painted)
    band = []
    for k in range(21):
        t = k / 20.0
        band.append((MUG_CX - 262 + t * 524, 884 + 26 * math.sin(t * math.pi)))
    band += [(x, y + 34) for x, y in reversed(band)]
    cv.polygon(band, TERRA, alpha=0.92)
    for k in range(9):
        t = k / 8.0
        cv.ellipse(MUG_CX - 220 + t * 440, 902 + 24 * math.sin(t * math.pi),
                   11, 11, CREAM, alpha=0.9)
    # foot ring shadow
    cv.ellipse(MUG_CX, MUG_BOTTOM - 4, 196, 24, TEAL_D, alpha=0.6)
    # rim + coffee surface
    cv.ellipse(MUG_CX, MUG_CY, MUG_RX, MUG_RY, TEAL_L)
    cv.ellipse(MUG_CX, MUG_CY - 4, MUG_RX - 16, MUG_RY - 14, CREAM)
    cv.ellipse(MUG_CX, MUG_CY, MUG_RX - 30, MUG_RY - 24, COFFEE)
    cv.ellipse(MUG_CX - 70, MUG_CY - 26, 190, 66, COFFEE_L, alpha=0.55)
    cv.ellipse(MUG_CX + 130, MUG_CY + 34, 130, 48, (70, 38, 18), alpha=0.6)
    # crema swirls around the heart
    for (sx, sy, srx, sry) in ((MUG_CX - 196, MUG_CY + 30, 62, 22),
                               (MUG_CX + 208, MUG_CY - 28, 54, 19),
                               (MUG_CX + 168, MUG_CY + 58, 70, 20)):
        cv.ring(sx, sy, srx, sry, 9, COFFEE_L, alpha=0.75)
    # THE crooked heart, huge, cream foam with a soft shadow offset
    pts = heart_points(MUG_CX + 14, MUG_CY + 10, heart_size, 0.45, crook)
    cv.polygon([(x + 7, y + 8) for x, y in pts], (70, 38, 18), alpha=0.55)
    cv.polygon(pts, FOAM)
    inner = heart_points(MUG_CX + 2, MUG_CY + 6, heart_size * 0.78, 0.45, crook)
    cv.polygon(inner, WHITE, alpha=0.75)
    # foam dots trailing from the bent tip + a few stray blobs
    for (dx, dy, r) in ((150, 92, 13), (196, 104, 9), (232, 110, 6),
                        (-238, -40, 10), (-258, 6, 7), (120, -84, 8)):
        cv.ellipse(MUG_CX + dx, MUG_CY + dy, r, r * 0.62, FOAM, alpha=0.95)
    # glossy rim highlight, upper left
    arc = [(MUG_CX + (MUG_RX - 8) * math.cos(math.radians(d)),
            MUG_CY - 2 + (MUG_RY - 8) * math.sin(math.radians(d)))
           for d in range(150, 232, 6)]
    cv.stroke(arc, 10, WHITE, alpha=0.75)


def draw_pour(cv):
    """Right wing + steel pitcher + thin curving milk stream + steam."""
    # pitcher: tilted steel jug, spout toward mug centre
    px, py = 548, 438
    cv.ellipse(px + 26, py + 96, 74, 18, SHADOW, alpha=0.25)
    jug = [(px - 66, py - 44), (px + 30, py - 74), (px + 84, py - 40),
           (px + 66, py + 58), (px + 22, py + 92), (px - 44, py + 84),
           (px - 74, py + 20)]
    cv.polygon(jug, STEEL)
    cv.polygon([(px + 30, py - 74), (px + 84, py - 40), (px + 66, py + 58),
                (px + 22, py + 92), (px + 6, py + 40)], STEEL_D, alpha=0.65)
    cv.polygon([(px - 66, py - 44), (px - 30, py - 58), (px - 34, py + 70),
                (px - 58, py + 60)], WHITE, alpha=0.65)
    # spout lip + milk surface inside
    cv.polygon([(px + 30, py - 74), (px + 104, py - 52), (px + 84, py - 40),
                (px + 44, py - 52)], STEEL_D)
    cv.ellipse(px + 8, py - 56, 52, 15, FOAM)
    cv.ring(px - 78, py + 2, 30, 44, 13, STEEL_D)        # handle
    # feather fingers gripping the handle
    for i in range(4):
        cv.ellipse(px - 88 + i * 4, py - 26 + i * 24, 17, 12, CARAMEL_D)
        cv.ellipse(px - 92 + i * 4, py - 30 + i * 24, 11, 8, CARAMEL)
    # milk stream: thin, curving, landing in the heart's dip
    cv.bezier((px + 100, py - 44), (px + 140, py + 30), (628, 520),
              (636, 576), 13, WHITE, alpha=0.95, taper=0.45)
    cv.bezier((px + 100, py - 44), (px + 132, py + 26), (622, 516),
              (632, 572), 5, FOAM, alpha=0.9, taper=0.4)
    cv.ellipse(638, 582, 26, 11, FOAM)                   # splash pool
    cv.ellipse(638, 580, 14, 6, WHITE)
    for (dx, dy, r) in ((-30, -14, 5), (26, -20, 4), (40, -4, 3)):
        cv.ellipse(638 + dx, 580 + dy, r, r, FOAM)
    # steam curls rising either side of the stream
    for (sx, ph, wd, al) in ((782, 1.4, 19, 0.16), (856, 2.6, 15, 0.13)):
        pts = []
        for k in range(25):
            t = k / 24.0
            pts.append((sx + 30 * math.sin(t * 5.2 + ph) * (0.4 + t),
                        514 - t * 138))
        cv.stroke(pts, wd, WHITE, alpha=al)


def draw_foreground(cv, rng):
    # croissant on a plate, lower left
    cv.ellipse(150, 972, 128, 30, SHADOW, alpha=0.35)
    cv.ellipse(140, 958, 122, 34, CREAM)
    cv.ellipse(140, 954, 96, 25, CREAM_D)
    for i, (dx, dy, r) in enumerate(((-58, 6, 30), (-28, -8, 38), (8, -14, 42),
                                     (44, -6, 36), (70, 8, 27))):
        cv.ellipse(140 + dx, 940 + dy, r, r * 0.72,
                   (216, 152, 84) if i % 2 else (232, 174, 104))
        cv.bezier((140 + dx - r * 0.5, 940 + dy - r * 0.4),
                  (140 + dx, 940 + dy - r * 0.75),
                  (140 + dx + r * 0.4, 940 + dy - r * 0.3),
                  (140 + dx + r * 0.55, 940 + dy + r * 0.2),
                  6, TERRA_D, alpha=0.55)
    # scattered coffee beans on the counter
    for _ in range(16):
        bx = rng.uniform(280, 990)
        by = rng.uniform(940, 1006)
        if 420 < bx < 900 and by < 992:
            continue
        r = rng.uniform(9, 14)
        cv.ellipse(bx + 3, by + 4, r, r * 0.7, SHADOW, alpha=0.3)
        cv.ellipse(bx, by, r, r * 0.72, COFFEE)
        cv.bezier((bx - r * 0.7, by), (bx - r * 0.2, by - r * 0.4),
                  (bx + r * 0.2, by + r * 0.4), (bx + r * 0.7, by),
                  3.5, (60, 34, 16))
    # spoon resting right of the mug
    cv.stroke([(958, 936), (1002, 992)], 11, STEEL_D)
    cv.ellipse(950, 928, 24, 15, STEEL)
    cv.ellipse(946, 924, 13, 8, WHITE, alpha=0.8)


def finish(cv, rng):
    """Box-downscale 2x -> 1024, then hand grain + warm vignette."""
    src, out = cv.buf, bytearray(1024 * 1024 * 3)
    stride = W * 3
    for y in range(1024):
        r0 = (2 * y) * stride
        r1 = r0 + stride
        o = y * 1024 * 3
        for x in range(1024):
            i = x * 6
            j = o + x * 3
            out[j] = (src[r0 + i] + src[r0 + i + 3] + src[r1 + i] + src[r1 + i + 3]) >> 2
            out[j + 1] = (src[r0 + i + 1] + src[r0 + i + 4] + src[r1 + i + 1] + src[r1 + i + 4]) >> 2
            out[j + 2] = (src[r0 + i + 2] + src[r0 + i + 5] + src[r1 + i + 2] + src[r1 + i + 5]) >> 2
    # hand grain in 2x2 blocks: visible texture, still compresses under 1 MiB
    noise = [rng.randint(-4, 4) for _ in range(512 * 512)]
    for y in range(1024):
        dy = (y - 512) / 512.0
        o = y * 1024 * 3
        nrow = (y // 2) * 512
        for x in range(1024):
            dx = (x - 512) / 512.0
            d2 = dx * dx + dy * dy
            vig = 1.0 - 0.16 * max(0.0, d2 - 0.55)
            grain = noise[nrow + x // 2]
            j = o + x * 3
            for c in range(3):
                v = int(out[j + c] * vig) + grain
                out[j + c] = 0 if v < 0 else (255 if v > 255 else v)
    return out


def write_png(path, pixels):
    raw = bytearray()
    for y in range(1024):
        raw.append(0)
        raw += pixels[y * 1024 * 3:(y + 1) * 1024 * 3]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def main():
    # Draft switch for internal duels only; the shipped default is the
    # giant, strongly crooked heart (draft B) chosen after viewing both.
    variant = os.environ.get("LATTE_VARIANT", "B")
    if variant == "A":
        heart_size, crook = 150, 0.45
    else:
        heart_size, crook = 192, 0.9
    rng = random.Random(20261217)
    cv = Canvas()
    draw_background(cv, rng)
    draw_books(cv)
    draw_owl(cv, rng)
    draw_mug(cv, heart_size, crook)
    draw_pour(cv)
    draw_foreground(cv, rng)
    pixels = finish(cv, rng)
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or os.environ.get("OUT_DIR") or "."
    os.makedirs(out_dir, exist_ok=True)
    write_png(os.path.join(out_dir, "entry.png"), pixels)


if __name__ == "__main__":
    main()
