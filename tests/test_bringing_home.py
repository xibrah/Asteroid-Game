"""Furniture from far away: it's in your ship until you unload it at home."""
from driver import *
import home
import test_chapter_four as chapter_four


def buy(place, docked):
    """Buy the first thing its shop has."""
    quiet(g.load_location, place)
    top_up()
    g.docked_location = docked
    g.player.credits = 1000
    row = g.home.catalogue()[0]
    return row, g.home.buy(list(g.npcs)[0], row)


def test_where_it_goes():
    chapter_four.settled()
    for place, docked in (("ceres_port", "ceres_port"), ("rusty_rocket", "ceres_port"), ("the_core_museum", "pallas_wardenhouse"), ("luna_spaceport", "luna_spaceport")):
        g.home.aboard.clear()
        row, told = buy(place, docked)
        check(f"from {place}, it's loaded aboard", g.home.aboard == {row["id"]: 1} and "aboard" in told and not g.home.owned, told)
    g.home.aboard.clear()
    row, told = buy("township_store", "shipyard_station")
    check("from the township, it's carried round", g.home.owned == {row["id"]: 1} and not g.home.aboard and "delivered" in told, told)


def test_when_it_cant():
    chapter_four.settled()
    row, told = buy("luna_spaceport", "ceres_port")
    check("no ship here", told == g.home.words["no_ship"] and g.player.credits == 1000 and not g.home.aboard, told)
    g.collected_resources["iron"] = g.cargo_limit - 4
    row, told = buy("luna_spaceport", "luna_spaceport")
    check("no room", told == g.home.words["no_room"] and g.player.credits == 1000 and not g.home.aboard, told)
    g.collected_resources["iron"] = g.cargo_limit - 5
    row, told = buy("luna_spaceport", "luna_spaceport")
    check("just enough", g.home.aboard == {row["id"]: 1} and g.cargo_used == g.cargo_limit)
    field = g.space_travel.asteroid_field
    check("in space it counts too", field.other_cargo() == home.PIECE_ROOM)


def test_unloading():
    chapter_four.settled()
    g.docked_location = "shipyard_station"
    g.home.aboard = {"tow_tractor": 2, "telescope": 1}
    quiet(g.load_location, "home")
    check("you're told", g.awakening.notice == g.home.words["unload"], g.awakening.notice)
    quiet(g.home.start_decorating)
    g.home.put_down()
    check("and again, if you've nothing to put down", g.awakening.notice == g.home.words["unload"])
    g.home.mode, g.home.side, g.home.index = "storage", "carried", 0
    key(pygame.K_RETURN)
    check("one at a time", g.home.owned == {"tow_tractor": 1} and g.home.aboard == {"tow_tractor": 1, "telescope": 1}, g.home.aboard)
    key(pygame.K_a)
    key(pygame.K_a)
    check("or all of a kind", g.home.owned == {"tow_tractor": 2, "telescope": 1} and not g.home.aboard, g.home.owned)
    quiet(g.draw)
    check("it doesn't go back aboard", not any(row[0] == "piece" for side in ("carried", "stored") for row in g.home.rows(side)))


def test_the_tug_and_saving():
    chapter_four.settled()
    g.docked_location = "luna_spaceport"
    g.home.aboard = {"tow_tractor": 1}
    g.home.owned = {"telescope": 1}
    quiet(g.awakening.go_dark_flying)
    check("the tug brings your furniture in with you", g.home.aboard == {"tow_tractor": 1})
    quiet(g.save_system.save_game, "aboard")
    g.home.aboard, g.home.owned = {}, {}
    quiet(g.save_system.load_game, "aboard.json")
    check("it's saved", g.home.aboard == {"tow_tractor": 1} and g.home.owned == {"telescope": 1}, g.home.aboard)
    old = g.home.save()
    del old["aboard"]
    g.home.load(old)
    check("what an older save had delivered is still there", g.home.owned == {"telescope": 1} and g.home.aboard == {})
    g.home.aboard = {"tow_tractor": 2}
    g.game_state = S.INVENTORY
    quiet(g.draw)
    g.game_state = S.OVERWORLD


def test_beside_the_crates():
    """What you pick up in space shares the hold and the locker, but it isn't the same pile."""
    chapter_four.settled()
    g.docked_location = "shipyard_station"
    g.home.aboard, g.trade.hold = {"toolbox": 1}, {"toolbox": 1, "charging_dock": 2}
    g.collected_resources.clear()
    g.collected_resources["iron"] = 10
    check("they all take up room", g.cargo_used == 10 + 4 * home.PIECE_ROOM and g.space_travel.asteroid_field.other_cargo() == 20, g.cargo_used)
    quiet(g.load_location, "home")
    g.home.side, g.home.index = "carried", 0
    for _ in range(3):
        g.home.move(everything=True)
    check("the locker unloads both", g.home.owned == {"toolbox": 2, "charging_dock": 2} and not g.home.aboard and not g.trade.hold, g.home.owned)
    check("and leaves the ore", g.home.rows("carried")[0][0] == "ore" and g.cargo_used == 10)
