# Asteroid Frontier RPG
# Company for the night: ask one of Ruby's companions, and if she says yes, she joins you when you take Ruby's room.
#
# It's agreed with her first, by talking. Ruby's room then includes her, and the screen fades to black.
# Each of them has a night off in turn, and says no then. Every word is in assets/dialogues/company.json.

import json
import os

from residents import DAY_SECONDS

# ---- Things to tune ----
PRICE = 50                 # Credits, on top of the room.
KEEPER = "ruby"            # Only Ruby's rooms come with company.


class Company:
    def __init__(self, game):
        self.game = game
        with open(os.path.join("assets", "dialogues", "company.json"), encoding="utf-8") as file:
            self.words = json.load(file)
        self.people = self.words["people"]     # npcs.json id -> their name and lines
        self.load(None)

    def night_off(self, person_id):
        """One of them is off each day, in turn."""
        order = list(self.people)
        return order[int(self.game.nav.clock // DAY_SECONDS) % len(order)] == person_id

    def set_plans(self, person_id):
        self.plans = person_id

    def add_to(self, npc, tree):
        """Add asking to this conversation, just above the goodbye."""
        if npc.id not in self.people:
            return
        words, lines = self.words, self.people[npc.id]
        goodbye = [(words["goodbye"], None)]
        start = tree.get_node("start").responses
        if self.plans == npc.id:
            start.insert(-1, (words["about_tonight"], "company"))
            tree.add_node("company", words["second_thoughts"],
                          [(words["cancel"], "company_cancelled"), (words["keep"], None)])
            tree.add_node("company_cancelled", words["cancelled"], goodbye, {"call": lambda: self.set_plans(None)})
            return
        start.insert(-1, (words["ask"], "company"))
        if self.plans:
            tree.add_node("company", words["taken"].format(name=self.people[self.plans]["name"]), goodbye)
        elif self.night_off(npc.id):
            tree.add_node("company", lines["no"], goodbye)
        else:
            tree.add_node("company", lines["yes"].format(price=PRICE), [(words["agree"], "company_agreed"), (words["not_now"], None)])
            tree.add_node("company_agreed", lines["agreed"], goodbye, {"call": lambda: self.set_plans(npc.id)})

    def with_room(self, keeper):
        """Who comes with this person's room tonight: their name, or None."""
        return self.people[self.plans]["name"] if self.plans and keeper.id == KEEPER else None

    def spend_night(self, keeper):
        """The pages for tonight, if there's company, and the plans are over."""
        if not self.with_room(keeper):
            return []
        pages = self.people[self.plans]["night"]
        self.plans = None
        return list(pages)

    # ---- Saving ----

    def save(self):
        return self.plans

    def load(self, plans):
        self.plans = plans if plans in self.people else None     # Who you've agreed tonight with: their id, or None
