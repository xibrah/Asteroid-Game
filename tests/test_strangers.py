"""Before you have a home: the township's people are there from your first visit, but strangers, and the shops are open."""
import json

from driver import *
import dying as dying_rules
import gun_rules
import test_chapter_four as chapter_four
from residents import DAY_SECONDS, HOW_MANY

SHOPS = ("township_store", "township_bar", "mining_office", "gun_shop")


def first_visit():
    """Chapter one, with the wreck still in pieces."""
    new_game()
    read()
    go_to("psyche_township")
    at_hour(12)     # Every counter in town is open


def names():
    return {person["name"] for person in g.residents.people}


def walker(worker=None):
    return next(one for one in g.residents.walkers if one.resident.get("worker") == worker and not one.inside)


def start_talking(person):
    person.spot = person.rect.center = (200, 800)
    g.player.rect.center = (200, 800)
    key(pygame.K_e)
    check("they answer", g.game_state == S.DIALOGUE)
    return g.dialogue_manager.active_dialogue


def test_there_but_strangers():
    first_visit()
    goal, banner = g.awakening.goal(), g.quest_log.banner()
    check("everybody is in town", len(g.residents.walkers) == HOW_MANY + len(g.residents.shifts["workers"]))
    for one in g.residents.walkers:
        check("no names", one.name not in names() and one.shown_name not in names(), one.name)
    check("neighbours are strangers", walker().shown_name == "Stranger")
    g.player.inventory.add_item(g.shops.make_item("drink_martian_ale"))
    for _ in range(3):
        node = start_talking(walker())
        check("a stranger's line", any(node.text in nature["stranger"] for nature in g.residents.lists["natures"].values()), node.text)
        check("no gifts, only goodbye", len(node.responses) == 1)
        check("no name while you talk", g.dialogue_manager.current_npc.name == "Stranger")
        answer_all(last)
    check("nobody counts as met", g.residents.met() == 0 and g.player.reputation["psyche_township"] == 0)
    check("the story hasn't moved", (g.awakening.goal(), g.quest_log.banner()) == (goal, banner))
    lines = [line for nature in g.residents.lists["natures"].values() for line in nature["stranger"]]
    check("no line gives a name away", not any(name in line.replace(",", "").split() for line in lines for name in names()))


def test_they_become_neighbours():
    first_visit()
    before = json.loads(json.dumps(g.residents.people))
    quiet(g.save_system.save_game, "strangers")
    new_game()
    load("strangers.json")
    check("the same strangers after loading", g.residents.people == before and walker().shown_name == "Stranger")
    g.homestead.carved = [(1, 1), (2, 1)]
    chapter_four.finish_home()
    read()
    check("and the same people as neighbours", g.residents.people == before and walker().shown_name == "Neighbour")
    check("nobody has been met yet", g.residents.met() == 0)
    one = walker()
    node = start_talking(one)
    check("now they say who they are", one.resident["name"] in node.text and one.shown_name == one.resident["name"])
    check("and it counts", g.residents.met() == 1 and g.player.reputation["psyche_township"] == 2)
    answer_all(last)


def test_games_differ():
    towns = []
    for began in ("one", "two", "one"):
        new_game()
        g.save_system.began = began
        go_to("psyche_township")
        towns.append(json.dumps(g.residents.people))
    check("each game has its own people", towns[0] == towns[2] != towns[1])


def test_older_saves():
    """Saves from chapters one to three, from before anybody was there."""
    first_visit()
    g.homestead.claimed, g.homestead.carved = True, [(4, 2), (3, 2)]
    data = g.save_system.create_save_data()
    del data["residents"]
    found = []
    for _ in range(2):
        new_game()
        g.save_system.apply_save_data(json.loads(json.dumps(data)))
        check("strangers turn up", len(g.residents.walkers) == HOW_MANY + len(g.residents.shifts["workers"])
              and walker().shown_name == "Stranger" and not g.homestead.powered)
        found.append([person["name"] for person in g.residents.people])
    check("the same ones each time", found[0] == found[1])


def test_shops():
    first_visit()
    for shop in SHOPS:
        check(f"{shop} is open", g.buildings.is_open(shop))
    check("your home isn't", not g.buildings.is_open("home"))
    g.player.credits = 200
    check("into the store", chapter_four.enter("township_store"))
    check("the storekeeper has no name yet", [person.name for person in g.npcs] == ["Storekeeper"])
    check("they serve you", talk("Storekeeper") and g.residents.shifts["stranger"] in g.dialogue_manager.active_dialogue.text)
    answer_all(last)
    chapter_four.shop("township_ration_pack")
    check("a ration pack", chapter_four.has("township_ration_pack") == 1 and g.player.credits == 125)
    key(pygame.K_TAB)
    check("the furniture page waits for a home", g.home.buy(npc("Storekeeper"), g.home.catalogue()[0]) == g.home.words["no_home"])
    key(pygame.K_ESCAPE)
    check("still in chapter one", g.quest_log.current()["id"] == "awakening")


def test_job():
    first_visit()
    chapter_four.enter("mining_office")
    talk("Mining coordinator")
    words = g.shops.words["jobs"]
    text = g.dialogue_manager.active_dialogue.text
    check("they don't know your home", words["first_stranger"] in text and words["first"] not in text)
    answer_all(first)
    check("a job", g.jobs.job and g.residents.met() == 0 and g.player.reputation["psyche_township"] == 0)
    g.collected_resources[g.jobs.job["ore"]] = g.jobs.job["amount"]
    before, pay = g.player.credits, g.jobs.job["pay"]
    talk("Mining coordinator")
    answer_all(first)
    check("paid", g.player.credits == before + pay)


def test_a_night_at_the_bar():
    first_visit()
    chapter_four.enter("township_bar")
    walk_to(npc("Bartender").rect.center, 20)
    g.player.credits, g.awakening.battery = 75, 12
    chapter_four.shop("room_standard")
    read()
    check("slept", g.awakening.battery > 99 and g.player.credits == 0)
    new_game()
    check("and it loads", load("inn.json") and g.current_level["name"] == "township_bar" and not g.awakening.ship_flies())


def test_out_of_the_way():
    """Nobody ever stands on your plot, in front of it, or nearer than Leo when you're with Leo."""
    first_visit()
    leo, plot = g.residents.tile(npc("Leo").rect.center), {g.residents.tile(piece.rect.center) for piece in g.homestead.plot}
    door = g.residents.tile(door_step())
    g.homestead.carved = [g.homestead.spot(piece) for piece in g.homestead.plot if piece.tile_type in "kl"]     # Wide open
    quiet(g.load_location, "psyche_township")
    check("there's a plot", plot)
    g.player.rect.center = (100, 100)
    for _ in range(int(DAY_SECONDS * 5)):
        g.nav.update(.2)
        g.residents.update(.2)
        for one in g.residents.walkers:
            here = g.residents.tile(one.spot)
            if not one.inside:
                check("clear of the plot and Leo", here not in plot and here != door and math.dist(here, leo) > 2, (one.name, here))


def test_the_law_in_chapter_one():
    dying_rules.WAIT = 0
    first_visit()
    began = g.save_system.began = "the law in chapter one"
    g.gun_rules.step = "held"
    for _ in range(4):
        g.gun_rules.update(gun_rules.STRIKE + .1)
    check("#27 ends it", g.awakening.dying.dead)
    read()
    check("with no save, you get up again, and it's over", not g.awakening.dying.dead and g.player.health == g.player.max_health
          and g.gun_rules.step == "" and g.current_level["name"] == "psyche_township")
    g.save_system.safe_from = 0
    g.player.credits = 42
    quiet(g.save_system.save_game, "law")
    g.player.credits = 7
    g.awakening.dying.hurt(1000, "unit_27")
    read()
    check("with one, you're back in it", g.player.credits == 42 and g.save_system.began == began and not g.awakening.ship_flies()
          and walker().shown_name == "Stranger")
