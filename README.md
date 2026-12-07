# Neon Arena

A compact, single-file 3D first-person shooter written in Python with **Ursina / Panda3D**. Every model, texture, map and sound effect is generated at runtime, so there are no external asset packs to install.
[LIVE DEMO](https://python-fps-shooter.netlify.app/)

<img width="3439" height="1439" alt="Screenshot 2026-12-06 215515" src="https://github.com/user-attachments/assets/fd6aff78-2067-4e85-8991-f73e02a3a602" />
<img width="2734" height="1148" alt="Screenshot 2026-12-06 215632" src="https://github.com/user-attachments/assets/2b490c7a-873a-400f-83be-b25782b2c1ef" />


- 3 game modes: Survival, Team Deathmatch, Free-for-All
- 6 weapons, from pistol to scoped sniper rifle
- 3 maps with different layouts and colour palettes
- 5 enemy archetypes, including melee, projectile and hitscan enemies
- Offline bot matches — no networking required
- Procedural sound effects and a configurable HUD

## Requirements

- Python 3.10 or newer (tested with Python 3.14)
- Ursina and Panda3D
- An OpenGL-capable GPU/driver

## Quick start

```bash
python -m pip install --upgrade ursina
python fps-shooter.py
```

On Linux/macOS you may need `python3` instead of `python`.

On first launch the game synthesises its sound effects into `_sfx_v1/`. Settings are stored in `neon_arena_settings.json` when you leave the settings screen. Both are safe to delete if you want a clean reset.

## Controls

| Input | Action |
| --- | --- |
| `W` `A` `S` `D` | Move |
| Mouse | Aim |
| Left mouse | Shoot |
| Right mouse | Aim down sights / scope |
| `R` | Reload (automatically starts when a magazine empties) |
| `1`–`6` | Select weapon |
| Mouse wheel | Cycle weapons |
| `Shift` | Sprint (while moving forward) |
| `Ctrl` | Crouch |
| `Space` | Jump |
| `Tab` | Hold to show the scoreboard |
| `Esc` | Pause; from the pause menu it resumes |

## Game modes

### Survival
Endless zombie waves. You have no respawns — dying ends the run. Each wave sends more enemies, and new enemy types appear as the waves progress. Clearing a wave restores some health and tops up your ammo.

Kills build a combo chain. Consecutive kills within 4 seconds increase your score multiplier:

| Combo chain | Multiplier |
| --- | --- |
| 1–3 kills | x1 |
| 4–6 kills | x2 |
| 7–9 kills | x3 |
| 10+ kills | x4 |

Score also scales with the current wave number, and your best streak is shown on the game-over screen and scoreboard.

### Team Deathmatch
You and three blue allies fight four red bots. First team to 20 kills wins, or the highest score after 5 minutes. Dead bots respawn automatically.

### Free-for-All
You and five bot opponents. First player to 15 kills wins, or the highest score after 5 minutes.

## Maps

| Map | Layout |
| --- | --- |
| **Neon Plaza** | Open plaza with a raised centre and mid-range sightlines |
| **Cold Storage** | Warehouse aisles and crates for close-quarters fights |
| **Sunken Courtyard** | Pillars, cover walls and corner buildings around a central platform |

## Weapons

Damage is per bullet; the shotgun fires 9 pellets per shot. Fire rate is the delay between shots in seconds. Headshots deal extra damage.

| Slot | Weapon | Damage | Fire rate | Magazine / Reserve | Notes |
| --- | --- | --- | --- | --- | --- |
| 1 | M9 Pistol | 26 | 0.24s | 12 / 84 | Semi-auto, fast handling |
| 2 | Vector SMG | 13 | 0.075s | 30 / 180 | Full-auto, high spread |
| 3 | AR-7 Rifle | 22 | 0.11s | 30 / 150 | Full-auto all-rounder |
| 4 | Breaker Shotgun | 9 × 9 pellets | 0.85s | 6 / 36 | Heavy close-range burst, damage falls off with distance |
| 5 | Longshot Sniper | 95 | 1.25s | 5 / 30 | 4× scope, high headshot damage |
| 6 | Magnum Revolver | 52 | 0.5s | 6 / 42 | Hard-hitting semi-auto, slower reload |

## Enemies

| Enemy | Attack | HP | Behaviour |
| --- | --- | --- | --- |
| Grunt | Melee | 60 | Standard zombie, moderate speed |
| Runner | Melee | 34 | Fast and fragile |
| Brute | Melee | 260 | Slow, heavily built, high damage |
| Spitter | Projectile | 48 | Keeps distance and lobs projectiles |
| Soldier | Hitscan | 100 | Used as the armed bot in PvP modes |

Zombie HP, player damage taken, and PvP bot accuracy are affected by the selected difficulty.

## Pickups

- **Health** restores 35 HP and is left alone when you are already at full health.
- **Ammo** tops up every weapon's reserve and is left alone when all reserves are full.
- Pickups expire after 25 seconds and blink before disappearing.
- In Survival, enemies have a chance to drop pickups; additional pickups spawn around the map periodically.

## Settings

Open **Settings** from the main menu or pause menu:

- Mouse sensitivity
- Field of view
- Master volume
- Difficulty: Easy / Normal / Hard
- Show FPS
- Fullscreen

Settings are saved to `neon_arena_settings.json`. Invalid or out-of-range values are clamped when the game loads.

## Sound

All sound effects are synthesised in code into `_sfx_v1/` as WAV files. There are no downloaded audio assets. If audio loading fails, the game prints a warning and continues without sound.

## Project structure

```text
fps-shooter.py            # entire game: data, rendering, AI, HUD and menus
_sfx_v1/                  # generated WAV sound effects (created on first run)
neon_arena_settings.json  # generated settings file
README.md
```

## Extending the game

Content is defined in plain data tables near the top of `fps-shooter.py`:

| What | Where |
| --- | --- |
| New weapon | Add an entry to `WEAPONS` (stats plus box parts for the viewmodel). Slots, keys and HUD entries are generated automatically. |
| New enemy | Add an entry to `ENEMY_TYPES` with `attack` set to `melee`, `projectile` or `hitscan`. |
| New map | Write a `map_xxx(world)` function using `world.box()` / `world.glow()`, set `world.spawns`, then register it in `MAPS`. |
| New mode | Subclass `Mode`, implement `start`, `tick`, `on_kill` and `hud_text`, then add it to `MODES`. |
| New sound | Add a `(duration, function)` pair to `SYNTH`, then call `G.sfx('name')`. |

## Troubleshooting

**`ModuleNotFoundError: No module named 'ursina'`**  
Install the dependency with `python -m pip install --upgrade ursina`.

**No sound**  
Check your system audio output and the in-game master volume. If the audio backend cannot initialise, the game still runs silently.

**Settings or sounds seem broken**  
Delete `neon_arena_settings.json` and/or `_sfx_v1/` and relaunch. Both are regenerated automatically.

**Low frame rate**  
The game has no graphics-quality presets, so close other GPU-heavy applications. Fullscreen can be toggled in Settings.

## Notes

- This is an offline single-player game; bots are run locally.
- Movement and world collision use a lightweight AABB system, and bot navigation uses simple steering with basic obstacle avoidance.
- No external models, textures or audio files are required.

###### Made by wkg2673
