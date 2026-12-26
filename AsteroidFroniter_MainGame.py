import pygame
import sys
import os
import random
import math
import json

# Import game modules
from game_structure import GameState, Player
from map_system import Level, Tile, Camera
from character_system import Character, Player as PlayerCharacter, NPC as NPCCharacter
from dialogue_quest_system import DialogueManager, QuestManager
from item_inventory import Inventory, ItemFactory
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
import factions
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
import surface
from surface import Surface
import gun_range
from gun_range import GunRange
from gun_rules import GunRules
import art

# Initialize Pygame
pygame.init()

# Game constants
SCREEN_WIDTH = 1024
SCREEN_HEIGHT = 768
TILE_SIZE = 32
TALK_RANGE = TILE_SIZE * 2.5     # How far T reaches to a shopkeeper: across a counter
COUNTER_RANGE = TILE_SIZE * 3    # How far E reaches across a counter: two tiles along it, too
FPS = 60

# Colors
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
RED = (255, 0, 0)
BLUE = (0, 0, 255)
SPACE_BG = (5, 5, 20)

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

class AsteroidFrontier:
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
        self.npcs_data = self.load_npcs()
        self.locations_data = self.load_locations()
        self.quests_data = self.load_quests()
        self.items_data = self.load_items()
        
        # Create solar system map
        self.system_map = self.create_system_map()
        self.nav = Navigation(self.system_map.locations, self.map_locations)
        
        # The ship, its cargo and the space around it
        self.create_space_travel()
        self.in_space_mode = False
        
        # Create locations
        self.locations = self.create_locations()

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
        self.menu_open = False  # Track if the menu is open
    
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

    def load_npcs(self):
        """Load NPC data from JSON file"""
        try:
            with open(os.path.join('assets', 'dialogues', 'npcs.json'), 'r') as file:
                data = json.load(file)
                return data["npcs"]
        except (FileNotFoundError, json.JSONDecodeError) as e:
            print(f"Error loading NPCs: {e}")
            return []

    def is_away(self, npc_data):
        """People can leave for a while. "away" in npcs.json is two story flags: gone after the first, back after the second."""
        gone, back = npc_data.get("away", (None, None))
        return self.scenes.happened(gone) and not self.scenes.happened(back)

    def load_npcs_from_json(self, location_id):
        """Load NPCs for a location from the npcs.json file"""
        try:
            with open(os.path.join('assets', 'dialogues', 'npcs.json'), 'r') as file:
                data = json.load(file)
            
            npcs_data = data.get("npcs", [])
            location_npcs = pygame.sprite.Group()
        
            # Find NPCs for this location
            for npc_data in npcs_data:
                position = npc_data.get("position", {})
                if position.get("location") == location_id and not self.is_away(npc_data):
                    # Get NPC position: the number on the map if they have one, so the map can move them
                    x = position.get("x", 0)
                    y = position.get("y", 0)
                    spots = self.current_level.get("npc_positions", {}) if self.current_level else {}
                    if position.get("map_number") in spots:
                        x, y = spots[position["map_number"]]
                    floor = 0
                    if self.floors.here():
                        spot = self.floors.spot(position)
                        if not spot:
                            continue     # Behind a wall you haven't found
                        x, y, floor = spot
                
                    # Get dialogue
                    dialogue_data = npc_data.get("dialogue", {})
                    default_dialogue = dialogue_data.get("default", ["Hello."])
                
                    # Create NPC
                    npc = NPCCharacter(npc_data.get("name", "Unknown"), 
                                      x=x, 
                                      y=y, 
                                      dialogue=default_dialogue)
                
                    # Set faction
                    npc.faction = npc_data.get("faction", "independent")
                
                    # Set full dialogue data for proper conversations
                    npc.full_dialogue = dialogue_data

                    # Shops: the pages, and what's on the goods page. Not has_shop: that adds a menu to talking
                    npc.id = npc_data["id"]
                    npc.floor = floor
                    npc.shop_tabs = npc_data.get("shop_tabs", [])
                    npc.shop_name = npc_data.get("shop_name", "")
                    npc.shop_inventory = npc_data.get("shop_inventory", [])

                    # Gifts: only humans eat and drink
                    npc.human = npc_data.get("human", False)
                    npc.likes = npc_data.get("likes", [])
                    npc.thanks = npc_data.get("thanks", "")

                    # Singers: the song, and what the band plays while you talk to them (music.py)
                    npc.song = npc_data.get("song")
                    npc.song_while_talking = npc_data.get("song_while_talking")
                    npc.song_bpm = npc_data.get("song_bpm", 0)               # Beats a minute, and when the first one
                    npc.song_first_beat = npc_data.get("song_first_beat", 0)  # is, in seconds: VR moves the band to them
                    npc.plays_along = npc_data.get("plays_along", False)     # In the band
                    if npc_data.get("layers"):     # Built from the neighbours' pictures: body, clothes, hair
                        npc.layers = npc_data["layers"]
                    if npc_data.get("picture"):    # Somebody else's picture in assets/art/characters, not their id's
                        npc.picture = npc_data["picture"]
                    art.dress_person(npc, npc_data.get("color", (150, 150, 160)), npc_data.get("marker"), npc.human)
                
                    # Add to group
                    location_npcs.add(npc)
                    print(f"Loaded NPC from JSON: {npc.name}")
        
            return location_npcs
    
        except Exception as e:
            print(f"Error loading NPCs from JSON: {e}")
            return pygame.sprite.Group()

    def load_locations(self):
        """Load location data from JSON file"""
        try:
            with open(os.path.join('assets', 'maps', 'locations.json'), 'r') as file:
                data = json.load(file)
                return data["locations"]
        except (FileNotFoundError, json.JSONDecodeError) as e:
            print(f"Error loading locations: {e}")
            return []

    def load_quests(self):
        """Load quest data from JSON file"""
        try:
            with open(os.path.join('assets', 'quests', 'quests.json'), 'r') as file:
                data = json.load(file)
                return data["quests"]
        except (FileNotFoundError, json.JSONDecodeError) as e:
            print(f"Error loading quests: {e}")
            return []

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

    def create_locations(self):
        """Create detailed location information"""
        locations = {}
        
        # Psyche Township
        locations["psyche_township"] = {
            "map_file": "psyche_township.csv",
            "npcs": [
                {
                    "name": "Stella",
                    "x": 10,
                    "y": 8,
                    "dialogue": ["Welcome to Psyche Township!", "I'm Governor Stella Vega."],
                    "quest": None
                },
                {
                    "name": "Gus",
                    "x": 15,
                    "y": 12,
                    "dialogue": ["As mayor, I'm trying to keep the peace here.", "The Earth garrison is causing trouble."],
                    "quest": {
                        "id": "q001",
                        "title": "Supply Run",
                        "description": "Collect supplies for the township.",
                        "objectives": ["Collect 5 supply crates"],
                        "reward_credits": 100,
                        "reward_xp": 50
                    }
                },
                {
                    "name": "#27",
                    "x": 9,
                    "y": 8,
                    "dialogue": ["Unit designation 27 acknowledges your presence.", "Security protocols are active."],
                    "quest": None
                }
            ],
            "items": [
                {"id": "medkit", "x": 12, "y": 10, "quantity": 1},
                {"id": "space_pistol", "x": 18, "y": 15, "quantity": 1}
            ],
            "services": ["shop", "repair", "inn"]
        }
        
        # Rusty Rocket (on Ceres)
        locations["rusty_rocket"] = {
            "map_file": "rusty_rocket.csv",
            "npcs": [
                {
                    "name": "Ruby",
                    "x": 8,
                    "y": 5,
                    "dialogue": ["Welcome to The Rusty Rocket!", "We offer the finest hospitality in the Belt."],
                    "quest": None
                },
                {
                    "name": "CV",
                    "x": 15,
                    "y": 7,
                    "dialogue": ["Looking for news? I've got stories from all over the system.", "Just don't believe everything Earth tells you."],
                    "quest": {
                        "id": "q002",
                        "title": "The Truth Behind the News",
                        "description": "Help CV gather information for his next exposé.",
                        "objectives": ["Record 3 garrison conversations"],
                        "reward_credits": 150,
                        "reward_xp": 75
                    }
                }
            ],
            "items": [
                {"id": "energy_pack", "x": 10, "y": 12, "quantity": 2}
            ],
            "services": ["inn", "drinks"]
        }
        
        return locations
    
    def load_location(self, location_id):
        """Load a specific location's map and NPCs"""
        print(f"Loading location: {location_id}")
        location_id = self.surface.leads_to(location_id)     # The old crash site is part of the surface
    
        try:
            # Special handling for ship cabin
            if location_id == "ship_cabin":
                # Load the ship cabin map file
                map_file = "mvp_ship_cabin.csv"
                level = Level(location_id, map_file, SCREEN_WIDTH, SCREEN_HEIGHT, TILE_SIZE)
                self.current_level = level.get_data()
            elif location_id == surface.NAME:
                self.current_level = self.surface.level()     # Open ground, with no tiles
            else:
                # Check if location exists in our data
                location_data = None
                for loc in self.locations_data:
                    if loc.get('id') == location_id:
                        location_data = loc
                        break
            
                # Get map file name
                map_file = f"{location_id}.csv" # Use .csv extension
                if location_data and 'map_file' in location_data:
                    map_file = location_data['map_file']
            
                if location_data and "floors" in location_data:
                    self.current_level = self.floors.load(location_data)
                else:
                    # Load map using Level class
                    level = Level(location_id, map_file, SCREEN_WIDTH, SCREEN_HEIGHT, TILE_SIZE)
                    self.current_level = level.get_data()
        
            # Place player at starting position
            if hasattr(self, 'player') and "player_start" in self.current_level:
                # First, ensure we have a valid start position
                if self.current_level["player_start"][0] > 0 and self.current_level["player_start"][1] > 0:
                    self.player.rect.x = self.current_level["player_start"][0]
                    self.player.rect.y = self.current_level["player_start"][1]
                    print(f"Placing player at start position: ({self.player.rect.x}, {self.player.rect.y})")
                else:
                    # Fallback: Place player in the center of the map
                    self.player.rect.x = self.current_level["width"] // 2
                    self.player.rect.y = self.current_level["height"] // 2
                    print(f"Using fallback player position: ({self.player.rect.x}, {self.player.rect.y})")

            self.furnish(location_id)     # Before the neighbours: props change where they can walk
            self.people_artist.forget()
            self.awakening.arrive()
            self.residents.arrive()
            self.home.arrive()
            if location_id == surface.NAME:
                self.surface.arrive()
            if location_id == gun_range.NAME:
                self.gun_range.arrive()
            self.gun_rules.arrive()

            return True

        except Exception as e:
            print(f"ERROR in load_location: {e}")
            self.create_default_level()
            return False  # Still return False to indicate failure

    def furnish(self, location_id):
        """The people, pictures and props of a place, on every floor it has."""
        # Load NPCs from JSON
        self.npcs = self.floors.share_out(self.load_npcs_from_json(location_id))

        # Update camera with map size
        self.camera.set_map_size(self.current_level["width"], self.current_level["height"])
        for _ in self.floors.each():
            art.dress(self.current_level)
            self.props.arrive()     # On an upper floor, only the props that say so
            self.closed_ways.arrive()

    def create_default_level(self):
        """Create a simple default level as fallback"""
        print("Creating default level")
        
        # Create a simple level with a room
        level = Level("default", None, SCREEN_WIDTH, SCREEN_HEIGHT, TILE_SIZE)
        self.current_level = level.get_data()
        self.npcs = pygame.sprite.Group()
        
        # Place player in center
        self.player.rect.x = SCREEN_WIDTH // 2
        self.player.rect.y = SCREEN_HEIGHT // 2
        
        # Update camera
        self.camera.set_map_size(self.current_level["width"], self.current_level["height"])
    





    def check_exit_collision(self):
        """Check if player is colliding with an exit tile"""
        # Make sure we have a valid current_level object
        if self.current_level is None:
            self.near_exit = False
            return False
        
        # Make sure we have the objects sprite group
        if "objects" not in self.current_level or not self.current_level["objects"]:
            return False
    
        # Get all exit objects
        exits = [obj for obj in self.current_level["objects"] if hasattr(obj, 'is_exit')]
    
        if not exits:
            self.near_exit = False
            return False
    
        # Check each exit tile
        for exit_tile in exits:
            # Calculate distance to exit
            dx = self.player.rect.centerx - exit_tile.rect.centerx
            dy = self.player.rect.centery - exit_tile.rect.centery
            distance = math.sqrt(dx**2 + dy**2)
        
            # If within interaction range
            if distance < TILE_SIZE * 1.5:
                self.near_exit = True
            
                # Only show travel menu if E key is pressed
                keys = pygame.key.get_pressed()
                if keys[pygame.K_e]:
                    # Special handling for ship cabin
                    if self.current_level and self.current_level.get("name") == "ship_cabin":
                        print("Exit from ship cabin detected")
                        self.process_ship_cabin_exit()
                        return True
                    else:
                        # Regular travel for other locations
                        print("E key pressed, showing travel menu")
                        self.show_travel_options()
                        return True
            
                # Display hint even if E is not pressed
                return False
    
        # Not near any exit
        self.near_exit = False
        return False

    def show_travel_options(self):
        """Show available travel destinations"""
        self.game_state = GameState.TRAVEL_MENU
        self.travel_options = self.get_available_destinations()
        print(f"Travel options: {self.travel_options}")
        
    def get_available_destinations(self):
        """Get a list of locations the player can travel to from the current location"""
        valid_destinations = []
    
        # Get current location ID
        current_location_id = self.current_level.get('name') if self.current_level else None
        if not current_location_id:
            print("Warning: No current location found")
            return valid_destinations
    
        print(f"Finding destinations from: {current_location_id}")
    
        # Special handling for ship cabin
        if current_location_id == "ship_cabin":
            # If docked, player can disembark to the docked location
            if hasattr(self, 'docked_location') and self.docked_location:
                # Some worlds have more than one place to land, once your ship flies
                berths = self.nav.berths(self.docked_location) if self.awakening.ship_flies() else [self.docked_location]
                valid_destinations.extend(berths)
                print(f"Can disembark to: {berths}")
                if self.surface.exits_from_ship():
                    valid_destinations.append(surface.NAME)
            # Always add EVA option from ship cabin
            valid_destinations.append("eva")
            print("Can perform EVA")
            return valid_destinations
    
        # Find current location in data
        current_location = None
        for loc in self.locations_data:
            if loc.get('id') == current_location_id:
                current_location = loc
                break
    
        # If location found in data, use its connections
        if current_location and 'connected_locations' in current_location:
            # Get all connected locations
            for connected_id in current_location.get('connected_locations', {}).keys():
                # Verify the destination map file exists before adding it as an option
                for loc in self.locations_data:
                    if loc.get('id') == connected_id:
                        map_file = loc.get('map_file', f"{connected_id}.csv")
                        map_path = os.path.join('assets', 'maps', map_file)
                    
                        if os.path.exists(map_path) or connected_id == "space":
                            valid_destinations.append(connected_id)
                            print(f"Valid destination found: {connected_id}")
                        else:
                            print(f"Warning: Map file not found for {connected_id}: {map_path}")
        else:
            # Use hardcoded connections if not found in data
            default_connections = {
                "psyche_township": ["shipyard_station", "ship_cabin"],
                "shipyard_station": ["psyche_township", "ship_cabin"],
                "rusty_rocket": ["ceres_port"],
                "ceres_port": ["rusty_rocket", "ship_cabin"],
                "pallas_wardenhouse": ["the_core_museum", "ship_cabin"],
                "the_core_museum": ["pallas_wardenhouse", "ship_cabin"]
            }
        
            # Check the default connections (only add ones that exist)
            if current_location_id in default_connections:
                for dest_id in default_connections[current_location_id]:
                    # Verify map file exists (except for special locations)
                    if dest_id in ["ship_cabin", "space", "eva"] or os.path.exists(os.path.join('assets', 'maps', f"{dest_id}.csv")):
                        valid_destinations.append(dest_id)
                        print(f"Valid default destination: {dest_id}")
    
        # Walking only takes you around the same place: Psyche's township and shipyard, Ceres, Pallas.
        # Anywhere further is by ship. If you're somehow stuck on Psyche, the township is the way out.
        here = self.body_of(current_location_id)
        if not valid_destinations and current_location_id != "psyche_township" and here == "psyche":
            valid_destinations.append("psyche_township")
            print("No valid destinations found - adding psyche_township as failsafe")
    
        # Your ship, if it's docked here: not one docked on another world
        if not self.awakening.ship_flies():
            # Until it's repaired, your ship is the wreck outside the township
            if current_location_id == "psyche_township":
                valid_destinations.append("crash_site")
        elif "ship_cabin" not in valid_destinations and current_location_id != "ship_cabin" and \
                current_location_id != "rusty_rocket" and \
                self.body_of(getattr(self, "docked_location", None)) == here:     # From the Rocket, walk back to the port
            valid_destinations.append("ship_cabin")
            print("Added ship_cabin as destination")
        if self.awakening.ship_flies() and current_location_id == "psyche_township":
            # The ground where it lay is a place to mine
            valid_destinations.append("old_crash_site")
        if self.surface.exits_from(current_location_id):
            valid_destinations.append(surface.NAME)
    
        print(f"Available destinations: {valid_destinations}")
        return valid_destinations
    
    def body_of(self, location_id):
        """The world a place is on, such as "psyche" or "ceres". A building is on its town's world,
        and Luna, which goes round with Earth, counts as Earth."""
        place = next((loc for loc in self.locations_data if loc.get("id") == location_id), {})
        if place.get("inside"):
            return self.body_of(place["inside"])
        dot = self.nav.place_for(location_id) if location_id else None
        return TRAVELS_WITH.get(dot, dot)

    def travel_to_location(self, location_id):
        """Travel to a new location with special handling for ship-related destinations"""
        print(f"Attempting to travel to {location_id}")
    
        # Special handling for ship cabin
        if location_id == "ship_cabin":
            # Going to ship
            print("Boarding the ship")
            self.enter_ship_cabin()
            return True
    
        # Special handling for EVA
        if location_id == "eva":
            print("Starting EVA operation")
            return self.perform_eva()
    
        # Special handling for space
        if location_id == "space":
            # This should now be handled at the helm console in the ship
            print("Warning: Space travel should be initiated from the ship's helm")
            return False
    
        # Check if we're in the ship cabin and trying to disembark
        if self.current_level and self.current_level.get("name") == "ship_cabin":
            if self.docked_location and location_id in self.get_available_destinations():
                if location_id == surface.NAME:
                    self.surface.set_out()
                    return self.load_location(location_id)     # Down the ladder. The ship stays where it stands

                # Disembarking to the docked location
                print(f"Disembarking to {location_id}")
            
                # Store the destination before we load the location. The ship is at that berth now
                destination = self.docked_location = location_id
            
                # The ship stays docked here while we're away
            
                # Load the location
                success = self.load_location(destination)
                return success
            else:
                # If we're trying to go somewhere we're not docked, we need to go to space first
                print("Cannot travel directly to that location - not docked there")
                return False
    
        # For all other cases, verify this is a valid destination
        available_destinations = self.get_available_destinations()
        if location_id not in available_destinations:
            print(f"Error: {location_id} is not a valid destination")
            return False
    
        # Regular location loading
        if location_id == surface.NAME:
            self.surface.set_out()
        success = self.load_location(location_id)
    
        if success:
            # Your ship stays where you landed it. Until it flies, though, "docked" only says where you are, and
            # the first time you walk away from the crash site with it mended, it's brought to the township
            if not self.awakening.ship_flies() or self.docked_location == "crash_site":
                self.docked_location = location_id
        
            # Reset game state
            self.game_state = GameState.OVERWORLD
            print(f"Successfully traveled to {location_id}")
            return True
        else:
            print(f"Failed to travel to {location_id}")
            return False

    def process_ship_cabin_exit(self):
        """Handle exits from the ship cabin"""
        print("Processing ship cabin exit")
        # Always show travel menu when exiting ship cabin
        self.show_travel_options()
        return True
    
    def enter_ship_cabin(self):
        """Transition to ship interior view"""
        print("Entering ship cabin")
    
        # Set appropriate game state
        self.game_state = GameState.OVERWORLD
    
        # Load the ship cabin map
        self.load_location("ship_cabin")
    
        return True
    
    def update_hints(self):
        """Notice when an exit or the helm is close enough to use"""
        def close(kind):
            return any(getattr(tile, "tile_type", None) == kind and
                       math.dist(tile.rect.center, self.player.rect.center) < TILE_SIZE * 1.5
                       for tile in self.current_level["objects"])
        self.near_exit = close("exit")
        self.near_helm = self.current_level["name"] == "ship_cabin" and close("helm")

    def check_ship_interactions(self):
        """Check for interactions with ship components like the helm"""
        # Make sure we're in the ship cabin
        if not self.current_level or self.current_level.get("name") != "ship_cabin":
            return False
    
        # Reset helm proximity state
        self.near_helm = False
    
        # Find helm tiles in the map
        helm_positions = []
        for y, row in enumerate(self.current_level.get("layout", [])):
            for x, tile in enumerate(row):
                if tile == 'H':  # Helm tile
                    helm_positions.append((x * TILE_SIZE, y * TILE_SIZE))
    
        if not helm_positions:
            # Search for helm tiles in the map data directly
            for sprite in self.current_level["all_sprites"]:
                if hasattr(sprite, 'tile_type') and sprite.tile_type == 'helm':
                    helm_positions.append((sprite.rect.x, sprite.rect.y))
    
        # Check if player is near any helm position
        for helm_x, helm_y in helm_positions:
            # Calculate distance
            dx = self.player.rect.centerx - (helm_x + TILE_SIZE // 2)
            dy = self.player.rect.centery - (helm_y + TILE_SIZE // 2)
            distance = math.sqrt(dx**2 + dy**2)
        
            # If close enough and E is pressed, interact with helm
            if distance < TILE_SIZE * 1.5:
                self.near_helm = True
            
                # Handle helm interaction with E key
                keys = pygame.key.get_pressed()
                if keys[pygame.K_e]:
                    print("E key pressed near helm, processing interaction")
                    return self.process_helm_interaction()
    
        # Also treat helm tiles as walls to prevent walking through them
        for helm_x, helm_y in helm_positions:
            helm_rect = pygame.Rect(helm_x, helm_y, TILE_SIZE, TILE_SIZE)
            if self.player.rect.colliderect(helm_rect):
                # Push player back
                dx = self.player.rect.centerx - (helm_x + TILE_SIZE // 2)
                dy = self.player.rect.centery - (helm_y + TILE_SIZE // 2)
            
                # Move player in the direction of greatest overlap
                if abs(dx) > abs(dy):
                    if dx > 0:  # Player is to the right of helm
                        self.player.rect.left = helm_rect.right
                    else:  # Player is to the left of helm
                        self.player.rect.right = helm_rect.left
                else:
                    if dy > 0:  # Player is below helm
                        self.player.rect.top = helm_rect.bottom
                    else:  # Player is above helm
                        self.player.rect.bottom = helm_rect.top
    
        return False
        
    def process_helm_interaction(self):
        """Handle player interaction with the ship's helm"""
        print("Interacting with ship helm")
    
        # Check if we're docked
        if hasattr(self, 'docked_location') and self.docked_location:
            # If docked, undock and enter space
            print(f"Undocking from {self.docked_location}")
            return self.enter_space()
        else:
            # If already in space, just enter space mode
            print("Returning to space flight")
            return self.enter_space()
    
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
            
    def perform_eva(self):
        """Start EVA (extravehicular activity)"""
        print("Beginning EVA operations")
    
        # Check if we're in ship cabin
        if not self.current_level or self.current_level.get("name") != "ship_cabin":
            print("EVA can only be performed from ship cabin")
            return False
    
        # Create a new "level" for EVA
        self.current_level = {
            "name": "ship_eva",
            "walls": pygame.sprite.Group(),
            "floor": pygame.sprite.Group(),
            "objects": pygame.sprite.Group(),
            "all_sprites": pygame.sprite.Group(),
            "width": SCREEN_WIDTH * 2,
            "height": SCREEN_HEIGHT * 2
        }
    
        # First create a space background
        for _ in range(200):
            star = pygame.sprite.Sprite()
            star.image = pygame.Surface((1, 1))
            brightness = random.randint(100, 255)
            star.image.fill((brightness, brightness, brightness))
            star.rect = star.image.get_rect()
            star.rect.x = random.randint(0, self.current_level["width"])
            star.rect.y = random.randint(0, self.current_level["height"])
            self.current_level["all_sprites"].add(star)
    
        # Load the ship design from CSV
        ship_layout = []
        tile_size = 16  # Size of each tile in pixels
    
        try:
            # Try to load the ship CSV file
            ship_file_path = os.path.join('assets', 'ships', 'mvp_ship.csv')
        
            if os.path.exists(ship_file_path):
                print(f"Loading ship design from {ship_file_path}")
                with open(ship_file_path, 'r') as file:
                    for line in file:
                        # Skip comments and empty lines
                        if line.strip().startswith('#') or not line.strip():
                            continue
                        ship_layout.append(line.strip())
            
                print(f"Loaded ship with {len(ship_layout)} rows")
            else:
                print(f"Ship file not found: {ship_file_path}")
                # Create a default simple ship design
                ship_layout = [
                    "EEEEEEEEE",
                    "EEEHCHTEE",
                    "EEEHHHHHEE",
                    "EEEHPHHHEE",
                    "EEETTTTEE"
                ]
                print("Using default ship layout")
        except Exception as e:
            print(f"Error loading ship design: {e}")
            # Create a default simple ship design
            ship_layout = [
                "EEEEEEEEE",
                "EEEHCHTEE",
                "EEEHHHHHEE",
                "EEEHPHHHEE",
                "EEETTTTEE"
            ]
            print("Using default ship layout after error")
    
        # Determine ship dimensions
        ship_height = len(ship_layout)
        ship_width = max(len(row) for row in ship_layout)
    
        # Create ship exterior image
        ship_img_width = ship_width * tile_size
        ship_img_height = ship_height * tile_size
        # The same picture as in space (ship_art.py), with its side; plain colours if the pictures aren't there
        import ship_art
        built = ship_art.build(ship_layout, ship_art.style_of(ship_file_path))
        if built:
            ship_image = ship_art.thickness(built[0])
            ship_img_width, ship_img_height = ship_image.get_size()
        else:
            ship_image = pygame.Surface((ship_img_width, ship_img_height))
            ship_image.fill((40, 40, 40))  # Dark background for empty space
    
        # Map tiles to colors
        tile_colors = {
            'E': None,           # Empty space - transparent
            'H': (100, 100, 100), # Hull - gray
            'C': (0, 200, 255),   # Cockpit - cyan
            'T': (255, 100, 0),   # Thruster - orange
            'S': (100, 200, 255), # Steering - light blue
            'W': (255, 50, 50),   # Weapon - red
            'P': (180, 180, 30),  # Power core - yellow
            'G': (100, 255, 100), # Shield - green
            'O': (150, 100, 50),  # Cargo - brown
            'X': (255, 50, 255)   # Special - purple
        }
    
        # Draw the ship based on layout
        repair_points = []
        # The red patches come from the hull you've lost, and stay on the ship till mended (hull_patches.py)
        import hull_patches
        ship = getattr(getattr(self, "space_travel", None), "ship", None)
        spots = [(x, y) for y, row in enumerate(ship_layout) for x, tile in enumerate(row) if tile == 'H']
        patched = {tuple(patch["tile"]): patch for patch in hull_patches.sync(ship, spots)} if ship else {}
    
        for y, row in enumerate(ship_layout):
            for x, tile in enumerate(row):
                if tile in tile_colors and tile_colors[tile]:
                    edge = 1 if built else 0       # The picture with a side has the ship 1 step in
                    if not built:
                        # Draw this tile on the ship image
                        rect = pygame.Rect(x * tile_size, y * tile_size, tile_size, tile_size)
                        pygame.draw.rect(ship_image, tile_colors[tile], rect)
                        pygame.draw.rect(ship_image, (50, 50, 50), rect, 1)  # Add border
                
                    # Add damage points for certain areas (to enable repair)
                    if tile == 'H' and (x, y) in patched:     # Hull damage
                        # Draw damage
                        damage_size = tile_size - 4
                        damage_rect = pygame.Rect(x * tile_size + 2 + edge, y * tile_size + 2 + edge, damage_size, damage_size)
                        pygame.draw.rect(ship_image, (150, 50, 50), damage_rect)  # Red damage
                    
                        # Create repair point
                        repair_point = pygame.sprite.Sprite()
                        repair_point.image = pygame.Surface((damage_size, damage_size))
                        repair_point.image.fill((150, 50, 50))
                        repair_point.rect = damage_rect.copy()
                        repair_point.repair_type = "hull"
                        repair_point.patch = patched[(x, y)]
                        repair_point.relative_pos = (x * tile_size + 2 + edge, y * tile_size + 2 + edge)
                        repair_points.append(repair_point)
    
        # Create the ship sprite
        ship_exterior = pygame.sprite.Sprite()
        ship_exterior.image = ship_image
        ship_exterior.rect = ship_image.get_rect()
    
        # Position the ship in the center of the EVA area
        ship_exterior.rect.centerx = self.current_level["width"] // 2
        ship_exterior.rect.centery = self.current_level["height"] // 2
    
        # Add ship to level sprites
        self.current_level["all_sprites"].add(ship_exterior)
    
        # Add repair points to level and adjust their positions
        for point in repair_points:
            # Adjust positions to be relative to final ship position
            point.rect.x = ship_exterior.rect.x + point.relative_pos[0]
            point.rect.y = ship_exterior.rect.y + point.relative_pos[1]
            point.is_repair_point = True
        
            # Add to level
            self.current_level["objects"].add(point)
            self.current_level["all_sprites"].add(point)
    
        # Place player below the ship
        self.player.rect.centerx = ship_exterior.rect.centerx
        self.player.rect.y = ship_exterior.rect.bottom + 20
    
        # Set player start position
        self.current_level["player_start"] = (self.player.rect.x, self.player.rect.y)
    
        # Update camera to center on player
        self.camera.set_map_size(self.current_level["width"], self.current_level["height"])
    
        print(f"EVA mode activated with {len(repair_points)} repair points")
        return True
        
    def end_eva(self):
        """End EVA and return to ship cabin"""
        print("Ending EVA and returning to ship cabin")
    
        # Clear repair-related flags 
        self.near_repair = False
        self.current_repair_point = None
    
        # Set game state back to OVERWORLD
        self.game_state = GameState.OVERWORLD
    
        # Return to ship cabin
        return self.enter_ship_cabin()
        print(f"Loading location: {location_id}")
    
        try:
            # Special handling for ship cabin
            if location_id == "ship_cabin":
                # Load the ship cabin map file
                map_file = "mvp_ship_cabin.csv"
                level = Level(location_id, map_file, SCREEN_WIDTH, SCREEN_HEIGHT, TILE_SIZE)
                self.current_level = level.get_data()
            else:
                # Check if location exists in our data
                location_data = None
                for loc in self.locations_data:
                    if loc.get('id') == location_id:
                        location_data = loc
                        break
            
                # Get map file name
                map_file = f"{location_id}.csv" # Use .csv extension
                if location_data and 'map_file' in location_data:
                    map_file = location_data['map_file']
            
                # Load map using Level class
                level = Level(location_id, map_file, SCREEN_WIDTH, SCREEN_HEIGHT, TILE_SIZE)
                self.current_level = level.get_data()
        
            # Place player at starting position
            if hasattr(self, 'player') and "player_start" in self.current_level:
                # First, ensure we have a valid start position
                if self.current_level["player_start"][0] > 0 and self.current_level["player_start"][1] > 0:
                    self.player.rect.x = self.current_level["player_start"][0]
                    self.player.rect.y = self.current_level["player_start"][1]
                    print(f"Placing player at start position: ({self.player.rect.x}, {self.player.rect.y})")
                else:
                    # Fallback: Place player in the center of the map
                    self.player.rect.x = self.current_level["width"] // 2
                    self.player.rect.y = self.current_level["height"] // 2
                    print(f"Using fallback player position: ({self.player.rect.x}, {self.player.rect.y})")

            # Load NPCs from JSON
            self.npcs = self.load_npcs_from_json(location_id)
        
            # Update camera with map size
            self.camera.set_map_size(self.current_level["width"], self.current_level["height"])
        
            return True
        
        except Exception as e:
            print(f"ERROR in load_location: {e}")
            self.create_default_level()
            return False  # Still return False to indicate failure
    
    def check_repair_interaction(self):
        """Check if player is interacting with repair points during EVA"""
        # Only check in EVA mode
        if not self.current_level or self.current_level.get("name") != "ship_eva":
            return False
    
        # Reset flag
        self.near_repair = False
        self.current_repair_point = None
    
        # Find repair points
        repair_points = [obj for obj in self.current_level["objects"] if hasattr(obj, 'is_repair_point')]
    
        if not repair_points:
            print("No repair points found in EVA mode!")
            return False
    
        for point in repair_points:
            # Calculate distance to repair point center
            dx = self.player.rect.centerx - point.rect.centerx
            dy = self.player.rect.centery - point.rect.centery
            distance = math.sqrt(dx**2 + dy**2)
    
            # If close enough to interact
            if distance < TILE_SIZE * 2:
                self.near_repair = True
                self.current_repair_point = point
        
                # Check for E key press
                keys = pygame.key.get_pressed()
                if keys[pygame.K_e]:
                    print(f"Repairing {point.repair_type}")
                    self.perform_repair(point)
                    return True
        
                # Log only once when near a repair point
                if not hasattr(self, '_near_repair_logged') or not self._near_repair_logged:
                    self._near_repair_logged = True
                    print(f"Player near {point.repair_type} repair point")
        
                break  # Only handle one repair point at a time
    
        # Reset the logged state when not near any repair point
        if hasattr(self, '_near_repair_logged') and self._near_repair_logged and not self.near_repair:
            self._near_repair_logged = False
    
        return False

    def perform_repair(self, repair_point):
        """Perform repairs on a ship component"""
        repair_type = repair_point.repair_type
    
        # Find the ship sprite (should be the first non-star sprite in all_sprites)
        ship_sprite = None
        for sprite in self.current_level["all_sprites"]:
            if hasattr(sprite, 'image') and sprite.image.get_width() > 10:  # Skip star sprites
                ship_sprite = sprite
                break
    
        if not ship_sprite:
            print("Error: Ship sprite not found for repair!")
            return
    
        print(f"Repairing {repair_type} on ship")
    
        if repair_type == "hull":
            # Visual feedback - color change to repair the damage
            pygame.draw.rect(ship_sprite.image, 
                            (100, 100, 100),  # Restore to hull color
                            (repair_point.rect.x - ship_sprite.rect.x,
                             repair_point.rect.y - ship_sprite.rect.y,
                             repair_point.rect.width,
                            repair_point.rect.height))
    
            # Remove this repair point
            self.current_level["objects"].remove(repair_point)
            self.current_level["all_sprites"].remove(repair_point)
            import hull_patches
            if getattr(repair_point, "patch", None):     # Its share of the hull comes back
                hull_patches.mend(self.space_travel.ship, repair_point.patch)
            print("Hull damage repaired!")
    
        elif repair_type == "engine":
            # Visual feedback for engine repair
            pygame.draw.rect(ship_sprite.image, 
                            (100, 100, 100),  # Restore to hull color
                            (repair_point.rect.x - ship_sprite.rect.x,
                             repair_point.rect.y - ship_sprite.rect.y,
                             repair_point.rect.width,
                            repair_point.rect.height))
    
            # Remove this repair point
            self.current_level["objects"].remove(repair_point)
            self.current_level["all_sprites"].remove(repair_point)
            print("Engine repaired!")
    
        elif repair_type == "weapon":
            # Calculate center of the weapon damage point relative to ship
            center_x = repair_point.rect.centerx - ship_sprite.rect.x
            center_y = repair_point.rect.centery - ship_sprite.rect.y
            radius = repair_point.rect.width // 2
    
            # Visual feedback for weapon repair
            pygame.draw.circle(ship_sprite.image, 
                              (100, 100, 100),  # Restore to hull color
                              (center_x, center_y),
                              radius)
    
            # Remove this repair point
            self.current_level["objects"].remove(repair_point)
            self.current_level["all_sprites"].remove(repair_point)
            print("Weapon system repaired!")
    
        # Check if all repairs are done
        repair_points = [obj for obj in self.current_level["objects"] if hasattr(obj, 'is_repair_point')]
        if not repair_points:
            print("All repairs completed!")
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
    
    def update_merchant_menu(self, dt):
        """Update the merchant menu state"""
        if self.game_state != GameState.MERCHANT:
            return
    
        # Check for escape key to exit merchant menu
        keys = pygame.key.get_pressed()
        if keys[pygame.K_ESCAPE]:
            self.game_state = GameState.OVERWORLD
            print("Exiting merchant menu")
    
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






    def draw(self):
        """Render the game"""
        # Clear screen
        screen.fill((0, 0, 0))
    
        if self.game_state == GameState.MAIN_MENU:
            self.draw_main_menu()
        
        elif self.game_state in [GameState.OVERWORLD, GameState.DIALOGUE]:
            # Draw level with camera offset
            self.camera.update(self.player)
        
            self.draw_world()
        
            # Draw dialogue if active
            if self.dialogue_manager.is_dialogue_active():
                self.dialogue_manager.draw(screen)
        
            # Draw UI elements if not in dialogue
            if self.game_state != GameState.DIALOGUE:
                self.draw_ui()
        
            # Draw the menu if any menu view is active
            if self.menu_showing():
                self.draw_menu_screen()
                
        # Draw travel menu if in that state
        elif self.game_state == GameState.TRAVEL_MENU:
            #print("Should be drawing travel menu now")  # Debug print
            self.draw_travel_menu()
        
        elif self.game_state == GameState.SPACE_TRAVEL:
            # Draw space travel view
            if hasattr(self, 'space_travel') and self.space_travel:
                self.space_travel.draw(screen)
                top_speed = self.space_travel.max_speed * self.space_travel.friction * FPS
                self.nav.draw_arrow(screen, self.space_travel.ship_pos, top_speed)
                self.awakening.draw_battery(screen, SCREEN_WIDTH - 244, 20)

                if self.menu_showing():
                    self.draw_menu_screen()
                
        elif self.game_state == GameState.MERCHANT:
            # First draw the game underneath
            self.draw_world()

            # Then draw the merchant interface
            if hasattr(self, 'merchant_system'):
                self.merchant_system.draw(screen, self)
                
        elif self.game_state in [GameState.SAVE_MENU, GameState.LOAD_MENU]:
            # First draw the game underneath
            self.draw_world()

            # Then draw the menu overlay
            if hasattr(self, 'save_load_menu'):
                self.save_load_menu.draw(screen, self)

        # Low battery and the current step go on top of everything you play in
        if self.game_state in [GameState.OVERWORLD, GameState.DIALOGUE, GameState.SPACE_TRAVEL, GameState.MERCHANT]:
            menu_open = self.menu_showing()
            busy = menu_open or self.game_state in [GameState.DIALOGUE, GameState.MERCHANT]
            # In space, leave room for "Press E to dock"
            in_space = self.game_state == GameState.SPACE_TRAVEL and not menu_open
            self.quest_log.draw_banners(screen, busy, 90 if in_space else 44)
            if not menu_open:
                self.factions.draw(screen)

        # Update the display
        pygame.display.flip()
        
    def draw_world(self):
        """The place you're in: tiles, then furniture and people. art.py picks the pictures."""
        if self.surface.here():
            self.surface.draw(screen)
            return
        if self.current_level and "all_sprites" in self.current_level:
            view = screen.get_rect()
            self.props.draw_backdrop(screen, self.camera)
            rows = self.tile_rows()
            if rows is None:     # Something here isn't a plain tile: check them all
                for sprite in self.current_level["all_sprites"]:
                    place = self.camera.apply(sprite)
                    if place.colliderect(view):
                        screen.blit(sprite.image, place)
            else:     # Only the rows you can see. A tall map has thousands of tiles
                left, top = self.camera.camera.topleft
                first = max(0, -top // TILE_SIZE)
                for y in range(first, first + view.height // TILE_SIZE + 2):
                    for sprite in rows.get(y, ()):
                        x = sprite.rect.x + left
                        if -TILE_SIZE < x < view.width:
                            screen.blit(sprite.image, (x, sprite.rect.y + top))
        self.floors.draw_people_below(screen)
        self.people_artist.draw(screen, self.camera, self.player, self.npcs, self.home.to_draw() + self.props.to_draw(),
                                self.props.drawn_over(), self.props.shadows())

    def tile_rows(self):
        """The map's tiles by row, in the order they're drawn. None if anything isn't a tile on the grid.
        Worked out again whenever something is added or taken away."""
        group = self.current_level["all_sprites"]
        kept = self.current_level.get("tile_rows")
        if kept and kept[0] == len(group):
            return kept[1]
        rows = {}
        for sprite in group:
            box = sprite.rect
            if box.size != (TILE_SIZE, TILE_SIZE) or box.x % TILE_SIZE or box.y % TILE_SIZE:
                rows = None
                break
            rows.setdefault(box.y // TILE_SIZE, []).append(sprite)
        self.current_level["tile_rows"] = (len(group), rows)
        return rows

    def draw_main_menu(self):
        """Draw the main menu"""
        title_font = pygame.font.Font(None, 64)
        option_font = pygame.font.Font(None, 32)
        
        title = title_font.render("Asteroid Frontier", True, WHITE)
        title_rect = title.get_rect(center=(SCREEN_WIDTH//2, SCREEN_HEIGHT//4))
        
        start = option_font.render("Press ENTER to Start", True, WHITE)
        start_rect = start.get_rect(center=(SCREEN_WIDTH//2, SCREEN_HEIGHT//2))
        
        quit_text = option_font.render("Press ESC to Quit", True, WHITE)
        quit_rect = quit_text.get_rect(center=(SCREEN_WIDTH//2, SCREEN_HEIGHT//2 + 50))
        
        # Draw a starfield background
        for _ in range(100):
            x = random.randint(0, SCREEN_WIDTH)
            y = random.randint(0, SCREEN_HEIGHT)
            size = random.randint(1, 3)
            brightness = random.randint(50, 255)
            pygame.draw.circle(screen, (brightness, brightness, brightness), (x, y), size)
        
        screen.blit(title, title_rect)
        screen.blit(start, start_rect)
        screen.blit(quit_text, quit_rect)
    
    def draw_ui(self):
        """Draw UI elements with ship-specific prompts"""
        font = pygame.font.Font(None, 24)
    
        # Health bar
        health_text = font.render(f"Health: {self.player.health}/{self.player.max_health}", True, WHITE)
        art.text_on_strip(screen, health_text, (10, 10))
    
        # Credits
        owed = factions.debt(self.player)
        money_text = font.render(f"Credits: {self.player.credits}" + (f"   Mars bank debt: {owed}" if owed else ""),
                                 True, WHITE)
        art.text_on_strip(screen, money_text, (10, 40))
    
        # Current location
        location_name = self.current_level['name'].replace("_", " ").title() if self.current_level else "Unknown"
    
        # Special names for EVA
        if location_name == "Ship Eva":
            location_name = "Ship Exterior (EVA)"
        
        # Add docked status for ship cabin
        if location_name == "Ship Cabin" and hasattr(self, 'docked_location') and self.docked_location:
            docked_at = self.docked_location.replace("_", " ").title()
            location_name = f"Ship Cabin (Docked at {docked_at})"
    
        if self.floors.called():
            location_name += ", " + self.floors.called()

        location_text = font.render(f"Location: {location_name}", True, WHITE)
        art.text_on_strip(screen, location_text, (SCREEN_WIDTH - location_text.get_width() - 10, 10))
    
        # Repair prompt for EVA
        if hasattr(self, 'near_repair') and self.near_repair and hasattr(self, 'current_repair_point'):
            repair_type = self.current_repair_point.repair_type.title()
            repair_text = font.render(f"Press E to repair {repair_type} System", True, (0, 255, 0))
            screen.blit(repair_text, (SCREEN_WIDTH//2 - repair_text.get_width()//2, SCREEN_HEIGHT - 90))
        
            hint_text = font.render("(ESC to return to ship)", True, (200, 200, 200))
            screen.blit(hint_text, (SCREEN_WIDTH//2 - hint_text.get_width()//2, SCREEN_HEIGHT - 60))
        
        # Exit hint - only show if player is near an exit
        building_text = self.buildings.prompt()
        if building_text:
            building_text = font.render(building_text, True, (0, 255, 0))
            art.text_on_strip(screen, building_text, (SCREEN_WIDTH//2 - building_text.get_width()//2, SCREEN_HEIGHT - 60))
        elif self.near_exit:
            exit_text = None
            if self.current_level and self.current_level.get("name") == "ship_cabin":
                if hasattr(self, 'docked_location') and self.docked_location:
                    exit_text = font.render(f"Press E to disembark to {self.docked_location.replace('_', ' ').title()}", True, (0, 255, 0))
                else:
                    exit_text = font.render("Press E to perform EVA", True, (0, 255, 0))
            else:
                exit_text = font.render("Press E to travel to a new location", True, (0, 255, 0))
            
            if exit_text:
                art.text_on_strip(screen, exit_text, (SCREEN_WIDTH//2 - exit_text.get_width()//2, SCREEN_HEIGHT - 60))
    
        # Helm interaction prompt
        if hasattr(self, 'near_helm') and self.near_helm:
            helm_text = None
            if hasattr(self, 'docked_location') and self.docked_location:
                helm_text = font.render(f"Press E to undock and launch into space", True, (0, 255, 255))
            else:
                helm_text = font.render("Press E to return to space flight", True, (0, 255, 255))
            
            if helm_text:
                art.text_on_strip(screen, helm_text, (SCREEN_WIDTH//2 - helm_text.get_width()//2, SCREEN_HEIGHT - 90))
    
        # Battery, goal, and what E does here
        self.awakening.draw(screen)

        if self.surface.here():
            self.surface.draw_ui(screen)     # It has its own keys
            return

        # Controls hint
        here = "B: Decorate" if self.home.here() else "T: Trade"
        controls = font.render(f"Q: Menu | E: Interact | {here}", True, WHITE)
        art.text_on_strip(screen, controls, (SCREEN_WIDTH//2 - controls.get_width()//2, SCREEN_HEIGHT - 30))
        self.home.draw(screen)
        
    def draw_menu_screen(self):
        """Draw the unified tabbed menu screen"""
        # Create the main panel
        panel_rect = pygame.Rect(50, 50, SCREEN_WIDTH - 100, SCREEN_HEIGHT - 100)
        pygame.draw.rect(screen, (0, 0, 0), panel_rect)
        pygame.draw.rect(screen, WHITE, panel_rect, 2)
    
        # Define tabs
        tab_y = panel_rect.y + 10
        tab_height = 40
        tabs = ["Items", "Self", "Map", "Quests", "Settings"]
        tab_width = panel_rect.width // len(tabs)
    
        # Draw tabs
        for i, tab_name in enumerate(tabs):
            tab_rect = pygame.Rect(panel_rect.x + i * tab_width, tab_y, tab_width, tab_height)
        
            # Highlight active tab
            if i == self.active_tab:
                pygame.draw.rect(screen, (70, 70, 100), tab_rect)
            else:
                pygame.draw.rect(screen, (30, 30, 50), tab_rect)
            
            pygame.draw.rect(screen, WHITE, tab_rect, 1)
        
            # Tab text
            tab_font = pygame.font.Font(None, 28)
            tab_text = tab_font.render(tab_name, True, WHITE)
            screen.blit(tab_text, (tab_rect.centerx - tab_text.get_width()//2, 
                                 tab_rect.centery - tab_text.get_height()//2))
    
        # Draw content area
        content_rect = pygame.Rect(panel_rect.x, panel_rect.y + tab_height + 20, 
                                panel_rect.width, panel_rect.height - tab_height - 40)
    
        # Draw appropriate content based on active tab
        if self.active_tab == 0:
            self.draw_items_tab(content_rect)
        elif self.active_tab == 1:
            self.draw_self_tab(content_rect)
        elif self.active_tab == 2:
            self.draw_map_tab(content_rect)
        elif self.active_tab == 3:
            self.draw_quests_tab(content_rect)
        elif self.active_tab == 4:
            self.settings.draw(screen, content_rect)
    
        # Draw navigation instructions
        nav_font = pygame.font.Font(None, 24)
        nav_text = nav_font.render("Tab/1-5: Switch Tabs | Q: Close Menu", True, (150, 150, 150))
        screen.blit(nav_text, (panel_rect.centerx - nav_text.get_width()//2, panel_rect.bottom - 30))

    def draw_items_tab(self, content_rect):
        """Draw the items inventory tab"""
        item_font = pygame.font.Font(None, 24)
        section_font = pygame.font.Font(None, 28)
    
        # Calculate the dividing line position
        divider_y = content_rect.y + content_rect.height // 2
        pygame.draw.line(screen, WHITE, (content_rect.x + 20, divider_y), 
                    (content_rect.right - 20, divider_y), 2)
    
        # === PLAYER INVENTORY SECTION ===
        player_section = section_font.render("Personal Items", True, (200, 200, 255))
        screen.blit(player_section, (content_rect.x + 20, content_rect.y + 50))
    
        # Show credits
        credits_text = item_font.render(f"Credits: {self.player.credits}", True, (255, 255, 0))
        screen.blit(credits_text, (content_rect.right - credits_text.get_width() - 20, content_rect.y + 50))
    
        # Check if player has inventory attribute
        if hasattr(self.player, 'inventory') and hasattr(self.player.inventory, 'items'):
            # Show actual inventory
            player_items = [item for item in self.player.inventory.items 
                          if not hasattr(item, 'type') or item.type != 'resource']
        
            if len(player_items) > 0:
                y_offset = content_rect.y + 80
            
                for i, item in enumerate(player_items):
                    # Skip if too many items to display
                    if i >= 8:  # Limit items per section
                        more_text = item_font.render(f"... and {len(player_items) - 8} more items", True, WHITE)
                        screen.blit(more_text, (content_rect.x + 20, y_offset))
                        break
                
                    # Get item quantity
                    quantity = getattr(item, 'quantity', 1)
                
                    # Display item with quantity if applicable
                    if quantity > 1:
                        item_text = item_font.render(f"{item.name} x{quantity}", True, WHITE)
                    else:
                        item_text = item_font.render(f"{item.name}", True, WHITE)
                
                    screen.blit(item_text, (content_rect.x + 20, y_offset))
                
                    # Add value if item has value
                    if hasattr(item, 'value') and item.value > 0:
                        value_text = item_font.render(f"{item.value} credits", True, (200, 200, 100))
                        screen.blit(value_text, (content_rect.x + 300, y_offset))
                
                    y_offset += 25
            else:
                # No items
                no_items_text = item_font.render("No personal items", True, WHITE)
                screen.blit(no_items_text, (content_rect.x + 20, content_rect.y + 80))
    
        # === SHIP CARGO SECTION ===
        cargo_section = section_font.render("Ship Cargo", True, (200, 255, 200))
        screen.blit(cargo_section, (content_rect.x + 20, divider_y + 20))
    
        # Get cargo capacity if available
        cargo_capacity = 100  # Default
        if hasattr(self, 'space_travel') and hasattr(self.space_travel, 'ship'):
            cargo_capacity = getattr(self.space_travel.ship, 'cargo_capacity', 100)
    
        # Collect ship resources - make sure to get fresh data each time
        ship_resources = {}
        
        # Get from collected resources
        if hasattr(self, 'collected_resources'):
            ship_resources = self.collected_resources.copy()
        
        # Get from asteroid_field if available
        elif hasattr(self, 'space_travel') and hasattr(self.space_travel, 'asteroid_field'):
            ship_resources = self.space_travel.asteroid_field.get_collected_resources()
    
        # Calculate current cargo usage
        current_cargo = sum(ship_resources.values()) if ship_resources else 0

        # Show cargo capacity with usage
        capacity_text = item_font.render(f"Cargo: {current_cargo}/{cargo_capacity}", True, 
                                       (200, 200, 200) if current_cargo < cargo_capacity else (255, 100, 100))
        screen.blit(capacity_text, (content_rect.right - capacity_text.get_width() - 20, divider_y + 20))
    
        # Display ship resources
        if ship_resources:
            y_offset = divider_y + 50
        
            for i, (resource_name, amount) in enumerate(ship_resources.items()):
                # Skip if too many items to display
                if i >= 8:  # Limit items per section
                    more_text = item_font.render(f"... and {len(ship_resources) - 8} more resources", True, WHITE)
                    screen.blit(more_text, (content_rect.x + 20, y_offset))
                    break
            
                # Format resource name for display
                display_name = resource_name.replace('_', ' ').title()
            
                resource_text = item_font.render(f"{display_name}: {amount}", True, WHITE)
                screen.blit(resource_text, (content_rect.x + 20, y_offset))
            
                # Add estimated value based on merchant system if available
                if hasattr(self, 'merchant_system'):
                    base_value = self.merchant_system.get_resource_price(resource_name, 
                                                                  self.current_level.get("name", "psyche_township"))
                    total_value = base_value * amount
                    value_text = item_font.render(f"{total_value} credits", True, (200, 200, 100))
                    screen.blit(value_text, (content_rect.x + 300, y_offset))
            
                y_offset += 25
        else:
            no_cargo_text = item_font.render("Cargo hold empty", True, WHITE)
            screen.blit(no_cargo_text, (content_rect.x + 20, divider_y + 50))
    
    def draw_self_tab(self, content_rect):
        """Draw the character status tab"""
        section_font = pygame.font.Font(None, 28)
        item_font = pygame.font.Font(None, 24)
    
        # Character Stats Section
        stats_y = content_rect.y
        pygame.draw.line(screen, WHITE, (content_rect.x + 20, stats_y + 30), 
                        (content_rect.right - 20, stats_y + 30), 1)
    
        stats_text = section_font.render("Character Stats", True, (200, 200, 255))
        screen.blit(stats_text, (content_rect.x + 20, stats_y))
    
        # Display stats like health, level, experience
        stats_y += 40
        stats = [
            "Name: unknown",
            f"Battery: {self.awakening.battery:.0f}%",
            f"Health: {self.player.health}/{self.player.max_health}",
            f"Level: {getattr(self.player, 'level', 1)}",
            f"Credits: {self.player.credits}",
            f"Mars bank debt: {factions.debt(self.player)}"
        ]
    
        # Add experience if available
        if hasattr(self.player, 'experience') and hasattr(self.player, 'experience_to_level'):
            stats.append(f"Experience: {self.player.experience}/{self.player.experience_to_level}")
    
        # Add skill points if available
        if hasattr(self.player, 'skill_points'):
            stats.append(f"Skill Points: {self.player.skill_points}")
    
        for stat in stats:
            stat_text = item_font.render(stat, True, WHITE)
            screen.blit(stat_text, (content_rect.x + 40, stats_y))
            stats_y += 25
    
        # Skills Section
        skills_y = stats_y + 20
        pygame.draw.line(screen, WHITE, (content_rect.x + 20, skills_y), 
                        (content_rect.right - 20, skills_y), 1)
    
        skills_text = section_font.render("Skills", True, (200, 200, 255))
        screen.blit(skills_text, (content_rect.x + 20, skills_y + 10))
    
        # Display skills with levels
        skills_y += 40
        if hasattr(self.player, 'skills'):
            for skill_name, skill_level in self.player.skills.items():
                skill_text = item_font.render(f"{skill_name.capitalize()}: {skill_level}", True, WHITE)
                screen.blit(skill_text, (content_rect.x + 40, skills_y))
                skills_y += 25
    
        # Faction Relations
        faction_y = skills_y + 20
        pygame.draw.line(screen, WHITE, (content_rect.x + 20, faction_y), 
                        (content_rect.right - 20, faction_y), 1)
    
        faction_text = section_font.render("Faction Standing", True, (200, 200, 255))
        screen.blit(faction_text, (content_rect.x + 20, faction_y + 10))
    
        # Display faction relations
        faction_y += 40
        if hasattr(self.player, 'reputation'):
            for faction_name, standing in self.player.reputation.items():
                # Color code based on standing
                if standing >= 50:
                    color = (100, 255, 100)  # Green for allies
                elif standing >= 0:
                    color = (255, 255, 100)  # Yellow for neutral
                else:
                    color = (255, 100, 100)  # Red for enemies
            
                faction_display = faction_name.replace('_', ' ').title()
                faction_text = item_font.render(f"{faction_display}: {standing}", True, color)
                screen.blit(faction_text, (content_rect.x + 40, faction_y))
                faction_y += 25

    def draw_map_tab(self, content_rect):
        """Draw the map tab with location information"""
        section_font = pygame.font.Font(None, 28)
        item_font = pygame.font.Font(None, 24)

        # Title section
        title_y = content_rect.y
        map_title = section_font.render("System Map", True, (200, 200, 255))
        screen.blit(map_title, (content_rect.x + 20, title_y))
        pygame.draw.line(screen, WHITE, (content_rect.x + 20, title_y + 30), 
                        (content_rect.right - 20, title_y + 30), 1)

        # Map instructions
        instructions = f"Arrow keys: Move view | Home: Reset view | N: Next destination (now: {self.nav.destination_name()})"

        instr_text = item_font.render(instructions, True, WHITE)
        screen.blit(instr_text, (content_rect.x + 40, title_y + 40))

        # Create a map area
        map_area = pygame.Rect(content_rect.x + 20, title_y + 70, 
                             content_rect.width - 40, content_rect.height - 140)
    
        # Draw a border for the map
        pygame.draw.rect(screen, (100, 100, 150), map_area, 1)

        # Initialize map_offset if it doesn't exist
        if not hasattr(self, 'map_offset'):
            self.map_offset = [0, 0]

        # Calculate scale for drawing
        map_scale = min(map_area.width/2000, map_area.height/2000)
    
        # Highlight where the ship is docked
        self.system_map.player_location = self.nav.place_for(self.docked_location)

        # Draw the system map
        self.system_map.draw(screen, 
                           offset=(map_area.x + 10 + self.map_offset[0], 
                                  map_area.y + 10 + self.map_offset[1]), 
                           scale=map_scale)

        # Circle the chosen destination
        if self.nav.destination:
            dest_x, dest_y = self.system_map.locations[self.nav.destination].position
            pygame.draw.circle(screen, (0, 255, 255),
                               (int(map_area.x + 10 + self.map_offset[0] + dest_x * map_scale),
                                int(map_area.y + 10 + self.map_offset[1] + dest_y * map_scale)), 9, 2)

        # If the ship is out in space, show where it is
        if self.space_travel and not self.docked_location:
            space_x, space_y = self.nav.map_position(self.space_travel.ship_pos)

            # Convert to screen coordinates including the map offset
            screen_x = map_area.x + 10 + self.map_offset[0] + space_x * map_scale
            screen_y = map_area.y + 10 + self.map_offset[1] + space_y * map_scale
        
            # Make sure coordinates are in view
            if (map_area.x <= screen_x <= map_area.right and 
                map_area.y <= screen_y <= map_area.bottom):
                # Draw player position
                pygame.draw.circle(screen, (255, 255, 255), (int(screen_x), int(screen_y)), 5)
                pygame.draw.circle(screen, (255, 0, 0), (int(screen_x), int(screen_y)), 7, 1)
            
                # Draw a label
                pos_label = item_font.render("YOUR SHIP", True, (255, 255, 255))
                label_x = max(map_area.x, min(map_area.right - pos_label.get_width(), 
                                    int(screen_x) - pos_label.get_width()//2))
                label_y = max(map_area.y, min(map_area.bottom - pos_label.get_height(),
                                    int(screen_y) - 25))
                screen.blit(pos_label, (label_x, label_y))

        # Locations list at the bottom
        location_list_y = map_area.bottom + 10
        list_title = section_font.render("Locations:", True, (200, 200, 255))
        screen.blit(list_title, (content_rect.x + 20, location_list_y))

        # Draw visible locations in a simpler format
        if hasattr(self, 'system_map') and hasattr(self.system_map, 'locations'):
            # Just show a few key locations at the bottom
            key_locations = ["earth", "mars", "psyche", "ceres", "pallas"]
            locations_shown = []
        
            for loc_id in key_locations:
                if loc_id in self.system_map.locations:
                    locations_shown.append(self.system_map.locations[loc_id])
        
            # Create a horizontal list of key locations
            location_y = location_list_y + 30
            location_x = content_rect.x + 40
            for location in locations_shown:
                if location_x > content_rect.right - 150:
                    # Move to next row if we run out of space
                    location_x = content_rect.x + 40
                    location_y += 30
                    if location_y > content_rect.bottom - 20:
                        break  # No more space
            
                # Draw faction-colored dot
                faction_color = self.get_faction_color(location.faction)
                pygame.draw.circle(screen, faction_color, (location_x, location_y + 8), 5)
            
                # Draw location name
                name_text = item_font.render(location.name, True, WHITE)
                screen.blit(name_text, (location_x + 10, location_y))
            
                location_x += name_text.get_width() + 40  # Space between locations
                
    def draw_quests_tab(self, content_rect):
        """Draw the quests tab"""
        self.quest_log.draw(screen, content_rect)

    def draw_travel_menu(self):
        """Draw the travel menu"""
        #print("Drawing travel menu")  # Debug print
        # Clear the screen with a dark background
        #screen.fill((20, 20, 40))  # Dark blue-ish background
    
        # Create menu panel with solid background
        panel_rect = pygame.Rect(100, 100, SCREEN_WIDTH - 200, SCREEN_HEIGHT - 200)
        pygame.draw.rect(screen, (50, 50, 70), panel_rect)  # Solid color
        pygame.draw.rect(screen, (200, 200, 255), panel_rect, 2)  # Bright border

        # Draw title
        title_font = pygame.font.Font(None, 48)  # Larger, more visible font
        title = title_font.render("Travel to...", True, (255, 255, 255))
        screen.blit(title, (panel_rect.centerx - title.get_width()//2, panel_rect.y + 30))

        # Draw destination options
        option_font = pygame.font.Font(None, 32)  # Larger font for options
        y_offset = panel_rect.y + 100

        # Debug info - make sure we have options
        if not self.travel_options:
            debug_text = option_font.render("No destinations available!", True, (255, 100, 100))
            screen.blit(debug_text, (panel_rect.centerx - debug_text.get_width()//2, y_offset))
            return

        for i, destination in enumerate(self.travel_options):
            # Format destination name (replace underscores with spaces and capitalize)
            display_name = destination.replace("_", " ").title()
            if destination == "eva":
                display_name = "Perform EVA (Extravehicular Activity)"
            elif destination == "space":
                display_name = "Enter Space"
    
            # Always make option visible
            option_text = option_font.render(f"{i+1}. {display_name}", True, (255, 255, 100))
            screen.blit(option_text, (panel_rect.x + 70, y_offset))
            y_offset += 40  # More spacing

        # Draw instructions
        instr_font = pygame.font.Font(None, 28)
        instructions = instr_font.render("Press number key to select, ESC to cancel", True, (200, 200, 200))
        screen.blit(instructions, (panel_rect.centerx - instructions.get_width()//2, panel_rect.bottom - 50))

    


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
                            self.in_space_mode = False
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