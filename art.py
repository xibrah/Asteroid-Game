# Asteroid Frontier RPG
# Art: finds the picture for every tile, piece of furniture and person, and draws people.
#
# Pictures are PNG files in assets/art. ART_GUIDE.md lists every name and size.
# Any picture that's missing is drawn as a coloured shape instead, so they can be added one at a time.

import math
import os
import pygame

# ---- Things to tune ----
NAME_DISTANCE = 112        # You see somebody's name when you're this close.
STEP_SECONDS = .14         # How long each picture of a walk lasts.
IDLE_SECONDS = .6          # How long each picture lasts when standing still.

ART = os.path.join("assets", "art")
TILE = 32
FACINGS = ("down", "left", "right", "up")     # The rows of a character's picture.

# What each tile type on a map is called in assets/art/tiles.
TILE_NAMES = {
    "floor": "floor", "f": "floor_plate", "wall": "wall", "door": "door", "exit": "exit", "a": "entrance",
    "t": "table", "c": "chair", "b": "counter", "y": "bed", "s": "storage", "m": "machinery", "g": "glass",
    "p": "cell", "v": "window", "helm": "helm", "x": "exhibit", "r": "worker_robot",
    "i": "vein_iron", "u": "vein_copper", "n": "vein_titanium", "j": "hull_breach", "q": "power_coupling",
    "k": "claim_rock", "l": "claim_rock", "o": "power_meter", "heap": "scrap_heap",
    "crawlway": "floor", "passage": "floor",
}
# The same letter means something else in these places.
ONLY_HERE = {
    ("shipyard_station", "helm"): "hangar",
    ("ceres_port", "helm"): "hangar",
    ("ship_cabin", "b"): "bed",
}
WHOLE_TILE = ("floor", "floor_plate", "floor_carved", "wall", "wall_bare_patch", "claim_rock")     # No floor shows behind these

# For people without a picture: what sits on their head.
OUTLINE = (18, 18, 26)
SKIN = (226, 180, 146)
METAL = (170, 180, 195)
NEIGHBOUR_COLORS = [(236, 120, 84), (96, 190, 120), (120, 150, 240), (230, 200, 90), (200, 120, 210),
                    (90, 200, 210), (220, 220, 225), (150, 110, 80)]

_pictures = {}


def picture(*path):
    """A picture from assets/art, or None if it isn't there. Each file is only read once."""
    if path not in _pictures:
        filename = os.path.join(ART, *path) + ".png"
        found = pygame.image.load(filename) if os.path.exists(filename) else None
        if found and pygame.display.get_surface():
            found = found.convert_alpha()
        _pictures[path] = found
    return _pictures[path]


# ---- Tiles ----

def connections(level, x, y):
    """Which neighbours are the same kind of tile: up 1, right 2, down 4, left 8, added together."""
    rows = level["layout"]
    if y >= len(rows):
        return 15     # A plain room made without a map file
    same = 0
    for bit, dx, dy in ((1, 0, -1), (2, 1, 0), (4, 0, 1), (8, -1, 0)):
        row = rows[y + dy] if 0 <= y + dy < len(rows) else ""
        if not 0 <= x + dx < len(row) or row[x + dx] == rows[y][x]:     # The edge of the map counts as the same
            same += bit
    return same


def tile_picture(level, name, x, y):
    """The right part of a tile's picture for this spot, or None. A place can have its own version."""
    sheet = picture("tiles", level["name"], name) or picture("tiles", name)
    if not sheet:
        return None
    columns, rows = sheet.get_width() // TILE, sheet.get_height() // TILE
    if (columns, rows) == (4, 4):
        part = connections(level, x, y)
    else:
        part = (x * 7 + y * 13 + x * y) % (columns * rows)     # Looks random, but never changes
    return sheet.subsurface((part % columns * TILE, part // columns * TILE, TILE, TILE))


def floor_at(level, x, y):
    """The floor under a person or a thing: metal if it's standing in a metal part of the room."""
    rows = level["layout"]
    row = rows[y] if y < len(rows) else ""
    beside = [row[x + step] for step in (-1, 1) if 0 <= x + step < len(row) and row[x + step] in "F "]
    beside += [rows[y + step][x] for step in (-1, 1)
               if 0 <= y + step < len(rows) and x < len(rows[y + step]) and rows[y + step][x] in "F "]
    return "floor_plate" if beside.count("F") > beside.count(" ") else "floor"


def paint(level, tile, name, color=None):
    """Make a tile look like something. Without a picture for it, fill it with the colour."""
    tile.look = name
    x, y = tile.rect.x // TILE, tile.rect.y // TILE
    found = tile_picture(level, name, x, y)
    if not found:
        if color:
            tile.image.fill(color)
        return
    tile.image = found.copy()
    if name not in WHOLE_TILE:
        floor = tile_picture(level, floor_at(level, x, y), x, y)
        tile.image = floor.copy() if floor else pygame.Surface((TILE, TILE))
        if not floor:
            tile.image.fill((50, 50, 50))
        tile.image.blit(found, (0, 0))


def dress(level):
    """Called when a map has loaded: give every tile its picture."""
    for tile in level["all_sprites"]:
        kind = getattr(tile, "tile_type", None)
        name = ONLY_HERE.get((level["name"], kind)) or TILE_NAMES.get(kind)
        x, y = tile.rect.x // TILE, tile.rect.y // TILE
        if name == "floor" and y < len(level["layout"]) and level["layout"][y][x:x + 1] != " ":
            name = floor_at(level, x, y)     # Where somebody stands, or you start
        if kind == "z":
            name = floor_at(level, x, y)     # props.py stands a kiosk on it
        if name:
            paint(level, tile, name)


def text_on_strip(screen, label, place):
    """Words over the map, on a dark strip so they can be read over any picture."""
    strip = pygame.Surface(label.get_rect().inflate(12, 6).size, pygame.SRCALPHA)
    strip.fill((0, 0, 0, 150))
    screen.blit(strip, (place[0] - 6, place[1] - 3))
    screen.blit(label, place)


# ---- Furniture ----

def furniture(piece, flip=False, facing=0):
    """A piece's picture, with its front towards you (0), right (90), away (180) or left (270). It can be taller than
    the floor it stands on. The same thing out in the world is a prop, so that picture does as well."""
    width, height = piece["size"][0] * TILE, piece["size"][1] * TILE
    if flip and facing % 180:
        facing = 360 - facing     # A mirrored piece shows its left side where the other shows its right
    image = picture("furniture", piece["id"]) or picture("props", piece["id"])
    if facing and not piece.get("flat"):
        side = picture("furniture", f"{piece['id']}_{facing}")
        if side:
            image, facing = side, 0
    if not image:
        image = pygame.Surface((width, height), pygame.SRCALPHA)
        box = image.get_rect().inflate(-6, -6)
        light = [min(255, value + 45) for value in piece["color"]]
        if piece["shape"] == "round":
            pygame.draw.circle(image, OUTLINE, box.center, box.width // 2)
            pygame.draw.circle(image, piece["color"], box.center, box.width // 2 - 2)
            pygame.draw.circle(image, light, box.center, 5)
        elif piece["shape"] == "flat":
            pygame.draw.rect(image, piece["color"], box)
            pygame.draw.rect(image, light, box.inflate(-8, -8), 2)
        elif piece["shape"] == "frame":
            pygame.draw.rect(image, piece["color"], box, 4)
        else:
            pygame.draw.rect(image, OUTLINE, box, border_radius=3)
            pygame.draw.rect(image, piece["color"], box.inflate(-4, -4), border_radius=2)
            pygame.draw.line(image, light, (box.x + 4, box.y + 8), (box.right - 5, box.y + 8), 3)
    if facing and piece.get("flat") or facing % 180 and piece["size"][0] != piece["size"][1]:
        image = pygame.transform.rotate(image, facing)     # Seen from above, or there's no picture of its side
    return pygame.transform.flip(image, True, False) if flip else image


# ---- People ----

def shape(color, marker, human):
    """A person without a picture: a body in their colour, and something on their head that's only theirs."""
    image = pygame.Surface((TILE, TILE), pygame.SRCALPHA)
    body, head = pygame.Rect(7, 15, 18, 17), pygame.Rect(10, 5, 12, 12)
    pygame.draw.rect(image, OUTLINE, body.inflate(2, 2), border_radius=5)
    pygame.draw.rect(image, color, body, border_radius=4)
    if human:
        pygame.draw.circle(image, OUTLINE, head.center, 7)
        pygame.draw.circle(image, SKIN, head.center, 6)
    else:
        pygame.draw.rect(image, OUTLINE, head.inflate(2, 2))
        pygame.draw.rect(image, METAL, head)
    for x in (13, 18):
        pygame.draw.rect(image, OUTLINE if human else (90, 240, 220), (x, 10, 2, 3))

    dark = [value // 2 for value in color]
    if marker == "hard_hat":
        pygame.draw.rect(image, (245, 205, 70), (9, 3, 14, 5), border_top_left_radius=4, border_top_right_radius=4)
        pygame.draw.rect(image, (245, 205, 70), (7, 7, 18, 2))
    elif marker == "cap":
        pygame.draw.rect(image, dark, (10, 3, 12, 5))
        pygame.draw.rect(image, dark, (6, 7, 10, 2))
    elif marker == "top_hat":
        pygame.draw.rect(image, dark, (11, 0, 10, 7))
        pygame.draw.rect(image, dark, (7, 6, 18, 2))
    elif marker == "long_hair":
        pygame.draw.rect(image, dark, (8, 3, 16, 5), border_radius=3)
        pygame.draw.rect(image, dark, (7, 6, 4, 15))
        pygame.draw.rect(image, dark, (21, 6, 4, 15))
    elif marker == "bun":
        pygame.draw.circle(image, dark, (16, 3), 4)
        pygame.draw.rect(image, dark, (9, 4, 14, 4), border_radius=2)
    elif marker == "beard":
        pygame.draw.rect(image, dark, (10, 13, 12, 6), border_radius=3)
        pygame.draw.rect(image, dark, (10, 4, 12, 3))
    elif marker == "goggles":
        pygame.draw.rect(image, dark, (9, 3, 14, 4), border_radius=2)
        pygame.draw.rect(image, (120, 220, 255), (10, 9, 5, 5))
        pygame.draw.rect(image, (120, 220, 255), (17, 9, 5, 5))
    elif marker == "antenna":
        pygame.draw.line(image, METAL, (16, 5), (16, 1), 2)
        pygame.draw.circle(image, (240, 90, 80), (16, 1), 2)
    elif marker == "horns":
        pygame.draw.polygon(image, dark, [(9, 7), (5, 0), (13, 5)])
        pygame.draw.polygon(image, dark, [(22, 7), (26, 0), (18, 5)])
    elif marker == "apron":
        pygame.draw.rect(image, (235, 235, 225), (11, 19, 10, 12))
        pygame.draw.rect(image, dark, (9, 3, 14, 5), border_radius=3)
    elif marker == "scarf":
        pygame.draw.rect(image, (235, 80, 75), (8, 15, 16, 4))
        pygame.draw.rect(image, (235, 80, 75), (20, 17, 4, 9))
        pygame.draw.rect(image, dark, (10, 3, 12, 4), border_radius=2)
    return image


def sheet_for(person):
    """Their picture, built from layers for neighbours. None if any of it is missing."""
    if hasattr(person, "layers"):
        layers = [picture("residents", layer) for layer in person.layers]
        if not all(layers):
            return None
        sheet = layers[0].copy()
        for layer in layers[1:]:
            sheet.blit(layer, (0, 0))
        return sheet
    return picture("characters", getattr(person, "picture", None) or getattr(person, "id", ""))


def dress_person(person, color, marker, human):
    person.sheet = sheet_for(person)
    if not person.sheet:
        person.image = shape(color, marker, human)


def dress_player(player):
    """New_Droid. Until there's a full picture, the first drawing of them in assets/images is used."""
    player.sheet = picture("characters", "new_droid")
    first_drawing = os.path.join("assets", "images", "Player-idle.png")
    if not player.sheet and os.path.exists(first_drawing):
        player.sheet = pygame.image.load(first_drawing)


class PeopleArtist:
    """Draws everybody, with walking and names."""
    def __init__(self):
        self.seen = {}          # Person -> where they were, which way they face, when they last moved
        self.labels = {}

    def frame(self, person, now):
        """The part of their picture for what they're doing at this moment."""
        spot = person.rect.center
        before, facing, moved = self.seen.get(person, (spot, "down", -1))
        dx, dy = spot[0] - before[0], spot[1] - before[1]
        if dx or dy:
            facing = ("right" if dx > 0 else "left") if abs(dx) > abs(dy) else "down" if dy > 0 else "up"
            moved = now
        self.seen[person] = (spot, facing, moved)
        sheet = getattr(person, "sheet", None)
        if not sheet:
            return person.image
        singing = getattr(person, "singing", False) and picture("characters", person.id + "_singing")
        sheet = singing or sheet
        walking = 0 <= now - moved < .12
        if sheet.get_width() == sheet.get_height() and sheet.get_width() < TILE * 4:
            return sheet        # One picture, for everything
        width = sheet.get_width() // 4
        rows = 4 if sheet.get_height() >= width * 4 else 1
        row = FACINGS.index(facing) if rows == 4 else 0
        column = int(now / STEP_SECONDS) % 4 if walking else int(now / IDLE_SECONDS) % 4 if singing \
            else int(now / IDLE_SECONDS) % 2 * 2
        height = sheet.get_height() // rows
        return sheet.subsurface((column * width, row * height, width, height))

    def forget(self):
        """A new map: nobody has moved yet."""
        self.seen = {}

    def draw(self, screen, camera, player, people, furniture=(), over=(), shadows=()):
        """Everybody, and anything they can walk behind, from the back to the front.
        Shadows go under all of it, and 'over' (ceiling edges, rooftops) on top of all of it."""
        now = pygame.time.get_ticks() / 1000
        view = screen.get_rect()
        for spot in list(shadows) + [pygame.Rect(0, 0, 22, 8).move(person.rect.centerx - 11, person.rect.bottom - 5)
                                     for person in [player] + list(people)]:
            place = camera.apply(spot)
            if place.colliderect(view):
                screen.blit(shadow(place.width, place.height), place)
        things = list(furniture)
        heads = {}
        for person in [player] + list(people):
            image = self.frame(person, now)
            # Feet stay in the same place, however tall the picture is
            place = image.get_rect(midbottom=person.rect.midbottom)
            heads[person] = place
            things.append((person.rect.bottom, place, image))
        for bottom, place, image in sorted(things, key=lambda thing: thing[0]):
            place = camera.apply(place)
            if place.colliderect(view):
                screen.blit(image, place)
        for place, image in over:
            place = camera.apply(place)
            if place.colliderect(view):
                screen.blit(image, place)

        for person in people:
            if math.dist(person.rect.center, player.rect.center) < NAME_DISTANCE:
                self.draw_name(screen, camera.apply(heads[person]), person)

    def draw_name(self, screen, box, person):
        name = getattr(person, "shown_name", person.name)
        if name not in self.labels:
            text = pygame.font.Font(None, 20).render(name, True, (255, 255, 255))
            label = pygame.Surface((text.get_width() + 8, text.get_height() + 4), pygame.SRCALPHA)
            label.fill((0, 0, 0, 170))
            label.blit(text, (4, 2))
            self.labels[name] = label
        label = self.labels[name]
        screen.blit(label, label.get_rect(midbottom=(box.centerx, box.top - 3)))


_shadows = {}


def shadow(width, height):
    """A soft dark oval, made once for each size."""
    if (width, height) not in _shadows:
        image = pygame.Surface((width, height), pygame.SRCALPHA)
        for step in range(4):     # Darker towards the middle
            pygame.draw.ellipse(image, (0, 0, 0, 22), image.get_rect().inflate(-step * width // 5, -step * height // 5))
        _shadows[(width, height)] = image
    return _shadows[(width, height)]


def draw_portrait(screen, person, dialogue_box):
    """Who you're talking to, above the corner of the dialogue box. Skipped if a long answer list needs the room."""
    if dialogue_box.y < 130:
        return
    sheet = getattr(person, "sheet", None)
    face = person.image
    if sheet:
        width = min(sheet.get_width(), max(TILE, sheet.get_width() // 4))
        face = sheet.subsurface((0, 0, width, min(sheet.get_height(), width)))
    frame = pygame.Rect(dialogue_box.x, dialogue_box.y - 112, 112, 112)
    pygame.draw.rect(screen, (24, 26, 38), frame)
    screen.blit(pygame.transform.scale(face, (96, 96)), frame.move(8, 8))
    pygame.draw.rect(screen, (255, 255, 255), frame, 2)
