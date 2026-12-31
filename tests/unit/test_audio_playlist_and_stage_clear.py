"""Unit tests for OGG playlist helpers, settings persistence, stage clear, and background reset."""

from __future__ import annotations

from pathlib import Path

from void_squadron.audio.playlist import (
    discover_ogg_tracks,
    format_track_label,
    next_track_index,
)
from void_squadron.core.constants import FIXED_DT
from void_squadron.core.state import (
    STAGE_CLEAR_COLLECT_SECONDS,
    STAGE_CLEAR_DURATION,
    GamePhase,
    GameSimulation,
)
from void_squadron.entities import InputFrame, PickupEntity
from void_squadron.generation.background import BackgroundDirector
from void_squadron.core.rng import SeededStreams
from void_squadron.persistence.store import GameSettings, load_settings, save_settings


def test_discover_ogg_tracks_natural_sort_and_dedupe(tmp_path: Path) -> None:
    d1 = tmp_path / "a"
    d1.mkdir()
    (d1 / "10. Ten_128k.ogg").write_bytes(b"")
    (d1 / "2. Two_128k.ogg").write_bytes(b"")
    (d1 / "1. One_128k.ogg").write_bytes(b"")
    (d1 / "ignore.wav").write_bytes(b"")

    tracks = discover_ogg_tracks([d1, d1])
    assert [p.name for p in tracks] == [
        "1. One_128k.ogg",
        "2. Two_128k.ogg",
        "10. Ten_128k.ogg",
    ]
    assert format_track_label(tracks[0]) == "1. One"
    long_name = Path("12. Very Long Soundtrack Name Here_128k.ogg")
    assert format_track_label(long_name, max_len=16).endswith("…")
    assert next_track_index(0, 3) == 1
    assert next_track_index(2, 3) == 0
    assert next_track_index(0, 0) == 0


def test_settings_persists_use_external_music(tmp_path: Path) -> None:
    default = load_settings(data_dir=tmp_path)
    assert default.use_external_music is False

    settings = GameSettings(use_external_music=True, music_volume=0.4)
    save_settings(settings, data_dir=tmp_path)
    loaded = load_settings(data_dir=tmp_path)
    assert loaded.use_external_music is True
    assert abs(loaded.music_volume - 0.4) < 1e-6


def test_stage_clear_allows_player_movement_pickup_collection_and_warp_reset() -> None:
    sim = GameSimulation(seed=4242)
    sim.start_run()
    stage1_chunk0 = sim.background.get_chunk(0)

    # Simulate boss defeat into STAGE_CLEAR with a bonus pickup offset to the right
    sim.phase = GamePhase.STAGE_CLEAR
    sim.stage_clear_timer = STAGE_CLEAR_DURATION
    sim.player.x = 200.0
    sim.player.y = 120.0
    sim.pickups.append(PickupEntity(x=245.0, y=120.0, vy=-78.0, pickup_id="score_bonus"))
    start_score = sim.score

    # During collection window, warp_factor stays 1.0 and player can steer right to collect pickup
    for _ in range(30):
        sim.step(InputFrame(move_x=1.0, move_y=0.0, fire=True), FIXED_DT)
    assert sim.phase == GamePhase.STAGE_CLEAR
    assert sim.background.warp_factor == 1.0
    assert sim.player.x > 220.0
    assert sim.score > start_score
    assert len(sim.pickups) == 0
    assert len(sim.projectiles) == 0  # firing suppressed during stage clear

    # Advance past collection window into hyperjump warp
    collect_steps = int(STAGE_CLEAR_COLLECT_SECONDS * 60)
    for _ in range(collect_steps):
        sim.step(InputFrame(), FIXED_DT)
    assert sim.phase == GamePhase.STAGE_CLEAR
    assert sim.background.warp_factor > 1.25

    # Finish warp -> advances to stage 2 with freshly reset background
    remaining_steps = int(STAGE_CLEAR_DURATION * 60)
    for _ in range(remaining_steps):
        if sim.stage_index >= 2:
            break
        sim.step(InputFrame(), FIXED_DT)
    assert sim.stage_index == 2
    assert sim.phase == GamePhase.PLAYING
    assert sim.background.scroll_y < 5.0
    assert sim.background.warp_factor == 1.0
    stage2_chunk0 = sim.background.get_chunk(0)
    assert stage2_chunk0 != stage1_chunk0


def test_background_reset_for_stage_produces_distinct_chunks() -> None:
    sim = GameSimulation(seed=99)
    bg = BackgroundDirector(SeededStreams.from_seed(99), sim.content.biomes[0])
    bg.update(2.0)
    assert bg.scroll_y > 0.0
    c1 = bg.get_chunk(0)
    bg.reset_for_stage(sim.content.biomes[1], stage_index=2, master_seed=99)
    assert bg.scroll_y == 0.0
    assert bg.transition_progress == 1.0
    c2 = bg.get_chunk(0)
    assert c2 != c1
    assert c1.stars != c2.stars
