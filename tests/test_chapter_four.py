"""Chapter four: the opening, the buildings, shops, rooms, gifts, jobs, neighbours and faction points."""
import json
import os

from driver import *
from residents import DAY_SECONDS, HOW_MANY, TILE as SIZE

BUILDINGS = ("township_store", "township_bar", "mining_office")     # home is in test_home.py


def finish_home():
    home = g.homestead
    home.claimed = home.carving_done = home.door = home.powered = True
    flags().update({"gus_offered_claim": True, "has_home": True})
    quiet(g.begin_chapter_four)


def settled():
    """Chapter three is over: the home has power."""
    chapter_three()
    finish_home()
    go_to("psyche_township")
    at_hour(12)     # Every counter in town is open


def enter(building):
    """Walk to the entrance from wherever you are in town, and press E."""
    place = g.buildings.buildings[building]
    target = min((tile for tile in tiles("a") if [tile.rect.x // SIZE, tile.rect.y // SIZE] in g.buildings.entrance(building)),
                 key=lambda tile: math.dist(tile.rect.center, g.player.rect.center))
    x, y = target.rect.center
    reached = walk_to((x + (SIZE if x < 100 else -SIZE), y), 10)
    key(pygame.K_e)
    return reached and g.current_level["name"] == building


def go_out():
    go("exit")
    key(pygame.K_e)
    return g.current_level["name"] == "psyche_township"


def shop(item_id):
    """Buy one thing from the goods page."""
    if g.game_state != S.MERCHANT:
        key(pygame.K_t)
    rows = [row["id"] for row in g.merchant_system.get_visible_items(g)]
    for _ in range(len(rows)):
        key(pygame.K_UP, 0)
    for _ in range(rows.index(item_id)):
        key(pygame.K_DOWN, 0)
    key(pygame.K_RETURN)


def has(item_id):
    return sum(item.quantity for item in g.player.inventory.items if item.id == item_id)


def points():
    return g.player.reputation["psyche_township"]


def opens():
    """The unticked threads of chapter four."""
    quest = [quest for quest in g.quest_log.visible() if quest["id"] == "settling_in"][0]
    return {step["id"] for step in quest["steps"] if not g.quest_log.step_done(step["id"])}


def pick(words):
    """An answer picker for answer_all: the answer with these words, or goodbye."""
    def choose(node):
        for i, (text, _) in enumerate(node.responses):
            if any(word in text for word in words):
                return i
        return last(node)
    return choose


def everybody():
    """Neighbours, and the people who work the counters."""
    return HOW_MANY + len(g.residents.shifts["workers"])


def out_and_about():
    """Everybody in town who isn't inside at work."""
    return [walker for walker in g.residents.walkers if not walker.inside]


def test_opening():
    chapter_three()
    check("nobody new yet", not g.residents.walkers)
    check("the buildings are shut", not enter("township_store") and g.current_level["name"] == "psyche_township"
          and "Not open yet" in g.buildings.prompt())
    finish_home()
    check("the chapter starts", "CHAPTER FOUR" in g.awakening.story[-1])
    read()
    check("no goal and no banner", g.awakening.goal() == "" and g.quest_log.current() is None)
    check("the log opens on it", g.quest_log.selected()["id"] == "settling_in" and len(opens()) == 7)
    check("the neighbours are here at once", len(g.residents.walkers) == everybody())
    key(pygame.K_q)
    key(pygame.K_4)
    quiet(frames, 2)
    key(pygame.K_q)


def test_finished_chapter_three_save():
    """A real save, made before there was a chapter four."""
    new_game()
    check("it loads", load("finished_chapter_three.json") and g.homestead.powered)
    check("into chapter four", "CHAPTER FOUR" in g.awakening.story[-1] and len(g.residents.walkers) == everybody()
          and len([walker for walker in g.npcs if hasattr(walker, "resident")]) == len(out_and_about()))
    read()
    check("no goal", g.awakening.goal() == "" and g.quest_log.selected()["id"] == "settling_in")
    names = [person["name"] for person in g.residents.people]
    new_game()
    load("finished_chapter_three.json")
    check("the same neighbours, even unsaved", names == [person["name"] for person in g.residents.people])
    read()
    quiet(g.save_system.save_game, "after")
    load("after.json")
    check("the opening is only shown once", not g.awakening.story and len(g.residents.walkers) == everybody())


def test_buildings():
    settled()
    docked = g.docked_location
    for building in BUILDINGS:
        check(f"walk into {building}", enter(building))
        person = [npc.name for npc in g.npcs]
        check("one person works there", len(person) == 1, person)
        walls = {(wall.rect.x // SIZE, wall.rect.y // SIZE) for wall in g.current_level["walls"]}
        kinds = [{(tile.rect.x // SIZE, tile.rect.y // SIZE) for tile in group}
                 for group in (tiles("exit"), g.current_level["doors"])]
        for group in kinds:
            check("two tiles wide", all(any((x + dx, y + dy) in group for dx, dy in
                                            ((1, 0), (-1, 0), (0, 1), (0, -1))) for x, y in group))
        check("the person can be reached", talk(person[0]))
        answer_all(last)
        reachable = {(tile.rect.x // SIZE, tile.rect.y // SIZE) for tile in g.current_level["floor"]}
        spots = sorted(reachable)
        for spot in (spots[0], spots[-1], spots[len(spots) // 2]):
            check("nowhere is cut off", spot not in walls and walk_to((spot[0] * SIZE + 16, spot[1] * SIZE + 16)))
        check("and back out", go_out())
        quiet(g.load_location, "psyche_township")
        top_up()
        entrance = g.buildings.entrance(building)
        g.buildings.stand_outside(building)
        check("outside its own door", g.buildings.nearby() == building and
              min(math.dist(g.player.rect.center, (x * SIZE + 16, y * SIZE + 16)) for x, y in entrance) < 48)
        check("the ship hasn't moved", g.docked_location == docked)
    check("the store is ticked off", "visited_township_store" not in opens())
    check("they aren't places to travel to", not set(BUILDINGS) & set(quiet(g.get_available_destinations)))


def test_store():
    settled()
    enter("township_store")
    walk_to(npc("Lars").rect.center, 20)
    g.player.credits = 400
    shop("township_ration_pack")
    check("a ration pack", has("township_ration_pack") == 1 and g.player.credits == 325 and points() == 1)
    shop("township_ration_pack")
    check("another, but one point a day", has("township_ration_pack") == 2 and points() == 1)
    shop("mining_tool_basic")
    shop("mining_tool_basic")
    check("only one tool", has("mining_tool_basic") == 1 and g.player.credits == 130)
    shop("repair_kit")
    check("can't afford a repair kit", not has("repair_kit") and g.player.credits == 130)
    key(pygame.K_ESCAPE)
    quiet(g.save_system.save_game, "shopping")
    weight = g.player.inventory.weight
    for _ in range(2):
        load("shopping.json")
    check("items are saved, and don't get heavier", has("township_ration_pack") == 2
          and has("mining_tool_basic") == 1 and g.player.inventory.weight == weight)
    go_to("crash_site")
    go("i")
    key(pygame.K_e)
    check("the tool digs 1 more", g.collected_resources.get("iron") == 3, g.collected_resources)


def test_room_at_the_township_bar():
    settled()
    enter("township_bar")
    walk_to(npc("Jess").rect.center, 20)
    g.player.credits, g.awakening.battery, clock = 75, 12, g.nav.clock
    shop("room_standard")
    check("slept", g.awakening.battery > 99 and g.player.credits == 0 and g.nav.clock > clock + 60
          and g.game_state == S.OVERWORLD and "rented_room" not in opens())
    check("two pages", read() == 2)
    check("the save is its own file", os.path.exists(os.path.join(SAVES, "inn.json")))
    new_game()
    check("it loads where you slept", load("inn.json") and g.current_level["name"] == "township_bar"
          and g.awakening.battery > 99 and g.player.credits == 0)


def test_ruby():
    settled()
    go_to("rusty_rocket")
    check("Ruby talks", talk("Ruby"))
    check("about Zack", "Zack" in g.dialogue_manager.active_dialogue.text)
    answer_all(first)
    check("the side quest is in the log", "find_zack" in [quest["id"] for quest in g.quest_log.visible()]
          and g.quest_log.current() is None and "heard_about_zack" not in opens())
    g.player.credits = 200
    shop("drink_whiskey")
    key(pygame.K_ESCAPE)
    check("whiskey to carry, no points", has("drink_whiskey") == 1 and g.player.credits == 100 and points() == 0)
    talk("Ruby")
    check("Ruby is a robot and takes no gifts",
          not any("brought you" in text for text, _ in g.dialogue_manager.active_dialogue.responses))
    answer_all(last)
    g.collected_resources["iron"] = 2
    sell("iron")
    check("Ruby's other pages still work", "iron" not in g.collected_resources)


def test_gifts():
    settled()
    g.player.inventory.add_item(g.shops.make_item("drink_martian_ale", 2))
    g.player.inventory.add_item(g.shops.make_item("township_ration_pack"))
    give_ale = pick(["brought you", "Ale"])
    talk("Leo")
    answer_all(give_ale)
    leo = npc("Leo")
    check("Leo loves ale", g.gifts.friendship(leo) == 3 and has("drink_martian_ale") == 1 and points() == 2
          and "gave_gift" not in opens())
    talk("Leo")
    answer_all(give_ale)
    check("one gift a day", g.gifts.friendship(leo) == 3 and has("drink_martian_ale") == 1)
    g.nav.clock += DAY_SECONDS
    talk("Leo")
    answer_all(pick(["brought you", "Ration"]))
    check("a ration pack is all right too", g.gifts.friendship(leo) == 4 and points() == 3)
    quiet(g.save_system.save_game, "gifts")
    g.gifts.load(None)
    load("gifts.json")
    check("friendship is saved", g.gifts.friendship(npc("Leo")) == 4)


def test_jobs():
    settled()
    enter("mining_office")
    boss = "Bob"
    talk(boss)
    answer_all(first)
    job = g.jobs.job
    check("a job, and meeting them counts as meeting a neighbour", job and job["amount"] > 0 and points() == 2)
    g.collected_resources[job["ore"]] = job["amount"] - 1
    talk(boss)
    answer_all(first)
    check("not enough yet", g.jobs.job == job and "did_job" in opens())
    quiet(g.save_system.save_game, "job")
    load("job.json")
    check("the job is saved", g.jobs.job == job)
    g.collected_resources[job["ore"]] = job["amount"] + 1
    before = g.player.credits
    talk(boss)
    answer_all(first)
    check("paid", g.player.credits == before + job["pay"] and g.collected_resources[job["ore"]] == 1
          and points() == 5 and g.jobs.job is None and "did_job" not in opens())
    talk(boss)
    answer_all(first)
    check("one a day", g.jobs.job is None)
    g.nav.clock += DAY_SECONDS
    talk(boss)
    answer_all(first)
    check("another tomorrow", g.jobs.job is not None)


def test_neighbours():
    settled()
    people = json.loads(json.dumps(g.residents.people))
    check("different names", len({person["name"] for person in people}) == everybody() == len(people))
    for count, walker in enumerate(out_and_about(), 1):
        walker.spot = walker.rect.center = g.player.rect.center
        g.player.rect.center = (200, 800)
        walker.spot = walker.rect.center = (200, 800)
        key(pygame.K_e)
        check("says hello", g.game_state == S.DIALOGUE and walker.name in g.dialogue_manager.active_dialogue.text)
        answer_all(last)
        check("2 points the first time", points() == 2 * count)
        walker.spot = walker.rect.center = (1000, 100)
    check("not yet: some are at work", "met_neighbours" in opens())
    for walker in g.residents.walkers:
        if walker.inside:
            g.residents.conversation(walker)
    check("all met", "met_neighbours" not in opens() and points() == 2 * everybody())

    walker = g.residents.walkers[0]
    greetings = set()
    for _ in range(6):
        nature = g.residents.lists["natures"][walker.resident["nature"]]
        text = g.residents.conversation(walker).get_node("start").text
        greetings |= {kind for kind in ("again", "known", "friend") if text.startswith(nature[kind])}
    check("they warm to you", greetings == {"again", "known", "friend"}, greetings)

    met = json.loads(json.dumps(g.residents.people))
    quiet(g.save_system.save_game, "neighbours")
    new_game()
    load("neighbours.json")
    check("the same people after loading", g.residents.people == met
          and [w.name for w in g.residents.walkers] == [person["name"] for person in people])
    total = points()
    g.residents.conversation(g.residents.walkers[0])
    check("meeting them again gives nothing", points() == total)


def test_neighbours_walk_and_keep_clear():
    settled()
    g.player.rect.center = npc("Leo").rect.center     # Out of their way: they stop for you
    walls = {(wall.rect.x // SIZE, wall.rect.y // SIZE) for wall in g.current_level["walls"]}
    doors = {(door.rect.x // SIZE, door.rect.y // SIZE) for door in g.current_level["doors"]}
    ways = [tile.rect.center for kind in ("a", "exit", "z") for tile in tiles(kind)]
    for place, spots in g.residents.lists["places"].items():
        for x, y in spots:
            middle = (x * SIZE + 16, y * SIZE + 16)
            check(f"{place} {x},{y} is clear", (x, y) not in walls | doors and
                  min(math.dist(middle, way) for way in ways) > 48 and
                  min((math.dist((x, y), door) for door in doors), default=9) > 1)
    moved = set()
    for _ in range(int(DAY_SECONDS * 10)):
        g.nav.update(.1)
        g.residents.update(.1)
        for index, walker in enumerate(g.residents.walkers):
            spot = g.residents.tile(walker.spot)
            if spot in walls:
                check("never in a wall", False, (walker.name, spot))
            if walker.path:
                moved.add(index)
    check("everybody walks", len(moved) == everybody())
    g.residents.settle()
    g.nav.clock += DAY_SECONDS / 3
    for _ in range(600):
        g.residents.update(.1)
    stopped = [g.residents.tile(walker.spot) for walker in g.residents.walkers]
    check("everybody arrives, on their own tile",
          stopped == [g.residents.spot(i) for i in range(everybody())] and len(set(stopped)) == everybody(), stopped)


def test_faction_points():
    settled()
    g.collected_resources["iron"] = 3
    walk_to(npc("Leo").rect.center, 20)
    sell("iron")
    check("selling to Leo", points() == 1 and g.factions.message() == "+1 Psyche")
    g.collected_resources["copper"] = 3
    sell("copper")
    check("once a day", points() == 1)
    quiet(seconds, 4)
    check("the message goes away", g.factions.message() == "")
    others = {name: value for name, value in g.player.reputation.items() if name != "psyche_township"}
    check("nobody else noticed", not any(others.values()), others)
    for rule in g.factions.actions.values():
        check("a real faction", rule["faction"] in g.player.reputation)
