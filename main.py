#!/usr/bin/env python3
"""Tiny Robot Coffee Buddy -- a cozy indie-game style picture, drawn from scratch.

Pure Python 3 standard library (zlib + struct). No PIL, no network, no random
input: every shape is a fixed constant, so two runs produce byte-identical PNGs.

The picture: a tiny round robot with big expressive eyes and a smile, holding
a steaming cup of coffee with both hands, on a warm cream-and-peach morning
background with a wooden table, floating hearts and soft bokeh light.
"""

import math
import os
import struct
import zlib

W = H = 1024

# ---------------------------------------------------------------- palette ---
# Warm cozy morning colours, all fixed constants.
BG_TOP = (255, 232, 201)       # soft cream
BG_BOTTOM = (255, 205, 150)    # warm peach
GLOW = (255, 248, 230)         # pale glow behind the robot
TABLE_TOP = (232, 165, 107)    # warm wood
TABLE_BOTTOM = (198, 124, 66)
TABLE_EDGE = (244, 190, 138)
OUTLINE = (201, 155, 118)      # soft tan outline for the robot
BODY = (255, 247, 234)         # robot cream body
SCREEN = (168, 216, 200)       # soft mint face screen
SCREEN_EDGE = (120, 180, 160)
BELLY = (255, 217, 176)        # peach belly panel
INK = (46, 42, 38)             # eyes / smile
WHITE = (255, 255, 255)
BLUSH = (247, 168, 160)
CUP = (232, 93, 74)            # coral red mug
CUP_BAND = (255, 244, 224)
COFFEE = (107, 66, 38)
HEART = (244, 114, 140)
FEET = (156, 139, 122)
AMBER = (240, 178, 80)
SHADOW = (120, 70, 40)
BEAN = (96, 58, 32)
BOKEH = (255, 214, 178)

# ------------------------------------------------------------------- PNG ----
# Minimal PNG writer: 8-bit RGB, no filtering, one IDAT chunk, zlib level 9.


def _chunk(kind, data):
    out = struct.pack(">I", len(data)) + kind + data
    out += struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    return out


def write_png(path, width, height, pixels):
    """pixels: bytearray of width*height*3 RGB bytes, row-major."""
    raw = bytearray()
    stride = width * 3
    for y in range(height):
        raw.append(0)  # filter type 0 (none)
        raw += pixels[y * stride:(y + 1) * stride]
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n"
    png += _chunk(b"IHDR", ihdr)
    png += _chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += _chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


# ---------------------------------------------------------------- canvas ----
def _lerp(a, b, t):
    return int(a + (b - a) * t + 0.5)


def lerp_color(c1, c2, t):
    return (_lerp(c1[0], c2[0], t), _lerp(c1[1], c2[1], t),
            _lerp(c1[2], c2[2], t))


class Canvas:
    """A flat RGB framebuffer with small filled-shape rasterizers."""

    def __init__(self, width, height):
        self.w = width
        self.h = height
        self.px = bytearray(width * height * 3)

    def _clip_x(self, x0, x1):
        if x0 < 0:
            x0 = 0
        if x1 > self.w:
            x1 = self.w
        return x0, x1

    def hspan(self, x0, x1, y, color):
        """Fill pixels x0..x1-1 on row y with one solid colour."""
        if y < 0 or y >= self.h:
            return
        x0, x1 = self._clip_x(x0, x1)
        if x1 <= x0:
            return
        i0 = (y * self.w + x0) * 3
        i1 = (y * self.w + x1) * 3
        self.px[i0:i1] = bytes(color) * (x1 - x0)

    def blend_span(self, x0, x1, y, color, alpha):
        """Blend a translucent colour over pixels x0..x1-1 on row y."""
        if y < 0 or y >= self.h:
            return
        x0, x1 = self._clip_x(x0, x1)
        if x1 <= x0:
            return
        inv = 1.0 - alpha
        r, g, b = color
        px = self.px
        i = (y * self.w + x0) * 3
        for _ in range(x1 - x0):
            px[i] = int(r * alpha + px[i] * inv + 0.5)
            px[i + 1] = int(g * alpha + px[i + 1] * inv + 0.5)
            px[i + 2] = int(b * alpha + px[i + 2] * inv + 0.5)
            i += 3

    def disc(self, cx, cy, r, color):
        """Filled circle."""
        for dy in range(-r, r + 1):
            dx = math.isqrt(r * r - dy * dy)
            self.hspan(cx - dx, cx + dx + 1, cy + dy, color)

    def blend_disc(self, cx, cy, r, color, alpha):
        """Translucent filled circle."""
        for dy in range(-r, r + 1):
            dx = math.isqrt(r * r - dy * dy)
            self.blend_span(cx - dx, cx + dx + 1, cy + dy, color, alpha)

    def ellipse(self, cx, cy, rx, ry, color):
        """Filled ellipse."""
        for dy in range(-ry, ry + 1):
            t = 1.0 - (dy * dy) / float(ry * ry)
            dx = int(rx * math.sqrt(max(t, 0.0)) + 0.5)
            self.hspan(cx - dx, cx + dx + 1, cy + dy, color)

    def blend_ellipse(self, cx, cy, rx, ry, color, alpha):
        """Translucent filled ellipse."""
        for dy in range(-ry, ry + 1):
            t = 1.0 - (dy * dy) / float(ry * ry)
            dx = int(rx * math.sqrt(max(t, 0.0)) + 0.5)
            self.blend_span(cx - dx, cx + dx + 1, cy + dy, color, alpha)


    def rrect(self, x0, y0, x1, y1, r, color):
        """Filled rounded rectangle, x1/y1 exclusive, corner radius r."""
        for y in range(y0, y1):
            if y < y0 + r:
                t = (y0 + r) - y
                inset = r - math.isqrt(r * r - t * t)
            elif y >= y1 - r:
                t = y - (y1 - r) + 1
                inset = r - math.isqrt(r * r - t * t)
            else:
                inset = 0
            self.hspan(x0 + inset, x1 - inset, y, color)

    def poly(self, points, color):
        """Filled polygon (even-odd scanline fill)."""
        if len(points) < 3:
            return
        ys = [p[1] for p in points]
        y_min, y_max = min(ys), max(ys)
        n = len(points)
        for y in range(y_min, y_max + 1):
            xs = []
            for i in range(n):
                x0, y0 = points[i]
                x1, y1 = points[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    t = (y + 0.5 - y0) / float(y1 - y0)
                    xs.append(x0 + t * (x1 - x0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.hspan(int(xs[i] + 0.5), int(xs[i + 1] + 0.5) + 1, y,
                           color)

    def line(self, x0, y0, x1, y1, width, color):
        """Thick line with round ends, drawn as a chain of discs."""
        steps = max(abs(x1 - x0), abs(y1 - y0), 1)
        r = max(width // 2, 1)
        for s in range(steps + 1):
            t = s / float(steps)
            x = int(x0 + (x1 - x0) * t + 0.5)
            y = int(y0 + (y1 - y0) * t + 0.5)
            self.disc(x, y, r, color)

    def arc(self, cx, cy, r, a0_deg, a1_deg, width, color):
        """Thick circular arc, angles in degrees (0 = +x, clockwise, y down)."""
        a0 = math.radians(a0_deg)
        a1 = math.radians(a1_deg)
        steps = max(int(abs(a1_deg - a0_deg) / 3.0), 8)
        rad = max(width // 2, 1)
        for s in range(steps + 1):
            a = a0 + (a1 - a0) * s / float(steps)
            x = int(cx + r * math.cos(a) + 0.5)
            y = int(cy + r * math.sin(a) + 0.5)
            self.disc(x, y, rad, color)

    def heart(self, cx, cy, s, color):
        """Small heart, s = half-width."""
        r = max(int(s * 0.55), 2)
        self.disc(cx - int(s * 0.5), cy - int(s * 0.25), r, color)
        self.disc(cx + int(s * 0.5), cy - int(s * 0.25), r, color)
        self.poly([(cx - s, cy + int(s * 0.05)),
                   (cx + s, cy + int(s * 0.05)),
                   (cx, cy + int(s * 1.05))], color)

    def steam(self, x0, y0, x1, y1, x2, y2, x3, y3, color, alpha):
        """One wavy steam curl: cubic bezier, tapering, translucent."""
        steps = 40
        for s in range(steps + 1):
            t = s / float(steps)
            mt = 1.0 - t
            x = (mt ** 3 * x0 + 3 * mt * mt * t * x1 +
                 3 * mt * t * t * x2 + t ** 3 * x3)
            y = (mt ** 3 * y0 + 3 * mt * mt * t * y1 +
                 3 * mt * t * t * y2 + t ** 3 * y3)
            rad = max(int(7 - 4 * t), 2)
            self.blend_disc(int(x + 0.5), int(y + 0.5), rad, color, alpha)

    def vgradient(self, y0, y1, top, bottom):
        """Fill rows y0..y1-1 with a vertical colour gradient."""
        span = max(y1 - y0 - 1, 1)
        for y in range(y0, y1):
            t = (y - y0) / float(span)
            self.hspan(0, self.w, y, lerp_color(top, bottom, t))


# ------------------------------------------------------------------- scene --
def draw_background(cv):
    """Warm morning gradient, soft glow, gentle bokeh light."""
    cv.vgradient(0, 1024, BG_TOP, BG_BOTTOM)
    # Pale glow behind the robot so it pops from the background.
    # Many thin steps of low alpha: a smooth radial falloff with no
    # visible ring edges (a few big steps showed as concentric circles).
    for radius in (380, 340, 300, 260, 220, 180, 140, 100, 60):
        cv.blend_disc(512, 470, radius, GLOW, 0.045)
    # Soft bokeh dots in the upper corners.
    cv.blend_disc(120, 140, 58, BOKEH, 0.35)
    cv.blend_disc(905, 120, 70, BOKEH, 0.30)
    cv.blend_disc(185, 250, 30, BOKEH, 0.30)
    cv.blend_disc(845, 235, 34, BOKEH, 0.28)


def draw_table(cv):
    """Wooden table the robot stands on, with a soft contact shadow."""
    cv.vgradient(770, 1024, TABLE_TOP, TABLE_BOTTOM)
    cv.hspan(0, 1024, 770, TABLE_EDGE)
    cv.hspan(0, 1024, 771, TABLE_EDGE)
    cv.blend_ellipse(512, 788, 215, 24, SHADOW, 0.16)
    # Two coffee beans resting on the table.
    for bx, by in ((330, 880), (700, 900)):
        cv.ellipse(bx, by, 22, 15, BEAN)
        cv.line(bx - 12, by - 4, bx + 12, by + 4, 4, (150, 105, 70))


def draw_robot(cv):
    """The tiny robot buddy: antenna heart, round head, big eyes, smile,
    peach belly, little arms reaching forward to hold the coffee cup."""
    # Antenna with a little heart on top.
    cv.line(512, 300, 512, 252, 8, OUTLINE)
    cv.heart(512, 232, 17, HEART)

    # Head: tan outline, then cream, then the mint face screen.
    cv.rrect(387, 295, 637, 475, 60, OUTLINE)
    cv.rrect(392, 300, 632, 470, 55, BODY)
    cv.rrect(411, 321, 613, 453, 33, SCREEN_EDGE)
    cv.rrect(416, 326, 608, 448, 28, SCREEN)

    # Big round eyes with bright highlights.
    for ex in (468, 556):
        cv.disc(ex, 384, 24, INK)
        cv.disc(ex - 8, 376, 8, WHITE)
        cv.disc(ex + 8, 392, 4, WHITE)
    # Rosy cheeks and a happy smile.
    cv.blend_ellipse(436, 424, 15, 9, BLUSH, 0.85)
    cv.blend_ellipse(588, 424, 15, 9, BLUSH, 0.85)
    cv.arc(512, 402, 24, 25, 155, 6, INK)

    # Neck and body.
    cv.rrect(490, 462, 534, 492, 8, BODY)
    cv.rrect(405, 475, 619, 705, 55, OUTLINE)
    cv.rrect(410, 480, 614, 700, 50, BODY)
    # Peach belly panel with three little buttons.
    cv.rrect(452, 516, 572, 668, 30, BELLY)
    for i, col in enumerate((CUP, AMBER, SCREEN_EDGE)):
        cv.disc(482 + i * 30, 538, 9, col)

    # Little legs and round feet.
    cv.rrect(440, 690, 484, 748, 10, BODY)
    cv.rrect(540, 690, 584, 748, 10, BODY)
    cv.ellipse(462, 756, 36, 20, FEET)
    cv.ellipse(562, 756, 36, 20, FEET)

    # Arms reaching forward (outline, then inner) toward the cup.
    cv.line(416, 545, 458, 640, 38, OUTLINE)
    cv.line(608, 545, 586, 640, 38, OUTLINE)
    cv.line(416, 545, 458, 640, 28, BODY)
    cv.line(608, 545, 586, 640, 28, BODY)


def draw_cup(cv):
    """The coral mug, held with both hands: cream band, coffee surface,
    handle on the right, a little heart decal, and rising steam."""
    # Mug body: a gentle trapezoid, wider at the top.
    cv.poly([(462, 592), (562, 592), (552, 692), (472, 692)], CUP)
    # Cream band across the middle and a white heart decal.
    cv.poly([(464, 620), (560, 620), (556, 652), (468, 652)], CUP_BAND)
    cv.heart(512, 668, 11, WHITE)
    # Dark coffee surface at the top rim.
    cv.ellipse(512, 593, 48, 8, COFFEE)
    # Handle on the right side (outline, then inner).
    cv.arc(568, 642, 26, -75, 75, 16, OUTLINE)
    cv.arc(568, 642, 26, -75, 75, 10, CUP)
    # Little hands gripping the mug: left on the body, right on the handle.
    cv.disc(458, 640, 20, OUTLINE)
    cv.disc(458, 640, 15, BODY)
    cv.disc(588, 640, 20, OUTLINE)
    cv.disc(588, 640, 15, BODY)
    # Two curls of steam rising from the coffee.
    cv.steam(488, 590, 470, 560, 502, 535, 482, 498, WHITE, 0.55)
    cv.steam(536, 590, 556, 558, 524, 532, 546, 500, WHITE, 0.55)


def draw_hearts(cv):
    """Two small pink hearts floating beside the robot."""
    cv.heart(296, 392, 22, HEART)
    cv.heart(732, 360, 18, HEART)


def main():
    out_dir = os.environ.get("OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    cv = Canvas(W, H)
    draw_background(cv)
    draw_table(cv)
    draw_robot(cv)
    draw_cup(cv)
    draw_hearts(cv)
    path = os.path.join(out_dir, "entry.png")
    size = write_png(path, W, H, cv.px)
    print("wrote %s (%d bytes)" % (path, size))


if __name__ == "__main__":
    main()
