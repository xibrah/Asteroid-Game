# Asteroid Frontier RPG
# Awakening: the opening chapter. New_Droid wakes in a wreck with a low battery.
#
# This file looks after: the battery, charging, digging ore on foot, and repairing the wreck.
# The words the player reads are in assets/dialogues/awakening.json.

import json
import math
import os
import pygame

import art
import factions
from dying import Dying
from salvage import HEAP

# ---- Things to tune ----
START_BATTERY = 40         # Percent, when you wake.
TILES_PER_PERCENT = 6      # How far you can walk on 1% of battery.
IDLE_SECONDS = 30          # Standing still this long also uses 1%. So does flying.
LOW_BATTERY = 15           # Percent. The warning stays up from here down.
SPARE_BATTERY = 50         # Percent in each spare battery the backpack holds. You swap one in before the warning comes up.
SPARES = 2                 # And how many it holds. There and back to the old crash site takes about 180% on foot.

DIG_BATTERY = 1            # Percent used each time you dig.
DIG_ORE = 2                # Ore you get each time you dig.
TOOL_ORE = 1               # And this much more with the Basic Mining Tool.
VEIN_REST = 20             # Seconds before the same vein can be dug again.
BURN_SECONDS = 1           # How long the Mining Laser takes to dig a vein, in the 3D game. All its time on it counts.
BURN_REACH = 16            # Tiles from you to a vein the laser can still be on. How far its beam really goes is in items.json.

TOW_FEE = 25               # Credits you owe if you go dark and have to be carried.
SPACE_RESCUE_MULTIPLIER = 10    # Going dark while flying costs this many times as much.
TOW_BATTERY = 30           # Percent you wake up with afterwards.
NAV_CORE_PRICE = 120       # What Leo charges for a navigation core.
CHARGER_PRICE = 400        # The ship's onboard charger, sold with the other ship upgrades.
CHARGER_SECONDS = 10       # With it, this long aboard the ship gives you 1%.

# Credits for 1% of charge. How each place feels about robots, in numbers.
CHARGE_PRICE = {
    "psyche_township": 1.0,
    "shipyard_station": 1.5,
    "high_bay": 1.5,
    "flight_deck": 1.5,
    "luna_junkyard": 1.0,
    "ceres_port": 2.0,
    "rusty_rocket": 0.5,
    "pallas_wardenhouse": 0.25,
    "the_core_museum": 0.25,
}

# What each repair takes: (ore, amount). The helm needs the navigation core instead.
REPAIRS = {
    "hull": ("iron", 8),
    "power": ("copper", 6),
    "helm": None,
}

# ---- Letters on the maps ----
VEINS = {"i": "iron", "u": "copper", "n": "titanium"}        # I, U, N
BROKEN = {"j": "hull", "q": "power", "helm": "helm"}         # J, Q, H
CHARGER = "z"                                                # Z
BACKPACK = "backpack"                                        # Its id in items.json

TILE = 32
REACH = TILE * 1.5                           # How close you must be to use something.
SHIP_POWER = ("ship_cabin", "ship_eva")      # Walking here is free.
FIXED_COLOR = (60, 130, 90)
RESTING_COLOR = (60, 55, 50)


class Awakening:
    def __init__(self, game):
        self.game = game
        with open(os.path.join("assets", "dialogues", "awakening.json"), encoding="utf-8") as file:
            self.words = json.load(file)
        self.dying = Dying(game)

        self.battery = START_BATTERY
        self.spare = 0                       # Percent in the batteries in your backpack, all together.
        self.fixed = []                      # Which of REPAIRS are done.
        self.has_nav_core = False

        self.story = list(self.words["boot"])    # Pages waiting to be read. The game waits too.
        self.notice = ""                         # A short line that fades by itself.
        self.notice_time = 0
        self.resting = {}                        # Vein tile -> seconds until it can be dug.
        self.burned = {}                         # Vein tile -> seconds the Mining Laser has been on it.
        self.last_spot = None                    # Where the player was last frame.

    # ---- The state of things ----

    def ship_flies(self):
        return len(self.fixed) == len(REPAIRS)

    def place(self):
        return self.game.current_level["name"]

    def ore(self):
        return self.game.collected_resources

    def goal(self):
        """The next thing to do, explained in the quest log."""
        goals = self.words["goals"]
        if self.ship_flies():
            return self.game.scenes.goal() or self.game.homestead.goal()
        if self.battery <= LOW_BATTERY:
            return goals["charge"]
        for part, cost in REPAIRS.items():
            if part in self.fixed:
                continue
            if cost:
                kind, amount = cost
                have = self.ore().get(kind, 0)
                return goals[part if have >= amount else part + "_ore"].format(have=have, amount=amount)
            if not self.has_nav_core:
                return goals["nav_core"].format(price=NAV_CORE_PRICE)
            # You're in town anyway: meet people there before walking back to the wreck
            return self.game.scenes.goal() or goals["helm"]

    # ---- Time passing ----

    def update(self, dt):
        """Called every frame while you are walking around."""
        self.notice_time -= dt
        self.dying.update(dt)
        for tile in list(self.resting):
            self.resting[tile] -= dt
            if self.resting[tile] <= 0:
                art.paint(self.game.floors.level_of(tile), tile, tile.usual_look, tile.color)
                del self.resting[tile]

        spot = self.game.player.rect.center
        walked = math.dist(spot, self.last_spot) if self.last_spot else 0
        self.last_spot = spot
        if self.place() in SHIP_POWER:
            if self.place() == "ship_cabin" and self.has_charger():
                self.trickle(dt)
            self.swap()
            return

        self.battery -= walked / TILE / TILES_PER_PERCENT + dt / IDLE_SECONDS
        self.swap()
        if self.battery <= 0:
            self.go_dark()

    def has_charger(self):
        return self.game.ship_upgrades.get("charger", 0) > 0

    def trickle(self, dt):
        self.fill(dt / CHARGER_SECONDS)

    # ---- The backpack, and the spare batteries in it ----

    def spare_room(self):
        """Percent your spare batteries could still take. 0 without a backpack."""
        return SPARES * SPARE_BATTERY - self.spare if self.game.player.inventory.has_item(BACKPACK) else 0

    def fill(self, percent):
        """Charge yourself, and your spare batteries with what's left over."""
        own = min(percent, 100 - self.battery)
        self.battery += own
        self.spare += min(percent - own, self.spare_room())

    def swap(self):
        """Running low, with a spare battery: in it goes."""
        if self.battery > LOW_BATTERY or self.spare < 1:
            return
        charge = min(SPARE_BATTERY, self.spare)
        self.battery += charge
        self.spare -= charge
        self.say(self.words["swapped" if self.spare >= 1 else "swapped_last"].format(left=f"{math.ceil(self.spare)}%"))

    def fly(self, dt):
        """Called every frame while flying. Costs the same as standing still, until you have a charger.
        In the Sun's heat it drains faster, charger or not."""
        space = self.game.space_travel
        hot = space.sun.battery_times(space.ship_pos)
        if self.has_charger() and hot == 1:
            self.trickle(dt)
            return
        self.battery -= dt / IDLE_SECONDS * hot
        self.swap()
        if self.battery <= 0:
            self.go_dark_flying()

    def go_dark_flying(self):
        """Out of power in space. A tug tows the ship to the nearest dock with a charger."""
        nav = self.game.nav
        places = [place for place in nav.locations if nav.landing_place(place) in CHARGE_PRICE]
        nearest = min(places, key=lambda place: math.dist(nav.space_position(place), self.game.space_travel.ship_pos))
        port = nav.landing_place(nearest)
        fee = TOW_FEE * SPACE_RESCUE_MULTIPLIER
        owed = factions.bill(self.game.player, fee)
        self.battery = TOW_BATTERY
        self.game.docked_location = port
        self.game.enter_ship_cabin()
        name = port.replace("_", " ").title()
        self.story = [line.format(fee=fee, place=name) for line in self.words["dark_flying"]]
        self.owe(owed)

    def shot_down(self, burned=False):
        """Your hull is gone. Shot away, it's the same tug as running out of power, and the same bill; they patch the
        hull. Nobody comes into the Sun for you."""
        if burned:
            self.game.enter_ship_cabin()
            self.dying.die("sun")
            return
        import space_npcs
        ship = self.game.space_travel.ship
        battery = self.battery
        self.go_dark_flying()
        self.battery = max(battery, TOW_BATTERY)
        ship.hull_strength = ship.max_hull
        lines = space_npcs.load()["words"]["shot_down"]
        fee = TOW_FEE * SPACE_RESCUE_MULTIPLIER
        name = self.game.docked_location.replace("_", " ").title()
        self.story = [line.format(fee=fee, place=name) for line in lines] + self.story[len(self.words["dark_flying"]):]

    def go_dark(self):
        """Out of power. Somebody carries you to a charger, and sends you the bill."""
        if self.place() == "crash_site" and not self.ship_flies():
            # A miner has now seen a robot beside a broken ship. The insurance man will ask.
            self.game.dialogue_manager.game_flags["miner_saw_wreck"] = True
        owed = factions.bill(self.game.player, TOW_FEE)
        self.battery = TOW_BATTERY
        if self.ship_flies():
            self.game.load_location("ship_cabin")
            self.story = [line.format(fee=TOW_FEE) for line in self.words["dark_ship"]]
        else:
            self.game.load_location("psyche_township")
            self.game.docked_location = "psyche_township"
            self.story = [line.format(fee=TOW_FEE) for line in self.words["dark_township"]]
        self.owe(owed)

    def owe(self, owed):
        """After the bill: say so if the Mars bank had to pay some of it."""
        if owed:
            self.story.append(self.game.factions.bank_words["owed"].format(owed=owed))

    def arrive(self):
        """Called whenever a new map has loaded."""
        self.last_spot = None
        self.resting, self.burned = {}, {}
        for tile in self.game.floors.objects():
            tile.color = tuple(tile.image.get_at((0, 0)))[:3]
            tile.usual_look = getattr(tile, "look", None)
            if self.place() == "crash_site" and BROKEN.get(tile.tile_type) in self.fixed:
                art.paint(self.game.current_level, tile, BROKEN[tile.tile_type] + "_fixed", FIXED_COLOR)
        self.game.homestead.arrive()

    # ---- Using things with E ----

    def nearest(self):
        """The closest thing within reach that this file looks after, or None."""
        if self.game.surface.here() and not self.game.surface.feet:
            return None                      # Get out of the rover first
        kinds = [CHARGER, HEAP] + list(VEINS)
        if self.place() == "crash_site":
            kinds += list(BROKEN)
        best, best_distance = None, REACH
        for tile in self.game.current_level["objects"]:
            if getattr(tile, "tile_type", None) in kinds:
                distance = math.dist(tile.rect.center, self.game.player.rect.center)
                if distance < best_distance:
                    best, best_distance = tile, distance
        return best

    def prompt(self):
        """What pressing E would do here."""
        tile = self.nearest()
        if not tile:
            return self.game.homestead.prompt() or self.game.home.prompt() or self.game.residents.prompt() or \
                self.game.closed_ways.prompt() or self.game.floors.prompt() or self.game.freelance.prompt()
        if tile.tile_type == CHARGER:
            bank = self.game.factions.bank_prompt()
            return f"Press E to charge ({self.price():g} cr per 1%)" + (f". {bank}" if bank else "")
        if tile.tile_type == HEAP:
            return self.game.salvage.prompt(tile)
        if tile.tile_type in VEINS:
            return "" if tile in self.resting else f"Press E to dig {VEINS[tile.tile_type]}"
        part = BROKEN[tile.tile_type]
        if part in self.fixed:
            return "Press E to launch" if part == "helm" and self.ship_flies() else ""
        return f"Press E to repair: {self.needs(part)}"

    def use(self):
        """E was pressed. Returns True if there was something here to use."""
        tile = self.nearest()
        if not tile:
            return self.game.homestead.use() or self.game.home.use() or self.game.floors.use() or self.game.freelance.use()
        self.touch(tile)
        return True

    def touch(self, tile):
        """Use this charger, vein, heap or part of the wreck. In VR your hand says which one."""
        if tile.tile_type == CHARGER:
            self.charge()
        elif tile.tile_type == HEAP:
            self.game.salvage.dig(tile)
        elif tile.tile_type in VEINS:
            self.dig(tile)
        else:
            self.repair(tile)

    def price(self):
        return CHARGE_PRICE.get(self.place(), 1.0)

    def charge(self, price=None):
        """Fill up, spare batteries last, or buy as much as you can afford."""
        price = price or self.price()
        credits = self.game.player.credits
        room = self.spare_room()
        percent = min(100 - self.battery + room, max(0, credits) / price)
        if self.battery > 99 and room < 1:
            self.say("Battery full.")
        elif percent < 1:
            self.say("You can't afford any charge.")
        else:
            cost = min(credits, math.ceil(percent * price))
            self.fill(percent)
            self.game.player.credits -= cost
            spare = self.words["spare"].format(spare=f"{self.spare:.0f}%") if self.spare else ""
            self.say(f"Charged to {self.battery:.0f}% for {cost} credits.{spare}")

    def dig(self, vein):
        if vein in self.resting:
            return
        amount = DIG_ORE + (TOOL_ORE if self.game.player.inventory.has_item("mining_tool_basic") else 0)
        if self.game.cargo_used + amount > self.game.cargo_limit:
            self.say("You can't carry any more.")
            return
        kind = VEINS[vein.tile_type]
        self.ore()[kind] = self.ore().get(kind, 0) + amount
        self.battery -= DIG_BATTERY
        self.resting[vein] = VEIN_REST
        art.paint(self.game.current_level, vein, "vein_empty", RESTING_COLOR)
        self.say(f"+{amount} {kind} ({self.ore()[kind]} carried)")

    def burn(self, spot, seconds):
        """The Mining Laser has been on the vein on this tile for so many seconds more. Long enough, and it's dug.
        Returns False if there's no such vein, or it's too far off."""
        for tile in self.game.current_level["objects"]:
            if (tile.rect.x // TILE, tile.rect.y // TILE) == spot and getattr(tile, "tile_type", None) in VEINS:
                if math.dist(tile.rect.center, self.game.player.rect.center) > BURN_REACH * TILE:
                    return False
                if tile not in self.resting:
                    self.burned[tile] = self.burned.get(tile, 0) + seconds
                    if self.burned[tile] >= BURN_SECONDS - .01:
                        del self.burned[tile]
                        self.dig(tile)
                return True
        return False

    def needs(self, part):
        if REPAIRS[part] is None:
            return "navigation core" + (" (you have it)" if self.has_nav_core else f" (Leo, {NAV_CORE_PRICE} credits)")
        kind, amount = REPAIRS[part]
        return f"{amount} {kind} (you have {self.ore().get(kind, 0)})"

    def repair(self, tile):
        part = BROKEN[tile.tile_type]
        if part in self.fixed:
            if part == "helm" and self.ship_flies():
                self.game.enter_ship_cabin()
                self.game.enter_space()
            return

        if REPAIRS[part] is None:
            if not self.has_nav_core:
                self.say(f"This needs a {self.needs(part)}.")
                return
        else:
            kind, amount = REPAIRS[part]
            if self.ore().get(kind, 0) < amount:
                self.say(f"This needs {self.needs(part)}.")
                return
            self.ore()[kind] -= amount
            if self.ore()[kind] == 0:
                del self.ore()[kind]

        self.fixed.append(part)
        art.paint(self.game.current_level, tile, part + "_fixed", FIXED_COLOR)
        self.story = list(self.words["fixed_" + part])
        if self.ship_flies():
            self.story += self.words["ship_flies"]

    # ---- Telling the player ----

    def say(self, text):
        self.notice, self.notice_time = text, 3

    def next_page(self):
        if self.dying.too_soon():
            return
        self.story.pop(0)
        self.dying.page_read()

    def draw_battery(self, screen, x, y):
        """The meter. Walking around and flying the ship both use it."""
        font = pygame.font.Font(None, 24)
        color = (90, 220, 120) if self.battery > 30 else (240, 200, 60) if self.battery > LOW_BATTERY else (240, 80, 70)
        art.text_on_strip(screen, font.render(f"Battery: {math.ceil(self.battery)}%", True, color), (x, y))
        pygame.draw.rect(screen, (40, 40, 40), (x + 120, y, 104, 16))
        pygame.draw.rect(screen, color, (x + 122, y + 2, int(self.battery), 12))

    def draw(self, screen):
        """Battery, prompt and messages, on top of the walking-around view."""
        font = pygame.font.Font(None, 24)
        width, height = screen.get_size()

        def line(text, y, color=(255, 255, 255)):
            """Centred text on a dark strip, so it reads over any map."""
            label = font.render(text, True, color)
            box = label.get_rect(center=(width // 2, y))
            pygame.draw.rect(screen, (0, 0, 0), box.inflate(16, 8))
            screen.blit(label, box)

        # Battery, under the credits
        self.draw_battery(screen, 10, 70)

        if self.story:
            self.draw_story(screen, font)
            return
        if self.prompt():
            line(self.prompt(), height - 90, (0, 255, 0))
        if self.notice_time > 0:
            line(self.notice, height - 125)

    def draw_story(self, screen, font):
        width, height = screen.get_size()
        box = pygame.Rect(80, height - 220, width - 160, 160)
        pygame.draw.rect(screen, (10, 14, 24), box)
        pygame.draw.rect(screen, (110, 170, 200), box, 2)
        for i, text in enumerate(self.story[0].split("\n")):
            screen.blit(font.render(text, True, (220, 235, 240)), (box.x + 20, box.y + 18 + i * 26))
        more = font.render("E / Enter", True, (120, 140, 150))
        screen.blit(more, (box.right - more.get_width() - 15, box.bottom - 25))

    # ---- Saving ----

    def save(self):
        return {"battery": self.battery, "spare": self.spare, "fixed": self.fixed, "has_nav_core": self.has_nav_core}

    def load(self, data):
        """Saves from before this chapter existed have no data: their ship already flies."""
        data = data or {"battery": 100, "fixed": list(REPAIRS), "has_nav_core": True}
        self.battery = data["battery"]
        self.spare = data.get("spare", 0)
        self.fixed = list(data["fixed"])
        self.has_nav_core = data["has_nav_core"]
        self.story = []
        self.notice_time = 0
        self.game.quest_log.show_banner()
