"""Plays the game without a window, by pressing keys. Every test file uses this.

Saves go to a temporary folder that is deleted afterwards, never to the real saves folder.
Time is simulated: each frame is 1/60 of a second, however fast the computer is.
"""
import atexit
import contextlib
import io
import math
import os
import pathlib
import shutil
import sys
import tempfile
from collections import deque

REPO = pathlib.Path(__file__).resolve().parent.parent
os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"
os.chdir(str(REPO))
sys.path.insert(0, str(REPO))

import pygame
import AsteroidFroniter_MainGame as main
from residents import DAY_SECONDS as DAY
import save_system

S = main.GameState
TILE = 32

# ---- Saves go somewhere else ----
SAVES = tempfile.mkdtemp(prefix="asteroid_frontier_tests_")
atexit.register(shutil.rmtree, SAVES, ignore_errors=True)
for fixture in (REPO / "tests" / "fixtures").glob("*.json"):
    shutil.copy(str(fixture), SAVES)


def _temporary_saves(self, game):
    self.game = game
    self.save_folder = SAVES


save_system.SaveSystem.__init__ = _temporary_saves

# ---- Keys and time ----
held = set()


class _Keys:
    def __getitem__(self, key):
        return key in held


_clock = [100000.0]
pygame.key.get_pressed = lambda: _Keys()
pygame.time.get_ticks = lambda: int(_clock[0])
pygame.time.delay = lambda ms: None       # The laser's flash pauses the real game


class _Game:
    """Stands for whichever game is running now, so tests can just say g."""
    def __getattr__(self, name):
        return getattr(_current[0], name)

    def __setattr__(self, name, value):
        setattr(_current[0], name, value)


_current = [None]
g = _Game()
checks = [0]


def check(what, ok, info=""):
    """Count it, or stop this test and say what went wrong."""
    assert ok, f"{what} {info}"
    checks[0] += 1


def quiet(action, *args):
    """The game prints a lot."""
    with contextlib.redirect_stdout(io.StringIO()):
        return action(*args)


def frames(count=1):
    for _ in range(count):
        g.handle_events()
        g.update(1 / 60)
        g.draw()
        _clock[0] += 1000 / 60


def seconds(count, dt=1 / 60):
    """Let time pass without drawing it."""
    for _ in range(round(count / dt)):
        g.handle_events()
        g.update(dt)
        _clock[0] += dt * 1000


def key(k, wait=1):
    held.add(k)
    letter = chr(k) if 32 <= k < 127 else ""
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=k, unicode=letter, mod=0))
    quiet(frames, 1)
    held.discard(k)
    quiet(frames, wait)


# ---- Starting points ----

def new_game():
    """A new game, past the main menu, with the first page of story on screen."""
    held.clear()
    pygame.event.clear()
    _current[0] = quiet(main.AsteroidFrontier)
    quiet(frames, 2)
    key(pygame.K_RETURN)


def read():
    """Turn every page of story. Returns how many there were."""
    pages = 0
    while g.awakening.story:
        key(pygame.K_e)
        pages += 1
    return pages


def top_up():
    """Full battery, nothing left to read."""
    g.awakening.battery = 100
    g.awakening.story = []


def go_to(place):
    quiet(g.load_location, place)
    top_up()


def working_ship(place="psyche_township"):
    """Chapter one is over."""
    new_game()
    read()
    g.awakening.fixed = ["hull", "power", "helm"]
    g.awakening.has_nav_core = True
    go_to(place)


def chapter_three(want="want_home"):
    """Chapter two is over too, and you have no money."""
    working_ship()
    flags().update({flag: True for flag in ("leo_looked", "stella_sent_you", "cv_took_the_case", "ruby_asked", want)})
    g.player.credits = 0


def flags():
    return g.dialogue_manager.game_flags


def load(filename):
    return quiet(g.save_system.load_game, filename)


# ---- Walking ----

def tiles(kind):
    return [tile for tile in g.current_level["objects"] if getattr(tile, "tile_type", None) == kind]


def at_hour(hour):
    """Wind the clock on to this hour of the township's day (0 to 24), and put everybody where they'd be."""
    now = g.residents.now()
    g.nav.clock += (hour - now) % 24 * DAY / 24
    g.residents.settle()


def marker(letter):
    """Every tile with this letter on the current map, as (across, down). Tests use these, not fixed numbers,
    so a map can be redrawn without changing them."""
    return sorted(g.current_level["markers"].get(letter, []))


def main_street():
    """The top row of the township's main street: the first row that's mostly metal walkway."""
    return next(y for y, row in enumerate(g.current_level["layout"]) if row.count("F") > len(row) // 2)


def open_sides(x, y):
    """The tiles beside this one that you can stand on now, as pixel centres. The street side comes first."""
    walls = {(wall.rect.x // TILE, wall.rect.y // TILE) for wall in g.current_level["walls"]}
    plot = set(marker("K") + marker("L") + marker("O"))
    sides = [(x + dx, y + dy) for dx, dy in ((0, -1), (1, 0), (-1, 0), (0, 1))]
    sides = sorted((side for side in sides if side not in walls), key=lambda side: side in plot)
    return [(sx * TILE + 16, sy * TILE + 16) for sx, sy in sides]


def door_step():
    """The middle of the tile just in front of your home's door, in the street, whichever way it faces."""
    return open_sides(*marker("L")[0])[0]


def walk_to(target, near=44):
    """Find a way around the walls, then hold real movement keys. Returns False if stuck."""
    return quiet(_walk_to, target, near)


def _walk_to(target, near):
    walls = {(wall.rect.x // TILE, wall.rect.y // TILE) for wall in g.current_level["walls"]}
    width, height = g.current_level["width"] // TILE, g.current_level["height"] // TILE
    me = g.player.rect
    start, goal = (me.centerx // TILE, me.centery // TILE), (target[0] // TILE, target[1] // TILE)
    walls -= {goal} & set(marker("Z"))     # A kiosk is solid: walk at it, and stop beside it
    came_from, queue = {start: None}, deque([start])
    while queue:
        spot = queue.popleft()
        if spot == goal:
            break
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            step = (spot[0] + dx, spot[1] + dy)
            if step not in came_from and step not in walls and 0 <= step[0] < width and 0 <= step[1] < height:
                came_from[step] = spot
                queue.append(step)
    if goal not in came_from:
        return False
    path, spot = [], goal
    while spot:
        path.append(spot)
        spot = came_from[spot]
    for x, y in reversed(path):
        x, y = x * TILE + TILE // 2, y * TILE + TILE // 2
        for _ in range(60):
            if math.dist(me.center, target) < near:
                held.clear()
                frames(1)
                return True
            dx, dy = x - me.centerx, y - me.centery
            if abs(dx) < 5 and abs(dy) < 5:
                me.center = (x, y)
                break
            held.clear()
            if abs(dx) >= 5:
                held.add(pygame.K_RIGHT if dx > 0 else pygame.K_LEFT)
            if abs(dy) >= 5:
                held.add(pygame.K_DOWN if dy > 0 else pygame.K_UP)
            frames(1)
            if g.awakening.story:
                held.clear()
                return False
        else:
            held.clear()
            return False
    held.clear()
    frames(1)
    return math.dist(me.center, target) < 60


def go(kind):
    """Walk to the nearest tile of this kind."""
    nearest = min(tiles(kind), key=lambda tile: math.dist(tile.rect.center, g.player.rect.center))
    return walk_to(nearest.rect.center)


def leave(place):
    """Walk to the exit and choose where to go. Returns whether you reached it, and the choices."""
    g.travel_options = []
    reached = go("exit")
    key(pygame.K_e)
    options = list(g.travel_options)
    if place in options:
        key(pygame.K_1 + options.index(place))
    else:
        g.game_state = S.OVERWORLD
    return reached, options


# ---- People ----

def npc(name):
    return [person for person in g.npcs if person.name == name][0]


def talk(name):
    """Walk up and press E."""
    reached = walk_to(npc(name).rect.center, 20)
    key(pygame.K_e)
    return reached and g.game_state == S.DIALOGUE


def answer_all(pick):
    """Answer until the talk ends. pick(node) gives the answer's index. The box must fit the screen."""
    talks = g.dialogue_manager
    count = 0
    while talks.is_dialogue_active():
        node = talks.active_dialogue
        width = talks.screen_width - 100
        check("the box fits the screen", talks._box_height(node, width) <= 768 - 60 and len(node.responses) <= 9, node.text)
        for text, _ in node.responses:
            check("the answer fits the box", talks.font.size("9. " + text)[0] <= width - 40, text)
        key(pygame.K_1 + pick(node), 0)
        count += 1
        check("the talk ends", count <= 30)
    quiet(frames, 2)


def first(node):
    return 0


def last(node):
    return len(node.responses) - 1


def sell(ore):
    """Sell all of one ore, standing beside a merchant."""
    key(pygame.K_t)
    while g.merchant_system.selected_tab != "resources":
        key(pygame.K_TAB)
    names = [item["id"] for item in g.merchant_system.get_visible_items(g)]
    for _ in range(names.index(ore)):
        key(pygame.K_DOWN)
    key(pygame.K_RETURN)
    key(pygame.K_ESCAPE)


def buy(upgrade_id):
    """Buy an upgrade with the shop's own keys, standing beside a merchant. Returns the credits spent."""
    before = g.player.credits
    key(pygame.K_t)
    check("the shop opens", g.game_state == S.MERCHANT)
    names = [item["upgrade"].id for item in g.merchant_system.get_upgrades(g)]
    for _ in range(9):
        key(pygame.K_UP, 0)
    for _ in range(names.index(upgrade_id)):
        key(pygame.K_DOWN, 0)
    key(pygame.K_RETURN)
    key(pygame.K_ESCAPE)
    return before - g.player.credits


# ---- Flying ----

def ship():
    return g.space_travel.ship_pos


def launch():
    quiet(g.enter_ship_cabin)
    quiet(g.enter_space)


def steer(x, y, slack):
    """Hold the key that turns the ship this way. Returns how far off it is, in degrees and distance."""
    want = math.degrees(math.atan2(x - ship()[0], -(y - ship()[1])))
    off = (want - g.space_travel.ship_angle + 180) % 360 - 180
    held.clear()
    if abs(off) > slack:
        held.add(pygame.K_RIGHT if off > 0 else pygame.K_LEFT)
    return off, math.dist((x, y), ship())


def fly_to(place, limit=90):
    """Follow the destination arrow, using only the keys. Returns the seconds it took, or None."""
    for frame in range(limit * 60):
        if g.space_travel.near_location == place:
            held.clear()
            return frame / 60
        steer(*g.nav.space_position(place), 4)
        held.add(pygame.K_UP)
        quiet(frames, 1)
    held.clear()
    return None
