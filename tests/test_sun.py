"""The Sun is in space where everything orbits, and too close hurts."""
import math

import pygame
from driver import check, frames, g, launch, quiet, working_ship
import navigation
from asteroid import Asteroid


def setup():
    working_ship()
    launch()
    return g.space_travel, g.space_travel.sun


def test_where_it_is():
    space, sun = setup()
    middle = (navigation.SUN[0] * navigation.SPACE_SCALE, navigation.SUN[1] * navigation.SPACE_SCALE)
    check("the Sun is at the middle of the orbits", sun.pos == middle, sun.pos)
    places = ("mercury", "earth", "mars")
    planets = [math.dist(g.nav.space_position(place), sun.pos) for place in places]
    before = [g.nav.space_position(place) for place in places]
    g.nav.clock += 5000
    g.nav.move_places()
    check("the planets move", [g.nav.space_position(place) for place in places] != before)
    check("round it", all(abs(math.dist(g.nav.space_position(place), sun.pos) - d) < 1 for place, d in zip(places, planets)))
    check("it stays put", sun.pos == middle)
    check("and you can't dock at it", "sun" not in space.locations)
    check("Mercury is outside its heat", planets[0] > sun.heat_radius, (planets[0], sun.heat_radius))


def test_drawn():
    space, sun = setup()
    screen = pygame.Surface((1024, 768))
    sun.draw(screen, (sun.pos[0] - 512, sun.pos[1] - 384))
    check("it's drawn where it is", screen.get_at((512, 384))[:3] != (0, 0, 0))
    check("big", sun.picture.get_width() == 2 * sun.radius)
    check("with a glow beyond it", screen.get_at((512 + sun.radius + 40, 384))[:3] != (0, 0, 0))


def test_heat():
    space, sun = setup()
    x, y = sun.pos
    check("no harm outside the heat", sun.damage_per_second((x + sun.heat_radius + 1, y)) == 0)
    check("none at its edge", sun.damage_per_second((x + sun.heat_radius, y)) == 0)
    middle = sun.damage_per_second((x + (sun.heat_radius + sun.radius) / 2, y))
    near = sun.damage_per_second((x + sun.radius + 1, y))
    check("rising inside", 0 < middle < near, (middle, near))
    check("to 25 a second at the surface", abs(near - 25) < .5, near)
    check("200 a second touching it", sun.damage_per_second((x, y)) == 200)
    ship = space.ship
    ship.shield_strength, ship.hull_strength = 30, 50
    sun.burn(ship, (x + sun.radius + 1, y), 1)
    check("the shield takes it first", ship.hull_strength == 50 and ship.shield_strength < 30, (ship.shield_strength, ship.hull_strength))
    ship.shield_strength = 0
    sun.burn(ship, (x + sun.radius + 1, y), 1)
    check("then the hull", ship.hull_strength < 50)
    check("and the battery goes twice as fast", sun.battery_times((x + sun.radius + 1, y)) == 2 and sun.battery_times((x + 10 ** 5, y)) == 1)


def test_warning():
    space, sun = setup()
    space.ship_pos = [sun.pos[0] + sun.radius + 50, sun.pos[1]]
    space.ship.hull_strength = 10 ** 6
    frames(2)
    check("it warns you", sun.heat > 0)
    screen = pygame.Surface((1024, 768))
    sun.draw_heat(screen, pygame.font.Font(None, 40))
    check("and the screen warms", screen.get_at((5, 5))[0] > screen.get_at((5, 5))[2])


def test_time_to_turn():
    """Straight at it, as fast as it goes. You're warned while you can still turn away."""
    def fly(turn_after=None):
        space, sun = setup()
        x, y = sun.pos
        space.ship_pos, space.ship_velocity = [x - sun.heat_radius - 3000, y], [space.max_speed, 0]
        warned, time = None, 0
        while time < 60 and not space.fleet.shot_down and not g.awakening.dying.dead:
            away = turn_after is not None and warned is not None and time - warned > turn_after
            if away and space.ship_pos[0] < x - sun.heat_radius - 1500:
                break
            space.ship_velocity[0] += space.thrust_power * (-1 if away else 1)
            space.ship_velocity[0] = max(-space.max_speed, min(space.max_speed, space.ship_velocity[0]))
            g.space_travel.sun.burn(space.ship, space.ship_pos, 1 / 60) and setattr(space.fleet, "shot_down", "sun")
            space.ship_velocity[0] *= space.friction
            space.ship_pos[0] += space.ship_velocity[0]
            time += 1 / 60
            if sun.warning() and warned is None:
                warned = time
        return space.fleet.shot_down, time - (warned or time)
    burned, left = fly()
    check("straight in is the end", burned == "sun")
    check("warned well before", left > 6, left)
    burned, _ = fly(turn_after=3)
    check("three seconds late is still in time", not burned)
    space, sun = setup()
    space.ship_pos = [sun.pos[0] + sun.heat_radius + 100, sun.pos[1]]
    sun.burn(space.ship, space.ship_pos, 1 / 60)
    sun.burn(space.ship, space.ship_pos, 1 / 60)
    check("going past it is nothing to worry about", sun.warning() is None)


def test_burned_means_the_end():
    space, sun = setup()
    g.player.credits = 777
    quiet(g.save_system.save_game, "before_the_sun")
    g.player.credits = 5
    space.ship.shield_strength = 0
    space.ship.hull_strength = 1
    space.ship_pos = [sun.pos[0], sun.pos[1]]
    space.ship_velocity = [0, 0]
    frames(2)
    dying = g.awakening.dying
    check("nobody tows you out of the Sun", dying.dead and "GAME OVER" in g.awakening.story[0], g.awakening.story)
    dying.died -= 60
    quiet(g.awakening.next_page)
    check("back in your last save", g.player.credits == 777 and not dying.dead)
    check("with a whole ship", g.space_travel.ship.hull_strength > 1 and g.player.health > 0)


def test_asteroids_burn_up():
    space, sun = setup()
    field = space.asteroid_field
    rock = Asteroid(sun.pos[0] + sun.radius + 100, sun.pos[1], 40, field.resource_registry)
    rock.velocity_x, rock.velocity_y = -1, 0
    field.asteroids.append(rock)
    space.ship_pos = [sun.pos[0] + 600, sun.pos[1] + 600]
    space.ship.hull_strength = 10 ** 6
    for _ in range(200):
        frames(1)
        if rock not in field.asteroids:
            break
    check("an asteroid drifting into the Sun burns up", rock not in field.asteroids)
    check("and none is ever inside it", all(sun.distance((r.x, r.y)) >= sun.radius for r in field.asteroids))


def test_ships_go_round():
    space, sun = setup()
    fleet = space.fleet
    freighter = [ship for ship in fleet.ships if ship.kind == "freighter"][0]
    x, y = sun.pos
    keep = sun.heat_radius
    # Send it straight across the Sun
    freighter.pos, freighter.placed = (x - 2500, y), True
    freighter.path = ["between", "mercury", "mercury", 0]
    nearest = 10 ** 9
    goal = (x + 2500, y)
    for _ in range(30 * 120):
        step = sun.avoid(freighter.pos, goal)
        dx, dy = step[0] - freighter.pos[0], step[1] - freighter.pos[1]
        d = math.hypot(dx, dy) or 1
        freighter.pos = (freighter.pos[0] + dx / d * 150 / 30, freighter.pos[1] + dy / d * 150 / 30)
        nearest = min(nearest, sun.distance(freighter.pos))
        if math.dist(freighter.pos, goal) < 50:
            break
    check("a ship sent across the Sun goes round its heat", nearest > keep, (nearest, keep))
    check("and gets there", math.dist(freighter.pos, goal) < 50, freighter.pos)
    # Sent to wait right by it, pirates wait outside the heat
    pirates = fleet.pirates.ships()
    for ship in pirates:
        ship.path, ship.placed = ["hide", 40, 120], False
    fleet.update(1 / 30, g.nav)
    check("nobody is sent to wait in the heat", all(sun.distance(ship.pos) > keep for ship in pirates), [sun.distance(ship.pos) for ship in pirates])
    # And in the game: nobody ever flies into the heat
    space.ship_pos = [10 ** 7, 10 ** 7]
    worst = 10 ** 9
    for _ in range(30 * 120):
        fleet.update(1 / 30, g.nav)
        worst = min(worst, min(sun.distance(s.pos) for s in fleet.ships if s.alive))
    check("no faction ship flies into the heat", worst > keep, worst)
