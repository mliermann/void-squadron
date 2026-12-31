"""Deterministic and parameterized AI pilot for attract mode, auto-play, and balance sweeps."""

from __future__ import annotations

import math
import random
from collections import deque
from dataclasses import asdict, dataclass
from typing import Any

from void_squadron.core.constants import (
    LOGICAL_HEIGHT,
    LOGICAL_WIDTH,
    MINE_BLAST_RADIUS,
    PLAYER_HITBOX_RADIUS,
    SAFE_MARGIN_BOTTOM,
    SAFE_MARGIN_X,
)
from void_squadron.core.state import GamePhase, GameSimulation
from void_squadron.core.telemetry import compute_threat_metrics, quantize_input
from void_squadron.entities import InputFrame
from void_squadron.systems.collision import distance

# Preferred combat lane band for readable vertical shooter movement
_HOME_Y_MIN = 88.0
_HOME_Y_MAX = 165.0
_HOME_Y_TARGET = 118.0


@dataclass(frozen=True, slots=True)
class AutopilotPolicy:
    """Parameterized skill profile enabling realistic multi-tier gameplay analysis."""

    name: str
    reaction_delay_ticks: int
    threat_radius: float
    lookahead_seconds: float
    focus_threshold: float
    pickup_greed: float
    track_gain: float
    bomb_distance: float
    hull_safe_pad: float

    def to_meta(self, noise: float = 0.0) -> dict[str, Any]:
        return {**asdict(self), "noise": noise}


AUTOPILOT_POLICIES: dict[str, AutopilotPolicy] = {
    "novice": AutopilotPolicy(
        name="novice",
        reaction_delay_ticks=14,
        threat_radius=85.0,
        lookahead_seconds=0.18,
        focus_threshold=3.2,
        pickup_greed=1.65,
        track_gain=0.65,
        bomb_distance=18.0,
        hull_safe_pad=46.0,
    ),
    "arcade_player": AutopilotPolicy(
        name="arcade_player",
        reaction_delay_ticks=7,
        threat_radius=130.0,
        lookahead_seconds=0.36,
        focus_threshold=2.0,
        pickup_greed=1.25,
        track_gain=0.82,
        bomb_distance=22.0,
        hull_safe_pad=56.0,
    ),
    "expert": AutopilotPolicy(
        name="expert",
        reaction_delay_ticks=3,
        threat_radius=170.0,
        lookahead_seconds=0.52,
        focus_threshold=1.5,
        pickup_greed=0.95,
        track_gain=0.92,
        bomb_distance=26.0,
        hull_safe_pad=64.0,
    ),
    "oracle_probe": AutopilotPolicy(
        name="oracle_probe",
        reaction_delay_ticks=0,
        threat_radius=190.0,
        lookahead_seconds=0.60,
        focus_threshold=1.35,
        pickup_greed=0.45,
        track_gain=0.88,
        bomb_distance=28.0,
        hull_safe_pad=68.0,
    ),
}


def get_policy(name: str) -> AutopilotPolicy:
    """Look up a named autopilot policy (defaults to arcade_player if unknown)."""
    return AUTOPILOT_POLICIES.get(name, AUTOPILOT_POLICIES["arcade_player"])


def _compute_raw_decision(
    sim: GameSimulation,
    policy: AutopilotPolicy,
    noise_rng: random.Random | None = None,
    noise_strength: float = 0.0,
) -> tuple[InputFrame, str]:
    """Compute an instantaneous InputFrame plus human-readable decision tag."""
    if sim.phase == GamePhase.STAGE_CLEAR:
        p = sim.player
        if sim.pickups:
            best = min(sim.pickups, key=lambda item: distance(p.x, p.y, item.x, item.y))
            dx = best.x - p.x
            dy = best.y - p.y
            d = math.hypot(dx, dy)
            if d > 4.0:
                return (
                    InputFrame(move_x=dx / d, move_y=dy / d, fire=False),
                    f"collect_{best.pickup_id}",
                )
        return InputFrame(fire=False), "stage_clear_idle"
    if sim.phase != GamePhase.PLAYING:
        return InputFrame(fire=False), "idle"

    p = sim.player
    threat = compute_threat_metrics(p.x, p.y, sim.projectiles, player_radius=PLAYER_HITBOX_RADIUS)
    is_high_skill = policy.name in ("expert", "oracle_probe")
    vx = 0.0
    vy = 0.0
    danger_score = 0.0
    emergency_bomb = False
    reason = "patrol"
    top_threat_pattern = ""
    top_threat_weight = 0.0

    # 1. Evade incoming enemy projectiles using velocity-based closest approach
    for b in sim.projectiles:
        if b.from_player or (b.is_mine and b.mine_state == "fading"):
            continue
        dx = p.x - b.x
        dy = p.y - b.y
        dist = math.hypot(dx, dy)
        is_priming_mine = b.is_mine and b.mine_state == "priming"
        eff_threat_r = (
            max(policy.threat_radius, MINE_BLAST_RADIUS + 26.0)
            if is_priming_mine
            else policy.threat_radius
        )
        if dist > eff_threat_r + 25.0 or dist < 1e-3:
            continue

        # Predict closest point over lookahead window
        rel_x = b.x - p.x
        rel_y = b.y - p.y
        v2 = b.vx * b.vx + b.vy * b.vy
        if v2 > 1e-4 and not b.is_mine:
            t_closest = max(0.0, min(policy.lookahead_seconds, -((rel_x * b.vx) + (rel_y * b.vy)) / v2))
            pred_x = b.x + b.vx * t_closest
            pred_y = b.y + b.vy * t_closest
            eff_dx = p.x - pred_x
            eff_dy = p.y - pred_y
            eff_dist = math.hypot(eff_dx, eff_dy)
        else:
            eff_dx = dx
            eff_dy = dy
            eff_dist = dist

        if eff_dist > eff_threat_r or eff_dist < 1e-3:
            continue

        dot = b.vx * dx + b.vy * dy
        if not b.is_mine and dot <= 0.0 and dist > 48.0:
            continue

        if dist < policy.bomb_distance + b.radius and p.invuln_timer <= 0.0 and p.roll_cooldown <= 0.0:
            if not is_high_skill:
                emergency_bomb = True
                reason = "panic_bomb"
            elif (
                threat.escape_openness <= 0.17
                or (threat.reachability >= 0.90 and threat.min_tti is not None and threat.min_tti < 0.22)
                or dist < 14.0 + b.radius
            ):
                emergency_bomb = True
                reason = "trapped_bomb"

        weight = ((eff_threat_r - eff_dist) / max(1.0, eff_threat_r)) ** 2 * (
            4.2 if is_priming_mine else (3.7 if b.is_mine else 3.2)
        )
        danger_score += weight
        if weight > top_threat_weight:
            top_threat_weight = weight
            top_threat_pattern = b.source_pattern or b.kind

        b_spd = math.hypot(b.vx, b.vy)
        if b_spd > 15.0 and not b.is_mine:
            nx, ny = -b.vy / b_spd, b.vx / b_spd
            if nx * eff_dx + ny * eff_dy < 0.0:
                nx, ny = -nx, -ny
            vx += (nx * 0.74 + (eff_dx / eff_dist) * 0.26) * weight
            vy += (ny * 0.45 + (eff_dy / eff_dist) * 0.20) * weight
        else:
            vx += (eff_dx / eff_dist) * weight
            vy += (eff_dy / eff_dist) * weight * 0.55

    if danger_score >= 0.85 and not emergency_bomb:
        reason = f"dodge_{top_threat_pattern}" if top_threat_pattern else "dodge_bullet"

    # 1b. Corridor-aware steering prevents radial repulsion from pinning the ship in corners
    if (threat.min_tti is not None or danger_score >= 0.85) and threat.escape_openness > 0.0:
        corridor_dx = threat.open_lane_center_x - p.x
        corridor_gain = 2.4 if is_high_skill else (1.1 if policy.name == "arcade_player" else 0.0)
        if corridor_gain > 0.0 and abs(corridor_dx) > 6.0:
            vx += max(-1.0, min(1.0, corridor_dx / 45.0)) * corridor_gain

    # 2. Keep safe distance from enemy hulls
    for e in sim.enemies:
        dist = distance(p.x, p.y, e.x, e.y)
        safe_r = e.radius + policy.hull_safe_pad
        if dist < safe_r and dist > 1e-3:
            dx = p.x - e.x
            dy = p.y - e.y
            weight = ((safe_r - dist) / safe_r) ** 2 * 3.8
            danger_score += weight
            vx += (dx / dist) * weight
            vy += (dy / dist) * weight * 0.65
            if not emergency_bomb and weight > top_threat_weight:
                reason = f"avoid_{e.archetype_id}"

    # 3. Stronger boundary cushion so high-skill pilots avoid corner traps
    left_space = p.x - SAFE_MARGIN_X
    right_space = (LOGICAL_WIDTH - SAFE_MARGIN_X) - p.x
    wall_pad = 78.0 if is_high_skill else 58.0
    wall_gain = 2.9 if is_high_skill else 2.1
    if left_space < wall_pad:
        vx += ((wall_pad - left_space) / wall_pad) * wall_gain
    if right_space < wall_pad:
        vx -= ((wall_pad - right_space) / wall_pad) * wall_gain

    bottom_space = p.y - SAFE_MARGIN_BOTTOM
    if bottom_space < 46.0:
        vy += ((46.0 - bottom_space) / 46.0) * (2.4 if is_high_skill else 1.9)
    if p.y > _HOME_Y_MAX + 55.0:
        vy -= ((p.y - (_HOME_Y_MAX + 55.0)) / 90.0) * 1.5

    # 4. Opportunistic pickup collection when safe
    pursuing_pickup = False
    safe_for_pickup = (
        danger_score < 1.15 and (threat.min_tti is None or threat.min_tti > 0.55)
        if is_high_skill
        else danger_score < (1.65 if policy.name == "novice" else 1.35)
    )
    if safe_for_pickup and sim.pickups:
        best = min(sim.pickups, key=lambda item: distance(p.x, p.y, item.x, item.y))
        if best.y < LOGICAL_HEIGHT * 0.72 and best.y > p.y - 40.0:
            dx = best.x - p.x
            dy = max(-18.0, best.y - p.y)
            d = math.hypot(dx, dy)
            if d > 8.0:
                vx += (dx / d) * policy.pickup_greed
                vy += (dy / d) * (policy.pickup_greed * 0.44)
                pursuing_pickup = True
                reason = f"seek_{best.pickup_id}"

    # 5. Track active threats horizontally to maintain firing lines
    if not pursuing_pickup and sim.enemies:
        candidates = [e for e in sim.enemies if 100.0 < e.y < LOGICAL_HEIGHT - 16.0]
        target = min(
            candidates or sim.enemies,
            key=lambda e: (abs(e.x - p.x) * 0.55 + max(0.0, e.y - p.y) * 0.25)
            - (85.0 if e.is_boss or e.is_mini_boss else 0.0),
        )
        dx = target.x - p.x
        gain = policy.track_gain if danger_score < 1.2 else policy.track_gain * 0.35
        if abs(dx) > 10.0:
            vx += max(-1.0, min(1.0, dx / 72.0)) * gain
            if danger_score < 0.85:
                reason = f"track_{target.archetype_id}"

    # 6. Return toward the lower combat lane when clear
    if danger_score < 1.0:
        if p.y < _HOME_Y_MIN or p.y > _HOME_Y_MAX:
            vy += (_HOME_Y_TARGET - p.y) / 90.0
        elif not sim.enemies:
            patrol_x = LOGICAL_WIDTH * 0.5 + math.sin(sim.tick * 0.028) * 115.0
            vx += max(-0.8, min(0.8, (patrol_x - p.x) / 60.0))
            reason = "patrol"

    # 7. Optional isolated noise for human-like imperfection sweeps
    if noise_rng is not None and noise_strength > 0.0:
        vx += noise_rng.gauss(0.0, noise_strength)
        vy += noise_rng.gauss(0.0, noise_strength * 0.65)

    mag = math.hypot(vx, vy)
    if mag > 1.0:
        vx /= mag
        vy /= mag
    elif mag < 0.08:
        vx = 0.0
        vy = 0.0

    focus = policy.focus_threshold <= danger_score < 3.4
    return (
        InputFrame(
            move_x=vx,
            move_y=vy,
            fire=True,
            focus=focus,
            roll_or_bomb=emergency_bomb,
        ),
        reason,
    )


class AutopilotAgent:
    """Stateful autopilot wrapper applying reaction-delay buffering and isolated noise RNG."""

    def __init__(
        self,
        policy: AutopilotPolicy | str = "arcade_player",
        *,
        noise: float = 0.0,
        noise_seed: int = 0,
    ) -> None:
        self.policy = get_policy(policy) if isinstance(policy, str) else policy
        self.noise = max(0.0, noise)
        self._noise_rng = random.Random(noise_seed ^ 0xA1_B0_7) if self.noise > 0.0 else None
        self._delay_buf: deque[tuple[InputFrame, str]] = deque()
        self.last_reason: str = "idle"

    def reset(self) -> None:
        self._delay_buf.clear()
        self.last_reason = "idle"

    def next_input(self, sim: GameSimulation) -> InputFrame:
        frame, reason = _compute_raw_decision(sim, self.policy, self._noise_rng, self.noise)
        frame = quantize_input(frame, steps=16)
        if self.policy.reaction_delay_ticks <= 0:
            self.last_reason = reason
            return frame

        self._delay_buf.append((frame, reason))
        if len(self._delay_buf) <= self.policy.reaction_delay_ticks:
            self.last_reason = "reacting"
            return InputFrame(fire=True)

        delayed_frame, delayed_reason = self._delay_buf.popleft()
        self.last_reason = delayed_reason
        return delayed_frame


def compute_autoplay_input(
    sim: GameSimulation,
    policy: AutopilotPolicy | str = "oracle_probe",
) -> InputFrame:
    """Stateless compatibility helper returning a single InputFrame immediately."""
    pol = get_policy(policy) if isinstance(policy, str) else policy
    frame, _ = _compute_raw_decision(sim, pol)
    return quantize_input(frame, steps=16)
