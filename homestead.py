# Asteroid Frontier RPG
# Chapter three: a home of your own. Stake a claim, carve it out, fit a door, connect the power.
#
# The plot is drawn on assets/maps/psyche_township.csv with three letters:
#   K = rock you can carve    L = rock where the door goes    O = power meter
# The words the player reads are in assets/dialogues/chapter_three.json.

import json
import math
import os

# ---- Things to tune ----
CLAIM_PRICE = 300          # Credits for the plot.
DOOR_IRON = 12             # Carving gives you more than enough.
HOOKUP_PRICE = 150         # Credits to join the township's power.
HOME_CHARGE_PRICE = 0.1    # Credits for 1% of charge at home. The cheapest anywhere.
CARVE_BATTERY = 1          # Percent used for each piece of rock.
CARVE_IRON = 1             # Iron you get from each piece.

TOWN = "psyche_township"
TILE = 32
REACH = TILE * 1.5
CARGO_LIMIT = 100
FLOOR_COLOR = (50, 50, 50)
DOOR_COLOR = (150, 75, 0)
LIT_FLOOR_COLOR = (92, 78, 52)
LIT_METER_COLOR = (90, 220, 120)


class Homestead:
    def __init__(self, game):
        self.game = game
        with open(os.path.join("assets", "dialogues", "chapter_three.json"), encoding="utf-8") as file:
            self.words = json.load(file)["homestead"]
        self.plot = []           # The K, L and O tiles, when you're in town.
        self.load(None)

    # ---- The state of things ----

    def offered(self):
        """Gus has to agree to it first."""
        return self.game.scenes.happened("gus_offered_claim")

    def rock(self):
        """Pieces still to carve."""
        return [tile for tile in self.plot if tile.tile_type in "kl" and self.spot(tile) not in self.carved]

    def spot(self, tile):
        return (tile.rect.x // TILE, tile.rect.y // TILE)

    def iron(self):
        return self.game.collected_resources.get("iron", 0)

    def goal(self):
        """The next thing to do, explained in the quest log."""
        goals = self.words["goals"]
        credits = self.game.player.credits
        if not self.offered() or self.powered:
            return ""
        if not self.claimed:
            step = "claim" if credits >= CLAIM_PRICE else "save_up"
            return goals[step].format(have=credits, price=CLAIM_PRICE)
        if not self.carving_done:
            left = len(self.rock()) if self.plot else "some"
            return goals["carve"].format(left=left)
        if not self.door:
            return goals["door"].format(have=self.iron(), amount=DOOR_IRON)
        step = "power" if credits >= HOOKUP_PRICE else "save_up_power"
        return goals[step].format(have=credits, price=HOOKUP_PRICE)

    # ---- Drawing the plot as it is now ----

    def arrive(self):
        """Called whenever a new map has loaded."""
        self.plot = []
        if self.game.current_level["name"] == TOWN:
            self.plot = [tile for tile in self.game.current_level["walls"] if tile.tile_type in ("k", "l", "o")]
            self.show()

    def show(self):
        """Open up carved rock, and colour everything to match."""
        for tile in self.plot:
            if tile.tile_type == "o":
                if self.powered:
                    tile.image.fill(LIT_METER_COLOR)
            elif self.spot(tile) in self.carved:
                self.game.current_level["walls"].remove(tile)     # You can walk here now
                if tile.tile_type == "l" and self.door:
                    tile.image.fill(DOOR_COLOR)
                else:
                    tile.image.fill(LIT_FLOOR_COLOR if self.powered else FLOOR_COLOR)

    # ---- Using things with E ----

    def nearest(self):
        """The closest part of the plot that has something left to do, or None."""
        if not self.offered():
            return None
        if not self.claimed or not self.carving_done:
            choices = self.rock()
        else:
            choices = [tile for tile in self.plot if tile.tile_type == "o" or (tile.tile_type == "l" and not self.door)]
        here = self.game.player.rect.center
        choices = [tile for tile in choices if math.dist(tile.rect.center, here) < REACH]
        return min(choices, key=lambda tile: math.dist(tile.rect.center, here), default=None)

    def prompt(self):
        """What pressing E would do here."""
        tile = self.nearest()
        if not tile:
            return ""
        if not self.claimed:
            return f"Press E to stake your claim ({CLAIM_PRICE} credits)"
        if not self.carving_done:
            return "Press E to carve"
        if tile.tile_type == "l":
            return f"Press E to fit a door: {DOOR_IRON} iron (you have {self.iron()})"
        if not self.powered:
            return f"Press E to connect the power ({HOOKUP_PRICE} credits)"
        return f"Press E to charge at home ({HOME_CHARGE_PRICE:g} cr per 1%)"

    def use(self):
        """E was pressed. Returns True if there was something here to use."""
        tile = self.nearest()
        if not tile:
            return False
        if not self.claimed:
            self.claim()
        elif not self.carving_done:
            self.carve(tile)
        elif tile.tile_type == "l":
            self.fit_door()
        elif not self.powered:
            self.connect_power()
        else:
            self.game.awakening.charge(HOME_CHARGE_PRICE)
        return True

    def pay(self, price):
        """Returns True if you could afford it."""
        if self.game.player.credits < price:
            self.say(f"This costs {price} credits. You have {self.game.player.credits}.")
            return False
        self.game.player.credits -= price
        return True

    def claim(self):
        if self.pay(CLAIM_PRICE):
            self.claimed = True
            self.tell("claimed")

    def carve(self, tile):
        self.carved.append(self.spot(tile))
        self.game.awakening.battery -= CARVE_BATTERY
        ore = self.game.collected_resources
        if sum(ore.values()) + CARVE_IRON <= CARGO_LIMIT:
            ore["iron"] = self.iron() + CARVE_IRON
        self.show()
        left = len(self.rock())
        self.say(f"{left} to go. {self.iron()} iron carried.")
        if left == 0:
            self.carving_done = True
            self.tell("carved")

    def fit_door(self):
        if self.iron() < DOOR_IRON:
            self.say(f"A door takes {DOOR_IRON} iron. You have {self.iron()}.")
            return
        ore = self.game.collected_resources
        ore["iron"] -= DOOR_IRON
        if ore["iron"] == 0:
            del ore["iron"]
        self.door = True
        self.show()
        self.tell("door")

    def connect_power(self):
        if not self.door:
            self.say("Fit a door first, or you'll be heating the whole township.")
        elif self.pay(HOOKUP_PRICE):
            self.powered = True
            self.game.dialogue_manager.game_flags["has_home"] = True
            self.show()
            self.tell("home")
            # What you told Ruby you wanted comes back to you here
            for want in ("want_past", "want_lights", "want_home", "want_unsure"):
                if self.game.scenes.happened(want):
                    self.tell("home_" + want)
            self.tell("home_last")

    # ---- Telling the player ----

    def say(self, text):
        self.game.awakening.say(text)

    def tell(self, words):
        self.game.awakening.notice_time = 0
        self.game.awakening.story += self.words[words]

    # ---- Saving ----

    def save(self):
        return {"claimed": self.claimed, "carved": self.carved, "carving_done": self.carving_done,
                "door": self.door, "powered": self.powered}

    def load(self, data):
        """Older saves have no data: nothing claimed yet."""
        data = data or {}
        self.claimed = data.get("claimed", False)
        self.carved = [tuple(spot) for spot in data.get("carved", [])]
        self.carving_done = data.get("carving_done", False)
        self.door = data.get("door", False)
        self.powered = data.get("powered", False)
