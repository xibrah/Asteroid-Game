# Asteroid Frontier RPG
# The surface: open ground you drive over, seen from above, joining the places you walk around in.
#
# It is one place to the rest of the game, "psyche_surface", but it has no tiles. The letters of the ground are in
# assets/surface/psyche.csv and the rover's in assets/rovers/rover.csv. surface_ground.py makes the hills and
# surface_drive.py does the moving, in metres. This file has the doors, what stands on the surface, and the drawing.
#
# Some places are part of it, such as the old crash site: surface_site.py lays their maps on the ground.
#
# It opens once your ship flies. Chapter one's walk to the township stays as it was.
#
# In 3D, the headset or browser does the driving (surface.js). tell() is what it needs to know when you arrive, and hear()
# is how it says where you are and what you did. The doors, the battery and the saves stay here.

import math
import os
import textwrap
import time

import pygame

import art
import ship_art
from surface_drive import STEP, Feet, Moving, Rover, drive, step, tune_for
from surface_site import SITES, lay_sites
from surface_ground import CELL, LETTER, Ground, hash01, read_letters, smooth

# ---- Things to tune ----
SCALE = 12                 # Pixels to a metre. Bigger is closer.
LOOK_AHEAD = .75           # The view moves this many seconds ahead of the rover.
TILE = 32                  # On foot, a metre here costs as much battery as a tile anywhere else.
PAD_LIGHTS = 12            # Round the edge of a landing pad.
SHIP_LETTER = 3            # Metres to a letter of your ship. At 3, a hold two letters wide would take the rover.
DOOR_REACH, ROVER_REACH = 4, 5
FIRST_SPOT = 7, 9, 11, 14, 18, 24     # Metres from the door to the rover, the first time. The nearest one with room
GET_OUT_SPEED = 1.5        # Metres a second. Slower than this, you can get out.
PAINT_MS = 4               # How long each frame may spend painting ground that isn't on screen yet.
CHUNK = 6                  # Ground is painted in squares this many cells wide.
KEEP_CHUNKS = 160
PERSON = .55               # Your picture's size here, times the usual

NAME = "psyche_surface"
SUN = (.72, .36, -.48)
COLORS = {
    "metal": ["#5d4f5a", "#685863", "#73626b", "#7c6a70"], "dust": ["#8a7768", "#948070", "#9d8977"],
    "salt": ["#a9b7c2", "#b8c5cd", "#c6d1d6"], "cliff": ["#3f3742", "#483f4a", "#514752"], "flat": ["#6d6672", "#76707b"],
}
MAP_COLORS = {"W": "#2b2530", "x": "#08070c", "d": "#8a7768", "s": "#b8c5cd", "_": "#76707b",
              "1": "#7c6a70", "2": "#8c7a80", "3": "#9c8a90"}
STEEL, DARK, PALE, BRASS, WARM, RED, GREEN = "#5a6076", "#33333f", "#8f8a94", "#b08a4a", "#ffcf8a", "#d6544e", "#7fe0b0"

# The doors: a letter on the map, the place behind it, and what the hint says.
# "exit" picks which way out of that place it joins, as the part of the way down the map it's on, from 0 to 1.
DOORS = [
    {"letter": "Y", "to": "shipyard_station", "called": "take the lift up to the shipyard", "name": "Shipyard lift"},
    {"letter": "T", "to": "psyche_township", "called": "ride the cage down to the township", "name": "Old Main Headgear", "exit": 0},
    {"letter": "O", "to": "psyche_township", "called": "go in by the old way", "name": "Old way out", "exit": 1},
]
# Where your ship stands, for each place it can be docked: a letter, then metres east and south of it.
# Docked on the flight deck, it's up there, not down here.
BERTHS = {
    "psyche_township": ("T", -46, -46),
    "shipyard_station": ("T", -46, -46),
    "old_crash_site": ("C", 62, 0),
}
# Marked ground for ships to land on, round one of the berths: how far from its middle to its edge, in metres.
PADS = [{"name": "Township Landing", "berth": "psyche_township", "size": 17.5}]


def rgb(color):
    return tuple(pygame.Color(color))[:3]


def lit(color, light):
    return tuple(int(min(255, max(0, part * light))) for part in color)


class Surface:
    def __init__(self, game):
        self.game = game
        self.world = "psyche"
        self.ground = None         # Made the first time you come here: see open()
        self.rover = self.driving = None
        self.feet = None
        self.saved = {}            # Where everything was, from a save or from last time you were here
        self.from_place = None     # Set by set_out(): the door you're about to come out of
        self.spare = 0
        self.client, self.heard = False, 0     # Is something else driving, and the last thing it said happened

    # ---- Coming and going ----

    def here(self):
        return bool(self.game.current_level) and self.game.current_level.get("name") == NAME

    def is_open(self):
        return self.game.awakening.ship_flies()

    def pads(self):
        found = []
        for pad in PADS:
            letter, east, south = BERTHS[pad["berth"]]
            x, z = self.ground.places[letter]
            found.append({"name": pad["name"], "x": x + east, "z": z + south, "size": pad["size"]})
        return found

    def exits_from(self, place):
        """Can you walk out onto the surface from here?"""
        return self.is_open() and any(door["to"] == place for door in DOORS)

    def exits_from_ship(self):
        """Can you climb down onto the surface? Not from up on the flight deck."""
        return self.is_open() and self.game.docked_location in BERTHS

    def set_out(self):
        """Remember which door you're leaving by, before the surface loads."""
        place = self.game.current_level["name"]
        if place == "ship_cabin":
            self.from_place = "ship"
            return
        doors = [door for door in DOORS if door["to"] == place]
        down = self.game.player.rect.centery / max(1, self.game.current_level["height"])
        self.from_place = min(doors, key=lambda door: abs(door.get("exit", 0) - down))["letter"] if doors else None

    def leads_to(self, place):
        """Asked to load a place that's part of the surface: it's the surface that loads, with you at the way in."""
        letter = next((letter for letter, name in SITES.items() if name == place), None)
        if letter:
            self.from_place = letter
        return NAME if letter else place

    def put_back(self, place, position):
        """A save made in a site, from when it was a place of its own: back where you were in it."""
        for site in self.sites if self.here() and position else ():
            x, z = site.left + position["x"] / TILE + .5, site.top + position["y"] / TILE + .5
            if site.name == place and site.holds(x, z) and not site.blocked(x, z):
                self.feet = Feet(x, z, self.ground)
                self.follow()
                self.camera = self.you()

    def open(self):
        if self.ground:
            return
        self.ground = Ground(self.world)
        self.rover = Rover(read_letters(os.path.join("assets", "rovers", "rover.csv")))
        self.tune = tune_for(self.world)
        self.sites = lay_sites(self.ground, self.game.props)
        self.scenery = Scenery(self.ground, self.pads())
        self.painter = Painter(self.ground, self.sites)
        self.pictures = turned(rover_picture(self.rover))
        self.shadows = [dark(picture) for picture in self.pictures]

    def level(self):
        """The surface, as the rest of the game knows a place: sized as if a metre were a tile, with no tiles but its sites'."""
        self.open()
        groups = {name: pygame.sprite.Group() for name in ("walls", "floor", "objects", "doors", "all_sprites")}
        for site in self.sites:
            for tile in site.tiles():
                groups["objects"].add(tile)
                groups["all_sprites"].add(tile)
        return dict(groups, name=NAME, width=self.ground.wide * TILE, height=self.ground.long * TILE, layout=[],
                    markers={}, npc_positions={}, player_start=(TILE, TILE))

    def arrive(self):
        """The surface has loaded: put you, your rover and your ship on it."""
        saved, ground = self.saved, self.ground
        self.place_ship()
        spot = saved.get("rover") or self.first_spot(self.doorstep(self.from_place or "Y"))
        self.driving = Moving(spot[0], spot[1], spot[2], ground)
        self.marks = []
        self.client, self.heard = False, 0
        at = saved.get("feet")
        riding = saved.get("riding", False)
        if self.from_place:
            riding, at = False, self.doorstep(self.from_place)
        self.from_place = None
        at = at or self.doorstep("Y")
        self.feet = None if riding else Feet(at[0], at[1], ground)
        self.follow()
        self.camera = self.you()
        self.painter.fill(self.view())

    def first_spot(self, door):
        """Where the rover waits until you've driven it: on clear, level ground by the door you first come out of."""
        x, z = door
        for far in FIRST_SPOT:
            for turn in range(16):         # South first, because that's the way the doors face, then further round each side
                heading = math.pi + (turn + 1) // 2 * (math.pi / 8) * (-1) ** turn
                at = x + math.sin(heading) * far, z - math.cos(heading) * far
                if self.room_for_rover(*at):
                    return [*at, heading]
        return [*self.ground.places["@"], -1.9]

    def room_for_rover(self, x, z):
        high, half = self.ground.high(x, z), 3.5
        return all(abs(self.ground.high(x + dx, z + dz) - high) < .5 and not self.blocked(x + dx, z + dz)
                   for dx in (-half, 0, half) for dz in (-half, 0, half)) and \
            all(math.hypot(rock.x - x, rock.z - z) > rock.r + half for rock in self.ground.rocks_near(x, z)) and \
            all(math.dist((door["x"], door["z"]), (x, z)) > DOOR_REACH + 1 for door in self.doors())

    def doorstep(self, door):
        """Where you stand after coming out of a door."""
        if door == "ship" and self.ship:
            return self.ship_door()
        x, z = self.scenery.doors.get(door, self.scenery.doors["Y"])
        return x, z + .8

    def doors(self):
        found = [dict(door, x=self.scenery.doors[door["letter"]][0], z=self.scenery.doors[door["letter"]][1]) for door in DOORS]
        if self.ship:
            x, z = self.ship_door()
            found.append({"to": "ship_cabin", "called": "go aboard your ship", "name": "Your ship", "x": x, "z": z})
        return found

    def leave(self, door):
        """Go in at a door. The rover stays where you parked it."""
        self.remember()
        self.saved["feet"] = None
        game = self.game
        if door["to"] == "ship_cabin":
            game.enter_ship_cabin()
            return
        game.load_location(door["to"])
        if "exit" in door or door["to"] == "shipyard_station":
            self.stand_inside(door.get("exit", 1))

    def stand_inside(self, part):
        """Put the player beside the way out that joins the surface, facing into the place."""
        level, player = self.game.current_level, self.game.player.rect
        def spot(tile):
            return tile.rect.x // TILE, tile.rect.y // TILE
        exits = {spot(tile) for tile in level["objects"] if getattr(tile, "is_exit", False)}
        walls = {spot(tile) for tile in level["walls"]}
        across, down = level["width"] // TILE, level["height"] // TILE
        for x, y in sorted(exits, key=lambda one: (abs(one[1] / down - part), one)):
            for beside in ((x, y + 1), (x, y - 1), (x - 1, y), (x + 1, y)):
                if beside not in walls | exits and 0 <= beside[0] < across and 0 <= beside[1] < down:
                    player.topleft = (beside[0] * TILE, beside[1] * TILE)
                    return

    # ---- Your ship ----

    def place_ship(self):
        """Your ship stands where you landed it. Nothing here moves it."""
        berth = BERTHS.get(self.game.docked_location) if self.is_open() else None
        self.ship = None
        if not berth:
            return
        letter, east, south = berth
        x, z = self.ground.places[letter]
        rows = self.game.space_travel.ship.layout
        self.ship_picture = self.ship_picture_for(rows)
        self.ship_shadow = dark(self.ship_picture)
        spots = [(i, j) for j, row in enumerate(rows) for i, one in enumerate(row) if one != "E"]
        left, top = min(i for i, _ in spots), min(j for _, j in spots)
        wide, long = (max(i for i, _ in spots) - left + 1) * SHIP_LETTER, (max(j for _, j in spots) - top + 1) * SHIP_LETTER
        self.ship = {"x": x + east, "z": z + south, "wide": wide, "long": long}

    def ship_picture_for(self, rows):
        flat = ship_art.assemble(rows, "player")
        if flat is None:
            flat = pygame.Surface((max(map(len, rows)) * 16, len(rows) * 16), pygame.SRCALPHA)
            for j, row in enumerate(rows):
                for i, letter in enumerate(row):
                    if letter != "E":
                        flat.fill(rgb(PALE), (i * 16, j * 16, 16, 16))
        picture = ship_art.shade_ship(flat)
        picture = picture.subsurface(picture.get_bounding_rect())
        size = SCALE * SHIP_LETTER / 16
        return pygame.transform.scale(picture, (int(picture.get_width() * size), int(picture.get_height() * size)))

    def ship_door(self):
        """The foot of the ladder, behind the ship."""
        return self.ship["x"], self.ship["z"] + self.ship["long"] / 2 + 2

    def blocked(self, x, z):
        ship = self.ship
        return self.scenery.blocked(x, z) or any(site.blocked(x, z) for site in self.sites) or bool(ship) and abs(x - ship["x"]) < ship["wide"] / 2 + .3 and \
            abs(z - ship["z"]) < ship["long"] / 2 + .3

    def bump_ship(self):
        """The rover can't drive through your ship."""
        r, ship = self.driving, self.ship
        if not ship:
            return
        room = self.rover.track * .6
        dx, dz = r.x - ship["x"], r.z - ship["z"]
        over_x, over_z = ship["wide"] / 2 + room - abs(dx), ship["long"] / 2 + room - abs(dz)
        if over_x <= 0 or over_z <= 0:
            return
        if over_x < over_z:
            r.x += math.copysign(over_x, dx)
            r.vx = 0
        else:
            r.z += math.copysign(over_z, dz)
            r.vz = 0

    # ---- Playing ----

    def you(self):
        one = self.feet or self.driving
        return one.x, one.z

    def follow(self):
        """The rest of the game reads where you are from the player's rect."""
        x, z = self.you()
        self.game.player.rect.center = (int(x * TILE), int(z * TILE))
        if not self.feet:
            self.game.awakening.last_spot = self.game.player.rect.center     # Driving uses the rover's power, not yours

    def update(self, keys, dt):
        if self.client:
            return                   # hear() moves you
        def down(*names):
            return any(keys[name] for name in names)
        x = down(pygame.K_RIGHT, pygame.K_d) - down(pygame.K_LEFT, pygame.K_a)
        z = down(pygame.K_DOWN, pygame.K_s) - down(pygame.K_UP, pygame.K_w)
        space = bool(keys[pygame.K_SPACE])
        self.spare = min(.1, self.spare + dt)
        while self.spare > STEP - 1e-9:
            self.spare -= STEP
            r = self.driving
            if self.feet:
                if not r.air:              # Nobody's in it: the parking brake is on
                    r.vx *= .85
                    r.vz *= .85
                drive(r, 0, 0, False, self.rover, self.ground, self.tune)
                even = math.hypot(x, z) or 1
                step(self.feet, x / even, z / even, True, space, self.ground, self.blocked, self.tune)
            else:
                drive(r, -z, x, space, self.rover, self.ground, self.tune)
                if not r.air and abs(r.speed) > .5:
                    self.mark(r)
            self.bump_ship()
            if r.towed > 3.9:
                self.towed_out()
        self.follow()
        here, (vx, vz) = self.you(), (0, 0) if self.feet else (self.driving.vx, self.driving.vz)
        ease = min(1, dt * 4)
        self.camera = tuple(old + (new + v * LOOK_AHEAD - old) * ease for old, new, v in zip(self.camera, here, (vx, vz)))

    def mark(self, r):
        """Wheel tracks."""
        if not self.marks or math.dist(self.marks[-1][:2], (r.x, r.z)) > .7:
            self.marks.append((r.x, r.z, r.heading))
            del self.marks[:-260]

    def use(self):
        """E: in at a door, into the rover, or out of it."""
        what = self.nearby()
        if what == "rover":
            self.feet = None
        elif what == "out":
            self.get_out()
        elif what:
            self.leave(what)
        elif self.game.awakening.nearest():
            return self.game.awakening.use()     # A vein or a charger, in a site
        return what is not None

    def nearby(self):
        """What E does here: a door, "rover", "out", or None."""
        r = self.driving
        if not self.feet:
            return "out" if abs(r.speed) < GET_OUT_SPEED and not r.air and self.way_out() else None
        if self.game.awakening.nearest():
            return None              # Something you can touch comes before the rover, which you can reach from further off
        x, z = self.you()
        doors = [door for door in self.doors() if math.dist((door["x"], door["z"]), (x, z)) < DOOR_REACH]
        if doors:
            return min(doors, key=lambda door: math.dist((door["x"], door["z"]), (x, z)))
        return "rover" if math.dist((r.x, r.z), (x, z)) < ROVER_REACH else None

    def way_out(self):
        """Where you'd stand if you got out of the rover: its left side if there's room, or its right."""
        r, out = self.driving, self.rover.track / 2 + 1.2
        for side in (-out, out):
            x, z = r.x + math.cos(r.heading) * side, r.z + math.sin(r.heading) * side
            if not self.blocked(x, z) and abs(self.ground.high(x, z) - r.y) < 1.5:
                return x, z
        return None

    def get_out(self):
        self.feet = Feet(*self.way_out(), self.ground)

    def prompt(self):
        what = self.nearby()
        if not what:
            return self.note()
        return "Press E to " + ("drive the rover" if what == "rover" else "get out" if what == "out" else what["called"])

    def note(self):
        """What there is to read here, such as a flag: "says" on one of a site's props."""
        if not self.feet or self.game.awakening.nearest():
            return ""
        return next((site.note(*self.you()) for site in self.sites if site.note(*self.you())), "")

    # ---- The 3D client ----

    def tell(self):
        """Everything the 3D client needs when you arrive. Plain enough for JSON. Its surface.js explains what it sends back."""
        r, ship = self.driving, self.ship
        if ship:
            ship = dict(ship, metres=SHIP_LETTER, rows=trimmed(self.game.space_travel.ship.layout))
        folder = "assets"
        with open(os.path.join(folder, "surface", self.world + ".csv"), encoding="utf-8") as file:
            ground = file.read()
        with open(os.path.join(folder, "rovers", "rover.csv"), encoding="utf-8") as file:
            letters = file.read()
        doors = [{key: door[key] for key in ("to", "letter", "called", "name", "x", "z") if key in door} for door in self.doors()]
        return {"world": self.world, "ground": ground, "rover_letters": letters, "tune": self.tune, "riding": self.feet is None,
                "rover": [r.x, r.z, r.heading], "you": list(self.you()), "ship": ship, "doors": doors, "heard": self.heard,
                "sites": [site.tell() for site in self.sites], "pads": self.pads()}

    def hear(self, message):
        """Something the 3D client said. Returns False if it made no sense, and then nothing has changed."""
        if message.get("surface") == "at":
            spots = message.get("you"), message.get("rover")
            if not (self.on_the_map(spots[0], 2) and self.on_the_map(spots[1], 3)):
                return False
            self.client = True
            (x, z), rover = spots
            r = self.driving
            if (r.x, r.z, r.heading) != tuple(rover):
                r.stop_at(*rover, self.ground)
            self.feet = None if message.get("riding") else Feet(x, z, self.ground)
            self.follow()
            self.camera = self.you()
            return True
        if message.get("surface") != "event" or not isinstance(message.get("id"), int) or message["id"] <= self.heard:
            return False                 # Each thing happens once, even if it's said twice
        self.heard = message["id"]
        what = message.get("what")
        if what == "towed":
            self.towed_out()
        elif what == "door":
            near = [door for door in self.doors() if door["to"] == message.get("to") and door.get("letter") == message.get("letter")
                    and self.feet and math.dist((door["x"], door["z"]), self.you()) < DOOR_REACH * 2]
            if not near:
                return False
            self.leave(near[0])
        return what in ("towed", "door", "in", "out")

    def on_the_map(self, numbers, count):
        return isinstance(numbers, (list, tuple)) and len(numbers) == count and \
            all(isinstance(one, (int, float)) and math.isfinite(one) for one in numbers) and \
            0 <= numbers[0] <= self.ground.wide and 0 <= numbers[1] <= self.ground.long

    def towed_out(self):
        self.marks = []
        self.game.awakening.say("Towed out of the crack")

    # ---- Saving ----

    def remember(self):
        if self.driving:
            r = self.driving
            x, z, heading = (r.x, r.z, r.heading) if not r.air else r.safe
            self.saved = {"rover": [x, z, heading], "riding": self.feet is None,
                          "feet": [self.feet.x, self.feet.z] if self.feet else None}

    def save(self):
        if self.here():
            self.remember()
        return dict(self.saved)

    def load(self, data):
        self.saved = dict(data or {})
        self.driving = self.from_place = None

    # ---- Drawing ----

    def view(self):
        """The part of the ground on screen: left, top, wide and long, in metres."""
        wide, long = self.game.screen_width / SCALE, self.game.screen_height / SCALE
        x = min(self.ground.wide - wide, max(0, self.camera[0] - wide / 2))
        z = min(self.ground.long - long, max(0, self.camera[1] - long / 2))
        return x, z, wide, long

    def draw(self, screen):
        view = self.view()
        left, top = view[:2]

        def place(x, z):
            return round((x - left) * SCALE), round((z - top) * SCALE)
        self.painter.draw(screen, view, place)
        for x, z, heading in self.marks:
            for side in (-1, 1):
                out = self.rover.track / 2 * side
                spot = place(x + math.cos(heading) * out, z + math.sin(heading) * out)
                screen.fill((58, 49, 57), (spot[0] - 2, spot[1] - 2, 5, 5))
        self.scenery.draw_ground(screen, place)
        level, foot = self.game.current_level, self.you()[1]
        for site in self.sites:
            site.draw(screen, level, place, SCALE, up_to=foot)
        r = self.driving
        if self.ship:
            box = self.ship_picture.get_rect(center=place(self.ship["x"], self.ship["z"]))
            screen.blit(self.ship_shadow, box.move(-14, 18))
            screen.blit(self.ship_picture, box)

        # The rover's shadow stays on the ground, so you can see how high it is
        high = max(0, r.y - self.ground.high(r.x, r.z))
        turn = round(r.heading / math.tau * len(self.pictures)) % len(self.pictures)
        picture, shade = self.pictures[turn], self.shadows[turn]
        x, z = place(r.x, r.z)
        screen.blit(shade, shade.get_rect(center=(x - 5 - high * 7, z + 6 + high * 9)))
        screen.blit(picture, picture.get_rect(center=(x, z)))
        if self.feet:
            player = self.game.player
            sheet = self.game.people_artist.frame(player, pygame.time.get_ticks() / 1000)
            image = pygame.transform.scale(sheet, (int(sheet.get_width() * PERSON), int(sheet.get_height() * PERSON)))
            x, z = place(self.feet.x, self.feet.z)
            shadow = art.shadow(14, 6)
            screen.blit(shadow, shadow.get_rect(center=(x, z)))
            up = max(0, self.feet.y - self.ground.high(self.feet.x, self.feet.z)) * SCALE
            screen.blit(image, image.get_rect(midbottom=(x, z + 2 - up)))
        for site in self.sites:
            site.draw(screen, level, place, SCALE, after=foot)
        self.scenery.draw_over(screen, place, self.you())

    def draw_ui(self, screen):
        """The hint, how fast you're going, and a small map."""
        width, height = screen.get_size()
        prompt = self.prompt()
        if prompt:
            lines = textwrap.wrap(prompt, 72)
            for k, line in enumerate(lines):
                text = words(line, (0, 255, 0))
                art.text_on_strip(screen, text, (width // 2 - text.get_width() // 2, height - 60 - 26 * (len(lines) - 1 - k)))
        r = self.driving
        if self.feet:
            keys = "Arrows: Walk | Space: Hop | E: Interact | Q: Menu"
        else:
            keys = "Arrows: Drive and steer | " + ("Space: Let the magnets go | " if self.tune["magnets"] else "") + "Q: Menu"
            state = "In the air" if r.air > .1 else "Magnets holding" if r.held else "Magnets off" if self.tune["magnets"] else ""
            text = words(f"{abs(r.speed) * 3.6:.0f} km/h   {state}")
            art.text_on_strip(screen, text, (10, height - 30))
        text = words(keys)
        art.text_on_strip(screen, text, (width // 2 - text.get_width() // 2, height - 30))
        self.draw_map(screen)

    def draw_map(self, screen):
        picture = self.painter.small_map()
        box = picture.get_rect(bottomright=(screen.get_width() - 10, screen.get_height() - 10))
        screen.blit(picture, box)
        pygame.draw.rect(screen, (143, 138, 148), box, 1)

        def dot(x, z, color, size):
            spot = box.x + int(x / self.ground.wide * box.width), box.y + int(z / self.ground.long * box.height)
            pygame.draw.circle(screen, rgb(color), spot, size)
        for door in self.doors():
            dot(door["x"], door["z"], "#4da6ff" if door["to"] == "ship_cabin" else WARM, 3)
        for site in self.sites:
            dot(site.left + site.wide / 2, site.top + site.long / 2, WARM, 3)
        dot(self.driving.x, self.driving.z, BRASS, 3)
        dot(*self.you(), "#ffffff", 2)


def trimmed(rows):
    """A ship's letters without the empty space round them."""
    rows = [row for row in rows if row.strip("E ")]
    left = min(len(row) - len(row.lstrip("E ")) for row in rows)
    right = max(len(row.rstrip("E ")) for row in rows)
    return ["".join(row)[left:right].ljust(right - left, "E") for row in rows]


def rover_picture(rover):
    """The rover from above, front at the top, from its letters."""
    size = int(rover.cell * SCALE * 2)      # Drawn at twice the size, then halved, so its edges are smooth
    picture = pygame.Surface((rover.wide * size, rover.long * size), pygame.SRCALPHA)
    colors = {"W": "#272736", "M": "#606070", "P": "#4b5bab", "C": "#4da6ff", "O": "#7a5a3a", "H": "#c98a3c", "L": "#ffe478",
              "G": "#8c3f5d"}
    for j, row in enumerate(rover.rows):
        for i, letter in enumerate(row):
            if letter in colors:
                box = pygame.Rect(i * size, j * size, size, size)
                picture.fill(rgb(colors[letter]), box)
                if letter in "MPOHWG":
                    picture.fill(lit(rgb(colors[letter]), 1.25), (box.x, box.y, size, 2))
    return picture


def dark(picture):
    """The picture's shadow."""
    return pygame.mask.from_surface(picture).to_surface(setcolor=(0, 0, 0, 110), unsetcolor=(0, 0, 0, 0))


def turned(picture, turns=72):
    """The picture turned clockwise, one for every few degrees."""
    return [pygame.transform.rotozoom(picture, -360 / turns * turn, .5) for turn in range(turns)]


class Painter:
    """Paints the ground, a square at a time, just before you get to it."""
    def __init__(self, ground, sites=()):
        self.ground, self.sites = ground, sites
        self.chunks = {}
        self.colors = {name: [rgb(one) for one in colors] for name, colors in COLORS.items()}
        self.size = round(CHUNK * CELL * SCALE)
        self.map = None

    def wanted(self, view, more=0):
        """The squares in view, and this many more around them."""
        metres = CHUNK * CELL
        x, z, wide, long = view
        last_i, last_j = int(self.ground.wide / metres), int(self.ground.long / metres)
        return [(i, j) for j in range(max(0, int(z // metres) - more), min(last_j, int((z + long) // metres) + more) + 1)
                for i in range(max(0, int(x // metres) - more), min(last_i, int((x + wide) // metres) + more) + 1)]

    def fill(self, view):
        for spot in self.wanted(view):
            self.chunk(spot)

    def chunk(self, spot):
        if spot not in self.chunks:
            self.chunks[spot] = self.paint(*spot)
        return self.chunks[spot]

    def draw(self, screen, view, place):
        metres = CHUNK * CELL
        for i, j in self.wanted(view):
            screen.blit(self.chunk((i, j)), place(i * metres, j * metres))
        started = time.perf_counter()
        for spot in self.wanted(view, 1):
            if spot not in self.chunks:
                self.chunk(spot)
                if (time.perf_counter() - started) * 1000 > PAINT_MS:
                    break
        if len(self.chunks) > KEEP_CHUNKS:
            keep = set(self.wanted(view, 2))
            self.chunks = {spot: picture for spot, picture in self.chunks.items() if spot in keep}

    def paint(self, ci, cj):
        ground, at = self.ground, self.ground.at
        picture = pygame.Surface((self.size + 1, self.size + 1))
        size = CELL * SCALE
        for b in range(CHUNK):
            for a in range(CHUNK):
                i, j = ci * CHUNK + a, cj * CHUNK + b
                highs = at(i, j), at(i + 1, j), at(i, j + 1), at(i + 1, j + 1)
                x, z = (i + .5) * CELL, (j + .5) * CELL
                shade = 1 if self.sunny(x, sum(highs) / 4, z) else .5
                kind = ground.kind(x, z)
                flat = ground.blend(x, z, ground.flat) > .9 and kind == "metal"
                p, q, r, s = ((round((a + da) * size), round((b + db) * size)) for da, db in ((0, 0), (1, 0), (0, 1), (1, 1)))
                for points, three, dx, dz in (((p, q, r), (highs[0], highs[1], highs[2]), highs[1] - highs[0], highs[2] - highs[0]),
                                              ((s, r, q), (highs[3], highs[2], highs[1]), highs[3] - highs[2], highs[3] - highs[1])):
                    name = "cliff" if max(three) - min(three) > 2.6 else "flat" if flat else kind
                    colors = self.colors[name]
                    mix = smooth(x / 11 + 3, z / 11) * .88 + hash01(x + dx, z) * .12
                    color = colors[int(min(.999, max(0, mix)) * len(colors))]
                    # Lit by how it faces the sun, and lighter the higher it is
                    long = math.sqrt(dx * dx + CELL * CELL + dz * dz)
                    facing = (-dx * SUN[0] + CELL * SUN[1] - dz * SUN[2]) / long
                    high = sum(three) / 3
                    light = (.62 + max(0, facing) * 1.05) * shade * min(1.35, max(.12, 1 + high * (.018 if high > 0 else .06)))
                    pygame.draw.polygon(picture, lit(color, light), points)
        left, top = ci * CHUNK * CELL, cj * CHUNK * CELL
        for rock in ground.rocks:
            x, z = (rock.x - left) * SCALE, (rock.z - top) * SCALE
            r = max(2, rock.r * SCALE)
            if -r * 3 < x < self.size + r * 3 and -r * 3 < z < self.size + r * 3:
                self.rock(picture, x, z, r, rock)
        for site in self.sites:
            site.paint(picture, left, top, SCALE, rgb("#73626b"), lit)
        return picture.convert() if pygame.display.get_surface() else picture

    def rock(self, picture, x, z, r, rock):
        """Blocks, smaller towards the top, with a shadow away from the sun."""
        long = min(5, rock.tall) * SCALE * .5
        pygame.draw.polygon(picture, (38, 32, 38), [(x - r, z - r), (x + r, z - r), (x + r, z + r), (x + r - long, z + r + long * .7),
                                                    (x - r - long, z + r + long * .7), (x - r - long, z - r + long * .7)])
        color = rgb("#8d7f86" if rock.rib else "#73626b")
        for k, share in enumerate((1, .72, .42) if r > 5 else (1,)):
            half = r * share
            pygame.draw.rect(picture, lit(color, .8 + k * .22), (x - half + k * 1.5, z - half - k * 1.5, half * 2, half * 2))

    def sunny(self, x, y, z):
        """Does the sun reach here, or is a hill in the way?"""
        far = 4
        while far < 110:
            up = y + .4 + SUN[1] * far
            if up > 50:
                return True
            if self.ground.high(x + SUN[0] * far, z + SUN[2] * far) > up:
                return False
            far += 5 + far * .1
        return True

    def small_map(self):
        """The whole surface, from its letters, two pixels to each."""
        if self.map is None:
            rows = self.ground.rows
            self.map = pygame.Surface((self.ground.across_letters, len(rows)))
            self.map.fill(rgb("#5d4f5a"))
            for j, row in enumerate(rows):
                for i, letter in enumerate(row):
                    if letter in MAP_COLORS:
                        self.map.set_at((i, j), rgb(MAP_COLORS[letter]))
            self.map = pygame.transform.scale(self.map, (self.map.get_width() * 2, self.map.get_height() * 2))
        return self.map


class Scenery:
    """What stands on the surface, as plain shapes: stand-ins until there's real art. The same places and sizes as
    scenery.js in the test drive, which are rough guesses."""
    def __init__(self, ground, pads=()):
        self.ground, self.pads = ground, pads
        self.solids, self.doors = [], {}
        self.low = []          # (x, z, wide, deep, color) in metres, drawn under you
        self.lamps = []        # (x, z, color, size in metres)
        self.beams = []        # (from, to, thick, color), drawn over you
        self.build()

    def solid(self, x, z, wide, deep, tall=6):
        self.solids.append((x, z, wide / 2 + .3, deep / 2 + .3))
        a = -wide / 2 + 1.2
        while a <= wide / 2 - 1:
            b = -deep / 2 + 1.2
            while b <= deep / 2 - 1:
                self.ground.add_solid(x + a, z + b, 1.5, tall)
                b += 2
            a += 2

    def airlock(self, letter, wide, light):
        x, z = self.ground.places[letter]
        self.low += [(x, z, wide + .8, 6.8, STEEL), (x, z - .3, wide, 5.6, PALE), (x, z + 3.1, 3.4, .5, DARK)]
        self.lamps += [(x, z + 3.3, light, 1.2)]
        self.solid(x, z, wide, 6)
        self.doors[letter] = (x, z + 4.6)

    def mast(self, x, z, light, size=.45):
        self.lamps.append((x, z, light, size))
        self.ground.add_solid(x, z, .5, 3)

    def build(self):
        ground = self.ground
        (yx, yz), (tx, tz), (ox, oz), (cx, cz) = (ground.places[letter] for letter in "YTOC")

        # The station stands on four legs, high overhead. Only its feet and the lift reach the ground
        for sx in (-1, 1):
            for sz in (-1, 1):
                x, z = yx + sx * 30, yz + sz * 26
                self.low.append((x, z, 6, 6, DARK))
                self.beams.append(((x, z), (yx + sx * 11, yz + sz * 8), 3, STEEL))
                ground.add_solid(x, z, 3.6, 8)
        self.airlock("Y", 8, WARM)

        # The old main shaft: its headgear, and the airlock where the cage goes down to the township
        self.airlock("T", 7, GREEN)
        self.low.append((tx, tz - 9, 9, 8, DARK))
        for sx in (-1, 1):
            for sz in (-1, 1):
                self.beams.append(((tx + sx * 6, tz - 9 + sz * 5), (tx + sx * 1.6, tz - 9 + sz * 1.4), .8, BRASS))
        self.low.append((tx, tz - 9, 5, 5, STEEL))
        self.solid(tx, tz - 9, 9, 7)
        lift, mine = self.doors["Y"], self.doors["T"]      # Lamps along the way on foot
        dx, dz = mine[0] - lift[0], mine[1] - lift[1]
        far = math.hypot(dx, dz)
        for k in range(7):
            for side in (-3.4, 3.4):
                share = (k + .5) / 7
                self.mast(lift[0] + dx * share - dz / far * side, lift[1] + 3 + dz * share + dx / far * side, WARM)
        for pad in self.pads:                              # Lights round the edge. draw_pads() paints the rest
            for k in range(PAD_LIGHTS):
                turn = math.tau * (k + .5) / PAD_LIGHTS
                self.lamps.append((pad["x"] + math.cos(turn) * pad["size"], pad["z"] + math.sin(turn) * pad["size"],
                                   GREEN if k % 2 else WARM, .3))
        self.airlock("O", 5, WARM)
        self.mast(ox + 6, oz + 2, WARM, .7)

        # The old crash site is a real place: surface_site.py. Here are only its red lamp and the way in
        self.mast(cx + 22, cz + 9, RED, .7)
        self.doors["C"] = (cx + 18, cz)

        for j, row in enumerate(ground.rows):              # Green lamps where the crack is narrow enough to jump
            i = row.find("1x1")
            if i >= 0:
                below = j and "1x1" in ground.rows[j - 1]
                for side in (-1.5, 3.5):
                    self.mast((i + side + .5) * LETTER, (j + (1.1 if below else -.1)) * LETTER, GREEN, .7)

    def blocked(self, x, z):
        return any(abs(x - sx) < wide and abs(z - sz) < deep for sx, sz, wide, deep in self.solids)

    def draw_ground(self, screen, place):
        view = screen.get_rect().inflate(200, 200)
        self.draw_pads(screen, view, place)
        for x, z, wide, deep, color in self.low:
            box = pygame.Rect(place(x - wide / 2, z - deep / 2), (round(wide * SCALE), round(deep * SCALE)))
            if box.colliderect(view):
                screen.fill(lit(rgb(color), .45), box.move(-4, 5))
                screen.fill(rgb(color), box)
                screen.fill(lit(rgb(color), 1.2), (box.x, box.y, box.width, 2))
        for x, z, color, size in self.lamps:
            spot = place(x, z)
            if view.collidepoint(spot):
                glow = lamp(rgb(color), round(size * SCALE))
                screen.blit(glow, glow.get_rect(center=spot), special_flags=pygame.BLEND_RGB_ADD)

    def draw_pads(self, screen, view, place):
        """Painted on the ground: a ring, a smaller one, and the name on the south side, clear of the ship."""
        for pad in self.pads:
            middle, size = place(pad["x"], pad["z"]), round(pad["size"] * SCALE)
            if not pygame.Rect(middle[0] - size, middle[1] - size, size * 2, size * 2).colliderect(view):
                continue
            pygame.draw.circle(screen, rgb(PALE), middle, size, round(.5 * SCALE))
            pygame.draw.circle(screen, rgb(BRASS), middle, round(size * .6), round(.3 * SCALE))
            text = words(pad["name"].upper(), rgb(PALE))
            screen.blit(text, text.get_rect(center=place(pad["x"], pad["z"] + pad["size"] - 1.2)))

    def draw_over(self, screen, place, you):
        """The station's legs and the headgear. They fade when you're under them."""
        view = screen.get_rect()
        for start, end, thick, color in self.beams:
            a, b = place(*start), place(*end)
            box = pygame.Rect(min(a[0], b[0]), min(a[1], b[1]), abs(a[0] - b[0]) + 1, abs(a[1] - b[1]) + 1).inflate(60, 60)
            if not box.colliderect(view):
                continue
            layer = pygame.Surface(box.size, pygame.SRCALPHA)
            a, b = (a[0] - box.x, a[1] - box.y), (b[0] - box.x, b[1] - box.y)
            pygame.draw.line(layer, rgb(color) + (150,), a, b, round(thick * SCALE))
            screen.blit(layer, box)


_words = {}


def words(text, color=(255, 255, 255)):
    """The words as a picture. The same few are used over and over, and making them is slow."""
    if len(_words) > 200:
        _words.clear()
    if (text, color) not in _words:
        _words[(text, color)] = pygame.font.Font(None, 24).render(text, True, color)
    return _words[(text, color)]


_lamps = {}


def lamp(color, size):
    """A light with a glow round it, to be added to what's under it."""
    if (color, size) not in _lamps:
        wide = size * 8
        picture = pygame.Surface((wide, wide))
        for k in range(10, 0, -1):
            pygame.draw.circle(picture, lit(color, .3 * (1 - k / 11) ** 2), (wide // 2, wide // 2), wide // 2 * k // 10)
        pygame.draw.rect(picture, color, picture.get_rect().inflate(size - wide, size - wide))
        _lamps[(color, size)] = picture
    return _lamps[(color, size)]
