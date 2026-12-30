"""The gun shop in the machine depths: getting there, buying a gun, and what the 3D game is told and says back."""
import json

from driver import *
import test_chapter_four as chapter_four
from test_maps import beside, reachable, tiles


def go_in():
    quiet(g.load_location, "psyche_township")
    g.player.rect.topleft = (34 * TILE, 76 * TILE)
    quiet(frames, 2)
    check("the hint says what's behind the door", g.buildings.prompt() == "Press E to go into the Loud End", g.buildings.prompt())
    key(pygame.K_e)
    quiet(frames, 2)
    check("you're in the gun shop", g.current_level["name"] == "gun_shop")


def keeper():
    return next(npc for npc in g.npcs if npc.id == "gunsmith")


def test_the_way_in_and_out():
    chapter_four.settled()
    quiet(g.load_location, "psyche_township")
    open_tiles = reachable()
    for spot in g.buildings.entrance("gun_shop"):
        check(f"the door at {spot} can be reached", beside(tuple(spot)) & open_tiles)
    go_in()
    open_tiles = reachable()
    counter = min(y for x, y in tiles("g"))
    check("there's a way out", set(tiles("exit")) & open_tiles)
    check("nobody walks onto the range", all(y > counter for x, y in open_tiles))
    check("you can reach the counter with the guns", all(beside(spot) & open_tiles for spot in tiles("g")))
    g.player.rect.topleft = (tiles("exit")[0][0] * TILE, tiles("exit")[0][1] * TILE)
    key(pygame.K_e)
    check("back in the depths", g.current_level["name"] == "psyche_township" and g.player.rect.y // TILE in (76, 77))


def test_open_from_the_start():
    new_game()
    read()
    top_up()
    go_in()
    g.player.credits = 150
    g.shops.buy(keeper(), {row["id"]: row for row in g.shops.goods(keeper())}["space_pistol"])
    check("a gun before you have a ship", g.gun_range.arms()["carried"] == ["space_pistol"] and not g.awakening.ship_flies())


def test_buying_a_gun():
    chapter_four.settled()
    go_in()
    g.player.credits = 1000
    rows = {row["id"]: row for row in g.shops.goods(keeper())}
    check("four guns for sale", set(rows) == {"space_pistol", "mining_laser", "scattergun", "sighted_rifle"})
    check("at their price", rows["space_pistol"]["price"] == 150)
    check("you have none yet", g.gun_range.arms()["carried"] == [])
    g.shops.buy(keeper(), rows["space_pistol"])
    check("it's yours, and paid for", g.gun_range.arms()["carried"] == ["space_pistol"] and g.player.credits == 850)
    check("one is enough", g.shops.goods(keeper())[0]["owned"])
    quiet(g.save_system.save_game, "gun")
    chapter_four.settled()
    check("a new game has none", g.gun_range.arms()["carried"] == [])
    quiet(g.save_system.load_game, "gun.json")
    check("it's saved", g.gun_range.arms()["carried"] == ["space_pistol"])


def test_what_the_3d_game_is_told():
    chapter_four.settled()
    go_in()
    told = json.loads(json.dumps(g.gun_range.tell()))
    items = {item["id"]: item for item in g.items_data}
    for gun_id, gun in told["guns"].items():
        check(f"{gun_id} is as strong as its item says", gun["damage"] == items[gun_id]["properties"]["damage"] and gun["name"] == items[gun_id]["name"])
    check("the counter has known guns", all(gun_id in told["guns"] for gun_id in told["counter"]))
    letters = told["letters"].split("\n")
    check("as many guns as places for them", sum(line.count("G") for line in letters) == len(told["counter"]))
    check("a sign to start, and a score board", "t" in told["letters"] and "n" in told["letters"])


def test_a_round():
    chapter_four.settled()
    go_in()
    done = {"range": "event", "visit": 1, "id": 1, "what": "round", "score": 900, "shots": 40, "hits": 30, "longest": 12}
    check("a round is heard", g.gun_range.hear(done) and g.gun_range.tell()["best"] == 900)
    check("but only once", not g.gun_range.hear(dict(done, score=950)) and g.gun_range.best == 900)
    check("a worse one changes nothing", g.gun_range.hear(dict(done, id=2, score=100)) and g.gun_range.best == 900)
    for wrong in ({"score": -1}, {"score": "lots"}, {"score": 10 ** 9}, {"hits": 41}, {"what": "won"}, {"longest": None}, {"score": True}):
        check(f"nonsense is ignored: {wrong}", not g.gun_range.hear(dict(done, id=3, **wrong)))
    quiet(g.save_system.save_game, "range")
    g.gun_range.best = 0
    quiet(g.save_system.load_game, "range.json")
    check("the best score is saved", g.gun_range.best == 900)
    quiet(g.load_location, "psyche_township")
    check("not from the street", not g.gun_range.hear(dict(done, id=9, score=5000)))
    quiet(g.save_system.load_game, "finished_chapter_three.json")
    check("an older save starts at nothing", g.gun_range.best == 0)
