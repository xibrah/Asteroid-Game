"""CV's freelance jobs: a photo, two quotes, a record, and the story that earns the press pass."""
import json

import pygame
from driver import (answer_all, chapter_three, check, flags, frames, g, go_to, key, load, quiet, read, talk, top_up, walk_to)

WORDS = json.load(open("assets/data/freelance.json", encoding="utf-8"))["words"]
DESK, SAID = WORDS["desk"], WORDS["tasks"]


def say(name, *answers):
    """Talk to somebody, and give these answers wherever they come up. Otherwise the last one. Returns everything they said."""
    check(f"you can talk to {name}", talk(name))
    heard = []

    def pick(node):
        heard.append(node.text)
        said = [text for text, _ in node.responses]
        return next((said.index(answer) for answer in answers if answer in said), len(said) - 1)
    answer_all(pick)
    return " ".join(heard)


def cv(*answers):
    go_to("rusty_rocket")
    return say("CV", *answers)


def take(job):
    heard = cv(DESK["ask"], DESK["accept"])
    check(f"CV offers {job}", WORDS["jobs"][job]["offer"] in heard and g.freelance.taken == job, heard)


def step():
    quest = [quest for quest in g.quest_log.visible() if quest["id"] == "freelance"]
    return g.quest_log.next_step(quest[0]) if quest else None


def stand(x, y, facing):
    g.player.rect.center = (x * 32 + 16, y * 32 + 16)
    g.player.last_direction = facing
    top_up()


def test_first_work():
    chapter_three()
    flags()["ruby_asked"] = False
    check("no work before Ruby has asked", DESK["hint"] not in cv(DESK["ask"]) and not g.freelance.started())
    key(pygame.K_c)
    check("and no camera", not g.awakening.notice_time > 0)
    flags()["ruby_asked"] = True
    check("then CV mentions it", DESK["hint"] in cv(DESK["ask"], DESK["not_now"]) and not g.freelance.taken)
    check("nothing in the quest log until you say yes", step() is None)
    banner = g.quest_log.banner()
    take("green")
    check("now it is", step()["id"] == "cv_green")
    check("the banner stays with the story", g.quest_log.banner() == banner)
    check("CV knows what's missing", SAID["tree"]["left"] in cv(DESK["ask_again"]))


def test_photo():
    chapter_three()
    take("green")
    go_to("psyche_township")
    x, y = next(spot for spot in g.freelance.spots(g.freelance.missing()[0]))
    x, y = int(x), int(y)
    stand(x, y + 3, "down")
    key(pygame.K_c)
    check("not with your back to it", g.freelance.missing() and g.awakening.notice == WORDS["camera"]["nothing"])
    stand(x, y + 3, "up")
    check("the camera says when it's in the picture", SAID["tree"]["name"] in g.freelance.prompt(), g.freelance.prompt())
    look = g.freelance.tell()
    check("the 3D game hears where the trees are", look["camera"] and len(look["wanted"][0]["spots"]) > 3, look)
    check("nonsense is refused", not any(g.freelance.hear({"photo": bad}) for bad in (None, [0, 0], [1], ["a", 1], [float("nan"), 1])))
    g.freelance.hear({"photo": [0, 1]})
    check("aimed the wrong way in 3D", g.freelance.missing())
    g.freelance.hear({"photo": [.2, -1]})
    check("and the right way", not g.freelance.missing())
    credits = g.player.credits
    check("CV is happy", WORDS["jobs"]["green"]["done"] in cv(DESK["ask_again"]) and g.player.credits == credits + 80)
    check("ticked off", step()["id"] == "cv_shelf")


def test_walls_block_the_picture():
    chapter_three()
    take("green")
    go_to("ceres_port")
    stand(5, 10, "down")
    task = g.freelance.jobs[3]["tasks"][2]
    g.freelance.taken, g.freelance.have = "held", {"commander_davis": "fair", "hold_list": True}
    check("the cargo hall is behind a wall", not g.freelance.in_picture() and g.freelance.spots(task))
    stand(5, 15, "down")
    check("and there it is", g.freelance.in_picture() is task)


def test_quotes():
    for blunt in (True, False):
        chapter_three()
        flags()["cv_green"] = True
        take("shelf")
        go_to("psyche_township")
        say("Mayor Gus")                 # The story comes first: Gus has a claim to offer
        points = g.player.reputation["psyche_township"]
        how = WORDS["quote"]["print" if blunt else "ask_fair"]
        said = say("Mayor Gus", SAID["gus"]["asks"], how)
        check("both versions are Gus's", SAID["gus"]["blunt"] in said and (blunt or SAID["gus"]["fair"] in said), said)
        check("being fair is noticed", g.player.reputation["psyche_township"] - points == (0 if blunt else 2))
        check("one isn't enough", len(g.freelance.missing()) == 2 and " (1/2)" == g.quest_log.progress("cv_shelf"))
        go_to("ceres_port")
        say("Stallholder", SAID["ceres_stallholder"]["asks"], how)
        check("two are", not g.freelance.missing())
        check("nobody is asked twice", SAID["ceres_stallholder"]["blunt"] not in say("Stallholder", SAID["ceres_stallholder"]["asks"]))
        credits = g.player.credits
        heard = cv(DESK["ask_again"])
        check("CV has read them", WORDS["jobs"]["shelf"]["done_blunt" if blunt else "done"] in heard, heard)
        check("blunt pays more", g.player.credits - credits == (130 if blunt else 80))


def test_docking_log():
    chapter_three()
    flags().update(cv_green=True, cv_shelf=True)
    take("log")
    trade = g.trade
    trade.asked, trade.hauls = {}, []
    check("an empty log", g.freelance.log_lines() == [WORDS["log"]["empty"]])
    trade.asked = {"psyche:toolbox": 0, "psyche:crate": 0}
    trade.hauls = [{"ship": 0, "from": "psyche", "to": "ceres", "goods": {"bed": 1}, "left": g.nav.clock, "lands": g.nav.clock + 9999}]
    lines = g.freelance.log_lines()
    check("the log tells what's true", lines[-1] == WORDS["log"]["coming"].format(a="Psyche", b="Ceres") and len(lines) == len(set(lines)), lines)
    go_to("ceres_port")
    said = say("Port Administrator", SAID["docking_log"]["asks"])
    check("and the Administrator reads it out", lines[-1] in said and not g.freelance.missing(), said)
    cv(DESK["ask_again"])
    check("done", flags()["cv_log"])


def the_big_story():
    chapter_three()
    flags().update(cv_green=True, cv_shelf=True, cv_log=True)
    take("held")
    go_to("ceres_port")
    check("no pass yet, so nobody is asked with it", WORDS["press"]["lines"]["commander_davis"] not in say("Commander Davis", WORDS["press"]["ask"]))
    say("Commander Davis", SAID["commander_davis"]["asks"], WORDS["quote"]["ask_fair"])
    check("you can walk to the locker", walk_to((32 * 32 + 16, 18 * 32 + 16), 12))
    check("it offers the list", g.awakening.prompt() == SAID["hold_list"]["prompt"], g.awakening.prompt())
    key(pygame.K_e)
    check("and you read it", len(g.awakening.story) == 1 and len(g.awakening.story[0].split("\n")) <= 5, g.awakening.story)
    read()
    check("once", not g.freelance.record())
    check("you can walk to the cargo hall", walk_to((7 * 32 + 16, 19 * 32 + 16), 12))
    g.player.last_direction = "down"
    key(pygame.K_c)
    check("that's everything", not g.freelance.missing(), g.freelance.left())


def test_signed():
    the_big_story()
    said, before = WORDS["jobs"]["held"], dict(g.player.reputation)
    credits = g.player.credits
    g.naming.take("Ada")
    heard = cv(DESK["ask_again"], said["sign"])
    check("CV asks whose name", said["signed"].replace("{you}", "Ada") in heard, heard)
    check("the pass is yours", g.freelance.has_pass() and g.player.inventory.has_item("press_pass") and g.player.credits == credits + 300)
    check("nobody has read it yet", g.player.reputation == before)
    quiet(g.nav.update, 241)
    quiet(frames, 1)
    check("then they have", g.player.reputation["pallas"] - before["pallas"] == 10 and g.player.reputation["earth"] - before["earth"] == -15)
    go_to("ceres_port")
    heard = say("Commander Davis", WORDS["press"]["ask"])
    check("Davis knows the card", WORDS["press"]["flagged"]["commander_davis"] in heard, heard)
    check("nothing more on the desk", DESK["none"] in cv(DESK["ask"]) and step() is None)


def test_unsigned():
    the_big_story()
    before = dict(g.player.reputation)
    cv(DESK["ask_again"], WORDS["jobs"]["held"]["unsign"])
    quiet(g.nav.update, 241)
    quiet(frames, 1)
    check("nobody knows it was you", g.freelance.has_pass() and g.player.reputation == before)
    go_to("ceres_port")
    check("Davis answers the press", WORDS["press"]["lines"]["commander_davis"] in say("Commander Davis", WORDS["press"]["ask"]))


def test_the_neighbours_read_it():
    chapter_three()
    take("green")
    g.freelance.have = {"tree": True}
    cv(DESK["ask_again"])
    g.nav.clock += 100
    heard = g.news.gossip({"name": "Ada", "nature": "chatty"})
    check("they bring it up", WORDS["jobs"]["green"]["headline"] in heard, heard)


def test_saved():
    chapter_three()
    flags()["cv_green"] = True
    take("shelf")
    g.freelance.have = {"gus": "blunt"}
    quiet(g.save_system.save_game, "freelance")
    g.freelance.load(None)
    load("freelance.json")
    check("the job and what you have", (g.freelance.taken, g.freelance.have) == ("shelf", {"gus": "blunt"}))
    load("old_save.json")
    check("an old save starts fresh", g.freelance.taken is None and not g.freelance.started())
