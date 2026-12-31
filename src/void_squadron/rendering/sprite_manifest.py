"""Pure-Python manifest of sprite sheets and frame metadata (Arcade-free)."""

from __future__ import annotations

import math
import struct
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class SpriteStripSpec:
    """Horizontal sprite strip layout and playback defaults relative to assets/."""

    rel_path: str
    frame_w: int
    frame_h: int
    frame_count: int
    fps: float
    angle_offset_deg: float = 0.0
    loop: bool = True
    pixelated: bool = True


PICKUP_FRAME_SIZE: tuple[int, int] = (32, 32)
PICKUP_FRAME_COUNT: int = 15
PICKUP_FPS: float = 10.0

FACTIONS: tuple[str, ...] = ("klaed", "nairan", "nautolan")

SHIP_CLASSES: tuple[str, ...] = (
    "scout",
    "fighter",
    "bomber",
    "frigate",
    "support_ship",
    "torpedo_ship",
    "battlecruiser",
    "dreadnought",
)

# Archetype IDs in content/enemies.json mapped to shared faction ship classes.
ARCHETYPE_TO_SHIP_CLASS: dict[str, str] = {
    "scout": "scout",
    "swarm_drone": "scout",
    "interceptor": "fighter",
    "elite_ace": "fighter",
    "bomber": "bomber",
    "sniper": "frigate",
    "shield_carrier": "support_ship",
    "mine_layer": "torpedo_ship",
    "mini_boss": "battlecruiser",
    "stage_boss": "dreadnought",
}

LARGE_SHIP_CLASSES: frozenset[str] = frozenset({"battlecruiser", "dreadnought"})

# Player hull variants (48x48 single-frame PNGs).
PLAYER_HULL_PATHS: dict[str, str] = {
    "full_health": (
        "sprites/player/main_ship_main_ship_-_bases_pngs_"
        "main_ship_-_base_-_full_health.png"
    ),
    "slight_damage": (
        "sprites/player/main_ship_main_ship_-_bases_pngs_"
        "main_ship_-_base_-_slight_damage.png"
    ),
    "damaged": (
        "sprites/player/main_ship_main_ship_-_bases_pngs_"
        "main_ship_-_base_-_damaged.png"
    ),
    "very_damaged": (
        "sprites/player/main_ship_main_ship_-_bases_pngs_"
        "main_ship_-_base_-_very_damaged.png"
    ),
}

# Player engine hardware (48x48) + animated idle/powering strips.
PLAYER_ENGINE_BASE_PATHS: dict[str, str] = {
    eng: (
        "sprites/player/main_ship_main_ship_-_engines_pngs_"
        f"main_ship_-_engines_-_{eng}.png"
    )
    for eng in ("base_engine", "big_pulse_engine", "burst_engine", "supercharged_engine")
}

PLAYER_ENGINE_FX_SPECS: dict[tuple[str, str], SpriteStripSpec] = {
    ("base_engine", "idle"): SpriteStripSpec(
        "sprites/player/main_ship_main_ship_-_engine_effects_pngs_"
        "main_ship_-_engines_-_base_engine_-_idle.png",
        48, 48, 3, 7.5,
    ),
    ("base_engine", "powering"): SpriteStripSpec(
        "sprites/player/main_ship_main_ship_-_engine_effects_pngs_"
        "main_ship_-_engines_-_base_engine_-_powering.png",
        48, 48, 4, 13.0,
    ),
    ("big_pulse_engine", "idle"): SpriteStripSpec(
        "sprites/player/main_ship_main_ship_-_engine_effects_pngs_"
        "main_ship_-_engines_-_big_pulse_engine_-_idle.png",
        48, 48, 4, 8.0,
    ),
    ("big_pulse_engine", "powering"): SpriteStripSpec(
        "sprites/player/main_ship_main_ship_-_engine_effects_pngs_"
        "main_ship_-_engines_-_big_pulse_engine_-_powering.png",
        48, 48, 4, 13.5,
    ),
    ("burst_engine", "idle"): SpriteStripSpec(
        "sprites/player/main_ship_main_ship_-_engine_effects_pngs_"
        "main_ship_-_engines_-_burst_engine_-_idle.png",
        48, 48, 7, 9.0,
    ),
    ("burst_engine", "powering"): SpriteStripSpec(
        "sprites/player/main_ship_main_ship_-_engine_effects_pngs_"
        "main_ship_-_engines_-_burst_engine_-_powering.png",
        48, 48, 6, 14.0,
    ),
    ("supercharged_engine", "idle"): SpriteStripSpec(
        "sprites/player/main_ship_main_ship_-_engine_effects_pngs_"
        "main_ship_-_engines_-_supercharged_engine_-_idle.png",
        48, 48, 4, 10.0,
    ),
    ("supercharged_engine", "powering"): SpriteStripSpec(
        "sprites/player/main_ship_main_ship_-_engine_effects_pngs_"
        "main_ship_-_engines_-_supercharged_engine_-_powering.png",
        48, 48, 4, 18.0,
    ),
}

# Player shield strips (64x64 frames).
PLAYER_SHIELD_SPECS: dict[str, SpriteStripSpec] = {
    "invincibility_shield": SpriteStripSpec(
        "sprites/player/main_ship_main_ship_-_shields_pngs_"
        "main_ship_-_shields_-_invincibility_shield.png",
        64, 64, 10, 14.0,
    ),
    "round_shield": SpriteStripSpec(
        "sprites/player/main_ship_main_ship_-_shields_pngs_"
        "main_ship_-_shields_-_round_shield.png",
        64, 64, 12, 14.0,
    ),
    "front_shield": SpriteStripSpec(
        "sprites/player/main_ship_main_ship_-_shields_pngs_"
        "main_ship_-_shields_-_front_shield.png",
        64, 64, 10, 16.0,
    ),
    "front_and_side_shield": SpriteStripSpec(
        "sprites/player/main_ship_main_ship_-_shields_pngs_"
        "main_ship_-_shields_-_front_and_side_shield.png",
        64, 64, 6, 18.0,
    ),
}

# Player weapon mount recoil/muzzle strips (48x48 frames).
PLAYER_WEAPON_SPECS: dict[str, SpriteStripSpec] = {
    "auto_cannon": SpriteStripSpec(
        "sprites/player/main_ship_main_ship_-_weapons_pngs_"
        "main_ship_-_weapons_-_auto_cannon.png",
        48, 48, 7, 24.0, loop=False,
    ),
    "big_space_gun": SpriteStripSpec(
        "sprites/player/main_ship_main_ship_-_weapons_pngs_"
        "main_ship_-_weapons_-_big_space_gun.png",
        48, 48, 12, 24.0, loop=False,
    ),
    "rockets": SpriteStripSpec(
        "sprites/player/main_ship_main_ship_-_weapons_pngs_"
        "main_ship_-_weapons_-_rockets.png",
        48, 48, 17, 26.0, loop=False,
    ),
    "zapper": SpriteStripSpec(
        "sprites/player/main_ship_main_ship_-_weapons_pngs_"
        "main_ship_-_weapons_-_zapper.png",
        48, 48, 14, 24.0, loop=False,
    ),
}

# Player projectile strips (32x32 frames, nose facing +Y).
PLAYER_PROJECTILE_SPECS: dict[str, SpriteStripSpec] = {
    "auto_cannon_bullet": SpriteStripSpec(
        "sprites/player/main_ship_weapons_pngs_"
        "main_ship_weapon_-_projectile_-_auto_cannon_bullet.png",
        32, 32, 4, 16.0,
    ),
    "big_space_gun": SpriteStripSpec(
        "sprites/player/main_ship_weapons_pngs_"
        "main_ship_weapon_-_projectile_-_big_space_gun.png",
        32, 32, 10, 18.0,
    ),
    "rocket": SpriteStripSpec(
        "sprites/player/main_ship_weapons_pngs_"
        "main_ship_weapon_-_projectile_-_rocket.png",
        32, 32, 3, 16.0,
    ),
    "zapper": SpriteStripSpec(
        "sprites/player/main_ship_weapons_pngs_"
        "main_ship_weapon_-_projectile_-_zapper.png",
        32, 32, 8, 22.0,
    ),
}

# Enemy engine exhaust strips (all 24 sheets: 8 ship classes x 3 factions).
ENEMY_ENGINE_SPECS: dict[tuple[str, str], SpriteStripSpec] = {
    # Kla'ed
    ("battlecruiser", "klaed"): SpriteStripSpec(
        "sprites/klaed/kla_ed_engine_pngs_kla_ed_-_battlecruiser_-_engine.png", 128, 128, 12, 12.0,
    ),
    ("bomber", "klaed"): SpriteStripSpec(
        "sprites/klaed/kla_ed_engine_pngs_kla_ed_-_bomber_-_engine.png", 64, 64, 10, 12.0,
    ),
    ("dreadnought", "klaed"): SpriteStripSpec(
        "sprites/klaed/kla_ed_engine_pngs_kla_ed_-_dreadnought_-_engine.png", 128, 128, 12, 12.0,
    ),
    ("fighter", "klaed"): SpriteStripSpec(
        "sprites/klaed/kla_ed_engine_pngs_kla_ed_-_fighter_-_engine.png", 64, 64, 10, 13.0,
    ),
    ("frigate", "klaed"): SpriteStripSpec(
        "sprites/klaed/kla_ed_engine_pngs_kla_ed_-_frigate_-_engine.png", 64, 64, 12, 12.0,
    ),
    ("scout", "klaed"): SpriteStripSpec(
        "sprites/klaed/kla_ed_engine_pngs_kla_ed_-_scout_-_engine.png", 64, 64, 10, 13.0,
    ),
    ("support_ship", "klaed"): SpriteStripSpec(
        "sprites/klaed/kla_ed_engine_pngs_kla_ed_-_support_ship_-_engine.png", 64, 64, 10, 11.0,
    ),
    ("torpedo_ship", "klaed"): SpriteStripSpec(
        "sprites/klaed/kla_ed_engine_pngs_kla_ed_-_torpedo_ship_-_engine.png", 64, 64, 10, 12.0,
    ),
    # Nairan
    ("battlecruiser", "nairan"): SpriteStripSpec(
        "sprites/nairan/nairan_engine_effects_pngs_nairan_-_battlecruiser_-_engine.png",
        128, 128, 8, 11.0,
    ),
    ("bomber", "nairan"): SpriteStripSpec(
        "sprites/nairan/nairan_engine_effects_pngs_nairan_-_bomber_-_engine.png", 64, 64, 8, 11.0,
    ),
    ("dreadnought", "nairan"): SpriteStripSpec(
        "sprites/nairan/nairan_engine_effects_pngs_nairan_-_dreadnought_-_engine.png",
        128, 128, 8, 11.0,
    ),
    ("fighter", "nairan"): SpriteStripSpec(
        "sprites/nairan/nairan_engine_effects_pngs_nairan_-_fighter_-_engine.png", 64, 64, 8, 12.0,
    ),
    ("frigate", "nairan"): SpriteStripSpec(
        "sprites/nairan/nairan_engine_effects_pngs_nairan_-_frigate_-_engine.png", 64, 64, 8, 11.0,
    ),
    ("scout", "nairan"): SpriteStripSpec(
        "sprites/nairan/nairan_engine_effects_pngs_nairan_-_scout_-_engine.png", 64, 64, 8, 12.0,
    ),
    ("support_ship", "nairan"): SpriteStripSpec(
        "sprites/nairan/nairan_engine_effects_pngs_nairan_-_support_ship_-_engine.png",
        64, 64, 8, 10.0,
    ),
    ("torpedo_ship", "nairan"): SpriteStripSpec(
        "sprites/nairan/nairan_engine_effects_pngs_nairan_-_torpedo_ship_-_engine.png",
        64, 64, 8, 11.0,
    ),
    # Nautolan (uses "support" filename quirk)
    ("battlecruiser", "nautolan"): SpriteStripSpec(
        "sprites/nautolan/nautolan_engine_effects_pngs_"
        "nautolan_ship_-_battlecruiser_-_engine_effect.png",
        128, 128, 8, 11.0,
    ),
    ("bomber", "nautolan"): SpriteStripSpec(
        "sprites/nautolan/nautolan_engine_effects_pngs_"
        "nautolan_ship_-_bomber_-_engine_effect.png",
        64, 64, 8, 11.0,
    ),
    ("dreadnought", "nautolan"): SpriteStripSpec(
        "sprites/nautolan/nautolan_engine_effects_pngs_"
        "nautolan_ship_-_dreadnought_-_engine_effect.png",
        128, 128, 8, 11.0,
    ),
    ("fighter", "nautolan"): SpriteStripSpec(
        "sprites/nautolan/nautolan_engine_effects_pngs_"
        "nautolan_ship_-_fighter_-_engine_effect.png",
        64, 64, 8, 12.0,
    ),
    ("frigate", "nautolan"): SpriteStripSpec(
        "sprites/nautolan/nautolan_engine_effects_pngs_"
        "nautolan_ship_-_frigate_-_engine_effect.png",
        64, 64, 8, 11.0,
    ),
    ("scout", "nautolan"): SpriteStripSpec(
        "sprites/nautolan/nautolan_engine_effects_pngs_"
        "nautolan_ship_-_scout_-_engine_effect.png",
        64, 64, 8, 12.0,
    ),
    ("support_ship", "nautolan"): SpriteStripSpec(
        "sprites/nautolan/nautolan_engine_effects_pngs_"
        "nautolan_ship_-_support_-_engine_effect.png",
        64, 64, 8, 10.0,
    ),
    ("torpedo_ship", "nautolan"): SpriteStripSpec(
        "sprites/nautolan/nautolan_engine_effects_pngs_"
        "nautolan_ship_-_torpedo_ship_-_engine_effect.png",
        64, 64, 8, 11.0,
    ),
}

# Enemy destruction strips (all 24 sheets: 8 ship classes x 3 factions).
ENEMY_DESTRUCTION_SPECS: dict[tuple[str, str], SpriteStripSpec] = {
    # Kla'ed
    ("battlecruiser", "klaed"): SpriteStripSpec(
        "sprites/klaed/kla_ed_destruction_pngs_kla_ed_-_battlecruiser_-_destruction.png",
        128, 128, 14, 18.0, loop=False,
    ),
    ("bomber", "klaed"): SpriteStripSpec(
        "sprites/klaed/kla_ed_destruction_pngs_kla_ed_-_bomber_-_destruction.png",
        64, 64, 8, 18.0, loop=False,
    ),
    ("dreadnought", "klaed"): SpriteStripSpec(
        "sprites/klaed/kla_ed_destruction_pngs_kla_ed_-_dreadnought_-_destruction.png",
        128, 128, 12, 16.0, loop=False,
    ),
    ("fighter", "klaed"): SpriteStripSpec(
        "sprites/klaed/kla_ed_destruction_pngs_kla_ed_-_fighter_-_destruction.png",
        64, 64, 9, 20.0, loop=False,
    ),
    ("frigate", "klaed"): SpriteStripSpec(
        "sprites/klaed/kla_ed_destruction_pngs_kla_ed_-_frigate_-_destruction.png",
        64, 64, 9, 18.0, loop=False,
    ),
    ("scout", "klaed"): SpriteStripSpec(
        "sprites/klaed/kla_ed_destruction_pngs_kla_ed_-_scout_-_destruction.png",
        64, 64, 10, 20.0, loop=False,
    ),
    ("support_ship", "klaed"): SpriteStripSpec(
        "sprites/klaed/kla_ed_destruction_pngs_kla_ed_-_support_ship_-_destruction.png",
        64, 64, 10, 18.0, loop=False,
    ),
    ("torpedo_ship", "klaed"): SpriteStripSpec(
        "sprites/klaed/kla_ed_destruction_pngs_kla_ed_-_torpedo_ship_-_destruction.png",
        64, 64, 10, 18.0, loop=False,
    ),
    # Nairan
    ("battlecruiser", "nairan"): SpriteStripSpec(
        "sprites/nairan/nairan_destruction_pngs_nairan_-_battlecruiser_-_destruction.png",
        128, 128, 18, 20.0, loop=False,
    ),
    ("bomber", "nairan"): SpriteStripSpec(
        "sprites/nairan/nairan_destruction_pngs_nairan_-_bomber_-_destruction.png",
        64, 64, 16, 20.0, loop=False,
    ),
    ("dreadnought", "nairan"): SpriteStripSpec(
        "sprites/nairan/nairan_destruction_pngs_nairan_-_dreadnought_-_destruction.png",
        128, 128, 18, 18.0, loop=False,
    ),
    ("fighter", "nairan"): SpriteStripSpec(
        "sprites/nairan/nairan_destruction_pngs_nairan_-_fighter_-_destruction.png",
        64, 64, 18, 22.0, loop=False,
    ),
    ("frigate", "nairan"): SpriteStripSpec(
        "sprites/nairan/nairan_destruction_pngs_nairan_-_frigate_-_destruction.png",
        64, 64, 16, 20.0, loop=False,
    ),
    ("scout", "nairan"): SpriteStripSpec(
        "sprites/nairan/nairan_destruction_pngs_nairan_-_scout_-_destruction.png",
        64, 64, 16, 22.0, loop=False,
    ),
    ("support_ship", "nairan"): SpriteStripSpec(
        "sprites/nairan/nairan_destruction_pngs_nairan_-_support_ship_-_destruction.png",
        64, 64, 16, 20.0, loop=False,
    ),
    ("torpedo_ship", "nairan"): SpriteStripSpec(
        "sprites/nairan/nairan_destruction_pngs_nairan_-_torpedo_ship_-_destruction.png",
        64, 64, 16, 20.0, loop=False,
    ),
    # Nautolan
    ("battlecruiser", "nautolan"): SpriteStripSpec(
        "sprites/nautolan/nautolan_destruction_pngs_nautolan_ship_-_battlecruiser.png",
        128, 128, 13, 18.0, loop=False,
    ),
    ("bomber", "nautolan"): SpriteStripSpec(
        "sprites/nautolan/nautolan_destruction_pngs_nautolan_ship_-_bomber.png",
        64, 64, 10, 18.0, loop=False,
    ),
    ("dreadnought", "nautolan"): SpriteStripSpec(
        "sprites/nautolan/nautolan_destruction_pngs_nautolan_ship_-_dreadnought.png",
        128, 128, 12, 16.0, loop=False,
    ),
    ("fighter", "nautolan"): SpriteStripSpec(
        "sprites/nautolan/nautolan_destruction_pngs_nautolan_ship_-_fighter.png",
        64, 64, 9, 20.0, loop=False,
    ),
    ("frigate", "nautolan"): SpriteStripSpec(
        "sprites/nautolan/nautolan_destruction_pngs_nautolan_ship_-_frigate.png",
        64, 64, 9, 18.0, loop=False,
    ),
    ("scout", "nautolan"): SpriteStripSpec(
        "sprites/nautolan/nautolan_destruction_pngs_nautolan_ship_-_scout.png",
        64, 64, 9, 20.0, loop=False,
    ),
    ("support_ship", "nautolan"): SpriteStripSpec(
        "sprites/nautolan/nautolan_destruction_pngs_nautolan_ship_-_support.png",
        64, 64, 8, 18.0, loop=False,
    ),
    ("torpedo_ship", "nautolan"): SpriteStripSpec(
        "sprites/nautolan/nautolan_destruction_pngs_nautolan_ship_-_torpedo_ship.png",
        64, 64, 8, 18.0, loop=False,
    ),
}

# Enemy shield strips (cataloged for validation; Phase 6 integration is deferred).
# Note: All 3 factions omit support_ship/support; Nautolan frigate sheet is 2268x63 (36 x 63x63).
ENEMY_SHIELD_SPECS: dict[tuple[str, str], SpriteStripSpec] = {
    ("battlecruiser", "klaed"): SpriteStripSpec(
        "sprites/klaed/kla_ed_shield_pngs_kla_ed_-_battlecruiser_-_shield.png", 128, 128, 16, 14.0,
    ),
    ("bomber", "klaed"): SpriteStripSpec(
        "sprites/klaed/kla_ed_shield_pngs_kla_ed_-_bomber_-_shield.png", 64, 64, 6, 12.0,
    ),
    ("dreadnought", "klaed"): SpriteStripSpec(
        "sprites/klaed/kla_ed_shield_pngs_kla_ed_-_dreadnought_-_shield.png", 128, 128, 10, 12.0,
    ),
    ("fighter", "klaed"): SpriteStripSpec(
        "sprites/klaed/kla_ed_shield_pngs_kla_ed_-_fighter_-_shield.png", 64, 64, 10, 14.0,
    ),
    ("frigate", "klaed"): SpriteStripSpec(
        "sprites/klaed/kla_ed_shield_pngs_kla_ed_-_frigate_-_shield.png", 64, 64, 40, 18.0,
    ),
    ("scout", "klaed"): SpriteStripSpec(
        "sprites/klaed/kla_ed_shield_pngs_kla_ed_-_scout_-_shield.png", 64, 64, 14, 14.0,
    ),
    ("torpedo_ship", "klaed"): SpriteStripSpec(
        "sprites/klaed/kla_ed_shield_pngs_kla_ed_-_torpedo_ship_-_shield.png", 64, 64, 10, 14.0,
    ),
    ("battlecruiser", "nairan"): SpriteStripSpec(
        "sprites/nairan/nairan_shields_pngs_nairan_-_battlecruiser_-_shield.png", 128, 128, 8, 12.0,
    ),
    ("bomber", "nairan"): SpriteStripSpec(
        "sprites/nairan/nairan_shields_pngs_nairan_-_bomber_-_shield.png", 64, 64, 10, 12.0,
    ),
    ("dreadnought", "nairan"): SpriteStripSpec(
        "sprites/nairan/nairan_shields_pngs_nairan_-_dreadnought_-_shield.png", 128, 128, 8, 12.0,
    ),
    ("fighter", "nairan"): SpriteStripSpec(
        "sprites/nairan/nairan_shields_pngs_nairan_-_fighter_-_shield.png", 64, 64, 20, 16.0,
    ),
    ("frigate", "nairan"): SpriteStripSpec(
        "sprites/nairan/nairan_shields_pngs_nairan_-_frigate_-_shield.png", 64, 64, 8, 12.0,
    ),
    ("scout", "nairan"): SpriteStripSpec(
        "sprites/nairan/nairan_shields_pngs_nairan_-_scout_-_shield.png", 64, 64, 18, 14.0,
    ),
    ("torpedo_ship", "nairan"): SpriteStripSpec(
        "sprites/nairan/nairan_shields_pngs_nairan_-_torpedo_ship_-_shield.png", 64, 64, 8, 12.0,
    ),
    ("battlecruiser", "nautolan"): SpriteStripSpec(
        "sprites/nautolan/nautolan_shields_pngs_nautolan_ship_-_battlecruiser_-_shield.png",
        128, 128, 11, 12.0,
    ),
    ("bomber", "nautolan"): SpriteStripSpec(
        "sprites/nautolan/nautolan_shields_pngs_nautolan_ship_-_bomber_-_shield.png",
        64, 64, 10, 12.0,
    ),
    ("dreadnought", "nautolan"): SpriteStripSpec(
        "sprites/nautolan/nautolan_shields_pngs_nautolan_ship_-_dreadnought_-_shield.png",
        128, 128, 20, 14.0,
    ),
    ("fighter", "nautolan"): SpriteStripSpec(
        "sprites/nautolan/nautolan_shields_pngs_nautolan_ship_-_fighter_-_shield.png",
        64, 64, 10, 14.0,
    ),
    ("frigate", "nautolan"): SpriteStripSpec(
        "sprites/nautolan/nautolan_shields_pngs_nautolan_ship_-_frigate_-_shield.png",
        63, 63, 36, 16.0,
    ),
    ("scout", "nautolan"): SpriteStripSpec(
        "sprites/nautolan/nautolan_shields_pngs_nautolan_ship_-_scout_-_shield.png",
        64, 64, 13, 14.0,
    ),
    ("torpedo_ship", "nautolan"): SpriteStripSpec(
        "sprites/nautolan/nautolan_shields_pngs_nautolan_ship_-_torpedo_ship_-_shield.png",
        64, 64, 8, 12.0,
    ),
}

# Enemy weapon mount strips (18 sheets; intentionally deferred in main game, lazy-loaded in viewer).
ENEMY_WEAPON_SPECS: dict[tuple[str, str], SpriteStripSpec] = {
    # Kla'ed
    ("battlecruiser", "klaed"): SpriteStripSpec(
        "sprites/klaed/kla_ed_weapons_pngs_kla_ed_-_battlecruiser_-_weapons.png",
        128, 128, 30, 18.0,
    ),
    ("dreadnought", "klaed"): SpriteStripSpec(
        "sprites/klaed/kla_ed_weapons_pngs_kla_ed_-_dreadnought_-_weapons.png",
        128, 128, 60, 20.0,
    ),
    ("fighter", "klaed"): SpriteStripSpec(
        "sprites/klaed/kla_ed_weapons_pngs_kla_ed_-_fighter_-_weapons.png",
        64, 64, 6, 14.0,
    ),
    ("frigate", "klaed"): SpriteStripSpec(
        "sprites/klaed/kla_ed_weapons_pngs_kla_ed_-_frigate_-_weapons.png",
        64, 64, 6, 14.0,
    ),
    ("scout", "klaed"): SpriteStripSpec(
        "sprites/klaed/kla_ed_weapons_pngs_kla_ed_-_scout_-_weapons.png",
        64, 64, 6, 14.0,
    ),
    ("torpedo_ship", "klaed"): SpriteStripSpec(
        "sprites/klaed/kla_ed_weapons_pngs_kla_ed_-_torpedo_ship_-_weapons.png",
        64, 64, 16, 16.0,
    ),
    # Nairan
    ("battlecruiser", "nairan"): SpriteStripSpec(
        "sprites/nairan/nairan_weapons_pngs_nairan_-_battlecruiser_-_weapons.png",
        128, 128, 9, 14.0,
    ),
    ("dreadnought", "nairan"): SpriteStripSpec(
        "sprites/nairan/nairan_weapons_pngs_nairan_-_dreadnought_-_weapons.png",
        128, 128, 34, 18.0,
    ),
    ("fighter", "nairan"): SpriteStripSpec(
        "sprites/nairan/nairan_weapons_pngs_nairan_-_fighter_-_weapons.png",
        64, 64, 28, 18.0,
    ),
    ("frigate", "nairan"): SpriteStripSpec(
        "sprites/nairan/nairan_weapons_pngs_nairan_-_frigate_-_weapons.png",
        64, 64, 5, 12.0,
    ),
    ("scout", "nairan"): SpriteStripSpec(
        "sprites/nairan/nairan_weapons_pngs_nairan_-_scout_-_weapons.png",
        64, 64, 6, 14.0,
    ),
    ("torpedo_ship", "nairan"): SpriteStripSpec(
        "sprites/nairan/nairan_weapons_pngs_nairan_-_torpedo_ship_-_weapons.png",
        64, 64, 12, 16.0,
    ),
    # Nautolan
    ("battlecruiser", "nautolan"): SpriteStripSpec(
        "sprites/nautolan/nautolan_weapons_pngs_nautolan_ship_-_battlecruiser_-_weapons.png",
        128, 128, 9, 14.0,
    ),
    ("dreadnought", "nautolan"): SpriteStripSpec(
        "sprites/nautolan/nautolan_weapons_pngs_nautolan_ship_-_dreadnought_-_weapons.png",
        128, 128, 35, 18.0,
    ),
    ("fighter", "nautolan"): SpriteStripSpec(
        "sprites/nautolan/nautolan_weapons_pngs_nautolan_ship_-_fighter_-_weapons.png",
        64, 64, 9, 14.0,
    ),
    ("frigate", "nautolan"): SpriteStripSpec(
        "sprites/nautolan/nautolan_weapons_pngs_nautolan_ship_-_frigate_-_weapons.png",
        64, 64, 9, 14.0,
    ),
    ("scout", "nautolan"): SpriteStripSpec(
        "sprites/nautolan/nautolan_weapons_pngs_nautolan_ship_-_scout_-_weapons.png",
        64, 64, 7, 14.0,
    ),
    ("torpedo_ship", "nautolan"): SpriteStripSpec(
        "sprites/nautolan/nautolan_weapons_pngs_nautolan_ship_-_torpedo_ship_-_weapons.png",
        64, 64, 16, 16.0,
    ),
}

# Enemy projectile strips (15 sheets across 3 factions; noses oriented toward +Y).
ENEMY_PROJECTILE_SPECS: dict[tuple[str, str], SpriteStripSpec] = {
    # Kla'ed
    ("klaed", "big_bullet"): SpriteStripSpec(
        "sprites/klaed/kla_ed_projectiles_pngs_kla_ed_-_big_bullet.png", 8, 16, 4, 14.0,
    ),
    ("klaed", "bullet"): SpriteStripSpec(
        "sprites/klaed/kla_ed_projectiles_pngs_kla_ed_-_bullet.png", 4, 16, 4, 14.0,
    ),
    ("klaed", "ray"): SpriteStripSpec(
        "sprites/klaed/kla_ed_projectiles_pngs_kla_ed_-_ray.png", 18, 38, 4, 16.0,
    ),
    ("klaed", "torpedo"): SpriteStripSpec(
        "sprites/klaed/kla_ed_projectiles_pngs_kla_ed_-_torpedo.png", 11, 32, 3, 12.0,
    ),
    ("klaed", "wave"): SpriteStripSpec(
        "sprites/klaed/kla_ed_projectiles_pngs_kla_ed_-_wave.png", 64, 64, 6, 14.0,
    ),
    # Nairan
    ("nairan", "bolt"): SpriteStripSpec(
        "sprites/nairan/nairan_weapon_effects_-_projectiles_pngs_nairan_-_bolt.png", 9, 9, 5, 16.0,
    ),
    ("nairan", "ray"): SpriteStripSpec(
        "sprites/nairan/nairan_weapon_effects_-_projectiles_pngs_nairan_-_ray.png", 18, 38, 4, 16.0,
    ),
    ("nairan", "rocket"): SpriteStripSpec(
        "sprites/nairan/nairan_weapon_effects_-_projectiles_pngs_nairan_-_rocket.png",
        9, 16, 4, 14.0,
    ),
    ("nairan", "torpedo"): SpriteStripSpec(
        "sprites/nairan/nairan_weapon_effects_-_projectiles_pngs_nairan_-_torpedo.png",
        9, 24, 3, 12.0,
    ),
    # Nautolan
    ("nautolan", "bomb"): SpriteStripSpec(
        "sprites/nautolan/nautolan_weapon_effects_-_projectiles_pngs_nautolan_-_bomb.png",
        16, 16, 16, 12.0,
    ),
    ("nautolan", "bullet"): SpriteStripSpec(
        "sprites/nautolan/nautolan_weapon_effects_-_projectiles_pngs_nautolan_-_bullet.png",
        9, 12, 8, 16.0,
    ),
    ("nautolan", "ray"): SpriteStripSpec(
        "sprites/nautolan/nautolan_weapon_effects_-_projectiles_pngs_nautolan_-_ray.png",
        18, 38, 4, 16.0,
    ),
    ("nautolan", "rocket"): SpriteStripSpec(
        "sprites/nautolan/nautolan_weapon_effects_-_projectiles_pngs_nautolan_-_rocket.png",
        16, 32, 6, 14.0,
    ),
    ("nautolan", "spinning_bullet"): SpriteStripSpec(
        "sprites/nautolan/nautolan_weapon_effects_-_projectiles_pngs_"
        "nautolan_-_spinning_bullet.png",
        8, 8, 8, 18.0, pixelated=False,
    ),
    ("nautolan", "wave"): SpriteStripSpec(
        "sprites/nautolan/nautolan_weapon_effects_-_projectiles_pngs_nautolan_-_wave.png",
        64, 64, 6, 14.0,
    ),
}

# Hybrid projectile draw sizing multipliers (derived from gameplay radius, never raw canvas).
PROJECTILE_SPRITE_DRAW_DIMS: dict[str, tuple[float, float]] = {
    "player:auto_cannon_bullet": (18.0, 22.0),
    "player:big_space_gun": (24.0, 24.0),
    "player:rocket": (22.0, 22.0),
    "player:zapper": (20.0, 34.0),
    "enemy:klaed:torpedo": (10.0, 22.0),
    "enemy:nairan:torpedo": (10.0, 20.0),
    "enemy:nairan:rocket": (10.0, 18.0),
    "enemy:nautolan:rocket": (12.0, 22.0),
    "enemy:klaed:ray": (12.0, 28.0),
    "enemy:nairan:ray": (12.0, 28.0),
    "enemy:nautolan:ray": (12.0, 28.0),
    "enemy:klaed:wave": (24.0, 24.0),
    "enemy:nautolan:wave": (24.0, 24.0),
    "enemy:klaed:big_bullet": (10.0, 16.0),
    "enemy:nautolan:bomb": (22.0, 22.0),
    "enemy:nautolan:spinning_bullet": (11.0, 11.0),
}


def read_png_dimensions(path: Path) -> tuple[int, int]:
    """Read (width, height) directly from a PNG file's IHDR header."""
    with path.open("rb") as fh:
        header = fh.read(24)
    if len(header) < 24 or header[:8] != b"\x89PNG\r\n\x1a\n" or header[12:16] != b"IHDR":
        raise ValueError(f"Not a valid PNG file: {path}")
    width, height = struct.unpack(">II", header[16:24])
    return int(width), int(height)


def ship_class_for_archetype(archetype_id: str) -> str | None:
    return ARCHETYPE_TO_SHIP_CLASS.get(archetype_id)


def resolve_enemy_engine(archetype_id: str, faction: str) -> SpriteStripSpec | None:
    cls = ship_class_for_archetype(archetype_id)
    if cls is None:
        return None
    return ENEMY_ENGINE_SPECS.get((cls, faction))


def resolve_enemy_destruction(archetype_id: str, faction: str) -> SpriteStripSpec | None:
    cls = ship_class_for_archetype(archetype_id)
    if cls is None:
        return None
    return ENEMY_DESTRUCTION_SPECS.get((cls, faction))


def resolve_enemy_shield(archetype_id: str, faction: str) -> SpriteStripSpec | None:
    cls = ship_class_for_archetype(archetype_id)
    if cls is None:
        return None
    return ENEMY_SHIELD_SPECS.get((cls, faction))


def resolve_player_hull_key(lives: int) -> str:
    """Map remaining player lives directly to the matching hull damage state."""
    if lives >= 3:
        return "full_health"
    if lives == 2:
        return "slight_damage"
    if lives == 1:
        return "damaged"
    return "very_damaged"


def resolve_player_weapon_key(primary_weapon: str) -> str:
    if primary_weapon == "piercing_beam":
        return "zapper"
    return "auto_cannon"


def resolve_projectile_sprite_key(
    kind: str,
    from_player: bool,
    source_faction: str = "",
    source_archetype: str = "",
    primary_tier: int = 1,
) -> str | None:
    """Return a manifest projectile texture key for hybrid mode, or None for vector fallback."""
    if from_player:
        if kind == "missile":
            return "player:rocket"
        if kind == "beam":
            return "player:zapper"
        if kind in ("laser", "spread") and primary_tier >= 4:
            return "player:big_space_gun"
        if kind in ("laser", "pulse", "spread"):
            return "player:auto_cannon_bullet"
        return None

    faction = source_faction if source_faction in FACTIONS else ""
    if kind == "mine":
        return "enemy:nautolan:bomb"
    if kind == "star":
        return "enemy:nautolan:spinning_bullet"
    if kind == "torpedo":
        if faction == "nautolan":
            return "enemy:nautolan:rocket"
        if faction == "nairan":
            return "enemy:nairan:torpedo"
        if faction == "klaed":
            return "enemy:klaed:torpedo"
        return "enemy:klaed:torpedo"
    if kind == "lance":
        target_faction = faction or "klaed"
        return f"enemy:{target_faction}:ray"
    if kind == "plasma":
        if source_archetype in ("stage_boss", "mini_boss"):
            wave_faction = "nautolan" if faction == "nautolan" else "klaed"
            return f"enemy:{wave_faction}:wave"
        return "enemy:klaed:big_bullet"
    # Tiny bullet-hell orbs/darts/diamonds remain crisp procedural shapes in hybrid mode.
    return None


def projectile_draw_angle_deg(vx: float, vy: float, angle_offset_deg: float = 0.0) -> float:
    """Convert velocity vector to Arcade clockwise degrees for +Y-facing sprites."""
    return 90.0 - math.degrees(math.atan2(vy, vx)) + angle_offset_deg


def all_manifest_specs() -> list[SpriteStripSpec]:
    """Return every SpriteStripSpec declared across player and enemy groups."""
    specs: list[SpriteStripSpec] = []
    specs.extend(PLAYER_ENGINE_FX_SPECS.values())
    specs.extend(PLAYER_SHIELD_SPECS.values())
    specs.extend(PLAYER_WEAPON_SPECS.values())
    specs.extend(PLAYER_PROJECTILE_SPECS.values())
    specs.extend(ENEMY_ENGINE_SPECS.values())
    specs.extend(ENEMY_DESTRUCTION_SPECS.values())
    specs.extend(ENEMY_SHIELD_SPECS.values())
    specs.extend(ENEMY_WEAPON_SPECS.values())
    specs.extend(ENEMY_PROJECTILE_SPECS.values())
    return specs
