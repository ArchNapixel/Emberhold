"""
inventory.py - Inventory management, hotbar UI, and crafting.

Manages:
- Item stacks (item_id, quantity)
- 10-slot hotbar with selection
- Crafting recipes
- Inventory UI rendering
- Save/load to JSON
"""

import json
import os
from typing import List, Optional, Dict, Any
from dataclasses import dataclass, field

# Constants
HOTBAR_SLOTS = 10
HOTBAR_WIDTH = 35  # pixels per slot
HOTBAR_HEIGHT = 35
HOTBAR_Y = 560  # Bottom of screen at 600px height
HOTBAR_X_START = (800 - HOTBAR_SLOTS * HOTBAR_WIDTH) // 2  # Center hotbar
INVENTORY_SAVE_FILE = "inventory_save.json"


@dataclass
class ItemStack:
    """Represents a stack of items."""
    item_id: str
    quantity: int

    def is_empty(self) -> bool:
        """Check if stack is empty."""
        return self.quantity <= 0

    def add(self, amount: int) -> int:
        """
        Add items to stack, respecting max stack size.
        
        Returns the overflow amount that couldn't fit.
        """
        # Will be checked against max_stack in Inventory.add_item
        self.quantity += amount
        return 0

    def remove(self, amount: int) -> int:
        """
        Remove items from stack.
        
        Returns the actual amount removed (may be less than requested).
        """
        removed = min(amount, self.quantity)
        self.quantity -= removed
        return removed


class Inventory:
    """Manages player inventory, hotbar, and crafting."""

    def __init__(self, items_db: Dict[str, Any], recipes_db: Dict[str, Any]):
        """
        Initialize inventory.
        
        Args:
            items_db: Dictionary of item definitions from items.json
            recipes_db: Dictionary of crafting recipes from place_tables.json
        """
        self.items_db = items_db
        self.recipes_db = recipes_db
        self.slots: List[Optional[ItemStack]] = [None] * HOTBAR_SLOTS
        self.selected_slot = 0
        self.inventory_open = False
        
        # Try to load saved inventory, otherwise start fresh
        if os.path.exists(INVENTORY_SAVE_FILE):
            self.load(INVENTORY_SAVE_FILE)
        else:
            # Start with some initial resources for testing
            self.add_item("wood", 10)
            self.add_item("dirt_block", 5)
            self.add_item("wooden_pickaxe", 1)

    def add_item(self, item_id: str, quantity: int = 1) -> int:
        """
        Add items to inventory.
        
        Tries to stack items if they're stackable and not full.
        Returns the overflow (items that couldn't be added).
        """
        if item_id not in self.items_db["items"]:
            return quantity  # Unknown item, don't add

        item_info = self.items_db["items"][item_id]
        max_stack = item_info.get("max_stack", 1)
        remaining = quantity

        # Try to add to existing stacks
        if item_info.get("stackable", False):
            for slot in self.slots:
                if slot and slot.item_id == item_id:
                    space = max_stack - slot.quantity
                    if space > 0:
                        add_amount = min(space, remaining)
                        slot.add(add_amount)
                        remaining -= add_amount
                        if remaining == 0:
                            return 0

        # Add to empty slots
        for i in range(HOTBAR_SLOTS):
            if self.slots[i] is None and remaining > 0:
                add_amount = min(max_stack, remaining)
                self.slots[i] = ItemStack(item_id, add_amount)
                remaining -= add_amount
                if remaining == 0:
                    return 0

        return remaining  # Return overflow

    def remove_item(self, item_id: str, quantity: int = 1) -> int:
        """
        Remove items from inventory.
        
        Returns actual amount removed.
        """
        removed = 0

        for slot in self.slots:
            if slot and slot.item_id == item_id:
                amount_removed = slot.remove(quantity - removed)
                removed += amount_removed
                if removed >= quantity:
                    break

        return removed

    def get_item_count(self, item_id: str) -> int:
        """Get total count of an item across all slots."""
        count = 0
        for slot in self.slots:
            if slot and slot.item_id == item_id:
                count += slot.quantity
        return count

    def get_held_item(self) -> Optional[ItemStack]:
        """Get the currently selected hotbar item."""
        return self.slots[self.selected_slot]

    def get_held_item_id(self) -> Optional[str]:
        """Get ID of held item, or None."""
        held = self.get_held_item()
        return held.item_id if held else None

    def get_held_tool_power(self) -> int:
        """Get tool power of currently held item (0 if empty hand)."""
        held_id = self.get_held_item_id()
        if not held_id:
            return 0
        item_info = self.items_db["items"].get(held_id, {})
        return item_info.get("tool_power", 0)

    def select_slot(self, slot_index: int) -> None:
        """Select a hotbar slot (0-9)."""
        if 0 <= slot_index < HOTBAR_SLOTS:
            self.selected_slot = slot_index

    def toggle_inventory(self) -> None:
        """Toggle inventory UI open/closed."""
        self.inventory_open = not self.inventory_open

    def craft_recipe(self, recipe_id: str) -> bool:
        """
        Attempt to craft a recipe.
        
        Returns True if successful, False if missing inputs.
        """
        if recipe_id not in self.recipes_db.get("recipes", {}):
            return False

        recipe = self.recipes_db["recipes"][recipe_id]
        inputs = recipe.get("inputs", {})
        outputs = recipe.get("outputs", {})

        # Check if we have all inputs
        for item_id, needed_qty in inputs.items():
            if self.get_item_count(item_id) < needed_qty:
                return False

        # Consume inputs
        for item_id, needed_qty in inputs.items():
            self.remove_item(item_id, needed_qty)

        # Add outputs
        for item_id, output_qty in outputs.items():
            self.add_item(item_id, output_qty)

        return True

    def get_recipes(self) -> Dict[str, Any]:
        """Get all available recipes."""
        return self.recipes_db.get("recipes", {})

    def can_place(self, item_id: str) -> bool:
        """Check if an item can be placed as a block."""
        if item_id not in self.items_db["items"]:
            return False
        return self.items_db["items"][item_id].get("placeable", False)

    def save(self, filename: str = INVENTORY_SAVE_FILE) -> bool:
        """Serialize inventory to JSON."""
        try:
            data = {
                "slots": [
                    {"item_id": slot.item_id, "quantity": slot.quantity}
                    if slot else None
                    for slot in self.slots
                ],
                "selected_slot": self.selected_slot,
            }
            with open(filename, 'w') as f:
                json.dump(data, f, indent=2)
            return True
        except Exception as e:
            print(f"Error saving inventory: {e}")
            return False

    def load(self, filename: str = INVENTORY_SAVE_FILE) -> bool:
        """Deserialize inventory from JSON."""
        try:
            with open(filename, 'r') as f:
                data = json.load(f)
            self.slots = [
                ItemStack(slot["item_id"], slot["quantity"]) if slot else None
                for slot in data["slots"]
            ]
            self.selected_slot = data["selected_slot"]
            return True
        except Exception as e:
            print(f"Error loading inventory: {e}")
            return False
