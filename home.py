# Asteroid Frontier RPG
# Home: the inside of the place you carved out. Put furniture where you like, and keep things in the locker.
#
# homestead.py is how you get it. Once it has power, the plot becomes a door (buildings.py) to this map:
# assets/maps/home.csv. The furniture is in assets/data/furniture.json, which also says where each piece is sold.
#
# A piece that's been put down is {"id", "x", "y", "flip", "facing"}: x and y are its top left tile. "facing" is which way
# its front looks: 0 is towards you, 90 right, 180 away and 270 left, as in the 3D game. Without it, it's 0.
# Whatever hangs on a wall always looks into the room.

import json
import math
import os
import pygame

import art
from gun_bench import GunBench
from map_system import Tile
from trade import HAND_OVER

# ---- Things to tune ----
PIECE_ROOM = 5             # How much of your ship's hold a piece of furniture takes up, beside your ore.
LOCKER_ORE = 1000          # How much ore fits in storage. There is no limit on items.
REACH = 48

HOME = "home"
TILE = 32
BARE_PATCH = (20, 8)       # The bare wall by the door, from the end of chapter three. Nothing can hang here yet.
BARE_PATCH_COLOR = (124, 118, 112)
DECORATE_KEY = pygame.K_b
STORE = "township_store"   # Sells every piece that doesn't say where it's "sold_at".
TURNS = (0, 270, 180, 90)  # R goes round these: clockwise, seen from above.
MOVES = {
    pygame.K_LEFT: (-1, 0), pygame.K_RIGHT: (1, 0), pygame.K_UP: (0, -1), pygame.K_DOWN: (0, 1),
    pygame.K_a: (-1, 0), pygame.K_d: (1, 0), pygame.K_w: (0, -1), pygame.K_s: (0, 1),
}


def turned(size, facing):
    """A piece's size in tiles, [across, down], once it's turned."""
    return [size[1], size[0]] if facing % 180 else list(size)


class Home:
    def __init__(self, game):
        self.game = game
        with open(os.path.join("assets", "data", "furniture.json"), encoding="utf-8") as file:
            data = json.load(file)
        self.pieces = {piece["id"]: piece for piece in data["pieces"]}
        self.at_first, self.words = data["at_first"], data["words"]
        self.solid = []            # Walls that stand where furniture is.
        self.bench = GunBench(game)
        self.load(None)

    def here(self):
        return self.game.current_level["name"] == HOME

    def say(self, words, **details):
        self.game.awakening.say(self.words[words].format(**details))

    # ---- The furniture in the room ----

    def arrive(self):
        """Called whenever a map has loaded."""
        self.mode = None
        self.solid = []
        if self.here():
            for tile in self.game.current_level["walls"]:
                if (tile.rect.x // TILE, tile.rect.y // TILE) == BARE_PATCH:
                    art.paint(self.game.current_level, tile, "wall_bare_patch", BARE_PATCH_COLOR)
            self.build_walls()
            if self.to_unload():
                self.say("unload")

    def build_walls(self):
        """Make solid furniture solid."""
        walls = self.game.current_level["walls"]
        walls.remove(*self.solid)
        self.solid = [Tile(pygame.Surface((TILE, TILE)), x * TILE, y * TILE, "furniture")
                      for placed in self.placed if self.pieces[placed["id"]]["solid"]
                      for x, y in self.footprint(placed)]
        walls.add(*self.solid)

    def footprint(self, placed):
        """The tiles a piece stands on."""
        width, height = self.size(placed)
        return [(placed["x"] + x, placed["y"] + y) for y in range(height) for x in range(width)]

    def size(self, placed):
        """How many tiles across and down it is, the way it's turned."""
        return turned(self.pieces[placed["id"]]["size"], placed.get("facing", 0))

    def to_draw(self):
        """Furniture for art.py: how far down it stands, where it goes, and its picture."""
        if not self.here():
            return []
        return [self.drawn(placed) for placed in self.placed]

    def drawn(self, placed):
        piece = self.pieces[placed["id"]]
        image = art.furniture(piece, placed["flip"], placed.get("facing", 0))
        bottom = (placed["y"] + self.size(placed)[1]) * TILE
        place = image.get_rect(bottomleft=(placed["x"] * TILE, bottom))
        return (0 if piece.get("flat") or piece["on"] == "wall" else bottom, place, image)

    # ---- Using it with E ----

    def nearby(self):
        """The closest piece that does something, or None."""
        if not self.here():
            return None
        here = self.game.player.rect.center
        best, best_distance = None, REACH
        for placed in self.placed:
            if self.pieces[placed["id"]].get("does"):
                distance = math.dist(here, (placed["x"] * TILE + 16, placed["y"] * TILE + 16))
                if distance < best_distance:
                    best, best_distance = placed, distance
        return best

    def at_bare_patch(self):
        spot = (BARE_PATCH[0] * TILE + 16, BARE_PATCH[1] * TILE + 16)
        return self.here() and math.dist(self.game.player.rect.center, spot) < 36

    def prompt(self):
        """What pressing E would do here."""
        placed = self.nearby()
        if placed:
            if self.pieces[placed["id"]]["does"] == "storage":
                return "Press E to open the locker"
            if self.pieces[placed["id"]]["does"] == "bench":
                return "Press E to work at the gun bench"
            return self.game.homestead.charge_prompt()
        if self.at_bare_patch():
            return "Press E to look at the wall"
        return ""

    def use(self):
        """E was pressed. Returns True if there was something here to use."""
        placed = self.nearby()
        if placed and self.pieces[placed["id"]]["does"] == "storage":
            self.mode, self.side, self.index = "storage", "carried", 0
        elif placed and self.pieces[placed["id"]]["does"] == "bench":
            self.mode = "bench"
            self.bench.open()
        elif placed:
            self.game.homestead.charge()
        elif self.at_bare_patch():
            self.say("bare_patch")
        else:
            return False
        return True

    # ---- Buying furniture ----

    def catalogue(self):
        """The furniture that's sold where you are, and who made it, ready for the shop screen."""
        here, trade = self.game.current_level["name"], self.game.trade

        def row(piece):
            return {"id": piece["id"], "name": piece["name"], "note": f"{piece['note']}. {self.words['made'][piece['made']]}", "price": piece["price"],
                    "owned": False, "home": True}
        hand_over, shipped = trade.rows(row)
        rows = [trade.on_shelf(row(piece)) for piece in self.pieces.values() if self.sold_at(piece["id"]) == here and not piece.get("salvage")]
        rows += [one if one.get("reparations") else trade.on_shelf(one) for one in shipped]
        return hand_over + [dict(one, can_afford=not one.get("sold_out") and self.game.player.credits >= one["price"]) for one in rows]

    def sold_at(self, piece):
        return self.pieces[piece].get("sold_at", STORE)

    def buy(self, keeper, row):
        """Returns what to tell the player. From the town you live in, it's carried round. From anywhere else, it's up to you and your ship."""
        if row["id"].startswith(HAND_OVER):
            return self.game.trade.hand_over(row["id"][len(HAND_OVER):])
        if row.get("sold_out"):
            return self.game.trade.words["none_left"]
        if not self.game.homestead.powered:
            return self.words["no_home"]
        near_home = self.game.body_of(self.game.current_level["name"]) == self.game.body_of(HOME)
        if not near_home and not self.ship_here():
            return self.words["no_ship"]
        if not near_home and not self.fits():
            return self.words["no_room"]
        if not row["can_afford"]:
            return f"That costs {row['price']} credits."
        self.game.player.credits -= row["price"]
        self.game.trade.sold(row)
        self.game.factions.award(f"buy:{keeper.id}")
        if not near_home:
            self.load_aboard(row["id"])
            return self.words["aboard"].format(name=row["name"])
        self.owned[row["id"]] = self.owned.get(row["id"], 0) + 1
        return self.words["delivered"].format(name=row["name"])

    # ---- Bringing it home: it's in your ship's hold until you take it out at the locker ----

    def ship_here(self):
        """Is your ship docked on the world you're on?"""
        game = self.game
        return game.awakening.ship_flies() and bool(game.docked_location) and \
            game.body_of(game.docked_location) == game.body_of(game.current_level["name"])

    def room(self):
        """How much of the hold your furniture takes up."""
        return PIECE_ROOM * sum(self.aboard.values())

    def fits(self):
        return self.game.cargo_used + PIECE_ROOM <= self.game.cargo_limit

    def to_unload(self):
        return self.ship_here() and bool(self.aboard or self.game.trade.hold)

    def load_aboard(self, piece):
        self.aboard[piece] = self.aboard.get(piece, 0) + 1

    # ---- Decorating: B, then move the ghost around ----

    def start_decorating(self):
        if not self.here():
            return False
        self.mode = "decorate"
        x, y = self.game.player.rect.center
        self.cursor = [x // TILE, y // TILE]
        self.flip, self.facing = False, 0
        self.choose()
        return True

    def choose(self, step=0):
        """Pick one of the pieces you have waiting."""
        waiting = list(self.owned)
        if not waiting:
            self.piece = None
        elif getattr(self, "piece", None) not in waiting:
            self.piece = waiting[0]
        else:
            self.piece = waiting[(waiting.index(self.piece) + step) % len(waiting)]

    def ghost(self):
        if not self.piece:
            return None
        return {"id": self.piece, "x": self.cursor[0], "y": self.cursor[1], "flip": self.flip,
                "facing": 0 if self.pieces[self.piece]["on"] == "wall" else self.facing}

    def letter(self, x, y):
        rows = self.game.current_level["layout"]
        return rows[y][x] if 0 <= y < len(rows) and 0 <= x < len(rows[y]) else "W"

    def is_floor(self, x, y):
        return self.letter(x, y) not in "WE"

    def problem(self, new):
        """Why this can't go here: one of the words in furniture.json. None if it can."""
        piece, spots = self.pieces[new["id"]], self.footprint(new)
        if piece["on"] == "wall":
            for x, y in spots:
                if self.letter(x, y) != "W" or not self.is_floor(x, y + 1) or (x, y) == BARE_PATCH:
                    return "not_here"
        elif not all(self.is_floor(x, y) for x, y in spots):
            return "not_here"
        for other in self.placed:
            same_layer = bool(self.pieces[other["id"]].get("flat")) == bool(piece.get("flat"))
            if same_layer and set(spots) & set(self.footprint(other)):
                return "not_here"
        if piece["solid"]:
            me = self.game.player.rect
            if any(me.colliderect((x * TILE, y * TILE, TILE, TILE)) for x, y in spots):
                return "blocks"
            if not self.can_walk_everywhere(set(spots)):
                return "blocks"
        return None

    def can_walk_everywhere(self, extra):
        """From the way out, every free tile can be reached, and so can every piece that does something."""
        blocked = extra | {spot for placed in self.placed if self.pieces[placed["id"]]["solid"]
                           for spot in self.footprint(placed)}
        rows = self.game.current_level["layout"]
        free = {(x, y) for y, row in enumerate(rows) for x in range(len(row))
                if self.is_floor(x, y) and (x, y) not in blocked}
        doorstep = {(x, y + 1) for y, row in enumerate(rows) for x, letter in enumerate(row) if letter == "E"}
        if not doorstep <= free:
            return False
        reached, queue = set(doorstep), list(doorstep)
        while queue:
            x, y = queue.pop()
            for step in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if step in free and step not in reached:
                    reached.add(step)
                    queue.append(step)
        useful = [spot for placed in self.placed if self.pieces[placed["id"]].get("does")
                  for spot in self.footprint(placed)]
        return reached == free and all(
            {(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)} & reached for x, y in useful)

    def piece_under_cursor(self):
        """The piece you'd pick up. Rugs last, since they're underneath."""
        under = [placed for placed in self.placed if tuple(self.cursor) in self.footprint(placed)]
        return min(under, key=lambda placed: bool(self.pieces[placed["id"]].get("flat")), default=None)

    def put_down(self):
        new = self.ghost()
        if not new:
            self.say("unload" if self.to_unload() else "nothing_to_place")
            return
        problem = self.problem(new)
        if problem:
            self.say(problem)
            return
        self.placed.append(new)
        self.owned[self.piece] -= 1
        if not self.owned[self.piece]:
            del self.owned[self.piece]
        self.build_walls()
        self.choose()
        self.game.shops.remember("decorated")

    def pick_up(self):
        placed = self.piece_under_cursor()
        if not placed:
            return
        lockers = [other for other in self.placed if self.pieces[other["id"]].get("does") == "storage"]
        if lockers == [placed] and (self.ore or self.items):
            self.say("not_empty")
            return
        self.placed.remove(placed)
        self.owned[placed["id"]] = self.owned.get(placed["id"], 0) + 1
        self.piece, self.flip, self.facing = placed["id"], placed["flip"], placed.get("facing", 0)
        self.cursor = [placed["x"], placed["y"]]
        self.build_walls()

    # ---- The locker ----

    def rows(self, side):
        """What's on one side of the locker screen: kind, id, name and how many."""
        if side == "carried":
            ore, items = self.game.collected_resources, {}
            for item in self.game.player.inventory.items:
                if item.id in self.game.shops.items:     # Anything else couldn't be put back
                    items[item.id] = items.get(item.id, 0) + item.quantity
        else:
            ore, items = self.ore, self.items
        pieces, goods = (self.aboard, self.game.trade.hold) if side == "carried" and self.ship_here() else ({}, {})   # Yours, and crates you picked up
        return [("piece", piece, self.pieces[piece]["name"], count) for piece, count in pieces.items()] + \
               [("goods", piece, self.pieces[piece]["name"], count) for piece, count in goods.items()] + \
               [("ore", ore_id, ore_id.title(), count) for ore_id, count in ore.items() if count > 0] + \
               [("item", item_id, self.game.shops.items[item_id]["name"], count) for item_id, count in items.items()]

    def move(self, everything):
        """Move one, or all, of the chosen thing to the other side."""
        rows = self.rows(self.side)
        if not rows:
            return
        kind, thing, name, count = rows[self.index]
        storing = self.side == "carried"
        wanted = count if everything else 1
        if kind == "ore":
            source, target = self.game.collected_resources, self.ore
            limit = LOCKER_ORE
            if not storing:
                source, target, limit = target, source, self.game.cargo_limit - self.room() - self.game.trade.room()
            moved = max(0, min(wanted, limit - sum(target.values())))
            if moved:
                target[thing] = target.get(thing, 0) + moved
                source[thing] -= moved
                if not source[thing]:
                    del source[thing]
        elif kind in ("piece", "goods"):         # Out of the ship, and ready to put down
            moved = wanted
            pile = self.aboard if kind == "piece" else self.game.trade.hold
            for _ in range(moved):
                self.game.trade.one_less(pile, thing)
            self.owned[thing] = self.owned.get(thing, 0) + moved
            self.say("unloaded", name=name)
        else:
            moved = 0
            while moved < wanted:
                if storing:
                    self.game.shops.take_item(thing)
                    self.items[thing] = self.items.get(thing, 0) + 1
                elif not self.game.player.inventory.add_item(self.game.shops.make_item(thing)):
                    break
                else:
                    self.items[thing] -= 1
                    if not self.items[thing]:
                        del self.items[thing]
                moved += 1
        if moved < wanted:
            self.game.awakening.say("The locker is full." if storing else "You can't carry any more.")
        self.index = min(self.index, max(0, len(self.rows(self.side)) - 1))

    # ---- Keys ----

    def key(self, key):
        """Called for every key while decorating, or at the locker or the gun bench."""
        if self.mode == "bench":
            if not self.bench.key(key):
                self.mode = None
        elif key in (pygame.K_ESCAPE, pygame.K_q) or (self.mode == "decorate" and key == DECORATE_KEY):
            self.mode = None
        elif self.mode == "decorate":
            if key in MOVES:
                x, y = self.cursor[0] + MOVES[key][0], self.cursor[1] + MOVES[key][1]
                rows = self.game.current_level["layout"]
                if 0 <= y < len(rows) and 0 <= x < len(rows[y]) and self.near_room(x, y):
                    self.cursor = [x, y]
            elif key == pygame.K_TAB:
                self.choose(1)
            elif key == pygame.K_r:
                self.facing = TURNS[(TURNS.index(self.facing) + 1) % len(TURNS)]
            elif key == pygame.K_f:
                self.flip = not self.flip
            elif key in (pygame.K_e, pygame.K_RETURN):
                self.put_down()
            elif key == pygame.K_x:
                self.pick_up()
        elif key == pygame.K_e:
            self.mode = None
        elif key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_TAB):
            self.side, self.index = "stored" if self.side == "carried" else "carried", 0
        elif key in (pygame.K_UP, pygame.K_DOWN):
            count = len(self.rows(self.side))
            if count:
                self.index = (self.index + (1 if key == pygame.K_DOWN else -1)) % count
        elif key == pygame.K_RETURN:
            self.move(everything=False)
        elif key == pygame.K_a:
            self.move(everything=True)

    def near_room(self, x, y):
        """The ghost stays in the room or on its walls."""
        return any(self.is_floor(x + dx, y + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1))

    # ---- Drawing ----

    def draw(self, screen):
        """On top of the room."""
        font = pygame.font.Font(None, 24)
        if self.mode == "decorate":
            self.draw_decorating(screen, font)
        elif self.mode == "storage":
            self.draw_storage(screen, font)
        elif self.mode == "bench":
            self.bench.draw(screen, font)

    def draw_decorating(self, screen, font):
        camera, ghost = self.game.camera, self.ghost()
        if ghost:
            _, place, image = self.drawn(ghost)
            faded = image.copy()
            faded.set_alpha(170)
            screen.blit(faded, camera.apply(place))
            color = (240, 90, 80) if self.problem(ghost) else (110, 230, 130)
            for x, y in self.footprint(ghost):
                pygame.draw.rect(screen, color, camera.apply(pygame.Rect(x * TILE, y * TILE, TILE, TILE)), 2)
        else:
            spot = pygame.Rect(self.cursor[0] * TILE, self.cursor[1] * TILE, TILE, TILE)
            pygame.draw.rect(screen, (255, 255, 255), camera.apply(spot), 2)

        width, height = screen.get_size()
        box = pygame.Rect(width // 2 - 390, height - 85, 780, 75)
        pygame.draw.rect(screen, (10, 14, 24), box)
        pygame.draw.rect(screen, (110, 170, 200), box, 2)
        name = f"{self.pieces[self.piece]['name']} ({self.owned[self.piece]} waiting)" if self.piece else "Nothing waiting"
        lines = ((name, (255, 220, 130)),
                 ("Arrows: Move | E: Put down | X: Pick up | R: Turn | F: Flip | Tab: Next | B: Done", (220, 235, 240)))
        for i, (text, color) in enumerate(lines):
            label = font.render(text, True, color)
            screen.blit(label, label.get_rect(center=(width // 2, box.y + 22 + i * 30)))

    def draw_storage(self, screen, font):
        width, height = screen.get_size()
        box = pygame.Rect(100, 90, width - 200, height - 240)
        pygame.draw.rect(screen, (10, 14, 24), box)
        pygame.draw.rect(screen, (110, 170, 200), box, 2)
        half = box.width // 2
        titles = {"carried": f"You're carrying (hold {self.game.cargo_used}/{self.game.cargo_limit})",
                  "stored": f"In the locker (ore {sum(self.ore.values())}/{LOCKER_ORE})"}
        fits = (box.height - 110) // 26
        for column, side in enumerate(("carried", "stored")):
            x, chosen = box.x + 20 + column * half, side == self.side
            screen.blit(font.render(titles[side], True, (255, 220, 130) if chosen else (150, 160, 170)), (x, box.y + 18))
            rows = self.rows(side)
            top = max(0, self.index - fits + 1) if chosen else 0
            for i, (_, _, name, count) in enumerate(rows[top:top + fits]):
                y = box.y + 52 + i * 26
                if chosen and top + i == self.index:
                    pygame.draw.rect(screen, (50, 70, 100), (x - 8, y - 4, half - 24, 25))
                screen.blit(font.render(name, True, (255, 255, 255)), (x, y))
                amount = font.render(str(count), True, (255, 255, 255))
                screen.blit(amount, (x + half - 50 - amount.get_width(), y))
            if not rows:
                screen.blit(font.render("Nothing", True, (110, 120, 130)), (x, box.y + 52))
        pygame.draw.line(screen, (60, 90, 110), (box.centerx, box.y + 12), (box.centerx, box.bottom - 45))
        keys = font.render("Left/Right: Side | Up/Down: Choose | Enter: Move 1 | A: Move all | E: Close", True, (150, 170, 180))
        screen.blit(keys, keys.get_rect(center=(box.centerx, box.bottom - 22)))

    # ---- Saving ----

    def save(self):
        return {"owned": self.owned, "aboard": self.aboard, "placed": self.placed, "ore": self.ore, "items": self.items, "bench": self.bench.save()}

    def load(self, data):
        """Older saves have no furniture: they start with a locker and a charging dock, like everybody."""
        data = data or {"placed": self.at_first}
        self.owned = {piece: count for piece, count in data.get("owned", {}).items() if piece in self.pieces}
        self.aboard = {piece: count for piece, count in data.get("aboard", {}).items() if piece in self.pieces}
        self.placed = [dict(placed) for placed in data.get("placed", []) if placed["id"] in self.pieces]
        for placed in self.placed:
            if placed.get("facing", 0) not in TURNS:
                placed["facing"] = 0
        self.ore = dict(data.get("ore", {}))
        self.items = {item: count for item, count in data.get("items", {}).items() if item in self.game.shops.items}
        self.bench.load(data.get("bench"))
        self.mode, self.piece, self.flip, self.facing = None, None, False, 0
