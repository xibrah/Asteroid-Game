# Asteroid Frontier RPG
# Faction ships in space. Earth patrols, merchant ships, Martian cutters guarding a Rodgers freighter, Pallas privateers who
# skirmish with Earth, and township miners from Psyche. Shooting a faction's ships costs points with it, and
# a faction you've angered enough comes after you.
#
# Every number is in assets/data/space_factions.json. Points are kept in player.reputation, as for everything else.
# The ships themselves aren't saved: they're back on their paths when the game loads.
#
# Pirates are here too, but they answer to a captain: see pirates.py and kriegsspiel.py.
#
# How a ship decides what to do, each moment:
#   miners       never start a fight. Shot, they run from you and call for help.
#   escorts      (Martian cutters with the freighter) go after whoever shoots the freighter.
#   provoked     ships you've shot, and their friends nearby, fire back until you're out of reach.
#   hostile      factions attack you on sight. Wary ones shadow you and hail you.
#   enemies      (privateers and Earth's ships, pirates and everybody) fight each other, usually breaking off
#                at half hull. Damaged ships go home, and mend as they fly their paths.

import json
import math
import os
import random

import pygame

DATA = os.path.join("assets", "data", "space_factions.json")
SHORT_NAMES = {"earth": "Earth", "mars": "Mars", "pallas": "Pallas", "psyche_township": "Psyche", "pirates": "Pirate"}
BEAM_SECONDS = .15         # How long a shot stays on the screen
FLOAT_SECONDS = 2.5        # How long "Earth -2" floats up
NOTICE_SECONDS = 6         # How long what somebody tells you stays up
SPILL_SIZE = 5             # A lost ship's ore drifts in pieces of at most this much
SPILL_SECONDS = 40         # and for this long
HAIL_SECONDS = 20          # A wary ship hails you at most this often


def load():
    with open(DATA, encoding="utf-8") as file:
        return json.load(file)


class Player:
    """Your ship, as the faction ships see it: something to shoot at."""
    alive = True
    kind = "player"

    def __init__(self, space):
        self.space = space

    @property
    def pos(self):
        return tuple(self.space.ship_pos)


class FactionShip:
    sprints_after = True       # Hurries when what it's after is far off
    def __init__(self, fleet, number, entry, rules, pick):
        from ship import Ship
        self.fleet, self.number = fleet, number
        self.kind = entry["kind"]
        self.stats = rules["kinds"][self.kind]
        self.faction = entry.get("faction", self.stats["faction"])
        self.name = entry.get("name", self.stats["name"])
        self.ship = Ship(self.stats["layout"])
        style = entry.get("style", self.stats.get("style"))
        if style and style != self.ship.style:
            self.ship.style = style
            self.ship.create_ship_surface()
        self.size = max(self.ship.width, self.ship.height) * self.ship.tile_size * .45   # How close a shot must pass
        self.path = entry["path"]
        self.progress = number * 2.1       # Where along its path it starts: an angle, or 0 to 1
        self.going = 1
        self.pick = pick
        self.pos = (0, 0)
        self.angle = 0
        self.placed = False
        self.reset()

    def reset(self):
        self.hull, self.shield = self.stats["hull"], self.stats["shield"]
        self.alive = True
        self.down_for = 0
        self.target = None         # What it's shooting at: Player, or another FactionShip
        self.provoked = False      # You shot it (or a friend of its) and it's shooting back
        self.attacker = None       # Whoever shot it last
        self.fleeing = False
        self.to_the_end = False    # This fight goes on until a ship is shot down
        self.cooldown = self.pick.uniform(0, self.stats["cooldown"])
        self.hailed = -HAIL_SECONDS
        self.rock = None           # A miner's asteroid: the one it's flying to, or mining
        self.beaming = False       # Its mining beam is on the rock

    # ---- Where it should be ----

    def post(self, dt, nav):
        """Where its path puts it now, moving along the path."""
        kind = self.path[0]
        if kind == "circle" or kind == "mine":
            place, radius = self.path[1], self.path[2]
            if kind == "circle":
                self.progress += self.path[3] / radius * dt
                angle = self.progress
            else:
                angle = math.radians(self.path[3]) + .15 * math.sin(self.fleet.clock / 9 + self.number)
            x, y = nav.space_position(place)
            return (x + radius * math.cos(angle), y + radius * math.sin(angle))
        if kind == "between":
            haul = self.fleet.trade.haul_of(self.number) if self.kind == "freighter" and self.fleet.trade else None
            if haul:                      # Between hauls, it flies its own path
                (x1, y1), (x2, y2) = nav.space_position(haul["from"]), nav.space_position(haul["to"])
                along = self.fleet.trade.along(haul)
                return (x1 + (x2 - x1) * along, y1 + (y2 - y1) * along)
            (x1, y1), (x2, y2) = nav.space_position(self.path[1]), nav.space_position(self.path[2])
            length = max(1, math.hypot(x2 - x1, y2 - y1))
            self.progress += self.going * self.path[3] / length * dt
            if not 0 <= self.progress <= 1:
                self.going = -self.going
                self.progress = min(1, max(0, self.progress))
            return (x1 + (x2 - x1) * self.progress, y1 + (y2 - y1) * self.progress)
        # escort: beside and behind the ship it guards
        leader = self.fleet.ships[self.path[1]]
        right, back = self.path[2], self.path[3]
        a = math.radians(leader.angle)
        return (leader.pos[0] + right * math.cos(a) - back * math.sin(a),
                leader.pos[1] + right * math.sin(a) + back * math.cos(a))

    def out_of_the_sun(self, pos):
        """Nobody waits in the Sun's heat, wherever they were sent."""
        sun = getattr(self.fleet.space, "sun", None)
        return sun.clear(pos) if sun else pos

    def home(self, nav):
        """Where it comes back after being shot down."""
        self.placed = False
        self.pos = self.out_of_the_sun(self.post(0, nav))
        self.placed = True

    # ---- Fighting ----

    def take_hit(self, damage, by):
        """Shot. Returns True if that shot it down."""
        if not self.alive:
            return False
        if self.shield > 0:
            used = min(self.shield, damage)
            self.shield -= used
            damage -= used
        self.hull -= damage
        self.attacker = by
        if self.kind == "miner":
            self.fleeing = True
        if self.hull <= 0:
            self.alive = False
            self.down_for = 0
            self.target = None
            return True
        return False

    # ---- Mining ----

    def drop_rock(self):
        self.rock, self.beaming = None, False

    def can_mine(self):
        return "mine_rate" in self.stats

    def fights_with(self, other):
        """Whether they fight on sight, without you."""
        fights = self.fleet.rules["fights"]
        return other.kind in fights["enemies"].get(self.kind, []) and other.faction not in fights["spares"].get(self.kind, [])

    def enemy_near(self, player):
        """An enemy ship, or you if this faction is hostile, within its sensors."""
        if any(other.alive and self.fights_with(other) and self.range_to(other) < self.stats["sensor"] for other in self.fleet.ships):
            return True
        return self.fleet.attitude(self.faction) == "hostile" and self.range_to(player) < self.stats["sensor"]

    def mine(self, post, dt):
        """Look for an asteroid near its work area (or route) that nobody else has claimed, fly beside it, keep
        up with its drift and mine it away. A township miner looks within scan_range of its work area. A
        privateer looks within mine_scan_range of itself, but no further than max_detour from its route.
        Returns (where it wants to be, what it faces), or None if there's nothing to mine."""
        stats = self.stats
        reach = stats.get("max_detour", stats.get("scan_range"))
        look = stats.get("mine_scan_range")
        field = self.fleet.field()
        rocks = getattr(field, "asteroids", [])
        if self.rock is not None and (self.rock not in rocks or math.dist(post, (self.rock.x, self.rock.y)) > reach * 1.3):
            self.drop_rock()                      # Mined away, or too far from its patch or route
        if self.rock is None:
            taken = {id(other.rock) for other in self.fleet.ships if other is not self and other.rock is not None}
            free = [rock for rock in rocks if id(rock) not in taken and math.dist(post, (rock.x, rock.y)) < reach
                    and (look is None or math.dist(self.pos, (rock.x, rock.y)) < look)]
            if not free:
                return None
            self.rock = min(free, key=lambda rock: math.dist(self.pos, (rock.x, rock.y)))
        rock = self.rock
        here = (rock.x, rock.y)
        distance = max(1, math.dist(self.pos, here))
        keep = rock.size + stats["mine_distance"]
        goal = (rock.x + (self.pos[0] - rock.x) / distance * keep, rock.y + (self.pos[1] - rock.y) / distance * keep)
        # Keep up with its drift as well as closing in
        goal = (goal[0] + rock.velocity_x * 60 * dt, goal[1] + rock.velocity_y * 60 * dt)
        self.beaming = distance < rock.size + stats["beam_range"]
        if self.beaming and field.mine(rock, stats["mine_rate"] * dt):
            self.drop_rock()                      # Gone: look for the next one
        self.mine_goal = (goal, here)
        return goal, here

    # ---- What pirates do differently (pirates.py) ----

    def may_fire(self):
        return True

    def stand(self, target, distance):
        """Where to shoot from: a little inside its range."""
        keep = self.stats["range"] * .7
        return (target[0] + (self.pos[0] - target[0]) / distance * keep, target[1] + (self.pos[1] - target[1]) / distance * keep)

    def mend(self, dt):
        self.hull = min(self.stats["hull"], self.hull + self.fleet.rules["fights"]["repair_per_second"] * dt)

    def range_to(self, other):
        return math.dist(self.pos, other.pos)

    def choose(self, player, rules):
        """Who to shoot at, if anyone."""
        sensor = self.stats["sensor"]
        fights = rules["fights"]
        near_player = self.range_to(player) < sensor
        if self.provoked and self.range_to(player) > rules["attitude"]["provoked_until_out_of"]:
            self.provoked = False
        if self.attacker is player and not self.provoked and self.range_to(player) > rules["attitude"]["provoked_until_out_of"]:
            self.attacker = None
        if self.stats["damage"] <= 0:
            return None                                   # Miners and freighters never fight
        # Stay in a fight with a ship until it's down, out of reach, or this one breaks off
        if isinstance(self.target, FactionShip):
            if not self.target.alive or self.range_to(self.target) > sensor * 1.5:
                self.target = None
            elif not self.to_the_end and self.hull < self.stats["hull"] * fights["break_off_at"]:
                self.target = None
                self.fleeing = True
            else:
                return self.target
        # Guard the freighter
        if self.path[0] == "escort":
            leader = self.fleet.ships[self.path[1]]
            if leader.alive and leader.attacker and leader.attacker.alive and \
                    self.range_to(leader.attacker) < sensor * 1.5:
                if leader.attacker is player:
                    self.provoked = True
                return leader.attacker
        if near_player and (self.provoked or self.fleet.attitude(self.faction) == "hostile"):
            return player
        if self.fleeing:
            return None
        for other in self.fleet.ships:
            if other.alive and self.fights_with(other) and self.range_to(other) < sensor:
                if other.hull > other.stats["hull"] * fights["break_off_at"] or other.to_the_end:
                    self.to_the_end = self.pick.random() < fights["fight_to_the_end"]
                    other.to_the_end = other.to_the_end or self.to_the_end
                    return other
        return None

    def update(self, dt, nav, player, rules):
        if not self.alive:
            self.down_for += dt
            if self.down_for >= self.stats.get("respawn_seconds", rules["fights"]["respawn_seconds"]):
                self.reset()
                self.home(nav)
            return
        post = self.out_of_the_sun(self.post(dt, nav))
        if not self.placed:
            self.pos, self.placed = post, True
        self.target = self.choose(player, rules)
        speed = self.stats["speed"]
        goal, facing = post, None

        if self.target is not None:
            # Close to a little inside its range, facing whatever it shoots at
            tx, ty = self.target.pos
            distance = max(1, math.dist(self.pos, (tx, ty)))
            goal = self.stand((tx, ty), distance)
            facing = (tx, ty)
            self.cooldown -= dt
            if distance <= self.stats["range"] and self.cooldown <= 0 and self.may_fire():
                self.cooldown = self.stats["cooldown"]
                self.fleet.fire(self, self.target)
        elif self.fleeing:
            threat = self.attacker if self.attacker and self.attacker.alive else None
            if threat and self.range_to(threat) < self.stats["sensor"]:
                tx, ty = threat.pos
                distance = max(1, self.range_to(threat))
                goal = (self.pos[0] + (self.pos[0] - tx) / distance * 400, self.pos[1] + (self.pos[1] - ty) / distance * 400)
                speed *= 1.3
            else:
                self.fleeing = False                       # Safe: back to its path
        elif self.kind == "miner":
            work = self.mine(post, dt)
            if work:
                goal, facing = work
            else:
                self.mend(dt)                    # Waits at its work area
        elif self.can_mine() and not self.enemy_near(player) and self.mine(post, dt):
            goal, facing = self.mine_goal       # Between fights, Pallas mines (it's a miners' union)
        elif self.fleet.attitude(self.faction) == "wary" and self.range_to(player) < self.stats["sensor"]:
            # Shadow you, and say something
            px_, py_ = player.pos
            distance = max(1, self.range_to(player))
            goal = (px_ + (self.pos[0] - px_) / distance * 260, py_ + (self.pos[1] - py_) / distance * 260)
            facing = (px_, py_)
            if self.fleet.clock - self.hailed > HAIL_SECONDS:
                self.hailed = self.fleet.clock
                self.fleet.say(rules["words"]["wary"].get(self.faction, ""), self)
        else:
            # Flying its path: mend a little
            self.hull = min(self.stats["hull"], self.hull + rules["fights"]["repair_per_second"] * dt)

        if self.rock is not None and (self.fleeing or self.target is not None or not self.alive
                                      or (self.kind != "miner" and self.enemy_near(player))):
            self.drop_rock()                     # Fighting or running comes first
        sun = getattr(self.fleet.space, "sun", None)
        if sun:
            goal = sun.avoid(self.pos, goal)          # Round the Sun's heat, never through it

        # Move toward the goal
        dx, dy = goal[0] - self.pos[0], goal[1] - self.pos[1]
        distance = math.hypot(dx, dy)
        step = min(distance, speed * dt * (1 if distance < 600 or (self.target and not self.sprints_after) else 3))     # Hurries back if it's far behind
        if distance > 0:
            self.pos = (self.pos[0] + dx / distance * step, self.pos[1] + dy / distance * step)
        if facing:
            self.angle = math.degrees(math.atan2(facing[0] - self.pos[0], -(facing[1] - self.pos[1]))) % 360
        elif distance > .5:
            self.angle = math.degrees(math.atan2(dx, -dy)) % 360


class Fleet:
    """Every faction ship, and what happens when they shoot or are shot."""

    def __init__(self, space, rules=None, seed=None):
        self.space = space
        self.rules = rules or load()
        self.pick = random.Random(seed)
        self.player = Player(space)
        from pirates import Band, Pirate
        self.nav = None            # Known from the first moment you fly
        self.notice = None         # (what somebody tells you, the ship that said it or None, when it goes)
        self.clock = 0
        self.ships = [(Pirate if entry["kind"] == "pirate" else FactionShip)(self, n, entry, self.rules, self.pick)
                      for n, entry in enumerate(self.rules["fleet"])]
        self.pirates = Band(self)
        self.beams = []            # (from, to, colour, when it goes)
        self.floating = []         # (text, colour, where, when it goes)
        self.last_hit_points = {}  # faction: when you last lost points for a hit
        self.shot_down = False     # Your hull is gone: the main game tows you
        self.font = self.notice_font = None
        self.words = {}            # Labels already drawn once: (text, colour): picture

    # ---- Points and attitude ----

    @property
    def trade(self):
        return getattr(getattr(self.space, "game", None), "trade", None)

    def carry_out(self, orders, rules):
        """The factions' orders for their ships (kriegsspiel.py). "spare" in the fleet list says which ones take them."""
        for ship in self.ships:
            if ship.kind == "pirate":             # They have a captain of their own (pirates.py)
                continue
            usual, spare = self.rules["fleet"][ship.number]["path"], self.rules["fleet"][ship.number].get("spare")
            path = usual
            if spare == "patrol" and orders["earth"]["patrol"]:
                path = ["between"] + orders["earth"]["patrol"] + [rules["patrol_speed"]]
            elif spare == "raid" and orders["pallas"]["raid"]:
                path = ["between"] + orders["pallas"]["raid"] + [rules["raid_speed"]]
            elif usual[0] == "mine" and orders["psyche_township"]["stay_in"]:
                path = usual[:2] + [usual[2] / 2] + usual[3:]
            ship.path = path

    def robbed(self, freighter, robber):
        """A freighter lets its cargo go: robber is a ship, or None if you shot it down."""
        haul, taker = self.trade.haul_of(freighter.number), robber.faction if robber else "you"
        goods = self.trade.rob(haul, taker, self.nav.clock) if haul and self.nav else {}
        if haul and not freighter.alive and haul in self.trade.hauls:
            self.trade.hauls.remove(haul)             # It's gone, with whatever they left aboard
            self.trade.spill(freighter.pos, haul["goods"])
        if not goods:
            return
        if robber is None:
            self.trade.spill(freighter.pos, goods)
        elif robber.kind == "pirate":
            self.pirates.got_cargo(robber, goods)
        else:
            self.pirates.raiding(freighter)
        if robber and freighter.range_to(self.player) < freighter.stats["sensor"] * 3:
            self.tell_you(self.trade.words["radio"].get(taker, ""), freighter)

    def reputation(self):
        game = getattr(self.space, "game", None)
        return game.player.reputation if game else {}

    def attitude(self, faction):
        points = self.reputation().get(faction, 0)
        if points <= self.rules["attitude"]["hostile_at"]:
            return "hostile"
        if points < self.rules["attitude"]["wary_below"]:
            return "wary"
        return "neutral"

    def change_points(self, faction, points, where):
        if not points or faction not in self.reputation():
            return
        self.reputation()[faction] += points
        self.floating.append((f"{SHORT_NAMES.get(faction, faction)} {points:+d}", (255, 255, 255), where,
                              self.clock + FLOAT_SECONDS))

    def witnesses(self, ship):
        """Whose side saw what you did to this ship: itself if it still flies, others near enough, and a port. Pirates don't tell."""
        saw = {other.faction for other in self.ships if other.alive and other.placed and other.kind != "pirate"
               and (other is ship or other.range_to(ship) < other.stats["sensor"])}
        if self.trade and self.nav:
            saw |= {port["side"] for place, port in self.trade.ports.items()
                    if math.dist(self.nav.space_position(place), ship.pos) < self.rules["points"]["port_sees"]}
        return saw

    def player_hit(self, ship, destroyed):
        """You hit a faction ship: it costs points with its faction, and may please its enemies, once they know."""
        rules, changes = self.rules["points"], {}
        if destroyed:
            changes[ship.faction] = rules["destroy"]
        elif self.clock - self.last_hit_points.get(ship.faction, -10 ** 6) >= rules["hit_every_seconds"]:
            self.last_hit_points[ship.faction] = self.clock
            changes[ship.faction] = rules["hit"]
        for pleased, bonus in rules["enemy_bonus"].items():
            if pleased.startswith("_"):
                continue
            gain = bonus.get(ship.faction, {}).get("destroy" if destroyed else "hit", 0)
            if gain and (destroyed or self.clock - self.last_hit_points.get(("bonus", pleased), -10 ** 6) >= rules["hit_every_seconds"]):
                self.last_hit_points[("bonus", pleased)] = self.clock
                changes[pleased] = gain
        secret = self.let_them_know(ship, destroyed, {who: points for who, points in changes.items() if who in self.reputation()})
        if ship.kind == "pirate":
            self.pirates.shot_at(ship, destroyed)
            if secret and self.trade:
                self.trade.game.news.nobody_saw(secret)
            return
        if destroyed and ship.kind == "freighter" and self.trade:
            self.robbed(ship, None)
        # It shoots back, and so do its friends nearby
        ship.provoked = True
        for friend in self.ships:
            if friend.alive and friend.faction == ship.faction and \
                    friend.range_to(ship) < self.rules["attitude"]["allies_join_within"]:
                friend.provoked = True
        if ship.kind == "miner":
            self.call_for_help(ship)

    def let_them_know(self, ship, destroyed, changes):
        """Points for the factions that saw it, and later for the others if anybody did. Returns what nobody will hear of."""
        saw, rules = self.witnesses(ship), self.rules["points"]
        below = 0
        for faction in [faction for faction in changes if faction in saw]:
            self.change_points(faction, changes.pop(faction), (ship.pos[0], ship.pos[1] + below))
            below += 18
        if not changes:
            return {}
        if saw:
            self.space.game.factions.hear_later(changes, rules["word_travels"])
        if destroyed:
            self.floating.append((rules["seen_by_others" if saw else "seen_by_nobody"], (200, 200, 200),
                                  (ship.pos[0], ship.pos[1] + below), self.clock + FLOAT_SECONDS))
        return {} if saw else changes

    def call_for_help(self, miner):
        fights = self.rules["fights"]
        if self.clock - getattr(miner, "called", -10 ** 6) < HAIL_SECONDS:
            return
        miner.called = self.clock
        self.say(self.rules["words"]["help"], miner)
        for helper in self.ships:
            if helper.alive and helper.faction in fights["call_for_help"] and \
                    helper.range_to(miner) < fights["help_within"]:
                helper.provoked = True

    def say(self, words, ship):
        if words:
            self.floating.append((words, self.color(ship.faction), (ship.pos[0], ship.pos[1] - 40), self.clock + 4))

    def tell_you(self, words, by=None):
        """Something said to you over the radio, by a ship or by nobody you can see."""
        self.notice = (words, by, self.clock + NOTICE_SECONDS)

    def spill(self, where, ore):
        """Ore from a ship that's gone, drifting where you can pick it up."""
        from asteroid import ResourceParticle
        field = self.field()
        for kind, amount in ore.items():
            resource = field.resource_registry.get_resource(kind) if field else None
            while resource and amount > 0:
                bit = ResourceParticle(where[0], where[1], self.pick.uniform(-1, 1), self.pick.uniform(-1, 1), kind,
                                       resource.color, min(amount, SPILL_SIZE))
                bit.lifespan = SPILL_SECONDS * 60
                field.resource_particles.append(bit)
                amount -= bit.amount

    # ---- Shooting ----

    def fire(self, shooter, target):
        """A faction ship shoots. It may miss."""
        stats = self.rules["kinds"][shooter.kind]
        hit = self.pick.random() < stats["accuracy"]
        aim = target.pos if hit else (target.pos[0] + self.pick.uniform(-60, 60), target.pos[1] + self.pick.uniform(-60, 60))
        self.beams.append((shooter.pos, aim, self.color(shooter.faction), self.clock + BEAM_SECONDS))
        if not hit:
            return
        if target is self.player:
            self.hit_player(stats["damage"])
            if self.shot_down and shooter.kind == "pirate":
                self.shot_down = self.pirates.beat_you(shooter)
        else:
            down = target.take_hit(stats["damage"] * self.rules["fights"]["npc_damage"], shooter)
            if shooter.kind == "pirate":
                self.pirates.raiding(target)
            if self.trade and target.kind == "freighter" and shooter.faction in self.trade.words["radio"] \
                    and self.trade.haul_of(target.number) and target.hull < target.stats["hull"] * self.trade.rules["gives_up_at"]:
                self.robbed(target, shooter)
            if down and target.kind == "pirate":
                self.pirates.lost(target)

    def hit_player(self, damage):
        ship = self.space.ship
        if ship.shield_strength > 0:
            used = min(ship.shield_strength, damage)
            ship.shield_strength -= used
            damage -= used
        ship.hull_strength -= damage
        if ship.hull_strength <= 0:
            self.shot_down = True

    def player_shot(self, start, angle, length, damage):
        """Your shot, from start along angle. Returns how far it went if it hit a faction ship, else None."""
        a = math.radians(angle)
        for distance in range(0, int(length) + 1, 10):
            point = (start[0] + math.sin(a) * distance, start[1] - math.cos(a) * distance)
            for ship in self.ships:
                if ship.alive and math.dist(point, ship.pos) < ship.size:
                    destroyed = ship.take_hit(damage, self.player)
                    self.player_hit(ship, destroyed)
                    return distance
        return None

    # ---- Each moment ----

    def update(self, dt, nav):
        self.clock += dt
        self.nav = nav
        self.pirates.update(dt, nav)
        for ship in self.ships:
            ship.update(dt, nav, self.player, self.rules)
        self.beams = [beam for beam in self.beams if beam[3] > self.clock]
        self.floating = [text for text in self.floating if text[3] > self.clock]
        if self.notice and self.notice[2] < self.clock:
            self.notice = None

    def color(self, faction):
        return tuple(self.rules["colors"].get(faction, (220, 220, 220)))

    def draw(self, screen, camera_offset):
        width, height = screen.get_size()
        if not self.font:
            self.font = pygame.font.Font(None, 20)

        def words(text, color):
            if (text, color) not in self.words:
                self.words[(text, color)] = self.font.render(text, True, color)
            return self.words[(text, color)]

        def on_screen(pos):
            return (int(pos[0] - camera_offset[0]), int(pos[1] - camera_offset[1]))
        for ship in self.ships:
            if not ship.alive:
                continue
            x, y = on_screen(ship.pos)
            if not (-200 < x < width + 200 and -200 < y < height + 200):
                continue
            ship.ship.draw(screen, x, y, ship.angle)
            # Who it is, red if they're after you, and how hurt it is
            hostile = self.attitude(ship.faction) == "hostile" or ship.target is self.player
            color = tuple(self.rules["colors"]["hostile"]) if hostile else self.color(ship.faction)
            label = words(SHORT_NAMES.get(ship.faction, ship.faction), color)
            top = y - ship.size - 22
            screen.blit(label, (x - label.get_width() // 2, top))
            if ship.hull < ship.stats["hull"]:
                bar = 36
                pygame.draw.rect(screen, (60, 60, 70), (x - bar // 2, top + 15, bar, 3))
                pygame.draw.rect(screen, color, (x - bar // 2, top + 15, int(bar * max(0, ship.hull) / ship.stats["hull"]), 3))
        for start, end, color, _ in self.beams:
            pygame.draw.line(screen, color, on_screen(start), on_screen(end), 2)
        for ship in self.ships:          # Miners at work
            if ship.alive and ship.beaming and ship.rock is not None:
                a = math.radians(ship.angle)          # From its nose, where the mining laser is
                nose = (ship.pos[0] + math.sin(a) * ship.size * .8, ship.pos[1] - math.cos(a) * ship.size * .8)
                self.draw_mining(screen, on_screen(nose), on_screen((ship.rock.x, ship.rock.y)))
        for text, color, where, until in self.floating:
            rise = (FLOAT_SECONDS - (until - self.clock)) * 12
            picture = words(text, color)
            x, y = on_screen(where)
            screen.blit(picture, (x - picture.get_width() // 2, y - 30 - rise))
        if self.notice:
            self.draw_notice(screen)

    def draw_notice(self, screen):
        """What you're told, across the top, under the quest banner. While pirates wait for an answer, a bar under it runs out."""
        import art
        if not self.notice_font:
            self.notice_font = pygame.font.Font(None, 28)
        words = self.notice_font.render(self.notice[0], True, (255, 235, 200))
        x, y = (screen.get_width() - words.get_width()) // 2, 126
        art.text_on_strip(screen, words, (x, y))
        left = self.pirates.seconds_left()
        if left is not None:
            pygame.draw.rect(screen, self.rules["colors"]["hostile"],
                             (x, y + 26, int(words.get_width() * left / self.pirates.rules["answer_seconds"]), 4))

    def draw_mining(self, screen, start, end):
        """The mining beam: art/space/mining_beam.png laid along it, mining_hit.png where it meets the rock.
        A plain line if those pictures aren't there."""
        import art
        beam, hit = art.picture("space", "mining_beam"), art.picture("space", "mining_hit")
        length = int(math.dist(start, end))
        if not beam or length < 2:
            pygame.draw.line(screen, (102, 255, 227), start, end, 1)
            return
        strip = pygame.Surface((length, beam.get_height()), pygame.SRCALPHA)
        shift = int(self.clock * 60) % beam.get_width()           # The beam runs toward the rock
        for x in range(-shift, length, beam.get_width()):
            strip.blit(beam, (x, 0))
        angle = math.degrees(math.atan2(-(end[1] - start[1]), end[0] - start[0]))
        turned = pygame.transform.rotate(strip, angle)
        middle = ((start[0] + end[0]) / 2, (start[1] + end[1]) / 2)
        screen.blit(turned, (int(middle[0] - turned.get_width() / 2), int(middle[1] - turned.get_height() / 2)))
        if hit:
            screen.blit(hit, (end[0] - hit.get_width() // 2, end[1] - hit.get_height() // 2))

    def field(self):
        return getattr(self.space, "asteroid_field", None)
