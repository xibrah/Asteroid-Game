"""Shooting outside the gun shop's range: what comes of it at home, in the ship and in the towns."""
import json
import random

from driver import *
import gun_rules
import hull_patches
import test_chapter_four as chapter_four


def go(place):
    quiet(g.load_location, place)
    quiet(frames, 1)


def fire(*hit, shots=1):
    return g.gun_rules.hear({"shots": shots, "hit": list(hit)})


def points(faction="psyche_township"):
    return g.player.reputation[faction]


def later(seconds=gun_rules.QUIET_SECONDS + 1):
    g.gun_rules.update(seconds)


def talk(npc_id):
    npc = next(npc for npc in g.npcs if npc.id == npc_id)
    node = quiet(g.dialogue_manager.start_dialogue, npc, g.player)
    g.dialogue_manager.end_dialogue()
    return node.text


def test_every_place_has_a_rule():
    chapter_four.settled()
    places = {place["id"] for place in g.locations_data} - {"gun_shop", "ship_eva"}
    mapped = {name for name in places if os.path.exists(f"assets/maps/{name}.csv")} | {"psyche_surface", "ship_cabin"}
    check("every place with a map has a rule", mapped <= set(g.gun_rules.places), mapped - set(g.gun_rules.places))
    with open("assets/dialogues/npcs.json", encoding="utf-8") as file:
        home = {npc["id"]: (npc.get("position") or {}).get("location") for npc in json.load(file)["npcs"]}
    for name, place in g.gun_rules.places.items():
        check(f"{name}: a known rule", place["rule"] in ("free", "ship", "town"))
        check(f"{name}: its guard works there", "guard" not in place or home.get(place["guard"]) == name)
        if "runs" in place:
            check(f"{name}: it costs points", all(g.factions.actions[f"{what}:{place['runs']}"]["points"] < 0 for what in ("shots_fired", "shot_somebody")))


def test_free_places():
    chapter_four.settled()
    before = dict(g.player.reputation)
    for name in ("home", "old_crash_site"):
        go(name)
        check(f"{name}: shoot away", all(fire() for _ in range(20)) and not g.gun_rules.stopped)
    check("it costs nothing", g.player.reputation == before)


def test_the_ship():
    chapter_four.settled()
    go("ship_cabin")
    ship = g.space_travel.ship
    ship.hull_strength = ship.max_hull
    random.seed(1)
    old, gun_rules.THROUGH = gun_rules.THROUGH, 1
    fire()
    check("a stray shot costs some hull", ship.hull_strength < ship.max_hull)
    check("and leaves one patch", len(hull_patches.sync(ship, [(x, 0) for x in range(20)])) == 1)
    hull_patches.mend(ship, hull_patches.patches(ship)[0])
    check("which you can mend", ship.hull_strength == ship.max_hull)
    for _ in range(100):
        fire()
    check("you can't sink yourself", abs(ship.hull_strength - ship.max_hull * gun_rules.SOUND_HULL) < 1e-6, ship.hull_strength)
    ship.hull_strength = ship.max_hull * .1
    fire()
    check("a worse hull stays as it was", ship.hull_strength == ship.max_hull * .1)
    gun_rules.THROUGH = 0
    ship.hull_strength = ship.max_hull
    fire(shots=20)
    check("not every shot goes through", ship.hull_strength == ship.max_hull)
    gun_rules.THROUGH = old


def test_a_town():
    chapter_four.settled()
    go("psyche_township")
    before = points()
    fire()
    fire()
    check("shots close together count once", points() == before - 2, points() - before)
    check("a warning first", not g.gun_rules.stopped and "-2 Psyche" in g.awakening.notice, g.awakening.notice)
    fire("leo")
    fire("leo")
    check("hitting somebody costs more", points() == before - 7, points() - before)
    check("they're still there", any(npc.id == "leo" for npc in g.npcs))
    line = talk("leo")
    check("Leo has his own line", line.startswith("Easy. Some of us"), line)
    line = talk("stella_vega")
    check("others heard it", any(line.startswith(words) for words in g.gun_rules.words["remember"]), line)
    check("robots log it", talk("robot_27").startswith("Discharge recorded."))
    line = talk("gus")
    check("and so does Gus", line.startswith("Guns belong in the foundry."), line)
    check("they say it once", line.count(line.split(".")[0]) == 1 and talk("gus") == line)
    later()
    fire()
    check("in the end you're stopped", g.gun_rules.stopped and g.gun_rules.tell()["stopped"])
    after = points()
    check("and can't shoot", not fire() and points() == after)
    go("township_store")
    go("psyche_township")
    check("until you've been away", not g.gun_rules.stopped)
    quiet(g.save_system.save_game, "guns_out")
    chapter_four.settled()
    check("a new game has forgotten it", not g.gun_rules.seen)
    quiet(g.save_system.load_game, "guns_out.json")
    check("a saved one hasn't", g.gun_rules.seen["leo"]["hit"])
    g.nav.clock += gun_rules.DAY_SECONDS * gun_rules.REMEMBER_DAYS
    go("psyche_township")
    line = talk("gus")
    check("they get over it", not line.startswith("Guns belong"), line)


def test_who_says_what():
    chapter_four.settled()
    rules, words = g.gun_rules, g.gun_rules.words
    with open("assets/dialogues/npcs.json", encoding="utf-8") as file:
        known = {npc["id"] for npc in json.load(file)["npcs"]}
    check("everybody with a line exists", set(words["own"]) | set(words["robot_ids"]) <= known)
    for hit, lines in ((False, words["remember"]), (True, words["remember_hit"])):
        seen = lambda place: {"day": 0, "hit": hit, "at": place}
        for person in ("asul", "navy_acceptance_officer"):
            check(f"{person} has no line of their own", rules.line(person, seen("shipyard_station")) in lines)
        for person, home in (("volger", "pallas_wardenhouse"), ("ruby", "rusty_rocket")):
            check(f"{person} at home", rules.line(person, seen(home)) == words["own"][person]["line"])
            check(f"{person} anywhere else", rules.line(person, seen("ceres_port")) in lines)
        check("CV", rules.line("cv", seen("psyche_township")).startswith("I've photographed one war."))
        check("Davis", rules.line("commander_davis", seen("ceres_port")).startswith("Earth writes everything down."))
    go("shipyard_station")
    fire("asul")
    line = talk("asul")
    check("somebody shot remembers it", any(line.startswith(one) for one in words["remember_hit"]), line)


def test_other_towns():
    chapter_four.settled()
    for name, faction in (("ceres_port", "earth"), ("the_core_museum", "pallas")):
        go(name)
        before = points(faction)
        fire()
        check(f"{name}: {faction} minds", points(faction) == before - 2)
    go("rusty_rocket")
    before = dict(g.player.reputation)
    fire()
    fire(next(npc.id for npc in g.npcs))
    check("nobody's points at the Rocket", g.player.reputation == before)
    later()
    fire()
    check("but its bouncer stops you", g.gun_rules.stopped and "bouncer" in g.awakening.notice)


def test_nonsense():
    chapter_four.settled()
    go("psyche_township")
    for message in ({"shots": 0}, {"shots": -1}, {"shots": "3"}, {"shots": True}, {"shots": 10 ** 6}, {"shots": 1, "hit": "leo"}):
        check(f"{message} is dropped", not g.gun_rules.hear(message))
    check("somebody who isn't here isn't hit", fire("volger") and "volger" not in g.gun_rules.seen)
    go("gun_shop")
    check("the shop has its own rules", not fire() and not g.gun_rules.tell()["rule"])
