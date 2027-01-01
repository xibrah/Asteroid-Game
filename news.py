# Asteroid Frontier RPG
# The public record: a side in the war game (kriegsspiel.py) that gives no orders. It only receives reports.
#
# What really happened is told to it once, by whoever could have seen it: a freighter's crew, a patrol, a storekeeper with an
# empty shelf. Then it travels. CV hears of it when it gets to Ceres, asks around, and tells you what stood up. The
# neighbours hear it too, the one who lives closest to you first, and pass it on without the details. Gus, Ruby and the Deck
# Chief each have the part that matters to them. Nobody hears of it before it could have reached them.
#
# Only the kinds in assets/data/news.json are ever told. A private letter between two factions is a report to one of them,
# never to this. To have people talk about something new, give its kind a weight and words there, and call tell().

import json
import os
import re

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

    def nobody_saw(self, points):
        """That last pirate was you, and no faction knows. They will if you tell CV. points: what each makes of it."""
        if self.reports and self.reports[-1]["what"] == "pirate_quiet":
            self.reports[-1]["unclaimed"] = points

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
        words, what = self.words[teller], report["what"]
        versions = words[what + "_signed"] if report.get("by") and what + "_signed" in words else self.game.naming.pick(words, what)
        return versions[(report["id"] + who) % len(versions)]

    def fill_in(self, text, report):
        names = [self.game.home.pieces[piece]["name"].lower() for piece in report.get("goods", []) if piece in self.game.home.pieces]
        ports = [self.game.nav.locations[place].name for place in report["where"]]
        days = int(self.game.nav.clock // DAY_SECONDS) - int(report["seen"] // DAY_SECONDS)
        if names and names[0][0] in "aeiou":
            text = text.replace("a {piece}", "an {piece}")
        text = text.format(a=ports[0], b=ports[-1], goods=", ".join(names), piece=names[0] if names else "",
                           ship=self.words["ships"].get(report.get("ship"), ""), headline=report.get("headline", ""), you=report.get("by") or self.game.naming.name,
                           when=self.words["when"][max(0, min(days, 2))])
        return re.sub(r"([.!?] )([a-z])", lambda start: start[1] + start[2].upper(), text)      # "an Earth freighter" can start a sentence

    # ---- Whoever you can ask ----

    def add_to(self, npc, tree):
        """Asking somebody in "tellers" for the news, just above the goodbye. Each of them tells each story once."""
        teller = self.rules["tellers"].get(npc.id)
        if not teller:
            return
        words, told = self.words["asking"][npc.id], self.told.setdefault(npc.id, [])
        thanks = (words["thanks"], None)
        tree.get_node("start").responses.insert(-1, (words["ask"], "news:0"))
        fresh = [report for report in self.reached(teller["lives_at"], slower=teller["checks"], times=teller["hears"])
                 if report["id"] not in told and report["what"] in self.words[npc.id]
                 and (not teller["own_port_only"] or teller["lives_at"] in report["where"] or report["what"] == "claimed")][:self.rules["most_at_once"]]
        if not fresh:
            tree.add_node("news:0", words["none"], [thanks])
            return
        for n, report in enumerate(fresh):
            last = n == len(fresh) - 1
            text = self.fill_in(self.version(npc.id, report), report)
            answers = [thanks] if last else [(words["more"], f"news:{n + 1}"), thanks]
            if report.get("unclaimed") and "claim" in words:
                answers.insert(0, (words["claim"], f"news:claim:{n}"))
                tree.add_node(f"news:claim:{n}", self.game.naming.with_name(self.game.naming.pick(words, "claimed")), answers[1:], {"call": lambda report=report: self.claim(report)})
            tree.add_node(f"news:{n}", text + (" " + words["last"] if last else ""), answers,
                          {"call": lambda story=report["id"]: story in told or told.append(story)})

    def claim(self, report):
        """It was you, and now it's on the record. The factions hear of it like any other story."""
        points = report.pop("unclaimed", None)
        if points:
            self.game.factions.hear_later(points, self.rules["hears_after"]["far"])
            self.tell("claimed", [self.rules["tellers"][CV]["lives_at"]], self.game.nav.clock)

    # ---- The neighbours ----

    def gossip(self, person):
        """What a neighbour has heard and hasn't told you yet, or None. They never have it quite right."""
        heard = person.get("heard")
        heard = heard if isinstance(heard, list) else []       # Saves from before the record kept a time here
        sooner = self.rules["sooner"]
        times = sooner["closest"] if person is self.game.residents.closest() else sooner.get(person.get("nature"), 1)
        for report in self.reached(NEIGHBOURS_LIVE_AT, times=times):
            if report["id"] not in heard and report["what"] in self.words["gossip"] and (times < 1 or self.rules["weight"][report["what"]] >= self.rules["everybody_from"]):
                kept = {one["id"] for one in self.reports}
                person["heard"] = [story for story in heard if story in kept] + [report["id"]]
                return self.fill_in(self.version("gossip", report, sum(map(ord, person.get("name", "")))), report)
        return None

    # ---- Saving ----

    def save(self):
        kept = {report["id"] for report in self.reports}
        return {"reports": self.reports, "count": self.count, 
                "told": {teller: [story for story in told if story in kept] for teller, told in self.told.items()}}

    def load(self, data):
        """Older saves start with nothing to tell."""
        super().__init__(data)
        self.count = (data or {}).get("count", 0)
        self.told = {teller: list(told) for teller, told in (data or {}).get("told", {}).items()}
