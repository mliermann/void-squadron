# Engine Effects, Projectiles, Missiles, and Bullets

This document summarizes the current rendering status of engine effects, projectiles, missiles, bullets, and related ship FX in **Void Squadron** following implementation of **Phases 1–5** of [`docs/ASSET_INTEGRATION_PLAN.md`](./ASSET_INTEGRATION_PLAN.md).

## 1. Status Overview

| System | Status | Current Implementation | Remaining Unused Assets |
| :--- | :--- | :--- | :--- |
| **Player engine hardware & thrust FX** | Implemented | All 4 `48×48` sprite sets (`base_engine`, `big_pulse_engine` on Stage 2+, `burst_engine` on speed boost, `supercharged_engine` during hyperjump warp) via `sprite_manifest.py` | Combined `*_spritesheet.png` sheets (duplicate `idle`/`powering` strips) |
| **Enemy engine FX** | Implemented | All 24 faction engine strips (`klaed/`, `nairan/`, `nautolan/`) drawn behind enemy hulls at `angle=180.0` with per-entity phase offsets | None |
| **Player projectiles & missiles** | Implemented (hybrid) | Animated `32×32` sprite strips (`auto_cannon_bullet`, `big_space_gun` at Tier 4, `rocket`, `zapper`) with `high_contrast_bullets` procedural fallback | None |
| **Enemy bullets, torpedoes & mines** | Implemented (hybrid) | Faction sprites for `torpedo`, `lance` (`ray`), boss `plasma` (`wave`), regular `plasma` (`big_bullet`), `star` (`spinning_bullet`), and `mine` (`bomb` layered inside procedural `MINE_BLAST_RADIUS` ring). Tiny bullet-hell `orb`/`dart`/`diamond` shots and `high_contrast_bullets` mode use crisp vector silhouettes | Faction `bullet`/`bolt` strips kept unused in hybrid mode for high-contrast density readability |
| **Player weapon mounts** | Implemented | All 4 `48×48` recoil/muzzle strips (`auto_cannon`, `zapper`, `rockets` when `missile_tier > 0`, and `big_space_gun` flash on `BOMB_USED`) | None |
| **Enemy weapon mounts** | Intentionally deferred | Projectiles spawn cleanly without mounted turret overlays to keep memory lean (up to `7680×128` dreadnought sheet) | 18 enemy weapon sheets across 3 factions |
| **Player shield overlays** | Implemented | `invincibility_shield` (respawn invuln), `round_shield` (Aegis Shield pickup), and `front_and_side_shield` (barrel roll), with procedural ring fallbacks | `front_shield` (loaded as fallback) |
| **Enemy shield overlays** | Deferred (Phase 6) | `ENEMY_SHIELD_SPECS` cataloged and PNG-validated (including `2268×63` Nautolan frigate shield), not yet drawn at runtime | 21 enemy shield sheets (`klaed/`, `nairan/`, `nautolan/`) |
| **Player damaged hulls** | Implemented | Remaining lives select `full_health` (`>=3`), `slight_damage` (`2`), `damaged` (`1`), and `very_damaged` (`0`/death fade); HUD life icons always use `full_health` | None |
| **Enemy destruction sequences** | Implemented | All 24 faction destruction strips played via bounded render-only `DeathAnim` list (max 40 active) beneath particle shockwave bursts | None |
| **Pickup icons** | Implemented | All 15 frames (`480×32` → `15 × 32×32`) animated in world space at `10 FPS` with per-pickup phase offsets; frame 0 retained for static HUD icons | None |

---

## 2. Sprite Manifest Architecture

All strip paths, frame dimensions, FPS values, and rotation rules live in the pure-Python, Arcade-free module `src/void_squadron/rendering/sprite_manifest.py`:

- **Deterministic & replay-safe:** `content/*.json` and `GameSimulation.state_hash()` are unchanged. Optional render metadata (`ProjectileEntity.source_faction` and `GameEvent.faction`) defaults to `""` and is excluded from state hashing.
- **Rotation convention:** Foozle Void Fleet ship and projectile sprites face straight up (`+Y`). Arcade 3 uses clockwise degrees, so `projectile_draw_angle_deg(vx, vy)` computes `90.0 - math.degrees(math.atan2(vy, vx)) + angle_offset_deg`.
- **Validated PNG layout:** `tests/unit/test_sprite_manifest.py` verifies every file exists and asserts `width == frame_w * frame_count` and `height == frame_h` directly from PNG IHDR headers.

---

## 3. Pixel-Verified Projectile Sheet Layouts

| Group | File | Sheet Size | Verified Frame Layout | Hybrid Usage |
| :--- | :--- | :--- | :--- | :--- |
| **Player** | `main_ship_weapon_-_projectile_-_auto_cannon_bullet.png` | `128×32` | 4 × `32×32` | `laser`, `pulse`, `spread` (Tier 1–3) |
| **Player** | `main_ship_weapon_-_projectile_-_big_space_gun.png` | `320×32` | 10 × `32×32` | `laser`, `spread` (Tier 4) |
| **Player** | `main_ship_weapon_-_projectile_-_rocket.png` | `96×32` | 3 × `32×32` | `missile` |
| **Player** | `main_ship_weapon_-_projectile_-_zapper.png` | `256×32` | 8 × `32×32` | `beam` |
| **Kla'ed** | `kla_ed_-_big_bullet.png` | `32×16` | 4 × `8×16` | Non-boss `plasma` |
| **Kla'ed** | `kla_ed_-_bullet.png` | `16×16` | 4 × `4×16` | Cataloged (tiny shots stay vector) |
| **Kla'ed** | `kla_ed_-_ray.png` | `72×38` | 4 × `18×38` | Kla'ed `lance` |
| **Kla'ed** | `kla_ed_-_torpedo.png` | `33×32` | 3 × `11×32` | Kla'ed `torpedo` |
| **Kla'ed** | `kla_ed_-_wave.png` | `384×64` | 6 × `64×64` | Boss/mini-boss `plasma` |
| **Nairan** | `nairan_-_bolt.png` | `45×9` | 5 × `9×9` | Cataloged (tiny shots stay vector) |
| **Nairan** | `nairan_-_ray.png` | `72×38` | 4 × `18×38` | Nairan `lance` |
| **Nairan** | `nairan_-_rocket.png` | `36×16` | 4 × `9×16` | Cataloged |
| **Nairan** | `nairan_-_torpedo.png` | `27×24` | 3 × `9×24` | Nairan `torpedo` |
| **Nautolan** | `nautolan_-_bomb.png` | `256×16` | 16 × `16×16` | `mine` (inside procedural danger ring) |
| **Nautolan** | `nautolan_-_bullet.png` | `72×12` | 8 × `9×12` | Cataloged (tiny shots stay vector) |
| **Nautolan** | `nautolan_-_ray.png` | `72×38` | 4 × `18×38` | Nautolan `lance` |
| **Nautolan** | `nautolan_-_rocket.png` | `96×32` | 6 × `16×32` | Nautolan `torpedo` |
| **Nautolan** | `nautolan_-_spinning_bullet.png` | `64×8` | 8 × `8×8` | `star` (`pixelated=False`) |
| **Nautolan** | `nautolan_-_wave.png` | `384×64` | 6 × `64×64` | Nautolan boss/mini-boss `plasma` |

---

## 4. Deferred / Future Work

- **Enemy shield overlays (Phase 6):** Draw `ENEMY_SHIELD_SPECS` (already validated in `sprite_manifest.py`) whenever `EnemyEntity.shielded` is `True`. Remember `nautolan_ship_-_frigate_-_shield.png` is `2268×63` (`36 × 63×63`).
- **Enemy weapon mount sheets:** Intentionally skipped in this rollout to keep VRAM and startup memory lean (the Kla'ed dreadnought weapon sheet alone is `7680×128` / 60 frames).
- **Manual visual check in Arcade window:** Run `uv run void-squadron` (and `--autoplay --difficulty veteran`) to inspect weapon mount wingtip layering, angled projectile rotation, mine danger ring clarity, and F3 hitbox alignment.
