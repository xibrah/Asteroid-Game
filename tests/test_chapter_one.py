"""Chapter one: wake in the wreck, repair the ship, fly."""
import math

import pygame
from driver import (S, check, frames, g, go, go_to, held, key, leave, load, new_game, npc, quiet, read, sell, tiles,
                    top_up, walk_to, working_ship)

ORE = {"i": "iron", "u": "copper", "n": "titanium"}


def dig(kind, amount):
    """Dig until you carry this much. If the battery runs out you get carried to town, and walk back."""
    for _ in range(80):
        if g.collected_resources.get(ORE[kind], 0) >= amount:
            return
        if g.awakening.story:
            read()
            leave("crash_site")
        ready = [vein for vein in tiles(kind) if vein not in g.awakening.resting]
        if not ready:
            quiet(frames, 60)
            continue
        vein = min(ready, key=lambda tile: math.dist(tile.rect.center, g.player.rect.center))
        if walk_to(vein.rect.center, 8):      # Right on it: E picks the closest vein, even a resting one
            key(pygame.K_e)
    check(f"dug {amount} {ORE[kind]}", False, g.collected_resources)


def test_opening_to_first_flight():
    new_game()
    story = g.awakening
    check("opens in the wreck with nothing",
          g.current_level["name"] == "crash_site" and g.player.credits == 0 and not story.ship_flies())
    battery, spot = story.battery, g.player.rect.topleft
    held.add(pygame.K_DOWN)
    quiet(frames, 120)
    held.clear()
    check("the world waits while you read", story.battery == battery and g.player.rect.topleft == spot)
    check("three opening pages", read() == 3)

    dig("i", 8)
    dig("u", 6)
    go("j")
    key(pygame.K_e)
    check("hull patched", "hull" in story.fixed and read() == 1)
    go("q")
    key(pygame.K_e)
    check("power fixed", "power" in story.fixed and read() == 1)
    check("the ore was used up", not g.collected_resources, g.collected_resources)
    go("helm")
    key(pygame.K_e)
    check("the helm refuses without the core", g.game_state == S.OVERWORLD and not story.ship_flies(), story.notice)

    dig("n", 4)
    _, options = leave("psyche_township")
    check("only the township is offered from the wreck", options == ["psyche_township"], options)
    check("can walk to Leo on what's left", walk_to(npc("Leo").rect.center, 50), story.battery)
    sell("titanium")
    check("ore sells before ever flying", g.player.credits == 4 * 37, g.player.credits)
    key(pygame.K_t)
    key(pygame.K_RETURN)
    check("bought the core", story.has_nav_core and g.player.credits == 28, g.player.credits)
    check("the core leaves the shop's list",
          all(item["upgrade"].id != "nav_core" for item in g.merchant_system.get_upgrades(g)))
    key(pygame.K_ESCAPE)

    story.battery = 20      # The walk here can use up what you woke with. Going dark has its own test
    check("can walk to the charger", go("z"))
    battery = story.battery
    key(pygame.K_e)
    check("charges as far as the money goes",
          g.player.credits == 0 and abs(story.battery - battery - 28) < 1, story.notice)
    key(pygame.K_e)
    check("no money, no charge", "afford" in story.notice)

    key(pygame.K_F5)
    battery = story.battery
    new_game()
    key(pygame.K_F9)
    story = g.awakening
    check("a save keeps battery, repairs and core",
          abs(story.battery - battery) < .2 and story.fixed == ["hull", "power"] and story.has_nav_core)
    _, options = leave("crash_site")
    check("the wreck is offered from town, not the ship", "ship_cabin" not in options, options)
    check("repairs still show on the map",
          all(tile.look.endswith("_fixed") for tile in tiles("j") + tiles("q")))
    go("helm")
    key(pygame.K_e)
    check("ship repaired", story.ship_flies())
    read()
    go("helm")
    key(pygame.K_e)
    check("launches from the wreck", g.game_state == S.SPACE_TRAVEL)
    quiet(frames, 30)
    key(pygame.K_ESCAPE)
    check("leaving the controls puts you in the cabin", g.current_level["name"] == "ship_cabin")
    battery = story.battery
    quiet(frames, 600)
    check("ship power holds the battery", story.battery == battery)


def test_leo_sells_the_mining_tool():
    """The first choice you get: the core, or digging faster."""
    new_game()
    read()
    g.player.credits = 148
    go_to("psyche_township")
    check("can walk to Leo", walk_to(npc("Leo").rect.center, 50))
    key(pygame.K_t)
    while g.merchant_system.selected_tab != "goods":
        key(pygame.K_TAB)
    check("the tool is first on his goods page",
          g.merchant_system.get_visible_items(g)[0]["id"] == "mining_tool_basic")
    key(pygame.K_RETURN)
    check("bought it instead of the core", g.player.inventory.has_item("mining_tool_basic")
          and g.player.credits == 28 and not g.awakening.has_nav_core, g.player.credits)
    key(pygame.K_ESCAPE)
    go_to("crash_site")
    g.awakening.touch(tiles("i")[0])
    check("it digs 1 more", g.collected_resources.get("iron") == 3, g.collected_resources)


def test_docking_lands_on_the_real_maps():
    working_ship()
    quiet(g.enter_ship_cabin)
    for place, room in (("psyche", "psyche_township"), ("ceres", "ceres_port"), ("pallas", "pallas_wardenhouse"),
                        ("rusty_rocket", "rusty_rocket"), ("mars", "mars")):
        top_up()
        quiet(g.dock_at_location, place)
        g.game_state = S.OVERWORLD
        leave(g.docked_location)
        check(f"dock at {place}", g.current_level["name"] == room, g.current_level["name"])
        chargers = tiles("z")
        check(f"charger at {place}", room == "mars" or (chargers and walk_to(chargers[0].rect.center)))
        leave("ship_cabin")
        check(f"can get back aboard from {place}", g.current_level["name"] == "ship_cabin")


def test_chargers_and_exits_can_be_reached_on_foot():
    working_ship()
    for room in ("shipyard_station", "the_core_museum"):
        go_to(room)
        check(f"charger at {room}", go("z"))
    for room in ("crash_site", "psyche_township", "township_store", "township_bar", "mining_office", "home",
                 "shipyard_station", "ceres_port", "rusty_rocket",
                 "pallas_wardenhouse", "the_core_museum"):
        go_to(room)
        check(f"exit at {room}", go("exit"))


def test_going_dark_on_foot():
    working_ship("ceres_port")
    g.awakening.battery = .01
    quiet(frames, 60)
    check("away from home you wake aboard, with a bill the Mars bank paid", g.current_level["name"] == "ship_cabin"
          and g.player.credits == 0 and g.player.mars_debt == 25 and g.awakening.battery == 30
          and len(g.awakening.story) == 3, (g.player.credits, g.player.mars_debt, g.awakening.story))
    new_game()
    read()
    g.awakening.battery = .01
    quiet(frames, 60)
    check("before the repair you wake at the township",
          g.current_level["name"] == "psyche_township" and g.player.credits == 0 and g.player.mars_debt == 25)


def test_old_save():
    new_game()
    check("loads with a working ship", load("old_save.json") and g.awakening.ship_flies()
          and g.awakening.battery > 99 and g.player.credits == 545)
