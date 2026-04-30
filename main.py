"""
main.py - Main game loop, rendering, and event handling.

This is the entry point for the Emberhold sandbox game.
Initializes Pygame, manages game state, and coordinates rendering.
"""

import json
import pygame
from typing import Tuple
import sys

from world import World, TILE_SIZE, TICKS_PER_DAY, PIXEL_SCALE
from player import Player
from inventory import Inventory

# Constants
WINDOW_WIDTH = 800
WINDOW_HEIGHT = 600
FPS = 60
BACKGROUND_COLOR = (0, 0, 0)


class Game:
    """Main game manager."""

    def __init__(self):
        """Initialize game state and Pygame."""
        pygame.init()
        self.screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        pygame.display.set_caption("Emberhold - Phase 1: Minimal Sandbox")
        self.clock = pygame.time.Clock()
        self.running = True
        self.paused = False

        # Load item and recipe databases
        with open("items.json", 'r') as f:
            self.items_db = json.load(f)
        with open("place_tables.json", 'r') as f:
            self.recipes_db = json.load(f)

        # Initialize world and player
        self.world = World(self.items_db)
        self.inventory = Inventory(self.items_db, self.recipes_db)
        self.player = Player(self.world, self.inventory, self.items_db)

        # Rendering state
        self.font_small = pygame.font.Font(None, 14)
        self.font_medium = pygame.font.Font(None, 18)

    def handle_events(self) -> None:
        """Handle pygame events (quit, key press, mouse click, etc.)."""
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    self.running = False
                elif event.key == pygame.K_TAB:
                    # Toggle inventory
                    self.inventory.toggle_inventory()
                elif event.key == pygame.K_p:
                    # Toggle pause
                    self.paused = not self.paused
                # Number keys 1-0 select hotbar slots
                elif pygame.K_1 <= event.key <= pygame.K_0:
                    if event.key == pygame.K_0:
                        slot_index = 9
                    else:
                        slot_index = event.key - pygame.K_1
                    self.inventory.select_slot(slot_index)
                # Crafting shortcuts
                elif event.key == pygame.K_c:
                    # Test crafting
                    if self.inventory.craft_recipe("crude_workbench"):
                        print("[CRAFT] Made Crude Workbench!")
                    else:
                        print("[CRAFT] Not enough materials for Crude Workbench")

    def update(self) -> None:
        """Update game state."""
        if self.paused:
            return

        # Get input
        keys_pressed = pygame.key.get_pressed()
        mouse_pos = pygame.mouse.get_pos()
        mouse_buttons = pygame.mouse.get_pressed()

        # Update player
        self.player.update(keys_pressed, mouse_pos, mouse_buttons)

        # Update world time
        is_dawn = self.world.update_tick()
        if is_dawn:
            print(f"[DAY {self.world.day_count}] Dawn breaks...")
            self.world.save()
            self.inventory.save()
            print("[SAVE] World and inventory saved")

    def render(self) -> None:
        """Render all game elements."""
        self.screen.fill(BACKGROUND_COLOR)

        # Calculate camera offset (center on player)
        camera_x = max(0, min(
            self.player.x + 7 - WINDOW_WIDTH // 2,
            self.world.tile_grid[0].__len__() * TILE_SIZE - WINDOW_WIDTH
        ))
        camera_y = max(0, min(
            self.player.y + 11 - WINDOW_HEIGHT // 2,
            len(self.world.tile_grid) * TILE_SIZE - WINDOW_HEIGHT
        ))
        camera_offset = (camera_x, camera_y)

        # Render world tiles
        self._render_tiles(camera_offset)

        # Render player
        self.player.draw(self.screen, camera_offset)

        # Render UI (hotbar always visible, debug always visible)
        self._render_hotbar()
        self._render_debug_info()

        # Render inventory UI if open
        if self.inventory.inventory_open:
            self._render_inventory_ui()

        pygame.display.flip()

    def _render_tiles(self, camera_offset: Tuple[int, int]) -> None:
        """
        Render visible tiles.
        
        Args:
            camera_offset: (offset_x, offset_y) for camera positioning
        """
        camera_x, camera_y = camera_offset

        # Calculate visible tile range
        min_tile_x = int(camera_x // TILE_SIZE)
        max_tile_x = int((camera_x + WINDOW_WIDTH) // TILE_SIZE) + 1
        min_tile_y = int(camera_y // TILE_SIZE)
        max_tile_y = int((camera_y + WINDOW_HEIGHT) // TILE_SIZE) + 1

        # Render tiles
        for tile_y in range(min_tile_y, max_tile_y + 1):
            for tile_x in range(min_tile_x, max_tile_x + 1):
                tile_id = self.world.get_tile(tile_x, tile_y)
                tile_data = self.world.get_tile_data(tile_id)

                if tile_data and tile_id != 0:  # Don't render air
                    screen_x = tile_x * TILE_SIZE - int(camera_x)
                    screen_y = tile_y * TILE_SIZE - int(camera_y)

                    pygame.draw.rect(
                        self.screen,
                        tile_data.color,
                        (screen_x, screen_y, TILE_SIZE, TILE_SIZE)
                    )
                    # Draw tile border for clarity
                    pygame.draw.rect(
                        self.screen,
                        (50, 50, 50),
                        (screen_x, screen_y, TILE_SIZE, TILE_SIZE),
                        1
                    )

    def _render_hotbar(self) -> None:
        """Render the 10-slot hotbar at the bottom of the screen."""
        from inventory import HOTBAR_X_START, HOTBAR_Y, HOTBAR_WIDTH, HOTBAR_HEIGHT

        for slot_index in range(10):
            slot_x = HOTBAR_X_START + slot_index * HOTBAR_WIDTH
            slot_y = HOTBAR_Y

            # Draw slot background
            is_selected = slot_index == self.inventory.selected_slot
            bg_color = (255, 200, 0) if is_selected else (100, 100, 100)
            pygame.draw.rect(self.screen, bg_color, 
                           (slot_x, slot_y, HOTBAR_WIDTH, HOTBAR_HEIGHT))
            pygame.draw.rect(self.screen, (200, 200, 200), 
                           (slot_x, slot_y, HOTBAR_WIDTH, HOTBAR_HEIGHT), 2)

            # Draw item in slot
            item_stack = self.inventory.slots[slot_index]
            if item_stack:
                item_name = self.items_db["items"].get(item_stack.item_id, {}).get("name", "?")
                
                # Shorten item name for display
                display_name = item_name[:8]
                name_text = self.font_small.render(display_name, True, (255, 255, 255))
                self.screen.blit(name_text, (slot_x + 2, slot_y + 2))

                # Draw quantity
                qty_text = self.font_small.render(str(item_stack.quantity), True, (255, 255, 255))
                self.screen.blit(qty_text, (slot_x + HOTBAR_WIDTH - 16, slot_y + HOTBAR_HEIGHT - 14))

            # Draw slot number
            slot_num = (slot_index + 1) % 10  # 1-9, then 0
            num_text = self.font_small.render(str(slot_num), True, (200, 200, 200))
            self.screen.blit(num_text, (slot_x + HOTBAR_WIDTH - 12, slot_y + 2))

    def _render_debug_info(self) -> None:
        """Render debug info (FPS, position, etc.) at top-left."""
        fps = self.clock.get_fps()
        player_tile_x, player_tile_y = self.player.get_tile_pos()
        held_item = self.inventory.get_held_item_id() or "Empty"
        tool_power = self.inventory.get_held_tool_power()

        debug_lines = [
            f"FPS: {fps:.1f}",
            f"Player: ({player_tile_x}, {player_tile_y})",
            f"Held: {held_item} (Power: {tool_power})",
            f"Day: {self.world.day_count} (Tick: {self.world.current_tick}/{TICKS_PER_DAY})",
            f"Inventory: {sum(1 for s in self.inventory.slots if s)} items",
        ]

        y_offset = 5
        for line in debug_lines:
            text_surf = self.font_small.render(line, True, (255, 255, 255))
            self.screen.blit(text_surf, (5, y_offset))
            y_offset += 16

    def _render_inventory_ui(self) -> None:
        """Render inventory UI overlay."""
        # Semi-transparent overlay
        overlay = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT))
        overlay.set_alpha(200)
        overlay.fill((50, 50, 50))
        self.screen.blit(overlay, (0, 0))

        # Title
        title_text = self.font_medium.render("INVENTORY", True, (255, 255, 255))
        self.screen.blit(title_text, (20, 20))

        # List all items
        y_offset = 50
        for slot_index, item_stack in enumerate(self.inventory.slots):
            if item_stack:
                item_name = self.items_db["items"].get(item_stack.item_id, {}).get("name", "?")
                text = f"{slot_index + 1}: {item_name} x{item_stack.quantity}"
                text_surf = self.font_small.render(text, True, (255, 255, 255))
                self.screen.blit(text_surf, (40, y_offset))
                y_offset += 20

        # List recipes
        recipe_title = self.font_medium.render("RECIPES", True, (255, 255, 255))
        self.screen.blit(recipe_title, (400, 20))

        y_offset = 50
        for recipe_id, recipe_info in self.inventory.get_recipes().items():
            inputs_str = ", ".join(f"{count} {item_id}" 
                                   for item_id, count in recipe_info.get("inputs", {}).items())
            outputs_str = ", ".join(f"{count} {item_id}" 
                                    for item_id, count in recipe_info.get("outputs", {}).items())
            
            text = f"{recipe_id}: {inputs_str} → {outputs_str}"
            text_surf = self.font_small.render(text, True, (255, 255, 255))
            self.screen.blit(text_surf, (420, y_offset))
            y_offset += 20

        # Instructions
        instructions = [
            "Press C to craft (4 Wood → Crude Workbench)",
            "Left Click to mine, Right Click to place",
            "Press TAB to close inventory",
        ]
        y_offset = WINDOW_HEIGHT - 70
        for instruction in instructions:
            text_surf = self.font_small.render(instruction, True, (200, 200, 200))
            self.screen.blit(text_surf, (20, y_offset))
            y_offset += 16

    def run(self) -> None:
        """Main game loop."""
        print("[GAME] Emberhold Phase 1 starting...")
        print("[GAME] Controls: WASD=Move, Space=Jump, LClick=Mine, RClick=Place")
        print("[GAME] Keys: 1-0=Hotbar, Tab=Inventory, C=Craft, P=Pause, ESC=Quit")

        while self.running:
            self.handle_events()
            self.update()
            self.render()
            self.clock.tick(FPS)

        # Save on exit
        print("[GAME] Exiting... Saving world and inventory")
        self.world.save()
        self.inventory.save()
        pygame.quit()
        print("[GAME] Goodbye!")


if __name__ == "__main__":
    game = Game()
    game.run()
