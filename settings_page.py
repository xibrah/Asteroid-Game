# Asteroid Frontier RPG
# The settings page, the last tab behind Q: save, load and quit. VR shows the same page on its own panel.
#
# page() says what's on it, and press() is told what you picked. draw() and key() are only for this game's own window.
# The words are in assets/data/settings_page.json.

import datetime
import json
import os

import pygame

import surface
from awakening import REPAIRS
from game_structure import GameState
from quest_log import wrap
from shops import SLEEP_SAVE

# ---- Things to tune ----
SLOTS = 3                     # Saves of your own. Nothing else ever writes over them.
LEFT = "The game you left"    # The one you were in before you last loaded

FILES = {"vr": "vr", "vr_safe": "vr", "vr_old": "vr_old", SLEEP_SAVE: "inn", "quicksave": "quicksave", LEFT: "left"}      # Save name -> its name in "names"
WHITE, GREY, DIM = (255, 255, 255), (170, 170, 185), (110, 110, 120)
GOLD, CHOSEN = (255, 220, 130), (70, 70, 100)
LINE, ROW = 24, 54


class SettingsPage:
    def __init__(self, game):
        self.game = game
        with open(os.path.join("assets", "data", "settings_page.json"), encoding="utf-8") as file:
            self.words = json.load(file)
        self.put_in = self.apply      # What loading does with a save, and where quitting goes. VR has its own
        self.leave = self.start_screen
        self.extras = lambda: {}      # What else goes into a save made here
        self.close()

    def say(self, words, **details):
        return self.words[words].format(**details)

    def close(self):
        """Back to the first page, with nothing asked. Whenever you turn to another tab, or shut the menu."""
        self.turn("first")

    def turn(self, view, asking=None, said=""):
        self.view, self.asking, self.said = view, asking, said       # asking: what Yes would do, such as "save:1"
        self.chosen = 0
        self.saves = self.read_saves()

    # ---- The saves ----

    def slot(self, number):
        return self.say("slot", number=number)

    def read(self, name):
        """What's in a save, or None if it's missing or damaged."""
        try:
            with open(os.path.join(self.game.save_system.save_folder, name + ".json"), encoding="utf-8") as file:
                data = json.load(file)
            return data if self.about(data) else None
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return None

    def read_saves(self):
        """Every save there is, the newest first: name -> (what it says, when). Damaged ones are last, and say None."""
        folder, found = self.game.save_system.save_folder, {}
        for file in os.listdir(folder) if os.path.isdir(folder) else []:
            name, kind = os.path.splitext(file)
            if kind == ".json" and not name.endswith("_body"):       # That's what you wear in VR
                data = self.read(name)
                found[name] = (self.about(data), self.moment(data)) if data else None
        long_ago = datetime.datetime.min
        return dict(sorted(found.items(), key=lambda one: one[1] and one[1][1] or long_ago, reverse=True))

    def where(self, data):
        """The name of the place a save was made in."""
        place = data["current_location"]["id"]
        names = {one["id"]: one.get("name") for one in self.game.locations_data}
        if place in ("ship_cabin", "ship_eva"):
            return self.words["ship"]
        if place in names or place == surface.NAME or os.path.exists(os.path.join("assets", "maps", place + ".csv")):
            return names.get(place) or place.replace("_", " ").title()
        raise ValueError("There's no such place")

    def about(self, data):
        return self.say("about", place=self.where(data), chapter=self.chapter(data), credits=int(data["player"].get("credits", 0)))

    def chapter(self, data):
        """As quest_log.py has it. The oldest saves are from before chapter one: their ship already flies."""
        awake, flags = data.get("awakening"), data.get("story_flags") or {}
        if (data.get("homestead") or {}).get("powered"):
            return 4
        if flags.get("ruby_asked"):
            return 3
        return 1 if awake and set(REPAIRS) - set(awake["fixed"]) else 2

    def moment(self, data):
        try:
            return datetime.datetime.fromisoformat(data["meta"]["timestamp"]).replace(tzinfo=None)
        except (KeyError, TypeError, ValueError):
            return datetime.datetime.min

    def when(self, moment):
        now, time = datetime.datetime.now(), f"{moment:%H:%M}"
        days = (now.date() - moment.date()).days
        if days in (0, 1):
            return self.say("yesterday" if days else "today", time=time)
        return self.say("another_day", time=time, day=f"{moment.day} {moment:%b}" + (f" {moment.year}" if moment.year != now.year else ""))

    def called(self, name):
        """A save's name. A night's rest is called after where you slept."""
        slept = self.read(name) if name == SLEEP_SAVE else None
        if slept:
            return self.where(slept)
        return self.words["names"][FILES[name]] if name in FILES else name

    def why_not(self):
        """Why you can't save now, or nothing."""
        game = self.game
        if game.awakening.story:
            return self.words["reading"]
        if game.game_state == GameState.DIALOGUE or game.dialogue_manager.is_dialogue_active():
            return self.words["talking"]
        if game.save_system.in_danger():
            return self.words["danger"]
        return ""

    # ---- What's on the page ----

    def page(self):
        """{ text, said, asking, rows: [{ act, text, note, off }] }. An answer to a question has the question in its act,
        so a late press can't answer another one."""
        rows, text = [], ""
        row = lambda act, text, note="", off=False: rows.append({"act": act, "text": text, "note": note, "off": bool(off)})
        if self.asking:
            what, _, name = self.asking.partition(":")
            text = self.question(what, name)
            row("no", self.words["no"])
            row(f"yes:{self.asking}", self.words[f"yes_{what}"])
        elif self.view == "save":
            text = self.words["which_slot"]
            for name in map(self.slot, range(1, SLOTS + 1)):
                row(f"save:{name}", name, self.note(name) if name in self.saves else self.words["empty"])
            row("back", self.words["back"])
        elif self.view == "load":
            text = self.words["which_save" if self.saves else "no_saves"]
            for name, saved in self.saves.items():
                row(f"load:{name}", self.called(name), self.note(name), off=not saved)
            row("back", self.words["back"])
        else:
            mine = [self.saves[name][1] for name in map(self.slot, range(1, SLOTS + 1)) if self.saves.get(name)]
            last = self.say("last_saved", when=self.when(max(mine))) if mine else self.words["never_saved"]
            row("save", self.words["save"], self.why_not() or last, off=self.why_not())
            row("load", self.words["load"])
            row("quit", self.words["quit"])
        return {"text": text, "said": self.said, "asking": self.asking or "", "rows": rows}

    def note(self, name):
        saved = self.saves.get(name)
        return f"{saved[0]}\n{self.when(saved[1])}" if saved else self.words["damaged"]

    def question(self, what, name):
        if what == "quit":
            return self.words["ask_quit"]
        saved = self.saves.get(name)
        if not saved:
            return self.say("ask_save_damaged", name=self.called(name))
        return self.say(f"ask_{what}", name=self.called(name), about=saved[0], when=self.when(saved[1]), left=self.called(LEFT))

    # ---- What you pick ----

    def press(self, act):
        """Nothing happens unless it's on the page now."""
        if not any(row["act"] == act and not row["off"] for row in self.page()["rows"]):
            return
        what, _, name = act.partition(":")
        if what == "yes":
            what, _, name = name.partition(":")
            {"save": self.save, "load": self.load, "quit": self.quit}[what](name)
        elif what == "no":
            self.turn(self.view)
        elif what == "back":
            self.close()
        elif act in ("save", "load"):
            self.turn(act)
        elif what == "save" and name not in self.saves:
            self.save(name)
        else:
            self.turn(self.view, asking=act)

    def write(self, name):
        return self.game.save_system.save_game(name, self.extras())

    def save(self, name):
        done = not self.why_not() and self.write(name)
        when = self.when(datetime.datetime.now())
        self.turn("first", said=self.say("saved", name=name, when=when) if done else self.words["not_saved"])

    def load(self, name):
        data = self.read(name)            # First, in case it's the one that's about to be written over
        if not data:
            self.turn("load", said=self.say("cannot_load", name=self.called(name)))
        elif not self.write(LEFT):
            self.turn("load", said=self.words["cannot_keep"])
        elif not self.put_in(data):
            self.turn("load", said=self.say("cannot_load", name=self.called(name)))
        else:                             # VR has put it in a new game by now
            self.done(self.say("loaded", name=self.called(name)))

    def come_back(self, words=""):
        """For when you die: into the newest save of this game that isn't damaged, or made in danger. Returns its name, or None if there's none,
        and then nothing has changed. The game you lose isn't kept."""
        began = self.game.save_system.began
        for name, saved in self.read_saves().items():
            data = self.read(name) if saved and name not in (LEFT, "vr_old") else None
            about = data.get("meta", {}) if data else {}
            if data and about.get("began") == began and not about.get("in_danger") and self.put_in(data):
                self.done(words or self.say("loaded", name=self.called(name)))
                return name
        return None

    def done(self, words):
        self.game.close_menu()
        self.game.awakening.say(words)

    def apply(self, data):
        """Load it into this game. If it goes wrong halfway, put back what was here. Returns whether it worked."""
        saves = self.game.save_system
        before = json.loads(json.dumps(saves.create_save_data()))
        if self.fits(data):
            return True
        self.fits(before)
        return False

    def fits(self, data):
        try:
            self.game.save_system.apply_save_data(data)
        except Exception as error:
            print(f"Error loading game: {error}")
            return False
        wanted = data["current_location"]["id"]
        return self.game.current_level["name"] == ("ship_cabin" if wanted == "ship_eva" else wanted)

    def quit(self, _=None):
        self.game.close_menu()
        self.leave()

    def start_screen(self):
        """Where Esc goes. In flight that's into the cabin first, with the ship where it is."""
        game = self.game
        if game.game_state == GameState.SPACE_TRAVEL:
            game.load_location(game.current_level["name"])
            game.in_space_mode = False
        game.game_state = GameState.MAIN_MENU

    # ---- This game's own window ----

    def key(self, key):
        """Returns True if the key was used."""
        rows = self.page()["rows"]
        self.chosen = min(self.chosen, len(rows) - 1)
        if key in (pygame.K_UP, pygame.K_DOWN):
            self.chosen = max(0, min(self.chosen + (1 if key == pygame.K_DOWN else -1), len(rows) - 1))
        elif key == pygame.K_RETURN:
            self.press(rows[self.chosen]["act"])
        elif key == pygame.K_ESCAPE:
            if self.asking or self.view != "first":
                self.press("no" if self.asking else "back")
            else:
                self.game.close_menu()
        else:
            return False
        return True

    def draw(self, screen, area):
        """area is the whole tab. Nothing is ever drawn outside it."""
        font, big, page = pygame.font.Font(None, 24), pygame.font.Font(None, 28), self.page()
        x, y, wide = area.x + 30, area.y + 8, area.width - 60
        for words, color in ((page["said"], GOLD), (page["text"], WHITE)):
            for text in [line for part in words.split("\n") for line in wrap(part, font, wide)] if words else []:
                screen.blit(font.render(text, True, color), (x, y))
                y += LINE
            y += 10 if words else 0
        bottom = area.bottom - 50           # Leaves room for the keys, here and the menu's own
        fits, rows = max(1, (bottom - y) // ROW), page["rows"]
        first = max(0, min(self.chosen - fits // 2, len(rows) - fits))
        for i, row in enumerate(rows[first:first + fits], first):
            box = pygame.Rect(x, y + (i - first) * ROW, wide, ROW - 6)
            pygame.draw.rect(screen, CHOSEN if i == self.chosen else (30, 30, 50), box)
            note = [font.render(line, True, GREY) for line in row["note"].split("\n") if line]
            screen.blit(big.render(row["text"], True, DIM if row["off"] else WHITE), (box.x + 14, box.y + 14))
            for k, line in enumerate(note):
                top = box.centery - LINE * len(note) // 2 + k * LINE + 4
                screen.blit(line, line.get_rect(topright=(box.right - 14, top)))
        for more, at in ((first > 0, y - 4), (first + fits < len(rows), y + fits * ROW)):      # There's more this way
            if more:
                way = -5 if at < y else 5
                pygame.draw.polygon(screen, WHITE, [(area.centerx - 7, at), (area.centerx + 7, at), (area.centerx, at + way)])
        hint = font.render(self.words["keys"], True, DIM)
        screen.blit(hint, (x, area.bottom - 40))
