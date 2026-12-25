"""Faction points and the Mars bank: saved, loaded, and who knows you because of them."""
import json
import os

import pygame
from driver import (SAVES, at_hour, chapter_three, check, g, go, go_to, key, launch, load, new_game, quiet,
                    read, seconds)
from factions import KNOWN_POINTS, MARS_DEBT_KNOWN, bill, debt, is_known, known_by
from awakening import TOW_FEE

ZERO = {"earth": 0, "mars": 0, "pallas": 0, "psyche_township": 0}


def saved_file():
    with open(os.path.join(SAVES, "quicksave.json")) as file:
        return json.load(file)


def test_points_and_debt_survive_a_save():
    chapter_three()
    points = {"earth": 12, "mars": -7, "pallas": 50, "psyche_township": 3}
    g.player.reputation.update(points)
    g.player.credits, g.player.mars_debt = 40, 275
    key(pygame.K_F5)
    saved = saved_file()
    check("both are in the file", saved["player"]["reputation"] == points and saved["factions"]["mars_debt"] == 275,
          saved["factions"])
    new_game()
    check("a new game has neither", g.player.reputation == ZERO and debt(g.player) == 0 and g.player.credits == 0)
    key(pygame.K_F9)
    check("points load", g.player.reputation == points, g.player.reputation)
    check("the debt loads, and the money", debt(g.player) == 275 and g.player.credits == 40,
          (debt(g.player), g.player.credits))
    g.player.reputation["earth"] = 99
    g.player.mars_debt = 0
    key(pygame.K_F9)
    check("loading again undoes what came after", g.player.reputation == points and debt(g.player) == 275)


def test_old_debt_moves_to_the_bank():
    """Older saves kept debt as credits below zero."""
    chapter_three()
    key(pygame.K_F5)
    old = saved_file()
    old["player"]["credits"] = -275
    del old["factions"]["mars_debt"]
    with open(os.path.join(SAVES, "old_debt.json"), "w") as file:
        json.dump(old, file)
    check("loads", load("old_debt.json"))
    check("what you owed, you owe the Mars bank", debt(g.player) == 275, debt(g.player))
    check("and you have nothing, not less than nothing", g.player.credits == 0, g.player.credits)


def test_older_saves_have_no_points():
    new_game()
    for old in ("old_save.json", "old_save_in_space.json"):
        g.player.reputation.update(earth=60, pallas=60)
        g.player.mars_debt = 99
        check("loads", load(old))
        check("with zeros, whatever you had before", g.player.reputation == ZERO, g.player.reputation)
        check("no debt", debt(g.player) == 0)
        check("and its own money", g.player.credits == 545)


def test_menus_draw_with_a_debt():
    chapter_three()
    g.player.mars_debt = 275
    for tab in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4):
        key(pygame.K_q)
        key(tab)
        key(pygame.K_q)
    check("still in debt", debt(g.player) == 275)


def test_who_knows_you():
    new_game()
    player = g.player
    check("nobody at first", known_by(player) == [])
    for faction in ZERO:
        player.reputation[faction] = KNOWN_POINTS - 1
        check(f"{faction} doesn't, one point short", not is_known(player, faction))
        player.reputation[faction] = KNOWN_POINTS
        check(f"{faction} does with enough, and only them", known_by(player) == [faction])
        player.reputation[faction] = 0
    player.reputation.update(earth=30, mars=30, pallas=30, psyche_township=30)
    check("points don't add up across factions", known_by(player) == [])
    player.reputation.update(ZERO)
    player.mars_debt = MARS_DEBT_KNOWN - 1
    check("one credit short of the debt", known_by(player) == [])
    player.mars_debt = MARS_DEBT_KNOWN
    check("enough debt, for Mars only", known_by(player) == ["mars"])
    player.mars_debt, player.credits = 0, MARS_DEBT_KNOWN
    check("having money is not debt", known_by(player) == [])


def test_a_bill_you_cant_pay():
    new_game()
    player = g.player
    player.credits = 10
    check("you pay what you can, the bank the rest", bill(player, TOW_FEE) == TOW_FEE - 10)
    check("so you have nothing, and owe the rest", player.credits == 0 and debt(player) == TOW_FEE - 10)
    player.credits = 100
    check("a bill you can pay adds no debt", bill(player, TOW_FEE) == 0 and debt(player) == TOW_FEE - 10)
    check("and comes out of your money", player.credits == 100 - TOW_FEE)


def test_earning_doesnt_pay_the_bank():
    chapter_three()
    g.player.mars_debt = 300
    g.player.credits = 0
    g.player.credits += 500      # Like selling ore, or a quest reward
    quiet(seconds, 2)
    check("money you get stays yours", g.player.credits == 500, g.player.credits)
    check("and the debt stays", debt(g.player) == 300)


def test_paying_the_bank():
    chapter_three()
    go_to("shipyard_station")
    g.player.credits, g.player.mars_debt = 250, 230
    check("you can walk to the charger", go("z"))
    check("it offers the bank", "Mars bank" in g.awakening.prompt(), g.awakening.prompt())
    key(pygame.K_p)
    check("P pays 100", g.player.credits == 150 and debt(g.player) == 130, (g.player.credits, debt(g.player)))
    key(pygame.K_p)
    key(pygame.K_p)
    check("never more than you owe", g.player.credits == 20 and debt(g.player) == 0, (g.player.credits, debt(g.player)))
    check("paid off, it doesn't offer the bank", "Mars bank" not in g.awakening.prompt())
    g.player.credits, g.player.mars_debt = 30, 500
    key(pygame.K_p)
    check("never more than you have", g.player.credits == 0 and debt(g.player) == 470)
    key(pygame.K_p)
    check("with nothing, nothing happens", g.player.credits == 0 and debt(g.player) == 470)
    go_to("psyche_township")
    go("z")
    key(pygame.K_p)
    check("the bank is only at the Shipyard", debt(g.player) == 470 and g.player.credits == 0)


def test_ten_tows_is_the_trap():
    chapter_three()
    for tow in range(1, 11):
        launch()
        g.awakening.battery = .001
        quiet(seconds, .1)
        read()
        check(f"after {tow} tows", is_known(g.player, "mars") == (tow == 10), debt(g.player))
        check("and never below zero", g.player.credits == 0, g.player.credits)


def test_quest_points():
    """quests.json gives faction points under rewards.reputation, and only to the four factions."""
    with open(os.path.join("assets", "quests", "quests.json"), encoding="utf-8") as file:
        quests = json.load(file)["quests"]
    for quest in quests:
        for block in (quest.get("rewards", {}), quest.get("failure_penalties") or {}):
            check(f"{quest['id']}: points only for factions", set(block.get("reputation", {})) <= set(ZERO),
                  block.get("reputation"))
    new_game()
    from dialogue_quest_system import QuestManager
    manager = QuestManager()
    quiet(manager.load_quests_from_json, "quests.json")
    quest = manager.quests["supply_run"]
    check("the loader reads rewards.reputation", quest.reputation_changes == {"psyche_township": 10},
          quest.reputation_changes)
    g.player.quests.append(quest)
    quiet(g.player.complete_quest, "supply_run")
    check("finishing it gives the points", g.player.reputation["psyche_township"] == 10, g.player.reputation)
