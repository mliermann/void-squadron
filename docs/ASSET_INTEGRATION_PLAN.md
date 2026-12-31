# Asset Integration Implementation Plan

This document proposes an implementation plan to integrate the unused sprite assets cataloged in [`docs/EFFECTS_AND_PROJECTILES.md`](./EFFECTS_AND_PROJECTILES.md) across `src/void_squadron/assets/sprites/`. It covers the proposed architecture, exact asset mappings and caveats, potential drawbacks and mitigations, testing strategy, and a phased step-by-step rollout for review before code changes are made.

---

## 1. Current Baseline & Remaining Scope

Since `docs/EFFECTS_AND_PROJECTILES.md` was written, the player respawn update integrated one previously unused sheet:

- **Now integrated:** `main_ship_main_ship_-_shields_pngs_main_ship_-_shields_-_invincibility_shield.png` (`640×64`, 10 × `64×64`) renders during active respawn invulnerability (`p.invuln_timer > 0.0`).
- **Already integrated:** Player ship base (`full_health`), 3 of 4 player engine hardware/effect sets (`base_engine`, `burst_engine`, `supercharged_engine`), enemy base hulls (all 3 factions), asteroid base prop, and pickup icon frame 0.

Remaining unused assets targeted by this plan:

| Asset Group | Count | Location |
| :--- | :--- | :--- |
| Enemy engine effect strips | 24 sheets | `klaed/`, `nairan/`, `nautolan/` |
| Player & enemy projectile strips | 19 sheets | `player/` (4), `klaed/` (5), `nairan/` (4), `nautolan/` (6) |
| Player weapon mount strips | 4 sheets | `player/` |
| Player damaged hull variants | 3 PNGs | `player/` |
| Player `big_pulse_engine` (base + idle + powering) | 3 PNGs | `player/` |
| Player remaining shield strips | 3 sheets | `player/` (`round_shield`, `front_shield`, `front_and_side_shield`) |
| Enemy weapon mount strips | 18 sheets | `klaed/` (6), `nairan/` (6), `nautolan/` (6) |
| Enemy shield strips | 21 sheets | `klaed/` (7), `nairan/` (7), `nautolan/` (7) |
| Enemy destruction strips | 24 sheets | `klaed/` (8), `nairan/` (8), `nautolan/` (8) |
| Animated pickup icon frames (frames 1–14) | 12 strips | `pickups/` |

*(Combined player engine sheets `*_spritesheet.png` are intentionally skipped because they duplicate the separated `idle` and `powering` strips already used.)*

---

## 2. Proposed Architecture & Implementation

To keep `content_hash` stable and preserve compatibility with existing deterministic replays, **no changes are proposed to `src/void_squadron/content/*.json`** or `GameSimulation.state_hash()`. All sprite metadata lives in a new render-side module.

```mermaid
flowchart LR
    subgraph Sim["Simulation (unchanged hash & replays)"]
        E["EnemyEntity (faction, archetype_id, shielded, fire_timer)"]
        P["ProjectileEntity (kind, from_player, +source_faction)"]
        EV["EventQueue (PLAYER_SHOT, ENEMY_DESTROYED, SHIELD_HIT)"]
    end

    subgraph Manifest["New: rendering/sprite_manifest.py"]
        M["SpriteStripSpec (rel_path, frame_w, frame_h, frames, fps, angle_offset)"]
        T["Typed lookup dicts: enemy FX, projectiles, shields, weapons, pickups"]
    end

    subgraph View["Window / Renderer"]
        L["Texture cache loaded once at startup"]
        DA["Render-only active anim lists (DeathAnim, MuzzleAnim)"]
        D["_draw_world() & _draw_projectile() with procedural fallbacks"]
    end

    M --> L
    E --> D
    P --> D
    EV --> DA
    L --> D
    DA --> D
```

### 2.1 Centralized Sprite Manifest (`src/void_squadron/rendering/sprite_manifest.py`)

Create a pure-Python, Arcade-free module defining frozen `SpriteStripSpec` dataclasses:

```python
@dataclass(frozen=True, slots=True)
class SpriteStripSpec:
    rel_path: str
    frame_w: int
    frame_h: int
    frame_count: int
    fps: float
    angle_offset_deg: float = 0.0  # Align native sprite facing to velocity vector
    loop: bool = True
```

Benefits:
- Keeps `window.py` from growing cluttered with hardcoded filename strings.
- Allows headless unit tests to validate every path and verify `png_width == frame_w * frame_count` and `png_height == frame_h` without importing `arcade`.
- Handles faction naming quirks explicitly in one place:
  - **Nautolan** uses `support` instead of `support_ship`.
  - **Nautolan** frigate shield (`nautolan_shields_pngs_nautolan_ship_-_frigate_-_shield.png`) is **`2268×63`** (`36 × 63×63` frames, *not* `64×64`).
  - **Kla'ed** and **Nairan** have no shield sheet for `support_ship` (only 7 of 8 ships).
  - **All three factions** omit weapon sheets for `bomber` and `support_ship` (6 of 8 ships).
  - Note archetype reuse in `src/void_squadron/content/enemies.json`:
    - `swarm_drone` reuses `scout` base sprite (drawn at `40×40` logical).
    - `elite_ace` reuses `fighter` base sprite.
    - `sniper` uses `frigate`.
    - `shield_carrier` uses `support_ship` / `support`.
    - `mine_layer` uses `torpedo_ship`.
    - `mini_boss` uses `battlecruiser` (`128×128`).
    - `stage_boss` uses `dreadnought` (`128×128`).

### 2.2 Enemy Engine Exhaust Strips (All 24 Sheets)

- Key textures by `(archetype_id, faction)` (or `(ship_class, faction)` to avoid duplicating `scout`/`fighter` textures for `swarm_drone`/`elite_ace`).
- Draw immediately **before** the enemy hull sprite using identical `(ex, ey, w, h)` and `angle=180.0`.
- Phase-offset each enemy's frame index by `(self._elapsed * fps + e.entity_id * 0.37)` so swarms do not pulse in lockstep.
- Retain current hull-only rendering if any sheet is missing.

### 2.3 Faction-Aware Projectiles & Player Weapons

1. **Minimal entity addition (`src/void_squadron/entities/__init__.py` & `src/void_squadron/patterns/__init__.py`):**
   - Add optional render-metadata field `source_faction: str = ""` to `ProjectileEntity` (default `""`, **not** included in `state_hash()`).
   - Set `source_faction=enemy.faction` inside `make(...)` in `src/void_squadron/patterns/__init__.py`. This ensures projectiles keep their faction visuals even after the ship that fired them is destroyed.
2. **Rendering mode (`_draw_projectile()`):**
   - **Hybrid approach (recommended):**
     - Draw animated sprites for distinctive projectiles where silhouettes clearly outperform vector shapes:
       - Player `missile` → `rocket` (`96×32`, 3 × `32×32`)
       - Player `beam` → `zapper` (`256×32`, 8 × `32×32`)
       - Player `laser` / `pulse` / `spread` → `auto_cannon_bullet` (`128×32`, 4 × `32×32`) or `big_space_gun` (`320×32`, 10 × `32×32`) for high-tier shots
       - Enemy `torpedo` → faction `torpedo` (`klaed`: `33×32`, `nairan`: `27×24`) or `rocket` (`nautolan`: `96×32`, `nairan`: `36×16`)
       - Enemy `mine` → `nautolan_-_bomb` (`256×16`, 16 × `16×16`) **layered inside** the existing procedural `MINE_BLAST_RADIUS` danger ring during `priming` and alpha fade during `fading`
       - Enemy `star` → `nautolan_-_spinning_bullet` (`64×8`, 8 × `8×8`)
       - Enemy `lance` → faction `ray` (`72×38`, 4 × `18×38`)
       - Enemy `plasma` → faction `wave` (`384×64`, 6 × `64×64`) for boss/mini-boss attacks or `kla_ed_-_big_bullet` (`32×16`)
       - Default / `dart` / `diamond` → faction `bullet` / `bolt` (or keep procedural high-contrast orb when small).
   - **Accessibility / readability guard:** When `self.settings.high_contrast_bullets` is `True`, keep the current high-contrast procedural silhouettes (with bright white cores) so bullet-hell readability is never compromised.
   - **Verify rotation axis before locking `angle_offset_deg`:** Check each projectile PNG's nose direction (most point straight up `+Y` = `90°`, so screen angle is `math.degrees(math.atan2(vy, vx)) - 90.0`). Encode exact offsets in `sprite_manifest.py`.

### 2.4 Player Shields, Damaged Hulls, Weapon Mounts & `big_pulse_engine`

- **Shields (`64×64` frames):**
  - `p.invuln_timer > 0.0` → `invincibility_shield` *(already implemented)*.
  - `p.shield_timer > 0.0` → replace the flat emerald circle with animated `round_shield` (`768×64`, 12f), keeping a faint emerald outline only as a fallback if missing.
  - Optional future pickup/roll visual: `front_shield` (`640×64`, 10f) or `front_and_side_shield` (`384×64`, 6f) during barrel roll (`p.roll_timer > 0.0`).
- **Damaged hulls (`48×48`):**
  - Map remaining lives to base hull texture when `p.alive` and not in attract mode:
    - `lives >= 3` → `full_health`
    - `lives == 2` → `slight_damage`
    - `lives == 1` → `damaged` (or `very_damaged` on Veteran / after a hit this stage)
  - Note: Bottom-left life icons should continue using `full_health`.
- **Player weapon mounts (`48×48` frames):**
  - Track a lightweight render-only timer `self._player_weapon_anim_time` reset on `EventKind.PLAYER_SHOT` (and `self._bomb_mount_anim_time` on `EventKind.BOMB_USED`).
  - Map `p.primary_weapon`:
    - `primary_laser`, `spread_shot`, `rapid_pulse` → `auto_cannon` (`336×48`, 7f)
    - `piercing_beam` → `zapper` (`672×48`, 14f)
    - `homing_missiles` (`p.missile_tier > 0`) → optional `rockets` (`816×48`, 17f)
    - Cast bomb (`BOMB_USED`) → brief `big_space_gun` (`576×48`, 12f) overlay flash.
  - Draw weapon overlay after engine FX and **before or on top of** the hull depending on visual layering inspection (typically beneath hull wings, or on top for top-mounted turrets—verify once in Arcade window!).
- **Fourth engine (`big_pulse_engine`):**
  - Wire as an intermediate progression tier during `stage_index >= 2` (or when `p.primary_tier >= 3`), giving clear visual progression across a run:
    - Stage 1 normal → `base_engine`
    - Stage 2+ normal → `big_pulse_engine`
    - Active `speed_boost` → `burst_engine`
    - `STAGE_CLEAR` warp → `supercharged_engine`

### 2.5 Enemy Shield Overlays & Destruction Sequences

- **Enemy shields:**
  - `EnemyEntity.shielded` is already maintained by simulation for enemies inside a `shield_carrier` aura!
  - Draw the faction's shield strip aligned at `(ex, ey, w, h)` with `angle=180.0` (remembering `63×63` slice for Nautolan frigate) whenever `e.shielded` is `True` (or when a boss has an intact `shield_core` component).
- **Enemy weapon mounts:**
  - Optional later phase: track `enemy_fire_flash: dict[int, float]` keyed by `entity_id` (updated when `EventKind.ENEMY_SHOT` fires, or derived from `e.fire_timer` near `e.fire_cooldown` / `e.telegraph_timer > 0.0`). Because enemy weapon sheets have very high frame counts (e.g. Kla'ed dreadnought `7680×128` = **60 frames**), only load/slice them if Phase 6 is approved.
- **Enemy destruction animations:**
  - Add a render-only dataclass `DeathAnim(x, y, size, frames, age, fps, angle=180.0)` and bounded list `self._death_anims: list[DeathAnim]` (capped at e.g. `40` active animations) in `VoidSquadronWindow`.
  - When `EventKind.ENEMY_DESTROYED` fires, we need the enemy's faction (`ev.tag` currently holds `archetype_id` only). Either emit `tag=f"{enemy.archetype_id}:{enemy.faction}"` or add a tiny lookup of recent `(entity_id -> faction)` in `window.py` — **preserving `ev.tag` format (`"stage_boss"`, `"mini_boss"`)** by passing a small `self._last_enemy_factions` cache in `window.py` or extending `GameEvent` with optional `faction: str = ""` (preferred clean approach; doesn't change `state_hash()`!).
  - Play the destruction strip at ~16–20 FPS alongside the existing particle shockwave ring for richer ship breakup.

### 2.6 Animated Pickup Icons (All 15 Frames)

- Replace `columns=1, count=1` in `_load_textures()` with `columns=15, count=15` (`480×32` = `15 × 32×32`).
- Store `self._pickup_frames: dict[str, list[arcade.Texture]]` while keeping `self._textures[f"pickup:{pid}"] = frames[0]` for HUD icons (e.g., bomb icon).
- Animate world pickups in `_draw_world()` at ~10 FPS with a subtle per-pickup phase offset based on index/position.

---

## 3. Possible Drawbacks, Risks, and Mitigations

| Risk / Drawback | Severity | Mitigation |
| :--- | :--- | :--- |
| **Bullet-hell readability loss** — dark or detailed enemy projectile sprites blend into nebulae/planets | High | Keep procedural high-contrast mode tied to `settings.high_contrast_bullets`; add subtle white core/glow ring behind small enemy bullets; playtest on bright biomes (`emerald_frontier`, `crimson_ion_storm`). |
| **Hitbox vs. visual size mismatch** — sprite canvases contain transparent padding (e.g. `64×64` wave sheet for a `10px` radius shot) | High | Never derive collision radii from texture size. Scale drawn sprite size explicitly from gameplay `b.radius` (with tuned multipliers per `kind`) and verify in F3 debug overlay (`hitbox` circles visible!). |
| **Pixel aliasing & rotation artifacts** — rotated small pixel-art bullets (e.g. `8×8`, `9×9`) can shimmer awkwardly | Medium | Use `pixelated=False` (or keep procedural vectors) for tiny sub-12px bullets at arbitrary angles; reserve `pixelated=True` for crisp larger sprites and axis-aligned player shots. |
| **Texture count & startup/VRAM cost** — especially giant weapon sheets like Kla'ed dreadnought (`7680×128`, 60 frames) and Nairan dreadnought (`4352×128`, 34 frames) | Medium | Deduplicate shared ship classes (`scout`/`fighter`), skip unused combined `*_spritesheet.png` files, and gate Phase 6 (enemy weapon mounts) behind lazy loading or explicit approval. Estimate: ~25–35 MB decoded RGBA without enemy weapon sheets vs. ~55–70 MB with all enemy weapon sheets. |
| **Inconsistent sprite sheet conventions** — Nautolan frigate shield is `2268×63`; missing `support_ship` / `bomber` sheets; `torpedo_ship` filename omits `_-_base` | Medium | Centralize all paths/dimensions in `sprite_manifest.py` and add an automated PNG-header unit test asserting exact dimensions for every single manifest entry. |
| **Wrong sprite facing angle** — projectiles pointing up (`+Y`) vs right (`+X`) or down (`-Y`) | Medium | Store explicit `angle_offset_deg` per `SpriteStripSpec` and run a quick visual sprite gallery check in the Arcade window before enabling all factions. |
| **Event/entity coupling & replay breakage** — adding required fields or modifying `enemies.json` changes `content_hash` | Low | Keep JSON content untouched; make new `ProjectileEntity.source_faction` and `GameEvent.faction` default to `""`; never add render-only fields to `state_hash()`. |
| **Performance drop with 250+ bullets & 80 enemies** — per-frame `draw_texture_rect` calls for engine + shield + hull + weapon per enemy | Medium | Benchmark with `--smoke-frames` / live stress wave; if needed, batch via `arcade.SpriteList` in a follow-up optimization pass. |

---

## 4. Testing Strategy

### 4.1 Automated Unit Tests (Headless — No GPU/Arcade Required)

1. **`tests/unit/test_sprite_manifest.py` (new):**
   - Every `SpriteStripSpec.rel_path` exists on disk under `src/void_squadron/assets/`.
   - Reads PNG IHDR dimensions directly and asserts `width == frame_w * frame_count` and `height == frame_h` (explicitly catching the `2268×63` Nautolan frigate shield and any future asset typo).
   - Verifies every `(archetype_id, faction)` in `enemies.json` resolves to an engine strip and destruction strip (and gracefully returns `None` where no shield/weapon sheet exists).
2. **Simulation regression tests (existing + small additions):**
   - Confirm `content.content_hash` is unchanged.
   - Confirm `ProjectileEntity.source_faction` matches the firing enemy's faction across all `fire_pattern`s in `patterns/__init__.py`.
   - Confirm `EventKind.ENEMY_DESTROYED` carries the destroyed enemy's faction while preserving `ev.tag` (`"stage_boss"`, `"mini_boss"`, etc.).
   - Confirm deterministic `state_hash()` matches existing golden/replay checks.

### 4.2 Headless Window Render Tests

- Extend headless `VoidSquadronWindow` tests (using lightweight Arcade shims) to verify:
  - `_load_textures()` slices expected frame counts for enemy engines, player shields, damaged hulls, weapon mounts, projectiles, and 15-frame pickups.
  - `_draw_world()` draws engine strip **before** base hull for enemies, draws enemy shield strip only when `e.shielded` is `True`, switches player hull sprite by remaining `lives`, and switches `big_pulse_engine` on `stage_index >= 2`.
  - `_draw_projectile()` falls back to procedural drawing when `high_contrast_bullets` is `True` or when a sprite is missing, and still renders the mine blast-radius ring during `priming`.
  - `DeathAnim` list respects its max cap and expires cleanly once all frames finish playing.

### 4.3 Manual / Visual Verification Checklist

Run `uv run void-squadron` (and `uv run void-squadron --autoplay --difficulty veteran` for dense stress waves) and confirm:

- [ ] Enemy exhaust flames align behind every ship class across Kla'ed, Nairan, and Nautolan with no offset or flicker sync.
- [ ] Player `rocket`, `zapper`, and faction `torpedo`/`wave`/`ray` projectiles face the exact direction of travel.
- [ ] Player `round_shield` (Aegis) and `invincibility_shield` (respawn) read clearly without obscuring the ship.
- [ ] Damage-state hull switches cleanly at 2 lives and 1 life without altering bottom-left HUD life icons.
- [ ] Mine `priming` danger ring and `fading` transparency remain unmistakable.
- [ ] F3 debug overlay shows visual sprites centered cleanly over collision hitboxes.
- [ ] Frame rate stays smooth during peak waves (`MAX_ENEMIES` + `MAX_ENEMY_BULLETS`).

---

## 5. Step-by-Step Implementation Plan

| Phase | Scope | Files Touched | Risk | Acceptance Criteria |
| :--- | :--- | :--- | :--- | :--- |
| **Phase 1: Manifest & Validation** | Create `SpriteStripSpec` manifest covering all remaining assets (including `2268×63` Nautolan frigate shield) + PNG dimension test | `src/void_squadron/rendering/sprite_manifest.py` (new), `tests/unit/test_sprite_manifest.py` (new) | Low | All manifest paths resolve; every sheet's PNG dimensions match exact frame math |
| **Phase 2: Enemy Engines & Animated Pickups** | Load & draw 24 enemy engine strips behind hulls (`angle=180.0`, phase-offset) and animate all 15 pickup icon frames | `src/void_squadron/app/window.py`, headless tests | Low | Every enemy displays animated exhaust; world pickups animate smoothly while HUD bomb icon stays static |
| **Phase 3: Player Shields, Damage Hulls & `big_pulse_engine`** | Wire `round_shield` for Aegis Shield, `front_shield` for roll, 3 damaged hull states by remaining lives, and `big_pulse_engine` for `stage_index >= 2` | `src/void_squadron/app/window.py`, headless tests | Low | Distinct visual feedback for Aegis, roll, invulnerability, hull wear, and stage progression |
| **Phase 4: Projectile Sprites (Hybrid)** | Add non-hashed `source_faction` to `ProjectileEntity`; integrate player & faction projectile strips with `angle_offset_deg`, mine danger ring overlay, and `high_contrast_bullets` fallback | `src/void_squadron/entities/__init__.py`, `src/void_squadron/patterns/__init__.py`, `src/void_squadron/app/window.py`, tests | Medium | Projectiles match weapon/faction and travel axis; mines retain blast ring; `high_contrast_bullets` restores crisp vector shapes |
| **Phase 5: Destruction Strips & Player Weapon Mounts** | Add optional faction metadata on `ENEMY_DESTROYED`; implement bounded render-only `DeathAnim` list; add player weapon mount recoil/muzzle strips (`auto_cannon`, `zapper`, `rockets`, `big_space_gun`) | `src/void_squadron/core/events.py`, `src/void_squadron/core/state.py`, `src/void_squadron/app/window.py`, tests | Medium | Destroyed enemies play faction breakup strips over shockwaves; player weapon mounts animate on fire/bomb cast |
| **Phase 6: Enemy Shields & Weapon Mounts (Optional)** | Render faction shield strips when `e.shielded` is `True`; optionally lazy-load heavy enemy weapon sheets (including 60-frame dreadnought strip) | `src/void_squadron/app/window.py`, tests | Medium–High | Shielded enemies show faction-matched shields; verify VRAM & frame time before keeping dreadnought weapon sheets |
| **Phase 7: Documentation & Final Verification** | Update `docs/EFFECTS_AND_PROJECTILES.md` with newly implemented status; run full test suite, `tools/validate_content.py`, and visual smoke check | `docs/EFFECTS_AND_PROJECTILES.md`, `tests/` | Low | Zero regressions, unchanged `content_hash`, updated status table |

---

## 6. Decisions Requested Before Implementation

1. **Projectile rendering mode:** Adopt the recommended **hybrid mode** (sprites for rockets, zapper beams, torpedoes, waves, spinning bullets, and mines with procedural danger rings; crisp vectors kept when `high_contrast_bullets` is enabled or for tiny `<12px` bullets), or switch *every* projectile unconditionally to sprites?
2. **Enemy weapon sheets (Phase 6):** Include the very large enemy weapon mount sheets (up to `7680×128`, 60 frames for Kla'ed dreadnought), or stop after enemy shields/destruction animations to keep memory usage lean?
3. **Player damaged hulls:** Tie `slight_damage` / `damaged` / `very_damaged` directly to **remaining lives** (`>=3`, `2`, `1`), or only show damage state briefly after taking a hit?
4. **Rollout scope:** Proceed with **Phases 1–5** first (highest visual payoff, moderate risk) and review visually before Phase 6?
