"""Console entry point for `void-squadron` and `python -m void_squadron`."""

from __future__ import annotations

import argparse
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path


def _run_single_batch_job(
    job: tuple[int, str, str, int, int, float, str]
) -> dict[str, object]:
    seed, diff_name, policy_name, max_stages, sample_every, noise, out_dir_str = job
    from void_squadron.core.constants import FIXED_DT
    from void_squadron.core.state import Difficulty, GamePhase, GameSimulation
    from void_squadron.core.telemetry import TelemetryRecorder
    from void_squadron.systems.autopilot import AutopilotAgent, get_policy

    policy = get_policy(policy_name)
    run_id = f"{diff_name}_{policy.name}_s{seed}"
    rec = TelemetryRecorder(
        output_dir=Path(out_dir_str),
        run_id=run_id,
        sample_every=sample_every,
        policy_name=policy.name,
        policy_meta=policy.to_meta(noise=noise),
    )
    sim = GameSimulation(seed=seed, difficulty=Difficulty(diff_name), recorder=rec)
    agent = AutopilotAgent(policy, noise=noise, noise_seed=seed)
    sim.start_run()

    # Safety cap prevents runaway loops on immortal configs (max ~4 min/stage)
    max_ticks = max_stages * 60 * 240
    outcome = "stage_cap"
    while sim.tick < max_ticks and sim.phase != GamePhase.GAME_OVER:
        if sim.stage_index > max_stages:
            outcome = "cleared_target"
            break
        inp = agent.next_input(sim)
        rec.set_decision_reason(agent.last_reason)
        sim.step(inp, FIXED_DT)

    if sim.phase == GamePhase.GAME_OVER:
        outcome = "game_over"
    elif sim.stage_index > max_stages:
        outcome = "cleared_target"

    rec.finalize(
        ticks=sim.tick,
        score=sim.score,
        stage_reached=min(sim.stage_index, max_stages),
        outcome=outcome,
        seed=seed,
        difficulty=diff_name,
        content_hash=sim.content.content_hash,
    )
    return {
        "run_id": run_id,
        "seed": seed,
        "difficulty": diff_name,
        "policy": policy.name,
        "outcome": outcome,
        "stage": min(sim.stage_index, max_stages),
        "score": sim.score,
        "ticks": sim.tick,
    }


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
        "--autopilot-profile",
        choices=("novice", "arcade_player", "expert", "oracle_probe"),
        default="arcade_player",
        help="Autopilot skill profile for auto-play, recording, and batch sweeps.",
    )
    parser.add_argument(
        "--autopilot-noise",
        type=float,
        default=0.0,
        help="Optional Gaussian noise strength for non-oracle autopilot profiles (isolated RNG).",
    )
    parser.add_argument(
        "--record",
        type=str,
        default="",
        help="Record replay + telemetry JSONL.gz into the given directory (default ./recordings if omitted with --batch).",
    )
    parser.add_argument(
        "--sample-every",
        type=int,
        default=10,
        help="Telemetry snapshot interval in ticks (default 10 = 6 Hz).",
    )
    parser.add_argument(
        "--replay",
        type=str,
        default="",
        help="Play back a recorded `.replay.json.gz` file in the graphical window.",
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        help="Run deterministic headless simulation without opening a window.",
    )
    parser.add_argument(
        "--batch",
        type=int,
        default=0,
        help="Run N headless seeds per (difficulty, profile) pair and write recordings.",
    )
    parser.add_argument("--seed-start", type=int, default=1, help="Starting seed for --batch sweeps.")
    parser.add_argument("--max-stages", type=int, default=2, help="Stop batch runs after clearing this many stages.")
    parser.add_argument(
        "--difficulties",
        type=str,
        default="casual,arcade,veteran",
        help="Comma-separated difficulties for --batch.",
    )
    parser.add_argument(
        "--profiles",
        type=str,
        default="arcade_player",
        help="Comma-separated autopilot profiles for --batch.",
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

    if args.batch > 0:
        out_dir = Path(args.record or "recordings")
        out_dir.mkdir(parents=True, exist_ok=True)
        diffs = [d.strip() for d in args.difficulties.split(",") if d.strip()]
        profiles = [p.strip() for p in args.profiles.split(",") if p.strip()]
        jobs = [
            (
                args.seed_start + idx,
                diff_name,
                prof_name,
                max(1, args.max_stages),
                max(1, args.sample_every),
                args.autopilot_noise,
                str(out_dir),
            )
            for diff_name in diffs
            for prof_name in profiles
            for idx in range(args.batch)
        ]
        print(f"Running {len(jobs)} headless batch simulation(s) into {out_dir}...")
        if len(jobs) == 1:
            results = [_run_single_batch_job(jobs[0])]
        else:
            with ProcessPoolExecutor() as pool:
                results = list(pool.map(_run_single_batch_job, jobs))
        for res in results:
            print(
                f"  {res['run_id']}: outcome={res['outcome']} stage={res['stage']} "
                f"score={res['score']} ticks={res['ticks']}"
            )
        print(f"Batch complete: {len(results)} recordings written to {out_dir}")
        return 0

    if args.headless:
        from void_squadron.core.constants import FIXED_DT
        from void_squadron.core.state import Difficulty, GamePhase, GameSimulation
        from void_squadron.core.telemetry import TelemetryRecorder
        from void_squadron.systems.autopilot import AutopilotAgent, get_policy

        rec = None
        if args.record:
            policy = get_policy(args.autopilot_profile)
            run_id = f"{args.difficulty}_{policy.name}_s{args.seed}"
            rec = TelemetryRecorder(
                output_dir=Path(args.record),
                run_id=run_id,
                sample_every=max(1, args.sample_every),
                policy_name=policy.name if args.autoplay else "empty_fire",
                policy_meta=policy.to_meta(noise=args.autopilot_noise) if args.autoplay else {},
            )
        frames = args.smoke_frames or 360
        sim = GameSimulation(seed=args.seed, difficulty=Difficulty(args.difficulty), recorder=rec)
        agent = AutopilotAgent(
            args.autopilot_profile,
            noise=args.autopilot_noise,
            noise_seed=args.seed,
        )
        sim.start_run()
        for _ in range(frames):
            if sim.phase == GamePhase.GAME_OVER:
                break
            if args.autoplay:
                inp = agent.next_input(sim)
                if rec is not None:
                    rec.set_decision_reason(agent.last_reason)
                sim.step(inp, FIXED_DT)
            else:
                sim.step_empty(FIXED_DT)
        if rec is not None:
            rec.finalize(
                ticks=sim.tick,
                score=sim.score,
                stage_reached=sim.stage_index,
                outcome="game_over" if sim.phase == GamePhase.GAME_OVER else "frame_cap",
                seed=sim.seed,
                difficulty=sim.difficulty.value,
                content_hash=sim.content.content_hash,
            )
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
        autopilot_profile=args.autopilot_profile,
        autopilot_noise=args.autopilot_noise,
        record_dir=args.record or None,
        sample_every=max(1, args.sample_every),
        replay_path=args.replay or None,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
