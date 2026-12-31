"""Unit tests for player death fade/respawn, BGM/FX defaults, and plain-file storage."""

from __future__ import annotations

import json
import os
from pathlib import Path

from void_squadron.core.constants import (
    FIXED_DT,
    LOGICAL_WIDTH,
    PLAYER_DEATH_PAUSE_SECONDS,
    RESPAWN_INVULN_SECONDS,
)
from void_squadron.core.events import EventKind
from void_squadron.core.state import GamePhase, GameSimulation
from void_squadron.entities import InputFrame, ProjectileEntity
from void_squadron.persistence.store import (
    DEFAULT_MUSIC_VOLUME,
    DEFAULT_SFX_VOLUME,
    SAVE_VERSION,
    GameSettings,
    HighScoreBoard,
    HighScoreEntry,
    high_scores_file_path,
    load_high_scores,
    load_settings,
    reset_audio_defaults,
    save_high_scores,
    save_settings,
    settings_file_path,
)


def test_player_death_pauses_then_respawns_invulnerable_at_start() -> None:
    sim = GameSimulation(seed=2026)
    sim.start_run()
    sim.player.invuln_timer = 0.0
    sim.player.x = 140.0
    sim.player.y = 260.0
    sim.player.vx = 180.0
    sim.player.vy = 90.0
    sim.events.drain()

    # Place an enemy bullet near spawn point to verify respawn clears it
    sim.projectiles.append(
        ProjectileEntity(
            x=LOGICAL_WIDTH * 0.5,
            y=120.0,
            prev_x=LOGICAL_WIDTH * 0.5,
            prev_y=120.0,
            vx=0.0,
            vy=-100.0,
            radius=5.0,
            damage=1,
            from_player=False,
        )
    )

    sim._handle_player_hit()
    assert sim.player.lives == 2
    assert sim.player.alive is False
    assert sim.player.respawn_timer == PLAYER_DEATH_PAUSE_SECONDS
    assert sim.player.x == 140.0
    assert sim.player.y == 260.0
    hit_evs = [ev.kind for ev in sim.events.drain()]
    assert EventKind.PLAYER_HIT in hit_evs

    # During pause, ship remains at death site and enemies/bullets do not progress
    for _ in range(20):
        sim.step(InputFrame(move_x=1.0, fire=True), FIXED_DT)
    assert sim.player.alive is False
    assert sim.player.respawn_timer > 0.0
    assert sim.player.x == 140.0

    # Finish death pause -> fresh ship spawns at start with invulnerability and clears bullets
    respawn_steps = int(PLAYER_DEATH_PAUSE_SECONDS * 60) + 5
    emitted: list[EventKind] = []
    for _ in range(respawn_steps):
        sim.step(InputFrame(), FIXED_DT)
        emitted.extend(ev.kind for ev in sim.events.drain())
        if sim.player.alive:
            break
    assert EventKind.PLAYER_RESPAWN in emitted
    assert sim.player.alive is True
    assert sim.player.x == LOGICAL_WIDTH * 0.5
    assert sim.player.y == 96.0
    assert sim.player.invuln_timer == RESPAWN_INVULN_SECONDS
    assert len(sim.projectiles) == 0


def test_final_death_ticks_fade_timer_during_game_over() -> None:
    sim = GameSimulation(seed=77)
    sim.start_run()
    sim.player.lives = 1
    sim.player.invuln_timer = 0.0
    sim._handle_player_hit()
    assert sim.phase == GamePhase.GAME_OVER
    assert sim.player.alive is False
    assert sim.player.respawn_timer == PLAYER_DEATH_PAUSE_SECONDS

    for _ in range(int(PLAYER_DEATH_PAUSE_SECONDS * 60) + 5):
        sim.step(InputFrame(), FIXED_DT)
    assert sim.player.respawn_timer == 0.0


def test_music_default_boost_and_v1_migration(tmp_path: Path) -> None:
    defaults = GameSettings()
    assert defaults.version == SAVE_VERSION
    assert DEFAULT_MUSIC_VOLUME == 0.61
    assert defaults.music_volume == DEFAULT_MUSIC_VOLUME
    assert defaults.sfx_volume == DEFAULT_SFX_VOLUME

    # Legacy v1 file at 0.55 migrates to 0.61 (+10%)
    cfg = settings_file_path(tmp_path)
    cfg.write_text(
        json.dumps({"version": 1, "music_volume": 0.55, "sfx_volume": 0.72}),
        encoding="utf-8",
    )
    migrated = load_settings(tmp_path)
    assert migrated.music_volume == 0.61
    assert migrated.sfx_volume == 0.72

    # Saving v2 preserves exact user value without re-boosting
    migrated.music_volume = 0.50
    save_settings(migrated, tmp_path)
    reloaded = load_settings(tmp_path)
    assert reloaded.music_volume == 0.50

    reset_audio_defaults(reloaded)
    assert reloaded.music_volume == DEFAULT_MUSIC_VOLUME
    assert reloaded.sfx_volume == DEFAULT_SFX_VOLUME


def test_plain_file_backup_recovery_timestamps_and_env_override(tmp_path: Path) -> None:
    prev = os.environ.get("VOID_SQUADRON_DATA_DIR")
    os.environ["VOID_SQUADRON_DATA_DIR"] = str(tmp_path)
    try:
        assert settings_file_path() == tmp_path / "settings.json"
        assert high_scores_file_path() == tmp_path / "high_scores.json"

        save_settings(GameSettings(music_volume=0.35), tmp_path)
        save_settings(GameSettings(music_volume=0.70), tmp_path)
        # Corrupt primary settings.json -> recovers from settings.json.bak
        settings_file_path(tmp_path).write_text("{corrupt", encoding="utf-8")
        recovered = load_settings(tmp_path)
        assert recovered.music_volume == 0.35

        board = HighScoreBoard()
        board.record(HighScoreEntry("ACE", 55000, 3, 123, "arcade", recorded_at="2026-12-31"))
        save_high_scores(board, tmp_path)
        raw_text = high_scores_file_path(tmp_path).read_text(encoding="utf-8")
        assert "2026-12-31" in raw_text
        restored = load_high_scores(tmp_path)
        assert restored.entries[0].recorded_at == "2026-12-31"
    finally:
        if prev is None:
            os.environ.pop("VOID_SQUADRON_DATA_DIR", None)
        else:
            os.environ["VOID_SQUADRON_DATA_DIR"] = prev
