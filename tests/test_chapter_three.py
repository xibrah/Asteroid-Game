"""Chapter three: claim a plot, carve it, fit a door, connect the power."""
import json
import math
import random

import pygame
from driver import (S, door_step, marker, open_sides, answer_all, chapter_three, check, first, flags, frames, g, go, held, key, launch, leave,
                    new_game, npc, quiet, read, sell, ship, steer, talk, top_up, walk_to)


def doors():
    return sorted((tile for tile in g.homestead.plot if tile.tile_type == "l"), key=lambda tile: tile.rect.x)


def meter():
    return [tile for tile in g.homestead.plot if tile.tile_type == "o"][0]


def stand(tile):
    """Beside it, wherever there's room: the street side if there is one."""
    return any(walk_to(side, 8) for side in open_sides(tile.rect.x // 32, tile.rect.y // 32))


def carve(leave_over=0):
    """Carve until this many pieces are left. Returns False if one can't be reached."""
    home = g.homestead
    while len(home.rock()) > leave_over:
        if g.awakening.battery < 5:
            g.awakening.battery = 100
        if home.nearest() is None:
            me = g.player.rect
            for rock in sorted(home.rock(), key=lambda tile: math.dist(tile.rect.center, me.center)):
                if any(walk_to((rock.rect.centerx + dx, rock.rect.centery + dy), 8)
                       for dx, dy in ((0, -32), (32, 0), (-32, 0), (0, 32))):
                    break
            if home.nearest() is None:
                return False
        left = len(home.rock())
        key(pygame.K_e)
        if len(home.rock()) != left - 1:
            return False
    return True


def mine(count):
    """Break this many asteroids with the keys, and fly through what comes loose. Returns how many broke."""
    field, broken = g.space_travel.asteroid_field, 0
    for _ in range(15000):
        loose = field.resource_particles
        if broken >= count and not loose:
            break
        target = min(loose or field.asteroids, key=lambda thing: math.dist((thing.x, thing.y), ship()))
        if loose:
            off, distance = steer(target.x, target.y, 8)
            if abs(off) < 20 and distance > 30:
                held.add(pygame.K_UP)
        else:
            off, distance = steer(target.x, target.y, 4)
            if abs(off) <= 10 and distance > 220:
                held.add(pygame.K_UP)
            if abs(off) <= 8 and distance < 290 + target.size:
                held.add(pygame.K_SPACE)
        before = len(loose)
        quiet(frames, 1)
        if not before and field.resource_particles:
            broken += 1
    held.clear()
    return broken


def test_claim_to_home():
    chapter_three()
    home, goal = g.homestead, g.awakening.goal
    check("the goal is Gus", "Gus" in goal(), goal())
    check("26 pieces and a meter", len(home.rock()) == 26 and len(home.plot) == 27)
    check("can walk to the plot", stand(doors()[0]))
    key(pygame.K_e)
    check("the rock does nothing before Gus agrees", not home.claimed and g.awakening.prompt() == "")
    door = doors()[0].rect
    dx, dy = door.centerx - g.player.rect.centerx, door.centery - g.player.rect.centery
    held.add({(0, 1): pygame.K_DOWN, (0, -1): pygame.K_UP, (1, 0): pygame.K_RIGHT, (-1, 0): pygame.K_LEFT}[
        ((dx > 0) - (dx < 0), 0) if abs(dx) > abs(dy) else (0, (dy > 0) - (dy < 0))])
    quiet(frames, 30)
    held.clear()
    check("the rock is solid", not g.player.rect.colliderect(door))
    top_up()
    check("Gus's scene starts", talk("Mayor Gus"))
    answer_all(lambda node: next((n for n, (_, to) in enumerate(node.responses) if to == "named"), 0))
    check("the claim is offered", flags().get("gus_offered_claim") and flags().get("signed_new_droid"))
    top_up()
    check("the goal is to save up", "0/300" in goal(), goal())
    stand(doors()[0])
    key(pygame.K_e)
    check("can't afford it", not home.claimed and "costs 300" in g.awakening.notice and g.player.credits == 0)

    g.player.credits = 310
    g.collected_resources = {}
    check("the goal is to stake it", "Stake" in goal())
    key(pygame.K_e)
    check("claimed for 300", home.claimed and g.player.credits == 10 and len(g.awakening.story) == 1)
    read()
    battery = g.awakening.battery
    check("carve half way", carve(13) and "13" in goal() and g.collected_resources == {"iron": 13}, goal())
    check("carving uses battery", g.awakening.battery <= battery - 13)

    key(pygame.K_F5)
    saved = json.dumps(home.save())
    new_game()
    check("a new game has no claim", not g.homestead.claimed)
    key(pygame.K_F9)
    home, goal = g.homestead, g.awakening.goal
    check("a save keeps a half-carved plot", json.dumps(home.save()) == saved and len(home.rock()) == 13)
    walls = {(wall.rect.x // 32, wall.rect.y // 32) for wall in g.current_level["walls"]}
    check("and what was carved is still open", not walls & {home.where(spot) for spot in home.carved})
    top_up()
    stand(doors()[0])
    check("carve the rest", carve() and home.carving_done and g.collected_resources["iron"] == 26)
    read()
    top_up()

    g.collected_resources["iron"] = 5
    stand(doors()[0])
    key(pygame.K_e)
    check("a door needs iron", not home.door and "12 iron" in g.awakening.notice, g.awakening.notice)
    stand(meter())
    g.player.credits = 500
    key(pygame.K_e)
    check("no power before the door", not home.powered and g.player.credits == 500, g.awakening.notice)
    g.collected_resources["iron"] = 20
    g.player.credits = 160
    check("the goal is the door", "Fit a door" in goal())
    stand(doors()[1])
    key(pygame.K_e)
    check("door fitted", home.door and g.collected_resources == {"iron": 8})
    read()
    check("the goal is the power", "Connect" in goal(), goal())
    stand(meter())
    key(pygame.K_e)
    check("the power is on", home.powered and flags().get("has_home") and g.player.credits == 10)
    check("lights, Ruby's answer, the bare wall, chapter four",
          len(g.awakening.story) == 4 and "Ruby was right" in g.awakening.story[1])
    read()
    check("the chapter is over", goal() == "")
    check("you're inside, through your own door", g.current_level["name"] == "home")
    g.awakening.battery = 50
    walk_to((21 * 32 + 16, 9 * 32 + 16), 10)
    key(pygame.K_e)
    check("charging at home is cheap", g.awakening.battery > 99 and g.player.credits in (4, 5), g.player.credits)
    check("can walk out of the door", go("exit"))
    key(pygame.K_e)
    check("into the street, at your door", g.current_level["name"] == "psyche_township"
          and g.buildings.nearby() == "home" and go("exit"))
    key(pygame.K_F5)
    new_game()
    key(pygame.K_F9)
    top_up()
    check("home survives a save", g.homestead.powered and not g.homestead.rock())
    check("and the door still opens", walk_to(door_step(), 10))
    key(pygame.K_e)
    check("inside", g.current_level["name"] == "home")


def test_earning_the_money():
    """Shoot asteroids with the keys, then sell what comes loose."""
    random.seed(5)
    chapter_three()
    launch()
    g.collected_resources = {}
    broken = mine(3)
    check("asteroids can be mined with the keys", broken == 3 and sum(g.collected_resources.values()) > 0, broken)
    quiet(g.dock_at_location, "psyche")
    g.game_state = S.OVERWORLD
    top_up()
    leave("psyche_township")
    top_up()
    walk_to(npc("Leo").rect.center, 50)
    for ore in list(g.collected_resources):
        sell(ore)
    check("mined ore sells", g.player.credits > 0 and not g.collected_resources, g.player.credits)


def test_every_ending():
    for want in ("want_past", "want_lights", "want_unsure"):
        chapter_three(want)
        home = g.homestead
        flags()["gus_offered_claim"] = True
        home.claimed = home.carving_done = home.door = True
        home.carved = [home.spot(tile) for tile in home.plot if tile.tile_type != "o"]
        home.show()
        g.player.credits = 150
        stand(meter())
        key(pygame.K_e)
        check(f"ending for {want}", g.awakening.story[1:2] == home.words["home_" + want])


def test_carving_with_full_cargo_or_low_battery():
    chapter_three()
    flags()["gus_offered_claim"] = g.homestead.claimed = True
    g.collected_resources = {"copper": 100}
    stand(doors()[0])
    key(pygame.K_e)
    check("full cargo can still carve", len(g.homestead.rock()) == 25 and sum(g.collected_resources.values()) == 100)
    stand(doors()[1])
    g.awakening.battery = .5
    key(pygame.K_e)
    quiet(frames, 3)
    check("running dry while carving", g.current_level["name"] == "ship_cabin" and g.awakening.battery == 30)


def test_the_words_fit():
    chapter_three()
    words, font = g.homestead.words, pygame.font.Font(None, 24)
    for pages in words.values():
        if isinstance(pages, list):
            check("pages fit the box", all(font.size(line)[0] < 824 for page in pages for line in page.split("\n")))
    check("goals fit the screen", all(font.size(goal)[0] < 1000 for goal in words["goals"].values()))
