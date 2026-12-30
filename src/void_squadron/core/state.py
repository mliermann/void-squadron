"""Headless fixed-timestep GameSimulation completely decoupled from Arcade rendering."""

from __future__ import annotations

import hashlib
import math
from dataclasses import asdict, dataclass
from enum import Enum

from void_squadron.core.constants import (
    EXTRA_LIFE_SCORE_INTERVAL,
    FIXED_DT,
    LOGICAL_HEIGHT,
    LOGICAL_WIDTH,
    MAX_BOMBS,
    MAX_ENEMIES,
    MAX_ENEMY_BULLETS,
    MAX_LIVES,
    MAX_PLAYER_BULLETS,
    PLAYER_BASE_SPEED,
    PLAYER_FOCUS_MULTIPLIER,
    PLAYER_HITBOX_RADIUS,
    PLAYER_INVULN_SECONDS,
    PLAYER_PICKUP_RADIUS,
    RESPAWN_INVULN_SECONDS,
    ROLL_COOLDOWN_SECONDS,
    ROLL_DURATION_SECONDS,
    SAFE_MARGIN_BOTTOM,
    SAFE_MARGIN_TOP,
    SAFE_MARGIN_X,
    STARTING_BOMBS,
    STARTING_LIVES,
)
from void_squadron.core.events import EventKind, EventQueue, GameEvent
from void_squadron.core.loader import ContentBundle, load_content
from void_squadron.core.rng import SeededStreams
from void_squadron.core.telemetry import TelemetryRecorder, compute_threat_metrics
from void_squadron.entities import (
    BossComponent,
    EnemyEntity,
    InputFrame,
    PickupEntity,
    PlayerState,
    ProjectileEntity,
)
from void_squadron.generation.background import BackgroundDirector
from void_squadron.generation.stage_director import (
    SPAWN_DIFFICULTY_PROFILES,
    SpawnEvent,
    StageSchedule,
    build_stage_schedule,
)
from void_squadron.patterns import build_enemy_projectiles, update_enemy_position
from void_squadron.systems.collision import distance, swept_circle_hit
from void_squadron.systems.weapons import choose_drop, fire_player_weapons

NEAR_MISS_MARGIN_PX: float = 14.0


class GamePhase(str, Enum):
    TITLE = "title"
    PLAYING = "playing"
    PAUSED = "paused"
    STAGE_CLEAR = "stage_clear"
    GAME_OVER = "game_over"


class Difficulty(str, Enum):
    CASUAL = "casual"
    ARCADE = "arcade"
    VETERAN = "veteran"


@dataclass(frozen=True, slots=True)
class DifficultyProfile:
    label: str
    tagline: str
    bullet_speed: float
    fire_cooldown_scale: float
    enemy_speed_scale: float
    starting_lives: int
    starting_bombs: int


DIFFICULTY_ORDER: tuple[Difficulty, ...] = (
    Difficulty.CASUAL,
    Difficulty.ARCADE,
    Difficulty.VETERAN,
)

DIFFICULTY_PROFILES: dict[Difficulty, DifficultyProfile] = {
    Difficulty.CASUAL: DifficultyProfile(
        label="CASUAL",
        tagline="EXTRA LIFE & BOMB · SLOWER SHOTS",
        bullet_speed=0.80,
        fire_cooldown_scale=1.20,
        enemy_speed_scale=0.90,
        starting_lives=STARTING_LIVES + 1,
        starting_bombs=STARTING_BOMBS + 1,
    ),
    Difficulty.ARCADE: DifficultyProfile(
        label="ARCADE",
        tagline="BASELINE ARCADE CHALLENGE",
        bullet_speed=1.00,
        fire_cooldown_scale=1.00,
        enemy_speed_scale=1.00,
        starting_lives=STARTING_LIVES,
        starting_bombs=STARTING_BOMBS,
    ),
    Difficulty.VETERAN: DifficultyProfile(
        label="VETERAN",
        tagline="HEAVY SWARMS · FASTER FIRE · TOUGHER FOES",
        bullet_speed=1.24,
        fire_cooldown_scale=0.76,
        enemy_speed_scale=1.14,
        starting_lives=STARTING_LIVES,
        starting_bombs=STARTING_BOMBS,
    ),
}


class GameSimulation:
    """Deterministic arcade shooter state machine advancing at fixed 60 Hz steps."""

    def __init__(
        self,
        seed: int = 1987,
        difficulty: Difficulty = Difficulty.ARCADE,
        content: ContentBundle | None = None,
        recorder: TelemetryRecorder | None = None,
    ) -> None:
        self.content = content or load_content()
        self.seed = seed
        self.difficulty = difficulty
        self.recorder = recorder
        self.streams = SeededStreams.from_seed(seed)
        self.events = EventQueue()
        self.phase = GamePhase.TITLE

        self.tick: int = 0
        self.stage_index: int = 1
        self.stage_time: float = 0.0
        self.stage_clear_timer: float = 0.0
        self.score: int = 0
        self.combo: int = 0
        self.combo_timer: float = 0.0
        self.next_extra_life: int = EXTRA_LIFE_SCORE_INTERVAL
        self.kills_since_drop: int = 0
        self.next_entity_id: int = 1
        self.screen_shake: float = 0.0
        self.boss_spawned: bool = False
        self.boss_defeated: bool = False
        # Per-run and per-stage telemetry counters (zero overhead when recorder is None)
        self._enemy_cap_drops: int = 0
        self._enemy_bullet_cap_drops: int = 0
        self._player_bullet_cap_drops: int = 0
        self._shield_aura_blocked: int = 0
        self._stage_start_tick: int = 0
        self._stage_start_score: int = 0
        self._stage_hits: int = 0
        self._stage_bombs: int = 0
        self._stage_extra_lives: int = 0
        self._stage_samples: int = 0
        self._stage_downtime_samples: int = 0

        self.player = PlayerState(lives=STARTING_LIVES, bombs=STARTING_BOMBS)
        self.enemies: list[EnemyEntity] = []
        self.projectiles: list[ProjectileEntity] = []
        self.pickups: list[PickupEntity] = []

        self.schedule: StageSchedule = build_stage_schedule(
            1,
            self.content,
            self.streams,
            difficulty=self.difficulty.value,
        )
        self._spawn_cursor: int = 0
        self.background = BackgroundDirector(self.streams, self.schedule.biome)

    def set_difficulty(self, difficulty: Difficulty) -> None:
        self.difficulty = difficulty
        if self.phase in (GamePhase.TITLE, GamePhase.GAME_OVER):
            preview_streams = SeededStreams.from_seed(self.seed)
            self.schedule = build_stage_schedule(
                1,
                self.content,
                preview_streams,
                difficulty=self.difficulty.value,
            )
            self.background.set_biome(self.schedule.biome)

    def cycle_difficulty(self, delta: int = 1) -> Difficulty:
        idx = DIFFICULTY_ORDER.index(self.difficulty)
        next_diff = DIFFICULTY_ORDER[(idx + delta) % len(DIFFICULTY_ORDER)]
        self.set_difficulty(next_diff)
        return next_diff

    @property
    def multiplier(self) -> float:
        return min(8.0, 1.0 + (self.combo // 5) * 0.5)

    @property
    def active_boss(self) -> EnemyEntity | None:
        for e in self.enemies:
            if e.is_boss or e.is_mini_boss:
                return e
        return None

    def start_run(self, seed: int | None = None) -> None:
        if seed is not None:
            self.seed = seed
        profile = DIFFICULTY_PROFILES[self.difficulty]
        self.streams = SeededStreams.from_seed(self.seed)
        self.tick = 0
        self.stage_index = 1
        self.score = 0
        self.combo = 0
        self.combo_timer = 0.0
        self.next_extra_life = EXTRA_LIFE_SCORE_INTERVAL
        self.kills_since_drop = 0
        self.next_entity_id = 1
        self.screen_shake = 0.0
        self._enemy_cap_drops = 0
        self._enemy_bullet_cap_drops = 0
        self._player_bullet_cap_drops = 0
        self._shield_aura_blocked = 0
        self.player = PlayerState(
            lives=profile.starting_lives,
            bombs=profile.starting_bombs,
        )
        self.enemies.clear()
        self.projectiles.clear()
        self.pickups.clear()
        self.phase = GamePhase.PLAYING
        if self.recorder is not None:
            spawn_profile = SPAWN_DIFFICULTY_PROFILES.get(
                self.difficulty.value, SPAWN_DIFFICULTY_PROFILES["arcade"]
            )
            self.recorder.write_header(
                {
                    "content_hash": self.content.content_hash,
                    "seed": self.seed,
                    "difficulty": self.difficulty.value,
                    "difficulty_profile": asdict(profile),
                    "spawn_profile": asdict(spawn_profile),
                    "enemies": {
                        eid: {
                            "hp": e.hp,
                            "speed": e.speed,
                            "score": e.score,
                            "threat_cost": e.threat_cost,
                            "fire_pattern": e.fire_pattern,
                            "fire_cooldown": e.fire_cooldown,
                            "movement": e.movement,
                        }
                        for eid, e in self.content.enemies.items()
                    },
                }
            )
        self._load_stage(1)

    def _load_stage(self, stage_index: int) -> None:
        self.stage_index = stage_index
        self.stage_time = 0.0
        self.stage_clear_timer = 0.0
        self.boss_spawned = False
        self.boss_defeated = False
        self._stage_start_tick = self.tick
        self._stage_start_score = self.score
        self._stage_hits = 0
        self._stage_bombs = 0
        self._stage_extra_lives = 0
        self._stage_samples = 0
        self._stage_downtime_samples = 0
        self.player.hit_this_stage = False
        self.schedule = build_stage_schedule(
            stage_index,
            self.content,
            self.streams,
            difficulty=self.difficulty.value,
        )
        self._spawn_cursor = 0
        self.background.set_biome(self.schedule.biome)
        self.events.emit(
            GameEvent(EventKind.STAGE_ENTER, self.tick, tag=self.schedule.biome.id, value=stage_index)
        )
        if self.recorder is not None:
            self.recorder.record_event(
                "stage_enter",
                self.tick,
                stage=stage_index,
                biome=self.schedule.biome.id,
                modifier=self.schedule.modifier,
                budget=self.schedule.difficulty_budget,
                scheduled_enemies=len(self.schedule.events),
            )

    def toggle_pause(self) -> None:
        if self.phase == GamePhase.PLAYING:
            self.phase = GamePhase.PAUSED
        elif self.phase == GamePhase.PAUSED:
            self.phase = GamePhase.PLAYING

    def step_empty(self, dt: float = FIXED_DT) -> None:
        self.step(InputFrame(fire=True), dt)

    def step(self, inp: InputFrame, dt: float = FIXED_DT) -> None:
        if self.phase in (GamePhase.PAUSED, GamePhase.TITLE, GamePhase.GAME_OVER):
            self.background.update(dt * 0.45)
            return

        self.tick += 1
        self.screen_shake = max(0.0, self.screen_shake - dt * 18.0)
        self.background.update(dt)

        if self.recorder is not None:
            self.recorder.record_input(inp)

        if self.phase == GamePhase.STAGE_CLEAR:
            self.stage_clear_timer -= dt
            self._update_pickups(dt)
            if self.stage_clear_timer <= 0.0:
                self.phase = GamePhase.PLAYING
                self._load_stage(self.stage_index + 1)
            return

        self.stage_time += dt
        if self.combo_timer > 0.0:
            self.combo_timer -= dt
            if self.combo_timer <= 0.0:
                self.combo = 0

        self._process_spawns()
        self._update_player(inp, dt)
        self._update_enemies(dt)
        self._update_projectiles(dt)
        self._resolve_collisions()
        self._update_pickups(dt)

        if self.recorder is not None:
            self.recorder.record_checkpoint(self.tick, self.state_hash())
            if self.tick % self.recorder.sample_every == 0:
                self._emit_telemetry_sample(inp)

    def _emit_telemetry_sample(self, inp: InputFrame) -> None:
        if self.recorder is None:
            return
        p = self.player
        threat = compute_threat_metrics(p.x, p.y, self.projectiles, player_radius=PLAYER_HITBOX_RADIUS)
        by_arch: dict[str, int] = {}
        enemy_bullets = 0
        player_bullets = 0
        for e in self.enemies:
            by_arch[e.archetype_id] = by_arch.get(e.archetype_id, 0) + 1
        for b in self.projectiles:
            if b.from_player:
                player_bullets += 1
            else:
                enemy_bullets += 1
        is_downtime = len(self.enemies) == 0
        self._stage_samples += 1
        if is_downtime:
            self._stage_downtime_samples += 1
        wall_clamped = (
            p.x <= SAFE_MARGIN_X + 0.5
            or p.x >= LOGICAL_WIDTH - SAFE_MARGIN_X - 0.5
            or p.y <= SAFE_MARGIN_BOTTOM + 0.5
        )
        self.recorder.record_sample(
            self.tick,
            stage=self.stage_index,
            stage_t=round(self.stage_time, 2),
            px=round(p.x, 1),
            py=round(p.y, 1),
            lives=p.lives,
            bombs=p.bombs,
            score=self.score,
            combo=self.combo,
            multiplier=round(self.multiplier, 2),
            weapon=p.primary_weapon,
            tier=p.primary_tier,
            missile_tier=p.missile_tier,
            shield=round(p.shield_timer, 2),
            invuln=round(p.invuln_timer, 2),
            speed_boost=round(p.speed_timer, 2),
            focus=inp.focus,
            wall_clamped=wall_clamped,
            enemies=len(self.enemies),
            enemies_by_arch=by_arch,
            enemy_bullets=enemy_bullets,
            player_bullets=player_bullets,
            b60=threat.bullets_60,
            b120=threat.bullets_120,
            openness=threat.escape_openness,
            open_lane_px=threat.nearest_open_lane_px,
            reachability=threat.reachability,
            min_tti=threat.min_tti,
            downtime=is_downtime,
        )

    def _process_spawns(self) -> None:
        while self._spawn_cursor < len(self.schedule.events):
            ev = self.schedule.events[self._spawn_cursor]
            if ev.trigger_time > self.stage_time:
                break
            if len(self.enemies) < MAX_ENEMIES or ev.is_boss or ev.is_mini_boss:
                self._spawn_enemy(ev)
            else:
                self._enemy_cap_drops += 1
            self._spawn_cursor += 1

    def _spawn_enemy(self, ev: SpawnEvent) -> None:
        arch = self.content.enemies[ev.archetype_id]
        max_hp = max(1, int(round(arch.hp * ev.hp_scale)))
        comps: list[BossComponent] = []
        if ev.is_boss:
            comps = [
                BossComponent("port_cannon", -40.0, -8.0, max_hp // 4, max_hp // 4),
                BossComponent("starboard_cannon", 40.0, -8.0, max_hp // 4, max_hp // 4),
                BossComponent("shield_core", 0.0, 12.0, max_hp // 3, max_hp // 3),
            ]
        elif ev.is_mini_boss:
            comps = [
                BossComponent("left_turret", -30.0, -6.0, max_hp // 3, max_hp // 3),
                BossComponent("right_turret", 30.0, -6.0, max_hp // 3, max_hp // 3),
            ]
        profile = DIFFICULTY_PROFILES[self.difficulty]
        speed_scale = 1.0 if (ev.is_boss or ev.is_mini_boss) else profile.enemy_speed_scale
        scaled_fire_cd = max(0.25, arch.fire_cooldown * profile.fire_cooldown_scale)
        enemy = EnemyEntity(
            entity_id=self.next_entity_id,
            archetype_id=arch.id,
            faction=ev.faction,
            x=ev.x,
            y=ev.y,
            origin_x=ev.x,
            hp=max_hp,
            max_hp=max_hp,
            radius=arch.radius,
            speed=arch.speed * speed_scale,
            score_value=int(round(arch.score * ev.score_scale)),
            movement=arch.movement,
            fire_pattern=arch.fire_pattern,
            fire_cooldown=scaled_fire_cd,
            fire_timer=max(0.55 if self.difficulty == Difficulty.VETERAN else 0.8, scaled_fire_cd * 0.7),
            max_phases=arch.phases,
            is_boss=ev.is_boss,
            is_mini_boss=ev.is_mini_boss,
            components=comps,
            spawn_tick=self.tick,
        )
        self.next_entity_id += 1
        self.enemies.append(enemy)
        if self.recorder is not None:
            self.recorder.record_event(
                "enemy_spawned",
                self.tick,
                entity_id=enemy.entity_id,
                archetype=enemy.archetype_id,
                faction=enemy.faction,
                phase_label=ev.phase_label,
                x=round(enemy.x, 1),
                y=round(enemy.y, 1),
                hp=enemy.max_hp,
                fire_cooldown=round(enemy.fire_cooldown, 3),
                is_boss=enemy.is_boss,
                is_mini_boss=enemy.is_mini_boss,
            )
        if ev.is_boss:
            self.boss_spawned = True
            self.events.emit(GameEvent(EventKind.BOSS_SPAWNED, self.tick, enemy.x, enemy.y, tag=ev.faction))
        elif ev.is_mini_boss:
            self.events.emit(GameEvent(EventKind.WARNING_SIREN, self.tick, enemy.x, enemy.y))

    def _update_player(self, inp: InputFrame, dt: float) -> None:
        p = self.player
        p.invuln_timer = max(0.0, p.invuln_timer - dt)
        p.shield_timer = max(0.0, p.shield_timer - dt)
        p.speed_timer = max(0.0, p.speed_timer - dt)
        p.roll_timer = max(0.0, p.roll_timer - dt)
        p.roll_cooldown = max(0.0, p.roll_cooldown - dt)

        mag = math.hypot(inp.move_x, inp.move_y)
        mx = inp.move_x / mag if mag > 1.0 else inp.move_x
        my = inp.move_y / mag if mag > 1.0 else inp.move_y

        base_speed = PLAYER_BASE_SPEED * (1.28 if p.speed_timer > 0.0 else 1.0)
        if inp.focus:
            base_speed *= PLAYER_FOCUS_MULTIPLIER

        target_vx = mx * base_speed
        target_vy = my * base_speed
        # Responsive acceleration with slight damping
        blend = min(1.0, dt * 18.0)
        p.vx += (target_vx - p.vx) * blend
        p.vy += (target_vy - p.vy) * blend
        p.x = max(SAFE_MARGIN_X, min(LOGICAL_WIDTH - SAFE_MARGIN_X, p.x + p.vx * dt))
        p.y = max(SAFE_MARGIN_BOTTOM, min(LOGICAL_HEIGHT - SAFE_MARGIN_TOP, p.y + p.vy * dt))

        if inp.roll_or_bomb and p.roll_cooldown <= 0.0:
            if p.bombs > 0:
                self._trigger_bomb()
            else:
                p.roll_timer = ROLL_DURATION_SECONDS
                p.invuln_timer = max(p.invuln_timer, ROLL_DURATION_SECONDS)
                p.roll_cooldown = ROLL_COOLDOWN_SECONDS
                self.events.emit(GameEvent(EventKind.PLAYER_ROLL, self.tick, p.x, p.y))
                if self.recorder is not None:
                    self.recorder.record_event(
                        "player_roll",
                        self.tick,
                        stage=self.stage_index,
                        x=round(p.x, 1),
                        y=round(p.y, 1),
                    )

        if inp.fire:
            emitted = fire_player_weapons(p, dt)
            player_bullets = sum(1 for b in self.projectiles if b.from_player)
            if emitted:
                room = max(0, MAX_PLAYER_BULLETS - player_bullets)
                if room > 0:
                    self.projectiles.extend(emitted[:room])
                    self.events.emit(GameEvent(EventKind.PLAYER_SHOT, self.tick, p.x, p.y, tag=p.primary_weapon))
                if len(emitted) > room:
                    self._player_bullet_cap_drops += len(emitted) - room
        else:
            p.fire_cooldown = max(0.0, p.fire_cooldown - dt)
            p.missile_cooldown = max(0.0, p.missile_cooldown - dt)

    def _trigger_bomb(self) -> None:
        p = self.player
        p.bombs = max(0, p.bombs - 1)
        self._stage_bombs += 1
        p.roll_timer = ROLL_DURATION_SECONDS
        p.invuln_timer = max(p.invuln_timer, 1.4)
        p.roll_cooldown = ROLL_COOLDOWN_SECONDS
        self.screen_shake = 8.0
        # Clear all enemy projectiles and deal heavy blast damage to visible enemies
        cleared = sum(1 for b in self.projectiles if not b.from_player)
        self.projectiles = [b for b in self.projectiles if b.from_player]
        targets = [e for e in self.enemies if -20.0 <= e.y <= LOGICAL_HEIGHT + 24.0]
        kills_before = len(self.enemies)
        for enemy in targets:
            self._damage_enemy(
                enemy,
                140 if enemy.is_boss or enemy.is_mini_boss else 999,
                weapon_source="bomb",
            )
        kills = max(0, kills_before - len(self.enemies))
        self.events.emit(GameEvent(EventKind.BOMB_USED, self.tick, p.x, p.y))
        if self.recorder is not None:
            self.recorder.record_event(
                "bomb_used",
                self.tick,
                stage=self.stage_index,
                x=round(p.x, 1),
                y=round(p.y, 1),
                bullets_cleared=cleared,
                enemies_damaged=len(targets),
                enemies_killed=kills,
            )

    def _update_enemies(self, dt: float) -> None:
        # Reset shield aura then apply from active shield carriers
        for e in self.enemies:
            e.shielded = False
        carriers = [e for e in self.enemies if e.archetype_id == "shield_carrier"]
        for c in carriers:
            aura_r = self.content.enemies["shield_carrier"].aura_radius or 110.0
            for e in self.enemies:
                if e.entity_id != c.entity_id and distance(c.x, c.y, e.x, e.y) <= aura_r:
                    e.shielded = True

        spd_scale = DIFFICULTY_PROFILES[self.difficulty].bullet_speed
        enemy_bullets = sum(1 for b in self.projectiles if not b.from_player)

        for e in list(self.enemies):
            update_enemy_position(e, dt, self.player.x)
            escaped_bottom = e.y < -80.0 and not (e.is_boss or e.is_mini_boss)
            escaped_top = e.age > 3.0 and e.y > LOGICAL_HEIGHT + 80.0 and not (e.is_boss or e.is_mini_boss)
            if escaped_bottom or escaped_top:
                self.enemies.remove(e)
                if self.recorder is not None:
                    self.recorder.record_event(
                        "enemy_escaped",
                        self.tick,
                        entity_id=e.entity_id,
                        archetype=e.archetype_id,
                        exit="top" if escaped_top else "bottom",
                        hp_remaining=e.hp,
                        max_hp=e.max_hp,
                        ttl_alive=self.tick - e.spawn_tick,
                    )
                continue

            if e.telegraph_timer > 0.0:
                e.telegraph_timer -= dt
                if e.telegraph_timer <= 0.0:
                    shots = build_enemy_projectiles(e, self.player.x, self.player.y, spd_scale, tick=self.tick)
                    room = max(0, MAX_ENEMY_BULLETS - enemy_bullets)
                    if shots and room > 0:
                        emitted = shots[:room]
                        self.projectiles.extend(emitted)
                        enemy_bullets += len(emitted)
                        if len(shots) > room:
                            self._enemy_bullet_cap_drops += len(shots) - room
                        self.events.emit(GameEvent(EventKind.ENEMY_SHOT, self.tick, e.x, e.y))
                        if self.recorder is not None:
                            self.recorder.record_event(
                                "enemy_shot",
                                self.tick,
                                entity_id=e.entity_id,
                                archetype=e.archetype_id,
                                pattern=e.fire_pattern,
                                boss_phase=e.phase,
                                bullet_count=len(emitted),
                                off_screen=(e.y > LOGICAL_HEIGHT or e.y < 0.0),
                            )
                    elif shots:
                        self._enemy_bullet_cap_drops += len(shots)
                continue

            e.fire_timer -= dt
            if e.fire_timer <= 0.0 and e.y < LOGICAL_HEIGHT - 16.0 and e.y > 140.0:
                e.fire_timer = e.fire_cooldown
                arch = self.content.enemies[e.archetype_id]
                if arch.telegraph_seconds > 0.0 and e.fire_pattern == "telegraphed_beam":
                    e.telegraph_timer = arch.telegraph_seconds
                    e.telegraph_angle = math.atan2(self.player.y - e.y, self.player.x - e.x)
                    self.events.emit(GameEvent(EventKind.WARNING_SIREN, self.tick, e.x, e.y))
                else:
                    shots = build_enemy_projectiles(e, self.player.x, self.player.y, spd_scale, tick=self.tick)
                    room = max(0, MAX_ENEMY_BULLETS - enemy_bullets)
                    if shots and room > 0:
                        emitted = shots[:room]
                        self.projectiles.extend(emitted)
                        enemy_bullets += len(emitted)
                        if len(shots) > room:
                            self._enemy_bullet_cap_drops += len(shots) - room
                        self.events.emit(GameEvent(EventKind.ENEMY_SHOT, self.tick, e.x, e.y))
                        if self.recorder is not None:
                            self.recorder.record_event(
                                "enemy_shot",
                                self.tick,
                                entity_id=e.entity_id,
                                archetype=e.archetype_id,
                                pattern=e.fire_pattern,
                                boss_phase=e.phase,
                                bullet_count=len(emitted),
                                off_screen=(e.y > LOGICAL_HEIGHT or e.y < 0.0),
                            )
                    elif shots:
                        self._enemy_bullet_cap_drops += len(shots)

    def _update_projectiles(self, dt: float) -> None:
        visible_enemies = [e for e in self.enemies if -20.0 <= e.y <= LOGICAL_HEIGHT - 8.0]
        surviving: list[ProjectileEntity] = []
        for b in self.projectiles:
            b.prev_x = b.x
            b.prev_y = b.y
            b.ttl -= dt
            if b.homing and b.from_player and visible_enemies:
                target = min(visible_enemies, key=lambda e: distance(b.x, b.y, e.x, e.y))
                desired = math.atan2(target.y - b.y, target.x - b.x)
                spd = 360.0
                b.vx += (math.cos(desired) * spd - b.vx) * min(1.0, dt * 6.5)
                b.vy += (math.sin(desired) * spd - b.vy) * min(1.0, dt * 6.5)
            b.x += b.vx * dt
            b.y += b.vy * dt
            max_y = LOGICAL_HEIGHT + 16.0 if b.from_player else LOGICAL_HEIGHT + 40.0
            if (
                b.ttl > 0.0
                and -30.0 <= b.x <= LOGICAL_WIDTH + 30.0
                and -30.0 <= b.y <= max_y
            ):
                surviving.append(b)
        self.projectiles = surviving

    def _resolve_collisions(self) -> None:
        p = self.player
        surviving_bullets: list[ProjectileEntity] = []

        for b in self.projectiles:
            consumed = False
            if b.from_player:
                for e in list(self.enemies):
                    if e.entity_id in b.hit_ids:
                        continue
                    # Only hit enemies that have entered the visible playfield
                    if e.y > LOGICAL_HEIGHT - 8.0 or e.y < -20.0:
                        continue
                    if swept_circle_hit(b.prev_x, b.prev_y, b.x, b.y, b.radius, e.x, e.y, e.radius):
                        if e.shielded:
                            dmg = max(1, b.damage // 2)
                            self._shield_aura_blocked += max(0, b.damage - dmg)
                        else:
                            dmg = b.damage
                        self._damage_enemy(e, dmg, weapon_source=b.source_weapon or b.kind)
                        b.hit_ids.add(e.entity_id)
                        if not b.piercing:
                            consumed = True
                            break
            else:
                if swept_circle_hit(
                    b.prev_x, b.prev_y, b.x, b.y, b.radius, p.x, p.y, PLAYER_HITBOX_RADIUS
                ):
                    self._handle_player_hit(
                        cause="bullet",
                        source_archetype=b.source_archetype,
                        source_pattern=b.source_pattern,
                        source_phase=b.source_phase,
                        bullet_kind=b.kind,
                        bullet_age=max(0, self.tick - b.spawn_tick),
                    )
                    consumed = True
                elif (
                    self.recorder is not None
                    and not b.near_missed
                    and p.invuln_timer <= 0.0
                    and distance(b.x, b.y, p.x, p.y) <= PLAYER_HITBOX_RADIUS + b.radius + NEAR_MISS_MARGIN_PX
                ):
                    b.near_missed = True
                    self.recorder.record_event(
                        "near_miss",
                        self.tick,
                        stage=self.stage_index,
                        source_archetype=b.source_archetype,
                        source_pattern=b.source_pattern,
                        bullet_kind=b.kind,
                        x=round(p.x, 1),
                        y=round(p.y, 1),
                    )
            if not consumed:
                surviving_bullets.append(b)
        self.projectiles = surviving_bullets

        for e in list(self.enemies):
            if distance(e.x, e.y, p.x, p.y) <= e.radius * 0.72 + PLAYER_HITBOX_RADIUS:
                self._handle_player_hit(
                    cause="collision",
                    source_archetype=e.archetype_id,
                    source_pattern=e.movement,
                    source_phase=e.phase,
                    bullet_kind="",
                    bullet_age=max(0, self.tick - e.spawn_tick),
                )

    def _damage_enemy(self, enemy: EnemyEntity, dmg: int, *, weapon_source: str = "") -> None:
        if enemy not in self.enemies:
            return
        enemy.hp -= dmg
        enemy.damage_taken += dmg
        # Advance destructible boss components cleanly alongside HP
        if enemy.components:
            alive_comps = [c for c in enemy.components if not c.destroyed]
            if alive_comps:
                alive_comps[0].hp -= dmg
                if alive_comps[0].hp <= 0:
                    alive_comps[0].destroyed = True
                    self.score += 750
        if enemy.max_phases > 1 and enemy.hp > 0:
            ratio = enemy.hp / max(1, enemy.max_hp)
            new_phase = min(enemy.max_phases, 1 + int((1.0 - ratio) * enemy.max_phases))
            if new_phase > enemy.phase:
                enemy.phase = new_phase
                self.events.emit(
                    GameEvent(EventKind.BOSS_PHASE, self.tick, enemy.x, enemy.y, value=new_phase)
                )
                if self.recorder is not None:
                    self.recorder.record_event(
                        "boss_phase",
                        self.tick,
                        archetype=enemy.archetype_id,
                        phase=new_phase,
                    )
        if enemy.hp <= 0:
            self._destroy_enemy(enemy, weapon_source=weapon_source)
        else:
            self.events.emit(GameEvent(EventKind.ENEMY_HIT, self.tick, enemy.x, enemy.y))

    def _emit_stage_summary(self, cleared: bool) -> None:
        if self.recorder is None or (self._stage_samples == 0 and not cleared):
            return
        downtime_pct = round(
            (self._stage_downtime_samples / max(1, self._stage_samples)) * 100.0, 1
        )
        self.recorder.record_event(
            "stage_summary",
            self.tick,
            stage=self.stage_index,
            cleared=cleared,
            duration_s=round((self.tick - self._stage_start_tick) / 60.0, 2),
            score_delta=self.score - self._stage_start_score,
            hits=self._stage_hits,
            bombs=self._stage_bombs,
            extra_lives=self._stage_extra_lives,
            downtime_pct=downtime_pct,
        )

    def _destroy_enemy(self, enemy: EnemyEntity, *, weapon_source: str = "") -> None:
        self.enemies.remove(enemy)
        self.combo += 1
        self.combo_timer = 4.0
        gained = int(round(enemy.score_value * self.multiplier))
        self.score += gained
        if self.score >= self.next_extra_life:
            self.player.lives = min(MAX_LIVES, self.player.lives + 1)
            self._stage_extra_lives += 1
            self.next_extra_life += EXTRA_LIFE_SCORE_INTERVAL
            self.events.emit(GameEvent(EventKind.EXTRA_LIFE, self.tick, self.player.x, self.player.y))
            if self.recorder is not None:
                self.recorder.record_event(
                    "extra_life",
                    self.tick,
                    stage=self.stage_index,
                    score=self.score,
                    lives=self.player.lives,
                )

        self.kills_since_drop += 1
        drop_id = choose_drop(
            self.content.pickups,
            self.streams.drops,
            self.kills_since_drop,
            force_drop=(enemy.is_boss or enemy.is_mini_boss),
        )
        if drop_id:
            self.kills_since_drop = 0
            self.pickups.append(PickupEntity(x=enemy.x, y=enemy.y, vy=-78.0, pickup_id=drop_id))
            if self.recorder is not None:
                self.recorder.record_event(
                    "pickup_spawned",
                    self.tick,
                    pickup_id=drop_id,
                    x=round(enemy.x, 1),
                    y=round(enemy.y, 1),
                )

        self.events.emit(
            GameEvent(EventKind.ENEMY_DESTROYED, self.tick, enemy.x, enemy.y, value=gained, tag=enemy.archetype_id)
        )
        if self.recorder is not None:
            self.recorder.record_event(
                "enemy_destroyed",
                self.tick,
                entity_id=enemy.entity_id,
                archetype=enemy.archetype_id,
                stage=self.stage_index,
                x=round(enemy.x, 1),
                y=round(enemy.y, 1),
                score=gained,
                ttl_alive=max(0, self.tick - enemy.spawn_tick),
                is_boss=enemy.is_boss,
                is_mini_boss=enemy.is_mini_boss,
                weapon_source=weapon_source,
                off_screen=(enemy.y > LOGICAL_HEIGHT or enemy.y < 0.0),
            )
        if enemy.is_boss:
            self.boss_defeated = True
            self.screen_shake = 10.0
            if not self.player.hit_this_stage:
                self.score += 5000
            self.events.emit(GameEvent(EventKind.BOSS_DEFEATED, self.tick, enemy.x, enemy.y))
            self.events.emit(GameEvent(EventKind.STAGE_CLEAR, self.tick, value=self.stage_index))
            if self.recorder is not None:
                self.recorder.record_event(
                    "stage_clear",
                    self.tick,
                    stage=self.stage_index,
                    score=self.score,
                    flawless=not self.player.hit_this_stage,
                )
                self._emit_stage_summary(cleared=True)
            self.phase = GamePhase.STAGE_CLEAR
            self.stage_clear_timer = 4.0

    def _handle_player_hit(
        self,
        *,
        cause: str = "unknown",
        source_archetype: str = "",
        source_pattern: str = "",
        source_phase: int = 0,
        bullet_kind: str = "",
        bullet_age: int = 0,
    ) -> None:
        p = self.player
        if p.invuln_timer > 0.0:
            return
        wall_clamped_x = p.x <= SAFE_MARGIN_X + 1.0 or p.x >= LOGICAL_WIDTH - SAFE_MARGIN_X - 1.0
        wall_clamped_y = p.y <= SAFE_MARGIN_BOTTOM + 1.0
        if p.shield_timer > 0.0:
            p.shield_timer = 0.0
            p.invuln_timer = PLAYER_INVULN_SECONDS
            self.events.emit(GameEvent(EventKind.SHIELD_HIT, self.tick, p.x, p.y))
            if self.recorder is not None:
                threat = compute_threat_metrics(p.x, p.y, self.projectiles, player_radius=PLAYER_HITBOX_RADIUS)
                self.recorder.record_event(
                    "shield_hit",
                    self.tick,
                    stage=self.stage_index,
                    cause=cause,
                    source_archetype=source_archetype,
                    source_pattern=source_pattern,
                    source_phase=source_phase,
                    bullet_kind=bullet_kind,
                    bullet_age_ticks=bullet_age,
                    openness=threat.escape_openness,
                    open_lane_px=threat.nearest_open_lane_px,
                    reachability=threat.reachability,
                    min_tti=threat.min_tti,
                    wall_clamped_x=wall_clamped_x,
                    wall_clamped_y=wall_clamped_y,
                    bombs_remaining=p.bombs,
                    x=round(p.x, 1),
                    y=round(p.y, 1),
                )
            return

        threat = (
            compute_threat_metrics(p.x, p.y, self.projectiles, player_radius=PLAYER_HITBOX_RADIUS)
            if self.recorder is not None
            else None
        )
        p.lives -= 1
        self._stage_hits += 1
        p.hit_this_stage = True
        p.primary_tier = max(1, p.primary_tier - 1)  # Lose at most one weapon tier on death
        self.combo = 0
        self.screen_shake = 9.0
        self.events.emit(GameEvent(EventKind.PLAYER_HIT, self.tick, p.x, p.y))
        if self.recorder is not None and threat is not None:
            self.recorder.record_event(
                "player_hit",
                self.tick,
                stage=self.stage_index,
                cause=cause,
                source_archetype=source_archetype,
                source_pattern=source_pattern,
                source_phase=source_phase,
                bullet_kind=bullet_kind,
                bullet_age_ticks=bullet_age,
                lives_remaining=p.lives,
                bombs_remaining=p.bombs,
                openness=threat.escape_openness,
                open_lane_px=threat.nearest_open_lane_px,
                reachability=threat.reachability,
                min_tti=threat.min_tti,
                wall_clamped_x=wall_clamped_x,
                wall_clamped_y=wall_clamped_y,
                x=round(p.x, 1),
                y=round(p.y, 1),
            )
        if p.lives <= 0:
            p.alive = False
            self.phase = GamePhase.GAME_OVER
            self.events.emit(GameEvent(EventKind.GAME_OVER, self.tick, value=self.score))
            if self.recorder is not None:
                self._emit_stage_summary(cleared=False)
                self.recorder.record_event(
                    "run_counters",
                    self.tick,
                    enemy_cap_drops=self._enemy_cap_drops,
                    enemy_bullet_cap_drops=self._enemy_bullet_cap_drops,
                    player_bullet_cap_drops=self._player_bullet_cap_drops,
                    shield_aura_blocked_damage=self._shield_aura_blocked,
                    pickups_left_on_screen=len(self.pickups),
                )
                self.recorder.finalize(
                    ticks=self.tick,
                    score=self.score,
                    stage_reached=self.stage_index,
                    outcome="game_over",
                    seed=self.seed,
                    difficulty=self.difficulty.value,
                    content_hash=self.content.content_hash,
                )
        else:
            p.invuln_timer = RESPAWN_INVULN_SECONDS
            p.x = LOGICAL_WIDTH * 0.5
            p.y = 96.0
            # Clear nearby enemy bullets on respawn to guarantee fair recovery
            self.projectiles = [
                b for b in self.projectiles if b.from_player or distance(b.x, b.y, p.x, p.y) > 95.0
            ]

    def _update_pickups(self, dt: float) -> None:
        p = self.player
        kept: list[PickupEntity] = []
        for item in self.pickups:
            item.y += item.vy * dt
            item.ttl -= dt
            if distance(item.x, item.y, p.x, p.y) <= PLAYER_PICKUP_RADIUS + item.radius:
                self._apply_pickup(item.pickup_id)
                continue
            if item.ttl > 0.0 and item.y > -24.0:
                kept.append(item)
            elif self.recorder is not None:
                self.recorder.record_event(
                    "pickup_missed",
                    self.tick,
                    pickup_id=item.pickup_id,
                    x=round(item.x, 1),
                    y=round(item.y, 1),
                )
        self.pickups = kept

    def _apply_pickup(self, pickup_id: str) -> None:
        p = self.player
        spec = self.content.pickups.get(pickup_id)
        if spec is None:
            return
        if spec.kind == "weapon":
            if p.primary_weapon == pickup_id:
                p.primary_tier = min(spec.max_tier, p.primary_tier + 1)
            else:
                p.primary_weapon = pickup_id
                p.primary_tier = max(1, min(spec.max_tier, p.primary_tier))
        elif pickup_id == "homing_missiles":
            p.missile_tier = min(spec.max_tier, p.missile_tier + 1)
        elif pickup_id == "shield":
            p.shield_timer = spec.duration_seconds
        elif pickup_id == "bomb":
            p.bombs = min(MAX_BOMBS, p.bombs + 1)
        elif pickup_id == "speed_boost":
            p.speed_timer = spec.duration_seconds
        elif pickup_id == "score_bonus":
            self.score += int(round(1000 * self.multiplier))
        elif pickup_id == "repair_life":
            p.lives = min(MAX_LIVES, p.lives + 1)
        self.events.emit(GameEvent(EventKind.PICKUP_COLLECTED, self.tick, p.x, p.y, tag=pickup_id))
        if self.recorder is not None:
            self.recorder.record_event("pickup_collected", self.tick, pickup_id=pickup_id)

    def finalize_recording(self, outcome: str) -> None:
        """Emit run_counters (and partial stage_summary if not game_over) and finalize the attached recorder."""
        if self.recorder is None:
            return
        if outcome != "game_over":
            self._emit_stage_summary(cleared=(self.phase == GamePhase.STAGE_CLEAR))
        self.recorder.record_event(
            "run_counters",
            self.tick,
            enemy_cap_drops=self._enemy_cap_drops,
            enemy_bullet_cap_drops=self._enemy_bullet_cap_drops,
            player_bullet_cap_drops=self._player_bullet_cap_drops,
            shield_aura_blocked_damage=self._shield_aura_blocked,
            pickups_left_on_screen=len(self.pickups),
        )
        self.recorder.finalize(
            ticks=self.tick,
            score=self.score,
            stage_reached=self.stage_index,
            outcome=outcome,
            seed=self.seed,
            difficulty=self.difficulty.value,
            content_hash=self.content.content_hash,
        )

    def state_hash(self) -> str:
        """Return deterministic digest of core simulation state for golden/replay tests."""
        payload = (
            f"{self.tick}:{self.stage_index}:{self.score}:{self.player.lives}:"
            f"{self.player.x:.2f}:{self.player.y:.2f}:{len(self.enemies)}:{len(self.projectiles)}"
        ).encode()
        return hashlib.sha256(payload).hexdigest()[:16]
