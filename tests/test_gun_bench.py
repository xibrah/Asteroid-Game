"""The gun bench at home: loading your own rounds from ore, and fitting parts to your guns."""
import json

from driver import *
from home import STORE
from test_home import at_home, stand


def ready(*guns, ore=None):
    at_home()
    for gun in guns:
        g.player.inventory.add_item(g.shops.make_item(gun))
    g.collected_resources.clear()
    g.collected_resources.update(ore or {})
    g.home.placed.append({"id": "gun_bench", "x": 16, "y": 11, "flip": False})
    g.home.build_walls()
    return g.home.bench


def pick(bench, gun, words):
    bench.turn_to(gun)
    bench.choose([row["text"] for row in bench.rows()].index(words))
    return bench.message


def test_the_data():
    at_home()
    bench, guns = g.home.bench, g.gun_range.guns
    check("guns that take rounds exist", all(guns[gun].get("magazine") for gun in bench.takes_rounds))
    for mod in bench.mods.values():
        check(f"{mod['id']} fits its guns", all(name in guns[gun] for gun in mod["part"] for name in mod.get("times", {})))
    check("the store sells the bench", g.home.pieces["gun_bench"].get("sold_at", STORE) == STORE)


def test_the_screen():
    bench = ready("space_pistol", "scattergun", ore={"iron": 20, "copper": 20})
    stand(16, 12)
    check("the prompt", "gun bench" in g.awakening.prompt(), g.awakening.prompt())
    key(pygame.K_e)
    check("it opens", g.home.mode == "bench")
    key(pygame.K_RETURN)
    check("Enter loads a box", bench.rounds["space_pistol"] == {"heavy": 24} and g.collected_resources == {"iron": 16, "copper": 18}, g.collected_resources)
    key(pygame.K_RIGHT)
    key(pygame.K_DOWN)
    check("the next gun", bench.page() == "scattergun" and bench.index == 1)
    quiet(frames, 3)
    key(pygame.K_e)
    check("and it closes", g.home.mode is None)


def test_rounds():
    bench = ready("space_pistol", "mining_laser", ore={"iron": 3})
    check("too little ore", pick(bench, "space_pistol", "Heavy rounds") == bench.words["no_ore"] and not bench.tell()["rounds"].get("space_pistol"))
    check("and none of it is gone", g.collected_resources == {"iron": 3})
    g.home.ore.update(iron=5, copper=20)
    pick(bench, "space_pistol", "Heavy rounds")
    check("your locker pays the rest", not g.collected_resources and g.home.ore == {"iron": 4, "copper": 18}, g.home.ore)
    pick(bench, "space_pistol", "Bright rounds")
    check("the newest go first", bench.tell()["rounds"]["space_pistol"] == [["bright", 24], ["heavy", 24]])
    bench.turn_to("mining_laser")
    check("the laser takes none", [row["text"] for row in bench.rows()] == ["Cooling fins"])
    check("using one", bench.hear({"gun": "space_pistol", "load": "bright", "used": 1}) and bench.rounds["space_pistol"]["bright"] == 23)
    bench.hear({"gun": "space_pistol", "load": "bright", "used": 99})
    check("they run out", bench.tell()["rounds"]["space_pistol"] == [["heavy", 24]])
    for message in ({}, {"gun": "space_pistol", "load": "bright", "used": 1}, {"gun": [], "load": "heavy", "used": 1},
                    {"gun": "space_pistol", "load": "heavy", "used": -5}, {"gun": "space_pistol", "load": "heavy", "used": True}):
        check(f"nonsense: {message}", not bench.hear(message) and bench.rounds["space_pistol"]["heavy"] == 24)


def test_mods():
    bench = ready("space_pistol", "scattergun", "mining_laser", "sighted_rifle", ore={"iron": 60, "copper": 60})
    plain = json.dumps(g.gun_range.guns)
    pick(bench, "space_pistol", "Big magazine")
    pick(bench, "mining_laser", "Cooling fins")
    yours = g.gun_range.yours()["yours"]
    check("more rounds in it", yours["space_pistol"]["magazine"] == 18 and len(yours["space_pistol"]["parts"]) == 1)
    check("a cooler laser", yours["mining_laser"]["heats_in"] > g.gun_range.guns["mining_laser"]["heats_in"])
    check("the shop's guns stay as they were", json.dumps(g.gun_range.guns) == plain)
    plain_sees = g.gun_range.guns["sighted_rifle"]["scope"]["sees"]
    pick(bench, "sighted_rifle", "Long scope")
    scope = bench.spec("sighted_rifle")["scope"]
    check("a stronger scope, in the same place", scope["sees"] < plain_sees and scope["at"] == g.gun_range.guns["sighted_rifle"]["scope"]["at"])
    pick(bench, "space_pistol", "Small scope")
    check("a scope for the pistol", "scope" in bench.spec("space_pistol") and "scope" not in g.gun_range.guns["space_pistol"])
    pick(bench, "space_pistol", "Small scope")
    left = dict(g.collected_resources)
    pick(bench, "space_pistol", "Big magazine")
    check("off again", bench.spec("space_pistol")["magazine"] == 12 and "parts" not in bench.spec("space_pistol"))
    pick(bench, "space_pistol", "Big magazine")
    check("and on, for nothing", bench.spec("space_pistol")["magazine"] == 18 and g.collected_resources == left)
    chokes = []
    for gun in bench.yours():
        bench.turn_to(gun)
        chokes += [gun for row in bench.rows() if row["text"] == "Choke"]
    check("a choke only fits the Ruckus", chokes == ["scattergun"])
    json.dumps(g.gun_range.yours()), json.dumps(bench.tell())

    kept = json.loads(json.dumps(g.home.save()))
    g.home.load(None)
    check("an older save has nothing made", not bench.fitted and not bench.rounds)
    g.home.load(kept)
    check("saved and back", bench.spec("space_pistol")["magazine"] == 18)


def test_no_guns():
    bench = ready()
    check("nothing to work on", not bench.rows() and bench.about() == bench.words["no_guns"])
