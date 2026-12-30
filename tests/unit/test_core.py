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


def test_dynamic_wave_advance_skips_empty_wait() -> None:
    from void_squadron.generation.stage_director import SpawnEvent, StageSchedule

    sim = GameSimulation(seed=1987, difficulty=Difficulty.ARCADE)
    sim.start_run()
    # Replace schedule with two widely spaced regular waves to verify fast-forward after 1.2s empty playfield
    sim.schedule = StageSchedule(
        stage_index=1,
        biome=sim.schedule.biome,
        modifier="none",
        difficulty_budget=20,
        events=(
            SpawnEvent(10.0, "scout", "klaed", 240.0, 740.0),
        ),
        duration_hint=30.0,
    )
    sim._spawn_cursor = 0
    sim.stage_time = 3.2
    sim.enemies.clear()
    for _ in range(110):
        sim.step(InputFrame(fire=False), 1.0 / 60.0)
    assert sim._wave_fast_forward_ticks > 0
    assert len(sim.enemies) == 1


def test_boss_phase_armor_and_shield_carrier_mitigation() -> None:
    from void_squadron.entities import ProjectileEntity
    from void_squadron.generation.stage_director import SpawnEvent

    sim = GameSimulation(seed=42, difficulty=Difficulty.ARCADE)
    sim.start_run()
    sim._spawn_enemy(SpawnEvent(0.0, "scout", "klaed", 240.0, 480.0))
    scout = sim.enemies[0]
    scout.shielded = True
    assert sim._apply_enemy_mitigation(scout, 20) == 13  # 35% reduction

    sim._spawn_enemy(SpawnEvent(0.0, "stage_boss", "klaed", 240.0, 560.0, is_boss=True))
    boss = sim.enemies[1]
    sim._damage_enemy(boss, boss.max_hp // 2, weapon_source="primary_laser")
    assert boss.phase >= 2
    assert boss.phase_armor_timer == 0.75
    assert sim._apply_enemy_mitigation(boss, 40) == 10  # 75% phase transition mitigation
    assert sim._weapon_damage["primary_laser"] == boss.max_hp // 2

    # Combat projectile collision respects phase armor and logs damage
    hp_before = boss.hp
    sim.projectiles.append(
        ProjectileEntity(boss.x, boss.y - 10.0, boss.x, boss.y - 20.0, 0.0, 600.0, 6.0, 40, from_player=True, source_weapon="piercing_beam")
    )
    sim._update_projectiles(1.0 / 60.0)
    sim._resolve_collisions()
    assert hp_before - boss.hp == 10


def test_escalating_extra_life_stage_cap_and_overflow_and_bomb_bonus() -> None:
    from void_squadron.generation.stage_director import SpawnEvent

    vet = GameSimulation(seed=5, difficulty=Difficulty.VETERAN)
    vet.start_run()
    assert vet.next_extra_life == 220_000

    arc = GameSimulation(seed=5, difficulty=Difficulty.ARCADE)
    arc.start_run()
    assert arc.next_extra_life == 100_000
    arc.score = 300_000
    arc._spawn_enemy(SpawnEvent(0.0, "scout", "klaed", 240.0, 400.0))
    arc._damage_enemy(arc.enemies[0], 999)
    assert arc.player.lives == 4
    assert arc.next_extra_life == 500_000

    # Pickup overflow on maxed primary weapon
    arc.player.primary_weapon = "primary_laser"
    arc.player.primary_tier = 4
    score_before = arc.score
    arc._apply_pickup("primary_laser")
    assert arc._pickup_overflow_count == 1
    assert arc.score > score_before

    # Stage clear awards bomb reserve bonus (+1000 per bomb)
    arc.player.bombs = 3
    arc.player.hit_this_stage = True
    arc._spawn_enemy(SpawnEvent(0.0, "stage_boss", "klaed", 240.0, 560.0, is_boss=True))
    boss = arc.active_boss
    assert boss is not None
    score_pre_clear = arc.score
    expected_boss_pts = int(round(boss.score_value * arc.multiplier))
    arc._destroy_enemy(boss, weapon_source="primary_laser")
    assert arc.phase == GamePhase.STAGE_CLEAR
    assert arc.score >= score_pre_clear + expected_boss_pts + 3000


def test_extra_life_triggered_across_all_score_sources() -> None:
    from void_squadron.core.events import EventKind
    from void_squadron.generation.stage_director import SpawnEvent

    # set_difficulty on title syncs displayed next_extra_life
    sim = GameSimulation(seed=19, difficulty=Difficulty.ARCADE)
    assert sim.next_extra_life == 100_000
    sim.set_difficulty(Difficulty.CASUAL)
    assert sim.next_extra_life == 75_000
    sim.set_difficulty(Difficulty.VETERAN)
    assert sim.next_extra_life == 220_000

    # Crossing threshold via score_bonus pickup awards +1 life and emits threshold event value
    sim.set_difficulty(Difficulty.ARCADE)
    sim.start_run()
    sim.score = 99_500
    sim.events.drain()
    sim._apply_pickup("score_bonus")
    assert sim.score >= 100_000
    assert sim.player.lives == 4
    assert sim.next_extra_life == 250_000
    extra_evs = [ev for ev in sim.events.drain() if ev.kind == EventKind.EXTRA_LIFE]
    assert len(extra_evs) == 1 and extra_evs[0].value == 100_000

    # Crossing next threshold on Stage 2 via bomb reserve / flawless stage clear bonus also awards 1UP
    sim._load_stage(2)
    sim.score = 246_000
    sim.player.bombs = 2
    sim.player.hit_this_stage = False
    sim.events.drain()
    sim._spawn_enemy(SpawnEvent(0.0, "stage_boss", "klaed", 240.0, 560.0, is_boss=True))
    boss = sim.active_boss
    assert boss is not None
    sim._destroy_enemy(boss, weapon_source="primary_laser")
    assert sim.player.lives == 5
    assert sim.next_extra_life == 500_000
    stage2_1ups = [ev for ev in sim.events.drain() if ev.kind == EventKind.EXTRA_LIFE]
    assert len(stage2_1ups) == 1 and stage2_1ups[0].value == 250_000



def test_untriggered_mine_expiry_distribution_and_outcomes() -> None:
    from void_squadron.core.constants import FIXED_DT, MINE_FADE_SECONDS, MINE_PRIME_SECONDS
    from void_squadron.core.events import EventKind
    from void_squadron.entities import ProjectileEntity

    counts = {"fade": 0, "implode": 0, "prime": 0}
    n = 600
    sim = GameSimulation(seed=2026, difficulty=Difficulty.ARCADE)
    sim.start_run()
    sim.schedule = sim.schedule  # keep clean start
    for i in range(n):
        sim.enemies.clear()
        sim.projectiles = [
            ProjectileEntity(
                x=240.0,
                y=400.0,
                prev_x=240.0,
                prev_y=400.0,
                vx=0.0,
                vy=0.0,
                radius=9.5,
                damage=1,
                from_player=False,
                is_mine=True,
                kind="mine",
                ttl=0.005,
            )
        ]
        sim.events.drain()
        sim._update_projectiles(FIXED_DT)
        evs = sim.events.drain()
        if any(ev.kind == EventKind.MINE_IMPLODED for ev in evs):
            counts["implode"] += 1
            assert len(sim.projectiles) == 0
        elif sim.projectiles and sim.projectiles[0].mine_state == "fading":
            counts["fade"] += 1
            assert abs(sim.projectiles[0].mine_timer - MINE_FADE_SECONDS) < 1e-6
        elif sim.projectiles and sim.projectiles[0].mine_state == "priming":
            counts["prime"] += 1
            assert abs(sim.projectiles[0].mine_timer - MINE_PRIME_SECONDS) < 1e-6
        else:
            raise AssertionError("Unexpected mine expiry outcome")

    assert 0.34 <= counts["fade"] / n <= 0.46
    assert 0.24 <= counts["implode"] / n <= 0.36
    assert 0.24 <= counts["prime"] / n <= 0.36


def test_fading_mine_is_harmless_and_implosion_emits_radius() -> None:
    from void_squadron.core.constants import FIXED_DT, MINE_FADE_SECONDS
    from void_squadron.core.events import EventKind
    from void_squadron.entities import ProjectileEntity

    sim = GameSimulation(seed=11, difficulty=Difficulty.ARCADE)
    sim.start_run()
    sim.player.invuln_timer = 0.0
    lives_before = sim.player.lives

    # Fading mine directly on top of player causes no damage and disappears smoothly
    sim.projectiles = [
        ProjectileEntity(
            x=sim.player.x,
            y=sim.player.y,
            prev_x=sim.player.x,
            prev_y=sim.player.y,
            vx=0.0,
            vy=0.0,
            radius=9.5,
            damage=1,
            from_player=False,
            is_mine=True,
            kind="mine",
            mine_state="fading",
            mine_timer=0.1,
        )
    ]
    sim._resolve_collisions()
    assert sim.player.lives == lives_before
    for _ in range(10):
        sim._update_projectiles(FIXED_DT)
    assert len(sim.projectiles) == 0

    # Implosion event reports exact mine radius
    sim.events.drain()
    sim.streams.encounters.random = lambda: 0.50  # type: ignore[method-assign]
    sim.projectiles = [
        ProjectileEntity(
            x=200.0,
            y=350.0,
            prev_x=200.0,
            prev_y=350.0,
            vx=0.0,
            vy=0.0,
            radius=10.0,
            damage=1,
            from_player=False,
            is_mine=True,
            kind="mine",
            ttl=0.005,
        )
    ]
    sim._update_projectiles(FIXED_DT)
    evs = sim.events.drain()
    implode_evs = [ev for ev in evs if ev.kind == EventKind.MINE_IMPLODED]
    assert len(implode_evs) == 1
    assert implode_evs[0].value == 10


def test_mine_blast_damage_falloff_and_chain_reaction() -> None:
    from void_squadron.core.constants import (
        FIXED_DT,
        MINE_BLAST_MAX_DAMAGE,
        MINE_BLAST_RADIUS,
        MINE_CHAIN_DELAY_SECONDS,
    )
    from void_squadron.core.events import EventKind
    from void_squadron.entities import ProjectileEntity
    from void_squadron.generation.stage_director import SpawnEvent

    sim = GameSimulation(seed=77, difficulty=Difficulty.ARCADE)
    sim.start_run()
    sim.enemies.clear()
    sim.events.drain()

    # Place player safely far from blast, three chained mines (70px apart), and 3 enemies
    sim.player.x = 400.0
    sim.player.y = 80.0
    sim.player.invuln_timer = 0.0

    # Near enemy (killed by inner blast), edge enemy (takes partial falloff damage), far enemy (unharmed)
    sim._spawn_enemy(SpawnEvent(0.0, "scout", "klaed", 200.0, 420.0))        # 20px away, HP 20 -> killed
    sim._spawn_enemy(SpawnEvent(0.0, "elite_ace", "klaed", 275.0, 400.0))    # 75px away, HP 140 -> damaged < MAX
    sim._spawn_enemy(SpawnEvent(0.0, "scout", "klaed", 380.0, 400.0))        # 180px away -> untouched
    ace = sim.enemies[1]
    far_scout = sim.enemies[2]
    ace_hp_before = ace.hp

    m1 = ProjectileEntity(
        x=200.0, y=400.0, prev_x=200.0, prev_y=400.0, vx=0.0, vy=0.0,
        radius=9.5, damage=1, from_player=False, is_mine=True, kind="mine",
        mine_state="priming", mine_timer=0.01,
    )
    m2 = ProjectileEntity(
        x=200.0, y=330.0, prev_x=200.0, prev_y=330.0, vx=0.0, vy=0.0,
        radius=9.5, damage=1, from_player=False, is_mine=True, kind="mine", ttl=5.0,
    )
    m3 = ProjectileEntity(
        x=200.0, y=260.0, prev_x=200.0, prev_y=260.0, vx=0.0, vy=0.0,
        radius=9.5, damage=1, from_player=False, is_mine=True, kind="mine", ttl=5.0,
    )
    sim.projectiles = [m1, m2, m3]

    # Step 1 tick: m1 explodes, damages near + edge enemies, and chains m2 into priming
    sim._update_projectiles(FIXED_DT)
    assert far_scout in sim.enemies and far_scout.hp == far_scout.max_hp
    assert sim.enemies[0] is ace  # near scout destroyed!
    dmg_dealt = ace_hp_before - ace.hp
    assert 0 < dmg_dealt < MINE_BLAST_MAX_DAMAGE
    assert m2.mine_state == "priming" and m2.mine_chain_depth == 1
    assert m3.mine_state == "armed"

    # Advance past chain delay: m2 explodes and chains m3
    chain_steps = int(MINE_CHAIN_DELAY_SECONDS / FIXED_DT) + 2
    for _ in range(chain_steps):
        sim._update_projectiles(FIXED_DT)
    assert m3.mine_state == "priming" and m3.mine_chain_depth == 2

    # Advance past second chain delay: m3 explodes, all mines cleared, 3 explosion events emitted
    for _ in range(chain_steps):
        sim._update_projectiles(FIXED_DT)
    assert len(sim.projectiles) == 0
    mine_explosions = [ev for ev in sim.events.drain() if ev.kind == EventKind.MINE_EXPLODED]
    assert len(mine_explosions) == 3
    assert all(ev.value == int(round(MINE_BLAST_RADIUS)) for ev in mine_explosions)


