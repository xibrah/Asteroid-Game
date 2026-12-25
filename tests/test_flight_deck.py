"""The Shipyard's flight deck: ships land there, and High Bay Three's small airlock leads out to it."""
from driver import *
from test_maps import reachable, solid_tiles, beside

DECK, BAY = "flight_deck", "high_bay"


def spot():
    return g.player.rect.x // TILE, g.player.rect.y // TILE


def dock_at_psyche():
    working_ship()
    quiet(g.dock_at_location, "psyche")
    top_up()


def test_two_places_to_land():
    dock_at_psyche()
    check("the township comes first, then the flight deck",
          quiet(g.get_available_destinations) == ["psyche_township", DECK, "psyche_surface", "eva"], quiet(g.get_available_destinations))
    reached, options = leave(DECK)
    check("you can step out onto the flight deck", reached and g.current_level["name"] == DECK, options)
    check("on the pad", spot() == marker("@")[0], spot())
    check("and your ship is there", g.docked_location == DECK, g.docked_location)
    check("which is on Psyche", g.body_of(DECK) == "psyche" and g.nav.place_for(DECK) == "psyche")
    top_up()
    options = leave("ship_cabin")[1]
    check("the pad takes you back aboard, or on to the plaza", options == ["shipyard_station", "ship_cabin"], options)
    check("you're aboard", g.current_level["name"] == "ship_cabin")
    leave("psyche_township")
    check("and the township is still a place to land", g.current_level["name"] == "psyche_township", g.current_level["name"])


def test_nowhere_else_changed():
    working_ship()
    for place, port in (("ceres", "ceres_port"), ("luna", "luna_spaceport"), ("pallas", "pallas_wardenhouse")):
        quiet(g.dock_at_location, place)
        options = quiet(g.get_available_destinations)
        check(f"{place} has one place to land", options == [port, "eva"], options)


def test_not_before_your_ship_flies():
    new_game()
    read()
    go_to("ship_cabin")
    check("the wreck isn't on the flight deck", DECK not in quiet(g.get_available_destinations))


def test_the_airlock():
    working_ship("shipyard_station")
    go_to(BAY)
    docked = g.docked_location
    x, y = marker("A")[0]
    check("walk up to the airlock", walk_to(((x + .5) * TILE, (y + 1.5) * TILE), 8))
    check("it says where it goes", g.buildings.prompt() == "Press E to go out to the flight deck", g.buildings.prompt())
    key(pygame.K_e)
    check("you're on the flight deck", g.current_level["name"] == DECK)
    check("beside the airlock, not out on the pad", g.buildings.nearby() == BAY and spot() in reachable(), spot())
    check("it says so", g.buildings.prompt() == "Press E to go back into High Bay Three", g.buildings.prompt())
    top_up()
    key(pygame.K_e)
    check("and back in", g.current_level["name"] == BAY)
    check("in front of the airlock", g.buildings.nearby() == DECK and spot() in reachable(), spot())
    check("your ship hasn't moved", g.docked_location == docked)
    top_up()
    check("the lift still goes up", go("exit") and g.buildings.prompt() == "Press E to take the lift up to the plaza",
          g.buildings.prompt())


def test_the_deck():
    working_ship(DECK)
    pad = marker("@")[0]
    g.player.rect.topleft = (pad[0] * TILE, pad[1] * TILE)
    check("the pad isn't the airlock", g.buildings.nearby() is None)
    seen, solid = reachable(), solid_tiles()
    edge = {(x, y) for y, row in enumerate(g.current_level["layout"]) for x, letter in enumerate(row) if letter == "~"}
    check("you can't walk off the edge", edge <= solid and not edge & seen)
    for person in list(g.npcs):
        check(f"you can walk up to {person.name}", beside((person.rect.x // TILE, person.rect.y // TILE)) & seen)
        top_up()
        check(f"and talk to {person.name}", talk(person.name), g.game_state)
        g.dialogue_manager.end_dialogue()
        g.game_state = S.OVERWORLD
