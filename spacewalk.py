# Asteroid Frontier RPG
# Spacewalks: going out through the airlock, the red patches on the hull, and mending them.
# hull_patches.py keeps count of the damage.
# The game class in the main file is one of these, so it has all of these functions.

import pygame
import os
import random
import math

from game_structure import GameState
from screens import SCREEN_HEIGHT, SCREEN_WIDTH, TILE_SIZE


class Spacewalk:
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
