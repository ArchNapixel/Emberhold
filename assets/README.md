# Asset pack

Hand-authored pixel art. All PNGs, transparent where noted. Tiles have no outlines and tile seamlessly; sprites carry a 1px dark outline (#191622).

## Palette
Harmonized from your reference colors — same hues, chroma pulled in so they sit together.

| Role | Hex | Was |
| --- | --- | --- |
| Skin | `#ebc39b` | 235,195,155 |
| Shirt | `#00afaf` / `#3ad2cf` / `#00767d` | 0,175,175 |
| Trousers | `#3a3a55` / `#262639` | 45,45,65 |
| Dirt | `#784d2d` / `#8f6039` / `#5e3b22` | 120,80,45 |
| Grass | `#46963c` / `#63b950` / `#33702d` | 70,150,60 |
| Plank | `#966e3c` / `#b78c55` / `#73542d` | 150,110,60 |
| Bark | `#654321` / `#7d5730` / `#4c321a` | 101,67,33 |
| Leaves | `#3c8232` / `#57a844` / `#2b6024` | new |
| Outline | `#191622` | new |

## player/ — 20×32, right-facing
`idle`, `idle2` (1px bob) · `walk0`–`walk3` (loop in order) · `jump` · `mine0`–`mine2` (raise → strike → recover)

Mirror with `pygame.transform.flip(surf, True, False)` for left-facing.

## tiles/ — 16×16, seamless all edges
`dirt` · `grass_top` (jagged cap, row 0 solid green so it tiles horizontally) · `platform` (plank occupies rows 4–10, transparent above and below) · `wood_trunk` (vertical bark, tiles top-to-bottom) · `canopy` **48×32**, transparent, with a stub of trunk at the base — sits on top of a trunk stack, centered on the trunk column.

## bg/
`sky.png` 320×180 vertical gradient — scale to window size. `cloud_small.png` 32×16, `cloud_large.png` 48×20 — blit at a slower parallax scroll than the terrain.

## icons/ — 32×32, transparent
`icon_dirt` · `icon_platform` · `icon_wood` · `icon_pickaxe`

## sheets/
`player_sheet` 200×32 (10 frames, order above) · `player_walk` 80×32 · `player_mine` 60×32 · `tiles_sheet` 64×16 (dirt, grass_top, platform, wood_trunk) · `icons_sheet` 128×32 (dirt, platform, wood, pickaxe)

Frames are on an exact grid — `sheet.subsurface((i*20, 0, 20, 32))`.
