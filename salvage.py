# Asteroid Frontier RPG
# Salvage: heaps you can dig through in the junkyard on Luna, and what you find in them.
#
# A heap is the letter & on a map, in any place. Most of the time there's scrap metal in it, which you carry like ore.
# Now and then it's a piece of furniture that no shop sells: "salvage" in assets/data/furniture.json. That goes aboard your
# ship, like anything you buy away from home: home.py. A heap you've been through has nothing new until the next day.
# awakening.py calls prompt() and dig(), beside the veins. The words are in assets/data/salvage.json.

import json
import os
import random

import art
from residents import DAY_SECONDS

HEAP = "heap"              # A heap's tile_type, for the letter &.
TILE = 32

# ---- Things to tune ----
DIG_BATTERY = 3            # Percent used each time.
REST = DAY_SECONDS         # Seconds until a heap has something new.
PIECE_CHANCE = .15         # How often it's a piece and not scrap.
DRY_SPELL = 6              # After this many heaps with only scrap, the next one has a piece for certain.
SCRAP = (("iron", 5), ("iron", 5), ("copper", 4), ("titanium", 2))      # One of these, when it's scrap.
PICKED_COLOR = (60, 55, 50)


class Salvage:
    def __init__(self, game):
        self.game = game
        with open(os.path.join("assets", "data", "salvage.json"), encoding="utf-8") as file:
            self.words = json.load(file)["words"]
        self.load(None)

    def key(self, heap):
        """What a heap is called in the save: its place and its tile."""
        return f"{self.game.current_level['name']}:{heap.rect.x // TILE},{heap.rect.y // TILE}"

    def picked(self, heap):
        """Has it been gone through today?"""
        when = self.dug.get(self.key(heap))
        return when is not None and 0 <= self.game.nav.clock - when < REST

    def arrive(self):
        """Called whenever a map has loaded, and while you're there: every heap looks as it should."""
        for tile in self.game.current_level["objects"]:
            if getattr(tile, "tile_type", None) == HEAP:
                look = "scrap_heap_picked" if self.picked(tile) else "scrap_heap"
                if getattr(tile, "look", None) != look:
                    art.paint(self.game.current_level, tile, look, PICKED_COLOR)

    def prompt(self, heap):
        return self.words["picked" if self.picked(heap) else "dig"]

    def dig(self, heap):
        if self.picked(heap):
            self.say("picked")
            return
        # The same heap on the same day has the same in it, whether or not you load your game and try again
        luck = random.Random(f"{self.game.save_system.began} {self.digs} {self.key(heap)}")
        piece = self.piece(luck)
        kind, amount = luck.choice(SCRAP)
        ore = self.game.collected_resources
        if piece and not self.game.home.fits():
            self.say("no_room", name=piece["name"])
            return
        if not piece and self.game.cargo_used + amount > self.game.cargo_limit:
            self.say("full")
            return
        self.digs += 1
        self.dug[self.key(heap)] = self.game.nav.clock
        self.game.awakening.battery -= DIG_BATTERY
        self.arrive()
        if piece:
            self.dry = 0
            self.game.home.load_aboard(piece["id"])
            self.say("found", name=piece["name"])
        else:
            self.dry += 1
            ore[kind] = ore.get(kind, 0) + amount
            self.say("scrap", amount=amount, kind=kind)

    def piece(self, luck):
        """The furniture in this heap, or None. Something you don't have yet, as long as there is something."""
        if not self.game.homestead.powered or luck.random() >= PIECE_CHANCE and self.dry < DRY_SPELL:
            return None
        home = self.game.home
        pieces = [piece for piece in home.pieces.values() if piece.get("salvage")]
        yours = set(home.owned) | set(home.aboard) | {placed["id"] for placed in home.placed}
        return luck.choice([piece for piece in pieces if piece["id"] not in yours] or pieces)

    def say(self, words, **details):
        self.game.awakening.say(self.words[words].format(**details))

    # ---- Saving ----

    def save(self):
        return {"dug": dict(self.dug), "digs": self.digs, "dry": self.dry}

    def load(self, data):
        """Older saves have never been here."""
        data = data or {}
        self.dug, self.digs, self.dry = dict(data.get("dug", {})), data.get("digs", 0), data.get("dry", 0)
