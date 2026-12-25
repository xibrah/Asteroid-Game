"""Finishing a quest from quests.json pays its credits, XP, items and faction points, once."""
import json
import os

from driver import check, g, load, quiet, working_ship
import quest_rewards


def count(item_id):
    return sum(item.quantity for item in g.player.inventory.items if item.id == item_id)


def rewards(quest_id):
    with open(os.path.join("assets", "quests", "quests.json"), encoding="utf-8") as file:
        return [quest for quest in json.load(file)["quests"] if quest["id"] == quest_id][0]["rewards"]


def test_paid_once():
    working_ship()
    paid = rewards("supply_run")
    g.player.mars_debt = 400
    credits, xp, level = g.player.credits, g.player.experience, g.player.level
    points = g.player.reputation["psyche_township"]
    items = {item: count(item) for item in paid["items"]}
    lines = quest_rewards.finish(g, "supply_run")
    check("its credits", g.player.credits == credits + paid["credits"], g.player.credits)
    check("its XP", g.player.experience + 100 * (g.player.level - level) == xp + paid["xp"], g.player.experience)
    check("its items", all(count(item) == items[item] + 1 for item in paid["items"]),
          {item: count(item) for item in paid["items"]})
    check("its faction points", g.player.reputation["psyche_township"] == points + paid["reputation"]["psyche_township"])
    check("a line for each reward", len(lines) == 2 + len(paid["items"]) + len(paid["reputation"]) and g.factions.notes, lines)
    check("and the Mars bank isn't paid from it", g.player.mars_debt == 400)
    after = (g.player.credits, g.player.experience, g.player.level, dict(g.player.reputation),
             {item: count(item) for item in paid["items"]})
    check("finishing it again pays nothing", quest_rewards.finish(g, "supply_run") == [])
    check("nothing changed", after == (g.player.credits, g.player.experience, g.player.level, dict(g.player.reputation),
                                        {item: count(item) for item in paid["items"]}))
    check("nor through the old path", not g.player.complete_quest("supply_run"))
    quiet(g.save_system.save_game, "quest_paid")
    g.player.quests_done = []
    check("it loads", load("quest_paid.json"))
    check("the save remembers it was paid", "supply_run" in g.player.quests_done)
    check("and the XP", (g.player.experience, g.player.level) == (after[1], after[2]))
    credits = g.player.credits
    check("so loading doesn't pay it again", quest_rewards.finish(g, "supply_run") == [] and g.player.credits == credits)


def test_every_quest_pays():
    working_ship()
    for quest_id in ("maintain_neutrality", "shipyard_sabotage", "the_truth_behind_news", "robot_fleet_secrets", "find_zack"):
        paid = rewards(quest_id)
        credits = g.player.credits
        lines = quest_rewards.finish(g, quest_id)
        check(f"{quest_id} pays its credits", g.player.credits == credits + paid["credits"], lines)
        check(f"and gives all its items", all(count(item) >= 1 for item in paid["items"]), lines)
