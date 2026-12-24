# Asteroid Frontier: code-drawn art for space. Ship tiles, faction ship styles, the space backdrop, planets.
# Same palette and helpers as make_art.py, so it all matches.
#
#   python tools/make_ships.py [art_dir]        (default assets/art)
#
# Ships stay what Max made them: a grid of letters in assets/ships/<ship>.csv, 16 px a letter.
# This draws pictures for the letters, so any layout gets plating, a canopy, nozzles and so on:
#
#   assets/art/ships/<style>/hull.png        64 x 64, a 4 x 4 sheet of 16 px cells. Every letter that isn't E
#                                            gets the hull cell picked by which neighbours are ship too
#                                            (up 1, right 2, down 4, left 8, added: cell n is column n % 4, row n // 4).
#   assets/art/ships/<style>/<part>.png      drawn on top of the hull cell. 16 x 16 for one picture, or 64 x 64
#                                            picked the same way as the hull, for parts that point out of the ship.
#       C cockpit   P power_core   G shield   O cargo   X special      (16 x 16)
#       T thruster  S steering     W weapon                            (64 x 64: the nozzle or barrel points
#                                                                       out of whichever side is open)
#   <style> is player, earth, mars, pallas, freighter or township (Psyche's miners; X is their drill). A ship CSV can say "# Style: earth"; player is the default.
#
#   assets/art/backdrops/space.png           1024 x 1024, seamless: the far sky (space_travel.py already loads it).
#   assets/art/space/<place>.png             planets, moons and asteroids for the space view, about 64 to 160 px.
#   assets/art/space/mining_beam.png         32 x 8, repeats along a mining beam pointing right; mining_hit.png 16 x 16.

import math
import os
import random
import sys

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_art as A                                                        # noqa: E402
from make_art import hline, px, rect, rgba, shade, vline                   # noqa: E402

S = 16
DARK = (39, 39, 54)
GLASS = (77, 166, 255)
GLOW = (255, 228, 120)

# Each faction's ships: plating, a darker trim colour, and a stripe.
STYLES = {
    "player":    {"plate": (126, 126, 143), "trim": (75, 91, 171),  "stripe": (255, 145, 102)},   # salvaged, orange
    "earth":     {"plate": (194, 194, 209), "trim": (75, 91, 171),  "stripe": (77, 166, 255)},    # white and blue
    "mars":      {"plate": (150, 66, 83),   "trim": (67, 67, 79),   "stripe": (242, 166, 94)},    # rust red, brass
    "pallas":    {"plate": (67, 67, 79),    "trim": (39, 39, 54),   "stripe": (235, 86, 75)},     # black and red
    "freighter": {"plate": (186, 132, 96),  "trim": (110, 84, 64),  "stripe": (255, 228, 120)},   # Rodgers ochre
    "township":  {"plate": (126, 126, 143), "trim": (150, 66, 83),  "stripe": (143, 222, 93)},    # Crevice metal, pale green
}


def cell():
    return Image.new("RGBA", (S, S), (0, 0, 0, 0))


def mask_sheet(draw):
    """draw(mask) -> 16 x 16 picture. Returns the 64 x 64 sheet, cell n for mask n."""
    out = Image.new("RGBA", (S * 4, S * 4), (0, 0, 0, 0))
    for m in range(16):
        out.paste(draw(m), (m % 4 * S, m // 4 * S))
    return out


def opens(m):
    """The open sides of a cell (no ship there), as (dx, dy)."""
    return [d for bit, d in ((1, (0, -1)), (2, (1, 0)), (4, (0, 1)), (8, (-1, 0))) if not m & bit]


# ---------------------------------------------------------------- the hull

def hull(style, seed=0):
    p = STYLES[style]
    lo, mid, hi = shade(p["plate"], .7), p["plate"], shade(p["plate"], 1.22)

    def draw(m):
        img = cell()
        rect(img, 0, 0, 15, 15, mid)
        up, right, down, left = m & 1, m & 2, m & 4, m & 8
        # panel seams: a plate every cell, rivets at the corners
        hline(img, 1, 14, 15, shade(mid, .9)); vline(img, 15, 1, 14, shade(mid, .93))   # faint seams
        px(img, 13, 13, shade(mid, .8)); px(img, 2, 13, shade(mid, .8))
        if style == "pallas" and m in (7, 11, 13, 14):                  # privateers patch what they shoot
            rect(img, 4, 5, 10, 10, (96, 96, 112)); hline(img, 4, 10, 5, (126, 126, 143))
        if style == "player" and m % 3 == 0:
            px(img, 7, 9, (186, 97, 86)); px(img, 8, 9, shade((186, 97, 86), .7))   # a bit of rust
        # the outside edge: light on top and left, shadow below and right, a dark outline
        if not up:
            hline(img, 0, 15, 0, DARK); hline(img, 0, 15, 1, hi); hline(img, 0, 15, 2, hi)
        if not left:
            vline(img, 0, 0, 15, DARK); vline(img, 1, 1, 15, hi)
        if not down:
            hline(img, 0, 15, 15, DARK); hline(img, 0, 15, 14, lo); hline(img, 0, 15, 13, lo)
        if not right:
            vline(img, 15, 0, 15, DARK); vline(img, 14, 0, 14, lo)
        # round off outside corners
        for need, (cx, cy), (sx, sy) in (((up, left), (0, 0), (1, 1)), ((up, right), (15, 0), (-1, 1)),
                                         ((down, left), (0, 15), (1, -1)), ((down, right), (15, 15), (-1, -1))):
            if not need[0] and not need[1]:
                for dx, dy in ((0, 0), (1, 0), (0, 1), (2, 0), (0, 2), (1, 1)):
                    img.putpixel((cx + sx * dx, cy + sy * dy), (0, 0, 0, 0))
                for dx, dy in ((3, 0), (2, 1), (1, 2), (0, 3)):
                    img.putpixel((cx + sx * dx, cy + sy * dy), rgba(DARK))
        if style == "township" and not up:                         # string lights along the top, like the Crevice
            for x in (3, 11):
                px(img, x, 3, GLOW); px(img, x, 4, (242, 166, 94))
        # the faction stripe along long open edges
        if not up and left and right:
            hline(img, 0, 15, 4, p["stripe"])
        if not down and left and right:
            hline(img, 0, 15, 11, p["trim"])
        return img
    return mask_sheet(draw)


# ---------------------------------------------------------------- parts drawn on the hull

def cockpit(style):
    p = STYLES[style]
    img = cell()
    rect(img, 3, 3, 12, 12, p["trim"])
    for y in range(4, 12):
        for x in range(4, 12):
            d = (x - 4) + (y - 4)
            px(img, x, y, shade(GLASS, 1.35) if d < 3 else GLASS if d < 9 else shade(GLASS, .65))
    px(img, 5, 5, (255, 255, 235)); px(img, 6, 5, (255, 255, 235)); px(img, 5, 6, (255, 255, 235))
    return img


def power_core(style):
    img = cell()
    rect(img, 3, 3, 12, 12, shade(STYLES[style]["trim"], .8))
    for y in range(16):
        for x in range(16):
            d = math.hypot(x - 7.5, y - 7.5)
            if d < 4.6:
                px(img, x, y, (255, 255, 235) if d < 1.6 else GLOW if d < 3 else (242, 166, 94))
    for x, y in ((4, 4), (11, 4), (4, 11), (11, 11)):
        px(img, x, y, (190, 150, 70))
    return img


def shield(style):
    img = cell()
    green = (143, 222, 93)
    rect(img, 4, 4, 11, 11, shade(STYLES[style]["trim"], .8))
    for r, c in ((5, (60, 163, 112)), (3, green), (1, (207, 255, 112))):
        for a in range(0, 360, 20):
            px(img, int(7.5 + r * math.cos(math.radians(a))), int(7.5 + r * math.sin(math.radians(a))), c)
    return img


def cargo(style):
    """A cargo container clamped to the hull. Rows of them read as one long hold."""
    p = STYLES[style]
    img = cell()
    box = shade(p["stripe"], .75) if style == "freighter" else shade(p["plate"], .8)
    rect(img, 1, 2, 14, 13, box)
    for x in range(2, 14, 3):
        vline(img, x, 3, 12, shade(box, .8))                         # corrugated sides
    hline(img, 1, 14, 2, shade(box, 1.2)); hline(img, 1, 14, 13, shade(box, .55))
    px(img, 1, 2, (190, 150, 70)); px(img, 14, 2, (190, 150, 70))    # clamps
    if style == "township":                                         # open ore bins: lumps of metal ore
        rect(img, 2, 3, 13, 12, (67, 67, 79))
        rng = random.Random(5)
        for _ in range(14):
            x, y = rng.randint(3, 11), rng.randint(4, 10)
            c = rng.choice([(126, 126, 143), (186, 97, 86), (255, 228, 120), (96, 96, 112)])
            rect(img, x, y, x + 1, y + 1, c)
    return img


def special(style):
    if style == "township":
        return drill_head()
    img = cell()
    purple = (189, 72, 130)
    rect(img, 6, 9, 9, 13, shade(STYLES[style]["trim"], .9))
    vline(img, 7, 2, 9, (194, 194, 209)); vline(img, 8, 3, 9, (126, 126, 143))
    for x in range(3, 13):                                            # a sensor dish
        y = 5 + abs(x - 7) // 2
        px(img, x, y, purple)
    px(img, 7, 1, (255, 107, 151))
    return img


def drill_head():
    """The township miners' rig: a toothed drill head on a short arm."""
    img = cell()
    rect(img, 6, 9, 9, 15, (110, 84, 64)); vline(img, 6, 9, 15, (150, 120, 90))
    for y in range(1, 10):                                           # the bit, widest at the base
        w = 1 + (y * 4) // 9
        for x in range(8 - w, 8 + w):
            px(img, x, y, (194, 194, 209) if (x + y) % 3 else (126, 126, 143))
    for y in (3, 6, 9):
        px(img, 7 - (y * 4) // 9, y, (255, 228, 120)); px(img, 8 + (y * 4) // 9, y, (255, 228, 120))   # teeth
    return img


def mining_beam():
    """A mining beam: one 32 x 8 piece that repeats along the beam (pointing right), and a 16 x 16 spark where it hits."""
    seg = Image.new("RGBA", (32, 8), (0, 0, 0, 0))
    for x in range(32):
        wob = int(round(math.sin(x / 32 * 2 * math.pi) * .8))
        for y, c in ((3 + wob, (255, 255, 235)), (4 + wob, (255, 255, 235)), (2 + wob, (102, 255, 227)), (5 + wob, (102, 255, 227))):
            px(seg, x, y, c)
        if x % 4 == 0:
            px(seg, x, 1 + wob, (77, 166, 255)); px(seg, (x + 2) % 32, 6 + wob, (77, 166, 255))
    hit = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    for a in range(0, 360, 45):
        for r in range(1, 7 if a % 90 == 0 else 5):
            px(hit, int(7.5 + r * math.cos(math.radians(a))), int(7.5 + r * math.sin(math.radians(a))),
               (255, 255, 235) if r < 3 else (255, 228, 120) if r < 5 else (242, 166, 94))
    rect(hit, 6, 6, 9, 9, (255, 255, 235))
    return seg, hit


def thruster(style):
    trim = STYLES[style]["trim"]

    def draw(m):
        img = cell()
        sides = opens(m)
        if not sides:
            rect(img, 4, 4, 11, 11, shade(trim, .7)); rect(img, 6, 6, 9, 9, (242, 166, 94))   # buried: a vent
            return img
        dx, dy = (0, 1) if (0, 1) in sides else sides[0]               # point backwards if it can
        for t in range(9):                                            # the bell widens toward the open side
            w = 3 + t // 2
            for k in range(-w, w):
                x, y = (7.5 + k + .5, 7 + t) if dy == 1 else (7.5 + k + .5, 8 - t) if dy == -1 else \
                       (7 + t, 7.5 + k + .5) if dx == 1 else (8 - t, 7.5 + k + .5)
                c = (96, 96, 112) if abs(k + .5) < w - 1 else DARK
                if t == 8:
                    c = (255, 145, 102) if abs(k + .5) < w - 1 else DARK     # the hot rim
                px(img, int(x), int(y), c)
        rect(img, 6, 6, 9, 9, shade(trim, .9))
        return img
    return mask_sheet(draw)


def steering(style):
    trim = STYLES[style]["trim"]

    def draw(m):
        img = cell()
        rect(img, 5, 5, 10, 10, shade(trim, .9)); rect(img, 7, 7, 8, 8, (102, 255, 227))
        for dx, dy in opens(m):                                       # a little jet out of every open side
            if dx:
                x = 13 if dx == 1 else 0
                rect(img, x, 6, x + 2, 9, (96, 96, 112)); vline(img, x + (2 if dx == 1 else 0), 6, 9, DARK)
            else:
                y = 13 if dy == 1 else 0
                rect(img, 6, y, 9, y + 2, (96, 96, 112)); hline(img, 6, 9, y + (2 if dy == 1 else 0), DARK)
        return img
    return mask_sheet(draw)


def weapon(style):
    p = STYLES[style]

    def draw(m):
        img = cell()
        sides = opens(m)
        dx, dy = (0, -1) if (0, -1) in sides or not sides else sides[0]    # point forwards if it can
        rect(img, 4, 4, 11, 11, shade(p["trim"], .9)); rect(img, 6, 6, 9, 9, shade(p["plate"], .8))
        for t in range(9):
            for k in (-1, 0):
                x, y = (8 + k, 7 - t) if dy == -1 else (8 + k, 8 + t) if dy == 1 else \
                       (8 + t, 8 + k) if dx == 1 else (7 - t, 8 + k)
                px(img, x, y, (194, 194, 209) if k == -1 else (126, 126, 143))
        tip = {(0, -1): (7, 0), (0, 1): (7, 15), (1, 0): (15, 7), (-1, 0): (0, 7)}[(dx, dy)]
        px(img, *tip, (235, 86, 75))
        return img
    return mask_sheet(draw)


PARTS = {"cockpit": cockpit, "power_core": power_core, "shield": shield, "cargo": cargo, "special": special,
         "thruster": thruster, "steering": steering, "weapon": weapon}
LETTERS = {"C": "cockpit", "P": "power_core", "G": "shield", "O": "cargo", "X": "special",
           "T": "thruster", "S": "steering", "W": "weapon"}


def build_ship(layout, style, tiles):
    """The whole ship as one picture, the way the game would put it together (for previews)."""
    h, w = len(layout), max(len(r) for r in layout)
    rows = [r.ljust(w, "E") for r in layout]
    img = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))

    def ship(x, y):
        return 0 <= y < h and 0 <= x < w and rows[y][x] != "E"
    for y in range(h):
        for x in range(w):
            if not ship(x, y):
                continue
            m = sum(bit for bit, (dx, dy) in ((1, (0, -1)), (2, (1, 0)), (4, (0, 1)), (8, (-1, 0))) if ship(x + dx, y + dy))
            img.alpha_composite(tiles["hull"].crop((m % 4 * S, m // 4 * S, m % 4 * S + S, m // 4 * S + S)), (x * S, y * S))
            part = LETTERS.get(rows[y][x])
            if part:
                pic = tiles[part]
                if pic.size != (S, S):
                    pic = pic.crop((m % 4 * S, m // 4 * S, m % 4 * S + S, m // 4 * S + S))
                img.alpha_composite(pic, (x * S, y * S))
    return img


# ---------------------------------------------------------------- depth: so ships aren't paper
# Two steps, both plain pixel maths the game can do once when it builds a ship's picture:
#   shade_ship(img)  lights the flat ship as if its hull were rounded: every pixel's height comes from how far
#                    it is from the edge, and the slope of that is lit by the sun (up and to the left).
#                    Outline and glowing pixels (GLOWS) are left alone. Runs on the unturned ship.
#   thickness(img)   gives it a side: darker copies of the silhouette stepped away from the light. Run it on
#                    the turned picture each frame (or cache per angle), so the sun stays put as the ship turns.

GLOWS={(39,39,54),(255,255,235),(255,228,120),(242,166,94),(102,255,227),(143,222,93),(207,255,112),(235,86,75),(255,145,102)}
BAYER=[[0,8,2,10],[12,4,14,6],[3,11,1,9],[15,7,13,5]]
BROAD=0.12
def shade_ship(img, light=(-0.6,-0.8), bevel=5, strength=0.9):
    """Light a flat ship as if its hull were rounded: the edges curve away, the sun is up and to the left."""
    w,h=img.size; px=img.load()
    inside=[[px[x,y][3]>0 for x in range(w)] for y in range(h)]
    INF=10**6
    d=[[INF if inside[y][x] else 0 for x in range(w)] for y in range(h)]
    def g(x,y): return d[y][x] if 0<=x<w and 0<=y<h else 0
    for y in range(h):
        for x in range(w):
            if d[y][x]: d[y][x]=min(d[y][x],g(x-1,y)+3,g(x,y-1)+3,g(x-1,y-1)+4,g(x+1,y-1)+4)
    for y in range(h-1,-1,-1):
        for x in range(w-1,-1,-1):
            if d[y][x]: d[y][x]=min(d[y][x],g(x+1,y)+3,g(x,y+1)+3,g(x+1,y+1)+4,g(x-1,y+1)+4)
    R=bevel*3
    Rb=max(1,max(max(r) for r in d))
    B=[[ (math.sqrt(1-(1-d[y][x]/Rb)**2) if inside[y][x] else 0) for x in range(w)] for y in range(h)]
    H=[[ (math.sqrt(1-(1-min(d[y][x],R)/R)**2) if inside[y][x] else 0) for x in range(w)] for y in range(h)]
    def blur(H,times):
      for _ in range(times):
        H2=[[0]*w for _ in range(h)]
        for y in range(h):
            for x in range(w):
                if inside[y][x]:
                    s=n=0
                    for dy in (-2,0,2):
                        for dx in (-2,0,2):
                            if 0<=x+dx<w and 0<=y+dy<h: s+=H[y+dy][x+dx]; n+=1
                    H2[y][x]=s/n
        H=H2
      return H
    H=blur(H,1); B=blur(B,6)
    def hh(x,y): return H[y][x] if 0<=x<w and 0<=y<h else 0
    def bb(x,y): return B[y][x] if 0<=x<w and 0<=y<h else 0
    lx,ly=light; lz=.7; L=math.sqrt(lx*lx+ly*ly+lz*lz)
    out=img.copy(); op=out.load()
    for y in range(h):
        for x in range(w):
            if not inside[y][x]: continue
            r,gg,b,a=px[x,y]
            if (r,gg,b) in GLOWS: continue               # the outline and lights stay as they are
            k=bevel*.9
            kb=Rb/3*BROAD
            nx=-(hh(x+1,y)-hh(x-1,y))*k-(bb(x+1,y)-bb(x-1,y))*kb; ny=-(hh(x,y+1)-hh(x,y-1))*k-(bb(x,y+1)-bb(x,y-1))*kb; nz=1.0
            n=math.sqrt(nx*nx+ny*ny+nz*nz)
            lam=(nx*lx+ny*ly)/(n*L)+nz*lz/(n*L)
            flat=lz/L
            f=1+(lam-flat)*1.1*strength
            f+=BAYER[y%4][x%4]/16*0.08-0.04
            f=round(f*6)/6
            if f>1: c=tuple(int(v+(255-v)*min(.5,(f-1)*.8)) for v in (r,gg,b))
            else: c=tuple(int(v*max(.35,f)) for v in (r,gg,b))
            op[x,y]=c+(a,)
    return A.to_palette(out)


def thickness(img, depth=5, light=(-0.6,-0.8)):
    """Give the flat ship a side: copies of its outline, darker, stepped away from the light. Done after the ship
    is turned, so the sun stays in one place while the ship rotates."""
    w,h=img.size
    out=Image.new("RGBA",(w+depth+2,h+depth+2),(0,0,0,0))
    alpha=img.split()[3]
    for i in range(depth,0,-1):
        c=(39,39,54,255) if i==depth else (67,67,79,255) if i>depth//2 else (96,96,112,255)
        side=Image.new("RGBA",img.size,c); side.putalpha(alpha)
        out.alpha_composite(side,(1+int(round(-light[0]*i/1.0*0.7)),1+int(round(-light[1]*i*0.7))))
    out.alpha_composite(img,(1,1))
    return out


# ---------------------------------------------------------------- the sky and what's in it

def periodic_noise(x, y, size, waves):
    return sum(a * math.sin(2 * math.pi * (fx * x + fy * y) / size + ph) for a, fx, fy, ph in waves)


def space_backdrop():
    """The far sky: chunky pixel nebulae in the palette's purples and blues, then stars. 1024 x 1024, seamless."""
    rng = random.Random(77)
    big, small = 1024, 256
    waves = [(rng.uniform(.4, 1), rng.randint(-4, 4), rng.randint(-4, 4), rng.uniform(0, 6.3)) for _ in range(9)]
    waves2 = [(rng.uniform(.4, 1), rng.randint(-6, 6), rng.randint(-6, 6), rng.uniform(0, 6.3)) for _ in range(7)]
    lv = [DARK, (50, 41, 71), (62, 35, 71), (71, 59, 120), (75, 91, 171)]
    img = Image.new("RGBA", (small, small), rgba(DARK))
    bayer = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]
    for y in range(small):
        for x in range(small):
            n = periodic_noise(x, y, small, waves) + .5 * periodic_noise(x, y, small, waves2)
            v = (n + 1.2) / 1.4 + (bayer[y % 4][x % 4] / 16 - .5) * .35        # ordered dither between bands
            k = max(0, min(len(lv) - 1, int(v)))
            img.putpixel((x, y), rgba(lv[k]))
    img = img.resize((big, big), Image.NEAREST)
    for _ in range(900):
        img.putpixel((rng.randrange(big), rng.randrange(big)), rgba(rng.choice([(96, 96, 112), (126, 126, 143), (75, 91, 171)])))
    for _ in range(160):
        x, y = rng.randrange(big), rng.randrange(big)
        c = rng.choice([(255, 255, 235), (194, 194, 209), (102, 255, 227), (255, 181, 112)])
        img.putpixel((x, y), rgba(c))
        if rng.random() < .25:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                img.putpixel(((x + dx) % big, (y + dy) % big), rgba(shade(c, .5)))
    return img


def body(size, colours, seed, lumpy=0.0, bands=None, spots=0, ring=None, light=(-1, -1)):
    """A planet, moon or asteroid lit from one side. colours = dark, mid, light."""
    rng = random.Random(seed)
    pad = size // 2 if ring else 4
    W = size + pad * 2
    img = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    c = W / 2
    r0 = size / 2
    bumps = [(rng.uniform(.5, 1) * lumpy, rng.randint(2, 5), rng.uniform(0, 6.3)) for _ in range(4)]
    craters = [(rng.uniform(-.6, .6) * r0, rng.uniform(-.6, .6) * r0, rng.uniform(.06, .16) * r0) for _ in range(spots)]
    lx, ly = light
    ln = math.hypot(lx, ly)
    for y in range(W):
        for x in range(W):
            dx, dy = x + .5 - c, y + .5 - c
            a = math.atan2(dy, dx)
            r = r0 * (1 + sum(b * math.sin(k * a + ph) for b, k, ph in bumps))
            d = math.hypot(dx, dy)
            if d > r:
                continue
            nz = math.sqrt(max(0, 1 - (d / r) ** 2))
            lit = (-(dx / r) * lx / ln - (dy / r) * ly / ln) * .8 + nz * .5
            col = colours[1]
            if bands:
                col = bands[int((dy / r0 + 1) / 2 * len(bands) * 2 + .3 * math.sin(dx / 13 + dy / 29)) % len(bands)]
            for cx, cy, cr in craters:
                if math.hypot(dx - cx, dy - cy) < cr:
                    col = colours[0]
            if lit > .62:
                col = shade(col, 1.25) if col == colours[1] or bands else colours[2]
            elif lit < .05:
                col = shade(col, .55)
            elif lit < .25:
                col = shade(col, .8)
            px(img, x, y, col)
    if ring:
        for y in range(W):
            for x in range(W):
                dx, dy = (x + .5 - c), (y + .5 - c) * 3.2
                d = math.hypot(dx, dy)
                if r0 * 1.25 < d < r0 * 1.8 and (dy > 0 or math.hypot(x + .5 - c, y + .5 - c) > r0):
                    px(img, x, y, ring if int(d) % 5 else shade(ring, .7))
    return A.outline(img)


def space_bodies():
    grey = ((67, 67, 79), (126, 126, 143), (194, 194, 209))
    return {
        "sun": sun(),
        "mercury": body(40, ((96, 96, 112), (126, 126, 143), (194, 194, 209)), 1, spots=6),
        "venus": body(72, ((186, 132, 96), (255, 228, 120), (255, 255, 235)), 2),     # all cloud
        "earth": earth_big(),
        "luna": body(36, grey, 4, spots=7),
        "mars": body(64, ((150, 66, 83), (227, 105, 86), (255, 145, 102)), 5, spots=4),
        "ceres": body(52, grey, 6, lumpy=.03, spots=5),
        "vesta": body(44, ((96, 96, 112), (126, 112, 88), (186, 132, 96)), 7, lumpy=.09, spots=3),
        "psyche": body(56, ((92, 104, 122), (126, 126, 143), (255, 228, 120)), 8, lumpy=.16, spots=3),   # a lump of metal
        "pallas": body(50, ((62, 35, 71), (96, 96, 112), (126, 126, 143)), 9, lumpy=.1, spots=4),
        "jupiter": body(150, ((150, 66, 83), (242, 166, 94), (255, 228, 120)), 10,
                        bands=[(255, 228, 120), (242, 166, 94), (255, 181, 112), (186, 97, 86), (255, 228, 120), (227, 105, 86)]),
        "saturn": body(120, ((186, 132, 96), (255, 228, 120), (255, 255, 235)), 11,
                       bands=[(255, 228, 120), (255, 181, 112), (255, 255, 235), (242, 166, 94)], ring=(194, 194, 209)),
        "rusty_rocket": rusty_rocket_icon(),
    }


def sun():
    s = 160
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    for y in range(s):
        for x in range(s):
            d = math.hypot(x - s / 2 + .5, y - s / 2 + .5)
            if d < 40:
                px(img, x, y, (255, 255, 235) if d < 26 else GLOW if d < 34 else (255, 181, 112))
            elif d < 78 and (x + y) % (2 if d < 55 else 3 if d < 68 else 4) == 0:     # dithered corona
                px(img, x, y, (255, 228, 120) if d < 55 else (242, 166, 94))
    return img


def earth_big():
    rng = random.Random(3)
    img = body(70, ((40, 60, 120), (77, 166, 255), (102, 255, 227)), 3)
    w = img.width
    for _ in range(140):                                              # land and cloud on the lit sea
        x, y = rng.randrange(w), rng.randrange(w)
        if img.getpixel((x, y))[:3] in ((77, 166, 255), shade((77, 166, 255), 1.25), (102, 255, 227)):
            img.putpixel((x, y), rgba((255, 255, 235) if rng.random() < .45 else (143, 222, 93)))
    return img


def rusty_rocket_icon():
    """Lucky Malone's old ship, parked for good off Ceres: a rust-red rocket with lit windows. 40 x 64."""
    img = Image.new("RGBA", (40, 64), (0, 0, 0, 0))
    rust = (186, 97, 86)
    for y in range(6, 54):
        w = int(11 * math.sin(math.pi * min(1, (y - 2) / 30))) if y < 30 else 11
        rect(img, 20 - w, y, 19 + w, y, shade(rust, 1.2) if y < 10 else rust)
        px(img, 20 - w, y, shade(rust, 1.3)); px(img, 19 + w, y, shade(rust, .65))
    for y in (22, 32, 42):
        rect(img, 17, y, 22, y + 3, GLOW)
    for side in (-1, 1):                                              # fins
        for t in range(10):
            hline(img, 20 + side * 11, 20 + side * (11 + t // 2), 44 + t, shade(rust, .7)) if side < 0 else \
                hline(img, 20 + side * 11 - 1, 20 + side * (11 + t // 2), 44 + t, shade(rust, .7))
    rect(img, 15, 54, 24, 58, (96, 96, 112))
    return A.outline(img)


# ---------------------------------------------------------------- write it all

def save_all(art_dir="assets/art"):
    A.set_style("frontier")
    for style in STYLES:
        folder = os.path.join(art_dir, "ships", style)
        os.makedirs(folder, exist_ok=True)
        A.to_palette(hull(style)).save(os.path.join(folder, "hull.png"))
        for name, make in PARTS.items():
            A.to_palette(make(style)).save(os.path.join(folder, name + ".png"))
        print("wrote", folder)
    os.makedirs(os.path.join(art_dir, "backdrops"), exist_ok=True)
    A.to_palette(space_backdrop()).save(os.path.join(art_dir, "backdrops", "space.png"))
    os.makedirs(os.path.join(art_dir, "space"), exist_ok=True)
    for name, img in space_bodies().items():
        (img if name == "sun" else A.to_palette(img)).save(os.path.join(art_dir, "space", name + ".png"))
    seg, hit = mining_beam()
    A.to_palette(seg).save(os.path.join(art_dir, "space", "mining_beam.png"))
    A.to_palette(hit).save(os.path.join(art_dir, "space", "mining_hit.png"))
    print("wrote", os.path.join(art_dir, "backdrops", "space.png"), "and", os.path.join(art_dir, "space"))


if __name__ == "__main__":
    save_all(sys.argv[1] if len(sys.argv) > 1 else "assets/art")
