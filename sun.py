# Asteroid Frontier RPG
# The Sun in space: drawn at the middle of the system map, where everything orbits. Too close and its heat
# eats your shield, then your hull, and drains the battery faster. Without a hull that's the end of you
# (dying.py), so it warns you while there's time to turn. Asteroids that drift into it burn up,
# and the faction ships steer round it (space_npcs.py asks avoid()).
#
# The numbers are in assets/data/space_hazards.json, under "sun".

import json
import math
import os

import pygame

import navigation

DATA = os.path.join("assets", "data", "space_hazards.json")


def load():
    with open(DATA, encoding="utf-8") as file:
        return json.load(file)["sun"]


class Sun:
    def __init__(self):
        self.rules = load()
        self.radius = self.rules["radius"]
        self.heat_radius = self.radius * self.rules["heat_times"]
        self.picture = None        # Made the first time it's drawn
        self.glow = None
        self.heat = 0              # 0 outside the heat, 1 at the surface
        self.ahead = False         # Whether you'll soon be in it, if you go on like this
        self.last = None           # Where you were

    @property
    def pos(self):
        """The middle of the system map, in space. It never moves: the planets go round it."""
        return (navigation.SUN[0] * navigation.SPACE_SCALE, navigation.SUN[1] * navigation.SPACE_SCALE)

    def distance(self, pos):
        return math.dist(pos, self.pos)

    def heat_at(self, pos):
        """How hot it is here: 0 at the edge of the heat or beyond, 1 at the surface."""
        d = self.distance(pos)
        if d >= self.heat_radius:
            return 0
        return min(1, (self.heat_radius - d) / (self.heat_radius - self.radius))

    def damage_per_second(self, pos):
        if self.distance(pos) <= self.radius:
            return self.rules["touch_heat"]
        return self.rules["surface_heat"] * self.heat_at(pos)

    def battery_times(self, pos):
        return self.rules["battery_times"] if self.heat_at(pos) > 0 else 1

    def look_ahead(self, pos, dt):
        """Where you're going, from where you were last time."""
        last, self.last = self.last, tuple(pos)
        self.ahead = False
        if not last or dt <= 0 or math.dist(last, pos) > self.radius:       # Put here, not flown here
            return
        steps = 20
        times = self.rules["warn_seconds"] / dt / steps
        self.ahead = any(self.heat_at([pos[i] + (pos[i] - last[i]) * times * step for i in (0, 1)]) > 0 for step in range(1, steps + 1))

    def warning(self):
        """What to tell you, or None."""
        words = self.rules["words"]
        return words["warning"] if self.heat > 0 else words["ahead"] if self.ahead else None

    def burn(self, ship, pos, dt):
        """Heat your ship for dt seconds: the shield first, then the hull. Returns True if the hull is gone."""
        self.look_ahead(pos, dt)
        self.heat = self.heat_at(pos)
        damage = self.damage_per_second(pos) * dt
        if damage <= 0:
            return False
        if ship.shield_strength > 0:
            used = min(ship.shield_strength, damage)
            ship.shield_strength -= used
            damage -= used
        ship.hull_strength -= damage
        return ship.hull_strength <= 0

    def burn_asteroids(self, field):
        """Asteroids inside the Sun are gone. Returns where they burned."""
        burned = [rock for rock in field.asteroids if self.distance((rock.x, rock.y)) < self.radius + rock.size]
        for rock in burned:
            field.asteroids.remove(rock)
        return [(rock.x, rock.y) for rock in burned]

    def clear(self, pos):
        """pos, or if that's in the heat, the nearest place that's well out of it."""
        keep, d = (self.heat_radius + self.rules["avoid_margin"]) * 1.1, self.distance(pos)
        if d >= keep:
            return pos
        (cx, cy), d = self.pos, d or 1
        return (cx + (pos[0] - cx) / d * keep, cy + (pos[1] - cy) / d * keep)

    def avoid(self, pos, goal):
        """Somewhere to steer for instead of goal, so as to go round the heat. goal itself if the way is clear."""
        keep = self.heat_radius + self.rules["avoid_margin"]
        cx, cy = self.pos
        vx, vy = pos[0] - cx, pos[1] - cy
        d = math.hypot(vx, vy) or 1
        if d < keep:                                     # Inside: straight out
            return (cx + vx / d * keep * 1.1, cy + vy / d * keep * 1.1)
        # Does the straight way pass through the heat?
        gx, gy = goal[0] - pos[0], goal[1] - pos[1]
        length2 = gx * gx + gy * gy
        if length2 == 0:
            return goal
        t = max(0, min(1, -(vx * gx + vy * gy) / length2))
        nearest = math.hypot(vx + gx * t, vy + gy * t)
        if nearest >= keep:
            return goal
        # Go round: a little further round the Sun, the way the goal lies
        side = 1 if vx * (goal[1] - cy) - vy * (goal[0] - cx) > 0 else -1
        angle = math.atan2(vy, vx) + side * .35
        out = max(d, keep * 1.1)
        return (cx + out * math.cos(angle), cy + out * math.sin(angle))

    # ---- Drawing ----

    def make_pictures(self):
        import art
        size = self.radius * 2
        picture = art.picture("space", "sun")
        if picture:
            self.picture = pygame.transform.smoothscale(picture, (size, size))
        else:
            self.picture = pygame.Surface((size, size), pygame.SRCALPHA)
            pygame.draw.circle(self.picture, (255, 228, 120), (self.radius, self.radius), self.radius)
        glow = int(self.radius * self.rules["glow_times"])
        small = 64                                       # Drawn small and stretched: soft, and quick to make
        halo = pygame.Surface((small, small))
        for ring in range(small // 2, 0, -1):
            strength = (1 - ring / (small / 2)) ** 2
            halo_color = (int(120 * strength), int(70 * strength), int(20 * strength))
            pygame.draw.circle(halo, halo_color, (small // 2, small // 2), ring)
        self.glow = pygame.transform.smoothscale(halo, (glow * 2, glow * 2))

    def draw(self, screen, camera_offset):
        if self.picture is None:
            self.make_pictures()
        x, y = self.pos[0] - camera_offset[0], self.pos[1] - camera_offset[1]
        width, height = screen.get_size()
        reach = self.glow.get_width() // 2
        if -reach < x < width + reach and -reach < y < height + reach:
            screen.blit(self.glow, (int(x - reach), int(y - reach)), special_flags=pygame.BLEND_ADD)
            screen.blit(self.picture, (int(x - self.radius), int(y - self.radius)))

    def draw_heat(self, screen, font):
        """A warmer screen the closer you are, and a warning."""
        if not self.warning():
            return
        if self.heat > 0:
            tint = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
            tint.fill((255, 110, 30, int(30 + 110 * self.heat)))
            screen.blit(tint, (0, 0))
        if int(pygame.time.get_ticks() / 300) % 2 or self.heat > .7:
            words = font.render(self.warning(), True, (255, 228, 120))
            screen.blit(words, (screen.get_width() // 2 - words.get_width() // 2, 90))
