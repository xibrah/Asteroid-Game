"""The public record: CV and the neighbours tell you what really happened in your game, once it could have reached them."""
import json

from driver import check, g, launch, quiet
from dialogue_quest_system import DialogueTree
import test_chapter_four as chapter_four
from test_trade import hauling, umpire


def setup():
    chapter_four.settled()
    g.news.load(None)
    g.news.look = lambda now: None             # Only what each test puts there
    g.dialogue_manager.game_flags["cv_took_the_case"] = True
    return g.news


def teardown():
    vars(g.news).pop("look")


def cv():
    """Ask CV for the news, and read to the end. Returns what CV says."""
    quiet(g.load_location, "rusty_rocket")
    npc = next(npc for npc in g.npcs if npc.id == "cv")
    g.dialogue_manager.game_flags["ruby_asked"] = True
    quiet(g.dialogue_manager.start_dialogue, npc, g.player)
    said = []
    wanted = g.news.words["asking"]["cv"]["ask"]
    while g.dialogue_manager.active_dialogue:
        answers = [answer[0] for answer in g.dialogue_manager.active_dialogue.responses]
        if wanted not in answers:
            break
        quiet(g.dialogue_manager.choose_response, answers.index(wanted))
        said.append(g.dialogue_manager.active_dialogue.text)
        wanted = g.news.words["asking"]["cv"]["more"]
    g.dialogue_manager.active_dialogue = None
    return said


def test_cv_hears_it_late():
    news = setup()
    ship, haul = hauling({"charging_dock": 1, "bed": 1}, "luna", "psyche")
    g.trade.rob(haul, "pirates", g.nav.clock)
    check("the record has it", [report["what"] for report in news.reports] == ["robbed_pirates"], news.reports)
    check("CV hasn't heard yet", cv() == [news.words["asking"]["cv"]["none"]])
    quiet(g.nav.update, news.rules["hears_after"]["near"] + news.rules["tellers"]["cv"]["checks"])
    check("Ceres is far from there", cv() == [news.words["asking"]["cv"]["none"]])
    quiet(g.nav.update, news.rules["hears_after"]["far"])
    said = cv()
    check("then CV tells you who, where and what", len(said) == 1 and all(word in said[0].replace("Pirates", "pirates") for word in ("pirates", "an Earth freighter", "Luna", "Psyche", "bed, charging dock")), said)
    check("once", cv() == [news.words["asking"]["cv"]["none"]])
    teardown()


def test_most_important_first():
    news = setup()
    now = g.nav.clock
    news.tell("short", ["luna", "ceres"], now, goods=["locker"])
    news.tell("pirate_down", ["ceres", "mars"], now)
    news.tell("robbed_you", ["luna", "ceres"], now, goods=["toolbox"], ship="earth")
    news.tell("found", ["ceres"], now, goods=["toolbox"])
    quiet(g.nav.update, 300)
    said = cv()
    check("three at most", len(said) == 3, said)
    check("the biggest first", "didn't get a name" in said[0] and "patrol" in said[1] and "handed it in" in said[2], said)
    check("the rest next time", "storage locker" in cv()[0])
    teardown()


def test_old_news_is_forgotten():
    news = setup()
    news.tell("pirate_down", ["ceres", "mars"], g.nav.clock)
    quiet(g.nav.update, news.rules["keep_seconds"] + 1)
    check("after three days it isn't news", cv() == [news.words["asking"]["cv"]["none"]])
    teardown()


def test_neighbours_pass_it_on():
    news = setup()
    people = g.residents.people
    closest = g.residents.closest()
    others = [person for person in people if person is not closest and person["nature"] not in news.rules["sooner"]]
    check("somebody lives closest to you", closest in people and len(others) > 1)
    news.tell("robbed_pirates", ["mars", "ceres"], g.nav.clock, goods=["toolbox"], ship="mars")
    check("nobody knows at once", not any(news.gossip(person) for person in people))
    quiet(g.nav.update, news.rules["hears_after"]["far"] * news.rules["sooner"]["closest"] + 1)
    check("the one closest to you hears it first", news.gossip(closest) and not any(news.gossip(person) for person in others))
    check("and says it once", news.gossip(closest) is None)
    quiet(g.nav.update, news.rules["hears_after"]["far"])
    lines = [news.gossip(person) for person in others]
    check("then it gets round", all(lines), lines)
    check("without the details", not any(place in line for line in lines for place in ("Mars", "Ceres")), lines)
    walker = next(walker for walker in g.residents.walkers if walker.resident is others[0]) if g.residents.walkers else None
    if walker:
        news.tell("pirate_down", ["psyche", "mars"], g.nav.clock - 100)
        others[0]["talks"] = max(1, others[0]["talks"])
        text = g.residents.conversation(walker).get_node("start").text
        check("it comes up when you talk", any(line in text for line in news.words["gossip"]["pirate_down"]), text)
    teardown()


def ask(teller, *answers):
    """Ask somebody for the news, giving these answers after the question. Returns the last thing they say."""
    npc = type("Npc", (), {"id": teller})
    tree = DialogueTree(teller)
    tree.add_node("start", "", [("Goodbye.", None)])
    g.news.add_to(npc, tree)
    node = tree.get_node("start")
    for answer in (g.news.words["asking"][teller]["ask"], *answers):
        node = tree.get_node(dict(node.responses)[answer])
        node.actions.get("call", lambda: None)()
    return node.text


def test_gus_ruby_and_the_deck_chief():
    news = setup()
    words = news.words["asking"]
    for place, teller in (("psyche_township", "gus"), ("flight_deck", "deck_chief"), ("rusty_rocket", "ruby")):
        quiet(g.load_location, place)
        npc = next(npc for npc in g.npcs if npc.id == teller)
        g.dialogue_manager.game_flags["heard_about_zack"] = True
        quiet(g.dialogue_manager.start_dialogue, npc, g.player)
        check(f"you can ask {teller}", words[teller]["ask"] in [answer[0] for answer in g.dialogue_manager.active_dialogue.responses])
        g.dialogue_manager.active_dialogue = None
    news.tell("robbed_pirates", ["luna", "ceres"], g.nav.clock, goods=["toolbox"], ship="earth")
    quiet(g.nav.update, 61)
    check("the Deck Chief hears first", "pirates" in ask("deck_chief") and ask("cv") == words["cv"]["none"])
    check("and says it once", ask("deck_chief") == words["deck_chief"]["none"])
    check("Ruby hears it before CV", ask("ruby") != words["ruby"]["none"])
    quiet(g.nav.update, 300)
    check("Gus only minds the township's", ask("gus") == words["gus"]["none"])
    check("CV has it on its own", "Luna" in ask("cv"))
    teardown()


def test_only_you_can_claim_it():
    news = setup()
    points = g.player.reputation
    for claimed in (False, True):
        g.factions.word = []
        news.tell("pirate_quiet", ["ceres", "mars"], g.nav.clock)
        news.nobody_saw({"mars": 4})
        quiet(g.nav.update, 200)
        before = points["mars"]
        ask("cv", *([news.words["asking"]["cv"]["claim"]] if claimed else []))
        quiet(g.nav.update, news.rules["hears_after"]["far"] + 1)
        g.factions.update(0)
        check("the factions hear of it if you tell CV", points["mars"] - before == (4 if claimed else 0), points)
    for teller in ("gus", "ruby", "deck_chief"):
        check(f"{teller} has heard it was you", news.words[teller]["claimed"][0] in ask(teller))
    told = [news.gossip(person) for person in g.residents.people for _ in range(4)]
    check("the neighbours don't have that one", not any("{" in line for line in told if line) and len(news.reports) == 3, news.reports)
    news.tell("pirate_quiet", ["ceres", "mars"], g.nav.clock)
    quiet(g.nav.update, 200)
    try:
        ask("cv", news.words["asking"]["cv"]["claim"])
        check("nothing to claim if somebody saw", False)
    except KeyError:
        pass
    teardown()


def test_who_sees_what():
    news = setup()
    launch()
    quiet(g.space_travel.fleet.update, 1 / 30, g.nav)
    band = g.space_travel.fleet.pirates
    band.now = g.nav.clock
    for yours, kind in ((False, "pirate_down"), (True, "pirate_quiet")):
        ship = band.ships()[0]
        ship.pos = g.nav.space_position("ceres")
        quiet(band.lost, ship, yours)
        check("a patrol says so, and you don't", news.reports[-1]["what"] == kind, news.reports)
    teardown()


def test_empty_shelves():
    news = setup()
    teardown()
    g.trade.stock["ceres"]["toolbox"] = 0
    g.trade.asked = {"ceres:toolbox": g.nav.clock}
    news.look(g.nav.clock)
    check("not at once", not news.reports)
    news.look(g.nav.clock + news.rules["short_after"])
    news.look(g.nav.clock + news.rules["short_after"] + 90)
    check("once it has lasted, once", [(report["what"], report["where"]) for report in news.reports] == [("short", ["psyche", "ceres"])], news.reports)
    news.load(None)
    news.tell("robbed_pirates", ["psyche", "ceres"], g.nav.clock, goods=["toolbox"], ship="earth")
    news.look(g.nav.clock + news.rules["short_after"])
    check("after a robbery on that route, freight is late", news.reports[-1]["what"] == "late")


def test_private_letters_stay_private():
    news = setup()
    umpire().sides["mars"].tell("bill", ["psyche"], g.nav.clock)
    news.tell("bill", ["psyche"], g.nav.clock)
    quiet(g.nav.update, 300)
    check("what one faction was told isn't on the record", not news.reports and cv() == [news.words["asking"]["cv"]["none"]])
    teardown()


def test_every_kind_has_words():
    words, weight = g.news.words, g.news.rules["weight"]
    check("for CV and for the neighbours", set(words["cv"]) | {"printed"} == set(words["gossip"]) - {"printed_signed"} == set(weight) - {"claimed"})
    tellers = g.news.rules["tellers"]
    check("the others tell some of them", all(words[teller] and {kind.removesuffix("_named") for kind in words[teller]} <= set(weight) for teller in tellers))
    check("and everybody can be asked", set(words["asking"]) == set(tellers) and all({"ask", "more", "thanks", "none", "last"} <= set(words["asking"][teller]) for teller in tellers))
    setup()
    for kind in weight:
        for where in (["luna", "psyche"], ["ceres"]):
            report = {"id": 1, "what": kind, "where": where, "seen": g.nav.clock, "goods": ["toolbox"], "ship": "earth"}
            for text in [text for teller in (*tellers, "gossip") for text in words[teller].get(kind, [])]:
                check("filled in", "{" not in g.news.fill_in(text, report))
    teardown()


def test_lines_read_right():
    setup()
    report = {"id": 1, "what": "robbed_pirates", "where": ["luna", "psyche"], "seen": g.nav.clock, "goods": ["antenna"], "ship": "earth"}
    check("a or an, and capitals", g.news.fill_in("Gone. {ship}, and a {piece}.", report) == "Gone. An Earth freighter, and an antenna.", g.news.fill_in("Gone. {ship}, and a {piece}.", report))
    teardown()


def test_saved():
    news = setup()
    news.tell("pirate_down", ["ceres", "mars"], g.nav.clock)
    quiet(g.nav.update, 300)
    cv()
    news.tell("found", ["ceres"], g.nav.clock, goods=["toolbox"])
    before = json.loads(json.dumps(news.save()))
    quiet(g.save_system.save_game, "news")
    news.load(None)
    quiet(g.save_system.load_game, "news.json")
    check("the record, and what CV told you", g.news.save() == before and g.news.told["cv"], (g.news.save(), before))
    teardown()
