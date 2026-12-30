"""Swept segment-circle collision helpers preventing high-speed bullet tunneling."""

from __future__ import annotations

import math


def point_to_segment_dist_sq(
    px: float,
    py: float,
    ax: float,
    ay: float,
    bx: float,
    by: float,
) -> float:
    """Return squared minimum distance from point (px, py) to segment AB."""
    abx = bx - ax
    aby = by - ay
    ab_len_sq = abx * abx + aby * aby
    if ab_len_sq <= 1e-8:
        dx = px - ax
        dy = py - ay
        return dx * dx + dy * dy
    t = max(0.0, min(1.0, ((px - ax) * abx + (py - ay) * aby) / ab_len_sq))
    cx = ax + abx * t
    cy = ay + aby * t
    dx = px - cx
    dy = py - cy
    return dx * dx + dy * dy


def swept_circle_hit(
    prev_x: float,
    prev_y: float,
    x: float,
    y: float,
    bullet_radius: float,
    target_x: float,
    target_y: float,
    target_radius: float,
) -> bool:
    """True if moving projectile circle intersects target circle along its tick path."""
    hit_r = bullet_radius + target_radius
    return point_to_segment_dist_sq(target_x, target_y, prev_x, prev_y, x, y) <= hit_r * hit_r


def distance(ax: float, ay: float, bx: float, by: float) -> float:
    return math.hypot(bx - ax, by - ay)
