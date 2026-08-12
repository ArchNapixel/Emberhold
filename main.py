"""
main.py - Emberhold entry point: window, game loop, and rendering.

Milestone 4: real pixel art replaces the procedural placeholder shapes
-- player animation frames, tile textures, a parallax sky, and hotbar
icons, all loaded from assets/.
"""

from typing import Tuple
import pygame

import assets
from world import World, TILE_SIZE, TILE_EMPTY, TILE_PLATFORM, TILE_WOOD
from player import Player
from inventory import Inventory
from items import ITEM_DEFS, HOTBAR_ITEM_IDS, RECIPES

WINDOW_WIDTH = 800
WINDOW_HEIGHT = 600
FPS = 60

STARTING_COUNTS = {"dirt": 5, "platform": 5, "wood": 0}
HOTBAR_SLOT_SIZE = 40
HOTBAR_MARGIN = 8
ICON_BY_ITEM = {"dirt": "icon_dirt", "platform": "icon_platform", "wood": "icon_wood"}

CRAFT_RECIPE_ID = "wooden_pickaxe"  # only recipe for now; 'C' crafts it directly

# Cloud decorations: (world_x, world_y, image_name). Parallax-scrolled slower than the terrain.
CLOUD_LAYOUT = [
    (40, 40, "cloud_small"), (260, 70, "cloud_large"), (500, 30, "cloud_small"),
    (700, 90, "cloud_large"), (860, 50, "cloud_small"),
]
CLOUD_PARALLAX = 0.4

CANOPY_WIDTH = 48
CANOPY_HEIGHT = 32
CANOPY_OVERLAP = 6  # how far the canopy's trunk stub sinks into the tree's top tile


class Game:
    """Main game manager: owns the window, world, player, and loop."""

    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        pygame.display.set_caption("Emberhold")
        self.clock = pygame.time.Clock()
        self.running = True

        assets.load()
        self.sky_surface = pygame.transform.smoothscale(assets.backgrounds["sky"], (WINDOW_WIDTH, WINDOW_HEIGHT))

        self.world = World()
        self.player = Player(self.world)
        self.inventory = Inventory(STARTING_COUNTS)

        self.font_small = pygame.font.Font(None, 16)
        self.craft_message = ""
        self.craft_message_ticks = 0

    def handle_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    self.running = False
                elif event.key == pygame.K_1:
                    self.inventory.select(0)
                elif event.key == pygame.K_2:
                    self.inventory.select(1)
                elif event.key == pygame.K_3:
                    self.inventory.select(2)
                elif event.key == pygame.K_c:
                    self._try_craft(CRAFT_RECIPE_ID)

    def _try_craft(self, recipe_id: str) -> None:
        item_name = ITEM_DEFS[recipe_id]["name"]
        if self.inventory.craft(recipe_id):
            self.craft_message = f"Crafted {item_name}!"
        else:
            recipe = RECIPES[recipe_id]
            needed_str = ", ".join(f"{qty} {ITEM_DEFS[i]['name']}" for i, qty in recipe.items())
            self.craft_message = f"Need {needed_str} for {item_name}"
        self.craft_message_ticks = FPS * 2  # show for ~2 seconds

    def update(self) -> None:
        keys_pressed = pygame.key.get_pressed()
        self.player.update(keys_pressed)

        camera_offset = self._camera_offset()
        mouse_screen_x, mouse_screen_y = pygame.mouse.get_pos()
        mouse_world_pos = (mouse_screen_x + camera_offset[0], mouse_screen_y + camera_offset[1])
        mouse_buttons = pygame.mouse.get_pressed()
        self.player.handle_interact(mouse_world_pos, mouse_buttons, self.inventory)

        if self.craft_message_ticks > 0:
            self.craft_message_ticks -= 1

    def _camera_offset(self) -> Tuple[int, int]:
        world_width_px, world_height_px = self.world.size_px()

        camera_x = self.player.x + self.player.width / 2 - WINDOW_WIDTH / 2
        camera_y = self.player.y + self.player.height / 2 - WINDOW_HEIGHT / 2
        camera_x = max(0, min(camera_x, world_width_px - WINDOW_WIDTH))
        camera_y = max(0, min(camera_y, world_height_px - WINDOW_HEIGHT))
        return (int(camera_x), int(camera_y))

    def render(self) -> None:
        camera_offset = self._camera_offset()

        self.screen.blit(self.sky_surface, (0, 0))
        self._render_clouds(camera_offset)
        self._render_tiles(camera_offset)
        self._render_mining_progress(camera_offset)
        self._render_hover_highlight(camera_offset)
        self.player.draw(self.screen, camera_offset)
        self._render_debug_info()
        self._render_hotbar()
        self._render_craft_message()

        pygame.display.flip()

    def _render_clouds(self, camera_offset: Tuple[int, int]) -> None:
        camera_x, camera_y = camera_offset
        for world_x, world_y, image_name in CLOUD_LAYOUT:
            screen_x = world_x - camera_x * CLOUD_PARALLAX
            screen_y = world_y - camera_y * CLOUD_PARALLAX
            self.screen.blit(assets.backgrounds[image_name], (screen_x, screen_y))

    def _render_hover_highlight(self, camera_offset: Tuple[int, int]) -> None:
        """Outline the tile under the mouse cursor, for mining/placing feedback."""
        mouse_screen_x, mouse_screen_y = pygame.mouse.get_pos()
        tile_x = (mouse_screen_x + camera_offset[0]) // TILE_SIZE
        tile_y = (mouse_screen_y + camera_offset[1]) // TILE_SIZE
        screen_x = tile_x * TILE_SIZE - camera_offset[0]
        screen_y = tile_y * TILE_SIZE - camera_offset[1]
        pygame.draw.rect(self.screen, (255, 255, 255), (screen_x, screen_y, TILE_SIZE, TILE_SIZE), 2)

    def _render_mining_progress(self, camera_offset: Tuple[int, int]) -> None:
        """Darken the tile being mined proportionally to how close it is to breaking."""
        progress = self.player.get_mining_progress()
        if progress is None:
            return
        (tile_x, tile_y), fraction = progress
        screen_x = tile_x * TILE_SIZE - camera_offset[0]
        screen_y = tile_y * TILE_SIZE - camera_offset[1]

        overlay = pygame.Surface((TILE_SIZE, TILE_SIZE), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, int(160 * fraction)))
        self.screen.blit(overlay, (screen_x, screen_y))
        pygame.draw.rect(self.screen, (255, 255, 255), (screen_x, screen_y, TILE_SIZE, TILE_SIZE), 1)

    def _render_hotbar(self) -> None:
        total_width = len(HOTBAR_ITEM_IDS) * HOTBAR_SLOT_SIZE + (len(HOTBAR_ITEM_IDS) - 1) * HOTBAR_MARGIN
        start_x = (WINDOW_WIDTH - total_width) // 2
        slot_y = WINDOW_HEIGHT - HOTBAR_SLOT_SIZE - 10

        for index, item_id in enumerate(HOTBAR_ITEM_IDS):
            slot_x = start_x + index * (HOTBAR_SLOT_SIZE + HOTBAR_MARGIN)
            is_selected = index == self.inventory.selected_index

            border_color = (255, 220, 0) if is_selected else (200, 200, 200)
            pygame.draw.rect(self.screen, (30, 30, 30), (slot_x, slot_y, HOTBAR_SLOT_SIZE, HOTBAR_SLOT_SIZE))
            self.screen.blit(assets.icons[ICON_BY_ITEM[item_id]], (slot_x + 4, slot_y + 4))
            pygame.draw.rect(self.screen, border_color, (slot_x, slot_y, HOTBAR_SLOT_SIZE, HOTBAR_SLOT_SIZE), 3)

            count_text = self.font_small.render(str(self.inventory.get_count(item_id)), True, (255, 255, 255))
            self.screen.blit(count_text, (slot_x + HOTBAR_SLOT_SIZE - 16, slot_y + HOTBAR_SLOT_SIZE - 16))

            key_text = self.font_small.render(str(index + 1), True, (255, 255, 255))
            self.screen.blit(key_text, (slot_x + 2, slot_y + 2))

        # Equipped-tool indicator, to the right of the hotbar.
        if self.inventory.get_count("wooden_pickaxe") > 0:
            tool_x = start_x + total_width + HOTBAR_MARGIN * 2
            pygame.draw.rect(self.screen, (30, 30, 30), (tool_x, slot_y, HOTBAR_SLOT_SIZE, HOTBAR_SLOT_SIZE))
            self.screen.blit(assets.icons["icon_pickaxe"], (tool_x + 4, slot_y + 4))
            pygame.draw.rect(self.screen, (255, 220, 0), (tool_x, slot_y, HOTBAR_SLOT_SIZE, HOTBAR_SLOT_SIZE), 3)

    def _render_craft_message(self) -> None:
        if self.craft_message_ticks <= 0:
            return
        text_surf = self.font_small.render(self.craft_message, True, (255, 255, 255))
        text_rect = text_surf.get_rect(center=(WINDOW_WIDTH // 2, WINDOW_HEIGHT - HOTBAR_SLOT_SIZE - 30))
        pygame.draw.rect(self.screen, (30, 30, 30), text_rect.inflate(12, 8))
        self.screen.blit(text_surf, text_rect)

    def _render_tiles(self, camera_offset: Tuple[int, int]) -> None:
        camera_x, camera_y = camera_offset

        min_tile_x = camera_x // TILE_SIZE
        max_tile_x = (camera_x + WINDOW_WIDTH) // TILE_SIZE + 1
        min_tile_y = camera_y // TILE_SIZE
        max_tile_y = (camera_y + WINDOW_HEIGHT) // TILE_SIZE + 1

        canopies_to_draw = []  # deferred so they draw on top of neighboring tiles

        for tile_y in range(min_tile_y, max_tile_y + 1):
            for tile_x in range(min_tile_x, max_tile_x + 1):
                tile_id = self.world.get_tile(tile_x, tile_y)
                if tile_id == TILE_EMPTY:
                    continue  # sky shows through

                screen_x = tile_x * TILE_SIZE - camera_x
                screen_y = tile_y * TILE_SIZE - camera_y
                tile_above_empty = self.world.get_tile(tile_x, tile_y - 1) == TILE_EMPTY

                if tile_id == TILE_PLATFORM:
                    self.screen.blit(assets.tiles["platform"], (screen_x, screen_y))
                elif tile_id == TILE_WOOD:
                    self.screen.blit(assets.tiles["wood_trunk"], (screen_x, screen_y))
                    if tile_above_empty:
                        canopies_to_draw.append((screen_x, screen_y))
                else:
                    image = assets.tiles["grass_top"] if tile_above_empty else assets.tiles["dirt"]
                    self.screen.blit(image, (screen_x, screen_y))

        for trunk_top_x, trunk_top_y in canopies_to_draw:
            canopy_x = trunk_top_x + TILE_SIZE // 2 - CANOPY_WIDTH // 2
            canopy_y = trunk_top_y - (CANOPY_HEIGHT - CANOPY_OVERLAP)
            self.screen.blit(assets.tiles["canopy"], (canopy_x, canopy_y))

    def _render_debug_info(self) -> None:
        fps = self.clock.get_fps()
        tile_x, tile_y = self.player.get_tile_pos()
        selected_item_id = self.inventory.selected_item_id()
        has_pickaxe = self.inventory.get_count("wooden_pickaxe") > 0
        tool_name = "Wooden Pickaxe" if has_pickaxe else "Bare Hands"

        lines = [
            f"FPS: {fps:.1f}",
            f"Player tile: ({tile_x}, {tile_y})",
            f"Selected: {ITEM_DEFS[selected_item_id]['name']}  |  Tool: {tool_name}",
            "A/D move, Space jump, LClick mine (hold), RClick place, 1-3 select, C craft, ESC quit",
        ]
        y_offset = 5
        for line in lines:
            text_surf = self.font_small.render(line, True, (255, 255, 255))
            self.screen.blit(text_surf, (5, y_offset))
            y_offset += 16

    def run(self) -> None:
        print("[GAME] Emberhold starting...")
        print("[GAME] Controls: A/D move, Space jump, LClick mine (hold), RClick place, 1-3 select, C craft, ESC quit")
        while self.running:
            self.handle_events()
            self.update()
            self.render()
            self.clock.tick(FPS)
        pygame.quit()
        print("[GAME] Goodbye!")


if __name__ == "__main__":
    game = Game()
    game.run()
