# Auto-Play Recording & Gameplay Analysis Proposal

> **Status: Implemented (Phases 1–4)** — Pure-stdlib gzipped JSONL telemetry & bit-exact RLE replay recording (`src/void_squadron/core/telemetry.py`), causal provenance, parameterized `AutopilotAgent` profiles, parallel `--batch` sweeps (`src/void_squadron/__main__.py`), balance analyzer/diff reporter (`tools/analyze_runs.py`), visual `--replay` + `F3` danger-lane debug overlay (`src/void_squadron/app/window.py`), and lightweight unit tests (`tests/unit/test_telemetry_and_autopilot.py`) are implemented.

This document proposes changes to turn Void Squadron's deterministic headless simulation and autopilot into a recording, replay, and balance-analysis harness so enemy behavior, attack patterns, formations, and difficulty curves can be tuned with quantitative evidence.

---

## 1. Current Architecture Strengths & Gaps

Void Squadron is already structurally close to supporting full run recording:
- `GameSimulation` (`src/void_squadron/core/state.py`) runs headless at a fixed 60 Hz (`FIXED_DT`).
- Player/AI inputs are already encapsulated in `InputFrame` (`src/void_squadron/entities/__init__.py`).
- Gameplay RNG streams are isolated in `SeededStreams` (`src/void_squadron/core/rng.py`).
- Content tuning is fingerprinted by `ContentBundle.content_hash` (`src/void_squadron/core/loader.py`).
- `ReplayMetadata` already exists in `src/void_squadron/persistence/store.py`.
- `compute_autoplay_input` (`src/void_squadron/systems/autopilot.py`) is pure Python and deterministic.

### Key Gaps Blocking Balance Analysis Today
1. **No causal attribution on hits/shots:** `ProjectileEntity` tracks `from_player` and `kind`, not which enemy archetype, attack pattern, or boss phase fired it. When `PLAYER_HIT` occurs, the recorded event does not identify whether the cause was a bullet vs. hull collision or which enemy/pattern was responsible.
2. **Bounded event bus:** `EventQueue(maxlen=256)` (`src/void_squadron/core/events.py`) drops events if a dense Veteran wave overflows it or if events are not drained every tick.
3. **Missing lifecycle & density signals:** Spawns, enemies escaping off-screen, missed pickups, near-misses, time-to-kill (TTK), and active bullet/enemy saturation are not emitted.
4. **Single idealized autopilot:** One zero-delay AI mixes its own quirks (e.g., corner behavior or panic bombing) with true enemy difficulty, making it hard to separate "AI mistake" from "unfair enemy pattern."

---

## 2. Simulation & Attribution Changes

### A. Projectile & Enemy Provenance
Files: `src/void_squadron/entities/__init__.py`, `src/void_squadron/patterns/__init__.py`, `src/void_squadron/core/state.py`

Add optional provenance fields to `ProjectileEntity` (with backwards-compatible defaults so existing tests continue passing):
- `source_entity_id: int = 0`
- `source_archetype: str = ""` (e.g., `"sniper"`, `"stage_boss"`)
- `source_pattern: str = ""` (e.g., `"telegraphed_beam"`, `"rotating_spiral"`)
- `source_phase: int = 0` (boss phase at fire time)
- `spawn_tick: int = 0`

Add lifecycle tracking fields to `EnemyEntity`:
- `spawn_tick: int = 0`
- `damage_taken: int = 0`

These allow exact calculation of **time-on-screen**, **time-to-kill**, and **lethal source attribution**.

### B. Unbounded Optional Telemetry Sink
Files: `src/void_squadron/core/telemetry.py` (new), `src/void_squadron/core/state.py`

Keep `EventQueue` lean for audio and particles, and add an optional `recorder: TelemetryRecorder | None = None` hook on `GameSimulation` (zero overhead when `None`).

#### Record Types
1. **`header`** (once per run):
   - `schema_version`, `content_hash`, `seed`, `difficulty`
   - `DifficultyProfile` and `SpawnDifficultyProfile` snapshots
   - `autopilot_policy` name and parameters (or `"human"`)
   - Summary snapshot of enemy, weapon, and formation definitions
2. **`event`** (exact tick, attributed):
   - `enemy_spawned`: `entity_id`, `archetype`, `faction`, `phase_label`, `x`, `y`, `hp`, `fire_cooldown`
   - `enemy_shot`: `entity_id`, `archetype`, `pattern`, `boss_phase`, `bullet_count`, `bullet_speed`
   - `enemy_hit`: `entity_id`, `archetype`, `damage`, `remaining_hp`, `shielded`
   - `enemy_destroyed`: `entity_id`, `archetype`, `ttl_alive_ticks`, `x`, `y`, `score`, `multiplier`
   - `enemy_escaped`: enemy exited bottom below `-80px` without being killed
   - `player_hit` / `shield_hit`: `cause` (`"bullet"` | `"collision"`), `source_archetype`, `source_pattern`, `source_phase`, `bullet_kind`, `bullet_age_ticks`, `x`, `y`
   - `near_miss`: enemy bullet passed within `PLAYER_HITBOX_RADIUS + margin` (e.g., `14px`) without hitting
   - `pickup_spawned` / `pickup_collected` / `pickup_missed`
   - `bomb_used`: `bullets_cleared`, `enemies_damaged`, `enemies_killed`, `trigger_reason`
   - `boss_phase` / `boss_defeated` / `stage_enter` / `stage_clear` / `game_over`
3. **`sample`** (periodic snapshot every `N` ticks, e.g., every 6–15 ticks / 4–10 Hz):
   - Player state: `(x, y)`, velocity, lives, bombs, weapon/tier, shield timer, roll timer, focus flag
   - Entity counts: active enemies by archetype, active enemy bullets, active player bullets (compared against `MAX_ENEMIES=80` and `MAX_ENEMY_BULLETS=250`)
   - **Local threat density:** enemy bullets within `60px` and `120px` of player
   - **Escape-corridor openness:** fraction of horizontal lanes at `player.y` (e.g., 12 bins across safe playfield) free of incoming bullets arriving within the next `0.4s`
   - **Stage downtime:** whether `len(enemies) == 0` outside intro/clear phases

---

## 3. Deterministic Replay & Telemetry Storage Format

Store two gzipped files per recorded run (extending `ReplayMetadata` in `src/void_squadron/persistence/store.py`):

1. **`<run_id>.replay.json.gz`** (compact input replay, ~10–30 KB per stage):
   - Metadata: `version`, `content_hash`, `seed`, `difficulty`, `autopilot_policy`, `ticks`, `score`, `stage_reached`, `outcome`
   - Run-length-encoded `InputFrame` stream (quantized movement + boolean bitfield for `fire`/`focus`/`roll_or_bomb`)
   - Checkpoint `state_hash()` every 60 ticks to detect determinism drift across code changes
2. **`<run_id>.telemetry.jsonl.gz`** (streaming JSON Lines):
   - Line 1: `header`
   - Subsequent lines: `event` and `sample` records

Because replays capture `seed + content_hash + inputs`, any run can be re-executed under slightly modified JSON tuning or replayed visually in `VoidSquadronWindow`.

---

## 4. Parameterized Autopilot Skill Profiles

File: `src/void_squadron/systems/autopilot.py`

Refactor `compute_autoplay_input` into a configurable `AutopilotPolicy` dataclass + stateful `AutopilotAgent`:

| Profile | Reaction Delay | Threat Lookahead | Focus Micro-Dodge | Pickup Greed | Analysis Purpose |
|---|---|---|---|---|---|
| `novice` | 12–18 ticks (ring buffer) | Short (`80px`) | Low | High (takes risks) | Casual fairness & early readability |
| `arcade_player` | 6–10 ticks | Medium (`130px`) | Moderate | Medium | Target baseline player experience |
| `expert` | 2–4 ticks | Long (`170px`) + predictive | High | Selective | Veteran ceiling & score optimization |
| `oracle_probe` | 0 ticks | Full velocity projection | Optimal lane search | Low | Detect mathematically unavoidable patterns |

Key upgrades:
- **Velocity-based interception:** Project bullet positions `(b.x + b.vx * t, b.y + b.vy * t)` over the next `~0.5s` instead of relying solely on current radial distance.
- **Isolated autopilot RNG:** If injecting human-like jitter/mistakes, use a dedicated RNG stream so `SeededStreams` gameplay determinism remains untouched.
- **Decision annotations:** Emit optional decision tags (`dodge_lance`, `seek_pickup`, `track_boss`, `panic_bomb`, `idle_patrol`) into telemetry so AI failures can be separated from pattern unfairness.

---

## 5. Headless Batch Runner & Balance Analyzer

### CLI Extensions (`src/void_squadron/__main__.py`)
- `--record <dir>` — record replay and telemetry for a graphical or headless run.
- `--replay <path>` — play back a saved `.replay.json.gz` in the desktop window.
- `--autopilot-profile <novice|arcade_player|expert|oracle_probe>` — select AI skill level.
- `--batch <N> --seed-start <S> --max-stages <M>` — run `N` headless simulations across seeds/difficulties/profiles in parallel via `multiprocessing`.

### Analyzer Tool (`tools/analyze_runs.py`)
Reads directories of `*.telemetry.jsonl.gz` and outputs Markdown/JSON (and optional CSV) covering:
- **Lethality by source:** hits and deaths per archetype, `fire_pattern`, `bullet_kind`, and boss phase — normalized as `kill share / spawn share` to immediately spot overtuned units.
- **Unfairness detector:** percentage of hits where `escape_corridor_openness == 0`, `time_to_impact < 0.25s`, or `oracle_probe` also got hit.
- **Pacing & tension curve:** near-misses per minute, threat density across Act I → Act II → Mini-boss → Act III → Boss, downtime percentage, and frequency of hitting `MAX_ENEMIES` / `MAX_ENEMY_BULLETS`.
- **Enemy effectiveness:** mean/p90 TTK, **escape rate** (`escaped / spawned`), and player shot accuracy.
- **Spatial heatmaps:** binned `(x, y)` grids of player positions, deaths, and enemy hits (reveals dead corners, spawn-trap zones, and dominant camping spots).
- **Difficulty curve verification:** side-by-side matrix confirming `casual` > `arcade` > `veteran` in survival time and stage-clear rate while `veteran` delivers higher peak intensity and score potential.
- **Regression diff mode:** compare `baseline/` vs. `candidate/` telemetry directories after editing `enemies.json` or `formations.json`.

---

## 6. Optional Visual Replay & Debug Overlay

File: `src/void_squadron/app/window.py`

During `--replay` or auto-play playback:
- Playback controls: pause, single-frame step, speed multiplier (`0.5×`, `1×`, `4×`).
- Toggleable debug overlay (`F3`):
  - Bullet velocity rays and predicted danger lanes at `player.y`.
  - True hitbox vs. sprite outline + archetype/pattern label.
  - Live `escape_corridor_openness` and local threat density readout.
  - Freeze-frame on death highlighting the exact lethal projectile/enemy, its pattern, and its age.

---

## 7. Phased Rollout Plan

1. **Phase 1 — Attribution & Recorder:** Projectile/enemy provenance, optional unbounded `TelemetryRecorder`, and single-run `--record` output.
2. **Phase 2 — Skill Profiles & Batch Runner:** `AutopilotPolicy` / `AutopilotAgent` (reaction-delay buffer + predictive dodging) and parallel `--batch` CLI.
3. **Phase 3 — Analyzer & Diff Mode:** `tools/analyze_runs.py` generating lethality, escape-rate, unfairness, pacing, heatmap, and `baseline` vs. `candidate` reports.
4. **Phase 4 — Visual Replay & Overlay:** `--replay` playback with scrub/speed controls and `F3` debug overlay.

---

## 8. Open Decisions Needed Before Implementation

Please confirm preferences on these choices before starting Phase 1:

1. **Output Format & Dependencies**
   - *Decision:* Keep everything pure Python stdlib (`json`/`jsonl` + `gzip`) vs. add Parquet/SQLite/DuckDB/matplotlib for analysis & plots?
   - *Recommended:* Start with stdlib `.jsonl.gz` + Markdown/JSON/CSV reports (zero new runtime dependencies, works in CI and headless environments).
2. **Replay Recording Scope (Human vs. Autopilot)**
   - *Decision:* Should `--record` record only headless autopilot runs, or also let human players opt into recording graphical runs (for bug repros and comparing human vs. AI death patterns)?
   - *Recommended:* Build the recorder on `GameSimulation` so both headless autopilot and graphical human runs work identically with the same format.
3. **Telemetry Sampling Rate & Storage Budget**
   - *Decision:* How often to emit periodic `sample` snapshots (`4 Hz` / every 15 ticks vs. `10 Hz` / every 6 ticks vs. every tick)?
   - *Recommended:* `6 Hz` (every 10 ticks) by default, configurable via CLI flag (`--sample-every`). Full event stream stays exact at 60 Hz.
4. **What Counts as "Near-Miss" and "Unfair Hit"?**
   - *Decision:* Confirm threshold definitions:
     - Near-miss radius: e.g., `PLAYER_HITBOX_RADIUS + 14px` (default `19px`).
     - Unfair-hit window: e.g., `escape_corridor_openness == 0` **or** bullet `time_to_impact < 0.25s`.
   - *Recommended:* Make both configurable constants in `tools/analyze_runs.py` so thresholds can be adjusted retroactively on existing logs without re-running simulations.
5. **Autopilot Determinism vs. Realistic Noise**
   - *Decision:* Should `novice` / `arcade_player` profiles be purely deterministic (reaction delay + parameterized weights) or include controlled random jitter?
   - *Recommended:* Purely deterministic by default for reproducible `baseline` vs. `candidate` diffs, with an optional `--autopilot-noise` flag using an isolated RNG stream.
6. **Target Balance Criteria ("Ideal Level of Challenge")**
   - *Decision:* What quantitative targets define balanced `casual`, `arcade`, and `veteran` modes? For example:
     - Expected Stage 1 clear rate per profile (`arcade_player` clears ~70–85% of Casual, ~45–65% of Arcade, ~15–30% of Veteran).
     - Max acceptable `escape_rate` for regular enemies (e.g., `< 35%`).
     - Max acceptable `kill share / spawn share` ratio before flagging an enemy/pattern as overtuned (e.g., `> 2.5×`).
     - Target bomb usage and average stage duration.
7. **Storage Location & Retention**
   - *Decision:* Where should recordings live by default (`./recordings/` gitignored, vs. OS user data dir via `platformdirs`, vs. explicit `--record <dir>` only)?
   - *Recommended:* Explicit `--record <dir>` (defaulting to `./recordings/` when omitted and gitignored) so large batch sweeps never pollute the repository or user save data.
8. **CI Integration & Speed Budget**
   - *Decision:* Should CI run a small fast headless balance smoke check (e.g., 5 seeds × 3 difficulties, asserting zero unavoidable spawn traps and valid difficulty ordering) or keep batch sweeps manual/local only?
   - *Recommended:* Keep full sweeps manual/local via `uv`, with a lightweight 3-seed determinism/recorder test in `pytest`.
9. **Visual Replay & Debug Overlay Scope**
   - *Decision:* Is CLI + Markdown/JSON reporting enough initially, or do you want Phase 4's in-window `--replay` playback and `F3` danger-lane overlay included in the initial implementation?
   - *Recommended:* Ship Phases 1–3 first to gather data quickly, then add Phase 4 if visual debugging of specific unfair deaths is needed.

### Confirmed Decisions (Implemented)
- **Output format & dependencies:** Pure stdlib `jsonl.gz` and Markdown/JSON/CSV reports (zero new runtime dependencies).
- **Recording scope:** Both headless autopilot sweeps and graphical human/auto-play runs share `TelemetryRecorder`.
- **Sampling rate:** Every 10 ticks (`6 Hz`) by default, configurable via `--sample-every`.
- **Autopilot determinism:** Purely deterministic by default, with optional `--autopilot-noise` using an isolated RNG stream.
- **Scope:** All Phases 1–4 implemented, including visual `--replay` playback and the toggleable `F3` debug overlay.
- **Testing & CI:** Manual local balance sweeps via `--batch` + `tools/analyze_runs.py`, plus lightweight recorder/replay determinism tests in `pytest`.
- **Defaults applied:** Near-miss margin `PLAYER_HITBOX_RADIUS + 14px`, unfair hit threshold `openness == 0` or preceding sample `min_tti < 0.25s`, batch default output `./recordings/` (gitignored), exact IEEE-754 float RLE inputs for bit-exact replay hashes.
