"""
world.py - Minimal side-view (vertical) tile world.

A bounded grid with open sky above a flat ground layer, side walls so
the player can't walk off the map, a few floating platforms to test
jumping, and some trees for a wood resource. Procedural world
generation and persistence will come back in later milestones.
"""

from typing import List, Tuple

TILE_SIZE = 16
WORLD_WIDTH = 60    # tiles
WORLD_HEIGHT = 45   # tiles
SURFACE_Y = 20       # tile row where the ground begins

TILE_EMPTY = 0
TILE_GROUND = 1
TILE_PLATFORM = 2
TILE_WOOD = 3

SKY_COLOR = (110, 160, 220)
GROUND_COLOR = (120, 80, 45)
GRASS_COLOR = (70, 150, 60)
PLATFORM_COLOR = (150, 110, 60)
WOOD_COLOR = (101, 67, 33)

# Mining hardness per tile type: higher takes longer relative to tool power.
TILE_HARDNESS = {
    TILE_GROUND: 1,
    TILE_PLATFORM: 1,
    TILE_WOOD: 2,
}

# Item ID each tile drops when mined (matches inventory.ITEM_DEFS).
TILE_DROPS = {
    TILE_GROUND: "dirt",
    TILE_PLATFORM: "platform",
    TILE_WOOD: "wood",
}


class World:
    """A bounded tile grid: sky, ground, side walls, and a few platforms."""

    def __init__(self):
        self.tile_grid: List[List[int]] = [
            [TILE_EMPTY for _ in range(WORLD_WIDTH)] for _ in range(WORLD_HEIGHT)
        ]
        self._build_ground()
        self._build_borders()
        self._build_platforms()
        self._build_trees()

    def _build_ground(self) -> None:
        for x in range(WORLD_WIDTH):
            for y in range(SURFACE_Y, WORLD_HEIGHT):
                self.tile_grid[y][x] = TILE_GROUND

    def _build_borders(self) -> None:
        # Side walls span the full height so the player can't walk off the map.
        for y in range(WORLD_HEIGHT):
            self.tile_grid[y][0] = TILE_GROUND
            self.tile_grid[y][WORLD_WIDTH - 1] = TILE_GROUND

    def _build_platforms(self) -> None:
        platforms = [
            (10, SURFACE_Y - 4, 4),
            (25, SURFACE_Y - 7, 5),
            (40, SURFACE_Y - 3, 4),
        ]
        for start_x, tile_y, length in platforms:
            for offset in range(length):
                self.tile_grid[tile_y][start_x + offset] = TILE_PLATFORM

    def _build_trees(self) -> None:
        # A few 3-tile-tall trunks standing on the surface, as a wood source for crafting.
        for trunk_x in (5, 20, 35, 50):
            for offset in range(1, 4):
                self.tile_grid[SURFACE_Y - offset][trunk_x] = TILE_WOOD

    def in_bounds(self, x: int, y: int) -> bool:
        """Check whether (x, y) is a real tile coordinate in the grid."""
        return 0 <= x < WORLD_WIDTH and 0 <= y < WORLD_HEIGHT

    def get_tile(self, x: int, y: int) -> int:
        """Get tile ID at tile coordinates. Out-of-bounds reads as solid ground."""
        if self.in_bounds(x, y):
            return self.tile_grid[y][x]
        return TILE_GROUND

    def set_tile(self, x: int, y: int, tile_id: int) -> None:
        """Set tile ID at tile coordinates. No-op if out of bounds."""
        if self.in_bounds(x, y):
            self.tile_grid[y][x] = tile_id

    def is_solid(self, x: int, y: int) -> bool:
        """Check whether the tile at (x, y) blocks movement."""
        return self.get_tile(x, y) != TILE_EMPTY

    def get_hardness(self, tile_id: int) -> int:
        """Mining hardness of a tile type (higher = takes longer to mine)."""
        return TILE_HARDNESS.get(tile_id, 1)

    def get_drop(self, tile_id: int) -> str:
        """Item ID a tile drops when mined."""
        return TILE_DROPS.get(tile_id)

    def size_px(self) -> Tuple[int, int]:
        """World dimensions in pixels, as (width, height)."""
        return (WORLD_WIDTH * TILE_SIZE, WORLD_HEIGHT * TILE_SIZE)
