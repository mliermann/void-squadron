# Void Squadron Roadmap & Honest Verification Status

| Phase | Milestone | Code Status | Verification Status |
| --- | --- | --- | --- |
| Phase 0 | uv package, CI workflow, CC0 asset audit (199 PNGs) | Authored | Content validator verified locally |
| Phase 1 | Fixed 60 Hz simulation, player, controls, basic parallax | Authored | Pending local `uv run pytest` |
| Phase 2 | 10 weapons/pickups, 10 enemy archetypes, bosses, telegraphs | Authored | Pending local playtest & pytest |
| Phase 3 | StageDirector, 6 biomes, chunk parallax, endless scaling | Authored | Pending local 100-seed property test |
| Phase 4 | Offline NumPy SFX synth & dynamic music stems | Authored | Pending local audio WAV listening test |
| Phase 5 | Atomic persistence, CI, docs, retro Player Manual site | Authored | Web summary build verified here |

## Environment Note

This build workspace runs **Python 3.11.2** without `uv` or an OpenGL display. Per project direction, the native Python/Arcade application is **not** launched here. Execute the commands in `README.md` on a Python 3.12+ desktop with `uv` to complete graphical, audio, and coverage verification.
