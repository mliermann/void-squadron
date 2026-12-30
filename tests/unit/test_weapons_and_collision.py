"""Unit tests for weapon profiles, tiers, missiles, drop tables, and collision edge cases."""

from __future__ import annotations

import math
import random

from void_squadron.core.loader import load_content
from void_squadron.entities import PlayerState
from void_squadron.systems.collision import distance, point_to_segment_dist_sq, swept_circle_hit
from void_squadron.systems.weapons import choose_drop, fire_player_weapons


def test_primary_laser_tiers_one_to_four() -> None:
    expected = {1: 1, 2: 2, 3: 3, 4: 4}
    for tier, count in expected.items():
        p = PlayerState(primary_weapon="primary_laser", primary_tier=tier)
        shots = fire_player_weapons(p, 0.016)
        assert len(shots) == count
        assert all(s.from_player for s in shots)


def test_spread_rapid_piercing_and_homing_missiles() -> None:
    # Spread fan scales up and stays odd
    p_spread = PlayerState(primary_weapon="spread_shot", primary_tier=2)
    assert len(fire_player_weapons(p_spread, 0.016)) == 5

    # Rapid pulse scales from 2 to 3 barrels
    p_rapid_lo = PlayerState(primary_weapon="rapid_pulse", primary_tier=1)
    p_rapid_hi = PlayerState(primary_weapon="rapid_pulse", primary_tier=3)
    assert len(fire_player_weapons(p_rapid_lo, 0.016)) == 2
    assert len(fire_player_weapons(p_rapid_hi, 0.016)) == 3

    # Piercing beam scales from 1 to 2 rails
    p_beam_lo = PlayerState(primary_weapon="piercing_beam", primary_tier=1)
    p_beam_hi = PlayerState(primary_weapon="piercing_beam", primary_tier=4)
    shots_lo = fire_player_weapons(p_beam_lo, 0.016)
    shots_hi = fire_player_weapons(p_beam_hi, 0.016)
    assert len(shots_lo) == 1 and shots_lo[0].piercing
    assert len(shots_hi) == 2 and all(s.piercing for s in shots_hi)

    # Homing missiles fire single at tier 1 and twin at tier 2+
    p_m1 = PlayerState(missile_tier=1)
    p_m2 = PlayerState(missile_tier=2)
    assert sum(1 for s in fire_player_weapons(p_m1, 0.016) if s.homing) == 1
    assert sum(1 for s in fire_player_weapons(p_m2, 0.016) if s.homing) == 2


def test_choose_drop_force_empty_and_no_drop() -> None:
    content = load_content()
    assert choose_drop({}, random.Random(1), kills_since_drop=0, force_drop=True) is None
    assert choose_drop(content.pickups, random.Random(1), kills_since_drop=0, force_drop=True) in content.pickups

    # With a seeded RNG that rolls above base_chance (0.14), no drop is emitted
    class HighRng(random.Random):
        def random(self) -> float:
            return 0.99

    assert choose_drop(content.pickups, HighRng(), kills_since_drop=0) is None


def test_collision_degenerate_segment_and_distance() -> None:
    assert point_to_segment_dist_sq(3.0, 4.0, 0.0, 0.0, 0.0, 0.0) == 25.0
    assert swept_circle_hit(10.0, 10.0, 10.0, 10.0, 4.0, 12.0, 10.0, 4.0)
    assert math.isclose(distance(0.0, 0.0, 3.0, 4.0), 5.0)
