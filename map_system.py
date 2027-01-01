# Asteroid Frontier RPG
# Map and Level System, 3/14/25

import pygame
import csv
import os
import random

# Letters you can't walk through, on top of rock and walls. The same letters are open on the other maps.
SOLID_HERE = {
    "psyche_township.csv": "PVGX",      # Neighbours' doors, carved windows, plant beds, lamp posts
    "rusty_rocket.csv": "PVX",          # The captain's hatch, windows, lamps
    "shipyard_station.csv": "VGXTCBMS", # Windows, the fountain, palms, and all the furniture
    "high_bay.csv": "VTCBMS",           # The lounge's windows, and everything standing on the floor
    "luna_spaceport.csv": "PVGXSBTMC",  # The locked back room, windows, regolith jars, thumb-scan pillars, and the furniture
    "luna_junkyard.csv": "S",           # Crates
    "pallas_wardenhouse.csv": "TC",     # Tables and chairs. Everything else that blocks is a prop
    "ceres_port.csv": "TC",             # The same
    "gun_shop.csv": "TGSX",             # The counters, crates and lamps. The range is on the far side of the long counter
    "port_arms.csv": "TGSX",            # The same
    "commons_armory.csv": "TGSX",       # The same
}

# Letters only a place with floors has (floors.py). Anywhere else they're plain floor, as they always were.
STACKED = {"^": "stairs_up", ">": "stairs_right", "v": "stairs_down", "<": "stairs_left", "o": "opening", "=": "lift",
           "_": "crawlway", "%": "passage"}


def read_rows(path):
    """A map file's rows, without its comments and empty lines."""
    with open(path, 'r') as file:
        return [line.strip() for line in file if line.strip() and not line.strip().startswith('#')]


class Tile(pygame.sprite.Sprite):
    def __init__(self, image, x, y, tile_type):
        super().__init__()
        self.image = image
        self.rect = self.image.get_rect()
        self.rect.x = x
        self.rect.y = y
        self.tile_type = tile_type  # Can be "wall", "floor", "door", etc.

class Map:
    def __init__(self, map_file, tile_size, rows=None, solid=""):
        """rows: one floor of a stacked place, instead of reading the file. solid goes with it."""
        self.tile_size = tile_size
        self.rows = rows
        self.solid = SOLID_HERE.get(map_file, "") + solid
        self.start_x, self.start_y = 0, 0  # Starting position for the player
        self.walls = pygame.sprite.Group()
        self.floor_tiles = pygame.sprite.Group()
        self.objects = pygame.sprite.Group()
        self.doors = pygame.sprite.Group()
        self.npcs = pygame.sprite.Group()
        self.all_sprites = pygame.sprite.Group()
        self.npc_positions = {}  # Dictionary to store NPC starting positions
        self.layout = []  # Store raw layout for easier access
        self.markers = {}  # Every letter on the map -> the tiles it's on, as it was in the file
        
        # Colors for different tile types
        self.tile_colors = {
            'W': (100, 100, 100),  # Wall - Gray
            'F': (50, 50, 50),     # Floor - Dark Gray
            'D': (150, 75, 0),     # Door - Brown
            'T': (120, 60, 20),    # Table - Dark Brown
            'C': (160, 82, 45),    # Chair - Sienna
            'B': (139, 69, 19),    # Bar/Bed - Saddle Brown
            'S': (160, 120, 90),   # Storage - Tan
            'M': (70, 70, 90),     # Machine/Military - Blue-Gray
            'G': (173, 216, 230),  # Glass/Guard - Light Blue
            'P': (169, 169, 169),  # Prison Cell - Dark Gray
            'V': (135, 206, 235),  # Viewport - Sky Blue
            'H': (105, 105, 105),  # Hangar/Helm - Dim Gray
            'X': (192, 192, 192),  # Exhibit - Silver
            'R': (128, 128, 128),  # Robot - Gray
            'E': (0, 128, 0),      # Exit - Green
            'Z': (70, 220, 255),   # Charging kiosk: props.py stands it here, and makes it solid
            'I': (150, 95, 75),    # Iron vein - Rust
            'U': (200, 125, 55),   # Copper vein - Orange
            'N': (205, 205, 225),  # Titanium vein - Pale
            'J': (170, 45, 45),    # Hull breach - Red
            'Q': (190, 160, 40),   # Broken power coupling - Yellow
            'Y': (110, 90, 150),   # Bed - Purple
            'A': (0, 150, 90),     # Entrance to a building - Green
            'K': (126, 112, 88),   # Rock you can carve into a home - Raw metal
            'L': (126, 112, 88),   # Rock where the home's door goes
            'O': (90, 80, 40),     # The home's power meter - Dull brass
            '&': (110, 100, 95),   # A heap of scrap: salvage.py digs through it
            '~': (0, 0, 0)         # Void: nothing there. A backdrop shows through, if the place has one
        }
        
        # Load the map data
        self.width = 0
        self.height = 0
        self.load_map(map_file)
    
    def create_placeholder_tile(self, color):
        """Create a placeholder surface for a tile"""
        surface = pygame.Surface((self.tile_size, self.tile_size))
        surface.fill(color)
        return surface
    
    def load_map(self, map_file):
        """Load map from a CSV file"""
        try:
            # Determine the map path
            map_path = os.path.join('assets', 'maps', map_file)
            print(f"Loading map from: {map_path}")
            
            # Check if file exists
            if self.rows is None and not os.path.exists(map_path):
                print(f"Map file not found: {map_path}")
                return self.create_test_map()
                
            # Read the map file
            self.layout = read_rows(map_path) if self.rows is None else list(self.rows)
            for y, row in enumerate(self.layout):
                for x, char in enumerate(row):
                    # Create the appropriate tile based on the character
                    self.create_tile(char, x * self.tile_size, y * self.tile_size, x, y)
                    self.markers.setdefault(char, []).append((x, y))
            
            # Calculate map dimensions
            self.width = max([len(row) for row in self.layout]) * self.tile_size
            self.height = len(self.layout) * self.tile_size
            
            print(f"Map loaded with dimensions {self.width}x{self.height}")
            return True
            
        except Exception as e:
            print(f"Error loading map {map_file}: {e}")
            return self.create_test_map()
    
    def create_tile(self, char, pos_x, pos_y, grid_x, grid_y):
        """Create a tile based on its character representation"""
        if char == '@':  # Player starting position
            floor = Tile(self.create_placeholder_tile(self.tile_colors['F']), pos_x, pos_y, 'floor')
            self.floor_tiles.add(floor)
            self.all_sprites.add(floor)
            
            # Store player start position
            self.start_x = pos_x
            self.start_y = pos_y
            
        elif char in '123456789':  # NPC position
            floor = Tile(self.create_placeholder_tile(self.tile_colors['F']), pos_x, pos_y, 'floor')
            self.floor_tiles.add(floor)
            self.all_sprites.add(floor)
            
            # Store NPC position
            self.npc_positions[int(char)] = (pos_x, pos_y)
            
        elif char == 'W':  # Wall
            wall = Tile(self.create_placeholder_tile(self.tile_colors['W']), pos_x, pos_y, 'wall')
            self.walls.add(wall)
            self.all_sprites.add(wall)
            
        elif char in 'KLO':  # A homestead plot: solid until homestead.py opens it up
            rock = Tile(self.create_placeholder_tile(self.tile_colors[char]), pos_x, pos_y, char.lower())
            self.walls.add(rock)
            self.all_sprites.add(rock)
            
        elif char == '~':  # Void: you can't walk into it, and props.py may show a backdrop through it
            void = Tile(self.create_placeholder_tile(self.tile_colors['~']), pos_x, pos_y, 'void')
            self.walls.add(void)
            self.all_sprites.add(void)
            
        elif char == 'A':  # Entrance to a building: solid, and buildings.py opens it with E
            entrance = Tile(self.create_placeholder_tile(self.tile_colors['A']), pos_x, pos_y, 'a')
            self.walls.add(entrance)
            self.objects.add(entrance)
            self.all_sprites.add(entrance)
            
        elif char == '&':  # A heap of scrap: solid, and salvage.py digs through it with E
            heap = Tile(self.create_placeholder_tile(self.tile_colors['&']), pos_x, pos_y, 'heap')
            self.walls.add(heap)
            self.objects.add(heap)
            self.all_sprites.add(heap)
            
        elif char == 'D':  # Door
            door = Tile(self.create_placeholder_tile(self.tile_colors['D']), pos_x, pos_y, 'door')
            self.doors.add(door)
            self.all_sprites.add(door)
            
        elif char == 'E':  # Exit
            exit_tile = Tile(self.create_placeholder_tile(self.tile_colors['E']), pos_x, pos_y, 'exit')
            exit_tile.is_exit = True  # Make sure this attribute is set
            self.objects.add(exit_tile)
            self.all_sprites.add(exit_tile)
            
        elif char == 'H':  # Hangar/Helm - special handling for ship controls
            helm = Tile(self.create_placeholder_tile(self.tile_colors['H']), pos_x, pos_y, 'helm')
            helm.tile_type = 'helm'  # Specifically mark as helm for interaction
            self.objects.add(helm)
            self.all_sprites.add(helm)
            
        elif char in self.tile_colors:  # Other defined tile types
            tile_color = self.tile_colors[char]
            tile = Tile(self.create_placeholder_tile(tile_color), pos_x, pos_y, char.lower())
            
            if char == 'F':
                self.floor_tiles.add(tile)
            else:
                self.objects.add(tile)
            if char in self.solid:
                self.walls.add(tile)
                
            self.all_sprites.add(tile)
            
        elif self.rows is not None and char in STACKED:  # Stairs and so on, in a place with floors
            way = Tile(self.create_placeholder_tile(self.tile_colors['F']), pos_x, pos_y, STACKED[char])
            self.floor_tiles.add(way)
            self.all_sprites.add(way)

        else:  # Default to floor for any other character
            floor = Tile(self.create_placeholder_tile(self.tile_colors['F']), pos_x, pos_y, 'floor')
            self.floor_tiles.add(floor)
            self.all_sprites.add(floor)
    
    def create_test_map(self):
        """Create a simple test map when loading fails"""
        print("Creating test map")
        
        # Create a simple room with walls around the edges
        for x in range(25):
            for y in range(20):
                if x == 0 or x == 24 or y == 0 or y == 19:
                    # Create a wall
                    wall = Tile(self.create_placeholder_tile(self.tile_colors['W']), 
                               x * self.tile_size, y * self.tile_size, 'wall')
                    self.walls.add(wall)
                    self.all_sprites.add(wall)
                else:
                    # Create a floor tile
                    floor = Tile(self.create_placeholder_tile(self.tile_colors['F']), 
                                x * self.tile_size, y * self.tile_size, 'floor')
                    self.floor_tiles.add(floor)
                    self.all_sprites.add(floor)
        
        # Add a test exit
        exit_tile = Tile(self.create_placeholder_tile(self.tile_colors['E']), 
                        12 * self.tile_size, 18 * self.tile_size, 'exit')
        exit_tile.is_exit = True
        self.objects.add(exit_tile)
        self.all_sprites.add(exit_tile)
        
        # Set dimensions
        self.width = 25 * self.tile_size
        self.height = 20 * self.tile_size
        
        # Set player start position
        self.start_x = 12 * self.tile_size
        self.start_y = 10 * self.tile_size
        
        return True

class Camera:
    def __init__(self, width, height):
        self.camera = pygame.Rect(0, 0, width, height)
        self.width = width
        self.height = height
        self.map_width = 0
        self.map_height = 0
        
    def set_map_size(self, map_width, map_height):
        """Set the size of the map to properly constrain the camera"""
        self.map_width = map_width
        self.map_height = map_height
        
    def apply(self, entity):
        """Return a rect with camera offset applied"""
        if hasattr(entity, 'rect'):
            new_rect = entity.rect.copy()
            new_rect.x += self.camera.x
            new_rect.y += self.camera.y
            return new_rect
        elif isinstance(entity, pygame.Rect):
            return entity.move(self.camera.topleft)
        else:
            return entity
        
    def update(self, target):
        """Update camera position to track target (usually the player)"""
        # Calculate camera offset to center the target
        x = -target.rect.centerx + int(self.width / 2)
        y = -target.rect.centery + int(self.height / 2)
        
        # Limit the camera so we don't see beyond the map edges
        if self.map_width > 0:
            x = min(0, x)  # left limit
            x = max(-(self.map_width - self.width), x)  # right limit
            
        if self.map_height > 0:
            y = min(0, y)  # top limit
            y = max(-(self.map_height - self.height), y)  # bottom limit
        
        # A map smaller than the screen goes in the middle
        if 0 < self.map_width < self.width:
            x = (self.width - self.map_width) // 2
        if 0 < self.map_height < self.height:
            y = (self.height - self.map_height) // 2
        
        # Update camera position
        self.camera = pygame.Rect(x, y, self.width, self.height)

class Level:
    def __init__(self, level_id, map_file, screen_width, screen_height, tile_size=32, rows=None, solid=""):
        self.id = level_id
        self.name = level_id
        self.map = Map(map_file, tile_size, rows, solid)
        self.camera = Camera(screen_width, screen_height)
        self.camera.set_map_size(self.map.width, self.map.height)
        
        # Group all necessary components into a dictionary for easy access
        self.components = {
            "name": level_id,
            "walls": self.map.walls,
            "floor": self.map.floor_tiles,
            "objects": self.map.objects,
            "doors": self.map.doors,
            "all_sprites": self.map.all_sprites,
            "npc_positions": self.map.npc_positions,
            "player_start": (self.map.start_x, self.map.start_y),
            "width": self.map.width,
            "height": self.map.height,
            "layout": self.map.layout,
            "markers": self.map.markers
        }
        
    def get_data(self):
        """Get all level data as a dictionary"""
        return self.components
    
    def setup_npcs(self, npc_data):
        """
        Add NPCs to the level based on provided data
        npc_data is a list of dictionaries containing NPC information
        """
        for npc_info in npc_data:
            x = npc_info.get('x', 0) * self.map.tile_size
            y = npc_info.get('y', 0) * self.map.tile_size
            # Create NPC (would use your actual NPC class)
            # npc = NPC(x, y, npc_info['name'], npc_info['dialogue'])
            # self.map.npcs.add(npc)
            # self.map.all_sprites.add(npc)
    
    def draw(self, screen, player, camera):
        """Draw the level with camera offset"""
        # Update camera to follow player
        camera.update(player)
        
        # Draw all sprites with camera offset
        for sprite in self.map.all_sprites:
            screen.blit(sprite.image, camera.apply(sprite))