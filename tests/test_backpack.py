"""The backpack: spare batteries for a long walk."""
from driver import *
from awakening import LOW_BATTERY


def with_backpack(credits=1000):
    working_ship()
    read()
    g.player.credits = credits
    g.player.inventory.add_item(g.shops.make_item("backpack"))
    g.awakening.battery, g.awakening.spare = 100, 100


def test_buying_it():
    working_ship()
    g.player.credits = 200
    leo = npc("Leo")
    row = next(row for row in g.shops.goods(leo) if row["id"] == "backpack")
    check("no spares without one", g.awakening.spare == 0 and g.awakening.spare_room() == 0)
    g.shops.buy(leo, row)
    check("it costs 150, and comes charged", g.player.credits == 50 and g.awakening.spare == 100, g.awakening.spare)
    check("one is enough", next(row for row in g.shops.goods(leo) if row["id"] == "backpack")["owned"])
    keeper = next(one for one in json_npcs() if one["id"] == "storekeeper")
    check("the store has it too", "backpack" in keeper["shop_inventory"])


def json_npcs():
    import json
    with open("assets/dialogues/npcs.json", encoding="utf-8") as file:
        return json.load(file)["npcs"]


def test_swapping():
    with_backpack()
    a = g.awakening
    a.battery = LOW_BATTERY + .01
    quiet(frames, 60)
    check("one goes in", 64 < a.battery < 66 and a.spare == 50, (a.battery, a.spare))
    check("and it says so", "50%" in a.notice, a.notice)
    a.battery = LOW_BATTERY
    quiet(frames, 1)
    check("then the other", a.battery > 60 and a.spare == 0 and "last" in a.notice, (a.battery, a.notice))
    a.battery = LOW_BATTERY
    quiet(frames, 1)
    check("then you're on your own", a.battery <= LOW_BATTERY)


def test_there_and_back():
    """From the township's headgear to the old crash site, a few veins, and back."""
    with_backpack()
    quiet(g.travel_to_location, "old_crash_site")
    a, (x, z) = g.awakening, g.surface.you()
    door = next(door for door in g.surface.doors() if door["to"] == "psyche_township")
    metres = math.dist((x, z), (door["x"], door["z"]))
    a.battery, a.spare = 100, 100
    used = 2 * (metres / 6 + metres / 3.6 / 30)
    check("a battery of your own isn't enough", used > 100, used)
    check("with the backpack it is, with some to dig on", used + 10 < 200, used)


def test_charging():
    with_backpack()
    a = g.awakening
    a.battery, a.spare = 60, 10
    a.charge(1)
    check("you first, then the backpack", a.battery == 100 and a.spare == 100 and g.player.credits == 1000 - 130, (a.battery, a.spare, g.player.credits))
    a.charge(1)
    check("then it's full", a.notice == "Battery full.", a.notice)
    a.battery, a.spare, g.player.credits = 60, 10, 50
    a.charge(1)
    check("as much as you can afford", a.battery == 100 and a.spare == 20 and g.player.credits == 0, (a.battery, a.spare))


def test_saves():
    with_backpack()
    g.awakening.spare = 70
    quiet(g.save_system.save_game, "backpack")
    new_game()
    check("a new game has none", g.awakening.spare == 0)
    load("backpack.json")
    check("a save keeps it", g.awakening.spare == 70 and g.player.inventory.has_item("backpack"))
    data = g.awakening.save()
    del data["spare"]
    g.awakening.load(data)
    check("an older save has none", g.awakening.spare == 0)
