"""Ruby's staff at the Rusty Rocket: everybody is there, can be reached, and has something to say."""
import pygame
from driver import S, TILE, check, first, g, go, go_to, key, last, marker, npc, talk, walk_to, working_ship
import art

STAFF = {"Bouncer": (12, 20), "Dot": (13, 6), "Velvet": (13, 9), "Duchess": (17, 14),
         "Marisol": (29, 12), "Theo": (12, 12), "Mop": (20, 22)}
HUMANS = {"Marisol", "Theo"}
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
        check(f"{name} has a topic", len(talks.active_dialogue.responses) == 2, talks.active_dialogue.responses)
        for pick in (first, first, last):       # The topic, back again, goodbye
            node = talks.active_dialogue
            check("the box fits", talks._box_height(node, talks.screen_width - 100) <= 768 - 60, node.text)
            key(pygame.K_1 + pick(node))
        goodbye()
        check(f"goodbye to {name}", g.game_state == S.OVERWORLD, g.game_state)
        check(f"{name} knows you the second time", talk(name) and talks.active_dialogue.text != hello)
        goodbye()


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
