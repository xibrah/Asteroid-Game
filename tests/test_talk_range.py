"""T reaches a shopkeeper across their counter, and with two in reach the nearer one answers."""
import math

import pygame
from driver import S, TILE, check, g, key, quiet
from test_chapter_four import enter, settled


def stand(x, y):
    """Put you on a tile, feet on its bottom edge, and nudge nothing."""
    g.player.rect.midbottom = (x * TILE + TILE // 2, (y + 1) * TILE)
    g.player.x, g.player.y = g.player.rect.x, g.player.rect.y


def test_across_the_counters():
    settled()
    for building, keeper, front in (("township_store", "Lars", (25, 11)), ("township_bar", "Jess", (13, 5))):
        check(f"into {building}", enter(building), g.current_level["name"])
        people = {person.name: person for person in g.npcs}
        check(f"{keeper} is behind the counter", keeper in people, sorted(people))
        stand(*front)
        distance = math.dist(g.player.rect.midbottom, people[keeper].rect.midbottom) / TILE
        check(f"the tile in front of {keeper}'s counter is 2 tiles or more away (too far, before)", distance >= 2, distance)
        check(f"and {keeper} is in reach from there", g.nearest_merchant() is people[keeper], distance)
        key(pygame.K_t)
        check(f"T opens {keeper}'s shop", g.game_state == S.MERCHANT and g.merchant_system.keeper is people[keeper])
        key(pygame.K_ESCAPE)
        stand(front[0] - 2, front[1] + 1)
        check(f"but not from further off", g.nearest_merchant() is None)
        quiet(g.load_location, "psyche_township")


class Keeper(pygame.sprite.Sprite):
    def __init__(self, name, x, y):
        super().__init__()
        self.name, self.shop_tabs = name, ["goods"]
        self.image = pygame.Surface((TILE, TILE))
        self.rect = self.image.get_rect(midbottom=(x * TILE + TILE // 2, (y + 1) * TILE))


def test_the_nearer_one_answers():
    settled()
    enter("township_store")
    stand(20, 11)
    others = list(g.npcs)
    far, near = Keeper("far", 22, 11), Keeper("near", 21, 12)
    for order in ((far, near), (near, far)):
        g.npcs = others + list(order)
        check("of two shopkeepers in reach, the nearer answers, whichever comes first",
              g.nearest_merchant() is near, g.nearest_merchant().name)
    g.npcs = others
