import pygame
import sys
import os
import json

# Import game modules
from game_structure import GameState
from map_system import Level, Camera
from character_system import Player as PlayerCharacter, NPC as NPCCharacter
from dialogue_quest_system import DialogueManager, QuestManager
from save_system import SaveSystem, SaveLoadMenu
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
from salvage import Salvage
from gun_rules import GunRules
from boarding import Boarding
from trade import Trade
from news import PublicRecord
from freelance import Freelance
from naming import Naming
import art
from screens import Screens, FPS, SCREEN_HEIGHT, SCREEN_WIDTH, TILE_SIZE
from spacewalk import Spacewalk
from places import Places
from controls import Controls, COUNTER_RANGE     # The 3D game reads COUNTER_RANGE here
from flight import Flight

# Initialize Pygame
pygame.init()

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

class AsteroidFrontier(Screens, Spacewalk, Places, Controls, Flight):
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
        self.salvage = Salvage(self)
        self.music = Music(self)
        self.floors = StackedPlaces(self)
        self.surface = Surface(self)
        self.gun_range = GunRange(self)
        self.gun_rules = GunRules(self)
        self.boarding = Boarding(self)
        self.news = PublicRecord(self)
        self.freelance = Freelance(self)
        self.naming = Naming(self)
        self.trade = Trade(self)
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

    @property
    def cargo_used(self):
        """How much of that is taken: by ore, by furniture you're bringing home, and by crates."""
        return sum(self.collected_resources.values()) + self.home.room() + self.trade.room()

    def load_items(self):
        """Load item data from JSON file"""
        try:
            with open(os.path.join('assets', 'items', 'items.json'), 'r') as file:
                data = json.load(file)
                return data["items"]
        except (FileNotFoundError, json.JSONDecodeError) as e:
            print(f"Error loading items: {e}")
            return []

            # Maybe show message or add reward?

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


    def begin_chapter_four(self):
        """Your home has power. The strangers in town are your neighbours now."""
        self.shops.remember("chapter_four")
        self.awakening.story += self.shops.words["opening"]
        self.residents.arrive()

    def update(self, dt):
        """Update game state"""
        self.factions.update(dt)
        self.music.update(dt)

        # Planets keep moving unless the game is paused by a menu
        paused = self.menu_showing()
        if not paused and self.game_state not in [GameState.MAIN_MENU, GameState.SAVE_MENU, GameState.LOAD_MENU]:
            self.nav.update(dt)
            if self.game_state != GameState.SPACE_TRAVEL and self.docked_location:
                self.space_travel.fleet.pirates.umpire.update(self.nav, on_foot=True)     # The war game goes on without you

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
                self.boarding.update(dt)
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
            if not paused:
                self.fly(dt)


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