# Void Squadron — Gameplay & Difficulty Optimization Plan

This document proposes concrete, data-driven next steps to optimize **difficulty curve, pacing, enemy & boss challenge, weapon/pickup feel, and scoring balance**, grounded in the 120-run telemetry baseline (`recordings/`, `docs/BALANCE_ANALYSIS_120.md`) and the post-P0 verification sweep (`recordings_v2/`, `docs/BALANCE_DIFF_V2.md`).

> **Current post-P0 baseline (`recordings_v2/`, 120 runs across 3 difficulties × 4 profiles × 10 seeds):**
> - Off-screen kills reduced from `15.04%` → **`0.59%`**; wall-pinned hits `6.5%` → **`0.4%`**; replay size `132.4 KB` → **`12.5 KB`**.
> - Remaining structural issues revealed by `recordings_v2/`: `18.2%` overall downtime (spiking to **`31.5%`** in Casual Stage 2 and **`24.2%`** in Arcade Stage 2), `homing_missiles` generating **`33.3%`** of all kills, `shield_carrier` dominating player hits (**`26.0%`**, `3.23×` kill/spawn ratio) while blocking **`97,834`** damage, `mine_layer` mines virtually harmless (`2` hits in `1,340` spawns), bosses dying in **`15.3s`** / **`9.4s`**, and **`444` extra lives** (`7.7/run` on Veteran!) erasing survival stakes.

---

## 1. Optimization Targets ("Ideal Challenge" Definition)

Before tuning numbers, each sweep should be evaluated against clear target bands for Stage 1–2 (`--max-stages 2`):

| Metric | Casual Target | Arcade Target | Veteran Target | Current `v2` (`arcade_player`) |
| --- | ---: | ---: | ---: | --- |
| `novice` Stage 2 Clear % | **35–55%** | **5–15%** | **0–5%** | `30% / 0% / 20%` |
| `arcade_player` Stage 2 Clear % | **90–100%** | **55–75%** | **25–45%** | `100% / 90% / 80%` *(too easy)* |
| `expert` Stage 2 Clear % | **100%** | **85–95%** | **60–80%** | `100% / 100% / 90%` |
| `oracle_probe` Unfair / `open==0` Hits | **0** `open==0` | **0** `open==0` | **0** `open==0` | `0` `open==0` *(keep 0)* |
| Stage 2 Downtime % | **≤ 18%** | **10–15%** | **6–10%** | `31.5% / 24.2% / 12.5%` *(too high)* |
| `stage_boss` Mean TTK | **18–24 s** | **26–36 s** | **32–45 s** | `15.3 s` overall *(too fast)* |
| `mini_boss` Mean TTK | **10–14 s** | **14–20 s** | **18–26 s** | `9.4 s` overall *(too fast)* |
| Pickups Spawned / 2-Stage Run | **14–18** | **14–18** | **18–24** | `~19–20` Casual/Arc, **`43.6` Vet** |
| Extra Lives Earned / 2-Stage Run | **≤ 1.5** | **≤ 1.0** | **≤ 1.0** | `~2.1` Arc, **`7.7` Veteran** |

---

## 2. Pacing & Dynamic Wave Flow (`stage_director.py` & `state.py`)

### Problem in Data
- In `recordings_v2/`, Stage 2 downtime jumps sharply vs. Stage 1 across every difficulty (`17.7% → 31.5%` Casual, `15.8% → 24.2%` Arcade, `9.3% → 12.5%` Veteran).
- Once a player upgrades past Tier 2, they clear waves in 2–4 seconds and then fly through empty space waiting for fixed `trigger_time` timestamps (`min_wave_gap = 4.2–4.5s`).
- Conversely, Stage 1 accounts for **`25 / 30` total deaths (`83.3%`)** while Stage 2 only causes `5`, making Stage 2 feel **easier and emptier** than Stage 1.

### Proposed Changes
1. **Dynamic Early-Clear Wave Advance (`src/void_squadron/core/state.py:_process_spawns`):**
   - Track `_empty_playfield_time` when `len(self.enemies) == 0` and the next scheduled event is a regular wave (not `boss` or `mini_boss`, and outside `STAGE_CLEAR` / initial 3s intro).
   - After **`1.2 s`** of empty screen (`0.9 s` on Veteran), advance `self.stage_time` smoothly up to `next_ev.trigger_time - 0.35` so skilled players get crisp arcade momentum instead of dead air.
2. **Smooth Stage 1 → Stage 2 Escalation (`src/void_squadron/generation/stage_director.py`):**
   - Slightly soften the abrupt opening spike in Act I of Stage 1 (delay `interceptor` aimed volleys to wave 3+ or lower starting fire cadence on Stage 1 Wave 1–2) so `novice` has time to warm up.
   - Increase Stage 2 active threat density and tighten `wave_gap_scale` in Stage 2+ (`0.88×` for Stage 2, `0.80×` Stage 3+) so Stage 2 feels meaningfully harder than Stage 1 rather than an empty victory lap.

---

## 3. Clean Separation Between Casual, Arcade, and Veteran (`stage_director.py` & `state.py`)

### Problem in Data
- **Casual vs. Arcade:** In `recordings_v2/`, Casual and Arcade still spawn almost identical wave structures (`5/5/4` waves, `0` swarms, `~19–20` pickups/run), producing nearly indistinguishable `arcade_player` mean scores (`124.2k` vs `128.4k`).
- **Veteran:** `arcade_player` still clears **`80%`** of Veteran runs (and `expert` **`90%`**), largely due to massive extra-life & pickup flooding (`1,743` pickups and `309` extra lives across 40 Veteran runs).

### Proposed Changes
1. **Make Casual Truly Welcoming Without Being Empty:**
   - `SPAWN_DIFFICULTY_PROFILES["casual"]`: set `act_1_waves=4, act_2_waves=4, act_3_waves=3`, `budget_scale=0.78`, `hp_mult=0.78`, `wave_gap_scale=0.92`, `min_wave_gap=3.6` (relying on dynamic wave advance to eliminate Stage 2 downtime).
   - `DIFFICULTY_PROFILES[Difficulty.CASUAL]`: keep `starting_lives=4, starting_bombs=3`, `bullet_speed=0.76`, `fire_cooldown_scale=1.28`.
2. **Keep Arcade Focused & Crisp (Target ~60–70% `arcade_player` Clear Rate):**
   - Tighten `wave_gap_scale` from `1.00` → `0.88` (`min_wave_gap=3.5`) and bump Stage 2+ `hp_scale` slightly (`1.0 + (stage_index - 1) * 0.22`) so Stage 2 stays engaging.
3. **Make Veteran Truly Hardcore Without Visual Noise (`25–45%` `arcade_player` Clear Rate):**
   - Fix the extra-life and drop-flood leaks (Sections 5 & 6 below) — those alone currently hand Veteran players ~7–8 extra lives per 2 stages.
   - Slightly lower `swarm_drone_count` (`6 → 5`) and `extra_escort_drones` (`2 → 1`) during mixed shooter waves so high-lethality projectiles remain readable, while shifting that budget into faster `bullet_speed` (`1.24 → 1.28`) and higher-tier Act II/III mixed formations (`elite_ace`, `sniper`, `mini_boss`).

---

## 4. Enemy & Boss Tuning (`enemies.json` & `patterns/__init__.py`)

### Problem in Data (`recordings_v2/`)
- **`shield_carrier` (`fan_three`, `diamond`):** `#1` deadliest unit (`59` hits = **`26.0%`**, `3.23×` kill/spawn ratio), *plus* its `110px` aura blocked **`97,834` damage** (~5.5k HP per Veteran run!).
- **`interceptor` (`aimed_volley`, `dart`):** `#2` deadliest unit (`50` hits = **`22.0%`**, **`26.0%`** unfair rate — highest unfair share among regular units) with `14.8%` top-edge escapes because it swoops fast and fires aimed pairs at `2.0s` cooldown.
- **`mine_layer` (`drop_mine`):** Only **`2` mine hits across `1,340` spawns (`0.13×` kill/spawn ratio)**. Mines fall almost motionless (`22 px/s`) in single-file and are effortlessly ignored.
- **`elite_ace` (`spiral_alternating`, `star`):** Only **`4` hits across `763` spawns (`0.45×` ratio)** despite high `threatCost: 6` and `140 HP`.
- **`mini_boss` & `stage_boss`:** Mean TTK is **`9.43s`** (`mini_boss`) and **`15.31s`** (`stage_boss`). Yet `mini_boss` Phase 2 (`alternating_lanes` torpedoes + aimed lance) has a **`4.28×`** kill/spawn ratio and `40–50%` unfair flags.

### Proposed Changes
1. **Rebalance `shield_carrier`:**
   - Increase `fireCooldown` `2.9s → 3.7s`, reduce `diamond` bullet speed multiplier `0.95× → 0.88×`, and widen `fan_three` angle (`±0.34 → ±0.42 rad`) to open clear center/flank dodge pockets.
   - Shorten `escort_hover` linger from `10.5s → 8.5s` and adjust `shielded` damage reduction from `50%` → **`35%`** (`max(1, int(dmg * 0.65))`) so stacked shield carriers don't create bullet-sponge walls.
2. **Smooth `interceptor` Unfair Volleys:**
   - Slightly increase `fireCooldown` `2.0s → 2.4s`, add a minimum `0.35s` telegraph glint or clamp `aimed_volley` firing when `e.y < 230.0` (currently fires down to `y = 140`, creating short-range unavoidable snaps).
3. **Make `mine_layer` Strategically Relevant:**
   - Increase mine drift speed (`22 → 46 px/s`), add gentle horizontal sine drift or spawn **2 staggered proximity mines** (`±26px`) per drop with slightly larger radius (`7.5 → 9.5`), so `mine_layer` genuinely shapes player routing.
4. **Sharpen `elite_ace` Identity:**
   - Increase `spiral_alternating` bolt speed (`0.92× → 1.06×`) and tighten arm rotation slightly so elite aces feel distinctly more dangerous than common `scout` / `shield_carrier` units.
5. **Turn Bosses Into Proper Multi-Phase Encounters:**
   - Raise `mini_boss` HP (`620 → 980`) and `stage_boss` HP (`1,450 → 2,600`), while scaling `alternating_lanes` slightly gentler in Phase 2 (widen torpedo lane offset `0.40 → 0.55` and lower aimed lance speed `1.20× → 1.08×`).
   - Add **`0.75 s` phase-transition armor** (e.g., `75%` damage reduction + brief ring pulse) whenever a boss or mini-boss advances a phase, ensuring Phases 2–4 always play out instead of getting skipped in a single high-tier burst.

---

## 5. Weapon Balance & Risk-Reward (`systems/weapons.py` & `weapons.json`)

### Problem in Data (`recordings_v2/`)
- **`homing_missiles` dominates kills (`5,863` kills = `33.3%` share)** even though it is a *secondary* slot that fires passively alongside any primary weapon.
- Primary weapon kill share skews heavily toward `primary_laser` (`27.0%`) vs. `spread_shot` (`11.9%`), `rapid_pulse` (`9.1%`), and `piercing_beam` (`8.2%`).
- **`61.2%` of all player hits (`139 / 227`) happen at Tier 1**: once a player drops to Tier 1 after a hit, TTK lengthens and more enemies stay alive to overwhelm them (snowballing early deaths).

### Proposed Changes
1. **Normalize Secondary `homing_missiles` Power (`systems/weapons.py`):**
   - Increase `missile_cooldown` from `1.05 - tier*0.14` (`0.63s` at T3) → **`1.25 - tier*0.14`** (`0.83s` at T3), and tune damage from `18 + tier*5` → **`14 + tier*4`**. Missiles should remain great auxiliary cleanup rather than eclipsing primary guns.
2. **Give Each Primary Weapon a Clear Optimal Role:**
   - `primary_laser` (baseline): slightly trim Tier 4 quad damage (`11 + tier*2` = 19/bolt → `10 + tier*2` with `0.135s` cooldown) so it doesn't out-DPS every specialty gun.
   - `spread_shot`: increase bolt speed slightly (`520 → 560`) and center overlap damage so close-range focus shots chunk mid-tier ships.
   - `rapid_pulse`: keep tight boss DPS (`640 px/s`), ensure Tier 1 starts strong (`0.11s` cooldown) so picking it up mid-stage never feels like a downgrade.
   - `piercing_beam`: widen beam hitbox slightly (`radius 4.5+` → `6.0 + tier*0.5`) so piercing lines reliably carve through `shield_carrier` escorts and formations.
3. **Soften Tier-Loss Spiral on Hit (`core/state.py`):**
   - Consider granting a small **1-shot comeback buff** or keeping Tier 2 intact on a Stage 1 hit (or dropping `1` tier only when `primary_tier >= 3`), while instead deducting bomb/combo momentum — reducing punishing early-Stage-1 wipeouts.

---

## 6. Pickups, Bombs, Shields & Scoring Economy (`constants.py`, `weapons.json`, `state.py`)

### Problem in Data (`recordings_v2/`)
- **`444` extra lives** (`3.7/run`, **`7.7/run` on Veteran**) from flat `EXTRA_LIFE_SCORE_INTERVAL = 50_000`.
- **`3,302` pickups spawned** (`27.5` per 2-stage run; **`43.6`/run on Veteran**) because drops roll per-kill (`14%` base + `14`-kill pity timer), which scales linearly with Veteran's `2.4×` swarm spawns.
- **Veteran scores (`~500k`) are `3.9×` higher than Arcade (`~128k`)** in the same 2 stages, making a unified high-score table unreadable across difficulties.
- **Bombs & Shields under-utilized strategically:** `101 / 227` hits happened with unused bombs held (`2.9` bombs/run used), and `Aegis Shield` absorbed only `24` hits despite `200+` pickups because `10s` shields expire during empty downtime.

### Proposed Changes
1. **Escalating Extra-Life Thresholds (`src/void_squadron/core/constants.py` & `state.py`):**
   - Replace flat `50_000` repeats with escalating intervals: e.g., **`100_000` → `+150_000` (`250k`) → `+250_000` (`500k`) → `+500_000`**, or scale interval by difficulty (`75k` Casual / `100k` Arcade / `250k` Veteran) and cap max `extra_life` awards at `1` per stage.
2. **Scale Drop Rate Against Enemy Density (`systems/weapons.py`):**
   - Lower base drop chance `0.14 → 0.085` (and `0.06` on Veteran, or exclude `swarm_drone` / give `swarm_drone` 0.5× pity credit) and raise `PITY_TIMER_KILLS` `14 → 20` so a 2-stage run drops **~14–18 meaningful pickups** regardless of swarm count.
   - When collecting a duplicate `maxTier` weapon or full-caps pickup (`repair_life` at 5 lives, `bomb` at 5 bombs), award a crisp **`+500 × multiplier`** overflow bonus and log `pickup_overflow` in telemetry.
3. **Make Shields & Bombs More Tactically Rewarding (`weapons.json`, `state.py`):**
   - Extend `Aegis Shield` duration from `10.0s → 16.0s` (or persist until hit / end of stage) so shields aren't wasted during wave transitions.
   - Award a **Bomb Reserve Stage-Clear Bonus** (`+1,000 × remaining_bombs` on `STAGE_CLEAR`) and differentiate difficulty leaderboards (`HighScoreStore` filter/tabs by difficulty, or record difficulty-normalized rank alongside raw score).
   - Reduce `starting_bombs` on Arcade/Veteran `2 → 2` (or lower `bomb` pickup `rarityWeight` `10 → 7`) once dynamic wave advance trims idle time.

---

## 7. Next-Step Telemetry & Autopilot Calibration Improvements

To validate the next round cleanly without confounding effects:
1. **Emit Damage Dealt per Weapon (`state.py`):** Currently `weapon_kills` tracks *finishing blows* only; tracking cumulative `weapon_damage` in `run_counters` / `stage_summary` will separate true DPS from last-hit steals (important for `homing_missiles` vs `piercing_beam`).
2. **Log `pickup_overflow` and `wave_fast_forward_ticks`:** Verifies how much downtime dynamic wave advance removes and how often players hit max tiers/caps.
3. **Human Reference Runs (`--record recordings_human`):** Record 3–5 real desktop human runs (on Arcade and Veteran) and run `tools/analyze_runs.py` to verify which `AutopilotPolicy` (`arcade_player` vs `expert`) best matches real human clear rates, hit locations, and bomb usage.

---

## 8. Recommended Implementation & Verification Sequence

Implement and measure in **three tight iterations**, running a `--batch` sweep and `--diff` report after each so every effect is isolated:

1. **Iteration 1 — Pacing & Economy (`recordings_v3` vs `recordings_v2`):**
   - Dynamic wave-clear fast-forward + Stage 2 density/Casual separation (`stage_director.py`, `state.py`).
   - Escalating `EXTRA_LIFE_SCORE_INTERVAL` + swarm-adjusted drop rate + shield duration (`16s`) + stage-clear bomb bonus.
2. **Iteration 2 — Enemy & Boss Balance (`recordings_v4` vs `recordings_v3`):**
   - `shield_carrier` (`fan_three` spread + `35%` aura + `8.5s` hover), `interceptor` close-range fire guard, `mine_layer` dual drifting mines, `elite_ace` speed bump, and boss HP + `0.75s` phase-transition armor.
3. **Iteration 3 — Weapon Tuning & Human Validation (`recordings_v5` vs `recordings_v4`):**
   - Trim `homing_missiles` cadence/damage, polish `spread_shot`/`piercing_beam`/`rapid_pulse` feel, record 3–5 human graphical runs (`uv run void-squadron --record recordings_human`), and compare human vs. AI reports side by side.

```bash
# Standard verification sweep after each tuning iteration:
uv run void-squadron --batch 10 --seed-start 1 --max-stages 2 \
  --difficulties casual,arcade,veteran --profiles novice,arcade_player,expert,oracle_probe \
  --record recordings_v3
uv run python tools/analyze_runs.py --input recordings_v3 --diff recordings_v2 --format markdown --out docs/BALANCE_DIFF_V3.md
```
