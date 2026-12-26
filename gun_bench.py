# Asteroid Frontier RPG
# The gun bench at home: load your own ammunition from ore, and fit parts to your guns.
#
# It's a piece of furniture (assets/data/furniture.json), bought like any other, and home.py opens it. What you can make is in
# assets/data/gun_bench.json. Ore comes from what you're carrying first, and then from your locker.
# The 3D game shoots the rounds, and says which it used. The flat game can make everything, but has nothing to shoot.

import json
import os
import pygame

MOST = 500                 # Rounds of one kind for one gun


class GunBench:
    def __init__(self, game):
        self.game = game
        with open(os.path.join("assets", "data", "gun_bench.json"), encoding="utf-8") as file:
            data = json.load(file)
        self.loads = {load["id"]: load for load in data["loads"]}
        self.mods = {mod["id"]: mod for mod in data["mods"]}
        self.takes_rounds, self.words = data["guns_that_load"], data["words"]
        self.open()
        self.load(None)

    def open(self):
        self.gun, self.index, self.message = None, 0, ""

    # ---- Your ore ----

    def stores(self):
        return self.game.collected_resources, self.game.home.ore

    def ore(self):
        both = {}
        for store in self.stores():
            for kind, count in store.items():
                both[kind] = both.get(kind, 0) + count
        return {kind: count for kind, count in both.items() if count > 0}

    def pay(self, cost):
        have = self.ore()
        if any(have.get(kind, 0) < count for kind, count in cost.items()):
            return False
        for kind, count in cost.items():
            for store in self.stores():
                taken = min(count, store.get(kind, 0))
                if taken:
                    store[kind] -= taken
                    count -= taken
                    if not store[kind]:
                        del store[kind]
        return True

    # ---- What's on the bench ----

    def yours(self):
        """The guns you're carrying."""
        return self.game.gun_range.arms()["carried"]

    def spec(self, gun):
        """How your own one handles, with its parts on."""
        spec = dict(self.game.gun_range.guns[gun])
        fitted = [self.mods[mod] for mod, on in self.fitted.get(gun, {}).items() if on]
        for mod in fitted:
            for name, times in mod.get("times", {}).items():
                spec[name] = round(spec[name] * times) if name == "magazine" else round(spec[name] * times, 3)
            for name, new in mod.get("sets", {}).items():
                spec[name] = dict(spec.get(name, {}), **new)
        if fitted:
            spec["parts"] = [box for mod in fitted for box in mod["part"][gun]]
        return spec

    def page(self):
        """The gun you're working on: each has a page. None if you have no guns."""
        yours = self.yours()
        return self.gun if self.gun in yours else yours[0] if yours else None

    def pages(self):
        return {self.name(gun): gun for gun in self.yours()}

    def name(self, gun):
        return self.game.gun_range.guns[gun]["name"]

    def rows(self):
        """What you can make for it: { text, note, price, can, make }."""
        gun, have, rows = self.page(), self.ore(), []
        if gun in self.takes_rounds:
            for load in self.loads.values():
                count = self.rounds.get(gun, {}).get(load["id"], 0)
                rows.append(self.row(load, have, ". " + self.words["have"].format(count=count) if count else ""))
        for mod in self.mods.values():
            if gun in mod["part"]:
                row, on = self.row(mod, have), self.fitted.get(gun, {}).get(mod["id"])
                rows.append(row if on is None else dict(row, price="take off" if on else "put on", can=True))
        return rows

    def row(self, thing, have, more=""):
        return {"text": thing["name"], "note": thing["note"] + more, "make": thing["id"],
                "price": ", ".join(f"{count} {kind}" for kind, count in thing["ore"].items()),
                "can": all(have.get(kind, 0) >= count for kind, count in thing["ore"].items())}

    def about(self):
        """The line above the rows."""
        if not self.yours():
            return self.words["no_guns"]
        ore = ", ".join(f"{count} {kind}" for kind, count in self.ore().items()) or "none"
        return f"{self.message or self.words['about']} {self.words['ore'].format(ore=ore)}"

    def choose(self, index):
        rows = self.rows()
        if 0 <= index < len(rows):
            self.index = index
            make = rows[index]["make"]
            self.message = (self.make_rounds if make in self.loads else self.fit)(self.page(), make)

    def make_rounds(self, gun, load_id):
        load, mine = self.loads[load_id], self.rounds.setdefault(gun, {})
        count = self.game.gun_range.guns[gun]["magazine"] * load["magazines"]
        if mine.get(load_id, 0) + count > MOST:
            return self.words["full"]
        if not self.pay(load["ore"]):
            return self.words["no_ore"]
        mine[load_id] = mine.pop(load_id, 0) + count          # The last ones you made go in first
        return self.words["made"].format(count=count, load=load["name"].lower(), gun=self.name(gun))

    def fit(self, gun, mod_id):
        mod, mine = self.mods[mod_id], self.fitted.setdefault(gun, {})
        if mod_id not in mine and not self.pay(mod["ore"]):
            return self.words["no_ore"]
        mine[mod_id] = not mine.get(mod_id, False)
        return self.words["fitted" if mine[mod_id] else "off"].format(mod=mod["name"], gun=self.name(gun))

    # ---- What the 3D client hears and says ----

    def tell(self):
        """What's in your guns, all the time. The first load of each is the one that's shot first."""
        return {"rounds": {gun: [[load, count] for load, count in reversed(list(loads.items())) if count] for gun, loads in self.rounds.items()},
                "fitted": self.fitted}

    def hear(self, message):
        """You shot some of your own rounds: {"gun", "load", "used": how many}. Returns False if it made no sense."""
        gun, load, used = message.get("gun"), message.get("load"), message.get("used")
        mine = self.rounds.get(gun, {}) if isinstance(gun, str) and isinstance(load, str) else {}
        if load not in mine or type(used) is not int or used < 1:
            return False
        mine[load] = max(0, mine[load] - used)
        if not mine[load]:
            del mine[load]
        return True

    # ---- The flat game's screen ----

    def key(self, key):
        """Returns False when you're done here."""
        count = len(self.rows())
        if key in (pygame.K_ESCAPE, pygame.K_q, pygame.K_e):
            return False
        if key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_TAB):
            yours = self.yours()
            if yours:
                self.turn_to(yours[(yours.index(self.page()) + (-1 if key == pygame.K_LEFT else 1)) % len(yours)])
        elif key in (pygame.K_UP, pygame.K_DOWN) and count:
            self.index = (self.index + (1 if key == pygame.K_DOWN else -1)) % count
        elif key == pygame.K_RETURN:
            self.choose(self.index)
        return True

    def turn_to(self, gun):
        self.gun, self.index, self.message = gun, 0, ""

    def draw(self, screen, font):
        width, height = screen.get_size()
        box = pygame.Rect(100, 90, width - 200, height - 240)
        pygame.draw.rect(screen, (10, 14, 24), box)
        pygame.draw.rect(screen, (110, 170, 200), box, 2)
        for i, (name, gun) in enumerate(self.pages().items()):
            screen.blit(font.render(name, True, (255, 220, 130) if gun == self.page() else (150, 160, 170)), (box.x + 20 + i * 140, box.y + 18))
        screen.blit(font.render(self.about(), True, (190, 205, 215)), (box.x + 20, box.y + 46))
        rows, fits = self.rows(), (box.height - 130) // 26
        top = max(0, self.index - fits + 1)
        for i, row in enumerate(rows[top:top + fits]):
            y = box.y + 82 + i * 26
            if top + i == self.index:
                pygame.draw.rect(screen, (50, 70, 100), (box.x + 12, y - 4, box.width - 24, 25))
            screen.blit(font.render(f"{row['text']}. {row['note']}", True, (255, 255, 255) if row["can"] else (120, 125, 135)), (box.x + 20, y))
            price = font.render(row["price"], True, (255, 220, 130))
            screen.blit(price, (box.right - 24 - price.get_width(), y))
        keys = font.render("Left/Right: Gun | Up/Down: Choose | Enter: Make it | E: Close", True, (150, 170, 180))
        screen.blit(keys, keys.get_rect(center=(box.centerx, box.bottom - 22)))

    # ---- Saving ----

    def save(self):
        return {"rounds": self.rounds, "fitted": self.fitted}

    def load(self, data):
        data = data or {}
        self.rounds = {gun: {load: count for load, count in loads.items() if load in self.loads and count > 0}
                       for gun, loads in data.get("rounds", {}).items()}
        self.fitted = {gun: {mod: bool(on) for mod, on in mods.items() if mod in self.mods and gun in self.mods[mod]["part"]}
                       for gun, mods in data.get("fitted", {}).items()}
