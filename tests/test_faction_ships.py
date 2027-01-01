"""Faction ships in space: shooting them costs points, angry factions come after you, and they fight each other."""
import json
import math

import pygame

from driver import check, frames, g, launch, quiet, working_ship
import space_npcs
from space_npcs import FactionShip


def setup():
    working_ship()
    launch()
    space = g.space_travel
    for faction in g.player.reputation:
        g.player.reputation[faction] = 0
    return space, space.fleet


def first(fleet, kind):
    return [ship for ship in fleet.ships if ship.kind == kind][0]


def beside_you(space, ship, distance=150):
    """Put a ship straight ahead of yours, out where nothing else is."""
    space.ship_pos = [90000.0, 90000.0]
    space.ship_angle = 0
    ship.pos = (space.ship_pos[0], space.ship_pos[1] - distance)
    ship.placed = True


def shoot(space, fleet, ship):
    return fleet.player_shot(tuple(space.ship_pos), 0, 300, space.weapon_damage)


def test_points_for_hits():
    space, fleet = setup()
    yacht = first(fleet, "yacht")
    beside_you(space, yacht)
    check("your shot hits the ship in front", shoot(space, fleet, yacht) is not None)
    check("a hit costs 2 Earth points", g.player.reputation["earth"] == -2, g.player.reputation)
    check("Pallas wasn't there", g.player.reputation["pallas"] == 0, g.player.reputation)
    shoot(space, fleet, yacht)
    check("a second hit at once costs nothing more", g.player.reputation["earth"] == -2, g.player.reputation)
    fleet.clock += 1.0
    shoot(space, fleet, yacht)
    check("a second later it does", g.player.reputation["earth"] == -4, g.player.reputation)
    check("someone says so on screen", any("Earth -2" in text[0] for text in fleet.floating), fleet.floating)


def nobody_near(fleet):
    for ship in fleet.ships:
        ship.placed, ship.pos = True, (-9000, -9000)


def shoot_down(space, fleet, kind, *watching):
    """You shoot one down, with these kinds of ship watching. Returns what it says on screen."""
    g.factions.word = []
    nobody_near(fleet)
    ship = first(fleet, kind)
    beside_you(space, ship)
    for other in watching:
        first(fleet, other).pos = (ship.pos[0] + 300, ship.pos[1])
    ship.shield, ship.hull = 0, 1
    fleet.floating.clear()
    shoot(space, fleet, ship)
    check("shot down", not ship.alive)
    return [text[0] for text in fleet.floating]


def test_secrets():
    rules = None
    for watching, now, later, words in (((), 0, 0, "seen_by_nobody"), (("miner",), 0, -15, "seen_by_others"), (("pirate",), 0, 0, "seen_by_nobody"),
                                        (("freighter", "privateer"), 0, -15, "seen_by_others")):
        space, fleet = setup()
        rules = fleet.rules["points"]
        said = shoot_down(space, fleet, "yacht", *watching)
        check(f"watched by {watching}: what it costs at once", g.player.reputation["earth"] == now, g.player.reputation)
        check("what you're told", rules[words] in said, said)
        g.factions.load(json.loads(json.dumps(g.factions.save())))
        g.nav.clock += rules["word_travels"] - 1
        g.factions.update(0)
        check("word takes time", g.player.reputation["earth"] == now, g.player.reputation)
        g.nav.clock += 2
        g.factions.update(0)
        check("then they know, saved or not", g.player.reputation["earth"] == later, g.player.reputation)
        check("and you hear that they do", bool(g.factions.notes) == bool(later), g.factions.notes)
        check("Pallas is pleased if it heard", g.player.reputation["pallas"] == (5 if later else 0), g.player.reputation)
    space, fleet = setup()
    nobody_near(fleet)
    fleet.nav, yacht = g.nav, first(fleet, "yacht")
    yacht.pos = g.nav.space_position("ceres")
    check("a port has eyes", "earth" in fleet.witnesses(yacht))
    yacht.alive = False
    check("with the ship gone, too", fleet.witnesses(yacht) == {"earth"}, fleet.witnesses(yacht))


def test_points_for_kills():
    space, fleet = setup()
    yacht = first(fleet, "yacht")
    nobody_near(fleet)
    beside_you(space, yacht)
    for ship in fleet.ships:             # Everybody is watching
        ship.pos = yacht.pos if ship is yacht else (yacht.pos[0] + 400, yacht.pos[1])
    yacht.shield, yacht.hull = 0, 1
    shoot(space, fleet, yacht)
    check("shot down", not yacht.alive)
    check("costs 15 Earth points (and 2 for the hit is not added)", g.player.reputation["earth"] == -15, g.player.reputation)
    check("pleases Pallas by 5", g.player.reputation["pallas"] == 5, g.player.reputation)
    privateer = first(fleet, "privateer")
    beside_you(space, privateer)
    privateer.hull = 1
    shoot(space, fleet, privateer)
    check("a Pallas privateer shot down costs 15 Pallas points", g.player.reputation["pallas"] == -10, g.player.reputation)
    check("and pleases Earth by 5", g.player.reputation["earth"] == -10, g.player.reputation)
    freighter = first(fleet, "freighter")
    beside_you(space, freighter)
    shoot(space, fleet, freighter)
    check("the freighter flies for Mars", g.player.reputation["mars"] == -2, g.player.reputation)
    check("nobody else gains for it", g.player.reputation["psyche_township"] == 0, g.player.reputation)


def test_attitudes():
    space, fleet = setup()
    for points, attitude in ((0, "neutral"), (-10, "neutral"), (-11, "wary"), (-24, "wary"), (-25, "hostile"), (-60, "hostile")):
        g.player.reputation["mars"] = points
        check(f"{points} Mars points: {attitude}", fleet.attitude("mars") == attitude, fleet.attitude("mars"))


def fly(fleet, seconds):
    for _ in range(int(seconds * 30)):
        fleet.update(1 / 30, g.nav)


def test_neutral_ships_leave_you_alone():
    space, fleet = setup()
    cutter = first(fleet, "cutter")
    beside_you(space, cutter, 200)
    hull = space.ship.hull_strength
    fly(fleet, .2)
    check("a neutral cutter beside you doesn't shoot", cutter.target is None and space.ship.hull_strength == hull)


def test_shot_ships_fire_back_until_you_leave():
    space, fleet = setup()
    space.ship.shield_strength = 0
    space.ship.hull_strength = 10 ** 6
    cutter = first(fleet, "cutter")
    beside_you(space, cutter, 200)
    shoot(space, fleet, cutter)
    for _ in range(10):                      # It can miss a few times
        fly(fleet, 2)
        if space.ship.hull_strength < 10 ** 6:
            break
    check("it fires back", cutter.target is fleet.player and space.ship.hull_strength < 10 ** 6, cutter.target)
    space.ship_pos = [cutter.pos[0] + 5000, cutter.pos[1]]
    fly(fleet, .1)
    check("until you're out of reach", cutter.target is None and not cutter.provoked)


def test_wary_ships_shadow_and_hail():
    space, fleet = setup()
    g.player.reputation["pallas"] = -15
    privateer = first(fleet, "privateer")
    beside_you(space, privateer, 500)
    fly(fleet, 2)
    check("a wary privateer comes closer", math.dist(privateer.pos, space.ship_pos) < 450, math.dist(privateer.pos, space.ship_pos))
    check("but doesn't shoot", privateer.target is None)
    check("and hails you", any(text[0] == fleet.rules["words"]["wary"]["pallas"] for text in fleet.floating))


def test_hostile_ships_attack():
    space, fleet = setup()
    space.ship.hull_strength = 10 ** 6
    space.ship.shield_strength = 0
    g.player.reputation["earth"] = -30
    yacht = first(fleet, "yacht")
    beside_you(space, yacht, 300)
    fleet.pick.seed(118)                     # Whether each shot hits is random: the same every run
    for _ in range(20 * 30):                 # Its shots can miss, so give it time
        fleet.update(1 / 30, g.nav)
        if space.ship.hull_strength < 10 ** 6:
            break
    check("a hostile yacht attacks on sight", yacht.target is fleet.player and space.ship.hull_strength < 10 ** 6)
    screen = pygame.Surface((1024, 768))
    space.camera_offset = [yacht.pos[0] - 512, yacht.pos[1] - 384]     # Wherever it has flown, its label's on screen
    fleet.draw(screen, space.camera_offset)
    x, y = int(yacht.pos[0] - space.camera_offset[0]), int(yacht.pos[1] - space.camera_offset[1])
    reds = [screen.get_at((px, py))[:3] for px in range(x - 30, x + 30) for py in range(int(y - yacht.size - 24), int(y - yacht.size - 8))]
    check("and its label is red", tuple(fleet.rules["colors"]["hostile"]) in reds)


def test_escorts_defend_the_freighter():
    space, fleet = setup()
    space.ship.hull_strength = 10 ** 6
    freighter = first(fleet, "freighter")
    fly(fleet, 1)
    escorts = [ship for ship in fleet.ships if ship.path[0] == "escort"]
    check("two cutters fly with the freighter", len(escorts) == 2 and all(e.range_to(freighter) < 300 for e in escorts),
          [e.range_to(freighter) for e in escorts])
    space.ship_pos = [freighter.pos[0], freighter.pos[1] + 150]
    space.ship_angle = 0
    shoot(space, fleet, freighter)
    fly(fleet, .2)
    check("shoot it, and its escorts come for you", all(e.target is fleet.player for e in escorts), [e.target for e in escorts])
    # A privateer raiding it gets the same
    for faction in g.player.reputation:
        g.player.reputation[faction] = 0
    for e in escorts:
        e.provoked = False
    space.ship_pos = [freighter.pos[0] + 20000, freighter.pos[1]]
    fly(fleet, .1)
    privateer = first(fleet, "privateer")
    privateer.pos = (freighter.pos[0] + 300, freighter.pos[1])
    freighter.take_hit(1, privateer)
    fly(fleet, .1)
    check("and a privateer that shoots it, too", all(e.target is privateer for e in escorts), [e.target for e in escorts])


def test_miners_never_fight():
    space, fleet = setup()
    g.player.reputation["psyche_township"] = -100
    space.ship.hull_strength = 10 ** 6
    hull = space.ship.hull_strength
    miner = first(fleet, "miner")
    check("township miners fly township ships", miner.ship.style == "township" and miner.ship.frames is not None, miner.ship.style)
    beside_you(space, miner, 150)
    fly(fleet, 3)
    check("even hating you, a miner doesn't attack", miner.target is None and space.ship.hull_strength == hull)
    mars = [ship for ship in fleet.ships if ship.faction == "mars" and ship.kind == "cutter"]
    mars[0].pos = (miner.pos[0] + 800, miner.pos[1])
    beside_you(space, miner, 150)
    before = miner.range_to(fleet.player)
    shoot(space, fleet, miner)
    check("shooting it costs township points", g.player.reputation["psyche_township"] == -102, g.player.reputation)
    check("it calls for help", any(text[0] == fleet.rules["words"]["help"] for text in fleet.floating))
    check("and Mars answers", mars[0].provoked)
    fly(fleet, 1)
    check("it runs", miner.fleeing and miner.range_to(fleet.player) > before, (miner.range_to(fleet.player), before))
    check("still without shooting", miner.target is None)


def test_miners_beam():
    import art
    space, fleet = setup()
    check("the beam picture is there", art.picture("space", "mining_beam") is not None)
    check("and where it hits", art.picture("space", "mining_hit") is not None)
    screen = pygame.Surface((400, 400))
    fleet.draw_mining(screen, (50, 50), (300, 250))
    check("the beam is drawn along its line", screen.get_at((175, 150))[:3] != (0, 0, 0))


def test_pallas_and_earth_fight_without_you():
    space, fleet = setup()
    space.ship_pos = [10 ** 7, 10 ** 7]
    yacht, privateer = first(fleet, "yacht"), first(fleet, "privateer")
    fly(fleet, .1)
    privateer.pos = (yacht.pos[0] + 300, yacht.pos[1])
    fought = harmed = False
    for _ in range(6 * 30):
        fleet.update(1 / 30, g.nav)
        fought = fought or privateer.target is yacht or yacht.target is privateer
        harmed = harmed or privateer.hull < privateer.stats["hull"] or yacht.shield < yacht.stats["shield"]
    check("a privateer and a yacht near each other fight", fought)
    check("and do each other harm", harmed)
    check("none of it is your doing", all(points == 0 for points in g.player.reputation.values()), g.player.reputation)


def test_respawn():
    space, fleet = setup()
    yacht = first(fleet, "yacht")
    yacht.take_hit(10 ** 6, fleet.player)
    check("shot down", not yacht.alive)
    fly(fleet, fleet.rules["fights"]["respawn_seconds"] - 1)
    check("still gone a little before", not yacht.alive)
    fly(fleet, 2)
    check("then back, mended, by its home", yacht.alive and yacht.hull == yacht.stats["hull"]
          and abs(math.dist(yacht.pos, g.nav.space_position("earth")) - 420) < 50,
          math.dist(yacht.pos, g.nav.space_position("earth")))


def test_shot_down_means_a_tow():
    space, fleet = setup()
    debt = getattr(g.player, "mars_debt", 0)
    fleet.hit_player(10 ** 6)
    frames(1)
    check("towed to a dock, aboard your ship", g.current_level["name"] == "ship_cabin" and g.docked_location, g.docked_location)
    check("the hull is patched", space.ship.hull_strength == space.ship.max_hull, space.ship.hull_strength)
    check("and you're told", any("HULL BREACHED" in line for line in g.awakening.story), g.awakening.story)
    check("the bill is paid, or owed to the Mars bank", g.player.mars_debt >= debt)


def test_miners_mine_drifting_asteroids():
    from asteroid import Asteroid
    space, fleet = setup()
    field = space.asteroid_field
    miners = [ship for ship in fleet.ships if ship.kind == "miner"]
    space.ship_pos = [10 ** 7, 10 ** 7]          # Far off: this is the miners' business
    fly(fleet, .1)
    field.asteroids[:] = []
    fly(fleet, 1)
    check("with no asteroids about, miners wait at their work", all(m.rock is None and not m.beaming for m in miners))
    stats = fleet.rules["kinds"]["miner"]
    work = miners[0].post(0, g.nav)
    # One drifts by, a little way out
    rock = Asteroid(work[0] + 400, work[1] - 300, 40, field.resource_registry)
    rock.velocity_x, rock.velocity_y = -.3, .2
    field.asteroids.append(rock)
    fly(fleet, .1)
    claimed = [m for m in miners if m.rock is rock]
    check("a miner claims the asteroid drifting by", len(claimed) == 1, [m.rock for m in miners])
    miner = claimed[0]
    start = math.dist(miner.pos, (rock.x, rock.y))
    for _ in range(30 * 30):
        rock.update(1 / 30)
        fleet.update(1 / 30, g.nav)
        if miner.beaming:
            break
    check("flies to it", math.dist(miner.pos, (rock.x, rock.y)) < start, (start, math.dist(miner.pos, (rock.x, rock.y))))
    check("and beams it", miner.beaming)
    health = rock.health
    # A second asteroid: another miner takes it
    other_rock = Asteroid(work[0] - 350, work[1] + 250, 30, field.resource_registry)
    other_rock.velocity_x = other_rock.velocity_y = 0
    field.asteroids.append(other_rock)
    fly(fleet, .1)
    second = [m for m in miners if m.rock is other_rock]
    check("a different miner takes the second", len(second) == 1 and second[0] is not miner, [m.rock for m in miners])
    screen = pygame.Surface((1024, 768))
    fleet.draw(screen, (miner.pos[0] - 512, miner.pos[1] - 384))
    for _ in range(60 * 30):
        rock.update(1 / 30)
        fleet.update(1 / 30, g.nav)
        if rock not in field.asteroids:
            break
        check("it keeps up with the drift", math.dist(miner.pos, (rock.x, rock.y)) < rock.size + stats["beam_range"] + 40)
    check("it's mined down", rock.health < health)
    check("and mined away", rock not in field.asteroids)
    check("leaving no ore for you", not field.resource_particles, len(field.resource_particles))
    fly(fleet, .1)
    check("then it looks for more", miner.rock is not rock and miner.rock is not other_rock)
    # Shot, a miner drops its work and runs
    space.ship_pos = [second[0].pos[0], second[0].pos[1] + 150]
    space.ship_angle = 0
    shoot(space, fleet, second[0])
    fly(fleet, .1)
    check("shot, a miner stops mining and runs", second[0].fleeing and second[0].rock is None and second[0].target is None)


def test_privateers_mine_between_fights():
    from asteroid import Asteroid
    space, fleet = setup()
    field = space.asteroid_field
    space.ship_pos = [10 ** 7, 10 ** 7]
    fly(fleet, .1)
    field.asteroids[:] = []
    privateer = first(fleet, "privateer")
    yachts = [ship for ship in fleet.ships if ship.kind == "yacht"]
    miners = [ship for ship in fleet.ships if ship.kind == "miner"]
    for yacht in yachts:                          # Earth well away, for now
        yacht.pos, yacht.placed = (privateer.pos[0] + 50000, privateer.pos[1]), True
    fly(fleet, 1)
    route = privateer.post(0, g.nav)
    rock = Asteroid(privateer.pos[0] + 300, privateer.pos[1] + 200, 40, field.resource_registry)
    rock.velocity_x = rock.velocity_y = 0
    field.asteroids.append(rock)
    for _ in range(15 * 30):
        rock.update(1 / 30)
        fleet.update(1 / 30, g.nav)
        for yacht in yachts:
            yacht.pos = (privateer.pos[0] + 50000, privateer.pos[1])
        if privateer.beaming:
            break
    check("with no enemy about, a privateer mines a rock by its route", privateer.rock is rock and privateer.beaming)
    health = rock.health
    fly(fleet, 1)
    check("wearing it down", rock.health < health)
    check("and no township miner shares it", all(m.rock is not rock for m in miners))
    # A township miner can't take it either
    miners[0].pos, miners[0].placed = (rock.x + 100, rock.y), True
    miners[0].path = ["mine", "pallas", math.dist(g.nav.space_position("pallas"), (rock.x, rock.y)), 0]
    fly(fleet, .2)
    check("a township miner beside it leaves it alone", miners[0].rock is not rock)
    # Earth turns up
    yacht = yachts[0]
    yacht.pos = (privateer.pos[0] + 400, privateer.pos[1])
    for other in yachts[1:]:
        other.pos = (privateer.pos[0] + 50000, privateer.pos[1])
    fleet.update(1 / 30, g.nav)
    check("a yacht arrives: it drops the rock", privateer.rock is None and not privateer.beaming)
    fought = False
    for _ in range(5 * 30):
        fleet.update(1 / 30, g.nav)
        fought = fought or privateer.target is yacht or yacht.target is privateer
    check("and fights", fought)
    check("the rock is free again", all(ship.rock is not rock for ship in fleet.ships) or any(
        ship.rock is rock and ship is not privateer for ship in fleet.ships))
    # Earth gone, rocks gone: back to its route
    for other in yachts:
        other.take_hit(10 ** 6, privateer)
    field.asteroids[:] = []
    privateer.fleeing = False
    privateer.hull = privateer.stats["hull"]
    for _ in range(40 * 30):
        fleet.update(1 / 30, g.nav)
    check("then back on its route", math.dist(privateer.pos, privateer.post(0, g.nav)) < 80,
          math.dist(privateer.pos, privateer.post(0, g.nav)))


def test_one_ship_a_rock():
    from asteroid import Asteroid
    space, fleet = setup()
    field = space.asteroid_field
    space.ship_pos = [10 ** 7, 10 ** 7]
    fly(fleet, .1)
    field.asteroids[:] = []
    for yacht in [ship for ship in fleet.ships if ship.kind == "yacht"]:
        yacht.take_hit(10 ** 6, fleet.player)
    privateer = first(fleet, "privateer")
    for n in range(4):
        rock = Asteroid(privateer.pos[0] + 200 + n * 60, privateer.pos[1], 25, field.resource_registry)
        rock.velocity_x = rock.velocity_y = 0
        field.asteroids.append(rock)
    for miner in [ship for ship in fleet.ships if ship.kind == "miner"]:
        miner.path = ["mine", "pallas", math.dist(g.nav.space_position("pallas"), privateer.pos), 0]
        miner.pos, miner.placed = (privateer.pos[0] + 150, privateer.pos[1] + 50), True
    for _ in range(10 * 30):
        fleet.update(1 / 30, g.nav)
        claims = [id(ship.rock) for ship in fleet.ships if ship.rock is not None]
        check("never two ships on one rock", len(claims) == len(set(claims)), claims)
