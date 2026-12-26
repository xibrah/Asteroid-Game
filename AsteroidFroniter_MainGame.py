import pygame
import sys
import os
import math
import json

# Import game modules
from game_structure import GameState
from map_system import Level, Camera
from character_system import Player as PlayerCharacter, NPC as NPCCharacter
from dialogue_quest_system import DialogueManager, QuestManager
from space_travel_system import SystemMap, Location
from save_system import SaveSystem, SaveLoadMenu
from merchant_system import MerchantSystem
from navigation import Navigation, TRAVELS_WITH
from awakening import Awakening
from story_scenes import StoryScenes
from homestead import Homestead
from quest_log import QuestLog
from settings_page import SettingsPage
from residents import Residents
from factions import FactionPoints
from shops import Shops
from company import Company
from gifts import Gifts
from jobs import Jobs
from buildings import Buildings
from closed_ways import ClosedWays
from home import Home
from props import Props
from music import Music
from stacked_places import StackedPlaces
from surface import Surface
from gun_range import GunRange
from gun_rules import GunRules
import art
from screens import Screens, FPS, SCREEN_HEIGHT, SCREEN_WIDTH, TILE_SIZE
from spacewalk import Spacewalk
from places import Places

# Initialize Pygame
pygame.init()

# Game constants
TALK_RANGE = TILE_SIZE * 2.5     # How far T reaches to a shopkeeper: across a counter
COUNTER_RANGE = TILE_SIZE * 3    # How far E reaches across a counter: two tiles along it, too

# Set up the display - pure Pygame, no OpenGL
screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
pygame.display.set_caption("Asteroid Frontier")
clock = pygame.time.Clock()

# Create asset directories if they don't exist
os.makedirs('assets/images', exist_ok=True)
os.makedirs('assets/maps', exist_ok=True)
os.makedirs('assets/dialogues', exist_ok=True)
os.makedirs('assets/quests', exist_ok=True)
os.makedirs('assets/items', exist_ok=True)
os.makedirs('assets/icons', exist_ok=True)
os.makedirs('saves', exist_ok=True)

class AsteroidFrontier(Screens, Spacewalk, Places):
    @property
    def screen(self):
        """The window. screens.py draws on it."""
        return screen

    def __init__(self):
        self.screen_width = SCREEN_WIDTH
        self.screen_height = SCREEN_HEIGHT
        self.game_state = GameState.MAIN_MENU
        self.player = PlayerCharacter("New_Droid", x=SCREEN_WIDTH // 2, y=SCREEN_HEIGHT // 2)
        
        # Set up camera
        self.camera = Camera(SCREEN_WIDTH, SCREEN_HEIGHT)

        # Create game systems
        self.dialogue_manager = DialogueManager(SCREEN_WIDTH, SCREEN_HEIGHT)
        self.quest_manager = QuestManager()

        # Initialize empty objects for safety
        self.current_level = None
        self.npcs = pygame.sprite.Group()
        
        # Load game data from files
        self.locations_data = self.load_locations()
        self.items_data = self.load_items()
        
        # Create solar system map
        self.system_map = self.create_system_map()
        self.nav = Navigation(self.system_map.locations, self.map_locations)
        
        # The ship, its cargo and the space around it
        self.create_space_travel()
        
        # A new game opens in the wreck, with nothing
        self.ship_upgrades = {}      # Upgrade id -> level bought
        self.awakening = Awakening(self)
        self.scenes = StoryScenes(self)
        self.dialogue_manager.story = self.scenes
        self.homestead = Homestead(self)
        self.quest_log = QuestLog(self)
        self.residents = Residents(self)
        self.factions = FactionPoints(self)
        self.shops = Shops(self)
        self.gifts = Gifts(self)
        self.company = Company(self)
        self.jobs = Jobs(self)
        self.buildings = Buildings(self)
        self.closed_ways = ClosedWays(self)
        self.home = Home(self)
        self.props = Props(self)
        self.music = Music(self)
        self.floors = StackedPlaces(self)
        self.surface = Surface(self)
        self.gun_range = GunRange(self)
        self.gun_rules = GunRules(self)
        self.people_artist = art.PeopleArtist()
        art.dress_player(self.player)
        self.player.credits = 0
        self.docked_location = "crash_site"

        # Try to load initial player location - use a fallback to ensure we have a valid current_level
        success = self.load_location("crash_site")
        if not success or not self.current_level:
            # Create a minimal default level if loading failed
            self.create_default_level()
        
        self.near_exit = False  # Track if player is near an exit
        self.near_helm = False  # Track if player is near the helm
    
        self.near_repair = False  # Track if player is near a repair point
        self.current_repair_point = None
        
        # UI elements
        self.font = pygame.font.Font(None, 24)
        
        # Menu system
        self.active_tab = 0  # 0: Items, 1: Self, 2: Map, 3: Quests, 4: Settings
    
        # Game flags
        self.show_inventory = False
        self.show_map = False
        self.show_quest_log = False
        self.show_settings = False

        # Turn on saving/loading (F5/F6/F7/F9); this was written but never called
        self.add_save_system()
        self.settings = SettingsPage(self)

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

    @property
    def collected_resources(self):
        """The ore you're carrying. There is only one pile, kept by the asteroid field."""
        return self.space_travel.asteroid_field.collected_resources

    @collected_resources.setter
    def collected_resources(self, resources):
        self.space_travel.asteroid_field.collected_resources = resources

    @property
    def cargo_limit(self):
        """How much ore fits in that pile. The Cargo Holds upgrade raises it."""
        return self.space_travel.ship.cargo_capacity

    def load_items(self):
        """Load item data from JSON file"""
        try:
            with open(os.path.join('assets', 'items', 'items.json'), 'r') as file:
                data = json.load(file)
                return data["items"]
        except (FileNotFoundError, json.JSONDecodeError) as e:
            print(f"Error loading items: {e}")
            return []

    def create_system_map(self):
        """Create the solar system map with locations in realistic orbital patterns"""
        system_map = SystemMap(2000, 2000)
    
        # Map center point (Sun position)
        center_x, center_y = 1000, 1000
    
        # Locations with radial orbital positions
        # Format: id, name, faction, orbital_radius, angle_degrees
        locations = [
            # Inner system
            {"id": "mercury", "name": "Mercury", "faction": "earth", "radius": 150, "angle": 30},
            {"id": "venus", "name": "Venus", "faction": "earth", "radius": 250, "angle": 135},
            {"id": "earth", "name": "Earth", "faction": "earth", "radius": 350, "angle": 210},
            {"id": "luna", "name": "Luna", "faction": "earth", "radius": 380, "angle": 225},
            {"id": "mars", "name": "Mars", "faction": "mars", "radius": 450, "angle": 315},
        
            # Asteroid Belt (at various angles to show belt distribution)
            {"id": "ceres", "name": "Ceres", "faction": "earth", "radius": 650, "angle": 45},
            {"id": "vesta", "name": "Vesta", "faction": "earth", "radius": 600, "angle": 160},
            {"id": "psyche", "name": "Psyche", "faction": "mars", "radius": 680, "angle": 270},
            {"id": "pallas", "name": "Pallas", "faction": "pallas", "radius": 710, "angle": 330},
        
            # Outer system
            {"id": "jupiter", "name": "Jupiter", "faction": "independent", "radius": 850, "angle": 80},
            {"id": "saturn", "name": "Saturn", "faction": "independent", "radius": 1000, "angle": 200}
        ]
    
        # Store the locations for space travel use
        self.map_locations = {}
    
        # Add locations to map
        for loc in locations:
            # Calculate cartesian coordinates from orbital parameters
            angle_rad = math.radians(loc["angle"])
            x = center_x + loc["radius"] * math.cos(angle_rad)
            y = center_y + loc["radius"] * math.sin(angle_rad)
        
            location = Location(loc["name"], f"{loc['name']} - {loc['faction']} control", 
                              f"{loc['id']}_map.csv", position=(x, y), faction=loc["faction"])
        
            system_map.add_location(loc["id"], location)
        
            # Store reference for space travel - scale up coordinates for the space mode
            self.map_locations[loc["id"]] = {
                "name": loc["name"],
                "color": self.get_faction_color(loc["faction"]),
                "faction": loc["faction"],
                "radius": loc["radius"],  # Orbit, used by navigation.py
                "angle": loc["angle"]
            }
    
        # Add orbital rings to the map
        system_map.orbital_rings = [150, 250, 350, 450, 650, 850, 1000]
    
        # Add connections between locations
        for loc_id, connections in {
            # Inner system connections
            "earth": ["luna", "mars", "venus"],
            "luna": ["earth"],
            "mars": ["earth", "psyche", "ceres"],
        
            # Asteroid belt connections
            "ceres": ["mars", "vesta", "psyche"],
            "psyche": ["mars", "pallas", "vesta", "ceres"],
            "vesta": ["ceres", "psyche"],
            "pallas": ["psyche"],
        
            # Outer system connections
            "jupiter": ["saturn"],
            "saturn": ["jupiter"]
        }.items():
            location = system_map.locations.get(loc_id)
            if location:
                for conn in connections:
                    dest = system_map.locations.get(conn)
                    if dest:
                        # Calculate distance based on positions
                        dx = location.position[0] - dest.position[0]
                        dy = location.position[1] - dest.position[1]
                        distance = int(math.sqrt(dx*dx + dy*dy))
                        location.add_connection(conn, distance)
    
        # Set player location - start at Earth, Luna, or Mars
        system_map.set_player_location("mars")
    
        return system_map
    
    def get_faction_color(self, faction):
        """Get color based on faction"""
        if faction == "earth":
            return (0, 100, 255)  # Blue for Earth
        elif faction == "mars":
            return (255, 100, 0)  # Red-orange for Mars
        elif faction == "pallas":
            return (150, 0, 150)  # Purple for Pallas
        else:
            return (200, 200, 200)  # Default gray for neutrals

    def create_space_travel(self):
        """Set up the ship and the places it can fly to"""
        from space_travel import SpaceTravel
        self.space_travel = SpaceTravel(SCREEN_WIDTH, SCREEN_HEIGHT)
        self.space_travel.nav = self.nav
        self.space_travel.game = self      # Its faction ships know your points
        for loc_id, loc_data in self.map_locations.items():
            self.space_travel.add_location(loc_id, loc_data["name"], loc_data["color"])

    def enter_space(self):
        """Transition to space mode"""
        print("Entering space travel mode")
    
        try:
            # Start beside the place we were docked at, or where we left the ship
            self.space_travel.ship_pos = self.nav.launch_position(self.docked_location)
            self.space_travel.ship_velocity = [0, 0]
            self.docked_location = None

            # Set game state
            self.game_state = GameState.SPACE_TRAVEL
            print("Space travel mode activated successfully")
            return True
        
        except Exception as e:
            print(f"ERROR initializing space travel: {e}")
            return False
            
            # Maybe show message or add reward?

    def check_docking_proximity(self):
        """Check if the player's ship is close enough to dock at a location"""
        if self.game_state != GameState.SPACE_TRAVEL or not hasattr(self, 'space_travel'):
            return None
        
        # Check if the space_travel system has a near_location attribute
        if hasattr(self.space_travel, 'near_location') and self.space_travel.near_location:
            return self.space_travel.near_location
        
        return None

    def dock_at_location(self, location_id):
        """Dock at a location from space mode"""
        print(f"Docking at {location_id}")
    
        # First enter the ship cabin
        success = self.enter_ship_cabin()
    
        # Store the destination for when player uses the exit
        self.docked_location = self.nav.landing_place(location_id)
    
        return success
        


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

    def fire_ship_weapon(self):
        """Fire the ship's weapon in space mode"""
        if not hasattr(self, 'space_travel') or not self.space_travel:
            return False
            
        # Check cooldown
        current_time = pygame.time.get_ticks()
        if hasattr(self, 'last_weapon_fire_time') and current_time - self.last_weapon_fire_time < 250:
            # Weapon on cooldown
            return False
            
        # Update last fire time
        self.last_weapon_fire_time = current_time
        
        # Get ship position and angle
        ship_x = self.space_travel.ship_pos[0]
        ship_y = self.space_travel.ship_pos[1]
        ship_angle = self.space_travel.ship_angle
        
        # Call fire weapon if method exists
        if hasattr(self.space_travel, 'fire_weapon'):
            self.space_travel.fire_weapon(ship_x, ship_y, ship_angle)
            return True
            
        return False
    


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
    
    def update_save_load_menus(self):
        """Initialize or update the save/load menu system"""
        if not hasattr(self, 'save_load_menu'):
            self.save_load_menu = SaveLoadMenu(SCREEN_WIDTH, SCREEN_HEIGHT)
    
        # Refresh save list when entering menu
        if self.game_state in [GameState.SAVE_MENU, GameState.LOAD_MENU]:
            if not hasattr(self, '_last_menu_state') or self._last_menu_state != self.game_state:
                self.save_load_menu.refresh_save_list(self)
                self._last_menu_state = self.game_state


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
    
    def begin_chapter_four(self):
        """Your home has power. The buildings in town are open now, and the neighbours turn up."""
        self.shops.remember("chapter_four")
        self.awakening.story += self.shops.words["opening"]
        self.residents.arrive()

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

    def update(self, dt):
        """Update game state"""
        self.factions.update(dt)
        self.music.update(dt)

        # Planets keep moving unless the game is paused by a menu
        paused = self.menu_showing()
        if not paused and self.game_state not in [GameState.MAIN_MENU, GameState.SAVE_MENU, GameState.LOAD_MENU]:
            self.nav.update(dt)

        # The quest banner's time runs while you play, but not in menus or while reading
        playing = self.game_state == GameState.SPACE_TRAVEL or (
            self.game_state == GameState.OVERWORLD and not self.awakening.story)
        if playing and not paused:
            self.quest_log.update(dt)

        if self.game_state == GameState.OVERWORLD:
            # Update player (only if menu is not open)
            keys = pygame.key.get_pressed()
        
            # Check if any UI menu is open before processing movement input
            menu_open = self.menu_showing()

            if self.awakening.story:
                pass  # Wait while the player reads
            elif self.home.mode:
                self.awakening.notice_time -= dt     # Standing still while decorating or at the locker
            elif not menu_open:
                # Only update player position if no menu is open
                if self.surface.here():
                    self.surface.update(keys, dt)
                elif self.current_level and "walls" in self.current_level:
                    before = self.player.rect.topleft
                    self.player.update(keys, dt, self.floors.walls())
                    self.floors.step(before)
                else:
                    # Fallback if no current level or walls
                    self.player.update(keys, dt, None)
                self.awakening.update(dt)
                self.residents.update(dt)
                self.gun_rules.update(dt)
                self.update_hints()
            else:
                # Handle map navigation if map tab is open and arrow keys are pressed
                if self.show_map and self.active_tab == 2:  # Map tab is active
                    # Initialize map_offset if it doesn't exist
                    if not hasattr(self, 'map_offset'):
                        self.map_offset = [0, 0]
                
                    # Move map with arrow keys
                    if keys[pygame.K_LEFT]:
                        self.map_offset[0] += 20  # Move map right (view left)
                    if keys[pygame.K_RIGHT]:
                        self.map_offset[0] -= 20  # Move map left (view right)
                    if keys[pygame.K_UP]:
                        self.map_offset[1] += 20  # Move map down (view up)
                    if keys[pygame.K_DOWN]:
                        self.map_offset[1] -= 20  # Move map up (view down)
                    if keys[pygame.K_HOME]:
                        # Reset map position
                        self.map_offset = [0, 0]
            
            # Check specifically for EVA mode
            if self.current_level and self.current_level.get("name") == "ship_eva":
                self.check_repair_interaction()  # This should check for the E key

        elif self.game_state == GameState.DIALOGUE:
            # Check if dialogue has ended
            if not self.dialogue_manager.is_dialogue_active():
                self.game_state = GameState.OVERWORLD
                #Make sure any "held" keys don't carry over
                pygame.event.clear()  # Clear any queued events

        elif self.game_state == GameState.SPACE_TRAVEL:
            # Update space travel
            if paused:
                return

            keys = pygame.key.get_pressed()  # Get current keys
            
            # Handle ship movement
            self.space_travel.update(keys, dt)
            self.nav.ship_pos = list(self.space_travel.ship_pos)
            if self.space_travel.fleet.shot_down:
                burned = self.space_travel.fleet.shot_down == "sun"
                self.space_travel.fleet.shot_down = False
                self.awakening.shot_down(burned)
                return  # Hull gone: towed to a dock
            self.awakening.fly(dt)
            if self.game_state != GameState.SPACE_TRAVEL:
                return  # Ran out of power, and was towed
    
            # Check for location proximity - both for display and docking
            near_location = self.check_docking_proximity()
    
            # Show docking prompt if near a location
            if near_location:
                # Show docking prompt (handled in draw)
        
                # Check for E key to dock
                if keys[pygame.K_e]:
                    # Only dock if we haven't recently pressed E (to avoid multiple dockings)
                    current_time = pygame.time.get_ticks()
                    if not hasattr(self, 'last_dock_attempt') or current_time - self.last_dock_attempt > 500:
                        self.last_dock_attempt = current_time
                        print(f"Docking at location: {near_location}")
                        self.dock_at_location(near_location)
                        return
    
            # Handle weapon firing with spacebar
            if keys[pygame.K_SPACE]:
                self.fire_ship_weapon()


def main():
    """Main game loop"""
    # Create the game
    game = AsteroidFrontier()
    
    # Game loop
    running = True
    while running:
        # Get delta time
        dt = clock.tick(FPS) / 1000.0
        
        # Handle events
        event_result = game.handle_events()
        if event_result is False:  # Check if event handling requests exit
            running = False
        
        # Update game state
        game.update(dt)
        
        # Draw everything
        game.draw()
    
    # Clean up
    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()