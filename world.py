"""
world.py - World tile map, generation, day/night cycle, and persistence.

Manages:
- 2D tile grid (100x75 tiles)
- Tile data (hardness, drops, rendering)
- Day/night cycle with auto-save triggers
- World save/load to JSON
"""

import json
import os
from typing import List, Optional, Dict, Any
from dataclasses import dataclass

# Constants
WORLD_WIDTH = 100
WORLD_HEIGHT = 75
TILE_SIZE = 16  # pixels
TICKS_PER_DAY = 1200  # At 60 FPS, ~20 minutes per game day
SAVE_FILE = "world_save.json"


@dataclass
class TileData:
    """Represents the static definition of a tile type."""
    tile_id: int
    name: str
    color: tuple  # (R, G, B)
    hardness: int  # -1 = air, 0 = soft, 1 = medium, 2 = hard, 3 = very hard
    drops: Optional[str]  # Item ID dropped when mined


class World:
    """Manages the tile world, day/night cycle, and persistence."""

    def __init__(self, tiles_db: Dict[str, Any]):
        """
        Initialize the world.
        
        Args:
            tiles_db: Dictionary of tile definitions from items.json
        """
        self.tiles_db = tiles_db
        self.tile_grid: List[List[int]] = []  # 2D array of tile IDs
        self.current_tick = 0
        self.day_count = 0
        
        # Initialize or load world
        if os.path.exists(SAVE_FILE):
            self.load(SAVE_FILE)
        else:
            self._generate_world()

    def _generate_world(self) -> None:
        """
        Generate a new tile world with grass surface, dirt layer, stone base,
        and scattered resource nodes (trees, iron ore).
        """
        # Initialize empty world (all air)
        self.tile_grid = [[0 for _ in range(WORLD_WIDTH)] for _ in range(WORLD_HEIGHT)]

        # Layer 0-1: Grass surface
        for y in range(2):
            for x in range(WORLD_WIDTH):
                self.tile_grid[y][x] = 1  # Grass

        # Layer 2-5: Dirt
        for y in range(2, 6):
            for x in range(WORLD_WIDTH):
                self.tile_grid[y][x] = 2  # Dirt

        # Layer 6+: Stone (rest of world)
        for y in range(6, WORLD_HEIGHT):
            for x in range(WORLD_WIDTH):
                self.tile_grid[y][x] = 3  # Stone

        # Place trees (multi-tile wood blocks) - scattered across surface area
        tree_positions = [
            (10, 1), (25, 1), (40, 1), (55, 1), (70, 1)
        ]
        for x, y in tree_positions:
            # Tree is 3 tiles tall
            if y + 2 < WORLD_HEIGHT:
                self.tile_grid[y][x] = 4  # Wood
                self.tile_grid[y + 1][x] = 4
                self.tile_grid[y + 2][x] = 4

        # Place iron ore veins in stone layer
        ore_positions = [
            (15, 10), (15, 11),
            (35, 12), (35, 13), (36, 12),
            (60, 15), (60, 16), (61, 15), (61, 16),
        ]
        for x, y in ore_positions:
            if y < WORLD_HEIGHT and x < WORLD_WIDTH:
                self.tile_grid[y][x] = 5  # Iron ore

        self.current_tick = 0
        self.day_count = 1

    def get_tile(self, x: int, y: int) -> int:
        """
        Get tile ID at world coordinates.
        
        Returns 0 (air) if out of bounds.
        """
        if 0 <= x < WORLD_WIDTH and 0 <= y < WORLD_HEIGHT:
            return self.tile_grid[y][x]
        return 0

    def set_tile(self, x: int, y: int, tile_id: int) -> None:
        """Set tile ID at world coordinates (bounds checked)."""
        if 0 <= x < WORLD_WIDTH and 0 <= y < WORLD_HEIGHT:
            self.tile_grid[y][x] = tile_id

    def get_tile_data(self, tile_id: int) -> Optional[TileData]:
        """Retrieve static tile data from tiles database."""
        tile_key = str(tile_id)
        if tile_key in self.tiles_db.get("tiles", {}):
            tile_info = self.tiles_db["tiles"][tile_key]
            return TileData(
                tile_id=tile_id,
                name=tile_info["name"],
                color=tuple(tile_info["color"]),
                hardness=tile_info["hardness"],
                drops=tile_info.get("drops"),
            )
        return None

    def update_tick(self) -> bool:
        """
        Advance world time by one tick.
        
        Returns True if it's dawn (new day), False otherwise.
        """
        self.current_tick += 1
        if self.current_tick >= TICKS_PER_DAY:
            self.current_tick = 0
            self.day_count += 1
            return True
        return False

    def is_solid(self, x: int, y: int) -> bool:
        """Check if a tile at (x, y) is solid (not air)."""
        tile_id = self.get_tile(x, y)
        return tile_id != 0

    def get_hardness(self, tile_id: int) -> int:
        """Get hardness value of a tile."""
        tile_data = self.get_tile_data(tile_id)
        return tile_data.hardness if tile_data else -1

    def get_drop_item(self, tile_id: int) -> Optional[str]:
        """Get item ID that drops when this tile is mined."""
        tile_data = self.get_tile_data(tile_id)
        return tile_data.drops if tile_data else None

    def save(self, filename: str = SAVE_FILE) -> bool:
        """
        Serialize world state to JSON file.
        
        Returns True on success, False on failure.
        """
        try:
            data = {
                "tile_grid": self.tile_grid,
                "current_tick": self.current_tick,
                "day_count": self.day_count,
            }
            with open(filename, 'w') as f:
                json.dump(data, f, indent=2)
            return True
        except Exception as e:
            print(f"Error saving world: {e}")
            return False

    def load(self, filename: str = SAVE_FILE) -> bool:
        """
        Deserialize world state from JSON file.
        
        Returns True on success, False on failure.
        """
        try:
            with open(filename, 'r') as f:
                data = json.load(f)
            self.tile_grid = data["tile_grid"]
            self.current_tick = data["current_tick"]
            self.day_count = data["day_count"]
            return True
        except Exception as e:
            print(f"Error loading world: {e}")
            return False
