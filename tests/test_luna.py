"""Luna Spaceport: you land on pad seven-delta, can walk everywhere but the locked back room,
the way into Shackleton isn't open yet, and the pad takes you back to your ship."""
from driver import *
from test_maps import reachable, solid_tiles, beside

BACK_ROOM = {(x, y) for x in range(1, 9) for y in range(26, 33)}     # AUTHORIZED PERSONNEL ONLY, behind P


def arrive_from_space():
    working_ship()
    quiet(g.dock_at_location, "luna")
    check("docking at Luna puts you in your ship", g.current_level["name"] == "ship_cabin")
    check("and you'll step out at the spaceport", g.docked_location == "luna_spaceport", g.docked_location)
    quiet(g.travel_to_location, "luna_spaceport")
    top_up()
    check("you're at Luna Spaceport", g.current_level["name"] == "luna_spaceport")


def test_landing():
    arrive_from_space()
    start = tuple(value // TILE for value in g.current_level["player_start"])
    check("you start on the pad, where the map's @ is", start == g.current_level["markers"]["@"][0], start)
    check("you stand where you start", (g.player.rect.x // TILE, g.player.rect.y // TILE) == start)
    check("the apron's props are up", len(g.props.placed) == 18 + 2, len(g.props.placed))     # And the kiosk and the telescope
    check("the sky is the backdrop", g.props.backdrop is not None)
    check("the clerk and the customs officer are here",
          {person.id for person in g.npcs} == {"luna_clerk", "luna_customs"}, [person.id for person in g.npcs])
    for person in g.npcs:
        check(f"{person.name} is drawn from the neighbours' pictures", person.sheet is not None)
    officer = [person for person in g.npcs if person.id == "luna_customs"][0]
    check("the customs officer wears the Earth customs uniform", "clothes_customs" in officer.layers, officer.layers)
    check("and no neighbour can get one: it isn't a job", "customs" not in g.residents.lists["jobs"])


def test_reachable():
    arrive_from_space()
    seen, solid = reachable(), solid_tiles()
    for person in g.npcs:
        spot = (person.rect.x // TILE, person.rect.y // TILE)
        check(f"you can walk up to {person.name}", spot in seen or beside(spot) & seen, spot)
    for spot in g.current_level["markers"]["E"]:
        check("you can walk up to the way into the city", beside(spot) & seen, spot)
    layout = g.current_level["layout"]
    inside = {(x, y) for y, row in enumerate(layout) for x, letter in enumerate(row) if letter not in "W~"}
    sealed = inside - seen - solid
    check("only the locked back room is out of reach", sealed == BACK_ROOM - solid, sorted(sealed ^ (BACK_ROOM - solid)))


def test_shackleton_is_closed():
    arrive_from_space()
    way = g.current_level["markers"]["E"][0]
    check("the way into the city is a wall for now", way in solid_tiles())
    check("and isn't an exit", not any(getattr(tile, "is_exit", False) and
                                       (tile.rect.x // TILE, tile.rect.y // TILE) == way
                                       for tile in g.current_level["objects"]))
    reached = walk_to(((way[0] + 0.5) * TILE, (way[1] - 0.5) * TILE), 8)     # The tile in front of it
    check("you can walk up to it", reached)
    held.add(pygame.K_DOWN)
    quiet(frames, 30)
    held.clear()
    check("walking into it, you stay in the spaceport", g.current_level["name"] == "luna_spaceport")
    check("and you stay out of the wall", g.player.rect.bottom <= way[1] * TILE + 1, g.player.rect)
    check("it says so", g.awakening.prompt() == "Shackleton dome city isn't open yet.", g.awakening.prompt())
    key(pygame.K_e)
    check("E there doesn't open the travel menu", g.game_state != S.TRAVEL_MENU)


def test_back_to_space():
    arrive_from_space()
    check("on the pad, E travels", g.near_exit or (quiet(frames, 1) or g.near_exit))
    g.travel_options = []
    key(pygame.K_e)
    check("the travel menu offers your ship", "ship_cabin" in g.travel_options, g.travel_options)
    key(pygame.K_1 + g.travel_options.index("ship_cabin"))
    check("and takes you aboard", g.current_level["name"] == "ship_cabin")
    check("still docked at Luna", g.docked_location == "luna_spaceport", g.docked_location)


def test_only_by_ship():
    arrive_from_space()
    options = quiet(g.get_available_destinations)
    check("from Luna you can only go back to your ship", options == ["ship_cabin"], options)
    go_to("psyche_township")
    g.docked_location = "luna_spaceport"
    options = quiet(g.get_available_destinations)
    check("on Psyche, a ship docked at Luna isn't offered", "ship_cabin" not in options, options)
    check("but the shipyard still is, on foot", "shipyard_station" in options, options)
    for place in ("ceres_port", "pallas_wardenhouse", "the_core_museum", "rusty_rocket"):
        go_to(place)
        g.docked_location = "luna_spaceport"
        options = quiet(g.get_available_destinations)
        check(f"from {place}, nowhere on Psyche", "psyche_township" not in options and "ship_cabin" not in options, options)
    go_to("rusty_rocket")
    g.docked_location = "ceres_port"
    options = quiet(g.get_available_destinations)
    check("from the Rusty Rocket you walk back to the port, where your ship is", options == ["ceres_port"], options)
