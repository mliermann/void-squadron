"""Offline audio cache builder generating deterministic WAV SFX and stereo space-synth music stems."""

from __future__ import annotations

import json
import random
from pathlib import Path

from void_squadron.audio.sequencer import MusicStemSpec, default_music_stem_specs
from void_squadron.audio.synth import generate_music_loop, generate_sfx, write_wav_pcm16
from void_squadron.core.rng import derive_stream_seed
from void_squadron.persistence.store import default_data_dir

AUDIO_CACHE_VERSION = 2

SFX_NAMES: tuple[str, ...] = (
    "laser",
    "enemy_shot",
    "explosion",
    "shield_hit",
    "pickup",
    "extra_life",
    "warning",
    "boss_entry",
    "stage_clear",
    "ui_confirm",
)
VARIATIONS_PER_SFX = 3

_BIOMES_JSON = Path(__file__).resolve().parent.parent / "content" / "biomes.json"


def _load_biome_music_rows() -> list[dict[str, object]]:
    try:
        raw = json.loads(_BIOMES_JSON.read_text(encoding="utf-8"))
        biomes = raw.get("biomes", [])
        return [row for row in biomes if isinstance(row, dict)]
    except (OSError, ValueError, TypeError):
        return []


def music_stem_specs() -> list[MusicStemSpec]:
    return default_music_stem_specs(_load_biome_music_rows())


def ensure_audio_cache(seed: int = 1987, force: bool = False, out_dir: Path | None = None) -> Path:
    """Create cached WAV SFX variations and stereo biome/intensity space-synth stems."""
    cache_dir = out_dir or (default_data_dir() / "audio_cache")
    cache_dir.mkdir(parents=True, exist_ok=True)
    version_file = cache_dir / ".cache_version"
    stale_cache = False
    try:
        current_ver = int(version_file.read_text(encoding="utf-8").strip()) if version_file.exists() else 0
        if current_ver < AUDIO_CACHE_VERSION:
            stale_cache = True
    except (OSError, ValueError):
        stale_cache = True

    rebuild = force or stale_cache
    rng = random.Random(derive_stream_seed(seed, "audio"))

    for name in SFX_NAMES:
        for idx in range(VARIATIONS_PER_SFX):
            target = cache_dir / f"sfx_{name}_{idx}.wav"
            if rebuild or not target.exists():
                write_wav_pcm16(target, generate_sfx(name, rng))
            else:
                rng.random()

    for spec in music_stem_specs():
        target = cache_dir / spec.filename
        if rebuild or not target.exists():
            loop = generate_music_loop(
                rng,
                bpm=spec.bpm,
                scale_name=spec.scale_name,
                intensity=spec.intensity,
                root_midi=spec.root_midi,
            )
            write_wav_pcm16(target, loop)
        else:
            # Advance deterministic RNG stream symmetrically if files already exist
            rng.getrandbits(64)

    version_file.write_text(str(AUDIO_CACHE_VERSION), encoding="utf-8")
    return cache_dir
