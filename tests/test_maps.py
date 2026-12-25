"""The maps hold together: everything you need can be reached, and nothing stands inside a wall."""
from collections import deque

from driver import *
import test_chapter_four as chapter_four

FITTED_OUT = ("pallas_wardenhouse", "the_core_museum", "ceres_port")     # The old rooms, with real objects in them
REDRAWN = ("psyche_township", "rusty_rocket", "shipyard_station", "high_bay", "flight_deck") + FITTED_OUT


def tiles(kind):
    return [(tile.rect.x // TILE, tile.rect.y // TILE) for tile in g.current_level["all_sprites"]
            if getattr(tile, "tile_type", None) == kind]


def solid_tiles():
    return {(wall.rect.x // TILE, wall.rect.y // TILE) for wall in g.current_level["walls"]}


def beside(spot):
    x, y = spot
    return {(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)}


def reachable():
    """Every tile you can walk to from where you arrive."""
    solid = solid_tiles()
    wide, tall = g.current_level["width"] // TILE, g.current_level["height"] // TILE
    start = tuple(value // TILE for value in g.current_level["player_start"])
    check(f"{g.current_level['name']}: you arrive on open floor", start not in solid, start)
    seen, queue = {start}, deque([start])
    while queue:
        for step in beside(queue.popleft()):
            if step not in seen and step not in solid and 0 <= step[0] < wide and 0 <= step[1] < tall:
                seen.add(step)
                queue.append(step)
    return seen


def test_everything_can_be_reached():
    chapter_four.settled()
    for place in REDRAWN:
        quiet(g.load_location, place)
        check(f"{place} loads", g.current_level["name"] == place)
        open_tiles = reachable()
        check(f"{place} has a way out and a charger", tiles("exit") and tiles("z"))
        for spot in tiles("exit"):
            check(f"{place}: exit at {spot}", spot in open_tiles)
        for spot in tiles("z"):
            check(f"{place}: charger at {spot}", beside(spot) & open_tiles)
        for person in g.npcs:
            spot = (person.rect.centerx // TILE, person.rect.centery // TILE)
            check(f"{place}: {person.name} at {spot}", spot in open_tiles)
        for spot in tiles("a") + tiles("door"):
            check(f"{place}: entrance or door at {spot}", spot in open_tiles or beside(spot) & open_tiles)


def test_neighbours_have_room():
    chapter_four.settled()
    quiet(g.load_location, "psyche_township")
    open_tiles = reachable()
    for where, spots in g.residents.lists["places"].items():
        for spot in spots:
            check(f"{where} spot {spot}", tuple(spot) in open_tiles)


def test_leaving_a_building():
    chapter_four.settled()
    for building, place in g.buildings.buildings.items():
        quiet(g.load_location, place["inside"])
        open_tiles = reachable()
        g.player.rect.topleft = (0, 0)
        g.buildings.stand_outside(building)
        spot = (g.player.rect.x // TILE, g.player.rect.y // TILE)
        check(f"outside {building} at {spot}", spot in open_tiles)


def test_pictures_block_the_way():
    """Every solid picture letter that's on a map blocks, and so does every # in a prop's footprint."""
    import map_system
    for place in REDRAWN:
        quiet(g.load_location, place)
        solid = solid_tiles()
        for letter in map_system.SOLID_HERE.get(place + ".csv", "").lower():
            check(f"{place}: {letter} is solid", set(tiles(letter)) <= solid)
        for prop, *_ in g.props.placed:
            for spot, letter in g.props.tiles(prop):
                if letter == "#":
                    check(f"{place}: {prop['id']} blocks {spot}", spot in solid)
                elif letter == "_":
                    check(f"{place}: {prop['id']} is walkable at {spot}", spot not in solid)


BEHIND_THE_BAR = ("Ruby", "Zach")       # You talk to them across it
ON_THE_STAGE = ("Lark", "Keys", "Haul", "Steady")     # Among the instruments: you walk up to the edge


def test_two_tiles_wide():
    """In these places, no door, exit, person or charger is behind a one-tile gap."""
    chapter_four.settled()
    for place in FITTED_OUT + ("high_bay", "flight_deck", "rusty_rocket"):
        quiet(g.load_location, place)
        open_tiles = reachable()
        wide = {(x, y) for x, y in open_tiles if any(
            {(x + a, y + b), (x + a + 1, y + b), (x + a, y + b + 1), (x + a + 1, y + b + 1)} <= open_tiles
            for a in (0, -1) for b in (0, -1))}
        start = tuple(value // TILE for value in g.current_level["player_start"])
        seen, waiting = {start}, [start]
        while waiting:
            for spot in beside(waiting.pop()) & wide - seen:
                seen.add(spot)
                waiting.append(spot)
        for spot in tiles("door") + tiles("exit"):
            check(f"{place}: {spot} is on a wide route", spot in seen)
        for spot in tiles("a"):
            check(f"{place}: the way in at {spot} is on a wide route", beside(spot) & seen)
        for spot in tiles("z"):
            check(f"{place}: charger at {spot} is on a wide route", beside(spot) & seen)
        for person in g.npcs:
            spot = (person.rect.centerx // TILE, person.rect.centery // TILE)
            if person.name in ON_THE_STAGE:
                check(f"{place}: you can walk up to {person.name}", beside(spot) & seen)
            elif person.name not in BEHIND_THE_BAR:
                check(f"{place}: {person.name} is on a wide route", spot in seen)
