"""The Rusty Rocket stands on Ceres, just off the port: you land at the port and walk over."""
import json

from driver import *


def save_at(place, docked, course):
    """A save as the older game wrote it, with the Rocket as a stop of its own."""
    go_to(place)
    g.docked_location, g.nav.destination = docked, None
    quiet(g.save_system.quick_save)
    path = pathlib.Path(SAVES) / "quicksave.json"
    data = json.loads(path.read_text())
    data["navigation"]["destination"] = course
    del data["floors"]
    path.write_text(json.dumps(data))
    go_to("psyche_township")
    load("quicksave.json")


def test_land_and_walk_over():
    working_ship()
    check("the Rocket isn't in space", "rusty_rocket" not in g.nav.locations and "rusty_rocket" not in g.space_travel.locations)
    launch()
    offered = set()
    for _ in range(len(g.nav.locations) + 1):
        key(pygame.K_n)
        offered.add(g.nav.destination)
    check("N offers Ceres", "ceres" in offered and "rusty_rocket" not in offered, offered)
    quiet(g.dock_at_location, "ceres")
    g.game_state = S.OVERWORLD
    leave("ceres_port")
    check("out at the port", g.current_level["name"] == "ceres_port")
    top_up()
    reached, options = leave("rusty_rocket")
    check("over to the Rocket", g.current_level["name"] == "rusty_rocket" and "ship_cabin" in options, options)
    check("the ship stays at the port", g.docked_location == "ceres_port")
    top_up()
    reached, options = leave("ceres_port")
    check("the way back is through the port", options == ["ceres_port"] and g.current_level["name"] == "ceres_port", options)
    top_up()
    leave("ship_cabin")
    check("aboard again", g.current_level["name"] == "ship_cabin")


def test_saves_from_before():
    working_ship()
    save_at("rusty_rocket", "rusty_rocket", "rusty_rocket")
    check("still inside the Rocket", g.current_level["name"] == "rusty_rocket" and g.floors.now == 0)
    check("the ship is at the port", g.docked_location == "ceres_port")
    check("and the course is Ceres", g.nav.destination == "ceres")
    save_at("ship_cabin", "rusty_rocket", None)
    check("aboard, at the port", g.current_level["name"] == "ship_cabin" and g.docked_location == "ceres_port" and
          g.nav.destination is None)
    leave("ceres_port")
    check("and out", g.current_level["name"] == "ceres_port")


def test_no_old_save_is_stranded():
    for name in ("old_save.json", "old_save_in_space.json"):
        new_game()
        load(name)
        top_up()
        g.awakening.fixed = ["hull", "power", "helm"]
        seen = set()
        while g.current_level["name"] not in seen and g.current_level["name"] != "ship_cabin":
            seen.add(g.current_level["name"])
            options = quiet(g.get_available_destinations)
            check(f"{name}: a way on from {g.current_level['name']}", options)
            go_to("ship_cabin" if "ship_cabin" in options else options[0])
        check(f"{name}: back aboard", g.current_level["name"] == "ship_cabin", (seen, g.docked_location))


def test_the_view_down():
    """From the balcony you see the stage's people and furniture, dimmer."""
    working_ship("rusty_rocket")
    quiet(g.floors.go_to, 1)
    g.player.rect.topleft = 20 * TILE, 13 * TILE
    quiet(frames, 2)
    lark = next(person for person in g.floors.everybody() if person.name == "Lark")
    spot = g.camera.apply(lark).center
    with_lark = main.screen.get_at(spot)
    g.floors.floors[0].npcs.remove(lark)
    quiet(frames, 1)
    check("Lark is down there", with_lark != main.screen.get_at(spot), with_lark)
    openings = {tile.rect.topleft: tile for tile in g.current_level["all_sprites"] if tile.tile_type == "opening"}
    table, floor = openings[(9 * TILE, 8 * TILE)], openings[(13 * TILE, 11 * TILE)]
    check("and the furniture", pygame.image.tostring(table.image, "RGB") != pygame.image.tostring(floor.image, "RGB"))
