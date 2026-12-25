# Asteroid Frontier RPG
# Factions: who has noticed you, and what earns points with them. Nothing reacts to being known yet.
#
# Faction points are kept in player.reputation, and are saved.
# What earns them is in assets/data/faction_points.json.
#
# The Mars bank: when you're towed and can't pay the whole bill, the bank pays the rest, and you owe it.
# That's player.mars_debt. Your credits never go below zero, and money you earn doesn't pay it off by itself:
# you pay it at the Shipyard Station charger. The words for that are in faction_points.json, under "mars_bank".

import json
import os
import pygame

import art

from residents import DAY_SECONDS

# ---- Things to tune ----
KNOWN_POINTS = 50          # With this many points, a faction knows you.
MARS_DEBT_KNOWN = 2500     # Mars also knows anybody who owes this many credits.
MESSAGE_SECONDS = 3        # How long "+1 Psyche" stays up.
NOTE_SECONDS = 5           # How long what a quest paid stays up.
REPAY_STEP = 100           # Credits paid to the Mars bank with each press of P.
BANK_COUNTER = "shipyard_station"   # Where you can pay it, at the charger.

SHORT_NAMES = {"earth": "Earth", "mars": "Mars", "pallas": "Pallas", "psyche_township": "Psyche"}


def debt(player):
    """Credits you owe the Mars bank."""
    return getattr(player, "mars_debt", 0)


def bill(player, fee):
    """Pay what you can. The Mars bank pays the rest, and you owe it that. Returns what you now owe for this."""
    paid = min(max(0, player.credits), fee)
    player.credits -= paid
    player.mars_debt = debt(player) + fee - paid
    return fee - paid


def known_by(player):
    """The factions that know you, such as ["earth", "mars"]. One faction's points count; they don't add up."""
    return [faction for faction, points in player.reputation.items()
            if points >= KNOWN_POINTS or (faction == "mars" and debt(player) >= MARS_DEBT_KNOWN)]


def is_known(player, faction):
    return faction in known_by(player)


class FactionPoints:
    """Gives out points, and shows a small message when you get some."""
    def __init__(self, game):
        self.game = game
        with open(os.path.join("assets", "data", "faction_points.json"), encoding="utf-8") as file:
            data = json.load(file)
        self.actions, self.bank_words = data["actions"], data["mars_bank"]
        self.load(None)

    def award(self, action):
        """Something happened. Actions that aren't in the file, or are worth 0, do nothing."""
        rule = self.actions.get(action)
        if not rule or not rule["points"]:
            return
        today = int(self.game.nav.clock // DAY_SECONDS)
        if rule.get("once_a_day") and self.last_day.get(action) == today:
            return
        self.last_day[action] = today
        faction, points = rule["faction"], rule["points"]
        self.game.player.reputation[faction] += points
        if self.message_time <= 0 or self.message_faction != faction:
            self.message_points = 0
        self.message_faction = faction
        self.message_points += points
        self.message_time = MESSAGE_SECONDS

    def update(self, dt):
        self.message_time -= dt
        self.notes_time -= dt

    def note(self, lines):
        """Lines to show for a while under the points message, such as what a quest paid."""
        self.notes, self.notes_time = list(lines), NOTE_SECONDS

    def message(self):
        if self.message_time <= 0:
            return ""
        return f"{self.message_points:+d} {SHORT_NAMES[self.message_faction]}"

    def draw(self, screen):
        """Under the battery. It also fits beside the shop."""
        if self.message():
            font = pygame.font.Font(None, 24)
            art.text_on_strip(screen, font.render(self.message(), True, (150, 230, 160)), (10, 100))
        if self.notes_time > 0:
            font = pygame.font.Font(None, 24)
            for row, line in enumerate(self.notes):
                art.text_on_strip(screen, font.render(line, True, (230, 220, 150)), (10, 126 + row * 24))

    # ---- The Mars bank ----

    def at_bank(self):
        """At the Shipyard Station charger, owing something."""
        awakening = self.game.awakening
        tile = awakening.nearest()
        return bool(tile and tile.tile_type == "z" and awakening.place() == BANK_COUNTER and debt(self.game.player))

    def bank_prompt(self):
        return self.bank_words["prompt"].format(debt=debt(self.game.player)) if self.at_bank() else ""

    def repay(self, amount=REPAY_STEP):
        """Pay some of it back, as much as you can up to amount. Returns what was paid."""
        player = self.game.player
        paid = max(0, min(amount, player.credits, debt(player)))
        player.credits -= paid
        player.mars_debt -= paid
        return paid

    def pay_bank(self):
        """P at the bank's charger. Returns True if it was the bank you were at."""
        if not self.at_bank():
            return False
        paid = self.repay()
        words = self.bank_words["paid"] if paid else self.bank_words["no_money"]
        self.game.awakening.say(words.format(paid=paid, debt=debt(self.game.player)))
        return True

    # ---- Saving ----

    def save(self):
        return {"last_day": self.last_day, "mars_debt": debt(self.game.player)}

    def load(self, data):
        self.last_day = dict((data or {}).get("last_day", {}))     # Action -> the day it last earned points
        self.game.player.mars_debt = (data or {}).get("mars_debt", 0)
        self.message_faction, self.message_points, self.message_time = None, 0, 0
        self.notes, self.notes_time = [], 0

    def owe_old_debt(self):
        """Older saves kept debt as credits below zero. That's what you owe the Mars bank now."""
        player = self.game.player
        if player.credits < 0:
            player.mars_debt = debt(player) - player.credits
            player.credits = 0
