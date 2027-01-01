# Asteroid Frontier RPG
# Residents: the neighbours. A few people who live and work in Psyche Township.
#
# They're there from your first visit, but they're strangers until your home has power: they don't tell you their name,
# don't count as met, and take no gifts. After that, talking to one the first time is meeting a neighbour.
# They are made up once, from the lists in assets/dialogues/residents.json, and then saved,
# so they are the same people every time you load. That file also says where they spend their day.
# Nobody is solid: you can always walk through them, and they can't block a door.
#
# Some of them work behind a counter in town: assets/dialogues/shifts.json says who, and when.
# On shift they walk to the building's door and go in, and stand behind its counter. npcs.json still says
# what that counter sells and where it is. Off shift they're about town like everybody else.

import json
import math
import os
import random
from collections import deque

import art
import homestead

from character_system import NPC
from dialogue_quest_system import DialogueTree

# ---- Things to tune ----
HOW_MANY = 5               # Neighbours who don't work a counter. Needs this many names in residents.json,
                           # and as many spots in each place as there are people, workers too.
DAY_SECONDS = 360          # One day in the township: a third at work, a third at the park, a third at home.
STROLL_SECONDS = 40        # They move to another spot in the same place this often.
WALK_SPEED = 64            # Steps on the screen per second. You walk at about 300.
STOP_DISTANCE = 48         # They stop for you when you come this close, unless they're in a doorway.
COMMUTE_HOURS = 2.5        # Workers set off this long before their shift. The longest walk to work is about 2.
KNOWS_YOU = 2              # Talks, plus friendship from gifts, before the greeting warms up...
FRIEND = 5                 # ...and before it warms up again.

TOWN = "psyche_township"
TILE = 32
ROUTINE = ("work", "park", "home")
OFF_SHIFT = ("park", "home")     # Where workers spend the rest of their day
COORDINATOR = "coordinator"      # At work, they talk about jobs: see jobs.py


def hour(clock, start):
    """The time on the township's clock, from 0 to 24."""
    return (start + clock * 24 / DAY_SECONDS) % 24


def on_shift(shift, now):
    start, end = shift["from"] % 24, shift["to"] % 24
    return start <= now < end if start < end else now >= start or now < end


def clock_text(time):
    return f"{int(time) % 24:02d}:{int(time % 1 * 60):02d}"


class Residents:
    def __init__(self, game):
        self.game = game
        with open(os.path.join("assets", "dialogues", "residents.json"), encoding="utf-8") as file:
            self.lists = json.load(file)
        with open(os.path.join("assets", "dialogues", "shifts.json"), encoding="utf-8") as file:
            self.shifts = json.load(file)
        # Which building each counter is in, from npcs.json
        self.counter_in = {person["id"]: person["position"]["location"] for person in game.load_npcs()
                           if person["id"] in self.shifts["counters"]}
        self.counter = None   # The person behind the counter, in a building with one
        self.people = []      # What is saved: name, job, nature, likes, and how often you've talked.
        self.walkers = []     # The same people on the map, in the same order.

    # ---- Who they are ----

    def create(self):
        """Make everybody up. The same game always gets the same neighbours, even before you save."""
        # Counted the old way, so a save that never had neighbours gets the ones it always would have
        old = homestead.OLD_CORNER
        carved = [(x + old[0], y + old[1]) for x, y in self.game.homestead.carved]
        pick = random.Random(repr(carved or self.game.save_system.began))
        names = pick.sample(self.lists["names"], HOW_MANY)
        jobs, natures = list(self.lists["jobs"]), list(self.lists["natures"])
        pick.shuffle(jobs)
        pick.shuffle(natures)
        likes = list(self.lists["likes"])
        pick.shuffle(likes)
        self.people = [{"name": name, "job": jobs[i % len(jobs)], "nature": natures[i % len(natures)],
                        "likes": [likes[i % len(likes)]], "talks": 0}
                       for i, name in enumerate(names)]
        self.add_workers()

    def add_workers(self):
        """Everybody in shifts.json who isn't here yet. Older saves gain them this way. Fixed names follow the file."""
        have = {person.get("worker"): person for person in self.people}
        for key, worker in self.shifts["workers"].items():
            if key in have:
                if worker.get("name"):
                    have[key]["name"] = worker["name"]
                continue
            pick = random.Random(key + repr(sorted(person["name"] for person in self.people)))
            # Not a name already in town, or one that's easy to mix up with it, like Bo and Bob
            taken = {person["name"] for person in self.people} | {
                other["name"] for other in self.shifts["workers"].values() if other.get("name")}
            free = [name for name in self.lists["names"]
                    if not any(name.startswith(other) or other.startswith(name) for other in taken)]
            name = worker.get("name") or pick.choice(free)
            self.people.append({"name": name, "worker": key, "job": None,
                                "nature": worker.get("nature") or pick.choice(sorted(self.lists["natures"])),
                                "likes": worker.get("likes") or [pick.choice(self.lists["likes"])], "talks": 0})

    def job(self, person):
        """Their job's title, clothes, hat and lines."""
        if person.get("worker"):
            worker = self.shifts["workers"][person["worker"]]
            return {"title": worker["title"], "marker": worker.get("marker"), "lines": worker["lines"],
                    "clothes": worker.get("clothes"), "picture": worker.get("picture")}
        job = self.lists["jobs"][person["job"]]
        return dict(job, clothes=person["job"], picture=None)

    def person_id(self, person):
        """What gifts and friendship are kept under. A worker keeps theirs even if Max renames them."""
        return "resident:" + (person.get("worker") or person["name"])

    def strangers(self):
        """Nobody knows you yet, until you live here."""
        return not self.game.homestead.powered

    def met(self):
        return sum(person["talks"] > 0 for person in self.people)

    # ---- Where they are ----

    # ---- Shifts ----

    def now(self):
        return hour(self.game.nav.clock, self.shifts["day_starts_at"])

    def working(self, person):
        """The counter this worker is behind right now, or None."""
        for counter, shifts in self.shifts["counters"].items():
            if any(shift["worker"] == person.get("worker") and on_shift(shift, self.now()) for shift in shifts):
                return counter
        return None

    def heading_in(self, person):
        """The counter this worker is at, or is on their way to for a shift that starts soon. Or None."""
        for counter, shifts in self.shifts["counters"].items():
            for shift in shifts:
                if shift["worker"] == person.get("worker") and (
                        on_shift(shift, self.now()) or (shift["from"] - self.now()) % 24 < COMMUTE_HOURS):
                    return counter
        return None

    def on_duty(self, counter):
        """Who should be behind this counter now, or None."""
        for shift in self.shifts["counters"][counter]:
            if on_shift(shift, self.now()):
                return next((person for person in self.people if person.get("worker") == shift["worker"]), None)
        return None

    def opens_at(self, counter):
        """When the next shift starts, as 'hh:mm'."""
        now = self.now()
        start = min((shift["from"] for shift in self.shifts["counters"][counter]), key=lambda start: (start - now) % 24)
        return clock_text(start)

    def door_step(self, counter):
        """The tile in the street just outside the building this counter is in."""
        walls = self.walls
        for x, y in self.game.buildings.entrance(self.counter_in[counter]):
            for step in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                if step not in walls and 0 <= step[0] < self.size[0] and 0 <= step[1] < self.size[1]:
                    return step
        return None

    # ---- Where they are ----

    def spot(self, index):
        """The tile this person should be on now. Never the same one as somebody else."""
        clock, person = self.game.nav.clock, self.people[index]
        counter = self.heading_in(person)
        if counter and self.door_step(counter):
            return self.door_step(counter)
        routine = OFF_SHIFT if person.get("worker") else ROUTINE
        place = routine[(int(clock * len(routine) / DAY_SECONDS) + index) % len(routine)]
        spots = self.lists["places"][place]
        return tuple(spots[(index + int(clock / STROLL_SECONDS)) % len(spots)])

    def lives_at(self, person):
        """Where on the terraces somebody's home is."""
        homes = self.lists["places"]["home"]
        return tuple(homes[self.people.index(person) % len(homes)])

    def closest(self):
        """Your nearest neighbour: whoever lives closest to your front door. None if nobody has moved in."""
        home = self.game.homestead
        door = home.where(next(spot for spot in home.shape if spot[2] == "l"))
        return min(self.people, key=lambda person: math.dist(self.lives_at(person), door), default=None)

    def arrive(self):
        """Called whenever a map has loaded. In town, put everybody on it. In a shop, whoever works there."""
        self.game.npcs.remove(*self.walkers)
        self.walkers, self.counter = [], None
        here = self.game.current_level["name"]
        if here != TOWN and here not in self.counter_in.values():
            return     # They're made up the first time you come to town, not while the game is still starting
        if not self.people:
            self.create()
        self.add_workers()
        if here != TOWN:
            self.counter = next((npc for npc in self.game.npcs if self.counter_in.get(getattr(npc, "id", None)) == here),
                                None)
            self.serving = False
            self.staff()
            return
        level = self.game.current_level
        # Your plot is yours: nobody takes a short cut through it once it's carved
        self.walls = {self.tile(wall.rect.center) for wall in level["walls"]} | {
            self.tile(piece.rect.center) for piece in self.game.homestead.plot}
        self.doors = {self.tile(door.rect.center) for door in level["doors"]}
        self.size = (level["width"] // TILE, level["height"] // TILE)
        for person in self.people:
            walker = NPC(person["name"])
            walker.id = walker.person_id = self.person_id(person)
            walker.inside = False
            self.become(walker, person)
            self.walkers.append(walker)
            self.game.npcs.add(walker)
        self.settle()

    def become(self, npc, person):
        """Make this sprite this person: their name, looks, tastes and greeting."""
        npc.resident, npc.person_id = person, self.person_id(person)
        npc.name = self.unknown(person) if self.strangers() else person["name"]     # It's shown while you talk
        npc.human, npc.likes = True, person["likes"]
        npc.thanks = self.lists["natures"][person["nature"]]["thanks"]
        self.dress(npc, self.people.index(person))

    def dress(self, walker, index):
        """What they look like: their own picture, or a body and hair of their own and the clothes of their job."""
        job = self.job(walker.resident)
        bodies, hair = self.lists["bodies"], self.lists["hair"]
        if job["picture"]:
            walker.picture = job["picture"]
            if hasattr(walker, "layers"):
                del walker.layers
        else:
            walker.picture = None
            walker.layers = ["body_" + bodies[index % len(bodies)], "clothes_" + job["clothes"],
                             "hair_" + hair[index % len(hair)]]
        art.dress_person(walker, art.NEIGHBOUR_COLORS[index % len(art.NEIGHBOUR_COLORS)], job["marker"], True)
        self.game.people_artist.forget()
        self.name_label(walker)

    def name_label(self, walker):
        """You don't know their name until they've told you. Until then, a worker is their job."""
        person = walker.resident
        walker.shown_name = person["name"] if person["talks"] and not self.strangers() else self.unknown(person)

    def unknown(self, person):
        """What to call somebody whose name you don't know."""
        if person.get("worker"):
            return self.job(person)["title"].capitalize()
        return "Stranger" if self.strangers() else "Neighbour"

    def settle(self):
        """Put everybody straight where they belong at this time of day."""
        for index, walker in enumerate(self.walkers):
            walker.goal, walker.path = self.spot(index), []
            walker.spot = self.middle(walker.goal)
            walker.rect.center = walker.spot
            self.go_in(walker, bool(self.heading_in(walker.resident)))

    def go_in(self, walker, inside):
        """In through their building's door for a shift, or back out into town."""
        if inside != walker.inside:
            walker.inside = inside
            if inside:
                self.game.npcs.remove(walker)
            else:
                self.game.npcs.add(walker)

    # ---- Behind the counter ----

    def staff(self):
        """Whoever is on shift stands behind the counter. Nobody, and it's closed."""
        if not self.counter:
            return
        person = self.on_duty(self.counter.id)
        if person is None:
            self.game.npcs.remove(self.counter)
            self.serving = None
        elif self.serving is not person:
            self.become(self.counter, person)
            self.game.npcs.add(self.counter)
            self.serving = person

    def prompt(self):
        """In a building whose counter is closed: when it opens."""
        if not self.counter or self.serving:
            return ""
        return self.shifts["closed"].format(time=self.opens_at(self.counter.id), now=clock_text(self.now()))

    def tile(self, spot):
        return (int(spot[0] // TILE), int(spot[1] // TILE))

    def middle(self, tile):
        return (tile[0] * TILE + TILE // 2, tile[1] * TILE + TILE // 2)

    def find_path(self, start, goal):
        """The shortest way around the walls, as places to walk to. Empty if there isn't one."""
        came_from, queue = {start: None}, deque([start])
        while queue and goal not in came_from:
            x, y = here = queue.popleft()
            for step in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                inside = 0 <= step[0] < self.size[0] and 0 <= step[1] < self.size[1]
                if inside and step not in came_from and step not in self.walls:
                    came_from[step] = here
                    queue.append(step)
        path, step = [], goal if goal in came_from else None
        while step:
            path.append(self.middle(step))
            step = came_from[step]
        return path[::-1]

    def update(self, dt):
        """Called every frame while you are walking around."""
        if self.counter:
            self.staff()
        if self.game.current_level["name"] != TOWN:
            return
        for index, walker in enumerate(self.walkers):
            goal = self.spot(index)
            working = bool(self.heading_in(walker.resident))
            if walker.inside and not working:     # The shift is over: out of the door
                self.go_in(walker, False)
            if walker.inside:
                continue
            if working and not walker.path and self.tile(walker.spot) == goal:
                self.go_in(walker, True)
                continue
            if goal != walker.goal:
                walker.goal = goal
                walker.path = self.find_path(self.tile(walker.spot), goal)
            if not walker.path:
                continue
            close = math.dist(walker.spot, self.game.player.rect.center) < STOP_DISTANCE
            if close and self.tile(walker.spot) not in self.doors:
                continue
            x, y = walker.path[0]
            distance, step = math.dist(walker.spot, (x, y)), WALK_SPEED * dt
            if distance <= step:
                walker.spot = walker.path.pop(0)
            else:
                walker.spot = (walker.spot[0] + (x - walker.spot[0]) * step / distance,
                               walker.spot[1] + (y - walker.spot[1]) * step / distance)
            walker.rect.center = walker.spot

    # ---- Talking ----

    def conversation(self, walker):
        """What they say this time. Talking and gifts both warm them to you."""
        person, talks = walker.resident, walker.resident["talks"]
        if self.strangers():
            return self.small_talk(walker)
        if walker is self.counter and walker.id == COORDINATOR:     # At work, it's about work
            if talks == 0:
                self.game.factions.award("meet_neighbour")
            person["talks"] += 1
            self.name_label(walker)
            return self.game.jobs.conversation(walker)
        warmth = talks + self.game.gifts.friendship(walker)
        nature, job = self.lists["natures"][person["nature"]], self.job(person)
        greeting = self.game.naming.pick(nature, "first" if talks == 0 else "friend" if warmth >= FRIEND else
                                         "known" if warmth >= KNOWS_YOU else "again")
        lines = job["lines"] + nature["lines"]
        heard = self.game.news.gossip(person) if talks else None
        text = greeting.format(name=person["name"], job=job["title"], you=self.game.naming.name) + " " + (heard or lines[talks % len(lines)])
        if walker is self.counter and getattr(walker, "shop_tabs", None):
            text += " " + self.shifts["trade_hint"]
        person["talks"] += 1
        self.name_label(walker)
        if talks == 0:
            self.game.factions.award("meet_neighbour")
        tree = DialogueTree(person["name"])
        tree.add_node("start", text, [(self.lists["goodbye"], None)])
        return tree

    def small_talk(self, walker):
        """What a stranger says. It isn't meeting them, so nothing is counted."""
        if walker is self.counter:
            if walker.id == COORDINATOR:
                return self.game.jobs.conversation(walker)
            text = self.shifts["stranger"] + " " + self.shifts["trade_hint"]
        else:
            lines = self.lists["natures"][walker.resident["nature"]]["stranger"]
            text = lines[int(self.game.nav.clock / STROLL_SECONDS) % len(lines)]
        tree = DialogueTree(walker.name)
        tree.add_node("start", text, [(self.lists["goodbye"], None)])
        return tree

    # ---- Saving ----

    def save(self):
        return self.people

    def load(self, data):
        """Older saves have nobody yet. Then arrive() makes them up.
        Saves from before shifts gain the workers then."""
        self.people = [dict(person) for person in data or []]
        if self.people:
            self.add_workers()
