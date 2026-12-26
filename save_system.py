import json
import os
import datetime
import time
import pygame
from pathlib import Path

# Import GameState from game_structure
from game_structure import GameState
from navigation import MOVED_BERTHS

class SaveSystem:
    def __init__(self, game):
        """Initialize the save system with reference to the main game"""
        self.game = game
        self.save_folder = 'saves'
        
        # Create saves directory if it doesn't exist
        Path(self.save_folder).mkdir(exist_ok=True)

    began = None              # When this game was started from the beginning, so saves of one game can be told from another's
    safe_from = 0             # Nothing saves before this moment

    def danger(self, seconds=8):
        """Call this whenever you're hurt, shot at or falling: no saves for a while, so none is from just before you die."""
        self.safe_from = max(self.safe_from, time.monotonic() + seconds)

    def in_danger(self):
        return time.monotonic() < self.safe_from
    
    def create_save_data(self):
        """Create a dictionary containing all game state data to be saved"""
        save_data = {
            # Meta information
            "meta": {
                "version": "0.1",
                "timestamp": datetime.datetime.now().isoformat(),
                "began": self.began,
                "in_danger": self.in_danger(),      # Then dying won't take you back to it
                "save_name": f"save_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}"
            },
            
            # Player data
            "player": {
                "position": {
                    "x": self.game.player.rect.x,
                    "y": self.game.player.rect.y
                },
                "health": self.game.player.health,
                "max_health": getattr(self.game.player, 'max_health', 100),
                "credits": getattr(self.game.player, 'credits', 0),
                "reputation": dict(self.game.player.reputation),     # Faction points
                "quests_done": list(getattr(self.game.player, "quests_done", [])),   # Paid once (quest_rewards.py)
                "level": getattr(self.game.player, "level", 1),
                "experience": getattr(self.game.player, "experience", 0),
                "experience_to_level": getattr(self.game.player, "experience_to_level", 100),
                "skill_points": getattr(self.game.player, "skill_points", 0),
                # Add other player attributes here
            },
            
            # Inventory data
            "inventory": {
                "items": []
            },
        
            # Resources data
            "resources": {},
            
            # Current location
            "current_location": {
                "id": self.game.current_level.get("name", "psyche_township") if self.game.current_level else "psyche_township",
                "docked_location": getattr(self.game, 'docked_location', None)
            },
            
            # Ship data
            "ship": {
                # Get ship attributes from space travel if it exists
                "hull_strength": getattr(self.game.space_travel, 'ship', {}).hull_strength if hasattr(self.game, 'space_travel') and hasattr(self.game.space_travel, 'ship') else 100,
                "shield_strength": getattr(self.game.space_travel, 'ship', {}).shield_strength if hasattr(self.game, 'space_travel') and hasattr(self.game.space_travel, 'ship') else 0,
                "thrust_power": getattr(self.game.space_travel, 'thrust_power', 0.1) if hasattr(self.game, 'space_travel') else 0.1,
                "rotation_speed": getattr(self.game.space_travel, 'rotation_speed', 3) if hasattr(self.game, 'space_travel') else 3,
                "max_speed": getattr(self.game.space_travel, 'max_speed', 5) if hasattr(self.game, 'space_travel') else 5,
                # Add other ship attributes
            },
            
            # Game state flags 
            "game_flags": {
                # You can add any flags or variables that track game progress
                "tutorial_completed": getattr(self.game, 'tutorial_completed', False),
                # Add other flags
            },
            
            # Where the planets and the ship are
            "navigation": self.game.nav.save(),

            # Ship upgrades bought from merchants
            "ship_upgrades": self.game.ship_upgrades,

            # Battery and repairs
            "awakening": self.game.awakening.save(),

            # The plot, and how much of it is built
            "homestead": self.game.homestead.save(),

            # The neighbours, who likes you, the job you're on, and which faction points were earned today
            "residents": self.game.residents.save(),
            "gifts": self.game.gifts.save(),
            "company": self.game.company.save(),
            "home": self.game.home.save(),
            "jobs": self.game.jobs.save(),
            "factions": self.game.factions.save(),

            # Where you parked the rover on the surface
            "surface": self.game.surface.save(),

            # The floor you're on, and the false walls you've found
            "floors": self.game.floors.save(),

            # Your best score at the gun shop's range
            "gun_range": self.game.gun_range.save(),

            # Who remembers you shooting
            "gun_rules": self.game.gun_rules.save(),

            # What has happened in the story, such as who you've met
            "story_flags": self.game.dialogue_manager.game_flags,

            # Visited locations
            "visited_locations": getattr(self.game, 'visited_locations', []),
            
        }
    
        # Save player inventory if it exists
        if hasattr(self.game.player, 'inventory') and hasattr(self.game.player.inventory, 'items'):
            # Convert inventory items to serializable format
            for item in self.game.player.inventory.items:
                item_data = {
                    "id": item.id,
                    "name": item.name,
                    "type": getattr(item, 'type', 'item'),
                    "quantity": getattr(item, 'quantity', 1),
                    "value": getattr(item, 'value', 0)
                }
                save_data["inventory"]["items"].append(item_data)
    
        # Save collected resources if they exist
        if hasattr(self.game, 'space_travel') and hasattr(self.game.space_travel, 'asteroid_field'):
            resources = self.game.space_travel.asteroid_field.get_collected_resources()
            save_data["resources"] = resources
    
        return save_data

    def save_game(self, save_name=None, extras=None):
        """Save the current game state to a file. extras is whatever else should go in it"""
        # Create the save data
        save_data = {**self.create_save_data(), **(extras or {})}
        
        # Use provided save name or generate one
        if save_name:
            save_data["meta"]["save_name"] = save_name
        
        # Generate filename
        filename = f"{save_data['meta']['save_name']}.json"
        save_path = os.path.join(self.save_folder, filename)
        
        try:
            # Write it beside the old one first, so a save cut short never spoils a good one
            with open(save_path + ".tmp", 'w') as f:
                json.dump(save_data, f, indent=2)
            os.replace(save_path + ".tmp", save_path)
            
            print(f"Game saved successfully to {save_path}")
            return True
        except Exception as e:
            print(f"Error saving game: {e}")
            return False

    def load_game(self, filename):
        """Load a game state from a file"""
        save_path = os.path.join(self.save_folder, filename)
        
        if not os.path.exists(save_path):
            print(f"Save file not found: {save_path}")
            return False
        
        try:
            # Read the save file
            with open(save_path, 'r') as f:
                save_data = json.load(f)
            
            # Apply the loaded data to restore game state
            self.apply_save_data(save_data)
            
            print(f"Game loaded successfully from {save_path}")
            return True
        except Exception as e:
            print(f"Error loading game: {e}")
            return False

    def apply_save_data(self, save_data):
        """Apply loaded save data to the game state"""
        self.began, self.safe_from = save_data.get("meta", {}).get("began"), 0
        # Restore battery and repairs first: the maps show what's been fixed
        self.game.awakening.load(save_data.get("awakening"))
        self.game.homestead.load(save_data.get("homestead"))
        self.game.residents.load(save_data.get("residents"))
        self.game.gifts.load(save_data.get("gifts"))
        self.game.company.load(save_data.get("company"))
        self.game.home.load(save_data.get("home"))
        self.game.jobs.load(save_data.get("jobs"))
        self.game.factions.load(save_data.get("factions"))
        self.game.surface.load(save_data.get("surface"))
        self.game.floors.load_found(save_data.get("floors"))
        self.game.gun_range.load(save_data.get("gun_range"))
        self.game.gun_rules.load(save_data.get("gun_rules"))
        self.game.dialogue_manager.game_flags = dict(save_data.get("story_flags", {}))

        # Restore player data
        if "player" in save_data:
            # Position
            if "position" in save_data["player"]:
                self.game.player.rect.x = save_data["player"]["position"]["x"]
                self.game.player.rect.y = save_data["player"]["position"]["y"]
            
            # Stats
            self.game.player.health = save_data["player"].get("health", 100)
            if hasattr(self.game.player, 'max_health'):
                self.game.player.max_health = save_data["player"].get("max_health", 100)
            
            # Credits. Older saves kept what you owed as credits below zero: that's owed to the Mars bank now
            self.game.player.credits = save_data["player"].get("credits", 0)
            self.game.factions.owe_old_debt()

            # Faction points. Older saves don't have them, and start from zero.
            points = save_data["player"].get("reputation", {})
            for faction in self.game.player.reputation:
                self.game.player.reputation[faction] = points.get(faction, 0)

            # Quests already paid, and experience. Older saves have neither.
            player, saved = self.game.player, save_data["player"]
            player.quests_done = list(saved.get("quests_done", []))
            player.level = saved.get("level", 1)
            player.experience = saved.get("experience", 0)
            player.experience_to_level = saved.get("experience_to_level", 100)
            player.skill_points = saved.get("skill_points", 0)
        
        # Restore inventory if player has inventory system
        if "inventory" in save_data and hasattr(self.game.player, 'inventory'):
            # Clear current inventory
            self.game.player.inventory.clear()     # The weight too, or it grows with every load
            
            # Add saved items
            from item_inventory import Item
            for item_data in save_data["inventory"].get("items", []):
                known = self.game.shops.make_item(item_data.get("id"), item_data.get("quantity", 1))
                if known:
                    self.game.player.inventory.items.append(known)
                    self.game.player.inventory.weight += known.weight * known.quantity
                    continue

                item = Item(
                    item_data.get("id", "unknown"),
                    item_data.get("name", "Unknown Item"),
                    "A saved item",
                    item_data.get("value", 0)
                )
            
                # Set type if specified
                if "type" in item_data:
                    item.type = item_data["type"]
                
                # Set quantity if specified
                if "quantity" in item_data:
                    item.quantity = item_data["quantity"]
                    item.stackable = True
            
                # Add to inventory
                self.game.player.inventory.add_item(item)
    
        # Restore resources
        if "resources" in save_data:
            # Ensure space travel system exists
            if not hasattr(self.game, 'space_travel'):
                self.game.enter_space()  # Initialize if needed
                self.game.game_state = GameState.OVERWORLD  # But return to overworld state
        
            # Apply saved resources to asteroid field
            if hasattr(self.game, 'space_travel') and hasattr(self.game.space_travel, 'asteroid_field'):
                self.game.space_travel.asteroid_field.collected_resources = save_data["resources"]
            
            # Restore current location
            if "current_location" in save_data:
                location_id = save_data["current_location"]["id"]
                if location_id == "ship_eva":     # Saved on a spacewalk, which has no map: you're back in the cabin
                    location_id = "ship_cabin"
            
                # Set docked location if applicable
                if "docked_location" in save_data["current_location"] and save_data["current_location"]["docked_location"]:
                    docked = save_data["current_location"]["docked_location"]
                    self.game.docked_location = MOVED_BERTHS.get(docked, docked)
            
                # Load the location
                self.game.load_location(location_id)
                self.game.floors.put_back(save_data.get("floors"), save_data.get("player", {}).get("position"))
                self.game.surface.put_back(location_id, save_data.get("player", {}).get("position"))
                if self.game.current_level["name"] == save_data["current_location"]["id"] and "position" in save_data.get("player", {}) \
                        and not self.game.floors.here() and not self.game.surface.here():
                    self.game.floors.stand_back(save_data["player"]["position"])
        
        # Restore ship data if space travel exists
        if "ship" in save_data and hasattr(self.game, 'space_travel') and hasattr(self.game.space_travel, 'ship'):
            # Ship stats
            self.game.space_travel.ship.hull_strength = save_data["ship"].get("hull_strength", 100)
            self.game.space_travel.ship.shield_strength = save_data["ship"].get("shield_strength", 0)
            
            # Movement properties. Thrust and top speed are worked out from the upgrades, below.
            self.game.space_travel.rotation_speed = save_data["ship"].get("rotation_speed", 3)
        
        # Restore upgrades. Shields are in the ship data above; the rest are worked out again from the
        # levels bought. Level 0 matters too: it puts the ship back to how it started.
        self.game.ship_upgrades = dict(save_data.get("ship_upgrades", {}))
        for upgrade in self.game.initialize_merchant_system().available_upgrades:
            if upgrade.id in ("weapon", "engine", "cargo"):
                upgrade.apply_upgrade(self.game, self.game.ship_upgrades.get(upgrade.id, 0))

        # Restore game flags
        if "game_flags" in save_data:
            for flag, value in save_data["game_flags"].items():
                setattr(self.game, flag, value)
        
        # Restore where the planets and the ship are (older saves don't have this)
        if "navigation" in save_data:
            self.game.nav.load(save_data["navigation"])
            docked = save_data["current_location"]["docked_location"]
            self.game.docked_location = MOVED_BERTHS.get(docked, docked)
        elif self.game.awakening.ship_flies() and not save_data.get("current_location", {}).get("docked_location"):
            # The oldest saves don't say where the ship is. It's on the world you're on, or you'd be stuck there
            world = self.game.body_of(self.game.current_level["name"])
            self.game.docked_location = self.game.nav.landing_place(world) if world else self.game.docked_location

        # Now the home, the neighbours and the time of day are known, put everybody on the map
        self.game.residents.arrive()
        if self.game.homestead.powered and not self.game.scenes.happened("chapter_four"):
            self.game.begin_chapter_four()     # A home finished before there was a chapter four

        # Restore visited locations
        if "visited_locations" in save_data:
            self.game.visited_locations = save_data["visited_locations"]
        
        # Set game state to OVERWORLD after loading
        self.game.game_state = GameState.OVERWORLD

    def get_available_saves(self):
        """Get a list of available save files"""
        saves = []
        
        # Check each file in the saves directory
        for filename in os.listdir(self.save_folder):
            if filename.endswith('.json'):
                try:
                    # Read basic metadata
                    save_path = os.path.join(self.save_folder, filename)
                    with open(save_path, 'r') as f:
                        save_data = json.load(f)
                    
                    # Extract useful info
                    save_info = {
                        "filename": filename,
                        "save_name": save_data["meta"].get("save_name", filename),
                        "timestamp": save_data["meta"].get("timestamp", "Unknown"),
                        "location": save_data["current_location"].get("id", "Unknown"),
                        "credits": save_data["player"].get("credits", 0)
                    }
                    
                    saves.append(save_info)
                except:
                    # If there's an error reading the file, just use the filename
                    saves.append({
                        "filename": filename,
                        "save_name": filename,
                        "timestamp": "Error reading save",
                        "location": "Unknown",
                        "credits": 0
                    })
        
        # Sort by timestamp (newest first)
        saves.sort(key=lambda x: x["timestamp"], reverse=True)
        return saves

    def quick_save(self):
        """Perform a quick save"""
        save_name = "quicksave"
        return self.save_game(save_name)

    def quick_load(self):
        """Load the most recent quicksave"""
        saves = self.get_available_saves()
        
        # Find quicksave files
        quicksaves = [save for save in saves if save["save_name"] == "quicksave"]
        
        if quicksaves:
            # Sort by timestamp and load the most recent
            quicksaves.sort(key=lambda x: x["timestamp"], reverse=True)
            return self.load_game(quicksaves[0]["filename"])
        else:
            print("No quicksave found")
            return False

# Example method to add to your main game class to use the save system
def add_save_system(self):
    """Add the save system to the game"""
    self.save_system = SaveSystem(self)
    
    # Track visited locations
    if not hasattr(self, 'visited_locations'):
        self.visited_locations = []
    
    # Add the current location to visited if not already there
    if self.current_level and "name" in self.current_level:
        location_id = self.current_level["name"]
        if location_id not in self.visited_locations:
            self.visited_locations.append(location_id)

# Extend handle_events to include save/load hotkeys
def handle_save_load_events(self, event):
    """Handle save/load keyboard shortcuts"""
    if event.type == pygame.KEYDOWN:
        # F5 for quicksave
        if event.key == pygame.K_F5:
            self.save_system.quick_save()
            
        # F9 for quickload
        elif event.key == pygame.K_F9:
            self.save_system.quick_load()
            
        # F6 to show save menu
        elif event.key == pygame.K_F6:
            self.game_state = GameState.SAVE_MENU
            
        # F7 to show load menu
        elif event.key == pygame.K_F7:
            self.game_state = GameState.LOAD_MENU



class SaveLoadMenu:
    def __init__(self, screen_width, screen_height):
        """Initialize the save/load menu system"""
        self.screen_width = screen_width
        self.screen_height = screen_height
        self.font_large = pygame.font.Font(None, 36)
        self.font = pygame.font.Font(None, 28)
        self.font_small = pygame.font.Font(None, 24)
        
        # Menu state
        self.selected_index = 0
        self.scroll_offset = 0
        self.max_visible_items = 8
        self.save_items = []
        
        # Input for new save name
        self.input_active = False
        self.input_text = ""
        self.max_input_length = 40     # Longer names scroll inside the box
    
    def handle_event(self, event, game):
        """Handle events for the save/load menu"""
        if event.type == pygame.KEYDOWN:
            # Escape while typing a name stops typing; otherwise it closes the menu
            if event.key == pygame.K_ESCAPE and self.input_active:
                self.input_active = False
                self.input_text = ""
                return True
            if event.key == pygame.K_ESCAPE:
                game.game_state = GameState.OVERWORLD
                return True
            
            # Input handling for save name
            if self.input_active:
                if event.key == pygame.K_RETURN:
                    # Save with current name
                    if self.input_text:
                        game.save_system.save_game(self.input_text)
                        self.input_active = False
                        self.input_text = ""
                        self.refresh_save_list(game)
                elif event.key == pygame.K_BACKSPACE:
                    self.input_text = self.input_text[:-1]
                else:
                    # Add character if it's valid and not too long
                    # Only what can go in a file name
                    allowed = event.unicode.isalnum() or event.unicode in " -_'"
                    if allowed and len(self.input_text) < self.max_input_length:
                        self.input_text += event.unicode
                return True
            
            # Navigation
            if event.key == pygame.K_UP:
                self.selected_index = max(0, self.selected_index - 1)
                # Scroll up if needed
                if self.selected_index < self.scroll_offset:
                    self.scroll_offset = self.selected_index
            elif event.key == pygame.K_DOWN:
                self.selected_index = min(len(self.save_items) - 1, self.selected_index + 1) if self.save_items else 0
                # Scroll down if needed
                if self.selected_index >= self.scroll_offset + self.max_visible_items:
                    self.scroll_offset = self.selected_index - self.max_visible_items + 1
            
            # Perform action on selection
            elif event.key == pygame.K_RETURN:
                if game.game_state == GameState.SAVE_MENU:
                    # If "New Save" is selected
                    if self.selected_index == 0:
                        self.input_active = True
                        self.input_text = ""
                    else:
                        # Overwrite existing save
                        selected_save = self.save_items[self.selected_index - 1]  # -1 because "New Save" is at index 0
                        game.save_system.save_game(selected_save["save_name"])
                        self.refresh_save_list(game)
                
                elif game.game_state == GameState.LOAD_MENU and self.save_items:
                    # Load selected save
                    selected_save = self.save_items[self.selected_index]
                    game.save_system.load_game(selected_save["filename"])
                    game.game_state = GameState.OVERWORLD
        
        return True
    
    def refresh_save_list(self, game):
        """Refresh the list of save files"""
        self.save_items = game.save_system.get_available_saves()
    
        # Reset selection if out of bounds
        if self.selected_index >= len(self.save_items) + (1 if game.game_state == GameState.SAVE_MENU else 0):
            self.selected_index = 0
            self.scroll_offset = 0
    
    def draw(self, screen, game):
        """Draw the save/load menu"""
        # Draw semi-transparent background
        overlay = pygame.Surface((self.screen_width, self.screen_height), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 200))  # Black with alpha
        screen.blit(overlay, (0, 0))
        
        # Draw menu panel
        panel_width = self.screen_width - 200
        panel_height = self.screen_height - 150
        panel_rect = pygame.Rect(100, 75, panel_width, panel_height)
        pygame.draw.rect(screen, (50, 50, 50), panel_rect)
        pygame.draw.rect(screen, (200, 200, 200), panel_rect, 2)
        
        # Draw title
        if game.game_state == GameState.SAVE_MENU:
            title = self.font_large.render("Save Game", True, (255, 255, 255))
        else:  # LOAD_MENU
            title = self.font_large.render("Load Game", True, (255, 255, 255))
        
        screen.blit(title, (panel_rect.centerx - title.get_width() // 2, panel_rect.y + 20))
        
        # Draw save items
        item_y = panel_rect.y + 80
        
        # For save menu, add "New Save" option at the top. While you type a name, the box takes its place.
        if game.game_state == GameState.SAVE_MENU:
            row = pygame.Rect(panel_rect.x + 20, item_y - 5, panel_width - 40, 40)
            if self.selected_index == 0:
                pygame.draw.rect(screen, (70, 70, 100), row)
            if self.input_active:
                self.draw_name_box(screen, row)
            else:
                new_save_text = self.font.render("Create New Save", True, (255, 255, 255))
                screen.blit(new_save_text, (panel_rect.x + 30, item_y))
            item_y += 55
        
        # Display active saves with scrolling, as many as fit above the controls
        self.max_visible_items = max(1, (panel_rect.bottom - 45 - item_y) // 60)
        if self.selected_index - (game.game_state == GameState.SAVE_MENU) >= self.scroll_offset + self.max_visible_items:
            self.scroll_offset = self.selected_index - (game.game_state == GameState.SAVE_MENU) - self.max_visible_items + 1
        visible_saves = self.save_items[self.scroll_offset:self.scroll_offset + self.max_visible_items]
        
        for i, save in enumerate(visible_saves):
            # Calculate actual index in the full list
            actual_index = i + self.scroll_offset
            
            # Adjust for "New Save" option in save menu
            selection_index = actual_index + 1 if game.game_state == GameState.SAVE_MENU else actual_index
            
            # Highlight if selected
            if self.selected_index == selection_index:
                save_rect = pygame.Rect(panel_rect.x + 20, item_y - 5, panel_width - 40, 50)
                pygame.draw.rect(screen, (70, 70, 100), save_rect)
            
            # Format date/time from timestamp
            try:
                dt = datetime.datetime.fromisoformat(save["timestamp"])
                timestamp_str = dt.strftime("%Y-%m-%d %H:%M:%S")
            except:
                timestamp_str = save["timestamp"]
            
            # Draw save info, cut short if it's too long for the row
            save_name = self.fit(self.font.render(save["save_name"], True, (255, 255, 255)), panel_width - 60)
            details = self.font_small.render(
                f"Location: {save['location'].replace('_', ' ').title()} | Credits: {save['credits']} | {timestamp_str}", 
                True, (200, 200, 200)
            )
            
            screen.blit(save_name, (panel_rect.x + 30, item_y))
            screen.blit(self.fit(details, panel_width - 60), (panel_rect.x + 30, item_y + 25))
            
            item_y += 60
        
        # Draw scroll indicators if needed
        if self.scroll_offset > 0:
            pygame.draw.polygon(screen, (255, 255, 255), [
                (panel_rect.centerx - 10, panel_rect.y + 60),
                (panel_rect.centerx + 10, panel_rect.y + 60),
                (panel_rect.centerx, panel_rect.y + 50)
            ])
        
        max_offset = max(0, len(self.save_items) - self.max_visible_items)
        if self.scroll_offset < max_offset:
            pygame.draw.polygon(screen, (255, 255, 255), [
                (panel_rect.right - 40, panel_rect.bottom - 28),
                (panel_rect.right - 20, panel_rect.bottom - 28),
                (panel_rect.right - 30, panel_rect.bottom - 18)
            ])
        
        # The keys, at the bottom
        hint = "Type a name | Enter: Save | Backspace: Delete | Esc: Back" if self.input_active else \
            "Up/Down: Navigate | Enter: Select | Esc: Cancel"
        controls = self.font_small.render(hint, True, (200, 200, 200))
        screen.blit(controls, (panel_rect.centerx - controls.get_width() // 2, panel_rect.bottom - 30))

    def fit(self, text, width):
        """The words, cut off on the right if they're wider than this."""
        return text.subsurface((0, 0, min(width, text.get_width()), text.get_height())) if text.get_width() > width else text

    def draw_name_box(self, screen, row):
        """'Name:' and the box you type in. A long name scrolls, so you always see its end and the cursor."""
        label = self.font.render("Name:", True, (255, 255, 255))
        screen.blit(label, (row.x + 10, row.centery - label.get_height() // 2))
        box = pygame.Rect(row.x + 20 + label.get_width(), row.y + 4, row.right - 30 - label.get_width() - row.x, row.height - 8)
        pygame.draw.rect(screen, (30, 30, 30), box)
        pygame.draw.rect(screen, (150, 150, 150), box, 2)
        typed = self.font.render(self.input_text, True, (255, 255, 255))
        room = box.width - 20
        shown = typed.subsurface((typed.get_width() - room, 0, room, typed.get_height())) if typed.get_width() > room else typed
        screen.blit(shown, (box.x + 8, box.centery - typed.get_height() // 2))
        if pygame.time.get_ticks() % 1000 < 500:
            cursor_x = box.x + 9 + shown.get_width()
            pygame.draw.line(screen, (255, 255, 255), (cursor_x, box.y + 5), (cursor_x, box.bottom - 6), 2)
