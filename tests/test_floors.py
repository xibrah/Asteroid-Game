"""Places with several floors: the rules against the 3D game's own answers, then a made-up tower played with the keys."""
import json
import math

from driver import *
from floors import Stack
import stacked_places

DATA = REPO / "tests" / "data"
MAPS = "../../tests/data/"
TOWER = {
    "id": "test_tower", "name": "Test Tower", "map_file": MAPS + "tower_lower.csv", "solid": "T", "found_line": "It gives.",
    "floors": [{"map_file": MAPS + "tower_lower.csv", "height": 0, "called": "Lower deck"},
               {"map_file": MAPS + "tower_crawl.csv", "height": 2.6},
               {"map_file": MAPS + "tower_upper.csv", "height": 4, "called": "Upper deck"}],
}
CLOSET = {"id": "test_closet", "name": "Test Closet", "called": "the closet", "map_file": MAPS + "tower_closet.csv",
          "inside": "test_tower", "entrance": "A", "entrance_floor": 2, "always_open": True}
PEOPLE = [("Below", {"map_number": 2, "floor": 0}), ("Above", {"map_number": 2, "floor": 2}),
          ("Hider", {"map_number": 3}), ("Crawler", {"map_number": 4})]
FALSE_WALL = 7, 4


def in_tower():
    """In the made-up tower. Nothing in the real game leads to it."""
    working_ship()
    g.locations_data += [TOWER, CLOSET]
    g.buildings.buildings["test_closet"] = CLOSET
    usual, path = json.load, os.path.join("assets", "dialogues", "npcs.json")

    def with_ours(file, *args, **kwargs):
        data = usual(file, *args, **kwargs)
        if getattr(file, "name", "") == path:
            data["npcs"] += [{"id": name.lower(), "name": name, "position": dict(place, location="test_tower")}
                             for name, place in PEOPLE]
        return data
    json.load = with_ours
    try:
        go_to("test_tower")
    finally:
        json.load = usual
    return with_ours


def with_people(patched, action, *args):
    usual, json.load = json.load, patched
    try:
        return quiet(action, *args)
    finally:
        json.load = usual


def put(across, down):
    g.player.rect.topleft = across * TILE, down * TILE


def walk(direction, count):
    held.add(direction)
    quiet(frames, count)
    held.clear()


def names():
    return sorted(person.name for person in g.npcs)


def test_the_same_rules_as_the_3d_game():
    cases = json.loads((DATA / "floors_js.json").read_text(encoding="utf-8"))
    points = 0
    for number, case in enumerate(cases):
        stack = Stack(case["floors"])
        for state in case["states"]:
            stack.found = set(state["found"])
            check("the same squares can be walked to", sorted(stack.reach()) == state["reach"], number)
            check("the same maps are shown", stack.shown() == state["shown"], number)
            for x, z, y, floor, high, blocked, solid, view, stops in state["points"]:
                mine = stack.under(x, z, y)
                same = mine[0] == floor and abs(mine[1] - high) < .002 and stack.blocked(x, z, y) == bool(blocked) and \
                    stack.solid(x, y, z) == bool(solid) and "".join(map(str, stack.in_view(x, z, y, 4))) == view and \
                    "".join(map(str, stack.stops(x, z))) == stops
                assert same, (number, x, z, y, mine, floor, high)
                points += 1
    check("plenty of points", points > 5000, points)


def test_up_and_down_the_stairs():
    in_tower()
    level = g.current_level
    check("you start on the floor with the @", g.floors.now == 0 and g.player.rect.topleft == (32, 9 * 32))
    put(1, 8)
    walk(pygame.K_UP, 30)
    check("on the stairs, still on the lower map", g.floors.now == 0 and 0 < g.floors.feet < 4, g.floors.feet)
    walk(pygame.K_UP, 200)
    check("up on the upper deck, past the crawlway", g.floors.now == 2 and g.floors.feet == 4, g.floors.feet)
    check("it's still the same level", g.current_level is level and level["name"] == "test_tower")
    check("with the upper map", level["layout"][9].startswith("WI  Z"))
    walk(pygame.K_DOWN, 300)
    check("and down again", g.floors.now == 0 and g.floors.feet < .01, g.floors.feet)
    check("with the lower map", level["layout"][10].startswith("WEE"))
    put(1, 1)
    walk(pygame.K_DOWN, 60)
    check("you can't walk in under the top of the stairs", g.player.rect.centery < 2 * 32 and g.floors.now == 0)
    put(5, 2)
    walk(pygame.K_LEFT, 120)
    check("nor through their high side", g.player.rect.centerx >= 3 * 32 and g.floors.feet == 0, g.player.rect)


def test_openings():
    in_tower()
    quiet(g.floors.go_to, 2)
    put(8, 3)
    walk(pygame.K_DOWN, 120)
    check("you stop at the edge", g.floors.now == 2 and g.player.rect.centery < 6 * 32, g.player.rect)
    held.add(pygame.K_LEFT)
    walk(pygame.K_DOWN, 12)
    check("and slide along it", g.player.rect.centerx < 8 * 32 and g.player.rect.centery < 6 * 32, g.player.rect)
    colour = [tile for tile in g.current_level["all_sprites"] if tile.tile_type == "opening"][0].image.get_at((5, 5))
    check("the floor below shows through", 0 < sum(colour[:3]) < 400, colour)


def test_the_lift():
    in_tower()
    put(14, 9)
    quiet(frames, 2)
    check("it says so", g.awakening.prompt() == stacked_places.LIFT_HINT)
    key(pygame.K_e)
    check("up", g.floors.now == 2 and g.floors.feet == 4 and g.player.rect.topleft == (14 * 32, 9 * 32))


def test_people_stay_on_their_floor():
    patched = in_tower()
    check("only who's on yours", names() == ["Below"], names())
    check("everybody you could hear", sorted(p.name for p in g.floors.everybody()) == ["Above", "Below"])
    put(11, 7)
    check("you can talk to them", quiet(g.talk_to_someone, False))
    g.dialogue_manager.active_dialogue = None
    g.game_state = S.OVERWORLD
    quiet(g.floors.go_to, 2)
    check("the others are upstairs", names() == ["Above"], names())
    put(11, 7)
    check("nobody talks through the floor", not quiet(g.talk_to_someone, False))
    with_people(patched, g.floors.find, 0, *FALSE_WALL)
    check("whoever hid is there once you've found the way", sorted(p.name for p in g.floors.everybody()) ==
          ["Above", "Below", "Crawler", "Hider"])


def test_a_false_wall():
    in_tower()
    told = json.dumps(g.floors.tell())
    check("it looks like rock", g.current_level["layout"][4] == "W^^    WWWWWWWWW", g.current_level["layout"][4])
    check("nothing sent out gives it away", not any(letter in "".join(floor["rows"]) for floor in g.floors.tell()["floors"]
                                                    for letter in "%_v") and "hider" not in told and "crawler" not in told)
    put(5, 4)
    walk(pygame.K_RIGHT, 60)
    check("it stops you", g.player.rect.right <= 7 * 32)
    check("no hint", g.awakening.prompt() == "")
    level, changes = g.current_level, g.floors.changes
    key(pygame.K_e)
    check("push it and it opens", g.floors.found == {"test_tower": ["0,7,4"]} and g.awakening.notice == "It gives.")
    check("the 3D game is told", g.floors.changes == changes + 1 and "%" in g.floors.tell()["floors"][0]["rows"][4])
    check("the same level", g.current_level is level)
    walk(pygame.K_RIGHT, 160)
    check("and you walk in", g.player.rect.x > 9 * 32, g.player.rect)
    walk(pygame.K_UP, 60)
    walk(pygame.K_RIGHT, 120)
    walk(pygame.K_DOWN, 90)
    check("up the hidden stairs, into the crawlway", g.floors.now == 1 and g.floors.feet == 2.6, g.floors.feet)
    walk(pygame.K_LEFT, 120)
    check("along it", g.floors.now == 1 and g.player.rect.x < 11 * 32, g.player.rect)
    walk(pygame.K_RIGHT, 120)
    walk(pygame.K_UP, 120)
    check("and back down, though there's rock under the top of the stairs", g.floors.now == 0 and g.floors.feet == 0 and
          g.player.rect.topleft == (14 * 32, 2 * 32), (g.floors.feet, g.player.rect))


def test_a_quest_can_open_it():
    in_tower()
    g.floors.open("test_tower", 0, *FALSE_WALL)
    check("while you're there", "%" in g.current_level["layout"][4])
    check("without the line for finding it yourself", g.awakening.notice != "It gives.")
    check("only once", not g.floors.open("test_tower", 0, *FALSE_WALL))
    in_tower()
    go_to("psyche_township")
    g.floors.open("test_tower", 0, *FALSE_WALL)
    check("the town is as it was", g.floors.now == 0 and not g.floors.here())
    go_to("test_tower")
    check("or while you're away", "%" in g.current_level["layout"][4])


def test_saving():
    in_tower()
    quiet(g.floors.open, "test_tower", 0, *FALSE_WALL)
    quiet(g.floors.go_to, 2)
    put(5, 8)
    quiet(g.save_system.quick_save)
    path = pathlib.Path(SAVES) / "quicksave.json"
    saved = json.loads(path.read_text())
    go_to("psyche_township")
    g.floors.found = {}
    load("quicksave.json")
    check("back on your floor, where you stood", g.floors.now == 2 and g.player.rect.topleft == (160, 256) and
          g.floors.feet == 4, g.player.rect)
    check("with what you'd found", g.floors.found == {"test_tower": ["0,7,4"]})
    del saved["floors"]
    path.write_text(json.dumps(saved))
    load("quicksave.json")
    check("a save from before the floors: at the way in", g.floors.now == 0 and g.player.rect.topleft == (32, 288))
    check("and nothing found", g.floors.found == {} and "%" not in g.current_level["layout"][4])
    for spot in ((0, 0), (8, 6), (9, 3)):       # In a wall, over the opening, and behind the false wall
        saved["floors"] = {"found": {}, "place": "test_tower", "floor": 2 if spot[1] == 6 else 0,
                           "feet": 4 if spot[1] == 6 else 0}
        saved["player"]["position"] = {"x": spot[0] * 32, "y": spot[1] * 32}
        path.write_text(json.dumps(saved))
        load("quicksave.json")
        check("a spot that isn't there any more: at the way in", g.player.rect.topleft == (32, 288), spot)


def test_doors_and_things_on_their_own_floor():
    in_tower()
    check("things on every floor", len(tiles("z")) == 1 and tiles("z")[0].rect.x == 5 * 32)
    vein = tiles("i")[0]
    g.awakening.dig(vein)
    quiet(g.floors.go_to, 2)
    check("the other floor's own", tiles("z")[0].rect.x == 4 * 32 and tiles("i")[0] is not vein)
    walls = {wall.rect.topleft for wall in g.current_level["walls"]}
    check("its kiosk is solid, the lower one's isn't here", (4 * 32, 9 * 32) in walls and (5 * 32, 9 * 32) not in walls)
    g.awakening.resting[vein] = .01
    quiet(frames, 2)
    check("a vein comes back while you're upstairs", vein not in g.awakening.resting)
    put(14, 8)
    quiet(frames, 1)
    check("the door is up here", g.buildings.nearby() == "test_closet")
    key(pygame.K_e)
    check("in", g.current_level["name"] == "test_closet" and g.floors.now == 0 and g.floors.tell() is None)
    put(2, 2)
    key(pygame.K_e)
    check("and out, on the upper deck", g.current_level["name"] == "test_tower" and g.floors.now == 2 and g.floors.feet == 4 and
          g.player.rect.topleft == (14 * 32, 8 * 32), g.player.rect)


def test_the_3d_game_can_move_you():
    in_tower()
    quiet(g.floors.stand, 5.5, 8.5, 4)
    check("the floor follows the height", g.floors.now == 2)
    quiet(g.floors.stand, 1.5, 4.5, 2.3)
    check("on the stairs, the lower one", g.floors.now == 0 and 1.8 < g.floors.feet < 2.8, g.floors.feet)
    quiet(frames, 2)
    pygame.image.save(main.screen, str(pathlib.Path(SAVES) / "tower.png"))


def test_places_with_one_floor_are_as_they_were():
    in_tower()
    for place in ("psyche_township", "ceres_port", "ship_cabin"):
        go_to(place)
        check("no floors", not g.floors.here() and g.floors.tell() is None and g.floors.called() == "")
        quiet(frames, 2)
    quiet(g.save_system.quick_save)
    data = json.loads((pathlib.Path(SAVES) / "quicksave.json").read_text())
    check("nothing about floors in the save", data["floors"] == {"found": {}}, data["floors"])
