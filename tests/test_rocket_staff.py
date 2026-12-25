"""Ruby's staff at the Rusty Rocket: everybody is there, can be reached, and has something to say."""
import pygame
from driver import DAY, S, TILE, check, first, flags, g, go, go_to, key, last, load, marker, npc, quiet, read, talk, top_up, walk_to, working_ship
from test_chapter_four import enter, settled, shop
import art

STAFF = {"Bouncer": (12, 20), "Dot": (13, 6), "Velvet": (13, 9), "Duchess": (17, 14),
         "Marisol": (29, 12), "Theo": (12, 12), "Mop": (20, 22), "Zach": (14, 3)}
HUMANS = {"Marisol", "Theo", "Zach"}
ALE = "drink_martian_ale"


def spot(person):
    return person.rect.x // TILE, person.rect.y // TILE


def goodbye():
    while g.dialogue_manager.is_dialogue_active():
        key(pygame.K_1 + last(g.dialogue_manager.active_dialogue))


def test_everybody_is_in():
    working_ship("rusty_rocket")
    for name, place in STAFF.items():
        check(f"{name} is in their place", spot(npc(name)) == place, spot(npc(name)))
        check(f"{name} has a picture", art.picture("characters", npc(name).id), npc(name).id)
    check("one bouncer, not two", not marker("R") and marker("5") == [STAFF["Bouncer"]])
    spots = [spot(person) for person in g.npcs]
    check("nobody stands in anybody else", len(set(spots)) == len(spots), spots)


def test_they_talk():
    working_ship("rusty_rocket")
    for name in STAFF:
        go_to("rusty_rocket")
        check(f"you can walk up to {name}", talk(name))
        talks = g.dialogue_manager
        check(f"it's {name} who answers", talks.current_npc.name == name, talks.current_npc.name)
        hello = talks.active_dialogue.text
        check(f"{name} has a topic", len(talks.active_dialogue.responses) >= 2, talks.active_dialogue.responses)
        for pick in (first, first, last):       # The topic, back again, goodbye
            node = talks.active_dialogue
            check("the box fits", talks._box_height(node, talks.screen_width - 100) <= 768 - 60, node.text)
            key(pygame.K_1 + pick(node))
        goodbye()
        check(f"goodbye to {name}", g.game_state == S.OVERWORLD, g.game_state)
        check(f"{name} knows you the second time", talk(name) and talks.active_dialogue.text != hello)
        goodbye()


def test_across_the_bar():
    """E reaches Ruby and Zach from the customers' side of the bar, and nobody through empty floor."""
    working_ship("rusty_rocket")
    talks = g.dialogue_manager
    for name in ("Ruby", "Zach"):
        x, y = spot(npc(name))
        g.player.rect.topleft = (x * TILE, (y + 2) * TILE)
        g.player.x, g.player.y = g.player.rect.topleft
        quiet(key, pygame.K_e)
        check(f"{name} answers across the bar", talks.is_dialogue_active() and talks.current_npc.name == name)
        goodbye()
    g.player.rect.topleft = (12 * TILE, 5 * TILE)     # Halfway between them, with Dot nearer
    g.player.x, g.player.y = g.player.rect.topleft
    quiet(key, pygame.K_e)
    check("somebody answers from the middle of the bar", talks.is_dialogue_active() and talks.current_npc.name in ("Ruby", "Zach"))
    goodbye()
    x, y = spot(npc("Dot"))
    g.player.rect.topleft = (x * TILE, (y + 2) * TILE)
    g.player.x, g.player.y = g.player.rect.topleft
    quiet(key, pygame.K_e)
    check("Dot is too far to talk to with only floor between", not talks.is_dialogue_active())


def test_real_furniture():
    """The rooms have beds you can see, not letters on the map, and the store sells the Rocket's fancy pieces too."""
    working_ship("rusty_rocket")
    beds = [prop for prop, *_ in g.props.placed if prop["id"] in ("furniture:bed", "furniture:velvet_bed")]
    check("a bed in each room to let, and two in Lark and Zach's", sorted(bed["x"] for bed in beds) == [6, 9, 16, 20, 24, 26], beds)
    check("no bed letters on the map", not marker("Y"))
    for prop, *_ in g.props.placed:
        if "piece" in prop:
            check(f"{prop['id']} has a picture", art.picture("furniture", prop["piece"]["id"]))
    price = {row["id"]: row["price"] for row in g.home.catalogue()}
    check("fancy costs more than plain", price["velvet_bed"] > price["bed"] and price["fringe_lamp"] > price["lamp"], price)
    check("the coat rack is for sale", "coat_rack" in price)


def test_only_humans_drink():
    working_ship("rusty_rocket")
    g.player.inventory.add_item(g.shops.make_item(ALE))
    for name in STAFF:
        go_to("rusty_rocket")
        talk(name)
        offers = [text for text, _ in g.dialogue_manager.active_dialogue.responses]
        check(f"{name}: gifts are for humans", (g.gifts.words["offer"] in offers) == (name in HUMANS), offers)
        goodbye()


def test_the_door_and_the_stage_stay_clear():
    working_ship("rusty_rocket")
    check("you can get back to the airlock", walk_to((21 * TILE + 16, 10 * TILE + 16)) and go("exit"))


def test_zach_goes_missing():
    working_ship("rusty_rocket")

    def here():
        go_to("rusty_rocket")
        return "Zach" in [person.name for person in g.npcs]

    check("he's at work to begin with", here())
    flags()["has_home"] = True
    check("gone once you have a home", not here())
    check("Ruby says so", talk("Ruby") and "Zach isn't here" in g.dialogue_manager.active_dialogue.text)
    goodbye()
    flags()["found_zack"] = True
    check("back once he's found", here())


def ask(name, *answers):
    """Talk to someone and give these answers in turn, then say goodbye. Returns everything they said."""
    check(f"talk to {name}", talk(name))
    talks, said = g.dialogue_manager, []
    for answer in answers:
        said.append(talks.active_dialogue.text)
        texts = [text for text, _ in talks.active_dialogue.responses]
        check(f"you can say '{answer}'", answer in texts, texts)
        key(pygame.K_1 + texts.index(answer))
    if talks.is_dialogue_active():
        said.append(talks.active_dialogue.text)
    goodbye()
    return said


def day_off(name):
    """Go on to a day when this person has the night off."""
    while not g.company.night_off(npc(name).id):
        g.nav.clock += DAY


def room():
    """Take Ruby's room. Returns the credits it cost."""
    before = g.player.credits
    walk_to(npc("Ruby").rect.center, 20)
    shop("room_standard")
    return before - g.player.credits


def test_company_for_the_night():
    working_ship("rusty_rocket")
    words = g.company.words
    g.player.credits = 1000
    day_off("Dot")
    check("Dot says no on her night off", ask("Dot", words["ask"])[-1] == words["people"]["rocket_dot"]["no"])
    check("no plans", g.company.plans is None)
    ask("Velvet", words["ask"], words["not_now"])
    check("asking isn't agreeing", g.company.plans is None)
    ask("Velvet", words["ask"], words["agree"])
    check("agreed", g.company.plans == "rocket_velvet")
    check("one at a time", "Velvet" in ask("Duchess", words["ask"])[-1] and g.company.plans == "rocket_velvet")

    quiet(g.save_system.save_game, "company")
    ask("Velvet", words["about_tonight"], words["cancel"])
    check("you can change your mind", g.company.plans is None)
    check("a room alone costs the same as before", room() == 75 and read() == 2)
    load("company.json")
    check("plans are saved", g.company.plans == "rocket_velvet")
    top_up()

    g.awakening.battery = 12
    check("the room includes her", room() == 125, g.player.credits)
    pages = list(g.awakening.story)
    check("her night, then the save", pages[:-1] == words["people"]["rocket_velvet"]["night"] and "inn" in pages[-1], pages)
    check("a full battery", g.awakening.battery > 99)
    read()
    check("the plans are over", g.company.plans is None)
    load("inn.json")
    check("in the save too", g.company.plans is None)


def test_everybody_has_a_night():
    working_ship("rusty_rocket")
    words, names = g.company.words, ["Dot", "Velvet", "Duchess"]
    for turn, name in enumerate(names):
        day_off(names[turn - 1])
        g.player.credits = 125
        ask(name, words["ask"], words["agree"])
        check(f"a night with {name}", room() == 125 and g.awakening.story[0] == words["people"][npc(name).id]["night"][0])
        read()


def test_jess_has_no_company():
    settled()
    g.company.set_plans("rocket_dot")
    enter("township_bar")
    walk_to(npc("Jess").rect.center, 20)
    g.player.credits = 75
    shop("room_standard")
    check("just a room", g.player.credits == 0 and read() == 2 and g.company.plans == "rocket_dot")
