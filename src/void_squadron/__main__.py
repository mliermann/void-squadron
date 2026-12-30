"""Console entry point for `void-squadron` and `python -m void_squadron`."""

from __future__ import annotations

import argparse
import sys


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="void-squadron",
        description="Launch Void Squadron, a late-1980s style arcade space shooter.",
    )
    parser.add_argument("--seed", type=int, default=1987, help="Master run seed (integer).")
    parser.add_argument(
        "--difficulty",
        choices=("casual", "arcade", "veteran"),
        default="arcade",
        help="Difficulty preset.",
    )
    parser.add_argument(
        "--smoke-frames",
        type=int,
        default=0,
        help="Run N frames then exit (used by CI smoke checks).",
    )
    parser.add_argument(
        "--autoplay",
        action="store_true",
        help="Start directly in hands-free auto-play mode.",
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        help="Run deterministic headless simulation without opening a window.",
    )
    parser.add_argument(
        "--generate-audio",
        action="store_true",
        help="Regenerate cached procedural WAV SFX and music stems then exit.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.generate_audio:
        from void_squadron.audio.cache import ensure_audio_cache

        out_dir = ensure_audio_cache(seed=args.seed, force=True)
        print(f"Generated audio cache at {out_dir}")
        return 0

    if args.headless:
        from void_squadron.core.state import Difficulty, GameSimulation

        frames = args.smoke_frames or 360
        sim = GameSimulation(seed=args.seed, difficulty=Difficulty(args.difficulty))
        sim.start_run()
        for _ in range(frames):
            sim.step_empty()
        print(
            f"Headless run complete: ticks={sim.tick} stage={sim.stage_index} "
            f"hash={sim.state_hash()}"
        )
        return 0

    try:
        from void_squadron.app.window import run_game
    except ImportError as exc:
        print(
            "Arcade is required to launch the graphical window. Run `uv sync` first.\n"
            f"Details: {exc}",
            file=sys.stderr,
        )
        return 1

    run_game(
        seed=args.seed,
        difficulty=args.difficulty,
        smoke_frames=args.smoke_frames,
        autoplay=args.autoplay,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
