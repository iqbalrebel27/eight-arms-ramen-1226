#!/usr/bin/env python3
"""Eight Arms, One Pot - stdlib-only rasterizer illustration.
Warm night ramen kitchen: one huge focused octopus chef, eight arms
radiating to eight different jobs. 2x supersampling -> 1024x1024 PNG.
No text or numerals anywhere in the image.
"""
import math, os, struct, zlib

SS = 2
W = H = 1024

# ---------- palette (limited, warm) ----------
INK      = (58, 30, 36)
BG_T     = (52, 34, 54)      # deep plum-brown night wall
BG_B     = (110, 56, 44)     # warm brown low
GLOW     = (255, 176, 92)
CREAM    = (255, 244, 214)
CORAL    = (255, 116, 96)
CORAL_D  = (224, 72, 70)
CORAL_L  = (255, 164, 132)
CORAL_XL = (255, 196, 160)
SUCKER   = (255, 220, 200)
TEAL     = (26, 122, 122)
TEAL_D   = (16, 82, 92)
TEAL_L   = (76, 178, 166)
RED      = (216, 52, 58)
RED_D    = (160, 34, 48)
WOOD     = (150, 92, 50)
WOOD_D   = (104, 60, 32)
WOOD_L   = (196, 138, 82)
NOODLE   = (255, 210, 92)
NOODLE_D = (238, 168, 54)
BROTH    = (250, 158, 62)
GREEN    = (92, 196, 96)
GREEN_D  = (46, 144, 74)
GOLD     = (255, 198, 70)
WHITE    = (255, 252, 244)
PINK     = (255, 152, 148)
GREY     = (116, 126, 140)
GREY_D   = (70, 80, 96)
ORANGE   = (255, 140, 48)
YOLK     = (255, 166, 34)
BLUE     = (140, 214, 248)
SHADOW   = (74, 40, 34)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.buf = bytearray(w * h * 3)

    def span(self, y, x0, x1, c):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0); x1 = min(self.w - 1, x1)
        if x1 < x0:
            return
        i = (y * self.w + x0) * 3
        n = x1 - x0 + 1
        self.buf[i:i + n * 3] = bytes(c) * n

    def rect(self, x, y, w, h, c):
        x, y, w, h = int(x), int(y), int(w), int(h)
        for yy in range(y, y + h):
            self.span(yy, x, x + w - 1, c)

    def ellipse(self, cx, cy, rx, ry, c):
        cx, cy, rx, ry = float(cx), float(cy), float(rx), float(ry)
        y0, y1 = int(cy - ry), int(cy + ry)
        for y in range(y0, y1 + 1):
            t = (y - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self.span(y, int(cx - dx), int(cx + dx), c)

    def circle(self, cx, cy, r, c):
        self.ellipse(cx, cy, r, r, c)

    def polygon(self, pts, c):
        ys = [p[1] for p in pts]
        y0, y1 = int(min(ys)), int(max(ys))
        n = len(pts)
        for y in range(y0, y1 + 1):
            xs = []
            for i in range(n):
                x1, yy1 = pts[i]; x2, yy2 = pts[(i + 1) % n]
                if (yy1 <= y < yy2) or (yy2 <= y < yy1):
                    xs.append(x1 + (y - yy1) * (x2 - x1) / (yy2 - yy1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(y, int(xs[i]), int(xs[i + 1]), c)

    def thick_line(self, x1, y1, x2, y2, w, c):
        d = math.hypot(x2 - x1, y2 - y1)
        steps = max(2, int(d / max(2.0, w * 0.35)))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, w / 2, c)

    def polyline(self, pts, w, c):
        for i in range(len(pts) - 1):
            self.thick_line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], w, c)

    def arc(self, cx, cy, rx, ry, a0, a1, w, c):
        steps = max(8, int(abs(a1 - a0) * max(rx, ry) / max(2.0, w * 0.35)))
        prev = None
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
            if prev:
                self.thick_line(prev[0], prev[1], p[0], p[1], w, c)
            prev = p

    def bezier_pts(self, p0, p1, p2, p3, steps=48):
        pts = []
        for i in range(steps + 1):
            t = i / steps; u = 1 - t
            x = u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0]
            y = u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]
            pts.append((x, y))
        return pts

    def tapered(self, pts, r0, r1, c, outline=None, ow=0):
        n = len(pts)
        if outline:
            for i, (x, y) in enumerate(pts):
                r = r0 + (r1 - r0) * i / (n - 1)
                self.circle(x, y, r + ow, outline)
        for i, (x, y) in enumerate(pts):
            r = r0 + (r1 - r0) * i / (n - 1)
            self.circle(x, y, r, c)


cv = Canvas(W * SS, H * SS)


def S(v):
    return v * SS


def rect(x, y, w, h, c): cv.rect(S(x), S(y), S(w), S(h), c)
def ell(cx, cy, rx, ry, c): cv.ellipse(S(cx), S(cy), S(rx), S(ry), c)
def circ(cx, cy, r, c): cv.circle(S(cx), S(cy), S(r), c)
def poly(pts, c): cv.polygon([(S(x), S(y)) for x, y in pts], c)
def line(x1, y1, x2, y2, w, c): cv.thick_line(S(x1), S(y1), S(x2), S(y2), S(w), c)
def pline(pts, w, c): cv.polyline([(S(x), S(y)) for x, y in pts], S(w), c)
def arc(cx, cy, rx, ry, a0, a1, w, c): cv.arc(S(cx), S(cy), S(rx), S(ry), a0, a1, S(w), c)


def steam(cx, cy, scale=1.0):
    """Thick white steam curls - high contrast on the dark wall."""
    for dx, ph in ((-30, 0.0), (28, 1.6)):
        pts = []
        for i in range(27):
            t = i / 26
            x = cx + dx * scale + 20 * scale * math.sin(ph + t * 5.4)
            y = cy - t * 118 * scale
            pts.append((x, y))
        pline(pts, 16 * scale, (255, 226, 196))
        pline(pts, 10 * scale, WHITE)


def bowl(cx, cy, r, body=RED, body_d=RED_D, steam_on=True):
    """Ramen bowl, cy = rim centre. Shadow, glossy body, loaded top."""
    ell(cx, cy + r * 0.86, r * 0.92, r * 0.20, SHADOW)
    for rr, cc, dy in ((r + 5, INK, 5), (r, body, 0)):
        pts = [(cx + rr * math.cos(math.pi * i / 28),
                cy + dy + rr * 0.82 * math.sin(math.pi * i / 28)) for i in range(29)]
        poly(pts, cc)
    arc(cx, cy + 4, r * 0.84, r * 0.66, math.pi * 0.55, math.pi * 0.95, 10, body_d)
    arc(cx, cy + 2, r * 0.80, r * 0.60, math.pi * 0.08, math.pi * 0.30, 8,
        lerp(body, WHITE, 0.45))                       # gloss sweep
    rect(cx - r * 0.36, cy + r * 0.76, r * 0.72, 13, body_d)
    ell(cx, cy, r + 5, r * 0.32, INK)
    ell(cx, cy, r, r * 0.29, CREAM)
    ell(cx, cy, r * 0.89, r * 0.22, BROTH)
    for i in range(7):                                  # noodle swirls
        x = cx - r * 0.60 + i * r * 0.20
        arc(x, cy - 2, r * 0.13, r * 0.10, math.pi, 2 * math.pi, 8, NOODLE)
    circ(cx + r * 0.44, cy - 4, r * 0.17, INK)          # narutomaki
    circ(cx + r * 0.44, cy - 4, r * 0.15, WHITE)
    arc(cx + r * 0.44, cy - 4, r * 0.09, r * 0.09, 0, 4.8, 6, PINK)
    ell(cx - r * 0.48, cy - 2, r * 0.20, r * 0.12, GREEN_D)   # greens mound
    ell(cx - r * 0.48, cy - 6, r * 0.16, r * 0.09, GREEN)
    for gx, gy in ((-0.18, -0.08), (0.08, 0.04), (0.66, 0.06)):
        circ(cx + gx * r, cy + gy * r, 7, GREEN)
        circ(cx + gx * r, cy + gy * r, 3.5, GREEN_D)
    if steam_on:
        steam(cx, cy - r * 0.42, scale=r / 125.0)


def arm(p0, p1, p2, p3, r0=40, r1=21):
    """One octopus arm: outline, shaded coral, highlight, suckers, hand."""
    pts = cv.bezier_pts(tuple(S(v) for v in p0), tuple(S(v) for v in p1),
                        tuple(S(v) for v in p2), tuple(S(v) for v in p3), steps=46)
    cv.tapered(pts, S(r0), S(r1), CORAL_D, outline=INK, ow=S(6))
    cv.tapered([(x, y - S(5)) for x, y in pts], S(r0 * 0.88), S(r1 * 0.88), CORAL)
    hi = [(x - S(8), y - S(r0 * 0.38)) for x, y in pts[4:-4]]
    cv.tapered(hi, S(r0 * 0.30), S(r1 * 0.30), CORAL_L)
    for i in range(9, len(pts) - 3, 6):
        x, y = pts[i]
        r = (r0 + (r1 - r0) * i / (len(pts) - 1))
        cv.circle(x + S(7), y + S(r * 0.48), S(8), SUCKER)
        cv.circle(x + S(7), y + S(r * 0.48), S(3.6), CORAL_D)
    hx, hy = p3
    circ(hx, hy, r1 + 6, INK)
    circ(hx, hy, r1, CORAL)
    circ(hx - 7, hy - 8, r1 * 0.44, CORAL_L)


def hand(hx, hy, r=22):
    circ(hx, hy, r + 6, INK)
    circ(hx, hy, r, CORAL)
    circ(hx - 7, hy - 8, r * 0.44, CORAL_L)


# ================= background: warm night kitchen =================
for y in range(H):
    rect(0, y, W, 1, lerp(BG_T, BG_B, y / H))
# big soft amber glow behind the chef (stepped ellipses = smooth falloff)
for i in range(90, 0, -1):
    t = i / 90
    ell(480, 452, 140 + 460 * t, 130 + 420 * t,
        lerp((255, 205, 132), (96, 52, 48), t ** 1.4))
# string of warm bulbs under the noren
for i in range(13):
    bx = 44 + i * 78
    by = 122 + 26 * math.sin(math.pi * (i % 4) / 3)
    circ(bx, by, 15, lerp(GLOW, BG_B, 0.45))
    circ(bx, by, 8, GOLD)
    circ(bx - 2, by - 3, 3, CREAM)

# noren curtain across the top
for i in range(5):
    x = i * 208 + 4
    rect(x, 0, 196, 88, TEAL_D)
    rect(x, 76, 196, 12, TEAL)
    circ(x + 98, 42, 24, CREAM)
    circ(x + 98, 42, 14, TEAL_D)
    circ(x + 98, 42, 7, CREAM)
rect(0, 88, W, 9, WOOD_D)

# glowing red paper lanterns, top corners
for lx in (932,):
    for i in range(40, 0, -1):
        t = i / 40
        ell(lx, 196, 34 + 88 * t, 30 + 78 * t, lerp((255, 178, 96), (120, 70, 52), t ** 1.3))
    line(lx, 92, lx, 138, 6, INK)
    ell(lx, 198, 52, 62, INK)
    ell(lx, 198, 47, 57, RED)
    ell(lx - 14, 190, 26, 48, lerp(RED, ORANGE, 0.55))
    for k in (-30, -15, 0, 15, 30):
        arc(lx, 198, 47 - abs(k) * 0.55, 57, math.pi * 0.5 + k / 90,
            math.pi * 1.5 - k / 90, 4, RED_D)
    rect(lx - 20, 132, 40, 12, GOLD)
    rect(lx - 20, 252, 40, 12, GOLD)
    line(lx, 264, lx, 300, 6, RED_D)

# ================= counter =================
rect(0, 812, W, 212, WOOD_D)
rect(0, 788, W, 36, WOOD_L)
rect(0, 788, W, 9, lerp(WOOD_L, CREAM, 0.45))
rect(0, 818, W, 8, WOOD_D)
for i in range(4):
    rect(0, 862 + i * 44, W, 5, lerp(WOOD_D, INK, 0.4))
for x in (170, 512, 854):
    rect(x, 830, 6, 194, lerp(WOOD_D, INK, 0.4))
# warm light pool on the counter top
ell(512, 806, 470, 20, lerp(WOOD_L, GLOW, 0.35))

# ================= eight arms (origins hidden behind head) =================
arm((330, 330), (180, 270), (140, 210), (196, 196))          # 1 towel, top-left
arm((300, 500), (140, 500), (96, 430), (132, 392))           # 2 sprinkle, left
arm((340, 640), (230, 660), (210, 590), (262, 566))          # 3 stir pot, low-left
arm((600, 320), (668, 190), (706, 168), (716, 206))          # 4 noodle pull, top
arm((640, 360), (800, 250), (868, 262), (862, 318))          # 5 egg, top-right
arm((680, 520), (840, 520), (912, 470), (908, 420))          # 6 ladle, right
arm((660, 640), (800, 720), (876, 700), (892, 648))          # 7 serve bowl, low-right
# (arm 8 bell is drawn in front of the skirt, with its prop below)

# ================= octopus head (huge, dominant) =================
HX, HY = 480, 452
ell(HX, HY + 6, 268, 262, INK)
# shaded dome: dark base, then lighter masses toward top-left light
ell(HX, HY, 260, 254, CORAL_D)
ell(HX - 22, HY - 26, 240, 230, CORAL)
ell(HX - 84, HY - 108, 120, 96, lerp(CORAL, CORAL_L, 0.55))
ell(HX - 44, HY - 40, 204, 192, CORAL)
ell(HX - 104, HY - 132, 58, 44, lerp(CORAL_L, CORAL_XL, 0.5))
# skirt bumps merging into the counter line
for bx in (300, 392, 484, 576, 656):
    circ(bx, 700, 56, INK)
for bx in (300, 392, 484, 576, 656):
    circ(bx, 692, 50, CORAL)
    circ(bx - 14, 676, 20, CORAL_L)
# golden rim light down the right side (from lantern / pot)
arc(HX, HY, 256, 250, -0.55, 0.95, 13, lerp(CORAL, GOLD, 0.65))
# spots
for sx, sy, sr in ((292, 560, 17), (668, 540, 19), (690, 620, 13), (278, 632, 12)):
    circ(sx, sy, sr, CORAL_D)

# headband: curved band hugging the dome + red disc + knot at right end
band_top = []
band_bot = []
for i in range(25):
    t = i / 24
    x = 252 + 456 * t
    y = 330 - 66 * (math.sin(math.pi * t) ** 0.85)
    band_top.append((x, y))
    band_bot.append((x, y + 64))
band_bot.reverse()
poly([(x, y + 7) for x, y in band_top + band_bot], INK)
poly(band_top + band_bot, WHITE)
pline([(x, y + 48) for x, y in band_top[2:-2]], 7, (240, 226, 204))
circ(HX, 296, 35, INK); circ(HX, 296, 31, RED)
circ(HX - 10, 286, 10, lerp(RED, WHITE, 0.4))
circ(252, 362, 17, INK); circ(252, 362, 13, WHITE)

# face: focused squint, eyes locked right on the noodle pull
for ex in (392, 566):
    ell(ex, 478, 58, 52, INK)
    ell(ex, 476, 52, 46, WHITE)
    circ(ex + 22, 488, 25, INK)
    circ(ex + 31, 478, 9, WHITE)
    circ(ex + 12, 498, 5, WHITE)
    arc(ex, 470, 56, 44, math.pi * 1.06, math.pi * 1.94, 13, INK)   # lid
line(322, 412, 448, 440, 21, INK)      # determined brows
line(640, 412, 514, 440, 21, INK)
# open grin with one fang
for rr, cc, dy in ((66, INK, 5), (60, (120, 38, 48), 0)):
    pts = [(HX + rr * math.cos(math.pi * i / 26),
            584 + dy + rr * 0.74 * math.sin(math.pi * i / 26)) for i in range(27)]
    poly(pts, cc)
ell(HX, 616, 34, 16, (242, 112, 122))
poly([(HX - 44, 584), (HX - 24, 584), (HX - 34, 610)], WHITE)   # fang
pline([(HX - 60, 584), (HX + 60, 584)], 8, INK)
ell(322, 566, 40, 23, PINK)
ell(640, 566, 40, 23, PINK)
# flying sweat drops + motion arcs (humour / effort)
for sx, sy, ang in ((196, 330, -0.8), (238, 452, -1.1)):
    dx, dy = math.sin(ang) * 40, -math.cos(ang) * 40
    poly([(sx + dx, sy + dy), (sx - 21, sy + 16), (sx + 21, sy + 16)], INK)
    circ(sx, sy + 12, 21, INK)
    poly([(sx + dx * 0.88, sy + dy * 0.88), (sx - 15, sy + 13), (sx + 15, sy + 13)], BLUE)
    circ(sx, sy + 12, 16, BLUE)
    circ(sx - 6, sy + 5, 6, WHITE)

# ================= props at the eight hands =================
# --- 1 towel: slanted draped cloth, hand gripping it, wavy hem ---
tw_top = [(92 + i * 14, 156 - i * 4 + 6 * math.sin(i * 0.8)) for i in range(10)]
tw_bot = [(218 - i * 14, 272 - (9 - i) * 3 + 16 * math.sin(i * 1.15 + 0.6)) for i in range(10)]
poly([(x, y + 7) for x, y in tw_top + tw_bot], INK)
poly(tw_top + tw_bot, WHITE)
poly([(92, 156), (118, 150), (114, 254), (94, 246)], (242, 236, 222))  # fold shade
for off in (88, 114):
    pline([(96 + i * 14, 156 - i * 4 + off + 6 * math.sin(i * 0.8)) for i in range(10)], 10, TEAL_L)
pline([(178, 132), (182, 248)], 6, (234, 224, 206))
hand(196, 196)

# --- 3 big pot on burner, low-left (arm 3 stirs, arm 2 sprinkles) ---
ell(206, 800, 120, 15, SHADOW)
rect(116, 764, 196, 22, GREY_D)
for fx in (140, 188, 236, 280):
    poly([(fx, 764), (fx + 16, 732), (fx + 32, 764)], ORANGE)
    poly([(fx + 8, 764), (fx + 16, 744), (fx + 24, 764)], GOLD)
poly([(84, 612), (336, 612), (310, 768), (110, 768)], INK)
poly([(94, 620), (326, 620), (302, 760), (118, 760)], TEAL_D)
poly([(94, 620), (168, 620), (156, 760), (118, 760)], TEAL)
arc(210, 640, 104, 96, math.pi * 0.15, math.pi * 0.5, 9, TEAL_L)
ell(210, 614, 130, 36, INK)
ell(210, 612, 124, 33, GREY)
ell(210, 612, 110, 27, BROTH)
for i in range(7):
    arc(132 + i * 27, 610, 17, 9, math.pi, 2 * math.pi, 7, NOODLE)
circ(86, 676, 19, INK); circ(86, 676, 13, GREY_D)
circ(334, 676, 19, INK); circ(334, 676, 13, GREY_D)
steam(210, 572, scale=1.15)
# stirring spoon from hand 3 into the pot
line(262, 566, 292, 652, 17, INK)
line(262, 566, 292, 652, 10, WOOD_L)
ell(298, 664, 25, 17, INK); ell(298, 662, 20, 13, WOOD)
hand(262, 566)
# --- 2 scallions raining from hand 2 into the pot ---
for gx, gy in ((140, 440), (118, 478), (162, 486), (132, 522), (176, 530),
               (150, 562), (196, 566), (172, 592)):
    circ(gx, gy, 11, GREEN_D); circ(gx, gy, 7.5, GREEN); circ(gx, gy, 3, CREAM)
hand(132, 392)
for gx, gy in ((118, 380), (142, 374), (132, 398)):
    circ(gx, gy, 9, GREEN)

# --- 5 egg halves: flat cut side up, yolk low - reads as egg, not eyes ---
for ex, ey in ((812, 300), (900, 316)):
    pts = [(ex + 46 * math.cos(math.pi * i / 20), ey + 52 * math.sin(math.pi * i / 20))
           for i in range(21)]
    poly([(x, y + 6) for x, y in pts], INK)
    poly(pts, WHITE)
    ell(ex, ey + 2, 46, 13, INK)
    ell(ex, ey, 42, 11, CREAM)
    circ(ex, ey + 24, 21, INK); circ(ex, ey + 24, 18, YOLK)
    circ(ex - 6, ey + 17, 6, (255, 216, 126))
hand(856, 356)

# --- counter bowls (centre + noodle-pull target) ---
bowl(428, 796, 92, body=TEAL, body_d=TEAL_D)
bowl(712, 802, 102, body=RED, body_d=RED_D)

# --- 4 noodle pull: chopsticks high, thick strands down to the red bowl ---
for i in range(10):
    x_top = 682 + i * 8.5
    x_bot = 652 + i * 13.5
    pts = [(x_top + (x_bot - x_top) * t + 9 * math.sin(t * 6.5 + i * 1.3),
            268 + t * 512) for t in [j / 22 for j in range(23)]]
    pline(pts, 10, NOODLE_D if i % 2 else NOODLE)
for x1, y1, x2, y2 in ((676, 420, 772, 540), (766, 430, 668, 560), (680, 620, 758, 700)):
    line(x1, y1, x2, y2, 8, NOODLE_D)
line(716, 206, 668, 282, 15, INK); line(716, 206, 668, 282, 9, WOOD_D)
line(734, 220, 706, 290, 15, INK); line(734, 220, 706, 290, 9, WOOD)
hand(716, 206)
steam(712, 742, scale=0.8)

# --- 7 served bowl in hand, low-right ---
hand(892, 656)
bowl(892, 600, 80, body=RED, body_d=RED_D, steam_on=False)
steam(892, 556, scale=0.55)

# --- 6 ladle: long handle, small deep cup, broth stream to served bowl ---
line(908, 420, 884, 506, 16, INK); line(908, 420, 884, 506, 9, WOOD_L)
pts = [(884 + 40 * math.cos(math.pi * i / 20), 512 + 34 * math.sin(math.pi * i / 20))
       for i in range(21)]
poly([(x, y + 5) for x, y in pts], INK)
poly(pts, GREY)
ell(884, 512, 40, 13, INK); ell(884, 510, 36, 11, GREY_D); ell(884, 509, 30, 8, BROTH)
stream = [(896 + 6 * math.sin(t * 9), 540 + t * 44) for t in [j / 12 for j in range(13)]]
pline(stream, 13, BROTH)
pline(stream, 5, (255, 200, 116))
hand(908, 420)

# --- 8 counter bell, arm in front of the skirt, hand on the button ---
arm((600, 680), (692, 798), (622, 820), (574, 748), r0=34, r1=19)
arc(574, 812, 70, 56, math.pi * 1.08, math.pi * 1.42, 10, GOLD)
arc(574, 812, 70, 56, math.pi * 1.58, math.pi * 1.92, 10, GOLD)
ell(574, 826, 56, 16, INK); ell(574, 824, 52, 14, GOLD)
poly([(528, 824), (620, 824), (602, 772), (546, 772)], INK)
poly([(536, 822), (612, 822), (598, 778), (550, 778)], GOLD)
ell(562, 800, 14, 18, (255, 230, 146))
circ(574, 768, 15, INK); circ(574, 768, 12, RED)
hand(574, 748, r=20)

# wooden plaque with a bowl glyph on the counter front (no text)
rect(412, 884, 200, 104, INK)
rect(420, 892, 184, 88, WOOD)
rect(420, 892, 184, 10, WOOD_L)
bowl(512, 928, 56, body=RED, body_d=RED_D, steam_on=False)

# ================= customers peeking over the counter =================
# cat, bottom-left
poly([(66, 958), (84, 868), (140, 932)], INK)
poly([(212, 958), (194, 868), (138, 932)], INK)
poly([(80, 944), (92, 892), (128, 932)], (246, 164, 86))
poly([(198, 944), (186, 892), (150, 932)], (246, 164, 86))
poly([(92, 926), (100, 898), (118, 924)], PINK)
poly([(186, 926), (178, 898), (160, 924)], PINK)
ell(139, 966, 88, 72, INK)
ell(139, 962, 82, 67, (246, 164, 86))
for sx in (106, 139, 172):
    line(sx, 904, sx, 930, 10, (208, 118, 54))
for ex in (106, 172):
    circ(ex, 954, 18, INK); circ(ex, 954, 15, WHITE)
    circ(ex + 4, 946, 9, INK); circ(ex + 7, 942, 3.5, WHITE)
ell(139, 992, 14, 12, INK); ell(139, 990, 11, 9, (120, 38, 48))
poly([(129, 974), (149, 974), (139, 985)], PINK)
for wy, sgn in ((978, -1), (994, -1), (978, 1), (994, 1)):
    line(139 + sgn * 36, wy, 139 + sgn * 84, wy - 7, 5, INK)
ell(62, 970, 28, 19, INK); ell(62, 966, 23, 15, (246, 164, 86))
ell(216, 970, 28, 19, INK); ell(216, 966, 23, 15, (246, 164, 86))

# rabbit, bottom-right
for ex in (838, 914):
    ell(ex, 890, 30, 82, INK)
    ell(ex, 890, 25, 77, (240, 234, 242))
    ell(ex, 898, 12, 56, PINK)
ell(876, 970, 84, 66, INK)
ell(876, 966, 78, 61, (240, 234, 242))
for ex in (844, 908):
    circ(ex, 958, 17, INK); circ(ex, 958, 14, WHITE)
    circ(ex - 4, 950, 9, INK); circ(ex - 1, 946, 3.5, WHITE)
ell(876, 994, 13, 11, INK); ell(876, 992, 10, 8, (120, 38, 48))
poly([(866, 976), (886, 976), (876, 987)], PINK)
ell(832, 986, 19, 12, PINK); ell(920, 986, 19, 12, PINK)
ell(800, 972, 26, 17, INK); ell(800, 968, 21, 13, (240, 234, 242))
ell(952, 972, 26, 17, INK); ell(952, 968, 21, 13, (240, 234, 242))

# (no vignette: it swallowed the corners and customers)


# ================= downsample + PNG =================
def downsample():
    src, sw = cv.buf, cv.w
    out = bytearray(W * H * 3)
    for y in range(H):
        r0 = (2 * y) * sw * 3
        r1 = (2 * y + 1) * sw * 3
        o = y * W * 3
        for x in range(W):
            i0 = r0 + 6 * x; i1 = r1 + 6 * x
            out[o] = (src[i0] + src[i0 + 3] + src[i1] + src[i1 + 3]) >> 2
            out[o + 1] = (src[i0 + 1] + src[i0 + 4] + src[i1 + 1] + src[i1 + 4]) >> 2
            out[o + 2] = (src[i0 + 2] + src[i0 + 5] + src[i1 + 2] + src[i1 + 5]) >> 2
            o += 3
    return out


def write_png(path, pixels):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += pixels[y * stride:(y + 1) * stride]
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))
    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 6)) +
           chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "."
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    write_png(path, downsample())
    print(path)


if __name__ == "__main__":
    main()
