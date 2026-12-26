# Asteroid Frontier RPG
# Stacked places: one place with several floors, like the decks of a ship. floors.py has the rules and the map letters.
#
# In assets/maps/locations.json a place has a list of floors, lowest first, instead of one map:
#   "solid": "PVX",                                    Letters you can't walk through here, on top of walls and rock
#   "found_line": "...",                               What it says when you find a false wall yourself
#   "floors": [{"map_file": "x_lower.csv", "height": 0, "called": "Lower deck"},
#              {"map_file": "x_upper.csv", "height": 4, "called": "Upper deck"}]
# height is in metres. You arrive on the floor whose map has the @.
#
# It stays one place, with one id. Only the floor you're on is in game.current_level and game.npcs, so everything that
# looks for what's near you finds only your own floor, and nobody talks through a ceiling.
#
# People: a number on any floor's map is found by itself. If two floors use the same number, say which in npcs.json:
#   "position": {"location": "...", "map_number": 2, "floor": 1}
# Props: "floor": 1 in the place's _props.json. Without it, they're on floor 0, the lowest.
# A building whose door is on an upper floor: "entrance_floor": 1, beside its "entrance".
# Whoever and whatever is behind a false wall or a locked door isn't there at all until it opens, and neither is a whole
# floor you can't get to. A quest opens either with floors.open(place, floor, x, z), counting squares from 0. A solid
# prop on a door's square goes when it opens.

import math
import os

import pygame

import art
from floors import STEP_UP, WAYS, Stack
from map_system import Level, read_rows

# ---- Things to tune ----
REACH = 48                  # How close you must be to a false wall to feel that it gives.
DIMMER = 105                # How dark the floor below looks through an opening, from 0 (black) to 255.
LIFT_HINT = "Press E to take the lift"

TILE = 32
ALWAYS_SOLID = "W~AKLO"     # What map_system.py always makes solid
STAIRS = {"stairs_up": 0, "stairs_left": 90, "stairs_down": 180, "stairs_right": 270}     # Turned this far


class Floor:
    """What belongs to one floor while you're on another."""
    def __init__(self, level):
        self.level = level                        # Its tiles, as in current_level
        self.npcs = pygame.sprite.Group()
        self.props = ([], [], None)
        self.closed = []


class StackedPlaces:
    def __init__(self, game):
        self.game = game
        self.found = {}          # Place id -> the false walls and locked doors that are open there
        self.place = None        # The entry in locations.json, or None if you're somewhere with one floor
        self.stack = None
        self.floors = []
        self.on = 0
        self.feet = 0            # How high you stand, in metres
        self.changes = 0         # Goes up when a false wall opens: the 3D game needs the maps again

    def here(self):
        """Are you somewhere with floors?"""
        level = self.game.current_level
        return bool(self.place and level and level.get("name") == self.place["id"])

    @property
    def now(self):
        """The number of the floor you're on. 0 anywhere with only one."""
        return self.on if self.here() else 0

    def called(self):
        return self.place["floors"][self.on].get("called", "") if self.here() else ""

    # ---- Arriving ----

    def load(self, place):
        """The level for a place with floors. You start on the one with the @."""
        self.place = place
        maps = [{"rows": read_rows(os.path.join("assets", "maps", floor["map_file"])), "height": floor["height"]}
                for floor in place["floors"]]
        self.stack = Stack(maps, solid=ALWAYS_SOLID + place.get("solid", ""))
        for key in self.found.get(place["id"], []):
            floor, x, z = key.split(",")
            self.stack.find(int(floor), int(x), int(z))     # Leaves out any that a redrawn map doesn't have
        self.build()
        self.on = next((n for n, rows in enumerate(self.rows) if any("@" in row for row in rows)), 0)
        self.feet = maps[self.on]["height"]
        return dict(self.floors[self.on].level)

    def build(self):
        """Make every floor's tiles, from the maps as you know them."""
        self.rows = self.stack.shown()
        screen = self.game.screen_width, self.game.screen_height
        self.floors = [Floor(Level(self.place["id"], floor["map_file"], *screen, TILE, rows=rows,
                                   solid=self.place.get("solid", "")).get_data())
                       for floor, rows in zip(self.place["floors"], self.rows)]

    def each(self):
        """Go round every floor once, to put its things in place, and end up where you were. Once, if there's only one."""
        if not self.here():
            yield
            return
        start = self.on
        for floor in range(len(self.floors)):
            self.go(floor)
            yield
            self.draw_ways(floor)
        self.go(start)

    def go(self, floor):
        """Put this floor in front, and the one you were on away. The level stays the same one: only its tiles change."""
        if floor == self.on:
            return
        game, old, new = self.game, self.floors[self.on], self.floors[floor]
        old.level = {key: game.current_level.get(key) for key in list(old.level) + ["tile_rows"]}
        old.npcs, old.closed = game.npcs, game.closed_ways.closed
        old.props = game.props.placed, game.props.overhangs, game.props.backdrop
        self.on = floor
        start = game.current_level["player_start"]
        game.current_level["tile_rows"] = None
        game.current_level.update(new.level)
        game.current_level["player_start"] = start      # One way in, whichever floor you're on
        game.npcs, game.closed_ways.closed = new.npcs, new.closed
        game.props.placed, game.props.overhangs, game.props.backdrop = new.props
        game.camera.set_map_size(game.current_level["width"], game.current_level["height"])

    def go_to(self, floor):
        """Be on this floor, wherever the player is put next."""
        if self.here() and floor is not None:
            self.go(floor)
            self.feet = self.stack.floors[floor]["height"]

    # ---- People and things ----

    def spot(self, position):
        """Where a person in npcs.json stands: x, y and floor. None if they're somewhere you haven't found."""
        number, floor = position.get("map_number"), position.get("floor")
        for n in range(len(self.floors)) if floor is None else [floor]:
            if number in self.floors[n].level["npc_positions"]:
                return (*self.floors[n].level["npc_positions"][number], n)
        letter = str(number)
        if any(letter in row for n, one in enumerate(self.stack.floors) if floor in (None, n) for row in one["rows"]):
            return None
        x, y, floor = position.get("x", 0), position.get("y", 0), floor or 0
        return None if self.hidden(floor, x // TILE, y // TILE) else (x, y, floor)

    def share_out(self, people):
        """Put everybody on their own floor. Returns the ones on yours."""
        if not self.here():
            return people
        for floor in self.floors:
            floor.npcs = pygame.sprite.Group()
        for person in people:
            self.floors[person.floor].npcs.add(person)
        return self.floors[self.on].npcs

    def everybody(self):
        """The people on every floor here: you can hear somebody sing from the balcony."""
        if not self.here():
            return list(self.game.npcs)
        return [person for n, floor in enumerate(self.floors)
                for person in (self.game.npcs if n == self.on else floor.npcs)]

    def objects(self):
        """The objects on every floor here."""
        if not self.here():
            return list(self.game.current_level["objects"])
        return [tile for floor in self.floors for tile in floor.level["objects"]]

    def level_of(self, tile):
        """The level this tile is in, for painting it: a dug vein comes back whichever floor you're on."""
        if self.here():
            for n, floor in enumerate(self.floors):
                if n != self.on and tile in floor.level["all_sprites"]:
                    return floor.level
        return self.game.current_level

    def hidden(self, floor, x, y):
        """Is this square something you can't know about yet, or a door that has opened?"""
        if not self.here() or not 0 <= y < len(self.rows[floor]) or not 0 <= x < len(self.rows[floor][y]):
            return False
        return self.rows[floor][y][x] != self.stack.at(floor, x, y)

    # ---- Walking ----

    def walls(self):
        """What stops you now. At the top of the stairs you step onto the floor above, so a wall down here doesn't."""
        walls = self.game.current_level["walls"]
        if not self.here():
            return walls
        across, down = (math.floor(value) for value in self.square())
        letter = self.stack.at(self.on, across, down)
        if letter not in WAYS:
            return walls
        dx, dy = WAYS[letter]
        while self.stack.at(self.on, across, down) == letter:
            across, down = across + dx, down + dy
        landing = []
        for side in (-1, 0, 1):       # Stairs can be wide, and you can stand between two squares
            x, y = across + side * abs(dy), down + side * abs(dx)
            above = self.stack.above(self.on, x, y)
            if self.stack.at(self.on, x - dx, y - dy) == letter and not self.stack.wall(above, x, y):
                landing.append((x * TILE, y * TILE))
        return [wall for wall in walls if wall.rect.topleft not in landing]

    def step(self, before):
        """Called when you've walked, with where you were. Keeps you off drops, and changes floor on the stairs."""
        if not self.here():
            return
        player, walls = self.game.player.rect, self.walls()
        after = player.topleft
        if after == tuple(before):
            return
        for spot in (after, (after[0], before[1]), (before[0], after[1]), tuple(before)):     # Slide along an edge
            player.topleft = spot
            if not self.stack.too_far(*self.square(), self.feet) and \
                    (spot in (after, tuple(before)) or not pygame.sprite.spritecollideany(self.game.player, walls)):
                break
        self.land()

    def square(self):
        """Where the player's middle is, in metres."""
        return self.game.player.rect.centerx / TILE, self.game.player.rect.centery / TILE

    def land(self):
        """Stand on the floor under your feet, and be on its map."""
        floor, high = self.stack.under(*self.square(), self.feet)
        self.feet = high
        if floor != self.on:
            self.go(floor)
            self.out_of_walls()

    def out_of_walls(self):
        """You're wider than your middle, so a wall of the new floor can overlap your edge. Move aside."""
        player = self.game.player.rect
        for _ in range(4):
            wall = pygame.sprite.spritecollideany(self.game.player, self.walls())
            if not wall:
                return
            both = player.clip(wall.rect)
            if both.width <= both.height:
                player.x += both.width if player.centerx > wall.rect.centerx else -both.width
            else:
                player.y += both.height if player.centery > wall.rect.centery else -both.height

    def stand(self, x, z, high):
        """For the 3D game, which walks you about itself: put you here, in metres, on the floor at this height."""
        self.game.player.rect.center = round(x * TILE), round(z * TILE)
        self.feet = high
        floor, self.feet = self.stack.under(x, z, high)
        self.go(floor)

    # ---- E: lifts and false walls ----

    def lift(self):
        """The floors the lift you're standing in stops at, or none."""
        if not self.here() or self.stack.at(self.on, *self.square()) != "=":
            return []
        stops = self.stack.stops(*self.square())
        return stops if len(stops) > 1 else []

    def prompt(self):
        """What pressing E would do here. Nothing about a false wall: that's for you to find."""
        return LIFT_HINT if self.lift() else ""

    def use(self):
        """Up to the lift's next stop, and from the top back to the bottom. Or push a wall that isn't one."""
        stops = self.lift()
        if stops:
            self.go_to(next((stop for stop in stops if stop > self.on), stops[0]))
            self.out_of_walls()
            return True
        return self.here() and self.push()

    def push(self):
        """Try the walls you can reach."""
        x, y = self.game.player.rect.center
        near = []
        for down in range(y // TILE - 2, y // TILE + 3):
            for across in range(x // TILE - 2, x // TILE + 3):
                far = math.dist((across * TILE + TILE / 2, down * TILE + TILE / 2), (x, y))
                if far < REACH and self.stack.at(self.on, across, down) == "%" and \
                        self.stack.wall(self.on, across, down):
                    near.append((far, across, down))
        return bool(near) and self.find(self.on, *min(near)[1:])

    def find(self, floor, x, z, by_quest=False):
        """Open a false wall for good. A quest has its own words, so then found_line isn't said, and it can open a locked
        door too. False if this can't be opened, or it's open already."""
        if not self.here():
            return False
        letter = self.stack.at(floor, x, z)
        if letter != "%" and not (by_quest and self.stack.locked(letter)) or not self.stack.wall(floor, x, z):
            return False
        self.stack.find(floor, x, z)
        self.remember(self.place["id"], floor, x, z)
        self.changes += 1
        self.build()
        game, name = self.game, self.place["id"]
        game.current_level["tile_rows"] = None
        start = game.current_level["player_start"]
        game.current_level.update(self.floors[self.on].level, player_start=start)
        game.furnish(name)
        game.awakening.arrive()
        if self.place.get("found_line") and not by_quest:
            game.awakening.say(self.place["found_line"])
        return True

    def open(self, place, floor, x, z):
        """For a quest: open this false wall or locked door, wherever you are. If you're not there now, it's open when you next come."""
        if self.here() and self.place["id"] == place:
            return self.find(floor, x, z, by_quest=True)
        self.remember(place, floor, x, z)
        return True

    def remember(self, place, floor, x, z):
        self.found[place] = sorted(set(self.found.get(place, [])) | {f"{floor},{x},{z}"})

    # ---- The flat view ----

    def draw_ways(self, floor):
        """Stairs, lifts and openings, unless there's a picture for them in assets/art/tiles."""
        seen = {}      # Each floor below that shows through an opening here -> its picture
        for tile in self.game.current_level["all_sprites"]:
            kind = tile.tile_type
            if kind == "opening":
                deep = self.stack.below(floor, tile.rect.x // TILE, tile.rect.y // TILE)     # Past a crawlway
                if deep >= 0 and deep not in seen:
                    seen[deep] = self.picture(deep)
                tile.image = pygame.Surface((TILE, TILE))
                if deep >= 0:
                    tile.image.blit(seen[deep], (0, 0), tile.rect)
            elif (kind in STAIRS or kind == "lift") and art.picture("tiles", kind):
                art.paint(self.game.current_level, tile, kind)
            elif kind in STAIRS:
                tile.image = pygame.transform.rotate(self.steps(), STAIRS[kind])
            elif kind == "lift":
                tile.image.fill((70, 84, 100))
                pygame.draw.rect(tile.image, (190, 200, 210), (3, 3, TILE - 6, TILE - 6), 2)
                pygame.draw.polygon(tile.image, (240, 210, 110), [(16, 7), (23, 14), (9, 14)])
                pygame.draw.polygon(tile.image, (240, 210, 110), [(16, 25), (23, 18), (9, 18)])

    def picture(self, floor):
        """A whole floor from above, furniture and all, and dimmer. Its people move, so they're drawn every frame."""
        level, (placed, *_) = self.floors[floor].level, self.floors[floor].props
        image = pygame.Surface((level["width"], level["height"]))
        for tile in level["all_sprites"]:
            image.blit(tile.image, tile.rect)
        for _, _, place, look, _ in sorted(placed, key=lambda one: one[1]):
            if look:
                image.blit(look, place)
        for *_, over in placed:
            if over:
                image.blit(over[1], over[0])
        image.fill((DIMMER,) * 3, special_flags=pygame.BLEND_RGB_MULT)
        return image

    def draw_people_below(self, screen):
        """Whoever is under an opening of your floor."""
        if not self.here() or not self.on:
            return
        now = pygame.time.get_ticks() / 1000
        for n, floor in enumerate(self.floors[:self.on]):
            for person in floor.npcs:
                look = None
                place = self.game.people_artist.frame(person, now).get_rect(midbottom=person.rect.midbottom)
                for down in range(place.top // TILE, (place.bottom - 1) // TILE + 1):
                    for across in range(place.left // TILE, (place.right - 1) // TILE + 1):
                        if self.stack.at(self.on, across, down) != "o" or self.stack.below(self.on, across, down) != n:
                            continue
                        if not look:
                            look = self.game.people_artist.frame(person, now).copy()
                            look.fill((DIMMER,) * 3 + (255,), special_flags=pygame.BLEND_RGBA_MULT)
                        part = place.clip(pygame.Rect(across * TILE, down * TILE, TILE, TILE))
                        screen.blit(look, self.game.camera.apply(part), part.move(-place.x, -place.y))

    def steps(self):
        """Four steps going up the screen, lighter towards the top."""
        image = pygame.Surface((TILE, TILE))
        for step in range(4):
            light = 122 - step * 12
            image.fill((light, light + 4, light + 10), (0, step * 8, TILE, 8))
            pygame.draw.line(image, (40, 42, 48), (0, step * 8 + 7), (TILE, step * 8 + 7))
        return image

    # ---- For the 3D game ----

    def tell(self):
        """Everything it needs to draw and walk this place, without anything you haven't found. None if there's one floor."""
        if not self.here():
            return None
        known = [any(row.strip("~") for row in rows) for rows in self.rows]
        count = max(n for n, some in enumerate(known) if some) + 1       # Nothing about floors above the last you know
        return {
            "place": self.place["id"], "changes": self.changes, "floor": self.on, "feet": round(self.feet, 3),
            "solid": self.stack.solid_letters,
            "floors": [{"height": floor["height"], "called": floor.get("called", "") if some else "", "rows": rows}
                       for floor, rows, some in list(zip(self.place["floors"], self.rows, known))[:count]],
            "people": [{"id": getattr(person, "id", None), "floor": getattr(person, "floor", 0),
                        "at": [person.rect.centerx / TILE, person.rect.centery / TILE]} for person in self.everybody()],
        }

    # ---- Saving ----

    def save(self):
        data = {"found": self.found}
        if self.here():
            data.update(place=self.place["id"], floor=self.on, feet=self.feet)
        return data

    def load_found(self, data):
        """Before the map loads. Older saves have found nothing."""
        self.found = {place: list(keys) for place, keys in (data or {}).get("found", {}).items()}

    def fit(self):
        """You can stand closer to a wall in the headset than here. This moves you clear of it, by half a square at most.
        False if there's no room."""
        player, walls = self.game.player, self.walls()
        start = player.rect.topleft
        steps = [(x, y) for x in range(-16, 17) for y in range(-16, 17)]
        for x, y in sorted(steps, key=lambda step: math.hypot(*step)):
            player.rect.topleft = start[0] + x, start[1] + y
            if not pygame.sprite.spritecollideany(player, walls):
                return True
        player.rect.topleft = start
        return False

    def stand_back(self, position):
        """put_back, for a place with one floor."""
        player, level = self.game.player.rect, self.game.current_level
        way_in = player.topleft
        player.topleft = position["x"], position["y"]
        if not pygame.Rect(0, 0, level["width"], level["height"]).contains(player) or not self.fit():
            player.topleft = way_in

    def put_back(self, data, position):
        """After the map has loaded: back where you were. A save from before this place had floors, or a spot that's gone
        since, leaves you at the way in."""
        if not data or not self.here() or data.get("place") != self.place["id"] or not position:
            return
        player = self.game.player.rect
        way_in, feet, on = player.topleft, self.feet, self.on
        player.topleft = position["x"], position["y"]
        floor, high = self.stack.under(*self.square(), data["feet"])
        self.go(floor)
        self.feet = high
        if abs(high - data["feet"]) > STEP_UP or not self.fit():
            self.go(on)
            player.topleft, self.feet = way_in, feet
