"""
player.py - Player character physics, mining, placement, and input handling.

Manages:
- Player position, velocity, and collision
- Gravity, jumping, movement
- Mining logic (hardness checks)
- Block placement
- Input from keyboard and mouse
"""

import math
from typing import Tuple, Optional
import pygame

# Constants
# Sprite dimensions (native pixels - displayed at 2x scale)
PLAYER_WIDTH = 14  # native pixels (displays as 28 pixels)
PLAYER_HEIGHT = 22  # native pixels (displays as 44 pixels)
PIXEL_SCALE = 2  # All sprites are 2x scaled (1 native pixel = 2x2 display pixels)
GRAVITY = 0.6
MAX_FALL_SPEED = 20
JUMP_POWER = 10
MOVE_SPEED = 6
MINE_RANGE = 3  # tiles
PLACE_RANGE = 3  # tiles
TILE_SIZE = 16


class Player:
    """Represents the player character with physics and interaction."""

    def __init__(self, world, inventory, items_db: dict):
        """
        Initialize player.
        
        Args:
            world: World instance for collision and mining
            inventory: Inventory instance
            items_db: Item definitions for hardness checks
        """
        self.world = world
        self.inventory = inventory
        self.items_db = items_db

        # Position (in pixels)
        self.x = 50 * TILE_SIZE  # Start at tile (50, 10)
        self.y = 10 * TILE_SIZE

        # Velocity (in pixels per tick)
        self.velocity_x = 0
        self.velocity_y = 0

        # Physics state
        self.is_jumping = False
        self.on_ground = False

        # Mine/place cooldowns (prevent multiple triggers per click)
        self.mine_cooldown = 0
        self.place_cooldown = 0

    def update(self, keys_pressed, mouse_pos: Tuple[int, int], 
               mouse_buttons: Tuple[int, int, int], dt: float = 1.0) -> None:
        """
        Update player state for this frame.
        
        Args:
            keys_pressed: Tuple of key states (from pygame.key.get_pressed())
            mouse_pos: (x, y) screen position of mouse
            mouse_buttons: (left, middle, right) button states
            dt: Delta time (default 1.0 for fixed 60 FPS)
        """
        # Handle horizontal movement
        self._handle_movement(keys_pressed)

        # Apply gravity
        self._apply_gravity()

        # Collide with world
        self._collide_with_world()

        # Handle input (mining, placing)
        self._handle_input(mouse_pos, mouse_buttons)

        # Update cooldowns
        if self.mine_cooldown > 0:
            self.mine_cooldown -= 1
        if self.place_cooldown > 0:
            self.place_cooldown -= 1

    def _handle_movement(self, keys_pressed) -> None:
        """Handle WASD movement input."""
        self.velocity_x = 0

        if keys_pressed[pygame.K_a]:  # Move left
            self.velocity_x = -MOVE_SPEED
        if keys_pressed[pygame.K_d]:  # Move right
            self.velocity_x = MOVE_SPEED

        # Apply horizontal movement with collision
        new_x = self.x + self.velocity_x
        if not self._check_collision(new_x, self.y):
            self.x = new_x
        else:
            self.velocity_x = 0

        # Handle jumping
        if keys_pressed[pygame.K_SPACE] and self.on_ground and not self.is_jumping:
            self.velocity_y = -JUMP_POWER
            self.is_jumping = True
            self.on_ground = False

        # Reset jump when space is released
        if not keys_pressed[pygame.K_SPACE]:
            self.is_jumping = False

    def _apply_gravity(self) -> None:
        """Apply gravity to vertical velocity (not when on ground)."""
        # Only apply gravity if not on the ground
        if not self.on_ground:
            if self.velocity_y < MAX_FALL_SPEED:
                self.velocity_y += GRAVITY

        # Apply vertical movement
        self.y += self.velocity_y

    def _collide_with_world(self) -> None:
        """Handle collision with solid tiles."""
        # Get player bounding box
        player_left = int(self.x)
        player_right = int(self.x + PLAYER_WIDTH - 1)
        player_top = int(self.y)
        player_bottom = int(self.y + PLAYER_HEIGHT - 1)

        # Get tile coordinates
        tile_left = player_left // TILE_SIZE
        tile_right = player_right // TILE_SIZE
        tile_top = player_top // TILE_SIZE
        tile_bottom = player_bottom // TILE_SIZE

        # Check for solid tiles
        collision = False
        for tile_y in range(tile_top, tile_bottom + 1):
            for tile_x in range(tile_left, tile_right + 1):
                if self.world.is_solid(tile_x, tile_y):
                    collision = True
                    break

        # If colliding below (standing on something), stop falling
        if collision and self.velocity_y > 0:
            self.on_ground = True
            # Move player to top of collision
            self.y = (tile_bottom // TILE_SIZE) * TILE_SIZE - PLAYER_HEIGHT
            self.velocity_y = 0
        elif collision:
            # Collision from above or sides
            self.on_ground = False
            self.velocity_y = 0
            # Push player down a bit
            self.y += 1
        else:
            self.on_ground = False

    def _check_collision(self, x: float, y: float) -> bool:
        """Check if player would collide with solid tiles at (x, y)."""
        # Use scaled display dimensions for collision
        display_width = PLAYER_WIDTH * PIXEL_SCALE
        display_height = PLAYER_HEIGHT * PIXEL_SCALE
        
        player_left = int(x)
        player_right = int(x + display_width - 1)
        player_top = int(y)
        player_bottom = int(y + display_height - 1)

        tile_left = player_left // TILE_SIZE
        tile_right = player_right // TILE_SIZE
        tile_top = player_top // TILE_SIZE
        tile_bottom = player_bottom // TILE_SIZE

        for tile_y in range(tile_top, tile_bottom + 1):
            for tile_x in range(tile_left, tile_right + 1):
                if self.world.is_solid(tile_x, tile_y):
                    return True
        return False

    def _handle_input(self, mouse_pos: Tuple[int, int], 
                      mouse_buttons: Tuple[int, int, int]) -> None:
        """Handle mining and placement input."""
        left_click, _, right_click = mouse_buttons

        # Get player center for distance calculations
        player_center_x = self.x + PLAYER_WIDTH / 2
        player_center_y = self.y + PLAYER_HEIGHT / 2

        if left_click and self.mine_cooldown == 0:
            # Mine clicked tile
            self._try_mine(mouse_pos, player_center_x, player_center_y)
            self.mine_cooldown = 5  # 5 ticks (83ms at 60 FPS)

        if right_click and self.place_cooldown == 0:
            # Place block
            self._try_place(mouse_pos, player_center_x, player_center_y)
            self.place_cooldown = 5

    def _try_mine(self, mouse_pos: Tuple[int, int], 
                  player_x: float, player_y: float) -> None:
        """
        Try to mine the tile at mouse position.
        
        Checks distance and tool power, then mines if possible.
        """
        # Convert screen coordinates to world tile
        target_x = mouse_pos[0] // TILE_SIZE
        target_y = mouse_pos[1] // TILE_SIZE

        # Check distance
        distance = math.sqrt((target_x - player_x / TILE_SIZE) ** 2 + 
                           (target_y - player_y / TILE_SIZE) ** 2)
        if distance > MINE_RANGE:
            return

        # Get target tile
        tile_id = self.world.get_tile(target_x, target_y)
        if tile_id == 0:  # Can't mine air
            return

        # Check tool power
        player_tool_power = self.inventory.get_held_tool_power()
        tile_hardness = self.world.get_hardness(tile_id)

        if player_tool_power < tile_hardness:
            return  # Tool not strong enough

        # Mine the tile
        drop_item = self.world.get_drop_item(tile_id)
        self.world.set_tile(target_x, target_y, 0)  # Replace with air

        if drop_item:
            overflow = self.inventory.add_item(drop_item, 1)
            # TODO: In future, drop overflow as item entities on ground

    def _try_place(self, mouse_pos: Tuple[int, int],
                   player_x: float, player_y: float) -> None:
        """
        Try to place a block from hotbar.
        
        Finds the nearest empty tile within range and places block.
        """
        target_x = mouse_pos[0] // TILE_SIZE
        target_y = mouse_pos[1] // TILE_SIZE

        # Check distance
        distance = math.sqrt((target_x - player_x / TILE_SIZE) ** 2 + 
                           (target_y - player_y / TILE_SIZE) ** 2)
        if distance > PLACE_RANGE:
            return

        # Get held item
        held_item_id = self.inventory.get_held_item_id()
        if not held_item_id:
            return

        # Check if item is placeable
        if not self.inventory.can_place(held_item_id):
            return

        # Get placement info
        placements = self.world.tiles_db.get("place_tables", {}).get("placements", {})
        # Try loading from place_tables.json instead
        try:
            import json
            with open("place_tables.json", 'r') as f:
                place_data = json.load(f)
                placements = place_data.get("placements", {})
        except:
            placements = {}

        if held_item_id not in placements:
            return

        placement_info = placements[held_item_id]
        tile_id = placement_info.get("tile_id")

        # Check if target tile is empty (air)
        if self.world.get_tile(target_x, target_y) != 0:
            return

        # Place the tile
        self.world.set_tile(target_x, target_y, tile_id)
        self.inventory.remove_item(held_item_id, 1)

    def draw(self, surface: pygame.Surface, camera_offset: Tuple[int, int]) -> None:
        """
        Draw player with 2x pixel scaling.
        
        Args:
            surface: Pygame surface to draw on
            camera_offset: (offset_x, offset_y) for camera positioning
        """
        draw_x = int(self.x - camera_offset[0])
        draw_y = int(self.y - camera_offset[1])
        
        # Scale native sprite dimensions to display size
        display_width = PLAYER_WIDTH * PIXEL_SCALE
        display_height = PLAYER_HEIGHT * PIXEL_SCALE
        
        pygame.draw.rect(surface, (0, 255, 255), 
                        (draw_x, draw_y, display_width, display_height))

    def get_tile_pos(self) -> Tuple[int, int]:
        """Get player's tile position (center of player with scaled dimensions)."""
        display_width = PLAYER_WIDTH * PIXEL_SCALE
        display_height = PLAYER_HEIGHT * PIXEL_SCALE
        center_x = int((self.x + display_width / 2) / TILE_SIZE)
        center_y = int((self.y + display_height / 2) / TILE_SIZE)
        return (center_x, center_y)
