# Asteroid Frontier RPG
# Places: loading one with its people and furniture, the ways out, and travelling between them, the ship's cabin included.
# stacked_places.py has the floors, buildings.py the doors, and surface.py the outside.
# The game class in the main file is one of these, so it has all of these functions.

import pygame
import os
import math
import json
import surface
import art

from game_structure import GameState
from map_system import Level
from character_system import NPC as NPCCharacter
from navigation import TRAVELS_WITH
from screens import SCREEN_HEIGHT, SCREEN_WIDTH, TILE_SIZE


class Places:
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
            self.salvage.arrive()
            if location_id == surface.NAME:
                self.surface.arrive()
            if location_id in self.gun_range.counters:
                self.gun_range.arrive()
            self.gun_rules.arrive()
            self.boarding.arrive()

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
            if self.boarding.active:
                return valid_destinations      # There are pirates in the airlock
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
        if self.boarding.active:
            self.boarding.say("held")
            return True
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
        if self.boarding.active:
            self.near_exit = self.near_helm = False
            return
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
        if self.boarding.active:
            self.boarding.say("held")
            return False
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
