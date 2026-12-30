# Void Squadron — 120-Run Balance Analysis & Telemetry Audit

**Dataset:** `recordings/` — 120 runs (`3 difficulties × 4 autopilot profiles × 10 seeds`, `--seed-start 1 --max-stages 2`)
**Total simulated time:** `20,771.8 s` (~5.77 hours of 60 Hz gameplay)
**Storage:** `3.48 MB` telemetry (`29.7 KB/run` avg) · `15.51 MB` replays (`132.4 KB/run` avg)
**Records:** `120` headers · `66,125` events · `120,065` periodic samples (`6 Hz` / every 10 ticks)

---

## 1. Executive Summary

The 120-run sweep immediately surfaced **six high-impact findings** that explain how Void Squadron currently plays and scores:

1. **15.04% of all enemy kills (`2,719 / 18,080`) occur off-screen** (`y > 720` or `y < 0`) because player bullets fly up to `LOGICAL_HEIGHT + 40`, homing missiles chase off-screen targets, and enemy collisions are not clipped to the viewport.
2. **Casual and Arcade are nearly identical in spawn volume** (`111.7` vs `108.5` spawns/run, same `5/5/4` waves, `0` swarms), while **Veteran explodes to `261.4` spawns/run (2.41× Arcade) and `3.7×` Arcade's mean score** (`525k` vs `142k`), triggering `EXTRA_LIFE_SCORE_INTERVAL = 50_000` repeatedly (`102/120` runs pass 50k; `19/120` pass 500k).
3. **`shield_carrier` is the #1 killer in the game** (`41` hits, `20.6%` of all hits, `2.60×` kill/spawn ratio) — deadlier than `bomber`, `interceptor`, `mini_boss`, and `stage_boss` — largely because `escort_hover` never retreats and sits firing `fan_three` indefinitely (`3,505` volleys / `10,515` diamonds).
4. **Top-exiting enemies (`interceptor`, `sniper`) never despawn** because `state.py` only removes enemies at `y < -80.0`, while `swoop_retreat` and `lane_stop` fly upward above `LOGICAL_HEIGHT`. Meanwhile `mine_layer` (`drop_mine`) scored only `1` hit in `1,298` spawns (`0.07×` kill/spawn ratio).
5. **Bosses melt in ~8–11 seconds** for `arcade_player` (min `2.5–3.5s`!) because maxed player weapons + homing missiles output **~600–720 DPS** against `1,450 HP` (Arcade) / `1,769 HP` (Veteran) bosses.
6. **Current unfairness & autopilot metrics have major measurement bias:** only **`2 / 199` hits (`1.0%`)** actually had `openness == 0.0`, yet `84` were flagged unfair solely by `prev_tti < 0.25s`. And **`100%` (19/19)** of `oracle_probe` hits occurred with **`0` bombs left**, with **11/19 pinned against the screen edge clamp** (`x=24.0`, `x=456.0`, or `y=40.x`) due to naive repulsive dodging.

---

## 2. Core Sweep Metrics (120 Runs)

### 2.1 Difficulty × Profile Matrix

| Difficulty | Profile | Runs | Mean Score | Mean Stage | Clear % | Game Over % | Hits/Run | Unfair %* | NM/min | Downtime % | Bombs/Run |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| casual | novice | 10 | 62,371 | 1.5 | 30% | 70% | 3.9 | 33.3% | 3.8 | 36.2% | 3.70 |
| casual | arcade_player | 10 | 129,976 | 2.0 | 100% | 0% | 0.5 | 80.0% | 1.0 | 33.9% | 3.30 |
| casual | expert | 10 | 132,517 | 2.0 | 100% | 0% | 0.0 | 0.0% | 0.3 | 27.2% | 1.70 |
| casual | oracle_probe | 10 | 125,197 | 2.0 | 100% | 0% | 0.0 | 0.0% | 0.0 | 22.5% | 3.00 |
| arcade | novice | 10 | 41,716 | 1.2 | 10% | 90% | 3.6 | 41.7% | 6.0 | 26.2% | 2.60 |
| arcade | arcade_player | 10 | 141,795 | 2.0 | 90% | 10% | 1.7 | 11.8% | 1.4 | 26.4% | 3.10 |
| arcade | expert | 10 | 150,001 | 2.0 | 100% | 0% | 0.2 | 50.0% | 1.0 | 25.5% | 2.50 |
| arcade | oracle_probe | 10 | 148,107 | 2.0 | 100% | 0% | 0.3 | 100.0% | 0.3 | 17.0% | 2.60 |
| veteran | novice | 10 | 100,699 | 1.1 | 10% | 90% | 4.4 | 45.5% | 10.1 | 15.8% | 3.40 |
| veteran | arcade_player | 10 | 525,129 | 1.9 | 80% | 20% | 2.3 | 34.8% | 3.2 | 16.3% | 4.20 |
| veteran | expert | 10 | 572,298 | 2.0 | 90% | 10% | 1.4 | 28.6% | 2.8 | 13.4% | 3.40 |
| veteran | oracle_probe | 10 | 490,244 | 2.0 | 90% | 10% | 1.6 | 100.0% | 2.0 | 8.6% | 3.90 |

*\*See Section 5.1 — `Unfair %` is currently inflated by the `prev_tti < 0.25s` heuristic; only 2 hits overall truly had `openness == 0.0`.*

### 2.2 Density, Pacing & Stage Duration

| Difficulty | Spawns / Run | Enemies (mean / p95 / max) | Enemy Bullets (mean / p95 / max) | Stage 1 Downtime | Stage 2 Downtime | Stage 1 Dur | Stage 2 Dur |
| --- | ---: | --- | --- | ---: | ---: | ---: | ---: |
| casual | 111.7 | 2.1 / 7 / 17 | 6.6 / 29 / 73 | 21.7% | **38.3%** | 98.1 s | 93.6 s |
| arcade | 108.5 | 2.9 / 9 / 19 | 9.5 / 34 / 108 | 19.8% | **27.2%** | 98.5 s | 96.8 s |
| veteran | 261.4 | 5.9 / 20 / 44 | 16.2 / 57 / 164 | 11.9% | 14.1% | 103.9 s | 99.3 s |

- Caps are never hit (`peak enemies = 44/80`, `peak enemy bullets = 164/250`).
- **Stage 2 downtime is significantly higher than Stage 1** (`38.3%` Casual, `27.2%` Arcade), showing players scale DPS faster than wave pacing scales HP/counts.
- **Stage clear times are tightly clustered around ~94–104 s** across all three difficulties because schedules are time-gated rather than kill-gated.

### 2.3 Lethality & Bullet Efficiency by Archetype

| Archetype | Pattern | Spawns | Kills | Escape % | Mean TTK (s) | Bullets Fired | Player Hits | Hit Rate | Kill/Spawn Ratio | Score Share |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `shield_carrier` | `fan_three` | 1,527 | 1,469 | **0.0%** | 5.53 | 10,515 | **41** | 0.390% | **2.60×** | 13.9% |
| `bomber` | `radial_ring` | 2,247 | 2,136 | 3.9% | 3.75 | 26,154 | **39** | 0.149% | 1.68× | **16.4%** |
| `interceptor` | `aimed_volley` | 2,917 | 2,814 | **0.0%** | 4.05 | 4,854 | **36** | **0.742%** | 1.19× | 10.4% |
| `mini_boss` | `alternating_lanes` | 200 | 195 | 0.0% | 8.81 | 5,601 | **19** | 0.339% | **4.36× (P1) / 3.87× (P2)** | 5.6% |
| `scout` | `aimed_single` / col | 1,727 | 1,605 | 6.9% | 1.85 | 1,264 | 20 (17b+3c) | **1.345%** | 0.95× (b) | 2.7% |
| `stage_boss` | `rotating_spiral` | 193 | 187 | 0.0% | 13.18 | 22,255 | 17 | 0.076% | 2.51× (P3) | 9.1% |
| `swarm_drone` | `sine` (collision) | 6,523 | 5,856 | 9.8% | 1.36 | 0 | 10 | — | 0.15× | 10.5% |
| `sniper` | `telegraphed_beam` | 1,889 | 1,838 | **0.0%** | 3.30 | 4,551 | 10 (9b+1c) | 0.198% | 0.46× | 10.7% |
| `elite_ace` | `spiral_alternating` | 746 | 741 | **0.0%** | 4.04 | 8,252 | 5 | **0.061%** | 0.65× | 9.3% |
| `mine_layer` | `drop_mine` | 1,298 | 1,239 | 3.3% | 3.03 | 1,654 | **2 (1b+1c)** | **0.060%** | **0.07×** | 11.5% |

- **Hit context (`199` hits total):** `54.8%` in lower band (`y < 140`), `10.1%` near side edge (`x < 55` or `> 425`), `46.7%` while actively dodging, `30.2%` while chasing a pickup (`seek_*`), `39.2%` with at least 1 bomb available, `68.3%` at weapon Tier 1 (`{1: 136, 2: 33, 3: 18, 4: 12}` — mostly because losing a life drops a tier and novices stay at Tier 1).
- **Bullet age at hit:** `min=0.55s`, `p10=1.63s`, `median=2.73s`, `p90=4.55s`, `max=7.98s` (no point-blank instant spawns!).
- **Shield absorption:** only `14` shield hits across 120 runs (`6` Arcade, `8` Veteran, `0` Casual) even though `217` shields were collected (`75.6%` pickup rate) — shields mostly expire unused during calm pacing.
- **Pickups:** `2,654 / 3,378` collected (`78.6%`, ~`28` spawned per 2-stage run!). Every single pickup type has `72.9–81.1%` collection rate.
- **Deaths happen almost exclusively in Stage 1** for struggling runs (`23` Stage 1 deaths vs `7` Stage 2 deaths across all 30 game overs).

### 2.4 Boss & Mini-Boss TTK by Profile

- **`stage_boss` mean TTK:** Casual `7.4–8.5 s` (`oracle_probe`: `15.5 s`) · Arcade `10.0–12.0 s` (`oracle_probe`: `20.8 s`) · Veteran `11.1–12.4 s` (`oracle_probe`: `24.3 s`). Shortest kills: **`2.5–3.5 s`**.
- **`mini_boss` mean TTK:** Casual `4.9–6.0 s` (`oracle_probe`: `10.2 s`) · Arcade `5.4–7.5 s` (`oracle_probe`: `14.2 s`) · Veteran `6.4–9.8 s` (`oracle_probe`: `18.1 s`). Shortest kills: **`1.4–1.9 s`**.
- Notice **why** `oracle_probe` takes ~2× longer: `pickup_greed=0.45` causes it to skip weapon upgrades while dodging (`focus=19.7%`), whereas `arcade_player` grabs upgrades (`pickup_greed=1.25`) and shreds bosses with ~**600–720 peak DPS** (`primary_laser` T4 = 585 DPS + `homing_missiles` = +138 DPS).

---

## 3. Root-Cause Findings in Code

1. **Off-screen kills & top-exit despawn bug (`state.py:522, 602, 617`):**
   - Enemies are only despawned when `e.y < -80.0`, never when `e.y > LOGICAL_HEIGHT + margin` — so `interceptor` (`swoop_retreat`) and `sniper` (`lane_stop`) fly upward past the top and linger alive off-screen.
   - Player shots live up to `LOGICAL_HEIGHT + 40` and homing missiles lock onto off-screen enemies, creating **`2,719` off-screen kills (`15.04%` of all kills)** (`swarm_drone`: 1,143; `interceptor`: 500; `sniper`: 303; `scout`: 265; `bomber`: 253; `mine_layer`: 185).
2. **`escort_hover` & `orbit_adaptive` never exit (`patterns/__init__.py:34, 42`):**
   - `shield_carrier` parks at `y=490` and fires `fan_three` (`diamond`) indefinitely until destroyed — causing its `0.0%` escape rate and #1 lethality ranking (`41` hits, `2.60×` ratio).
3. **`casual` vs `arcade` spawn profiles are nearly identical (`stage_director.py:92-135`):**
   - Same `5/5/4` waves, same `0` swarm bursts, same `0` escort drones. Only `budget_scale` (`0.90` vs `1.00`), `hp_mult` (`0.88` vs `1.00`), and `wave_gap_scale` (`1.08` vs `1.00`) differ slightly.
4. **Boss HP lags far behind player weapon DPS (`weapons.py`, `enemies.json`):**
   - `stage_boss` (`1,450 HP` Arcade / `1,769 HP` Veteran) and `mini_boss` (`620 HP` / `756 HP`) die in seconds to Tier 3–4 weapons + missiles, skipping most of their multi-phase bullet patterns (`stage_boss` only achieved `0.076%` per-bullet hit rate).
5. **Extra-life snowballing breaks Veteran tension (`constants.py:35`):**
   - `EXTRA_LIFE_SCORE_INTERVAL = 50_000` hands out up to 10+ extra-life triggers per 2-stage Veteran run (`525k` mean score), capping players constantly at `MAX_LIVES = 5`.
6. **Score inflation between difficulties (`stage_director.py:124`, `state.py:188`):**
   - Combining `2.41×` spawn count + `score_mult=1.25` + easier `8×` max combo maintenance produces a **3.7× score gap** between Veteran and Arcade (making high-score tables incomparable across difficulties without separate boards).
7. **Autopilot corner-trapping & bomb depletion (`autopilot.py:145-197`):**
   - Every single `oracle_probe` hit (`19/19`) occurred with `bombs == 0` after burning `3.0–3.9` bombs/run whenever *any* bullet crossed `bomb_distance`.
   - Radial repulsion pushed `oracle_probe` straight into screen clamps (`11/19` hits at `x=24`, `x=456`, or `y=40.x`).

---

## 4. Prioritized Game Improvements

### P0 — Bug Fixes & Core Fairness (High Impact, Low Risk)
- **Clip enemy combat to visible playfield:** Ignore player-bullet hits and homing missile locks on enemies above `LOGICAL_HEIGHT - 8.0`. This alone removes the `15%` off-screen kill artifact and gives waves time to enter cleanly.
- **Despawn top-exiting enemies:** In `state.py:_update_enemies`, despawn retreating enemies when `e.age > 3.0 and e.y > LOGICAL_HEIGHT + 80.0` (emitting `enemy_escaped`).
- **Give `shield_carrier` and `elite_ace` finite linger windows:** e.g., exit upward or descend off-screen after `~9–11 s` on screen so they don't dominate lethality purely by lingering forever.

### P1 — Difficulty Separation & Pacing
- **Create real separation between Casual, Arcade, and Veteran:**
  - *Casual:* Drop to `4/4/3` waves, `budget_scale=0.72`, `hp_mult=0.75`, `bullet_speed=0.78`, `fire_cooldown_scale=1.30`, `min_wave_gap=4.0` (keep downtime ≤ 22%).
  - *Arcade (baseline):* Keep `5/5/4` waves, trim `wave_gap_scale` to `0.85` (or add gentle early-kill wave advance!) to cut Stage 2 downtime from `27.2%` to **`~12–15%`**.
  - *Veteran:* Dial back `swarm_drone_count` / `extra_escort_drones` slightly only where screen noise obscures `shield_carrier`/`bomber` shots, and add **dynamic wave-clear advance** (if `len(enemies) == 0` for `> 1.2s`, fast-forward `stage_time` to the next wave).
- **Retune target Stage 1–2 clear rates:** Aim for `arcade_player` clearing ~`85–95%` Casual, ~`55–70%` Arcade, and ~`25–45%` Veteran (currently `100% / 90% / 80%`).

### P2 — Enemy Balance & Boss Pacing
- **`shield_carrier` (currently #1 killer, `2.60×` ratio):** Raise `fire_cooldown` from `2.9s` → `3.6s`, widen `fan_three` spread slightly (`±0.42 rad`), and add finite hover duration (`~10s`).
- **`mine_layer` (currently `0.07×` ratio, 1 bullet hit in 1,298 spawns):** Increase mine drift speed slightly (`22 → 42`), add a larger proximity trigger or pulsing blast radius, or drop 2 staggered mines per sweep so mines actually force horizontal routing.
- **`elite_ace` (currently `0.061%` hit rate):** Slightly speed up `spiral_alternating` bolts (`0.92× → 1.08×`) or narrow arm gap so elite aces feel distinctly threatening relative to `shield_carrier`.
- **`scout` (`1.345%` per-bullet hit rate):** Slightly reduce `aimed_single` accuracy/speed on early Stage 1 waves — its aimed orb currently has a higher per-bullet hit rate than *any* other enemy!
- **Buff `mini_boss` and `stage_boss` durability & phase pacing:**
  - Raise `mini_boss` HP `620 → 1,050` (target `~16–22s` TTK) and `stage_boss` HP `1,450 → 2,800` (target `~35–48s` TTK), **or** scale down maxed weapon DPS by ~25% (`primary_laser` T4, `homing_missiles`).
  - Grant brief `0.8s` phase-transition invulnerability + bullet clear so players can't burst straight through Phases 2–3 in one volley.

### P3 — Scoring, Pickups & Extra Lives
- **Fix extra-life snowballing:** Change `EXTRA_LIFE_SCORE_INTERVAL` from flat `50_000` to **escalating thresholds** (e.g., `100_000`, `250_000`, `500_000`, …) or scale by difficulty (`50k` Casual / `100k` Arcade / `250k` Veteran) and cap max extra lives per stage at 1.
- **Separate high-score tables by difficulty** (or normalize `score_mult`), so Veteran's `3.7×` spawn density doesn't completely eclipse Arcade scores.
- **Lower pickup flooding:** Reduce base drop chance from `0.14` → `0.09` and raise `PITY_TIMER_KILLS` from `14` → `20` (currently ~28 pickups drop in just 2 stages, with 79% collected). Make excess weapon drops grant smaller score bonuses instead of silent upgrades.
- **Make `shield` feel more impactful:** Shorten duration only if needed, OR raise pickup rarity weight slightly while lowering `spawn_chance` overall, so shields are active during boss acts rather than expiring during empty downtime.
- **Rework `bombs` vs `rolls` balance:** Consider lowering starting bombs to `2` with lower bomb drop weight (`249` dropped across 120 runs!), and grant slight bonus score for clearing stages with unused bombs (classic arcade risk-reward!).

---

## 5. Gaps in Current Autoplay & Data Capture (and Concrete Fixes)

### 5.1 Unfair-Hit Metric Measures the Wrong Thing
- **Evidence:** Only **`2 / 199` hits (`1.0%`)** had `openness == 0.0`, while **`84 / 199` (`42.2%`)** were flagged solely because `prev_tti < 0.25s` 10 ticks earlier — even when `openness` was `0.58–0.92`! That gave `oracle_probe` a misleading `100%` unfair rate.
- **Fix:** Replace `prev_tti < 0.25` with a **reachability metric** computed at hit tick (and sampled tick): distance to the nearest open lane ÷ `(PLAYER_BASE_SPEED * min_tti)`. Track `wall_clamped_x` / `wall_clamped_y` separately so AI wall-pinning is never blamed on enemy pattern fairness.

### 5.2 Autopilot Wall-Pinning & Naive Panic-Bombing
- **Evidence:** **19/19** `oracle_probe` hits happened at `bombs == 0`, and **11/19** were pinned against the exact left/right/bottom clamp (`x=24.0`, `x=456.0`, `y=40.x`). **`30.2%`** of all hits happened while chasing a pickup (`seek_*`).
- **Fix:**
  - Upgrade `oracle_probe` (and `expert`) to steer directly toward the **nearest open corridor** from `compute_threat_metrics.blocked_lanes` instead of pure radial repulsion.
  - Add a **threat-value bomb trigger** (only bomb when `escape_reachability > 1.0`, i.e., genuinely trapped, rather than any bullet `< 28px`) so profiles don't dump bombs on single orbs.
  - Gate `seek_*` pickup chasing on `min_tti is None or min_tti > 0.55` for `expert` / `oracle_probe` and track `roll` vs `bomb` separately.

### 5.3 Missing Telemetry Events & Fields
Add these lightweight fields/events to `GameSimulation` / `TelemetryRecorder`:
1. **`weapon_source` on `enemy_destroyed` + `damage_dealt` totals per weapon** — needed to measure real DPS and balance `primary_laser` vs `spread_shot` vs `rapid_pulse` vs `piercing_beam` vs `homing_missiles`.
2. **`extra_life` and `player_roll` events** — currently emitted on `EventQueue` only, **missing from telemetry**, forcing us to guess extra-life frequency from score.
3. **`off_screen: bool` on `enemy_destroyed` / `enemy_shot`** — would have immediately caught the `15.04%` off-screen kill bug without post-hoc `y`-filtering.
4. **Cap saturation counters (`enemy_cap_drops`, `bullet_cap_drops`, `player_bullet_cap_drops`)** — emitted whenever a spawn or shot is silently clipped.
5. **Per-stage summary event** (`stage_duration_s`, `stage_score_delta`, `stage_hits`, `stage_bombs`, `stage_downtime_pct`, `stage_extra_lives`).
6. **`shield_aura_blocked_damage`** — tracks how much effective HP `shield_carrier` actually protects.
7. **Richer sample fields:** `combo`, `multiplier`, `invuln_timer`, `speed_timer`, `wall_clamped`, and `nearest_open_lane_px`.
8. **Close out orphaned pickups** (`pickup_despawned_end`) at `stage_clear` / `game_over` so `spawned == collected + missed + end_of_run` balances cleanly (currently `120` pickups unaccounted for).

### 5.4 Replay Size Compression (`15.51 MB` for 120 runs)
- **Evidence:** Replays average **`132.4 KB/run` (`7,968` RLE runs/file)** — **4.5× larger than the telemetry logs (`29.7 KB/run`)** — because continuous IEEE-754 autopilot floats change almost every single tick, defeating RLE.
- **Fix:** Optionally quantize `InputFrame` (`1/64` step or `int8` `-100..100`) **before** passing it into `sim.step()` when recording (zero determinism loss, tiny precision change invisible to human feel) — or switch replay input encoding to compact base64 binary `struct` deltas. Either approach should cut replay size by **5–10×**.

### 5.5 Analyzer Upgrades (`tools/analyze_runs.py`)
- Add **Stage 1 vs Stage 2** breakdown table and **boss-only vs wave-only** TTK sections.
- Add **min / median / p90 / stddev** across seeds (important when comparing 10+ seeds).
- Add **off-screen kill %**, **wall-pinned hit %**, **hits-with-bomb-available %**, **pickup breakdown by ID**, and **bomb efficiency (`kills/bomb`, `bullets_cleared/bomb`)** directly into the standard Markdown report.
- Add a **`--strict-unfair`** flag separating `openness == 0` / unreachable traps from `prev_tti` close calls.

---

## 6. Recommended Next Iteration Workflow

1. Fix **off-screen combat clipping** + **top-exit despawn** + **finite linger windows** for `shield_carrier`/`elite_ace`.
2. Add the **missing telemetry fields** (`extra_life`, `player_roll`, `weapon_source`, `off_screen`, `reachability`, `wall_clamped`) and upgrade `autopilot.py` corridor dodging.
3. Re-run the exact same 120-run baseline into `recordings_v2/` and compare with `tools/analyze_runs.py --input recordings_v2 --diff recordings`.
4. Apply the **P1/P2/P3 tuning adjustments** (Casual/Arcade/Veteran separation, wave-clear fast-forward, boss HP, escalating extra-life interval, drop rates) one group at a time, diffing after each sweep.
