"""Pirates: their captain knows only what's reported, they ask before they shoot, and what you lose or win."""
import json
import math

import pygame
from driver import check, frames, g, key, launch, quiet, working_ship
import kriegsspiel


def setup(ore=20):
    """Flying, far from any port, in a game where your home has power."""
    working_ship()
    g.homestead.powered = True
    launch()
    space = g.space_travel
    for faction in g.player.reputation:
        g.player.reputation[faction] = 0
    space.asteroid_field.collected_resources.clear()
    if ore:
        space.asteroid_field.collected_resources["iron"] = ore
    space.fleet.pick.seed(4)
    band = space.fleet.pirates
    band.load(None)                          # Whatever happened to them while you were on foot
    band.backer = "themselves"
    space.ship_pos, space.ship_velocity = [90000.0, 90000.0], [0, 0]
    return space, space.fleet, band


def bring(space, band, distance=400):
    for n, ship in enumerate(band.ships()):
        ship.pos, ship.placed = (space.ship_pos[0] + n * 60, space.ship_pos[1] - distance), True


def fly(space, seconds, speed=(0, 0), until=lambda: False):
    """Time in space, your ship keeping this speed (steps a frame at 60 a second)."""
    for _ in range(int(seconds * 30)):
        space.ship_velocity = list(speed)
        space.ship_pos = [space.ship_pos[0] + speed[0] * 2, space.ship_pos[1] + speed[1] * 2]
        g.nav.update(1 / 30)
        space.fleet.update(1 / 30, g.nav)
        if until():
            return True
    return False


def ore(space):
    return sum(space.asteroid_field.collected_resources.values())


def test_stop_and_they_take_half():
    space, fleet, band = setup(ore=21)
    hull, shield = space.ship.hull_strength, space.ship.shield_strength
    bring(space, band)
    fly(space, .1)
    check("they ask", band.state == "demand" and fleet.notice[0] == band.words["demand"], (band.state, fleet.notice))
    fly(space, 1.5)
    check("you get time to think, even if you were already stopped", ore(space) == 21)
    fly(space, 4)
    check("stop, and they take half", ore(space) == 10, ore(space))
    check("without a shot", (space.ship.hull_strength, space.ship.shield_strength) == (hull, shield))
    check("and leave you alone", band.state == "done" and all(ship.target is None for ship in band.ships()))
    check("off to sell it", all(ship.path[0] == "hide" for ship in band.ships()))
    fly(space, 20)
    check("they don't come back for the rest at once", ore(space) == 10)


def test_they_cannot_see_an_empty_hold():
    space, fleet, band = setup(ore=0)
    bring(space, band)
    fly(space, 5)
    check("they stop you even with nothing aboard", fleet.notice[0] == band.words["empty"], fleet.notice)
    check("and let you go", band.state == "done")


def test_refuse_and_they_fire_then_ask_again():
    space, fleet, band = setup()
    bring(space, band)
    fly(space, band.rules["answer_seconds"] - .2, (0, -3))
    check("no shots while they wait for an answer", band.state == "demand" and space.ship.hull_strength == space.ship.max_hull)
    check("keep flying and it's a fight", fly(space, 1, (0, -3), lambda: band.state == "fight"))
    check("their shots wear you down until they ask again", fly(space, 90, (0, -1), lambda: band.state == "last"),
          space.ship.hull_strength)
    check("while your hull's still whole enough to fly", space.ship.hull_strength > 0)
    left = space.ship.hull_strength
    fly(space, 6)
    check("stop, and they hold fire", space.ship.hull_strength == left)
    check("and take it all, but leave you flying", ore(space) == 0 and band.state == "done" and not fleet.shot_down)


def test_fight_to_the_end_is_the_tug():
    space, fleet, band = setup()
    bring(space, band)
    fly(space, 200, (0, -1), lambda: fleet.shot_down)
    check("they shoot you down", fleet.shot_down == "pirates", fleet.shot_down)
    frames(1)
    check("the tug tows you, alive", g.current_level["name"] == "ship_cabin" and g.docked_location)
    check("with an empty hold", ore(space) == 0)
    check("and you're told why", band.words["tug"] in g.awakening.story, g.awakening.story)


def test_run_for_it():
    space, fleet, band = setup()
    bring(space, band)
    fly(space, .1)
    got_away = fly(space, 60, (0, 7), lambda: band.state == "done")
    check("faster than they are, you get away with your ore", got_away and ore(space) == 20, (band.state, ore(space)))


def test_shoot_one_down():
    space, fleet, band = setup()
    bring(space, band, 150)
    first, second = band.ships()
    space.ship_angle = 0
    first.hold = {"copper": 7}
    first.hull, first.shield = 1, 0
    fly(space, .05)
    check("your shot hits", fleet.player_shot((first.pos[0], first.pos[1] + 100), 0, 300, 30) is not None)
    check("it's gone", not first.alive)
    spilled = {}
    for bit in space.asteroid_field.resource_particles:
        spilled[bit.resource_name] = spilled.get(bit.resource_name, 0) + bit.amount
    check("and its hold spills, what it took and what it had", spilled.get("copper") == 7 and spilled.get("iron", 0) >= 3, spilled)
    check("nobody saw, so nobody thanks you", not any(g.player.reputation.values()), g.player.reputation)
    check("unless you tell CV: then Mars, Earth and Psyche do", g.news.reports[-1].get("unclaimed") == {"earth": 3, "mars": 4, "psyche_township": 3}, g.news.reports[-1:])
    check("the frame draws, with what they say", quiet(g.draw) is None)
    fleet.player_shot((second.pos[0], second.pos[1] + 100), 0, 300, 30)
    check("hit one and they don't wait to ask", band.state == "fight", band.state)


def test_who_they_let_by():
    space, fleet, band = setup()
    g.homestead.powered = False
    bring(space, band)
    fly(space, 1)
    check("nobody before your home has power", band.state == "")
    g.homestead.powered = True
    band.backer = "pallas"
    g.player.reputation["pallas"] = 30
    bring(space, band)
    fly(space, 1)
    check("nor a friend of whoever backs them", band.state == "done" and ore(space) == 20, band.state)
    space, fleet, band = setup()
    x, y = g.nav.space_position("ceres")
    space.ship_pos = [x + 200, y]
    bring(space, band, 200)
    fly(space, 1)
    check("nor anybody beside a port", band.state == "")


def test_patrols_fight_them():
    space, fleet, band = setup()
    space.ship_pos = [10 ** 6, 10 ** 6]
    pirate = band.ships()[0]
    cutter = [ship for ship in fleet.ships if ship.kind == "cutter"][0]
    fly(space, .1)
    fought = False
    for _ in range(5):                       # It may get away before a shot hits
        pirate.pos = (cutter.pos[0] + 300, cutter.pos[1])
        fought = fought or fly(space, 3, until=lambda: cutter.target is pirate and pirate.target is cutter)
    check("a cutter goes for a pirate, and it shoots back", fought, (cutter.target, pirate.target))
    check("none of it is your doing", not any(g.player.reputation.values()), g.player.reputation)


ROUTES = [["mars", "ceres"], ["psyche", "ceres"], ["psyche", "pallas"]]


def choices(reports, now=1000):
    """How often the captain picks each route, given these reports."""
    import random
    band = g.space_travel.fleet.pirates
    pick, count = random.Random(1), {}
    for _ in range(600):
        orders = kriegsspiel.pirate_captain(reports, ROUTES, now, band.rules, pick)
        name = "-".join(orders.get("route", [orders["do"]]))
        count[name] = count.get(name, 0) + 1
    return count


def test_the_captain_knows_only_reports():
    setup()
    usual = choices([])
    check("with no word, any route will do", len(usual) == 3 and min(usual.values()) > 100, usual)
    prey = choices([{"what": "prey", "where": ["ceres", "psyche"], "seen": 1000, "arrives": 1000}])
    check("a sighting draws them to its route", prey["psyche-ceres"] > usual["psyche-ceres"] * 1.5, prey)
    old = choices([{"what": "prey", "where": ["ceres", "psyche"], "seen": 300, "arrives": 300}])
    check("an old one hardly does", old["psyche-ceres"] < usual["psyche-ceres"] * 1.3, old)
    wary = choices([{"what": "patrol", "where": ["ceres", "mars"], "seen": 1000, "arrives": 1000}])
    check("patrols keep them away", wary.get("mars-ceres", 0) < usual["mars-ceres"] / 2, wary)
    check("a lost ship keeps them all home", choices([{"what": "lost", "where": ["ceres", "mars"], "seen": 900, "arrives": 950}]) == {"lie_low": 600})


def test_reports_take_time():
    side = kriegsspiel.Side()
    side.tell("prey", ["ceres"], 100, 45)
    check("the captain hasn't heard yet", side.known(120) == [])
    check("and then has", len(side.known(146)) == 1)
    side.tell("patrol", ["ceres", "mars"], 100)
    side.tell("patrol", ["mars", "ceres"], 130)
    seen = [report for report in side.known(130) if report["what"] == "patrol"]
    check("the same thing twice is one report, brought up to date", len(seen) == 1 and seen[0]["seen"] == 130, seen)


def test_somebody_in_port_talks():
    space, fleet, band = setup(ore=30)
    for ship in band.ships():
        ship.pos = (10 ** 7, 10 ** 7)
    band.umpire.pirates.reports = []
    band.docked("ceres", g.nav)
    reports = band.umpire.pirates.reports
    check("come into port with a full hold and word gets out", [r["where"] for r in reports] == [["ceres"]], reports)
    check("but it takes a while", band.umpire.pirates.known(g.nav.clock) == [])
    waits = [kriegsspiel.pirate_captain(reports, [["mars", "ceres"]], g.nav.clock + 50, band.rules, fleet.pick)["along"] for _ in range(5)]
    check("they wait just outside", set(waits) == {round(1 - band.rules["outside_port"], 2)}, waits)
    band.umpire.pirates.reports = []
    space.asteroid_field.collected_resources.clear()
    band.docked("ceres", g.nav)
    check("an empty one is nobody's business", band.umpire.pirates.reports == [])


def test_the_war_goes_on_without_you():
    space, fleet, band = setup()
    raids = losses = 0
    for _ in range(60):
        band.load(None)
        fly(space, .1)
        g.nav.update(kriegsspiel.TURN_SECONDS * 5)          # A day and a bit on foot
        fly(space, .1)
        raids += band.umpire.warning(g.nav.clock) is not None
        losses += len(band.flying()) < 2
    check("raids happen while you're on foot", 5 < raids < 60, raids)
    check("and pirates get caught", 2 < losses < 60, losses)
    band.umpire.raided(["mars", "ceres"], g.nav.clock)
    band.launched("ceres_port", g.nav)
    check("traffic control warns you as you launch", "Mars and Ceres" in fleet.notice[0], fleet.notice)
    g.nav.update(10 ** 5)
    fly(space, .1)
    check("a very long time on foot is no trouble", band.umpire.next_turn > g.nav.clock)


def test_saved():
    space, fleet, band = setup()
    band.backer = "mars"
    band.ships()[0].hold = {"iron": 4}
    band.ships()[1].alive = False
    band.umpire.pirates.tell("patrol", ["mars", "ceres"], g.nav.clock)
    fly(space, .1)
    before = json.loads(json.dumps(band.save()))
    quiet(g.enter_ship_cabin)
    quiet(g.save_system.save_game, "pirates")
    band.load(None)
    quiet(g.save_system.load_game, "pirates.json")
    check("what they know and what they took is saved", g.space_travel.fleet.pirates.save() == before)


def test_what_vr_sees():
    space, fleet, band = setup()
    bring(space, band)
    fly(space, .1)
    state = space.space_view_state()
    check("it's still plain data", json.loads(json.dumps(state)) == state)
    pirates = [ship for ship in state["ships"] if ship["kind"] == "pirate"]
    check("the pirates are there, and after you", len(pirates) == 2 and all(ship["after_you"] for ship in pirates))
    check("with what they said beside one of them", any(words[0] == band.words["demand"] for words in state["words"]))


def test_a_patrol_says_when_one_runs():
    for kind, faction in (("cutter", "mars"), ("yacht", "earth")):
        space, fleet, band = setup()
        bring(space, band, distance=900)
        ship, patrol = band.ships()[0], next(ship for ship in fleet.ships if ship.kind == kind)
        band.ships()[1].alive = False
        patrol.pos, patrol.placed = (ship.pos[0] + 200, ship.pos[1] - 100), True
        ship.take_hit(1, patrol)
        fly(space, .1)
        check("in a fight, nobody says a thing", fleet.notice is None or fleet.notice[0] != band.words["running"][faction], fleet.notice)
        ship.hull = ship.stats["hull"] * .4
        fly(space, .2)
        check("beaten, it runs", ship.fleeing)
        check("and the patrol says so", fleet.notice and fleet.notice[0] == band.words["running"][faction], fleet.notice)
        fleet.notice = None
        fly(space, 1)
        check("once", fleet.notice is None, fleet.notice)


def test_a_battered_ship_gets_the_same_two_offers():
    space, fleet, band = setup(ore=20)
    space.ship.hull_strength = space.ship.max_hull * .2
    bring(space, band)
    fly(space, .1, (0, -3.5))
    check("half your ore first, however battered you are", band.state == "demand")
    check("refused, they fight", fly(space, 7, (0, -3.5), until=lambda: band.state == "fight"))
    hull = space.ship.hull_strength
    check("and ask again once they've hurt you", fly(space, 10, (0, -3.5), until=lambda: band.state == "last") and space.ship.hull_strength < hull)
    check("while you can still say yes", space.ship.hull_strength > 0)


def test_without_power_at_home_they_leave_you_alone():
    space, fleet, band = setup(ore=20)
    space.ship.hull_strength = space.ship.max_hull * .2
    g.homestead.powered = False
    bring(space, band)
    fly(space, 20, (0, -1))
    g.homestead.powered = True
    check("not a word, not a shot", band.state == "" and space.ship.hull_strength == space.ship.max_hull * .2)
