# Asteroid Frontier RPG
# Guns in the 3D game, and the gun shop's shooting range.
#
# In 3D, the headset or browser does the aiming and shooting (shooting.js, arms.js and range.js). This says which guns there are,
# which are yours, and what's on the range, and keeps your best score. The flat game sells the guns but has nothing to shoot.
#
# How each gun handles is in assets/data/guns.json. Its name, damage and range come from assets/items/items.json.
# The range is part of the shop's map, assets/maps/gun_shop.csv.

import json
import os

NAME = "gun_shop"
MOST = 100000              # A better score than this in one round is a mistake.


class GunRange:
    def __init__(self, game):
        self.game = game
        self.best = 0
        self.heard = 0             # The last thing the 3D client said happened, since you came in
        with open(os.path.join("assets", "data", "guns.json"), encoding="utf-8") as file:
            listed = json.load(file)
        self.counter = listed["counter"]
        items = {item["id"]: item for item in game.items_data}
        self.guns = {gun_id: dict(gun, name=items[gun_id]["name"], damage=items[gun_id]["properties"]["damage"],
                                  range=items[gun_id]["properties"]["range"]) for gun_id, gun in listed["guns"].items()}

    def here(self):
        return bool(self.game.current_level) and self.game.current_level.get("name") == NAME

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
        return {"letters": "\n".join(self.game.current_level["layout"]), "guns": self.guns, "counter": self.counter,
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
        return {"best": self.best}

    def load(self, data):
        self.best = (data or {}).get("best", 0)
        self.heard = 0
