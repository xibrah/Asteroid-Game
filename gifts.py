# Asteroid Frontier RPG
# Gifts: you can't eat or drink, but people can. Giving them something makes them like you more.
#
# Who can be given things is in assets/dialogues/npcs.json ("human": true, and what they "like").
# Neighbours get their tastes from assets/dialogues/residents.json.
# The words are in assets/dialogues/chapter_four.json. Faction points for gifts are in faction_points.json.

from residents import DAY_SECONDS

# ---- Things to tune ----
FRIENDSHIP = 1             # Friendship for a gift.
FRIENDSHIP_LIKED = 3       # Friendship for a gift they really like.
GIFT_KINDS = ("food", "alcohol")     # Which items can be given: their "subtype" in items.json.
# Before shifts, gifts to the shopkeepers were kept under their counter. Now they're kept under the person.
OLD_IDS = {"storekeeper": "resident:storekeeper", "bartender": "resident:jess", "coordinator": "resident:coordinator"}


def who(npc):
    """Whose friendship this is: the person, even when they're behind a counter."""
    return getattr(npc, "person_id", None) or npc.id


class Gifts:
    def __init__(self, game):
        self.game = game
        self.words = game.shops.words["gifts"]
        self.load(None)

    def friendship(self, npc):
        return self.friends.get(who(npc), 0)

    def carried(self):
        """Every kind of thing you could give: id -> name."""
        items = self.game.shops.items
        return {item.id: item.name for item in self.game.player.inventory.items
                if items.get(item.id, {}).get("subtype") in GIFT_KINDS}

    def add_to(self, npc, tree):
        """Add giving to this conversation, just above the goodbye."""
        carried = self.carried()
        if not getattr(npc, "human", False) or not carried:
            return
        if hasattr(npc, "resident") and self.game.residents.strangers():
            return
        tree.get_node("start").responses.insert(-1, (self.words["offer"], "gifts"))
        if self.last_day.get(who(npc)) == self.today():
            tree.add_node("gifts", self.words["enough_today"], [(self.words["goodbye"], None)])
            return
        answers = [(name, "gift:" + item_id) for item_id, name in carried.items()]
        tree.add_node("gifts", self.words["what"], answers + [(self.words["never_mind"], None)])
        for item_id, name in carried.items():
            liked = item_id in npc.likes
            thanks = npc.thanks or self.words["thanks"]
            text = f"{self.words['liked'] if liked else thanks} (+{self.worth(npc, item_id)} friendship)"
            tree.add_node("gift:" + item_id, text.format(item=name), [(self.words["goodbye"], None)],
                          {"call": lambda item_id=item_id: self.give(npc, item_id)})

    def today(self):
        return int(self.game.nav.clock // DAY_SECONDS)

    def worth(self, npc, item_id):
        return FRIENDSHIP_LIKED if item_id in npc.likes else FRIENDSHIP

    def give(self, npc, item_id):
        self.game.shops.take_item(item_id)
        self.friends[who(npc)] = self.friendship(npc) + self.worth(npc, item_id)
        self.last_day[who(npc)] = self.today()
        self.game.shops.remember("gave_gift")
        self.game.factions.award("gift_liked" if item_id in npc.likes else "gift")

    # ---- Saving ----

    def save(self):
        return {"friends": self.friends, "last_day": self.last_day}

    def load(self, data):
        data = data or {}
        self.friends = dict(data.get("friends", {}))         # Person's id -> friendship
        self.last_day = dict(data.get("last_day", {}))       # Person's id -> the day of their last gift
        for kept in (self.friends, self.last_day):
            for old, new in OLD_IDS.items():
                if old in kept:
                    kept[new] = kept.pop(old)
