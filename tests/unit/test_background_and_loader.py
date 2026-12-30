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

    # Ensure deterministic chunk regeneration produces bounded planets (48-144px, median ~72px),
    # 1-2 proportionally scaled moons, 2-4 asteroids capped at small planet size, and distinct nebulae/galaxies
    import statistics

    from void_squadron.generation.background import (
        asteroid_visible_diameter_px,
        planet_diameter_px,
    )
    from void_squadron.generation.planet_tex import generate_terrestrial_planet_rgba

    planet_variants: set[str] = set()
    planet_diams: list[float] = []
    moon_diams: list[float] = []
    moon_counts: set[int] = set()
    cluster_sizes: list[int] = []
    asteroid_diams: list[float] = []
    nebula_variants: set[str] = set()
    galaxy_variants: set[str] = set()
    has_varied_cluster = False
    for idx in range(180):
        c = bg.get_chunk(idx)
        for neb in c.nebulae:
            if neb.kind == "galaxy":
                galaxy_variants.add(neb.variant)
            else:
                nebula_variants.add(neb.variant)
        asteroids = [p for p in c.props if p.kind == "asteroid"]
        if asteroids:
            cluster_sizes.append(len(asteroids))
            asteroid_diams.extend(asteroid_visible_diameter_px(a.scale) for a in asteroids)
            if (
                len({a.scale for a in asteroids}) >= 2
                and len({a.rotation for a in asteroids}) >= 2
                and any(a.spin_speed != 0.0 for a in asteroids)
            ):
                has_varied_cluster = True
        for p in c.props:
            if p.kind == "planet":
                planet_variants.add(p.variant)
                d = planet_diameter_px(p.scale)
                planet_diams.append(d)
                moon_counts.add(len(p.moons))
                rad = d * 0.5
                for m in p.moons:
                    moon_diams.append(max(5.5, min(20.0, rad * m.scale)) * 2.0)
    assert {"terrestrial", "ocean_terra", "ringed_gas", "ice_giant", "lava_world", "desert_world"} <= planet_variants
    assert min(planet_diams) >= 48.0
    assert max(planet_diams) <= 144.0
    assert 60.0 <= statistics.median(planet_diams) <= 84.0
    assert 1 in moon_counts and 2 in moon_counts
    assert min(moon_diams) >= 11.0 and max(moon_diams) <= 40.0
    assert cluster_sizes and all(2 <= sz <= 4 for sz in cluster_sizes)
    assert min(asteroid_diams) >= 19.0
    assert max(asteroid_diams) <= 48.0
    assert has_varied_cluster
    assert len(nebula_variants) >= 3
    assert len(galaxy_variants) >= 3

    # Procedural terrestrial planet buffer contains ocean, land, glow halo, and clear exterior
    rgba_a = generate_terrestrial_planet_rgba("terrestrial", variant_seed=0, size=64)
    rgba_b = generate_terrestrial_planet_rgba("ocean_terra", variant_seed=1, size=64)
    assert len(rgba_a) == 64 * 64 * 4 and rgba_a != rgba_b
    alphas = rgba_a[3::4]
    assert alphas[0] == 0  # transparent corner
    assert any(0 < a < 255 for a in alphas)  # soft atmospheric limb halo
    assert any(a == 255 for a in alphas)  # solid illuminated globe
    ocean_px = sum(
        1
        for i in range(0, len(rgba_a), 4)
        if rgba_a[i + 3] == 255 and rgba_a[i + 2] > rgba_a[i + 1] > 40
    )
    land_px = sum(
        1
        for i in range(0, len(rgba_a), 4)
        if rgba_a[i + 3] == 255 and rgba_a[i + 1] > rgba_a[i + 2] and rgba_a[i + 1] > 55
    )
    assert ocean_px > 100 and land_px > 80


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


def test_horizontal_parallax_and_warp_acceleration() -> None:
    content = load_content()
    streams = SeededStreams.from_seed(42)
    bg = BackgroundDirector(streams, content.biomes[0])

    # Default player centered: offset should be 0.0
    assert bg.player_offset_x == 0.0
    assert bg.parallax_x_for_layer(240.0, 0.5) == 240.0

    # Move player to x=100 (left of 240 center: -140 px offset)
    bg.update(1.0, scroll_speed=72.0, player_x=100.0, warp_factor=3.5)
    assert bg.warp_factor == 3.5
    assert bg.current_scroll_speed == 72.0 * 3.5
    assert bg.player_offset_x < -50.0  # smoothly blending toward -140

    # Layer with higher speed mult has greater horizontal parallax displacement
    shifted_fast = bg.parallax_x_for_layer(200.0, speed_mult=0.8)
    shifted_slow = bg.parallax_x_for_layer(200.0, speed_mult=0.2)
    assert abs(shifted_fast - 200.0) > abs(shifted_slow - 200.0)


def test_asteroid_glance_event_emission() -> None:
    from void_squadron.core.state import GameSimulation
    from void_squadron.entities import InputFrame, ProjectileEntity
    from void_squadron.generation.background import ASTEROID_SPEED_MULT, CHUNK_HEIGHT

    sim = GameSimulation(seed=123)
    sim.start_run()

    # Find a foreground asteroid across chunks
    asteroid_found = None
    for idx in range(15):
        chunk = sim.background.get_chunk(idx)
        for p_idx, prop in enumerate(chunk.props):
            if prop.kind == "asteroid":
                asteroid_found = (chunk.chunk_index, p_idx, prop)
                break
        if asteroid_found:
            break

    assert asteroid_found is not None, "Deterministic asteroid chunk must be found"
    c_idx, p_idx, prop = asteroid_found
    sim.background.scroll_y = (c_idx * CHUNK_HEIGHT) / ASTEROID_SPEED_MULT
    screen_y = (c_idx * CHUNK_HEIGHT) + prop.y - (sim.background.scroll_y * ASTEROID_SPEED_MULT)
    screen_x = sim.background.parallax_x_for_layer(prop.x, ASTEROID_SPEED_MULT)

    # Place a player bullet right at asteroid center
    bullet = ProjectileEntity(
        x=screen_x,
        y=screen_y,
        prev_x=screen_x,
        prev_y=screen_y - 10.0,
        vx=0.0,
        vy=400.0,
        radius=4.0,
        damage=10,
        from_player=True,
    )
    sim.projectiles.append(bullet)

    # Step simulation: bullet should survive and trigger ASTEROID_GLANCE
    sim.step(InputFrame(fire=False), dt=0.016)
    assert bullet in sim.projectiles, "Bullet must not be consumed by asteroid"
    events = sim.events.drain()
    glances = [e for e in events if e.kind == EventKind.ASTEROID_GLANCE]
    assert len(glances) == 1
    assert glances[0].tag == "asteroid"


def test_background_renderer_initialization() -> None:
    from void_squadron.rendering import BackgroundRenderer
    from void_squadron.rendering.background_view import _hex_to_rgb

    assert _hex_to_rgb("#ff00ff", (0, 0, 0)) == (255, 0, 255)
    assert _hex_to_rgb("invalid", (1, 2, 3)) == (1, 2, 3)

    renderer = BackgroundRenderer()
    assert renderer.ctx is None
    assert renderer.textures == {}
    renderer.set_textures({"test": None})  # type: ignore[dict-item]
    assert "test" in renderer.textures
