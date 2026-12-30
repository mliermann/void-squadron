# Void Squadron Architecture

Void Squadron is built with a strictly decoupled architecture separating **deterministic headless simulation logic** from **graphical Arcade rendering** and **procedural asset generation**.

## Architectural Overview

```mermaid
graph TD
    A[Input / Autopilot / Replay] --> B[GameSimulation (Fixed 60 Hz Step)]
    B --> C[StageDirector & Content Bundle]
    B --> D[BackgroundDirector & Parallax]
    B --> E[EntityManager & Collision Systems]
    B --> F[EventQueue & TelemetryRecorder]
    
    subgraph Rendering & Presentation Layer
        G[VoidSquadronWindow (Arcade 3.3.3)] --> H[BackgroundRenderer (Background View)]
        G --> I[Entity Sprites & Particle FX]
        G --> J[Sci-Fi Pixel HUD & Debug Overlay]
    end

    B -->|State & Events| G
    D -->|Chunks & Parallax Offset| H
```

---

## Module Breakdown

- **`core/`** — Constants, fixed-step `GameSimulation` state machine, `EventQueue`, validated JSON loader, pure-stdlib telemetry (`TelemetryRecorder`, `ReplayBundle`, `compute_threat_metrics`), and four labelled deterministic RNG streams (`encounters`, `drops`, `background`, `audio`). Zero `arcade.Window` dependencies.
- **`entities/`** — Typed dataclasses (`InputFrame`, `PlayerState`, `EnemyEntity`, `BossComponent`, `ProjectileEntity` with causal provenance and glance tracking, `PickupEntity`).
- **`patterns/`** — Declarative enemy movement primitives and safe-corridor projectile emitters propagating causal provenance onto emitted projectiles.
- **`systems/`** — Swept segment-circle collision detection, data-driven weapon firing / pity-timer drop tables, and `AutopilotAgent` parameterized skill profiles (`novice`, `arcade_player`, `expert`, `oracle_probe`).
- **`generation/`** — Seeded `StageDirector` stage schedules with difficulty scaling and continuous chunk-based `BackgroundDirector` managing multi-variant planets, orbiting moons, galaxy/nebula patches, and asteroid clusters.
- **`rendering/`** — Dedicated `BackgroundRenderer` managing chunked 4-pass celestial rendering (nebulae/galaxies, multi-speed stars with hyperjump warp streaking, dynamically lit planets with axial rotation and moon depths, and rotating asteroid clusters).
- **`audio/`** — Deterministic NumPy 44.1 kHz 16-bit PCM WAV SFX synthesizer and constrained space-synth music stem generator with seamless bar crossfades.
- **`persistence/`** — Versioned atomic JSON writes with `.bak` backups under `platformdirs` app data paths.
- **`app/`** — Arcade 3.3.3 resizable window, uniform letterboxing, sci-fi pixel HUD with icon gauges, live attract mode & auto-play, keyboard/gamepad/mouse adapters, `--replay` playback with checkpoint verification, and toggleable `F3` danger-lane/threat debug overlay.
- **`tools/`** — Content validator (`validate_content.py`) and pure-stdlib balance telemetry analyzer / diff reporter (`analyze_runs.py`).

---

## Determinism, Telemetry & Budgets

Every simulation step advances at fixed `dt = 1/60` with catch-up capped at 5 steps. Hard caps keep dense screens fair and responsive: `<= 250` enemy bullets, `<= 160` player bullets, `<= 80` enemies, and `<= 400` cosmetic particles.

When a `TelemetryRecorder` is attached, `GameSimulation` records gzipped JSONL event streams and periodic samples alongside RLE input replay bundles (`.replay.json.gz`) containing periodic `state_hash()` checkpoints and `ContentBundle.content_hash`.
