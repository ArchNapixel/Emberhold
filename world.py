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
import random
from typing import List, Optional, Dict, Any
from dataclasses import dataclass
from opensimplex import OpenSimplex

# Constants
WORLD_WIDTH = 100
WORLD_HEIGHT = 75
PIXEL_SCALE = 2  # All sprites are scaled 2x (1 native pixel = 2x2 display pixels)
TILE_SIZE = 16  # Display size: 8 native pixels × 2 scale = 16 pixels
TICKS_PER_DAY = 1200  # At 60 FPS, ~20 minutes per game day
SAVE_FILE = "world_save.json"

# Terrain generation constants (Terraria-style)
SURFACE_LEVEL = 10  # Y coordinate where surface starts
DIRT_LAYER_THICKNESS = 8  # How many tiles of dirt below grass
NOISE_SCALE = 0.08  # Lower = more zoomed out (gentler hills)
HEIGHT_VARIATION = 6  # Max pixels surface can vary
CAVE_NOISE_SCALE = 0.12  # Scale for cave carving noise
CAVE_THRESHOLD = 0.35  # Noise value above this = carve as cave
WATER_LEVEL = 15  # Y coordinate where water starts pooling

# Ore depth ranges (Y coordinate thresholds)
ORE_DEPTHS = {
    "copper": (SURFACE_LEVEL + DIRT_LAYER_THICKNESS, 60),      # Shallow
    "iron": (SURFACE_LEVEL + DIRT_LAYER_THICKNESS, 80),         # Shallow-medium
    "gold": (40, 120),                                            # Medium
    "silver": (40, 120),                                          # Medium
    "diamond": (100, WORLD_HEIGHT),                              # Very deep
}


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
        self.seed = None  # World seed for reproducible generation
        
        # Initialize or load world
        if os.path.exists(SAVE_FILE):
            self.load(SAVE_FILE)
        else:
            self.seed = random.randint(0, 2**31 - 1)  # Generate random seed
            self._generate_world()

    def _generate_world(self) -> None:
        """
        Generate a Terraria-style world using Perlin noise.
        
        Process:
        1. Generate surface using noise (rolling hills)
        2. Fill below surface with grass/dirt/stone layers
        3. Carve caves using secondary noise
        4. Place water
        5. Distribute ores by depth
        """
        # Initialize empty world (all air)
        self.tile_grid = [[0 for _ in range(WORLD_WIDTH)] for _ in range(WORLD_HEIGHT)]
        
        # Create noise generators with world seed
        surface_noise = OpenSimplex(seed=self.seed)
        cave_noise = OpenSimplex(seed=self.seed + 1)
        ore_noise = OpenSimplex(seed=self.seed + 2)
        
        # Step 1: Generate surface height map using Perlin noise
        surface_heights = []
        for x in range(WORLD_WIDTH):
            noise_value = surface_noise.noise2(x * NOISE_SCALE, 0)
            # Normalize noise to 0-1 range and apply height variation
            height = SURFACE_LEVEL + int((noise_value + 1) / 2 * HEIGHT_VARIATION)
            surface_heights.append(max(SURFACE_LEVEL - HEIGHT_VARIATION // 2, 
                                      min(SURFACE_LEVEL + HEIGHT_VARIATION // 2, height)))
        
        # Step 2: Fill world based on surface height
        for x in range(WORLD_WIDTH):
            surface_y = surface_heights[x]
            
            for y in range(WORLD_HEIGHT):
                if y < surface_y:
                    # Air above surface
                    self.tile_grid[y][x] = 0
                elif y == surface_y:
                    # Grass at surface
                    self.tile_grid[y][x] = 1
                elif y < surface_y + DIRT_LAYER_THICKNESS:
                    # Dirt below surface
                    self.tile_grid[y][x] = 2
                else:
                    # Stone deeper down
                    self.tile_grid[y][x] = 3
        
        # Step 3: Carve caves using secondary noise
        for x in range(WORLD_WIDTH):
            for y in range(WORLD_HEIGHT):
                if self.tile_grid[y][x] != 0:  # Not air yet
                    # Only carve caves in dirt/stone layers (below surface + grass)
                    surface_y = surface_heights[x]
                    if y > surface_y + 1:  # Don't carve grass or immediate dirt
                        cave_value = cave_noise.noise2(x * CAVE_NOISE_SCALE, y * CAVE_NOISE_SCALE)
                        if cave_value > CAVE_THRESHOLD:
                            self.tile_grid[y][x] = 0  # Carve as air (cave)
        
        # Step 4: Place water
        self._place_water(surface_heights)
        
        # Step 5: Distribute ores by depth
        self._place_ores(ore_noise, surface_heights)
        
        # Step 6: Place trees on grass surface
        self._place_trees(surface_heights)
        
        self.current_tick = 0
        self.day_count = 1

    def _place_water(self, surface_heights: List[int]) -> None:
        """Place water at and below water level, and in low valleys."""
        for x in range(WORLD_WIDTH):
            for y in range(WORLD_HEIGHT):
                # Place water at water level and below if it's air
                if y >= WATER_LEVEL and self.tile_grid[y][x] == 0:
                    # Check if this should be water (not in a cave that's far below surface)
                    surface_y = surface_heights[x]
                    if y < surface_y + 20:  # Only water near surface/upper caves
                        self.tile_grid[y][x] = 6  # Water

    def _place_ores(self, ore_noise: OpenSimplex, surface_heights: List[int]) -> None:
        """Place ores using noise-based clustering by depth."""
        # Map tile IDs to ore type (must match items.json)
        ore_tile_ids = {
            "copper": 5,
            "iron": 7,
            "gold": 8,
            "silver": 9,
            "diamond": 10,
        }
        
        # Get ore definitions from database
        ore_types = [ ore_type for ore_type in ORE_DEPTHS.keys() 
                     if ore_type in ore_tile_ids]
        
        for x in range(WORLD_WIDTH):
            for y in range(WORLD_HEIGHT):
                # Only place ore in stone
                if self.tile_grid[y][x] != 3:
                    continue
                
                # Check each ore type
                for ore_type in ore_types:
                    min_depth, max_depth = ORE_DEPTHS[ore_type]
                    
                    # Check if this tile is in the depth range for this ore
                    if min_depth <= y < max_depth:
                        # Use noise for ore clustering (sparse placement)
                        ore_value = ore_noise.noise2(x * 0.2, y * 0.2)
                        
                        # Cluster size varies by ore rarity (deeper = rarer)
                        cluster_threshold = 0.5 - (y / WORLD_HEIGHT) * 0.2
                        
                        if ore_value > cluster_threshold:
                            self.tile_grid[y][x] = ore_tile_ids[ore_type]
                            break  # Don't place multiple ore types at same location

    def _place_trees(self, surface_heights: List[int]) -> None:
        """Place trees randomly on grass surface."""
        for x in range(10, WORLD_WIDTH - 10, 15):  # Scattered across surface
            surface_y = surface_heights[x]
            if surface_y + 3 < WORLD_HEIGHT:
                # Place 3-tile tall tree
                self.tile_grid[surface_y + 1][x] = 4  # Wood
                self.tile_grid[surface_y + 2][x] = 4
                self.tile_grid[surface_y + 3][x] = 4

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
                "seed": self.seed,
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
            self.seed = data.get("seed", None)  # For backwards compatibility
            return True
        except Exception as e:
            print(f"Error loading world: {e}")
            return False
