# Asteroid Frontier RPG
# The public record: a side in the war game (kriegsspiel.py) that gives no orders. It only receives reports.
#
# What really happened is told to it once, by whoever could have seen it: a freighter's crew, a patrol, a storekeeper with an
# empty shelf. Then it travels. CV hears of it when it gets to Ceres, asks around, and tells you what stood up. The
# neighbours hear it too, the one who lives closest to you first, and pass it on without the details. Nobody hears of it before it could have reached them.
#
# Only the kinds in assets/data/news.json are ever told. A private letter between two factions is a report to one of them,
# never to this. To have people talk about something new, give its kind a weight and words there, and call tell().

import json
import os

from kriegsspiel import Side

DATA = os.path.join("assets", "data", "news.json")
DAY_SECONDS = 360
CV = "cv"
NEIGHBOURS_LIVE_AT = "psyche"


class PublicRecord(Side):
    def __init__(self, game):
        self.game = game
        with open(DATA, encoding="utf-8") as file:
            data = json.load(file)
        self.rules, self.words = data["rules"], data["words"]
        self.load(None)

    # ---- What it's told ----

    def tell(self, what, where, seen, **facts):
        """where: the ports it's about, in the order the words have them. facts: whose ship, and which goods."""
        if what not in self.rules["weight"]:
            return
        if what in ("short", "late") and any(report["what"] in ("short", "late") and report["where"][1] == where[1]
                                             and seen - report["seen"] < self.rules["again_after"] for report in self.reports):
            return                             # An empty shelf is only news once
        self.count += 1
        self.reports.append(dict(facts, id=self.count, what=what, where=list(where), seen=seen))
        self.forget(seen, self.rules["keep_seconds"])

    def robbed(self, haul, taker, goods, now):
        self.tell("robbed_" + taker, [haul["from"], haul["to"]], now, goods=sorted(goods), ship=self.game.trade.carrier(haul))

    def pirate_lost(self, route, now, yours):
        """A patrol says so when it gets one. When it was you, only the silence is news."""
        if route:
            self.tell("pirate_quiet" if yours else "pirate_down", route, now)

    def look(self, now):
        """Once a turn, the empty shelves: anybody can see those."""
        trade = self.game.trade
        for key, since in trade.asked.items():
            port, piece = key.split(":")
            start = trade.made_at(piece)
            if now - since < self.rules["short_after"] or trade.stock[port].get(piece) or not start:
                continue
            trouble = any(report["what"].startswith("robbed") and set(report["where"]) == {start, port} for report in self.reports)
            self.tell("late" if trouble else "short", [start, port], now, goods=[piece])

    # ---- Who has heard what ----

    def reached(self, place, slower=0, times=1):
        """The reports that have got to somebody who lives at place, what matters most first, and then the newest."""
        now, after = self.game.nav.clock, self.rules["hears_after"]
        here = [report for report in self.reports
                if 0 <= now - report["seen"] - after["near" if place in report["where"] else "far"] * times - slower
                and now - report["seen"] < self.rules["keep_seconds"]]
        return sorted(here, key=lambda report: (-self.rules["weight"].get(report["what"], 0), -report["id"]))

    def version(self, teller, report, who=0):
        """One of the ways to tell it: always the same one for the same story and the same person."""
        versions = self.words[teller][report["what"]]
        return versions[(report["id"] + who) % len(versions)]

    def fill_in(self, text, report):
        names = [self.game.home.pieces[piece]["name"].lower() for piece in report.get("goods", []) if piece in self.game.home.pieces]
        ports = [self.game.nav.locations[place].name for place in report["where"]]
        days = int(self.game.nav.clock // DAY_SECONDS) - int(report["seen"] // DAY_SECONDS)
        return text.format(a=ports[0], b=ports[-1], goods=", ".join(names), piece=names[0] if names else "",
                           ship=self.words["ships"].get(report.get("ship"), ""), when=self.words["when"][max(0, min(days, 2))])

    # ---- CV ----

    def add_to(self, npc, tree):
        """Asking CV for the news, just above the goodbye. Each story is told once."""
        if npc.id != CV:
            return
        tree.get_node("start").responses.insert(-1, (self.words["ask"], "news:0"))
        fresh = [report for report in self.reached(self.rules["cv_lives_at"], slower=self.rules["checks"]) if report["id"] not in self.printed]
        fresh = fresh[:self.rules["most_at_once"]]
        if not fresh:
            tree.add_node("news:0", self.words["none"], [(self.words["thanks"], None)])
            return
        for n, report in enumerate(fresh):
            last = n == len(fresh) - 1
            text = self.fill_in(self.version("cv", report), report)
            answers = [(self.words["thanks"], None)] if last else [(self.words["more"], f"news:{n + 1}"), (self.words["thanks"], None)]
            tree.add_node(f"news:{n}", text + (" " + self.words["last"] if last else ""), answers,
                          {"call": lambda story=report["id"]: self.print(story)})

    def print(self, story):
        if story not in self.printed:
            self.printed.append(story)

    # ---- The neighbours ----

    def gossip(self, person):
        """What a neighbour has heard and hasn't told you yet, or None. They never have it quite right."""
        heard = person.get("heard")
        heard = heard if isinstance(heard, list) else []       # Saves from before the record kept a time here
        sooner = self.rules["sooner"]
        times = sooner["closest"] if person is self.game.residents.closest() else sooner.get(person.get("nature"), 1)
        for report in self.reached(NEIGHBOURS_LIVE_AT, times=times):
            if report["id"] not in heard and (times < 1 or self.rules["weight"][report["what"]] >= self.rules["everybody_from"]):
                kept = {one["id"] for one in self.reports}
                person["heard"] = [story for story in heard if story in kept] + [report["id"]]
                return self.fill_in(self.version("gossip", report, sum(map(ord, person.get("name", "")))), report)
        return None

    # ---- Saving ----

    def save(self):
        kept = {report["id"] for report in self.reports}
        return {"reports": self.reports, "count": self.count, "printed": [story for story in self.printed if story in kept]}

    def load(self, data):
        """Older saves start with nothing to tell."""
        super().__init__(data)
        self.count, self.printed = (data or {}).get("count", 0), list((data or {}).get("printed", []))
