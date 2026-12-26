"""Shooting outside the gun shop's range: what comes of it at home, in the ship and in the towns."""
import json
import random
import time

from driver import *
import dying as dying_rules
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
    check("asked kindly first", not g.gun_rules.stopped and "Put it away" in g.awakening.notice and "-2 Psyche" in g.awakening.notice, g.awakening.notice)
    fire("leo")
    fire("leo")
    check("hitting somebody costs more", points() == before - 7, points() - before)
    check("they're still there", any(npc.id == "leo" for npc in g.npcs))
    line = talk("leo")
    check("Leo has his own line", line.startswith("Easy. Some of us"), line)
    line = talk("stella_vega")
    check("others heard it", any(line.startswith(words) for words in g.gun_rules.words["remember"]), line)
    check("other robots log it", g.gun_rules.line("rocket_mop", {"hit": False, "at": "psyche_township", "day": 0}) == "Discharge recorded.")
    line = talk("gus")
    check("and so does Gus", line.startswith("Guns belong in the foundry."), line)
    check("they say it once", line.count(line.split(".")[0]) == 1 and talk("gus") == line)
    later()
    fire()
    check("no safety on Psyche", not g.gun_rules.stopped and not g.gun_rules.tell()["stopped"])
    quiet(g.save_system.save_game, "guns_out")
    chapter_four.settled()
    check("a new game has forgotten it", not g.gun_rules.seen)
    quiet(g.save_system.load_game, "guns_out.json")
    check("a saved one hasn't", g.gun_rules.seen["leo"]["hit"])
    g.nav.clock += gun_rules.DAY_SECONDS * gun_rules.REMEMBER_DAYS
    go("psyche_township")
    line = talk("gus")
    check("they get over it", not line.startswith("Guns belong"), line)


def step(seconds=0):
    """Time goes by, a bit at a time, and the step it has got to."""
    for _ in range(int(seconds * 10)):
        g.gun_rules.update(.1)
    return g.gun_rules.step


def in_trouble(place="psyche_township", last="held"):
    """Shoot until it has gone as far as this."""
    chapter_four.settled()
    go(place)
    g.player.health = g.player.max_health
    fire()
    step(gun_rules.PATIENT + 1)
    fire()
    if last == "coming":
        return
    g.gun_rules.answer({"law": "here"})
    step(gun_rules.HEARD + 1)
    if last == "warned":
        return
    fire()
    g.gun_rules.answer({"law": "here"})


def test_27():
    chapter_four.settled()
    go("psyche_township")
    rules, words = g.gun_rules, g.gun_rules.words
    spot = next(npc for npc in g.npcs if npc.id == "robot_27").rect.topleft
    fire(shots=5)
    fire(shots=5)
    check("a burst is one shot", step() == "asked")
    check("#27 says nothing yet", not talk("robot_27").startswith("Unit 27 remembers"))
    step(gun_rules.PATIENT + 1)
    fire()
    check("then #27 comes", step() == "coming" and rules.tell()["law"]["id"] == "robot_27")
    rules.answer({"law": "here"})
    check("and warns you", step() == "warned" and g.awakening.notice == words["warning"])
    fire()
    check("you get to hear it first", step() == "warned")
    check("#27 remembers", talk("robot_27").startswith(words["warned"]))
    check("putting it away is enough", rules.answer({"law": "holstered"}) and step(30) == "home" and g.player.health == g.player.max_health)
    fire()
    check("there's only one warning", step() == "force" and g.awakening.notice == words["force"])
    rules.answer({"law": "here"})
    check("it hurts", step(gun_rules.STRIKE + .2) == "held" and 0 < g.player.health < g.player.max_health)
    check("no saving now", g.save_system.in_danger())
    rules.answer({"law": "holstered"})
    left = g.player.health
    check("letting go ends it", step(10) == "home" and g.player.health == left and g.awakening.notice == words["let_go"])
    step(gun_rules.STANDS)
    check("and it's forgotten in the end", step() == "")
    check("#27 never left", next(npc for npc in g.npcs if npc.id == "robot_27").rect.topleft == spot)
    for _ in range(100):
        g.awakening.dying.update(1)
    check("you mend by yourself", g.player.health == g.player.max_health)

    in_trouble(last="coming")
    check("the warning comes even if #27 can't", step(gun_rules.COMING + .2) == "warned")
    in_trouble(last="coming")
    go("township_store")
    check("a door doesn't save you", step() == "coming")
    go("home")
    check("leaving does", step() == "" and g.gun_rules.tell()["law"] is None)
    check("nonsense", not g.gun_rules.answer({"law": "x"}) and not g.gun_rules.answer({"law": "holstered"}))
    in_trouble("high_bay")
    check("at the Shipyard as well", step() == "held")


def test_only_27():
    chapter_four.settled()
    for name, place in g.gun_rules.places.items():
        psyche = place.get("runs") == "psyche_township" or name in ("shipyard_station", "high_bay", "flight_deck")
        check(f"{name}: #27 on Psyche, nobody anywhere else", place.get("law") == ("robot_27" if psyche else None))
    go("psyche_township")
    g.homestead.powered = False
    fire()
    step(gun_rules.PATIENT + 1)
    fire()
    check("not while the story needs #27", step() == "" and g.gun_rules.tell()["law"] is None)
    g.homestead.powered = True


def test_dying():
    in_trouble()
    g.player.credits = 321
    quiet(g.save_system.save_game, "older")
    g.gun_rules.step = ""
    g.save_system.safe_from = 0
    g.player.credits = 654
    g.player.health = 80
    quiet(g.save_system.save_game, "newer")
    g.player.credits = 1
    g.gun_rules.step = "held"
    for _ in range(4):
        step(gun_rules.STRIKE + .1)
    dying = g.awakening.dying
    check("that was the end of you", dying.dead and g.player.health == 0)
    check("one page, by #27", len(g.awakening.story) == 1 and "Terminated by Unit 27." in g.awakening.story[0], g.awakening.story)
    quiet(g.awakening.next_page)
    check("the page stays a moment", dying.dead and g.awakening.story)
    dying_rules.WAIT = 0
    check("no saving", g.save_system.in_danger())
    check("nothing more can happen", dying.hurt(50) and g.player.health == 0)
    quiet(g.awakening.next_page)
    check("back in the newest save", g.player.credits == 654 and g.player.health == 80 and not dying.dead, (g.player.credits, g.player.health))
    check("with nobody after you", step() == "" and not g.awakening.story)
    check("a little isn't the end", not dying.hurt(10) and g.player.health == 70)
    dying.words["causes"]["dynamite"] = {"robots": 3}
    check("some things are worse for robots", not dying.hurt(10, "dynamite") and g.player.health == 40)
    check("anything else can do it", dying.hurt(10 ** 6, "a rock") and dying.words["anything"] in g.awakening.story[0])
    quiet(g.awakening.next_page)
    folder = g.save_system.save_folder
    for file in os.listdir(folder):
        os.remove(os.path.join(folder, file))
    dying.hurt(10 ** 6)
    quiet(g.awakening.next_page)
    check("without a save you get up again", g.player.health == g.player.max_health and not dying.dead)

    saves = g.save_system
    saves.safe_from, saves.began = 0, "this game"
    g.player.credits = 11
    quiet(saves.save_game, "mine")
    g.player.credits, g.player.health = 22, 1
    saves.danger()
    quiet(saves.save_game, "made in danger")
    saves.safe_from, saves.began = 0, "another game"
    g.player.credits = 33
    quiet(saves.save_game, "another game")
    saves.began = "this game"
    for age, file in enumerate(("another game", "made in danger", "mine")):
        os.utime(os.path.join(folder, file + ".json"), (time.time() - age * 60,) * 2)
    dying.hurt(10 ** 6)
    quiet(g.awakening.next_page)
    check("back in this game, before the danger", g.player.credits == 11 and g.player.health > 0, g.player.credits)
    check("and you can save again", not saves.in_danger())
    saves.began = None


def test_no_saving_while_27_is_after_you():
    chapter_four.settled()
    go("psyche_township")
    fire()
    g.save_system.safe_from = 0
    g.gun_rules.update(.1)
    check("asked kindly: save if you like", not g.save_system.in_danger())
    for last in ("coming", "warned", "force", "held"):
        in_trouble(last=last)
        g.save_system.safe_from = 0
        g.gun_rules.update(.1)
        check(f"{last}: no saving", g.save_system.in_danger())
    in_trouble(last="warned")
    g.gun_rules.answer({"law": "holstered"})
    g.save_system.safe_from = 0
    g.gun_rules.update(.1)
    check("put away: save again", g.gun_rules.step == "home" and not g.save_system.in_danger())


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
