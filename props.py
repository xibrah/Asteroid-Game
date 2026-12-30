# Asteroid Frontier RPG
# Props: big pictures that stand on a map, bigger than one tile. Building fronts, door frames, machines,
# trees, signs. Each map can have a list of them next to it: assets/maps/<place>_props.json.
#
# A prop stands with its bottom-left corner on one tile, and can be as tall and wide as you like.
# Only the tiles in its "footprint" change where you can walk. Everything above the footprint is just a
# picture: you walk behind it, and it hides you. ART_GUIDE.md has the full rules for the art.
#
# Every charger (Z on a map) stands as a kiosk, a prop the maps don't have to list.
#
# A map can also stand home furniture as a fixed prop, so a chair looks the same in your home, the bar and
# the Rocket: {"furniture": "chair", "x": 5, "y": 3, "flip": false, "facing": 0}. The name is an id in
# assets/data/furniture.json. Like every prop, x and y are its bottom-left tile. Its size, picture and whether
# it's solid come from furniture.json. flip and facing are optional, and mean what they do at home (home.py).
# You can't pick it up or move it.
#
# Also here: the edge of a cave ceiling, drawn over you, and a picture far behind the map that moves slowly.

import json
import os

import pygame

import art
from awakening import CHARGER
from home import turned
from map_system import Tile

# ---- Things to tune ----
SHADOWS = True             # Soft shadows under people and props.
BACKDROP_SPEED = .3        # How fast a backdrop moves compared to the map, if the place doesn't say.
KIOSK = "charging_kiosk"   # The picture that stands wherever a map has a Z.
FURNITURE = "furniture:"   # Before the name, in the id of a piece of furniture standing as a prop.

MAPS = os.path.join("assets", "maps")
TILE = 32
BLOCK, WALK, NOTHING = "#", "_", "."     # Footprint letters: can't walk here, can walk here, leave the map as it is


class Props:
    def __init__(self, game):
        self.game = game
        self.placed = []       # (prop, sort line, where the picture goes, picture, picture drawn over you or None)
        self.overhangs = []    # (where, picture): the lip of the ceiling, drawn over you
        self.backdrop = None   # (picture, speed) or None

    def arrive(self):
        """Called whenever a map has loaded, after its tiles have their pictures."""
        level = self.game.current_level
        self.placed, self.overhangs, self.backdrop = [], [], None
        settings = self.settings(level["name"])
        for prop in settings.get("props", []):
            floors = self.game.floors
            if prop.get("floor", 0) != floors.now or floors.hidden(floors.now, prop["x"], prop["y"]):
                continue
            if "furniture" in prop:
                prop = self.furniture(prop)
                if prop is None:
                    continue
            self.place(level, prop)
        for tile in level["objects"]:     # You charge from the tile beside it: awakening.py looks after that
            if tile.tile_type == CHARGER:
                self.place(level, {"id": KIOSK, "x": tile.rect.x // TILE, "y": tile.rect.y // TILE})
        self.find_overhangs(level)
        self.find_backdrop(level, settings.get("backdrop"))

    def settings(self, place):
        filename = os.path.join(MAPS, place + "_props.json")
        if not os.path.exists(filename):
            return {}
        with open(filename, encoding="utf-8") as file:
            return json.load(file)

    def furniture(self, entry):
        """A furniture entry as a prop: its id is "furniture:<name>", and its footprint is its size in
        furniture.json, solid or not. None, with a warning, if furniture.json has no such piece."""
        piece = self.game.home.pieces.get(entry["furniture"])
        if piece is None:
            print(f"Warning: no furniture called {entry['furniture']!r} in furniture.json; leaving it out")
            return None
        width, height = turned(piece["size"], entry.get("facing", 0))
        prop = dict(entry, id=FURNITURE + entry["furniture"], piece=piece, size=[width, height],
                    footprint=[(BLOCK if piece["solid"] else NOTHING) * width] * height)
        if piece["on"] == "wall" or piece.get("flat"):
            prop["flat"] = True          # Drawn under everybody, as at home
        return prop

    # ---- Standing on the map ----

    def footprint(self, prop):
        """The footprint's rows, top to bottom. Without one: the bottom row of the picture, all solid."""
        if "footprint" in prop:
            return prop["footprint"]
        width = self.size(prop)[0]
        return [BLOCK * width]

    def size(self, prop):
        """In tiles, across and down, for the outline when there's no picture yet."""
        if "size" in prop:
            return prop["size"]
        rows = prop.get("footprint", [BLOCK])
        return [max(len(row) for row in rows), max(2, len(rows))]

    def tiles(self, prop):
        """Every footprint tile on the map, with its letter."""
        rows = self.footprint(prop)
        top = prop["y"] - len(rows) + 1
        for down, row in enumerate(rows):
            for across, letter in enumerate(row):
                yield (prop["x"] + across, top + down), letter

    def between(self, here, there):
        """Is there a solid prop, like a counter, halfway between these two points?"""
        middle = ((here[0] + there[0]) // 2 // TILE, (here[1] + there[1]) // 2 // TILE)
        return any(spot == middle and letter == BLOCK for prop, *_ in self.placed for spot, letter in self.tiles(prop))

    def place(self, level, prop):
        walls = level["walls"]
        for (x, y), letter in self.tiles(prop):
            if letter == BLOCK:
                solid = Tile(pygame.Surface((TILE, TILE)), x * TILE, y * TILE, "prop")
                walls.add(solid)
            elif letter == WALK:
                for wall in [wall for wall in walls if (wall.rect.x // TILE, wall.rect.y // TILE) == (x, y)]:
                    walls.remove(wall)

        bottom_left = (prop["x"] * TILE, (prop["y"] + 1) * TILE)
        over = None if "piece" in prop else art.picture("props", prop["id"] + "_over")
        if over and prop.get("flip"):
            over = pygame.transform.flip(over, True, False)
        # Only an _over picture, like string lights over a street: nothing is drawn under the people
        image = self.picture(prop) if art.picture("props", prop["id"]) or not over else None
        place = (image or over).get_rect(bottomleft=bottom_left)
        line = 0 if prop.get("flat") else bottom_left[1]     # Flat things, like a bridge, are under everybody
        self.placed.append((prop, line, place, image, over and (over.get_rect(bottomleft=bottom_left), over)))

    def picture(self, prop):
        if "piece" in prop:          # Furniture looks as it does at home
            return art.furniture(prop["piece"], prop.get("flip", False), prop.get("facing", 0))
        image = art.picture("props", prop["id"])
        if not image:     # Until there's a picture: an outline of its size, with its name
            width, height = self.size(prop)
            image = pygame.Surface((width * TILE, height * TILE), pygame.SRCALPHA)
            image.fill((255, 255, 255, 30))
            pygame.draw.rect(image, (255, 255, 255, 180), image.get_rect(), 2)
            name = pygame.font.Font(None, 18).render(prop["id"], True, (255, 255, 255))
            image.blit(name, (4, 4))
        return pygame.transform.flip(image, True, False) if prop.get("flip") else image

    # ---- Drawing ----

    def to_draw(self):
        """Props, sorted in with people by where they stand."""
        return [(line, place, image) for _, line, place, image, _ in self.placed if image]

    def drawn_over(self):
        """What's drawn over everybody: the props' own top layers, and the lip of the ceiling."""
        return [over for *_, over in self.placed if over] + self.overhangs

    def shadows(self):
        """Where props cast a shadow: under the solid part of their bottom row."""
        if not SHADOWS:
            return []
        found = []
        for prop, line, place, image, _ in self.placed:
            if prop.get("flat") or not prop.get("shadow", True) or not image:
                continue
            bottom = [x for (x, y), letter in self.tiles(prop) if y == prop["y"] and letter == BLOCK]
            if bottom:
                found.append(pygame.Rect(min(bottom) * TILE, place.bottom - 10, (max(bottom) - min(bottom) + 1) * TILE, 14))
        return found

    # ---- The lip of the ceiling ----

    def find_overhangs(self, level):
        """Every wall with open floor below it gets the place's overhang picture, hanging down over the floor."""
        sheet = art.picture("tiles", level["name"], "overhang")
        if not sheet:
            return
        solid = {(wall.rect.x // TILE, wall.rect.y // TILE) for wall in level["walls"]}
        variants = max(1, sheet.get_width() // TILE)
        for wall in level["walls"]:
            x, y = wall.rect.x // TILE, wall.rect.y // TILE
            if wall.tile_type == "wall" and (x, y + 1) not in solid and (y + 1) * TILE < level["height"]:
                part = (x * 7 + y * 13) % variants
                image = sheet.subsurface((part * TILE, 0, TILE, sheet.get_height()))
                self.overhangs.append((pygame.Rect(x * TILE, (y + 1) * TILE, TILE, sheet.get_height()), image))

    # ---- Far behind ----

    def find_backdrop(self, level, wanted):
        """Only if the place asks for one. Its void tiles (~ on the map) are see-through then."""
        image = wanted is not None and art.picture("backdrops", level["name"])
        if not image:
            return
        speed = wanted.get("speed", BACKDROP_SPEED) if isinstance(wanted, dict) else BACKDROP_SPEED
        self.backdrop = (image, speed)
        for tile in level["walls"]:
            if tile.tile_type == "void":
                tile.image = pygame.Surface((TILE, TILE), pygame.SRCALPHA)

    def draw_backdrop(self, screen, camera):
        """Behind the map. It moves slower than the map, so it looks far away. It repeats in every direction."""
        if not self.backdrop:
            return
        image, speed = self.backdrop
        width, height = image.get_size()
        left = -int(-camera.camera.x * speed) % width - width
        top = -int(-camera.camera.y * speed) % height - height
        for x in range(left, screen.get_width(), width):
            for y in range(top, screen.get_height(), height):
                screen.blit(image, (x, y))
