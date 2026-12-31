"""Typed simulation entities decoupled from Arcade sprites/rendering."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(slots=True)
class InputFrame:
    """Single fixed-tick input snapshot (also used for deterministic replays)."""

    move_x: float = 0.0
    move_y: float = 0.0
    fire: bool = False
    focus: bool = False
    roll_or_bomb: bool = False


@dataclass(slots=True)
class PlayerState:
    x: float = 240.0
    y: float = 96.0
    vx: float = 0.0
    vy: float = 0.0
    lives: int = 3
    bombs: int = 2
    primary_weapon: str = "primary_laser"
    primary_tier: int = 1
    missile_tier: int = 0
    shield_timer: float = 0.0
    speed_timer: float = 0.0
    invuln_timer: float = 1.5
    roll_timer: float = 0.0
    roll_cooldown: float = 0.0
    fire_cooldown: float = 0.0
    missile_cooldown: float = 0.0
    hit_this_stage: bool = False
    alive: bool = True
    respawn_timer: float = 0.0
    death_pause_duration: float = 0.0


@dataclass(slots=True)
class BossComponent:
    id: str
    offset_x: float
    offset_y: float
    hp: int
    max_hp: int
    radius: float = 16.0
    destroyed: bool = False


@dataclass(slots=True)
class EnemyEntity:
    entity_id: int
    archetype_id: str
    faction: str
    x: float
    y: float
    origin_x: float
    hp: int
    max_hp: int
    radius: float
    speed: float
    score_value: int
    movement: str
    fire_pattern: str
    fire_cooldown: float
    age: float = 0.0
    fire_timer: float = 1.0
    telegraph_timer: float = 0.0
    telegraph_angle: float = -1.5707963
    shielded: bool = False
    phase: int = 1
    max_phases: int = 1
    is_boss: bool = False
    is_mini_boss: bool = False
    components: list[BossComponent] = field(default_factory=list)
    spawn_tick: int = 0
    damage_taken: int = 0
    phase_armor_timer: float = 0.0
    patrol_phase: float = 0.0
    patrol_hover_phase: float = 0.0
    patrol_entered: bool = False


@dataclass(slots=True)
class ProjectileEntity:
    x: float
    y: float
    prev_x: float
    prev_y: float
    vx: float
    vy: float
    radius: float
    damage: int
    from_player: bool
    piercing: bool = False
    homing: bool = False
    is_mine: bool = False
    color: str = "#38bdf8"
    kind: str = "orb"
    ttl: float = 5.0
    hit_ids: set[int] = field(default_factory=set)
    source_entity_id: int = 0
    source_archetype: str = ""
    source_pattern: str = ""
    source_phase: int = 0
    spawn_tick: int = 0
    near_missed: bool = False
    source_weapon: str = ""
    mine_state: str = "armed"
    mine_timer: float = 0.0
    mine_chain_depth: int = 0
    glanced_asteroids: set[int] = field(default_factory=set)
    source_faction: str = ""


@dataclass(slots=True)
class PickupEntity:
    x: float
    y: float
    vy: float
    pickup_id: str
    radius: float = 14.0
    ttl: float = 10.0
