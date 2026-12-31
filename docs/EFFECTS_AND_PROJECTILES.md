# Engine Effects, Projectiles, Missiles, and Bullets

This document summarizes the current rendering status of engine effects, projectiles, missiles, bullets, and related ship FX in **Void Squadron**: what is implemented today, whether each effect uses sprite assets or procedural vector drawing, and what can be built with the unused sprite sheets already stored under `src/void_squadron/assets/sprites/`.

## 1. Status Overview

| System | Status | Current Implementation | Unused Assets Available |
| :--- | :--- | :--- | :--- |
| **Player engine hardware & thrust FX** | Implemented | Animated `48×48` sprite sheets (`base_engine`, `burst_engine`, `supercharged_engine`) aligned behind the player hull | `big_pulse_engine` (hardware + idle/powering strips), combined `*_spritesheet.png` sheets |
| **Enemy engine FX** | Not implemented | None (base enemy hull sprites are drawn alone) | 24 animated engine sheets across `klaed/`, `nairan/`, and `nautolan/` |
| **Player projectiles & missiles** | Implemented (procedural) | Vector polygons, triangles, and circles in `VoidSquadronWindow._draw_projectile` | 4 animated player projectile strips (`auto_cannon_bullet`, `big_space_gun`, `rocket`, `zapper`) |
| **Enemy bullets, torpedoes & mines** | Implemented (procedural) | Vector silhouettes, rotating crosses, pulsing mines, and plasma orbs in `_draw_projectile` | 15 enemy projectile sheets across `klaed/`, `nairan/`, and `nautolan/` |
| **Player & enemy weapon mounts** | Not implemented | Projectiles spawn from ship coordinates without animated muzzle/turret sprites | 4 player weapon sheets + 18 enemy weapon sheets |
| **Shield overlays** | Implemented (procedural) | Single emerald outline circle around player (`p.shield_timer > 0.0`) | 4 player shield strips + 21 enemy shield strips |
| **Ship damage & destruction** | Implemented (procedural) | Particle bursts and expanding shockwave rings (`_spawn_explosion`) | 3 damaged player hulls + 24 enemy destruction strips |
| **Pickup icons** | Partially implemented | Frame 0 (`32×32`) cropped from `480×32` horizontal strips | Remaining 14 animated frames per pickup icon (15 frames total) |

---

## 2. Engine Effects

### 2.1 Player Engine Effects (Implemented — Sprite Assets)

In `src/void_squadron/app/window.py`, `VoidSquadronWindow._load_textures()` loads the player engine hardware sprites (`48×48`) and slices the matching horizontal `idle` and `powering` thrust strips (`48×48` per frame). Because every engine frame shares the exact `48×48` canvas of the player base hull, drawing them centered at `(px, py, 48 * scale, 48 * scale)` right before the hull aligns pixel-perfectly.

State selection in `VoidSquadronWindow._draw_world()`:

| Condition | Engine Hardware | Strip State | Playback Rate |
| :--- | :--- | :--- | :--- |
| `STAGE_CLEAR` hyperjump warp (`warp_factor > 1.25`) | `supercharged_engine` | `powering` (4 frames) | 18.0 FPS |
| Active speed boost pickup (`p.speed_timer > 0.0`) & moving | `burst_engine` | `powering` (6 frames) | 14.0 FPS |
| Active speed boost pickup & stationary | `burst_engine` | `idle` (7 frames) | 9.0 FPS |
| Normal flight & moving (`hypot(p.vx, p.vy) > 12.0`) | `base_engine` | `powering` (4 frames) | 13.0 FPS |
| Normal flight & stationary | `base_engine` | `idle` (3 frames) | 7.5 FPS |

All player engine files under `src/void_squadron/assets/sprites/player/`:

| Variant | Hardware PNG | Idle Strip | Powering Strip | Combined Sheet (unused) |
| :--- | :--- | :--- | :--- | :--- |
| `base_engine` | `48×48` | `144×48` (3× `48×48`) | `192×48` (4× `48×48`) | `192×96` |
| `big_pulse_engine` | `48×48` | `192×48` (4× `48×48`) | `192×48` (4× `48×48`) | `192×96` |
| `burst_engine` | `48×48` | `336×48` (7× `48×48`) | `288×48` (6× `48×48`) | `336×96` |
| `supercharged_engine` | `48×48` | `192×48` (4× `48×48`) | `192×48` (4× `48×48`) | `192×96` |

*(Filenames follow `main_ship_main_ship_-_engines_pngs_main_ship_-_engines_-_<variant>.png` and `main_ship_main_ship_-_engine_effects_pngs_main_ship_-_engines_-_<variant>_-_<state>.png`.)*

### 2.2 Enemy Engine Effects (Not Implemented — Assets Ready)

Enemy ships are drawn using only their base hull texture rotated `180°` so they face downward. Every faction already includes dedicated animated engine strips matched to its base hull dimensions (`64×64` for standard craft, `128×128` for battlecruisers and dreadnoughts):

| Faction | Directory | Standard Ships (`64×64` frames) | Capital Ships (`128×128` frames) |
| :--- | :--- | :--- | :--- |
| **Kla'ed** | `sprites/klaed/` | `bomber`, `fighter`, `scout`, `support_ship`, `torpedo_ship`: `640×64` (10f); `frigate`: `768×64` (12f) | `battlecruiser`, `dreadnought`: `1536×128` (12f) |
| **Nairan** | `sprites/nairan/` | `bomber`, `fighter`, `frigate`, `scout`, `support_ship`, `torpedo_ship`: `512×64` (8f) | `battlecruiser`, `dreadnought`: `1024×128` (8f) |
| **Nautolan** | `sprites/nautolan/` | `bomber`, `fighter`, `frigate`, `scout`, `support`, `torpedo_ship`: `512×64` (8f) | `battlecruiser`, `dreadnought`: `1024×128` (8f) |

Because each frame matches its hull canvas size, rendering them with the same `(ex, ey, w, h)` and `angle=180.0` behind the base hull will attach thrust flames cleanly with no manual offset tables.

---

## 3. Projectiles, Missiles, and Bullets (100% Procedural Today)

**Zero projectile sprites are loaded or drawn today.** Every player and enemy shot is rendered procedurally in `VoidSquadronWindow._draw_projectile()` (`src/void_squadron/app/window.py`), rotated along `math.atan2(b.vy, b.vx)` and tinted with `b.color` (plus a bright core for readability against dark space).

| `ProjectileEntity.kind` | Used By | Procedural Visual | Sprite Alternative Available |
| :--- | :--- | :--- | :--- |
| `laser` | Player (`primary_laser`) | Elongated diamond (`15×4` logical) with white core | Player `auto_cannon_bullet` (`128×32`) |
| `pulse` | Player (`rapid_pulse`) | Narrow elongated bolt (`11×3`) with white core | Player `auto_cannon_bullet` (`128×32`) |
| `spread` | Player (`spread_shot`) | Wide diamond bolt (`10×5.6`) with white core | Player `auto_cannon_bullet` or `big_space_gun` |
| `beam` | Player (`piercing_beam`) | Long scaled lance (`26×(6+)`), grows with `b.radius` | Player `zapper` (`256×32`) |
| `missile` | Player (`homing_missiles`) | Triangle warhead + white nose glint + amber exhaust dot | Player `rocket` (`96×32`) |
| `lance` | Enemy | Long elongated bolt (`21×4.4`) with white core | Faction `ray` (`72×38`) |
| `dart` | Enemy | Medium narrow bolt (`12×4.2`) with white core | Faction `bullet` / `bolt` |
| `diamond` | Enemy | Wide diamond (`9.6×6.4`) with white core | Kla'ed `big_bullet` (`32×16`) / Nautolan `bullet` |
| `torpedo` | Enemy | Heavy bolt (`14.4×6.2`) with amber core | Faction `torpedo` / Nairan `rocket` |
| `star` | Enemy | Rotating 4-point cross (`r=4.6`) + white core | Nautolan `spinning_bullet` (`64×8`) |
| `mine` | Enemy | Spiked circle, pulsing core, blast-radius telegraph ring during `priming`, alpha fade during `fading` | Nautolan `bomb` (`256×16`) (could pair with procedural danger ring) |
| `plasma` | Enemy | Filled circle + white outline + bright core | Faction `wave` (`384×64`) or `big_bullet` (`32×16`) |
| *(default / orb)* | Enemy | Dark outline ring + colored circle + white core | Faction `bullet` / `bolt` |

### Why Procedural Drawing Is Still Useful

Procedural rendering gives crisp arbitrary-angle rotation without pixel aliasing, dynamic scaling with `b.radius`, exact high-contrast readability against busy backgrounds, and explicit gameplay telegraphing (e.g. the mine's pulsing `MINE_BLAST_RADIUS` ring). Any migration to sprites should keep procedural rings/outlines where they carry collision or danger information.

---

## 4. Available Unused Sprite Assets

### 4.1 Projectile & Missile Strips

| Group | File | Sheet Size | Likely Frame Layout |
| :--- | :--- | :--- | :--- |
| **Player** | `main_ship_weapons_pngs_main_ship_weapon_-_projectile_-_auto_cannon_bullet.png` | `128×32` | 4 × `32×32` |
| **Player** | `main_ship_weapons_pngs_main_ship_weapon_-_projectile_-_big_space_gun.png` | `320×32` | 10 × `32×32` |
| **Player** | `main_ship_weapons_pngs_main_ship_weapon_-_projectile_-_rocket.png` | `96×32` | 3 × `32×32` |
| **Player** | `main_ship_weapons_pngs_main_ship_weapon_-_projectile_-_zapper.png` | `256×32` | 8 × `32×32` |
| **Kla'ed** | `kla_ed_projectiles_pngs_kla_ed_-_big_bullet.png` | `32×16` | 2 × `16×16` |
| **Kla'ed** | `kla_ed_projectiles_pngs_kla_ed_-_bullet.png` | `16×16` | 1 × `16×16` (or 4× `4×16`) |
| **Kla'ed** | `kla_ed_projectiles_pngs_kla_ed_-_ray.png` | `72×38` | 4 × `18×38` |
| **Kla'ed** | `kla_ed_projectiles_pngs_kla_ed_-_torpedo.png` | `33×32` | 3 × `11×32` |
| **Kla'ed** | `kla_ed_projectiles_pngs_kla_ed_-_wave.png` | `384×64` | 6 × `64×64` |
| **Nairan** | `nairan_weapon_effects_-_projectiles_pngs_nairan_-_bolt.png` | `45×9` | 5 × `9×9` |
| **Nairan** | `nairan_weapon_effects_-_projectiles_pngs_nairan_-_ray.png` | `72×38` | 4 × `18×38` |
| **Nairan** | `nairan_weapon_effects_-_projectiles_pngs_nairan_-_rocket.png` | `36×16` | 4 × `9×16` |
| **Nairan** | `nairan_weapon_effects_-_projectiles_pngs_nairan_-_torpedo.png` | `27×24` | 3 × `9×24` |
| **Nautolan** | `nautolan_weapon_effects_-_projectiles_pngs_nautolan_-_bomb.png` | `256×16` | 16 × `16×16` |
| **Nautolan** | `nautolan_weapon_effects_-_projectiles_pngs_nautolan_-_bullet.png` | `72×12` | 6 × `12×12` |
| **Nautolan** | `nautolan_weapon_effects_-_projectiles_pngs_nautolan_-_ray.png` | `72×38` | 4 × `18×38` |
| **Nautolan** | `nautolan_weapon_effects_-_projectiles_pngs_nautolan_-_rocket.png` | `96×32` | 3 × `32×32` |
| **Nautolan** | `nautolan_weapon_effects_-_projectiles_pngs_nautolan_-_spinning_bullet.png` | `64×8` | 8 × `8×8` |
| **Nautolan** | `nautolan_weapon_effects_-_projectiles_pngs_nautolan_-_wave.png` | `384×64` | 6 × `64×64` |

### 4.2 Related Unused Ship FX Sheets

- **Player damaged hulls (`48×48`):** `slight_damage`, `damaged`, `very_damaged` — can reflect remaining lives or post-hit damage state.
- **Player weapon mounts (`48×48` frames):** `auto_cannon` (`336×48`, 7f), `big_space_gun` (`576×48`, 12f), `rockets` (`816×48`, 17f), `zapper` (`672×48`, 14f) — animate recoil/muzzle flash aligned to the ship hull.
- **Player shields (`64×64` frames):** `front_and_side_shield` (`384×64`, 6f), `front_shield` (`640×64`, 10f), `invincibility_shield` (`640×64`, 10f), `round_shield` (`768×64`, 12f) — replace the current procedural outline circle during active shield or respawn invulnerability.
- **Enemy weapons, shields, and destruction sheets:** Present across all three factions (`klaed/`, `nairan/`, `nautolan/`) in matching `64×64` / `128×128` frames (except Nautolan frigate shield at `2268×63`, which needs a `63×63` slice).

---

## 5. What Can Be Implemented Next

1. **Enemy engine exhaust strips (lowest effort, highest visual payoff):** Load the 24 faction engine strips in `_load_textures()` using the same `64×64` / `128×128` frame rule as base hulls, draw behind each enemy at `angle=180.0`.
2. **Player rocket & zapper projectile sprites:** Swap `missile` to animated `rocket` (`96×32`, 3f) and `beam` to `zapper` (`256×32`, 8f) rotated by `math.degrees(angle) - 90.0` (verify sprite facing axis first). Optionally keep a crisp bright core for contrast.
3. **Player shield animation:** Replace the flat emerald circle with `round_shield` (`768×64`, 12f) for Aegis Shield and `invincibility_shield` (`640×64`, 10f) during respawn/roll invulnerability.
4. **Faction-specific heavy projectiles:** Use `torpedo`, `bomb` (layered inside the existing procedural blast-radius danger ring), `wave`, and `spinning_bullet` for mini-boss and boss patterns to differentiate factions visually.
5. **Weapon mount overlays & recoil:** Draw the player's equipped weapon strip (`auto_cannon`, `rockets`, `zapper`, `big_space_gun` on bomb cast) aligned at `48×48`, advancing frames on `EventKind.PLAYER_SHOT`.
6. **Animated pickup icons & destruction sequences:** Animate all 15 frames of the `480×32` pickup strips and trigger faction destruction strips alongside particle shockwaves on `EventKind.ENEMY_DESTROYED`.
7. **Fourth player engine (`big_pulse_engine`):** Wire `big_pulse_engine` as an intermediate thruster tier (e.g., upgraded permanent thruster or `stage_index >= 2` progression).
