"""Shared constants and simulation budgets for Void Squadron."""

from __future__ import annotations

LOGICAL_WIDTH: int = 480
LOGICAL_HEIGHT: int = 720
SAFE_MARGIN_X: float = 24.0
SAFE_MARGIN_BOTTOM: float = 40.0
SAFE_MARGIN_TOP: float = 64.0

FIXED_DT: float = 1.0 / 60.0
MAX_CATCHUP_STEPS: int = 5

# Hard performance and fairness budgets
MAX_ENEMY_BULLETS: int = 250
MAX_PLAYER_BULLETS: int = 160
MAX_ENEMIES: int = 80
MAX_PARTICLES: int = 400
MAX_SIMULTANEOUS_DANGER_LANES: int = 3
MIN_TELEGRAPH_SECONDS: float = 0.6

# Player baseline balancing
STARTING_LIVES: int = 3
MAX_LIVES: int = 5
STARTING_BOMBS: int = 2
MAX_BOMBS: int = 5
PLAYER_HITBOX_RADIUS: float = 5.0
PLAYER_PICKUP_RADIUS: float = 20.0
PLAYER_BASE_SPEED: float = 340.0
PLAYER_FOCUS_MULTIPLIER: float = 0.45
PLAYER_INVULN_SECONDS: float = 0.85
RESPAWN_INVULN_SECONDS: float = 2.0
ROLL_DURATION_SECONDS: float = 0.42
ROLL_COOLDOWN_SECONDS: float = 1.25
EXTRA_LIFE_SCORE_INTERVAL: int = 50_000
PITY_TIMER_KILLS: int = 14
