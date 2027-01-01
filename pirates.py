# Asteroid Frontier RPG
# Pirates: a band of ships that want your ore, and would rather not be shot for it.
#
# Where they wait is up to their captain, in kriegsspiel.py. This is what happens when they find you:
#   demand   they come alongside and ask. Stop your engines and they take a share, without firing
#   fight    you kept going, or shot at them. They circle you and fire
#   last     your hull is nearly gone: they hold fire and ask again. Stop, and they take the whole hold but leave you flying
#   done     they've got what they wanted, or given up on you. They leave you alone for a while
# Fight on to the end and it's the tug, as for anybody else who shoots you down, with your hold empty.
# They can't see into your hold, so they stop you even if it's empty. They keep away from ports, from pilots whose home
# has no power yet, and from anybody their backer likes.
#
# A pirate that's shot down spills its hold, with whatever it took from you if it hasn't sold it yet.
# Numbers and words are in assets/data/pirates.json, the ship itself in space_factions.json.

import json
import math
import os

from kriegsspiel import Umpire, route_near
from space_npcs import FactionShip

DATA = os.path.join("assets", "data", "pirates.json")
ASKING = ("demand", "last")
LOOK_SECONDS = 1           # How often they note who's about
BESIDE_IT = 750            # Within this, you see who says it
CIRCLE = .6                # How far round you they try to get, in radians, while they fire


class Pirate(FactionShip):
    sprints_after = False      # You can outrun it with better engines

    def reset(self):
        super().reset()
        self.hold = {}         # Ore it has taken and not sold yet
        self.told = False      # Whether you've heard that a patrol has it on the run
        self.goods = {}        # And a freighter's cargo: see trade.py

    def post(self, dt, nav):
        kind = self.path[0]
        side = 1 if self.number % 2 else -1
        drift = self.fleet.clock / 6 + self.number * math.pi
        if kind == "hide":                    # ["hide", how far from the Sun, which way in degrees]
            from sun import Sun
            x, y = getattr(self.fleet.space, "sun", None).pos if getattr(self.fleet.space, "sun", None) else Sun().pos
            angle = math.radians(self.path[2])
            x, y = x + self.path[1] * math.cos(angle), y + self.path[1] * math.sin(angle)
        elif kind == "ambush":                # ["ambush", place, place, how far along]
            (ax, ay), (bx, by) = nav.space_position(self.path[1]), nav.space_position(self.path[2])
            length = max(1, math.dist((ax, ay), (bx, by)))
            x, y = ax + (bx - ax) * self.path[3], ay + (by - ay) * self.path[3]
            x, y = x - (by - ay) / length * 130 * side, y + (bx - ax) / length * 130 * side     # One on each side
        else:
            return super().post(dt, nav)
        return (x + 60 * math.cos(drift), y + 60 * math.sin(drift))

    def home(self, nav):
        """A new crew sets out from their hideout, never beside you."""
        self.path = self.fleet.pirates.hideout()
        super().home(nav)

    def choose(self, player, rules):
        band = self.fleet.pirates
        self.provoked = False                 # The band decides together: see Band
        worn = self.hull < self.stats["hull"] * rules["fights"]["break_off_at"]
        if self.fleeing:
            return None
        # A patrol that's shooting at it comes first
        if isinstance(self.attacker, FactionShip) and self.attacker.alive and self.range_to(self.attacker) < self.stats["sensor"]:
            if worn:
                self.fleeing, self.target = True, None
                return None
            return self.attacker
        if band.after_you():
            return player
        if self.hold or self.goods or band.state == "done":
            return None                       # Going home with it
        if self.target is player:
            self.target = None
        target = super().choose(player, rules)
        trade = self.fleet.trade
        if trade and getattr(target, "kind", "") == "freighter" and not trade.haul_of(target.number):
            self.target = None                # Nothing aboard worth the trouble
            return None
        return target

    def may_fire(self):
        return self.target is not self.fleet.player or self.fleet.pirates.state == "fight"

    def stand(self, target, distance):
        """Where to fire from: it circles, so it's harder to hit."""
        if self.target is not self.fleet.player or self.fleet.pirates.state != "fight":
            return super().stand(target, distance)
        angle = math.atan2(self.pos[1] - target[1], self.pos[0] - target[0]) + (CIRCLE if self.number % 2 else -CIRCLE)
        keep = self.stats["range"] * .7
        return (target[0] + keep * math.cos(angle), target[1] + keep * math.sin(angle))


class Band:
    """The pirates together: what they're up to with you."""

    def __init__(self, fleet):
        self.fleet = fleet
        with open(DATA, encoding="utf-8") as file:
            data = json.load(file)
        self.rules, self.words = data["rules"], data["words"]
        self.umpire = Umpire(self, self.rules, fleet.pick)
        self.load(None)

    def ships(self):
        return [ship for ship in self.fleet.ships if isinstance(ship, Pirate)]

    def flying(self):
        return [ship for ship in self.ships() if ship.alive]

    def nearest(self):
        return min(self.flying(), key=lambda ship: ship.range_to(self.fleet.player), default=None)

    def go(self, state, words=None, by=None):
        self.state, self.since, self.stopped = state, 0, 0
        self.hull_then = self.hull()           # Yours, when this began
        if words:
            self.say(words, by)

    def say(self, words, by=None):
        self.fleet.tell_you(self.words[words], by or self.nearest())

    def after_you(self):
        return self.state in ("demand", "fight", "last")

    # ---- Orders from the captain ----

    def hideout(self):
        return ["hide"] + self.rules["hideout"]

    def carry_out(self, orders):
        path = ["ambush"] + orders["route"] + [orders["along"]] if orders["do"] == "ambush" else self.hideout()
        for ship in self.ships():
            ship.path = path

    def time_passed(self, seconds):
        """While you were on foot: they've had time to get where they're going, loot is sold, and lost ships are replaced,
        everybody's."""
        for ship in self.fleet.ships:
            if not ship.alive:
                ship.down_for += seconds
                if ship.down_for >= ship.stats.get("respawn_seconds", self.fleet.rules["fights"]["respawn_seconds"]):
                    ship.reset()
        for ship in self.ships():
            ship.placed = False
            if ship.alive:
                ship.hold, ship.goods = {}, {}

    def lose_one(self):
        """Lost to a patrol, out of your sight."""
        ship = self.flying()[0]
        ship.alive, ship.down_for, ship.hold, ship.goods = False, 0, {}, {}

    # ---- Who they let by ----

    def backer_likes_you(self):
        if self.backer is None:
            backers = self.rules["backers"]
            self.backer = self.fleet.pick.choices(list(backers), list(backers.values()))[0]
        return self.fleet.reputation().get(self.backer, 0) >= self.rules["backer_likes"]

    def by_a_port(self, nav):
        return any(math.dist(nav.space_position(place), self.fleet.player.pos) < self.rules["port_guns"] for place in nav.locations)

    def hunting(self):
        game = getattr(self.fleet.space, "game", None)
        return bool(game and game.homestead.powered)

    # ---- Each moment you fly ----

    def update(self, dt, nav):
        self.umpire.update(nav)
        self.now = nav.clock
        self.since += dt
        self.looked -= dt
        if self.looked <= 0:
            self.looked = LOOK_SECONDS
            self.look_about(nav)
        self.running()
        near = self.nearest()
        away = near.range_to(self.fleet.player) if near else math.inf
        if self.state == "":
            if away < self.rules["ask_within"] and near.placed and self.hunting() and not near.fleeing \
                    and not near.hold and not near.goods and not self.by_a_port(nav):
                if self.backer_likes_you():
                    self.go("done", "friend", near)
                else:
                    self.go("demand", "demand", near)
        elif self.state == "done":
            if self.since > self.rules["leave_you_seconds"]:
                self.go("")
        elif away > self.rules["give_up_beyond"] or self.by_a_port(nav):
            self.go("done")                    # You got away
        elif self.state in ASKING:
            self.asking(dt, near)
        elif not self.asked_twice and self.since > .5 and self.hull() < min(self.hull_then, self.rules["last_chance_hull"]):     # They've hurt you
            self.asked_twice = True
            self.go("last", "last", near)

    def hull(self):
        ship = self.fleet.space.ship
        return ship.hull_strength / getattr(ship, "max_hull", ship.hull_strength or 1)

    def seconds_left(self):
        """How long you have to stop, or None if they aren't asking."""
        return max(0, self.rules["answer_seconds"] - self.since) if self.state in ASKING else None

    def asking(self, dt, near):
        speed = math.hypot(*self.fleet.space.ship_velocity)
        if speed < self.rules["stopped_speed"]:
            self.stopped += dt
        else:
            self.stopped = 0
        if self.stopped >= self.rules["stopped_seconds"] and self.since >= self.rules["think_seconds"]:
            beaten = self.state == "last"
            taken = self.rob(self.rules["share"]["beaten" if beaten else "asked"], near)
            self.go("done", ("took_all" if beaten else "took_half") if taken else "empty", near)
        elif not self.stopped and self.since >= self.rules["answer_seconds"] and (
                speed > self.rules["slowing_speed"] or self.since >= self.rules["answer_seconds"] + self.rules["slowing_seconds"]):
            self.go("fight", "refused", near)

    def rob(self, share, by):
        """They take this share of each ore, and if it's all of it, everything else in the hold. Returns how much it came to."""
        cargo, taken = self.fleet.space.asteroid_field.collected_resources, 0
        for ore in list(cargo):
            amount = math.ceil(cargo[ore] * share)
            by.hold[ore] = by.hold.get(ore, 0) + amount
            cargo[ore] -= amount
            taken += amount
            if cargo[ore] <= 0:
                del cargo[ore]
        trade = self.fleet.trade
        if trade and share >= 1:               # The crates you'd picked up too, and your furniture: it all sells
            for pile in (trade.hold, trade.game.home.aboard):
                for piece, count in pile.items():
                    by.goods[piece] = by.goods.get(piece, 0) + count
                    taken += count
                pile.clear()
        if taken:
            self.umpire.pirates.tell("loot", [], self.now)
            self.carry_out({"do": "lie_low"})      # Off to sell it. The captain agrees at the next turn
        return taken

    def beat_you(self, by):
        """Your hull is gone, and a pirate did it. In the 3D game they come aboard for the hold: boarding.py. Otherwise
        they just take it, before the tug comes. Returns what the main game should do about it."""
        self.go("done")
        game = getattr(self.fleet.space, "game", None)
        if game and game.boarding.client:
            self.boarder = by
            return "boarded"
        return "pirates" if self.rob_beaten(by) else True

    def beaten_off(self):
        """A party that went aboard came back with nothing. Their captain hears about it, and they lie low."""
        self.umpire.pirates.tell("lost", route_near(self.fleet.nav, self.rules["routes"], self.fleet.player.pos, math.inf) or [], self.fleet.nav.clock)
        self.carry_out({"do": "lie_low"})

    def rob_beaten(self, by):
        return self.rob(self.rules["share"]["beaten"], by)

    def running(self):
        """One of them breaks off from a patrol where you can see it. The patrol tells you, or it's only a ship flying away."""
        for ship in self.flying():
            if not ship.fleeing:
                ship.told = False
                continue
            by, you = ship.attacker, self.fleet.player
            if ship.told or self.after_you() or not isinstance(by, FactionShip) or ship.range_to(you) > self.rules["hear_within"]:
                continue
            ship.told = True
            if by.faction in self.words["running"]:
                self.fleet.tell_you(self.words["running"][by.faction], by if by.range_to(you) < BESIDE_IT else None)

    def shot_at(self, ship, destroyed):
        """You hit one of them."""
        if destroyed:
            self.lost(ship, yours=True)
        elif self.state != "fight":
            self.go("fight", "refused", ship)
        if not self.flying():
            self.go("done")

    def lost(self, ship, yours=False):
        """One of them is shot down, by you or by a patrol. Its hold spills."""
        route = route_near(self.fleet.nav, self.rules["routes"], ship.pos, math.inf) if self.fleet.nav else []
        self.umpire.pirates.tell("lost", route, self.now, self.rules["news_travels"])
        spill = dict(ship.hold)
        if yours:
            for ore, (least, most) in self.rules["carries"].items():
                spill[ore] = spill.get(ore, 0) + self.fleet.pick.randint(least, most)
            if ship.hold:
                self.say("spilled", ship)
        self.fleet.spill(ship.pos, spill)
        if self.fleet.trade:
            self.fleet.trade.spill(ship.pos, ship.goods)
            self.fleet.trade.game.news.pirate_lost(route, self.now, yours)
        ship.hold, ship.goods = {}, {}
        if not self.flying():
            self.backer = None                 # The next crew has a backer of its own
            if getattr(self.fleet.space, "game", None):
                self.fleet.space.game.boarding.crew = []

    # ---- What they see and hear ----

    def look_about(self, nav):
        """Each ship notes who it can see, and on which route. That's all their captain gets."""
        for ship in self.flying():
            seen = [(other.pos, "patrol" if other.stats["damage"] > 0 else "prey") for other in self.fleet.ships
                    if other.alive and other.placed and not isinstance(other, Pirate)
                    and ship.range_to(other) < ship.stats["sensor"]]
            if ship.range_to(self.fleet.player) < ship.stats["sensor"]:
                seen.append((self.fleet.player.pos, "prey"))
            for pos, what in seen:
                route = route_near(nav, self.rules["routes"], pos, self.rules["route_width"])
                if route:
                    self.umpire.pirates.tell(what, route, nav.clock)
            if (ship.hold or ship.goods) and math.dist(ship.pos, ship.post(0, nav)) < 200 and ship.path[0] == "hide":
                ship.hold, ship.goods = {}, {}         # Sold
        for ship in self.flying():
            if any(other.alive and other.placed and other.stats["damage"] > 0 and not isinstance(other, Pirate) and other.range_to(ship) < other.stats["sensor"]
                   for other in self.fleet.ships):
                route = route_near(nav, self.rules["routes"], ship.pos, self.rules["route_width"])
                if route:                      # A patrol has seen it, and says so
                    self.umpire.tell_factions("pirates", route, nav.clock)

    def raiding(self, victim):
        """They've hit another ship: traffic control hears of it."""
        route = route_near(self.fleet.nav, self.rules["routes"], victim.pos, math.inf) if self.fleet.nav else None
        if route:
            self.umpire.raided(route, self.now)

    def got_cargo(self, ship, goods):
        """A freighter gave up its cargo to one of them. They're off to sell it."""
        ship.goods = dict(goods)
        self.umpire.pirates.tell("loot", [], self.now)
        self.carry_out({"do": "lie_low"})

    def launched(self, port, nav):
        """You've left port. Traffic control warns you if there's been a raid."""
        self.now = nav.clock
        if port:                                # Otherwise you only left the helm for a while
            self.go("")
            self.asked_twice = False
        for ship in self.ships():
            ship.attacker, ship.fleeing = None, False
        route = self.umpire.warning(nav.clock) if port else None
        if route and self.hunting():
            self.fleet.tell_you(self.words["traffic"].format(a=route[0].title(), b=route[1].title()))

    def docked(self, place, nav):
        """You've come into port. If your hold is full, somebody on the dock tells the pirates: you'll have to leave again."""
        cargo = sum(self.fleet.space.asteroid_field.collected_resources.values()) + self.fleet.space.asteroid_field.other_cargo()
        if cargo >= self.rules["loaded"] and self.hunting():
            self.umpire.pirates.tell("prey", [place], nav.clock, self.rules["news_travels"])

    # ---- Saving ----

    def save(self):
        return {"umpire": self.umpire.save(), "backer": self.backer,
                "ships": [{"alive": ship.alive, "down_for": ship.down_for, "hold": ship.hold, "goods": ship.goods} for ship in self.ships()]}

    def load(self, data):
        data = data or {}
        self.go("")
        self.asked_twice, self.now, self.looked = False, 0, 0
        self.backer = data.get("backer")
        for ship in self.ships():
            ship.reset()
            ship.placed = False
            ship.path = self.hideout()
        for ship, saved in zip(self.ships(), data.get("ships", [])):
            ship.alive, ship.down_for, ship.hold = saved["alive"], saved["down_for"], dict(saved["hold"])
            ship.goods = dict(saved.get("goods", {}))
        self.umpire.load(data.get("umpire"))
