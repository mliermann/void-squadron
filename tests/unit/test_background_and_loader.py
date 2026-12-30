"""Unit tests for BackgroundDirector, EventQueue, SeededStreams, and content validation."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from void_squadron.core.events import EventKind, EventQueue, GameEvent
from void_squadron.core.loader import CONTENT_DIR, ContentValidationError, load_content
from void_squadron.core.rng import SeededStreams
from void_squadron.generation.background import BackgroundDirector
from void_squadron.generation.stage_director import choose_biome_for_stage


def test_event_queue_emit_len_and_drain() -> None:
    q = EventQueue(max_events=4)
    q.emit(GameEvent(EventKind.PLAYER_SHOT, 1))
    q.emit(GameEvent(EventKind.ENEMY_HIT, 2))
    assert len(q) == 2
    drained = q.drain()
    assert len(drained) == 2
    assert len(q) == 0


def test_background_director_chunks_cache_eviction_and_biome_transition() -> None:
    content = load_content()
    streams = SeededStreams.from_seed(99)
    bg = BackgroundDirector(streams, content.biomes[0])

    first = bg.visible_chunks()
    assert len(first) >= 2
    assert bg.get_chunk(first[0].chunk_index) is first[0]

    # Trigger biome switch transition and advance until complete + evict old chunks
    bg.set_biome(content.biomes[1])
    assert bg.transition_progress == 0.0
    bg.update(4.0, scroll_speed=150.0)
    assert 0.0 < bg.transition_progress < 1.0
    bg.update(4.0, scroll_speed=150.0)
    assert bg.transition_progress == 1.0

    # Ensure deterministic chunk regeneration produces varied planets, rotating asteroids, and nebulae
    planet_variants: set[str] = set()
    planet_scales: list[float] = []
    has_rotating_asteroid = False
    has_nebula = False
    for idx in range(80):
        c = bg.get_chunk(idx)
        if c.nebulae:
            has_nebula = True
        for p in c.props:
            if p.kind == "planet":
                planet_variants.add(p.variant)
                planet_scales.append(p.scale)
            elif p.kind == "asteroid":
                has_rotating_asteroid = has_rotating_asteroid or (p.spin_speed != 0.0 and p.scale < 0.7)
    assert len(planet_variants) >= 3
    assert max(planet_scales) - min(planet_scales) >= 0.5
    assert has_rotating_asteroid
    assert has_nebula


def test_choose_biome_for_stage_cycles_without_immediate_repeat() -> None:
    content = load_content()
    streams = SeededStreams.from_seed(55)
    prev = None
    for stage in range(1, 16):
        biome = choose_biome_for_stage(stage, content, streams)
        if prev is not None:
            assert biome.id != prev.id
        prev = biome


def _copy_content(tmp_path: Path) -> Path:
    dest = tmp_path / "content"
    shutil.copytree(CONTENT_DIR, dest)
    return dest


def test_loader_validation_rejects_invalid_content(tmp_path: Path) -> None:
    # Missing file
    with pytest.raises(ContentValidationError):
        load_content(tmp_path)

    # Non-object JSON root
    bad_root = _copy_content(tmp_path / "bad_root")
    (bad_root / "weapons.json").write_text("[]", encoding="utf-8")
    with pytest.raises(ContentValidationError):
        load_content(bad_root)

    # Duplicate pickup id
    dup_pickup = _copy_content(tmp_path / "dup_pickup")
    w = json.loads((dup_pickup / "weapons.json").read_text(encoding="utf-8"))
    w["items"].append(w["items"][0])
    (dup_pickup / "weapons.json").write_text(json.dumps(w), encoding="utf-8")
    with pytest.raises(ContentValidationError):
        load_content(dup_pickup)

    # Invalid pickup weight/tier
    bad_tier = _copy_content(tmp_path / "bad_tier")
    w = json.loads((bad_tier / "weapons.json").read_text(encoding="utf-8"))
    w["items"][0]["maxTier"] = 0
    (bad_tier / "weapons.json").write_text(json.dumps(w), encoding="utf-8")
    with pytest.raises(ContentValidationError):
        load_content(bad_tier)

    # Negative enemy HP
    bad_hp = _copy_content(tmp_path / "bad_hp")
    e = json.loads((bad_hp / "enemies.json").read_text(encoding="utf-8"))
    e["archetypes"][0]["hp"] = 0
    (bad_hp / "enemies.json").write_text(json.dumps(e), encoding="utf-8")
    with pytest.raises(ContentValidationError):
        load_content(bad_hp)

    # Telegraph below 0.6s minimum
    bad_tel = _copy_content(tmp_path / "bad_tel")
    e = json.loads((bad_tel / "enemies.json").read_text(encoding="utf-8"))
    e["archetypes"][0]["telegraphSeconds"] = 0.2
    (bad_tel / "enemies.json").write_text(json.dumps(e), encoding="utf-8")
    with pytest.raises(ContentValidationError):
        load_content(bad_tel)

    # Formation violates dodge corridor
    bad_form = _copy_content(tmp_path / "bad_form")
    f = json.loads((bad_form / "formations.json").read_text(encoding="utf-8"))
    f["formations"][0]["minDodgeCorridorPx"] = 12
    (bad_form / "formations.json").write_text(json.dumps(f), encoding="utf-8")
    with pytest.raises(ContentValidationError):
        load_content(bad_form)

    # Empty formation slots
    empty_form = _copy_content(tmp_path / "empty_form")
    f = json.loads((empty_form / "formations.json").read_text(encoding="utf-8"))
    f["formations"][0]["slots"] = []
    (empty_form / "formations.json").write_text(json.dumps(f), encoding="utf-8")
    with pytest.raises(ContentValidationError):
        load_content(empty_form)

    # Biome BPM outside 100..145
    bad_bpm = _copy_content(tmp_path / "bad_bpm")
    b = json.loads((bad_bpm / "biomes.json").read_text(encoding="utf-8"))
    b["biomes"][0]["bpm"] = 200
    (bad_bpm / "biomes.json").write_text(json.dumps(b), encoding="utf-8")
    with pytest.raises(ContentValidationError):
        load_content(bad_bpm)

    # Fewer than 2 biomes
    one_biome = _copy_content(tmp_path / "one_biome")
    b = json.loads((one_biome / "biomes.json").read_text(encoding="utf-8"))
    b["biomes"] = b["biomes"][:1]
    (one_biome / "biomes.json").write_text(json.dumps(b), encoding="utf-8")
    with pytest.raises(ContentValidationError):
        load_content(one_biome)
