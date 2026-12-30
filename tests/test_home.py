"""Home from the inside: the door, furniture, the locker, and pictures for everything."""
import json
import os

from driver import *
import art
from home import turned
from test_chapter_four import go_out, settled, shop

SIZE = 32


def at_home():
    settled()
    quiet(g.load_location, "home")
    top_up()


def stand(x, y):
    g.player.rect.topleft = (x * SIZE, y * SIZE)


def point_at(x, y):
    """Move the ghost with the arrow keys."""
    for now, goal, back, on in ((0, x, pygame.K_LEFT, pygame.K_RIGHT), (1, y, pygame.K_UP, pygame.K_DOWN)):
        for _ in range(40):
            if g.home.cursor[now] == goal:
                break
            key(on if g.home.cursor[now] < goal else back, 0)
    return g.home.cursor == [x, y]


def placed(piece):
    return [(p["x"], p["y"]) for p in g.home.placed if p["id"] == piece]


def solid(x, y):
    return any(wall.rect.topleft == (x * SIZE, y * SIZE) for wall in g.current_level["walls"])


def test_the_door():
    new_game()
    load("finished_chapter_three.json")
    top_up()
    check("an old save gets a front door", len(tiles("a")) == 10 and solid(*marker("L")[0]) and solid(*marker("K")[0]))
    check("walk to it", walk_to(door_step(), 10) and "your home" in g.buildings.prompt())
    key(pygame.K_e)
    check("inside", g.current_level["name"] == "home")
    check("with a locker and a dock", placed("locker") == [(13, 9)] and placed("charging_dock") == [(22, 9)])
    stand(20, 9)
    key(pygame.K_e)
    check("the bare patch is still there", "picture frame" in g.awakening.notice)
    check("and out again", go_out() and g.buildings.nearby() == "home")


def test_buying_and_placing():
    settled()
    quiet(g.load_location, "township_store")
    top_up()
    walk_to(npc("Lars").rect.center, 20)
    g.player.credits = 1000
    key(pygame.K_t)
    key(pygame.K_TAB)
    check("the furniture page", g.merchant_system.selected_tab == "furniture")
    for piece in ("table", "rug", "wall_frame"):
        shop(piece)
    key(pygame.K_ESCAPE)
    check("delivered", g.home.owned == {"table": 1, "rug": 1, "wall_frame": 1} and g.player.credits == 820)
    key(pygame.K_b)
    check("B only works at home", not g.home.mode)

    quiet(g.load_location, "home")
    top_up()
    key(pygame.K_b)
    check("decorating", g.home.mode == "decorate" and g.home.piece == "table")
    spot = g.player.rect.topleft
    check("the ghost moves", point_at(17, 9))
    check("and you don't", g.player.rect.topleft == spot)
    key(pygame.K_e)
    check("not in front of the door", not placed("table"))
    point_at(15, 12)
    key(pygame.K_f)
    key(pygame.K_e)
    check("the table is down, and solid", placed("table") == [(15, 12)] and solid(15, 12) and solid(16, 12)
          and g.home.placed[-1]["flip"])
    check("next piece", g.home.piece == "rug")
    point_at(14, 12)
    key(pygame.K_e)
    check("a rug goes under the table, and isn't solid", placed("rug") == [(14, 12)] and not solid(14, 12))
    point_at(14, 12)
    key(pygame.K_e)
    check("a frame doesn't go on the floor", not placed("wall_frame"))
    point_at(20, 8)
    key(pygame.K_e)
    check("nor on the bare patch", not placed("wall_frame"))
    point_at(15, 8)
    key(pygame.K_e)
    check("it hangs on the wall", placed("wall_frame") == [(15, 8)] and not g.home.owned)
    point_at(15, 12)
    key(pygame.K_x)
    check("the table comes up before the rug", g.home.piece == "table" and placed("rug") and not solid(15, 12))
    key(pygame.K_ESCAPE)
    check("done", not g.home.mode and g.quest_log.step_done("decorated"))

    quiet(g.save_system.save_game, "furnished")
    before = json.dumps(g.home.save())
    new_game()
    check("a new game has its own furniture", not placed("rug"))
    load("furnished.json")
    check("furniture is saved", json.dumps(g.home.save()) == before and g.current_level["name"] == "home")


def test_turning():
    at_home()
    g.home.owned = {"table": 1, "wall_frame": 1, "chair": 1}
    key(pygame.K_b)
    check("it starts with its front to you", g.home.ghost()["facing"] == 0)
    point_at(16, 11)
    key(pygame.K_r)
    check("a table turned is one across and two down", g.home.ghost()["facing"] == 270
          and g.home.footprint(g.home.ghost()) == [(16, 11), (16, 12)])
    key(pygame.K_e)
    check("down it goes, solid where it stands", placed("table") == [(16, 11)] and solid(16, 11) and solid(16, 12) and not solid(17, 11))
    _, place, image = next(drawn for drawn, one in zip(g.home.to_draw(), g.home.placed) if one["id"] == "table")
    check("its picture stands on those tiles", place.width == SIZE and place.bottomleft == (16 * SIZE, 13 * SIZE))
    check("the next piece can be turned too", g.home.piece == "wall_frame" and g.home.ghost()["facing"] == 0)
    key(pygame.K_TAB)
    looks = set()
    for _ in range(4):
        looks.add(g.home.ghost()["facing"])
        key(pygame.K_r)
    check("four ways round, and back", looks == {0, 90, 180, 270} and g.home.ghost()["facing"] == 270)
    point_at(16, 12)
    key(pygame.K_x)
    check("picked up from its other tile, and it stays turned", g.home.piece == "table" and g.home.ghost()["facing"] == 270
          and g.home.cursor == [16, 11] and not solid(16, 12))
    key(pygame.K_e)
    key(pygame.K_b)
    quiet(g.save_system.save_game, "turned")
    new_game()
    load("turned.json")
    check("saved the way it stood", g.home.placed[-1]["facing"] == 270)

    piece = g.home.pieces["bed"]
    left, right = art.furniture(piece, False, 270), art.furniture(piece, False, 90)
    same = lambda one, two: pygame.image.tostring(one, "RGBA") == pygame.image.tostring(two, "RGBA")
    check("each side has its own picture", not same(left, right))
    check("flipped, you see the other side, mirrored", same(art.furniture(piece, True, 90), pygame.transform.flip(left, True, False)))
    g.home.load({"placed": [{"id": "table", "x": 15, "y": 12, "flip": False}, {"id": "chair", "x": 14, "y": 12, "flip": False, "facing": 45}]})
    check("an older save, and nonsense, stand with their front to you", g.home.size(g.home.placed[0]) == [2, 1] and g.home.placed[1]["facing"] == 0)


def test_you_cannot_wall_yourself_in():
    at_home()
    g.home.owned = {"shelf": 20, "lamp": 20}
    start = (17, 9)
    for y in range(9, 16):
        for x in range(11, 25):
            for piece, facing in (("shelf", 0), ("shelf", 90), ("lamp", 0)):
                new = {"id": piece, "x": x, "y": y, "flip": False, "facing": facing}
                if not g.home.problem(new):
                    g.home.placed.append(new)
                    g.home.build_walls()
    check("plenty fits", len(g.home.placed) > 10, len(g.home.placed))
    check("the way out, the locker and the dock still work", go("exit") and g.player.rect.topleft != (0, 0))
    for piece in ("locker", "charging_dock"):
        x, y = placed(piece)[0]
        beside = [(x + dx, y + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                  if g.home.is_floor(x + dx, y + dy) and not solid(x + dx, y + dy)]
        check(f"walk to the {piece}", beside and walk_to((beside[0][0] * SIZE + 16, beside[0][1] * SIZE + 16), 10), start)


def test_locker():
    at_home()
    g.collected_resources = {"iron": 30, "copper": 5}
    g.player.inventory.add_item(g.shops.make_item("drink_martian_ale", 3))
    stand(13, 10)
    check("the prompt", "locker" in g.awakening.prompt())
    key(pygame.K_e)
    check("open", g.home.mode == "storage")
    key(pygame.K_RETURN)
    check("one iron", g.home.ore == {"iron": 1} and g.collected_resources["iron"] == 29)
    key(pygame.K_a)
    check("all the iron", g.home.ore == {"iron": 30} and "iron" not in g.collected_resources)
    key(pygame.K_DOWN)
    key(pygame.K_a)
    check("and the ale", g.home.items == {"drink_martian_ale": 3} and not g.player.inventory.has_item("drink_martian_ale")
          and g.player.inventory.weight == 0, g.player.inventory.weight)
    key(pygame.K_ESCAPE)

    key(pygame.K_b)
    point_at(13, 9)
    key(pygame.K_x)
    check("a full locker stays put", placed("locker") and "Empty" in g.awakening.notice)
    key(pygame.K_b)

    quiet(g.save_system.save_game, "stored")
    new_game()
    check("a new game has an empty locker", not g.home.ore and not g.home.items)
    load("stored.json")
    top_up()
    check("storage is saved", g.home.ore == {"iron": 30} and g.home.items == {"drink_martian_ale": 3}
          and g.collected_resources == {"copper": 5})

    g.collected_resources = {"copper": 90}
    stand(13, 10)
    key(pygame.K_e)
    key(pygame.K_RIGHT)
    key(pygame.K_a)
    check("only what you can carry", g.collected_resources == {"copper": 90, "iron": 10} and g.home.ore == {"iron": 20}
          and "can't carry" in g.awakening.notice)
    key(pygame.K_DOWN)
    key(pygame.K_RETURN)
    check("one ale back", g.home.items == {"drink_martian_ale": 2} and g.player.inventory.has_item("drink_martian_ale"))
    key(pygame.K_e)
    check("closed", not g.home.mode)


def test_everybody_looks_different():
    settled()
    looks = [pygame.image.tostring(person.sheet or person.image, "RGBA") for person in g.npcs]
    check("in town", len(set(looks)) == len(looks) > 9, len(looks))
    walker = g.residents.walkers[0]
    check("no name until they've said it", walker.shown_name == "Neighbour")
    g.residents.conversation(walker)
    check("then you know", walker.shown_name == walker.name)
    dressed = [walker for walker in g.residents.walkers if hasattr(walker, "layers")]
    check("new clothes, body and hair each", len({tuple(w.layers) for w in dressed}) == len(dressed) >= 7)


def test_every_picture():
    """Every name in art.py, every piece of furniture and everybody has a picture, of a size that works."""
    settled()
    names = set(art.TILE_NAMES.values()) | set(art.ONLY_HERE.values()) | {
        "floor_carved", "wall_bare_patch", "vein_empty", "hull_fixed", "power_fixed", "helm_fixed"}
    for name in names:
        sheet = art.picture("tiles", name)
        check(f"tile {name}", sheet and sheet.get_width() % SIZE == 0 and sheet.get_height() % SIZE == 0)
    for piece in g.home.pieces.values():
        check(f"furniture {piece['id']} has a picture", art.picture("furniture", piece["id"]) or art.picture("props", piece["id"]))
        still = piece["on"] == "wall" or piece.get("flat") or piece.get("round")
        for facing in (0, 90, 180, 270):
            image, (wide, deep) = art.furniture(piece, False, facing), turned(piece["size"], facing)
            check(f"furniture {piece['id']} at {facing}", piece["on"] == "wall" or image.get_width() == wide * SIZE
                  and (image.get_height() >= deep * SIZE or facing == 0), image.get_size())
            check(f"furniture {piece['id']} is drawn from {facing}", not facing or still or art.picture("furniture", f"{piece['id']}_{facing}"))
    check("neighbours", all(walker.sheet for walker in g.residents.walkers))
    for place in ("psyche_township", "rusty_rocket", "township_store", "township_bar", "mining_office"):
        go_to(place)
        check(f"people in {place}", all(person.sheet for person in g.npcs))


def test_walking_pictures():
    """New_Droid faces the way they walk, and moves their feet."""
    settled()
    tall = g.player.sheet.get_height() // 4
    # Each start has open ground ahead, on and around the main street
    street = main_street() + 1
    for row, (button, x) in enumerate(((pygame.K_DOWN, 12), (pygame.K_LEFT, 20), (pygame.K_RIGHT, 10), (pygame.K_UP, 8))):
        g.player.rect.topleft = (x * SIZE, street * SIZE)
        quiet(frames, 1)
        held.add(button)
        seen = set()
        for _ in range(40):
            quiet(frames, 1)
            seen.add(g.people_artist.frame(g.player, pygame.time.get_ticks() / 1000).get_offset())
        held.clear()
        check(f"row {row + 1}, all four steps", {y // tall for _, y in list(seen)} >= {row} and
              len({x for x, y in seen if y // tall == row}) == 4, seen)
        quiet(frames, 30)
        check("still facing that way when standing",
              g.people_artist.frame(g.player, pygame.time.get_ticks() / 1000).get_offset()[1] == row * tall)


def test_tall_people():
    """However tall somebody's picture is, their feet are on their tile and their name is above their head."""
    settled()
    g.player.rect.center = npc("Mayor Gus").rect.move(0, 64).center
    quiet(frames, 1)     # The camera catches up with you
    drawn, names = [], []
    class Screen:
        def blit(self, image, place):
            if image.get_height() >= SIZE:     # People, not their shadows
                drawn.append((image.get_size(), pygame.Rect(place)))

        def get_rect(self):
            return main.screen.get_rect()
    artist = art.PeopleArtist()
    artist.draw_name = lambda screen, box, person: names.append((person, box))
    artist.draw(Screen(), g.camera, g.player, g.npcs)
    seen = [person for person in [g.player] + list(g.npcs) if g.camera.apply(
        pygame.Rect(0, 0, SIZE, 44).move(person.rect.x, person.rect.bottom - 44)).colliderect(main.screen.get_rect())]
    check("everybody on screen is drawn, nobody else", len(drawn) == len(seen) and len(seen) > 3, (len(drawn), len(seen)))
    for person in seen:
        feet = g.camera.apply(person).midbottom
        check("feet on their tile", any(place.midbottom == feet for _, place in drawn), person)
        check("still one tile to bump into", person.rect.width <= SIZE and person.rect.height <= SIZE, person.rect)
    check("Gus is named", "Mayor Gus" in [person.name for person, _ in names])
    for person, box in names:
        check("name above the head", box.height == person.sheet.get_height() // 4 and
              box.bottom == g.camera.apply(person).bottom, box)


def test_pictures():
    """Put a few in a temporary folder, and check the game uses them, and shapes for the rest."""
    real, art.ART = art.ART, os.path.join(SAVES, "art")
    art._pictures.clear()

    def make(path, size, *spots):
        image = pygame.Surface(size, pygame.SRCALPHA)
        for area, color in spots:
            image.fill(color, area)
        os.makedirs(os.path.dirname(os.path.join(art.ART, path)), exist_ok=True)
        pygame.image.save(image, os.path.join(art.ART, path + ".png"))

    try:
        red, green, blue = (200, 10, 10, 255), (10, 200, 10, 255), (10, 10, 200, 255)
        make("tiles/floor", (32, 32), ((0, 0, 32, 32), green))
        make("tiles/wall", (128, 128), ((0, 0, 128, 128), blue), ((3 * 32, 2 * 32, 32, 32), red))     # 11: rock on all sides but below
        make("tiles/chair", (32, 32), ((8, 8, 8, 8), red))
        make("tiles/home/floor", (32, 32), ((0, 0, 32, 32), blue))
        make("furniture/locker", (32, 48), ((0, 0, 32, 48), red))
        make("characters/leo", (128, 160), *[((0, row * 40, 128, 40), (row * 50, 0, 0, 255)) for row in range(4)])
        for layer in ("body_1", "clothes_driller", "hair_short"):
            make("residents/" + layer, (128, 128), ((0, 0, 4, 4), red))
        settled()
        by_spot = {(tile.rect.x // SIZE, tile.rect.y // SIZE): tile.image for tile in g.current_level["all_sprites"]}
        layout = g.current_level["layout"]

        def letter(x, y):
            return layout[y][x] if 0 <= y < len(layout) and 0 <= x < len(layout[y]) else "W"
        walls = [(x, y) for y, row in enumerate(layout) for x, here in enumerate(row) if here == "W"]
        front = [(x, y) for x, y in walls if letter(x, y + 1) == " " and "W" == letter(x - 1, y) == letter(x + 1, y) == letter(x, y - 1)]
        inside = [(x, y) for x, y in walls if all(letter(x + dx, y + dy) == "W" for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))]
        check("a wall with floor below it shows its front", by_spot[front[0]].get_at((5, 5)) == red, front[:1])
        check("a wall in rock doesn't", by_spot[inside[-1]].get_at((5, 5)) == blue)
        chair = [spot for spot, letter in ((spot, g.current_level["layout"][spot[1]][spot[0]]) for spot in by_spot
                                           if spot[0] < len(g.current_level["layout"][spot[1]])) if letter == "C"][0]
        check("a chair stands on the floor", by_spot[chair].get_at((10, 10)) == red
              and by_spot[chair].get_at((0, 0)) == green, chair)
        check("an entrance without a picture is still a shape", by_spot[marker("A")[-1]].get_at((5, 5))[:3] == (0, 150, 90))
        leo = npc("Leo")
        leo.rect.x -= 1
        g.people_artist.frame(leo, 1)
        leo.rect.x -= 3
        left = g.people_artist.frame(leo, 1.01)
        check("facing left is the second row", left.get_size() == (32, 40) and left.get_at((0, 0))[0] == 50)
        check("Gus is still a shape", npc("Mayor Gus").sheet is None)
        quiet(g.load_location, "home")
        top_up()
        check("a place can have its own tiles", g.current_level["all_sprites"].sprites()[0] and
              [t for t in g.current_level["all_sprites"] if t.look == "floor"][0].image.get_at((1, 1)) == blue)
        _, place, image = g.home.to_draw()[0]
        check("tall furniture stands on its tile", image.get_size() == (32, 48) and place.bottom == 10 * SIZE)
        quiet(frames, 3)
    finally:
        art.ART = real
        art._pictures.clear()
