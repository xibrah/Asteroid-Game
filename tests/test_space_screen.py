"""No words on the space screen ever cover each other, whichever way the arrow points."""
import itertools
import math
import os
import sys

import pygame
from driver import chapter_three, check, g, launch, main, quiet


def test_words_never_overlap():
    real_font, real_screen, real_flip = pygame.font.Font, main.screen, pygame.display.flip
    words, drawn, kept = {}, [], []

    class Font:
        """Remembers which picture is which text. Labels out in space may cross, so those are left out."""
        def __init__(self, *args):
            self.font = real_font(*args)

        def render(self, text, *args):
            picture = self.font.render(text, *args)
            caller = sys._getframe(1).f_code
            file = os.path.basename(caller.co_filename)
            if file not in ("asteroid.py", "space_npcs.py") and not (file == "space_travel.py" and caller.co_name == "draw"):
                words[id(picture)] = text
                kept.append(picture)
            return picture

        def __getattr__(self, name):
            return getattr(self.font, name)

    class Screen(pygame.Surface):
        def blit(self, picture, where, *args):
            area = super().blit(picture, where, *args)
            text = words.get(id(picture))
            if not text and sys._getframe(1).f_code.co_name == "draw_banners":
                text = "banner"
            if text:
                corner = where.topleft if hasattr(where, "topleft") else where
                drawn.append((pygame.Rect(corner, picture.get_size()), text))
            return area

    pygame.font.Font, main.screen, pygame.display.flip = Font, Screen((1024, 768)), lambda: None
    try:
        chapter_three()
        launch()
        full = {"iron": 40, "copper": 20, "gold": 12, "uranium": 11, "titanium": 10, "platinum": 7}
        places = list(g.space_travel.locations)
        for ore, battery, close in itertools.product(({}, {"iron": 6}, full), (100, 9), (None, "rusty_rocket")):
            g.collected_resources = dict(ore)
            g.awakening.battery = battery
            g.quest_log.show_banner()
            g.space_travel.near_location = close
            for place, degrees in itertools.product(places, range(0, 360, 5)):
                g.nav.destination = place
                x, y = g.nav.space_position(place)
                angle = math.radians(degrees)
                g.space_travel.ship_pos = [x - 9000 * math.cos(angle), y - 9000 * math.sin(angle)]
                drawn.clear()
                words.clear()
                kept.clear()
                quiet(g.draw)
                overlaps = [(text, other) for (area, text), (other_area, other) in itertools.combinations(drawn, 2)
                            if area.colliderect(other_area)]
                check("nothing overlaps", len(drawn) > 3 and not overlaps, (overlaps, place, degrees))
    finally:
        pygame.font.Font, main.screen, pygame.display.flip = real_font, real_screen, real_flip
