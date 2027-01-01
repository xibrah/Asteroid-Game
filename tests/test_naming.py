"""Choosing your own name: on Gus's form, under CV's story, and who uses it afterwards."""
import json

import pygame
from driver import (S, answer_all, chapter_three, check, flags, frames, g, go_to, key, new_game, quiet, read, talk)
from test_freelance import DESK, WORDS as WORK, the_big_story

WORDS = json.load(open("assets/data/names.json", encoding="utf-8"))
ASKING, CHANGE, BYLINE = WORDS["asking"], WORDS["change"], WORDS["byline"]
FORM = json.load(open("assets/dialogues/chapter_three.json", encoding="utf-8"))["scenes"][0]["nodes"]


def node():
    return g.dialogue_manager.active_dialogue


def says():
    return [text for text, _ in node().responses]


def answer(text):
    key(pygame.K_1 + says().index(text), 0)


def write(text, *more):
    """Press these keys, as quickly as anybody can: all in one frame. more: other keys afterwards."""
    for letter in text:
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=ord(letter.lower()), unicode=letter, mod=0))
    quiet(frames, 1)
    for k in more:
        key(k, 0)


def finish():
    """Say the last thing until the talk is over."""
    answer_all(lambda one: len(one.responses) - 1)


def form():
    """Gus has the form out."""
    go_to("psyche_township")
    check("Gus is there", talk("Mayor Gus"))
    for _ in range(9):
        if any(to == "name:write" for _, to in node().responses):
            return
        key(pygame.K_1, 0)
    check("Gus asks for a name", False, node().text)


def test_the_words():
    new_game()
    pool = WORDS["pool"]
    check("at least three threes", len(pool) >= 9 and len({name.lower() for name in pool}) == len(pool))
    check("every one can be written", all(g.naming.clean(name) == name for name in pool))
    people = json.load(open("assets/dialogues/npcs.json", encoding="utf-8"))
    people = people if isinstance(people, list) else people["npcs"]
    lists = json.load(open("assets/dialogues/residents.json", encoding="utf-8"))
    taken = {word.lower() for person in people for word in person["name"].split()} | {name.lower() for name in lists["names"]}
    check("nobody has one already", not taken & {name.lower() for name in pool}, taken & {name.lower() for name in pool})
    clean = g.naming.clean
    check("what can't be shown is left out", clean("<b>{you}\n&\"Zo\u00eb\" \u2603") == "byouZo\u00eb ", clean("<b>{you}\n&\"Zo\u00eb\" \u2603"))
    check("not too long", len(clean("A" * 99)) == WORDS["most_letters"])
    check("nothing but marks is no name", clean(" -'. ") == "" and clean("  New_Droid") == "New_Droid")


def test_write_it():
    chapter_three()
    check("no name at first", g.naming.name == "" and g.naming.tell() is None and not g.naming.hear({"name": "Eve"}))
    form()
    answer(ASKING["write"])
    check("writing", g.naming.tell() == {"text": "", "max": WORDS["most_letters"]})
    key(pygame.K_RETURN, 0)
    check("nothing written is no name", g.naming.tell() is not None and not flags().get("gus_offered_claim"))
    write("Q1e <w", pygame.K_BACKSPACE, pygame.K_BACKSPACE)
    check("every letter counts, and does nothing else", g.naming.tell()["text"] == "Q1e" and "Q1e" in node().text
          and g.game_state == S.DIALOGUE, node().text)
    answers = says()
    check("the 3D client sends it whole", g.naming.hear({"name": "Ro"}) and g.naming.hear({"name": "Ro"}) and g.naming.tell()["text"] == "Ro")
    check("the answers stay put", says() == answers)
    check("and can take it all away", g.naming.hear({"name": ""}) and g.naming.tell()["text"] == "" and says() == answers)
    check("or send nonsense", not g.naming.hear({"name": 3}) and not g.naming.hear({}))
    write("Ro Bin ", pygame.K_RETURN)
    check("it's yours", g.naming.name == "Ro Bin" and "Ro Bin" in node().text and "{you}" not in node().text, node().text)
    finish()
    check("signed", flags().get("gus_offered_claim") and flags().get("signed_named") and not flags().get("signed_blank"))
    g.player.credits = 300
    g.homestead.claim()
    check("it's on the claim", "Ro Bin" in g.awakening.story[0])
    read()

    key(pygame.K_F5)
    chapter_three()
    check("a new game has none", g.naming.name == "")
    key(pygame.K_F9)
    check("it's saved", g.naming.name == "Ro Bin")


def test_think_again():
    chapter_three()
    form()
    asked = node().text
    answer(ASKING["write"])
    write("Oops", pygame.K_ESCAPE)
    check("Esc goes back to the question", node().text == asked and g.game_state == S.DIALOGUE and g.naming.name == "")
    answer(next(text for text, to in FORM["form"]["answers"] if to == "blank"))
    finish()
    check("blank is an answer", flags().get("signed_blank") and g.naming.name == "")
    talk("Mayor Gus")
    answer(CHANGE["ask"])
    check("and Gus still has the form", node().text == CHANGE["blank"])
    answer(ASKING["write"])
    write("Eve", pygame.K_RETURN)
    finish()
    check("it can be filled in later", g.naming.name == "Eve")
    talk("Mayor Gus")
    answer(CHANGE["ask"])
    check("and changed again", "Eve" in node().text)
    finish()
    check("or left", g.naming.name == "Eve")


def test_suggestions():
    chapter_three()
    form()
    answer(ASKING["suggest"])
    seen = []
    for _ in range(3):
        three = [text[:-1] for text in says()[:3]]
        check("three names, said and offered", all(name in node().text and name in WORDS["pool"] for name in three), node().text)
        seen += three
        answer(ASKING["more"])
    check("three others every time", len(set(seen)) == 9, seen)
    pick = says()[1][:-1]
    key(pygame.K_2, 0)
    check("taken", g.naming.name == pick and pick in node().text)
    finish()
    check("and signed", flags().get("signed_named"))


def sign(heard):
    """Put your name on the big story. Ends on CV's next line."""
    the_big_story()
    go_to("rusty_rocket")
    check("CV is there", talk("CV"))
    answer(DESK["ask_again"])
    answer(WORK["jobs"]["held"]["sign"])
    check("what CV says", heard in node().text, node().text)


def test_cv_asks_first():
    sign(BYLINE["ask"])
    check("nothing is printed yet", not g.freelance.has_pass())
    answer(ASKING["suggest"])
    pick = says()[0][:-1]
    key(pygame.K_1, 0)
    check("CV uses it", pick in node().text and g.naming.name == pick and g.freelance.has_pass(), node().text)
    finish()
    story = g.news.reports[-1]
    check("it's the byline", story["what"] == "printed" and story["by"] == pick)
    check("the neighbours can read", pick in g.news.fill_in(g.news.version("gossip", story), story))
    form()
    check("Gus has written it down already", pick in node().text, node().text)
    key(pygame.K_1, 0)
    finish()
    check("signed with the same name", g.naming.name == pick and flags().get("gus_offered_claim"))


def test_cv_other_answers():
    sign(BYLINE["ask"])
    answer(BYLINE["as_is"])
    check("New_Droid is a name too", g.naming.name == "New_Droid" and "New_Droid" in node().text and g.freelance.has_pass())
    finish()
    sign(BYLINE["ask"])
    answer(WORK["jobs"]["held"]["unsign"])
    finish()
    check("or leave it out after all", g.naming.name == "" and g.freelance.has_pass() and "by" not in g.news.reports[-1])


def test_people_use_it():
    chapter_three()
    flags()["gus_offered_claim"] = True
    g.homestead.claimed = g.homestead.carving_done = g.homestead.door = g.homestead.powered = True
    natures = g.residents.lists["natures"]
    for name in ("", "Vesper"):
        g.naming.take(name)
        go_to("psyche_township")
        for walker in g.residents.walkers:
            for talks in range(9):
                walker.resident["talks"] = talks
                text = quiet(g.residents.conversation, walker).get_node("start").text
                check("nothing left to fill in", "{" not in text, text)
                if talks == 8 and "friend_named" in natures[walker.resident["nature"]]:
                    check("a friend says your name", (name or "Vesper") in text if name else "Vesper" not in text, text)
        for teller in ("gus", "ruby", "deck_chief"):
            report = {"what": "claimed", "where": ["ceres"], "seen": 0, "id": 1}
            text = g.news.fill_in(g.news.version(teller, report), report)
            check("the news reads well", "{" not in text and "  " not in text and ("Vesper" not in text or name), text)
    talk("Leo")
    check("Leo has heard", "Vesper" in node().text, node().text)
    finish()
    talk("Leo")
    check("and says so once", "Vesper" not in node().text)
    finish()


def test_older_saves():
    chapter_three()
    saved = json.dumps(g.save_system.create_save_data())
    for flag, name in (("signed_new_droid", "New_Droid"), ("signed_blank", ""), (None, "")):
        data = json.loads(saved)
        del data["naming"]
        if flag:
            data["story_flags"].update({flag: True, "gus_offered_claim": True})
        quiet(g.save_system.apply_save_data, data)
        check(f"a save with {flag}", g.naming.name == name, g.naming.name)
