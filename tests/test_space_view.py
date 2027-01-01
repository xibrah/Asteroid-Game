"""space_view_state(): what space looks like, for VR. Plain data, steady ids, and it changes nothing."""
import json
import os
import random
import subprocess
import sys
import time

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from driver import check, g, launch, quiet, working_ship
from asteroid import Asteroid


def busy_sky(space):
    """Plenty of rocks and loose ore round your ship, as after a good fight."""
    field = space.asteroid_field
    x, y = space.ship_pos
    for n in range(40):
        rock = Asteroid(x + (n % 8) * 120 - 480, y + (n // 8) * 120 - 300, 30, field.resource_registry)
        field.asteroids.append(rock)
    for rock in field.asteroids[-6:]:
        field.resource_particles.extend(quiet(rock.spawn_resource_particles))


def test_plain_data():
    working_ship()
    launch()
    space = g.space_travel
    start_shield = space.ship.shield_strength
    busy_sky(space)
    state = space.space_view_state()
    text = json.dumps(state)
    check("it's plain data, ready for JSON", json.loads(text) == state)
    check("with every part", set(state) == {"clock", "you", "ships", "rocks", "ore", "beams", "words", "sun"}, sorted(state))
    you = state["you"]
    check("your full shield is the one you started with", you["max_shield"] == start_shield, (you["max_shield"], start_shield))
    check("and the rest of you", all(key in you for key in ("pos", "angle", "velocity", "hull", "max_hull", "shield",
                                                             "cargo", "cargo_room", "battery", "near", "shot")))
    check("rocks near you", len(state["rocks"]) >= 40 and len(state["ore"]) > 0, (len(state["rocks"]), len(state["ore"])))
    ids = [rock["id"] for rock in state["rocks"]] + [bit["id"] for bit in state["ore"]]
    check("each rock and piece of ore has its own id", len(ids) == len(set(ids)))
    check("the Sun", state["sun"]["heat_radius"] > state["sun"]["radius"] > 0)

    before = {rock["id"]: rock for rock in state["rocks"]}
    for _ in range(30):
        space.fleet.update(1 / 30, g.nav)
        space.asteroid_field.update(1 / 30, *space.ship_pos, 1024, 768)
    after = {rock["id"]: rock for rock in space.space_view_state()["rocks"]}
    kept = set(before) & set(after)
    check("a rock keeps its id from frame to frame", len(kept) >= 30, len(kept))
    check("while it drifts", any(before[i]["pos"] != after[i]["pos"] for i in kept))

    # Ships, once some are near
    ship = space.fleet.ships[0]
    ship.pos, ship.placed = (space.ship_pos[0] + 300, space.ship_pos[1]), True
    listed = [entry for entry in space.space_view_state()["ships"] if entry["id"] == ship.number]
    check("a faction ship near you is listed", listed and listed[0]["kind"] == ship.kind and 0 <= listed[0]["hull"] <= 1)

    # Cheap: a busy sky, many times
    calls = 300
    started = time.perf_counter()
    for _ in range(calls):
        space.space_view_state()
    cost = (time.perf_counter() - started) / calls * 1000
    sys.__stdout__.write(f"    space_view_state(): {cost:.3f} ms a call, {len(state['rocks'])} rocks, {len(state['ore'])} ore\n")
    check("cheap", cost < 2, f"{cost:.2f} ms")


def test_changes_nothing():
    """The same seeded flight, with and without asking for the view every frame, ends the same."""
    here = os.path.abspath(__file__)
    runs = [subprocess.run([sys.executable, here, flag], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           encoding="utf-8", cwd=os.path.dirname(os.path.dirname(here)), timeout=240).stdout
            for flag in ("without", "with")]
    ends = [json.loads(run.strip().splitlines()[-1]) for run in runs]
    check("both flights ran", all(ends), [run[-200:] for run in runs])
    check("and ended the same", ends[0] == ends[1])


def fly(ask):
    """A seeded flight. Prints where everything ends up."""
    working_ship()
    launch()
    space = g.space_travel
    # The field's first rocks were made when the game started, before anything could seed them: start afresh
    space.asteroid_field.asteroids.clear()
    space.asteroid_field.resource_particles.clear()
    random.seed(7)
    space.fleet.pick.seed(7)
    for ship in space.fleet.ships:     # Their first cooldowns were drawn then too
        ship.cooldown = space.fleet.pick.uniform(0, ship.stats["cooldown"])
    space.fleet.trade.pick.seed(7)
    space.fleet.pirates.carry_out({"do": "lie_low"})      # Their captain chose where to wait back then, too
    busy_sky(space)
    import pygame
    held = {pygame.K_UP, pygame.K_RIGHT}
    keys = type("Keys", (), {"__getitem__": lambda self, key: key in held})()
    for frame in range(10 * 30):
        if ask:
            space.space_view_state()
        quiet(space.update, keys, 1 / 30)
        space.fleet.update(1 / 30, g.nav)
    end = {"you": [round(v, 6) for v in space.ship_pos], "angle": space.ship_angle,
           "ships": [[round(v, 6) for v in ship.pos] + [ship.hull] for ship in space.fleet.ships],
           "rocks": sorted([round(rock.x, 6), round(rock.y, 6), rock.health] for rock in space.asteroid_field.asteroids),
           "random": random.random(), "pick": space.fleet.pick.random()}
    sys.__stdout__.write(json.dumps(end) + "\n")


if __name__ == "__main__":
    fly(sys.argv[1] == "with")
