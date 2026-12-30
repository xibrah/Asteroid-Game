import pygame
import math
import random

from asteroid import AsteroidField, ResourceRegistry, Asteroid, ResourceParticle

BASE_WEAPON_DAMAGE = 30    # Before any upgrades. Those are in merchant_system.py.

# The sky, far to near. The far picture moves this much for every step the ship takes...
FAR_SPEED = .05
# ...and each layer of stars this much, with this many stars. 1 moves with the asteroids.
STAR_LAYERS = ((.25, 90), (.6, 70))
SKY_SIZE = 1024            # The sky repeats every this many steps. At least as big as the screen.
SHOT_SECONDS = .1          # How long a shot stays on the screen

# The faction ships (Earth, Mars, Pallas, the township's miners) are in space_npcs.py, and every number
# about them is in assets/data/space_factions.json.

# Space Travel MVP
class SpaceTravel:
    def __init__(self, screen_width, screen_height):
        # Display dimensions
        self.screen_width = screen_width
        self.screen_height = screen_height
        
         # Initialize the ship
        from ship import Ship
        self.ship = Ship()  # Load default ship or specify a layout file
        
        # Ship properties
        self.ship_pos = [screen_width // 2, screen_height // 2]  # Center of screen
        self.ship_angle = 0  # Facing up
        self.ship_velocity = [0, 0]
        
        # Get movement properties from the ship
        self.rotation_speed = self.ship.rotation_speed
        self.thrust_power = self.ship.thrust_power
        self.max_speed = self.ship.max_speed
        self.friction = 0.98  # Slows ship gradually
        
        # Background stars, in layers that move at different speeds: the far ones barely move
        self.stars = []
        self.generate_stars(160)
        self.sky = None     # Made the first time space is drawn
        
        # Locations 
        self.locations = {}
        self.nav = None  # Set by the main game; knows where every location is
        
        # Camera properties (camera is centered on ship)
        self.camera_offset = [0, 0]
        
        # Track if we're near a location
        self.near_location = None

        # Initialize asteroid field
        self.asteroid_field = AsteroidField(10000, 8000)
        print("Asteroid field created in SpaceTravel initialization")
        
        # Weapon properties
        self.weapon_damage = BASE_WEAPON_DAMAGE
        self.weapon_cooldown = 250  # milliseconds
        self.last_weapon_fire = 0
        self.shot = None            # (angle, length, when it goes) while a shot is on the screen

        # Faction ships. They know your faction points through self.game, which the main game sets.
        from space_npcs import Fleet
        from sun import Sun
        self.game = None
        self.sun = Sun()              # Before the fleet: its ships steer round the Sun
        self.fleet = Fleet(self)

    def generate_stars(self, count):
        """Generate random stars for the background"""
        self.stars = []
        for _ in range(count):
            # Stars are positioned in world space
            x = random.randint(0, 1999)
            y = random.randint(0, 1999)
            size = random.randint(1, 3)
            brightness = random.randint(100, 255)
            self.stars.append({
                'pos': [x, y],
                'size': size,
                'color': (brightness, brightness, brightness)
            })
        print(f"Generated {count} stars for space background")
    
    def make_sky(self):
        """The far layer is one picture: assets/art/backdrops/space.png if there is one, or a made-up nebula."""
        import art
        far = art.picture("backdrops", "space")
        if not far:
            pick = random.Random(7)
            small = SKY_SIZE // 16     # Drawn small, then stretched: that makes the clouds soft
            haze = pygame.Surface((small, small))
            for _ in range(14):     # Clouds of colour
                color = pick.choice(((90, 50, 150), (40, 80, 150), (130, 50, 90), (40, 110, 120)))
                x, y, size = pick.randrange(small), pick.randrange(small), pick.randint(small // 10, small // 4)
                for ring in range(5):
                    radius = size * (5 - ring) // 5
                    cloud = pygame.Surface((radius * 2 + 1, radius * 2 + 1), pygame.SRCALPHA)
                    pygame.draw.circle(cloud, color + (14,), (radius, radius), radius)
                    for dx in (-small, 0, small):     # Drawn on every side, so the edges join up
                        for dy in (-small, 0, small):
                            haze.blit(cloud, (x + dx - radius, y + dy - radius))
            far = pygame.transform.smoothscale(haze, (SKY_SIZE, SKY_SIZE))
            for _ in range(260):     # Faint, far stars
                bright = pick.randint(50, 120)
                far.set_at((pick.randrange(SKY_SIZE), pick.randrange(SKY_SIZE)), (bright, bright, bright + 20))
        if pygame.display.get_surface():
            far = far.convert()
        layers = []
        for speed, count in STAR_LAYERS:
            pick = random.Random(int(speed * 100))
            layers.append((speed, [(pick.randrange(SKY_SIZE), pick.randrange(SKY_SIZE),
                                    1 + (speed > .5) * pick.randint(0, 1), pick.randint(120, 255)) for _ in range(count)]))
        self.sky = (far, layers)

    def draw_sky(self, screen):
        if not self.sky:
            self.make_sky()
        far, layers = self.sky
        width, height = far.get_size()
        left = -int(self.camera_offset[0] * FAR_SPEED) % width - width
        top = -int(self.camera_offset[1] * FAR_SPEED) % height - height
        for x in range(left, self.screen_width, width):
            for y in range(top, self.screen_height, height):
                screen.blit(far, (x, y))
        for speed, stars in layers:
            shift_x, shift_y = int(self.camera_offset[0] * speed), int(self.camera_offset[1] * speed)
            for x, y, size, bright in stars:
                x, y = (x - shift_x) % SKY_SIZE, (y - shift_y) % SKY_SIZE
                if x < self.screen_width and y < self.screen_height:
                    screen.fill((bright, bright, bright), (x, y, size, size))

    def add_location(self, location_id, name, color=(200, 200, 200)):
        """Add a location that can be visited"""
        self.locations[location_id] = {
            'name': name,
            'color': color,
            'radius': 20  # Size of location marker
        }
    
    def marker(self, loc_id):
        """A place's picture in assets/art/space, or None."""
        import art
        return art.picture("space", loc_id)

    def update(self, keys, dt, player_inventory=None):
        """Update ship position and check for nearby locations"""
        # Handle rotation
        if keys[pygame.K_LEFT]:
            self.ship_angle = (self.ship_angle - self.rotation_speed) % 360
        if keys[pygame.K_RIGHT]:
            self.ship_angle = (self.ship_angle + self.rotation_speed) % 360
        
        # Handle thrust
        if keys[pygame.K_UP]:
            # Convert angle to radians
            angle_rad = math.radians(self.ship_angle)
            
            # Calculate thrust vector
            thrust_x = math.sin(angle_rad) * self.thrust_power
            thrust_y = -math.cos(angle_rad) * self.thrust_power
            
            # Apply thrust to velocity
            self.ship_velocity[0] += thrust_x
            self.ship_velocity[1] += thrust_y
            
            # Limit max speed
            speed = math.sqrt(self.ship_velocity[0]**2 + self.ship_velocity[1]**2)
            if speed > self.max_speed:
                self.ship_velocity[0] = (self.ship_velocity[0] / speed) * self.max_speed
                self.ship_velocity[1] = (self.ship_velocity[1] / speed) * self.max_speed
        
        # Apply friction to gradually slow down
        self.ship_velocity[0] *= self.friction
        self.ship_velocity[1] *= self.friction
        
        # Update ship position
        self.ship_pos[0] += self.ship_velocity[0]
        self.ship_pos[1] += self.ship_velocity[1]
        
        # Update camera to follow ship
        self.camera_offset[0] = self.ship_pos[0] - self.screen_width // 2
        self.camera_offset[1] = self.ship_pos[1] - self.screen_height // 2
        
        # Update asteroid field
        if hasattr(self, 'asteroid_field'):
            self.asteroid_field.update(dt, self.ship_pos[0], self.ship_pos[1], 
                                      self.screen_width, self.screen_height)
            
            # Get cargo capacity from ship
            cargo_capacity = getattr(self.ship, 'cargo_capacity', 100)

            # Collect resources that are near the ship
            collected = self.asteroid_field.collect_resources(
                self.ship_pos[0], self.ship_pos[1], 80, player_inventory, cargo_capacity
            )
    
            # Display cargo full warning if needed
            if hasattr(self.asteroid_field, 'cargo_full_message') and self.asteroid_field.cargo_full_message:
                print("Cargo hold full! Cannot collect more resources.")
                # Reset the message flag so it doesn't spam
                self.asteroid_field.cargo_full_message = False
            
            # Debug - show what was collected
            if collected:
                for resource_name, amount in collected:
                    print(f"Collected {amount} {resource_name}")

        # The Sun: asteroids that drift into it burn up, and its heat eats your shield and hull
        if hasattr(self, 'asteroid_field'):
            self.sun.burn_asteroids(self.asteroid_field)
        if self.sun.burn(self.ship, self.ship_pos, dt):
            self.fleet.shot_down = "sun"     # That's the end of you

        if self.nav:
            self.fleet.update(dt, self.nav)

        # Check for nearby locations
        self.near_location = None
        for loc_id, location in self.locations.items():
            x, y = self.nav.space_position(loc_id)
            dx = self.ship_pos[0] - x
            dy = self.ship_pos[1] - y
            distance = math.sqrt(dx**2 + dy**2)
            
            if distance < 100:  # Close enough to dock
                self.near_location = loc_id
                break
    
    def space_view_state(self):
        """What space looks like now, as plain dicts and lists, for VR. Reads and changes nothing (space_view.py)."""
        import space_view
        return space_view.space_view_state(self)

    def draw(self, screen):
        """Draw the space view with improved ship rotation handling"""
        # The far sky, then two nearer layers of stars, each moving faster than the last
        self.draw_sky(screen)
        self.sun.draw(screen, self.camera_offset)
    
        # Draw asteroid field
        if hasattr(self, 'asteroid_field'):
            self.asteroid_field.draw(screen, self.camera_offset)
                
        # Draw locations
        for loc_id, location in self.locations.items():
            # Convert world position to screen position
            x, y = self.nav.space_position(loc_id)
            screen_x = int(x - self.camera_offset[0])
            screen_y = int(y - self.camera_offset[1])
        
            # Only draw if on or near screen
            if (-200 <= screen_x < self.screen_width + 200 and 
                -200 <= screen_y < self.screen_height + 200):
                # Its picture in assets/art/space, or a circle in its faction's colour
                picture = self.marker(loc_id)
                if picture:
                    screen.blit(picture, (screen_x - picture.get_width() // 2, screen_y - picture.get_height() // 2))
                    below = picture.get_height() // 2 + 8
                else:
                    pygame.draw.circle(screen, location['color'], (screen_x, screen_y), location['radius'])
                    below = 30
            
                # Draw location name
                font = pygame.font.Font(None, 24)
                text = font.render(location['name'], True, (255, 255, 255))
                screen.blit(text, (screen_x - text.get_width() // 2, screen_y + below))

        # Faction ships, under yours
        self.fleet.draw(screen, self.camera_offset)

        # A shot you fired, for a moment
        if self.shot:
            angle, length, until = self.shot
            if pygame.time.get_ticks() > until:
                self.shot = None
            else:
                start = (self.screen_width // 2, self.screen_height // 2)
                end = (int(start[0] + math.sin(math.radians(angle)) * length),
                       int(start[1] - math.cos(math.radians(angle)) * length))
                pygame.draw.line(screen, (255, 90, 70), start, end, 4)
                pygame.draw.line(screen, (255, 228, 120), start, end, 2)
    
        # Draw the ship using the tile-based rendering
        self.ship.draw(screen, self.screen_width // 2, self.screen_height // 2, self.ship_angle)
    
        # Draw engine flames if thrusting
        if pygame.key.get_pressed()[pygame.K_UP]:
            self.draw_engine_flames(screen)
    
        # Draw HUD, warmer the closer you are to the Sun
        self.sun.draw_heat(screen, pygame.font.Font(None, 40))
        self.draw_hud(screen)

    def fire_weapon(self, x, y, angle):
        """Fire weapon in direction of ship angle. The shot is drawn by draw(), for SHOT_SECONDS."""
        angle_rad = math.radians(angle)
        laser_length = 300
        
        # Check cooldown
        current_time = pygame.time.get_ticks()
        if current_time - self.last_weapon_fire < self.weapon_cooldown:
            # Weapon still on cooldown
            return None
        
        # Update last fire time
        self.last_weapon_fire = current_time
        self.shot = (angle, laser_length, current_time + int(SHOT_SECONDS * 1000))

        # The beam stops at the first thing it touches, an asteroid or a ship, not only at its far end
        destroyed_asteroids = []
        if hasattr(self, 'asteroid_field'):
            rock = None
            for distance in range(0, laser_length + 1, 10):
                hit_x = x + math.sin(angle_rad) * distance
                hit_y = y - math.cos(angle_rad) * distance
                rock = self.asteroid_field.check_player_collision(hit_x, hit_y, 0)
                if rock:
                    break
            reach = distance if rock else laser_length
            ship_at = self.fleet.player_shot((x, y), angle, reach, self.weapon_damage)
            if ship_at is not None:
                self.shot = (angle, ship_at, self.shot[2])
            elif rock:
                self.shot = (angle, distance, self.shot[2])
                destroyed_asteroids = self.asteroid_field.handle_weapon_hit(
                    rock.x, rock.y, 15, self.weapon_damage)
            if destroyed_asteroids:
                print(f"Hit {len(destroyed_asteroids)} asteroids!")
        else:
            print("No asteroid field available")
        
        return destroyed_asteroids

    def draw_engine_flames(self, screen):
        """Draw engine flames from the thruster tiles with corrected direction"""
        # Get thruster positions from the ship
        thrust_points = self.ship.get_thrust_points()
    
        # Calculate the position where flames should appear based on ship rotation
        angle_rad = math.radians(self.ship_angle)
        center_x = self.screen_width // 2
        center_y = self.screen_height // 2
    
        for base_x, base_y in thrust_points:
            # Rotate the thruster position around the ship center
            # First translate to origin
            rel_x = base_x - self.ship.width * self.ship.tile_size / 2
            rel_y = base_y - self.ship.height * self.ship.tile_size / 2
        
            # Then rotate
            rot_x = rel_x * math.cos(angle_rad) - rel_y * math.sin(angle_rad)
            rot_y = rel_x * math.sin(angle_rad) + rel_y * math.cos(angle_rad)
        
            # Translate back to screen position
            flame_base_x = center_x + rot_x
            flame_base_y = center_y + rot_y
        
            # Determine the flame direction based on thruster position relative to center
            # First find what direction this thruster is pointing in the original ship layout
            # Assuming thrusters at the bottom should point down, top point up, etc.
        
            # Find the direction from center to thruster in the original layout
            ship_center_x = self.ship.width * self.ship.tile_size / 2
            ship_center_y = self.ship.height * self.ship.tile_size / 2
            dir_x = base_x - ship_center_x
            dir_y = base_y - ship_center_y
        
            # Normalize the direction
            length = math.sqrt(dir_x**2 + dir_y**2)
            if length > 0:
                dir_x /= length
                dir_y /= length
        
            # Rotate this direction vector by the ship angle
            rot_dir_x = dir_x * math.cos(angle_rad) - dir_y * math.sin(angle_rad)
            rot_dir_y = dir_x * math.sin(angle_rad) + dir_y * math.cos(angle_rad)
        
            # Flame points outward from the thruster in this direction
            flame_length = random.randint(10, 15)
            flame_width = 5
        
            # Create flame points
            flame_points = [
                (flame_base_x, flame_base_y),  # Base of flame
                (flame_base_x + flame_width * rot_dir_y, flame_base_y - flame_width * rot_dir_x),  # Side 1
                (flame_base_x + flame_length * rot_dir_x, flame_base_y + flame_length * rot_dir_y),  # Tip
                (flame_base_x - flame_width * rot_dir_y, flame_base_y + flame_width * rot_dir_x)   # Side 2
            ]
            pygame.draw.polygon(screen, (255, 165, 0), flame_points)
        
            # Inner flame (slightly smaller)
            inner_length = flame_length - 5
            inner_width = flame_width * 0.6
            inner_flame_points = [
                (flame_base_x, flame_base_y),  # Base of inner flame
                (flame_base_x + inner_width * rot_dir_y, flame_base_y - inner_width * rot_dir_x),  # Side 1
                (flame_base_x + inner_length * rot_dir_x, flame_base_y + inner_length * rot_dir_y),  # Tip
                (flame_base_x - inner_width * rot_dir_y, flame_base_y + inner_width * rot_dir_x)   # Side 2
            ]
            pygame.draw.polygon(screen, (255, 255, 0), inner_flame_points)
        
    def draw_hud(self, screen):
        """Draw heads-up display with ship stats and controls"""
        # Draw location proximity alert
        if self.near_location:
            location = self.locations[self.near_location]
            font = pygame.font.Font(None, 32)
            text = font.render(f"Press E to dock at {location['name']}", True, (0, 255, 0))
            screen.blit(text, (self.screen_width // 2 - text.get_width() // 2, 50))
   
        # Draw controls info
        font = pygame.font.Font(None, 24)
        controls = font.render("Arrow Keys: Steer/Thrust | SPACE: Fire | N: Next Destination | Q: Map | ESC: Exit Space", True, (200, 200, 200))
        screen.blit(controls, (20, self.screen_height - 30))
    
        # Draw speed indicator
        speed = math.sqrt(self.ship_velocity[0]**2 + self.ship_velocity[1]**2)
        speed_percent = int((speed / self.max_speed) * 100)
        speed_text = font.render(f"Speed: {speed_percent}%", True, (255, 255, 255))
        screen.blit(speed_text, (20, 20))
    
        # Draw ship stats
        if self.ship.shield_strength > 0:
            shield_text = font.render(f"Shield: {int(self.ship.shield_strength)}", True, (100, 255, 255))
            screen.blit(shield_text, (20, 50))
    
        hull_text = font.render(f"Hull: {self.ship.hull_strength}", True, (150, 150, 255))
        screen.blit(hull_text, (20, 80))
        
        # Draw weapon info
        weapon_text = font.render(f"Weapon: Ready", True, (255, 100, 100))
        if pygame.time.get_ticks() - self.last_weapon_fire < self.weapon_cooldown:
            weapon_text = font.render(f"Weapon: Charging", True, (200, 200, 100))
        screen.blit(weapon_text, (20, 110))
        
        # Draw resource info if we have any
        if hasattr(self, 'asteroid_field'):
            resources = self.asteroid_field.get_collected_resources()
            if resources:
                resource_y = 170      # Under the cargo total
                for resource_name, amount in resources.items():
                    resource_text = font.render(f"{resource_name.title()}: {amount}", True, (100, 255, 100))
                    screen.blit(resource_text, (35, resource_y))
                    resource_y += 25
         # Draw cargo usage if we have an asteroid field
        if hasattr(self, 'asteroid_field'):
            # Calculate current usage
            cargo_usage = sum(self.asteroid_field.collected_resources.values()) + self.asteroid_field.other_cargo()
            cargo_capacity = getattr(self.ship, 'cargo_capacity', 100)
        
            # Determine color based on fullness
            if cargo_usage >= cargo_capacity:
                cargo_color = (255, 0, 0)  # Red when full
            elif cargo_usage >= cargo_capacity * 0.8:
                cargo_color = (255, 255, 0)  # Yellow when getting full
            else:
                cargo_color = (0, 255, 0)  # Green when plenty of space
        
            # Draw cargo text
            cargo_text = font.render(f"Cargo: {cargo_usage}/{cargo_capacity}", True, cargo_color)
            screen.blit(cargo_text, (20, 140))
        
            # If cargo is full, show warning
            if cargo_usage >= cargo_capacity:
                warning_text = font.render("CARGO HOLD FULL!", True, (255, 0, 0))
                screen.blit(warning_text, (self.screen_width // 2 - warning_text.get_width() // 2, self.screen_height - 65))
