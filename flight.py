# Asteroid Frontier RPG
# Flying: the map of the solar system, leaving a dock, coming into one, and the ship's gun.
# space_travel.py moves the ship and everything round it, and navigation.py keeps the planets going.
# The game class in the main file is one of these, so it has all of these functions.

import pygame
import math

from game_structure import GameState
from space_travel_system import SystemMap, Location
from screens import SCREEN_HEIGHT, SCREEN_WIDTH


class Flight:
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
            self.space_travel.fleet.pirates.launched(self.docked_location, self.nav)
            self.docked_location = None

            # Set game state
            self.game_state = GameState.SPACE_TRAVEL
            print("Space travel mode activated successfully")
            return True
        
        except Exception as e:
            print(f"ERROR initializing space travel: {e}")
            return False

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
    
        self.space_travel.fleet.pirates.docked(location_id, self.nav)

        # First enter the ship cabin
        success = self.enter_ship_cabin()
    
        # Store the destination for when player uses the exit
        self.docked_location = self.nav.landing_place(location_id)
    
        return success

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

    def fly(self, dt):
        """A moment in space: move, dock and shoot, by the keys that are held down."""
        keys = pygame.key.get_pressed()  # Get current keys
        
        # Handle ship movement
        self.space_travel.update(keys, dt)
        self.nav.ship_pos = list(self.space_travel.ship_pos)
        if self.space_travel.fleet.shot_down:
            by = self.space_travel.fleet.shot_down
            self.space_travel.fleet.shot_down = False
            if by == "boarded":
                self.boarding.begin(self.space_travel.fleet.pirates.boarder)
                return
            self.awakening.shot_down(by == "sun")
            if by == "pirates":
                self.awakening.story.append(self.space_travel.fleet.pirates.words["tug"])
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
