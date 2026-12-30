# Asteroid Frontier RPG
# Trade: goods are made in one place and flown to another, so there's something to carry, guard and steal.
#
# furniture.json says where each piece is made, and which are worth trading. trade.json says which port wants what. When a
# port runs low it orders more, Earth or Mars sends a freighter, and the shop has the goods once it lands. All of that
# is orders: see kriegsspiel.py, whose umpire calls turn() here. Between turns nothing needs doing.
#
# A haul is one freighter's trip: {"ship": its number in the fleet, "from", "to", "goods": {piece: how many}, "left",
# "lands"}. The clock says how far along it is, so it's in the same place whether you're flying or not.
#
# Goods that spill can be picked up with your ship. They're in self.hold, and take up room beside your ore. Hand them over
# at a shop that wants them, or put them in your locker at home and they're yours. What you've bought or found is apart from
# them, in home.aboard: it's yours already, and nobody waits for it. Pirates take both.

import json
import math
import os
import random

DATA = os.path.join("assets", "data", "trade.json")
CRATE_COLOR = (214, 160, 92)
CRATE_SECONDS = 60
HAND_OVER = "hand_over:"       # The start of a shop row's id, when it's you handing something in


class Trade:
    def __init__(self, game):
        self.game = game
        with open(DATA, encoding="utf-8") as file:
            data = json.load(file)
        self.rules, self.words = data["rules"], data["words"]
        self.ports = self.rules["ports"]
        self.pick = random.Random()
        field = game.space_travel.asteroid_field
        field.other_cargo, field.take_crate = lambda: self.room() + game.home.room(), self.pick_up
        self.load(None)

    @property
    def pieces(self):
        return self.game.home.pieces

    def made_at(self, piece):
        """The port a piece is shipped from, or None if nobody makes it any more."""
        return self.rules["leaves_from"].get(self.pieces[piece]["made"])

    # ---- One turn of the war game ----

    def turn(self, now, orders):
        """What each side ordered, carried out: ports get their goods, sell some, and freighters leave with more."""
        self.land(now)
        for port, stock in self.stock.items():
            on_shelf = sorted(piece for piece, count in stock.items() if count)
            if on_shelf and self.pick.random() < self.rules["sold"]:
                stock[self.pick.choice(on_shelf)] -= 1
        if self.reparations and self.pick.random() < self.rules["sold"]:
            self.one_less(self.reparations, self.pick.choice(sorted(self.reparations)))
        for order in orders.values():
            for going in order.get("send", []):
                self.send(going, now)

    def carrier(self, trip):
        """Whose freighter makes a trip: Earth's, if one of the ports is Earth's, or else Mars's."""
        return "earth" if "earth" in (self.ports[trip["from"]]["side"], self.ports[trip["to"]]["side"]) else "mars"

    def requests(self, buying, now):
        """What the ports have ordered, one entry for each trip: from, to, goods, and how long they've waited."""
        trips = {}
        for port, goods in buying.items():
            for piece, count in goods.items():
                since = self.asked.setdefault(f"{port}:{piece}", now)
                trip = trips.setdefault((self.made_at(piece), port), {"goods": {}, "since": now})
                count = min(count, self.rules["most_aboard"] - sum(trip["goods"].values()))
                if count > 0:
                    trip["goods"][piece] = count
                    trip["since"] = min(trip["since"], since)
        return [{"from": start, "to": to, "goods": trip["goods"], "waited": now - trip["since"]} for (start, to), trip in sorted(trips.items())]

    def send(self, going, now):
        nav = self.game.nav
        away = math.dist(nav.space_position(going["from"]), nav.space_position(going["to"]))
        haul = {"ship": going["ship"], "from": going["from"], "to": going["to"], "goods": dict(going["goods"]), "left": now,
                "lands": now + away / self.rules["freighter_speed"]}
        self.hauls.append(haul)
        for piece in haul["goods"]:
            self.asked.pop(f"{haul['to']}:{piece}", None)
        return haul

    def land(self, now):
        for haul in [haul for haul in self.hauls if haul["lands"] <= now]:
            self.hauls.remove(haul)
            for piece, count in haul["goods"].items():
                self.put_on_shelf(haul["to"], piece, count)

    def put_on_shelf(self, port, piece, count=1):
        self.stock[port][piece] = self.stock[port].get(piece, 0) + count
        self.robbed.pop(f"{port}:{piece}", None)

    # ---- Freighters on their way ----

    def haul_of(self, ship):
        return next((haul for haul in self.hauls if haul["ship"] == ship), None)

    def along(self, haul):
        """How far a haul has come, from 0 to 1."""
        return max(0, min(1, (self.game.nav.clock - haul["left"]) / max(1, haul["lands"] - haul["left"])))

    def wanted_by(self, haul, taker):
        """What a robber takes from it. Pallas only takes what Earth made, off Earth's ships, and calls it reparations."""
        return {piece: count for piece, count in haul["goods"].items()
                if taker != "pallas" or self.carrier(haul) == "earth" and self.pieces[piece]["made"] in ("earth", "navy")}

    def rob(self, haul, taker, now):
        """Somebody has the cargo. Returns what they got."""
        taken = self.wanted_by(haul, taker)
        if not taken:
            return {}
        for piece in taken:
            del haul["goods"][piece]
            if taker in self.words["robbed"]:
                self.robbed[f"{haul['to']}:{piece}"] = taker
        if taker == "pallas":
            for piece, count in taken.items():
                self.reparations[piece] = self.reparations.get(piece, 0) + count
        if taker in self.words["gossip"]:
            self.news = {"at": now, "by": taker, "from": haul["from"], "piece": sorted(taken)[0]}
        if not haul["goods"]:
            self.hauls.remove(haul)
        return taken

    def gossip(self, person):
        """What a neighbour has heard, once each, or None."""
        news = self.news
        if not news or person.get("heard") == news["at"] or not 0 <= self.game.nav.clock - news["at"] < self.rules["news_seconds"]:
            return None
        person["heard"] = news["at"]
        return self.words["gossip"][news["by"]].format(place=self.game.nav.locations[news["from"]].name,
                                                       name=self.pieces[news["piece"]]["name"].lower())

    # ---- Cargo you've picked up ----

    def crates(self):
        """What's in the crates you have, and how much of your hold each kind takes up. For the 3D client's cargo gauge."""
        return {self.pieces[piece]["name"]: self.rules["room"] * count for piece, count in self.hold.items()}

    def room(self):
        """How much of your hold it takes up."""
        return self.rules["room"] * sum(self.hold.values())

    def spill(self, where, goods):
        """Crates drifting where you can pick them up."""
        from asteroid import ResourceParticle
        for piece, count in goods.items():
            for _ in range(count):
                crate = ResourceParticle(where[0], where[1], self.pick.uniform(-1, 1), self.pick.uniform(-1, 1), self.pieces[piece]["name"],
                                         CRATE_COLOR, self.rules["room"])
                crate.piece, crate.lifespan = piece, CRATE_SECONDS * 60
                self.game.space_travel.asteroid_field.resource_particles.append(crate)

    def pick_up(self, piece):
        if not any(piece in port["wants"] for port in self.ports.values()):       # No freighter carries these: it was yours
            self.game.home.load_aboard(piece)
            self.game.space_travel.fleet.tell_you(self.game.home.words["aboard"].format(name=self.pieces[piece]["name"]))
            return
        self.hold[piece] = self.hold.get(piece, 0) + 1
        self.game.space_travel.fleet.tell_you(self.words["crate"].format(name=self.pieces[piece]["name"]))

    def take_out(self, piece):
        self.one_less(self.hold, piece)

    @staticmethod
    def one_less(pile, piece):
        pile[piece] -= 1
        if not pile[piece]:
            del pile[piece]

    # ---- In the shops ----

    def port_here(self):
        here = self.game.current_level["name"]
        return next((port for port, about in self.ports.items() if about["shop"] == here), None)

    def price(self, piece, times=1.0):
        return int(round(self.pieces[piece]["price"] * times / 5) * 5)

    def on_shelf(self, row):
        """A row of the furniture page, with what being shipped in does to it."""
        port, piece, factor = self.port_here(), row["id"], self.rules["price"]
        if port is None or piece not in self.ports[port]["wants"]:
            return row
        left, robber = self.stock[port].get(piece, 0), self.robbed.get(f"{port}:{piece}")
        times = 1.0 if row["home"] else factor["shipped_in"]
        if left == 1 and self.ports[port]["wants"][piece] > 1:
            times *= factor["last_one"]
        row = dict(row, price=self.price(piece, times))
        if not left:
            coming = any(haul["to"] == port and piece in haul["goods"] for haul in self.hauls)
            row["note"] = self.words["on_its_way"] if coming else self.words["robbed"][robber] if robber else self.words["sold_out"]
            row["sold_out"] = True
        return row

    def rows(self, row_for):
        """More rows for the furniture page here: what you can hand over first, then what's shipped in from elsewhere."""
        port = self.port_here()
        if port is None:
            return [], []
        hand_over = []
        for piece in self.hold:
            if piece in self.ports[port]["wants"]:
                pay = self.price(piece, self.rules["price"]["hand_over"])
                hand_over.append({"id": HAND_OVER + piece, "name": self.words["hand_over"].format(name=self.pieces[piece]["name"]), "price": 0,
                                  "pays": pay, "note": self.words["waiting"].format(pay=pay),
                                  "can_afford": True, "owned": False})
        shop = self.ports[port]["shop"]
        shipped = [dict(row_for(self.pieces[piece]), home=False) for piece in self.ports[port]["wants"] if not self.game.home.sold_at(piece) == shop]
        if port == "pallas":
            for piece in self.reparations:
                row = row_for(self.pieces[piece])
                shipped.append(dict(row, home=False, reparations=True, price=self.price(piece, self.rules["price"]["reparations"]),
                                    note=f"{self.pieces[piece]['note']}. {self.words['reparations']}"))
        return hand_over, shipped

    def hand_over(self, piece):
        """You brought them what they were waiting for. Returns what to tell the player."""
        port, pay = self.port_here(), self.price(piece, self.rules["price"]["hand_over"])
        if not self.hold.get(piece):
            return self.words["none_left"]
        self.take_out(piece)
        self.put_on_shelf(port, piece)
        self.game.player.credits += pay
        self.game.factions.award("hand_over:" + self.ports[port]["side"])
        return self.words["handed_over"].format(pay=pay)

    def sold(self, row):
        """You bought one."""
        stock = self.stock.get(self.port_here(), {})
        if row.get("reparations"):
            self.one_less(self.reparations, row["id"])
        elif row["id"] in stock:
            stock[row["id"]] -= 1

    # ---- Saving ----

    def save(self):
        return {key: getattr(self, key) for key in ("stock", "hauls", "asked", "robbed", "reparations", "hold", "news")}

    def load(self, data):
        """Older saves start with every shelf full."""
        data = data or {}
        saved = data.get("stock", {})
        self.stock = {port: {piece: saved.get(port, {}).get(piece, count) for piece, count in about["wants"].items()}
                      for port, about in self.ports.items()}
        self.hauls = [dict(haul, goods=dict(haul["goods"])) for haul in data.get("hauls", [])]
        self.asked, self.robbed = dict(data.get("asked", {})), dict(data.get("robbed", {}))
        self.reparations, self.hold = dict(data.get("reparations", {})), dict(data.get("hold", {}))
        self.news = data.get("news")
