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
    n = len(biomes)
    if stage_index <= 1:
        return biomes[0]

    prev = 0
    for idx in range(2, stage_index + 1):
        cycle = (idx - 1) // n
        order = list(range(n))
        if cycle > 0:
            streams.chunk_rng(10_000 + cycle).shuffle(order)
        candidate = order[(idx - 1) % n]
        if candidate == prev:
            candidate = (candidate + 1) % n
        prev = candidate
    return biomes[prev]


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


@dataclass(frozen=True, slots=True)
class SpawnDifficultyProfile:
    budget_scale: float
    hp_mult: float
    score_mult: float
    act_1_waves: int
    act_2_waves: int
    act_3_waves: int
    swarm_bonus_per_act: int
    swarm_drone_count: int
    max_threat_scale: float
    wave_gap_scale: float
    min_wave_gap: float
    extra_escort_drones: int


SPAWN_DIFFICULTY_PROFILES: dict[str, SpawnDifficultyProfile] = {
    "casual": SpawnDifficultyProfile(
        budget_scale=0.78,
        hp_mult=0.78,
        score_mult=0.90,
        act_1_waves=4,
        act_2_waves=4,
        act_3_waves=3,
        swarm_bonus_per_act=0,
        swarm_drone_count=0,
        max_threat_scale=0.85,
        wave_gap_scale=0.92,
        min_wave_gap=3.6,
        extra_escort_drones=0,
    ),
    "arcade": SpawnDifficultyProfile(
        budget_scale=1.0,
        hp_mult=1.0,
        score_mult=1.0,
        act_1_waves=5,
        act_2_waves=5,
        act_3_waves=4,
        swarm_bonus_per_act=0,
        swarm_drone_count=0,
        max_threat_scale=1.0,
        wave_gap_scale=0.88,
        min_wave_gap=3.5,
        extra_escort_drones=0,
    ),
    "veteran": SpawnDifficultyProfile(
        budget_scale=1.35,
        hp_mult=1.22,
        score_mult=1.25,
        act_1_waves=7,
        act_2_waves=7,
        act_3_waves=6,
        swarm_bonus_per_act=2,
        swarm_drone_count=5,
        max_threat_scale=1.40,
        wave_gap_scale=0.68,
        min_wave_gap=2.6,
        extra_escort_drones=1,
    ),
}


def build_stage_schedule(
    stage_index: int,
    content: ContentBundle,
    streams: SeededStreams,
    difficulty: str = "arcade",
) -> StageSchedule:
    """Construct a complete INTRO -> ACT I -> ACT II -> MINI-BOSS -> RECOVERY -> ACT III -> BOSS schedule."""
    profile = SPAWN_DIFFICULTY_PROFILES.get(difficulty, SPAWN_DIFFICULTY_PROFILES["arcade"])
    biome = choose_biome_for_stage(stage_index, content, streams)
    modifier = STAGE_MODIFIERS[(stage_index // 5) % len(STAGE_MODIFIERS)] if stage_index % 5 == 0 else "none"
    # Bounded difficulty budget scaling gently across endless stages (arcade remains baseline)
    base_budget = 28 + stage_index * 10
    budget = min(140, max(12, int(round(base_budget * profile.budget_scale))))
    hp_scale = min(3.8, (1.0 + (stage_index - 1) * 0.22) * profile.hp_mult)
    score_scale = (1.0 + (stage_index - 1) * 0.15) * profile.score_mult
    stage_gap_mult = 1.0 if stage_index == 1 else (0.88 if stage_index == 2 else 0.80)
    eff_wave_gap_scale = profile.wave_gap_scale * stage_gap_mult
    eff_min_wave_gap = profile.min_wave_gap * stage_gap_mult

    rng = streams.encounters
    formations = list(content.formations.values())
    regular_pool = ["scout", "interceptor", "swarm_drone", "bomber", "sniper", "shield_carrier", "mine_layer", "elite_ace"]

    events: list[SpawnEvent] = []
    t = 6.0 if difficulty != "veteran" else 4.5  # shorter calm INTRO on Veteran

    def add_swarm_burst(phase_label: str, count: int) -> None:
        """Spawn a tight V-chevron burst of agile swarm drones."""
        nonlocal t
        drone = content.enemies["swarm_drone"]
        faction = _pick_faction(biome, streams)
        anchor_x = rng.uniform(110.0, LOGICAL_WIDTH - 110.0)
        half = count // 2
        for idx in range(count):
            offset_idx = idx - half
            sx = max(
                SAFE_MARGIN_X + drone.radius,
                min(LOGICAL_WIDTH - SAFE_MARGIN_X - drone.radius, anchor_x + offset_idx * 42.0),
            )
            sy = LOGICAL_HEIGHT + 24.0 + abs(offset_idx) * 26.0
            events.append(
                SpawnEvent(
                    trigger_time=round(t + abs(offset_idx) * 0.14, 3),
                    archetype_id="swarm_drone",
                    faction=faction,
                    x=round(sx, 2),
                    y=round(sy, 2),
                    hp_scale=hp_scale,
                    score_scale=score_scale,
                    phase_label=phase_label,
                )
            )
        t += max(2.2, 2.8 * eff_wave_gap_scale)

    def add_wave(phase_label: str, waves: int, max_threat: int, pool: list[str]) -> None:
        nonlocal t
        swarm_interval = max(1, waves // (profile.swarm_bonus_per_act + 1)) if profile.swarm_bonus_per_act > 0 else 0
        swarms_added = 0
        for wave_idx in range(waves):
            formation = rng.choice(formations)
            wave_pool = ["scout", "swarm_drone"] if (stage_index == 1 and phase_label == "act_1" and wave_idx < 2) else pool
            archetype_id = rng.choice(wave_pool)
            archetype = content.enemies[archetype_id]
            faction = _pick_faction(biome, streams)
            anchor_x = rng.uniform(115.0, LOGICAL_WIDTH - 115.0)
            spent = 0
            effective_max_threat = max(archetype.threat_cost, int(round(max_threat * profile.max_threat_scale)))
            for slot in formation.slots:
                if spent + archetype.threat_cost > effective_max_threat and spent > 0:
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

            # Veteran adds flanking swarm drone escorts alongside regular formations
            if profile.extra_escort_drones > 0 and archetype_id != "swarm_drone":
                drone = content.enemies["swarm_drone"]
                for esc_idx in range(profile.extra_escort_drones):
                    side = -1.0 if esc_idx % 2 == 0 else 1.0
                    ex = max(
                        SAFE_MARGIN_X + drone.radius,
                        min(LOGICAL_WIDTH - SAFE_MARGIN_X - drone.radius, anchor_x + side * (135.0 + (esc_idx // 2) * 38.0)),
                    )
                    events.append(
                        SpawnEvent(
                            trigger_time=round(t + 0.35 + (esc_idx // 2) * 0.25, 3),
                            archetype_id="swarm_drone",
                            faction=faction,
                            x=round(ex, 2),
                            y=round(LOGICAL_HEIGHT + 36.0 + (esc_idx // 2) * 24.0, 2),
                            hp_scale=hp_scale,
                            score_scale=score_scale,
                            phase_label=phase_label,
                        )
                    )

            t += max(eff_min_wave_gap, formation.min_lead_seconds * 4.5 * eff_wave_gap_scale)

            if (
                profile.swarm_bonus_per_act > 0
                and swarms_added < profile.swarm_bonus_per_act
                and (wave_idx + 1) % swarm_interval == 0
            ):
                add_swarm_burst(phase_label, profile.swarm_drone_count)
                swarms_added += 1

    # Act I: teach silhouettes and safe dodge lanes
    early_pool = ["scout", "swarm_drone", "interceptor"] if stage_index == 1 else regular_pool[:6]
    add_wave("act_1", profile.act_1_waves, max(8, budget // 3), early_pool)

    # Act II: introduce durable units & telegraphed threats
    mid_pool = ["interceptor", "bomber", "sniper", "shield_carrier", "mine_layer"]
    add_wave("act_2", profile.act_2_waves, max(12, budget // 2), mid_pool)

    # Mini-boss around ~50-90s
    mb_time = round(max(44.0 if difficulty == "veteran" else 52.0, t + 1.5), 3)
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
    t = mb_time + (9.0 if difficulty == "veteran" else 12.0)  # brief recovery & fight lead-in

    # Act III: high-tempo mixed finale
    late_pool = regular_pool if stage_index >= 2 else ["interceptor", "bomber", "sniper", "elite_ace"]
    add_wave("act_3", profile.act_3_waves, max(14, int(budget * 0.65)), late_pool)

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
