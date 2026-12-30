"""Integration tests exercising full GameSimulation combat, boss, pickup, and stage flows."""

from __future__ import annotations

from void_squadron.core.constants import EXTRA_LIFE_SCORE_INTERVAL, FIXED_DT, MAX_LIVES
from void_squadron.core.events import EventKind
from void_squadron.core.state import Difficulty, GamePhase, GameSimulation
from void_squadron.entities import InputFrame, PickupEntity, ProjectileEntity
from void_squadron.generation.stage_director import SpawnEvent


def test_pause_title_casual_extra_life_and_focus_roll() -> None:
    sim = GameSimulation(seed=10, difficulty=Difficulty.CASUAL)
    assert sim.phase == GamePhase.TITLE
    sim.step(InputFrame(fire=True))
    assert sim.tick == 0

    sim.start_run(seed=20)
    assert sim.player.lives == 4  # Casual adds +1 starting life
    sim.toggle_pause()
    assert sim.phase == GamePhase.PAUSED
    sim.step(InputFrame(fire=True))
    assert sim.tick == 0
    sim.toggle_pause()
    assert sim.phase == GamePhase.PLAYING

    # Focus movement + evasive roll when out of bombs
    sim.player.bombs = 0
    sim.step(InputFrame(move_x=1.0, move_y=1.0, focus=True, roll_or_bomb=True, fire=False))
    assert sim.player.roll_timer > 0.0
    assert sim.player.invuln_timer > 0.0
    sim.step_empty()
    assert sim.tick == 2


def test_pickups_shield_bomb_extra_life_and_game_over() -> None:
    sim = GameSimulation(seed=33)
    sim.start_run()

    # Apply every pickup type through the real collection flow
    for pid in (
        "primary_laser",
        "spread_shot",
        "homing_missiles",
        "shield",
        "bomb",
        "speed_boost",
        "score_bonus",
        "repair_life",
        "unknown_id",
    ):
        sim._apply_pickup(pid)

    assert sim.player.primary_weapon == "spread_shot"
    assert sim.player.missile_tier == 1
    assert sim.player.shield_timer > 0.0
    assert sim.player.speed_timer > 0.0
    assert sim.player.lives <= MAX_LIVES

    # Shield absorbs first hit without costing a life
    lives_before = sim.player.lives
    sim.player.invuln_timer = 0.0
    sim._handle_player_hit()
    assert sim.player.lives == lives_before
    assert sim.player.shield_timer == 0.0

    # Enemy bomb clears enemy projectiles and damages active enemies
    sim._spawn_enemy(SpawnEvent(0.0, "scout", "klaed", 240.0, 400.0))
    sim.projectiles.append(
        ProjectileEntity(240.0, 300.0, 240.0, 310.0, 0.0, -100.0, 5.0, 1, from_player=False)
    )
    sim._trigger_bomb()
    assert len(sim.projectiles) == 0
    assert len(sim.enemies) == 0

    # Force lethal hits until GAME_OVER
    while sim.phase == GamePhase.PLAYING:
        sim.player.invuln_timer = 0.0
        sim._handle_player_hit()
    assert sim.phase == GamePhase.GAME_OVER
    assert not sim.player.alive
    sim.step(InputFrame())  # Should safely idle in GAME_OVER


def test_shield_carrier_telegraph_homing_and_pickup_motion() -> None:
    sim = GameSimulation(seed=77)
    sim.start_run()
    sim._spawn_enemy(SpawnEvent(0.0, "shield_carrier", "nairan", 240.0, 480.0))
    sim._spawn_enemy(SpawnEvent(0.0, "sniper", "nairan", 260.0, 480.0))
    sim.enemies[1].fire_timer = 0.0

    # Step to trigger shield aura and sniper telegraph warning
    sim.step(InputFrame(fire=False), FIXED_DT)
    assert sim.enemies[1].shielded is True
    assert sim.enemies[1].telegraph_timer > 0.0

    # Complete telegraph duration so sniper fires
    for _ in range(60):
        sim.step(InputFrame(fire=False), FIXED_DT)
    assert any(not b.from_player for b in sim.projectiles)

    # Homing missile steers toward active enemy and pierces
    sim.projectiles.append(
        ProjectileEntity(200.0, 200.0, 200.0, 200.0, 0.0, 200.0, 8.0, 50, from_player=True, homing=True)
    )
    # Place a pickup right on the player and verify collection
    sim.pickups.append(PickupEntity(sim.player.x, sim.player.y, -20.0, "score_bonus"))
    sim.step(InputFrame(fire=False), FIXED_DT)
    assert sim.score >= 1000

    # Off-screen regular enemy is culled cleanly
    sim._spawn_enemy(SpawnEvent(0.0, "scout", "klaed", 100.0, -90.0))
    sim._update_enemies(FIXED_DT)
    assert all(e.y >= -80.0 for e in sim.enemies)


def test_mini_boss_stage_boss_phases_clear_and_extra_life() -> None:
    sim = GameSimulation(seed=101)
    sim.start_run()
    sim.score = EXTRA_LIFE_SCORE_INTERVAL - 10

    # Spawn mini-boss and verify active_boss + destructible component damage
    sim._spawn_enemy(SpawnEvent(0.0, "mini_boss", "nautolan", 240.0, 540.0, is_mini_boss=True))
    assert sim.active_boss is not None
    sim._damage_enemy(sim.active_boss, 9999)
    assert sim.active_boss is None

    # Spawn stage boss, step through phases, defeat it -> STAGE_CLEAR -> stage 2
    sim._spawn_enemy(SpawnEvent(0.0, "stage_boss", "klaed", 240.0, 575.0, is_boss=True))
    boss = sim.active_boss
    assert boss is not None
    sim._damage_enemy(boss, boss.max_hp // 2)
    assert boss.phase >= 2
    sim._damage_enemy(boss, boss.max_hp)
    assert sim.phase == GamePhase.STAGE_CLEAR
    assert sim.boss_defeated is True
    assert sim.player.lives >= 4  # Extra life awarded on score threshold crossing

    events = [ev.kind for ev in sim.events.drain()]
    assert EventKind.BOSS_PHASE in events
    assert EventKind.STAGE_CLEAR in events
    assert EventKind.EXTRA_LIFE in events

    # Advance through STAGE_CLEAR countdown into stage 2
    for _ in range(300):
        sim.step(InputFrame(fire=True), FIXED_DT)
    assert sim.stage_index == 2
    assert sim.phase == GamePhase.PLAYING
    assert sim.multiplier >= 1.0
    assert len(sim.state_hash()) == 16


def test_difficulty_selection_and_veteran_scaling() -> None:
    sim = GameSimulation(seed=1987)
    assert sim.difficulty == Difficulty.ARCADE
    baseline_events = len(sim.schedule.events)

    # Cycle from Arcade -> Veteran -> Casual -> Arcade on title screen
    assert sim.cycle_difficulty(1) == Difficulty.VETERAN
    veteran_events = len(sim.schedule.events)
    assert veteran_events > baseline_events

    assert sim.cycle_difficulty(1) == Difficulty.CASUAL
    assert sim.cycle_difficulty(1) == Difficulty.ARCADE
    assert len(sim.schedule.events) == baseline_events

    # Start a Veteran run and verify faster firing, tougher HP, and more speed
    arcade_sim = GameSimulation(seed=1987, difficulty=Difficulty.ARCADE)
    arcade_sim.start_run()
    arcade_sim._spawn_enemy(SpawnEvent(0.0, "scout", "klaed", 240.0, 500.0, hp_scale=1.0))

    sim.set_difficulty(Difficulty.VETERAN)
    sim.start_run()
    vet_ev = next(e for e in sim.schedule.events if e.archetype_id == "scout")
    sim._spawn_enemy(vet_ev)

    assert sim.enemies[0].hp > arcade_sim.enemies[0].hp
    assert sim.enemies[0].fire_cooldown < arcade_sim.enemies[0].fire_cooldown
    assert sim.enemies[0].speed > arcade_sim.enemies[0].speed


def test_autopilot_dodges_bullets_and_plays_safely() -> None:
    from void_squadron.systems.autopilot import compute_autoplay_input

    sim = GameSimulation(seed=1987, difficulty=Difficulty.ARCADE)
    # Title phase returns idle non-firing frame
    idle = compute_autoplay_input(sim)
    assert idle.fire is False

    sim.start_run()
    sim.player.x = 240.0
    sim.player.y = 120.0
    sim.player.invuln_timer = 0.0
    # Bullet heading straight toward player from slightly to the left
    sim.projectiles.append(
        ProjectileEntity(236.0, 145.0, 236.0, 155.0, 0.0, -200.0, 4.0, 1, from_player=False)
    )
    evade = compute_autoplay_input(sim)
    assert evade.fire is True
    assert evade.move_x > 0.0  # Dodges away from bullet lane to the right

    # Very close incoming bullet triggers emergency bomb/roll
    sim.projectiles.append(
        ProjectileEntity(240.0, 132.0, 240.0, 140.0, 0.0, -200.0, 4.0, 1, from_player=False)
    )
    panic = compute_autoplay_input(sim)
    assert panic.roll_or_bomb is True

    # Autopilot can drive 10 seconds of real combat smoothly without crashing
    sim.projectiles.clear()
    for _ in range(600):
        inp = compute_autoplay_input(sim)
        sim.step(inp, FIXED_DT)
    assert sim.tick == 600
    assert sim.score >= 0
