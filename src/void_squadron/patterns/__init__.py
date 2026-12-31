"""Movement and bullet pattern primitives with guaranteed safe dodge gaps."""

from __future__ import annotations

import math

from void_squadron.core.constants import LOGICAL_WIDTH, SAFE_MARGIN_X
from void_squadron.entities import EnemyEntity, ProjectileEntity


def update_enemy_position(enemy: EnemyEntity, dt: float, player_x: float) -> None:
    """Update enemy position according to its declarative movement primitive."""
    enemy.age += dt
    t = enemy.age
    mv = enemy.movement
    side = -1.0 if enemy.origin_x >= LOGICAL_WIDTH * 0.5 else 1.0

    if mv == "straight":
        enemy.y -= enemy.speed * dt
        enemy.x = enemy.origin_x + math.sin(t * 1.65) * 38.0 * side
    elif mv == "sine":
        enemy.y -= enemy.speed * dt
        enemy.x = enemy.origin_x + math.sin(t * 3.4) * 46.0
    elif mv == "swoop_retreat":
        enemy.y -= enemy.speed * (0.95 if t < 2.2 else -0.55) * dt
        enemy.x = enemy.origin_x + math.sin(t * 1.9) * 86.0 * side
    elif mv == "drift_pause":
        if t < 2.1 or t > 6.5:
            enemy.y -= enemy.speed * dt
        else:
            enemy.y += math.sin((t - 2.1) * 2.2) * 22.0 * dt
        enemy.x = enemy.origin_x + math.sin(t * 1.35) * 72.0 * side
    elif mv == "lane_stop":
        target_y = 540.0
        if t > 7.5:
            enemy.y += enemy.speed * 0.9 * dt
        elif enemy.y > target_y:
            enemy.y -= enemy.speed * dt
        else:
            enemy.y += math.sin((t - 2.2) * 2.0) * 16.0 * dt
        enemy.x = enemy.origin_x + math.sin(t * 1.35) * 74.0 * side
    elif mv == "escort_hover":
        if t >= 8.5:
            enemy.y += enemy.speed * 0.85 * dt
        elif enemy.y > 490.0:
            enemy.y -= enemy.speed * dt
        else:
            enemy.y += math.sin(t * 2.1) * 18.0 * dt
        enemy.x = enemy.origin_x + math.sin(t * 1.2) * 66.0 * side
    elif mv == "diagonal_sweep":
        enemy.y -= enemy.speed * 0.72 * dt
        enemy.x = enemy.origin_x + math.sin(t * 1.6) * 115.0 * side
    elif mv == "orbit_adaptive":
        if t >= 11.0:
            enemy.y += enemy.speed * 0.75 * dt
            enemy.x += math.cos(t * 2.5) * 48.0 * dt
        elif enemy.y > 510.0:
            enemy.y -= enemy.speed * 0.9 * dt
            enemy.x += math.cos(t * 2.2) * 64.0 * dt
        else:
            steer = max(-1.0, min(1.0, (player_x - enemy.x) / 140.0))
            enemy.x += (steer * 76.0 + math.cos(t * 2.5) * 56.0) * dt
            enemy.y += math.sin(t * 2.2) * 32.0 * dt
    elif mv == "boss_patrol":
        target_y = 575.0 if enemy.is_boss else 545.0
        amplitude = 115.0 if enemy.is_boss else 135.0
        speed_f = 0.65 + (enemy.phase - 1) * 0.16

        if not enemy.patrol_entered:
            enemy.y -= enemy.speed * dt
            if enemy.y <= target_y + 8.0:
                enemy.patrol_entered = True
            raw_u = max(0.0, min(1.0, (target_y + 160.0 - enemy.y) / 160.0))
            entry_blend = raw_u * raw_u * (3.0 - 2.0 * raw_u)
        else:
            entry_blend = 1.0
            enemy.patrol_hover_phase += 1.35 * dt
            hover_amp = min(1.0, enemy.patrol_hover_phase / 1.2) * 14.0
            desired_y = target_y - math.sin(enemy.patrol_hover_phase) * hover_amp
            enemy.y += (desired_y - enemy.y) * min(1.0, dt * 5.0)

        enemy.patrol_phase += speed_f * entry_blend * dt
        desired_x = LOGICAL_WIDTH * 0.5 + math.sin(enemy.patrol_phase) * amplitude * entry_blend
        enemy.x += (desired_x - enemy.x) * min(1.0, dt * 8.0)
    else:
        enemy.y -= enemy.speed * dt

    enemy.x = max(SAFE_MARGIN_X + enemy.radius, min(LOGICAL_WIDTH - SAFE_MARGIN_X - enemy.radius, enemy.x))


def build_enemy_projectiles(
    enemy: EnemyEntity,
    player_x: float,
    player_y: float,
    difficulty_speed_scale: float,
    tick: int = 0,
) -> list[ProjectileEntity]:
    """Emit pattern projectiles while leaving readable safe corridors."""
    pat = enemy.fire_pattern
    if pat == "none":
        return []

    dx = player_x - enemy.x
    dy = player_y - enemy.y
    aim = math.atan2(dy, dx)
    spd = 155.0 * difficulty_speed_scale
    out: list[ProjectileEntity] = []

    def make(
        angle: float,
        speed: float,
        color: str = "#fb7185",
        radius: float = 3.6,
        mine: bool = False,
        kind: str = "orb",
    ) -> ProjectileEntity:
        vx = math.cos(angle) * speed
        vy = math.sin(angle) * speed
        return ProjectileEntity(
            x=enemy.x,
            y=enemy.y - enemy.radius * 0.4,
            prev_x=enemy.x,
            prev_y=enemy.y - enemy.radius * 0.4,
            vx=vx,
            vy=vy,
            radius=radius,
            damage=1,
            from_player=False,
            is_mine=mine,
            color=color,
            kind=kind,
            ttl=8.0 if mine else 6.0,
            source_entity_id=enemy.entity_id,
            source_archetype=enemy.archetype_id,
            source_pattern=pat,
            source_phase=enemy.phase,
            spawn_tick=tick,
            source_faction=enemy.faction,
        )

    if pat == "aimed_single":
        out.append(make(aim, spd, "#fb7185", radius=3.6, kind="orb"))
    elif pat == "aimed_volley":
        for offset in (-0.14, 0.14):
            out.append(make(aim + offset, spd * 1.05, "#f59e0b", radius=3.4, kind="dart"))
    elif pat == "fan_three":
        for offset in (-0.42, 0.0, 0.42):
            out.append(make(-math.pi / 2 + offset, spd * 0.88, "#34d399", radius=3.8, kind="diamond"))
    elif pat == "radial_ring":
        count = 10
        base = enemy.age * 0.45
        for i in range(count):
            # Leave one intentional gap slot so players never face a solid wall
            if i == int(enemy.age) % count:
                continue
            angle = base + (math.tau * i) / count
            out.append(make(angle, spd * 0.82, "#fb923c", radius=4.4, kind="plasma"))
    elif pat == "telegraphed_beam":
        # Fast narrow lance along pre-warned telegraph angle
        for mult in (1.55, 1.72, 1.9):
            out.append(make(enemy.telegraph_angle, spd * mult, "#f43f5e", radius=3.2, kind="lance"))
    elif pat == "drop_mine":
        mine_angle = -math.pi / 2 + math.sin(enemy.age * 2.4) * 0.45
        out.append(make(mine_angle, 46.0, "#facc15", radius=9.5, mine=True, kind="mine"))
    elif pat == "spiral_alternating":
        arms = 4
        spin = enemy.age * 1.95 * (1 if int(enemy.age) % 2 == 0 else -1)
        for i in range(arms):
            out.append(make(spin + i * (math.tau / arms), spd * 1.06, "#e879f9", radius=4.0, kind="star"))
    elif pat == "alternating_lanes":
        # Mini-boss alternating sweeping lanes + gentler Phase 2 aimed center lance
        lane_shift = 0.25 if int(enemy.age * 1.3) % 2 == 0 else -0.25
        for off in (-0.6, -0.2, 0.2, 0.6):
            out.append(
                make(-math.pi / 2 + off + lane_shift * 0.55, spd * 0.92, "#fb7185", radius=4.2, kind="torpedo")
            )
        if enemy.phase >= 2:
            out.append(make(aim, spd * 1.08, "#facc15", radius=4.6, kind="lance"))
    elif pat == "rotating_spiral":
        # Stage boss escalating cleanly across phases 1..4 with bounded count
        count = 6 + min(enemy.phase, 4) * 2
        spin = enemy.age * (1.1 + enemy.phase * 0.25)
        for i in range(count):
            # Maintain readable dodge gap every revolution
            if i in (0, count // 2) and enemy.phase < 3:
                continue
            out.append(make(spin + i * (math.tau / count), spd * 0.88, "#f43f5e", radius=4.4, kind="plasma"))
        if enemy.phase >= 3:
            out.append(make(aim, spd * 1.15, "#facc15", radius=5.0, kind="lance"))

    return out
