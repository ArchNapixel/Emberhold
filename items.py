"""
items.py - Item definitions and crafting recipes.

Two kinds of items:
- "block" items mirror a world tile (mining drops them, placing consumes
  them back into that tile).
- "tool" items aren't placeable, but raise mining speed (tool_power).
"""

from typing import Any, Dict

from world import TILE_GROUND, TILE_PLATFORM, TILE_WOOD

ITEM_DEFS: Dict[str, Dict[str, Any]] = {
    "dirt": {"name": "Dirt", "type": "block", "tile_id": TILE_GROUND},
    "platform": {"name": "Platform", "type": "block", "tile_id": TILE_PLATFORM},
    "wood": {"name": "Wood", "type": "block", "tile_id": TILE_WOOD},
    "wooden_pickaxe": {"name": "Wooden Pickaxe", "type": "tool", "tool_power": 3},
}

# tile_id -> item_id, derived from ITEM_DEFS so the two can't drift apart.
TILE_TO_ITEM: Dict[int, str] = {
    item["tile_id"]: item_id
    for item_id, item in ITEM_DEFS.items()
    if item["type"] == "block"
}

# Blocks placeable from the hotbar, in hotbar slot order.
HOTBAR_ITEM_IDS = ["dirt", "platform", "wood"]

BASE_TOOL_POWER = 1  # bare-hands mining speed

# recipe_id -> {input item_id: quantity}. Crafting always produces 1 of recipe_id.
RECIPES: Dict[str, Dict[str, int]] = {
    "wooden_pickaxe": {"wood": 3},
}


def get_tool_power(item_id: str) -> int:
    """Mining power of a tool item (0 if the item isn't a tool)."""
    item = ITEM_DEFS.get(item_id)
    if not item or item["type"] != "tool":
        return 0
    return item.get("tool_power", 0)
