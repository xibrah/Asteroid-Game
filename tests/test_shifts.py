"""Shopkeepers are neighbours too: they work shifts behind their counters, and live in town the rest of the day."""
import json

from driver import *
from test_chapter_four import enter, everybody, out_and_about, pick, settled


def person(worker):
    return next(person for person in g.residents.people if person.get("worker") == worker)


def walker(worker):
    return next(walker for walker in g.residents.walkers if walker.resident.get("worker") == worker)


def behind_the_counter():
    return [npc for npc in g.npcs if npc is g.residents.counter]


def pass_time(hours, step=.25):
    """Let the clock run, with everybody walking."""
    for _ in range(int(hours * DAY / 24 / step)):
        g.nav.update(step)
        g.residents.update(step)


def test_the_counters():
    settled()
    check("everybody's in the save, workers too", len(g.residents.people) == everybody()
          and person("jess")["name"] == "Jess")
    check("the storekeeper is at work, not in town", walker("storekeeper").inside
          and walker("storekeeper") not in g.npcs)
    check("the night bartender is out and about", walker("night_bartender") in g.npcs)
    check("they don't sell in the street", not getattr(walker("night_bartender"), "shop_tabs", None))

    enter("township_store")
    keeper = behind_the_counter()
    check("the storekeeper is behind the counter", len(keeper) == 1 and keeper[0].name == "Lars"
          and keeper[0].shop_tabs and keeper[0].id == "storekeeper")
    talk("Lars")
    text = g.dialogue_manager.active_dialogue.text
    check("a neighbour's greeting, and a word about trading", "storekeeper" in text and "Press T" in text, text)
    answer_all(last)
    check("they told you their name", keeper[0].shown_name == "Lars" and person("storekeeper")["talks"] == 1)

    g.player.inventory.add_item(g.shops.make_item("drink_martian_ale", 1))
    talk("Lars")
    answer_all(pick(["brought you", "Ale"]))
    check("a gift at the counter", g.gifts.friendship(keeper[0]) == 3)

    at_hour(16.5)
    quiet(frames, 1)
    clerk = behind_the_counter()
    check("the evening clerk takes over", len(clerk) == 1 and clerk[0].name == person("store_clerk")["name"]
          and clerk[0].shown_name == "Evening clerk at the store")
    check("in the same place", clerk[0].rect.center == keeper[0].rect.center)
    check("the shop is the same shop", clerk[0].shop_inventory and clerk[0].id == "storekeeper")

    go("exit")
    key(pygame.K_e)
    off = walker("storekeeper")
    check("the storekeeper went home", off in g.npcs and not off.inside)
    check("and remembers your gift", g.gifts.friendship(off) == 3)
    g.residents.conversation(off)
    check("knows you", off.shown_name == "Lars")


def test_closed():
    settled()
    at_hour(3)
    enter("township_bar")
    check("nobody's behind the bar", not behind_the_counter())
    check("it says when it opens", g.awakening.prompt().startswith("Closed. Back at 10:00. It's 03:"), g.awakening.prompt())
    at_hour(10.1)
    quiet(frames, 1)
    check("Jess opens up", [npc.name for npc in behind_the_counter()] == ["Jess"] and g.awakening.prompt() == "")
    at_hour(20)
    quiet(frames, 1)
    check("the night bartender after six", [npc.name for npc in behind_the_counter()] == [person("night_bartender")["name"]])
    go("exit")
    key(pygame.K_e)
    at_hour(15)
    enter("mining_office")
    check("the mining office shuts at two", not behind_the_counter()
          and "Back at 06:00" in g.awakening.prompt())


def test_going_to_work():
    settled()
    at_hour(7)
    jess = walker("jess")
    check("Jess is about town before work", not jess.inside and jess in g.npcs)
    pass_time(3)
    check("then goes in to work, in time", jess.inside and jess not in g.npcs, g.residents.tile(jess.spot))
    pass_time(8.2)
    check("and comes out at six", not jess.inside and jess in g.npcs)
    check("nobody ever stands in a wall", all(g.residents.tile(w.spot) not in g.residents.walls for w in out_and_about()))


def test_saves():
    settled()
    quiet(g.save_system.save_game, "shifts")
    saved = json.load(open(os.path.join(SAVES, "shifts.json")))
    workers = {person.get("worker") for person in saved["residents"]} - {None}
    check("who works where is saved", workers == set(g.residents.shifts["workers"]))

    # A save from before shifts: five neighbours, and a gift for the bartender kept under the counter
    saved["residents"] = [person for person in saved["residents"] if not person.get("worker")]
    saved["gifts"] = {"friends": {"bartender": 4}, "last_day": {}}
    with open(os.path.join(SAVES, "old.json"), "w") as file:
        json.dump(saved, file)
    names = [person["name"] for person in saved["residents"]]
    new_game()
    load("old.json")
    people = g.residents.people
    check("old saves gain the workers", len(people) == everybody()
          and [person["name"] for person in people[:len(names)]] == names)
    check("the bartender's friendship is Jess's now", g.gifts.friends.get("resident:jess") == 4)

    # Max renames a placeholder: the save follows the file
    g.residents.shifts["workers"]["storekeeper"]["name"] = "Marta"
    g.residents.add_workers()
    check("a new name from shifts.json", person("storekeeper")["name"] == "Marta")
