# Asteroid Frontier RPG
# What shooting leads to, wherever you are. The 3D game does the shooting (gun_range.py has the guns), and says when you
# fired and who you hit. This decides what comes of it. The flat game has no shooting, so nothing here ever happens in it.
#
# Each place has a rule, in assets/data/gun_rules.json:
#   free     shoot what you like
#   ship     a stray shot can go through the hull. The patch it leaves is mended on a spacewalk, like any other
#   town     people duck, and remember it. You lose points with the faction that runs its security, and security comes for you
#
# Who that is, is in "security" in the same file, and each town place names one: security(place) tells anybody who asks.
# First you're asked kindly. Go on, and they walk over. Then it depends on what they do:
#   kill     #27, on all of Psyche. One warning, and after that #27 kills you, unless you let go of your gun in the few
#            seconds it takes: see dying.py. Putting the gun away ends it at any time
#   take     everybody else. They take the guns in your hands. Draw another, and you're shown out
# A gun they've taken is still yours, and still in your inventory: self.kept only says you can't draw it. That's never saved,
# and it's over as soon as you're in another place, however you got there. So you can't lose a gun.
# They walk over in the 3D game only: in here nobody leaves the spot the story needs.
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
REMEMBER_DAYS = 2          # Township days that people bring it up for.
THROUGH = .3               # How likely one shot is to go through your ship's hull.
HOLE = .03                 # The share of the whole hull that costs.
SOUND_HULL = .4            # Below this share of it, you can't do any more damage. You'd still fly.
PATIENT = 3                # Seconds after they ask you before one more shot counts
COMING = 12                # Seconds they have to walk over, or to get hold of you. After that it happens anyway.
HEARD = 1.5                # Seconds after the warning before one more shot counts
STRIKE = 1                 # Seconds between what #27 does to you
FORCE = .34                # and the share of your health each one takes
STANDS = 300               # Seconds without a shot until the warning is over and done with
GOODBYE = 3                # Seconds you see of being shown out
SAVE_AFTER = 60            # Nothing is saved while #27 is after you, for this long after your last shot.
CHASED = ("coming", "warned", "force", "held")
READ = 7                   # Seconds that what #27 says stays on your visor. Anybody else in security, too.
MOST_BURNED = 5            # Seconds of a beam on ore that the 3D game can report at once.
MOST = 60                  # More shots than this in one message is a mistake.


class GunRules:
    def __init__(self, game):
        self.game = game
        with open(os.path.join("assets", "data", "gun_rules.json"), encoding="utf-8") as file:
            data = json.load(file)
        self.places, self.words, self.securities = data["places"], data["words"], data["security"]
        self.load(None)
        self.arrive()

    def place(self):
        level = self.game.current_level
        return self.places.get(level.get("name"), {}) if level else {}

    def arrive(self):
        """Called whenever a map has loaded. Security stays behind, with nothing of yours. But all of Psyche is #27's."""
        self.quiet = 0
        name, now = (self.game.current_level or {}).get("name"), self.place().get("security")
        if self.kept and name != self.kept_at:
            self.kept = []
            self.speak("back")
        if not self.law() or now != self.whose:
            self.step = ""
        elif self.step in ("coming", "force", "held"):
            self.go("coming" if self.step == "coming" else "force")
        self.whose = now

    def update(self, dt):
        self.quiet = max(0, self.quiet - dt)
        self.since += dt
        self.calm += dt
        if self.law() and self.law()["does"] == "kill" and self.step in CHASED and self.calm < SAVE_AFTER:
            self.game.save_system.danger()          # Or your last save could be one where #27 has you
        if self.step == "coming" and self.since > COMING:
            self.reached(self.fired)
        elif self.step == "drawn" and self.since > COMING:
            self.go("out", "out")
        elif self.step == "out" and self.since > GOODBYE:
            self.show_out()
        elif self.step == "force" and self.since > COMING:
            self.go("held")
        elif self.step == "held" and self.since > STRIKE:
            self.since = 0
            dying = self.game.awakening.dying
            if dying.hurt(dying.most * FORCE, self.place().get("cause", self.law()["cause"])):
                self.step = ""
        elif self.step in ("asked", "home", "warned") and self.calm > STANDS:
            self.step = ""

    # ---- Security ----

    def security(self, place=None):
        """Who runs security in a place, whether they'd come for you now or not: {id, faction, who: {id, name, kit}, does},
        or None. faction is None where no faction does. Without a place, it's this one."""
        name = (self.places.get(place, {}) if place else self.place()).get("security")
        found = self.securities.get(name)
        return found and {"id": name, "faction": found.get("faction"), "who": found["who"], "does": found["does"]}

    def law(self):
        """Who comes for you here, if anybody. Not until your home has power: before that #27 has a part in the story, and
        nobody sells guns."""
        return self.securities.get(self.place().get("security")) if self.game.homestead.powered else None

    def go(self, step, words=None):
        self.step, self.since = step, 0
        if words:
            self.speak(words)

    def speak(self, words):
        """What they say, or if they have no words of their own for it, what's said everywhere."""
        own = (self.law() or {}).get("words", {})
        self.game.awakening.say(own.get(words) or self.words[words])
        self.game.awakening.notice_time = READ

    def reached(self, guns):
        """They're with you, and these are the guns in your hands."""
        if self.law()["does"] == "kill":
            self.go("warned", "warning")
            return
        yours = self.game.gun_range.arms()["carried"]
        guns = [gun for gun in yours if gun in guns]
        if not guns:                      # You've put it away, so that's that, until you fire again
            self.go("asked")
            return
        self.kept, self.kept_at = self.kept + guns, self.game.current_level["name"]
        self.go("taken", "take")

    def show_out(self):
        """Out of the way you came: to your ship if it's docked here, and otherwise next door."""
        self.step = ""
        ways = self.game.get_available_destinations()
        if ways:
            self.game.travel_to_location("ship_cabin" if "ship_cabin" in ways else ways[0])
        if self.kept:                     # There was no way out, so they give up
            self.kept = []
            self.speak("back")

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
        elif self.step == "taken":
            self.go("drawn")
        return False

    def answer(self, message):
        """{"law": "here", "guns": [ids]}: they've reached you, with these in your hands. {"law": "holstered"}: you have no
        gun in your hand. {"law": "drawn"}: you have one again."""
        said, guns = message.get("law"), message.get("guns", [])
        if said == "here" and self.step == "coming":
            self.reached(guns if isinstance(guns, list) else [])
        elif said == "drawn" and self.step == "taken":
            self.go("drawn")
        elif said == "here" and self.step == "drawn":
            self.go("out", "out")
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
        place, law = self.place(), self.law()
        return {"rule": place.get("rule", ""), "guard": place.get("guard", ""), "security": self.security(), "kept": self.kept,
                "law": dict(law["who"], does=law["does"], step=self.step, health=self.game.awakening.dying.share()) if law else None}

    def hear(self, message):
        """You fired: {"shots": how many, "hit": [the ids of whoever you hit], "guns": [with what]}. Returns False if it
        made no sense. With a beam on ore there's also "ore": [[x, y, seconds since you last said], ...], in tiles, and then
        "shots" can be 0."""
        shots, hit, ore = message.get("shots"), message.get("hit", []), message.get("ore", [])
        if not isinstance(ore, list) or not all(self.on_ore(one) for one in ore):
            return False
        if type(shots) is not int or not (0 if ore else 1) <= shots <= MOST or not isinstance(hit, list):
            return False
        rule = self.place().get("rule")
        if not rule:
            return False
        guns = message.get("guns")
        self.fired = guns if isinstance(guns, list) else []
        if any(self.game.gun_range.guns[gun].get("beam") for gun in self.game.gun_range.arms()["carried"]):
            for x, y, seconds in ore:
                self.game.awakening.burn((x, y), seconds)
        if not shots:
            return True
        if rule == "ship":
            self.through_the_hull(shots)
        elif rule == "town":
            self.in_town([npc for npc in self.game.floors.everybody() if getattr(npc, "id", None) in hit])
        return True

    def on_ore(self, one):
        return isinstance(one, list) and len(one) == 3 and type(one[0]) is int and type(one[1]) is int and \
            type(one[2]) in (int, float) and 0 < one[2] <= MOST_BURNED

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
        asked = self.keep_order(bool(hit)) if self.law() else False
        if not fresh and not hit:
            return
        today = self.today()
        for npc in self.game.floors.everybody():         # They all heard it
            if getattr(npc, "id", None):
                before = self.seen.get(who(npc), {})
                was_hit = npc in hit or before.get("hit", False) and today - before["day"] < REMEMBER_DAYS
                self.seen[who(npc)] = {"day": today, "hit": was_hit, "at": self.game.current_level["name"]}
        self.hit_now |= {who(npc) for npc in hit}
        lost = (self.lose("shots_fired") if fresh else 0) + (self.lose("shot_somebody") if hit else 0)
        text = self.place().get("ask") or self.law()["words"]["ask"] if asked else self.words["hit" if hit else "shots"]
        if asked and hit:
            text = self.words["hit"] + " " + text
        if self.step in ("force", "held", "out"):        # They're talking
            return
        if lost:
            text += f" ({lost:+d} {SHORT_NAMES[self.security()['faction']]})"
        self.game.awakening.say(text)

    def lose(self, what):
        """Points with the faction that runs security here, if one does. Returns how many, which is below zero."""
        faction, points = (self.security() or {}).get("faction"), self.game.player.reputation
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
        if self.killer(who(npc)) and self.step not in ("warned", "home"):
            return
        if not start or not seen or not 0 <= self.today() - seen["day"] < REMEMBER_DAYS:
            return
        start.text = self.line(who(npc), seen) + " " + start.text

    def killer(self, person):
        law = self.law()
        return bool(law) and law["does"] == "kill" and person == law["who"]["id"]

    def line(self, person, seen):
        words = self.words
        if self.killer(person):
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
        self.kept, self.kept_at, self.whose, self.fired = [], "", self.place().get("security"), []     # Guns security has taken from you, and where; whose place you're in; and what you last fired
        self.step, self.since, self.calm = "", 0, STANDS       # How far it has gone with security, and seconds since that and since your last shot
