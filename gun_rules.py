# Asteroid Frontier RPG
# What shooting leads to, wherever you are. The 3D game does the shooting (gun_range.py has the guns), and says when you
# fired and who you hit. This decides what comes of it. The flat game has no shooting, so nothing here ever happens in it.
#
# Each place has a rule, in assets/data/gun_rules.json:
#   free     shoot what you like
#   ship     a stray shot can go through the hull. The patch it leaves is mended on a spacewalk, like any other
#   town     people duck, and remember it. You lose points with whoever runs the place, and in the end somebody stops you
# On Psyche nobody but #27 uses force ("law" in the file). People ask you kindly, once. Then #27 comes and warns you, once.
# After that #27 kills you, unless you let go of your gun in the few seconds it takes: see dying.py. Putting
# the gun away ends it at any time. #27 walks over in the 3D game only: in here #27 never leaves the spot the story needs.
# A place that isn't listed keeps the safety on. The gun shop has its own range, and isn't listed.
#
# Nobody but you can be killed, or even hurt. What it costs in points is in assets/data/faction_points.json.

import json
import os
import random

from factions import SHORT_NAMES
from gifts import who
from residents import DAY_SECONDS

# ---- Things to tune ----
QUIET_SECONDS = 10         # Shots closer together than this are one disturbance.
PATIENCE = 3               # Disturbances before somebody stops you. Hitting a person counts as two.
REMEMBER_DAYS = 2          # Township days that people bring it up for.
THROUGH = .3               # How likely one shot is to go through your ship's hull.
HOLE = .03                 # The share of the whole hull that costs.
SOUND_HULL = .4            # Below this share of it, you can't do any more damage. You'd still fly.
PATIENT = 3                # Seconds after they ask you before one more shot counts
COMING = 12                # Seconds #27 has to walk over, or to get hold of you. After that it happens anyway.
HEARD = 1.5                # Seconds after the warning before one more shot counts
STRIKE = 1                 # Seconds between
FORCE = .34                # and the share of your health each one takes
STANDS = 300               # Seconds without a shot until the warning is over and done with
SAVE_AFTER = 60            # Nothing is saved while #27 is after you, for this long after your last shot.
CHASED = ("coming", "warned", "force", "held")
READ = 7                   # Seconds that what #27 says stays on your visor.
MOST = 60                  # More shots than this in one message is a mistake.


class GunRules:
    def __init__(self, game):
        self.game = game
        with open(os.path.join("assets", "data", "gun_rules.json"), encoding="utf-8") as file:
            data = json.load(file)
        self.places, self.words = data["places"], data["words"]
        self.load(None)
        self.arrive()

    def place(self):
        level = self.game.current_level
        return self.places.get(level.get("name"), {}) if level else {}

    def arrive(self):
        """Called whenever a map has loaded. Whoever stopped you has gone back to work, but #27 comes along."""
        self.trouble, self.quiet, self.stopped = 0, 0, False
        if not self.law():
            self.step = ""
        elif self.step in ("coming", "force", "held"):
            self.go("coming" if self.step == "coming" else "force")

    def update(self, dt):
        self.quiet = max(0, self.quiet - dt)
        self.since += dt
        self.calm += dt
        if self.step in CHASED and self.calm < SAVE_AFTER:
            self.game.save_system.danger()          # Or your last save could be one where #27 has you
        if self.step == "coming" and self.since > COMING:
            self.warn()
        elif self.step == "force" and self.since > COMING:
            self.go("held")
        elif self.step == "held" and self.since > STRIKE:
            self.since = 0
            dying = self.game.awakening.dying
            if dying.hurt(dying.most * FORCE, "unit_27" if self.place().get("runs") else "unit_27_yard"):
                self.step = ""
        elif self.step in ("asked", "home", "warned") and self.calm > STANDS:
            self.step = ""

    # ---- #27 ----

    def law(self):
        """Who uses force here, if anybody. #27 has a part in the story until your home has power."""
        return self.place().get("law") if self.game.homestead.powered else None

    def go(self, step, words=None):
        self.step, self.since = step, 0
        if words:
            self.game.awakening.say(self.words[words])
            self.game.awakening.notice_time = READ

    def warn(self):
        self.go("warned", "warning")

    def keep_order(self, hit):
        """One more shot, or several at once. hit: whether it was somebody who hadn't been yet. Returns True if you're asked to stop."""
        self.calm = 0
        if not self.step:
            self.go("asked")
            return True
        if self.step == "asked" and (hit or self.since > PATIENT):
            self.go("coming")
        elif self.step == "home" or self.step == "warned" and self.since > HEARD:
            self.go("force", "force")
        return False

    def answer(self, message):
        """{"law": "here"}: #27 has reached you. {"law": "holstered"}: you have no gun in your hand."""
        said = message.get("law")
        if said == "here" and self.step == "coming":
            self.warn()
        elif said == "here" and self.step == "force":
            self.go("held")
        elif said == "holstered" and self.step == "warned":
            self.go("home")
        elif said == "holstered" and self.step in ("force", "held"):
            self.go("home", "let_go")
        else:
            return False
        return True

    def tell(self):
        """What the 3D client needs to know, all the time."""
        place = self.place()
        return {"rule": place.get("rule", ""), "stopped": self.stopped, "guard": place.get("guard", ""),
                "law": {"id": self.law(), "step": self.step, "health": self.game.awakening.dying.share()} if self.law() else None}

    def hear(self, message):
        """You fired: {"shots": how many, "hit": [the ids of whoever you hit]}. Returns False if it made no sense."""
        shots, hit = message.get("shots"), message.get("hit", [])
        if type(shots) is not int or not 0 < shots <= MOST or not isinstance(hit, list):
            return False
        rule = self.place().get("rule")
        if not rule or self.stopped:
            return False
        if rule == "ship":
            self.through_the_hull(shots)
        elif rule == "town":
            self.in_town([npc for npc in self.game.floors.everybody() if getattr(npc, "id", None) in hit])
        return True

    # ---- In your ship ----

    def through_the_hull(self, shots):
        ship = self.game.space_travel.ship
        through = sum(random.random() < THROUGH for _ in range(shots))
        left = max(min(ship.hull_strength, ship.max_hull * SOUND_HULL), ship.hull_strength - through * HOLE * ship.max_hull)
        if left < ship.hull_strength:
            ship.hull_strength = left        # hull_patches.py turns what's missing into patches
            self.game.awakening.say(self.words["hull"])

    # ---- Where people are ----

    def in_town(self, hit):
        """hit: the people you hit, who are fine, and not happy."""
        fresh = self.quiet <= 0
        self.quiet = QUIET_SECONDS
        hit = [npc for npc in hit if who(npc) not in self.hit_now] if not fresh else hit
        if fresh:
            self.hit_now = set()
        law = self.law()
        asked = self.keep_order(bool(hit)) if law else False
        if not fresh and not hit:
            return
        today = self.today()
        for npc in self.game.floors.everybody():         # They all heard it
            if getattr(npc, "id", None):
                before = self.seen.get(who(npc), {})
                was_hit = npc in hit or before.get("hit", False) and today - before["day"] < REMEMBER_DAYS
                self.seen[who(npc)] = {"day": today, "hit": was_hit, "at": self.game.current_level["name"]}
        self.hit_now |= {who(npc) for npc in hit}
        self.trouble += (1 if fresh else 0) + (1 if hit else 0)
        place = self.place()
        lost = (self.lose("shots_fired") if fresh else 0) + (self.lose("shot_somebody") if hit else 0)
        self.stopped = not place.get("law") and self.trouble >= PATIENCE
        text = place.get("stop", self.words["stop"]) if self.stopped or asked else self.words["hit" if hit else "shots"]
        if asked and hit:
            text = self.words["hit"] + " " + text
        if self.step in ("force", "held"):               # #27 is talking
            return
        if lost:
            text += f" ({lost:+d} {SHORT_NAMES[place['runs']]})"
        self.game.awakening.say(text)

    def lose(self, what):
        """Points with whoever runs the place, if anybody does. Returns how many, which is below zero."""
        faction, points = self.place().get("runs"), self.game.player.reputation
        if not faction:
            return 0
        before = points[faction]
        self.game.factions.award(f"{what}:{faction}")
        return points[faction] - before

    def today(self):
        return int(self.game.nav.clock // DAY_SECONDS)

    def add_to(self, npc, tree):
        """They bring it up first, for a few days."""
        seen = self.seen.get(who(npc))
        start = tree.get_node("start")
        if who(npc) == self.place().get("law") and self.step not in ("warned", "home"):
            return
        if not start or not seen or not 0 <= self.today() - seen["day"] < REMEMBER_DAYS:
            return
        start.text = self.line(who(npc), seen) + " " + start.text

    def line(self, person, seen):
        words = self.words
        if person == self.place().get("law"):
            return words["warned"]
        own = words["own"].get(person)
        if own and own.get("at", seen["at"]) == seen["at"]:
            return own["line"]
        if person in words["robot_ids"]:
            return words["robots"]
        lines = words["remember_hit" if seen["hit"] else "remember"]
        return lines[sum(map(ord, person)) % len(lines)]

    # ---- Saving ----

    def save(self):
        return {"seen": self.seen}

    def load(self, data):
        self.seen = {person: dict(seen) for person, seen in (data or {}).get("seen", {}).items()}     # Person -> the day, whether you hit them, and where
        self.hit_now = set()
        self.step, self.since, self.calm = "", 0, STANDS       # How far it has gone with #27, and seconds since that and since your last shot
