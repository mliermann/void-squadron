# Void Squadron Code Reference

This document provides a comprehensive technical reference for all modules, classes, and subsystems comprising the Void Squadron codebase.

---

## 1. Core Simulation (`src/void_squadron/core/`)

```mermaid
classDiagram
    class GameSimulation {
        +int seed
        +Difficulty difficulty
        +int tick
        +int stage_index
        +int score
        +GamePhase phase
        +PlayerState player
        +list enemies
        +list projectiles
        +list pickups
        +BackgroundDirector background
        +start_run(seed)
        +step(inp, dt)
        +state_hash() str
    }

    class BackgroundDirector {
        +SeededStreams streams
        +BiomeDef biome
        +float scroll_y
        +float player_offset_x
        +float warp_factor
        +update(dt, scroll_speed, player_x, warp_factor)
        +parallax_x_for_layer(base_x, speed_mult)
        +chunks_for_layer(speed_mult)
    }

    class EventQueue {
        +emit(event)
        +drain() list
    }

    GameSimulation --> BackgroundDirector : controls
    GameSimulation --> EventQueue : records events
```

### Key Submodules:
- **`state.py`**: Houses `GameSimulation`, `GamePhase`, `Difficulty`, and profile management.
- **`rng.py`**: Manages `SeededStreams` producing isolated deterministic random streams for encounters, drops, background generation, and audio synthesis.
- **`loader.py`**: Validates and loads JSON content bundles (`ContentBundle`, `BiomeDef`, etc.) with strict schema checking.
- **`telemetry.py`**: Provides `TelemetryRecorder`, `ReplayBundle`, and `compute_threat_metrics` for AI autopilot and gameplay balance analysis.

---

## 2. Entities (`src/void_squadron/entities/`)

- **`PlayerState`**: Tracks position (`x`, `y`), velocity (`vx`, `vy`), lives, bombs, health, shield timer, and weapon selection.
- **`EnemyEntity`**: Represents enemies with archetype ID, faction, health, position, movement pattern, phase, and teardown/telegraph timers.
- **`ProjectileEntity`**: Represents bullets, lasers, and proximity mines with causal provenance (`source_entity_id`, `source_archetype`, `source_pattern`, `source_phase`, `spawn_tick`), pierce status, and glance tracking (`glanced_asteroids`).
- **`PickupEntity`**: Represents collectible power-ups (shields, bombs, extra weapons, score bonuses).

---

## 3. Systems & AI (`src/void_squadron/systems/`)

- **`collision.py`**: Implements swept circle-segment collision detection and distance calculations.
- **`weapons.py`**: Handles weapon firing emission and pity-timer drop tables.
- **`autopilot.py`**: Implements `AutopilotAgent` supporting multiple policy profiles (`novice`, `arcade_player`, `expert`, `oracle_probe`) with reaction buffering and noise.

---

## 4. Generation & Rendering (`src/void_squadron/generation/` & `rendering/`)

- **`stage_director.py`**: Schedules stage progression and wave spawning intervals across Act I through Boss encounters.
- **`background.py`**: Manages deterministic chunk generation of star fields, galaxy/nebula patches, scaled planets and moons, and asteroid clusters.
- **`planet_tex.py`**: Procedurally generates 96×96 RGBA terrestrial planet textures.
- **`rendering/background_view.py`**: Implements `BackgroundRenderer` managing the 4-pass celestial background rendering pipeline with horizontal parallax coupling and hyperjump warp streaking.

---

## 5. Application & GUI (`src/void_squadron/app/`)

- **`window.py`**: Implements `VoidSquadronWindow` inheriting from `arcade.Window`. Manages resizable viewports, letterboxing, audio streaming, input mapping, replay playback, HUD rendering, and debug overlays.
