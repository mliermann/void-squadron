# Void Squadron Architecture

## Module Separation

- `core/` — Constants, fixed-step `GameSimulation`, `EventQueue`, validated JSON loader, and four labelled deterministic RNG streams (`encounters`, `drops`, `background`, `audio`). Zero `arcade.Window` imports.
- `entities/` — Typed dataclasses (`InputFrame`, `PlayerState`, `EnemyEntity`, `BossComponent`, `ProjectileEntity`, `PickupEntity`).
- `patterns/` — Declarative enemy movement primitives and safe-corridor projectile emitters.
- `systems/` — Swept segment-circle collision detection and data-driven weapon firing / pity-timer drop tables.
- `generation/` — Seeded `StageDirector` (INTRO -> ACT I -> ACT II -> MINI-BOSS -> RECOVERY -> ACT III -> BOSS) and chunk-based `BackgroundDirector`.
- `audio/` — Deterministic NumPy 44.1 kHz 16-bit PCM WAV SFX synthesizer and constrained space-synth music stem generator with seamless bar crossfades.
- `persistence/` — Versioned atomic JSON writes with `.bak` backups under `platformdirs` app data paths.
- `app/` — Arcade 3.3.3 resizable window, integer-friendly scaling, keyboard/gamepad input adapters, and nearest-neighbor sprite rendering.

## Determinism & Budgets

Every tick advances at `dt = 1/60` with catch-up capped at 5 steps. Hard caps keep dense screens fair and fast: `<= 250` enemy bullets, `<= 160` player bullets, `<= 80` enemies, `<= 400` cosmetic particles, and `>= 0.6s` minimum telegraph warning lead time.
