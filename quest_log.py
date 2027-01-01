# Asteroid Frontier RPG
# Quest log: one list of story quests, with their steps ticked off, and a pane that explains the chosen one.
#
# Nothing here is saved. Every tick is worked out from what has already happened in the game,
# so it can't disagree with the story, and older saves need no changes.
# The words the player reads are in assets/quests/story_quests.json.

import json
import os
import pygame

from awakening import LOW_BATTERY, NAV_CORE_PRICE, REPAIRS
from homestead import CLAIM_PRICE, DOOR_IRON, HOOKUP_PRICE

# ---- Things to tune ----
BANNER_SECONDS = 10        # How long a new step stays at the top of the screen.
FADE_SECONDS = 1.5         # How long it then takes to fade away.

WHITE = (255, 255, 255)
GREY = (150, 150, 150)
DONE_COLOR = (100, 220, 120)
NOW_COLOR = (255, 220, 130)
WARNING_COLOR = (255, 110, 95)
CHOSEN_COLOR = (70, 70, 100)
LINE = 24                  # Height of one line of text.


def wrap(text, font, width):
    """Break text into lines that fit."""
    lines = [""]
    for word in text.split():
        longer = (lines[-1] + " " + word).strip()
        if lines[-1] and font.size(longer)[0] > width:
            lines.append(word)
        else:
            lines[-1] = longer
    return lines


class QuestLog:
    def __init__(self, game):
        self.game = game
        with open(os.path.join("assets", "quests", "story_quests.json"), encoding="utf-8") as file:
            self.quests = json.load(file)["quests"]
        self.chosen = None       # Id of the quest in the right-hand pane. None = the current one.
        self.scroll = 0
        self.banner_step = None  # The step the banner is about.
        self.banner_age = 0      # Seconds it has been up.

    # ---- The state of things ----

    def step_done(self, step):
        awakening, home = self.game.awakening, self.game.homestead
        if step in REPAIRS:
            return step in awakening.fixed
        if step == "nav_core":
            return awakening.has_nav_core
        if step == "earn":
            return home.claimed or self.game.player.credits >= CLAIM_PRICE
        if step == "claim":
            return home.claimed
        if step == "carve":
            return home.carving_done
        if step == "door":
            return home.door
        if step == "connect":
            return home.powered
        if step == "met_neighbours":
            people = self.game.residents
            return bool(people.people) and people.met() == len(people.people)
        return self.game.scenes.happened(step)      # The rest are story facts

    def progress(self, step):
        """How far along an unfinished step is, such as ' (3/8)'."""
        home, credits = self.game.homestead, self.game.player.credits
        ore = self.game.collected_resources
        if REPAIRS.get(step):
            kind, amount = REPAIRS[step]
            return f" ({min(ore.get(kind, 0), amount)}/{amount} {kind})"
        if step == "nav_core":
            return f" ({credits}/{NAV_CORE_PRICE} credits)"
        if step == "earn":
            return f" ({credits}/{CLAIM_PRICE} credits)"
        if step == "carve" and home.claimed:
            if home.plot:
                return f" ({len(home.carved)}/{len(home.carved) + len(home.rock())})"
            return f" ({len(home.carved)} so far)"     # Only the town map knows the total
        if step == "door" and home.carving_done:
            return f" ({min(home.iron(), DOOR_IRON)}/{DOOR_IRON} iron)"
        if step == "did_job" and self.game.jobs.job:
            job = self.game.jobs.job
            return f" ({min(self.game.jobs.have(), job['amount'])}/{job['amount']} {job['ore']})"
        if step == "met_neighbours" and self.game.residents.people:
            return f" ({self.game.residents.met()}/{len(self.game.residents.people)})"
        if step == "connect" and home.door:
            return f" ({credits}/{HOOKUP_PRICE} credits)"
        return self.game.freelance.goal(step)

    def finished(self, quest):
        return all(self.step_done(step["id"]) for step in quest["steps"])

    def started(self, quest):
        if quest["id"] == "what_am_i":
            return self.game.awakening.has_nav_core
        if quest["id"] == "homestead":
            return self.game.scenes.happened("ruby_asked")
        if quest["id"] == "settling_in":
            return self.game.homestead.powered
        if quest["id"] == "freelance":
            return self.game.freelance.started()
        if quest["id"] == "find_zack":
            return self.game.scenes.happened("heard_about_zack")
        return True

    def visible(self):
        return [quest for quest in self.quests if self.started(quest)]

    def next_step(self, quest):
        """The first step not done yet, or None."""
        for step in quest["steps"]:
            if not self.step_done(step["id"]):
                return step
        return None

    def current(self):
        """The quest the story is on now, or None. Agrees with awakening.goal()."""
        awakening = self.game.awakening
        if not awakening.ship_flies():
            ready_to_talk = awakening.has_nav_core and "hull" in awakening.fixed and "power" in awakening.fixed
            if not (ready_to_talk and self.game.scenes.goal()):
                return self.quests[0]
        for quest in self.visible()[1:]:
            if not self.finished(quest) and not quest.get("open") and not quest.get("quiet"):     # These never ask for attention
                return quest
        return None

    def update(self, dt):
        """Called every frame you are walking, standing or flying. Menus and talking don't use up the time."""
        quest = self.current()
        step = self.next_step(quest)["id"] if quest else None
        if step != self.banner_step:
            self.banner_step, self.banner_age = step, 0
        else:
            self.banner_age += dt

    def show_banner(self):
        """Put the banner back up, such as after loading a save."""
        self.banner_age = 0

    def battery_warning(self):
        """What to say while the battery is low, in any chapter. Otherwise empty."""
        if self.game.awakening.battery > LOW_BATTERY:
            return ""
        goals = self.game.awakening.words["goals"]
        return goals["charge_flying" if self.game.awakening.ship_flies() else "charge"]

    def banner_strength(self):
        """1 is solid, 0 is gone."""
        return max(0, min(1, 1 - (self.banner_age - BANNER_SECONDS) / FADE_SECONDS))

    def banner(self):
        """A few words for the top of the screen. The quest log has the rest."""
        quest = self.current()
        if not quest:
            return ""
        step = self.next_step(quest)
        return step["text"] + self.progress(step["id"])

    def draw_banners(self, screen, menu_open, top=44):
        """The low battery warning never fades, and goes on top. The current step goes under it."""
        font = pygame.font.Font(None, 24)
        banners = []
        if self.battery_warning():
            banners.append((self.battery_warning(), WARNING_COLOR, 1))
        if self.banner() and self.banner_strength() > 0 and not menu_open:
            banners.append((self.banner(), NOW_COLOR, self.banner_strength()))
        for i, (text, color, strength) in enumerate(banners):
            label = font.render(text, True, color)
            strip = pygame.Surface((label.get_width() + 16, label.get_height() + 8))
            strip.blit(label, (8, 4))
            strip.set_alpha(int(255 * strength))
            screen.blit(strip, strip.get_rect(center=(screen.get_width() // 2, top + i * 30)))

    # ---- Choosing a quest ----

    def selected(self):
        shown = self.visible()
        for quest in shown:
            if quest["id"] == self.chosen:
                return quest
        return self.current() or next((quest for quest in shown if not self.finished(quest)), shown[-1])

    def handle_key(self, key):
        """Up and down choose a quest. Returns True if the key was used."""
        if key not in (pygame.K_UP, pygame.K_DOWN):
            return False
        shown = self.visible()
        index = shown.index(self.selected()) + (1 if key == pygame.K_DOWN else -1)
        self.chosen = shown[max(0, min(index, len(shown) - 1))]["id"]
        return True

    # ---- Drawing ----

    def rows(self, font, width):
        """Every line of the list: (quest, text, kind, indent). kind is done, now, later or more."""
        rows = []
        for quest in self.visible():
            over = self.finished(quest)
            for i, text in enumerate(wrap(quest["title"], font, width - 40)):
                rows.append((quest, text, ("done" if over else "now") if i == 0 else "more", 0))
            next_step = self.next_step(quest)
            for step in quest["steps"]:
                done = self.step_done(step["id"])
                if quest.get("surprise") and not done and step is not next_step:
                    continue
                kind = "done" if done else "now" if step is next_step or quest.get("open") else "later"
                label = step["text"] + ("" if done else self.progress(step["id"]))
                for i, text in enumerate(wrap(label, font, width - 70)):
                    rows.append((quest, text, kind if i == 0 else "more", 30))
            rows.append((None, "", "more", 0))
        return rows

    def draw(self, screen, area):
        """area is the whole tab. Nothing is ever drawn outside it."""
        font = pygame.font.Font(None, 24)
        big = pygame.font.Font(None, 28)
        top = area.y + 5
        height = area.bottom - 25 - top          # Leaves room for the menu's own key hints
        left = pygame.Rect(area.x + 15, top, area.width * 45 // 100, height)
        right = pygame.Rect(left.right + 15, top, area.right - left.right - 30, height)
        pygame.draw.rect(screen, (70, 70, 90), left, 1)
        pygame.draw.rect(screen, (70, 70, 90), right, 1)
        self.draw_list(screen, left.inflate(-16, -16), font)
        self.draw_explainer(screen, right.inflate(-30, -24), font, big)

    def draw_list(self, screen, box, font):
        rows = self.rows(font, box.width)
        chosen = self.selected()
        fits = box.height // LINE

        # Scroll just far enough to show the chosen quest, from its title down
        mine = [i for i, row in enumerate(rows) if row[0] is chosen]
        self.scroll = max(self.scroll, mine[-1] + 1 - fits)
        self.scroll = min(self.scroll, mine[0], max(0, len(rows) - fits))

        old_clip = screen.get_clip()
        screen.set_clip(box)
        color = WHITE
        for i, (quest, text, kind, indent) in enumerate(rows[self.scroll:self.scroll + fits]):
            y = box.y + i * LINE
            if quest is chosen and indent == 0:
                pygame.draw.rect(screen, CHOSEN_COLOR, (box.x, y, box.width, LINE))
            if kind != "more":
                color = {"done": DONE_COLOR, "now": NOW_COLOR, "later": GREY}[kind]
                self.draw_box(screen, box.x + 8 + indent, y + 4, color, kind == "done")
            screen.blit(font.render(text, True, color), (box.x + 32 + indent, y + 4))
        screen.set_clip(old_clip)

        # Small arrows when there is more above or below
        x = box.right - 4
        if self.scroll > 0:
            pygame.draw.polygon(screen, WHITE, [(x - 6, box.y + 8), (x + 6, box.y + 8), (x, box.y)])
        if self.scroll + fits < len(rows) - 1:
            pygame.draw.polygon(screen, WHITE, [(x - 6, box.bottom - 8), (x + 6, box.bottom - 8), (x, box.bottom)])

    def draw_box(self, screen, x, y, color, ticked):
        pygame.draw.rect(screen, color, (x, y, 14, 14), 1)
        if ticked:
            pygame.draw.lines(screen, color, False, [(x + 3, y + 7), (x + 6, y + 10), (x + 11, y + 3)], 2)

    def draw_explainer(self, screen, box, font, big):
        quest = self.selected()
        lines = [(text, big, WHITE) for text in wrap(quest["title"], big, box.width)]
        lines.append(("", font, WHITE))
        lines += [(text, font, (200, 210, 220)) for text in wrap(quest["about"], font, box.width)]
        lines.append(("", font, WHITE))
        if self.finished(quest):
            lines.append(("Finished", font, DONE_COLOR))
        elif quest.get("open"):
            lines.append(("In any order, whenever you like", font, NOW_COLOR))
            for step in quest["steps"]:
                if not self.step_done(step["id"]):
                    lines += [(text, font, WHITE) for text in wrap("- " + step["text"], font, box.width)]
        else:
            step = self.next_step(quest)
            now = self.game.awakening.goal() if quest is self.current() else step["text"]
            if quest["id"] == "freelance" and self.game.freelance.missing():
                now += ". Still missing: " + self.game.freelance.left() + "."
            lines.append(("Next", font, NOW_COLOR))
            lines += [(text, font, WHITE) for text in wrap(now, font, box.width)]

        old_clip = screen.get_clip()
        screen.set_clip(box)
        for i, (text, style, color) in enumerate(lines):
            screen.blit(style.render(text, True, color), (box.x, box.y + i * LINE))
        screen.set_clip(old_clip)
        hint = font.render("Up / Down: choose a quest", True, GREY)
        screen.blit(hint, (box.x, box.bottom - hint.get_height()))
