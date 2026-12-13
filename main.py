#!/usr/bin/env python3
"""The cat is innocent. The blue paw says otherwise.

One flat, bold frame: a haloed orange cat sits up very properly,
eyes wide and looking away, while a tipped bucket of blue paint and
a trail of blue pawprints across the rug end at its one blue paw.

No imaging library: shapes are rasterised into a buffer at double
size, averaged down for smooth edges, and encoded as a PNG with
zlib and struct from the standard library. The result is written
to /output/entry.png at 1024x1024.
"""

import binascii
import math
import os
import shutil
import struct
import sys
import zlib

SIZE = 1024
SCALE = 2
INK = (43, 32, 38)
PAINT = (37, 84, 214)
PAINT_LIGHT = (63, 116, 242)


def blend(first, second, amount):
    """Linear colour blend, amount 0..1 from first to second."""
    return tuple(round(first[i] + (second[i] - first[i]) * amount)
                 for i in range(3))


class Raster:
    """Minimal RGB canvas: spans, ellipses, polygons, thick strokes."""

    def __init__(self, size):
        self.size = size
        self.pix = bytearray(size * size * 3)

    def span(self, y, x0, x1, colour):
        if not 0 <= y < self.size:
            return
        x0, x1 = max(0, x0), min(self.size - 1, x1)
        if x1 >= x0:
            start = (y * self.size + x0) * 3
            self.pix[start:start + (x1 - x0 + 1) * 3] = \
                bytes(colour) * (x1 - x0 + 1)

    def rect(self, x0, y0, x1, y1, colour):
        for y in range(int(y0), int(y1) + 1):
            self.span(y, int(x0), int(x1), colour)

    def ellipse(self, cx, cy, rx, ry, colour):
        for y in range(int(cy - ry), int(cy + ry) + 1):
            t = (y - cy) / ry
            if abs(t) <= 1:
                half = rx * math.sqrt(1 - t * t)
                self.span(y, int(cx - half), int(cx + half), colour)

    def tilted_ellipse(self, cx, cy, rx, ry, angle, colour):
        reach = int(max(rx, ry)) + 2
        cos_a, sin_a = math.cos(angle), math.sin(angle)
        for y in range(int(cy - reach), int(cy + reach) + 1):
            for x in range(int(cx - reach), int(cx + reach) + 1):
                dx, dy = x - cx, y - cy
                u = (dx * cos_a + dy * sin_a) / rx
                v = (-dx * sin_a + dy * cos_a) / ry
                if u * u + v * v <= 1:
                    self.span(y, x, x, colour)

    def polygon(self, points, colour):
        ys = [p[1] for p in points]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            hits = []
            for i, (x0, y0) in enumerate(points):
                x1, y1 = points[(i + 1) % len(points)]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    hits.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            hits.sort()
            for i in range(0, len(hits) - 1, 2):
                self.span(y, int(hits[i]), int(hits[i + 1]), colour)

    def stroke(self, x0, y0, x1, y1, width, colour):
        steps = max(2, int(math.hypot(x1 - x0, y1 - y0)))
        for i in range(steps + 1):
            t = i / steps
            self.ellipse(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t,
                         width / 2, width / 2, colour)

    def polyline(self, points, width, colour):
        for start, end in zip(points, points[1:]):
            self.stroke(start[0], start[1], end[0], end[1], width, colour)

    def halo_ring(self, cx, cy, rx, ry, width, colour, tilt=0.0):
        for degree in range(361):
            a = math.radians(degree)
            x = cx + rx * math.cos(a)
            y = cy + ry * math.sin(a) + tilt * math.cos(a)
            self.ellipse(x, y, width / 2, width / 2, colour)


def rimmed_ellipse(c, cx, cy, rx, ry, colour, rim=7):
    """An ellipse with the picture's dark outline drawn behind it."""
    c.ellipse(cx, cy, rx + rim, ry + rim, INK)
    c.ellipse(cx, cy, rx, ry, colour)


def paint_paw(c, cx, cy, size, angle, colour=PAINT):
    """A pad plus four toes, the whole print rotated by angle."""
    cos_a, sin_a = math.cos(angle), math.sin(angle)

    def place(dx, dy):
        return (cx + dx * cos_a - dy * sin_a,
                cy + dx * sin_a + dy * cos_a)

    x, y = place(0, size * 0.32)
    c.tilted_ellipse(x, y, size * 0.52, size * 0.42, angle, colour)
    for dx, dy in ((-0.62, -0.34), (-0.22, -0.58),
                   (0.22, -0.58), (0.62, -0.34)):
        x, y = place(dx * size, dy * size)
        c.tilted_ellipse(x, y, size * 0.20, size * 0.27, angle, colour)


def scaled(points):
    return [(x * SCALE, y * SCALE) for x, y in points]


def draw_room(c):
    s = SCALE
    for y in range(700 * s):
        c.span(y, 0, c.size - 1,
               blend((252, 238, 205), (244, 214, 166), y / (700 * s)))
    for gy in range(70, 680, 110):
        for gx in range(60 + (gy // 110 % 2) * 55, 1024, 110):
            c.ellipse(gx * s, gy * s, 7 * s, 7 * s, (238, 205, 155))
    # A crooked fish picture, already signed in blue.
    c.polygon(scaled([(96, 128), (344, 102), (362, 318), (114, 344)]), INK)
    c.polygon(scaled([(118, 148), (326, 124), (342, 298), (134, 322)]),
              (255, 250, 235))
    c.polygon(scaled([(168, 224), (238, 178), (300, 214),
                      (300, 252), (238, 282), (168, 244)]), (64, 145, 160))
    c.polygon(scaled([(168, 224), (140, 192), (146, 262), (168, 244)]),
              (64, 145, 160))
    c.ellipse(272 * s, 224 * s, 8 * s, 8 * s, (255, 250, 235))
    paint_paw(c, 306 * s, 282 * s, 30 * s, 0.5)
    # Floor, skirting, and the rug the evidence crosses.
    c.rect(0, 700 * s, c.size - 1, c.size - 1, (176, 118, 74))
    for y in (760, 828, 896, 964):
        c.rect(0, y * s, c.size - 1, (y + 5) * s, (148, 96, 58))
    for x in (180, 470, 760):
        c.rect(x * s, 700 * s, (x + 5) * s, 1024 * s, (156, 103, 63))
    c.rect(0, 678 * s, c.size - 1, 704 * s, (255, 246, 226))
    c.rect(0, 700 * s, c.size - 1, 706 * s, INK)
    c.ellipse(690 * s, 918 * s, 330 * s, 92 * s, INK)
    c.ellipse(690 * s, 918 * s, 322 * s, 85 * s, (196, 74, 74))
    c.ellipse(690 * s, 918 * s, 272 * s, 64 * s, (222, 120, 104))
    c.ellipse(690 * s, 918 * s, 222 * s, 45 * s, (196, 74, 74))


def draw_bucket_and_spill(c):
    s = SCALE
    c.ellipse(300 * s, 902 * s, 245 * s, 48 * s, (146, 94, 57))
    # Rounded spill: overlapping ellipses instead of a hard polygon.
    for cx, cy, rx, ry in ((330, 856, 150, 66), (262, 838, 84, 48),
                           (420, 862, 74, 44), (344, 896, 110, 40)):
        c.ellipse(cx * s, cy * s, rx * s, ry * s, PAINT)
    c.ellipse(340 * s, 852 * s, 118 * s, 52 * s, PAINT_LIGHT)
    c.ellipse(292 * s, 836 * s, 58 * s, 24 * s, (122, 164, 255))
    for x, y, r in ((500, 812, 13), (196, 946, 12), (452, 940, 9)):
        c.ellipse(x * s, y * s, r * s, r * 0.7 * s, PAINT)
    # Bucket on its side, mouth toward the cat.
    c.polygon(scaled([(118, 724), (252, 700), (252, 884), (118, 862)]), INK)
    c.polygon(scaled([(128, 734), (244, 712), (244, 872), (128, 852)]),
              (205, 211, 218))
    c.polygon(scaled([(128, 782), (244, 764), (244, 822), (128, 838)]), PAINT)
    c.ellipse(150 * s, 793 * s, 30 * s, 62 * s, (168, 176, 186))
    c.ellipse(252 * s, 792 * s, 44 * s, 94 * s, INK)
    c.ellipse(252 * s, 792 * s, 36 * s, 86 * s, (226, 232, 238))
    c.ellipse(258 * s, 792 * s, 28 * s, 74 * s, (24, 58, 168))
    c.ellipse(266 * s, 760 * s, 12 * s, 30 * s, PAINT_LIGHT)
    handle = [(152, 722), (178, 664), (226, 632), (278, 640), (314, 706)]
    c.polyline(scaled(handle), 11 * s, (120, 128, 138))


def draw_trail(c):
    """Foreground pawprints, drawn last so nothing hides the clue.

    They cross the rug and stop at the cat's blue paw; the toes
    point the way the culprit walked, toward the cat.
    """
    s = SCALE
    steps = [(452, 952, 1.0), (538, 980, 1.2), (612, 958, 1.0)]
    for x, y, angle in steps:
        paint_paw(c, x * s, y * s, 29 * s, angle)


def draw_body(c):
    s = SCALE
    fur, dark_fur, cream = (240, 145, 52), (205, 104, 34), (255, 238, 205)
    cx = 735
    c.ellipse(cx * s, 938 * s, 218 * s, 42 * s, (158, 58, 58))
    # Tail curled neatly at the side, cream tip, nothing to hide.
    tail = [(872, 806), (922, 872), (918, 934), (862, 960)]
    c.polyline(scaled(tail), 58 * s, INK)
    c.polyline(scaled(tail), 44 * s, fur)
    for x, y in ((906, 862), (904, 922), (852, 954)):
        c.stroke((x - 18) * s, (y - 14) * s, (x + 14) * s, (y + 16) * s,
                 13 * s, dark_fur)
    c.ellipse(858 * s, 960 * s, 26 * s, 20 * s, cream)
    rimmed_ellipse(c, 596 * s, 842 * s, 92 * s, 118 * s, fur)
    rimmed_ellipse(c, 874 * s, 842 * s, 92 * s, 118 * s, fur)
    rimmed_ellipse(c, cx * s, 706 * s, 178 * s, 238 * s, fur)
    c.ellipse(cx * s, 742 * s, 104 * s, 168 * s, cream)
    for x, y, tilt in ((592, 640, 30), (584, 724, 34),
                       (878, 640, -30), (886, 724, -34)):
        c.stroke(x * s, y * s, (x + tilt) * s, (y + 42) * s, 16 * s, dark_fur)
    # Front legs together, very properly. The left paw is blue.
    for leg_x, paw in ((668, PAINT), (802, cream)):
        rimmed_ellipse(c, leg_x * s, 820 * s, 44 * s, 118 * s, fur)
        rimmed_ellipse(c, leg_x * s, 932 * s, 54 * s, 34 * s, paw, rim=6)
        for toe in (-24, 0, 24):
            c.stroke((leg_x + toe) * s, 916 * s, (leg_x + toe) * s, 938 * s,
                     6 * s, INK)


def draw_face(c):
    s = SCALE
    fur, dark_fur, cream = (240, 145, 52), (205, 104, 34), (255, 238, 205)
    cx = 735
    for ear in ([(612, 356), (588, 196), (706, 282)],
                [(858, 356), (882, 196), (764, 282)]):
        c.polygon(scaled(ear), INK)
    for ear in ([(622, 340), (606, 226), (692, 290)],
                [(848, 340), (864, 226), (778, 290)]):
        c.polygon(scaled(ear), fur)
    for ear in ([(634, 322), (626, 258), (674, 296)],
                [(836, 322), (844, 258), (796, 296)]):
        c.polygon(scaled(ear), (244, 164, 164))
    rimmed_ellipse(c, cx * s, 430 * s, 172 * s, 158 * s, fur)
    for x in (678, 735, 792):
        c.stroke(x * s, 292 * s, x * s, 340 * s, 17 * s, dark_fur)
    for x, tilt in ((592, 44), (878, -44)):
        c.stroke(x * s, 452 * s, (x + tilt) * s, 478 * s, 15 * s, dark_fur)
    c.ellipse(cx * s, 512 * s, 96 * s, 62 * s, cream)
    c.polygon(scaled([(712, 486), (758, 486), (735, 512)]), (219, 92, 110))
    # A small, composed mouth: two soft curves, no zigzag.
    c.polyline(scaled([(735, 512), (733, 526), (716, 536), (700, 528)]),
               7 * s, INK)
    c.polyline(scaled([(733, 526), (754, 536), (770, 528)]), 7 * s, INK)
    # Wide eyes looking up and away under calm, raised brows.
    for eye_x in (664, 806):
        rimmed_ellipse(c, eye_x * s, 428 * s, 42 * s, 52 * s,
                       (255, 255, 255), rim=6)
        c.ellipse((eye_x - 14) * s, 406 * s, 20 * s, 27 * s, INK)
        c.ellipse((eye_x - 20) * s, 396 * s, 7 * s, 9 * s, (255, 255, 255))
        brow = [(eye_x - 42, 354), (eye_x - 24, 342), (eye_x, 338),
                (eye_x + 24, 342), (eye_x + 44, 352)]
        c.polyline(scaled(brow), 9 * s, INK)
    c.ellipse(614 * s, 506 * s, 34 * s, 18 * s, (248, 178, 150))
    c.ellipse(856 * s, 506 * s, 34 * s, 18 * s, (248, 178, 150))
    for side in (-1, 1):
        for dy in (-18, 4, 26):
            c.stroke((cx + side * 72) * s, (500 + dy) * s,
                     (cx + side * 196) * s, (486 + dy * 2) * s, 6 * s, INK)
    # One blue bead of paint on a whisker, for the prosecution.
    c.ellipse(600 * s, 478 * s, 10 * s, 10 * s, PAINT)
    # The halo, floating a little crooked.
    c.halo_ring(cx * s, 176 * s, 104 * s, 30 * s, 17 * s, INK, tilt=16 * s)
    c.halo_ring(cx * s, 176 * s, 104 * s, 30 * s, 11 * s,
                (250, 196, 64), tilt=16 * s)


def render():
    canvas = Raster(SIZE * SCALE)
    draw_room(canvas)
    draw_bucket_and_spill(canvas)
    draw_body(canvas)
    draw_face(canvas)
    draw_trail(canvas)
    # Average each 2x2 block down to the final 1024x1024.
    out = bytearray(SIZE * SIZE * 3)
    for y in range(SIZE):
        for x in range(SIZE):
            base = ((2 * y) * canvas.size + 2 * x) * 3
            step = canvas.size * 3
            for ch in range(3):
                total = (canvas.pix[base + ch] + canvas.pix[base + 3 + ch]
                         + canvas.pix[base + step + ch]
                         + canvas.pix[base + step + 3 + ch])
                out[(y * SIZE + x) * 3 + ch] = total // 4
    return bytes(out)


def encode_png(pixels):
    raw = b"".join(b"\x00" + pixels[y * SIZE * 3:(y + 1) * SIZE * 3]
                   for y in range(SIZE))

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", binascii.crc32(kind + data) & 0xFFFFFFFF))

    header = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def pick_output_dir():
    if len(sys.argv) > 1:
        return sys.argv[1]
    if os.environ.get("OUTPUT_DIR"):
        return os.environ["OUTPUT_DIR"]
    return "/output" if os.path.isdir("/output") else "output"


def main():
    folder = pick_output_dir()
    os.makedirs(folder, exist_ok=True)
    # Empty the folder's contents only; it may itself be a mount point.
    for name in os.listdir(folder):
        path = os.path.join(folder, name)
        if os.path.isdir(path) and not os.path.islink(path):
            shutil.rmtree(path)
        else:
            os.unlink(path)
    staging = os.path.join(folder, ".entry.png.tmp")
    with open(staging, "wb") as fh:
        fh.write(encode_png(render()))
    os.chmod(staging, 0o644)
    os.replace(staging, os.path.join(folder, "entry.png"))


if __name__ == "__main__":
    main()
