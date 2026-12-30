"""Property tests validating 100+ seeded stage schedules and budget safety bounds."""

from __future__ import annotations

from void_squadron.core.loader import load_content
from void_squadron.core.rng import SeededStreams
from void_squadron.generation.stage_director import build_stage_schedule


def test_hundred_seeds_produce_valid_schedules() -> None:
    content = load_content()
    for seed in range(1, 101):
        streams = SeededStreams.from_seed(seed)
        prev_biome = None
        for stage in range(1, 6):
            sched = build_stage_schedule(stage, content, streams)
            assert sched.difficulty_budget > 0
            assert sched.difficulty_budget <= 140
            assert len(sched.events) > 0
            assert any(e.is_mini_boss for e in sched.events)
            assert any(e.is_boss for e in sched.events)
            if prev_biome is not None:
                assert sched.biome.id != prev_biome
            prev_biome = sched.biome.id


def test_veteran_spawns_more_enemies_and_swarms_than_arcade() -> None:
    content = load_content()
    for seed in (1, 42, 1987):
        arcade_sched = build_stage_schedule(1, content, SeededStreams.from_seed(seed), difficulty="arcade")
        veteran_sched = build_stage_schedule(1, content, SeededStreams.from_seed(seed), difficulty="veteran")

        assert veteran_sched.difficulty_budget <= 140
        assert len(veteran_sched.events) > len(arcade_sched.events)

        arcade_swarms = sum(1 for e in arcade_sched.events if e.archetype_id == "swarm_drone")
        veteran_swarms = sum(1 for e in veteran_sched.events if e.archetype_id == "swarm_drone")
        assert veteran_swarms > arcade_swarms
        assert any(e.is_mini_boss for e in veteran_sched.events)
        assert any(e.is_boss for e in veteran_sched.events)
