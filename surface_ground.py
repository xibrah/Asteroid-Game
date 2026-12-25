# Asteroid Frontier RPG
# Surface ground: turns the letters of assets/surface/<world>.csv into hills, craters, rocks and cliffs.
#
# Metres, not tiles: x is east, z is south, and height is up. The same sums as ground.js in the rover test drive, and
# tests/test_surface.py checks they give the same numbers. Nothing is worked out until something is near it, so a
# world can be any size: Python would need several seconds for all of Psyche at once.

import math
import os

# ---- Things to tune ----
LETTER = 16                # Metres to a letter.
CELL = 3.2                 # Metres between the points of the ground.
RISE = 5                   # Metres for each of 1, 2, 3.
CLIFF, DEEP = 34, 45       # How high W is, and how deep x is.
LUMPS, RIPPLES = .9, .22   # How bumpy bare ground is.
CRATERS, ROCKS = 46, 420
PLACES = "YTOC@"           # Letters that mark a spot, on level ground.
ENCOUNTERS = {"f": "friendly", "h": "hostile"}     # Spots where somebody could meet you, on plain ground.

BUCKET = 16                # Rocks are kept in squares this wide, to find the near ones quickly.
WIDE_BUCKET = 32           # The same for craters.


def hash01(x, y):
    """A number from 0 to 1 that looks random, and is always the same for the same x and y."""
    value = math.sin(x * 127.1 + y * 311.7) * 43758.5453
    return value - math.floor(value)


def ease(t):
    return t * t * (3 - 2 * t)


def smooth(x, y):
    """The same, but changing gently from each whole number to the next."""
    cx, cy = math.floor(x), math.floor(y)
    fx, fy = ease(x - cx), ease(y - cy)
    top = hash01(cx, cy) * (1 - fx) + hash01(cx + 1, cy) * fx
    bottom = hash01(cx, cy + 1) * (1 - fx) + hash01(cx + 1, cy + 1) * fx
    return top * (1 - fy) + bottom * fy


def read_letters(filename):
    """The rows of a map, without its notes."""
    with open(filename, encoding="utf-8") as file:
        return [line.rstrip("\n") for line in file if line.strip() and not line.startswith("#")]


class Rock:
    def __init__(self, x, z, r, tall, y, rib=False):
        self.x, self.z, self.r, self.tall, self.rib = x, z, r, tall, rib
        self.top = y + tall * .8


class Ground:
    def __init__(self, world):
        self.rows = read_letters(os.path.join("assets", "surface", world + ".csv"))
        self.across_letters, self.down_letters = max(map(len, self.rows)), len(self.rows)
        self.wide, self.long = self.across_letters * LETTER, self.down_letters * LETTER
        self.across, self.down = int(self.wide / CELL), int(self.long / CELL)
        self.highs = {}         # Point (across, down) -> its height, once somebody has asked
        self.buckets = {}
        self.places = {}
        self.encounters = []    # (x, z, "friendly" or "hostile"). Nothing happens there yet
        ribs = []
        for j, row in enumerate(self.rows):
            for i, letter in enumerate(row):
                spot = ((i + .5) * LETTER, (j + .5) * LETTER)
                if letter in PLACES:
                    self.places[letter] = spot
                if letter in ENCOUNTERS:
                    self.encounters.append(spot + (ENCOUNTERS[letter],))
                if letter == "b":
                    ribs.append(spot)

        for letter in ENCOUNTERS:
            self.rows = [row.replace(letter, ".") for row in self.rows]

        # What each letter is worth, for blend(). None is left out of the average.
        self.base = self.grid(lambda c: None if c == "x" else CLIFF if c == "W" else int(c) * RISE if c in "123"
                              else -.6 if c == "s" else 0)
        self.flat = self.grid(lambda c: 1 if c == "_" or c in PLACES else .85 if c == "s" else 0)
        self.cliff, self.gap, self.salt, self.dust = (
            self.grid(lambda c, letter=letter: 1 if c == letter else 0) for letter in "Wxsd")

        self.seed = 1
        self.craters, self.crater_buckets = [], {}
        self.dig_craters()
        self.rocks = []
        self.scatter_rocks(ribs)

    def pick(self):
        self.seed += 1
        return hash01(self.seed - 1, 17.3)

    def grid(self, value):
        return [[value(letter) for letter in row.ljust(self.across_letters, "W")] for row in self.rows]

    def dig_craters(self):
        for _ in range(2000):
            if len(self.craters) >= CRATERS:
                break
            r = 5 + 21 * self.pick() ** 2.2
            x, z = self.pick() * self.wide, self.pick() * self.long
            clear = all(self.letter(x + math.cos(k * .785) * r * 1.5, z + math.sin(k * .785) * r * 1.5) in ".d123"
                        for k in range(8))
            if clear and all(math.hypot(cx - x, cz - z) > (cr + r) * 1.2 for cx, cz, cr in self.craters):
                self.craters.append((x, z, r))
        for crater in self.craters:
            x, z, r = crater
            for i in range(int((x - r * 1.7) // WIDE_BUCKET), int((x + r * 1.7) // WIDE_BUCKET) + 1):
                for j in range(int((z - r * 1.7) // WIDE_BUCKET), int((z + r * 1.7) // WIDE_BUCKET) + 1):
                    self.crater_buckets.setdefault((i, j), []).append(crater)

    def scatter_rocks(self, ribs):
        for _ in range(6000):
            if len(self.rocks) >= ROCKS:
                break
            x, z, big = self.pick() * self.wide, self.pick() * self.long, self.pick() ** 5
            if self.letter(x, z) in ".d12" and self.crack(x, z) <= .05 and not self.near_jump(x, z):
                self.add_rock(x, z, .25 + big * 2.6, .3 + big * 2.6)
        for x, z in ribs:       # "Like the bones of some long-dead giant"
            for k in range(5):
                self.add_rock(x + (k - 2) * 3.1, z + math.sin(k * 1.7) * 2.4, .9, 4 + 7 * hash01(k, x), rib=True)

    def add_rock(self, x, z, r, tall, rib=False):
        rock = Rock(x, z, r, tall, self.high(x, z), rib)
        self.rocks.append(rock)
        if r >= .55:            # Small ones only look like something
            self.keep(rock)

    def add_solid(self, x, z, r, tall):
        """Something you bump into that is drawn elsewhere, like the foot of a tower."""
        self.keep(Rock(x, z, r, tall / .8, self.high(x, z)))

    def keep(self, rock):
        self.buckets.setdefault((int(rock.x // BUCKET), int(rock.z // BUCKET)), []).append(rock)

    def rocks_near(self, x, z):
        cx, cz = int(x // BUCKET), int(z // BUCKET)
        return [rock for j in range(cz - 1, cz + 2) for i in range(cx - 1, cx + 2) for rock in self.buckets.get((i, j), ())]

    # ---- What is where ----

    def letter(self, x, z):
        i, j = math.floor(x / LETTER), math.floor(z / LETTER)
        return self.rows[j][i] if 0 <= j < len(self.rows) and 0 <= i < len(self.rows[j]) else "W"

    def near_jump(self, x, z):
        """Keep rocks off the run-up to a narrow part of the crack."""
        return any(self.letter(x + d * LETTER, z) == "x" and self.letter(x + (d - 1) * LETTER, z) == "1"
                   and self.letter(x + (d + 1) * LETTER, z) == "1" for d in range(-5, 6))

    def blend(self, x, z, grid):
        """The average of a grid's numbers over the four nearest letters."""
        u, v = x / LETTER - .5, z / LETTER - .5
        i, j = math.floor(u), math.floor(v)
        fu, fv = u - i, v - j
        last_i, last_j = self.across_letters - 1, self.down_letters - 1
        left, right = min(last_i, max(0, i)), min(last_i, max(0, i + 1))
        top, bottom = grid[min(last_j, max(0, j))], grid[min(last_j, max(0, j + 1))]
        a, b, c, d = top[left], top[right], bottom[left], bottom[right]
        if a is not None and b is not None and c is not None and d is not None:
            if a == b == c == d:
                return a
            return (a * (1 - fu) + b * fu) * (1 - fv) + (c * (1 - fu) + d * fu) * fv
        total = everything = 0
        for one, share in ((a, (1 - fu) * (1 - fv)), (b, fu * (1 - fv)), (c, (1 - fu) * fv), (d, fu * fv)):
            if one is not None:
                total += one * share
                everything += share
        return total / everything if everything else 0

    def crack(self, x, z):
        return ease(min(1, max(0, (self.blend(x, z, self.gap) - .33) / .34)))

    def shape(self, x, z):
        """How high the ground is, worked out from the letters."""
        high = self.blend(x, z, self.base)
        rough = 1 - self.blend(x, z, self.flat)
        if rough:
            high += rough * ((smooth(x / 23, z / 23) - .5) * 2 * LUMPS + (smooth(x / 7 + 50, z / 7) - .5) * 2 * RIPPLES)
        cliff = self.blend(x, z, self.cliff)
        if cliff:
            high += cliff * 16 * (smooth(x / 30 + 9, z / 30) + smooth(x / 9, z / 9) * .4 - .5)
        for cx, cz, r in self.crater_buckets.get((int(x // WIDE_BUCKET), int(z // WIDE_BUCKET)), ()):
            far = math.hypot(x - cx, z - cz) / r
            if far < 1:
                high += r * (.16 * (far * far - 1) + .045 * far ** 6)
            elif far < 1.7:
                high += r * .045 * ease((1.7 - far) / .7)
        return high - self.crack(x, z) * DEEP

    def at(self, i, j):
        """The height of one point of the ground. Remembered, so each is only worked out once."""
        spot = (min(self.across, max(0, i)), min(self.down, max(0, j)))
        high = self.highs.get(spot)
        if high is None:
            high = self.highs[spot] = self.shape(spot[0] * CELL, spot[1] * CELL)
        return high

    def high(self, x, z):
        """How high the ground is here: flat triangles between the points, exactly as it's drawn."""
        u, v = x / CELL, z / CELL
        i, j = math.floor(u), math.floor(v)
        fu, fv = u - i, v - j
        b, c = self.at(i + 1, j), self.at(i, j + 1)
        if fu + fv < 1:
            a = self.at(i, j)
            return a + (b - a) * fu + (c - a) * fv
        d = self.at(i + 1, j + 1)
        return d + (c - d) * (1 - fu) + (b - d) * (1 - fv)

    def kind(self, x, z):
        """metal, dust or salt."""
        if self.blend(x, z, self.salt) > .5:
            return "salt"
        dust = self.blend(x, z, self.dust)
        return "dust" if dust and dust + (smooth(x / 6, z / 6) - .5) * .4 > .5 else "metal"

    def level(self, x, z):
        """Is this away from the crack?"""
        return self.blend(x, z, self.gap) < .05
