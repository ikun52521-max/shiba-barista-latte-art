"""Draw a focused Shiba barista pouring latte art to /output/entry.png.

Standard library only: shapes are painted into an RGB buffer
(ellipses, polygons, thick strokes, a small 5x7 bitmap font) and
encoded as a PNG with zlib. The scene: a Shiba in a teal apron
behind a cafe counter, eyes locked on the cup, pouring a thin
stream of milk from a steel pitcher into a heart of latte art,
under a sign that reads ONE LATTE, VERY SERIOUS.
"""

import math
import os
import struct
import zlib

W = H = 1024
buf = bytearray(W * H * 3)

# Palette
CREAM = (255, 243, 222)
WALL_TOP = (250, 226, 196)
WALL_BOT = (244, 196, 160)
WOOD = (146, 94, 58)
WOOD_DARK = (110, 68, 40)
ORANGE = (222, 138, 62)
ORANGE_DARK = (196, 108, 42)
FUR_CREAM = (255, 238, 210)
PINK = (244, 160, 150)
DARK = (52, 36, 28)
TEAL = (38, 128, 128)
TEAL_DARK = (28, 100, 104)
STEEL = (196, 204, 212)
STEEL_DARK = (140, 150, 162)
WHITE = (255, 252, 246)
COFFEE = (122, 72, 38)
MILK = (255, 246, 226)
BOARD = (52, 74, 64)
GOLD = (232, 176, 76)
SKY = (178, 216, 232)


def px(x, y, color):
    x, y = int(x), int(y)
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        buf[i:i + 3] = bytes(color)


def rect(x0, y0, x1, y1, color):
    x0, x1 = max(0, int(x0)), min(W, int(x1))
    for y in range(max(0, int(y0)), min(H, int(y1))):
        row = y * W * 3
        for x in range(x0, x1):
            i = row + x * 3
            buf[i:i + 3] = bytes(color)


def ellipse(cx, cy, rx, ry, color):
    for y in range(int(cy - ry), int(cy + ry) + 1):
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        rect(cx - dx, y, cx + dx + 1, y + 1, color)


def circle(cx, cy, r, color):
    ellipse(cx, cy, r, r, color)


def ring(cx, cy, rx, ry, width, color):
    steps = max(24, int(2 * math.pi * max(rx, ry)))
    for s in range(steps + 1):
        a = 2 * math.pi * s / steps
        circle(cx + rx * math.cos(a), cy + ry * math.sin(a), width / 2, color)


def polygon(points, color):
    ys = [p[1] for p in points]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        for i in range(len(points)):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % len(points)]
            if (y1 <= y < y2) or (y2 <= y < y1):
                nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            rect(nodes[i], y, nodes[i + 1] + 1, y + 1, color)


def stroke(points, width, color):
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        dist = max(1, int(math.hypot(x2 - x1, y2 - y1)))
        for s in range(dist + 1):
            t = s / dist
            circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, width / 2, color)


def curve(p0, p1, p2, width, color):
    pts = []
    for s in range(41):
        t = s / 40
        x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
        y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
        pts.append((x, y))
    stroke(pts, width, color)


# 5x7 bitmap font for the letters the signage needs.
FONT = {
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "C": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    "Z": ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    ",": ["00000", "00000", "00000", "00000", "00110", "00010", "00100"],
    ".": ["00000", "00000", "00000", "00000", "00000", "00110", "00110"],
    " ": ["00000"] * 7,
}


def text(x, y, s, scale, color):
    cx = x
    for ch in s.upper():
        glyph = FONT.get(ch, FONT[" "])
        for row, line in enumerate(glyph):
            for col, bit in enumerate(line):
                if bit == "1":
                    rect(cx + col * scale, y + row * scale,
                         cx + (col + 1) * scale, y + (row + 1) * scale, color)
        cx += 6 * scale
    return cx - x


def text_centered(cx, y, s, scale, color):
    width = len(s) * 6 * scale - scale
    text(cx - width / 2, y, s, scale, color)


def wall_gradient():
    """Warm plaster wall, lighter at the top."""
    for y in range(H):
        t = y / H
        shade = tuple(int(WALL_TOP[i] + (WALL_BOT[i] - WALL_TOP[i]) * t)
                      for i in range(3))
        rect(0, y, W, y + 1, shade)


def arched_window():
    """Morning window with sun, clouds and a wooden frame."""
    ellipse(195, 210, 135, 130, SKY)
    rect(60, 210, 330, 480, SKY)
    circle(255, 165, 42, GOLD)
    ellipse(140, 300, 90, 34, WHITE)
    ellipse(250, 380, 100, 36, WHITE)
    rect(188, 85, 202, 480, WOOD_DARK)
    rect(60, 300, 330, 314, WOOD_DARK)
    arch = [(195 + 135 * math.cos(math.pi + math.pi * s / 40),
             210 + 130 * math.sin(math.pi + math.pi * s / 40))
            for s in range(41)]
    stroke(arch, 14, WOOD_DARK)
    rect(52, 210, 66, 488, WOOD_DARK)
    rect(324, 210, 338, 488, WOOD_DARK)
    rect(52, 474, 338, 490, WOOD_DARK)
    # A small potted plant on the sill.
    polygon([(118, 474), (172, 474), (162, 428), (128, 428)], (176, 92, 60))
    for dx, dy in ((-26, -34), (0, -48), (26, -34), (-12, -22), (14, -24)):
        ellipse(145 + dx, 428 + dy, 17, 26, (86, 142, 84))


def menu_board():
    """Chalk menu: one drink, one size, no arguments."""
    rect(692, 72, 976, 338, WOOD_DARK)
    rect(708, 88, 960, 322, BOARD)
    text_centered(834, 118, "SHIBA CAFE", 4, CREAM)
    rect(748, 168, 920, 174, GOLD)
    text_centered(834, 196, "LATTE", 4, CREAM)
    text_centered(834, 246, "ONE SIZE", 3, GOLD)
    # Chalk paw print in the corner of the board.
    ellipse(924, 292, 13, 10, CREAM)
    for dx in (-16, 0, 16):
        circle(924 + dx, 274, 6, CREAM)


def shelf_and_lamps():
    """Cups on a shelf under the menu, lamps over the counter."""
    rect(700, 392, 968, 406, WOOD_DARK)
    for x in (736, 806, 876):
        polygon([(x, 392), (x + 44, 392), (x + 38, 356), (x + 6, 356)],
                WHITE)
        ring(x + 50, 374, 11, 13, 6, WHITE)
    for x in (430, 610):
        rect(x - 3, 0, x + 3, 78, DARK)
        polygon([(x - 52, 128), (x + 52, 128), (x + 26, 76), (x - 26, 76)],
                TEAL_DARK)
        circle(x, 140, 20, GOLD)
    # Paper bunting strung between the lamps.
    flags = [TEAL, GOLD, PINK, TEAL, GOLD]
    for i, color in enumerate(flags):
        x = 452 + i * 34
        y = 66 + 10 * math.sin(i / 4 * math.pi)
        polygon([(x, y), (x + 28, y), (x + 14, y + 34)], color)


def background():
    wall_gradient()
    arched_window()
    menu_board()
    shelf_and_lamps()


def counter():
    """Wooden counter front with a polished top edge."""
    rect(0, 756, W, 800, WOOD_DARK)
    rect(0, 800, W, H, WOOD)
    for x in range(40, W, 128):
        rect(x, 812, x + 6, H, WOOD_DARK)
    rect(0, 756, W, 768, (196, 140, 92))
    # Grain streaks along the counter top.
    for x, length in ((90, 150), (330, 190), (600, 130), (820, 170)):
        rect(x, 782, x + length, 787, (120, 78, 46))
    # Brass foot rail near the floor.
    rect(0, 996, W, 1006, GOLD)
    for x in range(64, W, 192):
        rect(x, 986, x + 10, 1014, WOOD_DARK)


def shiba():
    # Curled tail behind the body.
    ring(648, 640, 66, 88, 44, ORANGE)
    ring(648, 640, 34, 52, 30, FUR_CREAM)
    # Ears behind the head.
    polygon([(252, 300), (292, 92), (404, 210)], ORANGE_DARK)
    polygon([(608, 300), (568, 92), (456, 210)], ORANGE_DARK)
    polygon([(288, 268), (310, 140), (372, 212)], PINK)
    polygon([(572, 268), (550, 140), (488, 212)], PINK)
    # Body and belly.
    ellipse(430, 720, 238, 262, ORANGE)
    ellipse(430, 780, 156, 196, FUR_CREAM)
    # Apron with straps and a pocket.
    polygon([(322, 640), (538, 640), (576, 960), (284, 960)], TEAL)
    stroke([(348, 648), (386, 560)], 26, TEAL_DARK)
    stroke([(512, 648), (474, 560)], 26, TEAL_DARK)
    rect(322, 632, 538, 664, TEAL_DARK)
    rect(378, 800, 482, 892, TEAL_DARK)
    rect(390, 812, 470, 880, TEAL)
    circle(430, 846, 17, GOLD)
    # Head, cheeks, muzzle.
    ellipse(430, 386, 242, 212, ORANGE)
    ellipse(322, 452, 104, 92, FUR_CREAM)
    ellipse(538, 452, 104, 92, FUR_CREAM)
    ellipse(430, 478, 132, 88, FUR_CREAM)
    ellipse(430, 442, 40, 27, DARK)
    ellipse(416, 432, 13, 8, (120, 96, 84))
    curve((430, 468), (430, 492), (404, 500), 7, DARK)
    curve((430, 468), (430, 492), (456, 500), 7, DARK)
    # Focused eyes looking down toward the cup, brows set.
    stroke([(300, 316), (372, 338)], 15, ORANGE_DARK)
    stroke([(560, 316), (488, 338)], 15, ORANGE_DARK)
    ellipse(342, 376, 27, 36, DARK)
    ellipse(518, 376, 27, 36, DARK)
    circle(352, 390, 9, WHITE)
    circle(528, 390, 9, WHITE)
    ellipse(268, 452, 34, 20, PINK)
    ellipse(592, 452, 34, 20, PINK)
    # Barista headband with a knot, worn like a head chef.
    band = [(430 + 226 * math.cos(math.pi + math.pi * s / 40),
             386 + 196 * math.sin(math.pi + math.pi * s / 40))
            for s in range(41)]
    stroke(band, 34, TEAL)
    circle(612, 252, 24, TEAL_DARK)
    polygon([(612, 252), (664, 216), (658, 268)], TEAL)
    polygon([(612, 252), (656, 292), (622, 300)], TEAL_DARK)
    # Gold name tag pinned to the apron strap.
    rect(492, 586, 548, 616, GOLD)
    circle(520, 601, 9, TEAL_DARK)
    # Arms reaching to the pitcher: one on the handle, one beneath.
    stroke([(586, 680), (676, 640), (742, 618)], 74, ORANGE)
    stroke([(560, 800), (660, 740), (724, 700)], 70, ORANGE)
    ellipse(748, 616, 42, 34, FUR_CREAM)
    ellipse(730, 702, 44, 34, FUR_CREAM)


def pitcher_and_cup():
    # Steel pitcher, tilted, spout toward the cup.
    polygon([(700, 566), (838, 540), (856, 692), (722, 716)], STEEL)
    polygon([(700, 566), (838, 540), (844, 596), (706, 620)], STEEL_DARK)
    polygon([(700, 566), (652, 596), (706, 620)], STEEL_DARK)
    ring(862, 618, 40, 58, 17, STEEL_DARK)
    ellipse(769, 553, 70, 16, MILK)
    # Cream paws gripping the pitcher, drawn over the steel.
    ellipse(838, 612, 34, 44, FUR_CREAM)
    ellipse(726, 706, 46, 30, FUR_CREAM)
    stroke([(820, 588), (820, 636)], 6, ORANGE_DARK)
    stroke([(842, 584), (842, 640)], 6, ORANGE_DARK)
    # The pour: one thin, steady stream.
    curve((664, 600), (712, 700), (764, 806), 9, MILK)
    # Cup, coffee, heart latte art, saucer.
    ellipse(770, 918, 150, 26, STEEL)
    ellipse(770, 910, 132, 22, WHITE)
    polygon([(668, 800), (872, 800), (838, 908), (702, 908)], WHITE)
    ring(884, 848, 38, 42, 16, WHITE)
    ellipse(770, 800, 100, 24, COFFEE)
    circle(744, 794, 21, MILK)
    circle(796, 794, 21, MILK)
    polygon([(726, 798), (814, 798), (770, 840)], MILK)
    # Measuring marks etched down the pitcher's side.
    for i, y in enumerate((628, 652, 676)):
        rect(742, y, 742 + 26 - 6 * i, y + 5, STEEL_DARK)
    # Teal stripe and a tiny paw print on the cup.
    polygon([(682, 856), (858, 856), (850, 884), (690, 884)], TEAL)
    ellipse(770, 838, 15, 11, TEAL_DARK)
    for dx in (-19, 0, 19):
        circle(770 + dx, 820, 7, TEAL_DARK)
    # A spoon resting on the saucer.
    stroke([(852, 924), (928, 900)], 9, STEEL_DARK)
    ellipse(938, 898, 17, 11, STEEL)
    # Steam curls rising off the fresh latte.
    for x, phase in ((716, 0), (770, 2), (824, 4)):
        pts = [(x + 13 * math.sin(phase + s / 7), 762 - s * 2.2)
               for s in range(20)]
        stroke(pts, 8, (255, 250, 240))


def counter_sign():
    """The house rule, framed and hung on the counter front."""
    rect(64, 862, 452, 982, WOOD_DARK)
    rect(78, 876, 438, 968, CREAM)
    text_centered(258, 892, "ONE LATTE,", 4, DARK)
    text_centered(258, 932, "VERY SERIOUS.", 4, TEAL_DARK)
    for x, y in ((92, 890), (424, 890), (92, 954), (424, 954)):
        circle(x, y, 6, GOLD)


def scattered_beans():
    """A few beans escaped onto the counter during the rush."""
    spots = [(520, 940), (586, 972), (640, 936), (946, 952), (486, 986)]
    for x, y in spots:
        ellipse(x, y, 20, 14, COFFEE)
        curve((x - 14, y), (x, y - 6), (x + 14, y), 4, DARK)
        ellipse(x - 6, y - 5, 6, 3, (160, 104, 62))


def sign_and_beans():
    counter_sign()
    scattered_beans()


def png_chunk(kind, data):
    """One PNG chunk: length, kind, data, CRC."""
    return (struct.pack(">I", len(data)) + kind + data
            + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))


def write_png(path):
    """Encode the RGB buffer as a truecolour PNG, filter none."""
    scanlines = []
    for y in range(H):
        row = bytes(buf[y * W * 3:(y + 1) * W * 3])
        scanlines.append(b"\x00" + row)
    header = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    payload = zlib.compress(b"".join(scanlines), 9)
    png = (b"\x89PNG\r\n\x1a\n"
           + png_chunk(b"IHDR", header)
           + png_chunk(b"IDAT", payload)
           + png_chunk(b"IEND", b""))
    with open(path, "wb") as handle:
        handle.write(png)
    return len(png)


def main() -> None:
    background()
    shiba()
    counter()
    pitcher_and_cup()
    sign_and_beans()
    out_dir = os.environ.get("OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    size = write_png(path)
    os.chmod(path, 0o644)
    if size > 1024 * 1024:
        raise ValueError(f"entry.png is {size} bytes, over the 1 MiB gate")
    print(f"wrote {W}x{H} PNG, {size} bytes, to {path}")


if __name__ == "__main__":
    main()
