# Asteroid Frontier RPG
# Sites: places that are part of the surface, with no door and nothing to load. You walk or drive straight in.
#
# A site is an ordinary map, assets/maps/<name>.csv and <name>_props.json, laid on the ground with its middle on one of
# the surface's letters. One of its letters is one metre, so a square of the map is a square metre of the surface.
# Everything on it is real: the veins, crates and chargers are the same tiles awakening.py digs and charges at anywhere
# else, and the rock stops you and the rover. Lay a site on level ground (_), big enough for all of it.
#
# The letters it knows: W rock, I U N veins, S crates, Z a charger. Anything else is open ground.
# site.js draws the same sites in 3D. tell() is what it's given.

import math
import os

import pygame

import art
from map_system import Tile, read_rows
from props import KIOSK, MAPS, TILE
from surface_ground import hash01, smooth

# ---- Things to tune ----
SITES = {"C": "old_crash_site"}      # A letter on the surface, and the map laid there
TITLES = {"old_crash_site": "Old Crash Site"}
ROCK_LOW, ROCK_MORE = 1.8, 1.6       # Metres: the lowest rock, and how much higher the lumps go
SCRAP_HIGH, VEIN_HIGH, CRATE_HIGH, KIOSK_HIGH = 1.2, .9, .9, 1.9
BANK = 3                             # Metres of rubble banked up against the outside
READ = 2.2                           # Metres: how close you must be to read a prop that says something
ROOM = .6                            # How far out each solid square keeps you, from its middle. Two squares side by side leave no gap

THINGS = {"I": VEIN_HIGH, "U": VEIN_HIGH, "N": VEIN_HIGH, "S": CRATE_HIGH, "Z": KIOSK_HIGH}
SIDES = ((1, 0), (-1, 0), (0, 1), (0, -1))
AROUND = SIDES + ((1, 1), (1, -1), (-1, 1), (-1, -1))


class Site:
    def __init__(self, name, middle, ground, props):
        self.name, self.props = name, props.settings(name).get("props", [])
        rows = read_rows(os.path.join(MAPS, name + ".csv"))
        self.wide, self.long = max(map(len, rows)), len(rows)
        self.rows = [row.ljust(self.wide) for row in rows]
        # The square of the surface its top left letter is on
        self.left, self.top = int(middle[0]) - self.wide // 2, int(middle[1]) - self.long // 2
        self.high = {}                     # Square -> how high what's on it stands, in metres
        standing = {(prop["x"], prop["y"]) for prop in self.props if not prop.get("flat")}
        for j, row in enumerate(self.rows):
            for i, letter in enumerate(row):
                if letter == "W":
                    lump = smooth(i * .55 + 40, j * .55 + 40) + hash01(i, j) * .3
                    self.high[i, j] = SCRAP_HIGH if (i, j) in standing else ROCK_LOW + lump * ROCK_MORE
                elif letter in THINGS:
                    self.high[i, j] = THINGS[letter]
        self.rock = {(i, j) for i, j in self.high if self.rows[j][i] == "W" and (i, j) not in standing}
        for j in range(-BANK, self.long + BANK):     # Squares off the map: lower the further out they are
            for i in range(-BANK, self.wide + BANK):
                edge = min(self.wide - 1, max(0, i)), min(self.long - 1, max(0, j))
                out = max(abs(i - edge[0]), abs(j - edge[1]))
                high = self.high.get(edge, 0) * (1 - out / (BANK + .6)) * (.6 + hash01(i * 1.3, j * 1.7) * .7) if out else 0
                if edge in self.rock and high > .45:
                    self.high[i, j] = high
                    self.rock.add((i, j))
        for (i, j), high in self.high.items():       # Only the outsides: nothing gets as far as the middle of the rock
            if any((i + a, j + b) not in self.high for a, b in AROUND):
                ground.add_solid(self.left + i + .5, self.top + j + .5, ROOM, high)

    def square(self, x, z):
        """The square of the map under this point of the surface."""
        return int(x // 1) - self.left, int(z // 1) - self.top

    def blocked(self, x, z):
        return self.square(x, z) in self.high

    def holds(self, x, z):
        i, j = self.square(x, z)
        return 0 <= i < self.wide and 0 <= j < self.long

    def note(self, x, z):
        """What the nearest prop with "says" has to say, if you're close enough to read it."""
        near = [(math.dist((x, z), (self.left + prop["x"] + .5, self.top + prop["y"] + .5)), prop["says"])
                for prop in self.props if prop.get("says")]
        return min(near)[1] if near and min(near)[0] < READ else ""

    def tiles(self):
        """Its veins, crates and chargers, where they are on the surface."""
        return [Tile(pygame.Surface((TILE, TILE)), (self.left + i) * TILE, (self.top + j) * TILE, letter.lower())
                for j, row in enumerate(self.rows) for i, letter in enumerate(row) if letter in THINGS]

    def tell(self):
        """For the 3D client: x and z are the corner of the map's first letter, on the surface."""
        return {"name": self.name, "title": TITLES[self.name], "x": self.left, "z": self.top, "rows": self.rows, "props": self.props}

    # ---- Drawing, from above ----

    def paint(self, picture, left, top, scale, color, lit):
        """The rock, onto a piece of the ground whose corner is at left, top."""
        across = range(max(-BANK, int(left - self.left) - 4), min(self.wide + BANK, int(left - self.left + picture.get_width() / scale) + 4))
        down = range(max(-BANK, int(top - self.top) - 4), min(self.long + BANK, int(top - self.top + picture.get_height() / scale) + 4))
        rock = [(i, j) for j in down for i in across if (i, j) in self.rock]
        def box(i, j):
            return pygame.Rect(round((self.left + i - left) * scale), round((self.top + j - top) * scale), scale, scale)
        for i, j in rock:                  # Away from the sun, as the ground's own rocks
            long = self.high[i, j] * scale * .4
            picture.fill((38, 32, 38), box(i, j).move(-long, long * .7))
        for i, j in rock:
            square = box(i, j)
            picture.fill(lit(color, .55 + self.high[i, j] * .17), square)
            if (i, j - 1) not in self.rock:
                picture.fill(lit(color, 1.25), (square.x, square.y, square.width, 2))
            if (i, j + 1) not in self.rock:
                picture.fill(lit(color, .5), (square.x, square.bottom - 3, square.width, 3))

    def draw(self, screen, level, place, scale, up_to=None, after=None):
        """What stands here. Everything whose foot is north of up_to, or south of after: you're drawn between the two."""
        def wanted(foot):
            return foot <= up_to if up_to is not None else foot > after
        view = screen.get_rect()
        if not pygame.Rect(place(self.left, self.top), (self.wide * scale, self.long * scale)).inflate(200, 200).colliderect(view):
            return
        things = [(self.left + prop["x"], self.top + prop["y"] + 1, prop["id"], prop.get("flip", False), prop.get("flat", False))
                  for prop in self.props]
        for tile in level["objects"]:
            x, z = tile.rect.x // TILE, tile.rect.y // TILE
            if self.holds(x, z):
                things.append((x, z + 1, KIOSK if tile.tile_type == "z" else tile, False, False))
        for x, z, what, flip, flat in sorted(things, key=lambda one: (not one[4], one[1])):
            if flat and up_to is None or not flat and not wanted(z):
                continue
            image = art.picture("props", what) if isinstance(what, str) else \
                art.tile_picture(level, getattr(what, "look", ""), what.rect.x // TILE, what.rect.y // TILE) or what.image
            if image:
                image = shrunk(image, scale, flip)
                screen.blit(image, image.get_rect(bottomleft=place(x, z)))


_shrunk = {}


def shrunk(image, scale, flip):
    """The RPG's own picture, at the surface's size. Kept, because there are few of them."""
    key = image.get_offset(), id(image.get_abs_parent()), image.get_size(), flip
    if key not in _shrunk:
        size = [max(1, round(side * scale / TILE)) for side in image.get_size()]
        _shrunk[key] = (pygame.transform.flip(pygame.transform.smoothscale(image.convert_alpha(), size), flip, False), image)
    return _shrunk[key][0]


def lay_sites(ground, props):
    return [Site(name, ground.places[letter], ground, props) for letter, name in SITES.items()]
