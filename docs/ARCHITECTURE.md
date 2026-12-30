# Void Squadron Architecture

## Module Separation

- `core/` — Constants, fixed-step `GameSimulation`, `EventQueue`, validated JSON loader, pure-stdlib `telemetry.py` (`TelemetryRecorder`, `ReplayBundle`, `compute_threat_metrics`, bit-exact RLE input encoding), and four labelled deterministic RNG streams (`encounters`, `drops`, `background`, `audio`). Zero `arcade.Window` imports.
- `entities/` — Typed dataclasses (`InputFrame`, `PlayerState`, `EnemyEntity` with `spawn_tick`/`damage_taken`, `BossComponent`, `ProjectileEntity` with `source_entity_id`/`source_archetype`/`source_pattern`/`source_phase`/`spawn_tick`/`near_missed`, `PickupEntity`).
- `patterns/` — Declarative enemy movement primitives and safe-corridor projectile emitters propagating causal provenance onto emitted projectiles.
- `systems/` — Swept segment-circle collision detection, data-driven weapon firing / pity-timer drop tables, and `AutopilotAgent` parameterized skill profiles (`novice`, `arcade_player`, `expert`, `oracle_probe`) with reaction-delay buffering and isolated optional noise RNG.
- `generation/` — Seeded `StageDirector` (INTRO -> ACT I -> ACT II -> MINI-BOSS -> RECOVERY -> ACT III -> BOSS) with `Casual` / `Arcade` / `Veteran` difficulty scaling and continuous chunk-based `BackgroundDirector` (multi-variant planets, rotating shrunk asteroids, sparse nebulae).
- `audio/` — Deterministic NumPy 44.1 kHz 16-bit PCM WAV SFX synthesizer and constrained space-synth music stem generator with seamless bar crossfades.
- `persistence/` — Versioned atomic JSON writes with `.bak` backups under `platformdirs` app data paths.
- `app/` — Arcade 3.3.3 resizable window, integer-friendly scaling, sci-fi pixel HUD with icon gauges, live muted attract mode & explicit auto-play, keyboard/gamepad/mouse adapters, `--replay` playback with checkpoint verification, and toggleable `F3` danger-lane/threat debug overlay.
- `tools/` — Content validator (`validate_content.py`) and pure-stdlib balance telemetry analyzer / diff reporter (`analyze_runs.py`).

## Determinism, Telemetry & Budgets

Every tick advances at `dt = 1/60` with catch-up capped at 5 steps. Hard caps keep dense screens fair and fast: `<= 250` enemy bullets, `<= 160` player bullets, `<= 80` enemies, `<= 400` cosmetic particles, and `>= 0.6s` minimum telegraph warning lead time.

When a `TelemetryRecorder` is attached (headless `--batch`, `--headless --record`, or graphical `--record`), `GameSimulation` writes an unbounded gzipped JSONL event & periodic sample stream (`.telemetry.jsonl.gz`, default 6 Hz / every 10 ticks) alongside a bit-exact RLE input replay bundle (`.replay.json.gz`) containing periodic `state_hash()` checkpoints and the `ContentBundle.content_hash`. Recording has zero overhead when `recorder is None`.

### Telemetry Threat Metrics
`compute_threat_metrics(...)` is shared between periodic telemetry sampling, hit attribution, and the live `F3` graphical overlay:
- Nearby enemy bullet counts (`b60`, `b120` radii)
- Horizontal escape-corridor openness across 12 lanes at `player.y` (0.40s lookahead)
- Shortest predicted `min_tti`
- Note: `tools/analyze_runs.py` evaluates unfair `min_tti` against the **preceding** telemetry sample so a colliding bullet's self-impact `0.000s` value does not misclassify dodgeable hits as unfair.
