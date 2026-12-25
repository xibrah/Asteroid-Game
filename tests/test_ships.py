"""Ships are built from their tile pictures, shaded and turned; planets have pictures; other ships fly about."""
import os
import time

import pygame
from driver import check, frames, g, launch, quiet, working_ship
import ship_art
from ship import Ship

SHIPS = sorted(name for name in os.listdir(os.path.join("assets", "ships")) if name.endswith(".csv"))
STYLES = ("player", "earth", "mars", "pallas", "freighter", "township")


def pixels(picture):
    return pygame.image.tostring(picture, "RGBA")


def test_every_ship_in_every_style():
    check("the four new ships and Max's are there", len(SHIPS) >= 5, SHIPS)
    for name in SHIPS:
        layout = quiet(Ship, name).layout
        for style in STYLES:
            built = ship_art.build(layout, style)
            check(f"{name} builds in {style}", built is not None)
            shaded, turned = built
            check(f"{name} in {style} is its letters' size", shaded.get_size() == (len(layout[0]) * 16, len(layout) * 16))
            check(f"{name} in {style} is turned {ship_art.TURNS} ways", len(turned) == ship_art.TURNS)


def test_styles_from_the_csv():
    for name, style in (("mvp_ship.csv", "player"), ("psyche_miner.csv", "township"), ("earth_patrol_yacht.csv", "earth"), ("mars_cutter.csv", "mars"),
                        ("pallas_privateer.csv", "pallas"), ("rodgers_freighter.csv", "freighter")):
        ship = quiet(Ship, name)
        check(f"{name} is in the {style} style", ship.style == style, ship.style)
        check(f"{name} has its turned pictures", ship.frames is not None)


def test_shading_and_thickness_change_it():
    layout = quiet(Ship, "mvp_ship.csv").layout
    flat = ship_art.assemble(layout, "player")
    shaded = ship_art.shade_ship(flat)
    check("shade_ship changes the picture", pixels(shaded) != pixels(flat))
    check("but not its size", shaded.get_size() == flat.get_size())
    thick = ship_art.thickness(shaded)
    check("thickness adds a side", thick.get_size() == (flat.get_width() + ship_art.DEPTH + 2,
                                                        flat.get_height() + ship_art.DEPTH + 2))
    opaque = lambda picture: sum(picture.get_at((x, y)).a > 0 for x in range(picture.get_width()) for y in range(picture.get_height()))
    check("there's more of it", opaque(thick) > opaque(shaded), (opaque(thick), opaque(shaded)))


def test_building_is_quick():
    ship_art._built.clear()
    start = time.perf_counter()
    for name in ("mvp_ship.csv", "earth_patrol_yacht.csv", "mars_cutter.csv", "pallas_privateer.csv", "rodgers_freighter.csv"):
        quiet(Ship, name)
    took = (time.perf_counter() - start) * 1000
    print(f"    5 ships built, shaded and turned {ship_art.TURNS} ways in {took:.0f} ms")
    check("building every ship takes under 3 seconds", took < 3000, took)


def test_missing_pictures():
    check("a style without pictures isn't built", ship_art.build(["EHE", "HCH"], "nobody") is None)
    ship = quiet(Ship, "mvp_ship.csv")
    ship.style = "nobody"
    ship.create_ship_surface()
    check("so the ship is drawn in plain colours", ship.frames is None and ship.surface.get_at((8 * 16 + 8, 2 * 16 + 8))[:3] == (0, 255, 255))
    screen = pygame.Surface((400, 400))
    ship.draw(screen, 200, 200, 30)
    check("and still drawn", screen.get_at((200, 200))[:3] != (0, 0, 0))
    check("a missing ship file gets the default layout", quiet(Ship, "no_such_ship.csv").layout)


def test_markers():
    working_ship()
    for place in g.space_travel.locations:
        check(f"{place} has a picture in space", g.space_travel.marker(place) is not None)


def test_traffic():
    working_ship()
    launch()
    space = g.space_travel
    ships = space.fleet.ships
    check("faction ships are about", len(ships) >= 10, len(ships))
    styles = {other.ship.style for other in ships}
    check("Earth, Mars, Pallas, Rodgers Shipping and the township's", styles == {"earth", "mars", "pallas", "freighter", "township"}, styles)
    before = [other.pos for other in ships]
    frames(30)
    after = [other.pos for other in ships]
    check("and they move", all(a != b for a, b in zip(before, after)), (before, after))


def test_firing_doesnt_stall():
    working_ship()
    launch()
    space = g.space_travel
    space.last_weapon_fire = -10 ** 6
    start = time.perf_counter()
    space.fire_weapon(space.ship_pos[0], space.ship_pos[1], space.ship_angle)
    check("firing returns at once", time.perf_counter() - start < .03)
    check("and the shot is drawn with everything else", space.shot is not None)
    frames(1)
