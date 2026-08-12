"""
player.py - Side-view player physics (gravity, jumping), collision,
timed mining/placing, and rendering.
"""

import math
from typing import Optional, Tuple
import pygame

from world import World, TILE_SIZE, TILE_EMPTY
from inventory import Inventory
from items import ITEM_DEFS

PLAYER_WIDTH = 20
PLAYER_HEIGHT = 32

GRAVITY = 0.6
MAX_FALL_SPEED = 12.0   # kept below TILE_SIZE so collision resolution can't tunnel through a tile in one tick
JUMP_POWER = 10.5
MOVE_SPEED = 3.5

MINE_RANGE = 4    # tiles
PLACE_RANGE = 4   # tiles
PLACE_COOLDOWN_TICKS = 8  # prevents one held right-click from placing every frame
BASE_MINE_TICKS = 30  # ticks to mine hardness-1 with bare hands (tool_power 1), ~0.5s at 60 FPS


class Player:
    """The player character: physics, collision, and rendering."""

    def __init__(self, world: World, start_tile: Tuple[int, int] = (5, 5)):
        self.world = world
        self.width = PLAYER_WIDTH
        self.height = PLAYER_HEIGHT
        self.x = float(start_tile[0] * TILE_SIZE)
        self.y = float(start_tile[1] * TILE_SIZE)
        self.velocity_x = 0.0
        self.velocity_y = 0.0
        self.on_ground = False
        self.facing_x = 1  # -1 = left, 1 = right

        self.place_cooldown = 0
        self.mining_target: Optional[Tuple[int, int]] = None
        self.mining_progress = 0
        self.mining_required = 0
        self.walk_phase = 0.0  # drives the leg-swing animation

    def update(self, keys_pressed) -> None:
        """Read input, apply gravity, and move with collision."""
        self.velocity_x = 0.0
        if keys_pressed[pygame.K_a]:
            self.velocity_x -= MOVE_SPEED
        if keys_pressed[pygame.K_d]:
            self.velocity_x += MOVE_SPEED
        if self.velocity_x != 0:
            self.facing_x = 1 if self.velocity_x > 0 else -1

        if (keys_pressed[pygame.K_SPACE] or keys_pressed[pygame.K_w]) and self.on_ground:
            self.velocity_y = -JUMP_POWER
            self.on_ground = False

        self.velocity_y = min(self.velocity_y + GRAVITY, MAX_FALL_SPEED)

        self._move(self.velocity_x, self.velocity_y)

        if self.on_ground and self.velocity_x != 0:
            self.walk_phase += 0.35
        else:
            self.walk_phase = 0.0

    def _move(self, dx: float, dy: float) -> None:
        # Resolve horizontal and vertical movement on separate axes so the
        # player can slide along a wall or ceiling instead of stopping dead.
        if dx != 0:
            new_x = self.x + dx
            if self._collides_at(new_x, self.y):
                if dx > 0:
                    tile_col = int((new_x + self.width - 1) // TILE_SIZE)
                    self.x = tile_col * TILE_SIZE - self.width
                else:
                    tile_col = int(new_x // TILE_SIZE)
                    self.x = (tile_col + 1) * TILE_SIZE
            else:
                self.x = new_x

        if dy != 0:
            new_y = self.y + dy
            if self._collides_at(self.x, new_y):
                if dy > 0:
                    tile_row = int((new_y + self.height - 1) // TILE_SIZE)
                    self.y = tile_row * TILE_SIZE - self.height
                else:
                    tile_row = int(new_y // TILE_SIZE)
                    self.y = (tile_row + 1) * TILE_SIZE
                self.velocity_y = 0
            else:
                self.y = new_y

        # A rect resting exactly on top of a tile doesn't overlap it, so it
        # never registers as a collision above. Probe just below the feet
        # instead of relying on this tick's collision result for on_ground.
        self.on_ground = self._collides_at(self.x, self.y + 1)

    def _collides_at(self, x: float, y: float) -> bool:
        left = int(x)
        right = int(x + self.width - 1)
        top = int(y)
        bottom = int(y + self.height - 1)

        tile_left = left // TILE_SIZE
        tile_right = right // TILE_SIZE
        tile_top = top // TILE_SIZE
        tile_bottom = bottom // TILE_SIZE

        for tile_y in range(tile_top, tile_bottom + 1):
            for tile_x in range(tile_left, tile_right + 1):
                if self.world.is_solid(tile_x, tile_y):
                    return True
        return False

    def get_tile_pos(self) -> Tuple[int, int]:
        """Tile coordinates of the player's center."""
        center_x = int((self.x + self.width / 2) / TILE_SIZE)
        center_y = int((self.y + self.height / 2) / TILE_SIZE)
        return (center_x, center_y)

    def handle_interact(self, mouse_world_pos: Tuple[float, float],
                         mouse_buttons, inventory: Inventory) -> None:
        """Mine (left click, held, takes time) or place (right click, held) at the mouse's tile."""
        if self.place_cooldown > 0:
            self.place_cooldown -= 1

        target_tile = (int(mouse_world_pos[0] // TILE_SIZE), int(mouse_world_pos[1] // TILE_SIZE))
        left_click, _, right_click = mouse_buttons

        self._update_mining(target_tile, left_click, inventory)

        if right_click and self.place_cooldown == 0:
            if self._try_place(target_tile, inventory):
                self.place_cooldown = PLACE_COOLDOWN_TICKS

    def _in_reach(self, target_tile: Tuple[int, int], max_range: int) -> bool:
        center_x = (self.x + self.width / 2) / TILE_SIZE
        center_y = (self.y + self.height / 2) / TILE_SIZE
        distance = math.hypot(target_tile[0] + 0.5 - center_x, target_tile[1] + 0.5 - center_y)
        return distance <= max_range

    def _update_mining(self, target_tile: Tuple[int, int], left_click: bool, inventory: Inventory) -> None:
        """Advance mining progress on the targeted tile, breaking it once it's fully worn down."""
        tile_x, tile_y = target_tile
        valid_target = (
            left_click
            and self.world.in_bounds(tile_x, tile_y)
            and self._in_reach(target_tile, MINE_RANGE)
            and self.world.get_tile(tile_x, tile_y) != TILE_EMPTY
        )
        if not valid_target:
            self.mining_target = None
            self.mining_progress = 0
            return

        if target_tile != self.mining_target:
            self.mining_target = target_tile
            self.mining_progress = 0

        tile_id = self.world.get_tile(tile_x, tile_y)
        hardness = self.world.get_hardness(tile_id)
        tool_power = inventory.best_tool_power()
        self.mining_required = max(1, round(BASE_MINE_TICKS * hardness / tool_power))

        self.mining_progress += 1
        if self.mining_progress >= self.mining_required:
            item_id = self.world.get_drop(tile_id)
            self.world.set_tile(tile_x, tile_y, TILE_EMPTY)
            if item_id:
                inventory.add(item_id, 1)
            self.mining_target = None
            self.mining_progress = 0

    def get_mining_progress(self) -> Optional[Tuple[Tuple[int, int], float]]:
        """(target_tile, 0-1 fraction complete), or None if nothing is being mined."""
        if self.mining_target is None or self.mining_required <= 0:
            return None
        return (self.mining_target, min(1.0, self.mining_progress / self.mining_required))

    def _try_place(self, target_tile: Tuple[int, int], inventory: Inventory) -> bool:
        tile_x, tile_y = target_tile
        if not self.world.in_bounds(tile_x, tile_y) or not self._in_reach(target_tile, PLACE_RANGE):
            return False
        if self.world.get_tile(tile_x, tile_y) != TILE_EMPTY:
            return False
        if self._overlaps_player(tile_x, tile_y):
            return False

        item_id = inventory.selected_item_id()
        if inventory.get_count(item_id) <= 0:
            return False

        tile_id = ITEM_DEFS[item_id]["tile_id"]
        inventory.try_consume_selected()
        self.world.set_tile(tile_x, tile_y, tile_id)
        return True

    def _overlaps_player(self, tile_x: int, tile_y: int) -> bool:
        """Check whether a tile coordinate is inside the player's own bounding box (would trap them)."""
        left = int(self.x) // TILE_SIZE
        right = int(self.x + self.width - 1) // TILE_SIZE
        top = int(self.y) // TILE_SIZE
        bottom = int(self.y + self.height - 1) // TILE_SIZE
        return left <= tile_x <= right and top <= tile_y <= bottom

    def draw(self, surface: pygame.Surface, camera_offset: Tuple[int, int]) -> None:
        """Draw a simple head/torso/legs silhouette with a walk-cycle leg swing."""
        draw_x = int(self.x - camera_offset[0])
        draw_y = int(self.y - camera_offset[1])

        head_h = max(6, round(self.height * 0.28))
        leg_h = max(8, round(self.height * 0.32))
        body_h = self.height - head_h - leg_h
        body_y = draw_y + head_h
        leg_y = body_y + body_h

        # Torso first so the legs can visually overlap its bottom edge.
        pygame.draw.rect(surface, (0, 175, 175), (draw_x, body_y, self.width, body_h))
        pygame.draw.rect(surface, (0, 140, 140), (draw_x, body_y, 3, body_h))  # shaded side edge

        # Legs: swing horizontally (scissor motion) while walking on ground; tuck together in the air.
        leg_width = self.width // 2 - 1
        stride = round(3 * math.sin(self.walk_phase)) if self.walk_phase else 0
        pygame.draw.rect(surface, (45, 45, 65), (draw_x + stride, leg_y, leg_width, leg_h))
        pygame.draw.rect(surface, (45, 45, 65), (draw_x + self.width - leg_width - stride, leg_y, leg_width, leg_h))

        # Head, with an eye offset toward the facing direction.
        pygame.draw.rect(surface, (235, 195, 155), (draw_x, draw_y, self.width, head_h))
        eye_size = 3
        eye_x = draw_x + (self.width - eye_size - 3 if self.facing_x > 0 else 3)
        eye_y = draw_y + head_h // 2 - eye_size // 2
        pygame.draw.rect(surface, (30, 30, 30), (eye_x, eye_y, eye_size, eye_size))
