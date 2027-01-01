# Asteroid Frontier RPG
# Guns in the 3D game, and the shooting ranges in the gun shops.
#
# In 3D, the headset or browser does the aiming and shooting (shooting.js, arms.js and range.js). This says which guns there are,
# which are yours, and what's on the range, and keeps your best score. The flat game sells the guns but has nothing to shoot.
#
# How each gun handles is in assets/data/guns.json. Its name, damage and range come from assets/items/items.json.
# Each shop's range is part of its map, such as assets/maps/gun_shop.csv. To add a shop: draw its map, add it to locations.json
# and to "counters" in guns.json, which lists the shops and the guns on their counters. Each range has its own best score.

import json
import os

NAME = "gun_shop"          # The Loud End, the first of them
MOST = 100000              # A better score than this in one round is a mistake.


class GunRange:
    def __init__(self, game):
        self.game = game
        self.bests = {}            # Shop -> your best score there
        self.heard = 0             # The last thing the 3D client said happened, since you came in
        with open(os.path.join("assets", "data", "guns.json"), encoding="utf-8") as file:
            listed = json.load(file)
        self.counters = listed["counters"]
        items = {item["id"]: item for item in game.items_data}
        self.guns = {gun_id: dict(gun, name=items[gun_id]["name"], damage=items[gun_id]["properties"]["damage"],
                                  range=items[gun_id]["properties"]["range"]) for gun_id, gun in listed["guns"].items()}

    def here(self):
        return bool(self.game.current_level) and self.game.current_level.get("name") in self.counters

    def shop(self):
        """The gun shop you're in, or The Loud End if you're in none."""
        return self.game.current_level["name"] if self.here() else NAME

    @property
    def best(self):
        return self.bests.get(self.shop(), 0)

    @best.setter
    def best(self, score):
        self.bests[self.shop()] = score

    def arrive(self):
        self.heard = 0

    # ---- What the 3D client hears and says ----

    def arms(self):
        """Every gun, and which of them you own and can draw. Security may have one: gun_rules.py."""
        kept = self.game.gun_rules.kept if hasattr(self.game, "gun_rules") else []
        yours = [item.id for item in self.game.player.inventory.items if item.id in self.guns and item.id not in kept]
        return {"guns": self.guns, "carried": sorted(set(yours), key=list(self.guns).index)}

    def yours(self):
        """arms(), and how your own guns handle with what you've made for them at home: gun_bench.py."""
        arms, bench = self.arms(), self.game.home.bench
        return dict(arms, yours={gun: bench.spec(gun) for gun in arms["carried"]}, loads=bench.loads)

    def tell(self):
        """Everything range.js needs when you come into the shop. Plain enough for JSON."""
        return {"letters": "\n".join(self.game.current_level["layout"]), "guns": self.guns, "counter": self.counters[self.shop()],
                "best": self.best, "heard": self.heard}

    def hear(self, message):
        """Something range.js said. Returns False if it made no sense, or was heard before."""
        def whole(name, most=MOST):
            value = message.get(name)
            return isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= most
        if not self.here() or message.get("range") != "event" or not whole("id", 10 ** 9) or message["id"] <= self.heard:
            return False
        if message.get("what") != "round" or not all(whole(name) for name in ("score", "shots", "hits", "longest")) \
                or message["hits"] > message["shots"]:
            return False
        self.heard = message["id"]
        self.best = max(self.best, message["score"])
        return True

    # ---- Saving ----

    def save(self):
        return {"bests": self.bests}

    def load(self, data):
        data = data or {}
        self.bests = dict(data.get("bests") or {NAME: data.get("best", 0)})     # Older saves had one shop
        self.heard = 0
