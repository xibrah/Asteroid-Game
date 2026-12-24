"""Ship upgrades: every level you pay for is better than the one before, starting with the first."""
import pygame
from driver import (S, buy, chapter_three, check, g, held, key, launch, load, new_game, npc, quiet, seconds, ship,
                    tiles, top_up, walk_to)
from asteroid import Asteroid, ResourceParticle


def at_leo():
    chapter_three()
    g.player.credits = 100000
    walk_to(npc("Leo").rect.center, 50)


def stats():
    space = g.space_travel
    return (space.weapon_damage, space.thrust_power, space.max_speed, space.ship.shield_strength,
            space.ship.cargo_capacity)


def shots_to_break():
    """How many hits the biggest asteroid takes."""
    field = g.space_travel.asteroid_field
    rock = quiet(Asteroid, 5000, 5000, 60, field.resource_registry)
    field.asteroids = [rock]
    shots = 0
    while rock in field.asteroids:
        quiet(field.handle_weapon_hit, rock.x + 30, rock.y, 15, g.space_travel.weapon_damage)
        shots += 1
    return shots


def distance_flown():
    """How far the ship gets in 3 seconds."""
    space = g.space_travel
    space.ship_pos, space.ship_velocity, space.ship_angle = [0, 0], [0, 0], 0
    held.add(pygame.K_UP)
    quiet(seconds, 3)
    held.clear()
    return -ship()[1]


def cargo_collected():
    """Float far too much ore beside the ship, and see how much fits."""
    field = g.space_travel.asteroid_field
    field.asteroids, field.collected_resources = [], {}
    for _ in range(50):
        field.resource_particles = [ResourceParticle(*ship(), 0, 0, "iron", (90, 90, 90), 20)]
        quiet(seconds, 1 / 60)
    field.resource_particles = []
    return sum(g.collected_resources.values())


def try_every_level(upgrade_id, measure):
    """Buy all three levels at Leo's, measuring in space before the first and after each."""
    at_leo()
    results = []
    for level in range(4):
        if level:
            price = buy(upgrade_id)
            check(f"{upgrade_id} level {level} is sold", price > 0 and g.ship_upgrades[upgrade_id] == level, price)
        launch()
        results.append(measure())
        quiet(g.load_location, "psyche_township")
        g.game_state = S.OVERWORLD
        top_up()
        walk_to(npc("Leo").rect.center, 50)
    check(f"{upgrade_id} stops at level 3", buy(upgrade_id) == 0)
    return results


def rising(results):
    return all(new > old for old, new in zip(results, results[1:]))


def test_weapons():
    results = try_every_level("weapon", lambda: (g.space_travel.weapon_damage, -shots_to_break()))
    check("every level hits harder", rising([damage for damage, _ in results]), results)
    shots = [-count for _, count in results]
    check("the first level already breaks big asteroids sooner", shots[1] < shots[0], shots)
    check("and later ones are never worse", shots == sorted(shots, reverse=True), shots)


def test_engines():
    results = try_every_level("engine", distance_flown)
    check("every level is faster", rising(results), results)


def test_cargo():
    results = try_every_level("cargo", cargo_collected)
    check("100 to start, then 100 more each time", results == [100, 200, 300, 400], results)


def test_shields():
    results = try_every_level("shield", lambda: g.space_travel.ship.shield_strength)
    check("every level is stronger", rising(results), results)


def test_cargo_counts_on_foot_too():
    """There is one pile of ore, so it has one limit."""
    at_leo()
    quiet(g.load_location, "crash_site")
    top_up()
    walk_to(tiles("i")[0].rect.center, 20)
    g.collected_resources = {"copper": 100}
    key(pygame.K_e)
    check("100 is full without the upgrade", sum(g.collected_resources.values()) == 100, g.awakening.notice)
    quiet(g.initialize_merchant_system().purchase_upgrade, g, "cargo")
    key(pygame.K_e)
    check("not with it", sum(g.collected_resources.values()) == 102, g.awakening.notice)


def test_saves_keep_upgrades():
    at_leo()
    plain = stats()
    quiet(g.save_system.save_game, "plain")
    for upgrade_id in ("weapon", "engine", "shield", "cargo", "cargo"):
        buy(upgrade_id)
    bought, levels = stats(), dict(g.ship_upgrades)
    check("everything improved", all(new > old for new, old in zip(bought, plain)), (plain, bought))
    quiet(g.save_system.save_game, "bought")
    load("plain.json")
    check("a save without upgrades has the plain ship", stats() == plain and g.ship_upgrades == {}, stats())
    load("bought.json")
    check("a save with them has them back", stats() == bought and g.ship_upgrades == levels, stats())
    new_game()
    check("a new game starts plain", stats() == plain, stats())
    load("bought.json")
    check("and can load them", stats() == bought, stats())


def test_engines_bought_before_the_fix():
    """Level 1 engines used to weaken the thrust, and that was saved."""
    at_leo()
    buy("engine")
    data = quiet(g.save_system.create_save_data)
    good = stats()
    data["ship"].update(thrust_power=0.1, max_speed=5.0)
    quiet(g.save_system.apply_save_data, data)
    check("now they're put right", stats() == good, stats())
