# Asteroid Frontier RPG
# Getting hurt, and dying of it. Anything that can hurt you on foot calls hurt(how much, what did it).
#
# When your health is gone you read one page, which says what did it (assets/data/dying.json), and then you're back in your
# newest save. Until something hurts you again, health comes back by itself.
# In space only the Sun can do it. A ship that's shot to pieces is still towed, and an empty battery is still charged
# (awakening.py).

import json
import math
import os
import time

# ---- Things to tune ----
QUIET = 8                  # Seconds after you were last hurt before you start to mend.
MEND = 2                   # Health a second.
WAIT = 2                   # Seconds the page stays, whatever you press: you may still be pulling the trigger.


class Dying:
    def __init__(self, game):
        self.game = game
        with open(os.path.join("assets", "data", "dying.json"), encoding="utf-8") as file:
            self.words = json.load(file)
        self.since, self.dead, self.mending = QUIET, False, 0

    @property
    def most(self):
        return getattr(self.game.player, "max_health", 100)

    def share(self):
        return max(0, min(1, self.game.player.health / self.most))

    def hurt(self, amount, cause=""):
        """Returns True if that was the end of you."""
        if self.dead or amount <= 0:
            return self.dead
        self.since = 0
        self.game.save_system.danger(QUIET)
        harder = self.words["causes"].get(cause, {}).get("robots", 1)
        self.game.player.health = max(0, self.game.player.health - math.ceil(amount * harder))
        if self.game.player.health > 0:
            return False
        return self.die(cause)

    def die(self, cause=""):
        """The end of you, whatever your health is. Always returns True."""
        self.game.player.health = 0
        self.dead, self.died = True, time.monotonic()
        self.game.home.mode = None
        self.game.awakening.notice_time = 0
        self.game.awakening.story = ["\n".join([self.words["title"], self.words["causes"].get(cause, {}).get("page", self.words["anything"]), self.words["next"]])]
        return True

    def update(self, dt):
        """Called every frame while you're walking around."""
        self.since += dt
        player = self.game.player
        if self.since > QUIET and player.health < self.most:
            self.mending += dt * MEND        # Health is whole numbers
            player.health = min(self.most, player.health + int(self.mending))
            self.mending %= 1

    def too_soon(self):
        return self.dead and time.monotonic() - self.died < WAIT

    def page_read(self):
        """Called when you turn a page. After the last one you're back where you last saved."""
        if not self.dead or self.game.awakening.story:
            return
        self.dead = False
        self.back()

    def back(self):
        """What happens after the end of you. In VR you're in a new game after come_back, and this one is over."""
        settings = self.game.settings
        if settings.come_back() is None:
            self.game.player.health = self.most          # No save to go back to, so you get up again
            self.game.gun_rules.load(None)
        elif settings.game.player.health <= 0:
            settings.game.player.health = getattr(settings.game.player, "max_health", 100)
