# Asteroid Frontier RPG
# Boarding parties: pirates who have shot your hull to pieces, and come aboard for what's in the hold.
#
# This only happens in the 3D game, which says so by setting `client`. The flat one has nothing to shoot with, so there
# it's the tug, as before. It happens in your own cabin, and goes like this:
#   clamp    they lock on. You have a few seconds to draw a gun and find a corner
#   talk     they come in by the airlock, and want your gun away
#   load     you put it away, or never had one: they empty the hold, and nobody is hurt
#   fight    you didn't. Put it away at any time and they stop shooting, and load
#   offer    you're nearly done for. They hold fire, and ask once more
#   leave    they've got what they came for, or too many of them have given up. They go back out
# Nobody bleeds. A pirate who has had enough throws up their hands and runs for the airlock. If you fight on until your
# health is gone, that's the end of you: see dying.py.
#
# The 3D client walks them about, aims for them, and says who hit whom. What that costs is worked out here, and what
# they do next is up to their leader, in kriegsspiel.py, who knows only what somebody standing there could see.
# The crew is the same one until their ship is lost, so you'll meet them again.
# Numbers and words are in assets/data/boarding.json.

import json
import math
import os

from kriegsspiel import boarding_leader

DATA = os.path.join("assets", "data", "boarding.json")
SHIP = "ship_cabin"
READ = 6                   # Seconds that what they say stays on your visor
DRAWING = .8               # Seconds after they change their minds before one more shot of yours counts
MOST = 40                  # More hits than this in one message is a mistake


class Boarding:
    def __init__(self, game):
        self.game = game
        with open(DATA, encoding="utf-8") as file:
            data = json.load(file)
        self.rules, self.words, self.people, self.arms = data["rules"], data["words"], data["people"], data["arms"]
        self.client = False        # The 3D game can show a fight on foot
        self.load(None)

    @property
    def band(self):
        return self.game.space_travel.fleet.pirates

    @property
    def active(self):
        return bool(self.step)

    # ---- How it begins ----

    def begin(self, by):
        """Your hull is gone, and the ship that did it locks on."""
        ship, pick = self.game.space_travel.ship, self.game.space_travel.fleet.pick
        ship.hull_strength = max(ship.hull_strength, ship.max_hull * self.rules["hull_left"])
        self.by = by
        if not self.crew:
            self.crew = pick.sample(range(len(self.people)), self.rules["crew"])
        party = [self.crew[n] for n in range(pick.randint(*self.rules["party"]))]
        self.crew = self.crew[len(party):] + party          # The others come next time
        self.party = [dict(id=f"pirate_{n}", kit=f"pirate_{n}", does=self.people[n], state="coming",
                           health=self.arms[self.people[n]]["health"]) for n in party]
        self.quiet, self.gun = math.inf, False
        self.offered = self.beaten = False
        self.go("clamp", "clamp")
        self.game.enter_ship_cabin()

    def go(self, step, words=None):
        self.step, self.since = step, 0
        if words:
            self.say(words)

    def say(self, words, **fill):
        self.game.awakening.say(self.words[words].format(**fill))
        self.game.awakening.notice_time = READ

    def arrive(self):
        """Called whenever a map has loaded. You can't leave while they're aboard, but you can be carried off."""
        if self.active and self.game.current_level.get("name") != SHIP:
            self.over()

    def over(self):
        self.step, self.party, self.by, self.gun = "", [], None, False

    # ---- Each moment ----

    def still_in(self):
        return [one for one in self.party if one["state"] == "in"]

    def update(self, dt):
        if not self.active:
            return
        self.game.save_system.danger()            # Or your last save could be one with them aboard
        self.since += dt
        self.quiet += dt
        rules = self.rules
        if self.step == "clamp":
            if self.since > rules["clamp_seconds"]:
                for one in self.party:
                    one["state"] = "in"
                self.go("talk", "talk")
        elif self.step == "leave":
            if self.since > rules["leave_seconds"] or all(one["state"] == "gone" for one in self.party):
                self.gone()
        else:
            orders = boarding_leader(self.report(), rules)
            if orders != self.step:
                self.carry_out(orders)

    def report(self):
        """What their leader can see from the airlock. Nothing about your hold, or how you're feeling inside."""
        share = self.game.awakening.dying.share()
        return {"doing": self.step, "for": self.since, "quiet": self.quiet, "crew": len(self.party),
                "given_up": len(self.party) - len(self.still_in()), "gun_out": self.gun,
                "shot_at": self.quiet < (min(1, self.since - DRAWING) if self.step == "offer" else 1), "staggering": share < self.rules["offer_below"] and not self.offered}

    def carry_out(self, orders):
        before = self.step
        if orders == "fight":
            self.go("fight", "refused" if before == "offer" else "fight")
        elif orders == "offer":
            self.offered = True
            self.go("offer", "offer")
        elif orders == "load":
            self.go("load", "load")
        elif before == "load":
            taken = self.take_it_all()
            self.go("leave", "took" if taken else "empty")
        else:
            self.beaten = True
            self.go("leave", "beaten")

    def take_it_all(self):
        """The same as for anybody else they beat."""
        return self.band.rob_beaten(self.by)

    def gone(self):
        """The airlock shuts behind the last of them."""
        if self.beaten:
            credits = self.rules["left_behind"] * sum(one["health"] <= 0 for one in self.party)
            self.game.player.credits += credits
            self.band.beaten_off()
            self.say("won", credits=credits)
        self.over()

    # ---- What the 3D client says and hears ----

    def hear(self, message):
        """{"boarding": "event", ...} with any of these. Returns False if it made no sense.
             "gun": true          you have a gun in your hand, or false
             "shots": 2           you fired
             "hits": [[id, damage]]      you hit them
             "hurt": [id, ...]    they hit you, once for each
             "gone": [id, ...]    they're out of the airlock"""
        if not self.active or message.get("boarding") != "event":
            return False
        hits, hurt, gone = (message.get(name, []) for name in ("hits", "hurt", "gone"))
        if not all(isinstance(some, list) and len(some) <= MOST for some in (hits, hurt, gone)):
            return False
        if isinstance(message.get("gun"), bool):
            self.gun = message["gun"]
        if message.get("shots") or hits:
            self.quiet = 0
        for hit in hits:
            if isinstance(hit, list) and len(hit) == 2 and isinstance(hit[1], (int, float)) and math.isfinite(hit[1]):
                self.hit(hit[0], max(0, min(self.rules["most_damage"], hit[1])))
        for name in hurt:
            one = self.find(name)
            if one and one["state"] == "in" and self.step == "fight":
                if self.game.awakening.dying.hurt(self.arms[one["does"]]["damage"], "pirates"):
                    self.take_it_all()       # In case there's no save to go back to
                    self.over()
                    return True
        for name in gone:
            one = self.find(name)
            if one and self.step != "clamp" and (self.step == "leave" or one["state"] == "given up"):
                one["state"] = "gone"
        return True

    def find(self, name):
        return next((one for one in self.party if one["id"] == name), None)

    def hit(self, name, damage):
        one = self.find(name)
        if not one or one["state"] != "in" or self.step == "leave":
            return
        one["health"] -= damage
        if one["health"] <= 0:
            one["state"] = "given up"

    def tell(self):
        """What the 3D client needs, all the time: nothing unless somebody's aboard."""
        if not self.active:
            return None
        return {"step": self.step, "health": self.game.awakening.dying.share(), "arms": self.arms,
                "party": [{key: one[key] for key in ("id", "kit", "does", "state")} for one in self.party]}

    # ---- Saving. You can't save with them aboard, so it's only who they are ----

    def save(self):
        return {"crew": self.crew}

    def load(self, data):
        self.crew = list((data or {}).get("crew", []))
        self.since, self.quiet = 0, math.inf
        self.offered = self.beaten = False
        self.over()
