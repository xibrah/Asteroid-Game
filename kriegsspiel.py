# Asteroid Frontier RPG
# Kriegsspiel: the war game that runs behind the frontier, named after the old one played with an umpire.
#
# Each side has a commander, who gives orders knowing only what's in that side's reports: what its own ships saw, and
# what friends in port passed on. Reports take time to arrive, so they can be out of date. The umpire knows the truth.
# Every TURN_SECONDS it hands out the reports, asks each commander for orders, and sees them carried out. While you fly,
# the ships really fly and fight (space_npcs.py, pirates.py). While you're on foot, dice settle it.
#
# Commanders: the pirates' captain, whoever leads a party that comes aboard your ship, and one each for Mars (its freighter),
# Earth (merchant ships and patrols), Pallas (privateers) and Psyche (its miners). Every side also orders goods for its
# ports: quartermaster(). What's shipped is trade.py's business. A commander takes reports and choices, and returns
# orders as plain data. It must never be handed the game itself, or it would know too much. That also means anybody who
# can read a report and write an order could sit in its place.
#
# Numbers are in assets/data/pirates.json and trade.json. The clock is nav.clock, which runs wherever you are.

import math

TURN_SECONDS = 90          # Four turns in a township day
MOST_TURNS = 12            # After a long time on foot, only this many turns are played out


class Side:
    """What one side knows, and what it has been told to do."""

    def __init__(self, data=None):
        data = data or {}
        self.reports = [dict(report) for report in data.get("reports", [])]
        self.orders = dict(data.get("orders", {}))

    def tell(self, what, where, seen, delay=0):
        """A report: what was seen (prey, patrol, lost or loot), where (a list of places), and when. It arrives after delay.
        The same thing seen again just makes the report newer."""
        where = sorted(where)
        for report in self.reports:
            if report["what"] == what and report["where"] == where and not delay and report["arrives"] <= seen:
                report["seen"] = max(report["seen"], seen)
                return
        self.reports.append({"what": what, "where": where, "seen": seen, "arrives": seen + delay})

    def known(self, now):
        """What has reached the commander by now."""
        return [dict(report) for report in self.reports if report["arrives"] <= now]

    def forget(self, now, memory):
        self.reports = [report for report in self.reports if now - report["seen"] < memory]

    def save(self):
        return {"reports": self.reports, "orders": self.orders}


def pirate_captain(reports, routes, now, rules, pick):
    """The pirates' orders: lie low, or ambush a route. Reports are all the captain has to go on."""
    for report in reports:
        if report["what"] in ("lost", "loot") and now - report["seen"] < rules["lie_low_seconds"][report["what"]]:
            return {"do": "lie_low"}
    scores = []
    for route in routes:
        score = 1.0
        for report in reports:
            fresh = 1 - (now - report["seen"]) / rules["memory_seconds"]
            # Seen on this route, or at a port at one end of it
            if fresh > 0 and set(report["where"]) <= set(route):
                score += fresh * {"prey": rules["prey_draws"], "patrol": -rules["patrol_scares"]}.get(report["what"], 0)
        scores.append(max(.1, score))
    route = pick.choices(routes, scores)[0]
    along = pick.uniform(*rules["ambush_along"])
    for report in reports:                 # Word that somebody's in port with a full hold: wait just outside
        if report["what"] == "prey" and len(report["where"]) == 1 and report["where"][0] in route:
            along = rules["outside_port"] if route[0] == report["where"][0] else 1 - rules["outside_port"]
    return {"do": "ambush", "route": list(route), "along": round(along, 2)}


# ---- The four factions ----
# Their reports: "raid" (somebody was robbed on this route), "pirates" (they were seen there) and "cargo" (Earth's goods
# are moving there, which only Pallas cares about).

def trouble(reports, route, now, memory):
    """How dangerous a route sounds: about 1 for a fresh raid."""
    return sum({"raid": 1, "pirates": .5}.get(report["what"], 0) * max(0, 1 - (now - report["seen"]) / memory)
               for report in reports if set(report["where"]) == set(route))


def quartermaster(stock, wants, coming):
    """What a port orders: whatever it's short of that isn't on its way."""
    short = {piece: usual - stock.get(piece, 0) - coming.get(piece, 0) for piece, usual in wants.items()}
    return {piece: count for piece, count in short.items() if count > 0}


def dispatch(reports, choices, now, rules):
    """Where a side's free freighters go. The longest wait first, unless the route sounds too dangerous."""
    risk = lambda trip: trouble(reports, (trip["from"], trip["to"]), now, rules["memory_seconds"])
    waiting = [trip for trip in choices["requests"] if risk(trip) < rules["hold_back"] or trip["waited"] >= rules["patience"]]
    waiting.sort(key=lambda trip: (-trip["waited"], risk(trip), -sum(trip["goods"].values())))
    return [dict(trip, ship=ship) for ship, trip in zip(choices["free"], waiting)]


# Each gets choices: its own "free" freighters, the "requests" they could carry, and all the "routes".

def mars_commander(reports, choices, now, rules):
    """Mars runs the Rodgers freighter. Its cutters always go with it."""
    return {"send": dispatch(reports, choices, now, rules)}


def earth_commander(reports, choices, now, rules):
    """Earth runs its own merchant ships. Its spare yacht patrols the route that sounds worst, or stays home if they all
    sound quiet."""
    worst = max(choices["routes"], key=lambda route: trouble(reports, route, now, rules["memory_seconds"]))
    return {"send": dispatch(reports, choices, now, rules), "patrol": list(worst) if trouble(reports, worst, now, rules["memory_seconds"]) > rules["patrol_above"] else None}


def pallas_commander(reports, choices, now, rules):
    """Pallas sends a privateer after Earth's goods, wherever it last heard they were."""
    heard = [report for report in reports if report["what"] == "cargo" and now - report["seen"] < rules["news_seconds"]]
    return {"raid": list(max(heard, key=lambda report: report["seen"])["where"]) if heard else None}


def psyche_commander(reports, choices, now, rules):
    """Psyche has no warships. Its miners stay close to home while there's trouble nearby."""
    return {"stay_in": any(trouble([report], report["where"], now, rules["memory_seconds"]) > rules["patrol_above"]
                           for report in reports if "psyche" in report["where"])}


COMMANDERS = {"mars": mars_commander, "earth": earth_commander, "pallas": pallas_commander, "psyche_township": psyche_commander}


def boarding_leader(report, rules):
    """What a boarding party does next, going by what whoever leads it can see: see report() in boarding.py. Returns talk,
    load, fight, offer or leave."""
    doing, long = report["doing"], report["for"]
    if report["given_up"] >= report["crew"] * rules["gives_up"]:
        return "leave"
    if doing == "load":
        return "fight" if report["shot_at"] else "leave" if long > rules["load_seconds"] else "load"
    if doing == "talk":
        if report["shot_at"] or long > rules["answer_seconds"]:
            return "fight" if report["shot_at"] or report["gun_out"] else "load"
        return "talk"
    if doing == "offer":
        if report["shot_at"]:
            return "fight"
        if not report["gun_out"] and long > rules["calm_seconds"]:
            return "load"
        return "fight" if long > rules["offer_seconds"] else "offer"
    if report["staggering"]:
        return "offer"
    return "load" if not report["gun_out"] and long > rules["calm_seconds"] and report["quiet"] > rules["calm_seconds"] else "fight"


def route_near(nav, routes, pos, within):
    """The route somebody at pos is on, or None if they aren't on one."""
    best, nearest = None, within
    for route in routes:
        (ax, ay), (bx, by) = nav.space_position(route[0]), nav.space_position(route[1])
        dx, dy = bx - ax, by - ay
        along = max(0, min(1, ((pos[0] - ax) * dx + (pos[1] - ay) * dy) / max(1, dx * dx + dy * dy)))
        away = math.dist(pos, (ax + dx * along, ay + dy * along))
        if away < nearest:
            best, nearest = route, away
    return best


class Umpire:
    """Knows everything, and tells each side only what it could know."""

    def __init__(self, band, rules, pick):
        self.band, self.rules, self.pick = band, rules, pick
        self.load(None)

    @property
    def trade(self):
        return getattr(getattr(self.band.fleet.space, "game", None), "trade", None)

    def update(self, nav, on_foot=False):
        """Plays any turns that are due."""
        now = nav.clock
        if self.next_turn is None or self.next_turn - now > TURN_SECONDS:     # A new game, or an older clock
            self.next_turn = now
        away = int((now - self.next_turn) // TURN_SECONDS)       # Whole turns that went by without you
        if away > MOST_TURNS:
            self.next_turn += (away - MOST_TURNS) * TURN_SECONDS
        while self.next_turn <= now:
            self.turn(self.next_turn, away=on_foot or now - self.next_turn >= TURN_SECONDS)
            self.next_turn += TURN_SECONDS

    def turn(self, now, away=False):
        if away:                               # What came of the last orders, before the next ones
            self.band.time_passed(TURN_SECONDS)
            self.settle(now)
        side = self.pirates
        side.forget(now, self.rules["memory_seconds"])
        side.orders = pirate_captain(side.known(now), self.rules["routes"], now, self.rules, self.pick)
        self.band.carry_out(side.orders)
        if self.trade:
            self.factions_turn(now)

    def factions_turn(self, now):
        """Each faction reads its reports and gives its orders, and the ports get what's landed."""
        trade, fleet = self.trade, self.band.fleet
        rules = dict(trade.rules, memory_seconds=self.rules["memory_seconds"])
        trade.land(now)
        buying = {}
        for port, about in trade.ports.items():
            coming = {}
            for haul in trade.hauls:
                for piece, count in haul["goods"].items() if haul["to"] == port else ():
                    coming[piece] = coming.get(piece, 0) + count
            buying[port] = quartermaster(trade.stock[port], about["wants"], coming)
        requests = trade.requests(buying, now)
        free = [ship for ship in fleet.ships if ship.kind == "freighter" and ship.alive and not trade.haul_of(ship.number)]
        for faction, side in self.sides.items():
            side.forget(now, self.rules["memory_seconds"])
            choices = {"routes": self.rules["routes"], "requests": [trip for trip in requests if trade.carrier(trip) == faction],
                       "free": [ship.number for ship in free if ship.faction == faction]}
            side.orders = COMMANDERS[faction](side.known(now), choices, now, rules)
        before = len(trade.hauls)
        trade.turn(now, {faction: side.orders for faction, side in self.sides.items()})
        for haul in trade.hauls[before:]:
            self.leaving(haul, now)
        fleet.carry_out({faction: side.orders for faction, side in self.sides.items()}, rules)
        trade.game.news.look(now)              # A side without orders: see news.py

    def leaving(self, haul, now):
        """Somebody on the dock may talk."""
        route, trade = (haul["from"], haul["to"]), self.trade
        if trade.pick.random() < trade.rules["told"]:
            self.pirates.tell("prey", route, now, self.rules["news_travels"])
        if trade.wanted_by(haul, "pallas") and trade.pick.random() < trade.rules["told"]:
            self.sides["pallas"].tell("cargo", route, now, self.rules["news_travels"])

    def tell_factions(self, what, route, now, delay=0):
        for side in self.sides.values():
            side.tell(what, route, now, delay)

    def haul_robbed(self, route, now, taker):
        """You weren't there. Whether a freighter on this route loses its cargo, and what they got."""
        trade = self.trade
        for haul in list(trade.hauls) if trade else ():
            if {haul["from"], haul["to"]} == set(route) and haul["left"] < now and trade.wanted_by(haul, taker):
                escorted = trade.carrier(haul) == "mars"            # Its cutters go with it
                if trade.pick.random() < trade.rules["raid"]["escorted" if escorted else "alone"]:
                    return trade.rob(haul, taker, now)
        return {}

    def settle(self, now):
        """Nobody was there to see it, so dice say what came of an ambush."""
        raid = self.sides["pallas"].orders.get("raid")
        if raid and self.haul_robbed(raid, now, "pallas"):
            self.tell_factions("raid", raid, now, self.rules["news_travels"])
        orders, dice = self.pirates.orders, self.rules["dice"]
        if orders.get("do") != "ambush" or not self.band.flying():
            return
        robbed = self.haul_robbed(orders["route"], now, "pirates")
        roll = 0 if robbed else self.pick.random()
        if roll < dice["raid"]:
            self.pirates.tell("loot", orders["route"], now)
            self.raided(orders["route"], now)
        elif roll < dice["raid"] + dice["lost"]:
            self.band.lose_one()
            self.pirates.tell("lost", orders["route"], now)
            if self.trade:
                self.trade.game.news.pirate_lost(orders["route"], now, yours=False)

    # ---- What everybody hears ----

    def raided(self, route, now):
        """Traffic control hears about a raid, and warns ships that launch."""
        if not self.news or self.news["route"] != list(route) or now - self.news["at"] > TURN_SECONDS:
            self.tell_factions("raid", route, now, self.rules["news_travels"])
        self.news = {"route": list(route), "at": now}

    def warning(self, now):
        """The route traffic control warns you about, or None."""
        return self.news["route"] if self.news and 0 <= now - self.news["at"] < self.rules["news_seconds"] else None

    # ---- Saving ----

    def save(self):
        return {"next_turn": self.next_turn, "news": self.news, "pirates": self.pirates.save(),
                "sides": {faction: side.save() for faction, side in self.sides.items()}}

    def load(self, data):
        data = data or {}
        self.next_turn, self.news = data.get("next_turn"), data.get("news")
        self.pirates = Side(data.get("pirates"))
        self.sides = {faction: Side(data.get("sides", {}).get(faction)) for faction in COMMANDERS}
        if self.pirates.orders:
            self.band.carry_out(self.pirates.orders)
