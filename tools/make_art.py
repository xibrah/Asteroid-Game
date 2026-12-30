"""Asteroid Frontier pixel art, drawn by code.

Run from the game folder:  python tools/make_art.py
It writes every picture ART_GUIDE.md asks for into assets/art/ (tiles, furniture, characters, residents).
Every PNG it writes can be replaced by a hand-drawn one with the same name and size.
Needs Pillow (pip install pillow). Output is the same every run (fixed random seeds).
"""
import os
import random
import sys

from PIL import Image

T = 32                      # tile and sprite size, same as TILE_SIZE in the game
OUTLINE = (39, 39, 54, 255)   # #272736, the outline colour in Max's Player-idle.png

# Pear36, the palette Max's own Pixel Studio art uses (Player-idle.png, DedBiznuz.png).
# Everything drawn here is snapped to it at the end, so code art and hand art match.
PEAR36 = [int(h[i:i + 2], 16) for h in """
5e315b 8c3f5d ba6156 f2a65e ffe478 cfff70 8fde5d 3ca370 3d6e70 323e4f 322947 473b78
4b5bab 4da6ff 66ffe3 ffffeb c2c2d1 7e7e8f 606070 43434f 272736 3e2347 57294b 964253
e36956 ffb570 ff9166 eb564b b0305c 73275c 422445 5a265e 80366b bd4882 ff6b97 ffb5b5""".split() for i in (0, 2, 4)]
PEAR36 = [tuple(PEAR36[i:i + 3]) for i in range(0, len(PEAR36), 3)]



def _hexes(text):
    return [tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) for h in text.split()]


# Resurrect 64 (Lospec): warmer browns and skin tones, for the "cozy" style.
RESURRECT64 = _hexes("""
2e222f 3e3546 625565 966c6c ab947a 694f62 7f708a 9babb2 c7dcd0 ffffff 6e2727 b33831
ea4f36 f57d4a ae2334 e83b3b fb6b1d f79617 f9c22b 7a3045 9e4539 cd683d e6904e fbb954
4c3e24 676633 a2a947 d5e04b fbff86 165a4c 239063 1ebc73 91db69 cddf6c 313638 374e4a
547e64 92a984 b2ba90 0b5e65 0b8a8f 0eaf9b 30e1b9 8ff8e2 323353 484a77 4d65b4 4d9be6
8fd3ff 45293f 6b3e75 905ea9 a884f3 eaaded 753c54 a24b6f cf657f ed8099 831c5d c32454
f04f78 f68181 fca790 fdcbb0""")
# PICO-8's 16 colours, for the "retro" style.
PICO8 = _hexes("000000 1d2b53 7e2553 008751 ab5236 5f574f c2c3c7 fff1e8 ff004d ffa300 ffec27 00e436 29adff 83769c ff77a8 ffccaa")

# A: what Max saw first.  B: warmer, softer outlines, rounder faces.  C: 16 colours, no outlines.
STYLES = {
    "frontier": {"palette": PEAR36, "outline": "dark", "eyes": "dot",
                 "steel": (92, 104, 122), "rock": (126, 112, 88), "rock_floor": (98, 86, 70), "wood": (150, 96, 58)},
    "cozy": {"palette": RESURRECT64, "outline": "soft", "eyes": "big",
             "steel": (110, 104, 128), "rock": (160, 116, 86), "rock_floor": (150, 108, 108), "wood": (186, 112, 64)},
    "retro": {"palette": PICO8, "outline": "none", "eyes": "dot",
              "steel": (95, 87, 79), "rock": (171, 82, 54), "rock_floor": (95, 87, 79), "wood": (171, 82, 54)},
}
STYLE = dict(STYLES["frontier"], name="frontier")


def set_style(name):
    """Pick a look. Changes the shared material colours before anything is drawn."""
    global STYLE, STEEL, STEEL_DARK, ROCK, ROCK_FLOOR, WOOD
    STYLE = dict(STYLES[name], name=name)
    STEEL = STYLE["steel"]
    STEEL_DARK = shade(STEEL, 0.63)
    ROCK, ROCK_FLOOR, WOOD = STYLE["rock"], STYLE["rock_floor"], STYLE["wood"]


def nearest(c):
    r, g, b = c[:3]
    return min(STYLE["palette"], key=lambda p: 2 * (p[0] - r) ** 2 + 4 * (p[1] - g) ** 2 + 3 * (p[2] - b) ** 2)


def to_palette(img):
    """Snap every opaque pixel to the style's palette. Half-clear pixels (shadows, glows) keep their alpha."""
    out = img.copy()
    cache = {}
    for y in range(img.height):
        for x in range(img.width):
            c = img.getpixel((x, y))
            if c[3] == 0 or c[:3] == (0, 0, 0):
                continue
            if c[:3] not in cache:
                cache[c[:3]] = nearest(c)
            out.putpixel((x, y), cache[c[:3]] + (c[3],))
    return out
OUT_DIR = os.path.join("assets", "art")


# ---------------------------------------------------------------- helpers

def rgba(c, a=255):
    return (c[0], c[1], c[2], a) if len(c) == 3 else tuple(c)


def shade(c, f):
    """f < 1 darkens, f > 1 lightens toward white, keeps a little hue."""
    if f <= 1:
        return tuple(int(v * f) for v in c[:3])
    return tuple(int(v + (255 - v) * (f - 1)) for v in c[:3])


def ramp(c):
    """dark, mid, light versions of one colour."""
    return shade(c, 0.62), tuple(c[:3]), shade(c, 1.28)


def new(size=T):
    return Image.new("RGBA", (size, size), (0, 0, 0, 0))


OY = 0      # Characters are drawn 2px higher than their cell, so their feet touch the bottom edge.


def px(img, x, y, c):
    y += OY
    if 0 <= x < img.width and 0 <= y < img.height:
        img.putpixel((x, y), rgba(c))


def rect(img, x0, y0, x1, y1, c):
    """Filled rectangle, corners inclusive."""
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            px(img, x, y, c)


def hline(img, x0, x1, y, c):
    rect(img, x0, y, x1, y, c)


def vline(img, x, y0, y1, c):
    rect(img, x, y0, x, y1, c)


def shaded_box(img, x0, y0, x1, y1, c, round_corners=False):
    """Box lit from the top left: light left/top edge, dark right/bottom edge."""
    d, m, l = ramp(c)
    rect(img, x0, y0, x1, y1, m)
    hline(img, x0, x1, y0, l)
    vline(img, x0, y0, y1, l)
    hline(img, x0, x1, y1, d)
    vline(img, x1, y0, y1, d)
    if round_corners:
        for x, y in ((x0, y0), (x1, y0), (x0, y1), (x1, y1)):
            px(img, x, y, (0, 0, 0, 0))


def outline(img, c=OUTLINE):
    """1px outline around everything that is drawn (4 neighbours).
    dark: one dark colour.  soft: a dark shade of whatever it touches.  none: no outline."""
    if STYLE["outline"] == "none":
        return img
    src = img.copy()
    w, h = img.size
    for y in range(h):
        for x in range(w):
            if src.getpixel((x, y))[3]:
                continue
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if 0 <= nx < w and 0 <= ny < h and src.getpixel((nx, ny))[3] == 255 and src.getpixel((nx, ny))[:3] != c[:3]:
                    img.putpixel((x, y), c if STYLE["outline"] == "dark" else rgba(shade(src.getpixel((nx, ny)), 0.42)))
                    break
    return img


def speckle(img, rng, x0, y0, x1, y1, colors, count):
    for _ in range(count):
        px(img, rng.randint(x0, x1), rng.randint(y0, y1), rng.choice(colors))


def shadow(img, cx, y, half_w):
    """Soft oval floor shadow under a sprite."""
    for x in range(cx - half_w, cx + half_w + 1):
        a = 70 if abs(x - cx) < half_w - 1 else 40
        for yy in (y, y + 1):
            if img.getpixel((x, yy))[3] == 0:
                img.putpixel((x, yy), (0, 0, 0, a))


# ---------------------------------------------------------------- palette

STEEL = (92, 104, 122)
STEEL_DARK = (58, 64, 80)
ROCK = (126, 112, 88)          # same raw-metal rock colour the game uses for K/L
ROCK_FLOOR = (98, 86, 70)
WOOD = (150, 96, 58)
CYAN = (70, 220, 255)
GREEN = (60, 220, 120)
BRASS = (190, 150, 70)
ORES = {"iron": (186, 97, 86), "copper": (242, 166, 94), "titanium": (214, 218, 236)}


# ---------------------------------------------------------------- tiles

def tile_metal_floor(seed=1):
    rng = random.Random(seed)
    img = new()
    d, m, l = ramp(STEEL_DARK)
    rect(img, 0, 0, 31, 31, m)
    for ox in (0, 16):
        for oy in (0, 16):
            hline(img, ox, ox + 15, oy, l)              # plate top edge catches light
            vline(img, ox, oy, oy + 15, l)
            hline(img, ox, ox + 15, oy + 15, d)         # seam
            vline(img, ox + 15, oy, oy + 15, d)
            for rx, ry in ((2, 2), (13, 2), (2, 13), (13, 13)):
                px(img, ox + rx, oy + ry, shade(STEEL, 1.2))
                px(img, ox + rx + 1, oy + ry + 1, d)
    speckle(img, rng, 1, 1, 30, 30, [shade(m, 0.9), shade(m, 1.06)], 40)
    # grip lines on one plate
    for i in range(4, 12, 3):
        hline(img, 20, 27, 16 + i, shade(m, 0.85))
    return img



# ---------------------------------------------------------------- sheets and autotiles

def strip(makers):
    """Several versions of a tile side by side (128 x 32 for four). The game mixes them over the map."""
    out = Image.new("RGBA", (T * len(makers), T), (0, 0, 0, 0))
    for i, make in enumerate(makers):
        out.paste(make(), (i * T, 0))
    return out


def autotile(make):
    """128 x 128: 16 pieces. make(up, right, down, left) gets True where the neighbour is the same tile.
    The piece's number is up 1 + right 2 + down 4 + left 8, counted left to right, then down."""
    out = Image.new("RGBA", (T * 4, T * 4), (0, 0, 0, 0))
    for n in range(16):
        piece = make(bool(n & 1), bool(n & 2), bool(n & 4), bool(n & 8))
        out.paste(piece, ((n % 4) * T, (n // 4) * T))
    return out


def rock_texture(img, rng, c, y0=0, y1=31):
    d, m, l = ramp(c)
    rect(img, 0, y0, 31, y1, m)
    speckle(img, rng, 0, y0, 31, y1, [shade(m, 0.88), shade(m, 1.1), l], 120)
    for _ in range(3):
        cx, cy, r = rng.randint(4, 27), rng.randint(y0 + 3, max(y0 + 3, y1 - 3)), rng.randint(2, 4)
        for y in range(cy - r, cy + r + 1):
            for x in range(cx - r, cx + r + 1):
                if (x - cx) ** 2 + (y - cy) ** 2 <= r * r and y0 <= y <= y1:
                    px(img, x, y, l if (x - cx) + (y - cy) < -r // 2 else (d if (x - cx) + (y - cy) > r // 2 else m))


# ---------------------------------------------------------------- full tiles

def floor_rock(seed):
    """floor: plain carved rock, worn smooth by feet."""
    rng = random.Random(seed)
    img = new()
    d, m, l = ramp(ROCK_FLOOR)
    rect(img, 0, 0, 31, 31, m)
    speckle(img, rng, 0, 0, 31, 31, [shade(m, 0.9), shade(m, 1.08)], 90)
    for _ in range(2):
        x, y = rng.randint(2, 26), rng.randint(2, 28)
        hline(img, x, x + 3, y, d); hline(img, x + 1, x + 3, y + 1, l)
    return img


def floor_home(seed):
    """Your home's floor: warm, swept rock, so the room stands out from the grey around it."""
    rng = random.Random(seed)
    img = new()
    d, m, l = (62, 35, 71), (87, 41, 75), (115, 39, 92)       # quiet dark brown-plum, so furniture shows on it
    rect(img, 0, 0, 31, 31, m)
    speckle(img, rng, 0, 0, 31, 31, [l, d], 26)
    for _ in range(2):
        x, y = rng.randint(2, 24), rng.randint(2, 28)
        hline(img, x, x + 4, y, d); hline(img, x + 1, x + 4, y + 1, l)
    hline(img, 0, 31, 0, shade(m, 0.85)); vline(img, 0, 0, 31, shade(m, 0.85))    # faint flagstone seams
    return img


def floor_carpet(seed):
    """The Rusty Rocket's carpet: wine red with a faded gold lattice, worn in places."""
    rng = random.Random(seed)
    img = new()
    base, line, gold = (115, 39, 92), (150, 66, 83), (190, 150, 70)
    rect(img, 0, 0, 31, 31, base)
    for i in range(32):                                        # a diamond lattice, joining across tiles
        px(img, i, (i + 16) % 32, line); px(img, i, (48 - i) % 32, line)
    for x, y in ((0, 0), (16, 16), (0, 16), (16, 0)):
        px(img, x + 8, y + 8, gold)
    speckle(img, rng, 0, 0, 31, 31, [shade(base, 0.8), shade(base, 1.15)], 30)
    return img


def floor_carved(seed):
    """floor_carved: freshly carved, rough and chipped."""
    rng = random.Random(seed)
    img = new()
    d, m, l = ramp(shade(ROCK, 0.85))
    rect(img, 0, 0, 31, 31, m)
    speckle(img, rng, 0, 0, 31, 31, [shade(m, 0.85), shade(m, 1.1)], 60)
    for _ in range(4):
        x, y = rng.randint(1, 26), rng.randint(1, 29)
        hline(img, x, x + rng.randint(2, 4), y, d)
        hline(img, x + 1, x + 3, y + 1, l)
    return img


def wall_rock(up, right, down, left, seed=0, metal=False):
    """wall: seen from above at a slant. The top is the rock's upper surface;
    where there's no wall below, its front face shows."""
    rng = random.Random(seed + up + right * 2 + down * 4 + left * 8)
    img = new()
    base = STEEL if metal else ROCK
    d, m, l = ramp(base)
    face_h = 0 if down else 12
    top_y1 = 31 - face_h
    if metal:
        rect(img, 0, 0, 31, top_y1, shade(base, 0.9))
        for x in (0, 16):
            hline(img, x, x + 15, 7, shade(base, 0.75)); hline(img, x, x + 15, 23, shade(base, 0.75))
        for x, y in ((4, 3), (27, 3), (4, 19), (27, 19)):
            if y <= top_y1:
                px(img, x, y, shade(base, 1.35))
    else:
        rock_texture(img, rng, base, 0, top_y1)
    if not up:
        hline(img, 0, 31, 0, l); hline(img, 0, 31, 1, shade(base, 1.12))
    if not left:
        vline(img, 0, 0, top_y1, l)
    if not right:
        vline(img, 31, 0, top_y1, d)
    if face_h:
        fy = top_y1 + 1
        hline(img, 0, 31, fy, shade(base, 1.2))                    # lip
        rect(img, 0, fy + 1, 31, 31, shade(base, 0.62))
        if metal:
            for x in (0, 16):
                shaded_box(img, x + 1, fy + 2, x + 14, 30, shade(base, 0.7))
                hline(img, x + 4, x + 11, fy + 6, shade(base, 0.5))
        else:
            speckle(img, rng, 0, fy + 1, 31, 31, [shade(base, 0.5), shade(base, 0.72)], 40)
            for x in range(rng.randint(2, 7), 31, rng.randint(7, 10)):
                vline(img, x, fy + 2, 31, shade(base, 0.48))
        hline(img, 0, 31, 31, shade(base, 0.4))
        if not left:
            vline(img, 0, fy, 31, shade(base, 0.45))
        if not right:
            vline(img, 31, fy, 31, shade(base, 0.4))
    return img


def wall_bare_patch():
    """The smoothed spot on a home wall where a picture frame can hang."""
    img = wall_rock(True, True, False, True, seed=7)
    pale = (194, 194, 209)
    rect(img, 5, 5, 26, 28, pale)                             # smoothed flat, the size of a picture frame
    hline(img, 5, 26, 5, (255, 255, 235)); vline(img, 5, 5, 28, (255, 255, 235))
    hline(img, 5, 26, 28, (126, 126, 143)); vline(img, 26, 5, 28, (126, 126, 143))
    px(img, 15, 8, (96, 96, 112)); px(img, 16, 8, (96, 96, 112))  # a little hook
    return img


def claim_rock(seed):
    """Raw metal you can carve: rock with a metallic sheen."""
    rng = random.Random(seed)
    img = new()
    rock_texture(img, rng, (126, 112, 88) if STYLE["name"] != "retro" else ROCK)
    for _ in range(6):
        x, y = rng.randint(2, 28), rng.randint(2, 28)
        px(img, x, y, (235, 225, 190)); px(img, x + 1, y, (200, 180, 120)); px(img, x, y + 1, (170, 150, 100))
    return img


# ---------------------------------------------------------------- overlays (transparent, drawn on top of floor)

def door_piece(up, right, down, left, glow=None, open_way=False):
    """door, entrance (glow green) and exit. They come in pairs: each half knows if it's the left or right leaf."""
    img = new()
    frame = shade(STEEL, 0.55)
    top = 0 if up else 2                                       # stacked doors (in side walls) join into one tall door
    rect(img, 0, top, 31, 31, frame)
    if not up:
        hline(img, 0, 31, 2, shade(STEEL, 1.2))
    x0 = 3 if not left else 0
    x1 = 28 if not right else 31
    ly = 0 if up else 6
    if open_way:
        rect(img, x0, ly, x1, 31, (24, 20, 34))
        for i in range(4):                                     # light spilling out
            hline(img, x0, x1, 28 - i * 5, shade((255, 228, 120), 0.5 + i * 0.12))
        if not up:
            hline(img, x0, x1, 4, (230, 80, 70))
        return img
    leaf = shade(glow, 0.55) if glow else (120, 110, 96)
    ld, lm, ll = ramp(leaf)
    rect(img, x0, ly, x1, 31, lm)
    vline(img, x0, ly, 31, ll); vline(img, x1, ly, 31, ld)
    if not up:
        hline(img, x0, x1, ly, ll)
    if not down:
        hline(img, x0, x1, 31, ld)
    if left and not right:
        vline(img, 31, ly, 31, OUTLINE)
    if not left and not right:
        vline(img, 15, ly, 31, OUTLINE)
    if glow:
        gd, gm, gl = ramp(glow)
        if not up:
            hline(img, 0, 31, 4, gl); hline(img, 0, 31, 3, gm)
        cx = 12 if right and not left else (19 if left and not right else 15)
        for y in range(11, 28, 5):
            px(img, cx - 1, y, gl); px(img, cx, y + 1, gl); px(img, cx - 1, y + 2, gl)
    else:
        if not up:
            hline(img, 0, 31, 4, (230, 170, 60))
        hx = 26 if right and not left else (5 if left and not right else 13)
        if not (down and not up):                              # one handle per door, not one per tile
            rect(img, hx, 17, hx + 1, 21, BRASS)
    return img


def table_piece(up, right, down, left, top=None, front=None, ribs=True):
    """table and counter: the top joins up with its neighbours; legs show at the front."""
    top = top or WOOD
    front = front or shade(top, 0.6)
    img = new()
    d, m, l = ramp(top)
    y0 = 0 if up else 6
    y1 = 31 if down else 21
    xa = 0 if left else 2
    xb = 31 if right else 29
    rect(img, xa, y0, xb, y1, m)
    if ribs:
        for x in range(xa + 3, xb, 6):
            vline(img, x, y0 + 1, y1 - 1, shade(top, 0.9))
    else:
        rng = random.Random(up + right * 2 + down * 4 + left * 8)
        speckle(img, rng, xa + 1, y0 + 1, xb - 1, y1 - 1, [shade(top, 1.15)], 6)
    if not up:
        hline(img, xa, xb, y0, l)
    if not left:
        vline(img, xa, y0, y1, l)
    if not right:
        vline(img, xb, y0, y1, d)
    if not down and not ribs:                                 # a counter: solid front panel down to the floor
        rect(img, xa, 22, xb, 30, front); hline(img, xa, xb, 22, shade(front, 1.3)); hline(img, xa, xb, 30, shade(front, 0.6))
        for x in range(xa + 4, xb, 8):
            vline(img, x, 24, 29, shade(front, 0.75))
    elif not down:
        rect(img, xa, 22, xb, 24, front)
        if not left:
            rect(img, xa + 1, 25, xa + 3, 30, shade(front, 0.8))
        if not right:
            rect(img, xb - 3, 25, xb - 1, 30, shade(front, 0.8))
        shadow(img, 16, 30, 10)
    return outline(img)


def counter_piece(up, right, down, left):
    return table_piece(up, right, down, left, top=(67, 67, 79), front=(150, 66, 83), ribs=False)


def ov_chair():
    img = new()
    d, m, l = ramp((200, 110, 70))
    rect(img, 10, 6, 21, 15, m); hline(img, 10, 21, 6, l); hline(img, 11, 20, 10, d)
    rect(img, 9, 16, 22, 20, l); rect(img, 9, 21, 22, 22, d)
    rect(img, 10, 23, 11, 28, shade(STEEL, 0.8)); rect(img, 20, 23, 21, 28, shade(STEEL, 0.8))
    shadow(img, 16, 29, 7)
    return outline(img)


def ov_bed():
    img = new()
    rect(img, 5, 3, 26, 29, (110, 84, 64))
    shaded_box(img, 6, 4, 25, 10, (235, 232, 220))
    rect(img, 6, 12, 25, 28, (90, 140, 120)); hline(img, 6, 25, 12, shade((90, 140, 120), 1.3))
    for y in (16, 20, 24):
        hline(img, 7, 24, y, shade((90, 140, 120), 0.8))
    return outline(img)


def ov_storage():
    """Crates."""
    img = new()
    c = (160, 120, 80)
    shaded_box(img, 3, 13, 18, 29, c)
    vline(img, 10, 14, 28, shade(c, 0.6)); hline(img, 4, 17, 21, shade(c, 0.6))
    shaded_box(img, 14, 4, 28, 18, shade(c, 1.12))
    vline(img, 21, 5, 17, shade(c, 0.7)); hline(img, 15, 27, 11, shade(c, 0.7))
    shaded_box(img, 19, 19, 29, 29, (90, 110, 140))
    hline(img, 21, 27, 23, (240, 200, 70))
    return outline(img)


def ov_store_shelf():
    """The general store's shelves: tins, boxes and jars."""
    img = new()
    rng = random.Random(11)
    rect(img, 3, 1, 28, 29, shade(WOOD, 0.45)); vline(img, 3, 1, 29, shade(WOOD, 1.1)); vline(img, 28, 1, 29, shade(WOOD, 0.6))
    for y in (10, 19, 28):
        rect(img, 3, y, 28, y + 1, WOOD); hline(img, 3, 28, y, shade(WOOD, 1.3))
        x = 5
        while x < 25:
            w, h = rng.randint(2, 4), rng.randint(4, 7)
            c = rng.choice(((235, 86, 75), (77, 166, 255), (143, 222, 93), (255, 228, 120), (194, 194, 209), (242, 166, 94)))
            rect(img, x, y - h, x + w - 1, y - 1, c); vline(img, x, y - h, y - 1, shade(c, 1.25))
            x += w + 1
    return outline(img)


def ov_bottles():
    """The bar's back shelf, full of bottles."""
    img = new()
    rng = random.Random(12)
    rect(img, 2, 1, 29, 29, shade(WOOD, 0.4))
    for y in (13, 28):
        rect(img, 2, y, 29, y + 1, WOOD); hline(img, 2, 29, y, shade(WOOD, 1.3))
        for x in range(4, 27, 4):
            c = rng.choice(((60, 163, 112), (176, 48, 92), (242, 166, 94), (77, 166, 255), (255, 228, 120)))
            h = rng.randint(8, 11)
            rect(img, x, y - h + 3, x + 2, y - 1, c); rect(img, x + 1, y - h, x + 1, y - h + 2, shade(c, 0.7))
            vline(img, x, y - h + 4, y - 2, shade(c, 1.4))
            hline(img, x, x + 2, y - 4, (255, 255, 235))       # label
    return outline(img)


def ov_machinery(seed=3):
    rng = random.Random(seed)
    img = new()
    shaded_box(img, 3, 4, 28, 28, shade(STEEL, 0.9))
    rect(img, 6, 7, 25, 14, (20, 30, 40))
    for x in range(7, 25, 2):
        vline(img, x, 14 - rng.randint(1, 6), 13, (70, 220, 140))
    for i, c in enumerate(((230, 70, 70), (240, 200, 60), (70, 220, 140), (80, 160, 255))):
        rect(img, 7 + i * 5, 18, 8 + i * 5, 19, c)
    for y in (22, 24, 26):
        hline(img, 6, 25, y, shade(STEEL, 0.6))
    shadow(img, 16, 29, 12)
    return outline(img)


def ov_glass():
    img = new()
    for y in range(2, 31):
        for x in range(1, 31):
            img.putpixel((x, y), (150, 210, 240, 110))
    for i in range(6):
        px(img, 6 + i, 6 + i, (255, 255, 255)); px(img, 9 + i, 6 + i, (220, 240, 255))
    rect(img, 0, 0, 31, 2, shade(STEEL, 0.8)); rect(img, 0, 29, 31, 31, shade(STEEL, 0.6))
    vline(img, 0, 0, 31, shade(STEEL, 0.7)); vline(img, 31, 0, 31, shade(STEEL, 0.5))
    return img


def ov_cell():
    img = new()
    rect(img, 0, 0, 31, 2, shade(STEEL, 0.9)); rect(img, 0, 29, 31, 31, shade(STEEL, 0.6))
    for x in range(2, 31, 5):
        vline(img, x, 3, 28, shade(STEEL, 1.15)); vline(img, x + 1, 3, 28, shade(STEEL, 0.6))
    hline(img, 0, 31, 15, shade(STEEL, 0.8))
    return img


def ov_window(seed=4):
    rng = random.Random(seed)
    img = new()
    rect(img, 1, 1, 30, 30, shade(STEEL, 0.8))
    rect(img, 4, 4, 27, 27, (14, 14, 30))
    for _ in range(14):
        px(img, rng.randint(5, 26), rng.randint(5, 26), rng.choice(((255, 255, 255), (180, 200, 255), (255, 230, 160))))
    rect(img, 18, 16, 22, 20, (200, 120, 80)); px(img, 18, 16, (240, 180, 130))       # a planet
    vline(img, 15, 4, 27, shade(STEEL, 0.65)); hline(img, 4, 27, 15, shade(STEEL, 0.65))
    hline(img, 1, 30, 1, shade(STEEL, 1.3))
    return outline(img)


def ov_exhibit():
    img = new()
    shaded_box(img, 8, 17, 23, 28, (200, 200, 210))
    hline(img, 6, 25, 17, (235, 235, 240))
    rect(img, 12, 7, 19, 16, (170, 92, 60)); rect(img, 13, 6, 17, 6, (190, 110, 70))   # an ore relic
    px(img, 14, 9, (240, 210, 120)); px(img, 17, 12, (240, 210, 120))
    hline(img, 10, 21, 22, BRASS)
    shadow(img, 16, 29, 9)
    return outline(img)


def ov_worker_robot():
    img = new()
    c = (230, 190, 60)
    shaded_box(img, 9, 10, 22, 22, c)
    rect(img, 11, 13, 20, 16, (30, 30, 40)); rect(img, 12, 14, 13, 15, (90, 230, 230)); rect(img, 18, 14, 19, 15, (90, 230, 230))
    rect(img, 8, 23, 23, 26, shade(STEEL, 0.6))
    for x in (9, 13, 17, 21):
        px(img, x, 24, shade(STEEL, 1.2))
    vline(img, 16, 6, 9, shade(STEEL, 0.8)); px(img, 16, 5, (240, 80, 80))
    shadow(img, 16, 28, 9)
    return outline(img)


def ov_hangar():
    img = new()
    for i in range(0, 32, 8):
        for y in range(0, 32):
            for x in range(32):
                if (x + y + i) % 16 < 4 and (y < 4 or y > 27):
                    px(img, x, y, (230, 190, 50))
    rect(img, 6, 10, 25, 21, shade(STEEL, 0.75))
    rect(img, 8, 12, 23, 19, shade(STEEL, 0.55))
    hline(img, 10, 21, 15, (230, 190, 50))
    return img


def ov_charger():
    """A solid glowing pad with a lightning bolt, easy to spot."""
    img = new()
    d, m, l = ramp(CYAN)
    for y in range(3, 29):
        for x in range(3, 29):
            r = (x - 15.5) ** 2 + (y - 15.5) ** 2
            if r <= 156:
                px(img, x, y, shade(STEEL, 0.5) if r > 132 else (m if r > 110 else (30, 90, 120)))
    bolt = [(18, 6), (17, 7), (16, 8), (15, 9), (14, 10), (13, 11), (12, 12), (12, 13), (13, 13), (14, 13), (15, 13),
            (16, 13), (17, 13), (18, 13), (19, 13), (18, 14), (17, 15), (16, 16), (15, 17), (14, 18), (13, 19)]
    for x, y in bolt:
        px(img, x, y + 3, (255, 255, 235)); px(img, x + 1, y + 3, l)
    return outline(img)


def ov_power_meter():
    img = new()
    shaded_box(img, 9, 5, 22, 27, BRASS)
    rect(img, 11, 8, 20, 13, (20, 40, 30))
    hline(img, 12, 17, 11, GREEN); px(img, 18, 11, (255, 220, 80))
    for i, c in enumerate(((220, 60, 60), (240, 200, 60), GREEN)):
        rect(img, 11 + i * 4, 17, 12 + i * 4, 18, c)
    vline(img, 15, 21, 25, shade(BRASS, 0.6))
    shadow(img, 16, 28, 7)
    return outline(img)


def ov_vein(ore, seed):
    """A boulder with ore in it, sitting on the floor. ore=None: rubble you just dug."""
    rng = random.Random(seed)
    img = new()
    d, m, l = ramp(ROCK)
    cx, cy = 16, 17
    if ore is None:
        for _ in range(9):
            x, y = rng.randint(6, 23), rng.randint(16, 26)
            rect(img, x, y, x + 2, y + 1, rng.choice((d, m, l)))
        shadow(img, 16, 28, 10)
        return outline(img)
    for y in range(4, 29):
        for x in range(3, 29):
            e = ((x - cx) / 13) ** 2 + ((y - cy) / 11.5) ** 2
            if e <= 1 + rng.uniform(-.06, .06):
                k = (x - cx) * .6 + (y - cy)
                px(img, x, y, l if k < -6 else (d if k > 5 else m))
    speckle(img, rng, 6, 8, 25, 25, [shade(m, 0.85), shade(m, 1.1)], 30)
    od, om, ol = ramp(ORES[ore])
    for _ in range(6):
        x, y = rng.randint(8, 21), rng.randint(9, 22)
        rect(img, x, y, x + 2, y + 1, om); px(img, x, y, ol); px(img, x + 2, y + 1, od)
        if ore == "titanium":
            px(img, x + 1, y, (255, 255, 255))
    shadow(img, 16, 29, 11)
    return outline(img)


def ov_heap(seed, picked=False):
    """A heap of scrap: plates, pipes and dead electronics. picked: it's been gone through today, and lies flat."""
    rng = random.Random(seed)
    img = new()
    colors = [shade(STEEL, .5), shade(STEEL, .8), shade(STEEL, 1.1), shade(ROCK, .8), (150, 70, 60), (60, 90, 150), (190, 150, 60)]
    top = 19 if picked else 4
    for y in range(29, top, -1):
        half = 14 * min(1, ((y - top) / (29 - top)) ** .55)
        for _ in range(3):
            x = int(16 + rng.uniform(-half, half))
            wide, tall = rng.choice(((4, 2), (2, 5), (3, 3), (6, 1), (1, 6)))
            color = rng.choice(colors)
            rect(img, max(2, x - wide // 2), max(top, y - tall), min(29, x + wide // 2), y - 1, color)
            hline(img, max(2, x - wide // 2), min(29, x + wide // 2), max(top, y - tall), shade(color, 1.25))
    if not picked:                                      # A dead screen, and a wire
        x, y = rng.randint(9, 17), rng.randint(15, 20)
        rect(img, x, y, x + 6, y + 5, shade(STEEL, .45))
        rect(img, x + 1, y + 1, x + 5, y + 4, (40, 90, 90))
        vline(img, rng.randint(12, 20), 8, 14, (220, 90, 60))
    shadow(img, 16, 29, 13)
    return outline(img)


def ov_regolith(seed):
    """Luna's ground, away from the fused apron: grey dust and small stones."""
    rng = random.Random(seed)
    img = new()
    rect(img, 0, 0, 31, 31, (92, 92, 102))
    speckle(img, rng, 0, 0, 31, 31, [(84, 84, 94), (100, 100, 110), (88, 88, 98)], 90)
    for _ in range(3):
        x, y = rng.randint(3, 27), rng.randint(3, 27)
        rect(img, x, y, x + 1, y, (116, 116, 126)); hline(img, x, x + 1, y + 1, (70, 70, 80))
    return img


def ov_helm(lit):
    img = new()
    shaded_box(img, 4, 8, 27, 27, shade(STEEL, 0.85))
    rect(img, 6, 3, 25, 10, (30, 30, 40))
    if lit:
        rect(img, 7, 4, 24, 9, (40, 110, 150)); hline(img, 9, 20, 6, (140, 240, 255)); px(img, 22, 7, (255, 220, 80))
    else:
        for i in range(5):
            px(img, 9 + i * 3, 5 + i % 2 * 2, (80, 80, 90))
    for i, c in enumerate(((230, 70, 70), (240, 200, 60), (70, 220, 140))):
        rect(img, 8 + i * 6, 14, 10 + i * 6, 15, c if lit else shade(c, 0.4))
    rect(img, 12, 19, 19, 23, shade(STEEL, 0.6)); vline(img, 15, 17, 22, shade(STEEL, 1.3))
    shadow(img, 16, 29, 12)
    return outline(img)


def ov_hull(fixed):
    img = new()
    if fixed:
        shaded_box(img, 7, 7, 24, 24, shade(STEEL, 1.05))
        for x, y in ((9, 9), (22, 9), (9, 22), (22, 22)):
            px(img, x, y, shade(STEEL, 1.5))
        for x in range(8, 24, 2):
            px(img, x, 7, (255, 200, 90))
        return outline(img)
    rng = random.Random(5)
    for y in range(6, 27):
        for x in range(6, 27):
            if (x - 16) ** 2 + (y - 16) ** 2 < 60 + rng.randint(-10, 10):
                px(img, x, y, (12, 10, 20))
    for _ in range(4):                                        # torn edges
        x, y = rng.randint(7, 24), rng.randint(7, 24)
        hline(img, x, x + 2, y, shade(STEEL, 1.2))
    for x, y in ((24, 8), (25, 7), (8, 24), (23, 25)):
        px(img, x, y, (255, 120, 60))
    for _ in range(6):
        px(img, rng.randint(4, 28), rng.randint(4, 28), (255, 80, 60))
    return img


def ov_power(fixed):
    img = new()
    shaded_box(img, 4, 10, 13, 22, BRASS); shaded_box(img, 19, 10, 28, 22, BRASS)
    if fixed:
        rect(img, 13, 15, 19, 17, (60, 60, 70)); hline(img, 13, 19, 16, GREEN)
        rect(img, 7, 13, 9, 14, GREEN); rect(img, 22, 13, 24, 14, GREEN)
    else:
        rect(img, 13, 15, 15, 17, (60, 60, 70)); rect(img, 18, 17, 19, 19, (60, 60, 70))
        for x, y in ((16, 14), (17, 12), (15, 19), (17, 18), (16, 16)):
            px(img, x, y, (255, 240, 80))
        rect(img, 7, 13, 9, 14, (220, 60, 60)); rect(img, 22, 13, 24, 14, (220, 60, 60))
    shadow(img, 16, 25, 12)
    return outline(img)


# ---------------------------------------------------------------- furniture

def canvas(w, h):
    return Image.new("RGBA", (w, h), (0, 0, 0, 0))


def f_locker():
    img = canvas(32, 48)
    c = (70, 110, 150)
    shaded_box(img, 6, 4, 25, 45, c)
    vline(img, 15, 5, 44, shade(c, 0.55)); vline(img, 16, 5, 44, shade(c, 1.2))
    for x in (8, 18):
        for y in (8, 10, 12):
            hline(img, x, x + 5, y, shade(c, 0.6))
    rect(img, 13, 24, 13, 28, (230, 230, 230)); rect(img, 18, 24, 18, 28, (230, 230, 230))
    hline(img, 6, 25, 4, shade(c, 1.35))
    return outline(img)


def f_charging_dock():
    img = canvas(32, 48)
    shaded_box(img, 7, 3, 24, 41, shade(STEEL, 0.95))
    rect(img, 10, 7, 21, 13, (20, 40, 50))
    for i in range(4):
        rect(img, 11 + i * 3, 9, 12 + i * 3, 11, CYAN if i < 3 else (40, 80, 90))
    rect(img, 9, 17, 22, 34, (30, 60, 80))
    for y in range(18, 34, 3):
        hline(img, 10, 21, y, shade(CYAN, 0.5))
    for x, y in ((16, 21), (15, 23), (14, 25), (16, 25), (17, 25), (16, 27), (15, 29)):
        px(img, x, y, shade(CYAN, 1.2))
    rect(img, 4, 42, 27, 45, shade(STEEL, 0.6))
    hline(img, 5, 26, 42, CYAN)
    return outline(img)


def f_table():
    img = canvas(64, 40)
    d, m, l = ramp(WOOD)
    rect(img, 3, 6, 60, 25, m); hline(img, 3, 60, 6, l)
    for x in range(8, 58, 7):
        vline(img, x, 7, 24, shade(WOOD, 0.88))
    rect(img, 3, 26, 60, 29, d)
    rect(img, 5, 30, 8, 38, d); rect(img, 55, 30, 58, 38, d)
    rect(img, 24, 10, 30, 14, (230, 230, 220)); rect(img, 26, 11, 28, 12, (120, 70, 40))   # a cup
    return outline(img)


def f_chair():
    img = canvas(32, 40)
    d, m, l = ramp((200, 110, 70))
    rect(img, 10, 3, 21, 20, m); hline(img, 10, 21, 3, l); hline(img, 11, 20, 8, d); hline(img, 11, 20, 13, d)
    rect(img, 9, 21, 22, 27, l); rect(img, 9, 28, 22, 29, d)
    rect(img, 10, 30, 11, 38, shade(STEEL, 0.8)); rect(img, 20, 30, 21, 38, shade(STEEL, 0.8))
    return outline(img)


def f_shelf():
    img = canvas(64, 56)
    d, m, l = ramp(WOOD)
    rect(img, 3, 2, 60, 53, d)
    rect(img, 5, 4, 58, 51, shade(WOOD, 0.45))
    rng = random.Random(8)
    for y in (17, 33, 49):
        rect(img, 4, y, 59, y + 2, m); hline(img, 4, 59, y, l)
        x = 6
        while x < 54:                                         # books, jars, ore samples
            w = rng.randint(2, 4)
            h = rng.randint(7, 12)
            c = rng.choice(((180, 70, 60), (60, 110, 170), (70, 140, 90), (220, 180, 70), (140, 90, 160), (200, 200, 210)))
            rect(img, x, y - h, x + w - 1, y - 1, c); vline(img, x, y - h, y - 1, shade(c, 1.25))
            x += w + rng.randint(0, 3)
    vline(img, 3, 2, 53, l); hline(img, 3, 60, 2, l)
    return outline(img)


def f_lamp():
    img = canvas(32, 56)
    warm = (255, 210, 120)
    rect(img, 10, 4, 21, 13, warm); hline(img, 10, 21, 4, (255, 240, 200)); hline(img, 9, 22, 13, shade(warm, 0.75))
    vline(img, 15, 14, 50, shade(STEEL, 0.7)); vline(img, 16, 14, 50, STEEL)
    rect(img, 11, 51, 20, 53, STEEL_DARK); hline(img, 11, 20, 51, STEEL)
    return outline(img)


def f_rug():
    img = canvas(96, 64)
    c1, c2, c3 = (170, 60, 70), (230, 180, 90), (60, 100, 150)
    rect(img, 4, 6, 91, 57, c1)
    rect(img, 8, 10, 87, 53, c2)
    rect(img, 10, 12, 85, 51, c1)
    for x in range(14, 84, 6):                                # a row of little diamonds along each edge
        for y in (16, 47):
            px(img, x, y - 1, c2); px(img, x - 1, y, c2); px(img, x + 1, y, c2); px(img, x, y + 1, c2); px(img, x, y, c3)
    for y in range(22, 42):                                   # one big diamond in the middle
        w = 18 - abs(y - 31.5) * 1.8
        for x in range(int(48 - w), int(48 + w) + 1):
            edge = abs(x - 48) > w - 2
            px(img, x, y, c2 if edge else c3)
    rect(img, 46, 30, 49, 33, c2)
    for x in range(6, 90, 3):                                 # fringe
        vline(img, x, 3, 5, (240, 230, 200)); vline(img, x, 58, 60, (240, 230, 200))
    return img


def f_wall_frame():
    img = canvas(32, 32)
    shaded_box(img, 6, 8, 25, 26, BRASS)
    rect(img, 8, 10, 23, 24, (40, 50, 90))
    rect(img, 8, 19, 23, 24, (170, 92, 60))                   # a picture of Psyche's horizon
    for x, y in ((11, 12), (19, 13), (15, 15), (21, 11)):
        px(img, x, y, (255, 255, 255))
    rect(img, 16, 13, 18, 15, (230, 200, 120))
    vline(img, 15, 4, 7, shade(BRASS, 0.6)); px(img, 15, 3, shade(BRASS, 1.3))
    return outline(img)


def f_plant():
    img = canvas(32, 40)
    d, m, l = ramp((80, 170, 90))
    rng = random.Random(9)
    for _ in range(36):
        x, y = rng.randint(8, 22), rng.randint(3, 24)
        rect(img, x, y, x + 1, y + 1, rng.choice((d, m, m, l)))
    shaded_box(img, 10, 25, 21, 37, (190, 110, 70)); hline(img, 9, 22, 25, shade((190, 110, 70), 1.25))
    return outline(img)


def f_bed():
    img = canvas(32, 64)
    rect(img, 4, 2, 27, 61, (110, 84, 64))
    shaded_box(img, 5, 4, 26, 13, (235, 232, 220))
    rect(img, 5, 16, 26, 58, (90, 140, 120)); hline(img, 5, 26, 16, shade((90, 140, 120), 1.3))
    for y in range(22, 58, 6):
        hline(img, 6, 25, y, shade((90, 140, 120), 0.8))
    rect(img, 4, 59, 27, 61, shade((110, 84, 64), 0.6))
    return outline(img)


# ---------------------------------------------------------------- people: walking sheets
#
# Every person is a sheet of 4 x 4 pictures, 32 wide and 44 tall. Rows: facing down, left, right, up.
# Columns: standing, left foot forward, standing with a breath, right foot forward.
# A person is drawn in layers (body, clothes, hair, extras), so neighbours can be mixed and matched.

FACINGS = ("down", "left", "right", "up")
UNDERSUIT = (88, 90, 104)
BOOTS = (60, 48, 48)
EYE = (30, 24, 40)


class Pose:
    def __init__(self, facing, step):
        self.facing = facing                      # down, right or up. Left is right, mirrored.
        self.u = 1 if step == 2 else 0            # breathing: the upper body sinks a pixel
        self.lift_l = 1 if step == 3 else 0       # front and back: the foot behind lifts
        self.lift_r = 1 if step == 1 else 0
        self.stride = {0: 0, 1: 2, 2: 0, 3: -2}[step]
        self.swing = {0: 0, 1: 1, 2: 0, 3: -1}[step]


# People are drawn in a 32 x 32 box, then made taller so they stand right next to furniture:
# the head stays as it is, the body gets 4 more rows and the legs twice as many.
BODY_ROWS = list(range(0, 17)) + [r for r in range(17, 25) for _ in range(2 if r % 2 else 1)] + \
    [r for r in range(25, 30) for _ in range(2)] + [30, 31]
CELL_H = 44                                                   # 32 wide and 32 to 48 tall, says ART_GUIDE.md


def tallify(frame):
    out = Image.new("RGBA", (T, CELL_H), (0, 0, 0, 0))
    top = CELL_H - len(BODY_ROWS)
    for y, source in enumerate(BODY_ROWS):
        out.paste(frame.crop((0, source, T, source + 1)), (0, top + y))
    return out


def sheet(draw):
    """draw(pose) -> 32 x 32 picture. Returns the 128 x 176 sheet: 4 directions down, 4 steps across."""
    global OY
    out = Image.new("RGBA", (T * 4, CELL_H * 4), (0, 0, 0, 0))
    for row, facing in enumerate(FACINGS):
        for col in range(4):
            OY = 2
            try:
                frame = draw(Pose("right" if facing == "left" else facing, col))
            finally:
                OY = 0
            if facing == "left":
                frame = frame.transpose(Image.FLIP_LEFT_RIGHT)
            out.paste(tallify(frame), (col * T, row * CELL_H))
    return out


def stack(*layers):
    out = layers[0].copy()
    for layer in layers[1:]:
        out.alpha_composite(layer)
    return out


# ---- human body: skin, face, undersuit, boots

def body_layer(p, skin):
    img = new()
    sd, sm, sl = SKIN_RAMP.get(skin) or ramp(skin)
    u = p.u
    if p.facing in ("down", "up"):
        for x0, lift in ((12, p.lift_l), (17, p.lift_r)):
            rect(img, x0, 23, x0 + 2, 27 - lift, UNDERSUIT); vline(img, x0 + 2, 23, 27 - lift, shade(UNDERSUIT, 0.7))
            bx = x0 - 1 if x0 == 12 else x0
            rect(img, bx, 28 - lift, bx + 3, 29 - lift, BOOTS); hline(img, bx, bx + 3, 28 - lift, shade(BOOTS, 1.4))
        rect(img, 10, 14 + u, 21, 23, UNDERSUIT)
        vline(img, 10, 15 + u, 23, shade(UNDERSUIT, 1.25)); vline(img, 21, 15 + u, 23, shade(UNDERSUIT, 0.7))
        for x0, off in ((8, -p.swing), (22, p.swing)):
            rect(img, x0, 15 + u, x0 + 1, 21 + u + off, UNDERSUIT)
            rect(img, x0, 22 + u + off, x0 + 1, 23 + u + off, sm if x0 == 8 else sd)
        rect(img, 14, 12 + u, 17, 13 + u, sd)
        rect(img, 11, 3 + u, 20, 12 + u, sm)
        vline(img, 11, 4 + u, 11 + u, sl); vline(img, 20, 4 + u, 11 + u, sd); hline(img, 12, 19, 12 + u, sd)
        for x, y in ((11, 3), (20, 3), (11, 12), (20, 12)):
            px(img, x, y + u, (0, 0, 0, 0))
        px(img, 10, 8 + u, sm); px(img, 21, 8 + u, sd)
        if p.facing == "down":
            for x in (13, 18):
                rect(img, x, 8 + u, x, 9 + u, EYE)
            hline(img, 15, 16, 11 + u, sd)
            if skin == SKIN[0]:
                px(img, 12, 10 + u, (255, 145, 102)); px(img, 19, 10 + u, (255, 145, 102))
        else:
            hline(img, 13, 18, 12 + u, sd)                    # back of the neck
    else:   # facing right
        s = p.stride
        for x0, far in ((14 - s, True), (14 + s, False)):     # far leg first, then near
            c = shade(UNDERSUIT, 0.72) if far else UNDERSUIT
            rect(img, x0, 23, x0 + 2, 27, c)
            rect(img, x0, 28, x0 + 3, 29, shade(BOOTS, 0.8) if far else BOOTS)
            hline(img, x0, x0 + 3, 28, shade(BOOTS, 1.3))
        rect(img, 12, 14 + u, 19, 23, UNDERSUIT)
        vline(img, 12, 15 + u, 23, shade(UNDERSUIT, 0.75)); vline(img, 19, 15 + u, 23, shade(UNDERSUIT, 1.2))
        ax = 15 + p.swing
        rect(img, ax, 15 + u, ax + 1, 21 + u, shade(UNDERSUIT, 1.1))
        rect(img, ax, 22 + u, ax + 1, 23 + u, sm)
        rect(img, 14, 12 + u, 16, 13 + u, sd)
        rect(img, 12, 3 + u, 19, 12 + u, sm)
        vline(img, 12, 4 + u, 11 + u, sd); vline(img, 19, 4 + u, 10 + u, sl)
        for x, y in ((12, 3), (19, 3), (12, 12), (19, 12)):
            px(img, x, y + u, (0, 0, 0, 0))
        px(img, 20, 9 + u, sm)                                # nose
        rect(img, 17, 8 + u, 17, 9 + u, EYE)
        px(img, 18, 11 + u, sd)
        rect(img, 14, 7 + u, 14, 9 + u, sd)                   # ear
    return outline(img)


# ---- clothes

def clothes_layer(p, top, style, pants):
    """style: suit, jacket, vest, apron, jumpsuit, coat, overalls, chef, harness, uniform, navy, union"""
    img = new()
    td, tm, tl = ramp(top)
    pd, pm, pl = ramp(pants)
    u = p.u
    shirt = (225, 220, 205)
    if style in ("jumpsuit", "overalls"):
        pd, pm, pl = (td, tm, tl)
    if p.facing in ("down", "up"):
        for x0, lift in ((12, p.lift_l), (17, p.lift_r)):
            rect(img, x0, 23, x0 + 2, 27 - lift, pm); vline(img, x0 + 2, 23, 27 - lift, pd)
        body_c = shirt if style == "overalls" else tm
        rect(img, 10, 14 + u, 21, 23, body_c)
        vline(img, 10, 15 + u, 23, shade(body_c, 1.2)); vline(img, 21, 15 + u, 23, shade(body_c, 0.7))
        hline(img, 11, 20, 23, shade(body_c, 0.7))
        sleeve = shirt if style in ("vest", "overalls") else (tm if style != "chef" else (240, 240, 235))
        for x0, off in ((8, -p.swing), (22, p.swing)):
            rect(img, x0, 15 + u, x0 + 1, 21 + u + off, sleeve if x0 == 8 else shade(sleeve, 0.8))
        front = p.facing == "down"
        if style == "suit" and front:
            rect(img, 14, 14 + u, 17, 19 + u, shirt); rect(img, 15, 15 + u, 16, 20 + u, (150, 30, 40))
        elif style == "jacket":
            if front:
                vline(img, 15, 14 + u, 23, td); vline(img, 16, 14 + u, 23, tl)
            rect(img, 13, 14 + u, 18, 15 + u, shade(top, 1.4))
        elif style == "vest":
            if front:
                rect(img, 13, 14 + u, 18, 23, shirt); vline(img, 15, 15 + u, 23, shade(top, 0.8))
        elif style == "apron":
            if front:
                rect(img, 12, 16 + u, 19, 26, shirt); hline(img, 12, 19, 16 + u, (255, 255, 245))
                rect(img, 14, 19 + u, 17, 21 + u, shade(shirt, 0.85))
            else:
                hline(img, 10, 21, 19 + u, shirt); rect(img, 15, 19 + u, 16, 21 + u, shirt)
        elif style == "jumpsuit":
            hline(img, 10, 21, 20 + u, shade(top, 0.55)); rect(img, 15, 20 + u, 16, 20 + u, BRASS)
            if front:
                rect(img, 18, 16 + u, 20, 17 + u, shade(top, 1.35))
            for x0, lift in ((12, p.lift_l), (17, p.lift_r)):
                hline(img, x0, x0 + 2, 25 - lift, (235, 235, 200))         # reflective stripe
        elif style == "coat":
            rect(img, 10, 23, 21, 26, tm); vline(img, 21, 23, 26, td); vline(img, 10, 23, 26, tl)
            if front:
                vline(img, 15, 14 + u, 26, td); px(img, 14, 17 + u, BRASS); px(img, 14, 21 + u, BRASS)
            rect(img, 13, 14 + u, 18, 15 + u, shade(top, 1.3))
        elif style == "overalls":
            rect(img, 12, 17 + u, 19, 23, tm) if front else rect(img, 11, 17 + u, 20, 23, tm)
            vline(img, 12, 14 + u, 17 + u, td); vline(img, 19, 14 + u, 17 + u, td)
            hline(img, 10, 21, 22, (120, 80, 50)); px(img, 13, 22, BRASS); px(img, 19, 22, (180, 180, 190))
        elif style == "chef":
            rect(img, 10, 14 + u, 21, 23, (240, 240, 235)); vline(img, 21, 15 + u, 23, (200, 200, 195))
            if front:
                for y in (16, 19, 22):
                    px(img, 13, y + u, (120, 120, 130)); px(img, 18, y + u, (120, 120, 130))
        elif style == "uniform":                                            # Earth customs: badge, collar, belt
            hline(img, 10, 21, 21 + u, (39, 39, 54)); px(img, 15, 21 + u, BRASS); px(img, 16, 21 + u, BRASS)
            for x0 in (8, 22):
                px(img, x0, 16 + u, BRASS); px(img, x0 + 1, 16 + u, BRASS)          # gold epaulettes
            if front:
                rect(img, 14, 14 + u, 17, 15 + u, shirt); vline(img, 15, 16 + u, 20 + u, td)
                rect(img, 18, 16 + u, 19, 17 + u, (255, 228, 120))
        elif style == "navy":                                               # Earth Republican Navy: pale tunic, blue collar, gold
            rect(img, 11, 14 + u, 20, 15 + u, (75, 91, 171))
            for x0 in (8, 22):
                rect(img, x0, 15 + u, x0 + 1, 16 + u, (255, 228, 120))             # shoulder boards
                px(img, x0, 20 + u, (255, 228, 120)); px(img, x0 + 1, 20 + u, (255, 228, 120))  # cuff rings
            hline(img, 10, 21, 22, (75, 91, 171))
            if front:
                for y in (17, 19, 21):
                    px(img, 13, y + u, BRASS); px(img, 18, y + u, BRASS)           # double-breasted
                rect(img, 17, 16 + u, 18, 16 + u, (235, 86, 75))                   # a ribbon bar
            for x0, lift in ((12, p.lift_l), (17, p.lift_r)):
                vline(img, x0 + 2, 23, 27 - lift, (235, 86, 75))                   # red trouser stripe
        elif style == "union":                                              # Pallas: black work jacket, red scarf and armband
            for x0 in (8, 22):
                rect(img, x0, 17 + u, x0 + 1, 18 + u, (235, 86, 75)); hline(img, x0, x0 + 1, 18 + u, (176, 48, 92))
            if front:
                rect(img, 13, 14 + u, 18, 15 + u, (235, 86, 75)); px(img, 14, 16 + u, (235, 86, 75)); px(img, 15, 16 + u, (176, 48, 92))
                vline(img, 15, 17 + u, 23, td)
                px(img, 19, 18 + u, (255, 228, 120))                               # the star patch
                rect(img, 11, 20 + u, 13, 21 + u, shade(top, 1.4))                 # a pocket
            else:
                rect(img, 12, 14 + u, 19, 15 + u, (235, 86, 75))
                px(img, 13, 18 + u, (255, 228, 120)); px(img, 14, 18 + u, (235, 86, 75))  # drill and star (off column 15, which VR drops)
        elif style == "harness":
            if front:
                vline(img, 12, 14 + u, 23, (230, 190, 60)); vline(img, 19, 14 + u, 23, (230, 190, 60))
                hline(img, 12, 19, 19 + u, (230, 190, 60))
            else:
                for i in range(9):
                    px(img, 11 + i, 15 + u + i, (230, 190, 60)); px(img, 20 - i, 15 + u + i, (230, 190, 60))
    else:   # facing right
        s = p.stride
        for x0, far in ((14 - s, True), (14 + s, False)):
            rect(img, x0, 23, x0 + 2, 27, pd if far else pm)
        body_c = shirt if style == "overalls" else tm
        rect(img, 12, 14 + u, 19, 23, body_c)
        vline(img, 12, 15 + u, 23, shade(body_c, 0.75)); vline(img, 19, 15 + u, 23, shade(body_c, 1.2))
        if style == "coat":
            rect(img, 12, 23, 19, 26, tm); vline(img, 12, 23, 26, td)
        if style == "apron":
            rect(img, 18, 16 + u, 19, 26, shirt)
        if style == "vest":
            rect(img, 18, 14 + u, 19, 23, shirt)
        if style == "suit":
            rect(img, 18, 14 + u, 19, 16 + u, shirt); px(img, 19, 17 + u, (150, 30, 40))
        if style == "jumpsuit":
            hline(img, 12, 19, 20 + u, shade(top, 0.55))
            for x0 in (14 - s, 14 + s):
                hline(img, x0, x0 + 2, 25, (235, 235, 200))
        if style == "overalls":
            rect(img, 13, 17 + u, 19, 23, tm); vline(img, 17, 14 + u, 17 + u, td); hline(img, 12, 19, 22, (120, 80, 50))
        if style == "chef":
            rect(img, 12, 14 + u, 19, 23, (240, 240, 235)); px(img, 18, 16 + u, (120, 120, 130)); px(img, 18, 19 + u, (120, 120, 130))
        if style == "uniform":
            hline(img, 12, 19, 21 + u, (39, 39, 54)); px(img, 18, 16 + u, (255, 228, 120)); px(img, 15, 15 + u, BRASS)
        if style == "navy":
            hline(img, 12, 19, 14 + u, (75, 91, 171)); rect(img, 14, 15 + u, 16, 15 + u, (255, 228, 120))
            px(img, 18, 17 + u, BRASS); px(img, 18, 19 + u, BRASS); hline(img, 12, 19, 22, (75, 91, 171))
            for x0 in (14 - s, 14 + s):
                vline(img, x0 + 1, 23, 27, (235, 86, 75))
        if style == "union":
            rect(img, 17, 14 + u, 19, 15 + u, (235, 86, 75)); rect(img, 14, 17 + u, 16, 18 + u, (235, 86, 75))
        if style == "harness":
            vline(img, 17, 14 + u, 23, (230, 190, 60))
        sleeve = shirt if style in ("vest", "overalls") else (tm if style != "chef" else (240, 240, 235))
        ax = 15 + p.swing
        rect(img, ax, 15 + u, ax + 1, 21 + u, shade(sleeve, 1.1))
    return outline(img)


# ---- hair

def hair_layer(p, hair, style):
    """style: short, long, curly, bun, shaved, braids, ponytail, mohawk, bald"""
    img = new()
    hd, hm, hl = ramp(hair)
    u = p.u
    if style == "bald":
        return img
    if p.facing == "down":
        if style == "shaved":
            for x in range(12, 20):                               # stubble: a sparse hairline, no outline
                for y in (3, 4):
                    if (x + y) % 2 == 0:
                        px(img, x, y + u, hd)
            px(img, 11, 5 + u, hd); px(img, 20, 5 + u, hd)
            return img
        if style == "mohawk":
            rect(img, 14, 0 + u, 17, 5 + u, hm); hline(img, 15, 16, 0 + u, hl); vline(img, 14, 1 + u, 5 + u, hl)
            return outline(img)
        rect(img, 11, 2 + u, 20, 5 + u, hm); hline(img, 12, 19, 2 + u, hl)
        px(img, 11, 2 + u, (0, 0, 0, 0)); px(img, 20, 2 + u, (0, 0, 0, 0))
        vline(img, 11, 3 + u, 7 + u, hm); vline(img, 20, 3 + u, 7 + u, hd)
        px(img, 13, 6 + u, hm); px(img, 14, 6 + u, hm)
        hline(img, 13, 16, 3 + u, hl)
        if style == "long":
            rect(img, 9, 4 + u, 10, 17 + u, hm); rect(img, 21, 4 + u, 22, 17 + u, hd)
            vline(img, 11, 8 + u, 15 + u, hm); vline(img, 20, 8 + u, 15 + u, hd)
        if style == "bun":
            rect(img, 13, 0 + u, 18, 2 + u, hm); hline(img, 14, 17, 0 + u, hl)
        if style == "ponytail":
            rect(img, 21, 5 + u, 22, 13 + u, hd)
        if style == "curly":
            for x in range(10, 22, 2):
                px(img, x, 1 + u, hm); px(img, x + 1, 2 + u, hl)
            rect(img, 9, 3 + u, 10, 10 + u, hm); rect(img, 21, 3 + u, 22, 10 + u, hd)
            for y in range(4, 11, 2):
                px(img, 9, y + u, hl); px(img, 22, y + u, hm)
        if style == "braids":
            for x in (9, 22):
                for y in range(6, 19, 2):
                    rect(img, x, y + u, x + 1, y + u, hm); px(img, x + (y // 2) % 2, y + 1 + u, hd)
                rect(img, x, 19 + u, x + 1, 19 + u, (200, 60, 60))
    elif p.facing == "up":
        if style == "shaved":
            for x in range(12, 20):
                for y in range(3, 10):
                    if (x + y) % 2 == 0:
                        px(img, x, y + u, hd)
            return img
            return outline(img)
        if style == "mohawk":
            rect(img, 14, 0 + u, 17, 11 + u, hm); vline(img, 14, 1 + u, 11 + u, hl)
            return outline(img)
        rect(img, 11, 2 + u, 20, 11 + u, hm)
        px(img, 11, 2 + u, (0, 0, 0, 0)); px(img, 20, 2 + u, (0, 0, 0, 0))
        hline(img, 12, 19, 2 + u, hl); vline(img, 11, 3 + u, 10 + u, hl); vline(img, 20, 3 + u, 11 + u, hd)
        for y in (5, 8):
            hline(img, 13, 18, y + u, hd)
        if style == "long":
            rect(img, 10, 8 + u, 21, 17 + u, hm); vline(img, 21, 8 + u, 17 + u, hd)
            for x in (13, 16, 19):
                vline(img, x, 12 + u, 17 + u, hd)
        if style == "bun":
            rect(img, 13, 0 + u, 18, 4 + u, hm); hline(img, 14, 17, 0 + u, hl)
        if style == "ponytail":
            rect(img, 15, 9 + u, 16, 16 + u, hm); px(img, 15, 9 + u, (200, 60, 60))
        if style == "curly":
            for x in range(10, 22, 2):
                px(img, x, 1 + u, hm)
            rect(img, 9, 3 + u, 22, 12 + u, hm)
            for y in range(4, 12, 2):
                for x in range(10 + y % 4, 22, 4):
                    px(img, x, y + u, hl)
        if style == "braids":
            for x in (13, 17):
                for y in range(11, 21, 2):
                    rect(img, x, y + u, x + 1, y + u, hm); px(img, x + (y // 2) % 2, y + 1 + u, hd)
    else:   # right
        if style == "shaved":
            for x in range(12, 19):
                for y in range(3, 9 if x < 15 else 5):
                    if (x + y) % 2 == 0:
                        px(img, x, y + u, hd)
            return img
        if style == "mohawk":
            rect(img, 12, 0 + u, 18, 2 + u, hm); hline(img, 13, 18, 0 + u, hl)
            return outline(img)
        rect(img, 12, 2 + u, 19, 5 + u, hm); hline(img, 13, 18, 2 + u, hl)
        rect(img, 12, 6 + u, 13, 10 + u, hm); px(img, 19, 6 + u, hm)
        px(img, 12, 2 + u, (0, 0, 0, 0)); px(img, 19, 2 + u, (0, 0, 0, 0))
        if style == "long":
            rect(img, 10, 4 + u, 13, 17 + u, hm); vline(img, 10, 4 + u, 17 + u, hd)
        if style == "bun":
            rect(img, 9, 2 + u, 12, 5 + u, hm); px(img, 10, 2 + u, hl)
        if style == "ponytail":
            rect(img, 9, 6 + u, 11, 13 + u, hd); px(img, 11, 6 + u, (200, 60, 60))
        if style == "curly":
            for x in range(11, 20, 2):
                px(img, x, 1 + u, hm)
            rect(img, 10, 3 + u, 14, 11 + u, hm)
            for y in range(4, 11, 2):
                px(img, 10 + y % 4, y + u, hl)
        if style == "braids":
            for y in range(6, 19, 2):
                rect(img, 11, y + u, 12, y + u, hm); px(img, 11 + (y // 2) % 2, y + 1 + u, hd)
            rect(img, 11, 19 + u, 12, 19 + u, (200, 60, 60))
    return outline(img)


# ---- things people wear on top

def extras_layer(p, extras, top):
    img = new()
    u = p.u
    f = p.facing
    for e in extras:
        if e == "glasses":
            if f == "down":
                rect(img, 12, 8 + u, 14, 9 + u, (200, 230, 240)); rect(img, 17, 8 + u, 19, 9 + u, (200, 230, 240))
                hline(img, 15, 16, 8 + u, (40, 40, 50)); px(img, 13, 9 + u, EYE); px(img, 18, 9 + u, EYE)
            elif f == "right":
                rect(img, 17, 8 + u, 19, 9 + u, (200, 230, 240)); px(img, 17, 9 + u, EYE); hline(img, 14, 16, 8 + u, (40, 40, 50))
            else:
                px(img, 11, 8 + u, (40, 40, 50)); px(img, 20, 8 + u, (40, 40, 50))
        if e == "goggles":
            band = (60, 50, 40)
            if f == "down":
                hline(img, 11, 20, 5 + u, band); rect(img, 12, 4 + u, 14, 6 + u, (120, 200, 230)); rect(img, 17, 4 + u, 19, 6 + u, (120, 200, 230))
                px(img, 12, 4 + u, (230, 250, 255)); px(img, 17, 4 + u, (230, 250, 255))
            elif f == "right":
                hline(img, 12, 19, 5 + u, band); rect(img, 17, 4 + u, 19, 6 + u, (120, 200, 230))
            else:
                hline(img, 11, 20, 5 + u, band); rect(img, 15, 4 + u, 16, 6 + u, shade(band, 1.4))
        if e == "beard":
            c = BEARD
            if f == "down":
                rect(img, 12, 11 + u, 19, 13 + u, c); hline(img, 13, 18, 14 + u, shade(c, 0.8)); vline(img, 11, 9 + u, 11 + u, c); vline(img, 20, 9 + u, 11 + u, c)
                hline(img, 14, 17, 10 + u, c); hline(img, 15, 16, 11 + u, shade(c, 0.45))
            elif f == "right":
                rect(img, 14, 10 + u, 19, 13 + u, c); hline(img, 15, 19, 14 + u, shade(c, 0.8)); px(img, 20, 10 + u, c)
        if e == "mustache":
            if f == "down":
                hline(img, 14, 17, 10 + u, BEARD); px(img, 13, 11 + u, BEARD); px(img, 18, 11 + u, BEARD)
            elif f == "right":
                hline(img, 18, 20, 10 + u, BEARD)
        if e == "top_hat":
            c = (50, 44, 56)
            x0, x1 = (9, 22) if f != "right" else (10, 21)
            hline(img, x0, x1, 3 + u, c); hline(img, x0, x1, 4 + u, shade(c, 0.7))
            rect(img, 12, -2 + u, 19, 2 + u, c); vline(img, 12, -2 + u, 2 + u, shade(c, 1.6)); hline(img, 12, 19, -2 + u, shade(c, 1.4))
            hline(img, 12, 19, 1 + u, (190, 60, 60))
        if e == "cap":
            c = (230, 190, 60)
            if f == "down":
                rect(img, 11, 1 + u, 20, 4 + u, c); hline(img, 13, 22, 5 + u, shade(c, 0.7)); hline(img, 12, 19, 1 + u, shade(c, 1.3))
            elif f == "right":
                rect(img, 12, 1 + u, 19, 4 + u, c); hline(img, 19, 22, 5 + u, shade(c, 0.7)); hline(img, 13, 18, 1 + u, shade(c, 1.3))
            else:
                rect(img, 11, 1 + u, 20, 5 + u, c); rect(img, 14, 5 + u, 17, 5 + u, shade(c, 0.6))
        if e == "headset":
            c = (40, 40, 50)
            if f == "down":
                vline(img, 10, 5 + u, 10 + u, c); hline(img, 11, 20, 1 + u, c); hline(img, 11, 13, 11 + u, c); px(img, 13, 11 + u, (240, 80, 80))
            elif f == "right":
                hline(img, 12, 19, 1 + u, c); rect(img, 13, 7 + u, 15, 9 + u, c); hline(img, 15, 18, 11 + u, c); px(img, 18, 11 + u, (240, 80, 80))
            else:
                hline(img, 11, 20, 1 + u, c); vline(img, 10, 6 + u, 9 + u, c); vline(img, 21, 6 + u, 9 + u, c)
        if e == "scarf":
            c = (230, 200, 80)
            if f == "right":
                rect(img, 13, 12 + u, 18, 14 + u, c); rect(img, 11, 15 + u, 12, 19 + u, shade(c, 0.85))
            else:
                rect(img, 12, 12 + u, 19, 14 + u, c)
                if f == "down":
                    rect(img, 18, 15 + u, 19, 18 + u, shade(c, 0.9))
        if e == "badge":
            if f == "down":
                rect(img, 18, 16 + u, 19, 17 + u, (250, 210, 80)); px(img, 18, 16 + u, (255, 255, 200))
            elif f == "right":
                px(img, 18, 16 + u, (250, 210, 80))
        if e == "sash":
            c = (200, 60, 60)
            if f == "right":
                rect(img, 16, 14 + u, 17, 23, c)
            else:
                for i in range(9):
                    x = 11 + i if f == "down" else 20 - i
                    rect(img, x, 14 + u + i, x + 1, 14 + u + i, c)
        if e == "gloves":
            c = (240, 170, 50)
            if f == "right":
                rect(img, 15 + p.swing, 21 + u, 16 + p.swing, 23 + u, c)
            else:
                rect(img, 8, 21 + u - p.swing, 9, 23 + u - p.swing, c); rect(img, 22, 21 + u + p.swing, 23, 23 + u + p.swing, shade(c, 0.85))
    hats = new()                                            # hats get an outline; small things would eat the face
    for x in range(T):
        for y in range(T):
            c = img.getpixel((x, y))
            if c[3] and c[:3] in ((50, 44, 56), shade((50, 44, 56), 0.7), shade((50, 44, 56), 1.6), shade((50, 44, 56), 1.4),
                                  (190, 60, 60), (230, 190, 60), shade((230, 190, 60), 0.7), shade((230, 190, 60), 1.3)):
                hats.putpixel((x, y), c)
                img.putpixel((x, y), (0, 0, 0, 0))
    out = outline(hats)
    out.alpha_composite(img)
    return out


BEARD = (120, 120, 120)


def person(skin, hair, hair_style, top, top_style, pants, extras=(), beard=None):
    def draw(p):
        global BEARD
        BEARD = beard or hair
        return stack(body_layer(p, skin), clothes_layer(p, top, top_style, pants),
                     hair_layer(p, hair, hair_style), extras_layer(p, extras, top))
    return sheet(draw)


# ---- robots

def robot_sheet(body, accent, head="box", eye="visor", extras=()):
    def draw(p):
        img = new()
        bd, bm, bl = ramp(body)
        ad, am, al = ramp(accent)
        u, f = p.u, p.facing
        # behind the body
        if "backpack" in extras:
            if f == "right":
                shaded_box(img, 7, 12 + u, 11, 22 + u, shade(accent, 0.8))
            elif f == "down":
                rect(img, 5, 11 + u, 6, 21 + u, shade(accent, 0.8)); rect(img, 25, 11 + u, 26, 21 + u, shade(accent, 0.55))
        # legs
        if f in ("down", "up"):
            for x0, lift in ((11, p.lift_l), (17, p.lift_r)):
                rect(img, x0, 23, x0 + 3, 28 - lift, bd); vline(img, x0, 23, 28 - lift, bm)
                rect(img, x0 - (1 if x0 == 11 else 0), 28 - lift, x0 + 3 + (1 if x0 == 17 else 0), 29 - lift, shade(body, 0.45))
                hline(img, x0 + 1, x0 + 2, 25, am)
        else:
            s = p.stride
            for x0, far in ((14 - s, True), (14 + s, False)):
                rect(img, x0, 23, x0 + 3, 27, shade(bd, 0.75) if far else bd)
                rect(img, x0, 28, x0 + 4, 29, shade(body, 0.35 if far else 0.45))
                hline(img, x0 + 1, x0 + 2, 25, ad if far else am)
        # torso and arms
        if f in ("down", "up"):
            shaded_box(img, 9, 13 + u, 22, 23, body)
            if f == "down":
                rect(img, 12, 15 + u, 19, 20 + u, shade(body, 0.7)); hline(img, 13, 18, 17 + u, am); hline(img, 13, 18, 18 + u, ad)
            else:
                if "plates" not in extras:                     # #27 has its number here instead
                    for y in (15, 17, 19):
                        hline(img, 12, 19, y + u, shade(body, 0.7))
            for x0, off in ((6, -p.swing), (23, p.swing)):
                shaded_box(img, x0, 13 + u, x0 + 2, 16 + u, body)
                rect(img, x0 + 1, 17 + u, x0 + 2, 22 + u + off, bd)
                rect(img, x0, 23 + u + off, x0 + 2, 24 + u + off, shade(body, 0.5))
            rect(img, 14, 11 + u, 17, 12 + u, shade(body, 0.45))
        else:
            shaded_box(img, 11, 13 + u, 20, 23, body)
            rect(img, 14, 11 + u, 17, 12 + u, shade(body, 0.45))
        # head
        hx0, hx1 = (10, 21) if f != "right" else (11, 20)
        if head == "box":
            shaded_box(img, hx0, 2 + u, hx1, 11 + u, body)
        elif head == "dome":
            shaded_box(img, hx0, 3 + u, hx1, 11 + u, body); rect(img, hx0 + 2, 1 + u, hx1 - 2, 2 + u, bm); hline(img, hx0 + 3, hx1 - 3, 1 + u, bl)
        elif head == "slim":
            shaded_box(img, hx0 + 1, 2 + u, hx1 - 1, 11 + u, body, round_corners=True)
        if f == "down":
            if eye == "visor":
                rect(img, 11, 6 + u, 20, 8 + u, EYE); hline(img, 12, 19, 7 + u, am); px(img, 13, 7 + u, al); px(img, 18, 7 + u, al)
            elif eye == "mono":
                rect(img, 12, 6 + u, 19, 8 + u, EYE); rect(img, 14, 6 + u, 17, 8 + u, am); rect(img, 15, 7 + u, 16, 7 + u, al)
            elif eye == "lens":
                rect(img, 13, 4 + u, 18, 9 + u, EYE); rect(img, 14, 5 + u, 17, 8 + u, (40, 60, 90)); rect(img, 15, 6 + u, 16, 7 + u, am)
                px(img, 15, 6 + u, (255, 255, 255)); px(img, 11, 5 + u, (220, 60, 60))
            elif eye == "dots":
                rect(img, 12, 6 + u, 13, 7 + u, am); rect(img, 18, 6 + u, 19, 7 + u, am); hline(img, 14, 17, 9 + u, ad)
        elif f == "right":
            if eye == "visor":
                rect(img, 16, 6 + u, 20, 8 + u, EYE); hline(img, 17, 20, 7 + u, am); px(img, 19, 7 + u, al)
            elif eye == "mono":
                rect(img, 17, 6 + u, 20, 8 + u, EYE); rect(img, 18, 6 + u, 20, 8 + u, am); px(img, 19, 7 + u, al)
            elif eye == "lens":
                rect(img, 17, 4 + u, 21, 9 + u, EYE); rect(img, 21, 5 + u, 22, 8 + u, (40, 60, 90)); px(img, 22, 6 + u, am)
            elif eye == "dots":
                rect(img, 18, 6 + u, 19, 7 + u, am); hline(img, 18, 19, 9 + u, ad)
            vline(img, 13, 5 + u, 8 + u, shade(body, 0.6))     # ear vent
            ax = 14 + p.swing                                  # near arm
            shaded_box(img, ax, 13 + u, ax + 3, 16 + u, body)
            rect(img, ax + 1, 17 + u, ax + 2, 22 + u, bd)
            rect(img, ax, 23 + u, ax + 2, 24 + u, shade(body, 0.5))
        else:
            for y in (5, 7, 9):
                hline(img, 13, 18, y + u, shade(body, 0.7))
        # extras
        for e in extras:
            if e == "antenna":
                vline(img, 19 if f != "up" else 12, -1 + u, 1 + u, bd); px(img, 19 if f != "up" else 12, -2 + u, al)
            if e == "twin_antenna":
                for x in ((12, 19) if f != "right" else (13, 17)):
                    vline(img, x, -1 + u, 1 + u, bd); px(img, x, -2 + u, (240, 80, 80))
            if e == "fedora":
                c = (70, 60, 50)
                x0, x1 = (8, 23) if f != "right" else (9, 23)
                rect(img, x0, 2 + u, x1, 3 + u, c); rect(img, x0 + 3, -1 + u, x1 - 3, 1 + u, c); hline(img, x0 + 3, x1 - 3, 1 + u, (170, 50, 50))
                if f == "down":
                    rect(img, 18, -1 + u, 19, 0 + u, (240, 230, 200))
            if e == "gem" and f == "down":
                rect(img, 15, 14 + u, 16, 15 + u, (255, 70, 110)); px(img, 15, 14 + u, (255, 200, 220))
            if e == "skirt":
                x0, x1 = (9, 22) if f != "right" else (10, 21)
                rect(img, x0, 21, x1, 25, am); vline(img, x0, 21, 25, al); vline(img, x1, 21, 25, ad)
                for x in range(x0 + 1, x1, 3):
                    vline(img, x, 22, 25, ad)
            if e == "plates":
                if f == "right":
                    rect(img, 13 + p.swing, 12 + u, 18 + p.swing, 13 + u, ad); hline(img, 13 + p.swing, 18 + p.swing, 12 + u, am)
                else:
                    rect(img, 5, 12 + u, 9, 14 + u, ad); rect(img, 22, 12 + u, 26, 14 + u, ad)
                    hline(img, 5, 9, 12 + u, am); hline(img, 22, 26, 12 + u, am)
                    if "no_number" in extras:
                        pass
                    elif f == "down":
                        px(img, 20, 21, (240, 240, 240)); px(img, 21, 21, (240, 240, 240))
                    else:
                        two = ("###", "..#", "###", "#..", "###")    # a stencilled 27 on the back, 3 x 5 digits
                        seven = ("###", "..#", ".#.", ".#.", ".#.")
                        for row in range(5):
                            for col in range(3):
                                if two[row][col] == "#":
                                    px(img, 12 + col, 15 + row + u, (255, 255, 235))
                                if seven[row][col] == "#":
                                    px(img, 17 + col, 15 + row + u, (255, 255, 235))
            if e == "pallas_band":                                  # a red-and-black band: this one serves Pallas now
                if f == "right":
                    ax = 14 + p.swing
                    rect(img, ax, 17 + u, ax + 3, 17 + u, (235, 86, 75)); rect(img, ax, 18 + u, ax + 3, 18 + u, (39, 39, 54))
                else:
                    for x0 in (6, 23):
                        rect(img, x0, 17 + u, x0 + 2, 17 + u, (235, 86, 75)); rect(img, x0, 18 + u, x0 + 2, 18 + u, (39, 39, 54))
                    if f == "up":
                        rect(img, 13, 16 + u, 18, 19 + u, (39, 39, 54)); rect(img, 14, 17 + u, 17, 18 + u, (235, 86, 75))
                        px(img, 14, 17 + u, (255, 228, 120))         # the drill-and-star banner on the back (off column 15)
            if e == "lashes":
                if f == "down":
                    px(img, 12, 5 + u, EYE); px(img, 19, 5 + u, EYE)
                elif f == "right":
                    px(img, 19, 5 + u, EYE)
            if e == "camera":
                if f == "down":
                    rect(img, 23, 9 + u, 26, 12 + u, (50, 50, 60)); px(img, 24, 10 + u, (120, 200, 255))
                elif f == "right":
                    rect(img, 15, 9 + u, 18, 12 + u, (50, 50, 60)); px(img, 18, 10 + u, (120, 200, 255))
                else:
                    rect(img, 5, 9 + u, 8, 12 + u, (50, 50, 60))
            if e == "core":
                if f == "down":
                    rect(img, 13, 15 + u, 18, 20 + u, EYE); rect(img, 14, 16 + u, 17, 19 + u, (250, 160, 40)); rect(img, 15, 17 + u, 16, 18 + u, (255, 230, 120))
                elif f == "right":
                    rect(img, 19, 16 + u, 20, 19 + u, (250, 160, 40)); px(img, 20, 17 + u, (255, 230, 120))
                else:
                    rect(img, 14, 21 + u, 17, 21 + u, (250, 160, 40))          # a little glow leaks out the back
            if e == "screen":
                if f == "down":
                    rect(img, 12, 4 + u, 19, 9 + u, (30, 50, 80)); rect(img, 13, 5 + u, 18, 8 + u, (90, 170, 255))
                    px(img, 14, 6 + u, (255, 255, 255)); px(img, 17, 6 + u, (255, 255, 255)); hline(img, 14, 17, 8 + u, (200, 240, 255))
                elif f == "right":
                    rect(img, 18, 4 + u, 20, 9 + u, (30, 50, 80)); rect(img, 19, 5 + u, 20, 8 + u, (90, 170, 255)); px(img, 19, 6 + u, (255, 255, 255))
            if e == "backpack" and f == "up":
                shaded_box(img, 10, 13 + u, 21, 22 + u, shade(accent, 0.8)); hline(img, 12, 19, 16 + u, shade(accent, 0.55))
            if e == "oddarm" and f != "right":
                x0 = 23 if f == "down" else 6
                off = p.swing if f == "down" else -p.swing
                rect(img, x0, 13 + u, x0 + 2, 16 + u, (220, 120, 60)); rect(img, x0 + 1, 17 + u, x0 + 2, 22 + u + off, (190, 100, 50))
                rect(img, x0, 23 + u + off, x0 + 3, 24 + u + off, (120, 60, 40))
            if e == "patch" and f != "right":
                rect(img, 18, 20, 20, 22, (200, 170, 80)); px(img, 18, 20, (240, 220, 140))
        return outline(img)
    return sheet(draw)


# ---- who's who

# Skin tones, each with its shadow and highlight picked by hand from Pear36 (shading by maths turns them grey).
SKIN = [(255, 181, 181), (255, 181, 112), (186, 97, 86), (150, 66, 83)]
SKIN_RAMP = {
    (255, 181, 181): ((227, 105, 86), (255, 181, 181), (255, 255, 235)),
    (255, 181, 112): ((186, 97, 86), (255, 181, 112), (255, 228, 120)),
    (186, 97, 86): ((150, 66, 83), (186, 97, 86), (255, 145, 102)),
    (150, 66, 83): ((94, 49, 91), (150, 66, 83), (186, 97, 86)),
}

CHARACTERS = {
    # You. The Perpetual design Max picked: a sleek pale shell with a glowing core.
    "new_droid": lambda: robot_sheet((205, 210, 225), (100, 230, 230), head="slim", eye="visor", extras=("core",)),
    # Governor, ex Martian reserve officer, likes red: a red officer's coat, auburn bun, badge of office.
    "stella_vega": lambda: person(SKIN[1], (170, 60, 40), "bun", (190, 70, 60), "coat", (60, 50, 60), extras=("badge",)),
    # Mayor, ex union leader: work vest, mayor's sash, big grey beard, and his top hat.
    "gus": lambda: person(SKIN[3], (130, 130, 130), "shaved", (70, 110, 80), "vest", (80, 70, 60),
                          extras=("beard", "sash", "top_hat"), beard=(194, 194, 209)),
    # An outlawed soldier robot: gunmetal, red visor, shoulder plates, 27 stencilled on the back.
    "robot_27": lambda: robot_sheet((150, 156, 172), (235, 86, 75), head="box", eye="visor", extras=("plates",)),
    # One of the outlawed robot soldiers Pallas kept: #27's model, darker, no number, Pallas colours on the arms.
    "robot_guard": lambda: robot_sheet((110, 118, 136), (235, 86, 75), head="box", eye="visor",
                                       extras=("plates", "no_number", "pallas_band")),
    # Robotics expert from Luna: goggles, blue jumpsuit, work gloves.
    "leo": lambda: person(SKIN[0], (60, 50, 40), "short", (60, 110, 170), "jumpsuit", (60, 110, 170), extras=("goggles", "gloves")),
    # A perpetual who runs the Rusty Rocket: ruby red, elegant.
    "ruby": lambda: robot_sheet((170, 40, 70), (255, 150, 180), head="slim", eye="dots", extras=("skirt", "gem", "lashes")),
    # A perpetual journalist: camera eye, press fedora, a drone camera on the shoulder.
    "cv": lambda: robot_sheet((150, 140, 120), (90, 200, 255), head="dome", eye="lens", extras=("fedora", "camera")),
    "storekeeper": lambda: person(SKIN[1], (128, 54, 107), "short", (200, 140, 60), "apron", (70, 60, 60), extras=("mustache",)),
    "bartender": lambda: person(SKIN[2], (75, 91, 171), "long", (189, 72, 130), "vest", (126, 126, 143)),
    "coordinator": lambda: person(SKIN[1], (200, 160, 90), "ponytail", (210, 200, 80), "jumpsuit", (110, 100, 60), extras=("cap", "headset")),
}

# Other New_Droid designs Max saw but didn't pick. Not loaded by the game.
SPARE_DROIDS = {
    "new_droid_salvage": lambda: robot_sheet((70, 160, 170), (210, 70, 70), head="box", eye="mono",
                                             extras=("backpack", "oddarm", "patch", "antenna")),
    "new_droid_worker": lambda: robot_sheet((70, 100, 170), (250, 160, 40), head="box", eye="none",
                                            extras=("screen", "core", "backpack", "twin_antenna")),
}

# Neighbours: three layers, each a full sheet. ART_GUIDE.md and residents.json name them.
BODIES = {"body_1": SKIN[0], "body_2": SKIN[1], "body_3": SKIN[2], "body_4": SKIN[3]}
CLOTHES = {
    "clothes_driller": ((220, 120, 50), "jumpsuit", (220, 120, 50)),
    "clothes_hauler": ((150, 100, 60), "harness", (70, 70, 80)),
    "clothes_pipe_fitter": ((60, 100, 170), "overalls", (60, 100, 170)),
    "clothes_ore_sorter": ((70, 140, 90), "vest", (90, 80, 70)),
    "clothes_cook": ((240, 240, 235), "chef", (60, 60, 70)),
    "clothes_customs": ((50, 62, 120), "uniform", (71, 59, 120)),   # trousers light enough for boots to show in VR   # Earth customs officer, Luna
    "clothes_navy": ((194, 194, 209), "navy", (50, 62, 120)),      # Earth Republican Navy (Davis, Butler, ratings)
    "clothes_pallas": ((62, 53, 70), "union", (96, 96, 112)),      # Pallas syndicalists (Volger and his people)
    "clothes_plain": ((96, 96, 112), "suit", (67, 67, 79)),        # plain clothes, a grey suit (Agent Lao)
}
HAIRS = {
    "hair_short": ((110, 66, 40), "short"),
    "hair_long": ((40, 30, 28), "long"),
    "hair_curly": ((170, 60, 40), "curly"),
    "hair_bun": ((200, 160, 90), "bun"),
    "hair_shaved": ((60, 44, 36), "shaved"),
    "hair_braids": ((40, 30, 28), "braids"),
}


# ---------------------------------------------------------------- Psyche Township only
# The Crevice: homes carved into a fall of metal boulders, pale gardens, string lights.

def boulder_face(img, rng, bottom=19):
    """Carry a boulder's front face down onto this tile, so a door or window can be cut into it."""
    base = ROCK
    rect(img, 0, 0, 31, bottom, shade(base, 0.62))
    speckle(img, rng, 0, 0, 31, bottom, [shade(base, 0.5), shade(base, 0.72)], 30)
    hline(img, 0, 31, bottom, shade(base, 0.4))
    for x in (0, 31):
        vline(img, x, 0, bottom, shade(base, 0.45))


def town_door(seed=3):
    """A neighbour's front door, chiselled into a boulder. Only a picture: it doesn't open."""
    rng = random.Random(seed)
    img = new()
    boulder_face(img, rng)
    wood = (150, 66, 83)
    rect(img, 8, 1, 23, 19, shade(ROCK, 0.4))                 # the cut
    shaded_box(img, 10, 3, 21, 19, wood)
    for y in (7, 12, 16):
        hline(img, 11, 20, y, shade(wood, 0.75))
    px(img, 19, 12, BRASS); px(img, 19, 11, shade(BRASS, 1.3))
    rect(img, 12, 4, 19, 5, (255, 230, 160))                  # light through the transom
    rect(img, 7, 20, 24, 22, shade(ROCK_FLOOR, 1.15))         # a worn step
    hline(img, 7, 24, 22, shade(ROCK_FLOOR, 0.7))
    return img


def town_window(seed=5):
    """A window chiselled into a boulder, lit from inside, with a box of pale plants."""
    rng = random.Random(seed)
    img = new()
    boulder_face(img, rng)
    rect(img, 6, 2, 25, 15, shade(ROCK, 0.4))
    rect(img, 8, 4, 23, 14, (255, 211, 120))
    rect(img, 8, 4, 23, 6, (255, 238, 180))
    vline(img, 15, 4, 14, shade(ROCK, 0.45)); vline(img, 16, 4, 14, shade(ROCK, 0.45))
    hline(img, 8, 23, 9, shade(ROCK, 0.45))
    shaded_box(img, 6, 15, 25, 19, (110, 84, 64))             # window box
    for x in range(7, 25, 3):
        px(img, x, 14, (200, 235, 200)); px(img, x + 1, 13, (170, 220, 170))
    return img


def town_garden(seed=1):
    """A bed of the pale plants that grow under the township's artificial suns."""
    rng = random.Random(seed)
    img = new()
    shaded_box(img, 2, 16, 29, 27, (110, 84, 64))
    rect(img, 4, 17, 27, 20, (70, 52, 46))                    # soil
    dark, mid, pale, glow = (60, 163, 112), (143, 222, 93), (207, 255, 112), (255, 255, 235)
    for cx in (7, 13, 19, 25):
        top = rng.randint(3, 8)
        for i, dx in enumerate((-4, -2, 0, 2, 4)):            # a fan of leaves
            for t in range(top + abs(dx), 19):
                x = cx + dx * (19 - t) // (19 - top) // 1
                px(img, x, t, dark if t > 15 else (mid if (t + i) % 3 else pale))
        px(img, cx, top - 1, glow); px(img, cx - 1, top, pale); px(img, cx + 1, top, pale)
    shadow(img, 16, 29, 14)
    return outline(img)


def locked_hatch(seed=4):
    """The captain's quarters on the Rusty Rocket: a hatch in the bulkhead, locked, with a red light."""
    img = new()
    rect(img, 0, 0, 31, 19, shade(STEEL, 0.62))
    hline(img, 0, 31, 19, shade(STEEL, 0.4))
    shaded_box(img, 6, 1, 25, 19, shade(STEEL, 0.9), round_corners=True)
    rect(img, 9, 4, 22, 17, shade(STEEL, 0.7))
    for y in (7, 11, 15):
        hline(img, 9, 22, y, shade(STEEL, 0.55))
    shaded_box(img, 14, 9, 17, 12, BRASS)
    rect(img, 20, 2, 22, 3, (235, 86, 75))                     # locked
    return img


def fountain():
    """The fountain in the shipyard's conservatory plaza."""
    img = new()
    stone, water = (194, 194, 209), (77, 166, 255)
    shaded_box(img, 2, 10, 29, 28, stone, round_corners=True)
    rect(img, 4, 12, 27, 25, shade(water, 0.8))
    rect(img, 5, 13, 26, 15, water)
    for x in (8, 14, 21):
        px(img, x, 18, (102, 255, 227)); px(img, x + 1, 18, (255, 255, 235))
    vline(img, 15, 3, 16, stone); vline(img, 16, 3, 16, shade(stone, 0.8))
    for i in range(5):                                         # the spray
        px(img, 14 - i, 3 + i, (102, 255, 227)); px(img, 17 + i, 3 + i, (102, 255, 227))
    px(img, 15, 1, (255, 255, 235)); px(img, 16, 2, (102, 255, 227))
    shadow(img, 16, 30, 13)
    return outline(img)


def big_fountain():
    """The fountain as a 2 x 2 block of G tiles (a lone G gets the small one). 128 x 128, by neighbours."""
    big = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    stone, water = (194, 194, 209), (77, 166, 255)
    cx, cy = 32, 36
    for y in range(64):
        for x in range(64):
            r = ((x - cx) ** 2 / 29.5 ** 2 + (y - cy) ** 2 / 24.5 ** 2) ** .5
            if r <= 1:
                big.putpixel((x, y), rgba(shade(stone, 0.75) if r > .93 else stone if r > .8 else
                                          water if y < cy - 6 else shade(water, 0.8)))
    rect(big, 28, 22, 35, 40, stone); rect(big, 26, 20, 37, 22, shade(stone, 1.1))      # the column and bowl
    rect(big, 22, 14, 41, 19, stone); rect(big, 24, 15, 39, 17, water)
    for i in range(9):                                         # the spray
        px(big, 31 - i, 10 + i // 2 + (i * i) // 12, (102, 255, 227))
        px(big, 32 + i, 10 + i // 2 + (i * i) // 12, (102, 255, 227))
    rect(big, 31, 6, 32, 13, (102, 255, 227)); px(big, 31, 5, (255, 255, 235))
    for x, y in ((14, 44), (46, 46), (22, 52), (40, 30)):
        px(big, x, y, (255, 255, 235)); px(big, x + 1, y, (102, 255, 227))
    big = outline(big)
    out = autotile(lambda u, r, d, l: fountain())
    for n, (qx, qy) in ((6, (0, 0)), (12, (1, 0)), (3, (0, 1)), (9, (1, 1))):
        piece = big.crop((qx * T, qy * T, qx * T + T, qy * T + T))
        out.paste(piece, ((n % 4) * T, (n // 4) * T))
    return out


def palm():
    """A potted palm, for the conservatory."""
    img = new()
    d, m, l = (60, 163, 112), (143, 222, 93), (207, 255, 112)
    vline(img, 15, 8, 22, (150, 66, 83)); vline(img, 16, 8, 22, (186, 97, 86))
    for dx, dy in ((-1, 0), (1, 0), (-1, 1), (1, 1)):          # four fronds
        for i in range(11):
            x, y = 16 + dx * i, 7 + dy * (i // 2) + (i * i) // 22
            px(img, x, y, m if i % 3 else l); px(img, x, y + 1, d)
    shaded_box(img, 10, 21, 21, 28, (186, 97, 86)); hline(img, 9, 22, 21, (242, 166, 94))
    shadow(img, 16, 29, 8)
    return outline(img)


def town_lights(seed=2):
    """A lamp post strung with lights, like the ones over the township's streets."""
    rng = random.Random(seed)
    img = new()
    vline(img, 15, 6, 27, shade(STEEL, 1.1)); vline(img, 16, 6, 27, shade(STEEL, 0.7))
    shaded_box(img, 12, 26, 19, 28, STEEL)
    shaded_box(img, 12, 2, 19, 7, BRASS)
    rect(img, 13, 4, 18, 6, (255, 238, 180))
    for side in (-1, 1):                                       # the string droops out to both sides
        for i in range(15):
            x = 16 + side * (i + 1)
            y = 5 + (i * i) // 30
            px(img, x, y, (39, 39, 54))
            if i % 3 == 1:
                px(img, x, y + 1, rng.choice(((255, 211, 120), (255, 120, 120), (120, 220, 255), (255, 238, 180))))
    shadow(img, 16, 29, 6)
    return outline(img)


# ---------------------------------------------------------------- the full set

# ---------------------------------------------------------------- Luna: Shackleton spaceport

def regolith_slab(seed=1):
    """The spaceport apron: fused regolith, poured in big grey slabs, dusty, with the odd boot print."""
    rng = random.Random(seed)
    img = new()
    d, m, l = ramp((126, 126, 143))
    rect(img, 0, 0, 31, 31, m)
    speckle(img, rng, 0, 0, 31, 31, [shade(m, 0.88), shade(m, 1.08), d], 70)
    if seed == 2:
        hline(img, 0, 31, 31, d); hline(img, 0, 31, 0, l)        # a slab seam here and there
    if seed == 5:
        vline(img, 31, 0, 31, d); vline(img, 0, 0, 31, l)
    if seed == 6:                                               # a boot print in the dust
        for y in (10, 18):
            rect(img, 12, y, 15, y + 4, shade(m, 0.8)); rect(img, 17, y + 3, 20, y + 7, shade(m, 0.8))
    return img


def suit_locker(seed=1):
    """A suit locker in the staging room: an orange pressure suit behind the glass, helmet on the shelf."""
    img = new()
    shaded_box(img, 2, 0, 29, 30, shade(STEEL, 0.85))
    rect(img, 5, 3, 26, 27, (39, 39, 54))
    suit = (255, 145, 102) if seed % 2 else (242, 166, 94)
    shaded_box(img, 11, 4, 20, 11, (194, 194, 209), round_corners=True)  # helmet
    rect(img, 13, 6, 18, 9, (77, 166, 255))
    shaded_box(img, 9, 12, 22, 22, suit)                        # torso
    rect(img, 10, 23, 14, 27, shade(suit, 0.8)); rect(img, 17, 23, 21, 27, shade(suit, 0.8))
    rect(img, 7, 13, 8, 20, shade(suit, 0.8)); rect(img, 23, 13, 24, 20, shade(suit, 0.8))
    px(img, 27, 15, BRASS)                                      # the handle
    return outline(img)


def regolith_jars():
    """Duty free: jars of "Authentic Lunar Regolith" on a little stand."""
    img = new()
    shaded_box(img, 3, 20, 28, 30, shade(WOOD, 0.8))
    for i, x in enumerate((5, 13, 21)):
        rect(img, x, 9, x + 6, 19, (194, 194, 209)); vline(img, x, 9, 19, (255, 255, 235))
        rect(img, x + 1, 13, x + 5, 19, (126, 126, 143))        # the dust inside
        rect(img, x, 7, x + 6, 8, (235, 86, 75))                # lid
        px(img, x + 3, 16, (255, 228, 120))                     # a gold label
    return outline(img)


def thumb_scanner():
    """Customs: a thumb-scan pillar with a green light."""
    img = new()
    shaded_box(img, 11, 8, 20, 30, shade(STEEL, 1.1))
    rect(img, 9, 4, 22, 9, (58, 64, 80)); rect(img, 11, 5, 20, 7, (102, 255, 227))
    rect(img, 13, 13, 18, 17, (39, 39, 54)); rect(img, 14, 14, 17, 16, (143, 222, 93))
    return outline(img)


def personnel_door():
    """The back room: a plain steel door, AUTHORIZED PERSONNEL ONLY stripes, a red lock light."""
    img = locked_hatch()
    for x in range(6, 26, 4):
        rect(img, x, 0, x + 1, 1, (255, 228, 120))
    return img


# The Shipyard's plaza isn't here: tools/make_plaza.py draws its stone.
INDOORS = ("township_store", "township_bar", "mining_office", "high_bay", "ship_cabin", "ceres_port",
           "rusty_rocket", "pallas_wardenhouse", "the_core_museum", "luna_spaceport")


def all_art():
    """Every picture, by its path under assets/art (without .png)."""
    art = {
        "tiles/floor": strip([lambda s=s: floor_rock(s) for s in range(4)]),
        "tiles/floor_plate": strip([lambda s=s: tile_metal_floor(s) for s in range(1, 5)]),
        "tiles/floor_carved": strip([lambda s=s: floor_carved(s) for s in range(4)]),
        "tiles/wall": autotile(lambda u, r, d, l: wall_rock(u, r, d, l)),
        "tiles/wall_bare_patch": wall_bare_patch(),
        "tiles/claim_rock": strip([lambda s=s: claim_rock(s) for s in range(4)]),
        "tiles/door": autotile(lambda u, r, d, l: door_piece(u, r, d, l)),
        "tiles/entrance": autotile(lambda u, r, d, l: door_piece(u, r, d, l, glow=GREEN)),
        "tiles/exit": autotile(lambda u, r, d, l: door_piece(u, r, d, l, open_way=True)),
        "tiles/table": autotile(table_piece),
        "tiles/counter": autotile(counter_piece),
        "tiles/chair": ov_chair(),
        "tiles/bed": ov_bed(),
        "tiles/storage": ov_storage(),
        "tiles/machinery": strip([lambda s=s: ov_machinery(s) for s in range(3)]),
        "tiles/glass": ov_glass(),
        "tiles/cell": ov_cell(),
        "tiles/window": ov_window(),
        "tiles/exhibit": ov_exhibit(),
        "tiles/worker_robot": ov_worker_robot(),
        "tiles/hangar": ov_hangar(),
        "tiles/charger": ov_charger(),
        "tiles/power_meter": ov_power_meter(),
        "tiles/vein_iron": strip([lambda s=s: ov_vein("iron", s) for s in range(3)]),
        "tiles/vein_copper": strip([lambda s=s: ov_vein("copper", s) for s in range(3)]),
        "tiles/vein_titanium": strip([lambda s=s: ov_vein("titanium", s) for s in range(3)]),
        "tiles/vein_empty": ov_vein(None, 1),
        "tiles/scrap_heap": strip([lambda s=s: ov_heap(s) for s in range(4)]),
        "tiles/scrap_heap_picked": strip([lambda s=s: ov_heap(s, True) for s in range(4)]),
        "tiles/luna_junkyard/floor": strip([lambda s=s: ov_regolith(s) for s in range(4)]),
        "tiles/helm": ov_helm(False),
        "tiles/helm_fixed": ov_helm(True),
        "tiles/hull_breach": ov_hull(False),
        "tiles/hull_fixed": ov_hull(True),
        "tiles/power_coupling": ov_power(False),
        "tiles/power_fixed": ov_power(True),
        "furniture/locker": f_locker(),
        "furniture/charging_dock": f_charging_dock(),
        "furniture/table": f_table(),
        "furniture/chair": f_chair(),
        "furniture/shelf": f_shelf(),
        "furniture/lamp": f_lamp(),
        "furniture/rug": f_rug(),
        "furniture/wall_frame": f_wall_frame(),
        # Not in furniture.json yet: add them there to use them.
        "furniture/plant": f_plant(),
        "furniture/bed": f_bed(),
    }
    # Buildings are metal inside: plated floor under the fittings, panelled walls.
    metal_wall = autotile(lambda u, r, d, l: wall_rock(u, r, d, l, metal=True))
    plate = strip([lambda s=s: tile_metal_floor(s) for s in range(1, 5)])
    for place in INDOORS:
        art[f"tiles/{place}/wall"] = metal_wall
        art[f"tiles/{place}/floor"] = plate
    # Your home: freshly carved rock underfoot.
    art["tiles/home/floor"] = strip([lambda s=s: floor_home(s) for s in range(4)])
    art["tiles/township_store/storage"] = ov_store_shelf()
    art["tiles/township_bar/storage"] = ov_bottles()
    # Psyche Township: P is a neighbour's door, V a window, G a pale garden, X a lamp post with string lights.
    art["tiles/psyche_township/cell"] = strip([lambda s=s: town_door(s) for s in (3, 8)])
    art["tiles/psyche_township/window"] = strip([lambda s=s: town_window(s) for s in (5, 6)])
    art["tiles/psyche_township/glass"] = strip([lambda s=s: town_garden(s) for s in range(3)])
    art["tiles/psyche_township/exhibit"] = town_lights()
    # The Rusty Rocket: bottles behind the bar, old string-light lamps, the captain's locked hatch.
    art["tiles/rusty_rocket/storage"] = ov_bottles()
    art["tiles/rusty_rocket/floor"] = strip([lambda s=s: floor_carpet(s) for s in range(3)])
    art["tiles/rusty_rocket/exhibit"] = town_lights(5)
    art["tiles/rusty_rocket/cell"] = locked_hatch()
    # The shipyard's conservatory plaza: G is its fountain, X its palms.
    art["tiles/shipyard_station/glass"] = big_fountain()
    art["tiles/shipyard_station/exhibit"] = palm()
    # Luna, Shackleton spaceport: F is the fused-regolith apron outside, S suit lockers, G regolith jars,
    # X a thumb-scan pillar, P the locked back room.
    art["tiles/luna_spaceport/floor_plate"] = strip([lambda s=s: regolith_slab(s) for s in range(1, 7)])
    art["tiles/luna_spaceport/storage"] = strip([lambda s=s: suit_locker(s) for s in (1, 2)])
    art["tiles/luna_spaceport/glass"] = regolith_jars()
    art["tiles/luna_spaceport/exhibit"] = thumb_scanner()
    art["tiles/luna_spaceport/cell"] = personnel_door()
    for name, make in CHARACTERS.items():
        art[f"characters/{name}"] = make()
    for name, make in SPARE_DROIDS.items():
        art[f"spare/{name}"] = make()
    for name, skin in BODIES.items():
        art[f"residents/{name}"] = sheet(lambda p, skin=skin: body_layer(p, skin))
    for name, (top, style, pants) in CLOTHES.items():
        extra = ("gloves",) if name == "clothes_ore_sorter" else ()
        art[f"residents/{name}"] = sheet(lambda p, a=(top, style, pants), e=extra: stack(clothes_layer(p, *a), extras_layer(p, e, a[0])))
    for name, (hair, style) in HAIRS.items():
        art[f"residents/{name}"] = sheet(lambda p, h=hair, s=style: hair_layer(p, h, s))
    return art


def save_all(out_dir=OUT_DIR, style="frontier"):
    set_style(style)
    for name, img in all_art().items():
        path = os.path.join(out_dir, *name.split("/")) + ".png"
        os.makedirs(os.path.dirname(path), exist_ok=True)
        to_palette(img).save(path)
        print("wrote", path)


if __name__ == "__main__":
    # python tools/make_art.py [out_dir] [frontier|cozy|retro]
    save_all(sys.argv[1] if len(sys.argv) > 1 else OUT_DIR, sys.argv[2] if len(sys.argv) > 2 else "frontier")
