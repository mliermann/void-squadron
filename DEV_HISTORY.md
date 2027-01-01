# Void Squadron — Development & Refinement History

This document chronicles the design, implementation, and refinement stages that produced the current production state of **Void Squadron**, an original late-1980s vertical-scrolling space shooter built with Python 3.12 and Python Arcade 3.3.3.

---

## 1. High-Level Chronological Evolution

```mermaid
gitgraph
    commit id: "v0.1: Architecture & Packaging (uv, 60Hz headless sim, PRNG streams)"
    commit id: "v0.2: Combat Core (10 archetypes, patterns, 4-pass parallax cosmos)"
    commit id: "v0.3: Audio Synth & Persistence (NumPy WAV, Markov synth, atomic JSON)"
    commit id: "v0.4: Telemetry & Autopilot (120-run sweeps, AI agents, balance v1-v3)"
    branch audio-and-lifecycle
    checkout audio-and-lifecycle
    commit id: "v0.5: Audio Stems & Death Loop (OGG playlist, invuln respawn, volume UI)"
    checkout main
    merge audio-and-lifecycle id: "Merge: Polish Pass"
    branch asset-integration
    checkout asset-integration
    commit id: "v0.6: Sprite Manifest (24 enemy engines, pickups, damaged hulls, shields)"
    commit id: "v0.7: Procedural Bullets (User feedback: vector bullets reinstated)"
    checkout main
    merge asset-integration id: "Merge: Hybrid FX Engine"
    branch warp-and-viewer
    checkout warp-and-viewer
    commit id: "v0.8: Isolated Warp (Strict player-only stage warp, entity flush)"
    commit id: "v0.9: Live Asset Viewer (uv run void-squadron-viewer, role overrides)"
    checkout main
    merge warp-and-viewer id: "v1.0: Current Production State"
```

---

## 2. Phase-by-Phase Technical History

### Stage 1: Architectural Foundation & Headless Determinism (Phase 0 – 1)

#### Objective
Establish a clean, modern Python 3.12+ package managed by `uv` with a hard architectural boundary between **deterministic game simulation** and **Arcade graphical presentation**.

#### Implementation & Architecture
- **Headless 60 Hz Simulation (`src/void_squadron/core/state.py`):** The entire combat state, collision engine, entity lifecycle, and scoring economy run without importing `arcade` or requiring an OpenGL context.
- **Isolated PRNG Streams (`src/void_squadron/core/prng.py`):** Derived from a master seed and partitioned into four independent seeded streams (`encounters`, `drops`, `background`, `audio`). Visual or acoustic changes never alter enemy movement, drop timings, or combat outcomes.
- **Deterministic Checksums (`state_hash()`):** State serialization produces a cryptographic hash of all positions, velocities, HP, and game counters at each tick, allowing bit-exact replay validation.
- **Swept Collision Detection (`src/void_squadron/systems/collision.py`):** Fast-moving bullets use swept segment-circle intersections to completely prevent tunneling through thin hitboxes at high speeds.

<div align="center">

```xml
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 820 280" width="100%" height="auto" style="max-width: 820px; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;">
  <defs>
    <linearGradient id="bgGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#090d16" />
      <stop offset="100%" stop-color="#0f172a" />
    </linearGradient>
    <linearGradient id="simGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#1e293b" />
      <stop offset="100%" stop-color="#0f172a" />
    </linearGradient>
    <linearGradient id="renderGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#1e1b4b" />
      <stop offset="100%" stop-color="#0f172a" />
    </linearGradient>
    <filter id="glow" x="-20%" y="-20%" width="140%" height="140%">
      <feGaussianBlur stdDeviation="3" result="blur" />
      <feComposite in="SourceGraphic" in2="blur" operator="over" />
    </filter>
  </defs>

  <!-- Background Canvas -->
  <rect width="820" height="280" rx="12" fill="url(#bgGrad)" stroke="#334155" stroke-width="1.5" />

  <!-- Simulation Boundary Box -->
  <rect x="25" y="30" width="365" height="220" rx="8" fill="url(#simGrad)" stroke="#0284c7" stroke-width="1.5" />
  <text x="40" y="55" fill="#38bdf8" font-size="14" font-weight="700" letter-spacing="1">DETERMINISTIC SIMULATION CORE</text>
  <text x="40" y="73" fill="#94a3b8" font-size="11">Zero Arcade/GUI dependencies · Fixed 60 Hz dt</text>

  <!-- Sim Components -->
  <rect x="40" y="90" width="160" height="42" rx="5" fill="#1e293b" stroke="#475569" stroke-width="1" />
  <text x="50" y="110" fill="#f8fafc" font-size="11" font-weight="600">GameSimulation</text>
  <text x="50" y="123" fill="#64748b" font-size="9">Tick state &amp; entity lists</text>

  <rect x="215" y="90" width="160" height="42" rx="5" fill="#1e293b" stroke="#475569" stroke-width="1" />
  <text x="225" y="110" fill="#f8fafc" font-size="11" font-weight="600">Seeded PRNG Streams</text>
  <text x="225" y="123" fill="#64748b" font-size="9">encounters / drops / bg</text>

  <rect x="40" y="145" width="160" height="42" rx="5" fill="#1e293b" stroke="#475569" stroke-width="1" />
  <text x="50" y="165" fill="#f8fafc" font-size="11" font-weight="600">Swept Collisions</text>
  <text x="50" y="178" fill="#64748b" font-size="9">Segment-circle / no tunnel</text>

  <rect x="215" y="145" width="160" height="42" rx="5" fill="#1e293b" stroke="#475569" stroke-width="1" />
  <text x="225" y="165" fill="#f8fafc" font-size="11" font-weight="600">EventQueue &amp; Hashing</text>
  <text x="225" y="178" fill="#64748b" font-size="9">state_hash() / telemetry</text>

  <rect x="40" y="200" width="335" height="35" rx="5" fill="#0f172a" stroke="#0284c7" stroke-dasharray="3 3" />
  <text x="207" y="222" fill="#38bdf8" font-size="11" font-weight="600" text-anchor="middle">AutopilotAgent / InputFrame / Replay Playback</text>

  <!-- Arrow Transition -->
  <path d="M 395 140 L 420 140" stroke="#f59e0b" stroke-width="2.5" marker-end="url(#arrow)" />
  <circle cx="410" cy="140" r="14" fill="#1e293b" stroke="#f59e0b" stroke-width="1.5" />
  <text x="410" y="144" fill="#fbbf24" font-size="10" font-weight="800" text-anchor="middle">60Hz</text>

  <!-- Presentation Boundary Box -->
  <rect x="430" y="30" width="365" height="220" rx="8" fill="url(#renderGrad)" stroke="#a855f7" stroke-width="1.5" />
  <text x="445" y="55" fill="#c084fc" font-size="14" font-weight="700" letter-spacing="1">PRESENTATION &amp; ARCADE LAYER</text>
  <text x="445" y="73" fill="#94a3b8" font-size="11">Arcade 3.3.3 Window · OpenGL · Audio Playback</text>

  <!-- Render Components -->
  <rect x="445" y="90" width="160" height="42" rx="5" fill="#2e1065" stroke="#6b21a8" stroke-width="1" />
  <text x="455" y="110" fill="#f8fafc" font-size="11" font-weight="600">VoidSquadronWindow</text>
  <text x="455" y="123" fill="#c084fc" font-size="9">Input adapters / scaling</text>

  <rect x="620" y="90" width="160" height="42" rx="5" fill="#2e1065" stroke="#6b21a8" stroke-width="1" />
  <text x="630" y="110" fill="#f8fafc" font-size="11" font-weight="600">BackgroundRenderer</text>
  <text x="630" y="123" fill="#c084fc" font-size="9">4-pass chunked celestial</text>

  <rect x="445" y="145" width="160" height="42" rx="5" fill="#2e1065" stroke="#6b21a8" stroke-width="1" />
  <text x="455" y="165" fill="#f8fafc" font-size="11" font-weight="600">Hybrid Visual FX</text>
  <text x="455" y="178" fill="#c084fc" font-size="9">Sprite ships + vector bullets</text>

  <rect x="620" y="145" width="160" height="42" rx="5" fill="#2e1065" stroke="#6b21a8" stroke-width="1" />
  <text x="630" y="165" fill="#f8fafc" font-size="11" font-weight="600">Audio Cache &amp; Synth</text>
  <text x="630" y="178" fill="#c084fc" font-size="9">OGG stems + NumPy SFX</text>

  <rect x="445" y="200" width="335" height="35" rx="5" fill="#180d33" stroke="#a855f7" stroke-dasharray="3 3" />
  <text x="612" y="222" fill="#e9d5ff" font-size="11" font-weight="600" text-anchor="middle">Pixel HUD · Icon Gauges · Danger Lanes (F3)</text>
</svg>
```

</div>

---

### Stage 2: Content Grammar, Flight Formations & Procedural Cosmos (Phase 2 – 3)

#### Objective
Build out the vertical shoot-em-up gameplay grammar inspired by classic 1980s titles (*1942*, *1943*, *World Wars*), with distinct enemy archetypes, declarative flight paths, weapon tiers, and infinite celestial parallax.

#### Implementation & Architecture
- **Validated JSON Content Bundle (`src/void_squadron/content/`):**
  - **10 Enemy Archetypes:** `scout`, `interceptor`, `bomber`, `sniper`, `swarm_drone`, `shield_carrier`, `mine_layer`, `elite_ace`, `mini_boss`, and `stage_boss`.
  - **3 Factions:** Kla'ed (aggressive direct fire), Nairan (high-tech energy beams and precision bolts), Nautolan (plasma waves and mines).
  - **10 Weapon Upgrades & Pickups:** `primary_laser`, `spread_shot`, `rapid_pulse`, `piercing_beam`, `homing_missiles`, `shield` (Aegis), `bomb`, `speed_boost`, `repair` (extra life), `score_bonus`.
  - **Content Hashing:** Strict schema validation computes `content_hash="3dd86221a3620cd4"` to detect data tampering or replay divergence.
- **Declarative Flight & Firing Primitives (`src/void_squadron/patterns/`):**
  - Movement: `straight`, `sine_wave`, `dive_sweep`, `swoop_flank`, `escort_hover`, `bezier_spline`.
  - Firing: `aimed_single`, `aimed_volley`, `fan_three`, `radial_eight`, `spiral_alternating`, `lance_beam`, `cluster_burst`.
  - Safe-corridor guarantees ensure screen pressure never becomes impossible bullet walls.
- **4-Pass Celestial Background Director (`src/void_squadron/generation/background.py`):**
  - Deterministic chunking across 6 biomes: `cobalt_nebula`, `asteroid_belt`, `orbital_graveyard`, `crimson_ion_storm`, `emerald_frontier`, `abyssal_rift`.
  - 4 layers: deep space nebulae & spiral galaxies, multi-speed star parallax with hyperjump warp streaking, procedural moons, and rotating asteroid clusters.

---

### Stage 3: Offline Audio Synthesis & Resilient Persistence (Phase 4 – 5)

#### Objective
Provide genre-appropriate chiptune and space-synth music and sound effects without requiring proprietary runtime audio engines or heavy asset downloads, alongside corruption-proof local storage.

#### Implementation & Architecture
- **Pure-NumPy Offline Audio Synthesizer (`src/void_squadron/audio/synth.py`):**
  - Generates 16-bit 44.1 kHz PCM WAV files ahead of time at build/cache time.
  - Multi-waveform oscillators (sine, triangle, band-limited pulse/square, sawtooth) with ADSR envelope shapers, frequency modulation (FM bell), resonant low-pass filters, pitch sweeps, and filtered white noise.
- **Dynamic Intensity Space-Synth Composition (`src/void_squadron/audio/sequencer.py`):**
  - Seeded Markov chord progressions and melodic voice leading.
  - Generates seamless stems across 4 combat phases: `calm` (104 BPM), `wave` (122 BPM), `mini_boss` (132 BPM), and `boss` (140 BPM).
- **Atomic Persistence Store (`src/void_squadron/persistence/store.py`):**
  - Stores high scores and user preferences using temporary file writes + atomic filesystem renames (`os.replace`).
  - Automatically maintains `.bak` backups under platform-standard directories (`platformdirs`), recovering gracefully from unexpected crashes.

---

### Stage 4: AI Autopilot, Replay Bundles & 120-Run Telemetry Sweeps (Phase 6 – 7)

#### Objective
Enable rigorous, data-driven game balancing without human bias by deploying automated AI agents, telemetry event capture, and statistical balance analysis.

#### Implementation & Architecture
- **Parameterized AI Autopilot (`src/void_squadron/systems/autopilot.py`):**
  - Four distinct skill tiers: `novice` (slow reaction, narrow dodge window), `arcade_player` (balanced tracking, collects nearby pickups), `expert` (anticipates projectile lines, targets dangerous snipers), and `oracle_probe` (perfect reaction and collision prediction).
- **Comprehensive Telemetry Recorder (`src/void_squadron/core/telemetry.py`):**
  - Records gzipped JSONL event streams capturing hits, damage attribution, pickups, stage pacing, and `reachability` metrics (identifying unavoidable hits where `open_lanes == 0`).
  - Generates `.replay.json.gz` input recordings with periodic checkpoint state hashes.
- **Three-Round Balance Evolution (`recordings_v1` → `recordings_v2` → `recordings_v3`):**
  - **Dynamic Wave Fast-Forward:** Cut empty downtime from `18.2%` to `13.9%` by detecting when waves are defeated early and smoothly advancing the schedule.
  - **Boss Multi-Phase Armor:** Added `phase_armor_timer = 0.75s` (75% mitigation) to double boss time-to-kill (`stage_boss` from `15.3s` to `32.2s`; `mini_boss` from `9.4s` to `16.7s`), eliminating instant boss melting.
  - **Homing Missile Normalization:** Cooldown increased and damage reduced, dropping its disproportionate kill share from `33.3%` to `14.5%`.
  - **Extra-Life Economy:** Escalated score thresholds (`EXTRA_LIFE_THRESHOLDS`) and enforced a per-stage cap of 1 score-based extra life, dropping excess extra lives from `444` (`3.7/run`) to `68` (`0.57/run`).
  - **Zero Unavoidable Hits:** `oracle_probe` verified `0` `open==0` unfair hits across all difficulties.

---

### Stage 5: Audio Controls, Death Lifecycle & UI Settings Refinement

#### Objective
Enhance player feedback on death and damage, introduce external soundtrack options, and provide user-configurable audio settings.

#### Key Refinements
1. **Hybrid Soundtrack Engine (`src/void_squadron/audio/playlist.py`):**
   - Automatically detects and indexes external `.ogg` audio files placed in `public/assets/audio/`.
   - Allows toggling between procedural synth loops and external soundtracks at startup, with in-game track skipping (`N` key or UI button).
2. **Independent Volume Controls:**
   - Implemented separate BGM and SFX volume sliders with an overall +10% master volume boost for retro punch.
   - Volume and display preferences persist to plain-file JSON storage via `platformdirs`.
3. **Player Death & Respawn Sequence (`src/void_squadron/app/window.py`):**
   - Lethal hit triggers an explosive particle burst and procedural explosion audio transient.
   - Player ship fades out with a dramatic brief pause.
   - Ship respawns at the bottom-center starting position with a 2.5-second invulnerability timer and an animated pulsing shield graphic (`invincibility_shield`).

---

### Stage 6: Asset Integration & Sprite Manifest Architecture

#### Objective
Integrate the extensive collection of authentic CC0 sprite sheets from Foozle's Void collection (Fleet Packs 1–3, Main Ship, Pickups) while keeping simulation code clean and replay-compatible.

#### Implementation & Architecture
- **Pure-Python Sprite Manifest (`src/void_squadron/rendering/sprite_manifest.py`):**
  - Replaces hardcoded filenames with typed `SpriteStripSpec` records storing frame dimensions, counts, FPS, and velocity rotation offsets.
  - Headless unit tests verify that all 199 asset files exist on disk and divide cleanly (`png_w == frame_w * count`) directly from PNG IHDR byte chunks without importing Arcade.
- **Ship Layering Hierarchy:**

<div align="center">

```xml
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 680 220" width="100%" height="auto" style="max-width: 680px; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;">
  <defs>
    <linearGradient id="cardGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#0b1120" />
      <stop offset="100%" stop-color="#0f172a" />
    </linearGradient>
  </defs>

  <!-- Background -->
  <rect width="680" height="220" rx="10" fill="url(#cardGrad)" stroke="#1e293b" stroke-width="1.5" />
  <text x="340" y="32" fill="#38bdf8" font-size="14" font-weight="700" letter-spacing="1.5" text-anchor="middle">SPRITE COMPOSITING STACK (BOTTOM TO TOP)</text>

  <!-- Layer 1: Engine FX -->
  <rect x="30" y="55" width="140" height="135" rx="6" fill="#1e293b" stroke="#f97316" stroke-width="1.5" />
  <circle cx="100" cy="95" r="22" fill="#7c2d12" stroke="#ea580c" stroke-width="1.5" />
  <path d="M 94 95 L 100 112 L 106 95 Z" fill="#fdba74" />
  <text x="100" y="142" fill="#fdba74" font-size="11" font-weight="700" text-anchor="middle">1. Engine Exhaust</text>
  <text x="100" y="158" fill="#94a3b8" font-size="9" text-anchor="middle">24 faction strips</text>
  <text x="100" y="172" fill="#94a3b8" font-size="9" text-anchor="middle">Drawn behind hull</text>

  <!-- Arrow -->
  <path d="M 175 120 L 195 120" stroke="#475569" stroke-width="2" />

  <!-- Layer 2: Hull Variant -->
  <rect x="200" y="55" width="130" height="135" rx="6" fill="#1e293b" stroke="#3b82f6" stroke-width="1.5" />
  <polygon points="265,75 285,115 245,115" fill="#1e3a8a" stroke="#60a5fa" stroke-width="1.5" />
  <text x="265" y="142" fill="#93c5fd" font-size="11" font-weight="700" text-anchor="middle">2. Base Ship Hull</text>
  <text x="265" y="158" fill="#94a3b8" font-size="9" text-anchor="middle">Lives-based damage</text>
  <text x="265" y="172" fill="#94a3b8" font-size="9" text-anchor="middle">4 player / 24 enemy</text>

  <!-- Arrow -->
  <path d="M 335 120 L 355 120" stroke="#475569" stroke-width="2" />

  <!-- Layer 3: Weapon Mount -->
  <rect x="360" y="55" width="130" height="135" rx="6" fill="#1e293b" stroke="#eab308" stroke-width="1.5" />
  <rect x="410" y="85" width="30" height="12" rx="2" fill="#713f12" stroke="#eab308" stroke-width="1" />
  <circle cx="425" cy="80" r="3" fill="#fde047" />
  <text x="425" y="142" fill="#fde047" font-size="11" font-weight="700" text-anchor="middle">3. Weapon Mounts</text>
  <text x="425" y="158" fill="#94a3b8" font-size="9" text-anchor="middle">Cannons / Zapper</text>
  <text x="425" y="172" fill="#94a3b8" font-size="9" text-anchor="middle">Rockets / Bomb gun</text>

  <!-- Arrow -->
  <path d="M 495 120 L 515 120" stroke="#475569" stroke-width="2" />

  <!-- Layer 4: Shield Overlay -->
  <rect x="520" y="55" width="130" height="135" rx="6" fill="#1e293b" stroke="#10b981" stroke-width="1.5" />
  <ellipse cx="585" cy="95" rx="26" ry="26" fill="none" stroke="#34d399" stroke-width="2" stroke-dasharray="4 2" />
  <text x="585" y="142" fill="#6ee7b7" font-size="11" font-weight="700" text-anchor="middle">4. Shield Overlay</text>
  <text x="585" y="158" fill="#94a3b8" font-size="9" text-anchor="middle">Invuln / Aegis / Roll</text>
  <text x="585" y="172" fill="#94a3b8" font-size="9" text-anchor="middle">Pulsing energy arcs</text>
</svg>
```

</div>

- **Integrated Asset Sets:**
  - **24 Enemy Engine Exhausts:** Rendered behind hulls at `angle=180.0` with per-entity phase offsets.
  - **4 Player Engine Sets:** `base_engine`, `big_pulse_engine` (unlocked Stage 2+), `burst_engine` (during speed boost), and `supercharged_engine` (during stage warp).
  - **15-Frame Animated Pickups:** Smooth 10 FPS sprite rotation in world space with radiant color glow.
  - **Player Damaged Hulls:** Dynamically reflects remaining lives (`full_health` for $\ge 3$, `slight_damage` for $2$, `damaged` for $1$, `very_damaged` on fatal hit).
  - **Player Weapon Mounts:** `auto_cannon`, `zapper`, `rockets` (when missile tier $>0$), and `big_space_gun` recoil flash on bomb cast.
  - **Player Shield Strips:** `invincibility_shield` (respawn), `round_shield` (Aegis pickup), and `front_and_side_shield` (barrel roll).
  - **24 Enemy Destruction Sequences:** Handled via bounded render-only `DeathAnim` list (capped at 40 active) beneath particle shockwaves.

---

### Stage 7: Aesthetic Alignment & Procedural Vector Reinstatement

#### Objective
Respond to user design feedback preferring high-contrast procedural vector projectiles over sprite sheet bullets, polish pickup readability, and ensure smooth mobility during stage completion.

#### Key Refinements
1. **Procedural Vector Bullet Reinstatement:**
   - Reverted projectile drawing in `VoidSquadronWindow._draw_projectile` back to crisp, neon-lit geometric primitives (lasers, plasma rings, spinning stars, rotating torpedo crosses, and mines with pulsing blast radii).
   - Eliminated sprite sheet blur and small-scale pixelation while preserving 100% retro arcade readability.
2. **Pickup Visual Polish:**
   - Removed the intrusive blue circle outline around pickups; the built-in radiant glow around the 15-frame animated sprite provides clean, unobtrusive contrast against dark space.
3. **Stage-Clear Mobility & Autopilot Pickup Collection:**
   - Unfroze the player ship during the `STAGE_CLEAR` bonus countdown so players can freely pilot the ship to collect leftover drops.
   - Updated `AutopilotAgent` to actively navigate toward nearby pickups with weapons disarmed (`fire=False`) during the clear phase.
4. **BPM Action Scaling Evaluation:**
   - Carefully analyzed a request to continuously modulate procedural music BPM based on on-screen enemy counts.
   - Politely rejected continuous dynamic enemy-count scaling as unnecessary complexity with severe audio pitch/phase artifacts; retained clean, stepped musical intensity transitions across `calm` $\to$ `wave` $\to$ `mini_boss` $\to$ `boss`.

---

### Stage 8: Stage Warp Isolation & Standalone Asset/Role Viewer (Current Production State)

#### Objective
Ensure a completely clean transition between stages (warping only the player ship) and provide a standalone, interactive tool to preview deferred assets and customize projectile roles.

#### Implementation & Architecture

```mermaid
stateDiagram-v2
    [*] --> PLAYING
    PLAYING --> BOSS_FIGHT : Encounter Schedule
    BOSS_FIGHT --> STAGE_CLEAR : Boss Defeated
    
    state STAGE_CLEAR {
        [*] --> BonusCollection : 3.0s Timer
        BonusCollection --> AutopilotGather : Move & Collect
    }

    STAGE_CLEAR --> STAGE_WARP : Timer Reaches 0
    
    state STAGE_WARP {
        [*] --> FlushEntities
        FlushEntities --> ResetBackground
        ResetBackground --> EmitStageEnter
        
        note right of FlushEntities
            enemies.clear()
            projectiles.clear()
            pickups.clear()
            screen_shake = 0.0
            particles.clear()
            death_anims.clear()
        end note
    }

    STAGE_WARP --> PLAYING : Stage Index + 1
```

#### 1. Complete Stage Warp Isolation
- In `src/void_squadron/core/state.py:_load_stage()`, added explicit flushes:
  - `self.enemies.clear()`
  - `self.projectiles.clear()`
  - `self.pickups.clear()`
  - `self.screen_shake = 0.0`
- In `src/void_squadron/generation/background.py:reset_for_stage()`, reset `self.player_offset_x = 0.0` and regenerated fresh asteroid/prop streams.
- In `src/void_squadron/app/window.py:_drain_events()`, added a listener for `EventKind.STAGE_ENTER` (when `stage > 1`) that flushes all active visual particles (`self._particles.clear()`) and lingering destruction animations (`self._death_anims.clear()`).
- **Result:** Only the player ship warps across stage boundaries. No enemy ships, lingering bullets, uncollected pickups, asteroids, or explosion particles leak into the new stage.

#### 2. Standalone Live Asset & Projectile Role Viewer (`void-squadron-viewer`)
- **Tool Architecture (`src/void_squadron/tools/asset_viewer.py` & `asset_viewer_model.py`):**
  - Runnable via `uv run void-squadron-viewer` or `python -m void_squadron.tools.asset_viewer`.
  - Configurable CLI arguments: `--mode [projectiles|enemy_shields|enemy_weapons]`, `--overrides <path>`, `--smoke-frames <n>`.
- **Three Dedicated Viewing Modes:**
  1. `1: PROJECTILES` (19 sheets: 4 player + 15 enemy): Live firing demo showing derived names and behavioral roles (`bullet`, `heavy_bullet`, `fast_bolt`, `plasma_wave`, `laser_ray`, `homing_missile`, `torpedo`, `mine_bomb`).
  2. `2: ENEMY SHIELDS` (21 sheets): Live enemy shield overlay preview struck by test fire, validating exotic layouts such as the $2268 \times 63$ Nautolan frigate shield ($36 \times 63\times 63$ frames).
  3. `3: ENEMY WEAPONS` (18 sheets): Lazy-loaded preview of deferred enemy weapon mount animations (including the massive $7680 \times 128$ dreadnought sheet) cycling firing sequences over base hulls.
- **Interactive Role Overrides & JSON Persistence:**
  - Cycle roles interactively via `↑/↓` or UI buttons, reset via `X`, and save to atomic JSON via `S`.
  - Stored in standard user data paths via `RoleOverrideStore`, enabling developers or modders to correct sprite role assignments without modifying core game code.

---

## 3. Comprehensive Evolution & Verification Matrix

| Area | Initial Vertical Slice (`v0.1`) | Mid-Term Baseline (`v0.5`) | Current Production State (`v1.0`) |
| :--- | :--- | :--- | :--- |
| **Simulation Core** | Headless 60 Hz step | Headless + Telemetry recorder | Headless + Telemetry + Stage Warp Isolation |
| **Asset Engine** | Static hulls + vector bullets | Sprites + vector bullets | Manifest-driven (`sprite_manifest.py`) hybrid engine |
| **Player FX** | Single static ship sprite | Base engines + basic shield | 4 engines, 4 mounts, 3 shields, dynamic damaged hulls |
| **Enemy FX** | Static hull sprites | Vector weapons only | 24 engine exhausts, 24 destruction strips, live viewer |
| **Bullets & Shots** | Simple dots | Sprite sheets tested | Crisp procedural vector shapes with live role overrides |
| **Audio System** | Offline NumPy synth | Synth + Markov sequencer | Dual-engine: External OGG playlist + Procedural stems |
| **Audio Controls** | Master mute | Basic volume slider | Independent BGM/FX sliders (+10% gain) + in-game track skip |
| **Player Lifecycle** | Instant life deduction | Basic respawn | Cinematic death, particle burst, invulnerability shield |
| **Stage Warp** | Background color jump | Seamless parallax blend | Strict entity isolation (only player ship warps) |
| **Pickups & Drops** | Static square icons | Frame 0 icons with blue ring | 15-frame animated sprites, subtle radiant glow |
| **Pacing / Downtime**| Fixed wait times (18.2% downtime)| Fixed wait times | Dynamic wave advance (13.9% downtime, 526s saved) |
| **Boss Multi-Phase** | Vulnerable to instant kill | Unprotected transitions | 0.75s phase armor (75% mitigation, 32s TTK) |
| **Unavoidable Hits** | Untracked | 13.2% unfair trend | **0** `open==0` hits verified by `oracle_probe` |
| **Developer Tools** | `validate_content.py` | `analyze_runs.py` | Content validator, run analyzer, `void-squadron-viewer` |
| **Test Coverage** | 8 basic unit tests | 36 unit/integration tests | 42 unit/integration/smoke tests (100% headless pass) |

---

## 4. Architectural Invariants Preserved Across All Stages

Throughout all modifications, five core architectural principles were strictly preserved:
1. **Replay Determinism:** `content_hash="3dd86221a3620cd4"` and `GameSimulation.state_hash()` remain completely invariant. Adding render-only metadata (`source_faction`, `DeathAnim`) never affects combat simulation.
2. **Headless Testability:** 100% of unit, integration, sequencer, and persistence tests run in pure-Python headless environments without OpenGL, X11, or `arcade.Window` initialization.
3. **No Allocation Spikes:** Memory allocation during active combat remains near zero; particles, active death animations, and projectile collections are strictly bounded.
4. **Atomic Filesystem Safety:** Settings, role overrides, and high-score files are written atomically via temporary files and `os.replace` with `.bak` redundancy.
5. **Legible Arcade Grammar:** Combat readability remains paramount—procedural vector projectiles, distinct silhouettes, and telegraph cones ensure player skill dictates success.
