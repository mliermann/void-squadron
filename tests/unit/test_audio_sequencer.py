"""Unit tests for procedural space-synth sequencing and stereo WAV synthesis."""

from __future__ import annotations

import json
import random
import wave
from pathlib import Path

import pytest

from void_squadron.audio.sequencer import build_music_sequence, default_music_stem_specs


def test_music_sequencer_determinism_and_intensity_scaling() -> None:
    s1 = build_music_sequence(random.Random(1987), bpm=122, scale_name="dorian", intensity="wave")
    s2 = build_music_sequence(random.Random(1987), bpm=122, scale_name="dorian", intensity="wave")
    assert s1 == s2
    assert len(s1.chords) == 8
    assert len(s1.bass_notes) == 128
    assert len(s1.arp_notes) == 128
    assert len(s1.drums) == 128

    calm = build_music_sequence(random.Random(1987), bpm=104, scale_name="minor", intensity="calm")
    boss = build_music_sequence(random.Random(1987), bpm=140, scale_name="phrygian", intensity="boss")
    assert sum(1 for d in calm.drums if d.kick > 0.0) < sum(1 for d in s1.drums if d.kick > 0.0)
    assert sum(1 for d in boss.drums if d.kick > 0.0) >= sum(1 for d in s1.drums if d.kick > 0.0)
    assert sum(1 for n, _ in boss.arp_notes if n is not None) > sum(1 for n, _ in calm.arp_notes if n is not None)


def test_default_music_stem_specs_covers_all_biomes() -> None:
    biomes_path = Path(__file__).resolve().parents[2] / "src" / "void_squadron" / "content" / "biomes.json"
    biomes = json.loads(biomes_path.read_text(encoding="utf-8"))["biomes"]
    specs = default_music_stem_specs(biomes)
    keys = {s.key for s in specs}
    assert {"calm", "wave", "mini_boss", "boss"} <= keys
    for b in biomes:
        assert f"wave:{b['id']}" in keys


def test_audio_synth_and_cache_builds_stereo_music_and_extra_life(tmp_path: Path) -> None:
    pytest.importorskip("numpy")
    from void_squadron.audio.cache import AUDIO_CACHE_VERSION, SFX_NAMES, ensure_audio_cache

    assert "extra_life" in SFX_NAMES
    out_dir = ensure_audio_cache(seed=1987, force=True, out_dir=tmp_path)
    assert (out_dir / ".cache_version").read_text(encoding="utf-8").strip() == str(AUDIO_CACHE_VERSION)
    assert (out_dir / "sfx_extra_life_0.wav").exists()

    for stem_file in ("music_calm.wav", "music_wave.wav", "music_boss.wav", "music_wave_cobalt_nebula.wav"):
        wav_path = out_dir / stem_file
        assert wav_path.exists()
        with wave.open(str(wav_path), "rb") as wf:
            assert wf.getnchannels() == 2
            assert wf.getframerate() == 44_100
            assert wf.getnframes() > 44_100 * 8
