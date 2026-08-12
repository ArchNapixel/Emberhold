"""
inventory.py - Item counts, hotbar selection, and crafting.

Tracks how many of each item (block or tool) the player is carrying.
Blocks are placeable and selected via the hotbar; tools passively
boost mining speed as soon as they're crafted (no separate equip step
yet -- that can come later if multiple tools start to compete).
"""

from typing import Dict, List, Optional

from items import ITEM_DEFS, HOTBAR_ITEM_IDS, RECIPES, BASE_TOOL_POWER, get_tool_power


class Inventory:
    """Item counts plus hotbar selection and crafting."""

    def __init__(self, starting_counts: Optional[Dict[str, int]] = None):
        self.counts: Dict[str, int] = {item_id: 0 for item_id in ITEM_DEFS}
        if starting_counts:
            for item_id, amount in starting_counts.items():
                if item_id in self.counts:
                    self.counts[item_id] = amount
        self.selected_index = 0

    def add(self, item_id: str, amount: int = 1) -> None:
        """Add items (e.g. from mining or crafting)."""
        if item_id in self.counts:
            self.counts[item_id] += amount

    def get_count(self, item_id: str) -> int:
        return self.counts.get(item_id, 0)

    def select(self, index: int) -> None:
        """Select a hotbar slot by index."""
        if 0 <= index < len(HOTBAR_ITEM_IDS):
            self.selected_index = index

    def selected_item_id(self) -> str:
        return HOTBAR_ITEM_IDS[self.selected_index]

    def try_consume_selected(self) -> bool:
        """Spend one of the selected hotbar item. Returns False if none left."""
        item_id = self.selected_item_id()
        if self.counts.get(item_id, 0) > 0:
            self.counts[item_id] -= 1
            return True
        return False

    def best_tool_power(self) -> int:
        """Highest mining power among owned tools, or bare-hands power if none."""
        best = BASE_TOOL_POWER
        for item_id, count in self.counts.items():
            if count > 0:
                best = max(best, get_tool_power(item_id))
        return best

    def can_craft(self, recipe_id: str) -> bool:
        recipe = RECIPES.get(recipe_id)
        if not recipe:
            return False
        return all(self.get_count(item_id) >= needed for item_id, needed in recipe.items())

    def craft(self, recipe_id: str) -> bool:
        """Attempt to craft a recipe. Returns True if successful."""
        if not self.can_craft(recipe_id):
            return False
        recipe = RECIPES[recipe_id]
        for item_id, needed in recipe.items():
            self.counts[item_id] -= needed
        self.add(recipe_id, 1)
        return True
