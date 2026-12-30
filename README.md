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

# Regenerate offline procedural WAV SFX and music stems
uv run void-squadron --generate-audio --seed 1987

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
| Fire (Autofire ON by default) | Space / J | Primary button | Left click / hold |
| Evasive Roll / Bomb | Shift / K | Shoulder / Secondary | Right click |
| Focus (slow precision movement) | Ctrl | Trigger | — |
| Pause | P / Escape | Start | — |
| Mute Audio | M | — | — |
| Toggle Autofire | F | — | — |
| Toggle Mouse Follow | Tab | — | — |

## Documentation

- `docs/ARCHITECTURE.md` — Module boundaries, fixed-step loop, and seeded RNG streams
- `docs/GAME_DESIGN.md` — Weapons, pickups, enemies, bosses, and stage progression
- `docs/ASSET_LICENSES.md` — Verified CC0 provenance for all 199 Foozle Void PNGs
- `docs/AUDIO_SYNTHESIS.md` — Offline NumPy synthesis & dynamic music stems
- `docs/ROADMAP.md` — Honest phase and verification status
- `docs/PLAYER_MANUAL.md` — Late-1980s arcade player manual (plain-text accessible)
