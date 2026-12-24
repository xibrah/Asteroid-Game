# Asteroid Frontier RPG
# Ship art: builds a ship's picture from its letters in assets/ships/<ship>.csv and the tile pictures in
# assets/art/ships/<style>/, the way tools/make_ships.py describes. Then gives it depth:
#   shade_ship()  lights the flat ship as if its hull were rounded, the sun up and to the left
#   thickness()   gives it a side: darker copies of its outline, stepped away from the sun
# A ship is built and turned once (TURNS pictures, one every 360 / TURNS degrees), never while you fly.
# If a picture is missing, build() returns None and the ship is drawn in plain colours instead.
# Shading needs numpy. Without it, ships are still drawn from their tiles, only flatter.

import math
import os
import pygame

try:
    import numpy
except ImportError:          # Shading is skipped; everything else still works
    numpy = None

# ---- Things to tune ----
TURNS = 72                 # Pictures of a ship turned, one every 5 degrees
DEPTH = 5                  # How thick a ship's side is, in pixels
LIGHT = (-0.6, -0.8)       # Where the sun is: up and to the left
BEVEL = 5                  # How rounded the hull's edges are
STRENGTH = 0.9             # How strong the light and shadow are

S = 16                     # A letter is 16 px
ART = os.path.join("assets", "art", "ships")
PARTS = {"C": "cockpit", "P": "power_core", "G": "shield", "O": "cargo", "X": "special",
         "T": "thruster", "S": "steering", "W": "weapon"}
SIDES = ((1, (0, -1)), (2, (1, 0)), (4, (0, 1)), (8, (-1, 0)))     # up 1, right 2, down 4, left 8

# The art's palette (Pear36): shaded pixels are snapped back onto it
PALETTE = [tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) for h in """
5e315b 8c3f5d ba6156 f2a65e ffe478 cfff70 8fde5d 3ca370 3d6e70 323e4f 322947 473b78
4b5bab 4da6ff 66ffe3 ffffeb c2c2d1 7e7e8f 606070 43434f 272736 3e2347 57294b 964253
e36956 ffb570 ff9166 eb564b b0305c 73275c 422445 5a265e 80366b bd4882 ff6b97 ffb5b5""".split()]
# The outline and lights: shading leaves these alone
GLOWS = {(39, 39, 54), (255, 255, 235), (255, 228, 120), (242, 166, 94), (102, 255, 227), (143, 222, 93),
         (207, 255, 112), (235, 86, 75), (255, 145, 102)}
BAYER = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]
BROAD = 0.12
SIDE_COLORS = ((39, 39, 54), (67, 67, 79), (96, 96, 112))     # The far edge of a ship's side, its middle, its near edge

_tiles = {}
_built = {}


def style_of(filename):
    """The "# Style: earth" line of a ship's CSV; player if there isn't one."""
    try:
        with open(filename) as file:
            for line in file:
                if line.lower().startswith("# style:"):
                    return line.split(":", 1)[1].strip().lower() or "player"
    except OSError:
        pass
    return "player"


def tiles(style):
    """The style's hull and part pictures, or None if any is missing."""
    if style not in _tiles:
        found = {}
        for name in ["hull"] + list(PARTS.values()):
            filename = os.path.join(ART, style, name + ".png")
            if not os.path.exists(filename):
                found = None
                break
            found[name] = pygame.image.load(filename)
        _tiles[style] = found
    return _tiles[style]


def assemble(layout, style):
    """The flat ship: a hull cell under every letter that isn't E, picked by its neighbours, then its part."""
    pictures = tiles(style)
    if not pictures or not layout:
        return None
    height, width = len(layout), max(len(row) for row in layout)
    rows = [row.ljust(width, "E") for row in layout]

    def ship(x, y):
        return 0 <= y < height and 0 <= x < width and rows[y][x] != "E"
    image = pygame.Surface((width * S, height * S), pygame.SRCALPHA)
    for y in range(height):
        for x in range(width):
            if not ship(x, y):
                continue
            mask = sum(bit for bit, (dx, dy) in SIDES if ship(x + dx, y + dy))
            cell = pygame.Rect(mask % 4 * S, mask // 4 * S, S, S)
            image.blit(pictures["hull"], (x * S, y * S), cell)
            part = PARTS.get(rows[y][x])
            if part:
                picture = pictures[part]
                image.blit(picture, (x * S, y * S), cell if picture.get_size() != (S, S) else None)
    return image


# ---- Depth ----

def _shifted(a, dx, dy):
    """a moved so that out[y, x] = a[y + dy, x + dx], with 0 beyond the edges."""
    out = numpy.zeros_like(a)
    h, w = a.shape
    out[max(0, -dy):h - max(0, dy), max(0, -dx):w - max(0, dx)] = \
        a[max(0, dy):h - max(0, -dy), max(0, dx):w - max(0, -dx)]
    return out


def _blur(values, inside, times):
    """Average each inside pixel with the pixels 2 away (the ones on the picture), times over."""
    h, w = values.shape
    ones = numpy.ones_like(values)
    count = sum(_shifted(ones, dx, dy) for dx in (-2, 0, 2) for dy in (-2, 0, 2))
    for _ in range(times):
        values = numpy.where(inside, sum(_shifted(values, dx, dy) for dx in (-2, 0, 2) for dy in (-2, 0, 2)) / count, 0)
    return values


def _snap(rgb, where):
    """Each pixel in where, moved onto the nearest palette colour."""
    palette = numpy.array(PALETTE, dtype=float)
    colors, back = numpy.unique(rgb[where].reshape(-1, 3), axis=0, return_inverse=True)
    weights = numpy.array([2, 4, 3])
    distance = (((colors[:, None, :] - palette[None, :, :]) ** 2) * weights).sum(axis=2)
    rgb[where] = palette[distance.argmin(axis=1)][back.reshape(-1)]
    return rgb


def shade_ship(image, light=LIGHT, bevel=BEVEL, strength=STRENGTH):
    """Light a flat ship as if its hull were rounded: the edges curve away, the sun is up and to the left.
    Returns a new picture. Without numpy, returns the ship as it was."""
    if numpy is None:
        return image.copy()
    rgb = pygame.surfarray.array3d(image).transpose(1, 0, 2).astype(float)       # rows first, like the tool
    alpha = pygame.surfarray.array_alpha(image).T
    inside = alpha > 0

    # How far each pixel is from the edge (3 a step across, 4 a step corner to corner)
    far = 10 ** 6
    distance = numpy.where(inside, far, 0).astype(float)
    steps = [(-1, 0, 3), (0, -1, 3), (1, 0, 3), (0, 1, 3), (-1, -1, 4), (1, -1, 4), (-1, 1, 4), (1, 1, 4)]
    while True:
        nearer = distance
        for dx, dy, cost in steps:
            nearer = numpy.minimum(nearer, _shifted(distance, dx, dy) + cost)
        nearer = numpy.where(inside, nearer, 0)
        if (nearer == distance).all():
            break
        distance = nearer

    edge = bevel * 3
    widest = max(1, distance.max())
    broad = numpy.where(inside, numpy.sqrt(1 - (1 - distance / widest) ** 2), 0)
    height = numpy.where(inside, numpy.sqrt(1 - (1 - numpy.minimum(distance, edge) / edge) ** 2), 0)
    height, broad = _blur(height, inside, 1), _blur(broad, inside, 6)

    def slope(a, dx, dy):
        return _shifted(a, dx, dy) - _shifted(a, -dx, -dy)
    k, kb = bevel * .9, widest / 3 * BROAD
    nx = -slope(height, 1, 0) * k - slope(broad, 1, 0) * kb
    ny = -slope(height, 0, 1) * k - slope(broad, 0, 1) * kb
    lx, ly = light
    lz = .7
    length = math.sqrt(lx * lx + ly * ly + lz * lz)
    n = numpy.sqrt(nx * nx + ny * ny + 1)
    lit = (nx * lx + ny * ly) / (n * length) + lz / (n * length)
    f = 1 + (lit - lz / length) * 1.1 * strength
    h, w = inside.shape
    f += numpy.tile(numpy.array(BAYER) / 16 * .08 - .04, (h // 4 + 1, w // 4 + 1))[:h, :w]
    f = numpy.round(f * 6) / 6

    brighter = rgb + (255 - rgb) * numpy.minimum(.5, (f - 1) * .8)[..., None]
    darker = rgb * numpy.maximum(.35, f)[..., None]
    glow = numpy.zeros_like(inside)
    for color in GLOWS:
        glow |= (rgb == color).all(axis=2)
    change = inside & ~glow
    shaded = numpy.where((f > 1)[..., None], brighter, darker).astype(int).astype(float)
    rgb = numpy.where(change[..., None], shaded, rgb)
    rgb = _snap(rgb, inside & (rgb != 0).any(axis=2))

    out = image.copy()
    pygame.surfarray.pixels3d(out)[:] = rgb.transpose(1, 0, 2).astype(numpy.uint8)
    return out


def thickness(image, depth=DEPTH, light=LIGHT):
    """The ship with a side: copies of its outline, darker, stepped away from the light. Done after it's turned,
    so the sun stays in one place. The ship itself is at (1, 1) in the new picture."""
    width, height = image.get_size()
    out = pygame.Surface((width + depth + 2, height + depth + 2), pygame.SRCALPHA)
    outline = pygame.mask.from_surface(image, 1)
    for step in range(depth, 0, -1):
        color = SIDE_COLORS[0] if step == depth else SIDE_COLORS[1] if step > depth // 2 else SIDE_COLORS[2]
        side = outline.to_surface(setcolor=color + (255,), unsetcolor=(0, 0, 0, 0))
        out.blit(side, (1 + int(round(-light[0] * step * .7)), 1 + int(round(-light[1] * step * .7))))
    out.blit(image, (1, 1))
    return out


def turned(image, turns=TURNS):
    """The ship at every angle, its side added after turning. Picture i faces i * 360 / turns degrees."""
    return [thickness(pygame.transform.rotate(image, -i * 360 / turns)) for i in range(turns)]


def build(layout, style):
    """(the shaded ship, its turned pictures), or None if this style's pictures aren't all there.
    The same ship and style are only built once."""
    key = (tuple(layout), style)
    if key not in _built:
        flat = assemble(layout, style)
        if flat is None:
            _built[key] = None
        else:
            shaded = shade_ship(flat)
            _built[key] = (shaded, turned(shaded))
    return _built[key]


def frame(frames, angle):
    """The turned picture nearest an angle."""
    return frames[int(round(angle / (360 / len(frames)))) % len(frames)]


def draw(screen, frames, center, angle):
    """Draw a turned ship with its middle at center. The side sticks out beyond it, away from the sun."""
    picture = frame(frames, angle)
    width, height = picture.get_size()
    screen.blit(picture, (int(center[0] - (width - DEPTH - 2) / 2) - 1, int(center[1] - (height - DEPTH - 2) / 2) - 1))
