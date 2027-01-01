# Asteroid Frontier RPG
# What the flat game draws: the world, the hints, the menu and its tabs, and the travel list. Only drawing belongs here.
# The 3D game only borrows it for flat pictures.
# The game class in the main file is one of these, so it has all of these functions.

import pygame
import random
import factions
import art

from game_structure import GameState

SCREEN_WIDTH = 1024
SCREEN_HEIGHT = 768
TILE_SIZE = 32
FPS = 60
WHITE = (255, 255, 255)


class Screens:
    def draw(self):
        """Render the game"""
        # Clear screen
        self.screen.fill((0, 0, 0))
    
        if self.game_state == GameState.MAIN_MENU:
            self.draw_main_menu()
        
        elif self.game_state in [GameState.OVERWORLD, GameState.DIALOGUE]:
            # Draw level with camera offset
            self.camera.update(self.player)
        
            self.draw_world()
        
            # Draw dialogue if active
            if self.dialogue_manager.is_dialogue_active():
                self.dialogue_manager.draw(self.screen)
        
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
                self.space_travel.draw(self.screen)
                top_speed = self.space_travel.max_speed * self.space_travel.friction * FPS
                self.nav.draw_arrow(self.screen, self.space_travel.ship_pos, top_speed)
                self.awakening.draw_battery(self.screen, SCREEN_WIDTH - 244, 20)

                if self.menu_showing():
                    self.draw_menu_screen()
                
        elif self.game_state == GameState.MERCHANT:
            # First draw the game underneath
            self.draw_world()

            # Then draw the merchant interface
            if hasattr(self, 'merchant_system'):
                self.merchant_system.draw(self.screen, self)
                
        elif self.game_state in [GameState.SAVE_MENU, GameState.LOAD_MENU]:
            # First draw the game underneath
            self.draw_world()

            # Then draw the menu overlay
            if hasattr(self, 'save_load_menu'):
                self.save_load_menu.draw(self.screen, self)

        # Low battery and the current step go on top of everything you play in
        if self.game_state in [GameState.OVERWORLD, GameState.DIALOGUE, GameState.SPACE_TRAVEL, GameState.MERCHANT]:
            menu_open = self.menu_showing()
            busy = menu_open or self.game_state in [GameState.DIALOGUE, GameState.MERCHANT]
            # In space, leave room for "Press E to dock"
            in_space = self.game_state == GameState.SPACE_TRAVEL and not menu_open
            self.quest_log.draw_banners(self.screen, busy, 90 if in_space else 44)
            if not menu_open:
                self.factions.draw(self.screen)

        # Update the display
        pygame.display.flip()

    def draw_world(self):
        """The place you're in: tiles, then furniture and people. art.py picks the pictures."""
        if self.surface.here():
            self.surface.draw(self.screen)
            return
        if self.current_level and "all_sprites" in self.current_level:
            view = self.screen.get_rect()
            self.props.draw_backdrop(self.screen, self.camera)
            rows = self.tile_rows()
            if rows is None:     # Something here isn't a plain tile: check them all
                for sprite in self.current_level["all_sprites"]:
                    place = self.camera.apply(sprite)
                    if place.colliderect(view):
                        self.screen.blit(sprite.image, place)
            else:     # Only the rows you can see. A tall map has thousands of tiles
                left, top = self.camera.camera.topleft
                first = max(0, -top // TILE_SIZE)
                for y in range(first, first + view.height // TILE_SIZE + 2):
                    for sprite in rows.get(y, ()):
                        x = sprite.rect.x + left
                        if -TILE_SIZE < x < view.width:
                            self.screen.blit(sprite.image, (x, sprite.rect.y + top))
        self.floors.draw_people_below(self.screen)
        self.people_artist.draw(self.screen, self.camera, self.player, self.npcs, self.home.to_draw() + self.props.to_draw(),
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
            pygame.draw.circle(self.screen, (brightness, brightness, brightness), (x, y), size)
        
        self.screen.blit(title, title_rect)
        self.screen.blit(start, start_rect)
        self.screen.blit(quit_text, quit_rect)

    def draw_ui(self):
        """Draw UI elements with ship-specific prompts"""
        font = pygame.font.Font(None, 24)
    
        # Health bar
        health_text = font.render(f"Health: {self.player.health}/{self.player.max_health}", True, WHITE)
        art.text_on_strip(self.screen, health_text, (10, 10))
    
        # Credits
        owed = factions.debt(self.player)
        money_text = font.render(f"Credits: {self.player.credits}" + (f"   Mars bank debt: {owed}" if owed else ""),
                                 True, WHITE)
        art.text_on_strip(self.screen, money_text, (10, 40))
    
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
        art.text_on_strip(self.screen, location_text, (SCREEN_WIDTH - location_text.get_width() - 10, 10))
    
        # Repair prompt for EVA
        if hasattr(self, 'near_repair') and self.near_repair and hasattr(self, 'current_repair_point'):
            repair_type = self.current_repair_point.repair_type.title()
            repair_text = font.render(f"Press E to repair {repair_type} System", True, (0, 255, 0))
            self.screen.blit(repair_text, (SCREEN_WIDTH//2 - repair_text.get_width()//2, SCREEN_HEIGHT - 90))
        
            hint_text = font.render("(ESC to return to ship)", True, (200, 200, 200))
            self.screen.blit(hint_text, (SCREEN_WIDTH//2 - hint_text.get_width()//2, SCREEN_HEIGHT - 60))
        
        # Exit hint - only show if player is near an exit
        building_text = self.buildings.prompt()
        if building_text:
            building_text = font.render(building_text, True, (0, 255, 0))
            art.text_on_strip(self.screen, building_text, (SCREEN_WIDTH//2 - building_text.get_width()//2, SCREEN_HEIGHT - 60))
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
                art.text_on_strip(self.screen, exit_text, (SCREEN_WIDTH//2 - exit_text.get_width()//2, SCREEN_HEIGHT - 60))
    
        # Helm interaction prompt
        if hasattr(self, 'near_helm') and self.near_helm:
            helm_text = None
            if hasattr(self, 'docked_location') and self.docked_location:
                helm_text = font.render(f"Press E to undock and launch into space", True, (0, 255, 255))
            else:
                helm_text = font.render("Press E to return to space flight", True, (0, 255, 255))
            
            if helm_text:
                art.text_on_strip(self.screen, helm_text, (SCREEN_WIDTH//2 - helm_text.get_width()//2, SCREEN_HEIGHT - 90))
    
        # Battery, goal, and what E does here
        self.awakening.draw(self.screen)

        if self.surface.here():
            self.surface.draw_ui(self.screen)     # It has its own keys
            return

        # Controls hint
        here = "B: Decorate" if self.home.here() else "T: Trade"
        if self.freelance.holding():
            here += " | " + self.freelance.words["camera"]["key"]
        controls = font.render(f"Q: Menu | E: Interact | {here}", True, WHITE)
        art.text_on_strip(self.screen, controls, (SCREEN_WIDTH//2 - controls.get_width()//2, SCREEN_HEIGHT - 30))
        self.home.draw(self.screen)

    def draw_menu_screen(self):
        """Draw the unified tabbed menu screen"""
        # Create the main panel
        panel_rect = pygame.Rect(50, 50, SCREEN_WIDTH - 100, SCREEN_HEIGHT - 100)
        pygame.draw.rect(self.screen, (0, 0, 0), panel_rect)
        pygame.draw.rect(self.screen, WHITE, panel_rect, 2)
    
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
                pygame.draw.rect(self.screen, (70, 70, 100), tab_rect)
            else:
                pygame.draw.rect(self.screen, (30, 30, 50), tab_rect)
            
            pygame.draw.rect(self.screen, WHITE, tab_rect, 1)
        
            # Tab text
            tab_font = pygame.font.Font(None, 28)
            tab_text = tab_font.render(tab_name, True, WHITE)
            self.screen.blit(tab_text, (tab_rect.centerx - tab_text.get_width()//2, 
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
            self.settings.draw(self.screen, content_rect)
    
        # Draw navigation instructions
        nav_font = pygame.font.Font(None, 24)
        nav_text = nav_font.render("Tab/1-5: Switch Tabs | Q: Close Menu", True, (150, 150, 150))
        self.screen.blit(nav_text, (panel_rect.centerx - nav_text.get_width()//2, panel_rect.bottom - 30))

    def draw_items_tab(self, content_rect):
        """Draw the items inventory tab"""
        item_font = pygame.font.Font(None, 24)
        section_font = pygame.font.Font(None, 28)
    
        # Calculate the dividing line position
        divider_y = content_rect.y + content_rect.height // 2
        pygame.draw.line(self.screen, WHITE, (content_rect.x + 20, divider_y), 
                    (content_rect.right - 20, divider_y), 2)
    
        # === PLAYER INVENTORY SECTION ===
        player_section = section_font.render("Personal Items", True, (200, 200, 255))
        self.screen.blit(player_section, (content_rect.x + 20, content_rect.y + 50))
    
        # Show credits
        credits_text = item_font.render(f"Credits: {self.player.credits}", True, (255, 255, 0))
        self.screen.blit(credits_text, (content_rect.right - credits_text.get_width() - 20, content_rect.y + 50))
    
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
                        self.screen.blit(more_text, (content_rect.x + 20, y_offset))
                        break
                
                    # Get item quantity
                    quantity = getattr(item, 'quantity', 1)
                
                    # Display item with quantity if applicable
                    if quantity > 1:
                        item_text = item_font.render(f"{item.name} x{quantity}", True, WHITE)
                    else:
                        item_text = item_font.render(f"{item.name}", True, WHITE)
                
                    self.screen.blit(item_text, (content_rect.x + 20, y_offset))
                
                    # Add value if item has value
                    if hasattr(item, 'value') and item.value > 0:
                        value_text = item_font.render(f"{item.value} credits", True, (200, 200, 100))
                        self.screen.blit(value_text, (content_rect.x + 300, y_offset))
                
                    y_offset += 25
            else:
                # No items
                no_items_text = item_font.render("No personal items", True, WHITE)
                self.screen.blit(no_items_text, (content_rect.x + 20, content_rect.y + 80))
    
        # === SHIP CARGO SECTION ===
        cargo_section = section_font.render("Ship Cargo", True, (200, 255, 200))
        self.screen.blit(cargo_section, (content_rect.x + 20, divider_y + 20))
    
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
        current_cargo = self.cargo_used

        # Show cargo capacity with usage
        capacity_text = item_font.render(f"Cargo: {current_cargo}/{cargo_capacity}", True, 
                                       (200, 200, 200) if current_cargo < cargo_capacity else (255, 100, 100))
        self.screen.blit(capacity_text, (content_rect.right - capacity_text.get_width() - 20, divider_y + 20))
    
        # Display ship resources
        if ship_resources:
            y_offset = divider_y + 50
        
            for i, (resource_name, amount) in enumerate(ship_resources.items()):
                # Skip if too many items to display
                if i >= 8:  # Limit items per section
                    more_text = item_font.render(f"... and {len(ship_resources) - 8} more resources", True, WHITE)
                    self.screen.blit(more_text, (content_rect.x + 20, y_offset))
                    break
            
                # Format resource name for display
                display_name = resource_name.replace('_', ' ').title()
            
                resource_text = item_font.render(f"{display_name}: {amount}", True, WHITE)
                self.screen.blit(resource_text, (content_rect.x + 20, y_offset))
            
                # Add estimated value based on merchant system if available
                if hasattr(self, 'merchant_system'):
                    base_value = self.merchant_system.get_resource_price(resource_name, 
                                                                  self.current_level.get("name", "psyche_township"))
                    total_value = base_value * amount
                    value_text = item_font.render(f"{total_value} credits", True, (200, 200, 100))
                    self.screen.blit(value_text, (content_rect.x + 300, y_offset))
            
                y_offset += 25

        # Furniture on its way home, and crates: beside the ore
        for i, (piece, count) in enumerate([*self.home.aboard.items(), *self.trade.hold.items()][:8]):
            name = self.home.pieces[piece]["name"] + (f" x{count}" if count > 1 else "")
            self.screen.blit(item_font.render(name, True, (255, 220, 130)), (content_rect.x + 450, divider_y + 50 + i * 25))
        if not current_cargo:
            no_cargo_text = item_font.render("Cargo hold empty", True, WHITE)
            self.screen.blit(no_cargo_text, (content_rect.x + 20, divider_y + 50))

    def draw_self_tab(self, content_rect):
        """Draw the character status tab"""
        section_font = pygame.font.Font(None, 28)
        item_font = pygame.font.Font(None, 24)
    
        # Character Stats Section
        stats_y = content_rect.y
        pygame.draw.line(self.screen, WHITE, (content_rect.x + 20, stats_y + 30), 
                        (content_rect.right - 20, stats_y + 30), 1)
    
        stats_text = section_font.render("Character Stats", True, (200, 200, 255))
        self.screen.blit(stats_text, (content_rect.x + 20, stats_y))
    
        # Display stats like health, level, experience
        stats_y += 40
        stats = [
            f"Name: {self.naming.name or 'unknown'}",
            f"Battery: {self.awakening.battery:.0f}%" + (f", and {self.awakening.spare:.0f}% spare" if self.awakening.spare else ""),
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
            self.screen.blit(stat_text, (content_rect.x + 40, stats_y))
            stats_y += 25
    
        # Skills Section
        skills_y = stats_y + 20
        pygame.draw.line(self.screen, WHITE, (content_rect.x + 20, skills_y), 
                        (content_rect.right - 20, skills_y), 1)
    
        skills_text = section_font.render("Skills", True, (200, 200, 255))
        self.screen.blit(skills_text, (content_rect.x + 20, skills_y + 10))
    
        # Display skills with levels
        skills_y += 40
        if hasattr(self.player, 'skills'):
            for skill_name, skill_level in self.player.skills.items():
                skill_text = item_font.render(f"{skill_name.capitalize()}: {skill_level}", True, WHITE)
                self.screen.blit(skill_text, (content_rect.x + 40, skills_y))
                skills_y += 25
    
        # Faction Relations
        faction_y = skills_y + 20
        pygame.draw.line(self.screen, WHITE, (content_rect.x + 20, faction_y), 
                        (content_rect.right - 20, faction_y), 1)
    
        faction_text = section_font.render("Faction Standing", True, (200, 200, 255))
        self.screen.blit(faction_text, (content_rect.x + 20, faction_y + 10))
    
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
                self.screen.blit(faction_text, (content_rect.x + 40, faction_y))
                faction_y += 25

    def draw_map_tab(self, content_rect):
        """Draw the map tab with location information"""
        section_font = pygame.font.Font(None, 28)
        item_font = pygame.font.Font(None, 24)

        # Title section
        title_y = content_rect.y
        map_title = section_font.render("System Map", True, (200, 200, 255))
        self.screen.blit(map_title, (content_rect.x + 20, title_y))
        pygame.draw.line(self.screen, WHITE, (content_rect.x + 20, title_y + 30), 
                        (content_rect.right - 20, title_y + 30), 1)

        # Map instructions
        instructions = f"Arrow keys: Move view | Home: Reset view | N: Next destination (now: {self.nav.destination_name()})"

        instr_text = item_font.render(instructions, True, WHITE)
        self.screen.blit(instr_text, (content_rect.x + 40, title_y + 40))

        # Create a map area
        map_area = pygame.Rect(content_rect.x + 20, title_y + 70, 
                             content_rect.width - 40, content_rect.height - 140)
    
        # Draw a border for the map
        pygame.draw.rect(self.screen, (100, 100, 150), map_area, 1)

        # Initialize map_offset if it doesn't exist
        if not hasattr(self, 'map_offset'):
            self.map_offset = [0, 0]

        # Calculate scale for drawing
        map_scale = min(map_area.width/2000, map_area.height/2000)
    
        # Highlight where the ship is docked
        self.system_map.player_location = self.nav.place_for(self.docked_location)

        # Draw the system map
        self.system_map.draw(self.screen, 
                           offset=(map_area.x + 10 + self.map_offset[0], 
                                  map_area.y + 10 + self.map_offset[1]), 
                           scale=map_scale)

        # Circle the chosen destination
        if self.nav.destination:
            dest_x, dest_y = self.system_map.locations[self.nav.destination].position
            pygame.draw.circle(self.screen, (0, 255, 255),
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
                pygame.draw.circle(self.screen, (255, 255, 255), (int(screen_x), int(screen_y)), 5)
                pygame.draw.circle(self.screen, (255, 0, 0), (int(screen_x), int(screen_y)), 7, 1)
            
                # Draw a label
                pos_label = item_font.render("YOUR SHIP", True, (255, 255, 255))
                label_x = max(map_area.x, min(map_area.right - pos_label.get_width(), 
                                    int(screen_x) - pos_label.get_width()//2))
                label_y = max(map_area.y, min(map_area.bottom - pos_label.get_height(),
                                    int(screen_y) - 25))
                self.screen.blit(pos_label, (label_x, label_y))

        # Locations list at the bottom
        location_list_y = map_area.bottom + 10
        list_title = section_font.render("Locations:", True, (200, 200, 255))
        self.screen.blit(list_title, (content_rect.x + 20, location_list_y))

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
                pygame.draw.circle(self.screen, faction_color, (location_x, location_y + 8), 5)
            
                # Draw location name
                name_text = item_font.render(location.name, True, WHITE)
                self.screen.blit(name_text, (location_x + 10, location_y))
            
                location_x += name_text.get_width() + 40  # Space between locations

    def draw_quests_tab(self, content_rect):
        """Draw the quests tab"""
        self.quest_log.draw(self.screen, content_rect)

    def draw_travel_menu(self):
        """Draw the travel menu"""
        #print("Drawing travel menu")  # Debug print
        # Clear the screen with a dark background
        #screen.fill((20, 20, 40))  # Dark blue-ish background
    
        # Create menu panel with solid background
        panel_rect = pygame.Rect(100, 100, SCREEN_WIDTH - 200, SCREEN_HEIGHT - 200)
        pygame.draw.rect(self.screen, (50, 50, 70), panel_rect)  # Solid color
        pygame.draw.rect(self.screen, (200, 200, 255), panel_rect, 2)  # Bright border

        # Draw title
        title_font = pygame.font.Font(None, 48)  # Larger, more visible font
        title = title_font.render("Travel to...", True, (255, 255, 255))
        self.screen.blit(title, (panel_rect.centerx - title.get_width()//2, panel_rect.y + 30))

        # Draw destination options
        option_font = pygame.font.Font(None, 32)  # Larger font for options
        y_offset = panel_rect.y + 100

        # Debug info - make sure we have options
        if not self.travel_options:
            debug_text = option_font.render("No destinations available!", True, (255, 100, 100))
            self.screen.blit(debug_text, (panel_rect.centerx - debug_text.get_width()//2, y_offset))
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
            self.screen.blit(option_text, (panel_rect.x + 70, y_offset))
            y_offset += 40  # More spacing

        # Draw instructions
        instr_font = pygame.font.Font(None, 28)
        instructions = instr_font.render("Press number key to select, ESC to cancel", True, (200, 200, 200))
        self.screen.blit(instructions, (panel_rect.centerx - instructions.get_width()//2, panel_rect.bottom - 50))
