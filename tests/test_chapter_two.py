"""Chapter two: the conversations, in order, and what they leave behind."""
import json

import pygame
from driver import (S, answer_all, check, first, flags, frames, g, go_to, key, last, leave, load, new_game, quiet,
                    read, talk, top_up, working_ship)


def read_json(path):
    with open(path, encoding="utf-8") as file:
        return json.load(file)


CHAPTER_TWO = read_json("assets/dialogues/chapter_two.json")["scenes"]
CHAPTER_THREE = read_json("assets/dialogues/chapter_three.json")["scenes"]
HOMES = {person["name"]: person["position"]["location"] for person in read_json("assets/dialogues/npcs.json")["npcs"]}
SECRETS = ("wreck", "dealer", "freight", "cargo", "shipment", "for sale", "crate")


def in_scene():
    """Is the conversation on screen the next one in the story?"""
    scene, talks = g.scenes.next_scene(), g.dialogue_manager
    return bool(scene) and talks.dialogue_tree.get_node("start").text == scene["nodes"]["start"]["text"]


def test_the_words():
    """Try every way through every scene."""
    for scene in CHAPTER_TWO + CHAPTER_THREE:
        who, nodes = scene["who"], scene["nodes"]
        seen, endings, stack = set(), [], [("start", frozenset())]
        while stack:
            at, known = stack.pop()
            remember = nodes[at].get("remember", [])
            known |= {remember} if isinstance(remember, str) else set(remember)
            if (at, known) in seen:
                continue
            seen.add((at, known))
            for _, to in nodes[at]["answers"]:
                if to is None:
                    endings.append(known)
                else:
                    # The name itself is chosen in naming.py (test_naming.py), and ends at the "written" node
                    stack.append((scene["naming"]["written"] if to.startswith("name:") else to, known))
                    if to + "_named" in nodes:
                        stack.append((to + "_named", known))
        check(f"{who}: every line can be reached", {at for at, _ in seen} == set(nodes))
        check(f"{who}: every ending finishes the scene", endings and all(scene["done"] in known for known in endings))
        check(f"{who} is on a map", who in HOMES)
        text = " ".join(node["text"] for node in nodes.values()).lower()
        check(f"{who} gives nothing away", not any(word in text for word in SECRETS))


def test_the_order():
    new_game()
    read()
    goal = g.awakening.goal
    check("new game: nothing has happened, and the goal is iron", flags() == {} and "iron" in goal())
    g.awakening.fixed = ["hull", "power"]
    check("then the core", "navigation core" in goal())
    go_to("psyche_township")
    check("Stella has no scene before Leo", talk("Stella Vega") and not in_scene() and flags() == {})
    answer_all(last)

    g.awakening.has_nav_core = True
    top_up()
    check("core bought: the goal is Leo", "Leo" in goal(), goal())
    check("Leo's scene starts", talk("Leo") and in_scene())
    answer_all(first)
    check("Leo is done", flags() == {"leo_looked": True} and g.game_state == S.OVERWORLD)
    top_up()
    check("the goal is Stella", "Stella" in goal())
    talk("Leo")
    check("Leo is back to everyday talk", not in_scene() and "I'm Leo" not in g.dialogue_manager.active_dialogue.text)
    key(pygame.K_ESCAPE)
    g.game_state = S.OVERWORLD
    g.dialogue_manager.end_dialogue()
    top_up()
    check("Stella's scene starts", talk("Stella Vega") and in_scene())
    answer_all(first)
    check("still no ship: the goal is the helm", "helm" in goal(), goal())
    g.awakening.fixed.append("helm")
    check("the ship flies: the goal is CV", "CV" in goal(), goal())
    check("N can reach Ceres, and not the Rocket by itself", "ceres" in g.nav.locations and "rusty_rocket" not in g.nav.locations)

    quiet(g.load_location, "ship_cabin")
    quiet(g.dock_at_location, "ceres")
    g.game_state = S.OVERWORLD
    leave(g.docked_location)
    top_up()
    check("docked at Ceres Port", g.current_level["name"] == "ceres_port")
    leave("rusty_rocket")
    top_up()
    check("and over to the Rusty Rocket", g.current_level["name"] == "rusty_rocket")
    check("Ruby waits her turn", talk("Ruby") and not in_scene())
    answer_all(last)
    top_up()
    check("CV's scene starts", talk("CV") and in_scene())
    key(pygame.K_1)
    key(pygame.K_ESCAPE)
    check("Esc goes to the menu", g.game_state == S.MAIN_MENU)
    key(pygame.K_RETURN)
    check("leaving half way does not lose the scene", "cv_took_the_case" not in flags() and talk("CV")
          and g.dialogue_manager.active_dialogue.text == CHAPTER_TWO[2]["nodes"]["start"]["text"])
    answer_all(first)
    top_up()
    check("the goal is Ruby", "Ruby" in goal())

    key(pygame.K_F5)
    before = dict(flags())
    new_game()
    read()
    key(pygame.K_F9)
    check("a save keeps the story", flags() == before and "Ruby" in g.awakening.goal(), flags())
    for index, want in enumerate(("want_past", "want_lights", "want_home", "want_unsure")):
        key(pygame.K_F9)
        top_up()
        check("Ruby's scene starts", talk("Ruby") and in_scene())
        answer_all(lambda node: index if len(node.responses) == 4 else 0)
        check(f"Ruby remembers {want}", flags() == {**before, "ruby_asked": True, want: True})
    check("next is Gus", "Gus" in g.awakening.goal() and g.scenes.next_scene()["who"] == "Mayor Gus")
    talk("Ruby")
    answer_all(last)
    key(pygame.K_t)
    check("Ruby's shop still opens", g.game_state == S.MERCHANT, g.game_state)


def test_the_other_answers_by_mouse():
    working_ship()
    order = [scene["done"] for scene in CHAPTER_TWO]
    for scene in CHAPTER_TWO[:3]:
        go_to(HOMES[scene["who"]])
        g.dialogue_manager.game_flags = {flag: True for flag in order[:order.index(scene["done"])]}
        talk(scene["who"])
        talks = g.dialogue_manager
        while talks.is_dialogue_active():
            node, width = talks.active_dialogue, 1024 - 100
            top = 768 - talks._box_height(node, width) - 20
            lines = len(talks._wrap_text(node.text, width - 40))
            spot = (90, top + 70 + lines * 30 + last(node) * 30 + 15)
            check("the answer is on screen", spot[1] < 768)
            pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=spot))
            quiet(frames, 1)
        check(f"{scene['who']}: last answers, by mouse", scene["done"] in flags())


def test_the_witness():
    for room, seen in (("crash_site", True), ("psyche_township", False)):
        new_game()
        read()
        go_to(room)
        g.awakening.battery = .01
        quiet(frames, 60)
        check(f"run dry at {room}: witness {seen}",
              flags().get("miner_saw_wreck", False) == seen and g.current_level["name"] == "psyche_township")
        read()
        key(pygame.K_F5)
        new_game()
        check("a new game has no witness", flags() == {})
        key(pygame.K_F9)
        check("the witness is saved", flags().get("miner_saw_wreck", False) == seen)
    working_ship("crash_site")
    g.awakening.battery = .01
    quiet(frames, 60)
    check("with a working ship there is no wreck to see",
          "miner_saw_wreck" not in flags() and g.current_level["name"] == "ship_cabin")


def test_old_save_starts_at_leo():
    new_game()
    load("old_save.json")
    check("old save starts the chapter at Leo", flags() == {} and "Leo" in g.awakening.goal())
