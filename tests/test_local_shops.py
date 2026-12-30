"""What you can only buy where it comes from: furniture at each place's own shop, and the gun shops on Ceres and Pallas."""
import json
import os

from driver import *
import home
import test_chapter_four as chapter_four
from test_maps import beside, reachable, tiles

SELLERS = {"township_store": "storekeeper", "ceres_port": "ceres_stallholder", "the_core_museum": "museum_shopkeeper",
           "luna_spaceport": "luna_clerk", "rusty_rocket": "ruby"}
GUN_SHOPS = {"port_arms": ("ceres_port", "ceres_gunsmith", {"space_pistol", "sighted_rifle"}),
             "commons_armory": ("pallas_wardenhouse", "pallas_gunsmith", {"mining_laser", "scattergun"})}


# Out in the world, nobody gets behind these or up to them, so their footprints there leave some of them out
MORE_AT_HOME = {"bandstand", "tow_tractor", "tree_a", "antenna", "dish", "blast_fence"}


def person(npc_id):
    return next(npc for npc in g.npcs if npc.id == npc_id)


def test_each_place_sells_its_own():
    chapter_four.settled()
    seen = {}
    for place, seller in SELLERS.items():
        quiet(g.load_location, place)
        if seller != "storekeeper":          # Somebody on shift stands in for Lars
            check(f"{seller} sells furniture at {place}", "furniture" in person(seller).shop_tabs)
        for row in g.home.catalogue():
            if not row["home"]:
                continue                     # Shipped in from somewhere else: see test_trade.py
            check(f"{row['id']} is sold in one place", row["id"] not in seen, seen.get(row["id"]))
            seen[row["id"]] = place
        check(f"{place} has something of its own", list(seen.values()).count(place) >= 2)
    kept_back = {name for name, piece in g.home.pieces.items() if piece.get("salvage")}
    check("everything is sold somewhere, or has to turn up", set(seen) == set(g.home.pieces) - kept_back, set(g.home.pieces) - set(seen))


def test_everything_comes_from_somewhere():
    chapter_four.settled()
    makers = g.home.words["made"]
    for piece in g.home.pieces.values():
        check(f"{piece['id']} was made by somebody", piece["made"] in makers, piece["made"])
        check(f"{piece['id']}: goods worth trading aren't salvage", not (piece.get("trade") and piece.get("salvage")))
    check("each of the four has something to trade",
          {"psyche", "luna", "earth", "mars"} <= {piece["made"] for piece in g.home.pieces.values() if piece.get("trade")})
    quiet(g.load_location, "luna_spaceport")
    notes = {row["id"]: row["note"] for row in g.home.catalogue()}
    check("the shop says who made it", notes["telescope"].endswith("Made on Luna"), notes)
    quiet(g.initialize_merchant_system)
    font, room = g.merchant_system.font_small, 0
    for piece in g.home.pieces.values():
        room = max(room, font.size(f"{piece['note']}. {makers[piece['made']]}")[0])
    check("and it fits beside the price", room <= 640, room)


def test_buying_far_from_home():
    chapter_four.settled()
    quiet(g.load_location, "ceres_port")
    top_up()
    g.docked_location = "ceres_port"
    keeper = person("ceres_stallholder")
    g.player.rect.center = keeper.rect.move(0, TILE).center
    g.player.credits = 200
    key(pygame.K_t)
    check("the stall has one page", g.game_state == S.MERCHANT and g.merchant_system.tabs == ["furniture"])
    chapter_four.shop("navy_locker")
    key(pygame.K_ESCAPE)
    check("it's aboard the ship, not at home", g.home.aboard == {"navy_locker": 1} and not g.home.owned and g.player.credits == 60)
    check("it takes up room in the hold", g.cargo_used == home.PIECE_ROOM)
    quiet(g.load_location, "home")
    check("your ship is still on Ceres, so there's nothing to unload", not any(row[0] == "piece" for row in g.home.rows("carried")))
    g.docked_location = "shipyard_station"
    g.home.side, g.home.index = "carried", 0
    check("the locker lists it", g.home.rows("carried")[0] == ("piece", "navy_locker", g.home.pieces["navy_locker"]["name"], 1))
    g.home.move(everything=False)
    check("and it's ready to put down", g.home.owned == {"navy_locker": 1} and not g.home.aboard and g.cargo_used == 0)
    g.home.ore = {"iron": 7}
    new = {"id": "navy_locker", "x": 15, "y": 11, "flip": False, "facing": 0}
    check("there's room for it", g.home.problem(new) is None)
    g.home.placed.append(new)
    g.home.build_walls()
    g.player.rect.topleft = (16 * TILE, 12 * TILE)
    quiet(frames, 1)
    check("it opens from either half", "locker" in g.home.prompt())
    key(pygame.K_e)
    check("and it shares what your other lockers hold", g.home.mode == "storage" and g.home.rows("stored")[0][3] == 7)


def test_the_same_out_in_the_world():
    """A piece that also stands somewhere as a prop blocks the same tiles there. ART_GUIDE.md: its picture is the same file."""
    new_game()
    pieces, found = g.home.pieces, set()
    for name in sorted(os.listdir("assets/maps")):
        if not name.endswith("_props.json"):
            continue
        with open(os.path.join("assets", "maps", name), encoding="utf-8") as file:
            listed = json.load(file)["props"]
        for prop in listed:
            piece = pieces.get(prop.get("id"))
            if not piece:
                continue
            found.add(prop["id"])
            if prop["id"] in MORE_AT_HOME:
                continue
            solid = [row.replace(".", "") for row in prop["footprint"] if "#" in row]
            wide, deep = piece["size"]
            check(f"{name}: {prop['id']}", solid == (["#" * wide] * deep if piece["solid"] else []), prop["footprint"])
    check("most of them stand somewhere", len(found) >= 30, sorted(found))


def test_most_props_can_be_yours():
    """There's a home big enough for each piece, and every side of it has a picture."""
    chapter_four.settled()
    quiet(g.load_location, "home")
    g.home.placed.clear()
    g.home.build_walls()
    for piece in g.home.pieces.values():
        turns = (0,) if piece["on"] == "wall" else (0, 90, 180, 270)
        for facing in turns:
            fits = any(not g.home.problem({"id": piece["id"], "x": x, "y": y, "flip": False, "facing": facing})
                       for y in range(6, 20) for x in range(10, 26))
            check(f"{piece['id']} fits at home, turned {facing}", fits)
            if facing and not piece.get("flat") and not piece.get("round"):
                check(f"{piece['id']} has a picture, turned {facing}", os.path.exists(f"assets/art/furniture/{piece['id']}_{facing}.png"))


def test_the_gun_shops():
    chapter_four.settled()
    for shop, (town, keeper, stock) in GUN_SHOPS.items():
        quiet(g.load_location, town)
        open_tiles = reachable()
        door = g.buildings.entrance(shop)
        check(f"{shop}: its door can be reached", len(door) == 2 and all(beside(tuple(spot)) & open_tiles for spot in door))
        check(f"{shop}: the door is marked on the map", {tuple(spot) for spot in door} <= set(tiles("a")))
        x, y = next(iter(beside(tuple(door[0])) & open_tiles))
        g.player.rect.topleft = (x * TILE, y * TILE)
        top_up()
        quiet(frames, 1)
        check(f"{shop}: the hint names it", g.buildings.prompt() == f"Press E to go into {g.buildings.buildings[shop]['called']}", g.buildings.prompt())
        key(pygame.K_e)
        check(f"{shop}: inside", g.current_level["name"] == shop)
        open_tiles, counter = reachable(), min(y for x, y in tiles("g"))
        check(f"{shop}: a way out", set(tiles("exit")) <= open_tiles)
        check(f"{shop}: nobody walks onto the range", all(y > counter for x, y in open_tiles))
        check(f"{shop}: you can reach the guns", all(beside(spot) & open_tiles for spot in tiles("g")))
        told = json.loads(json.dumps(g.gun_range.tell()))
        letters = told["letters"].split("\n")
        check(f"{shop}: as many guns as places for them", sum(line.count("G") for line in letters) == len(told["counter"]))
        check(f"{shop}: they're the ones it sells", set(told["counter"]) == stock)
        check(f"{shop}: START, MARK and a score board", all(sum(line.count(letter) for line in letters) == 1 for letter in "tdn"))
        check(f"{shop}: the map is one width", len({len(line) for line in letters}) == 1)
        g.player.credits = 1000
        g.player.rect.center = person(keeper).rect.move(-2 * TILE, 0).center
        key(pygame.K_t)
        check(f"{shop}: you trade across the counter", g.game_state == S.MERCHANT, g.game_state)
        check(f"{shop}: its stock", {row["id"] for row in g.shops.goods(person(keeper))} == stock)
        gun = sorted(stock)[0]
        chapter_four.shop(gun)
        key(pygame.K_ESCAPE)
        check(f"{shop}: and it's yours", gun in g.gun_range.arms()["carried"])
        go("exit")
        key(pygame.K_e)
        check(f"{shop}: out again, by its door", g.current_level["name"] == town and g.buildings.nearby() == shop, g.current_level["name"])
    check("neither is a place where security comes for you", not set(GUN_SHOPS) & set(g.gun_rules.places))


def test_a_best_score_for_each_range():
    chapter_four.settled()
    done = {"range": "event", "visit": 1, "id": 1, "what": "round", "score": 900, "shots": 40, "hits": 30, "longest": 12}
    quiet(g.load_location, "port_arms")
    check("a round at Port Arms", g.gun_range.hear(done) and g.gun_range.tell()["best"] == 900)
    quiet(g.load_location, "commons_armory")
    check("nothing yet on Pallas", g.gun_range.tell()["best"] == 0)
    check("a new visit starts counting again", g.gun_range.hear(dict(done, score=300)) and g.gun_range.tell()["best"] == 300)
    quiet(g.save_system.save_game, "ranges")
    chapter_four.settled()
    quiet(g.save_system.load_game, "ranges.json")
    check("each is saved", g.gun_range.bests["port_arms"] == 900 and g.gun_range.bests["commons_armory"] == 300)
    g.gun_range.load({"best": 640})
    check("a score from before there were three is The Loud End's", g.gun_range.bests == {"gun_shop": 640})
