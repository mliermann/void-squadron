"""Unit tests for telemetry recording, replay determinism, autopilot profiles, and analyzer."""

from __future__ import annotations

import importlib.util
from pathlib import Path

from void_squadron.core.constants import FIXED_DT
from void_squadron.core.state import Difficulty, GamePhase, GameSimulation
from void_squadron.core.telemetry import (
    TelemetryRecorder,
    compute_threat_metrics,
    decode_rle_inputs,
    encode_rle_inputs,
    load_replay,
    load_telemetry,
)
from void_squadron.entities import EnemyEntity, InputFrame, ProjectileEntity
from void_squadron.patterns import build_enemy_projectiles
from void_squadron.systems.autopilot import AUTOPILOT_POLICIES, AutopilotAgent, compute_autoplay_input


def _load_analyzer_module():
    script_path = Path(__file__).resolve().parents[2] / "tools" / "analyze_runs.py"
    spec = importlib.util.spec_from_file_location("analyze_runs", script_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_enemy_projectile_provenance_populated() -> None:
    enemy = EnemyEntity(
        entity_id=42,
        archetype_id="interceptor",
        faction="klaed",
        x=240.0,
        y=500.0,
        origin_x=240.0,
        hp=20,
        max_hp=20,
        radius=16.0,
        speed=100.0,
        score_value=100,
        movement="straight",
        fire_pattern="aimed_volley",
        fire_cooldown=1.2,
        fire_timer=0.0,
        phase=2,
        spawn_tick=15,
    )
    shots = build_enemy_projectiles(enemy, 240.0, 100.0, 1.0, tick=120)
    assert shots
    for shot in shots:
        assert shot.source_entity_id == 42
        assert shot.source_archetype == "interceptor"
        assert shot.source_pattern == "aimed_volley"
        assert shot.source_phase == 2
        assert shot.spawn_tick == 120
        assert shot.near_missed is False


def test_rle_input_roundtrip_exact() -> None:
    frames = [
        InputFrame(move_x=0.0, move_y=0.0, fire=True),
        InputFrame(move_x=0.0, move_y=0.0, fire=True),
        InputFrame(move_x=0.75, move_y=-0.25, fire=True, focus=True),
        InputFrame(move_x=-1.0, move_y=0.5, fire=False, roll_or_bomb=True),
        InputFrame(move_x=-1.0, move_y=0.5, fire=False, roll_or_bomb=True),
    ]
    encoded = encode_rle_inputs(frames)
    assert len(encoded) == 3
    decoded = decode_rle_inputs(encoded)
    assert decoded == frames


def test_compute_threat_metrics_detects_blocked_lane_and_tti() -> None:
    bullet = ProjectileEntity(
        x=240.0,
        y=220.0,
        prev_x=240.0,
        prev_y=225.0,
        vx=0.0,
        vy=-400.0,
        radius=5.0,
        damage=1,
        from_player=False,
        ttl=2.0,
    )
    metrics = compute_threat_metrics(240.0, 100.0, [bullet], player_radius=5.0, lookahead_s=0.4)
    assert metrics.bullets_120 == 1
    assert metrics.bullets_60 == 0
    assert metrics.min_tti is not None and 0.25 <= metrics.min_tti <= 0.35
    assert any(metrics.blocked_lanes)
    assert 0.0 <= metrics.escape_openness < 1.0
    assert metrics.reachability >= 0.0


def test_autopilot_profiles_delay_and_isolated_noise() -> None:
    assert set(AUTOPILOT_POLICIES) == {"novice", "arcade_player", "expert", "oracle_probe"}

    sim = GameSimulation(seed=101, difficulty=Difficulty.ARCADE)
    sim.start_run()

    novice = AutopilotAgent("novice")
    first = novice.next_input(sim)
    assert first.fire is True
    assert novice.last_reason == "reacting"

    # Deterministic default: identical agents produce identical frames
    a1 = AutopilotAgent("arcade_player", noise=0.12, noise_seed=55)
    a2 = AutopilotAgent("arcade_player", noise=0.12, noise_seed=55)
    assert a1.next_input(sim) == a2.next_input(sim)
    assert compute_autoplay_input(sim, "oracle_probe").fire is True


def test_recorder_disk_roundtrip_and_replay_determinism(tmp_path: Path) -> None:
    rec = TelemetryRecorder(
        output_dir=tmp_path,
        run_id="det_test",
        sample_every=10,
        checkpoint_every=30,
        policy_name="oracle_probe",
        policy_meta=AUTOPILOT_POLICIES["oracle_probe"].to_meta(noise=0.0),
    )
    sim = GameSimulation(seed=2025, difficulty=Difficulty.ARCADE, recorder=rec)
    agent = AutopilotAgent("oracle_probe")
    sim.start_run()
    for _ in range(180):
        if sim.phase == GamePhase.GAME_OVER:
            break
        inp = agent.next_input(sim)
        rec.set_decision_reason(agent.last_reason)
        sim.step(inp, FIXED_DT)
    sim.finalize_recording("game_over" if sim.phase == GamePhase.GAME_OVER else "frame_cap")
    t_path, r_path = rec.telemetry_path, rec.replay_path
    assert t_path is not None and t_path.exists()
    assert r_path is not None and r_path.exists()

    header, events, samples = load_telemetry(t_path)
    assert header["schema_version"] == 2
    assert header["difficulty"] == "arcade"
    assert any(ev["kind"] == "stage_enter" for ev in events)
    assert any(ev["kind"] == "run_counters" for ev in events)
    assert any(ev["kind"] == "run_summary" for ev in events)
    assert len(samples) >= 15
    assert "reachability" in samples[0]
    assert "wall_clamped" in samples[0]

    bundle = load_replay(r_path)
    assert bundle.metadata["content_hash"] == sim.content.content_hash
    replay_sim = GameSimulation(
        seed=int(bundle.metadata["seed"]),
        difficulty=Difficulty(str(bundle.metadata["difficulty"])),
    )
    replay_sim.start_run()
    ckpt = dict(bundle.checkpoints)
    checked = 0
    for inp in bundle.inputs:
        replay_sim.step(inp, FIXED_DT)
        if replay_sim.tick in ckpt:
            assert replay_sim.state_hash() == ckpt[replay_sim.tick]
            checked += 1
    assert checked >= 5
    assert replay_sim.state_hash() == sim.state_hash()


def test_analyzer_reports_and_diff(tmp_path: Path) -> None:
    analyzer = _load_analyzer_module()
    base_dir = tmp_path / "base"
    cand_dir = tmp_path / "cand"

    for out_dir, diff in ((base_dir, Difficulty.ARCADE), (cand_dir, Difficulty.VETERAN)):
        rec = TelemetryRecorder(output_dir=out_dir, run_id=f"{diff.value}_s7", sample_every=10)
        sim = GameSimulation(seed=7, difficulty=diff, recorder=rec)
        agent = AutopilotAgent("arcade_player")
        sim.start_run()
        for _ in range(240):
            if sim.phase == GamePhase.GAME_OVER:
                break
            inp = agent.next_input(sim)
            rec.set_decision_reason(agent.last_reason)
            sim.step(inp, FIXED_DT)
        rec.finalize(
            ticks=sim.tick,
            score=sim.score,
            stage_reached=sim.stage_index,
            outcome="game_over" if sim.phase == GamePhase.GAME_OVER else "frame_cap",
            seed=sim.seed,
            difficulty=sim.difficulty.value,
            content_hash=sim.content.content_hash,
        )

    base_rep = analyzer.analyze_directory(base_dir)
    cand_rep = analyzer.analyze_directory(cand_dir)
    diff_rows = analyzer.build_diff(base_rep, cand_rep)
    md = analyzer.format_markdown(cand_rep, diff_rows=diff_rows)
    csv_text = analyzer.format_csv(cand_rep)

    assert "Balance Telemetry Report" in md
    assert "Baseline vs Candidate Diff" in md
    assert "archetype,pattern,bullet_kind" in csv_text
