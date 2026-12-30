# Asteroid Frontier RPG
# Kriegsspiel: the war game that runs behind the frontier, named after the old one played with an umpire.
#
# Each side has a commander, who gives orders knowing only what's in that side's reports: what its own ships saw, and
# what friends in port passed on. Reports take time to arrive, so they can be out of date. The umpire knows the truth.
# Every TURN_SECONDS it hands out the reports, asks each commander for orders, and sees them carried out. While you fly,
# the ships really fly and fight (space_npcs.py, pirates.py). The time you spent on foot is settled with dice when you
# next launch.
#
# Only the pirates are commanded so far: their captain in space, and whoever leads a party that comes aboard your ship. For another side, write a commander like pirate_captain(): it takes reports and
# choices, and returns orders as plain data. It must never be handed the game itself, or it would know too much. That
# also means anybody who can read a report and write an order could sit in its place.
#
# Numbers are in assets/data/pirates.json. The clock is nav.clock, which runs wherever you are.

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

    def update(self, nav):
        """Called while you fly. Plays any turns that are due."""
        now = nav.clock
        if self.next_turn is None or self.next_turn - now > TURN_SECONDS:     # A new game, or an older clock
            self.next_turn = now
        away = int((now - self.next_turn) // TURN_SECONDS)       # Whole turns that went by without you
        if away > MOST_TURNS:
            self.next_turn += (away - MOST_TURNS) * TURN_SECONDS
        while self.next_turn <= now:
            self.turn(self.next_turn, away=now - self.next_turn >= TURN_SECONDS)
            self.next_turn += TURN_SECONDS

    def turn(self, now, away=False):
        side = self.pirates
        side.forget(now, self.rules["memory_seconds"])
        side.orders = pirate_captain(side.known(now), self.rules["routes"], now, self.rules, self.pick)
        self.band.carry_out(side.orders)
        if away:
            self.band.time_passed(TURN_SECONDS)
            self.settle(now)

    def settle(self, now):
        """Nobody was there to see it, so dice say what came of an ambush."""
        orders, dice = self.pirates.orders, self.rules["dice"]
        if orders["do"] != "ambush" or not self.band.flying():
            return
        roll = self.pick.random()
        if roll < dice["raid"]:
            self.pirates.tell("loot", orders["route"], now)
            self.raided(orders["route"], now)
        elif roll < dice["raid"] + dice["lost"]:
            self.band.lose_one()
            self.pirates.tell("lost", orders["route"], now)

    # ---- What everybody hears ----

    def raided(self, route, now):
        """Traffic control hears about a raid, and warns ships that launch."""
        self.news = {"route": list(route), "at": now}

    def warning(self, now):
        """The route traffic control warns you about, or None."""
        return self.news["route"] if self.news and 0 <= now - self.news["at"] < self.rules["news_seconds"] else None

    # ---- Saving ----

    def save(self):
        return {"next_turn": self.next_turn, "news": self.news, "pirates": self.pirates.save()}

    def load(self, data):
        data = data or {}
        self.next_turn, self.news = data.get("next_turn"), data.get("news")
        self.pirates = Side(data.get("pirates"))
        if self.pirates.orders:
            self.band.carry_out(self.pirates.orders)
