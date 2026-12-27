#!/usr/bin/env python3
"""Eight Arms, One Pot - stdlib-only rasterizer illustration.
Bright warm ramen kitchen: one huge focused octopus chef, eight tapered
arms radiating with clear gaps to eight different jobs. 2x supersampling
-> 1024x1024 PNG. No text or numerals anywhere in the image.
"""
import math, os, struct, zlib

SS = 2
W = H = 1024

# ---------- palette (limited, bright + warm) ----------
INK      = (74, 38, 40)
BG_T     = (253, 219, 168)
BG_B     = (241, 166, 106)
GLOW     = (255, 190, 100)
CREAM    = (255, 246, 220)
CORAL    = (255, 122, 98)
CORAL_D  = (226, 74, 70)
CORAL_L  = (255, 172, 140)
CORAL_XL = (255, 202, 170)
SUCKER   = (255, 224, 202)
TEAL     = (34, 132, 130)
TEAL_D   = (22, 98, 106)
TEAL_L   = (84, 184, 172)
TILE     = (70, 156, 150)
TILE_D   = (48, 120, 120)
RED      = (218, 54, 58)
RED_D    = (164, 36, 48)
WOOD     = (172, 112, 62)
WOOD_D   = (128, 76, 42)
WOOD_L   = (206, 146, 84)
NOODLE   = (255, 212, 94)
NOODLE_D = (240, 170, 56)
BROTH    = (250, 160, 64)
GREEN    = (94, 198, 98)
GREEN_D  = (46, 146, 76)
GOLD     = (255, 200, 72)
WHITE    = (255, 253, 246)
PINK     = (255, 154, 150)
GREY     = (122, 132, 146)
GREY_D   = (76, 86, 102)
ORANGE   = (255, 142, 50)
YOLK     = (255, 168, 36)
BLUE     = (140, 216, 250)
SHADOW   = (166, 96, 62)
STEAM_O  = (232, 168, 118)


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
    """White steam curls with a warm tan edge so they read on the bright wall."""
    for dx, ph in ((-26, 0.0), (24, 1.7)):
        pts = []
        for i in range(27):
            t = i / 26
            x = cx + dx * scale + 17 * scale * math.sin(ph + t * 5.2)
            y = cy - t * 104 * scale
            pts.append((x, y))
        pline([(x + 3, y + 3) for x, y in pts], 17 * scale, STEAM_O)
        pline(pts, 12 * scale, WHITE)


def bowl(cx, cy, r, body=RED, body_d=RED_D, egg_in=False):
    """Ramen bowl, cy = rim centre. Contact shadow, shaded glossy body."""
    ell(cx, cy + r * 0.88, r * 0.94, r * 0.18, SHADOW)
    for rr, cc, dy in ((r + 5, INK, 5), (r, body, 0)):
        pts = [(cx + rr * math.cos(math.pi * i / 28),
                cy + dy + rr * 0.82 * math.sin(math.pi * i / 28)) for i in range(29)]
        poly(pts, cc)
    # lower-body shading + cream stripe + gloss sweep
    arc(cx, cy + 6, r * 0.86, r * 0.68, math.pi * 0.18, math.pi * 0.82, 13, body_d)
    arc(cx, cy + 2, r * 0.93, r * 0.76, math.pi * 0.12, math.pi * 0.88, 7, CREAM)
    arc(cx, cy + 2, r * 0.78, r * 0.58, math.pi * 0.10, math.pi * 0.34, 9,
        lerp(body, WHITE, 0.5))
    rect(cx - r * 0.36, cy + r * 0.76, r * 0.72, 13, body_d)
    ell(cx, cy, r + 5, r * 0.32, INK)
    ell(cx, cy, r, r * 0.29, CREAM)
    ell(cx, cy, r * 0.89, r * 0.22, BROTH)
    for i in range(7):                                  # noodle swirls
        x = cx - r * 0.60 + i * r * 0.20
        arc(x, cy - 2, r * 0.13, r * 0.10, math.pi, 2 * math.pi, 8, NOODLE)
    circ(cx + r * 0.46, cy - 4, r * 0.16, INK)          # narutomaki
    circ(cx + r * 0.46, cy - 4, r * 0.14, WHITE)
    arc(cx + r * 0.46, cy - 4, r * 0.08, r * 0.08, 0, 4.8, 6, PINK)
    ell(cx - r * 0.50, cy - 2, r * 0.19, r * 0.11, GREEN_D)   # greens mound
    ell(cx - r * 0.50, cy - 6, r * 0.15, r * 0.08, GREEN)
    for gx, gy in ((-0.16, -0.08), (0.10, 0.05), (0.68, 0.06)):
        circ(cx + gx * r, cy + gy * r, 7, GREEN)
        circ(cx + gx * r, cy + gy * r, 3.5, GREEN_D)
    if egg_in:                                          # halved egg resting in bowl
        ex, ey = cx - r * 0.08, cy - r * 0.10
        ell(ex, ey + 3, r * 0.24, r * 0.17, INK)
        ell(ex, ey, r * 0.22, r * 0.155, WHITE)
        circ(ex, ey - 2, r * 0.105, INK)
        circ(ex, ey - 2, r * 0.09, YOLK)
        circ(ex - r * 0.03, ey - r * 0.05, r * 0.03, (255, 220, 140))


def arm(p0, p1, p2, p3, r0=38, r1=11):
    """One octopus arm: ink outline, shaded coral, highlight, suckers.
    Tapers to a natural pointed tip - no ball hand."""
    pts = cv.bezier_pts(tuple(S(v) for v in p0), tuple(S(v) for v in p1),
                        tuple(S(v) for v in p2), tuple(S(v) for v in p3), steps=46)
    cv.tapered(pts, S(r0), S(r1), CORAL_D, outline=INK, ow=S(5))
    cv.tapered([(x, y - S(4)) for x, y in pts], S(r0 * 0.88), S(r1 * 0.9), CORAL)
    hi = [(x - S(7), y - S(r0 * 0.36)) for x, y in pts[4:-5]]
    cv.tapered(hi, S(r0 * 0.28), S(3.5), CORAL_L)
    for i in range(10, len(pts) - 4, 7):
        x, y = pts[i]
        r = (r0 + (r1 - r0) * i / (len(pts) - 1))
        cv.circle(x + S(6), y + S(r * 0.5), S(6.5), SUCKER)
        cv.circle(x + S(6), y + S(r * 0.5), S(2.8), CORAL_D)


def grip(hx, hy, r=14):
    """Small tentacle-tip curl gripping a prop (not a ball hand)."""
    circ(hx, hy, r + 5, INK)
    circ(hx, hy, r, CORAL)
    circ(hx - 5, hy - 6, r * 0.42, CORAL_L)
    arc(hx, hy, r + 2, r + 2, math.pi * 0.15, math.pi * 0.75, 5, CORAL_D)


# ================= background: bright warm kitchen =================
for y in range(H):
    rect(0, y, W, 1, lerp(BG_T, BG_B, y / H))
# soft warm glow behind the chef
for i in range(70, 0, -1):
    t = i / 70
    ell(455, 470, 150 + 430 * t, 140 + 400 * t,
        lerp((255, 238, 198), (249, 198, 142), t ** 1.3))

# noren curtain: plain teal panels, cream hem, no target circles
for i in range(5):
    x = i * 208 + 4
    rect(x, 0, 196, 82, TEAL_D)
    rect(x, 0, 60, 82, TEAL)
    rect(x + 94, 0, 8, 66, TEAL)
    rect(x, 66, 196, 16, TEAL)
    rect(x, 76, 196, 6, CREAM)
rect(0, 82, W, 10, WOOD_D)
rect(0, 82, W, 4, WOOD)

# string of warm bulbs under the noren
for i in range(12):
    bx = 52 + i * 84
    by = 118 + 20 * math.sin(math.pi * (i % 4) / 3)
    circ(bx, by, 14, lerp(GLOW, BG_B, 0.35))
    circ(bx, by, 8, GOLD)
    circ(bx - 2, by - 3, 3, CREAM)

# red paper lantern, top-left corner
lx, ly = 84, 196
for i in range(34, 0, -1):
    t = i / 34
    ell(lx, ly, 30 + 74 * t, 26 + 66 * t, lerp((255, 200, 126), (250, 200, 146), t ** 1.3))
line(lx, 92, lx, 140, 6, INK)
ell(lx, ly, 46, 56, INK)
ell(lx, ly, 41, 51, RED)
ell(lx - 12, ly - 8, 22, 42, lerp(RED, ORANGE, 0.55))
for k in (-26, -13, 0, 13, 26):
    arc(lx, ly, 41 - abs(k) * 0.5, 51, math.pi * 0.5 + k / 90,
        math.pi * 1.5 - k / 90, 4, RED_D)
rect(lx - 18, ly - 62, 36, 11, GOLD)
rect(lx - 18, ly + 51, 36, 11, GOLD)
line(lx, ly + 62, lx, ly + 92, 6, RED_D)

# shelf with jars + stacked bowls, top-right (busy kitchen, behind arms)
rect(748, 300, 244, 14, WOOD_D)
rect(748, 300, 244, 5, WOOD_L)
for jx, jc in ((782, TEAL), (826, RED), (868, GOLD)):
    rect(jx - 17, 252, 34, 48, INK)
    rect(jx - 14, 255, 28, 45, jc)
    rect(jx - 14, 255, 10, 45, lerp(jc, WHITE, 0.35))
    rect(jx - 11, 242, 22, 12, WOOD_D)
for i, bc in enumerate((CREAM, TEAL_L, CREAM)):
    byy = 292 - i * 17
    pts = [(938 + 34 * math.cos(math.pi * j / 16), byy + 20 * math.sin(math.pi * j / 16))
           for j in range(17)]
    poly([(x, y + 4) for x, y in pts], INK)
    poly(pts, bc)

# wooden shop frame posts + beam above the tiles
rect(0, 92, 16, 700, WOOD_D)
rect(1008, 92, 16, 700, WOOD_D)
rect(16, 92, 4, 700, WOOD)
rect(1004, 92, 4, 700, WOOD)
rect(0, 684, W, 16, WOOD_D)
rect(0, 684, W, 5, WOOD)

# teal tile backsplash behind the counter
rect(0, 700, W, 94, TILE)
for y in range(700, 794, 31):
    rect(0, y, W, 4, TILE_D)
for x in range(0, W, 64):
    rect(x, 700, 4, 94, TILE_D)
rect(0, 700, W, 6, lerp(TILE, WHITE, 0.35))

# ================= counter (clean front, no inset picture) =================
rect(0, 792, W, 34, WOOD_L)
rect(0, 792, W, 9, lerp(WOOD_L, CREAM, 0.5))
ell(512, 808, 480, 18, lerp(WOOD_L, GLOW, 0.4))       # warm light pool
rect(0, 822, W, 8, WOOD_D)
for y in range(830, H):
    rect(0, y, W, 1, lerp(WOOD, WOOD_D, (y - 830) / (H - 830)))
for i in range(4):
    rect(0, 878 + i * 42, W, 5, lerp(WOOD_D, INK, 0.35))
for x in (256, 512, 768):
    rect(x, 830, 6, 194, lerp(WOOD_D, INK, 0.35))

# ================= seven arms behind the head =================
arm((305, 315), (215, 255), (200, 208), (224, 188))          # 1 towel, top-left
arm((248, 475), (135, 470), (108, 410), (142, 375))          # 2 sprinkle, left
# (arm 3 stir is drawn in front of the skirt, with its spoon below)
arm((585, 290), (630, 200), (660, 185), (678, 238))          # 4 noodle pull, top
arm((665, 385), (805, 335), (880, 365), (898, 428))          # 5 ladle, right
arm((685, 530), (800, 535), (822, 610), (788, 652))          # 6 egg, mid-right
arm((630, 665), (745, 765), (840, 745), (864, 680))          # 7 serve bowl, low-right
# (arm 8 bell is drawn in front of the counter, with its prop below)

# ================= octopus head (huge, dominant) =================
HX, HY = 455, 465
ell(HX, HY + 6, 243, 236, INK)
ell(HX, HY, 235, 228, CORAL_D)
ell(HX - 20, HY - 24, 218, 208, CORAL)
ell(HX - 76, HY - 100, 110, 88, lerp(CORAL, CORAL_L, 0.55))
ell(HX - 40, HY - 36, 186, 176, CORAL)
ell(HX - 96, HY - 124, 52, 40, lerp(CORAL_L, CORAL_XL, 0.55))
# skirt bumps merging toward the counter
for bx in (292, 380, 468, 556, 632):
    circ(bx, 698, 52, INK)
for bx in (292, 380, 468, 556, 632):
    circ(bx, 690, 46, CORAL)
    circ(bx - 13, 675, 18, CORAL_L)
# golden rim light down the right side
arc(HX, HY, 231, 224, -0.55, 0.95, 12, lerp(CORAL, GOLD, 0.65))
for sx, sy, sr in ((272, 562, 15), (642, 548, 17), (662, 624, 12), (258, 632, 11)):
    circ(sx, sy, sr, CORAL_D)

# headband: curved band hugging the dome + red disc
band_top, band_bot = [], []
for i in range(25):
    t = i / 24
    x = 238 + 434 * t
    y = 338 - 62 * (math.sin(math.pi * t) ** 0.85)
    band_top.append((x, y))
    band_bot.append((x, y + 60))
band_bot.reverse()
poly([(x, y + 7) for x, y in band_top + band_bot], INK)
poly(band_top + band_bot, WHITE)
pline([(x, y + 45) for x, y in band_top[2:-2]], 7, (242, 228, 206))
circ(HX, 308, 34, INK); circ(HX, 308, 30, RED)
circ(HX - 10, 298, 10, lerp(RED, WHITE, 0.45))

# face: focused but friendly - raised determined brows, eyes on the noodles
for ex in (368, 542):
    ell(ex, 482, 56, 52, INK)
    ell(ex, 480, 50, 46, WHITE)
    circ(ex + 19, 470, 24, INK)
    circ(ex + 27, 461, 9, WHITE)
    circ(ex + 10, 481, 5, WHITE)
    arc(ex, 474, 54, 44, math.pi * 1.08, math.pi * 1.92, 12, INK)   # lid
line(318, 408, 422, 420, 19, INK)      # brows: firm, not angry
line(592, 408, 488, 420, 19, INK)
# open grin with one fang
for rr, cc, dy in ((62, INK, 5), (56, (128, 42, 52), 0)):
    pts = [(HX + rr * math.cos(math.pi * i / 26),
            588 + dy + rr * 0.72 * math.sin(math.pi * i / 26)) for i in range(27)]
    poly(pts, cc)
ell(HX, 618, 32, 15, (244, 116, 124))
poly([(HX - 42, 588), (HX - 23, 588), (HX - 32, 612)], WHITE)
pline([(HX - 56, 588), (HX + 56, 588)], 8, INK)
ell(308, 568, 38, 22, PINK)
ell(602, 568, 38, 22, PINK)
# flying sweat drops (effort / humour)
for sx, sy, ang, sc in ((222, 386, -0.8, 1.0),):
    dx, dy = math.sin(ang) * 38 * sc, -math.cos(ang) * 38 * sc
    poly([(sx + dx, sy + dy), (sx - 20 * sc, sy + 15 * sc), (sx + 20 * sc, sy + 15 * sc)], INK)
    circ(sx, sy + 11 * sc, 20 * sc, INK)
    poly([(sx + dx * 0.88, sy + dy * 0.88), (sx - 14 * sc, sy + 12 * sc),
          (sx + 14 * sc, sy + 12 * sc)], BLUE)
    circ(sx, sy + 11 * sc, 15 * sc, BLUE)
    circ(sx - 6 * sc, sy + 4 * sc, 6 * sc, WHITE)

# ================= props at the eight tips =================
# --- 1 towel: soft cloth draped over the tip, wavy sides + fluttering hem ---
tw_top = [(148 + i * 15, 202 - 14 * math.sin(math.pi * i / 8) + 5 * math.sin(i * 1.1))
          for i in range(9)]
tw_bot = [(268 - i * 15, 296 - (8 - i) * 3 + 17 * math.sin(i * 1.25 + 0.5)) for i in range(9)]
tw_left = [(148 + 9 * math.sin(t * 5.0), 202 + t * 78) for t in (0.25, 0.5, 0.75)]
tw_right = [(268 - 8 * math.sin(t * 4.2 + 1.0), 202 + t * 72) for t in (0.75, 0.5, 0.25)]
towel = tw_top + tw_right + tw_bot + tw_left[::-1]
poly([(x, y + 7) for x, y in towel], INK)
poly(towel, WHITE)
poly([(150, 202), (180, 192), (176, 288), (154, 278)], (244, 238, 224))   # fold shade
for off in (66, 88):
    pline([(154 + i * 14, 202 - 12 * math.sin(math.pi * i / 8) + off
            + 6 * math.sin(i * 1.1)) for i in range(9)], 9, TEAL_L)
pline([(224, 190), (228, 268)], 6, (236, 226, 208))
grip(224, 188)

# --- 3 big pot on burner, low-left (arm 3 stirs, arm 2 sprinkles) ---
ell(210, 798, 128, 14, SHADOW)
for fx in (138, 186, 234, 274):
    poly([(fx - 2, 786), (fx + 16, 740), (fx + 34, 786)], ORANGE)
    poly([(fx + 7, 786), (fx + 16, 758), (fx + 25, 786)], GOLD)
rect(112, 782, 204, 15, GREY_D)
rect(112, 782, 204, 5, GREY)
poly([(84, 612), (336, 612), (310, 754), (110, 754)], INK)
poly([(94, 620), (326, 620), (302, 746), (118, 746)], TEAL_D)
poly([(94, 620), (170, 620), (158, 746), (118, 746)], TEAL)
poly([(250, 620), (326, 620), (302, 746), (262, 746)], lerp(TEAL_D, INK, 0.35))
arc(210, 646, 102, 94, math.pi * 0.16, math.pi * 0.48, 9, TEAL_L)
ell(210, 614, 130, 36, INK)
ell(210, 612, 124, 33, GREY)
ell(210, 612, 110, 27, BROTH)
for i in range(7):
    arc(132 + i * 27, 610, 17, 9, math.pi, 2 * math.pi, 7, NOODLE)
arc(210, 612, 84, 19, math.pi * 0.15, math.pi * 0.75, 6, lerp(BROTH, WHITE, 0.45))
circ(86, 678, 19, INK); circ(86, 678, 13, GREY_D)
circ(334, 678, 19, INK); circ(334, 678, 13, GREY_D)
steam(248, 574, scale=1.05)
# arm 3 in front of the skirt so it stays countable, spoon into the pot
arm((398, 698), (332, 662), (314, 602), (302, 548), r0=34, r1=11)
# stirring spoon from tip 3 into the pot + swirl motion
line(302, 548, 272, 634, 16, INK)
line(302, 548, 272, 634, 9, WOOD_L)
ell(268, 642, 24, 16, INK); ell(268, 640, 19, 12, WOOD)
arc(302, 548, 46, 42, math.pi * 1.12, math.pi * 1.52, 7, STEAM_O)
grip(302, 548)
# --- 2 scallions raining from tip 2 into the pot ---
for gx, gy in ((146, 418), (122, 456), (166, 466), (136, 502), (180, 512),
               (154, 544), (198, 548), (176, 576)):
    circ(gx, gy, 11, GREEN_D); circ(gx, gy, 7.5, GREEN); circ(gx, gy, 3, CREAM)
grip(142, 375)
for gx, gy in ((128, 362), (152, 358), (142, 382)):
    circ(gx, gy, 9, GREEN)

# --- 4 noodle pull: slim diagonal bundle, clear gaps, clear of the face ---
for i in range(8):
    x_top = 642 + i * 6.5
    x_bot = 688 + i * 12
    pts = [(x_top + (x_bot - x_top) * t + 7 * math.sin(t * 6.0 + i * 1.4),
            322 + t * 468) for t in [j / 22 for j in range(23)]]
    pline(pts, 7.5, NOODLE_D if i % 2 else NOODLE)
line(678, 238, 640, 322, 14, INK); line(678, 238, 640, 322, 8, WOOD_D)
line(694, 252, 676, 328, 14, INK); line(694, 252, 676, 328, 8, WOOD)
grip(678, 238)

# --- counter bowls: teal centre, big red front-right with egg inside ---
bowl(425, 800, 88, body=TEAL, body_d=TEAL_D)
bowl(718, 812, 112, body=RED, body_d=RED_D, egg_in=True)
steam(425, 756, scale=0.66)
steam(652, 762, scale=0.55)

# --- 7 served bowl held up at the right, tip supporting it from below ---
ell(866, 660, 32, 18, INK)
ell(866, 656, 27, 14, CORAL)
ell(857, 650, 13, 7, CORAL_L)
bowl(888, 588, 78, body=RED, body_d=RED_D)
steam(888, 544, scale=0.55)

# --- 5 ladle: handle in tip, deep cup, broth stream into the served bowl ---
line(898, 428, 884, 498, 15, INK); line(898, 428, 884, 498, 8, WOOD_L)
pts = [(884 + 38 * math.cos(math.pi * i / 20), 504 + 32 * math.sin(math.pi * i / 20))
       for i in range(21)]
poly([(x, y + 5) for x, y in pts], INK)
poly(pts, GREY)
ell(884, 504, 38, 12, INK); ell(884, 502, 34, 10, GREY_D); ell(884, 501, 28, 7, BROTH)
stream = [(894 + 5 * math.sin(t * 9), 530 + t * 42) for t in [j / 12 for j in range(13)]]
pline(stream, 12, BROTH)
pline(stream, 5, (255, 202, 118))
grip(898, 428)

# --- 6 halved egg held over the big bowl: round white + yolk, tip on top ---
ex, ey = 790, 690
ell(ex, ey + 5, 40, 37, INK)
ell(ex, ey, 36, 33, WHITE)
ell(ex - 10, ey - 9, 17, 15, lerp(WHITE, CREAM, 0.6))
circ(ex + 3, ey + 5, 20, INK)
circ(ex + 3, ey + 5, 17, YOLK)
circ(ex - 3, ey - 2, 6, (255, 220, 140))
grip(788, 666)

# --- 8 counter bell, arm in front, tip pressing the button ---
arm((600, 700), (662, 792), (602, 832), (556, 784), r0=29, r1=11)
ell(548, 844, 56, 15, INK); ell(548, 842, 52, 13, GOLD)
poly([(500, 842), (596, 842), (578, 790), (518, 790)], INK)
poly([(509, 840), (587, 840), (573, 796), (523, 796)], GOLD)
ell(534, 818, 14, 18, (255, 232, 150))
circ(548, 786, 14, INK); circ(548, 786, 11, RED)
grip(548, 770, r=13)

# ================= customers: whole heads, paws on the counter =================
# cat, bottom-left, eyes up at the chef
poly([(56, 942), (78, 832), (142, 912)], INK)
poly([(214, 942), (192, 832), (128, 912)], INK)
poly([(74, 926), (90, 864), (128, 912)], (248, 168, 88))
poly([(196, 926), (180, 864), (142, 912)], (248, 168, 88))
poly([(92, 906), (100, 874), (118, 904)], PINK)
poly([(178, 906), (170, 874), (152, 904)], PINK)
ell(135, 930, 86, 76, INK)
ell(135, 926, 80, 71, (248, 168, 88))
ell(114, 902, 42, 32, lerp((248, 168, 88), CREAM, 0.22))
for sx in (104, 135, 166):
    line(sx, 866, sx, 892, 10, (210, 120, 56))
for ex in (104, 166):
    circ(ex, 922, 18, INK); circ(ex, 922, 15, WHITE)
    circ(ex + 5, 913, 9, INK); circ(ex + 8, 909, 3.5, WHITE)
ell(135, 962, 14, 12, INK); ell(135, 960, 11, 9, (128, 42, 52))
poly([(125, 944), (145, 944), (135, 955)], PINK)
for wy, sgn in ((948, -1), (964, -1), (948, 1), (964, 1)):
    line(135 + sgn * 36, wy, 135 + sgn * 82, wy - 7, 5, INK)
ell(58, 976, 29, 20, INK); ell(58, 972, 24, 16, (248, 168, 88))
ell(212, 976, 29, 20, INK); ell(212, 972, 24, 16, (248, 168, 88))

# rabbit, bottom-right, eyes up at the chef
for ex in (836, 910):
    ell(ex, 878, 29, 76, INK)
    ell(ex, 878, 24, 71, (242, 236, 244))
    ell(ex, 886, 11, 52, PINK)
ell(873, 938, 82, 70, INK)
ell(873, 934, 76, 65, (242, 236, 244))
ell(850, 910, 40, 30, WHITE)
for ex in (842, 904):
    circ(ex, 928, 17, INK); circ(ex, 928, 14, WHITE)
    circ(ex - 5, 919, 9, INK); circ(ex - 2, 915, 3.5, WHITE)
ell(873, 964, 13, 11, INK); ell(873, 962, 10, 8, (128, 42, 52))
poly([(863, 946), (883, 946), (873, 957)], PINK)
ell(830, 956, 19, 12, PINK); ell(916, 956, 19, 12, PINK)
ell(798, 982, 28, 19, INK); ell(798, 978, 23, 15, (242, 236, 244))
ell(948, 982, 28, 19, INK); ell(948, 978, 23, 15, (242, 236, 244))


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
