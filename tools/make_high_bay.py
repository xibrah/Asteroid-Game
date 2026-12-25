"""High Bay Three, the dry-dock level under the Shipyard Station plaza (a huge dim hall of girders).
Props drawn with the make_props helpers. Run from the game folder: python make_high_bay.py [art_dir]"""
import math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
for d in (os.path.join(HERE, "..", "tools"), os.path.join(os.getcwd(), "tools")):
    if os.path.exists(os.path.join(d, "make_props.py")): sys.path.insert(0, d)
import make_art as A
import make_props as P
from make_props import T, canvas, LIT, LIT_TOP
from make_art import BRASS, STEEL, hline, vline, px, rect, shade, shaded_box, outline

WHITE, RAW, NAVY, GLASS = (194, 194, 209), (126, 126, 143), (75, 91, 171), (77, 166, 255)
RIB, DARK, SCAFF, INK = (96, 96, 112), (50, 41, 71), (255, 181, 112), (39, 39, 54)


def cruiser(w, h, x0, x1, mid, hmax, plated_from=.42, painted_from=.72, lamps=True, scaffold=True, gear_y=None):
    """A police cruiser, 40 m x 7.1 m. Side view, nose to the right. Bare ribs aft of plated_from, raw Psyche metal, then paint."""
    img = canvas(w, h)
    gear_y = gear_y or h - 1
    def half(x):
        t = (x - x0) / (x1 - x0)
        return max(0.0, math.sin(math.pi * min(1, t + .06))) ** .45 * hmax
    if scaffold:
        xe = int(x0 + (x1 - x0) * plated_from) + 12
        for x in range(x0 - 10, xe, 60):
            vline(img, x, 20, h - 1, shade(SCAFF, .7))
        for y in (mid - hmax - 6, mid + 4, h - 30):
            hline(img, x0 - 10, xe, y, shade(SCAFF, .7))
    for x in range(x0, x1):
        hh = half(x)
        if hh < 1.5:
            continue
        top, bot = int(mid - hh), int(mid + hh * .8)
        t = (x - x0) / (x1 - x0)
        for y in range(top, bot + 1):
            if t < plated_from:
                c = (shade(RIB, 1.15) if y < mid - hh * .4 else RIB) if (x % 24 < 3 or y - top < 2 or bot - y < 2 or (y - top) % 22 == 0) else DARK
            else:
                base = WHITE if t > painted_from else RAW
                c = shade(base, 1.2) if y < top + 4 else base if y < mid + 6 else shade(base, .78)
                if t <= painted_from and (x // 40) % 2 and y > top + 4:
                    c = shade(c, .94)                      # panel seams in the raw metal
            px(img, x, y, c)
        if t >= painted_from:
            for k in (8, 9, 10): px(img, x, mid + k, NAVY if k < 10 else shade(NAVY, .8))
        if plated_from + .04 < t < painted_from + .02 and x % 9 < 5:     # the viewport strip
            px(img, x, mid - 6, GLASS); px(img, x, mid - 5, GLASS); px(img, x, mid - 4, shade(GLASS, .75))
    L = x1 - x0
    cx = int(x0 + L * .89)                                # the raised canopy over the cockpit
    for x in range(cx - 40, cx + 40):
        r = 9 - abs(x - cx) / 4.5
        if r > 0:
            top = int(mid - half(x))
            for y in range(top - int(r), top + 1):
                px(img, x, y, GLASS if y > top - int(r) + 1 else shade(GLASS, 1.3))
    wx = int(x0 + L * .5)                                 # the stub wing and its VTOL fan
    rect(img, wx, mid + 16, wx + 90, mid + 22, RAW); hline(img, wx, wx + 90, mid + 16, shade(RAW, 1.25))
    shaded_box(img, wx + 24, mid + 23, wx + 64, mid + 34, (67, 67, 79)); hline(img, wx + 28, wx + 60, mid + 34, INK)
    hx = int(x0 + L * .6)                                 # the cargo hatch, open (Stella's held a rover)
    rect(img, hx, mid - 2, hx + 34, mid + 18, INK); rect(img, hx + 2, mid, hx + 32, mid + 16, shade(DARK, 1.3))
    rect(img, hx - 6, mid + 19, hx + 40, mid + 21, RAW)
    dx = int(x0 + L * .78)                                # the marines' side door
    rect(img, dx, mid - 10, dx + 12, mid + 12, shade(WHITE, .85)); vline(img, dx, mid - 10, mid + 12, shade(WHITE, .6))
    fx = int(x0 + L * .2)                                 # dorsal fin frame, not skinned yet
    for i in range(0, 50, 10):
        vline(img, fx + i, int(mid - half(fx + i)) - 18 + i // 4, int(mid - half(fx + i)), RIB)
    hline(img, fx, fx + 40, int(mid - half(fx)) - 18, RIB)
    for gx in (int(x0 + L * .28), int(x0 + L * .56), int(x0 + L * .92)):   # two mains and the nose gear
        top = int(mid + half(gx) * .8)
        for k in range(3): vline(img, gx + k, top, gear_y - 5, shade(STEEL, .8 + k * .1))
        rect(img, gx - 4, gear_y - 6, gx + 7, gear_y, (67, 67, 79))
    if lamps:
        for x in range(x0 + 20, x1, 120):                  # halogen work lamps on long cables
            vline(img, x, 0, 14, INK); rect(img, x - 3, 15, x + 3, 17, LIT_TOP); px(img, x, 18, LIT)
    return outline(img)


def cruiser_full():
    """The cruiser at its true 40 m (30 tiles at the game's scale), half built. 30 x 6."""
    return cruiser(30 * T, 6 * T, 30, 940, 100, 60, gear_y=191)


def keel_frame():
    """The next hull: only the keel and the first ribs are laid. 18 x 4."""
    w, h = 18 * T, 4 * T
    img = canvas(w, h)
    for x in range(20, w - 20):
        t = (x - 20) / (w - 40)
        hh = max(0.0, math.sin(math.pi * min(1, t + .06))) ** .45 * 44
        if hh < 2: continue
        top, bot = int(78 - hh), int(78 + hh * .8)
        if t < .55 and x % 16 < 3:
            for y in range(top, bot + 1): px(img, x, y, RIB if y > 78 - hh * .4 else shade(RIB, 1.15))
        for y in (bot, bot - 1): px(img, x, y, shade(RAW, .8))           # the keel
        if x % 16 < 3 and t >= .55:
            px(img, x, bot - 2, RIB)
    for x in range(40, w - 40, 70):                         # keel blocks
        shaded_box(img, x, 118, x + 18, 127, BRASS)
    return outline(img)


def reactor_cradle():
    """A molten-salt reactor waiting in sub-assembly: numbered feed loops, on a brass cradle. 3 x 2."""
    img = canvas(3 * T, 2 * T)
    shaded_box(img, 4, 50, 91, 63, BRASS)
    shaded_box(img, 14, 12, 82, 50, shade(STEEL, 1.1))
    for i, x in enumerate(range(20, 80, 14)):
        rect(img, x, 18, x + 6, 44, shade(STEEL, .75)); px(img, x + 3, 22, (255, 228, 120))
    rect(img, 40, 4, 56, 12, (67, 67, 79)); rect(img, 44, 6, 52, 9, (102, 255, 227))
    return outline(img)


def airlock_door():
    """The big airlock out to the flight deck, closed. 3 x 3, against the right wall."""
    img = canvas(3 * T, 3 * T)
    shaded_box(img, 0, 0, 95, 95, (67, 67, 79))
    shaded_box(img, 8, 10, 87, 95, shade(STEEL, .95))
    vline(img, 47, 10, 95, INK); vline(img, 48, 10, 95, shade(STEEL, .6))
    for y in range(20, 92, 12):
        for x in (14, 60):
            hline(img, x, x + 20, y, shade(STEEL, .8))
    for x in range(8, 88, 8):                              # hazard stripes
        rect(img, x, 2, x + 3, 7, (255, 228, 120))
    rect(img, 40, 0, 56, 1, (235, 86, 75))
    return outline(img)


def scaffold_tower():
    """A rolling scaffold tower. 2 x 5."""
    img = canvas(2 * T, 5 * T)
    for x in (4, 58):
        vline(img, x, 0, 159, SCAFF); vline(img, x + 1, 0, 159, shade(SCAFF, .7))
    for y in range(4, 156, 30):
        hline(img, 4, 59, y, SCAFF); rect(img, 6, y + 1, 57, y + 3, shade(STEEL, .9))
        for i in range(52): px(img, 6 + i, y + 4 + i * 24 // 52, shade(SCAFF, .7))
    for x in (2, 56): rect(img, x, 154, x + 6, 159, INK)
    return outline(img)


PROPS = {"cruiser_full": cruiser_full, "keel_frame": keel_frame, "reactor_cradle": reactor_cradle,
         "airlock_door": airlock_door, "scaffold_tower": scaffold_tower}

def bay_door():
    """The big airlock the cruisers taxi out through to the flight deck: the whole end wall. 3 x 12.
    Two leaves meet in the middle, hazard chevrons, a red lamp over each leaf, a small crew hatch below."""
    w, h = 3 * T, 12 * T
    img = canvas(w, h)
    shaded_box(img, 0, 0, w - 1, h - 1, (67, 67, 79))                       # the frame in the wall
    for x0, x1 in ((10, 47), (48, 85)):                                     # two leaves
        shaded_box(img, x0, 10, x1, h - 6, shade(STEEL, .95))
        for y in range(24, h - 10, 22):
            hline(img, x0 + 3, x1 - 3, y, shade(STEEL, .78)); hline(img, x0 + 3, x1 - 3, y + 1, shade(STEEL, 1.15))
    vline(img, 47, 10, h - 6, INK)
    for y in range(12, h - 8, 10):                                          # chevrons down the meeting edge
        for k in range(5):
            px(img, 42 + k, y + k, (255, 228, 120)); px(img, 53 - k, y + k, (255, 228, 120))
    for x in (24, 66):
        rect(img, x, 2, x + 6, 7, (235, 86, 75)); px(img, x + 3, 4, (255, 211, 120))
    shaded_box(img, 56, h - 42, 76, h - 7, shade(STEEL, .8)); rect(img, 62, h - 34, 70, h - 28, (102, 255, 227))   # crew hatch
    for x in range(10, 86, 8):
        rect(img, x, h - 5, x + 3, h - 1, (255, 228, 120))                  # floor stripe
    return outline(img)

PROPS["bay_door"] = bay_door


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "art")
    os.makedirs(os.path.join(out, "props"), exist_ok=True)
    A.set_style("frontier")
    for n, f in PROPS.items():
        A.to_palette(f()).save(os.path.join(out, "props", n + ".png"))
