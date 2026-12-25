# Asteroid Frontier RPG
# Ways out that aren't open yet, and ship pads.
#
# A place in assets/maps/locations.json can have:
#   "closed_exits": {"E": "Shackleton dome city isn't open yet."}
#       Every E on its map is a wall for now. Standing next to one shows that line.
#       When the place behind it is built, take the letter out of here.
#   "ship_pad": "@"
#       Standing by that letter, E takes you back to your ship, the same as an exit does.

import pygame

from map_system import Tile

REACH = 48      # How close you must be to a closed way to read its sign.
TILE = 32


class ClosedWays:
    def __init__(self, game):
        self.game = game
        self.closed = []    # (tile, its line) for this place

    def here(self):
        name = self.game.current_level["name"]
        return next((place for place in self.game.locations_data if place.get("id") == name), {})

    def arrive(self):
        """Close what isn't open yet, and put a way back to the ship on the pad."""
        level, place = self.game.current_level, self.here()
        markers = level.get("markers", {})
        self.closed = []
        for letter, line in place.get("closed_exits", {}).items():
            spots = set(markers.get(letter, []))
            for tile in list(level["objects"]):
                spot = (tile.rect.x // tile.rect.width, tile.rect.y // tile.rect.height)
                if spot in spots and getattr(tile, "is_exit", False):
                    del tile.is_exit
                    tile.tile_type = "closed"
                    level["walls"].add(tile)
                    self.closed.append((tile, line))
        size = TILE
        for spot in markers.get(place.get("ship_pad", ""), []):
            pad = Tile(pygame.Surface((size, size), pygame.SRCALPHA), spot[0] * size, spot[1] * size, "exit")
            pad.is_exit = pad.is_pad = True     # buildings.py leaves pads alone
            level["objects"].add(pad)       # Not drawn: the pad's picture is a prop

    def prompt(self):
        """The line on the closed way you're standing at, or nothing."""
        player = self.game.player.rect.center
        for tile, line in self.closed:
            if ((tile.rect.centerx - player[0]) ** 2 + (tile.rect.centery - player[1]) ** 2) ** 0.5 < REACH:
                return line
        return ""
