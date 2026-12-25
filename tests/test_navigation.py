"""Finding your way: the map, the arrow, and planets that move."""
import math

import pygame
from driver import (S, check, fly_to, frames, g, go, held, key, launch, load, new_game, quiet, ship, top_up,
                    working_ship)


def near(place, distance=200):
    return math.dist(ship(), g.nav.space_position(place)) < distance


def test_map_and_arrow():
    working_ship()
    g.docked_location = "psyche_township"
    launch()
    quiet(frames, 1)
    check("launch beside Psyche", g.game_state == S.SPACE_TRAVEL and near("psyche"))
    check("no dock prompt straight after launch", g.space_travel.near_location is None)
    key(pygame.K_q)
    check("the map opens in flight", g.show_map and g.active_tab == 2)
    clock, spot = g.nav.clock, list(ship())
    held.add(pygame.K_UP)
    quiet(frames, 30)
    held.clear()
    check("the map pauses the ship and the planets", g.nav.clock == clock and ship() == spot)
    marker = g.nav.map_position(g.nav.space_position("mars"))
    check("the ship's marker matches the map", math.dist(marker, g.system_map.locations["mars"].position) < 1e-6)
    for _ in range(len(g.nav.locations) + 1):
        if g.nav.destination == "ceres":
            break
        key(pygame.K_n)
    check("N picks a destination", g.nav.destination == "ceres")
    key(pygame.K_q)
    check("the map closes", not g.show_map)
    pygame.event.post(pygame.event.Event(pygame.MOUSEMOTION, pos=(5, 5), rel=(1, 1), buttons=(0, 0, 0)))
    key(pygame.K_q)
    check("keys work while the mouse moves", g.show_map)
    key(pygame.K_q)
    for place in g.nav.locations:
        x, y = g.nav.space_position(place)
        stars = sum((star["pos"][0] - x + 512) % 2000 < 1024 and (star["pos"][1] - y + 384) % 2000 < 768
                    for star in g.space_travel.stars)
        check(f"stars at {place}", stars > 5, stars)


def test_fly_and_dock():
    working_ship()
    g.docked_location = "psyche_township"
    launch()
    check("fly from Psyche to Ceres by the arrow", fly_to("ceres") is not None)
    key(pygame.K_e)
    port = g.docked_location
    check("docked there", port in ("ceres_port", "rusty_rocket"), port)
    top_up()
    g.game_state = S.OVERWORLD
    quiet(g.travel_to_location, port)
    quiet(frames, 600)
    quiet(g.travel_to_location, "ship_cabin")
    g.travel_options = []
    go("exit")
    key(pygame.K_e)
    check("can get off again after boarding", port in g.travel_options, g.travel_options)
    g.game_state = S.OVERWORLD
    quiet(g.enter_space)
    check("the ship left port with the moving planet", near(g.nav.place_for(port)))


def test_far_places_can_be_reached():
    working_ship()
    for place in ("mercury", "saturn", "jupiter", "pallas"):
        launch()
        g.awakening.battery = 100
        check(f"fly to {place}", fly_to(place) is not None)


def test_planets_move():
    working_ship()
    launch()
    before = {place: g.nav.space_position(place) for place in g.nav.locations}
    g.nav.update(30)
    moved = [math.dist(before[place], g.nav.space_position(place)) for place in before]
    top_speed = g.space_travel.max_speed * .98 * 60
    check("every place moves, slower than the ship", min(moved) > 20 and max(moved) / 30 < top_speed / 5)
    gaps = []
    for _ in range(400):
        g.nav.update(30)
        where = g.nav.space_position
        gaps.append((math.dist(where("earth"), where("luna")), math.dist(where("ceres"), where("rusty_rocket"))))
    check("Luna stays by Earth, and the Rusty Rocket by Ceres", all(a < 620 and b < 360 for a, b in gaps))


def test_saving_in_space():
    working_ship()
    launch()
    held.add(pygame.K_UP)
    quiet(frames, 60)
    held.clear()
    g.nav.destination = "ceres"
    key(pygame.K_F5)
    clock, spot = g.nav.clock, list(ship())
    new_game()
    key(pygame.K_F9, 0)
    check("planets and destination are saved", abs(g.nav.clock - clock) < 1 and g.nav.destination == "ceres")
    quiet(g.enter_space)
    check("so is the drifting ship", math.dist(ship(), spot) < 60)
    for old in ("old_save.json", "old_save_in_space.json"):
        new_game()
        check(f"{old} loads", load(old) and quiet(g.travel_to_location, "ship_cabin"))
        quiet(g.enter_space)
        quiet(frames, 3)
        check("and flies", g.game_state == S.SPACE_TRAVEL)
