# Asteroid Frontier RPG
# Shops: things you can buy from people, besides ship upgrades. The shop screen is in merchant_system.py.
#
# Who sells what is in assets/dialogues/npcs.json: "shop_tabs" are the pages of their shop, and
# "shop_inventory" is what's on the "goods" page. The items are in assets/items/items.json.
# The words the player reads are in assets/dialogues/chapter_four.json.

import json
import os

from awakening import BACKPACK, SPARE_BATTERY, SPARES
from company import PRICE as COMPANY_PRICE
from item_inventory import Item
from residents import DAY_SECONDS

# ---- Things to tune ----
PRICES = {                 # Credits. Anything not listed here costs its value in items.json.
    "township_ration_pack": 75,
    "mining_tool_basic": 120,
    "repair_kit": 200,
    "room_standard": 75,
    "drink_whiskey": 100,
    "drink_martian_ale": 50,
}
SLEEP_SECONDS = DAY_SECONDS / 3     # How much time passes while you sleep.
SLEEP_SAVE = "inn"                  # Sleeping saves here, so it never replaces your F5 quicksave.

ROOM = "room_standard"


class Shops:
    def __init__(self, game):
        self.game = game
        with open(os.path.join("assets", "dialogues", "chapter_four.json"), encoding="utf-8") as file:
            self.words = json.load(file)
        self.items = {item["id"]: item for item in game.items_data}

    def make_item(self, item_id, quantity=1):
        """An item for your inventory, or None if items.json doesn't have it."""
        data = self.items.get(item_id)
        if not data:
            return None
        item = Item(item_id, data["name"], data["description"], data["value"])
        item.type = data["type"]
        item.weight = data["weight"]
        item.stackable = data["stackable"]
        item.max_stack = data.get("max_stack", 1)
        item.quantity = quantity
        return item

    def take_item(self, item_id):
        """Use up one of something you carry."""
        inventory = self.game.player.inventory
        for item in inventory.items:
            if item.id == item_id:
                item.quantity -= 1
                inventory.weight -= item.weight
                if item.quantity <= 0:
                    inventory.items.remove(item)
                return

    def goods(self, keeper):
        """What this person has for sale, ready for the shop screen."""
        rows = []
        for item_id in keeper.shop_inventory:
            item = self.items[item_id]
            price = PRICES.get(item_id, item["value"])
            note = self.words["goods"].get(item_id, item["description"])
            guest = self.game.company.with_room(keeper) if item_id == ROOM else None
            if guest:     # Agreed with one of Ruby's companions (company.py)
                price += COMPANY_PRICE
                note = self.game.company.words["room_note"].format(name=guest)
            kept = item["type"] != "service"
            rows.append({
                "id": item_id,
                "name": item["name"],
                "note": note,
                "price": price,
                "can_afford": self.game.player.credits >= price,
                # One tool is enough. You can carry several of anything that stacks
                "owned": kept and not item["stackable"] and self.game.player.inventory.has_item(item_id),
            })
        return rows

    def buy(self, keeper, row):
        """Returns what to tell the player."""
        if row["owned"]:
            return "You already have one."
        if not row["can_afford"]:
            return f"That costs {row['price']} credits."
        item_id = row["id"]
        if item_id != ROOM and not self.game.player.inventory.add_item(self.make_item(item_id)):
            return "You can't carry any more."
        self.game.player.credits -= row["price"]
        self.game.factions.award(f"buy:{keeper.id}")

        if item_id == ROOM:
            self.sleep(keeper)
            return ""
        if item_id == BACKPACK:
            self.game.awakening.spare = SPARES * SPARE_BATTERY       # Its batteries come charged
        return f"Bought: {row['name']}."

    def remember(self, fact):
        self.game.dialogue_manager.game_flags[fact] = True

    def sleep(self, keeper):
        """A night in a rented room: a full battery, some time gone by, and a save."""
        self.remember("rented_room")
        company = self.game.company.spend_night(keeper)
        self.game.awakening.fill(1000)
        self.game.nav.update(SLEEP_SECONDS)
        self.game.residents.settle()
        self.game.close_shop()
        saved = self.game.save_system.save_game(SLEEP_SAVE)
        pages = self.words["sleep"] if saved else self.words["sleep_not_saved"]
        pages = pages[:-1] + [pages[-1].format(place=self.game.settings.called(SLEEP_SAVE))]
        self.game.awakening.story = company + pages[-1:] if company else list(pages)     # The last is about the save
