# Void Squadron Code Guide

Welcome to the **Void Squadron** codebase onboarding guide. This document provides a task-oriented guide for developers looking to navigate, extend, or debug the game.

---

## 1. Onboarding & Repository Map

```mermaid
graph TD
    A[Repository Root] --> B[src/void_squadron/]
    A --> C[tests/unit/]
    A --> D[content/ JSON Data]
    A --> E[docs/ Documentation]
    
    B --> B1[core/ (Simulation State & RNG)]
    B --> B2[entities/ (Dataclasses)]
    B --> B3[patterns/ (Movement & Emitters)]
    B --> B4[systems/ (Collision & Autopilot)]
    B --> B5[generation/ (Stage & Background)]
    B --> B6[rendering/ (BackgroundRenderer)]
    B --> B7[audio/ (Synth & Sequencer)]
    B --> B8[app/ (Arcade Window & UI)]
```

---

## 2. Common Development Tasks

### Task A: Adding a New Enemy Archetype
1. **Define JSON Data:** Open `content/enemies.json` and add your new enemy archetype with HP, speed, score, drop weight, and firing pattern specification.
2. **Implement Firing Pattern:** If your enemy requires a custom bullet pattern, add the pattern handler in `src/void_squadron/patterns/`.
3. **Verify Validation:** Run content validation to ensure your new enemy passes schema checks.

### Task B: Adding a New Weapon or Power-Up
1. **Configure Content:** Update `content/weapons.json` or `content/pickups.json`.
2. **Implement Firing Logic:** Modify `src/void_squadron/systems/weapons.py` to handle the new weapon firing mechanics and projectile characteristics.
3. **Handle State & Collisions:** Ensure `GameSimulation` updates projectile movement and collision resolution.

### Task C: Customizing Background Parallax & Celestial Features
1. **Explore `src/void_squadron/generation/background.py`:** Adjust `BackgroundDirector` chunk generation rules, planet sizing constraints, or moon count probabilities.
2. **Modify Rendering in `src/void_squadron/rendering/background_view.py`:** Update `BackgroundRenderer` to alter planet shaders, star warp streaking speed thresholds, or horizontal parallax coupling coefficients.

---

## 3. Game Loop & Simulation Execution Flow

```mermaid
sequenceDiagram
    participant Window as VoidSquadronWindow
    participant Sim as GameSimulation
    participant Bg as BackgroundDirector
    participant Coll as CollisionSystem

    Window->>Sim: step(input_frame, dt)
    Sim->>Bg: update(dt, player_x, warp_factor)
    Sim->>Sim: _process_spawns(dt)
    Sim->>Sim: _update_player(input, dt)
    Sim->>Sim: _update_enemies(dt)
    Sim->>Sim: _update_projectiles(dt)
    Sim->>Coll: _resolve_collisions()
    Sim->>Window: drain_events() & render frame
```
