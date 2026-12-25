"""The Rusty Rocket's decks: the stairs, the balcony, the cabins, and the hatch nobody can open yet."""
from driver import *
import art

ROCKET = "rusty_rocket"
LOWER, BALCONY = 0, 1
CABINS = {"the first room": (7, 18), "the second": (11, 18), "the third": (15, 18), "the fourth": (19, 18),
          "Lark and Zach's": (25, 19)}


def put(across, down):
    g.player.rect.topleft = across * TILE, down * TILE
    g.player.x, g.player.y = g.player.rect.topleft


def walk(direction, count):
    held.add(direction)
    quiet(frames, count)
    held.clear()


def upstairs():
    working_ship(ROCKET)
    quiet(g.floors.go_to, BALCONY)


def solid():
    return {(wall.rect.x // TILE, wall.rect.y // TILE) for wall in g.current_level["walls"]}


def test_up_the_stairs_and_down():
    working_ship(ROCKET)
    check("you arrive on the lower deck", g.floors.now == LOWER and g.floors.called() == "Lower deck")
    put(26, 11)
    walk(pygame.K_UP, 300)
    check("up on the landing", g.floors.now == BALCONY and g.floors.feet == 4 and g.player.rect.centery < 5 * TILE,
          (g.floors.now, g.floors.feet, g.player.rect))
    walk(pygame.K_DOWN, 400)
    check("and down to the lounge", g.floors.now == LOWER and g.floors.feet < .01 and g.player.rect.centery > 11 * TILE,
          (g.floors.now, g.floors.feet, g.player.rect))


def test_the_rail():
    """You can look down on the stage, but not fall on it."""
    upstairs()
    put(20, 13)
    walk(pygame.K_UP, 90)
    check("you stop at the edge", g.floors.now == BALCONY and g.player.rect.centery >= 13 * TILE, g.player.rect)
    lark = next(person for person in g.floors.everybody() if person.name == "Lark")
    spot = lark.rect.centerx // TILE, lark.rect.centery // TILE
    check("the stage is under the opening", g.floors.stack.at(BALCONY, *spot) == "o", spot)
    check("nobody down there is in reach", not quiet(g.talk_to_someone, False) and not quiet(g.talk_across_counter))
    quiet(frames, 5)
    check("you hear Lark from up here", g.music.now and g.music.now["who"] == "lark", g.music.now)


def test_routes_are_two_wide():
    """Furniture and all, on both decks you can walk: from the airlock, and from the top of the stairs."""
    working_ship(ROCKET)
    for floor, start, goals in ((LOWER, (13, 24), [(26, 11), (24, 12), (12, 5), (28, 12), (6, 12), (18, 10)]),
                                (BALCONY, (25, 4), [*CABINS.values(), (6, 13), (20, 6), (29, 14)])):
        quiet(g.floors.go_to, floor)
        walls = solid()
        level = g.current_level["layout"]

        def is_open(x, y):
            return (x, y) not in walls and level[y][x] not in "o^<"
        # Where somebody two squares wide can stand: each is the top left of a 2 by 2 patch of open floor
        patches = {(x, y) for y in range(27) for x in range(35)
                   if all(is_open(x + a, y + b) for a in (0, 1) for b in (0, 1))}
        waiting = [patch for patch in patches if start in [(patch[0] + a, patch[1] + b) for a in (0, 1) for b in (0, 1)]]
        seen = set(waiting)
        while waiting:
            x, y = waiting.pop()
            for patch in {(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)} & patches - seen:
                seen.add(patch)
                waiting.append(patch)
        wide = {(x + a, y + b) for x, y in seen for a in (0, 1) for b in (0, 1)}
        for goal in goals:
            check(f"deck {floor}: {goal} is on a wide route", goal in wide)


def test_everything_is_in_its_place():
    working_ship(ROCKET)
    found = {}
    for floor in (LOWER, BALCONY):
        quiet(g.floors.go_to, floor)
        walls = solid()
        for person in g.npcs:
            spot = person.rect.centerx // TILE, person.rect.centery // TILE
            check(f"deck {floor}: {person.name} isn't in a wall", spot not in walls or person.name in ("Ruby", "Zach"), spot)
        for prop, *_ in g.props.placed:
            found.setdefault(prop["id"], []).append((floor, prop["x"], prop["y"]))
            picture = art.picture("furniture", prop["piece"]["id"]) if "piece" in prop else \
                art.picture("props", prop["id"]) or art.picture("props", prop["id"] + "_over")
            check(f"{prop['id']} has a picture", picture)
    check("six beds in the cabins", len(found["furniture:velvet_bed"]) == 5 and len(found["furniture:bed"]) == 1, found)
    check("the stage is downstairs", found["stage_round"][0][0] == LOWER)
    check("the hatch is upstairs", found["captains_hatch"] == [(BALCONY, 20, 5)], found["captains_hatch"])


def test_the_hatch_is_locked():
    working_ship(ROCKET)
    quiet(g.floors.go_to, BALCONY)
    check("the hatch is a wall", (20, 5) in solid())
    decks = {int(square.split(",")[0]) for square in g.floors.stack.reach()}
    check("you can walk on both decks", decks == {LOWER, BALCONY}, decks)


def test_mop_is_on_the_balcony():
    upstairs()
    check("only Mop is up here", [person.name for person in g.npcs] == ["Mop"], [person.name for person in g.npcs])
    mop = npc("Mop")
    put(mop.rect.x // TILE - 1, mop.rect.y // TILE)
    g.player.rect.x += TILE // 2
    check("you can talk", quiet(g.talk_to_someone, False) and g.dialogue_manager.current_npc is mop)
