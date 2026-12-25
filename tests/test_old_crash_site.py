"""The old crash site: once the ship flies, the ground where it lay is somewhere to mine."""
from driver import *
from test_maps import reachable, solid_tiles, beside

PLACE = "old_crash_site"
ORE = {"i": "iron", "u": "copper", "n": "titanium"}


def test_only_after_the_ship_flies():
    new_game()
    read()
    go_to("psyche_township")
    options = quiet(g.get_available_destinations)
    check("before the repair, only the wreck", "crash_site" in options and PLACE not in options, options)
    working_ship()
    options = quiet(g.get_available_destinations)
    check("after it, only the mining area", PLACE in options and "crash_site" not in options, options)
    check("and your ship is still offered", "ship_cabin" in options, options)
    go_to("shipyard_station")
    check("only from the township", PLACE not in quiet(g.get_available_destinations))


def test_there_and_back():
    working_ship()
    leave(PLACE)
    check("you can walk there", g.current_level["name"] == PLACE, g.current_level["name"])
    _, options = leave("psyche_township")
    check("the way back is the township, your ship or the surface", options == ["psyche_township", "ship_cabin", "psyche_surface"],
          options)
    check("back in town", g.current_level["name"] == "psyche_township")
    leave(PLACE)
    quiet(g.save_system.save_game, "mining")
    new_game()
    check("a save made there loads there", load("mining.json") and g.current_level["name"] == PLACE)
    launch()
    check("you can fly from there", g.game_state == S.SPACE_TRAVEL)
    quiet(frames, 5)


def test_everything_can_be_reached():
    working_ship(PLACE)
    seen = reachable()
    for kind in list(ORE) + ["z", "exit"]:
        check(f"there is {kind}", tiles(kind))
        for tile in tiles(kind):
            spot = (tile.rect.x // TILE, tile.rect.y // TILE)
            check(f"{kind} at {spot}", spot in seen or kind == "z" and beside(spot) & seen)     # A kiosk is solid
    solid = solid_tiles()
    scraps = [spot for spot in marker("W") if not beside(spot) & set(marker("W"))]
    pictures = {(prop["x"], prop["y"]) for prop, *_ in g.props.placed
                if not prop.get("flat") and prop["id"] != "charging_kiosk"}
    check("every lone W has a picture, and blocks", set(scraps) == pictures and pictures <= solid, scraps)
    check("nothing left of the ship to repair", not tiles("helm") + tiles("j") + tiles("q"))


def test_mining():
    working_ship(PLACE)
    for kind, ore in ORE.items():
        check(f"walk to {ore}", go(kind))
        key(pygame.K_e)
        check(f"dug {ore}", g.collected_resources.get(ore) == 2, g.collected_resources)
    g.player.credits = 50
    g.awakening.battery = 40
    check("walk to the charger", go("z"))
    key(pygame.K_e)
    check("it charges", g.awakening.battery > 80 and g.player.credits < 50, g.awakening.battery)


def test_going_dark_there():
    working_ship(PLACE)
    g.awakening.battery = .01
    quiet(frames, 60)
    check("you wake aboard your ship, and nobody saw a wreck", g.current_level["name"] == "ship_cabin"
          and "miner_saw_wreck" not in flags())
