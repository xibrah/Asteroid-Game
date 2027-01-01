# Asteroid Frontier RPG
# Freelancing for CV: small reporter jobs, and the press pass you earn with them.
#
# A job is a few tasks, and there are three kinds. A photo: you're given a camera (C), and have to be near enough, facing it,
# with no wall between. A quote: you ask somebody, and choose whether CV prints what they said or what they'd rather have said.
# A record: you copy it from whoever keeps it, or from where it's kept. The jobs, and every word, are in
# assets/data/freelance.json. They come in order, and there's no hurry. What you hand in becomes news: news.py.
#
# The last job is the old quest "the_truth_behind_news", which pays through quest_rewards.py and gives the press pass.
# You choose whether your name goes under that story. If it does, the factions hear of it, and Earth knows your pass.
#
# The 3D client aims the camera itself: see tell() and hear().

import json
import math
import os

import quest_rewards
from quest_log import wrap

DATA = os.path.join("assets", "data", "freelance.json")
CV = "cv"
TILE = 32
REACH = 1.5                # How close you must be to a record to copy it, in tiles.
CAMERA = "cv_camera"       # Story facts: you have CV's spare camera,
PASS = "press_pass"        # you have the press pass,
FLAGGED = "earth_flagged_pass"     # and Earth knows whose it is.
LOOKS = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}


class Freelance:
    def __init__(self, game):
        self.game = game
        with open(DATA, encoding="utf-8") as file:
            data = json.load(file)
        self.rules, self.jobs, self.words = data["rules"], data["jobs"], data["words"]
        self.load(None)

    def happened(self, fact):
        return self.game.scenes.happened(fact)

    def started(self):
        """Have you ever taken one on?"""
        return self.happened(CAMERA)

    def has_pass(self):
        return self.happened(PASS)

    # ---- The job ----

    def job(self):
        """The one you've taken on, or None."""
        return next((job for job in self.jobs if job["id"] == self.taken), None)

    def next_job(self):
        return next((job for job in self.jobs if not self.happened(job["done"])), None)

    def missing(self):
        """The tasks still to do. Some jobs need only a few of theirs."""
        job = self.job()
        if not job or len(self.have) >= job.get("need", len(job["tasks"])):
            return []
        return [task for task in job["tasks"] if task["id"] not in self.have]

    def left(self):
        """What's still to do, in words."""
        job, missing = self.job(), self.missing()
        words = [self.words["tasks"][task["id"]]["left"] for task in missing]
        if "need" in job and len(missing) > 1:
            return ", or ".join(words)
        return ", ".join(words)

    def goal(self, step):
        """What the quest log adds to a step that's the job you're on."""
        job = self.job()
        if not job or job["done"] != step:
            return ""
        count = job.get("need", len(job["tasks"]))
        return f" ({len(self.have)}/{count})" if count > 1 else ""

    def got(self, task, what=True):
        self.have[task["id"]] = what

    # ---- CV's desk, and everybody else you can ask ----

    def add_to(self, npc, tree):
        """More to say, just above the goodbye."""
        start = tree.get_node("start")
        if npc.id == CV:
            self.desk(start, tree)
        for task in self.missing():
            if task.get("who") == npc.id:
                (self.quote if task["kind"] == "quote" else self.log)(task, start, tree)
        press = self.words["press"]
        if self.has_pass() and npc.id in press["lines"]:
            flagged = press["flagged"].get(npc.id) if self.happened(FLAGGED) else None
            self.option(start, press["ask"], "press")
            tree.add_node("press", flagged or press["lines"][npc.id], [(press["thanks"], None)])

    @staticmethod
    def option(start, text, node):
        start.responses.insert(-1, (text, node))

    def desk(self, start, tree):
        if not self.happened(self.rules["opens_after"]):
            return
        words, job = self.words["desk"], self.job()
        thanks = [(words["thanks"], None)]
        if not job:
            job = self.next_job()
            self.option(start, words["ask"], "work")
            if not job:
                tree.add_node("work", words["none"], thanks)
                return
            if not self.happened(CAMERA):
                start.text += " " + words["hint"]
            said = self.words["jobs"][job["id"]]
            tree.add_node("work", said["offer"], [(words["accept"], "work:yes"), (words["not_now"], None)])
            tree.add_node("work:yes", said["accepted"], thanks, {"call": lambda: self.take(job)})
            return
        self.option(start, words["ask_again"], "work")
        said = self.words["jobs"][job["id"]]
        if self.missing():
            tree.add_node("work", words["waiting"].format(left=self.left()), thanks)
        elif job.get("quest"):
            tree.add_node("work", said["done"], [(said["sign"], "work:signed"), (said["unsign"], "work:unsigned")])
            naming = self.game.naming
            signed, sign = said["signed"], lambda: self.finish(signed=True)
            if naming.name:
                tree.add_node("work:signed", naming.with_name(signed), thanks, {"call": sign})
            else:                                # CV is the first to need it: you choose it here
                byline, maker = naming.words["byline"], naming.words["maker"]
                tree.add_node("work:signed", byline["ask"],
                              naming.answers() + [(byline["as_is"], "work:as_is"), (said["unsign"], "work:unsigned")])
                tree.add_node("work:as_is", naming.with_name(signed, maker), thanks,
                              {"call": lambda: (naming.take(maker), sign())})
                naming.offer(tree, CV, "work:signed", signed, thanks, sign)
            tree.add_node("work:unsigned", said["unsigned"], thanks, {"call": self.finish})
        else:
            text = said["done_blunt"] if "done_blunt" in said and self.blunt() else said["done"]
            tree.add_node("work", text, thanks, {"call": self.finish})

    def take(self, job):
        self.taken, self.have = job["id"], {}
        self.game.shops.remember(CAMERA)

    def blunt(self):
        """How many quotes you're printing just as they were said."""
        return sum(what == "blunt" for what in self.have.values())

    def finish(self, signed=False):
        """CV has what it takes. You're paid, and it gets printed."""
        game, job = self.game, self.job()
        if not job:
            return
        if job.get("quest"):
            quest_rewards.finish(game, job["quest"], points=False)
            game.shops.remember(PASS)
            if signed:
                points = quest_rewards.quest(game, job["quest"]).reputation_changes
                game.factions.hear_later(points, self.rules["byline_heard"])
                game.shops.remember(FLAGGED)
        else:
            pay = job["pay"] + self.blunt() * self.rules["blunt_pay"]
            game.player.credits += pay
            game.factions.note([self.words["desk"]["paid"].format(pay=pay)])
        game.shops.remember(job["done"])
        byline = {"by": game.naming.name} if signed else {}
        game.news.tell("printed", ["ceres", "psyche"], game.nav.clock, headline=self.words["jobs"][job["id"]]["headline"], **byline)
        self.load(None)

    def quote(self, task, start, tree):
        said, words = self.words["tasks"][task["id"]], self.words["quote"]
        thanks = [(words["thanks"], None)]

        def fair():
            self.got(task, "fair")
            if "fair" in task:
                self.game.factions.award("fair_quote:" + task["fair"])
        self.option(start, said["asks"], "quote")
        tree.add_node("quote", said["blunt"], [(words["print"], "quote:blunt"), (words["ask_fair"], "quote:fair")])
        tree.add_node("quote:blunt", said.get("printed", said["blunt"]), thanks, {"call": lambda: self.got(task, "blunt")})
        tree.add_node("quote:fair", said["fair"], thanks, {"call": fair})

    def log(self, task, start, tree):
        said = self.words["tasks"][task["id"]]
        self.option(start, said["asks"], "log")
        tree.add_node("log", " ".join([said["text"]] + self.log_lines()), [(said["got"], None)],
                      {"call": lambda: self.got(task)})

    def log_lines(self):
        """What the docking log really says now: what was ordered and hasn't left, and then what's under way."""
        trade, words = self.game.trade, self.words["log"]
        trips = []
        for key in trade.asked:
            port, piece = key.split(":")
            trips.append(("waiting", trade.made_at(piece), port))
        trips += [("coming", haul["from"], haul["to"]) for haul in trade.hauls]
        names = self.game.nav.locations
        lines = [words[what].format(a=names[a].name, b=names[b].name) for what, a, b in dict.fromkeys(trips) if a]
        return lines[:self.rules["log_lines"]] or [words["empty"]]

    # ---- The camera, and records kept in a place ----

    def me(self):
        """Where you stand, in tiles."""
        x, y = self.game.player.rect.center
        return x / TILE, y / TILE

    def spots(self, task):
        """The middle of each thing here that would do for this task, in tiles."""
        if task.get("place") != self.game.current_level["name"]:
            return []
        found = []
        for prop, *_ in self.game.props.placed:
            if prop["id"] in task["props"] and ("at" not in task or [prop["x"], prop["y"]] in task["at"]):
                tiles = [spot for spot, _ in self.game.props.tiles(prop)]
                found.append((sum(x for x, _ in tiles) / len(tiles) + .5, sum(y for _, y in tiles) / len(tiles) + .5))
        return found

    def sees(self, spot):
        """No wall between you and it. You can see over anything else."""
        (x, y), rows = self.me(), self.game.current_level["layout"]
        steps = max(1, int(math.dist((x, y), spot) * 4))
        target = (int(spot[0]), int(spot[1]))
        for step in range(1, steps):
            at = (int(x + (spot[0] - x) * step / steps), int(y + (spot[1] - y) * step / steps))
            if at != target and 0 <= at[1] < len(rows) and 0 <= at[0] < len(rows[at[1]]) and rows[at[1]][at[0]] == "W":
                return False
        return True

    def in_picture(self, look=None):
        """The task a picture taken now would do, or None. look: which way the camera points, as (east, south).
        Without it, it's the way you last walked."""
        look = look or LOOKS[getattr(self.game.player, "last_direction", "down")]
        long, rules, (x, y) = math.hypot(*look), self.rules["photo"], self.me()
        if not long or not self.holding():
            return None
        for task in self.missing():
            for spot in self.spots(task) if task["kind"] == "photo" else []:
                away = math.dist((x, y), spot)
                straight = ((spot[0] - x) * look[0] + (spot[1] - y) * look[1]) / long
                if away <= rules["reach"] and straight >= away * math.cos(math.radians(rules["half_angle"])) and self.sees(spot):
                    return task
        return None

    def holding(self):
        """Can you use the camera now? Not from the rover, or out on the surface."""
        return self.happened(CAMERA) and bool(self.game.current_level) and not self.game.surface.here()

    def photograph(self, look=None):
        """C. Returns True if you have a camera to use."""
        if not self.holding():
            return False
        task = self.in_picture(look)
        if task:
            self.got(task)
        self.game.awakening.say(self.words["tasks"][task["id"]]["got"] if task else self.words["camera"]["nothing"])
        return True

    def record(self):
        """The record kept within reach that you still need, or None."""
        for task in self.missing():
            if task["kind"] == "record" and "props" in task and any(math.dist(self.me(), spot) <= REACH + .5 for spot in self.spots(task)):
                return task
        return None

    def prompt(self):
        task = self.record()
        if task:
            return self.words["tasks"][task["id"]]["prompt"]
        task = self.in_picture()
        return self.words["camera"]["prompt"].format(name=self.words["tasks"][task["id"]]["name"]) if task else ""

    def use(self):
        """E. Returns True if there was a record here to copy."""
        task = self.record()
        if not task:
            return False
        self.got(task)
        self.game.awakening.story = ["\n".join(wrap(self.words["tasks"][task["id"]]["text"], self.game.font, 580))]
        return True

    # ---- The 3D client ----

    def tell(self):
        """Whether you have the camera, and what CV still wants a picture of here: {"name", "spots": [[x, z], ...]}, in tiles."""
        wanted = [{"name": self.words["tasks"][task["id"]]["name"], "spots": [list(spot) for spot in self.spots(task)]}
                  for task in self.missing() if task["kind"] == "photo"] if self.holding() else []
        return {"camera": self.holding(), "wanted": [one for one in wanted if one["spots"]], **self.rules["photo"]}

    def hear(self, message):
        """{"photo": [x, z]}: a picture was taken with the camera pointing that way. Returns False if it made no sense."""
        look = message.get("photo")
        if not isinstance(look, list) or len(look) != 2 or \
                not all(type(one) in (int, float) and math.isfinite(one) for one in look) or not any(look):
            return False
        return self.photograph(look)

    # ---- Saving ----

    def save(self):
        return {"taken": self.taken, "have": self.have}

    def load(self, data):
        """Older saves haven't started. Which jobs are finished is among the story facts."""
        data = data or {}
        self.taken = data.get("taken")            # The job you're on, or None
        self.have = dict(data.get("have", {}))    # Task -> True, or how you're printing the quote
