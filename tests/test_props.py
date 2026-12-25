"""Props: big pictures on a map. Only their footprint changes where you walk, you go behind tall ones,
and their tops, the ceiling's edge and the backdrop are drawn in the right order."""
import json
import tempfile

from driver import *
import art
import props
from map_system import Tile
from test_chapter_four import settled

TOWN = "psyche_township"
# Rows are counted from the top of the main street (S), wherever it is on the map.
# The house is three tiles wide, three tall, standing on the street's middle row.
# Its bottom row is solid, the middle one is just picture. The bridge crosses the wall below the street.
HOUSE = {"id": "test_house", "x": 4, "y": 1, "footprint": ["...", "...", "###"]}
BRIDGE = {"id": "test_bridge", "x": 2, "y": 3, "footprint": ["_"], "flat": True}
OUTLINE = {"id": "test_sign", "x": 12, "y": 1, "size": [2, 3], "footprint": ["##"]}
LIGHTS = {"id": "test_lights", "x": 2, "y": 2, "footprint": ["....."]}


def picture(folder, name, size, color):
    image = pygame.Surface(size, pygame.SRCALPHA)
    image.fill(color)
    os.makedirs(os.path.join(art.ART, folder), exist_ok=True)
    pygame.image.save(image, os.path.join(art.ART, folder, name + ".png"))


class Recording:
    """A screen that remembers what was drawn on it, in order."""
    def __init__(self):
        self.drawn = []

    def blit(self, image, place, *more):
        self.drawn.append((image, pygame.Rect(place, image.get_size()) if len(place) == 2 else pygame.Rect(place)))

    def fill(self, *anything):
        pass

    def get_rect(self):
        return main.screen.get_rect()

    def get_width(self):
        return main.SCREEN_WIDTH

    def get_height(self):
        return main.SCREEN_HEIGHT


def order(screen, image):
    return [index for index, (drawn, _) in enumerate(screen.drawn) if drawn is image]


def test_props():
    real_art, real_maps = art.ART, props.MAPS
    folder = tempfile.mkdtemp(prefix="asteroid_frontier_props_")
    art.ART, props.MAPS = os.path.join(folder, "art"), folder
    art._pictures.clear()
    try:
        picture("props", "test_house", (96, 144), (200, 60, 60, 255))     # 4.5 tiles tall: not a multiple of 32
        picture("props", "test_house_over", (96, 64), (60, 200, 60, 255))
        picture("props", "test_bridge", (32, 32), (60, 60, 200, 255))
        picture("props", "test_lights_over", (160, 96), (250, 230, 120, 255))
        picture("tiles/" + TOWN, "overhang", (64, 12), (10, 10, 10, 255))
        picture("backdrops", TOWN, (64, 64), (5, 5, 40, 255))
        settled()
        S = main_street()
        placed_props = [dict(prop, y=prop["y"] + S) for prop in (HOUSE, BRIDGE, OUTLINE, LIGHTS)]
        with open(os.path.join(folder, TOWN + "_props.json"), "w") as file:
            json.dump({"backdrop": {"speed": .25}, "props": placed_props}, file)
        quiet(g.load_location, TOWN)
        top_up()

        solid = {(wall.rect.x // TILE, wall.rect.y // TILE) for wall in g.current_level["walls"]}
        check("the footprint's solid row blocks", {(4, S + 1), (5, S + 1), (6, S + 1)} <= solid)
        check("the rest of the picture doesn't", not {(4, S), (5, S), (5, S - 1)} & solid)
        check("a walkable footprint opens a wall", (2, S + 3) not in solid)
        check("the neighbours know about it", (5, S + 1) in g.residents.walls and (2, S + 3) not in g.residents.walls)

        placed = {prop["id"]: (line, place, image) for prop, line, place, image, _ in g.props.placed}
        _, place, house = placed["test_house"]
        check("it stands on its tile", place.bottomleft == (4 * TILE, (S + 2) * TILE) and place.height == 144)
        check("a flat prop is under everybody", placed["test_bridge"][0] == 0)
        _, place, sign = placed["test_sign"]
        check("no picture yet: an outline of its size", place.size == (2 * TILE, 3 * TILE))
        check("a shadow under the house, the sign and the charging kiosk, not the bridge", len(g.props.shadows()) == 3)
        lights = [entry for entry in g.props.placed if entry[0]["id"] == "test_lights"][0]
        check("only an _over picture: no box under the people", lights[3] is None and
              len(g.props.to_draw()) == 4 and lights[4][1].get_width() == 160)
        check("and it blocks nothing", (3, S + 2) not in solid)
        check("the ceiling has an edge", g.props.overhangs and all(
            (place.x // TILE, place.y // TILE - 1) in solid for place, _ in g.props.overhangs))

        def draw(x, y):
            g.player.rect.topleft = (x * TILE, y * TILE)
            screen = Recording()
            g.props.draw_backdrop(screen, g.camera)
            g.people_artist.draw(screen, g.camera, g.player, [], g.props.to_draw(), g.props.drawn_over(),
                                 g.props.shadows())
            me = [i for i, (image, place) in enumerate(screen.drawn) if place == g.camera.apply(
                image.get_rect(midbottom=g.player.rect.midbottom))]
            return screen, me[0]

        g.camera.update(g.player)
        screen, me = draw(5, S)
        top = [over for over in g.props.drawn_over() if over[1].get_height() == 64][0][1]
        check("behind the house, it hides you", order(screen, house)[0] > me)
        check("its top is over you", order(screen, top)[0] > me)
        check("the backdrop comes first", screen.drawn[0][0] is g.props.backdrop[0])
        screen, me = draw(5, S + 2)
        check("in front of the house, you hide it", order(screen, house)[0] < me)
        check("shadows go under everything", order(screen, art.shadow(22, 8))[0] < order(screen, house)[0])

        void = Tile(pygame.Surface((TILE, TILE)), 0, 0, "void")
        g.current_level["walls"].add(void)
        g.props.find_backdrop(g.current_level, {"speed": .25})
        check("void shows the backdrop", void.image.get_at((5, 5))[3] == 0)

        os.remove(os.path.join(folder, TOWN + "_props.json"))
        quiet(g.load_location, TOWN)
        check("no list, no props but the charging kiosk", [prop["id"] for prop, *_ in g.props.placed] == [props.KIOSK] and g.props.backdrop is None)
        check("and nothing blocks the street", (5, S + 1) not in
              {(wall.rect.x // TILE, wall.rect.y // TILE) for wall in g.current_level["walls"]})
        quiet(frames, 3)
    finally:
        art.ART, props.MAPS = real_art, real_maps
        art._pictures.clear()
        shutil.rmtree(folder, ignore_errors=True)


def test_sky_layers():
    """In space, the far sky moves least, and each layer of stars moves faster than the one behind it."""
    working_ship()
    launch()
    import space_travel
    speeds = [space_travel.FAR_SPEED] + [speed for speed, _ in space_travel.STAR_LAYERS]
    check("far to near, slow to fast", speeds == sorted(speeds) and len(speeds) == 3 and speeds[-1] < 1)
    quiet(frames, 2)
    check("the sky is made once and kept", g.space_travel.sky is not None)
    sky = g.space_travel.sky
    quiet(frames, 2)
    check("and not made again", g.space_travel.sky is sky)
