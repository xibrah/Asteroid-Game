"""The Shipyard Station: the plaza, the lift down to High Bay Three, and everything that worked there before."""
from driver import *
from test_maps import beside, reachable

PLAZA, BAY = "shipyard_station", "high_bay"
WHO = {PLAZA: {"asul": 3, "navy_acceptance_officer": 5}, BAY: {"rodrigues": 1, "jack": 2, "priya": 3}}


def place():
    return g.current_level["name"]


def ride_down():
    reached = walk_to(open_spot_at_lift(), 10)
    key(pygame.K_e)
    return reached and place() == BAY


def open_spot_at_lift():
    x, y = marker("A")[1]
    return x * TILE + 16, (y + 1) * TILE + 16


def test_the_lift():
    working_ship(PLAZA)
    check("you can walk to the lift", walk_to(open_spot_at_lift(), 10))
    check("it says where it goes", g.buildings.prompt() == "Press E to take the lift down to High Bay Three",
          g.buildings.prompt())
    docked = g.docked_location
    check("down", ride_down())
    top_up()
    check("you can walk back to it", go("exit"))
    check("and it says so", g.buildings.prompt() == "Press E to take the lift up to the plaza", g.buildings.prompt())
    key(pygame.K_e)
    check("up", place() == PLAZA)
    spot = (g.player.rect.x // TILE, g.player.rect.y // TILE)
    check("in front of the lift, not behind it", spot in reachable() and g.buildings.nearby() == BAY, spot)
    check("your ship hasn't moved", g.docked_location == docked)


def test_open_in_every_chapter():
    new_game()
    read()
    go_to(PLAZA)
    check("before the ship flies", ride_down())
    go_to("psyche_township")
    check("the township's buildings still wait for chapter four",
          not any(g.buildings.is_open(name) for name in ("township_store", "township_bar", "mining_office", "home")))


def test_every_way_out_of_the_plaza():
    working_ship()
    reached, options = leave(PLAZA)
    check("the township's lift goes up", reached and place() == PLAZA, options)
    top_up()
    reached, options = leave("psyche_township")
    check("and down again", reached and place() == "psyche_township", options)
    leave(PLAZA)
    top_up()
    _, options = leave("ship_cabin")
    check("your ship is docked here", place() == "ship_cabin", options)
    check("High Bay is by the lift, not the travel menu", BAY not in options, options)


def test_saving_in_the_bay():
    working_ship(PLAZA)
    check("down", ride_down())
    quiet(g.save_system.save_game, "bay")
    go_to("psyche_township")
    load("bay.json")
    check("you wake up in the bay", place() == BAY)
    top_up()
    check("on open floor, and the lift still works", go("exit"))
    key(pygame.K_e)
    check("up to the plaza", place() == PLAZA)


def test_out_of_power_in_the_bay():
    for flies, wakes in ((False, "psyche_township"), (True, "ship_cabin")):
        working_ship(PLAZA)
        if not flies:
            g.awakening.fixed = []
        check("down", ride_down())
        g.awakening.battery = .001
        quiet(seconds, .1)
        check("somebody carries you out", place() == wakes, place())


def test_the_bay_charger():
    working_ship(BAY)
    g.player.mars_debt, g.player.credits, g.awakening.battery = 200, 500, 50
    check("you can walk to it", go("z"))
    check("it charges, and the bank is only on the plaza",
          "charge (1.5 cr" in g.awakening.prompt() and "bank" not in g.awakening.prompt(), g.awakening.prompt())


def test_two_tiles_wide():
    """You can get everywhere that matters without squeezing through a one-tile gap."""
    working_ship(PLAZA)
    for where in (PLAZA, BAY):
        quiet(g.load_location, where)
        open_tiles = reachable()
        wide = {(x, y) for x, y in open_tiles if any(
            {(x + a, y + b), (x + a + 1, y + b), (x + a, y + b + 1), (x + a + 1, y + b + 1)} <= open_tiles
            for a in (0, -1) for b in (0, -1))}
        start = tuple(value // TILE for value in g.current_level["player_start"])
        seen, waiting = {start}, [start]
        while waiting:
            x, y = waiting.pop()
            for spot in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if spot in wide and spot not in seen:
                    seen.add(spot)
                    waiting.append(spot)
        for spot in marker("D") + marker("E"):
            check(f"{where}: {spot} is on a wide route", spot in seen)
        for spot in marker("A") if where == PLAZA else []:
            check(f"{where}: clear floor in front of the lift", {(spot[0], spot[1] + n) for n in (1, 2, 3)} <= seen)


def test_the_people():
    working_ship(PLAZA)
    for where, people in WHO.items():
        go_to(where)
        seen, here = reachable(), {person.id: person for person in g.npcs}
        check(f"{where}: just these people", set(here) == set(people), sorted(here))
        for person_id, number in people.items():
            person = here[person_id]
            spot = (person.rect.x // TILE, person.rect.y // TILE)
            check(f"{person_id} is on number {number}", spot == marker(str(number))[0], spot)
            check(f"you can walk up to {person_id}", beside(spot) & seen)
            check(f"{person_id} has a picture", person.sheet is not None)
            if person_id == "asul":
                import art
                own = art.picture("characters", "asul")
                still = [pygame.image.tostring(own.subsurface((column * 32, 0, 32, 44)), "RGBA") for column in (0, 2)]
                check("Asul has her own picture, with 1 and 3 the same", person.sheet is own and still[0] == still[1])
            top_up()
            check(f"you can talk to {person_id}", talk(person.name), g.game_state)
            g.dialogue_manager.end_dialogue()
            g.game_state = S.OVERWORLD
