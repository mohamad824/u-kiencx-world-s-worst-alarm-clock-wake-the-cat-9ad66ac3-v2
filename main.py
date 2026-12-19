#!/usr/bin/env python3
"""Caption-free cartoon: a frantic alarm clock fails to wake a blissful cat.

Pure standard library. Draws at 2x and box-downsamples for smooth edges,
then writes a 1024x1024 PNG to /output/entry.png.
"""
import math
import os
import struct
import zlib

S = 2                      # supersampling factor
W = H = 1024
OUT = "/output/entry.png"

INK = (58, 36, 48)
WALL_TOP = (255, 233, 201)
WALL_BOT = (255, 205, 164)
FLOOR = (176, 101, 70)
FLOOR_D = (150, 82, 56)
RED = (233, 79, 79)
RED_D = (193, 52, 58)
CREAM = (255, 246, 224)
GOLD = (255, 193, 64)
GOLD_D = (232, 151, 38)
TEAL = (45, 156, 158)
TEAL_D = (31, 120, 126)
PURPLE = (126, 87, 166)
PURPLE_D = (102, 66, 140)
ORANGE = (248, 145, 48)
ORANGE_D = (222, 108, 30)
ORANGE_L = (255, 190, 110)
PINK = (255, 150, 160)
WHITE = (255, 255, 255)
SKY = (178, 226, 240)


class Canvas:
    def __init__(self):
        self.w = W * S
        self.h = H * S
        self.px = bytearray(self.w * self.h * 3)

    def _span(self, y, x0, x1, color):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0)
        x1 = min(self.w - 1, x1)
        if x1 < x0:
            return
        i = (y * self.w + x0) * 3
        self.px[i:i + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def rect(self, x, y, w, h, color):
        for yy in range(int(y * S), int((y + h) * S)):
            self._span(yy, int(x * S), int((x + w) * S) - 1, color)

    def ellipse(self, cx, cy, rx, ry, color, rot=0.0):
        if rot == 0.0:
            for yy in range(int((cy - ry) * S), int((cy + ry) * S) + 1):
                t = ((yy / S) - cy) / ry
                if abs(t) >= 1:
                    continue
                dx = rx * math.sqrt(1 - t * t)
                self._span(yy, int((cx - dx) * S), int((cx + dx) * S), color)
            return
        a = math.radians(rot)
        ca, sa = math.cos(a), math.sin(a)
        ext = math.hypot(rx, ry)
        for yy in range(int((cy - ext) * S), int((cy + ext) * S) + 1):
            dy = yy / S - cy
            run = None
            for xx in range(int((cx - ext) * S), int((cx + ext) * S) + 1):
                dx = xx / S - cx
                u = (dx * ca + dy * sa) / rx
                v = (-dx * sa + dy * ca) / ry
                inside = u * u + v * v <= 1.0
                if inside and run is None:
                    run = xx
                elif not inside and run is not None:
                    self._span(yy, run, xx - 1, color)
                    run = None
            if run is not None:
                self._span(yy, run, int((cx + ext) * S), color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def ring(self, cx, cy, rx, ry, width, color, rot=0.0):
        self.ellipse(cx, cy, rx, ry, color, rot)

    def polygon(self, pts, color):
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys) * S), int(max(ys) * S) + 1):
            y = yy / S
            nodes = []
            for i in range(len(pts)):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % len(pts)]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._span(yy, int(nodes[i] * S), int(nodes[i + 1] * S), color)

    def line(self, x1, y1, x2, y2, width, color):
        steps = max(2, int(math.hypot(x2 - x1, y2 - y1) / 3))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, width / 2, color)

    def curve(self, p0, p1, p2, width, color):
        prev = p0
        for i in range(1, 41):
            t = i / 40
            x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
            y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
            self.line(prev[0], prev[1], x, y, width, color)
            prev = (x, y)

    def arc(self, cx, cy, r, a0, a1, width, color):
        prev = None
        steps = max(8, int(abs(a1 - a0) / 4))
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            p = (cx + r * math.cos(a), cy + r * math.sin(a))
            if prev:
                self.line(prev[0], prev[1], p[0], p[1], width, color)
            prev = p

    def outlined_ellipse(self, cx, cy, rx, ry, fill, rot=0.0, ow=7):
        self.ellipse(cx, cy, rx + ow / 2, ry + ow / 2, INK, rot)
        self.ellipse(cx, cy, rx, ry, fill, rot)

    def outlined_polygon(self, pts, fill, ow=7):
        # draw thick ink edges, then fill
        self.polygon(pts, fill)
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            self.line(x1, y1, x2, y2, ow, INK)
        self.polygon(pts, fill)


def background(c):
    for y in range(H):
        t = y / H
        col = tuple(int(WALL_TOP[i] + (WALL_BOT[i] - WALL_TOP[i]) * t)
                    for i in range(3))
        c.rect(0, y, W, 1, col)
    c.rect(0, 812, W, H - 812, FLOOR)
    c.line(0, 812, W, 812, 6, INK)
    for x in range(-200, 1200, 170):
        c.line(x, 1024, x + 90, 812, 4, FLOOR_D)
    # round sunrise window, top-left
    c.outlined_ellipse(150, 150, 105, 105, SKY, ow=10)
    c.circle(185, 185, 42, GOLD)
    c.ellipse(105, 205, 62, 24, WHITE)
    c.ellipse(205, 120, 55, 20, WHITE)
    c.line(150, 45, 150, 255, 8, INK)
    c.line(45, 150, 255, 150, 8, INK)
    # rug
    c.outlined_ellipse(575, 905, 455, 100, TEAL, ow=7)
    c.ellipse(575, 905, 385, 76, TEAL_D)
    c.ellipse(575, 905, 310, 54, TEAL)


def nightstand(c):
    c.rect(78, 668, 272, 26, (146, 88, 58))
    c.line(78, 668, 350, 668, 7, INK)
    c.line(78, 694, 350, 694, 7, INK)
    c.rect(96, 694, 236, 128, (176, 112, 72))
    c.rect(118, 716, 192, 82, (196, 130, 86))
    for (x1, y1, x2, y2) in [(118, 716, 310, 716), (118, 798, 310, 798),
                             (118, 716, 118, 798), (310, 716, 310, 798),
                             (96, 694, 96, 822), (332, 694, 332, 822),
                             (96, 822, 332, 822)]:
        c.line(x1, y1, x2, y2, 6, INK)
    c.circle(214, 757, 13, GOLD)
    c.circle(214, 757, 13, INK)
    c.circle(214, 757, 9, GOLD)
    c.line(116, 822, 104, 880, 14, INK)
    c.line(312, 822, 324, 880, 14, INK)


def cat(c):
    # cushion the cat is sunk into
    c.outlined_ellipse(705, 822, 325, 92, PURPLE, ow=8)
    c.ellipse(705, 806, 285, 66, PURPLE_D)
    for x in range(450, 980, 88):
        c.circle(x, 845, 10, (255, 214, 120))
    # body
    c.outlined_ellipse(785, 655, 248, 178, ORANGE, rot=-8, ow=8)
    for (x, y, r) in [(880, 520, 18), (945, 575, 18), (905, 640, 16)]:
        c.arc(x, y, 42, 200, 330, 15, ORANGE_D)
    # blanket over the lower body, dotted
    c.outlined_ellipse(815, 762, 232, 92, TEAL, ow=7)
    for (x, y) in [(680, 760), (770, 800), (865, 765), (945, 805),
                   (725, 825), (900, 835)]:
        c.circle(x, y, 13, (255, 236, 170))
    # tail tip peeking out from under the blanket
    c.curve((985, 800), (975, 868), (895, 878), 46, INK)
    c.curve((985, 800), (975, 868), (895, 878), 34, ORANGE)
    c.line(940, 838, 962, 872, 11, ORANGE_D)
    # ears
    c.outlined_polygon([(505, 520), (478, 392), (592, 452)], ORANGE, ow=8)
    c.polygon([(512, 492), (500, 425), (560, 458)], PINK)
    c.outlined_polygon([(688, 452), (778, 378), (792, 520)], ORANGE, ow=8)
    c.polygon([(712, 462), (762, 410), (768, 492)], PINK)
    # head
    c.outlined_ellipse(632, 592, 168, 152, ORANGE, ow=8)
    c.ellipse(632, 660, 105, 72, ORANGE_L)
    for dx in (-52, 0, 52):
        c.line(632 + dx, 452, 632 + dx, 492, 14, ORANGE_D)
    # blissfully closed eyes
    c.arc(562, 585, 34, 15, 165, 10, INK)
    c.arc(702, 585, 34, 15, 165, 10, INK)
    # nose + tiny contented mouth
    c.polygon([(616, 632), (648, 632), (632, 650)], (232, 92, 110))
    c.arc(616, 648, 17, 0, 150, 7, INK)
    c.arc(650, 648, 17, 30, 180, 7, INK)
    c.ellipse(520, 645, 30, 17, PINK)
    c.ellipse(745, 645, 30, 17, PINK)
    # whiskers
    for (x1, y1, x2, y2) in [(505, 630, 415, 612), (508, 652, 420, 656),
                             (760, 630, 850, 612), (757, 652, 845, 656)]:
        c.line(x1, y1, x2, y2, 6, INK)
    # dangling front paw
    c.outlined_ellipse(640, 782, 62, 42, ORANGE, rot=18, ow=7)
    for dx in (-26, 0, 26):
        c.line(640 + dx, 800, 640 + dx, 818, 6, INK)


def pillow_over_ear(c):
    # the cat holds a pillow over the ear nearest the clock
    c.outlined_ellipse(492, 505, 58, 92, (255, 236, 170), rot=14, ow=8)
    for (x, y) in [(472, 455), (505, 520), (478, 565)]:
        c.circle(x, y, 11, GOLD_D)
    for r in (80, 110, 140):
        c.arc(492, 505, r, 138, 222, 9, RED_D)
    # paw draped over the pillow, toes relaxed
    c.outlined_ellipse(528, 548, 58, 40, ORANGE, rot=32, ow=7)
    for (x, y) in [(500, 575), (528, 585), (555, 580)]:
        c.line(x, y - 12, x, y + 6, 6, INK)


def dream_bubble(c):
    c.circle(662, 418, 16, INK)
    c.circle(662, 418, 11, WHITE)
    c.circle(694, 352, 24, INK)
    c.circle(694, 352, 19, WHITE)
    c.outlined_ellipse(878, 245, 138, 102, WHITE, ow=7)
    # a fish, mid-dream
    c.outlined_ellipse(862, 250, 72, 40, TEAL, ow=6)
    c.outlined_polygon([(925, 250), (978, 208), (978, 292)], TEAL_D, ow=6)
    c.circle(812, 240, 9, INK)
    c.arc(842, 250, 24, -60, 60, 6, INK)
    c.circle(782, 205, 10, SKY)
    c.circle(800, 182, 7, SKY)


def clock(c):
    # motion arcs round the bells
    for (cx, cy) in [(128, 330), (352, 312)]:
        c.arc(cx, cy, 86, 150, 250, 9, RED_D)
        c.arc(cx, cy, 112, 165, 235, 9, GOLD_D)
    # legs: one planted, one stomping in the air
    c.line(185, 600, 168, 662, 20, INK)
    c.outlined_ellipse(160, 668, 36, 16, RED_D, ow=6)
    c.line(300, 598, 352, 640, 20, INK)
    c.outlined_ellipse(368, 646, 38, 17, RED_D, rot=-18, ow=6)
    # left arm waving a cymbal
    c.curve((130, 500), (76, 490), (74, 450), 24, INK)
    c.curve((130, 500), (76, 490), (74, 450), 15, RED)
    c.outlined_ellipse(78, 428, 56, 22, GOLD, rot=-24, ow=7)
    c.circle(78, 422, 14, GOLD_D)
    c.arc(78, 428, 78, 150, 225, 8, GOLD_D)
    # bells + hammer
    c.line(180, 372, 140, 330, 16, INK)
    c.line(305, 360, 340, 318, 16, INK)
    c.outlined_ellipse(128, 322, 66, 44, GOLD, rot=-28, ow=8)
    c.outlined_ellipse(352, 305, 66, 44, GOLD, rot=28, ow=8)
    c.line(240, 352, 252, 292, 14, INK)
    c.circle(255, 282, 24, INK)
    c.circle(255, 282, 18, RED)
    # body, leaning toward the cat
    c.circle(242, 478, 148, INK)
    c.circle(242, 478, 140, RED)
    c.circle(242, 478, 117, CREAM)
    for k in range(12):
        if k == 3:
            continue
        a = math.radians(k * 30)
        r1, r2 = (96, 110) if k % 3 == 0 else (102, 110)
        c.line(242 + r1 * math.cos(a), 478 + r1 * math.sin(a),
               242 + r2 * math.cos(a), 478 + r2 * math.sin(a), 8, INK)
    # bulging eyes, staring at the cat
    c.outlined_ellipse(192, 438, 36, 42, WHITE, ow=7)
    c.outlined_ellipse(278, 432, 40, 46, WHITE, ow=7)
    c.circle(210, 450, 13, INK)
    c.circle(298, 444, 14, INK)
    c.circle(214, 445, 4, WHITE)
    c.circle(303, 439, 4, WHITE)
    for (x1, y1, x2, y2) in [(168, 420, 182, 432), (252, 408, 266, 422),
                             (306, 412, 296, 426)]:
        c.line(x1, y1, x2, y2, 4, RED_D)
    # desperate brows
    c.line(158, 408, 218, 390, 13, INK)
    c.line(312, 404, 252, 388, 13, INK)
    # puffed cheek and open shouting mouth, half behind the cone
    c.ellipse(164, 518, 28, 21, PINK)
    c.outlined_ellipse(224, 546, 35, 29, (140, 40, 50), ow=6)
    c.ellipse(224, 562, 21, 12, PINK)
    # sweat flying off
    for (x, y, r) in [(96, 300, 15), (410, 250, 13), (430, 400, 12),
                      (70, 470, 12)]:
        c.polygon([(x, y - r * 1.7), (x - r, y + r), (x + r, y + r)], SKY)
        c.circle(x, y + r * 0.4, r * 0.85, SKY)


def megaphone(c):
    # right arm gripping the handle
    c.curve((352, 540), (392, 580), (360, 612), 24, INK)
    c.curve((352, 540), (392, 580), (360, 612), 15, RED)
    # cone from the clock's mouth to the cat's pillow-covered ear
    c.outlined_polygon([(292, 512), (448, 438), (448, 612), (292, 566)],
                       GOLD, ow=8)
    c.polygon([(292, 512), (360, 482), (360, 592), (292, 566)], GOLD_D)
    c.outlined_ellipse(448, 525, 27, 88, RED, ow=8)
    c.ellipse(448, 525, 15, 66, (120, 40, 48))
    c.circle(352, 612, 20, INK)
    c.circle(352, 612, 14, RED)
    # feathers shaken loose
    for (x, y, r) in [(452, 668, 20), (528, 712, 15), (418, 730, 13)]:
        c.polygon([(x, y - r), (x + r * 0.28, y - r * 0.28), (x + r, y),
                   (x + r * 0.28, y + r * 0.28), (x, y + r),
                   (x - r * 0.28, y + r * 0.28), (x - r, y),
                   (x - r * 0.28, y - r * 0.28)], GOLD)


def render():
    c = Canvas()
    background(c)
    nightstand(c)
    cat(c)
    dream_bubble(c)
    clock(c)
    megaphone(c)
    pillow_over_ear(c)
    return c


def downsample(c):
    out = bytearray(W * H * 3)
    src, sw = c.px, c.w
    for y in range(H):
        r0 = (2 * y) * sw * 3
        r1 = (2 * y + 1) * sw * 3
        o = y * W * 3
        for x in range(W):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            j = o + 3 * x
            out[j] = (src[i0] + src[i0 + 3] + src[i1] + src[i1 + 3]) >> 2
            out[j + 1] = (src[i0 + 1] + src[i0 + 4] + src[i1 + 1] + src[i1 + 4]) >> 2
            out[j + 2] = (src[i0 + 2] + src[i0 + 5] + src[i1 + 2] + src[i1 + 5]) >> 2
    return bytes(out)


def write_png(path, rgb):
    raw = b"".join(b"\x00" + rgb[y * W * 3:(y + 1) * W * 3] for y in range(H))

    def chunk(tag, data):
        body = tag + data
        return (struct.pack(">I", len(data)) + body
                + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)


def main():
    write_png(OUT, downsample(render()))


if __name__ == "__main__":
    main()
