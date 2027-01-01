# Asteroid Frontier RPG
# Quest rewards: what finishing a quest in assets/quests/quests.json pays.
#
# Each quest there lists "rewards": credits, xp, items (ids from items.json) and reputation (faction points).
# finish() pays them once. The quests you've finished are kept in player.quests_done, which is saved, so
# loading a save never pays a quest again. Credits go straight into your credits, like any other income:
# they never pay off the Mars bank by themselves (factions.py).
#
# The words shown for each reward are placeholders, for now.

import factions


def quest(game, quest_id):
    """The quest from quests.json, or None."""
    manager = game.quest_manager
    if not manager.quests:
        manager.load_quests_from_json("quests.json")
    return manager.quests.get(quest_id)


def finish(game, quest_id, points=True):
    """Pay this quest's rewards, if it hasn't been paid before. Returns the lines shown, or [] if nothing was paid.
    points=False leaves out the faction points, for when nobody knows it was you, or they only hear of it later."""
    player, found = game.player, quest(game, quest_id)
    done = player.__dict__.setdefault("quests_done", [])
    if found is None or quest_id in done:
        return []
    done.append(quest_id)
    found.completed = True
    lines = []
    if found.credit_reward:
        player.credits += found.credit_reward
        lines.append(f"+{found.credit_reward} credits")
    if found.xp_reward:
        player.gain_experience(found.xp_reward)
        lines.append(f"+{found.xp_reward} XP")
    for item_id in found.item_rewards:
        item = game.shops.make_item(item_id)
        if item is not None and player.inventory.add_item(item) is not False:
            lines.append(f"Got: {item.name}")
    for faction, change in found.reputation_changes.items() if points else ():
        if faction in player.reputation and change:
            player.reputation[faction] += change
            lines.append(f"{change:+d} {factions.SHORT_NAMES.get(faction, faction)}")
    game.factions.note([f"Quest done: {found.title}"] + lines)
    return lines
