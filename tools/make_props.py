# Asteroid Frontier: code-drawn props for the maps (multi-tile pictures: homes, buildings, trees, machines).
# Uses the same palette and helpers as make_art.py, so everything matches.
#
#   python tools/make_props.py [art_dir]        (default assets/art)
#
# Writes assets/art/props/<id>.png (and <id>_over.png where a prop has a part drawn over the player)
# and assets/art/backdrops/psyche_township.png and luna_spaceport.png. ART_GUIDE.md says how props are placed.
# The Shipyard has its own: make_plaza.py (the plaza) and make_high_bay.py (the dry docks below).

import math
import os
import random
import sys

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_art as A                                                       # noqa: E402
from make_art import (BRASS, ROCK, STEEL, hline, outline, px, ramp, rect,  # noqa: E402
                      rgba, shade, shaded_box, speckle, vline)

T = 32
WOOD = (150, 66, 83)
LIT, LIT_TOP = (255, 211, 120), (255, 238, 180)
PALE = [(60, 163, 112), (143, 222, 93), (143, 222, 93), (207, 255, 112), (255, 255, 235)]
FACE = shade(ROCK, 0.8)
CUT = shade(ROCK, 0.45)


def canvas(w, h):
    return Image.new("RGBA", (w, h), (0, 0, 0, 0))


# ---------------------------------------------------------------- pieces

def boulder(img, rng, x0, y0, x1, y1, face_top, base=ROCK):
    """A fallen metal boulder: a rounded top you see from above, and a front face carved flat."""
    d, m, l = ramp(base)
    cx, rx = (x0 + x1) / 2, (x1 - x0) / 2
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            u = (x - cx) / rx
            if abs(u) >= 1:
                continue
            top = face_top - int((face_top - y0) * (1 - u * u) ** .5)
            if y < top:
                continue
            if y < face_top:
                c = l if y < top + 2 else m
                if u > .55:
                    c = shade(base, .85)
            else:
                c = FACE if abs(u) < .9 else shade(base, .5)
            px(img, x, y, c)
    speckle_in(img, rng, x0, y0, x1, face_top - 1, [l, d, shade(base, 1.1)], (x1 - x0) * 2)
    speckle_in(img, rng, x0, face_top, x1, y1, [shade(base, .5), shade(base, .72)], (x1 - x0) * 3)
    hline(img, x0 + 3, x1 - 3, face_top, shade(base, 1.2))                     # the carved lip
    for x in range(x0 + 6, x1 - 4, 11):                                        # chisel marks
        vline(img, x, face_top + 2, y1 - 2, shade(base, .5))


def speckle_in(img, rng, x0, y0, x1, y1, colors, count):
    """Speckle, but only on pixels already painted."""
    for _ in range(count):
        x, y = rng.randint(x0, x1), rng.randint(y0, y1)
        if 0 <= x < img.width and 0 <= y < img.height and img.getpixel((x, y))[3]:
            img.putpixel((x, y), rgba(rng.choice(colors)))


def door(img, x, y_bottom, w=30, h=48, wood=WOOD, arch=True, lamp=True):
    """A door at human height (people are 44 tall), cut into rock."""
    y0 = y_bottom - h
    rect(img, x - 2, y0 - 2, x + w + 1, y_bottom, CUT)
    shaded_box(img, x, y0 + (6 if arch else 0), x + w - 1, y_bottom, wood)
    if arch:
        rect(img, x + 4, y0, x + w - 5, y0 + 5, wood)
        rect(img, x + 7, y0 + 2, x + w - 8, y0 + 4, LIT)                       # fanlight
    for yy in range(y0 + 14, y_bottom - 3, 8):
        hline(img, x + 2, x + w - 3, yy, shade(wood, .75))
    px(img, x + w - 6, y0 + 30, BRASS); px(img, x + w - 6, y0 + 29, shade(BRASS, 1.3))
    if lamp:
        rect(img, x + w + 3, y0 + 8, x + w + 5, y0 + 11, LIT_TOP); px(img, x + w + 4, y0 + 7, BRASS)
    rect(img, x - 3, y_bottom + 1, x + w + 2, y_bottom + 2, shade(ROCK, 1.1))  # a worn step


def window(img, x, y, w=22, h=18, round_top=False, box=True):
    rect(img, x - 2, y - 2, x + w + 1, y + h + 1, CUT)
    rect(img, x, y, x + w - 1, y + h - 1, LIT)
    rect(img, x, y, x + w - 1, y + 2, LIT_TOP)
    if round_top:
        for i in range(3):
            px(img, x + i, y + 2 - i, CUT); px(img, x + w - 1 - i, y + 2 - i, CUT)
    vline(img, x + w // 2, y, y + h - 1, CUT); hline(img, x, x + w - 1, y + h // 2, CUT)
    if box:
        shaded_box(img, x - 2, y + h, x + w + 1, y + h + 4, (110, 84, 64))
        for xx in range(x, x + w, 3):
            px(img, xx, y + h - 1, PALE[1]); px(img, xx + 1, y + h - 2, PALE[3])


def garden(img, rng, x0, x1, y, height=10):
    """A rooftop garden: pale stringy plants in carved troughs."""
    rect(img, x0, y, x1, y + 3, (110, 84, 64)); hline(img, x0, x1, y, (150, 110, 80))
    for x in range(x0 + 2, x1 - 1, 3):
        top = y - rng.randint(height // 2, height)
        for t in range(top, y):
            px(img, x + (t * 7 + x) % 3 - 1, t, rng.choice(PALE))
        px(img, x, top - 1, (255, 255, 235))


def string_of_lights(img, rng, x0, y0, x1, y1, sag=6, step=4):
    n = max(1, x1 - x0)
    for i in range(n + 1):
        x = x0 + i
        t = i / n
        y = int(y0 + (y1 - y0) * t + sag * 4 * t * (1 - t))
        px(img, x, y, (39, 39, 54))
        if i % step == 2:
            c = rng.choice([LIT, (255, 120, 120), (120, 220, 255), LIT_TOP, (207, 255, 112)])
            rect(img, x - 1, y + 1, x, y + 2, c)                                 # a 2 x 2 bulb
            px(img, x - 1, y + 1, (255, 255, 235))


# ---------------------------------------------------------------- props

def boulder_home(kind):
    """Homes carved into the boulderfall. 4 tiles wide, 3.5 tall: the bottom row is the front face."""
    rng = random.Random({"a": 11, "b": 12, "c": 13}[kind])
    img = canvas(4 * T, 112)
    boulder(img, rng, 1, 14, 126, 111, 62)
    garden(img, rng, 18, 108, 30)
    if kind == "a":
        door(img, 14, 110)
        window(img, 62, 70); window(img, 96, 70)
    elif kind == "b":
        door(img, 49, 110)
        window(img, 12, 70); window(img, 94, 70)
        vline(img, 104, 6, 34, STEEL); vline(img, 105, 6, 34, shade(STEEL, .7))   # a vent pipe
        rect(img, 102, 4, 107, 6, shade(STEEL, 1.2))
    else:
        door(img, 82, 110)
        window(img, 16, 68, round_top=True); window(img, 48, 76, w=14, h=12, box=False)
        string_of_lights(img, rng, 6, 64, 122, 64, sag=5)
    return outline(img)


def marvin_house():
    """Marvin's old home at the top of the Crevice, left empty since the bombing: boarded up, dark, nothing growing."""
    rng = random.Random(66)
    img = canvas(4 * T, 112)
    boulder(img, rng, 1, 14, 126, 111, 62, base=shade(ROCK, .85))
    for x in range(20, 108, 7):                                               # dead stalks where a garden was
        vline(img, x, 26 + (x % 3), 30, (126, 112, 88))
    rect(img, 24, 28, 104, 31, (70, 52, 46))
    door(img, 49, 110, wood=shade(WOOD, .7), lamp=False)
    rect(img, 53, 64, 74, 66, (39, 39, 54))                                   # the fanlight is dark
    for y in (72, 88, 100):                                                   # boards nailed across
        for x in range(44, 85):
            px(img, x, y + (x - 44) // 14, (186, 132, 96))
            px(img, x, y + 1 + (x - 44) // 14, (110, 84, 64))
    for wx in (12, 94):
        rect(img, wx - 2, 68, wx + 23, 87, CUT)
        rect(img, wx, 70, wx + 21, 85, (39, 39, 54))
        for y in (73, 80):
            hline(img, wx - 1, wx + 22, y, (186, 132, 96))
    return outline(img)


def headgear():
    """Shaft 3's old headgear, now the township's lift up to the shipyard. 4 x 4: it stands behind the
    exit tiles, so you walk up to the cage door instead of into the frame."""
    img = canvas(4 * T, 4 * T)
    steel, d = STEEL, shade(STEEL, .6)
    for x0, x1 in ((10, 54), (118, 74)):                                       # two A-frame legs
        for i in range(110):
            x = x0 + (x1 - x0) * i // 110
            y = 126 - i
            rect(img, x, y, x + 3, y, steel if i % 12 else BRASS)
    for y in range(34, 126, 18):                                               # cross braces
        hline(img, 20 + (126 - y) // 4, 108 - (126 - y) // 4, y, d)
    cx, cy = 64, 20                                                            # the sheave wheel
    for a in range(0, 360, 4):
        r = math.radians(a)
        px(img, cx + int(16 * math.cos(r)), cy + int(16 * math.sin(r)), shade(steel, 1.3))
        px(img, cx + int(15 * math.cos(r)), cy + int(15 * math.sin(r)), d)
    for a in range(0, 180, 30):
        r = math.radians(a)
        for k in range(-14, 15):
            px(img, cx + int(k * math.cos(r)), cy + int(k * math.sin(r)), steel)
    shaded_box(img, 60, 16, 68, 24, BRASS)
    vline(img, 63, 24, 78, (39, 39, 54)); vline(img, 65, 24, 78, (39, 39, 54))    # cables
    shaded_box(img, 46, 78, 82, 123, shade(STEEL, .9))                         # the cage, its door at the bottom
    rect(img, 50, 82, 78, 123, (30, 30, 44))
    for x in range(52, 78, 5):
        vline(img, x, 82, 123, shade(STEEL, 1.15))
    for x in range(46, 83, 6):                                                  # hazard stripes on the sill
        rect(img, x, 124, x + 2, 127, (255, 180, 70))
    rect(img, 40, 4, 42, 7, (235, 86, 75)); rect(img, 86, 4, 88, 7, (235, 86, 75))   # warning lights
    return outline(img)


def city_hall():
    """City Hall: a carved front with columns, the union's gear and star over the doors. 7 x 3."""
    rng = random.Random(5)
    w, h = 7 * T, 3 * T
    img = canvas(w, h)
    stone = (194, 194, 209)
    rect(img, 2, 14, w - 3, h - 1, shade(stone, .78))                          # the facade
    speckle(img, rng, 2, 14, w - 3, h - 1, [shade(stone, .7), shade(stone, .85)], 300)
    shaded_box(img, 0, 6, w - 1, 15, stone)                                     # cornice
    hline(img, 0, w - 1, 6, (255, 255, 235))
    for x in range(8, w - 8, 3):
        px(img, x, 11, shade(stone, .7))
    for x in (6, 38, 166, 198):                                                 # columns
        shaded_box(img, x, 16, x + 17, h - 4, stone)
        for xx in range(x + 3, x + 16, 4):
            vline(img, xx, 18, h - 6, shade(stone, .82))
        shaded_box(img, x - 2, h - 6, x + 19, h - 3, stone)
    cx = w // 2                                                                 # gear and star
    for a in range(0, 360, 8):
        r = math.radians(a)
        rr = 9 if (a // 24) % 2 else 7
        px(img, cx + int(rr * math.cos(r)), 24 + int(rr * math.sin(r)), BRASS)
    for k in range(-3, 4):
        px(img, cx + k, 24, (255, 228, 120)); px(img, cx, 24 + k, (255, 228, 120))
    door(img, cx - 31, h - 4, w=30, h=48, wood=WOOD, lamp=False)
    door(img, cx + 1, h - 4, w=30, h=48, wood=WOOD, lamp=False)
    for x in (66, 140):
        window(img, x, 44, w=18, h=24, round_top=True, box=False)
    for x in (68, 150):                                                         # banners: gear and star
        rect(img, x - 4 + (0 if x < 100 else 0), 18, x + 2, 36, (75, 91, 171))
    rect(img, 0, h - 3, w - 1, h - 1, shade(stone, .9))                         # steps
    hline(img, 0, w - 1, h - 3, (255, 255, 235))
    return outline(img)


def leo_townhouse():
    """Leo's townhouse: shop front below, two floors over it, a rooftop garden. 5 x 5."""
    rng = random.Random(7)
    w, h = 5 * T, 5 * T
    img = canvas(w, h)
    boulder(img, rng, 1, 2, w - 2, h - 1, 26)
    garden(img, rng, 14, w - 16, 18, height=12)
    for x in (14, 62, 110):                                                     # second and third floors
        window(img, x, 34, w=24, h=16)
        window(img, x, 66, w=24, h=16, box=x != 62)
    rect(img, 4, 92, w - 5, 95, shade((150, 66, 83), 1.2))                     # balcony rail
    for x in range(6, w - 6, 5):
        vline(img, x, 88, 95, shade(STEEL, 1.1))
    rect(img, 6, 100, w - 7, 106, (186, 97, 86))                               # the awning
    for x in range(6, w - 7, 8):
        rect(img, x, 100, x + 3, 106, (242, 166, 94))
    rect(img, 8, 110, 100, h - 4, CUT)                                         # the shop window
    rect(img, 10, 112, 98, h - 6, (60, 80, 110))
    rect(img, 10, 112, 98, 114, (120, 220, 255))
    shaded_box(img, 24, 124, 40, h - 8, (230, 190, 60))                        # Molly in the window
    rect(img, 27, 128, 37, 132, (30, 30, 40)); px(img, 29, 130, (102, 255, 227)); px(img, 35, 130, (102, 255, 227))
    for a in range(0, 360, 30):                                                 # a gear sign
        r = math.radians(a)
        px(img, 72 + int(8 * math.cos(r)), 132 + int(8 * math.sin(r)), BRASS)
    shaded_box(img, 69, 129, 75, 135, BRASS)
    door(img, 112, h - 4, w=30, h=46, lamp=True)
    return outline(img)


def memorial():
    """For the sixteen who died when the station's reactor was bombed. 2 x 2."""
    img = canvas(2 * T, 2 * T)
    dark = (64, 73, 115)
    shaded_box(img, 10, 6, 53, 52, dark)
    rect(img, 12, 6, 51, 8, shade(dark, 1.4))
    for i in range(16):                                                         # sixteen names
        x = 15 + (i % 2) * 19
        y = 13 + (i // 2) * 5
        hline(img, x, x + 13, y, (194, 194, 209))
    shaded_box(img, 4, 52, 59, 58, (126, 126, 143))
    for x in (8, 22, 40, 54):                                                    # candles
        vline(img, x, 47, 51, (255, 255, 235)); px(img, x, 46, LIT)
    for x in (14, 47):
        for t in range(6):
            px(img, x + (t % 3) - 1, 51 - t, PALE[t % 4])
    return outline(img)


def tree(seed):
    """The pale trees of Victory Park, grown under the artificial suns. 2 x 3."""
    rng = random.Random(seed)
    img = canvas(2 * T, 3 * T)
    vline(img, 31, 50, 90, WOOD); vline(img, 32, 50, 90, (186, 97, 86)); vline(img, 33, 56, 90, shade(WOOD, .8))
    for side in (-1, 1):
        for i in range(10):
            px(img, 32 + side * i, 60 - i, WOOD)
    blobs = [(32, 30, 20), (20, 40, 13), (44, 40, 13), (32, 16, 13)]
    for cx, cy, r in blobs:
        for y in range(cy - r, cy + r):
            for x in range(cx - r, cx + r):
                if (x - cx) ** 2 + (y - cy) ** 2 < r * r and 0 <= x < 64 and 0 <= y < 96:
                    light = (x - cx) + (y - cy) < -r // 3
                    c = PALE[3] if light else PALE[1]
                    if (x - cx) + (y - cy) > r // 2:
                        c = PALE[0]
                    img.putpixel((x, y), rgba(c))
    speckle_in(img, rng, 4, 2, 60, 56, [PALE[4], PALE[0], PALE[2]], 120)
    shaded_box(img, 22, 86, 41, 92, (126, 126, 143))                            # a carved ring round the root
    return outline(img)


def feast_table():
    """A long table carved out of the rock, with benches, set for a feast. 3 x 1.5."""
    rng = random.Random(9)
    img = canvas(3 * T, 48)
    top, bench = (186, 132, 96), (126, 112, 88)
    shaded_box(img, 6, 4, 89, 9, bench)                                         # far bench
    shaded_box(img, 2, 12, 93, 31, top)                                         # table top
    hline(img, 2, 93, 12, shade(top, 1.2))
    for y in (18, 25):
        hline(img, 4, 91, y, shade(top, .85))                                   # the grain of the cut
    rect(img, 2, 32, 93, 36, shade(top, .6))                                    # its front edge
    rect(img, 8, 37, 14, 40, shade(top, .5)); rect(img, 82, 37, 88, 40, shade(top, .5))
    shaded_box(img, 6, 40, 89, 45, bench)                                       # near bench
    for x in range(9, 88, 13):                                                  # plates and cups
        shaded_box(img, x, 15, x + 7, 21, (255, 255, 235))
        px(img, x + 3, 18, rng.choice([(186, 97, 86), (143, 222, 93), (242, 166, 94)]))
        shaded_box(img, x + 4, 24, x + 7, 28, BRASS)
    shaded_box(img, 44, 13, 51, 26, (194, 194, 209))                            # a jug of moonshine
    return outline(img)


def still():
    """A moonshine still: a copper pot, a coil, a jug. 1 x 2."""
    img = canvas(T, 2 * T)
    copper = (242, 166, 94)
    for y in range(26, 56):
        r = int(11 * (1 - ((y - 42) / 17) ** 2) ** .5) if abs(y - 42) < 17 else 0
        hline(img, 14 - r, 14 + r, y, copper if y < 44 else shade(copper, .75))
    rect(img, 12, 14, 16, 26, copper); rect(img, 16, 14, 26, 16, copper)
    for y in range(18, 46, 5):                                                  # the coil
        hline(img, 22, 29, y, shade(copper, 1.2)); px(img, 22, y + 1, shade(copper, .7))
    shaded_box(img, 22, 48, 29, 58, (194, 194, 209)); rect(img, 24, 46, 27, 47, (110, 84, 64))
    rect(img, 6, 56, 24, 60, (70, 52, 46)); rect(img, 9, 57, 20, 59, (235, 86, 75))   # the fire
    return outline(img)


def sound_system():
    """The jury-rigged sound system: mismatched speakers stacked up, cables everywhere. 1 x 2."""
    img = canvas(T, 2 * T)
    for x0, y0, x1, y1 in ((3, 34, 28, 60), (6, 16, 25, 34), (9, 4, 22, 16)):
        shaded_box(img, x0, y0, x1, y1, (67, 67, 79))
        cx, cy, r = (x0 + x1) // 2, (y0 + y1) // 2, min(x1 - x0, y1 - y0) // 2 - 2
        for y in range(cy - r, cy + r + 1):
            for x in range(cx - r, cx + r + 1):
                if (x - cx) ** 2 + (y - cy) ** 2 <= r * r:
                    px(img, x, y, (39, 39, 54) if (x - cx) ** 2 + (y - cy) ** 2 > (r // 2) ** 2 else (126, 126, 143))
    for y in range(20, 62, 3):
        px(img, 29 - (y % 2), y, (235, 86, 75))
    rect(img, 24, 6, 26, 7, (143, 222, 93))
    return outline(img)


def mine_cart():
    """The broken mining cart by the old way in, tipped over, one wheel gone. 2 x 1.5."""
    img = canvas(2 * T, 48)
    rust = (186, 97, 86)
    for y in range(8, 36):                                                      # a tilted body
        s = (y - 8) // 5
        hline(img, 6 + s, 52 + s, y, rust if y > 11 else shade(rust, 1.3))
    for x in range(10, 52, 9):
        vline(img, x + 3, 12, 35, shade(rust, .75))
    for cx in (16,):                                                             # one wheel left
        for a in range(0, 360, 10):
            r = math.radians(a)
            px(img, cx + int(6 * math.cos(r)), 40 + int(6 * math.sin(r)), (67, 67, 79))
        px(img, cx, 40, BRASS)
    for x, y in ((40, 40), (46, 42), (52, 39), (34, 43)):                         # spilled ore
        shaded_box(img, x, y, x + 4, y + 3, (126, 112, 88))
    hline(img, 0, 63, 46, shade(STEEL, .9))                                     # a bit of rail
    return outline(img)


def bridge():
    """A narrow bridge over the chasm: pale planks between two bright rails. Lies flat. 4 x 1."""
    img = canvas(4 * T, T)
    plank = (186, 132, 96)
    for x in range(0, 4 * T, 6):
        shaded_box(img, x, 7, x + 5, 24, plank)
    rail = (194, 194, 209)
    for y in (3, 26):
        hline(img, 0, 4 * T - 1, y, (255, 255, 235)); hline(img, 0, 4 * T - 1, y + 1, rail)
    for x in range(0, 4 * T, 16):
        vline(img, x, 1, 5, rail); vline(img, x, 25, 30, rail)
        px(img, x, 1, LIT)                                                         # a little lamp on each post
    return outline(img)


def stella_plot():
    """Stella's own plot across the chasm: half carved, a scaffold, a sapling for her park. 3 x 3."""
    rng = random.Random(21)
    img = canvas(3 * T, 3 * T)
    boulder(img, rng, 2, 8, 93, 95, 46)
    rect(img, 24, 58, 58, 95, CUT)                                               # the half-cut room
    rect(img, 26, 60, 56, 95, (39, 39, 54))
    for x in (20, 62):                                                          # a scaffold
        vline(img, x, 34, 95, shade(STEEL, 1.1))
    for y in (40, 62, 84):
        hline(img, 18, 64, y, shade(STEEL, .9))
    rect(img, 66, 40, 71, 52, (235, 86, 75))                                     # a red flag
    vline(img, 65, 38, 60, shade(STEEL, 1.2))
    shaded_box(img, 72, 82, 84, 92, (186, 97, 86))                               # a sapling in a pot
    for t in range(14):
        px(img, 78 + (t % 3) - 1, 81 - t, PALE[1 + t % 3])
    return outline(img)


def sun_lamp():
    """An artificial sun on a pole, over the hydroponic farm. 1 x 3."""
    img = canvas(T, 3 * T)
    vline(img, 15, 12, 90, shade(STEEL, 1.1)); vline(img, 16, 12, 90, shade(STEEL, .7))
    shaded_box(img, 4, 4, 27, 12, shade(STEEL, .9))
    rect(img, 6, 9, 25, 12, (255, 255, 235)); rect(img, 8, 12, 23, 13, LIT_TOP)
    shaded_box(img, 10, 88, 21, 92, STEEL)
    return outline(img)


def sun_lamp_over():
    """Its glow, drawn over everyone."""
    img = canvas(T, 3 * T)
    for y in range(13, 40):
        a = max(0, 70 - (y - 13) * 3)
        for x in range(16 - (y - 13) // 2, 16 + (y - 13) // 2 + 1):
            if 0 <= x < T:
                img.putpixel((x, y), (255, 238, 180, a))
    return img


def mine_headgear():
    """The mine quarter's derrick over the shaft. 3 x 4."""
    img = canvas(3 * T, 4 * T)
    wood = (110, 84, 64)
    for x0, x1 in ((6, 40), (88, 54)):
        for i in range(110):
            x = x0 + (x1 - x0) * i // 110
            rect(img, x, 124 - i, x + 2, 124 - i, wood if i % 15 else BRASS)
    for y in range(30, 120, 20):
        hline(img, 14 + (124 - y) // 6, 80 - (124 - y) // 6, y, shade(wood, .7))
    shaded_box(img, 38, 6, 56, 16, BRASS)
    vline(img, 47, 16, 100, (39, 39, 54))
    shaded_box(img, 38, 96, 56, 110, shade(STEEL, .9))                           # a bucket
    rect(img, 30, 118, 64, 126, (30, 30, 44))                                     # the shaft mouth
    hline(img, 28, 66, 117, shade(STEEL, 1.1))
    return outline(img)


def lights_span_over():
    """String lights across the main street, drawn over everyone. 8 x 2, no main picture."""
    rng = random.Random(31)
    img = canvas(8 * T, 2 * T)
    for x in (2, 8 * T - 4):
        rect(img, x, 4, x + 1, 8, (39, 39, 54))
    string_of_lights(img, rng, 2, 6, 8 * T - 3, 6, sag=26, step=5)
    string_of_lights(img, rng, 2, 6, 8 * T - 3, 6, sag=12, step=7)
    return img


def backdrop():
    """The far side of the Crevice: more boulder homes, far up the wall, with tiny lit doors and windows.
    256 x 256 and seamless, so it can repeat behind the chasm."""
    rng = random.Random(41)
    size = 256
    img = Image.new("RGBA", (size, size), rgba((39, 39, 54)))
    far = shade(ROCK, .45)
    for _ in range(46):                                                         # boulders, wrapping round
        cx, cy = rng.randint(0, size - 1), rng.randint(0, size - 1)
        rx, ry = rng.randint(14, 30), rng.randint(9, 18)
        for y in range(-ry, ry + 1):
            for x in range(-rx, rx + 1):
                if (x / rx) ** 2 + (y / ry) ** 2 <= 1:
                    c = shade(far, 1.25) if y < -ry // 2 else far if y < ry // 2 else shade(far, .75)
                    img.putpixel(((cx + x) % size, (cy + y) % size), rgba(c))
        if rng.random() < .75:                                                   # a tiny home in it
            dx, dy = (cx + rng.randint(-rx // 2, rx // 3)) % size, (cy + ry // 3) % size
            for y in range(6):
                for x in range(4):
                    img.putpixel(((dx + x) % size, (dy - y) % size), rgba((150, 66, 83) if y < 5 else (194, 194, 209)))
            for k in range(rng.randint(1, 3)):
                wx = (dx + 6 + k * 6) % size
                for y in range(3):
                    for x in range(3):
                        img.putpixel(((wx + x) % size, (dy - 3 - y) % size), rgba(LIT))
    for _ in range(60):                                                         # string lights, far off
        x, y = rng.randint(0, size - 1), rng.randint(0, size - 1)
        img.putpixel((x, y), rgba(rng.choice([LIT, LIT_TOP, (255, 120, 120), (120, 220, 255)])))
    return img


# ---------------------------------------------------------------- the machine depths

def heart_machine():
    """The great machine at the bottom of the Crevice: a stepped tower of pistons round a glowing dial. 6 x 5."""
    rng = random.Random(71)
    w, h = 6 * T, 5 * T
    img = canvas(w, h)
    steel, dark = STEEL, shade(STEEL, .6)
    for i, (x0, x1, y0) in enumerate(((8, w - 9, 60), (24, w - 25, 30), (48, w - 49, 8))):   # stepped tiers
        shaded_box(img, x0, y0, x1, h - 6, shade(steel, 1 - i * .08))
        for x in range(x0 + 4, x1 - 2, 8):
            vline(img, x, y0 + 3, h - 8, dark)
    cx, cy = w // 2, 62                                                        # the dial
    for y in range(cy - 22, cy + 23):
        for x in range(cx - 22, cx + 23):
            d2 = (x - cx) ** 2 + (y - cy) ** 2
            if d2 <= 22 * 22:
                px(img, x, y, BRASS if d2 > 19 * 19 else (39, 39, 54) if d2 > 17 * 17 else (255, 211, 120) if d2 < 6 * 6 else (77, 66, 50))
    for a in range(0, 360, 30):
        r = math.radians(a)
        px(img, cx + int(14 * math.cos(r)), cy + int(14 * math.sin(r)), LIT_TOP)
    for k in range(13):                                                        # the hands
        px(img, cx + k * 2 // 3, cy - k, LIT_TOP); px(img, cx - k, cy + k // 3, LIT_TOP)
    for x in (14, 34, w - 41, w - 21):                                         # pistons
        shaded_box(img, x, 70, x + 6, h - 8, shade(steel, 1.3))
        shaded_box(img, x - 2, 66 + (x * 7) % 20, x + 8, 72 + (x * 7) % 20, BRASS)
    for x in range(12, w - 12, 10):                                            # furnace glow at the base
        rect(img, x, h - 14, x + 5, h - 8, (235, 86, 75))
        rect(img, x + 1, h - 13, x + 4, h - 11, (255, 180, 70))
    for x in (54, w - 57):                                                     # smoke stacks
        shaded_box(img, x, 0, x + 6, 10, dark)
    speckle_in(img, rng, 8, 8, w - 9, h - 16, [shade(steel, .8), shade(steel, 1.15)], 160)
    return outline(img)


def gear_wheel():
    """A giant cog turning half sunk into the floor. 3 x 3."""
    img = canvas(3 * T, 3 * T)
    cx, cy, R = 48, 52, 40
    for y in range(96):
        for x in range(96):
            dx, dy = x - cx, y - cy
            d = (dx * dx + dy * dy) ** .5
            a = math.atan2(dy, dx)
            teeth = R + (5 if (int((a + math.pi) / (2 * math.pi) * 16) % 2) else 0)
            if d <= teeth and y < 92:
                c = shade(BRASS, .8)
                if d < R - 6:
                    c = BRASS if d > 12 else shade(STEEL, 1.1)
                    if d < 12 and d > 8:
                        c = (39, 39, 54)
                    if R - 22 < d < R - 12 and int((a + math.pi) / (2 * math.pi) * 6) % 2:
                        c = (39, 39, 54)                                       # spokes between holes
                if dy < -d * .5:
                    c = shade(c, 1.15)
                img.putpixel((x, y), rgba(c))
    rect(img, 0, 88, 95, 95, shade(STEEL, .7)); hline(img, 0, 95, 88, shade(STEEL, 1.1))    # the floor slot
    return outline(img)


def boiler():
    """A riveted boiler with a pressure gauge and a hissing valve. 2 x 3."""
    img = canvas(2 * T, 3 * T)
    copper = (186, 97, 86)
    for y in range(10, 92):
        r = 26 if y > 16 else 26 - (16 - y)
        hline(img, 32 - r, 32 + r, y, copper if y % 14 else shade(copper, .7))
    for y in range(18, 90, 14):
        for x in range(10, 56, 6):
            px(img, x, y, shade(copper, 1.4))
    vline(img, 12, 14, 90, shade(copper, 1.25)); vline(img, 52, 14, 90, shade(copper, .6))
    for y in range(30, 47):                                                    # gauge
        for x in range(24, 41):
            if (x - 32) ** 2 + (y - 38) ** 2 <= 64:
                px(img, x, y, (255, 255, 235))
    for k in range(6):
        px(img, 32 + k, 38 - k // 2, (235, 86, 75))
    shaded_box(img, 28, 0, 36, 10, shade(STEEL, 1.1))
    for y in range(0, 8, 2):
        px(img, 40 + y, 4 - y // 2, (194, 194, 209))                           # steam
    shaded_box(img, 10, 86, 54, 94, shade(STEEL, .8))
    return outline(img)


def pipes_over():
    """Pipes and a catwalk crossing overhead, drawn over everyone. 8 x 2."""
    img = canvas(8 * T, 2 * T)
    for y, c in ((6, shade(STEEL, 1.1)), (16, (186, 97, 86))):
        rect(img, 0, y, 8 * T - 1, y + 6, c)
        hline(img, 0, 8 * T - 1, y, shade(c, 1.3)); hline(img, 0, 8 * T - 1, y + 6, shade(c, .6))
        for x in range(10, 8 * T, 40):
            rect(img, x, y - 1, x + 3, y + 7, shade(c, .7))
    rect(img, 0, 28, 8 * T - 1, 31, shade(STEEL, .9))                         # the catwalk
    for x in range(0, 8 * T, 4):
        px(img, x, 29, shade(STEEL, .6))
    for x in range(0, 8 * T, 32):
        vline(img, x, 24, 31, shade(STEEL, 1.2))
    return outline(img)


def brothel_front():
    """A lantern-lit house of faded glamour at the bottom of the Crevice: masks, bead curtains, red lamps.
    The door is shut for now. 5 x 4."""
    rng = random.Random(81)
    w, h = 5 * T, 4 * T
    img = canvas(w, h)
    boulder(img, rng, 1, 6, w - 2, h - 1, 40, base=shade(ROCK, .95))
    plum = (128, 54, 107)
    rect(img, 8, 46, w - 9, h - 4, shade(plum, .8))                           # a painted front
    for x in range(8, w - 8, 12):
        vline(img, x, 46, h - 5, shade(plum, .6))
    string_of_lights(img, rng, 4, 44, w - 5, 44, sag=8, step=4)
    for x in (20, w - 26):                                                     # red lanterns
        vline(img, x + 3, 48, 54, (39, 39, 54))
        shaded_box(img, x, 55, x + 6, 66, (235, 86, 75)); rect(img, x + 2, 57, x + 4, 63, (255, 180, 70))
    for x, c in ((38, (255, 211, 120)), (w - 46, (77, 166, 255))):              # masks over the windows
        rect(img, x, 52, x + 10, 57, c); px(img, x + 2, 54, (39, 39, 54)); px(img, x + 8, 54, (39, 39, 54))
    for wx in (30, w - 54):
        rect(img, wx, 62, wx + 23, 82, CUT)
        rect(img, wx + 2, 64, wx + 21, 80, (235, 86, 75))
        rect(img, wx + 2, 64, wx + 21, 66, (255, 180, 70))
    dx = w // 2 - 15                                                           # a shut door behind bead strings
    door(img, dx, h - 4, wood=(87, 41, 75), lamp=False)
    for x in range(dx + 2, dx + 28, 3):
        for y in range(h - 50, h - 22, 3):
            px(img, x, y, rng.choice([(255, 211, 120), (255, 107, 151), (189, 72, 130), (102, 255, 227)]))
    return outline(img)


def claim_stake():
    """A stake with a little flag: a plot in the wall that anyone can still claim. 1 x 2."""
    img = canvas(T, 2 * T)
    vline(img, 15, 12, 60, (110, 84, 64)); vline(img, 16, 12, 60, (150, 110, 80))
    for y in range(12, 22):
        hline(img, 17, 17 + (22 - y) // 1 if y < 17 else 17 + (y - 12), y, (143, 222, 93))
    rect(img, 9, 56, 22, 60, (126, 126, 143)); px(img, 12, 54, BRASS)
    return outline(img)


def claim_flag():
    """New_Droid's own flag: the colour of their light, with their visor on it. The green stakes are plots still free. 1 x 2."""
    img = canvas(T, 2 * T)
    vline(img, 8, 6, 60, (110, 84, 64)); vline(img, 9, 6, 60, (150, 110, 80))
    rect(img, 10, 8, 29, 23, (100, 230, 230)); hline(img, 10, 29, 8, (207, 255, 255)); hline(img, 10, 29, 23, (60, 159, 156))
    rect(img, 14, 12, 25, 19, (205, 210, 225)); rect(img, 15, 14, 24, 16, (39, 39, 54)); rect(img, 21, 14, 23, 16, (100, 230, 230))
    rect(img, 3, 56, 15, 60, (126, 126, 143)); px(img, 6, 54, BRASS)
    return outline(img)


# ---------------------------------------------------------------- the old crash site

def hull_scrap(seed=1):
    """A torn piece of your old hull, standing in the ground where the ship lay. 1 x 1.25."""
    rng = random.Random(seed)
    img = canvas(T, 40)
    d, m, l = ramp(STEEL)
    y = 14
    for x in range(3, 29):                                       # a plate with a ripped top edge
        y = max(3, min(22, y + rng.choice((-4, -2, 0, 1, 3))))
        vline(img, x, y, 36, m)
        px(img, x, y, l); px(img, x, y + 1, l)
        if x % 9 == 3:
            vline(img, x, y + 2, 35, d)                          # ribs
    hline(img, 3, 28, 28, d)
    for x in range(6, 28, 5):
        px(img, x, 31, l)                                        # rivets
    for _ in range(14):                                          # scorch marks
        px(img, rng.randint(4, 27), rng.randint(24, 35), (67, 67, 79))
    return outline(img)


def crash_scar():
    """The groove the ship left: scraped dark metal and scorched dust. 7 x 11, lies flat."""
    rng = random.Random(12)
    w, h = 7 * T, 11 * T
    img = canvas(w, h)
    cx, cy = w / 2, h / 2
    for y in range(h):
        wobble = 6 * math.sin(y / 60)
        for x in range(w):
            e = ((x - cx - wobble) / (w * .42)) ** 2 + ((y - cy) / (h * .47)) ** 2
            groove = (x + int(wobble)) % 17 < 5                  # long scrapes, the way she slid
            if e < 1 and rng.random() < min(1, (1 - e) * 2) * (.85 if groove else .22):     # specks at the edge
                px(img, x, y, (39, 39, 54))
    return img


def patrol_yacht():
    """A patrol yacht half built in the dry dock: a sleek pale hull, red trim, open ribs at the back. 8 x 3."""
    w, h = 8 * T, 3 * T
    img = canvas(w, h)
    hull, trim = (194, 194, 209), (176, 48, 92)
    for x in range(20, 236):                                 # the hull: a long teardrop, nose to the right
        t = (x - 20) / 216
        half = int(26 * math.sin(math.pi * min(1, t * 1.15)) ** .6) if t < .87 else int(26 * (1 - t) / .13)
        top, bot = 50 - half, 50 + half // 2 + 6
        for y in range(top, bot):
            c = shade(hull, 1.25) if y < top + 4 else hull if y < 50 else shade(hull, .75)
            if x < 92 and (x // 8) % 2 == 0 and y > top + 3:      # the unfinished back: bare ribs
                c = shade(STEEL, .55)
            px(img, x, y, c)
        if x >= 92:
            px(img, x, 51, trim); px(img, x, 52, shade(trim, .7))
    for x in range(150, 200, 9):                              # cockpit glass
        shaded_box(img, x, 32 + (200 - x) // 12, x + 6, 38 + (200 - x) // 12, (77, 166, 255))
    shaded_box(img, 4, 40, 22, 60, shade(STEEL, .8))           # the engine bell, not fitted yet
    rect(img, 0, 44, 4, 56, (39, 39, 54))
    for x in (40, 120, 200):                                  # the cradle
        shaded_box(img, x, 68, x + 16, 94, shade(STEEL, .9))
        rect(img, x + 4, 62, x + 12, 68, BRASS)
    for x in range(60, 236, 14):                              # welding sparks and work lamps
        if x % 28 == 4:
            px(img, x, 24, LIT_TOP); px(img, x + 1, 25, LIT)
    return outline(img)


def gantry():
    """A dock gantry crane: a lattice tower with an arm over the dock and a hook. 2 x 6."""
    w, h = 2 * T, 6 * T
    img = canvas(w, h)
    steel = (255, 181, 112)                                   # safety orange
    dark = shade(steel, .6)
    for x in (6, 22):
        vline(img, x, 20, h - 1, steel); vline(img, x + 1, 20, h - 1, dark)
    for y in range(24, h - 4, 12):                            # the lattice
        for i in range(16):
            px(img, 7 + i, y + i * 12 // 16, dark)
        hline(img, 6, 23, y, steel)
    hline(img, 0, w - 1, 14, steel); hline(img, 0, w - 1, 15, dark); hline(img, 0, w - 1, 19, dark)
    for x in range(0, w, 6):
        px(img, x, 17, dark)
    vline(img, 50, 20, 60, (39, 39, 54))                      # the hook cable
    shaded_box(img, 46, 60, 54, 66, BRASS)
    shaded_box(img, 8, 2, 22, 13, (75, 91, 171))              # the cab
    rect(img, 11, 5, 19, 8, (102, 255, 227))
    px(img, 14, 0, (235, 86, 75)); px(img, 14, 1, (235, 86, 75))  # a warning light on top
    rect(img, 0, h - 6, 29, h - 1, shade(STEEL, .9))          # its foot
    return outline(img)


def antenna():
    """A comms mast on the roof, with a blinking tip. 1 x 3."""
    img = canvas(T, 3 * T)
    vline(img, 15, 6, 92, (194, 194, 209)); vline(img, 16, 6, 92, shade(STEEL, .8))
    for y in (22, 40, 58):
        hline(img, 9, 22, y, (194, 194, 209))
    rect(img, 14, 2, 17, 5, (235, 86, 75))
    rect(img, 8, 88, 23, 95, shade(STEEL, .9))
    return outline(img)


def dish():
    """A radio dish on the roof, turned up at the sky. 2 x 2."""
    img = canvas(2 * T, 2 * T)
    for x in range(6, 58):                                    # the bowl, seen from the side
        d = abs(x - 32)
        top = 10 + d * d // 40
        for y in range(top, top + 6):
            px(img, x, y, (194, 194, 209) if y < top + 3 else shade(STEEL, .8))
    vline(img, 32, 12, 28, (126, 126, 143)); px(img, 32, 10, (102, 255, 227))
    shaded_box(img, 26, 34, 38, 58, shade(STEEL, .9))
    rect(img, 18, 58, 46, 63, shade(STEEL, .7))
    return outline(img)


# ---------------------------------------------------------------- Luna: Shackleton spaceport

def luna_backdrop():
    """Black lunar sky: no air, so no haze, just hard stars. 512 x 256, seamless."""
    rng = random.Random(61)
    w, h = 512, 256
    img = Image.new("RGBA", (w, h), rgba((39, 39, 54)))
    for _ in range(300):
        img.putpixel((rng.randint(0, w - 1), rng.randint(0, h - 1)), rgba(rng.choice([(96, 96, 112), (126, 126, 143)])))
    for _ in range(90):
        img.putpixel((rng.randint(0, w - 1), rng.randint(0, h - 1)), rgba(rng.choice([(255, 255, 235), (194, 194, 209)])))
    return img


def earth():
    """Earth, low over the crater rim, half in sunlight. Blue sea, green-brown land, white cloud. 3 x 3."""
    rng = random.Random(3)
    s = 3 * T
    img = canvas(s, s)
    c, r = s // 2, 40
    for y in range(-r, r + 1):
        for x in range(-r, r + 1):
            d = x * x + y * y
            if d > r * r:
                continue
            col = (77, 166, 255)
            n = math.sin(x / 7 + y / 11) + math.cos(y / 6 - x / 13)
            if n > .9:
                col = (143, 222, 93) if n < 1.4 else (186, 132, 96)
            if math.sin(x / 4 + y / 3) + math.cos(x / 9 - y / 2.5) > 1.3:
                col = (255, 255, 235)
            if x > 10 + int(4 * math.sin(y / 9)):                # the night side
                col = shade(col, .35) if col != (255, 255, 235) else (75, 91, 171)
            elif d > (r - 3) ** 2:
                col = shade(col, 1.2)                             # thin bright atmosphere at the edge
            px(img, c + x, c + y, col)
    for _ in range(6):                                            # city lights on the night side
        a = rng.uniform(-1.2, 1.2)
        px(img, c + int(28 * math.cos(a)), c + int(28 * math.sin(a)), (255, 228, 120))
    return img


def shackleton_dome():
    """Shackleton far off on the rim: the first geodesic dome city, a thousand lit windows. 7 x 3."""
    rng = random.Random(9)
    w, h = 7 * T, 3 * T
    img = canvas(w, h)
    cx, base, rx, ry = w // 2, h - 6, 96, 70
    glass, frame = (75, 91, 171), (126, 126, 143)
    for y in range(base - ry, base + 1):
        for x in range(cx - rx, cx + rx + 1):
            if ((x - cx) / rx) ** 2 + ((y - base) / ry) ** 2 <= 1:
                px(img, x, y, glass if (x + y) % 2 else shade(glass, .85))
    for k in range(-5, 6):                                        # the geodesic ribs
        for t in range(0, 100):
            a = math.pi * t / 100
            x = cx + int(rx * math.cos(a) * (k / 5.5))
            y = base - int(ry * math.sin(a))
            if 0 <= x < w and 0 <= y < h:
                px(img, x, y, frame)
    for yy in range(base - ry + 8, base, 9):
        half = int(rx * math.sqrt(max(0, 1 - ((yy - base) / ry) ** 2)))
        hline(img, cx - half, cx + half, yy, frame)
    for _ in range(140):                                          # the thousand windows inside
        x, y = rng.randint(cx - rx + 10, cx + rx - 10), rng.randint(base - ry + 20, base - 2)
        if ((x - cx) / rx) ** 2 + ((y - base) / ry) ** 2 <= .8:
            px(img, x, y, rng.choice([LIT, LIT_TOP, (255, 107, 151), (102, 255, 227)]))
    for x in range(cx - 30, cx + 31, 12):                         # towers
        h2 = rng.randint(18, 40)
        rect(img, x, base - h2, x + 6, base, (50, 62, 79))
        for y in range(base - h2 + 3, base, 4):
            px(img, x + 2, y, LIT); px(img, x + 4, y + 1, LIT_TOP)
    return img


def lunar_ridge(seed=1):
    """The crater rim on the horizon: grey hills lit hard from one side. 6 x 2, lies flat."""
    rng = random.Random(seed)
    w, h = 6 * T, 2 * T
    img = canvas(w, h)
    lit, mid, dark = (194, 194, 209), (126, 126, 143), (67, 67, 79)
    tops = []
    y = rng.randint(10, 30)
    for x in range(w):
        y = max(4, min(44, y + rng.choice((-1, 0, 0, 1))))
        tops.append(y)
    tops[0] = tops[-1] = 34                                       # ends meet the next ridge
    for x in range(w):
        for yy in range(tops[x], h):
            slope = tops[x] - tops[x - 1] if x else 0
            c = lit if yy < tops[x] + 3 and slope <= 0 else mid if yy < h - 14 else dark
            px(img, x, yy, c)
    return img


def landing_pad():
    """Pad seven-delta: a ring of fused regolith, painted markings, landing lights round the edge. 7 x 7, flat."""
    s = 7 * T
    img = canvas(s, s)
    c = s // 2
    for y in range(s):
        for x in range(s):
            d = math.hypot(x - c + .5, y - c + .5)
            if d < 108:
                col = (96, 96, 112)
                if 96 < d < 101 or 60 < d < 63:
                    col = (255, 228, 120)
                px(img, x, y, col)
    digits = {"7": ["####", "...#", "..#.", ".#..", ".#.."], "D": ["###.", "#..#", "#..#", "#..#", "###."]}
    for i, ch in enumerate("7D"):                                  # 7D, painted big
        for r, row in enumerate(digits[ch]):
            for k, v in enumerate(row):
                if v == "#":
                    rect(img, c - 34 + i * 38 + k * 7, c - 18 + r * 7, c - 34 + i * 38 + k * 7 + 5, c - 18 + r * 7 + 5, (255, 255, 235))
    for a in range(0, 360, 30):
        x, y = c + int(104 * math.cos(math.radians(a))), c + int(104 * math.sin(math.radians(a)))
        rect(img, x - 1, y - 1, x + 1, y + 1, (235, 86, 75) if a % 60 else (143, 222, 93))
    return img


def floodlight():
    """A floodlight mast for the apron. 1 x 4."""
    img = canvas(T, 4 * T)
    vline(img, 15, 10, 124, (194, 194, 209)); vline(img, 16, 10, 124, shade(STEEL, .8))
    shaded_box(img, 5, 2, 26, 10, shade(STEEL, 1.1))
    rect(img, 7, 8, 24, 10, LIT_TOP)
    rect(img, 9, 118, 22, 127, shade(STEEL, .9))
    return outline(img)


def cargo_hauler(seed=1):
    """A big-wheeled cargo hauler in ground-crew orange, with a container on the back. 4 x 3."""
    w, h = 4 * T, 3 * T
    img = canvas(w, h)
    orange = (255, 145, 102)
    box = (77, 166, 255) if seed == 1 else (176, 48, 92)
    shaded_box(img, 4, 44, 124, 66, orange)                       # the chassis
    shaded_box(img, 88, 20, 122, 46, orange)                      # the cab
    rect(img, 94, 24, 116, 34, (102, 255, 227))
    shaded_box(img, 6, 14, 84, 44, box)                           # the container
    for x in range(12, 84, 8):
        vline(img, x, 16, 42, shade(box, .75))
    for x in (22, 62, 104):                                       # the big wheels
        for y in range(-14, 15):
            for xx in range(-14, 15):
                d = xx * xx + y * y
                if d <= 196:
                    px(img, x + xx, 78 + y, (39, 39, 54) if d > 100 else (96, 96, 112) if d > 25 else BRASS)
    return outline(img)


def fuel_tank():
    """A white fuel sphere on legs, for the ships. 2 x 3."""
    img = canvas(2 * T, 3 * T)
    for y in range(-26, 27):
        for x in range(-26, 27):
            if x * x + y * y <= 676:
                px(img, 32 + x, 34 + y, (255, 255, 235) if x + y < -16 else (194, 194, 209) if x + y < 14 else (126, 126, 143))
    hline(img, 6, 58, 34, (235, 86, 75))
    for x in (12, 50):
        vline(img, x, 50, 95, shade(STEEL, .9)); vline(img, x + 1, 50, 95, shade(STEEL, .6))
    return outline(img)


def customs_sign():
    """The sign over customs in three languages: arrows, a passport, a suitcase. 4 x 1."""
    w = 4 * T
    img = canvas(w, T)
    shaded_box(img, 2, 4, w - 3, 27, (50, 62, 79))
    for r, (y, c) in enumerate(((8, (255, 255, 235)), (14, (255, 228, 120)), (20, (102, 255, 227)))):
        x = 8
        rng = random.Random(r)
        while x < w - 30:                                         # three lines of 'writing'
            n = rng.randint(2, 6)
            hline(img, x, x + n, y, c); hline(img, x, x + n, y + 1, shade(c, .7))
            x += n + 3
    rect(img, w - 24, 9, w - 10, 21, (143, 222, 93))              # a big green arrow
    rect(img, w - 30, 13, w - 24, 17, (143, 222, 93))
    return outline(img)


def charging_kiosk():
    """A public charging kiosk for robots: a steel post with a glowing cyan ring and bolt, a small screen,
    and a coiled cable with a plug. Generic, no lettering. 1 x 2 (32 x 60), base on the bottom row."""
    w, h = T, 60
    img = canvas(w, h)
    cyan, glow, deep = A.CYAN, (102, 255, 227), (30, 90, 120)
    steel, dark = STEEL, shade(STEEL, .55)
    rect(img, 4, h - 6, 27, h - 1, dark); hline(img, 4, 27, h - 6, shade(STEEL, .9))      # the foot plate
    shaded_box(img, 8, 6, 23, h - 6, steel)                                                # the post
    vline(img, 9, 8, h - 8, shade(STEEL, 1.25))                                             # light down one edge
    shaded_box(img, 6, 2, 25, 9, shade(STEEL, 1.1))                                         # the cap
    hline(img, 7, 24, 8, glow)                                                              # a glowing strip under it
    rect(img, 10, 12, 21, 18, (39, 39, 54)); rect(img, 11, 13, 20, 17, deep)               # the small screen
    hline(img, 12, 16, 15, glow); px(img, 18, 15, LIT)                                      # a charge bar, no words
    for y in range(21, 36):                                                                 # the glowing ring and bolt
        for x in range(8, 24):
            r = (x - 15.5) ** 2 + (y - 28) ** 2
            if r <= 49:
                px(img, x, y, cyan if r > 30 else deep)
    for x, y in ((17, 23), (16, 24), (15, 25), (14, 26), (13, 27), (14, 28), (15, 28), (16, 28), (17, 28),
                 (16, 29), (15, 30), (14, 31), (13, 32)):
        px(img, x + 1, y, (255, 255, 235))
    rect(img, 21, 38, 23, 41, dark)                                                         # the socket
    for i, (x, y) in enumerate(((24, 40), (25, 42), (26, 44), (26, 46), (25, 48), (24, 49), (25, 50), (26, 51))):
        px(img, x, y, (39, 39, 54) if i % 2 else (67, 67, 79))                              # the coiled cable
    rect(img, 25, 52, 28, 53, shade(STEEL, 1.1)); px(img, 29, 52, BRASS); px(img, 29, 53, BRASS)   # the plug, hung up
    return outline(img)


PROPS = {
    "charging_kiosk": charging_kiosk,
    "boulder_home_a": lambda: boulder_home("a"),
    "boulder_home_b": lambda: boulder_home("b"),
    "boulder_home_c": lambda: boulder_home("c"),
    "headgear": headgear,
    "marvin_house": marvin_house,
    "heart_machine": heart_machine,
    "gear_wheel": gear_wheel,
    "boiler": boiler,
    "pipes_over": pipes_over,
    "brothel_front": brothel_front,
    "claim_stake": claim_stake,
    "claim_flag": claim_flag,
    "hull_scrap_a": lambda: hull_scrap(1),
    "hull_scrap_b": lambda: hull_scrap(4),
    "crash_scar": crash_scar,
    "city_hall": city_hall,
    "leo_townhouse": leo_townhouse,
    "memorial": memorial,
    "tree_a": lambda: tree(1),
    "tree_b": lambda: tree(2),
    "feast_table": feast_table,
    "still": still,
    "sound_system": sound_system,
    "mine_cart": mine_cart,
    "bridge": bridge,
    "stella_plot": stella_plot,
    "sun_lamp": sun_lamp,
    "sun_lamp_over": sun_lamp_over,
    "mine_headgear": mine_headgear,
    "lights_span_over": lights_span_over,
    "patrol_yacht": patrol_yacht,
    "gantry": gantry,
    "antenna": antenna,
    "dish": dish,
    "earth": earth,
    "shackleton_dome": shackleton_dome,
    "lunar_ridge_a": lambda: lunar_ridge(1),
    "lunar_ridge_b": lambda: lunar_ridge(2),
    "landing_pad": landing_pad,
    "floodlight": floodlight,
    "cargo_hauler_a": lambda: cargo_hauler(1),
    "cargo_hauler_b": lambda: cargo_hauler(2),
    "fuel_tank": fuel_tank,
    "customs_sign": customs_sign,
}


def save_all(art_dir="assets/art"):
    A.set_style("frontier")
    for name, make in PROPS.items():
        path = os.path.join(art_dir, "props", name + ".png")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        img = make()
        if name.endswith("_over"):
            img.save(path)                    # glows keep their soft alpha
        else:
            A.to_palette(img).save(path)
        print("wrote", path)
    path = os.path.join(art_dir, "backdrops", "psyche_township.png")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    A.to_palette(backdrop()).save(path)
    print("wrote", path)
    path = os.path.join(art_dir, "backdrops", "luna_spaceport.png")
    A.to_palette(luna_backdrop()).save(path)
    print("wrote", path)


if __name__ == "__main__":
    save_all(sys.argv[1] if len(sys.argv) > 1 else "assets/art")
