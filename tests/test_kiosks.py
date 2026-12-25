"""Chargers are kiosks: solid, standing up, and used from the tile beside them. Nothing gets cut off by one."""
from driver import *
import props
from test_maps import beside, reachable, solid_tiles

PLACES = ("psyche_township", "shipyard_station", "high_bay", "rusty_rocket", "luna_spaceport", "ceres_port",
          "pallas_wardenhouse", "the_core_museum", "old_crash_site")


def test_every_charger_is_a_kiosk():
    working_ship()
    for place in PLACES:
        quiet(g.load_location, place)
        spots = marker("Z")
        kiosks = [prop for prop, *_ in g.props.placed if prop["id"] == props.KIOSK]
        check(f"{place}: a kiosk on every Z", spots and sorted((k["x"], k["y"]) for k in kiosks) == spots, spots)
        solid = solid_tiles()
        check(f"{place}: it's solid", set(spots) <= solid)
        seen = reachable()
        for spot in spots:
            check(f"{place}: you can stand beside {spot}", beside(spot) & seen)
            check(f"{place}: the floor shows under it", all(tile.look.startswith("floor") for tile in tiles("z")))
        before = solid - set(spots)
        g.current_level["walls"].remove(*[wall for wall in g.current_level["walls"]
                                          if (wall.rect.x // TILE, wall.rect.y // TILE) in spots])
        check(f"{place}: it cuts nothing off", solid_tiles() == before and reachable() - set(spots) == seen)


def test_charging_from_every_side():
    working_ship()
    for place in PLACES:
        quiet(g.load_location, place)
        x, y = marker("Z")[0]
        for side in sorted(beside((x, y)) - solid_tiles()):
            g.player.rect.center = (side[0] * TILE + 16, side[1] * TILE + 16)
            g.awakening.battery, g.player.credits = 50, 500
            check(f"{place}: the prompt at {side}", "charge" in g.awakening.prompt(), g.awakening.prompt())
            g.awakening.use()
            check(f"{place}: it charges at {side}", g.awakening.battery == 100 and g.player.credits < 500)


def test_you_cannot_walk_through_it():
    working_ship("shipyard_station")
    top_up()
    x, y = marker("Z")[0]
    g.player.rect.topleft = ((x - 1) * TILE, y * TILE)
    held.add(pygame.K_RIGHT)
    quiet(frames, 60)
    held.clear()
    check("you stop beside it", g.player.rect.right <= x * TILE, g.player.rect)
