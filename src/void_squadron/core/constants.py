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
PLAYER_DEATH_PAUSE_SECONDS: float = 1.2
PLAYER_DEATH_FADE_SECONDS: float = 0.65
RESPAWN_INVULN_SECONDS: float = 2.4
ROLL_DURATION_SECONDS: float = 0.42
ROLL_COOLDOWN_SECONDS: float = 1.25
EXTRA_LIFE_SCORE_INTERVAL: int = 100_000
EXTRA_LIFE_THRESHOLDS: dict[str, tuple[int, ...]] = {
    "casual": (75_000, 175_000, 325_000, 550_000),
    "arcade": (100_000, 250_000, 500_000, 850_000),
    "veteran": (220_000, 520_000, 950_000, 1_500_000),
}
EXTRA_LIFE_REPEAT_STEP: dict[str, int] = {
    "casual": 250_000,
    "arcade": 400_000,
    "veteran": 650_000,
}
PITY_TIMER_KILLS: int = 16

# Untriggered mine expiry & chain-reaction blast parameters
MINE_BLAST_RADIUS: float = 84.0
MINE_BLAST_MAX_DAMAGE: int = 55
MINE_BLAST_MIN_DAMAGE: int = 18
MINE_FADE_SECONDS: float = 0.55
MINE_PRIME_SECONDS: float = 0.45
MINE_CHAIN_DELAY_SECONDS: float = 0.22
MINE_OUTCOME_FADE_PROB: float = 0.40
MINE_OUTCOME_IMPLODE_PROB: float = 0.30

