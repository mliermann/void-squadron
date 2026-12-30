"""Deterministic AI pilot used for start-screen attract mode and explicit auto-play."""

from __future__ import annotations

import math

from void_squadron.core.constants import LOGICAL_HEIGHT, LOGICAL_WIDTH, SAFE_MARGIN_BOTTOM, SAFE_MARGIN_X
from void_squadron.core.state import GamePhase, GameSimulation
from void_squadron.entities import InputFrame
from void_squadron.systems.collision import distance

# Preferred horizontal/vertical combat lane for lively arcade presentation
_HOME_Y_MIN = 88.0
_HOME_Y_MAX = 165.0
_HOME_Y_TARGET = 118.0


def compute_autoplay_input(sim: GameSimulation) -> InputFrame:
    """Compute a responsive, readable InputFrame steering the ship away from danger and toward targets."""
    if sim.phase != GamePhase.PLAYING:
        return InputFrame(fire=False)

    p = sim.player
    vx = 0.0
    vy = 0.0
    danger_score = 0.0
    emergency_bomb = False

    # 1. Evade incoming enemy projectiles (prioritize perpendicular dodging out of bullet lanes)
    for b in sim.projectiles:
        if b.from_player:
            continue
        dx = p.x - b.x
        dy = p.y - b.y
        dist = math.hypot(dx, dy)
        if dist > 135.0 or dist < 1e-3:
            continue
        # Only dodge bullets moving toward the player's side (or mines nearby)
        dot = b.vx * dx + b.vy * dy
        if not b.is_mine and dot <= 0.0 and dist > 48.0:
            continue

        if dist < 24.0 + b.radius and p.invuln_timer <= 0.0 and p.roll_cooldown <= 0.0:
            emergency_bomb = True

        weight = ((140.0 - dist) / 140.0) ** 2 * (3.6 if b.is_mine else 3.1)
        danger_score += weight

        # Combine direct push with perpendicular lane-slip away from bullet vector
        b_spd = math.hypot(b.vx, b.vy)
        if b_spd > 15.0 and not b.is_mine:
            nx, ny = -b.vy / b_spd, b.vx / b_spd
            if nx * dx + ny * dy < 0.0:
                nx, ny = -nx, -ny
            vx += (nx * 0.72 + (dx / dist) * 0.28) * weight
            vy += (ny * 0.45 + (dy / dist) * 0.20) * weight
        else:
            vx += (dx / dist) * weight
            vy += (dy / dist) * weight * 0.55

    # 2. Keep safe distance from enemy hulls
    for e in sim.enemies:
        dist = distance(p.x, p.y, e.x, e.y)
        safe_r = e.radius + 58.0
        if dist < safe_r and dist > 1e-3:
            dx = p.x - e.x
            dy = p.y - e.y
            weight = ((safe_r - dist) / safe_r) ** 2 * 3.8
            danger_score += weight
            vx += (dx / dist) * weight
            vy += (dy / dist) * weight * 0.65

    # 3. Soft boundary cushion so the ship never traps itself in screen corners
    left_space = p.x - SAFE_MARGIN_X
    right_space = (LOGICAL_WIDTH - SAFE_MARGIN_X) - p.x
    if left_space < 58.0:
        vx += ((58.0 - left_space) / 58.0) * 2.1
    if right_space < 58.0:
        vx -= ((58.0 - right_space) / 58.0) * 2.1

    bottom_space = p.y - SAFE_MARGIN_BOTTOM
    if bottom_space < 36.0:
        vy += ((36.0 - bottom_space) / 36.0) * 1.9
    if p.y > _HOME_Y_MAX + 55.0:
        vy -= ((p.y - (_HOME_Y_MAX + 55.0)) / 90.0) * 1.5

    # 4. Opportunistic pickup collection when safe
    pursuing_pickup = False
    if danger_score < 1.35 and sim.pickups:
        best = min(sim.pickups, key=lambda item: distance(p.x, p.y, item.x, item.y))
        if best.y < LOGICAL_HEIGHT * 0.72 and best.y > p.y - 40.0:
            dx = best.x - p.x
            dy = max(-18.0, best.y - p.y)
            d = math.hypot(dx, dy)
            if d > 8.0:
                vx += (dx / d) * 1.25
                vy += (dy / d) * 0.55
                pursuing_pickup = True

    # 5. Track active threats horizontally to keep firing lines exciting
    if not pursuing_pickup and sim.enemies:
        candidates = [e for e in sim.enemies if 100.0 < e.y < LOGICAL_HEIGHT - 16.0]
        target = min(
            candidates or sim.enemies,
            key=lambda e: (abs(e.x - p.x) * 0.55 + max(0.0, e.y - p.y) * 0.25) - (85.0 if e.is_boss or e.is_mini_boss else 0.0),
        )
        dx = target.x - p.x
        track_gain = 0.85 if danger_score < 1.2 else 0.30
        if abs(dx) > 10.0:
            vx += max(-1.0, min(1.0, dx / 72.0)) * track_gain

    # 6. Return smoothly toward the preferred lower combat band
    if danger_score < 1.0:
        if p.y < _HOME_Y_MIN:
            vy += (_HOME_Y_TARGET - p.y) / 90.0
        elif p.y > _HOME_Y_MAX:
            vy += (_HOME_Y_TARGET - p.y) / 90.0
        elif not sim.enemies:
            # Subtle figure-eight patrol during calm intro/between waves
            patrol_x = LOGICAL_WIDTH * 0.5 + math.sin(sim.tick * 0.028) * 115.0
            vx += max(-0.8, min(0.8, (patrol_x - p.x) / 60.0))

    mag = math.hypot(vx, vy)
    if mag > 1.0:
        vx /= mag
        vy /= mag
    elif mag < 0.08:
        vx = 0.0
        vy = 0.0

    focus = danger_score >= 1.8 and danger_score < 3.4
    return InputFrame(
        move_x=vx,
        move_y=vy,
        fire=True,
        focus=focus,
        roll_or_bomb=emergency_bomb,
    )
