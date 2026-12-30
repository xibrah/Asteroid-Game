# Asteroid Frontier RPG
# What space looks like right now, for the VR client: plain dicts and lists, ready for JSON.
#
# space_view_state(space) reads and changes nothing. It draws nothing and needs no window. Positions are the
# RPG's own space steps, and angles its own degrees (0 is up, clockwise). Only what's within NEAR of your ship is
# listed, with a plain distance check. Colours are [r, g, b].
#
# Rocks and loose ore carry an "id" that stays the same while they exist (asteroid.py counts them up as they're
# made), so VR can follow one from frame to frame. Faction ships use their place in the fleet as their id.

import math

import pygame

NEAR = 1500                # Steps from your ship: further away than this isn't listed.


def _xy(pos):
    return [round(pos[0], 1), round(pos[1], 1)]


def _rgb(color):
    return [int(c) for c in color[:3]]


def _you(space):
    ship = space.ship
    game = getattr(space, "game", None)
    shot = None
    if space.shot and pygame.time.get_ticks() < space.shot[2]:
        shot = [round(space.shot[0], 1), round(space.shot[1], 1)]
    return {
        "pos": _xy(space.ship_pos),
        "angle": round(space.ship_angle, 1),
        "velocity": _xy(space.ship_velocity),
        "speed": round(math.hypot(*space.ship_velocity), 2),
        "max_speed": space.max_speed,
        "hull": ship.hull_strength,
        "max_hull": getattr(ship, "max_hull", ship.hull_strength),
        "shield": ship.shield_strength,
        "max_shield": getattr(ship, "max_shield_strength", ship.shield_strength),
        "cargo": {**space.asteroid_field.get_collected_resources(), **(game.trade.crates() if game else {})},       # By kind
        "cargo_used": sum(space.asteroid_field.collected_resources.values()) + space.asteroid_field.other_cargo(),      # Furniture and crates too
        "cargo_room": ship.cargo_capacity,
        "battery": round(game.awakening.battery, 1) if game else None,
        "near": space.near_location,
        "shot": shot,
    }


def _ships(space, here):
    fleet = space.fleet
    found = []
    for ship in fleet.ships:
        if not ship.alive or not ship.placed or math.dist(ship.pos, here) > NEAR:
            continue
        found.append({
            "id": ship.number,
            "kind": ship.kind,
            "name": ship.name,
            "faction": ship.faction,
            "pos": _xy(ship.pos),
            "angle": round(ship.angle, 1),
            "size": round(ship.size, 1),
            "hull": round(max(0, ship.hull) / ship.stats["hull"], 3),
            "layout": ship.stats["layout"],
            "style": getattr(ship.ship, "style", None),
            "attitude": fleet.attitude(ship.faction),
            "after_you": ship.target is fleet.player,
            "fleeing": ship.fleeing,
            "mining": ship.rock.id if ship.beaming and ship.rock is not None else None,
        })
    return found


def _rocks(field, here):
    return [{"id": rock.id, "pos": _xy((rock.x, rock.y)), "size": rock.size, "rotation": round(rock.rotation, 1),
             "health": round(max(0, rock.health) / rock.max_health, 3), "color": _rgb(getattr(rock, "color", (100, 100, 100)))}
            for rock in field.asteroids if math.dist((rock.x, rock.y), here) <= NEAR]


def _ore(field, here):
    return [{"id": bit.id, "pos": _xy((bit.x, bit.y)), "resource": bit.resource_name, "color": _rgb(bit.color),
             "amount": bit.amount, "crate": getattr(bit, "piece", None)}
            for bit in field.resource_particles if not bit.collected and math.dist((bit.x, bit.y), here) <= NEAR]


def _words(space, here):
    """What floats beside ships, and what you're being told: that stays beside whoever says it, or ahead of you."""
    fleet = space.fleet
    words = [[text, _rgb(color), _xy(where)] for text, color, where, until in fleet.floating
             if until > fleet.clock and math.dist(where, here) <= NEAR]
    if fleet.notice and fleet.notice[2] > fleet.clock:
        text, by, _ = fleet.notice
        a = math.radians(space.ship_angle)
        where = (by.pos[0], by.pos[1] - 40) if by else (here[0] + 250 * math.sin(a), here[1] - 250 * math.cos(a))
        words.append([text, [255, 235, 200], _xy(where)])
    return words


def _near(a, b, here):
    return math.dist(a, here) <= NEAR or math.dist(b, here) <= NEAR


def space_view_state(space):
    """Everything VR needs to draw space this frame. space is the game's SpaceTravel."""
    here = space.ship_pos
    fleet, field, sun = space.fleet, space.asteroid_field, space.sun
    clock = fleet.clock
    return {
        "clock": round(clock, 3),
        "you": _you(space),
        "ships": _ships(space, here),
        "rocks": _rocks(field, here),
        "ore": _ore(field, here),
        "beams": [[_xy(start), _xy(end), _rgb(color)] for start, end, color, until in fleet.beams
                  if until > clock and _near(start, end, here)],
        "words": _words(space, here),
        "sun": {"pos": _xy(sun.pos), "radius": sun.radius, "heat_radius": sun.heat_radius,
                "heat": round(sun.heat, 3), "warning": sun.warning()},
    }
