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
