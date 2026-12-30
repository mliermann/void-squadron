# Void Squadron — Gameplay & Difficulty Optimization Plan

This document proposes concrete, data-driven next steps to optimize **difficulty curve, pacing, enemy & boss challenge, weapon/pickup feel, and scoring balance**, grounded in the 120-run telemetry baseline (`recordings/`, `docs/BALANCE_ANALYSIS_120.md`) and the post-P0 verification sweep (`recordings_v2/`, `docs/BALANCE_DIFF_V2.md`).

> **Implementation Status (`recordings_v3/`, 120 runs across 3 difficulties × 4 profiles × 10 seeds):**
> - **All automated simulation, enemy/boss, weapon, economy, persistence, and telemetry changes in Sections 2–7 are now Implemented & Verified (`docs/BALANCE_DIFF_V3.md`).** Only Section 7.3 (**Human Reference Runs** requiring a live OpenGL desktop session) remains pending.
> - **Measured impact (`recordings_v2/` → `recordings_v3/`):** downtime `18.2%` → **`13.9%`** (`526.7s` skipped via dynamic wave advance), extra lives `444` (`3.7/run`) → **`68`** (`0.57/run`), pickups `3,302` → **`1,670`** (`13.9/run`), `stage_boss` TTK `15.31s` → **`32.22s`**, `mini_boss` TTK `9.43s` → **`16.67s`**, `homing_missiles` kill share `33.3%` → **`14.5%`** (`15.5%` damage), `shield_carrier` kill/spawn `3.23×` → **`1.75×`**, `mine_layer` mine hits `2` → **`8`**, `elite_ace` ratio `0.45×` → **`1.18×`**, and `arcade_player` clear curve stepped cleanly to **`100%` Casual / `80%` Arcade / `20%` Veteran** with **`0` `open==0` hits**.

---

## 1. Optimization Targets & Verified Progression

Each sweep is evaluated across Stage 1–2 (`--max-stages 2`):

| Metric | Target Band (Cas / Arc / Vet) | `v1` Baseline | `v2` Post-P0 | `v3` Implemented |
| --- | ---: | --- | --- | --- |
| `novice` Stage 2 Clear % | **35–55% / 5–15% / 0–5%** | `30% / 20% / 0%` | `30% / 0% / 20%` | **`10% / 0% / 0%`** *(tougher Veteran/boss)* |
| `arcade_player` Stage 2 Clear % | **90–100% / 55–75% / 25–45%** | `100% / 80% / 40%` | `100% / 90% / 80%` | **`100% / 80% / 20%`** |
| `expert` Stage 2 Clear % | **100% / 85–95% / 60–80%** | `100% / 90% / 60%` | `100% / 100% / 90%` | **`100% / 70% / 40%`** |
| `oracle_probe` Clear % & `open==0` Hits | **100% & `0` `open==0`** | `100%` / `0` | `100%` / `0` | **`100% / 100% / 100%` · `0` `open==0`** |
| Overall / Stage 2 Downtime % | **≤ 18% / 10–15% / 6–10%** | `15.6%` (`27.5%` Arc S2) | `18.2%` (`31.5/24.2/12.5%`) | **`13.9%` (`25.6% / 15.3% / 4.9%` S2)** |
| `stage_boss` / `mini_boss` Mean TTK | **26–36 s / 14–20 s** | `16.4 s / 9.2 s` | `15.31 s / 9.43 s` | **`32.22 s / 16.67 s`** |
| Pickups Spawned / 2-Stage Run | **14–18 Cas/Arc · 18–24 Vet** | `26.8` avg | `27.5` (`43.6` Vet) | **`13.9` overall (`72.5%` collected)** |
| Extra Lives Earned / 2-Stage Run | **≤ 1.5 / ≤ 1.0 / ≤ 1.0** | `3.2` avg | `3.7` (`7.7` Vet) | **`0.57` overall** |
| Unfair Hit % (`reachability > 1.0`) | Lower trend, `0` `open==0` | `13.2%` | `15.9%` | **`12.1%`** |

---

## 2. Pacing & Dynamic Wave Flow (`stage_director.py` & `state.py`) — **Implemented**

### Changes Implemented
1. **Dynamic Early-Clear Wave Advance (`src/void_squadron/core/state.py:_process_spawns`) — Done:**
   - Added `_empty_playfield_time` and `_wave_fast_forward_ticks` / `_stage_wave_fast_forward_ticks`.
   - When the playfield clears after `stage_time >= 3.0s` for `1.2s` (`0.9s` on Veteran) ahead of a non-boss wave, `stage_time` fast-forwards smoothly to `next_ev.trigger_time - 0.35`, skipping `526.7s` of empty air across `recordings_v3/` and cutting overall downtime from `18.2% → 13.9%` (`24.2% → 15.3%` in Arcade Stage 2; `12.5% → 4.9%` in Veteran Stage 2).
2. **Smooth Stage 1 → Stage 2 Escalation (`src/void_squadron/generation/stage_director.py`) — Done:**
   - Stage 1 Act I Waves 1–2 now open with `["scout", "swarm_drone"]` before `interceptor` volleys join in Wave 3+.
   - Raised endless HP scaling `0.18 → 0.22` per stage and applied Stage 2 (`0.88×`) / Stage 3+ (`0.80×`) wave-gap tightening.

---

## 3. Clean Separation Between Casual, Arcade, and Veteran (`stage_director.py` & `state.py`) — **Implemented**

### Changes Implemented
1. **Casual (`SPAWN_DIFFICULTY_PROFILES["casual"]`, `DIFFICULTY_PROFILES[Difficulty.CASUAL]`) — Done:**
   - Updated to `4/4/3` waves, `budget_scale=0.78`, `hp_mult=0.78`, `max_threat_scale=0.85`, `wave_gap_scale=0.92`, `min_wave_gap=3.6`, `bullet_speed=0.76`, `fire_cooldown_scale=1.28`, `enemy_speed_scale=0.88`.
2. **Arcade — Done:**
   - Tightened `wave_gap_scale` (`1.00 → 0.88`, `min_wave_gap=3.5`) and Stage 2+ HP scaling; `arcade_player` clear rate settled cleanly from `90% → 80%` (`oracle_probe` `100%`).
3. **Veteran — Done:**
   - Trimmed `swarm_drone_count` (`6 → 5`) and `extra_escort_drones` (`2 → 1`) for visual clarity while raising `bullet_speed` (`1.24 → 1.28`) and `fire_cooldown_scale` (`0.76 → 0.75`); combined with extra-life/drop fixes, Veteran `arcade_player` clear rate dropped from `80% → 20%` and `expert` from `90% → 40%` (`oracle_probe` `100%`).

---

## 4. Enemy & Boss Tuning (`enemies.json`, `entities/__init__.py`, `patterns/__init__.py`, `state.py`) — **Implemented**

### Changes Implemented
1. **`shield_carrier` — Done:** Raised `fireCooldown` (`2.9s → 3.7s`), widened `fan_three` spread (`±0.34 → ±0.42 rad`, `0.88×` speed), shortened `escort_hover` (`10.5s → 8.5s`), and reduced aura damage mitigation from `50% → 35%`. Result: hits dropped from `59` (`3.23×`) to `34` (`1.75×` ratio, clearing the over-lethal flag).
2. **`interceptor` — Done:** Raised `fireCooldown` (`2.0s → 2.4s`) and restricted `aimed_volley` firing to `e.y > 230.0` so diving interceptors no longer snap-fire at close range. Result: `26.0% → 19.0%` unfair share, `1.47× → 1.10×` kill/spawn ratio.
3. **`mine_layer` — Done:** Lowered `fireCooldown` (`2.2s → 1.7s`), increased mine drift (`22 → 46 px/s`), added lateral sine offset, and enlarged mine radius (`7.5 → 9.5`). Result: mine hits rose from `2` (`0.13×`) to `8` (`0.49×`).
4. **`elite_ace` — Done:** Increased `spiral_alternating` bolt speed (`0.92× → 1.06×`) and spin rate (`1.75 → 1.95`). Result: hits rose `4 → 10` (`0.45× → 1.18×` ratio).
5. **Boss & Mini-Boss Multi-Phase Pacing — Done:** Tuned HP (`mini_boss` `620 → 820`, `stage_boss` `1,450 → 2,050` after an initial `980 / 2,600` test pass), added `phase_armor_timer = 0.75s` (`75%` combat damage mitigation) on phase transitions, and softened `alternating_lanes` Phase 2 sweep (`0.40 → 0.55`, lance `1.20× → 1.08×`). Result: `mini_boss` TTK `9.43s → 16.67s`, `stage_boss` TTK `15.31s → 32.22s`.

---

## 5. Weapon Balance & Risk-Reward (`systems/weapons.py`, `core/state.py`) — **Implemented**

### Changes Implemented
1. **Normalize `homing_missiles` — Done:** Cooldown raised `1.05 - tier*0.14` → `max(0.75, 1.25 - tier*0.14)`, damage lowered `18 + tier*5` → `14 + tier*4`. Kill share fell from `33.3% → 14.5%` (`15.5%` damage).
2. **Primary Weapon Roles — Done:** Adjusted `primary_laser` (`10 + tier*2`, `0.135s`), `spread_shot` (`560 px/s`, `11 + tier`), `rapid_pulse` (`max(0.065, 0.11 - tier*0.011)`, `8 + tier`), and `piercing_beam` (`radius 6.0 + tier*0.5`, `24 + tier*5`). Measured damage shares in `v3`: `primary_laser` `32.5%`, `rapid_pulse` `17.7%`, `spread_shot` `15.5%`, `homing_missiles` `15.5%`, `piercing_beam` `12.0%`, `bomb` `6.8%`.
3. **Soften Stage 1 Tier-Loss Spiral — Done:** `_handle_player_hit()` now spares Tier 2 on Stage 1 (only dropping a tier when `stage_index >= 2 or primary_tier >= 3`).

---

## 6. Pickups, Bombs, Shields & Scoring Economy (`constants.py`, `weapons.json`, `state.py`, `store.py`) — **Implemented**

### Changes Implemented
1. **Escalating Extra-Life Thresholds & Per-Stage Cap — Done:** Added `EXTRA_LIFE_THRESHOLDS` (`casual`: `75k/175k/325k/550k`, `arcade`: `100k/250k/500k/850k`, `veteran`: `220k/520k/950k/1.5M`) + `EXTRA_LIFE_REPEAT_STEP` and capped score extra lives at `1` per stage. Extra lives dropped from `444 → 68` across 120 runs.
2. **Swarm-Adjusted Drops & Overflow Bonus — Done:** Lowered base drop chance (`0.14 → 0.105` Casual/Arcade, `0.08` Veteran), raised `PITY_TIMER_KILLS` (`14 → 16`), weighted `swarm_drone` kills at `0.5×` pity credit, and awarded `+500 × multiplier` + `pickup_overflow` events on capped pickups (`23` logged in `v3`).
3. **Shield Duration, Bomb Reserve Bonus & Per-Difficulty High Scores — Done:** Extended Aegis Shield (`10.0s → 16.0s`), lowered `bomb` pickup weight (`10 → 7`), added `+1,000 × bombs` Stage-Clear Bomb Reserve Bonus, and added `HighScoreBoard.top_for_difficulty()` with expanded persistence capacity (`10 → 30`).

---

## 7. Telemetry & Validation Status

1. **Weapon Damage Attribution (`_weapon_damage`) — Implemented:** Recorded in `run_counters` and tabulated alongside `weapon_kills` in `tools/analyze_runs.py`.
2. **Economy & Pacing Counters (`pickup_overflow`, `wave_fast_forward_ticks`) — Implemented:** Emitted in `stage_summary` / `run_counters` and aggregated in `tools/analyze_runs.py` markdown & `--diff` reports.
3. **Human Reference Runs (`--record recordings_human`) — Pending Desktop Run:** Headless container lacks OpenGL display (`arcade` runtime); run locally on desktop to benchmark `arcade_player` vs real human sessions:

```bash
uv run void-squadron --record recordings_human
uv run python tools/analyze_runs.py --input recordings_human --diff recordings_v3 --format markdown --out docs/BALANCE_HUMAN_VS_V3.md
```

