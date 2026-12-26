#!/usr/bin/env python3
"""Eight Arms, One Pot - stdlib-only rasterizer illustration.
Draws at 2x supersampling, box-downsamples to 1024x1024, writes PNG.
No text or numerals anywhere in the image.
"""
import math, os, struct, zlib

SS = 2
W = H = 1024

# ---------- palette ----------
INK      = (74, 38, 44)
WALL_T   = (255, 226, 178)
WALL_B   = (255, 196, 138)
CREAM    = (255, 246, 224)
CORAL    = (255, 122, 102)
CORAL_D  = (232, 84, 76)
CORAL_L  = (255, 168, 140)
SUCKER   = (255, 214, 196)
TEAL     = (24, 128, 128)
TEAL_D   = (16, 96, 104)
TEAL_L   = (72, 176, 168)
RED      = (214, 48, 56)
RED_D    = (168, 32, 44)
WOOD     = (166, 104, 58)
WOOD_D   = (122, 72, 38)
WOOD_L   = (204, 146, 86)
NOODLE   = (255, 206, 84)
NOODLE_D = (240, 168, 52)
BROTH    = (248, 156, 64)
GREEN    = (84, 184, 92)
GREEN_D  = (44, 140, 72)
GOLD     = (255, 196, 64)
WHITE    = (255, 252, 244)
STEAM    = (255, 248, 232)
PINK     = (255, 150, 150)
GREY     = (104, 116, 128)
GREY_D   = (66, 76, 90)
ORANGE   = (255, 140, 48)
YOLK     = (255, 164, 32)
BLUE     = (120, 200, 240)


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


def steam(cx, cy, scale=1.0, c=STEAM):
    """Two spiral-ish steam curls."""
    for dx, ph in ((-26, 0.0), (24, 1.4)):
        pts = []
        for i in range(25):
            t = i / 24
            x = cx + dx * scale + 16 * scale * math.sin(ph + t * 5.2)
            y = cy - t * 92 * scale
            pts.append((x, y))
        pline(pts, 11 * scale, c)


def bowl(cx, cy, r, body=RED, body_d=RED_D, with_noodles=True, steam_on=True):
    """Ramen bowl: cy is rim centre. Returns rim y."""
    # body: lower-half ellipse polygon (no background overpaint)
    for rr, cc, dy in ((r + 4, INK, 4), (r, body, 0)):
        pts = [(cx + rr * math.cos(math.pi * i / 24),
                cy + dy + rr * 0.78 * math.sin(math.pi * i / 24)) for i in range(25)]
        poly(pts, cc)
    # side highlight
    arc(cx, cy + 2, r * 0.82, r * 0.62, math.pi * 0.62, math.pi * 0.92, 8, body_d)
    # foot
    rect(cx - r * 0.38, cy + r * 0.72, r * 0.76, 12, body_d)
    # rim + broth
    ell(cx, cy, r + 4, r * 0.30, INK)
    ell(cx, cy, r, r * 0.27, CREAM)
    ell(cx, cy, r * 0.88, r * 0.21, BROTH)
    if with_noodles:
        for i in range(7):
            x = cx - r * 0.62 + i * r * 0.20
            arc(x, cy - 2, r * 0.13, r * 0.10, math.pi, 2 * math.pi, 7, NOODLE)
        # narutomaki swirl + scallions
        circ(cx + r * 0.45, cy - 3, r * 0.16, WHITE)
        arc(cx + r * 0.45, cy - 3, r * 0.09, r * 0.09, 0, 4.6, 5, PINK)
        for gx, gy in ((-0.4, -0.05), (-0.15, 0.06), (0.1, -0.08), (0.62, 0.05)):
            circ(cx + gx * r, cy + gy * r, 6, GREEN)
            circ(cx + gx * r, cy + gy * r, 3, GREEN_D)
    if steam_on:
        steam(cx, cy - r * 0.35, scale=r / 95.0)
    return cy


def arm(p0, p1, p2, p3, r0=36, r1=19):
    """One octopus arm: dark outline, coral body, sucker dots, hand tip."""
    pts = cv.bezier_pts(tuple(S(v) for v in p0), tuple(S(v) for v in p1),
                        tuple(S(v) for v in p2), tuple(S(v) for v in p3), steps=44)
    cv.tapered(pts, S(r0), S(r1), CORAL, outline=INK, ow=S(6))
    # highlight stripe
    hi = [(x - S(9), y - S(11)) for x, y in pts[4:-4]]
    cv.tapered(hi, S(r0 * 0.34), S(r1 * 0.34), CORAL_L)
    # suckers along underside
    for i in range(8, len(pts) - 3, 6):
        x, y = pts[i]
        r = (r0 + (r1 - r0) * i / (len(pts) - 1))
        cv.circle(x + S(6), y + S(r * 0.45), S(7.5), SUCKER)
        cv.circle(x + S(6), y + S(r * 0.45), S(3.5), CORAL_D)
    # hand
    hx, hy = p3
    circ(hx, hy, r1 + 5, INK)
    circ(hx, hy, r1, CORAL)
    circ(hx - 6, hy - 7, r1 * 0.42, CORAL_L)


# ================= background =================
for y in range(H):
    t = y / H
    c = tuple(int(WALL_T[i] + (WALL_B[i] - WALL_T[i]) * t) for i in range(3))
    rect(0, y, W, 1, c)

# noren curtain panels across the top (no text, white disc motif)
for i in range(5):
    x = i * 208 + 4
    rect(x, 0, 196, 104, TEAL_D)
    rect(x, 92, 196, 12, TEAL)
    circ(x + 98, 50, 27, CREAM)
    circ(x + 98, 50, 17, TEAL_D)
    circ(x + 98, 50, 8, CREAM)
rect(0, 104, W, 8, WOOD_D)

# warm halo panel behind octopus (drawn before lamps/shelf so they stay visible)
ell(430, 470, 330, 320, (255, 232, 188))
ell(430, 470, 300, 292, (255, 238, 204))

# hanging lamps with warm glow
for lx in (190, 512, 834):
    ell(lx, 238, 150, 118, (255, 214, 150))
    ell(lx, 232, 104, 82, (255, 226, 168))
    line(lx, 108, lx, 168, 7, INK)
    poly([(lx - 58, 216), (lx + 58, 216), (lx + 26, 164), (lx - 26, 164)], INK)
    poly([(lx - 52, 212), (lx + 52, 212), (lx + 23, 168), (lx - 23, 168)], ORANGE)
    circ(lx, 224, 21, (255, 240, 190))
    circ(lx, 224, 13, GOLD)

# back shelf right with stacked bowls
rect(742, 332, 262, 14, WOOD_D)
rect(742, 332, 262, 6, WOOD_L)
for bx, bc in ((792, TEAL), (872, RED), (952, TEAL_L)):
    ell(bx, 322, 34, 13, INK); ell(bx, 320, 32, 12, bc); ell(bx, 316, 26, 8, CREAM)
for bx, bc in ((812, RED), (922, TEAL)):
    ell(bx, 292, 30, 12, INK); ell(bx, 290, 28, 11, bc); ell(bx, 286, 22, 7, CREAM)

# hanging pans left wall
for px, py, pr in ((80, 392, 38),):
    line(px, py - pr - 34, px, py - pr + 4, 8, GREY_D)
    circ(px, py, pr + 4, INK); circ(px, py, pr, GREY); circ(px, py, pr * 0.66, GREY_D)
    circ(px - pr * 0.3, py - pr * 0.3, pr * 0.2, (190, 200, 210))

# ================= arms behind head =================
# ARM 1 (towel, top-left): from head left up to forehead towel
arm((300, 330), (170, 300), (190, 180), (322, 224))
# ARM 2 (sprinkle, left): out left, hand above the pot (clear of the face)
arm((285, 530), (118, 545), (112, 428), (188, 462))
# ARM 3 (egg, top-right): long arch right holding egg halves
arm((560, 320), (665, 182), (738, 185), (762, 254))
# ARM 4 (noodle pull, top-centre): short arm above headband to chopsticks
arm((545, 315), (605, 192), (652, 205), (652, 262))

# ================= octopus head =================
# mantle / head
ell(430, 470, 218, 226, INK)
ell(430, 462, 210, 218, CORAL)
ell(368, 392, 108, 128, CORAL_L)          # soft highlight mass
ell(430, 462, 196, 204, CORAL)            # re-cover, leaving rim light top-left
# rounded lower body (no straight-sided block)
ell(430, 612, 196, 104, INK)
ell(430, 606, 188, 98, CORAL)
# skirt bumps at base
for bx in (300, 372, 448, 524):
    circ(bx, 668, 44, INK)
for bx in (300, 372, 448, 524):
    circ(bx, 662, 38, CORAL)
# spots
for sx, sy, sr in ((300, 560, 15), (548, 548, 18), (566, 612, 12), (288, 618, 11)):
    circ(sx, sy, sr, CORAL_D)

# headband (hachimaki): white band + red disc + knot tails
poly([(250, 354), (610, 354), (590, 292), (270, 292)], INK)
poly([(258, 348), (602, 348), (586, 298), (274, 298)], WHITE)
pline([(266, 334), (594, 334)], 6, (238, 226, 206))
circ(430, 322, 27, RED)
circ(430, 322, 27, RED)
arc(430, 322, 27, 27, 0, 2 * math.pi, 5, RED_D)
# knot on right (tails omitted: they read as shards behind the noodles)
circ(618, 320, 23, INK); circ(618, 320, 18, WHITE)
circ(618, 320, 8, RED)

# towel in ARM 1 hand, draped near forehead, hand gripping its corner
poly([(188, 142), (326, 122), (344, 214), (272, 262), (214, 240)], INK)
poly([(196, 148), (320, 130), (336, 208), (272, 248), (220, 230)], WHITE)
pline([(206, 172), (328, 152)], 10, TEAL_L)
pline([(214, 200), (334, 180)], 10, TEAL_L)
pline([(262, 140), (276, 222)], 6, (232, 224, 208))   # fold
circ(322, 224, 24, INK); circ(322, 224, 19, CORAL)   # hand at towel corner

# face: focused squinting eyes looking right-down at the work
for ex in (356, 500):
    ell(ex, 448, 46, 40, INK)
    ell(ex, 446, 41, 35, WHITE)
    circ(ex + 16, 456, 19, INK)
    circ(ex + 22, 448, 7, WHITE)
    # upper lid line (squint)
    arc(ex, 442, 44, 34, math.pi * 1.08, math.pi * 1.92, 10, INK)
# determined brows angled down toward centre
line(310, 398, 398, 420, 17, INK)
line(552, 398, 464, 420, 17, INK)
# open cheerful grin (lower-half shape, not a shocked O)
for rr, cc, dy in ((58, INK, 4), (52, (122, 40, 48), 0)):
    pts = [(430 + rr * math.cos(math.pi * i / 24),
            536 + dy + rr * 0.72 * math.sin(math.pi * i / 24)) for i in range(25)]
    poly(pts, cc)
ell(430, 562, 30, 15, (240, 110, 120))     # tongue
pline([(378, 536), (482, 536)], 7, INK)
# cheeks
ell(310, 522, 34, 20, PINK)
ell(552, 522, 34, 20, PINK)
# flying sweat drops (outside the silhouette, big enough to read)
for sx, sy, ang in ((118, 246, -0.7), (674, 448, 0.9)):
    dx, dy = math.sin(ang) * 34, -math.cos(ang) * 34
    poly([(sx + dx, sy + dy), (sx - 18, sy + 14), (sx + 18, sy + 14)], INK)
    circ(sx, sy + 10, 18, INK)
    poly([(sx + dx * 0.88, sy + dy * 0.88), (sx - 13, sy + 11), (sx + 13, sy + 11)], BLUE)
    circ(sx, sy + 10, 13.5, BLUE)
    circ(sx - 5, sy + 4, 5, WHITE)

# ================= arms in front =================
# ARM 5 (stir pot, bottom-left)
arm((300, 620), (170, 640), (150, 580), (222, 566))
# ARM 6 (ladle pour, right)
arm((596, 540), (752, 552), (812, 492), (824, 436))
# ARM 7 (serve bowl, right-lower)
arm((580, 630), (740, 706), (832, 676), (884, 632))
# ARM 8 (ring bell, bottom-right, low curve up to the bell button)
arm((520, 690), (690, 742), (862, 732), (944, 682))

# ================= props =================
# --- big pot on burner, left (ARM 5 stirs, ARM 2 sprinkles above) ---
steam(164, 556, scale=1.05)
rect(120, 742, 196, 20, GREY_D)                       # burner stand
for fx in (150, 196, 242, 282):
    poly([(fx, 742), (fx + 14, 716), (fx + 28, 742)], ORANGE)
    poly([(fx + 7, 742), (fx + 14, 726), (fx + 21, 742)], GOLD)
poly([(104, 596), (328, 596), (306, 742), (126, 742)], INK)
poly([(112, 602), (320, 602), (300, 736), (132, 736)], TEAL_D)
poly([(112, 602), (176, 602), (168, 736), (132, 736)], TEAL)
ell(216, 600, 112, 30, INK)
ell(216, 598, 106, 27, GREY)
ell(216, 598, 94, 22, BROTH)
for i in range(6):
    arc(150 + i * 26, 596, 15, 8, math.pi, 2 * math.pi, 6, NOODLE)
circ(104, 650, 17, INK); circ(104, 650, 12, GREY_D)    # handles
circ(328, 650, 17, INK); circ(328, 650, 12, GREY_D)
# stirring spoon from ARM 5 hand into pot
line(222, 566, 268, 646, 15, INK)
line(222, 566, 268, 646, 9, WOOD_L)
ell(274, 656, 22, 15, INK); ell(274, 654, 18, 12, WOOD)
circ(222, 566, 24, INK); circ(222, 566, 19, CORAL)
# scallions falling from ARM 2 hand into the pot
for gx, gy in ((186, 498), (162, 524), (208, 530), (146, 552), (188, 560), (228, 556), (168, 578)):
    circ(gx, gy, 9, GREEN_D); circ(gx, gy, 6, GREEN); circ(gx, gy, 2.5, CREAM)
circ(188, 462, 24, INK); circ(188, 462, 19, CORAL)
for gx, gy in ((176, 452), (198, 448), (188, 472)):
    circ(gx, gy, 8, GREEN)

# --- egg halves in ARM 3 hand ---
for ex, ey, tilt in ((722, 222, -14), (796, 232, 14)):
    ell(ex, ey, 40, 48, INK)
    ell(ex, ey, 35, 43, WHITE)
    circ(ex, ey + 6, 21, INK); circ(ex, ey + 6, 18, YOLK)
    circ(ex - 6, ey - 2, 6, (255, 214, 120))
circ(762, 262, 25, INK); circ(762, 262, 20, CORAL)

# --- counter (front) ---
rect(0, 756, W, 268, WOOD)
for i in range(6):
    rect(0, 800 + i * 40, W, 5, WOOD_D)
for x in (128, 384, 640, 896):
    rect(x, 772, 6, 252, WOOD_D)
rect(0, 736, W, 34, WOOD_L)
rect(0, 736, W, 8, (228, 178, 116))
rect(0, 762, W, 8, WOOD_D)

# --- three bowls on the counter ---
bowl(452, 716, 84, body=TEAL, body_d=TEAL_D)
bowl(648, 722, 92, body=RED, body_d=RED_D)
bowl(838, 716, 80, body=TEAL, body_d=TEAL_D)

# --- noodle pull: chopsticks in ARM 4 hand, noodles down to middle bowl ---
for i in range(9):
    x_top = 608 + i * 9.5
    x_bot = 596 + i * 13
    pts = [(x_top + (x_bot - x_top) * t + 8 * math.sin(t * 6 + i), 330 + t * 372)
           for t in [j / 20 for j in range(21)]]
    pline(pts, 8, NOODLE_D if i % 2 else NOODLE)
for x1, y1, x2, y2 in ((612, 420, 688, 520), (688, 430, 606, 540), (620, 580, 684, 660)):
    line(x1, y1, x2, y2, 7, NOODLE_D)   # crossing strands so the pull reads as noodles
line(652, 262, 598, 340, 13, INK); line(652, 262, 598, 340, 8, WOOD_D)
line(668, 276, 644, 346, 13, INK); line(668, 276, 644, 346, 8, WOOD)
circ(652, 262, 25, INK); circ(652, 262, 20, CORAL)

# --- ladle in ARM 6 hand pouring into right counter bowl ---
line(824, 436, 792, 528, 15, INK); line(824, 436, 792, 528, 9, WOOD_L)
ell(786, 544, 42, 31, INK); ell(786, 540, 37, 27, GREY); ell(782, 534, 30, 19, BROTH)
# wavy broth stream down to the right counter bowl, clear of the served bowl
stream = [(798 + 7 * math.sin(t * 9), 566 + t * 128) for t in [j / 16 for j in range(17)]]
pline(stream, 14, BROTH)
pline(stream, 6, (255, 196, 110))
for dx, dy in ((-16, 618), (18, 648), (-12, 682)):
    circ(812 + dx, dy, 7, BROTH)
circ(824, 436, 25, INK); circ(824, 436, 20, CORAL)

# --- served bowl in ARM 7 hand (hand under the bowl) ---
circ(884, 640, 25, INK); circ(884, 640, 20, CORAL)
bowl(884, 578, 74, body=RED, body_d=RED_D)

# --- counter bell under ARM 8 hand ---
arc(944, 722, 58, 46, math.pi * 1.1, math.pi * 1.48, 9, ORANGE)
arc(944, 722, 58, 46, math.pi * 1.52, math.pi * 1.9, 9, ORANGE)
ell(944, 748, 46, 14, INK); ell(944, 746, 42, 12, GOLD)
poly([(908, 746), (980, 746), (966, 706), (922, 706)], INK)
poly([(914, 744), (974, 744), (962, 710), (926, 710)], GOLD)
ell(938, 724, 12, 16, (255, 226, 140))
circ(944, 702, 13, INK); circ(944, 702, 10, RED)
circ(944, 680, 24, INK); circ(944, 680, 19, CORAL)   # hand pressing the button

# ================= customers (bottom corners, in front of counter) =================
# cat, bottom-left, amazed
poly([(74, 952), (92, 872), (140, 928)], INK)
poly([(196, 952), (178, 872), (130, 928)], INK)
poly([(86, 940), (98, 892), (128, 928)], (244, 160, 84))
poly([(184, 940), (172, 892), (142, 928)], (244, 160, 84))
poly([(96, 924), (104, 898), (120, 922)], PINK)
poly([(174, 924), (166, 898), (150, 922)], PINK)
ell(135, 972, 82, 66, INK)
ell(135, 968, 76, 61, (244, 160, 84))
for sx in (104, 135, 166):                      # forehead stripes
    line(sx, 916, sx, 940, 9, (206, 116, 52))
for ex in (104, 166):                           # wide amazed eyes looking up
    circ(ex, 962, 17, INK); circ(ex, 962, 14, WHITE)
    circ(ex + 3, 954, 8, INK); circ(ex + 6, 950, 3, WHITE)
ell(135, 1000, 13, 11, INK); ell(135, 998, 10, 8, (122, 40, 48))  # o mouth
poly([(126, 982), (144, 982), (135, 992)], PINK)                 # nose
for wy, sgn in ((986, -1), (1000, -1), (986, 1), (1000, 1)):      # whiskers
    line(135 + sgn * 34, wy, 135 + sgn * 78, wy - 6, 5, INK)
ell(74, 1010, 26, 18, INK); ell(74, 1006, 21, 14, (244, 160, 84))   # paws
ell(196, 1010, 26, 18, INK); ell(196, 1006, 21, 14, (244, 160, 84))

# rabbit, bottom-right, amazed
for ex, tilt in ((838, -16), (906, 16)):
    ell(ex, 884, 27, 84, INK)
    ell(ex, 884, 22, 79, (238, 232, 240))
    ell(ex, 892, 11, 58, PINK)
ell(872, 976, 78, 62, INK)
ell(872, 972, 72, 57, (238, 232, 240))
for ex in (842, 902):
    circ(ex, 966, 16, INK); circ(ex, 966, 13, WHITE)
    circ(ex - 3, 958, 8, INK); circ(ex, 954, 3, WHITE)
ell(872, 1002, 12, 10, INK); ell(872, 1000, 9, 7, (122, 40, 48))
poly([(863, 984), (881, 984), (872, 994)], PINK)
ell(830, 994, 18, 11, PINK); ell(914, 994, 18, 11, PINK)
ell(806, 1012, 24, 16, INK); ell(806, 1008, 19, 12, (238, 232, 240))
ell(938, 1012, 24, 16, INK); ell(938, 1008, 19, 12, (238, 232, 240))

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
