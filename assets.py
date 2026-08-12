"""
assets.py - Loads and caches the sprite/tile/icon/background images
under assets/. Call load() once after pygame.display.set_mode() (image
conversion needs a display surface to exist).
"""

import os
import pygame

_ASSET_DIR = os.path.join(os.path.dirname(__file__), "assets")

PLAYER_FRAME_NAMES = [
    "idle", "idle2", "walk0", "walk1", "walk2", "walk3", "jump", "mine0", "mine1", "mine2",
]
TILE_IMAGE_NAMES = ["dirt", "grass_top", "platform", "wood_trunk", "canopy"]
ICON_NAMES = ["icon_dirt", "icon_platform", "icon_wood", "icon_pickaxe"]
BG_NAMES = ["sky", "cloud_small", "cloud_large"]

# Populated by load(). Keyed by name (without extension/prefix directory).
player_frames = {}
player_frames_flipped = {}  # left-facing, pre-flipped so draw() doesn't flip every frame
tiles = {}
icons = {}
backgrounds = {}

_loaded = False


def _load_image(*path_parts: str) -> pygame.Surface:
    return pygame.image.load(os.path.join(_ASSET_DIR, *path_parts)).convert_alpha()


def load() -> None:
    """Load every image used by the game. Safe to call more than once."""
    global _loaded
    if _loaded:
        return

    for name in PLAYER_FRAME_NAMES:
        surf = _load_image("player", f"{name}.png")
        player_frames[name] = surf
        player_frames_flipped[name] = pygame.transform.flip(surf, True, False)

    for name in TILE_IMAGE_NAMES:
        tiles[name] = _load_image("tiles", f"{name}.png")

    for name in ICON_NAMES:
        icons[name] = _load_image("icons", f"{name}.png")

    for name in BG_NAMES:
        backgrounds[name] = _load_image("bg", f"{name}.png")

    _loaded = True
