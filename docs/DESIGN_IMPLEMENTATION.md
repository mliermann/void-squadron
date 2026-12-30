# VOID SQUADRON: Design, Architecture and Autonomous Implementation Brief

> **Role:** You are the lead game designer, senior Python/Arcade engineer, technical artist, audio programmer, tester and documentation author. Build a complete, playable, extensible original vertical-scrolling space shooter. Treat this document as an executable project specification, not merely inspiration. Do not claim features work without running tests and manually checking the game. Where details are unspecified, make a sensible documented decision and proceed.

## 1. Vision and creative boundaries

Create an original late-1980s arcade-style vertical shoot-em-up inspired by the *gameplay grammar* of 1942, 1943 and World Wars: tight movement, readable enemy formations, escalating screen pressure, rewarding power-ups, mini-bosses, stage bosses and score-chasing. **Do not copy** their trademarks, level layouts, music, sprites or other protected expression. Working title: **Void Squadron** (replaceable). Single-player, offline desktop game, keyboard-first, optional gamepad. The player flies upward while space scrolls downward; stage boundaries change the environment, enemy faction, palette, musical motifs and encounter vocabulary. The campaign is endless, but each stage has a finite, legible dramatic arc and a boss. Prioritize arcade feel over simulation.

### Non-negotiable deliverables
- Playable Python Arcade game, packaged with uv and a reproducible lockfile.
- Animated player and enemy ships using Foozle's Void CC0 collection, with gracefully degrading placeholder assets if not downloaded.
- Multiple enemy archetypes and formations, distinct stage themes, mini-bosses and stage bosses, upgradeable weapons, pickups, scoring, lives, HUD, menus, pause, game-over and restart.
- Infinite seeded procedural encounter and parallax-background generation with deterministic gameplay simulation.
- Procedurally synthesized, genre-appropriate space-synth sound effects and music; mute, independent volume controls, accessible audio defaults.
- Automated tests, lint/type checks, CI, performance checks, documented architecture and an illustrated-in-style player manual.
- Explicit source/license inventory, no hidden asset downloads at runtime.

## 2. Player experience and game rules

### 2.1 Baseline controls and presentation
- Logical playfield 480 x 720 pixels, scalable to 960 x 1440 and resizable window with integer scaling when practical; letterbox without stretching. HUD must not obscure threats. 60 Hz fixed-step simulation with interpolated rendering where useful. Frame-independent input and animations.
- Arrow keys or WASD move; Space/J fires; Shift/K activates limited-use evasive roll or shield burst; P/Escape pauses; Enter confirms; M mutes. Rebindable keys later. Autofire default ON with toggle; never require button-mashing.
- Ship moves within safe playfield boundaries; modest acceleration and damping, precision movement, ~0.8 s post-hit invulnerability (tune through playtests). Visible hitbox, optional focus/slow movement key. Ensure keyboard ghosting is considered.
- Start with 3 lives and 2 emergency abilities (initial balancing assumptions); 1 life lost on unshielded lethal hit; respawn invulnerability. Continue and difficulty options can be added after vertical slice.
- Arcade-style score with combo/multiplier for successive kills, bonus for no-hit stages, extra life at configurable score thresholds, persistent local high scores using atomic writes.

### 2.2 Weapons and pickups
Implement primary laser (upgrade tiers), spread shot, rapid-fire pulse, piercing beam, homing micro-missiles, temporary shield, screen-clearing bomb, speed boost, score bonus and repair/extra life. Define pickup rarity, duration, maximum tier, stacking and mutually exclusive weapons as data, not hard-coded conditionals. Power should visibly increase without saturating the screen. Drops are deterministic from the run seed and bounded by a pity timer so unlucky players can recover. On death, lose at most one weapon tier by default. Every pickup needs distinct silhouette/color and HUD indicator; avoid relying on color alone.

### 2.3 Enemy catalogue and attack vocabulary
- Scout: low HP, straight descent, sparse aimed fire.
- Interceptor: lateral swoop and retreat; tests player tracking.
- Bomber: slow, durable, radial bursts; creates spatial pressure.
- Sniper: telegraphed aimed shots; tests movement.
- Swarm drone: numerous fragile units, sine-wave paths.
- Shield carrier: protects nearby ships until destroyed.
- Mine layer: leaves temporary stationary hazards.
- Elite ace: adaptive but bounded movement, alternating patterns.
- Mini-boss: multi-phase turret carrier with weak points and readable attack windows.
- Stage boss: 2-4 phases, independently destructible components, telegraphs, health bar, transitions and an end-of-stage reward.

Define formations: V, line, staggered columns, pincer, spiral entrance, alternating flank, convoy escort and delayed reinforcements. Pattern primitives: straight, sine, Bezier/spline, orbit, aimed volley, fan, ring, rotating spiral, alternating lanes, sweeping laser with pre-fire warning. Compose formations and bullets using declarative JSON/TOML/YAML definitions validated at load time. Guarantee safe openings and avoid unavoidable bullet walls. Boss patterns should have documented safe responses.

### 2.4 Stages and infinite progression
A stage follows INTRO (5-10 s) -> WAVE ACT I -> escalating ACT II -> MINI-BOSS -> RECOVERY -> ACT III -> BOSS -> REWARD/TRANSITION. Target 3-5 minutes per early stage, adjustable. First stage teaches controls and telegraphs; first mini-boss appears by ~90 s. Later stages vary length, faction, hazard density and tempo. Endless difficulty scaling uses a **bounded budget**, not unlimited projectile multiplication: increase pattern complexity, enemy mixes, attack cadence and boss modifiers gradually, with hard caps for bullets, enemies, effects and simultaneous dangerous lanes. Every fifth stage can introduce a new modifier. After boss defeat, scroll/transition to a different themed biome while preserving run state.

Suggested biomes: cobalt nebula, asteroid belt, derelict orbital graveyard, crimson ion storm, emerald alien frontier, black-hole outskirts. Each theme has a palette, 3-5 parallax layers, procedural stars/dust, rare planets/asteroids, obstacle density, enemy faction weights, soundtrack motif and transition effect. Stage generation must avoid exact repetition through a deterministic seeded theme scheduler, but should permit replay via seed display.

## 3. Procedural generation architecture

Use separate deterministic random streams derived from a master seed and stable labels (`encounters`, `drops`, `background`, `audio`) so visual/audio changes do not alter combat. Never rely on global `random` for gameplay. A StageDirector builds a bounded encounter schedule from a stage index, theme, difficulty budget, templates and recent-history constraints. Each wave reserves spawn lanes and time windows; a validator checks spawn overlaps, warning lead times and minimum dodge corridors. Runtime spawning uses an event queue rather than generating every entity upfront. Use pooled projectile/effect objects where profiling justifies it.

BackgroundDirector generates seamless scrolling chunks beyond the top of the viewport and retires chunks below it. Combine Void environment layers with procedurally placed star points, particle dust, asteroid sprites, planet silhouettes, sparse debris and color tint; layers move at different speeds. Use chunk coordinates and hashed chunk seeds for reproducibility, not frame-by-frame randomness. Avoid visible seams, texture churn and distracting high-contrast objects behind enemy bullets. Theme transitions crossfade layers and shift palette over 5-10 seconds, with a brief calm period.

## 4. Technical architecture

**Runtime:** Python 3.12+; target a tested compatible Arcade 3.x release, initially evaluate 3.3.3; pin exact resolved versions in `uv.lock` and validate API calls against installed version. **Packaging:** uv, `pyproject.toml`, `src/` layout, installed console entry point (`void-squadron`), explicit package data. **Dev tooling:** pytest, pytest-cov, hypothesis where useful, Ruff lint/format, mypy or pyright, pre-commit, GitHub Actions. Use `uv sync`, `uv run void-squadron`, `uv run pytest`, `uv run ruff check .`, `uv run ruff format --check .`, `uv build`.

### 4.1 Separation of concerns
- `app/`: Arcade Window/View integration, input adapters, display scaling, menus.
- `core/`: fixed-timestep loop, state machine, event bus, seeded RNG streams, time, math, serialization.
- `entities/`: player, enemies, bosses, projectiles, pickups, hitboxes and components.
- `systems/`: movement, collisions, damage, weapons, spawn scheduling, scoring, progression.
- `patterns/`: declarative wave, movement and firing pattern registry and validators.
- `generation/`: stage director, difficulty budgets, themes, parallax chunks.
- `rendering/`: sprite atlases, animation, particles, Arcade primitive projectiles, shaders if justified.
- `audio/`: offline synthesis, musical composition, sound cache and runtime playback.
- `content/`: schemas, enemy/pickup/boss/stage configuration and asset manifests.
- `persistence/`: versioned settings, high scores and replay metadata.
- `tools/`: asset inspection, atlas manifest generation, audio generation, validation and profiling.

Game rules and generators must be pure or headless-testable and independent of `arcade.Window`; rendering consumes read-only simulation state. Prefer composition/data-driven components over deep inheritance. Define typed protocols for enemy movement and attack strategies. Avoid a speculative generic ECS framework until profiling or feature needs justify it. No network or online account required.

### 4.2 Collision, simulation and performance
Use fixed `dt=1/60`, accumulator with capped catch-up steps to prevent spiral-of-death. Handle bullet tunneling using swept tests or limited substeps for fast shots. Use separate collision layers and spatial partitioning for many projectiles; profile before optimizing. Object lifecycle must not mutate collections during iteration. Enforce budgets, e.g. target <= 250 enemy bullets, <= 80 enemies, <= 400 cosmetic particles in early builds, then measure and adjust. Target steady 60 FPS at 1080p on a typical integrated-GPU desktop; record actual hardware and 1% low FPS, not just average. Maintain deterministic state hashes for replay/regression tests where possible.

### 4.3 Content formats and persistence
Typed dataclasses for runtime models; validate external JSON/TOML using explicit schema validation (Pydantic optional, justify dependency). Version save files and handle corrupted files safely. Store configuration under user-writable platform-specific app data (`platformdirs` recommended), not source tree. Atomic write and backup high-score files. A replay stores seed, version/content hash and tick-indexed inputs; flag replay incompatibility across engine/content versions.

## 5. Art direction and asset pipeline

**Primary source:** [Foozle Void collection](https://itch.io/c/2713136/void), advertised as free CC0. Use Main Ship for player and animated weapons/shields; Fleet Packs 1 Kla'ed, 2 Nairan and 3 Nautolan for faction identity and boss compositions; Environment Pack for parallax/planets/asteroids; Pickups Pack for collectible icons. Inspect actual archives, sprite dimensions, animation frames, origins and individual license files before mapping. Do not assume pack filenames or frame counts. Retain original source assets separately from derived atlases. Provide manifest entries: source URL, author, license, local filename, hash, frame layout, animation FPS, collision footprint and usage. Document CC0 and optional attribution even where not legally required.

**Implementation:** nearest-neighbor scaling, consistent pixel density, aligned anchors, texture atlas, animation states (idle, thrust, damage, shield, destruction). Draw bullets, warning cones, laser beams, trails, explosions, rings and hit flashes with Arcade primitives or GPU-friendly batches; avoid hundreds of unbatched draw calls. Optional restrained CRT scanlines, bloom and screen shake, all individually toggleable. Screen shake must never hide dangerous projectiles.

**Additional art candidates (evaluate rather than blindly mix):** Kenney Space Shooter Redux / Space Shooter Extension for supplementary UI or projectile concepts (verify license and aesthetic fit), OpenGameArt CC0 space backgrounds for missing motifs (verify *individual* item license), and custom pixel art in Aseprite/LibreSprite to match Foozle's resolution and palette. Best fit: extend Void first; use Kenney mainly for UI/prototypes if its visual scale clashes. Avoid mixing unrelated pixel densities and avoid asset scraping.

## 6. Procedural audio and music specification

Generate all essential audio **offline at build/first-run cache time**, not sample-by-sample in the render loop. Use NumPy arrays and Python `wave` or soundfile (if justified) to write 44.1 kHz, 16-bit PCM WAV; Arcade's sound API handles playback. Build a deterministic synthesizer with oscillators (sine, triangle, pulse, saw), ADSR envelopes, band-limited or filtered noise, simple low-pass/high-pass filters, pitch slides, vibrato, tremolo, delay and soft clipping/limiting. Prevent clipping and DC offset; normalize conservatively. Separate synthesis RNG from combat RNG.

**Effects:** short laser chirps (pitch sweep + pulse), enemy shot (lower timbre), explosions (filtered noise + low sine transient), shield hit (metallic FM bell), pickup arpeggio, warning siren, boss entry sting, stage clear flourish, UI confirm/cancel. Implement variation through bounded parameter jitter, not uncontrolled randomness. Cache 3-6 variations per frequently played effect; cap overlapping voices, prioritize important cues and duck effects where needed.

**Music:** algorithmic 1980s space-synth/chiptune hybrid, 100-145 BPM depending on stage, mostly minor/dorian/phrygian tonalities, repeating 8/16-bar motifs with bass ostinato, arpeggiated pulse lead, atmospheric pad, noise-based percussion and sparse FM accents. Use seeded constrained random composition: choose scale and chord progression; Markov transition weights for melody intervals/rhythm, motif repetition with controlled variation, phrase cadences and voice-leading constraints. Ensure musical phrases loop seamlessly and stay harmonically coherent; avoid raw random-note generation. Layer intensity according to combat state (calm, wave, mini-boss, boss, victory) at bar boundaries with short crossfades. Generate loop stems or whole sections ahead of time; implement graceful fallback when audio device unavailable. Include master/music/SFX sliders and mute.

**Other audio options:** Freesound samples only with individually verified CC0 licenses; Kenney audio packs as a fallback if their per-pack terms are verified; consider jsfxr/Bfxr for prototyping retro effects, but retain the in-project reproducible synthesis pipeline as canonical. Do not claim external tracks are CC0 without checking their item pages.

## 7. Accessibility and usability

Options: difficulty (casual/arcade/veteran), volume, mute, reduced flashes, reduced screen shake, high-contrast bullets, scalable HUD, configurable controls (post-MVP). Telegraphed attacks require >= 0.6 s warning initially; tune with playtests. Never communicate a pickup or enemy attack by color alone. Pause on focus loss optionally; handle controller disconnect and missing audio devices. Support 16:9 desktop while maintaining a fixed gameplay aspect ratio.

## 8. Testing, quality gates and CI

- Unit tests: weapon tier stacking, damage/invulnerability, score/lives, pickup tables, pattern interpolation, boss phase transitions, seeded RNG stream independence, save migration.
- Property tests: no negative spawn budgets, bounded entity counts, valid stage schedules for hundreds of seeds, no invalid positions/NaNs, stable serialization.
- Integration tests: simulate 10+ stages headlessly with scripted inputs; assert no softlocks, every boss can be defeated, stage changes theme, game-over/restart works, audio generation files decode.
- Snapshot/golden tests: deterministic wave schedules and state hashes at fixed ticks; update fixtures only with documented reasons.
- Visual/manual tests: run real Arcade window; check pixel scaling, parallax seams, collisions, animation and readability in dense encounters; capture screenshots for regression review.
- Audio checks: WAV sample rate/channel count, non-silence, peak <= 0.98, no clipping, loop seam within acceptable tolerance; listen to at least one full stage soundtrack.
- CI on Windows, macOS, Linux where runners support Arcade; use headless tests by default, separate optional graphical smoke job with virtual display. Test locked dependencies. Fail on Ruff, typing, tests or packaging errors. Maintain coverage target >= 80% for pure gameplay/core code, not a misleading whole-app target.

## 9. Implementation roadmap and acceptance gates

**Phase 0: repository and asset audit.** uv package, CI, documentation skeleton, asset license/manifest and fallback sprites. Gate: clean install, test, lint and launch window.

**Phase 1: vertical slice.** One player, movement, autofire, collisions, score/lives, 3 enemy types, 3 formations, one pickup, basic parallax, title/pause/game-over. Gate: complete 3-minute playable loop, stable 60 FPS target and tests.

**Phase 2: combat depth.** Full weapons/pickups, 8 enemy archetypes, configurable pattern library, mini-boss and multi-phase boss, telegraphs, hit effects. Gate: stage 1 can be completed without unavoidable damage.

**Phase 3: procedural stages.** Seeded stage schedule, 6 biomes, background chunk generation, endless scaling and transitions. Gate: 100 seeded stage-generation tests pass; 10-stage soak run without leak/softlock.

**Phase 4: procedural sound.** SFX synth, music generator, dynamic layers, mixer and audio tests. Gate: complete offline regeneration from seed; stable playback and fallback.

**Phase 5: polish and documentation.** UI/options, accessibility, high scores, balance, manuals, packaging, profiling, platform smoke tests. Gate: clean release checklist and all docs match shipped behavior.

Implement each phase as small vertical commits; no giant untested code dump. Prioritize a working game over an elaborate framework. Never skip a gate silently; record blockers and next actions.

## 10. Required documentation artifacts

Maintain `README.md` (install/run), `docs/ARCHITECTURE.md` (module boundaries, state machine, data flow, simulation and RNG), `docs/GAME_DESIGN.md` (mechanics, balance, enemy catalogue), `docs/CONTENT_AUTHORING.md` (adding ship, wave, boss, pickup, biome, weapon, soundtrack), `docs/AUDIO_SYNTHESIS.md` (algorithms and reproducibility), `docs/ASSET_LICENSES.md` (URLs, attribution/license and provenance), `docs/ROADMAP.md` (milestones/status), `docs/TESTING.md` (commands and quality gates), `docs/RELEASE.md` (packaging), and `docs/DECISIONS/` (short ADRs for major tradeoffs). Keep code examples tested and documentation updated in the same change as code.

### Late-1980s player manual
Produce `docs/PLAYER_MANUAL.md` plus an optional printable PDF after the game stabilizes. Visual language: pixel typography, starfield borders, saturated cyan/magenta/amber headings, faux arcade cabinet insert, dramatic chapter names, ship/enemy silhouette plates, concise control diagrams, power-up field guide, boss intelligence dossiers, scoring tips and high-score page. Include an original fictional backstory and playful period-authentic copy, but do not copy historic manuals or imply a real 1980s release. Must explain controls, HUD, weapons, pickup icons, enemy classes, bosses, stage transitions, survival tips and accessibility options. Generate illustrations from licensed assets or original graphics, keeping pixel art crisp. Provide an accessible plain-text equivalent.

## 11. Proposed repository layout

- `pyproject.toml`, `uv.lock`, `.python-version`, `README.md`, `LICENSE`, `.github/workflows/ci.yml`
- `src/void_squadron/__main__.py`, `app/`, `core/`, `entities/`, `systems/`, `patterns/`, `generation/`, `rendering/`, `audio/`, `content/`, `persistence/`
- `src/void_squadron/assets/` (licensed curated runtime assets, generated audio and manifests)
- `tools/` (asset audit, audio generator, benchmark, content validator)
- `tests/unit/`, `tests/integration/`, `tests/property/`, `tests/fixtures/`
- `docs/` (as listed above)

Keep copyrighted third-party downloads out of source control unless license, size and repository policy permit redistribution. Provide explicit `assets/README.md` and repeatable import workflow. The game must still launch with minimal placeholder graphics and generated audio.

## 12. Instructions for the implementing agent

1. Inspect repository and environment; do not overwrite user work. Read this document, identify existing assets and tests, and establish a brief implementation plan.
2. Validate current Arcade/uv APIs and asset licensing before selecting dependencies. Record assumptions and exact versions; do not invent API calls or asset filenames.
3. Implement the smallest working vertical slice first. Keep simulation deterministic and decoupled from rendering.
4. At every meaningful change, run focused tests, then lint/type checks and relevant integration tests. Actually launch the game when graphics change. Report executed commands and results truthfully.
5. Prefer small, explicit, typed Python modules and data-driven content. No premature microservices, web UI, networking or generic engine rewrite.
6. When introducing a new enemy, stage or weapon, include its content definition, visuals/fallback, audio cues, tests and manual entry.
7. Check player fairness and clarity, not merely correctness. Use reproducible seeds for reported bugs and document balancing parameters.
8. Keep `docs/ROADMAP.md` and architecture decisions current. Never describe unfinished work as complete or leave placeholder methods without tracked follow-up.
9. At the end of each iteration provide: features implemented; files changed; tests and launch checks performed; known issues; next prioritized tasks; screenshot/audio samples where feasible.
10. Definition of done: a fresh checkout with uv can install and run a complete, fun, documented endless arcade shooter, and all quality gates pass.

## 13. Reference sources and verification

- Foozle Void collection: https://itch.io/c/2713136/void (six component packs; verify each archive and CC0 license).
- Foozle Environment Pack: https://foozlecc.itch.io/void-environment-pack (CC0 statement and layered parallax art).
- Arcade 3.3.3 docs: https://api.arcade.academy/ and https://api.arcade.academy/en/stable/programming_guide/sound.html
- uv project and packaging docs: https://docs.astral.sh/uv/concepts/projects/init/ and https://docs.astral.sh/uv/guides/package/
- Creative Commons CC0: https://creativecommons.org/publicdomain/zero/1.0/

**Assumptions requiring playtesting:** screen resolution, difficulty timings, life count, projectile caps and BPM ranges are starting values, not externally established facts. **Scope:** desktop single-player, no multiplayer or monetization. Keep design configurable so these choices can be revisited without rewriting core systems.
