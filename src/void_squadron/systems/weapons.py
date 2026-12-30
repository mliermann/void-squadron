"""Data-driven player weapon firing, drop selection, and pity-timer helpers."""

from __future__ import annotations

import math
import random

from void_squadron.core.constants import PITY_TIMER_KILLS
from void_squadron.core.loader import PickupDef
from void_squadron.entities import PlayerState, ProjectileEntity


def fire_player_weapons(player: PlayerState, dt: float) -> list[ProjectileEntity]:
    """Advance weapon cooldowns and emit player projectiles scaled by weapon tier."""
    player.fire_cooldown = max(0.0, player.fire_cooldown - dt)
    player.missile_cooldown = max(0.0, player.missile_cooldown - dt)
    shots: list[ProjectileEntity] = []
    tier = max(1, min(4, player.primary_tier))

    if player.fire_cooldown <= 0.0:
        w = player.primary_weapon
        if w == "spread_shot":
            player.fire_cooldown = 0.20
            count = 3 + (tier - 1)  # 3..6 bolts
            if count % 2 == 0:
                count += 1
            half = count // 2
            for i in range(-half, half + 1):
                angle = math.pi / 2 + i * 0.14
                spd = 560.0
                shots.append(
                    ProjectileEntity(
                        x=player.x,
                        y=player.y + 18.0,
                        prev_x=player.x,
                        prev_y=player.y + 18.0,
                        vx=math.cos(angle) * spd,
                        vy=math.sin(angle) * spd,
                        radius=3.8,
                        damage=11 + tier,
                        from_player=True,
                        color="#f59e0b",
                        kind="spread",
                        source_weapon="spread_shot",
                    )
                )
        elif w == "rapid_pulse":
            player.fire_cooldown = max(0.065, 0.11 - tier * 0.011)
            offsets = (-10.0, 10.0) if tier < 3 else (-14.0, 0.0, 14.0)
            for ox in offsets:
                shots.append(
                    ProjectileEntity(
                        x=player.x + ox,
                        y=player.y + 18.0,
                        prev_x=player.x + ox,
                        prev_y=player.y + 18.0,
                        vx=0.0,
                        vy=640.0,
                        radius=2.8,
                        damage=8 + tier,
                        from_player=True,
                        color="#22d3ee",
                        kind="pulse",
                        source_weapon="rapid_pulse",
                    )
                )
        elif w == "piercing_beam":
            player.fire_cooldown = 0.24
            widths = [0.0] if tier < 3 else [-12.0, 12.0]
            for ox in widths:
                shots.append(
                    ProjectileEntity(
                        x=player.x + ox,
                        y=player.y + 22.0,
                        prev_x=player.x + ox,
                        prev_y=player.y + 22.0,
                        vx=0.0,
                        vy=720.0,
                        radius=6.0 + tier * 0.5,
                        damage=24 + tier * 5,
                        from_player=True,
                        piercing=True,
                        color="#e879f9",
                        kind="beam",
                        source_weapon="piercing_beam",
                    )
                )
        else:  # primary_laser
            player.fire_cooldown = 0.135
            if tier == 1:
                offsets = (0.0,)
            elif tier == 2:
                offsets = (-9.0, 9.0)
            elif tier == 3:
                offsets = (-13.0, 0.0, 13.0)
            else:
                offsets = (-16.0, -5.5, 5.5, 16.0)
            for ox in offsets:
                shots.append(
                    ProjectileEntity(
                        x=player.x + ox,
                        y=player.y + 18.0,
                        prev_x=player.x + ox,
                        prev_y=player.y + 18.0,
                        vx=0.0,
                        vy=610.0,
                        radius=3.2,
                        damage=10 + tier * 2,
                        from_player=True,
                        color="#38bdf8",
                        kind="laser",
                        source_weapon="primary_laser",
                    )
                )

    if player.missile_tier > 0 and player.missile_cooldown <= 0.0:
        player.missile_cooldown = max(0.75, 1.25 - player.missile_tier * 0.14)
        sides = (-20.0, 20.0) if player.missile_tier >= 2 else (0.0,)
        for ox in sides:
            shots.append(
                ProjectileEntity(
                    x=player.x + ox,
                    y=player.y + 10.0,
                    prev_x=player.x + ox,
                    prev_y=player.y + 10.0,
                    vx=ox * 1.4,
                    vy=280.0,
                    radius=4.5,
                    damage=14 + player.missile_tier * 4,
                    from_player=True,
                    homing=True,
                    color="#fb7185",
                    kind="missile",
                    source_weapon="homing_missiles",
                )
            )

    return shots


def choose_drop(
    pickups: dict[str, PickupDef],
    rng: random.Random,
    kills_since_drop: int | float,
    force_drop: bool = False,
    base_chance: float = 0.105,
) -> str | None:
    """Deterministic drop selection with bounded pity timer recovery."""
    if not force_drop:
        chance = base_chance if kills_since_drop < PITY_TIMER_KILLS else 1.0
        if rng.random() > chance:
            return None

    items = list(pickups.values())
    total = sum(p.rarity_weight for p in items)
    if total <= 0:
        return None
    roll = rng.randint(1, total)
    acc = 0
    for p in items:
        acc += p.rarity_weight
        if roll <= acc:
            return p.id
    return items[-1].id
