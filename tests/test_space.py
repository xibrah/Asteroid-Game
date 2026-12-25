"""Power in space: the battery, the tug and the onboard charger."""
import pygame
from driver import (S, buy, chapter_three, check, g, held, key, launch, leave, load, new_game, npc, quiet, read,
                    seconds, top_up, walk_to)
from awakening import CHARGE_PRICE, CHARGER_PRICE


def used(count):
    """Battery used in this many seconds."""
    before = g.awakening.battery
    quiet(seconds, count)
    return before - g.awakening.battery


def test_battery_drain():
    chapter_three()
    standing = used(30)
    check("standing uses 1% in 30 seconds", abs(standing - 1) < .05, standing)
    quiet(g.enter_ship_cabin)
    check("the cabin uses none", used(30) == 0)
    launch()
    held.add(pygame.K_UP)
    flying = used(30)
    held.clear()
    check("flying uses the same as standing", abs(flying - 1) < .05, flying)
    key(pygame.K_q)
    check("the map pauses it", used(30) == 0)


def test_tow():
    chapter_three()
    launch()
    g.awakening.battery = .5
    quiet(seconds, 16)
    check("a tug tows the ship to a dock", g.current_level["name"] == "ship_cabin" and g.docked_location in CHARGE_PRICE)
    check("for 250 credits, even with none: the Mars bank pays", g.player.credits == 0 and g.player.mars_debt == 250,
          (g.player.credits, g.player.mars_debt))
    check("with 30% battery", g.awakening.battery == 30)
    read()
    port = g.docked_location
    leave(port)
    check("and you can walk out there", g.current_level["name"] == port, g.current_level["name"])


def test_tow_goes_to_the_nearest_charger():
    chapter_three()
    for place in ("ceres", "pallas", "rusty_rocket"):
        launch()
        g.space_travel.ship_pos = list(g.nav.space_position(place))
        g.awakening.battery = .001
        quiet(seconds, .1)
        check(f"dry near {place}", g.docked_location == g.nav.landing_place(place), g.docked_location)
        top_up()


def test_onboard_charger():
    new_game()
    quiet(g.initialize_merchant_system)
    check("not sold for a wreck",
          all(item["upgrade"].id != "charger" for item in g.merchant_system.get_upgrades(g)))
    chapter_three()
    g.player.credits = 1000
    walk_to(npc("Leo").rect.center, 50)
    check("bought with the shop's keys", buy("charger") == CHARGER_PRICE and g.awakening.has_charger())
    check("sold once", buy("charger") == 0)
    quiet(g.save_system.save_game, "charger")
    load("old_save.json")
    check("another save has none", not g.awakening.has_charger())
    load("charger.json")
    check("the save keeps it", g.awakening.has_charger())

    g.awakening.battery = 50
    quiet(g.enter_ship_cabin)
    check("the cabin charges 3% in 30 seconds", abs(used(30) + 3) < .05)
    launch()
    check("so does flying", abs(used(30) + 3) < .05 and g.game_state == S.SPACE_TRAVEL)
    g.awakening.battery = 99.9
    quiet(seconds, 10)
    check("it stops at 100", g.awakening.battery == 100)
