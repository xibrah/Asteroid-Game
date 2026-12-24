"""The quest log's ticks, and the banner that fades."""
import pygame
from driver import (S, answer_all, chapter_three, check, first, flags, g, go, held, key, launch, load, new_game,
                    quiet, read, seconds, talk, top_up)


def ticks():
    return ["".join("x" if g.quest_log.step_done(step["id"]) else "-" for step in quest["steps"])
            for quest in g.quest_log.visible()]


def test_ticks_follow_the_game():
    new_game()
    read()
    check("new game: one quest, nothing ticked", ticks() == ["----"], ticks())
    g.awakening.fixed = ["hull", "power"]
    check("repairs tick", ticks() == ["xx--"], ticks())
    g.awakening.has_nav_core = True
    check("the core opens chapter two", ticks() == ["xxx-", "----"], ticks())
    flags().update(leo_looked=True, stella_sent_you=True)
    check("conversations tick", ticks() == ["xxx-", "xx--"], ticks())
    chapter_three()
    check("chapter three is open", ticks()[:2] == ["xxxx", "xxxx"] and len(ticks()) == 3, ticks())
    new_game()
    load("old_save.json")
    check("an old save has chapter one ticked", ticks() == ["xxxx", "----"], ticks())


def test_choosing_a_quest():
    chapter_three()
    log, names = g.quest_log, [quest["id"] for quest in g.quest_log.visible()]
    key(pygame.K_q)
    key(pygame.K_4)
    check("opens on the current quest", log.selected()["id"] == names[2])
    key(pygame.K_UP)
    check("up", log.selected()["id"] == names[1])
    for _ in range(3):
        key(pygame.K_UP)
    check("stops at the top", log.selected()["id"] == names[0])
    for _ in range(4):
        key(pygame.K_DOWN)
    check("stops at the bottom", log.selected()["id"] == names[2])


def test_banner_fades():
    chapter_three()
    log = g.quest_log
    quiet(seconds, .1)
    log.show_banner()
    check("a new step shows", log.banner() and log.banner_strength() == 1)
    held.add(pygame.K_LEFT)
    quiet(seconds, 3)
    held.clear()
    check("walking counts", 2.9 < log.banner_age < 3.1, log.banner_age)
    key(pygame.K_q)
    age = log.banner_age
    quiet(seconds, 4)
    check("menus don't count", log.banner_age == age)
    key(pygame.K_q)
    quiet(seconds, 9.5 - log.banner_age)
    check("still solid just before 10 seconds", log.banner_strength() == 1)
    quiet(seconds, 1.25)
    check("fading after 10", 0 < log.banner_strength() < 1, log.banner_strength())
    quiet(seconds, 1.5)
    check("then gone", log.banner_strength() == 0)

    top_up()
    check("Gus talks", talk("Mayor Gus"))
    age = log.banner_age
    quiet(seconds, 2)
    check("talking doesn't count", log.banner_age == age)
    answer_all(first)
    quiet(seconds, .1)
    check("it comes back for the next step", log.banner_strength() == 1)

    launch()
    quiet(seconds, 12)
    check("it fades while flying too", g.game_state == S.SPACE_TRAVEL and log.banner_strength() == 0)


def test_low_battery_warning_stays():
    chapter_three()
    g.awakening.battery = 16
    check("no warning at 16%", not g.quest_log.battery_warning())
    g.awakening.battery = 15
    check("warning at 15%", g.quest_log.battery_warning())
    quiet(seconds, 13)
    check("it doesn't fade", g.quest_log.banner_strength() == 0 and g.quest_log.battery_warning())
    g.player.credits = 200
    go("z")
    key(pygame.K_e)
    check("until you charge", not g.quest_log.battery_warning())
