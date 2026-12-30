"""Unit tests for RNG stream independence, weapons, drops, collisions, and simulation rules."""

from __future__ import annotations

import random

from void_squadron.core.constants import MAX_ENEMY_BULLETS, PITY_TIMER_KILLS
from void_squadron.core.loader import load_content
from void_squadron.core.rng import SeededStreams
from void_squadron.core.state import Difficulty, GamePhase, GameSimulation
from void_squadron.entities import InputFrame
from void_squadron.systems.collision import swept_circle_hit
from void_squadron.systems.weapons import choose_drop


def test_rng_streams_are_independent() -> None:
    a = SeededStreams.from_seed(42)
    b = SeededStreams.from_seed(42)
    # Consume audio & background heavily on b; encounters must remain identical
    for _ in range(100):
        b.audio.random()
        b.background.random()
    assert [a.encounters.random() for _ in range(10)] == [b.encounters.random() for _ in range(10)]


def test_swept_collision_catches_fast_bullet() -> None:
    assert swept_circle_hit(100.0, 0.0, 100.0, 120.0, 4.0, 100.0, 60.0, 8.0)
    assert not swept_circle_hit(100.0, 0.0, 100.0, 120.0, 4.0, 130.0, 60.0, 8.0)


def test_pity_timer_guarantees_drop() -> None:
    content = load_content()
    rng = random.Random(123)
    drop = choose_drop(content.pickups, rng, kills_since_drop=PITY_TIMER_KILLS)
    assert drop is not None
    assert drop in content.pickups


def test_death_loses_at_most_one_weapon_tier() -> None:
    sim = GameSimulation(seed=7, difficulty=Difficulty.ARCADE)
    sim.start_run()
    sim.player.primary_tier = 4
    sim.player.invuln_timer = 0.0
    sim._handle_player_hit()
    assert sim.player.primary_tier == 3
    assert sim.player.lives == 2


def test_deterministic_state_hash_and_budgets() -> None:
    s1 = GameSimulation(seed=1987)
    s2 = GameSimulation(seed=1987)
    s1.start_run()
    s2.start_run()
    inp = InputFrame(move_x=0.2, fire=True)
    for _ in range(360):
        s1.step(inp)
        s2.step(inp)
    assert s1.state_hash() == s2.state_hash()
    assert sum(1 for b in s1.projectiles if not b.from_player) <= MAX_ENEMY_BULLETS
    assert s1.phase in (GamePhase.PLAYING, GamePhase.STAGE_CLEAR)
