"""Shipyard Station plaza, redone in the books' style: a glass conservatory in a revived Beaux-Arts style,
City Beautiful: grand archways, towering columns, lush greenery, fountains.
Cream stone and brass, verdigris ironwork in the dome. Industrial rooms keep metal plate (F).
Run from the game folder: python make_plaza.py [art_dir]"""
import math, os, random, sys
HERE = os.path.dirname(os.path.abspath(__file__))
for d in (os.path.join(HERE, "..", "tools"), os.path.join(os.getcwd(), "tools")):
    if os.path.exists(os.path.join(d, "make_props.py")): sys.path.insert(0, d)
from PIL import Image
import make_art as A
import make_props as P
from make_art import new, rect, hline, vline, px, shade, shaded_box, outline, speckle, strip, autotile, rgba, T

CREAM, PALE, GREY, GOLD, BRASS = (255, 255, 235), (194, 194, 209), (126, 126, 143), (242, 166, 94), (190, 150, 70)
TERRA, VERD, VERD_L, INK = (186, 97, 86), (61, 110, 112), (102, 255, 227), (39, 39, 54)
LEAF, LEAF_L, LEAF_D, PINK, ROSE = (60, 163, 112), (143, 222, 93), (61, 110, 112), (255, 181, 181), (255, 107, 151)


def floor_paving(seed):
    """Plaza paving: big cream and pale slabs, thin brass joints, a terracotta inlay at the corners."""
    rng = random.Random(seed)
    img = new()
    for i, (ox, oy) in enumerate(((0, 0), (16, 0), (0, 16), (16, 16))):
        c = CREAM if (i in (0, 3)) ^ (seed % 2 == 1) else shade(CREAM, .93)
        rect(img, ox, oy, ox + 15, oy + 15, c)
        speckle(img, rng, ox + 1, oy + 1, ox + 14, oy + 14, [shade(c, .96), shade(c, 1.02)], 10)
    hline(img, 0, 31, 0, shade(PALE, .95)); vline(img, 0, 0, 31, shade(PALE, .95))
    hline(img, 0, 31, 16, shade(PALE, 1.05)); vline(img, 16, 0, 31, shade(PALE, 1.05))
    if seed % 2 == 0: px(img, 0, 0, TERRA)
    return img


def wall_stone(up, right, down, left):
    """Cream limestone seen from above at a slant: dressed blocks on top, a brass cornice and a
    rusticated face where nothing stands in front. Lone pieces read as columns."""
    img = new()
    face_h = 0 if down else 12
    ty = 31 - face_h
    rect(img, 0, 0, 31, ty, shade(PALE, 1.02))
    for y in range(0, ty + 1, 8):
        hline(img, 0, 31, y, shade(PALE, .9))
        off = 8 if (y // 8) % 2 else 0
        for x in range(off, 32, 16): vline(img, x, y, min(ty, y + 7), shade(PALE, .9))
    if not up: hline(img, 0, 31, 0, CREAM)
    if not left: vline(img, 0, 0, ty, CREAM)
    if not right: vline(img, 31, 0, ty, shade(PALE, .9))
    if face_h:
        fy = ty + 1
        hline(img, 0, 31, fy, GOLD); hline(img, 0, 31, fy + 1, shade(GOLD, .75))       # brass cornice
        rect(img, 0, fy + 2, 31, 31, CREAM)
        for y in range(fy + 5, 31, 4): hline(img, 0, 31, y, shade(PALE, 1.0))       # rustication
        if not left and not right:                                                   # a column: fluting
            for x in (8, 14, 20): vline(img, x, fy + 2, 31, shade(PALE, .8))
            rect(img, 4, 29, 27, 31, shade(PALE, .75))
    if not left and not right and not up and not down:                               # a lone column, round on top
        for x, y in ((0, 0), (31, 0), (0, ty), (31, ty)): px(img, x, y, (0, 0, 0, 0))
        rect(img, 10, 6, 21, 14, GOLD); rect(img, 12, 8, 19, 12, shade(GOLD, 1.15))  # a brass capital
    return img


def dome_backdrop():
    """The crystal conservatory: stars through glass, carried on verdigris ironwork. 512 x 256, seamless."""
    rng = random.Random(9)
    w, h = 512, 256
    img = Image.new("RGBA", (w, h), rgba((39, 39, 54)))
    for _ in range(260):
        img.putpixel((rng.randint(0, w - 1), rng.randint(0, h - 1)), rgba(rng.choice([(96, 96, 112), (194, 194, 209), CREAM])))
    for y in range(h):                                     # a faint teal glint in the glass, stronger low down
        if y % 3 == 0:
            for x in range(0, w, 2):
                if rng.random() < .04 + .2 * y / h: img.putpixel((x, y), rgba((50, 62, 79)))
    for x0 in range(0, w, 32):                             # thin glazing bars in a diamond lattice
        for y in range(h):
            for x in (x0 + (y // 2) % 32, x0 + 31 - (y // 2) % 32):
                img.putpixel((x % w, y), rgba((50, 62, 79)))
    for x0 in range(0, w, 64):                             # the main ribs, bowed like a dome's meridians
        for y in range(h):
            x = x0 + int(6 * math.sin(math.pi * y / h))
            img.putpixel((x % w, y), rgba(shade(VERD, 1.3))); img.putpixel(((x + 1) % w, y), rgba(VERD))
    for y in range(40, h, 54):                             # rings of the dome
        for x in range(w):
            img.putpixel((x, y), rgba(VERD)); img.putpixel((x, y + 1), rgba(shade(VERD, .7)))
        for x in range(0, w, 32):
            img.putpixel((x, y - 1), rgba(GOLD))
    return img


def arch_span():
    """A grand archway between two columns, drawn over the player. 4 x 3 (columns stand at both ends)."""
    w, h = 4 * T, 3 * T
    img = P.canvas(w, h)
    for x in range(w):
        t = (x - 4) / (w - 9)
        y_in = int(60 - 44 * math.sin(math.pi * min(1, max(0, t)))) if 0 <= t <= 1 else 60
        for y in range(0, y_in):
            c = CREAM if y > 12 else shade(PALE, 1.05)
            if y in (12, 13): c = GOLD if y == 12 else shade(GOLD, .75)
            if y > 13 and y >= y_in - 5: c = shade(PALE, .92)
            px(img, x, y, c)
        if 0 <= t <= 1:
            px(img, x, y_in - 1, shade(PALE, .75))
    shaded_box(img, w // 2 - 6, y_in - 0 if False else 14, w // 2 + 5, 26, GOLD)          # the keystone
    for x in range(8, w - 8, 12): px(img, x, 6, GOLD)                                 # dentils
    return outline(img)


def lamp_globe():
    """A Beaux-Arts lamp standard: verdigris post, a white globe. 1 x 2."""
    img = P.canvas(T, 2 * T)
    vline(img, 15, 14, 58, VERD); vline(img, 16, 14, 58, shade(VERD, .7))
    shaded_box(img, 11, 56, 20, 63, VERD); hline(img, 10, 21, 56, shade(VERD, 1.3))
    for y in range(2, 14):
        r = 6 - abs(y - 8) * .8
        hline(img, int(16 - r), int(15 + r), y, CREAM if y < 9 else (255, 238, 180))
    hline(img, 12, 19, 14, BRASS)
    return outline(img)


def flower_bed(seed=1):
    """A stone planter of lush greenery and flowers. 3 x 1."""
    rng = random.Random(seed)
    img = P.canvas(3 * T, T)
    shaded_box(img, 1, 14, 94, 31, PALE); hline(img, 1, 94, 14, CREAM); hline(img, 1, 94, 15, GOLD)
    for _ in range(70):
        x, y = rng.randint(4, 91), rng.randint(2, 15)
        c = rng.choice([LEAF, LEAF, LEAF_L, LEAF_D])
        rect(img, x - 1, y, x + 1, y + 2, c)
    for _ in range(18):
        x, y = rng.randint(5, 90), rng.randint(3, 12)
        px(img, x, y, rng.choice([PINK, ROSE, (255, 228, 120), CREAM]))
    return outline(img)


def lift_kiosk():
    """The lift down to the High Bays: a little Beaux-Arts pavilion with brass doors and a down arrow. 3 x 3."""
    img = P.canvas(3 * T, 3 * T)
    shaded_box(img, 4, 20, 91, 95, CREAM)
    for x in (4, 84): rect(img, x, 20, x + 7, 95, shade(PALE, 1.02)); vline(img, x + 3, 24, 92, shade(PALE, .8))
    for x in range(14, 82):                                # the arch over the doors
        t = (x - 14) / 67
        y = int(46 - 18 * math.sin(math.pi * t))
        for yy in range(y, 95): px(img, x, yy, shade(BRASS, .9) if yy > 50 else INK)
    rect(img, 18, 50, 46, 94, BRASS); rect(img, 49, 50, 77, 94, BRASS)
    vline(img, 47, 50, 94, INK); vline(img, 48, 50, 94, shade(BRASS, .6))
    for y in range(56, 92, 9):
        hline(img, 22, 42, y, shade(BRASS, .8)); hline(img, 53, 73, y, shade(BRASS, .8))
    rect(img, 0, 12, 95, 20, shade(PALE, 1.05)); hline(img, 0, 95, 12, GOLD); hline(img, 0, 95, 13, shade(GOLD, .75))
    for i, x in enumerate(range(42, 54)): px(img, x, 34 + abs(x - 47.5) // 1 * 0 + 0, VERD_L) if False else None
    for k in range(6):                                     # a down arrow lit in the arch
        hline(img, 42 + k, 53 - k, 30 + k, (255, 228, 120))
    rect(img, 46, 22, 49, 29, (255, 228, 120))
    rect(img, 30, 2, 65, 11, VERD); hline(img, 30, 65, 2, shade(VERD, 1.3))      # a verdigris cresting
    return outline(img)


PROPS = {"arch_span": arch_span, "lamp_globe": lamp_globe, "flower_bed": flower_bed, "lift_kiosk": lift_kiosk}
TILES = {"tiles/shipyard_station/floor": lambda: strip([lambda s=s: floor_paving(s) for s in range(4)]),
         "tiles/shipyard_station/wall": lambda: autotile(wall_stone)}

FONT = {"H": ["101", "101", "111", "101", "101"], "O": ["111", "101", "101", "101", "111"], "T": ["111", "010", "010", "010", "010"],
        "E": ["111", "100", "110", "100", "111"], "L": ["100", "100", "100", "100", "111"], "C": ["111", "100", "100", "100", "111"],
        "A": ["111", "101", "111", "101", "101"], "F": ["111", "100", "110", "100", "100"], "P": ["111", "101", "111", "100", "100"],
        "Z": ["111", "001", "010", "100", "111"], " ": ["000"] * 5}


def letters(img, x, y, text, c):
    for ch in text:
        for r, row in enumerate(FONT[ch]):
            for k, b in enumerate(row):
                if b == "1": px(img, x + k, y + r, c)
        x += 4


def cafe_front():
    """The street cafe beside the plaza: a stone shopfront, a striped awning, a glazed door, a menu board. 6 x 3."""
    w, h = 6 * T, 3 * T
    img = P.canvas(w, h)
    shaded_box(img, 0, 8, w - 1, h - 1, CREAM)
    rect(img, 0, 8, w - 1, 15, shade(PALE, 1.02)); hline(img, 0, w - 1, 15, GOLD)
    letters(img, w // 2 - 10, 9, "CAFE", shade(VERD, .9))
    for i, x in enumerate(range(0, w, 12)):                     # the awning
        rect(img, x, 18, x + 11, 30, (186, 97, 86) if i % 2 else CREAM)
        for k in range(4): px(img, x + 2 + k * 3, 31, (186, 97, 86) if i % 2 else CREAM)
    hline(img, 0, w - 1, 17, shade(BRASS, .8))
    for x0 in (8, 120):                                          # big windows, warm inside
        rect(img, x0, 38, x0 + 62, 82, (255, 238, 180)); rect(img, x0 + 2, 40, x0 + 60, 80, (255, 211, 120))
        for x in range(x0 + 16, x0 + 62, 16): vline(img, x, 38, 82, BRASS)
        hline(img, x0, x0 + 62, 60, BRASS)
        for k in range(5): px(img, x0 + 8 + k * 11, 74, (186, 97, 86)); px(img, x0 + 8 + k * 11, 73, CREAM)   # cups on the sill
    rect(img, 80, 36, 110, 95, BRASS); rect(img, 84, 40, 106, 90, (255, 238, 180)); vline(img, 95, 40, 90, BRASS)
    shaded_box(img, 172, 66, 186, 92, INK); letters(img, 174, 70, "  ", CREAM)
    for y in (72, 78, 84): hline(img, 174, 184, y, CREAM)
    return outline(img)


def hotel_sign():
    """PLAZA HOTEL in brass letters on a stone pediment, over the hotel doors. 4 x 1, drawn over the player."""
    img = P.canvas(4 * T, T)
    shaded_box(img, 2, 10, 125, 27, shade(PALE, 1.04)); hline(img, 2, 125, 10, GOLD); hline(img, 2, 125, 27, shade(GOLD, .7))
    for x in range(40, 88):                                       # a little pediment on top
        y = 10 - int(8 - abs(x - 64) / 3)
        if y < 10: vline(img, x, max(2, y), 9, shade(PALE, 1.04))
    letters(img, 20, 16, "PLAZA HOTEL", shade(GOLD, .85))
    return outline(img)


def chandelier():
    """A crystal chandelier, seen hanging overhead. 2 x 2, all of it drawn over the player."""
    img = P.canvas(2 * T, 2 * T)
    vline(img, 31, 0, 12, BRASS); vline(img, 32, 0, 12, shade(BRASS, .7))
    for ring, (r, y) in enumerate(((22, 22), (14, 30), (7, 37))):
        for x in range(32 - r, 32 + r):
            px(img, x, y, BRASS)
            if x % 4 == 0:
                px(img, x, y + 1, CREAM); px(img, x, y + 2, (102, 255, 227) if (x // 4) % 3 == 0 else (255, 255, 235)); px(img, x, y + 3, CREAM)
    for x in (12, 24, 40, 52): rect(img, x, 16, x + 1, 20, (255, 238, 180))
    px(img, 32, 44, CREAM); px(img, 32, 45, (102, 255, 227))
    return outline(img)


def grand_stair():
    """The hotel's grand staircase up to the suites and the penthouse. 3 x 2."""
    img = P.canvas(3 * T, 2 * T)
    for i in range(8):                                            # steps rising away from you
        y = 60 - i * 7
        rect(img, 8 + i, y - 6, 87 - i, y, CREAM if i % 2 else shade(PALE, 1.06)); hline(img, 8 + i, 87 - i, y - 6, shade(PALE, .85))
        rect(img, 30, y - 6, 65, y, (176, 48, 92) if i % 2 else (150, 66, 83))        # the red runner
    for x in (2, 88):
        rect(img, x, 6, x + 5, 63, shade(BRASS, .9)); px(img, x + 2, 4, GOLD); px(img, x + 3, 4, GOLD)
    return outline(img)


OVER = {"arch_span", "hotel_sign", "chandelier"}
PROPS.update({"cafe_front": cafe_front, "hotel_sign": hotel_sign, "chandelier": chandelier, "grand_stair": grand_stair})


def residence_block(seed=1):
    """Technician housing: a towering residential block in the plaza's stone, balconies with plants,
    small windows lit warm. 5 x 5, its front faces the street."""
    rng = random.Random(seed)
    w, h = 5 * T, 5 * T
    img = P.canvas(w, h)
    shaded_box(img, 0, 0, w - 1, h - 1, shade(PALE, 1.04))
    hline(img, 0, w - 1, 0, CREAM); hline(img, 0, w - 1, 6, GOLD); hline(img, 0, w - 1, 7, shade(GOLD, .75))
    for fl, y in enumerate(range(14, h - 34, 26)):
        for x in range(8, w - 16, 24):
            lit = rng.random() < .7
            rect(img, x, y, x + 12, y + 14, (255, 211, 120) if lit else (50, 62, 79)); vline(img, x + 6, y, y + 14, shade(PALE, .9))
            if fl % 2 == 0:                                   # a balcony with a plant
                hline(img, x - 3, x + 15, y + 15, shade(BRASS, .9)); vline(img, x - 3, y + 11, y + 15, shade(BRASS, .9)); vline(img, x + 15, y + 11, y + 15, shade(BRASS, .9))
                if rng.random() < .7: rect(img, x + rng.randint(0, 9), y + 10, x + 3 + rng.randint(0, 9), y + 14, rng.choice([LEAF, LEAF_L]))
    rect(img, w // 2 - 10, h - 30, w // 2 + 9, h - 1, shade(BRASS, .9)); rect(img, w // 2 - 7, h - 27, w // 2 + 6, h - 1, (255, 238, 180))
    vline(img, w // 2, h - 27, h - 1, shade(BRASS, .9))
    return outline(img)


def bandstand():
    """The ballroom's little stage, for a band at a reception. 4 x 2."""
    img = P.canvas(4 * T, 2 * T)
    shaded_box(img, 0, 30, 127, 63, (150, 66, 83)); hline(img, 0, 127, 30, GOLD)
    for x in range(4, 124, 8): vline(img, x, 34, 62, shade((150, 66, 83), .85))
    for x in (16, 52, 92):                                    # music stands
        vline(img, x, 12, 30, BRASS); rect(img, x - 4, 10, x + 4, 14, INK)
    shaded_box(img, 64, 14, 82, 30, INK); hline(img, 64, 82, 18, CREAM)          # a piano
    return outline(img)


PROPS.update({"residence_block": residence_block, "residence_block_b": lambda: residence_block(5), "bandstand": bandstand})


def arched_window():
    """V on the plaza level: a tall arched window in cream stone, stars and the station's lights beyond."""
    img = new()
    rect(img, 0, 0, 31, 31, shade(PALE, 1.02))
    for y in range(4, 30):
        for x in range(7, 25):
            r = math.hypot(x - 15.5, y - 12)
            if y >= 12 or r <= 8.5:
                px(img, x, y, (50, 62, 79) if (x + y) % 9 else (194, 194, 209))
    for y in range(4, 30): px(img, 15, y, BRASS) if y > 5 else None
    hline(img, 7, 24, 18, BRASS)
    for x, y in ((10, 14), (20, 22), (12, 25)): px(img, x, y, CREAM)
    hline(img, 5, 26, 30, CREAM); hline(img, 5, 26, 31, shade(PALE, .8))
    return img

TILES["tiles/shipyard_station/window"] = lambda: arched_window()


FONT.update({"B": ["110", "101", "110", "101", "110"], "R": ["110", "101", "110", "101", "101"], "S": ["111", "100", "111", "001", "111"],
             "I": ["111", "010", "010", "010", "111"], "H": ["101", "101", "111", "101", "101"], "N": ["101", "111", "111", "111", "101"], "U": ["101", "101", "101", "101", "111"],
             "G": ["111", "100", "101", "101", "111"]})


def shop_front(name, awning=(61, 110, 112)):
    """A narrow shopfront on a plaza street (a bar, a bistro): stone, a striped awning, one warm window. 4 x 3."""
    w, h = 4 * T, 3 * T
    img = P.canvas(w, h)
    shaded_box(img, 0, 8, w - 1, h - 1, shade(PALE, 1.03))
    rect(img, 0, 8, w - 1, 15, CREAM); hline(img, 0, w - 1, 15, GOLD)
    letters(img, w // 2 - len(name) * 2, 9, name, shade(TERRA, .9))
    for i, x in enumerate(range(0, w, 12)):
        rect(img, x, 18, x + 11, 28, awning if i % 2 else CREAM)
    hline(img, 0, w - 1, 17, shade(BRASS, .8))
    rect(img, 8, 38, 70, 80, (255, 211, 120)); hline(img, 8, 70, 58, BRASS)
    for x in range(24, 70, 16): vline(img, x, 38, 80, BRASS)
    rect(img, 84, 36, 116, 95, BRASS); rect(img, 88, 40, 112, 90, (176, 98, 60)); px(img, 108, 66, GOLD)
    return outline(img)


def balcony():
    """An iron balcony jutting over a narrow street: a stone slab, a brass rail, potted plants, and the dark
    of the open doors behind it. Seen from above, drawn over the player. 2 x 1."""
    img = P.canvas(2 * T, T)
    rect(img, 1, 0, 62, 5, (50, 62, 79))                      # the shadowed doorway above
    shaded_box(img, 0, 6, 63, 15, shade(PALE, 1.02)); hline(img, 0, 63, 15, shade(PALE, .75))
    for x in range(2, 62, 5): vline(img, x, 16, 24, shade(BRASS, .9))
    hline(img, 0, 63, 16, BRASS); hline(img, 0, 63, 24, shade(BRASS, .8))
    for x in (6, 44): rect(img, x, 9, x + 7, 14, TERRA); rect(img, x - 1, 3, x + 8, 9, LEAF); px(img, x + 3, 4, PINK)
    return outline(img)


def balcony_side():
    """The same balcony on a wall that faces sideways: it juts out to the left. 1 x 2, drawn over the player."""
    img = P.canvas(T, 2 * T)
    shaded_box(img, 10, 0, 31, 63, shade(PALE, 1.02)); vline(img, 10, 0, 63, shade(PALE, .75))
    for y in range(2, 62, 5): hline(img, 2, 9, y, shade(BRASS, .9))
    vline(img, 2, 0, 63, BRASS); vline(img, 9, 0, 63, shade(BRASS, .8))
    for y in (8, 42): rect(img, 18, y, 25, y + 7, TERRA); rect(img, 16, y - 4, 27, y + 2, LEAF)
    return outline(img)


def stair_down():
    """The stair from the executive level: a stone well with brass balustrades, steps sinking into shadow. 3 x 2."""
    img = P.canvas(3 * T, 2 * T)
    shaded_box(img, 0, 0, 95, 63, shade(PALE, 1.02))
    for i in range(8):                                           # steps going down, darker the deeper
        y = 6 + i * 7
        rect(img, 10, y, 85, y + 6, shade(CREAM, 1 - i * .09)); hline(img, 10, 85, y + 6, shade(PALE, .8 - i * .06))
        rect(img, 38, y, 57, y + 6, shade((150, 66, 83), 1 - i * .08))
    for x in (4, 86):
        rect(img, x, 2, x + 5, 63, shade(BRASS, .9)); hline(img, x, x + 5, 2, GOLD)
    return outline(img)


OVER |= {"balcony", "balcony_side"}
PROPS.update({"bar_front": lambda: shop_front("BAR", (176, 48, 92)), "bistro_front": lambda: shop_front("BISTRO"), "gifts_front": lambda: shop_front("GIFTS", (242, 166, 94)),
              "balcony": balcony, "balcony_side": balcony_side, "stair_down": stair_down})


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "art")
    A.set_style("frontier")
    for sub in ("props", "tiles/shipyard_station", "backdrops"): os.makedirs(os.path.join(out, sub), exist_ok=True)
    for n, f in PROPS.items():
        img = A.to_palette(f())
        if n in OVER:                                  # drawn over the player: the base picture stays empty
            img.save(os.path.join(out, "props", n + "_over.png")); img = P.canvas(*img.size)
        img.save(os.path.join(out, "props", n + ".png"))
    for n, f in TILES.items(): A.to_palette(f()).save(os.path.join(out, n + ".png"))
    A.to_palette(dome_backdrop()).save(os.path.join(out, "backdrops", "shipyard_station.png"))
