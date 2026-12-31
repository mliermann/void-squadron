"""Lightweight typed event bus decoupling simulation from rendering and audio."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from enum import Enum


class EventKind(str, Enum):
    PLAYER_SHOT = "player_shot"
    ENEMY_SHOT = "enemy_shot"
    ENEMY_HIT = "enemy_hit"
    ENEMY_DESTROYED = "enemy_destroyed"
    PLAYER_HIT = "player_hit"
    PLAYER_RESPAWN = "player_respawn"
    PLAYER_ROLL = "player_roll"
    SHIELD_HIT = "shield_hit"
    BOMB_USED = "bomb_used"
    PICKUP_COLLECTED = "pickup_collected"
    WARNING_SIREN = "warning_siren"
    BOSS_SPAWNED = "boss_spawned"
    BOSS_PHASE = "boss_phase"
    BOSS_DEFEATED = "boss_defeated"
    STAGE_CLEAR = "stage_clear"
    STAGE_ENTER = "stage_enter"
    EXTRA_LIFE = "extra_life"
    GAME_OVER = "game_over"
    MINE_IMPLODED = "mine_imploded"
    MINE_EXPLODED = "mine_exploded"
    ASTEROID_GLANCE = "asteroid_glance"


@dataclass(frozen=True, slots=True)
class GameEvent:
    kind: EventKind
    tick: int
    x: float = 0.0
    y: float = 0.0
    value: int = 0
    tag: str = ""
    faction: str = ""


class EventQueue:
    """Bounded FIFO queue flushed each frame by audio/particle adapters."""

    def __init__(self, max_events: int = 256) -> None:
        self._items: deque[GameEvent] = deque(maxlen=max_events)

    def emit(self, event: GameEvent) -> None:
        self._items.append(event)

    def drain(self) -> list[GameEvent]:
        out = list(self._items)
        self._items.clear()
        return out

    def __len__(self) -> int:
        return len(self._items)
