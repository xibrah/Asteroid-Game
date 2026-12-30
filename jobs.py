# Asteroid Frontier RPG
# Jobs: the Mining Coordinator in Psyche Township wants ore, and pays better than Leo. One job a day.
# The words are in assets/dialogues/chapter_four.json, under "jobs".

import random

from dialogue_quest_system import DialogueTree
from residents import COORDINATOR, DAY_SECONDS

# ---- Things to tune ----
WANTED = {"iron": 20, "copper": 20, "titanium": 10}     # What they might ask for, and how much.
PAY_BONUS = 1.5            # How many times Leo's price they pay.

TOWN = "psyche_township"


class Jobs:
    def __init__(self, game):
        self.game = game
        self.words = game.shops.words["jobs"]
        self.load(None)

    def today(self):
        return int(self.game.nav.clock // DAY_SECONDS)

    def todays_job(self):
        """The same all day, so asking twice doesn't change it."""
        ore = random.Random(self.today()).choice(sorted(WANTED))
        price = self.game.initialize_merchant_system().get_resource_price(ore, TOWN)
        return {"ore": ore, "amount": WANTED[ore], "pay": int(price * WANTED[ore] * PAY_BONUS)}

    def have(self):
        return self.game.collected_resources.get(self.job["ore"], 0) if self.job else 0

    def conversation(self, npc):
        tree, words = DialogueTree(npc.name), self.words
        goodbye = [(words["goodbye"], None)]
        if self.job:
            ready = self.have() >= self.job["amount"]
            text = words["ready" if ready else "waiting"].format(have=self.have(), **self.job)
            tree.add_node("start", text, ([(words["hand_over"], "done")] if ready else []) + goodbye)
            tree.add_node("done", words["done"].format(**self.job), goodbye, {"call": self.finish})
        elif self.last_done == self.today():
            tree.add_node("start", words["nothing"], goodbye)
        else:
            job = self.todays_job()
            first = words["first_stranger" if self.game.residents.strangers() else "first"] + " "
            if self.game.scenes.happened("met_coordinator"):
                first = ""
            tree.add_node("start", first + words["offer"].format(**job), [(words["accept"], "accepted")] + goodbye)
            tree.add_node("accepted", words["accepted"].format(**job), goodbye, {"call": lambda: self.accept(job)})
        self.game.shops.remember("met_coordinator")
        return tree

    def accept(self, job):
        self.job = job

    def finish(self):
        job, ore = self.job, self.game.collected_resources
        ore[job["ore"]] -= job["amount"]
        if ore[job["ore"]] == 0:
            del ore[job["ore"]]
        self.game.player.credits += job["pay"]
        self.job, self.last_done = None, self.today()
        self.game.shops.remember("did_job")
        self.game.factions.award("finish_job")

    # ---- Saving ----

    def save(self):
        return {"job": self.job, "last_done": self.last_done}

    def load(self, data):
        data = data or {}
        self.job = data.get("job")                   # The one you've taken on, or None
        self.last_done = data.get("last_done")       # The day you last finished one
