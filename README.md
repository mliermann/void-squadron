# Void Squadron

Original late-1980s style vertical-scrolling arcade space shooter built with **Python 3.12+**, **Arcade 3.3.3**, and **uv**, using curated sprites from Foozle's Void CC0 collection and deterministic offline NumPy audio synthesis.

> **Workspace Note:** This repository also includes a React/Vite project summary website and interactive late-1980s Player Manual viewer. Run the native Python desktop game locally using `uv`.

## Quick Start (Local Desktop)

```bash
uv sync --extra dev
uv run void-squadron
```

## Useful Commands

```bash
# Run headless deterministic smoke run
uv run void-squadron --headless --seed 1987 --smoke-frames 360

# Start directly in explicit auto-play mode with a chosen skill profile
uv run void-squadron --autoplay --autopilot-profile arcade_player

# Record a graphical human or autopilot run (paired .telemetry.jsonl.gz + .replay.json.gz)
uv run void-squadron --record recordings --sample-every 10

# Run parallel headless balance sweeps across difficulties & autopilot profiles
uv run void-squadron --batch 10 --seed-start 1 --max-stages 2 \
  --difficulties casual,arcade,veteran --profiles novice,arcade_player,expert,oracle_probe \
  --record recordings

# Analyze telemetry logs into Markdown, JSON, or CSV (supports --diff against baseline)
uv run python tools/analyze_runs.py --input recordings --format markdown
uv run python tools/analyze_runs.py --input recordings --diff baseline_recordings --format markdown

# Replay a recorded run visually (toggle F3 for danger-lane & threat overlay)
uv run void-squadron --replay recordings/arcade_arcade_player_s1.replay.json.gz

# Regenerate offline procedural WAV SFX and music stems
uv run void-squadron --generate-audio --seed 1987

# Batch convert WAV audio files to OGG format (default VBR quality 6 ~192 kbps)
uv run python tools/audio_convert.py path/to/wavs
uv run python tools/audio_convert.py path/to/wavs --quality 192k

# Validate declarative content schemas and sprite manifest
uv run python tools/validate_content.py

# Lint, format, type-check, and test
uv run ruff check src tests tools
uv run ruff format --check src tests tools
uv run mypy
uv run pytest -m "not graphical" --cov
```

## Controls

| Action | Keyboard | Gamepad | Mouse |
| --- | --- | --- | --- |
| Move | Arrow keys / WASD | Left stick / D-Pad | Drag left button or toggle follow (`Tab`) |
| Select Difficulty (Start / Game Over) | Left / Right, A / D, `1`–`3` | — | Click `CASUAL` / `ARCADE` / `VETERAN` |
| Auto-Play Mode (Start / Game Over) | `E` | — | Click `AUTO-PLAY MODE [E]` |
| Fire (Autofire ON by default) | Space / J | Primary button | Left click / hold |
| Evasive Roll / Bomb | Shift / K | Shoulder / Secondary | Right click |
| Focus (slow precision movement) | Ctrl | Trigger | — |
| Pause | P / Escape | Start | — |
| Mute Audio | M | — | — |
| Toggle Autofire | F | — | — |
| Toggle Mouse Follow | Tab | — | — |
| Toggle Debug / Threat Overlay | `F3` | — | — |
| Replay Controls (`--replay`) | `P`/`Space` pause, `.` step, `[`/`]` speed, `R` restart, `Esc` menu | — | — |

## Documentation

- `docs/ARCHITECTURE.md` — Module boundaries, fixed-step loop, telemetry, and seeded RNG streams
- `docs/GAME_DESIGN.md` — Weapons, pickups, enemies, bosses, and stage progression
- `docs/AUTOPLAY_ANALYSIS.md` — Telemetry recorder, replay format, autopilot profiles, and analyzer design
- `docs/ASSET_LICENSES.md` — Verified CC0 provenance for all 199 Foozle Void PNGs
- `docs/AUDIO_SYNTHESIS.md` — Offline NumPy synthesis & dynamic music stems
- `docs/ROADMAP.md` — Honest phase and verification status
- `docs/PLAYER_MANUAL.md` — Late-1980s arcade player manual (plain-text accessible)
- `docs/DESIGN_IMPLEMENTATION.md` - Original agent prompt used to create this project
- `docs/GAME_FLYER.md` - Mock arcade industry trade flyer hyping up the game
