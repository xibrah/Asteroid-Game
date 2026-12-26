"""Psyche's surface: the same driving as the test drive, the doors, the parked rover, and your ship staying put."""
import json

from driver import *
import surface_drive
from surface import BERTHS, DOORS, NAME
from surface_drive import WORLDS, Feet, Moving, Rover, drive, step, tune_for
from surface_ground import Ground, read_letters

ROVER = read_letters("assets/rovers/rover.csv")


def close(ours, theirs, slack=.002):
    return all(abs(a - b) < slack for a, b in zip(ours, theirs))


def go_out(place="psyche_township", door=None):
    """Walk out onto the surface through the travel menu."""
    working_ship(place)
    g.docked_location = "psyche_township"
    if door == "T":
        g.player.rect.topleft = (25 * TILE, 5 * TILE)
    quiet(g.show_travel_options)
    key(pygame.K_1 + g.travel_options.index(NAME))
    top_up()


def stand_at(x, z):
    g.surface.feet = Feet(x, z, g.surface.ground)
    quiet(frames, 2)


def door_to(place, letter=None):
    return next(door for door in g.surface.doors() if door["to"] == place and letter in (None, door.get("letter")))


def enter(door):
    stand_at(door["x"], door["z"])
    said = g.surface.prompt()
    key(pygame.K_e)
    return said


def test_same_as_the_test_drive():
    """tests/data/test_drive.json was written by the test drive's own code."""
    theirs = json.load(open("tests/data/test_drive.json"))
    ground, rover = Ground("psyche"), Rover(ROVER)
    check("the same rover", close((rover.mass, rover.push, rover.top, rover.base, rover.track, rover.grip), theirs["rover"]))
    check("the same hills", all(abs(ground.high(x, z) - high) < .002 for x, z, high in theirs["high"]))
    check("the same kinds of ground", [ground.kind(x, z) for x, z, _ in theirs["high"]] == theirs["kind"])
    check("the same rocks", len(ground.rocks) == theirs["rocks"] and all(
        close((rock.x, rock.z, rock.r, rock.top), one) for rock, one in zip(ground.rocks[::40], theirs["rock"])))
    for way in theirs["drives"]:
        r, tune = Moving(way["x"], way["z"], way["heading"], ground), tune_for(way["name"])
        for k in range(2400):
            part = k // 90
            drive(r, [1, 1, 1, 0, 1, -1][part % 6], [0, .5, -1, 0, 1][part % 5], part % 7 == 3, rover, ground, tune)
            if k % 120 == 119:
                spot = (r.x, r.y, r.z, r.heading, r.speed)
                check(f"the same drive on {way['name']}", close(spot, way["rows"][k // 120]), (k, spot, way["rows"][k // 120]))
    you = Feet(792, 344, ground)
    for k in range(900):
        part = k // 100
        step(you, [1, 0, -1][part % 3], [0, 1, 1, -1][part % 4], part % 2 == 0, k % 70 == 0, ground, lambda x, z: False,
             tune_for("psyche"))
        if k % 90 == 89:
            check("the same walk", close((you.x, you.y, you.z), theirs["walk"][k // 90]))


def test_worlds():
    check("magnets only hold on Psyche", [world for world in WORLDS if WORLDS[world]["magnets"]] == ["psyche"])
    surface_drive.MAGNETS = False
    try:
        check("one switch takes them off", tune_for("psyche")["magnets"] == 0)
    finally:
        surface_drive.MAGNETS = True


def test_room_for_guns():
    rover = Rover([row.replace("H", "G", 1) if k == 3 else row for k, row in enumerate(ROVER)])
    check("a gun mount has a place and a weight", len(rover.mounts) == 1 and rover.mass > Rover(ROVER).mass)
    check("nobody is out there yet", Ground("psyche").encounters == [])


def test_not_in_chapter_one():
    new_game()
    read()
    go_to("psyche_township")
    check("not on offer", NAME not in quiet(g.get_available_destinations))
    go_to("crash_site")
    check("the walk is as it was", quiet(g.get_available_destinations) == ["psyche_township"])


def test_every_door():
    for door in DOORS:
        go_out()
        said = enter(door_to(door["to"], door["letter"]))
        check(f"door {door['letter']} says so", said == "Press E to " + door["called"], said)
        check(f"door {door['letter']} goes in", g.current_level["name"] == door["to"], g.current_level["name"])
        check("your ship hasn't moved", g.docked_location == "psyche_township")
        top_up()
        quiet(frames, 2)
        check("you're beside the way out", g.near_exit)
        key(pygame.K_e)
        check("the surface is on offer", NAME in g.travel_options, g.travel_options)
        key(pygame.K_1 + g.travel_options.index(NAME))
        back = door_to(door["to"], door["letter"])
        check(f"out again at door {door['letter']}", math.dist(g.surface.you(), (back["x"], back["z"])) < 2, g.surface.you())


def test_rover():
    go_out()
    s = g.surface
    r = s.driving
    check("parked by the door you came out of", 4 < math.dist((r.x, r.z), s.you()) < 12 and s.feet, (r.x, r.z, s.you()))
    r.stop_at(*s.ground.places["@"], -1.9, s.ground)        # Bare metal: it takes longer to stop on the salt
    stand_at(r.x + 3, r.z)
    check("the hint", s.prompt() == "Press E to drive the rover", s.prompt())
    key(pygame.K_e)
    check("you're in", s.feet is None)
    battery, start = g.awakening.battery, (r.x, r.z)
    held.add(pygame.K_UP)
    quiet(frames, 180)
    check("it goes", math.dist(start, (r.x, r.z)) > 15 and r.speed > 8, r.speed)
    check("on its own power", battery - g.awakening.battery < .2, battery - g.awakening.battery)
    key(pygame.K_e)
    check("not while it's moving", s.feet is None)
    held.discard(pygame.K_UP)
    held.add(pygame.K_DOWN)
    for _ in range(300):
        quiet(frames, 1)
        if abs(r.speed) < 1:
            break
    held.clear()
    key(pygame.K_e)
    check("and out", s.feet is not None)
    spot = (r.x, r.z)
    before = g.awakening.battery
    held.add(pygame.K_UP)
    quiet(frames, 120)
    held.clear()
    check("walking uses your battery", before - g.awakening.battery > .5, before - g.awakening.battery)
    enter(door_to("shipyard_station"))
    top_up()
    quiet(g.travel_to_location, NAME)
    check("the rover is where you left it", math.dist(spot, (s.driving.x, s.driving.z)) < 1)


def test_saving():
    go_out()
    s = g.surface
    s.driving.stop_at(420, 130, 1, s.ground)
    s.feet = None
    quiet(frames, 60)
    here = s.you()
    quiet(g.save_system.save_game, "rover")
    new_game()
    check("it loads", load("rover.json") and g.current_level["name"] == NAME, g.current_level["name"])
    check("in the rover, in the same place", g.surface.feet is None and math.dist(g.surface.you(), here) < 1, g.surface.you())
    enter(door_to("shipyard_station"))
    quiet(g.save_system.save_game, "indoors")
    new_game()
    load("indoors.json")
    quiet(g.travel_to_location, NAME)
    check("parked where it was, from a save made indoors", math.dist((g.surface.driving.x, g.surface.driving.z), here) < 1)
    new_game()
    working_ship()
    data = g.save_system.create_save_data()
    del data["surface"]
    quiet(g.save_system.apply_save_data, data)
    quiet(g.travel_to_location, NAME)
    check("older saves find it by the door", math.dist((g.surface.driving.x, g.surface.driving.z), g.surface.you()) < 12)


def test_your_ship_stays():
    working_ship()
    quiet(g.dock_at_location, "psyche")
    leave("psyche_township")
    for place in ("shipyard_station", "psyche_township"):
        top_up()
        quiet(g.travel_to_location, place)
        check(f"walking to {place} leaves it where it was", g.current_level["name"] == place
              and g.docked_location == "psyche_township", g.docked_location)
    quiet(g.travel_to_location, NAME)
    ship = g.surface.ship
    check("it stands on the surface", ship is not None)
    check("big enough beside the rover", ship["wide"] > 5 * g.surface.rover.track and ship["long"] > 4 * 5.4)
    check("you can't walk through it", g.surface.blocked(ship["x"], ship["z"]))
    g.surface.driving.stop_at(ship["x"] + 25, ship["z"], -math.pi / 2, g.surface.ground)
    g.surface.feet = None
    held.add(pygame.K_UP)
    quiet(frames, 240)
    held.clear()
    check("or drive through it", g.surface.driving.x > ship["x"] + ship["wide"] / 2, g.surface.driving.x)
    enter(door_to("ship_cabin"))
    check("aboard", g.current_level["name"] == "ship_cabin")
    options = quiet(g.get_available_destinations)
    check("and down again", NAME in options, options)
    quiet(g.travel_to_location, NAME)
    check("beside the ship", math.dist(g.surface.you(), g.surface.ship_door()) < 1)
    check("which hasn't moved", g.docked_location == "psyche_township")


def test_township_landing():
    go_out(door="T")
    s = g.surface
    pad = s.pads()[0]
    ship, headgear = s.ship, door_to("psyche_township", "T")
    check("your ship stands in the middle of the pad", math.dist((ship["x"], ship["z"]), (pad["x"], pad["z"])) < .1)
    check("and fits on it", math.hypot(ship["wide"], ship["long"]) / 2 < pad["size"], (ship, pad))
    check("a short walk from the headgear", math.dist((pad["x"], pad["z"]), (headgear["x"], headgear["z"])) < 75)
    check("the names", (pad["name"], headgear["name"]) == ("Township Landing", "Old Main Headgear"))
    check("the 3D client hears about it", json.loads(json.dumps(s.tell()))["pads"] == s.pads())
    stand_at(pad["x"] + pad["size"] - 1, pad["z"])
    check("you can walk on it", not s.blocked(*s.you()))


def test_on_the_flight_deck():
    working_ship()
    g.docked_location = "flight_deck"
    go_to("ship_cabin")
    check("no ladder that long", NAME not in quiet(g.get_available_destinations))
    go_to("shipyard_station")
    quiet(g.travel_to_location, NAME)
    check("your ship is up there, not down here", g.surface.ship is None and "flight_deck" not in BERTHS)


def test_other_screens():
    go_out()
    for screen_key in (pygame.K_q, pygame.K_F6, pygame.K_F7):
        key(screen_key)
        key(pygame.K_q if screen_key == pygame.K_q else pygame.K_ESCAPE)
        check("back on the surface", g.game_state == S.OVERWORLD and g.surface.here())
    g.awakening.battery = .001
    quiet(frames, 60)
    check("going dark takes you to your ship", g.current_level["name"] == "ship_cabin")


def test_falling_in():
    go_out()
    s = g.surface
    s.feet = None
    s.driving.stop_at(395, 290, -math.pi / 2, s.ground)
    held.add(pygame.K_UP)
    for _ in range(900):
        quiet(frames, 1)
        if s.driving.towed:
            break
    held.clear()
    check("you're towed out of the crack", s.driving.towed and s.ground.level(s.driving.x, s.driving.z), s.you())


def test_the_3d_client():
    """The headset does its own driving, and says where you are. Everything it's told has to fit in JSON."""
    go_out(door="T")
    s = g.surface
    told = json.loads(json.dumps(s.tell()))
    check("it hears where everything is", told["riding"] is False and len(told["rover"]) == 3 and len(told["doors"]) == 4, told["doors"])
    check("and your ship's letters", len(told["ship"]["rows"]) * told["ship"]["metres"] == told["ship"]["long"]
          and len(told["ship"]["rows"][0]) * told["ship"]["metres"] == told["ship"]["wide"], told["ship"])
    battery = g.awakening.battery
    check("you're riding", s.hear({"surface": "at", "riding": True, "you": [500, 300], "rover": [500, 300, 1]}))
    held.add(pygame.K_UP)
    quiet(frames, 60)
    held.clear()
    check("the RPG doesn't drive as well", s.feet is None and s.you() == (500, 300), s.you())
    check("that was the rover's power", battery - g.awakening.battery < .1, battery - g.awakening.battery)
    for wrong in ([5, None], [-5, 3], [float("nan"), 3], "here", [1, 2, 3]):
        check("nonsense changes nothing", not s.hear({"surface": "at", "riding": True, "you": wrong, "rover": [1, 1, 1]})
              and s.you() == (500, 300))
    lift = door_to("shipyard_station")
    event = {"surface": "event", "id": 1, "what": "door", "to": "shipyard_station", "letter": "Y"}
    check("no doors from far away", not s.hear(event) and s.here())
    s.hear({"surface": "at", "riding": False, "you": [lift["x"], lift["z"]], "rover": [500, 300, 1]})
    check("each thing is only heard once", not s.hear(event) and s.here())
    check("in at the door", quiet(s.hear, dict(event, id=2)) and g.current_level["name"] == "shipyard_station")
    check("a refreshed page carries on counting", s.tell()["heard"] == 2)
    top_up()
    quiet(g.travel_to_location, NAME)
    check("the rover stays where the headset left it", math.dist((s.driving.x, s.driving.z), (500, 300)) < 1)
    check("and the RPG drives again until it hears otherwise", not s.client)


def test_the_first_time_out():
    """Walking takes power, so the rover first waits by whichever door you come out of."""
    for door in ("Y", "T", "O", "C", "ship"):
        working_ship("psyche_township")
        g.docked_location = "psyche_township"
        s = g.surface
        s.saved, s.from_place = {}, door
        quiet(g.load_location, NAME)
        r = s.driving
        far = math.dist((r.x, r.z), s.you())
        check(f"a short walk from {door}", 5 < far < 15, far)
        s.feet = None
        r.stop_at(r.x, r.z, r.heading, s.ground)
        begin = r.x, r.z
        for _ in range(150):
            drive(r, 1, 0, False, s.rover, s.ground, s.tune)
        check(f"with room to drive off from {door}", math.dist(begin, (r.x, r.z)) > 8, math.dist(begin, (r.x, r.z)))
        s.remember()
        spot = r.x, r.z
        s.from_place = "Y"
        quiet(g.load_location, NAME)
        check("after that it stays where you left it", math.dist(spot, (s.driving.x, s.driving.z)) < 1)
