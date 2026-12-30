"""Offline audio cache builder generating deterministic WAVs on first run."""

from __future__ import annotations

from pathlib import Path

from void_squadron.audio.synth import generate_music_loop, generate_sfx, write_wav_pcm16
from void_squadron.core.rng import derive_stream_seed
from void_squadron.persistence.store import default_data_dir

SFX_NAMES: tuple[str, ...] = (
    "laser",
    "enemy_shot",
    "explosion",
    "shield_hit",
    "pickup",
    "warning",
    "boss_entry",
    "stage_clear",
    "ui_confirm",
)
VARIATIONS_PER_SFX = 3


def ensure_audio_cache(seed: int = 1987, force: bool = False, out_dir: Path | None = None) -> Path:
    """Create cached WAV SFX variations and intensity-layered music stems."""
    import random

    cache_dir = out_dir or (default_data_dir() / "audio_cache")
    cache_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(derive_stream_seed(seed, "audio"))

    for name in SFX_NAMES:
        for idx in range(VARIATIONS_PER_SFX):
            target = cache_dir / f"sfx_{name}_{idx}.wav"
            if force or not target.exists():
                write_wav_pcm16(target, generate_sfx(name, rng))

    for intensity, bpm, scale in (
        ("calm", 108, "minor"),
        ("wave", 122, "dorian"),
        ("mini_boss", 132, "phrygian"),
        ("boss", 140, "phrygian"),
    ):
        target = cache_dir / f"music_{intensity}.wav"
        if force or not target.exists():
            write_wav_pcm16(target, generate_music_loop(rng, bpm=bpm, scale_name=scale, intensity=intensity))

    return cache_dir
