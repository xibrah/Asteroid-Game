# Asteroid Frontier RPG
# Keys, and what they do: the menu behind Q, talking, trading, and which key means what in each part of the game.
# Walking and flying read the keys that are held down by themselves, in update() in the main file.
# The game class in the main file is one of these, so it has all of these functions.

import pygame
import math

from game_structure import GameState
from merchant_system import MerchantSystem
from screens import SCREEN_HEIGHT, SCREEN_WIDTH, TILE_SIZE

TALK_RANGE = TILE_SIZE * 2.5     # How far T reaches to a shopkeeper: across a counter
COUNTER_RANGE = TILE_SIZE * 3    # How far E reaches across a counter: two tiles along it, too


class Controls:
    def menu_showing(self):
        """Is the menu behind Q open?"""
        return self.show_inventory or self.show_map or self.show_quest_log or self.show_settings

    def open_tab(self, tab):
        self.active_tab = tab
        self.show_inventory = tab in [0, 1]  # Items or Self
        self.show_map = tab == 2
        self.show_quest_log = tab == 3
        self.show_settings = tab == 4
        self.settings.close()     # It starts from its first page each time

    def close_menu(self):
        self.show_inventory = self.show_map = self.show_quest_log = self.show_settings = False
        self.settings.close()

    def nearest_merchant(self):
        """The nearest shopkeeper you can trade with from where you stand (T), or None.
        TALK_RANGE reaches across a counter, from the tile in front of it."""
        if not hasattr(self, 'npcs'):
            return None
        feet = self.player.rect.midbottom
        near = [(math.dist(feet, npc.rect.midbottom), npc) for npc in self.npcs if getattr(npc, "shop_tabs", None)]
        near = [(distance, npc) for distance, npc in near if distance < TALK_RANGE]
        return min(near, key=lambda pair: pair[0])[1] if near else None

    def check_merchant_interaction(self):
        """T: trade with the nearest shopkeeper in reach."""
        # Make sure we're in the right game state and have NPCs
        if self.game_state != GameState.OVERWORLD:
            return False
        keeper = self.nearest_merchant()
        if keeper is None:
            return False
        # Check for T key press
        keys = pygame.key.get_pressed()
        if keys[pygame.K_t]:
            print(f"Interacting with merchant: {keeper.name}")
            self.enter_merchant_mode(keeper)
            return True
        return False

    def close_shop(self):
        self.game_state = GameState.OVERWORLD

    def enter_merchant_mode(self, keeper):
        """Trade with this person"""
        if self.current_level and "name" in self.current_level:
            self.game_state = GameState.MERCHANT
        
            # Initialize merchant if needed
            self.initialize_merchant_system().open(keeper)

            return True
    
        return False

    def initialize_merchant_system(self):
        """Initialize or get the merchant system"""
        if not hasattr(self, 'merchant_system'):
            self.merchant_system = MerchantSystem(SCREEN_WIDTH, SCREEN_HEIGHT)
            self.merchant_system.game = self
    
        return self.merchant_system

    def handle_merchant_events(self, event):
        """Handle events for the merchant menu"""
        if self.game_state != GameState.MERCHANT:
            return False
    
        # Pass the event to the merchant system
        if hasattr(self, 'merchant_system'):
            return self.merchant_system.handle_event(event, self)
    
        return False

    def handle_events(self):
        """Process game events"""
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False
        
            # Decorating, or looking in the locker
            if self.home.mode and self.game_state == GameState.OVERWORLD:
                if event.type == pygame.KEYDOWN:
                    self.home.key(event.key)
                continue

            # First check if we're in any menu mode
            menu_open = self.menu_showing()
        
            if menu_open:
                # Handle menu navigation events
                if event.type == pygame.KEYDOWN:
                    # Tab key or number keys for switching tabs
                    if event.key == pygame.K_TAB:
                        self.open_tab((self.active_tab + 1) % 5)
                        return True
                    elif pygame.K_1 <= event.key <= pygame.K_5:
                        self.open_tab(event.key - pygame.K_1)
                        return True
            
                    # N to pick the next destination on the map
                    elif event.key == pygame.K_n and self.active_tab == 2:
                        self.nav.next_destination()
                        return True

                    # Up and down choose a quest
                    elif self.active_tab == 3 and self.quest_log.handle_key(event.key):
                        return True

                    # Save, load and quit
                    elif self.active_tab == 4 and self.settings.key(event.key):
                        return True

                    # Q to close menu
                    elif event.key == pygame.K_q:
                        self.close_menu()
                        return True
            
                    # Map navigation with arrow keys - only when on map tab
                    elif self.show_map and self.active_tab == 2:
                        # Initialize map_offset if it doesn't exist
                        if not hasattr(self, 'map_offset'):
                            self.map_offset = [0, 0]
                
                        # Move map with arrow keys
                        if event.key == pygame.K_LEFT:
                            self.map_offset[0] += 50  # Move map right (view left)
                            return True
                        elif event.key == pygame.K_RIGHT:
                            self.map_offset[0] -= 50  # Move map left (view right)
                            return True
                        elif event.key == pygame.K_UP:
                            self.map_offset[1] += 50  # Move map down (view up)
                            return True
                        elif event.key == pygame.K_DOWN:
                            self.map_offset[1] -= 50  # Move map up (view down)
                            return True
                        elif event.key == pygame.K_HOME:
                            # Reset map position
                            self.map_offset = [0, 0]
                            return True
            
                continue  # Menu is open, so skip the normal game keys
        
            # Regular event handling for game when menu is not open
            if event.type == pygame.KEYDOWN:
                # Writing your name: the letters go there. Not return: quick typing puts several keys in one frame
                if self.naming.key(event):
                    continue

                # Handle merchant events if in merchant mode
                if self.game_state == GameState.MERCHANT:
                    if self.handle_merchant_events(event):
                        return True
        
                # Special key combinations for save/load
                if event.key == pygame.K_F5:
                    # Quick save
                    if hasattr(self, 'save_system'):
                        self.save_system.quick_save()
                        return True
    
                if event.key == pygame.K_F9:
                    # Quick load
                    if hasattr(self, 'save_system'):
                        self.save_system.quick_load()
                        return True
    
                if event.key == pygame.K_F6:
                    # Save menu
                    self.game_state = GameState.SAVE_MENU
                    self.update_save_load_menus()
                    return True

                if event.key == pygame.K_F7:
                    # Load menu
                    self.game_state = GameState.LOAD_MENU
                    self.update_save_load_menus()
                    return True

                # Special handling for EVA mode
                if event.key == pygame.K_ESCAPE and self.current_level and self.current_level.get("name") == "ship_eva":
                    print("ESC pressed in EVA mode - returning to ship")
                    self.end_eva()
                    return True
        
                # Main menu Enter key handling
                if self.game_state == GameState.MAIN_MENU and event.key == pygame.K_RETURN:
                    print("Enter key pressed at main menu, transitioning to OVERWORLD")
                    self.game_state = GameState.OVERWORLD
                    return True

                # Story pages: E, Enter or Space turns the page
                if self.game_state == GameState.OVERWORLD and self.awakening.story:
                    if event.key in (pygame.K_e, pygame.K_RETURN, pygame.K_SPACE):
                        self.awakening.next_page()
                        return True

                # The save and load screens have their own keys, Esc and letters included
                if self.game_state in (GameState.SAVE_MENU, GameState.LOAD_MENU) and hasattr(self, 'save_load_menu'):
                    self.save_load_menu.handle_event(event, self)
                    return True

                # Handle escape key safely
                if event.key == pygame.K_ESCAPE:
                    if self.game_state == GameState.SPACE_TRAVEL:
                        # Ask for confirmation before exiting space mode
                        # For now, just go back to the last location
                        if self.current_level and 'name' in self.current_level:
                            self.load_location(self.current_level['name'])
                            self.game_state = GameState.OVERWORLD
                        else:
                            # Fallback to main menu
                            self.game_state = GameState.MAIN_MENU
                    elif self.game_state == GameState.MAIN_MENU:
                        return False
                    elif self.game_state == GameState.TRAVEL_MENU:
                        print("Escape from travel menu, returning to OVERWORLD")
                        self.game_state = GameState.OVERWORLD
                        return True
                    else:
                        self.game_state = GameState.MAIN_MENU
        
                # Safe travel menu input handling
                if self.game_state == GameState.TRAVEL_MENU:
                    try:
                        # Number keys 1-9
                        if pygame.K_1 <= event.key <= pygame.K_9:
                            index = event.key - pygame.K_1
                            print(f"Travel menu selection: index {index}")
                    
                            if 0 <= index < len(self.travel_options):
                                destination = self.travel_options[index]
                                print(f"Selected destination: {destination}")
                            
                                # First change state to avoid issues
                                self.game_state = GameState.OVERWORLD
                                
                                # Then initiate travel
                                success = self.travel_to_location(destination)
                                if not success:
                                    print(f"Travel to {destination} failed!")
                            else:
                                print(f"Invalid selection index: {index}")
                    except Exception as e:
                        print(f"ERROR in travel menu handling: {e}")
                        self.game_state = GameState.OVERWORLD  # Recover gracefully
                    return True
        
                # In space: Q opens the map, N picks the next destination
                if self.game_state == GameState.SPACE_TRAVEL:
                    if event.key == pygame.K_q:
                        self.active_tab = 2
                        self.show_map = True
                        return True
                    if event.key == pygame.K_n:
                        self.nav.next_destination()
                        return True

                # Open menu with Q key
                if event.key == pygame.K_q and self.game_state == GameState.OVERWORLD:
                    self.show_inventory = not self.show_inventory
                    if self.show_inventory:
                        self.active_tab = 0  # Items tab
                        self.show_map = False
                        self.show_quest_log = False
                    return True
                
                # B at home: move the furniture around
                if event.key == pygame.K_b and self.game_state == GameState.OVERWORLD:
                    if self.home.start_decorating():
                        return True

                # Paying the Mars bank, at the Shipyard Station charger
                if event.key == pygame.K_p and self.game_state == GameState.OVERWORLD:
                    if self.factions.pay_bank():
                        return True

                # CV's camera
                if event.key == pygame.K_c and self.game_state == GameState.OVERWORLD:
                    if self.freelance.photograph():
                        return True

                # Merchant interaction with T key
                if event.key == pygame.K_t and self.game_state == GameState.OVERWORLD:
                    if self.check_merchant_interaction():
                        return True
                
                # Direct E key handling for NPC interactions and exits
                if event.key == pygame.K_e and self.game_state == GameState.OVERWORLD:
                    if self.surface.here():
                        self.surface.use()
                        return True

                    # First check exit tiles
                    if self.buildings.use() or self.check_exit_collision():
                        return True
                    
                    # Then check NPC interactions
                    if self.talk_to_someone(residents=False):
                        return True

                    # Chargers, ore veins and the wreck
                    if self.awakening.use():
                        return True

                    # Neighbours walk about, so they come last: they never get between you and a charger
                    if self.talk_to_someone(residents=True):
                        return True

                    # Somebody behind a counter, when there's nothing nearer to use
                    if self.talk_across_counter():
                        return True

                    # Check for helm interaction in ship cabin
                    if self.current_level and self.current_level.get("name") == "ship_cabin":
                        self.check_ship_interactions()
                        return True
        
                # Handle dialogue key input
                if self.dialogue_manager.is_dialogue_active():
                    self.dialogue_manager.handle_key(event.key)
                    return True
    
            if event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1:  # Left click
                    if self.dialogue_manager.is_dialogue_active():
                        self.dialogue_manager.handle_click(event.pos)
                        return True
                    elif self.game_state == GameState.OVERWORLD:
                        # Check for NPC interaction if we're close enough
                        for npc in self.npcs:
                            if pygame.sprite.collide_rect(self.player, npc):
                                self.dialogue_manager.start_dialogue(npc, self.player)
                                self.game_state = GameState.DIALOGUE
                                return True
    
        return True

    def talk_to_someone(self, residents):
        """Start talking to whoever you're touching. Returns True if there was somebody."""
        touching = [npc for npc in self.npcs
                    if hasattr(npc, "resident") == residents and pygame.sprite.collide_rect(self.player, npc)]
        if not touching:
            return False
        # The nearest, when people stand close together, like the band on the Rocket's stage
        npc = min(touching, key=lambda npc: math.dist(npc.rect.center, self.player.rect.center))
        self.dialogue_manager.start_dialogue(npc, self.player)
        self.game_state = GameState.DIALOGUE
        return True

    def talk_across_counter(self):
        """Start talking to the nearest person within COUNTER_RANGE who has a counter, or another solid prop,
        between you and them. Returns True if there was somebody."""
        feet = self.player.rect.midbottom
        near = [npc for npc in self.npcs if math.dist(feet, npc.rect.midbottom) < COUNTER_RANGE
                and self.props.between(self.player.rect.center, npc.rect.center)]
        if not near:
            return False
        npc = min(near, key=lambda npc: math.dist(feet, npc.rect.midbottom))
        self.dialogue_manager.start_dialogue(npc, self.player)
        self.game_state = GameState.DIALOGUE
        return True
