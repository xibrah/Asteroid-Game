# Asteroid Frontier RPG
# Buildings: places you walk into from the street, instead of travelling to. They each have their own map.
#
# assets/maps/locations.json says which town a building is "inside", and which tiles of that town's map
# are its "entrance" (across, down, counting from 0). Those tiles are marked A on the map.
# The entrance can also be a letter instead: every tile with that letter on the town's map, like L for your home.
# To add a building: draw its map, add it there, and mark its entrance, at least two tiles wide.
#
# A building can also have these, if the usual way isn't right. The lift to High Bay Three uses them all:
#   "always_open": true          It doesn't wait for chapter four.
#   "way_in", "way_out": "..."   What the hint says after "Press E to", going in and coming back out.
#   "step_out": [32, 7]          Where you stand when you come out, instead of beside the entrance.
#   "step_in": [5, 22]           Where you stand when you go in, instead of at the map's @.
#
# A building can be inside another one: the flight deck is reached from High Bay Three.

import math

REACH = 48                 # How close you must be to a way in or out.
OPENS_AFTER = "has_home"   # They open once this has happened: the start of chapter four.


class Buildings:
    def __init__(self, game):
        self.game = game
        self.buildings = {place["id"]: place for place in game.locations_data if "inside" in place}

    def nearby(self):
        """The building you're at the entrance of, or the town outside if you're at the way out. Or None."""
        here = self.game.current_level["name"]
        for tile in self.game.current_level["objects"]:
            kind = getattr(tile, "tile_type", None)
            if (kind == "a" or kind == "exit" and here in self.buildings and not getattr(tile, "is_pad", False)) and \
                    math.dist(tile.rect.center, self.game.player.rect.center) < REACH:
                if kind == "exit":
                    return self.buildings[here]["inside"]
                spot = [tile.rect.x // tile.rect.width, tile.rect.y // tile.rect.height]
                for place_id, place in self.buildings.items():
                    if place["inside"] == here and spot in self.entrance(place_id) and \
                            place.get("entrance_floor", self.game.floors.now) == self.game.floors.now:
                        return place_id
        return None

    def entrance(self, building):
        """Its entrance tiles, as [across, down]. A letter means: wherever that letter is on the town's map."""
        entrance = self.buildings[building]["entrance"]
        if isinstance(entrance, str):
            markers = self.game.current_level.get("markers", {})
            return [list(spot) for spot in markers.get(entrance, [])]
        return entrance

    def is_open(self, building):
        return self.buildings[building].get("always_open", False) or self.game.scenes.happened(OPENS_AFTER)

    def going_out(self, place):
        """Is this the way out of the building you're in, rather than into another?"""
        here = self.buildings.get(self.game.current_level["name"])
        return here is not None and here["inside"] == place

    def prompt(self):
        """What pressing E would do here."""
        place = self.nearby()
        if not place:
            return ""
        if self.going_out(place):
            here = self.buildings[self.game.current_level["name"]]
            return "Press E to " + here.get("way_out", "go outside")
        building = self.buildings[place]
        if not self.is_open(place):
            return "Not open yet"
        return "Press E to " + (building.get("way_in") or f"go into {building['called']}")

    def use(self):
        """Go in or out. Returns False if there's nothing here to use."""
        place = self.nearby()
        if not place:
            return False
        leaving, going_out = self.game.current_level["name"], self.going_out(place)
        if not going_out and not self.is_open(place):
            return True
        self.game.load_location(place)
        if not going_out:
            self.game.shops.remember("visited_" + place)
            if "step_in" in self.buildings[place]:
                across, down = self.buildings[place]["step_in"]
                self.game.player.rect.topleft = (across * self.game.player.rect.width, down * self.game.player.rect.width)
        else:
            self.stand_outside(leaving)
        return True

    def stand_outside(self, building):
        """Put the player in the street, facing away from the building they just left."""
        self.game.floors.go_to(self.buildings[building].get("entrance_floor"))     # Before looking at its walls
        walls = {(wall.rect.x, wall.rect.y) for wall in self.game.current_level["walls"]}
        player = self.game.player.rect
        size = player.width
        if "step_out" in self.buildings[building]:
            across, down = self.buildings[building]["step_out"]
            player.topleft = (across * size, down * size)
            return
        for across, down in self.entrance(building):
            for x, y in ((across - 1, down), (across + 1, down), (across, down - 1), (across, down + 1)):
                inside = 0 <= x * size < self.game.current_level["width"] and \
                    0 <= y * size < self.game.current_level["height"]
                if inside and (x * size, y * size) not in walls:
                    player.topleft = (x * size, y * size)
                    return
