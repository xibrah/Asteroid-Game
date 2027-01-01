"""Goods that come from somewhere: the four factions' orders, freighters that carry cargo, raids, shelves and crates."""
import inspect
import json

from driver import *
import kriegsspiel
import test_chapter_four as chapter_four
import test_pirates as pirates

RULES = dict(json.load(open("assets/data/trade.json", encoding="utf-8"))["rules"], memory_seconds=720)
ROUTES = [["psyche", "mars"], ["psyche", "luna"]]


def raid(route, seen=0):
    return {"what": "raid", "where": sorted(route), "seen": seen, "arrives": seen}


def trip(start, to, goods, waited=0):
    return {"from": start, "to": to, "goods": goods, "waited": waited}


def umpire():
    return g.space_travel.fleet.pirates.umpire


def turns(count):
    """Turns that go by while you're on foot."""
    for _ in range(count):
        quiet(g.nav.update, kriegsspiel.TURN_SECONDS)
        umpire().update(g.nav, on_foot=True)


def settled():
    chapter_four.settled()
    g.trade.pick.seed(3)
    g.space_travel.fleet.pick.seed(3)


def hauling(goods, start="mars", to="psyche"):
    """A freighter on its way."""
    side = g.trade.carrier({"from": start, "to": to})
    ship = next(ship for ship in g.space_travel.fleet.ships if ship.kind == "freighter" and ship.faction == side)
    g.trade.hauls.clear()
    return ship, g.trade.send(dict(trip(start, to, goods), ship=ship.number), g.nav.clock)


def shelf(place):
    quiet(g.load_location, place)
    return {row["id"]: row for row in g.home.catalogue()}


def test_commanders_only_get_paper():
    for commander in kriegsspiel.COMMANDERS.values():
        check("reports, choices, the time and the rules, nothing else", list(inspect.signature(commander).parameters) == ["reports", "choices", "now", "rules"])
    settled()
    turns(6)
    json.dumps({faction: [side.orders, side.reports] for faction, side in umpire().sides.items()})
    check("and what they write is plain data", all(side.orders for side in umpire().sides.values()))


def test_what_each_side_orders():
    check("a port orders what it's short of", kriegsspiel.quartermaster({"bed": 1}, {"bed": 3, "dish": 1}, {"dish": 1}) == {"bed": 2})
    risky, quiet_one = trip("mars", "psyche", {"dish": 1}, 90), trip("luna", "psyche", {"bed": 2})
    choices = {"free": [4], "requests": [risky, quiet_one], "routes": ROUTES}
    orders = kriegsspiel.mars_commander([], choices, 0, RULES)
    check("Mars sends whoever has waited longest", orders["send"][0]["from"] == "mars", orders)
    orders = kriegsspiel.mars_commander([raid(["mars", "psyche"])], choices, 0, RULES)
    check("but holds off after a raid there", orders["send"][0]["from"] == "luna", orders)
    risky["waited"] = RULES["patience"]
    orders = kriegsspiel.earth_commander([raid(["mars", "psyche"])], choices, 0, RULES)
    check("not for ever, and Earth does it the same way", orders["send"][0]["from"] == "mars", orders)
    check("Earth stays home when it's quiet", kriegsspiel.earth_commander([], choices, 0, RULES)["patrol"] is None)
    check("and patrols where there was a raid", kriegsspiel.earth_commander([raid(ROUTES[1])], choices, 0, RULES)["patrol"] == ROUTES[1])
    cargo = dict(raid(["ceres", "luna"]), what="cargo")
    check("Pallas goes after Earth's goods", kriegsspiel.pallas_commander([cargo], choices, 0, RULES)["raid"] == ["ceres", "luna"])
    check("but only if it has heard of them", kriegsspiel.pallas_commander([raid(ROUTES[0])], choices, 0, RULES)["raid"] is None)
    check("Psyche keeps its miners in", kriegsspiel.psyche_commander([raid(ROUTES[0])], choices, 0, RULES)["stay_in"])
    check("not for trouble elsewhere", not kriegsspiel.psyche_commander([raid(["ceres", "luna"])], choices, 0, RULES)["stay_in"])


def test_ships_do_as_they_are_told():
    settled()
    fleet = g.space_travel.fleet
    umpire().sides["earth"].tell("raid", ["psyche", "luna"], g.nav.clock)
    umpire().sides["psyche_township"].tell("raid", ["psyche", "luna"], g.nav.clock)
    turns(1)
    yacht = next(ship for ship in fleet.ships if ship.kind == "yacht" and ship.path[0] == "between")
    check("a yacht patrols the route", set(yacht.path[1:3]) == {"psyche", "luna"}, yacht.path)
    miners = [ship.path[2] for ship in fleet.ships if ship.kind == "miner"]
    check("the miners stay close", miners == [130, 160, 110], miners)
    for side in umpire().sides.values():
        side.reports.clear()
    fleet.carry_out({"earth": {"patrol": None}, "pallas": {"raid": None}, "psyche_township": {"stay_in": False}}, RULES)
    check("and everybody goes back to normal", [ship.path for ship in fleet.ships if ship.kind != "pirate"]
          == [entry["path"] for entry in fleet.rules["fleet"] if entry["kind"] != "pirate"])


def test_everything_traded_has_somewhere_to_go():
    settled()
    pieces, ports = g.home.pieces, g.trade.ports
    wanted = {piece for port in ports.values() for piece in port["wants"]}
    check("what's worth trading is wanted somewhere", wanted == {name for name, piece in pieces.items() if piece.get("trade")},
          wanted ^ {name for name, piece in pieces.items() if piece.get("trade")})
    for port, about in ports.items():
        for piece in about["wants"]:
            check(f"{piece} doesn't start where it's going", g.trade.made_at(piece) not in (None, port))


def test_who_flies_what():
    settled()
    turns(20)
    fleet = g.space_travel.fleet
    for haul in g.trade.hauls:
        check("each side flies its own trips", fleet.ships[haul["ship"]].faction == g.trade.carrier(haul), haul)
    rodgers, merchant = [next(ship for ship in fleet.ships if ship.kind == "freighter" and ship.faction == side) for side in ("mars", "earth")]
    privateer = next(ship for ship in fleet.ships if ship.kind == "privateer")
    check("Pallas goes for Earth's ships and leaves Mars's alone", privateer.fights_with(merchant) and not privateer.fights_with(rodgers))
    check("pirates don't care whose they are", all(fleet.pirates.ships()[0].fights_with(ship) for ship in (rodgers, merchant)))
    check("nor would Pallas take Earth's goods off a Martian ship", not g.trade.wanted_by(trip("mars", "psyche", {"bed": 1}), "pallas"))


def test_shelves_empty_and_fill_again():
    settled()
    g.trade.stock["psyche"] = {piece: 0 for piece in g.trade.stock["psyche"]}
    check("nothing left", shelf("township_store")["charging_dock"]["sold_out"])
    check("and it says so", not shelf("township_store")["charging_dock"]["can_afford"])
    g.trade.rules["sold"], sold = 0, g.trade.rules["sold"]
    told, g.trade.rules["told"] = g.trade.rules["told"], 0
    turns(1)
    check("freighters set out", g.trade.hauls and all(haul["goods"] for haul in g.trade.hauls))
    check("one trip each", len({haul["ship"] for haul in g.trade.hauls}) == len(g.trade.hauls))
    turns(24)
    g.trade.rules["sold"], g.trade.rules["told"] = sold, told
    check("and the shelves are full again", g.trade.stock["psyche"]["bed"] == 3 and g.trade.stock["psyche"]["charging_dock"] == 2, g.trade.stock)


def test_buying_what_was_shipped_in():
    settled()
    g.player.credits = 500
    rows = shelf("ceres_port")
    check("Ceres sells Psyche's toolboxes", rows["toolbox"]["note"].endswith("Made on Psyche") and not rows["toolbox"]["home"])
    check("for more than they cost at home", rows["toolbox"]["price"] == 60, rows["toolbox"]["price"])
    check("the store at home never runs out of them", "sold_out" not in shelf("township_store")["toolbox"])
    g.trade.stock["ceres"]["toolbox"] = 1
    row = shelf("ceres_port")["toolbox"]
    check("the last one costs more", row["price"] == 70, row["price"])
    keeper = next(npc for npc in g.npcs if npc.id == "ceres_stallholder")
    g.docked_location = "ceres_port"
    quiet(g.home.buy, keeper, row)
    check("bought, and aboard your ship", g.home.aboard.get("toolbox") == 1 and g.player.credits == 430, (g.home.aboard, g.player.credits))
    row = shelf("ceres_port")["toolbox"]
    check("and that was the last", row["sold_out"] and g.home.buy(keeper, row) == g.trade.words["none_left"] and g.player.credits == 430)


def test_a_raid_empties_a_shelf():
    settled()
    g.trade.stock["psyche"]["charging_dock"] = 0
    ship, haul = hauling({"charging_dock": 2})
    check("on its way", shelf("township_store")["charging_dock"]["note"] == g.trade.words["on_its_way"])
    umpire().pirates.orders = {"do": "ambush", "route": ["psyche", "mars"], "along": .5}
    raids, g.trade.rules["raid"] = g.trade.rules["raid"], {"alone": 1, "escorted": 1}
    quiet(g.nav.update, 5)
    umpire().settle(g.nav.clock)
    check("pirates have it", not g.trade.hauls and umpire().news["route"] == ["psyche", "mars"], g.trade.hauls)
    check("the store knows", shelf("township_store")["charging_dock"]["note"] == g.trade.words["robbed"]["pirates"])
    check("it's on the public record", g.news.reports[-1]["what"] == "robbed_pirates" and g.news.reports[-1]["goods"] == ["charging_dock"], g.news.reports)
    for side in umpire().sides.values():
        check("every side will hear of it", any(report["what"] == "raid" and report["arrives"] > g.nav.clock for report in side.reports), (side.reports, g.nav.clock))
    hauling({"watch_console": 1, "toolbox": 1}, "luna", "ceres")
    quiet(g.nav.update, 5)
    check("Pallas takes only what Earth made", umpire().haul_robbed(["ceres", "luna"], g.nav.clock, "pallas") == {"watch_console": 1}
          and g.trade.hauls[0]["goods"] == {"toolbox": 1})
    g.trade.rules["raid"] = raids
    g.player.credits = 500
    row = shelf("the_core_museum")["watch_console"]
    check("and sells it cheaper, as reparations", row["price"] == 145 and row["note"].endswith("Reparations, from Earth"), row)
    g.docked_location = "pallas_wardenhouse"
    quiet(g.home.buy, next(npc for npc in g.npcs if npc.id == "museum_shopkeeper"), row)
    check("while it lasts", "watch_console" not in shelf("the_core_museum") and g.home.aboard["watch_console"] == 1)


def test_lost_ships_are_replaced_while_you_walk():
    settled()
    fleet = g.space_travel.fleet
    lost = [fleet.pirates.ships()[0], next(ship for ship in fleet.ships if ship.kind == "freighter")]
    dice, fleet.pirates.rules["dice"] = fleet.pirates.rules["dice"], {"raid": 0, "lost": 0}
    for ship in lost:
        ship.alive, ship.down_for = False, 0
    turns(1)
    check("not at once", not any(ship.alive for ship in lost))
    turns(8)
    fleet.pirates.rules["dice"] = dice
    check("but in a day or two", all(ship.alive for ship in lost), [ship.down_for for ship in lost])


def crates():
    return [bit for bit in g.space_travel.asteroid_field.resource_particles if getattr(bit, "piece", None)]


def test_pirates_rob_a_freighter_and_you_take_it_back():
    space, fleet, band = pirates.setup(ore=0)
    freighter, haul = hauling({"charging_dock": 2})
    freighter.placed = True
    raider = band.ships()[0]
    raider.pos, raider.placed = (freighter.pos[0] + 50, freighter.pos[1]), True
    space.ship_pos = [freighter.pos[0], freighter.pos[1] + 600]
    fleet.nav = g.nav
    freighter.hull = 1 + freighter.stats["hull"] * g.trade.rules["gives_up_at"]
    fleet.rules["kinds"]["pirate"]["accuracy"], usual = 1, fleet.rules["kinds"]["pirate"]["accuracy"]
    fleet.fire(raider, freighter)
    fleet.rules["kinds"]["pirate"]["accuracy"] = usual
    check("the freighter gives up its cargo", raider.goods == {"charging_dock": 2} and not g.trade.hauls and freighter.alive, raider.goods)
    check("and you hear it", fleet.notice[0] == g.trade.words["radio"]["pirates"], fleet.notice)
    check("they make off with it", raider.path[0] == "hide" and raider.choose(fleet.player, fleet.rules) is None)
    raider.shield, raider.hull = 0, 1
    raider.take_hit(5, fleet.player)
    fleet.player_hit(raider, True)
    check("shoot it down and the crates spill", [bit.piece for bit in crates()] == ["charging_dock"] * 2)
    seen = [bit for bit in space.space_view_state()["ore"] if bit["resource"] == "Charging Dock"] or space.space_view_state()["ore"]
    check("the 3D game sees them", len(seen) >= 2, seen)
    for bit in crates():
        bit.x, bit.y = space.ship_pos
    space.asteroid_field.collect_resources(*space.ship_pos, 80, None, 100)
    check("pick them up", g.trade.hold == {"charging_dock": 2} and "charging_dock" not in space.asteroid_field.collected_resources, g.trade.hold)
    check("they take up room", space.asteroid_field.other_cargo() == 10)


def test_what_to_do_with_crates():
    settled()
    g.trade.hold = {"charging_dock": 2, "toolbox": 1}
    g.trade.stock["psyche"]["charging_dock"] = 0
    rows = shelf("township_store")
    check("the store wants the docks, not the toolbox", "hand_over:charging_dock" in rows and "hand_over:toolbox" not in rows)
    credits, points = g.player.credits, g.player.reputation["psyche_township"]
    said = g.home.buy(None, rows["hand_over:charging_dock"])
    check("they pay you for it", g.player.credits == credits + 75 and "75" in said, said)
    check("and Psyche likes it", g.player.reputation["psyche_township"] == points + 2)
    check("it's on the shelf now", g.trade.stock["psyche"]["charging_dock"] == 1 and "sold_out" not in shelf("township_store")["charging_dock"])
    quiet(g.load_location, "home")
    g.home.side, g.home.index = "carried", 0
    owned = dict(g.home.owned)
    check("at home they're in the locker's list", g.home.rows("carried")[0][:2] == ("goods", "charging_dock"), g.home.rows("carried"))
    g.home.move(everything=True)
    g.home.move(everything=True)
    check("put away, they're yours", g.home.owned.get("toolbox", 0) == owned.get("toolbox", 0) + 1 and not g.trade.hold, g.home.owned)


def test_beaten_you_lose_the_crates_too():
    space, fleet, band = pirates.setup(ore=20)
    pirates.bring(space, band)
    band.now = g.nav.clock
    g.trade.hold, g.home.aboard = {"toolbox": 2}, {"telescope": 1}
    band.rob(band.rules["share"]["asked"], band.ships()[0])
    check("half your ore is only ore", g.trade.hold == {"toolbox": 2} and g.home.aboard == {"telescope": 1})
    band.rob(band.rules["share"]["beaten"], band.ships()[0])
    robber = band.ships()[0]
    check("everything is everything, your furniture too", not g.trade.hold and not g.home.aboard and robber.goods == {"toolbox": 2, "telescope": 1}, robber.goods)
    band.lost(robber, yours=True)
    for bit in crates():
        bit.x, bit.y = space.ship_pos
    space.asteroid_field.collect_resources(*space.ship_pos, 80, None, 1000)
    check("shoot them down and you can have it back", g.home.aboard == {"telescope": 1} and g.trade.hold == {"toolbox": 2}, (g.home.aboard, g.trade.hold))
    g.home.aboard, g.trade.hold = {}, {}


def test_shooting_a_freighter_down():
    space, fleet, band = pirates.setup(ore=0)
    freighter, haul = hauling({"dish": 1}, "luna", "psyche")
    freighter.placed, fleet.nav = True, g.nav
    freighter.hull, freighter.shield = 1, 0
    freighter.take_hit(5, fleet.player)
    fleet.player_hit(freighter, True)
    check("its cargo is adrift", [bit.piece for bit in crates()][-1] == "dish" and not g.trade.hauls)
    yacht = next(ship for ship in fleet.ships if ship.kind == "yacht")
    yacht.alive = yacht.placed = True
    yacht.pos = freighter.pos
    fleet.player_hit(freighter, True)
    check("and Earth minds, when it sees you do it", g.player.reputation["earth"] <= -15, g.player.reputation)


def test_saving():
    settled()
    turns(5)
    g.trade.hold = {"dish": 1}
    kept, sides = json.loads(json.dumps(g.trade.save())), json.loads(json.dumps(umpire().save()))
    quiet(g.save_system.save_game, "trade")
    g.trade.load(None)
    umpire().load(None)
    check("a new game starts full", g.trade.stock["psyche"]["bed"] == 3 and not g.trade.hauls)
    quiet(g.save_system.load_game, "trade.json")
    check("shelves, hauls and crates come back", json.loads(json.dumps(g.trade.save())) == kept)
    check("and what everybody knows", json.loads(json.dumps(umpire().save())) == sides)


def test_what_the_3d_client_hears():
    settled()
    g.trade.hold = {}
    quiet(g.trade.spill, g.space_travel.ship_pos, {"toolbox": 1})
    seen = g.space_travel.space_view_state()
    check("a crate says what's in it", "toolbox" in [bit["crate"] for bit in seen["ore"]])
    check("and loose ore isn't a crate", all(bit["crate"] is None for bit in seen["ore"] if bit["resource"] != "Toolbox"))
    g.trade.hold = {"toolbox": 2}
    check("the cargo gauge counts the room crates take", g.space_travel.space_view_state()["you"]["cargo"]["Toolbox"] == g.trade.room())
    g.trade.hold = {}


def test_the_factions_orders_leave_the_pirates_alone():
    settled()
    fleet, band = g.space_travel.fleet, g.space_travel.fleet.pirates
    band.carry_out({"do": "ambush", "route": ["psyche", "ceres"], "along": .5})
    fleet.carry_out({faction: side.orders for faction, side in umpire().sides.items()}, g.trade.rules)
    check("they still wait where their captain sent them", all(ship.path[0] == "ambush" for ship in band.ships()), [ship.path for ship in band.ships()])
    band.carry_out({"do": "lie_low"})
    check("and go home when told", all(ship.path[0] == "hide" for ship in band.ships()))
