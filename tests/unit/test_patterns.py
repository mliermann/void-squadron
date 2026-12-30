"""Unit tests covering all movement primitives and enemy/boss bullet patterns."""

from __future__ import annotations

import math

from void_squadron.core.constants import LOGICAL_WIDTH, SAFE_MARGIN_X
from void_squadron.entities import EnemyEntity
from void_squadron.patterns import build_enemy_projectiles, update_enemy_position


def _make_enemy(
    movement: str = "straight",
    fire_pattern: str = "aimed_single",
    x: float = 240.0,
    y: float = 520.0,
    phase: int = 1,
    is_boss: bool = False,
    age: float = 0.0,
) -> EnemyEntity:
    return EnemyEntity(
        entity_id=1,
        archetype_id="test",
        faction="klaed",
        x=x,
        y=y,
        origin_x=x,
        hp=100,
        max_hp=100,
        radius=20.0,
        speed=100.0,
        score_value=100,
        movement=movement,
        fire_pattern=fire_pattern,
        fire_cooldown=1.0,
        age=age,
        phase=phase,
        is_boss=is_boss,
    )


def test_all_movement_primitives_stay_within_bounds() -> None:
    movements = [
        "straight",
        "sine",
        "swoop_retreat",
        "drift_pause",
        "lane_stop",
        "escort_hover",
        "diagonal_sweep",
        "orbit_adaptive",
        "boss_patrol",
        "unknown_fallback",
    ]
    for mv in movements:
        enemy = _make_enemy(movement=mv, x=240.0, y=640.0, is_boss=(mv == "boss_patrol"))
        for _ in range(12):
            update_enemy_position(enemy, 0.25, player_x=40.0)
            assert SAFE_MARGIN_X + enemy.radius <= enemy.x <= LOGICAL_WIDTH - SAFE_MARGIN_X - enemy.radius
            assert math.isfinite(enemy.x) and math.isfinite(enemy.y)


def test_swoop_lane_stop_and_drift_late_branches() -> None:
    swooper = _make_enemy(movement="swoop_retreat", y=400.0, age=3.0)
    y_before = swooper.y
    update_enemy_position(swooper, 0.2, player_x=240.0)
    assert swooper.y > y_before

    drifter = _make_enemy(movement="drift_pause", y=400.0, age=7.0)
    y_before = drifter.y
    update_enemy_position(drifter, 0.2, player_x=240.0)
    assert drifter.y < y_before

    sniper = _make_enemy(movement="lane_stop", y=500.0, age=8.0)
    y_before = sniper.y
    update_enemy_position(sniper, 0.2, player_x=240.0)
    assert sniper.y > y_before


def test_all_fire_patterns_emit_expected_projectiles() -> None:
    assert build_enemy_projectiles(_make_enemy(fire_pattern="none"), 240.0, 96.0, 1.0) == []
    assert len(build_enemy_projectiles(_make_enemy(fire_pattern="aimed_single"), 240.0, 96.0, 1.0)) == 1
    assert len(build_enemy_projectiles(_make_enemy(fire_pattern="aimed_volley"), 240.0, 96.0, 1.0)) == 2
    assert len(build_enemy_projectiles(_make_enemy(fire_pattern="fan_three"), 240.0, 96.0, 1.0)) == 3
    assert len(build_enemy_projectiles(_make_enemy(fire_pattern="radial_ring", age=1.2), 240.0, 96.0, 1.0)) == 9
    assert len(build_enemy_projectiles(_make_enemy(fire_pattern="telegraphed_beam"), 240.0, 96.0, 1.0)) == 3

    mines = build_enemy_projectiles(_make_enemy(fire_pattern="drop_mine"), 240.0, 96.0, 1.0)
    assert len(mines) == 1 and mines[0].is_mine

    assert len(build_enemy_projectiles(_make_enemy(fire_pattern="spiral_alternating", age=0.5), 240.0, 96.0, 1.0)) == 4
    assert len(build_enemy_projectiles(_make_enemy(fire_pattern="spiral_alternating", age=1.5), 240.0, 96.0, 1.0)) == 4

    assert len(build_enemy_projectiles(_make_enemy(fire_pattern="alternating_lanes", phase=1), 240.0, 96.0, 1.0)) == 4
    assert len(build_enemy_projectiles(_make_enemy(fire_pattern="alternating_lanes", phase=2), 240.0, 96.0, 1.0)) == 5

    # Boss rotating spiral across phases 1..4
    p1 = build_enemy_projectiles(_make_enemy(fire_pattern="rotating_spiral", phase=1, is_boss=True), 240.0, 96.0, 1.0)
    p3 = build_enemy_projectiles(_make_enemy(fire_pattern="rotating_spiral", phase=3, is_boss=True), 240.0, 96.0, 1.0)
    assert len(p1) == 6
    assert len(p3) == 13


def test_all_enemy_archetypes_move_continuously() -> None:
    from void_squadron.core.loader import load_content

    content = load_content()
    for arch_id, arch in content.enemies.items():
        e = EnemyEntity(
            entity_id=7,
            archetype_id=arch_id,
            faction="klaed",
            x=180.0,
            y=748.0,
            origin_x=180.0,
            hp=arch.hp,
            max_hp=arch.hp,
            radius=arch.radius,
            speed=arch.speed,
            score_value=arch.score,
            movement=arch.movement,
            fire_pattern=arch.fire_pattern,
            fire_cooldown=arch.fire_cooldown,
            is_boss=(arch_id == "stage_boss"),
            is_mini_boss=(arch_id == "mini_boss"),
        )
        xs = [e.x]
        ys = [e.y]
        frozen_streak = 0
        max_frozen_streak = 0
        for _ in range(720):  # 12 seconds
            px, py = e.x, e.y
            update_enemy_position(e, 1.0 / 60.0, player_x=310.0)
            xs.append(e.x)
            ys.append(e.y)
            if abs(e.x - px) < 0.02 and abs(e.y - py) < 0.02:
                frozen_streak += 1
                max_frozen_streak = max(max_frozen_streak, frozen_streak)
            else:
                frozen_streak = 0
            if not (e.is_boss or e.is_mini_boss) and (e.y < -80.0 or (e.age > 3.0 and e.y > 800.0)):
                break

        assert (max(xs) - min(xs)) >= 50.0, f"{arch_id} lacked horizontal movement"
        assert (max(ys) - min(ys)) >= 120.0, f"{arch_id} lacked vertical movement"
        assert max_frozen_streak < 15, f"{arch_id} stalled for {max_frozen_streak} ticks"
        if arch_id == "sniper":
            # Sniper must retreat cleanly rather than deadlocking at y=540
            assert e.y > 760.0


def test_boss_patrol_is_smooth_across_entry_and_phase_changes() -> None:
    for is_boss, start_y in ((True, 800.0), (False, 784.0)):
        e = _make_enemy(
            movement="boss_patrol",
            x=240.0,
            y=start_y,
            phase=1,
            is_boss=is_boss,
        )
        e.speed = 42.0 if is_boss else 48.0
        prev_dx = 0.0
        prev_dy = 0.0
        max_step = 0.0
        max_accel = 0.0
        for tick in range(1200):
            if tick in (360, 620, 880):
                e.phase = min(4, e.phase + 1)
            px, py = e.x, e.y
            update_enemy_position(e, 1.0 / 60.0, player_x=240.0)
            dx = e.x - px
            dy = e.y - py
            max_step = max(max_step, math.hypot(dx, dy))
            if tick > 0:
                max_accel = max(max_accel, math.hypot(dx - prev_dx, dy - prev_dy))
            prev_dx, prev_dy = dx, dy
        assert max_step < 3.5, f"jagged boss velocity step: {max_step}"
        assert max_accel < 0.4, f"jagged boss acceleration spike: {max_accel}"

