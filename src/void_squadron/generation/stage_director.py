"""Seeded StageDirector building bounded, non-overlapping encounter schedules."""

from __future__ import annotations

from dataclasses import dataclass

from void_squadron.core.constants import LOGICAL_HEIGHT, LOGICAL_WIDTH, SAFE_MARGIN_X
from void_squadron.core.loader import BiomeDef, ContentBundle
from void_squadron.core.rng import SeededStreams

STAGE_MODIFIERS: tuple[str, ...] = (
    "none",
    "ion_surge",
    "armored_escorts",
    "rapid_reinforcements",
    "mine_corridor",
)


@dataclass(frozen=True, slots=True)
class SpawnEvent:
    trigger_time: float
    archetype_id: str
    faction: str
    x: float
    y: float
    is_boss: bool = False
    is_mini_boss: bool = False
    hp_scale: float = 1.0
    score_scale: float = 1.0
    phase_label: str = "act_1"


@dataclass(frozen=True, slots=True)
class StageSchedule:
    stage_index: int
    biome: BiomeDef
    modifier: str
    difficulty_budget: int
    events: tuple[SpawnEvent, ...]
    duration_hint: float


def choose_biome_for_stage(stage_index: int, content: ContentBundle, streams: SeededStreams) -> BiomeDef:
    """Deterministic biome rotation avoiding immediate repeats."""
    biomes = content.biomes
    if stage_index <= 1:
        return biomes[0]
    prev_idx = (stage_index - 2) % len(biomes)
    # Shuffle deterministically by cycle block
    cycle = (stage_index - 1) // len(biomes)
    order = list(range(len(biomes)))
    if cycle > 0:
        local_rng = streams.chunk_rng(10_000 + cycle)
        local_rng.shuffle(order)
    candidate = order[(stage_index - 1) % len(biomes)]
    if candidate == prev_idx:
        candidate = (candidate + 1) % len(biomes)
    return biomes[candidate]


def _pick_faction(biome: BiomeDef, streams: SeededStreams) -> str:
    items = list(biome.faction_weights.items())
    total = sum(w for _, w in items)
    r = streams.encounters.random() * total
    acc = 0.0
    for name, weight in items:
        acc += weight
        if r <= acc:
            return name
    return items[0][0]


def build_stage_schedule(
    stage_index: int,
    content: ContentBundle,
    streams: SeededStreams,
) -> StageSchedule:
    """Construct a complete INTRO -> ACT I -> ACT II -> MINI-BOSS -> RECOVERY -> ACT III -> BOSS schedule."""
    biome = choose_biome_for_stage(stage_index, content, streams)
    modifier = STAGE_MODIFIERS[(stage_index // 5) % len(STAGE_MODIFIERS)] if stage_index % 5 == 0 else "none"
    # Bounded difficulty budget scaling gently across endless stages
    budget = min(140, 28 + stage_index * 10)
    hp_scale = min(3.2, 1.0 + (stage_index - 1) * 0.18)
    score_scale = 1.0 + (stage_index - 1) * 0.15

    rng = streams.encounters
    formations = list(content.formations.values())
    regular_pool = ["scout", "interceptor", "swarm_drone", "bomber", "sniper", "shield_carrier", "mine_layer", "elite_ace"]

    events: list[SpawnEvent] = []
    t = 6.0  # 6-second calm INTRO

    def add_wave(phase_label: str, waves: int, max_threat: int, pool: list[str]) -> None:
        nonlocal t
        for _ in range(waves):
            formation = rng.choice(formations)
            archetype_id = rng.choice(pool)
            archetype = content.enemies[archetype_id]
            faction = _pick_faction(biome, streams)
            anchor_x = rng.uniform(115.0, LOGICAL_WIDTH - 115.0)
            spent = 0
            for slot in formation.slots:
                if spent + archetype.threat_cost > max_threat and spent > 0:
                    break
                sx = max(
                    SAFE_MARGIN_X + archetype.radius,
                    min(LOGICAL_WIDTH - SAFE_MARGIN_X - archetype.radius, anchor_x + slot.x_offset),
                )
                sy = LOGICAL_HEIGHT + 28.0 + slot.y_offset
                events.append(
                    SpawnEvent(
                        trigger_time=round(t + slot.delay, 3),
                        archetype_id=archetype_id,
                        faction=faction,
                        x=round(sx, 2),
                        y=round(sy, 2),
                        hp_scale=hp_scale,
                        score_scale=score_scale,
                        phase_label=phase_label,
                    )
                )
                spent += archetype.threat_cost
            t += max(4.2, formation.min_lead_seconds * 4.5)

    # Act I: teach silhouettes and safe dodge lanes
    early_pool = ["scout", "swarm_drone", "interceptor"] if stage_index == 1 else regular_pool[:6]
    add_wave("act_1", 5, max(8, budget // 3), early_pool)

    # Act II: introduce durable units & telegraphed threats
    mid_pool = ["interceptor", "bomber", "sniper", "shield_carrier", "mine_layer"]
    add_wave("act_2", 5, max(12, budget // 2), mid_pool)

    # Mini-boss around ~50-90s
    mb_time = round(max(52.0, t + 1.5), 3)
    events.append(
        SpawnEvent(
            trigger_time=mb_time,
            archetype_id="mini_boss",
            faction=_pick_faction(biome, streams),
            x=LOGICAL_WIDTH * 0.5,
            y=LOGICAL_HEIGHT + 64.0,
            is_mini_boss=True,
            hp_scale=hp_scale,
            score_scale=score_scale,
            phase_label="mini_boss",
        )
    )
    t = mb_time + 12.0  # brief recovery & fight lead-in

    # Act III: high-tempo mixed finale
    late_pool = regular_pool if stage_index >= 2 else ["interceptor", "bomber", "sniper", "elite_ace"]
    add_wave("act_3", 4, max(14, int(budget * 0.65)), late_pool)

    # Stage boss
    boss_time = round(t + 2.5, 3)
    events.append(
        SpawnEvent(
            trigger_time=boss_time,
            archetype_id="stage_boss",
            faction=_pick_faction(biome, streams),
            x=LOGICAL_WIDTH * 0.5,
            y=LOGICAL_HEIGHT + 80.0,
            is_boss=True,
            hp_scale=hp_scale,
            score_scale=score_scale,
            phase_label="boss",
        )
    )

    events.sort(key=lambda e: e.trigger_time)
    return StageSchedule(
        stage_index=stage_index,
        biome=biome,
        modifier=modifier,
        difficulty_budget=budget,
        events=tuple(events),
        duration_hint=boss_time + 28.0,
    )
