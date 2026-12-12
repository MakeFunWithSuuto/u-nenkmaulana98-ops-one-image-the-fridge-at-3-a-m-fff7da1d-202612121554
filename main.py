"""The Fridge at 3 A.M.: the cake pretends it never touched itself, the milk shines a torch on it.

Pure standard library: shapes are signed-distance functions rasterised into an RGB
buffer, then written out as a PNG with zlib. Output: /output/entry.png (1024x1024).
"""
import math
import os
import struct
import zlib

W = H = 1024
INK = (38, 24, 34)
buf = bytearray(W * H * 3)


# ---------------------------------------------------------------- shapes
def circle(cx, cy, r):
    return (lambda x, y: math.hypot(x - cx, y - cy) - r), (cx - r, cy - r, cx + r, cy + r)


def ellipse(cx, cy, rx, ry):
    m = min(rx, ry)
    return (lambda x, y: (math.hypot((x - cx) / rx, (y - cy) / ry) - 1) * m), (cx - rx, cy - ry, cx + rx, cy + ry)


def rbox(cx, cy, hw, hh, r=0):
    r = min(r, hw, hh)

    def f(x, y):
        qx = abs(x - cx) - hw + r
        qy = abs(y - cy) - hh + r
        return math.hypot(max(qx, 0), max(qy, 0)) + min(max(qx, qy), 0) - r

    return f, (cx - hw, cy - hh, cx + hw, cy + hh)


def capsule(ax, ay, bx, by, r):
    dx, dy = bx - ax, by - ay
    ll = dx * dx + dy * dy or 1

    def f(x, y):
        t = max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / ll))
        return math.hypot(x - ax - t * dx, y - ay - t * dy) - r

    return f, (min(ax, bx) - r, min(ay, by) - r, max(ax, bx) + r, max(ay, by) + r)


def poly(pts):
    area = sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts)))
    s = 1 if area > 0 else -1
    edges = []
    for i in range(len(pts)):
        (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % len(pts)]
        ln = math.hypot(x1 - x0, y1 - y0)
        edges.append((x0, y0, (x1 - x0) / ln, (y1 - y0) / ln))

    def f(x, y):
        return max(-s * (dx * (y - y0) - dy * (x - x0)) for x0, y0, dx, dy in edges)

    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return f, (min(xs), min(ys), max(xs), max(ys))


# ---------------------------------------------------------------- painting
def paint(shape, color, alpha=1.0, outline=0, src=None):
    f, (bx0, by0, bx1, by1) = shape
    if outline:
        paint((lambda x, y: f(x, y) - outline, (bx0 - outline, by0 - outline, bx1 + outline, by1 + outline)), INK, alpha)
    x0, y0 = max(0, int(bx0) - 1), max(0, int(by0) - 1)
    x1, y1 = min(W, int(bx1) + 2), min(H, int(by1) + 2)
    fn = color if callable(color) else None
    for y in range(y0, y1):
        row = y * W
        for x in range(x0, x1):
            d = f(x + 0.5, y + 0.5)
            if d >= 0.5:
                continue
            cov = 1.0 if d <= -0.5 else 0.5 - d
            i = (row + x) * 3
            if src is not None:
                r, g, b, a = src[i], src[i + 1], src[i + 2], cov
            elif fn:
                r, g, b, a = fn(x, y)
                a *= cov
            else:
                r, g, b = color
                a = cov
            a *= alpha
            buf[i] = int(buf[i] + (r - buf[i]) * a)
            buf[i + 1] = int(buf[i + 1] + (g - buf[i + 1]) * a)
            buf[i + 2] = int(buf[i + 2] + (b - buf[i + 2]) * a)


def eye(cx, cy, r, dx, dy):
    paint(circle(cx, cy, r), (250, 250, 252), outline=3)
    paint(circle(cx + dx, cy + dy, r * 0.52), (24, 18, 26))
    paint(circle(cx + dx - r * 0.18, cy + dy - r * 0.2, r * 0.17), (255, 255, 255))


def background():
    dark, light = (9, 20, 34), (150, 186, 206)
    gx, gy = 512, 20
    for y in range(H):
        for x in range(W):
            d = math.hypot((x - gx) * 0.8, y - gy)
            k = max(0.0, 1 - d / 1150) ** 1.7
            glow = math.exp(-d / 120) * 0.55
            side = 1.0 - 0.55 * max(0.0, (abs(x - 512) - 380) / 132)
            i = (y * W + x) * 3
            for c in range(3):
                v = (dark[c] + (light[c] - dark[c]) * k) * side + 255 * glow
                buf[i + c] = 255 if v > 255 else int(v)


# ---------------------------------------------------------------- scene
def shelf(y):
    paint(rbox(512, y + 16, 470, 10, 6), (0, 0, 0), 0.30)
    paint(rbox(512, y, 470, 7, 5), (140, 205, 220), 0.85, outline=2)
    paint(rbox(512, y - 3, 462, 1.5, 1), (230, 250, 255), 0.9)


def seven_seg(x, y, digit):
    seg = {0: "abcdef", 3: "abcdg"}[digit]
    boxes = {"a": (x + 3, y, 14, 4), "g": (x + 3, y + 18, 14, 4), "d": (x + 3, y + 36, 14, 4),
             "f": (x, y + 3, 4, 15), "b": (x + 16, y + 3, 4, 15), "e": (x, y + 21, 4, 15), "c": (x + 16, y + 21, 4, 15)}
    for s in seg:
        bx, by, bw, bh = boxes[s]
        paint(rbox(bx + bw / 2, by + bh / 2, bw / 2, bh / 2, 1), (255, 60, 50))


def clock():
    paint(rbox(870, 72, 78, 36, 6), (14, 16, 20), outline=3)
    seven_seg(826, 52, 3)
    paint(circle(860, 62, 3), (255, 60, 50))
    paint(circle(860, 82, 3), (255, 60, 50))
    seven_seg(870, 52, 0)
    seven_seg(898, 52, 0)


def bulb():
    paint(rbox(512, 14, 62, 20, 8), (120, 128, 138), outline=3)
    paint(ellipse(512, 38, 30, 22), (255, 250, 225), outline=3)


def pickle_jar():
    paint(ellipse(222, 448, 78, 10), (0, 0, 0), 0.35)
    paint(rbox(222, 345, 72, 100, 16), (165, 215, 175), 0.8, outline=3)
    paint(rbox(222, 238, 62, 16, 5), (200, 190, 60), outline=3)
    for ox, h in ((-38, 62), (0, 70), (38, 58)):
        paint(capsule(222 + ox, 345 - h, 222 + ox, 345 + h, 17), (92, 142, 52), 0.9, outline=2)
    eye(196, 318, 17, 5, 9)
    eye(250, 318, 17, 5, 9)
    paint(ellipse(223, 368, 8, 11), (40, 18, 24), outline=2)
    paint(poly([(263, 296), (270, 316), (256, 316)]), (150, 205, 255))
    paint(circle(263, 322, 7), (150, 205, 255))


def leftovers():
    paint(ellipse(805, 448, 105, 10), (0, 0, 0), 0.35)
    paint(rbox(805, 392, 98, 53, 12), (200, 215, 225), 0.55, outline=3)
    for ox, oy in ((-50, 22), (-20, 28), (14, 24), (48, 20), (-34, 36), (30, 38)):
        paint(circle(805 + ox, 392 + oy, 17), (232, 150, 52), 0.95)
    paint(rbox(805, 335, 104, 14, 6), (60, 110, 200), outline=3)
    eye(776, 380, 14, -5, 8)
    eye(836, 380, 14, -5, 8)
    paint(capsule(793, 408, 819, 408, 3), INK)


def drawer():
    paint(rbox(512, 930, 450, 66, 14), (80, 160, 150), 0.45, outline=3)
    for cx, cy, r, col in ((250, 925, 44, (90, 170, 70)), (330, 940, 38, (110, 190, 80)),
                           (430, 925, 46, (80, 160, 64)), (760, 935, 40, (100, 180, 76))):
        paint(circle(cx, cy, r), col, 0.9, outline=2)
    eye(640, 925, 10, 0, -5)
    eye(676, 925, 10, 0, -5)


def cake():
    paint(ellipse(380, 772, 205, 22), (0, 0, 0), 0.35)
    paint(ellipse(380, 770, 200, 20), (242, 242, 250), outline=3)
    snap = bytes(buf)
    hidden_fork()
    paint(rbox(380, 690, 140, 78, 16), (238, 198, 138), outline=3)
    paint(rbox(380, 751, 140, 6, 0), (255, 248, 230))
    paint(rbox(380, 628, 146, 22, 14), (240, 130, 165), outline=3)
    for dx, ln in ((275, 38), (385, 34)):
        paint(capsule(dx, 640, dx, 640 + ln, 12), (240, 130, 165), outline=3)
    paint(rbox(380, 628, 140, 14, 10), (240, 130, 165))
    paint(rect(436, 590, 532, 676), None, src=snap)
    paint(rbox(444, 650, 8, 44, 0), (252, 226, 160), outline=2)
    paint(rbox(444, 616, 8, 11, 0), (240, 130, 165))
    paint(rbox(480, 683, 44, 7, 0), (252, 226, 160), outline=2)
    paint(circle(380, 596, 17), (200, 30, 50), outline=3)
    paint(circle(374, 590, 5), (255, 220, 220))
    paint(capsule(380, 580, 392, 560, 3), (80, 110, 40))
    ring = ellipse(380, 554, 40, 9)
    paint((lambda x, y: abs(ring[0](x, y)) - 3, ring[1]), (255, 214, 70))
    eye(330, 695, 18, -7, -9)
    eye(430, 695, 18, -7, -9)
    paint(ellipse(380, 733, 28, 14), (240, 130, 165))
    paint(ellipse(380, 731, 9, 11), (60, 24, 34), outline=2)
    for cx, cy in ((352, 742), (402, 744), (372, 750)):
        paint(circle(cx, cy, 3), (150, 100, 60))
    paint(poly([(494, 716), (501, 736), (487, 736)]), (150, 205, 255), outline=2)
    paint(circle(494, 742, 8), (150, 205, 255), outline=2)
    for cx, cy in ((570, 788), (592, 794), (616, 789), (545, 794)):
        paint(circle(cx, cy, 4), (205, 160, 100))


def hidden_fork():
    steel = (206, 208, 216)
    paint(capsule(262, 750, 198, 602, 6), steel, outline=2)
    for k in (-9, 0, 9):
        paint(capsule(198 + k * 0.6 + k * 0.1, 598 - 2 * abs(k) * 0.3, 190 + k * 1.5, 556, 3), steel, outline=1)
    paint(capsule(184, 566, 206, 558, 4), (240, 130, 165))


def rect(x0, y0, x1, y1):
    return rbox((x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2, 0)


def milk():
    paint(ellipse(710, 790, 96, 12), (0, 0, 0), 0.4)
    paint(poly([(648, 540), (772, 540), (752, 495), (668, 495)]), (232, 238, 246), outline=3)
    paint(rbox(710, 489, 44, 7, 3), (232, 238, 246), outline=3)
    paint(rbox(710, 665, 62, 125, 6), (244, 247, 252), outline=3)
    paint(rbox(740, 665, 32, 122, 0), (212, 222, 236), 0.6)
    paint(rbox(710, 722, 62, 44, 0), (70, 120, 200))
    for cx, cy, rx, ry in ((690, 714, 16, 11), (728, 732, 18, 12), (712, 750, 11, 8)):
        paint(ellipse(cx, cy, rx, ry), (28, 28, 40))
    eye(686, 596, 16, -7, 2)
    eye(734, 596, 16, -7, 2)
    paint(capsule(662, 566, 700, 580, 4), INK)
    paint(capsule(758, 566, 720, 580, 4), INK)
    paint(capsule(694, 632, 726, 628, 3), INK)
    paint(capsule(650, 668, 596, 652, 11), (244, 247, 252), outline=3)
    paint(capsule(596, 652, 566, 648, 14), (80, 84, 96), outline=3)
    paint(rbox(550, 648, 14, 24, 4), (255, 244, 190), outline=3)


def beam():
    sx, sy = 536, 648
    f, box = poly([(sx, sy - 6), (236, 548), (236, 786), (sx, sy + 6)])

    def col(x, y):
        t = max(0.0, min(1.0, (sx - x) / 300))
        return 255, 246, 196, 0.50 * (1 - t) ** 0.7 + 0.08

    paint((f, box), col)
    paint(ellipse(540, 648, 22, 30), (255, 250, 215), 0.9)


def main():
    background()
    shelf(452)
    shelf(796)
    bulb()
    clock()
    drawer()
    pickle_jar()
    leftovers()
    cake()
    milk()
    beam()
    write_png("/output/entry.png" if os.path.isdir("/output") else "entry.png")


def write_png(path):
    raw = bytearray()
    prev = bytes(W * 3)
    for y in range(H):
        row = bytes(buf[y * W * 3:(y + 1) * W * 3])
        raw.append(2)
        raw += bytes((a - b) & 255 for a, b in zip(row, prev))
        prev = row

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(png)


if __name__ == "__main__":
    main()
