#!/usr/bin/env python3
"""Deny Everything: a proud golden retriever on an exploded sofa cushion.

Stdlib-only procedural editorial cartoon. Renders a deterministic
1024x1024 PNG with a hand-written PNG encoder and a small rasterizer
(supersampled 2x, then box-downscaled for anti-aliasing).
"""

import math
import os
import struct
import zlib

W = 1024
H = 1024
SS = 2  # supersampling factor

# ---------------------------------------------------------------- palette
INK = (43, 32, 38)          # confident editorial outline
WALL = (246, 222, 180)      # warm cream wall
WALL_SHADE = (238, 205, 155)
FLOOR = (166, 106, 66)      # warm wood
FLOOR_DARK = (140, 84, 48)
RUG = (176, 62, 58)         # punchy red rug
RUG_RING = (222, 164, 92)
SOFA = (24, 116, 118)       # teal sofa
SOFA_DARK = (16, 88, 92)
SOFA_LIGHT = (44, 142, 142)
ORANGE = (232, 150, 52)  # intact orange pillow (contrast beat)
ORANGE_DARK = (198, 116, 34)
CUSHION_TORN = (214, 84, 66)   # the exploded cushion, rust red
CUSHION_DARK = (150, 48, 40)
HOLE = (74, 30, 30)
FLUFF = (252, 250, 244)
FLUFF_SHADE = (214, 220, 232)
FLUFF_LINE = (168, 178, 200)
GOLD = (232, 166, 66)       # golden retriever coat
GOLD_DARK = (196, 124, 38)
GOLD_LIGHT = (250, 206, 122)
CREAM = (255, 238, 200)     # chest / muzzle cream
NOSE = (52, 36, 40)
LAMP = (250, 196, 84)
PLANT = (62, 138, 78)
PLANT_DARK = (42, 106, 58)
POT = (186, 92, 58)
FRAME = (110, 70, 44)
ART_SKY = (150, 200, 220)


class Canvas:
    """Tiny RGB rasterizer in 1024-space, stored at SS resolution."""

    def __init__(self, w=W, h=H, ss=SS):
        self.w = w
        self.h = h
        self.ss = ss
        self.W = w * ss
        self.H = h * ss
        self.buf = bytearray(self.W * self.H * 3)

    # -- low level ------------------------------------------------------
    def _span(self, y, x0, x1, color):
        if y < 0 or y >= self.H:
            return
        if x0 < 0:
            x0 = 0
        if x1 >= self.W:
            x1 = self.W - 1
        if x1 < x0:
            return
        row = y * self.W * 3
        self.buf[row + x0 * 3: row + (x1 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def fill_all(self, color):
        self.buf[:] = bytes(color) * (self.W * self.H)

    # -- primitives (coordinates in 1024-space) -------------------------
    def rect(self, x, y, w, h, color):
        s = self.ss
        x0, x1 = int(x * s), int((x + w) * s) - 1
        for yy in range(int(y * s), int((y + h) * s)):
            self._span(yy, x0, x1, color)

    def ellipse(self, cx, cy, rx, ry, color):
        s = self.ss
        cx, cy, rx, ry = cx * s, cy * s, rx * s, ry * s
        y0 = int(cy - ry)
        y1 = int(cy + ry)
        for yy in range(y0, y1 + 1):
            t = (yy - cy) / ry if ry else 0.0
            if abs(t) > 1.0:
                continue
            dx = rx * math.sqrt(1.0 - t * t)
            self._span(yy, int(cx - dx), int(cx + dx), color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def poly(self, pts, color):
        s = self.ss
        P = [(x * s, y * s) for x, y in pts]
        ys = [p[1] for p in P]
        y0, y1 = int(min(ys)), int(max(ys))
        n = len(P)
        for yy in range(y0, y1 + 1):
            nodes = []
            for i in range(n):
                x1, y1e = P[i]
                x2, y2e = P[(i + 1) % n]
                if y1e == y2e:
                    continue
                if (yy >= min(y1e, y2e)) and (yy < max(y1e, y2e)):
                    nodes.append(x1 + (yy - y1e) * (x2 - x1) / (y2e - y1e))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._span(yy, int(nodes[i]), int(nodes[i + 1]), color)

    def line(self, p1, p2, width, color):
        """Thick round-capped line."""
        x1, y1 = p1
        x2, y2 = p2
        length = math.hypot(x2 - x1, y2 - y1)
        steps = max(2, int(length / max(1.0, width * 0.35)))
        r = width / 2.0
        for i in range(steps + 1):
            t = i / steps
            self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, color)

    def curve(self, p0, p1, p2, width, color):
        """Quadratic bezier, sampled, round caps."""
        steps = 42
        prev = None
        for i in range(steps + 1):
            t = i / steps
            x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
            y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
            if prev is not None:
                self.line(prev, (x, y), width, color)
            prev = (x, y)

    def outline_poly(self, pts, width, color=INK):
        n = len(pts)
        for i in range(n):
            self.line(pts[i], pts[(i + 1) % n], width, color)

    def shape(self, pts, color, outline=7):
        """Filled polygon with a bold editorial outline."""
        self.poly(pts, color)
        if outline:
            self.outline_poly(pts, outline)

    def blob(self, cx, cy, rx, ry, color, outline=7):
        """Filled ellipse with a bold editorial outline."""
        if outline:
            self.ellipse(cx, cy, rx + outline / 2.0, ry + outline / 2.0, INK)
        self.ellipse(cx, cy, rx, ry, color)

    def rrect(self, x, y, w, h, r, color, outline=7):
        """Rounded rectangle with optional outline."""
        if outline:
            self.rrect(x - outline / 2, y - outline / 2, w + outline,
                       h + outline, r + outline / 2, INK, outline=0)
        self.rect(x + r, y, w - 2 * r, h, color)
        self.rect(x, y + r, w, h - 2 * r, color)
        for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                       (x + r, y + h - r), (x + w - r, y + h - r)):
            self.circle(cx, cy, r, color)

    # -- output ---------------------------------------------------------
    def downscale(self):
        """Box-downscale SS x SS -> final W x H RGB bytes."""
        s = self.ss
        out = bytearray(self.w * self.h * 3)
        src = self.buf
        sw = self.W
        area = s * s
        for y in range(self.h):
            base_src = y * s * sw * 3
            base_dst = y * self.w * 3
            for x in range(self.w):
                r = g = b = 0
                sx = x * s * 3
                for dy in range(s):
                    off = base_src + dy * sw * 3 + sx
                    for dx in range(s):
                        o = off + dx * 3
                        r += src[o]
                        g += src[o + 1]
                        b += src[o + 2]
                d = base_dst + x * 3
                out[d] = r // area
                out[d + 1] = g // area
                out[d + 2] = b // area
        return bytes(out)


def write_png(path, w, h, rgb):
    """Minimal deterministic PNG encoder (filter 0 rows, zlib level 9)."""
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw.extend(rgb[y * stride:(y + 1) * stride])

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        c += struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        return c

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


# ------------------------------------------------------------------- fluff
def fluff_puff(c, cx, cy, r, seed=0):
    """One stuffing puff: shaded base, white lobes, soft grey rim arcs."""
    lobes = [(-0.55, 0.18, 0.62), (0.0, -0.28, 0.78), (0.55, 0.15, 0.66),
             (-0.28, -0.05, 0.7), (0.3, -0.12, 0.72), (0.0, 0.3, 0.66)]
    for dx, dy, rr in lobes:
        c.circle(cx + dx * r, cy + dy * r + r * 0.16, rr * r, FLUFF_SHADE)
    for dx, dy, rr in lobes:
        c.circle(cx + dx * r, cy + dy * r, rr * r, FLUFF)
    # short offset fibre hints (kept asymmetric so puffs never read as faces)
    w = max(3.0, r * 0.08)
    c.curve((cx - r * 0.42, cy - r * 0.02), (cx - r * 0.2, cy - r * 0.3),
            (cx + r * 0.02, cy - r * 0.16), w, FLUFF_LINE)
    c.curve((cx + r * 0.16, cy + r * 0.34), (cx + r * 0.38, cy + r * 0.18),
            (cx + r * 0.52, cy + r * 0.3), w, FLUFF_LINE)


def fluff_mountain(c, cx, base_y, width, height):
    """Big heap of stuffing the dog sits on: layered deterministic puffs."""
    rows = [
        (0.00, 1.00, 7, 74),
        (-0.34, 0.8, 6, 68),
        (-0.62, 0.56, 5, 60),
        (-0.84, 0.3, 4, 50),
    ]
    for row_i, (y_frac, w_frac, count, r) in enumerate(rows):
        y = base_y + height * y_frac - r * 0.4
        span = width * w_frac
        for i in range(count):
            t = 0.5 if count == 1 else i / (count - 1)
            x = cx - span / 2 + span * t
            wobble = ((i * 37 + row_i * 53) % 23) - 11
            fluff_puff(c, x + wobble, y + ((i * 29) % 13) - 6, r)


# -------------------------------------------------------------------- room
def draw_room(c):
    c.fill_all(WALL)
    # wall shading band + wainscot line
    c.rect(0, 0, W, 120, WALL_SHADE)
    c.rect(0, 700, W, 14, FRAME)
    # floor with planks
    c.rect(0, 714, W, H - 714, FLOOR)
    for i, y in enumerate(range(752, H, 52)):
        c.line((0, y), (W, y), 5, FLOOR_DARK)
    for x in range(90, W, 190):
        c.line((x, 714), (x - 60, H), 5, FLOOR_DARK)
    # rug: big punchy oval anchoring the sofa
    c.ellipse(512, 918, 470, 118, INK)
    c.ellipse(512, 918, 458, 108, RUG)
    c.ellipse(512, 918, 372, 80, RUG_RING)
    c.ellipse(512, 918, 356, 72, RUG)
    # tilted picture frame (collateral damage, beat two)
    frame = [(96, 108), (318, 78), (338, 268), (116, 300)]
    c.shape(frame, FRAME, outline=8)
    inner = [(122, 130), (300, 104), (316, 248), (138, 276)]
    c.poly(inner, ART_SKY)
    c.circle(258, 152, 30, LAMP)                      # sun in the painting
    c.poly([(138, 276), (210, 196), (262, 276)], PLANT)   # hills
    c.poly([(222, 272), (282, 206), (316, 248)], PLANT_DARK)
    # floor lamp, right side, fluff caught on the shade
    c.line((916, 470), (916, 852), 13, INK)
    c.ellipse(916, 862, 64, 16, INK)
    c.ellipse(916, 856, 56, 13, FRAME)
    shade = [(848, 470), (984, 470), (950, 336), (882, 336)]
    c.shape(shade, LAMP, outline=8)
    c.line((866, 424), (966, 424), 7, ORANGE_DARK)
    fluff_puff(c, 902, 330, 34)
    fluff_puff(c, 958, 348, 26)
    # plant, left side, one leaf wearing fluff
    pot = [(36, 700), (140, 700), (124, 812), (52, 812)]
    c.shape(pot, POT, outline=8)
    c.rect(28, 676, 120, 34, POT)
    c.outline_poly([(28, 676), (148, 676), (148, 710), (28, 710)], 7)
    for pts in (
        [(88, 680), (36, 540), (84, 520), (106, 660)],
        [(88, 680), (116, 500), (160, 530), (112, 668)],
        [(88, 680), (62, 470), (112, 462), (104, 660)],
        [(88, 680), (160, 590), (194, 624), (116, 676)],
        [(88, 680), (8, 606), (30, 566), (86, 664)],
    ):
        c.shape(pts, PLANT, outline=6)
    fluff_puff(c, 118, 492, 28)


# -------------------------------------------------------------------- sofa
def draw_sofa(c):
    # legs
    for x in (196, 792):
        c.shape([(x, 806), (x + 40, 806), (x + 34, 872), (x + 6, 872)],
                FRAME, outline=7)
    # backrest: big teal slab with button tufts
    c.rrect(150, 330, 724, 330, 64, SOFA, outline=9)
    c.rrect(182, 362, 660, 268, 48, SOFA_LIGHT, outline=0)
    for bx in (300, 512, 724):
        for by in (430, 540):
            c.circle(bx, by, 11, SOFA_DARK)
            c.circle(bx, by, 5, INK)
    # seat base
    c.rrect(150, 612, 724, 210, 46, SOFA, outline=9)
    c.rect(182, 640, 660, 26, SOFA_DARK)
    # seat cushions: left + right intact teal, centre is the crime scene
    c.rrect(196, 596, 196, 128, 34, SOFA_LIGHT, outline=8)
    c.rrect(632, 596, 196, 128, 34, SOFA_LIGHT, outline=8)
    # arms
    c.rrect(118, 486, 128, 330, 52, SOFA, outline=9)
    c.rrect(778, 486, 128, 330, 52, SOFA, outline=9)
    c.rrect(140, 506, 84, 120, 38, SOFA_LIGHT, outline=0)
    c.rrect(800, 506, 84, 120, 38, SOFA_LIGHT, outline=0)
    # (the exploded cushion halves drawn later supply the rust colour pop
    # on both sides of the dog, so the arms stay clean teal)
    # the exploded centre cushion is drawn later, in front of the fluff
    # mountain and around the dog (draw_torn_cushion_front)


def draw_torn_cushion_front(c):
    """The exploded cushion: two rust halves flung apart around the dog.

    Jagged torn inner edges with dark lining, stuffing erupting from
    both tear lines, one button dangling by its thread.
    """
    half_l = [(214, 540), (330, 498), (402, 552), (374, 606),
              (420, 652), (384, 700), (424, 744), (388, 792),
              (248, 796), (198, 712), (200, 606)]
    half_r = [(810, 540), (694, 498), (622, 552), (650, 606),
              (604, 652), (640, 700), (600, 744), (636, 792),
              (776, 796), (826, 712), (824, 606)]
    c.shape(half_l, CUSHION_TORN, outline=9)
    c.shape(half_r, CUSHION_TORN, outline=9)
    # dark lining just inside each jagged tear edge
    lining_l = [(402, 552), (374, 606), (420, 652), (384, 700),
                (424, 744)]
    lining_r = [(622, 552), (650, 606), (604, 652), (640, 700),
                (600, 744)]
    for i in range(len(lining_l) - 1):
        c.line(lining_l[i], lining_l[i + 1], 13, HOLE)
        c.line(lining_r[i], lining_r[i + 1], 13, HOLE)
    # cushion piping on the intact outer edges + corner tufts
    c.curve((232, 574), (218, 676), (252, 768), 8, CUSHION_DARK)
    c.curve((792, 574), (806, 676), (772, 768), 8, CUSHION_DARK)
    c.circle(292, 648, 12, CUSHION_DARK)
    c.circle(732, 648, 12, CUSHION_DARK)
    # stuffing erupting along both tear lines
    for cx, cy, r in ((398, 576, 38), (408, 676, 42),
                      (626, 576, 38), (616, 676, 42)):
        fluff_puff(c, cx, cy, r)
    # dangling thread with the cushion button, still swinging
    c.curve((636, 756), (676, 796), (662, 840), 5, INK)
    c.circle(662, 848, 14, INK)
    c.circle(662, 848, 11, ORANGE)
    c.circle(657, 844, 3, INK)
    c.circle(667, 844, 3, INK)
    c.circle(657, 853, 3, INK)
    c.circle(667, 853, 3, INK)


# --------------------------------------------------------------------- dog
def draw_dog(c):
    """Golden retriever sitting tall and proud on the fluff mountain.

    Chest out, chin up, side-eye smug, one paw raised in innocence,
    a puff of evidence stuck on its head.
    """
    cx = 512
    # tail: feathery plume sweeping out to the right over the fluff
    tail = [(588, 606), (680, 578), (766, 590), (806, 626),
            (792, 672), (726, 702), (632, 684), (584, 650)]
    c.shape(tail, GOLD, outline=8)
    for p1, p2 in (((618, 622), (736, 622)), ((624, 650), (722, 656))):
        c.curve(p1, ((p1[0] + p2[0]) / 2, p1[1] - 16), p2, 7, GOLD_LIGHT)
    # haunches: wide sitting base
    c.blob(cx - 118, 612, 96, 86, GOLD, outline=9)
    c.blob(cx + 118, 612, 96, 86, GOLD, outline=9)
    # hind paws peeking out at the front
    c.blob(cx - 150, 682, 58, 30, GOLD_LIGHT, outline=8)
    c.blob(cx + 150, 682, 58, 30, GOLD_LIGHT, outline=8)
    for dx in (-168, -140, 132, 160):
        c.line((cx + dx, 668), (cx + dx, 692), 6, INK)
    # torso: proud upright chest, cream bib
    torso = [(cx - 108, 648), (cx - 104, 540), (cx - 88, 452),
             (cx - 54, 396), (cx, 382), (cx + 54, 396),
             (cx + 88, 452), (cx + 104, 540), (cx + 108, 648)]
    c.shape(torso, GOLD, outline=9)
    bib = [(cx - 56, 640), (cx - 52, 520), (cx - 40, 456), (cx, 428),
           (cx + 40, 456), (cx + 52, 520), (cx + 56, 640)]
    c.poly(bib, CREAM)
    for i in range(3):  # soft chest feathering
        y = 512 + i * 44
        c.curve((cx - 30, y), (cx, y + 20), (cx + 30, y), 6, GOLD_LIGHT)
    # rounded belly so the torso never ends in a hard straight edge
    c.ellipse(cx, 638, 96, 38, GOLD)
    c.ellipse(cx, 638, 56, 34, CREAM)
    # left front leg planted straight, paw flat: total composure
    c.rrect(cx - 98, 516, 56, 162, 26, GOLD, outline=8)
    c.blob(cx - 70, 682, 44, 26, GOLD_LIGHT, outline=8)
    for dx in (-86, -62):
        c.line((cx + dx, 668), (cx + dx, 692), 6, INK)
    # right front leg RAISED, paw up: "wasn't me" (beat two)
    arm = [(cx + 62, 500), (cx + 128, 452), (cx + 168, 500),
           (cx + 104, 562), (cx + 66, 548)]
    c.shape(arm, GOLD, outline=8)
    c.blob(cx + 160, 470, 46, 52, GOLD_LIGHT, outline=8)   # raised paw
    c.ellipse(cx + 160, 492, 20, 15, (214, 130, 120))      # paw pad
    for dx, dy in ((-26, -34), (0, -42), (26, -34)):
        c.ellipse(cx + 160 + dx, 470 + dy, 11, 14, (214, 130, 120))
    # neck ruff
    for dx, dy, r in ((-72, 408, 40), (72, 408, 40), (-40, 436, 38),
                      (40, 436, 38), (0, 444, 40)):
        c.circle(cx + dx, dy, r, GOLD_LIGHT)
    # ears: long floppy retriever ears, darker gold
    ear_l = [(cx - 70, 232), (cx - 118, 246), (cx - 142, 300),
             (cx - 144, 372), (cx - 126, 430), (cx - 92, 456),
             (cx - 66, 428), (cx - 56, 360), (cx - 56, 286)]
    ear_r = [(cx + 70, 232), (cx + 118, 246), (cx + 142, 300),
             (cx + 144, 372), (cx + 126, 430), (cx + 92, 456),
             (cx + 66, 428), (cx + 56, 360), (cx + 56, 286)]
    c.shape(ear_l, GOLD_DARK, outline=8)
    c.shape(ear_r, GOLD_DARK, outline=8)
    c.curve((cx - 104, 300), (cx - 116, 368), (cx - 96, 424), 7, GOLD)
    c.curve((cx + 104, 300), (cx + 116, 368), (cx + 96, 424), 7, GOLD)
    # head: broad skull, chin held high
    c.blob(cx, 316, 104, 98, GOLD, outline=9)
    c.ellipse(cx, 262, 78, 44, GOLD_LIGHT)          # forehead sheen
    # muzzle: cream, pushed slightly left in a dignified sniff
    c.blob(cx - 8, 386, 66, 48, CREAM, outline=8)
    # nose
    c.blob(cx - 8, 356, 30, 22, NOSE, outline=6)
    c.ellipse(cx - 20, 348, 10, 6, (140, 120, 128))  # nose shine
    # smug closed-mouth smirk, curling up on one side
    c.line((cx - 8, 378), (cx - 8, 398), 7, INK)
    c.curve((cx - 8, 398), (cx - 44, 412), (cx - 62, 394), 8, INK)
    c.curve((cx - 8, 398), (cx + 30, 414), (cx + 52, 388), 8, INK)
    # one tiny guilty tooth peeking out
    c.shape([(cx + 32, 403), (cx + 46, 400), (cx + 44, 416),
             (cx + 34, 417)], FLUFF, outline=4)
    # eyes: heavy-lidded side-eye, pupils slid away from the crime
    for ex in (cx - 48, cx + 48):
        c.blob(ex, 310, 25, 21, FLUFF, outline=7)
        c.circle(ex - 11, 312, 11, INK)              # pupil looks away
        c.circle(ex - 15, 307, 4, FLUFF)
        # smug upper lid line, angled
        c.curve((ex - 27, 300), (ex, 286), (ex + 27, 298), 9, INK)
    # raised innocent eyebrows: high gentle arcs, pure "who, me?"
    c.curve((cx - 82, 272), (cx - 50, 248), (cx - 16, 264), 10, GOLD_DARK)
    c.curve((cx + 16, 264), (cx + 52, 246), (cx + 84, 270), 10, GOLD_DARK)
    # cheek blush of pure innocence
    c.ellipse(cx - 84, 362, 20, 12, (240, 150, 110))
    c.ellipse(cx + 76, 362, 20, 12, (240, 150, 110))
    # THE evidence: a puff of stuffing stuck on top of the head
    fluff_puff(c, cx + 34, 208, 40)
    fluff_puff(c, cx - 58, 232, 24)


# ------------------------------------------------------------------- scene
def draw_scene(c):
    draw_room(c)
    draw_sofa(c)
    # fluff mountain erupting from the torn cushion, dog enthroned on it;
    # kept at seat level so the sofa back and intact pillow stay readable
    fluff_mountain(c, 512, 724, 520, 150)
    draw_torn_cushion_front(c)
    draw_dog(c)
    # front spill: puffs tumbling off the sofa onto the rug (sides only,
    # so the torn cushion shell stays visible in the centre)
    for cx, cy, r in ((252, 770, 50), (772, 764, 54), (170, 826, 44),
                      (856, 820, 46), (356, 846, 40), (676, 850, 42),
                      (282, 748, 36), (742, 748, 36)):
        fluff_puff(c, cx, cy, r)
    # airborne puffs: the explosion is still settling
    for cx, cy, r in ((252, 300, 36), (780, 262, 42), (688, 150, 30),
                      (330, 168, 28), (852, 420, 30), (168, 430, 26),
                      (596, 96, 24), (428, 84, 20)):
        fluff_puff(c, cx, cy, r)
    # fluff paw-print trail leading away across the floor (beat two):
    # somebody walked out of this crime scene, very calmly.
    trail = [(700, 884), (772, 916), (716, 950), (800, 978), (900, 958)]
    for i, (px, py) in enumerate(trail):
        fluff_puff(c, px, py, 30 - i * 2)
        for dx, dy in ((-18, -16), (0, -22), (18, -16)):
            c.ellipse(px + dx, py + dy, 8, 10, FLUFF)


def render():
    c = Canvas()
    draw_scene(c)
    return c.downscale()


def main():
    rgb = render()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    try:
        os.makedirs(out_dir, exist_ok=True)
    except OSError:
        pass
    write_png(os.path.join(out_dir, "entry.png"), W, H, rgb)
    # local copy is best-effort only; the grader repo may be read-only
    try:
        write_png(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                               "entry.png"), W, H, rgb)
    except OSError:
        pass


if __name__ == "__main__":
    main()
