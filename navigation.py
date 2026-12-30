# Asteroid Frontier RPG
# Navigation: where every place is right now, and how to find it.
#
# Each place has ONE position: Location.position on the system map.
# Only move_places() below changes it. Space, the map and the arrow all read it.

import math
import pygame

# ---- Things to tune ----
EARTH_YEAR = 1200        # Seconds for Earth to circle the Sun. Smaller = everything moves faster.
LAUNCH_DISTANCE = 150    # How far from a place the ship appears when you undock.
ARROW_DISTANCE = 160     # How far from the ship the destination arrow is drawn.

# ---- Facts about the world ----
SPACE_SCALE = 6          # 1 step on the system map = 6 steps in space.
SUN = (1000, 1000)       # Centre of the system map.
EARTH_ORBIT = 350        # Earth's distance from the Sun on the map.

# These stay beside a bigger neighbour instead of drifting away from it.
TRAVELS_WITH = {"luna": "earth"}

# Places you walk around in, and which dot on the map they belong to.
PART_OF = {
    "crash_site": "psyche",
    "old_crash_site": "psyche",
    "psyche_surface": "psyche",
    "psyche_township": "psyche",
    "shipyard_station": "psyche",
    "flight_deck": "psyche",
    "ceres_port": "ceres",
    "rusty_rocket": "ceres",     # Bolted down just off the port: you land there and walk over
    "pallas_wardenhouse": "pallas",
    "the_core_museum": "pallas",
    "luna_spaceport": "luna",
    "luna_junkyard": "luna",
}

# Where you step out when you dock at a dot on the map.
LANDS_AT = {
    "psyche": "psyche_township",
    "ceres": "ceres_port",
    "pallas": "pallas_wardenhouse",
    "luna": "luna_spaceport",
}

# Other places to step out at the same dot, offered beside the usual one when you leave your ship.
ALSO_LANDS_AT = {
    "psyche": ["flight_deck"],
}

# Older saves can have the ship docked at the Rocket, from when it was a stop of its own in space.
MOVED_BERTHS = {"rusty_rocket": "ceres_port"}


class Navigation:
    def __init__(self, locations, orbits):
        """locations: the system map's Location objects. orbits: radius and angle for each."""
        self.locations = locations
        self.orbits = orbits
        self.clock = 0            # Seconds of game time; decides where everything is.
        self.destination = None   # The place the arrow points at.
        self.ship_pos = None      # Where the ship was last seen in space.
        self.move_places()

    # ---- Where things are ----

    def update(self, dt):
        """Let time pass."""
        self.clock += dt
        self.move_places()

    def move_places(self):
        """Put every place where its orbit says it should be at this moment."""
        for place, location in self.locations.items():
            orbit = self.orbits[place]
            leader = self.orbits[TRAVELS_WITH.get(place, place)]

            # Real orbits: the further from the Sun, the longer the year.
            year = EARTH_YEAR * (leader["radius"] / EARTH_ORBIT) ** 1.5
            angle = math.radians(orbit["angle"]) + 2 * math.pi * self.clock / year

            location.position = (SUN[0] + orbit["radius"] * math.cos(angle),
                                 SUN[1] + orbit["radius"] * math.sin(angle))

    def space_position(self, place):
        """Where a place is in space."""
        x, y = self.locations[place].position
        return (x * SPACE_SCALE, y * SPACE_SCALE)

    def map_position(self, space_pos):
        """Turn a position in space into a position on the map."""
        return (space_pos[0] / SPACE_SCALE, space_pos[1] / SPACE_SCALE)

    def place_for(self, location_id):
        """The dot on the map for somewhere you can stand (None if there isn't one)."""
        place = PART_OF.get(location_id, location_id)
        return place if place in self.locations else None

    def landing_place(self, place):
        """Where you step out after docking (the place itself if it has no map yet)."""
        return LANDS_AT.get(place, place)

    def berths(self, docked_location):
        """Everywhere you can step out while docked here: where you're docked first, then the others."""
        place = self.place_for(docked_location)
        others = [LANDS_AT[place]] + ALSO_LANDS_AT[place] if place in ALSO_LANDS_AT else []
        return [docked_location] + [berth for berth in others if berth != docked_location]

    # ---- Leaving port ----

    def launch_position(self, docked_location):
        """Beside the place we are docked at, or where the ship was left drifting."""
        place = self.place_for(docked_location)
        if place is None and self.ship_pos:
            return list(self.ship_pos)

        # Appear on the far side from the Sun.
        x, y = self.space_position(place or "psyche")
        angle = math.atan2(y - SUN[1] * SPACE_SCALE, x - SUN[0] * SPACE_SCALE)
        return [x + LAUNCH_DISTANCE * math.cos(angle),
                y + LAUNCH_DISTANCE * math.sin(angle)]

    # ---- Choosing and finding a destination ----

    def next_destination(self):
        """Step through every place in turn, then back to no destination."""
        choices = [None] + list(self.locations)
        self.destination = choices[(choices.index(self.destination) + 1) % len(choices)]

    def destination_name(self):
        return self.locations[self.destination].name if self.destination else "none"

    def draw_arrow(self, screen, ship_pos, ship_speed):
        """Point from the ship to the destination. ship_speed is per second."""
        if not self.destination:
            return
        x, y = self.space_position(self.destination)
        dx, dy = x - ship_pos[0], y - ship_pos[1]
        distance = math.hypot(dx, dy)
        if distance < ARROW_DISTANCE + 40:
            return  # It's right there on screen.

        angle = math.atan2(dy, dx)
        center_x, center_y = screen.get_width() // 2, screen.get_height() // 2

        def point(how_far, turn=0.0):
            return (center_x + how_far * math.cos(angle + turn),
                    center_y + how_far * math.sin(angle + turn))

        pygame.draw.polygon(screen, (0, 255, 255), [
            point(ARROW_DISTANCE + 40),
            point(ARROW_DISTANCE, 0.05),
            point(ARROW_DISTANCE, -0.05)])

        # Two short lines just past the tip, whichever way it points.
        # Keeping them small and close stops them running into the banners and the cargo list.
        font = pygame.font.Font(None, 24)
        lines = [font.render(text, True, (0, 255, 255)) for text in (
            self.destination_name(), f"{distance:.0f}  ({distance / ship_speed:.0f}s)")]
        half_width, line_height = max(line.get_width() for line in lines) / 2, lines[0].get_height()
        gap = 50 + abs(math.cos(angle)) * half_width + abs(math.sin(angle)) * line_height
        x, y = point(ARROW_DISTANCE + gap)
        screen.blit(lines[0], lines[0].get_rect(midbottom=(x, y)))
        screen.blit(lines[1], lines[1].get_rect(midtop=(x, y)))

    # ---- Saving ----

    def save(self):
        return {"clock": self.clock, "destination": self.destination, "ship_pos": self.ship_pos}

    def load(self, data):
        self.clock = data["clock"]
        self.destination = self.place_for(data["destination"])     # An older save can be on its way to the Rocket
        self.ship_pos = data["ship_pos"]
        self.move_places()
