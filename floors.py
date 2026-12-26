# Asteroid Frontier RPG
# Floors on top of each other, like a layer cake. Each floor is an ordinary letter map, and square 5,3 on one floor is
# right above square 5,3 on the floor below. This is only the sums: nothing is drawn. stacked_places.py puts it in the game.
#
# This is a copy of the 3D game's floors.js, so both agree about where you can go. If you change one, change the
# other: tests/test_floors.py compares them, using answers saved from the JS (tests/data/floors_js.json).
#
# Letters it adds, on the floor you climb from:
#   ^ > v <   stairs or a ramp, pointing uphill. A run of them climbs evenly to the next floor that has
#             something at the top of it, so main stairs go past a crawlway between two decks. The longer, the gentler.
#             Leave an open square at the bottom of them: you can't step onto them from the side where they're high
#   o         an opening: no floor here, so you see down. It goes over stairs too, or you'd climb into a ceiling
#   =         a lift. Put it on the same square of every floor it stops at
#   %         a false wall: a wall until somebody finds it, then a way through
#   _         a crawlway: floor with a very low ceiling
#   ~         nothing here at all. A crawlway between two decks is a floor of its own that is nearly all ~
#
# x is metres east, z is metres south, and y is metres up. One square is one metre.

import math

SLAB = .3          # How thick a floor is.
STEP_UP = .5       # A floor this much above your feet is still the one you're on.
CRAWL = 1.1        # Metres from a crawlway's floor to its ceiling.
EDGE = 1.6         # You can't walk off a drop bigger than this.

SOLID = "WVTCBMSXG~"
LOW = {"T": .8, "C": .9, "B": 1.1}     # How tall the things are that you can see and shoot over
WAYS = {"^": (0, -1), ">": (1, 0), "v": (0, 1), "<": (-1, 0)}


class Stack:
    def __init__(self, floors, solid=SOLID, low=None, roof=4):
        """floors: [{"rows": [...], "height": metres}], lowest first."""
        self.floors, self.solid_letters = floors, solid
        self.low = LOW if low is None else low
        self.top = floors[-1]["height"] + roof
        self.found = set()       # False walls and locked doors somebody has opened, as "floor,x,z". They go in the save

    def find(self, floor, x, z):
        letter = self.at(floor, x, z)
        if letter == "%" or self.locked(letter):
            self.found.add(f"{floor},{math.floor(x)},{math.floor(z)}")

    def locked(self, letter):
        """Can it be opened? Anything solid can, such as a hatch, but not rock or nothing."""
        return letter in self.solid_letters and letter not in "W~"

    def wall(self, floor, x, z, found=None):
        letter = self.at(floor, x, z)
        if letter == "%" or self.locked(letter):
            return f"{floor},{math.floor(x)},{math.floor(z)}" not in (self.found if found is None else found)
        return letter in self.solid_letters

    def at(self, floor, x, z):
        x, z = math.floor(x), math.floor(z)
        if 0 <= floor < len(self.floors) and 0 <= z < len(self.floors[floor]["rows"]):
            row = self.floors[floor]["rows"][z]
            if 0 <= x < len(row):
                return row[x]
        return "~"

    def above(self, floor, x, z):
        """The next floor up that has something on this square, so not ~."""
        return next((n for n in range(floor + 1, len(self.floors)) if self.at(n, x, z) != "~"), floor + 1)

    def below(self, floor, x, z):
        return next((n for n in range(floor - 1, -1, -1) if self.at(n, x, z) != "~"), floor - 1)

    def surface(self, floor, x, z):
        """How high this floor is here, or None at an opening."""
        letter, base = self.at(floor, x, z), self.floors[floor]["height"]
        if letter in "o~":
            return None
        if letter not in WAYS or floor + 1 >= len(self.floors):
            return base
        dx, dz = WAYS[letter]

        def same(steps):
            return self.at(floor, math.floor(x) + .5 + dx * steps, math.floor(z) + .5 + dz * steps) == letter
        before = after = 0
        while same(-before - 1):
            before += 1
        while same(after + 1):
            after += 1
        along = (x if dx else z) % 1
        if dx + dz < 0:
            along = 1 - along
        top = self.above(floor, math.floor(x) + .5 + dx * (after + 1), math.floor(z) + .5 + dz * (after + 1))
        return base + (self.floors[top]["height"] - base) * (before + along) / (before + 1 + after)

    def under(self, x, z, y=None):
        """The floor under your feet: (its number, how high it is here). On stairs it's the lower one's number."""
        y = self.floors[0]["height"] if y is None else y
        best = lowest = None
        for floor in range(len(self.floors)):
            high = self.surface(floor, x, z)
            if high is None:
                continue
            if high <= y + STEP_UP and (not best or high > best[1]):
                best = floor, high
            lowest = lowest or (floor, high)
        return best or lowest or (0, -99)

    # ---- What every place answers ----

    def high(self, x, z, y=None):
        return self.under(x, z, y)[1]

    def too_far(self, x, z, y):
        """Too high to step up to, or too far to step down."""
        high = self.under(x, z, y)[1]
        return y - high > EDGE or high - y > STEP_UP

    def blocked(self, x, z, y=None):
        y = self.floors[0]["height"] if y is None else y
        return self.wall(self.under(x, z, y)[0], x, z) or self.too_far(x, z, y)

    def solid(self, x, y, z):
        if y < self.floors[0]["height"] or y > self.top:
            return True
        for floor in range(len(self.floors)):
            high, letter, base = self.surface(floor, x, z), self.at(floor, x, z), self.floors[floor]["height"]
            if letter == "~":
                continue
            ceiling = next((self.floors[over]["height"] for over in range(floor + 1, len(self.floors))
                            if self.at(over, x, z) != "~"), self.top)
            if high is not None and high - SLAB < y <= high:
                return True
            if letter == "_" and base + CRAWL < y < ceiling:
                return True
            if self.wall(floor, x, z) and base <= y < (base + self.low[letter] if letter in self.low else ceiling):
                return True
        return False

    def in_view(self, x, z, y, reach=30):
        """Which floors to draw: yours, and any you could see through an opening within reach."""
        def is_open(floor):
            rows = self.floors[floor]["rows"] if floor < len(self.floors) else []
            return any((letter == "o" or letter == "~" and self.at(self.above(floor, i, j), i, j) == "o") and
                       math.hypot(i + .5 - x, j + .5 - z) < reach
                       for j, row in enumerate(rows) for i, letter in enumerate(row))
        mine = floor = self.under(x, z, y)[0]
        seen = [mine]
        while floor > 0 and is_open(floor):
            floor -= 1
            seen.append(floor)
        floor = mine + 1
        while floor < len(self.floors) and is_open(floor):
            seen.append(floor)
            floor += 1
        return sorted(seen)

    # ---- Secrets ----

    def reach(self, found=None):
        """Every square you can walk to from the @, as "floor,x,z"."""
        found = self.found if found is None else found
        seen, following = set(), []

        def go(floor, x, z):
            letter = self.at(floor, x, z)
            if letter == "o" and self.at(self.below(floor, x, z), x, z) in WAYS:     # Down the stairs
                go(self.below(floor, x, z), x, z)
                return
            key = f"{floor},{x},{z}"
            if letter == "o" or self.wall(floor, x, z, found) or key in seen:
                return
            seen.add(key)
            following.append((floor, x, z, letter))
        for floor, one in enumerate(self.floors):
            for z, row in enumerate(one["rows"]):
                if "@" in row:
                    go(floor, row.index("@"), z)
        while following:
            floor, x, z, letter = following.pop()
            for dx, dz in WAYS.values():
                go(floor, x + dx, z + dz)
            way = WAYS.get(letter)
            if way and self.at(floor, x + way[0], z + way[1]) != letter:     # Off the top of them
                go(self.above(floor, x + way[0], z + way[1]), x + way[0], z + way[1])
            if letter == "=":
                for stop in self.stops(x, z):
                    go(stop, x, z)
        return seen

    def secret(self):
        """What's behind the false walls nobody has found."""
        everything = {f"{floor},{x},{z}" for floor, one in enumerate(self.floors)
                      for z, row in enumerate(one["rows"]) for x, letter in enumerate(row) if letter == "%"}
        return self.reach(everything | self.found) - self.reach()

    def seen(self, secret):
        """What you could see from the squares you can walk to: (the squares, and the openings you'd see from beneath).
        You see over low things and openings, and down through them. Locked doors and walls stop you."""
        squares, over, following = set(), set(), []

        def look(floor, x, z, beneath=False):
            key, letter = f"{floor},{x},{z}", self.at(floor, x, z)
            if letter == "~" or key in secret or key in squares or beneath and (letter != "o" or key in over) or \
                    letter == "o" and f"{self.below(floor, x, z)},{x},{z}" in secret or \
                    self.wall(floor, x, z) and letter not in self.low:
                return
            (over if beneath else squares).add(key)
            following.append((floor, x, z, beneath))
        for key in self.reach():
            look(*map(int, key.split(",")))
        while following:
            floor, x, z, beneath = following.pop()
            for dx, dz in WAYS.values():
                look(floor, x + dx, z + dz, beneath)
            if not beneath:
                look(self.above(floor, x, z), x, z, True)
                if self.at(floor, x, z) == "o":
                    look(self.below(floor, x, z), x, z)
        return squares, over

    def shown(self):
        """The maps as they look to somebody who hasn't been everywhere. A false wall is a wall, and so is whatever is behind it
        or behind a locked door. A floor you can't see any of is nothing at all, so ~. Only these are drawn, or sent to a
        player, so a secret can't be read out of the data."""
        secret = self.secret()
        squares, over = self.seen(secret)
        known = {int(key.split(",")[0]) for key in squares | over}

        def by(floor, x, z, some):
            return any(f"{floor},{x + dx},{z + dz}" in some for dx in (-1, 0, 1) for dz in (-1, 0, 1))

        def look(floor, x, z, letter):
            key = f"{floor},{x},{z}"
            if floor not in known:
                return "~"
            if letter in "W~" or key in squares or key in over:
                return " " if self.locked(letter) and key in self.found else letter       # A door that's open now is floor
            hidden = key in secret or letter == "%" or letter == "o" and f"{self.below(floor, x, z)},{x},{z}" in secret
            beside = by(floor, x, z, over) or self.wall(floor, x, z) and by(floor, x, z, squares)
            return letter if beside and not hidden else self.behind(floor)
        return [["".join(look(floor, x, z, letter) for x, letter in enumerate(row)) for z, row in enumerate(one["rows"])]
                for floor, one in enumerate(self.floors)]

    def behind(self, floor):
        """What a secret looks like: rock, or nothing on a floor that is all secret."""
        return "W" if any("W" in row for row in self.floors[floor]["rows"]) else "~"

    def stops(self, x, z):
        """The floors a lift on this square stops at."""
        return [floor for floor in range(len(self.floors)) if self.at(floor, x, z) == "="]
