"""The old crash site: once the ship flies, the ground where it lay is part of the surface, and somewhere to mine."""
from collections import deque

from driver import *
from surface import NAME
from surface_drive import Feet, drive, step

PLACE = "old_crash_site"
ORE = {"i": "iron", "u": "copper", "n": "titanium"}


def site():
    return next(one for one in g.surface.sites if one.name == PLACE)


def out_there():
    """At the way in."""
    working_ship()
    quiet(g.travel_to_location, PLACE)
    top_up()


def standing(x, z):
    g.surface.feet = Feet(x, z, g.surface.ground)
    g.surface.follow()
    quiet(frames, 1)


def walkable():
    """Every square you can get to on foot from the way in."""
    here, (x, z) = site(), g.surface.you()
    start = here.square(x, z)
    seen, queue = {start}, deque([start])
    while queue:
        i, j = queue.popleft()
        for spot in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
            if spot not in seen and spot not in here.high and 0 <= spot[0] < here.wide and 0 <= spot[1] < here.long:
                seen.add(spot)
                queue.append(spot)
    return seen


def walk_there(squares):
    """Really walk it, square by square. Returns whether you got there."""
    s, here = g.surface, site()
    for i, j in squares:
        x, z = here.left + i + .5, here.top + j + .5
        for _ in range(200):
            dx, dz = x - s.feet.x, z - s.feet.z
            far = math.hypot(dx, dz)
            if far < .15:
                break
            step(s.feet, dx / far, dz / far, False, False, s.ground, s.blocked, s.tune)
        else:
            return False
    return True


def route(goal):
    here = site()
    start, open_ground = here.square(*g.surface.you()), walkable()
    came, queue = {start: None}, deque([start])
    while queue:
        i, j = queue.popleft()
        if (i, j) == goal:
            break
        for spot in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
            if spot in open_ground and spot not in came:
                came[spot] = (i, j)
                queue.append(spot)
    squares = []
    while goal:
        squares.append(goal)
        goal = came[goal]
    return squares[::-1]


def test_only_after_the_ship_flies():
    new_game()
    read()
    go_to("psyche_township")
    options = quiet(g.get_available_destinations)
    check("before the repair, only the wreck", "crash_site" in options and PLACE not in options, options)
    working_ship()
    options = quiet(g.get_available_destinations)
    check("after it, only the mining area", PLACE in options and "crash_site" not in options, options)
    check("and your ship is still offered", "ship_cabin" in options, options)
    go_to("shipyard_station")
    check("only from the township", PLACE not in quiet(g.get_available_destinations))


def test_it_is_on_the_surface():
    out_there()
    s, here = g.surface, site()
    check("the surface loads", g.current_level["name"] == NAME, g.current_level["name"])
    check("with you at the way in", here.holds(*s.you()) and here.square(*s.you())[0] > here.wide - 3, here.square(*s.you()))
    check("no door to go through", all(door["to"] != PLACE for door in s.doors()))
    highs = [s.ground.high(here.left + i, here.top + j) for i in range(here.wide + 1) for j in range(here.long + 1)]
    check("the ground under it is level", max(highs) - min(highs) < .05, (min(highs), max(highs)))
    inside = [rock for rock in s.ground.rocks if here.holds(rock.x, rock.z)]
    check("none of the surface's own rocks stand in it", not inside)


def test_everything_can_be_reached():
    out_there()
    here, seen = site(), walkable()
    for letter in "IUNZ":
        found = [(i, j) for j, row in enumerate(here.rows) for i, one in enumerate(row) if one == letter]
        check(f"there is {letter}", found)
        for i, j in found:
            check(f"{letter} at {i, j}", {(i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)} & seen)
    scraps = {(prop["x"], prop["y"]) for prop in here.props if not prop.get("flat")}
    lone = {(i, j) for j, row in enumerate(here.rows) for i, one in enumerate(row) if one == "W" and
            not any(here.rows[j + b][i + a] == "W" for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))
                    if 0 <= i + a < here.wide and 0 <= j + b < here.long)}
    check("every lone W has a picture", scraps == lone, scraps ^ lone)


def test_walking_right_round_it():
    out_there()
    seen = walkable()
    corner = min(seen, key=lambda spot: spot[0] + spot[1])
    check("you can walk to the far corner", walk_there(route(corner)), site().square(*g.surface.you()))
    low = max(seen, key=lambda spot: spot[1] - spot[0])
    check("and the other one", walk_there(route(low)), site().square(*g.surface.you()))
    here = site()
    standing(here.left + 3.5, here.top + 7.5)
    held.add(pygame.K_LEFT)
    quiet(frames, 240)
    held.clear()
    check("the rock stops you", here.holds(*g.surface.you()), g.surface.you())


def test_mining():
    out_there()
    here = site()
    for kind, ore in ORE.items():
        i, j = next((i, j) for i, j in sorted(walkable()) if any(
            here.rows[j + b][i + a] == kind.upper() for a, b in ((1, 0), (0, 1)) if i + a < here.wide and j + b < here.long))
        standing(here.left + i + .5, here.top + j + .5)
        check(f"the hint for {ore}", g.awakening.prompt() == f"Press E to dig {ore}" and not g.surface.prompt(), g.awakening.prompt())
        had = g.collected_resources.get(ore, 0)
        key(pygame.K_e)
        check(f"dug {ore}", g.collected_resources.get(ore) == had + 2, g.collected_resources)
        check("it rests", len(g.awakening.resting) >= 1 and g.awakening.nearest().look == "vein_empty")
    vein = g.awakening.nearest()
    g.awakening.battery = 100
    seconds(21)
    check("and comes back", vein not in g.awakening.resting and vein.look.startswith("vein_") and vein.look != "vein_empty", vein.look)
    g.player.credits = 50
    g.awakening.battery = 40
    i, j = next((i, j) for j, row in enumerate(here.rows) for i, one in enumerate(row) if one == "Z")
    standing(here.left + i + .5, here.top + j + 1.5)
    key(pygame.K_e)
    check("it charges", g.awakening.battery > 80 and g.player.credits < 50, g.awakening.battery)


def test_the_mining_laser():
    """In 3D the beam says which vein it's on, and for how long. The ore is counted here."""
    def burn(vein, seconds, shots=0):
        spot = [vein.rect.x // TILE, vein.rect.y // TILE]
        return g.gun_rules.hear({"shots": shots, "hit": [], "guns": ["mining_laser"], "ore": [[*spot, seconds]]})

    out_there()
    here, ore = site(), g.collected_resources
    vein = next(tile for tile in g.current_level["objects"] if tile.tile_type == "i")
    x, z = vein.rect.centerx / TILE, vein.rect.centery / TILE
    standing(*next((x + a, z + b) for far in (4, 3, 2) for a, b in ((far, 0), (-far, 0), (0, far), (0, -far))
                   if here.holds(x + a, z + b) and not here.blocked(x + a, z + b)))
    ore.clear()
    burn(vein, 3)
    check("nothing without the laser", not ore and vein not in g.awakening.resting)
    g.player.inventory.add_item(g.shops.make_item("mining_laser"))
    check("half the time isn't enough", burn(vein, .5, shots=1) and not ore)
    battery = g.awakening.battery
    check("the rest of it is", burn(vein, .5) and ore == {"iron": 2}, ore)
    check("it rests, and cost what digging costs", vein in g.awakening.resting and vein.look == "vein_empty"
          and g.awakening.battery == battery - 1)
    check("a broken one gives nothing", burn(vein, 3) and ore == {"iron": 2}, ore)
    quiet(seconds, 21)
    check("until it's back", burn(vein, 1) and ore == {"iron": 4}, ore)
    quiet(seconds, 21)
    ore["iron"] = g.cargo_limit
    check("a full hold says so", burn(vein, 1) and ore == {"iron": g.cargo_limit} and "carry" in g.awakening.notice)
    ore.clear()
    far = max((tile for tile in g.current_level["objects"] if tile.tile_type in ORE),
              key=lambda tile: math.dist(tile.rect.center, g.player.rect.center))
    burn(far, 3)
    check("not from across the site", not ore, ore)
    for wrong in ([[1, 2]], [["a", 2, 1]], [[1, 2, -1]], [[1, 2, 99]], [[1, 2, float("nan")]], "ore", [7]):
        check(f"nonsense is refused: {wrong}", not g.gun_rules.hear({"shots": 1, "hit": [], "ore": wrong}))
    check("and so are no shots at nothing", not g.gun_rules.hear({"shots": 0, "hit": []}))


def test_the_flag():
    """It's New_Droid's claim, worked like any other ground. The flag only says whose it is."""
    out_there()
    here = site()
    flag = next(prop for prop in here.props if prop.get("says"))
    x, z = here.left + flag["x"] + .5, here.top + flag["y"] + .5
    check("a flag of its own, not a free plot's stake", flag["id"] == "claim_flag" and art_file(flag["id"]))
    beside = next((x + a, z + b) for a, b in ((0, 1.2), (0, -1.2), (1.2, 0), (-1.2, 0)) if not here.blocked(x + a, z + b))
    credits = g.player.credits
    standing(*beside)
    if g.awakening.nearest():
        check("a vein in reach comes first", not g.surface.prompt())
    else:
        check("it says whose claim it is", g.surface.prompt() == flag["says"], g.surface.prompt())
        key(pygame.K_e)
        check("and asks nothing for it", g.player.credits == credits and g.surface.here())
    check("you can always read it from somewhere", any(
        not here.blocked(x + a, z + b) and (standing(x + a, z + b) or g.surface.prompt() == flag["says"])
        for a in (-1.5, 0, 1.5) for b in (-1.5, 0, 1.5)))
    standing(here.left + here.wide - 2, here.top + 12.5)
    check("not from the way in", g.surface.prompt() != flag["says"])


def art_file(name):
    return os.path.exists(os.path.join("assets", "art", "props", name + ".png"))


def test_driving_in():
    out_there()
    s, here = g.surface, site()
    r = s.driving
    for lane in (-1, 0, 1):
        r.stop_at(here.left + here.wide + 18, here.top + 12.5 + lane, -math.pi / 2, s.ground)
        s.feet = None
        for _ in range(600):
            drive(r, .5, 0, False, s.rover, s.ground, s.tune)
            if here.square(r.x, r.z)[0] < 30:
                break
        check(f"the rover drives in, {lane} m off the middle", here.square(r.x, r.z)[0] < 30, here.square(r.x, r.z))
    r.stop_at(here.left + 25, here.top + 12.5, math.pi / 2, s.ground)
    for _ in range(600):
        drive(r, 1, 0, False, s.rover, s.ground, s.tune)
    check("and out again", r.x > here.left + here.wide + 5, here.square(r.x, r.z))
    r.stop_at(here.left + 10, here.top + 7.5, -math.pi / 2, s.ground)
    for _ in range(600):
        drive(r, 1, 0, False, s.rover, s.ground, s.tune)
    check("but not through the rock", here.holds(r.x, r.z), here.square(r.x, r.z))
    vein = next(tile for tile in g.current_level["objects"] if tile.tile_type == "n")
    r.stop_at(vein.rect.centerx / TILE, vein.rect.centery / TILE + 1, 0, s.ground)
    quiet(frames, 2)
    check("no digging from the driver's seat", g.awakening.nearest() is None and "dig" not in g.awakening.prompt())


def test_saves():
    out_there()
    here = site()
    standing(here.left + 20.5, here.top + 7.5)
    quiet(g.save_system.save_game, "mining")
    new_game()
    check("a save made there loads there", load("mining.json") and g.current_level["name"] == NAME)
    check("in the same spot", math.dist(g.surface.you(), (here.left + 20.5, here.top + 7.5)) < .5, g.surface.you())
    # From before it was part of the surface
    for spot, square in (((20, 7), (20, 7)), ((0, 0), None)):
        working_ship()
        data = json_copy(g.save_system.create_save_data())
        data["current_location"]["id"] = PLACE
        data["player"]["position"] = {"x": spot[0] * TILE, "y": spot[1] * TILE}
        new_game()
        quiet(g.save_system.apply_save_data, data)
        check("an old save made there opens on the surface", g.current_level["name"] == NAME, g.current_level["name"])
        at = site().square(*g.surface.you())
        check("where you stood in the site" if square else "or at the way in, if that's rock now",
              at == square if square else at[0] > site().wide - 3, at)
        quiet(frames, 5)


def json_copy(data):
    import json
    return json.loads(json.dumps(data))


def test_your_ship_from_there():
    working_ship()
    g.docked_location = PLACE
    go_to("ship_cabin")
    check("the ladder leads there", PLACE in quiet(g.get_available_destinations), quiet(g.get_available_destinations))
    quiet(g.travel_to_location, PLACE)
    check("onto the surface", g.surface.here() and g.docked_location == PLACE and g.surface.ship, g.docked_location)


def test_going_dark_there():
    out_there()
    g.awakening.battery = .01
    quiet(frames, 60)
    check("you wake aboard your ship, and nobody saw a wreck", g.current_level["name"] == "ship_cabin"
          and "miner_saw_wreck" not in flags())


def test_what_the_3d_client_hears():
    out_there()
    told = json_copy(g.surface.tell())["sites"][0]
    here = site()
    check("the map, and where it goes", (told["name"], told["x"], told["z"]) == (PLACE, here.left, here.top) and
          len(told["rows"]) == here.long and len(told["props"]) == len(here.props))
