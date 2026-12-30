"""Deterministic offline NumPy space-synth audio and music generator."""

from __future__ import annotations

import math
import random
import wave
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

SAMPLE_RATE = 44_100
PEAK_LIMIT = 0.92

FloatArray = NDArray[np.float32]

SCALES: dict[str, tuple[int, ...]] = {
    "minor": (0, 2, 3, 5, 7, 8, 10),
    "dorian": (0, 2, 3, 5, 7, 9, 10),
    "phrygian": (0, 1, 3, 5, 7, 8, 10),
}


def _midi_to_hz(midi: float) -> float:
    return 440.0 * (2.0 ** ((midi - 69.0) / 12.0))


def _adsr(n: int, attack: float, decay: float, sustain: float, release: float) -> FloatArray:
    env = np.ones(n, dtype=np.float32) * sustain
    a = max(1, int(attack * SAMPLE_RATE))
    d = max(1, int(decay * SAMPLE_RATE))
    r = max(1, int(release * SAMPLE_RATE))
    a_end = min(n, a)
    env[:a_end] = np.linspace(0.0, 1.0, a_end, dtype=np.float32)
    d_end = min(n, a_end + d)
    if d_end > a_end:
        env[a_end:d_end] = np.linspace(1.0, sustain, d_end - a_end, dtype=np.float32)
    r_start = max(0, n - r)
    if n > r_start:
        env[r_start:] *= np.linspace(1.0, 0.0, n - r_start, dtype=np.float32)
    return env


def _normalize(samples: FloatArray, peak: float = PEAK_LIMIT) -> FloatArray:
    out = samples.astype(np.float32)
    out = out - float(np.mean(out))  # Remove DC offset
    out = np.tanh(out * 1.15)  # Gentle soft clip
    mx = float(np.max(np.abs(out)))
    if mx > 1e-6:
        out = out * (peak / mx)
    return out.astype(np.float32)


def write_wav_pcm16(path: Path, samples: FloatArray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    clean = np.clip(_normalize(samples), -0.98, 0.98)
    pcm = (clean * 32767.0).astype("<i2")
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())


def _osc_wave(phase: FloatArray, kind: str) -> FloatArray:
    if kind == "sine":
        return np.sin(phase)
    if kind == "triangle":
        return (2.0 / math.pi) * np.arcsin(np.sin(phase))
    if kind == "saw":
        return 2.0 * ((phase / math.tau) % 1.0) - 1.0
    # pulse (25% duty for crisp 80s arcade bite)
    return np.where(((phase / math.tau) % 1.0) < 0.25, 1.0, -1.0).astype(np.float32)


def _sweep(duration: float, f0: float, f1: float, kind: str = "pulse") -> FloatArray:
    n = int(duration * SAMPLE_RATE)
    t = np.linspace(0.0, duration, n, dtype=np.float32)
    freq = np.geomspace(max(20.0, f0), max(20.0, f1), n, dtype=np.float32)
    phase = np.cumsum(math.tau * freq / SAMPLE_RATE, dtype=np.float64).astype(np.float32)
    return _osc_wave(phase, kind) * _adsr(n, 0.004, 0.02, 0.6, 0.03)


def generate_sfx(name: str, rng: random.Random) -> FloatArray:
    """Synthesize deterministic SFX with bounded jitter variations."""
    jitter = rng.uniform(0.92, 1.08)
    if name == "laser":
        return _normalize(_sweep(0.11, 980.0 * jitter, 240.0 * jitter, "pulse") * 0.75)
    if name == "enemy_shot":
        return _normalize(_sweep(0.13, 420.0 * jitter, 145.0 * jitter, "saw") * 0.65)
    if name == "explosion":
        n = int(0.36 * SAMPLE_RATE)
        noise = np.array([rng.uniform(-1.0, 1.0) for _ in range(n)], dtype=np.float32)
        # Simple one-pole low-pass sweep
        kernel = np.ones(14, dtype=np.float32) / 14.0
        filtered = np.convolve(noise, kernel, mode="same")
        thump = _sweep(0.36, 130.0 * jitter, 38.0, "sine") * 0.8
        return _normalize((filtered * 0.8 + thump) * _adsr(n, 0.005, 0.08, 0.4, 0.2))
    if name == "shield_hit":
        n = int(0.22 * SAMPLE_RATE)
        t = np.linspace(0.0, 0.22, n, dtype=np.float32)
        mod = np.sin(math.tau * 310.0 * jitter * t) * 2.2
        bell = np.sin(math.tau * 620.0 * jitter * t + mod)
        return _normalize(bell * _adsr(n, 0.004, 0.05, 0.25, 0.14))
    if name == "pickup":
        parts = [
            _sweep(0.07, 523.25 * jitter, 523.25 * jitter, "triangle"),
            _sweep(0.07, 659.25 * jitter, 659.25 * jitter, "triangle"),
            _sweep(0.10, 783.99 * jitter, 1046.5 * jitter, "triangle"),
        ]
        return _normalize(np.concatenate(parts))
    if name == "warning":
        a = _sweep(0.18, 520.0, 880.0, "saw")
        b = _sweep(0.18, 880.0, 520.0, "saw")
        return _normalize(np.concatenate([a, b]) * 0.8)
    if name == "boss_entry":
        return _normalize(_sweep(0.65, 190.0, 55.0, "saw") * 0.9)
    if name == "stage_clear":
        notes = [392.0, 493.88, 587.33, 783.99]
        return _normalize(np.concatenate([_sweep(0.16, f, f, "pulse") for f in notes]))
    # ui_confirm / fallback
    return _normalize(_sweep(0.08, 660.0 * jitter, 880.0 * jitter, "triangle"))


def generate_music_loop(
    rng: random.Random,
    bpm: int = 120,
    scale_name: str = "minor",
    intensity: str = "wave",
    bars: int = 8,
) -> FloatArray:
    """Synthesize a seamless 8-bar 1980s space-synth loop stem using constrained motifs."""
    scale = SCALES.get(scale_name, SCALES["minor"])
    root_midi = 45  # A2
    beat_sec = 60.0 / bpm
    step_sec = beat_sec / 2.0  # 8th notes
    total_steps = bars * 8
    total_samples = int(total_steps * step_sec * SAMPLE_RATE)
    mix = np.zeros(total_samples, dtype=np.float32)

    progression = [0, 5, 3, 4]  # i - VI - iv - v
    motif = [rng.choice([0, 2, 3, 4, 6]) for _ in range(8)]

    for step in range(total_steps):
        bar = step // 8
        in_bar = step % 8
        chord_deg = progression[bar % len(progression)]
        start = int(step * step_sec * SAMPLE_RATE)
        dur_samples = min(total_samples - start, int(step_sec * SAMPLE_RATE * 0.92))
        if dur_samples <= 0:
            continue
        t = np.linspace(0.0, dur_samples / SAMPLE_RATE, dur_samples, dtype=np.float32)

        # Bass ostinato
        bass_midi = root_midi + scale[chord_deg % len(scale)]
        if intensity in ("wave", "mini_boss", "boss"):
            bass_freq = _midi_to_hz(bass_midi - (12 if in_bar % 2 == 0 else 0))
            bass = _osc_wave(math.tau * bass_freq * t, "saw") * _adsr(dur_samples, 0.004, 0.03, 0.45, 0.04)
            mix[start : start + dur_samples] += bass * 0.28

        # Arpeggiated pulse lead from repeatable motif
        if intensity in ("wave", "mini_boss", "boss", "victory"):
            deg = (chord_deg + motif[in_bar]) % len(scale)
            lead_freq = _midi_to_hz(root_midi + 24 + scale[deg])
            lead = _osc_wave(math.tau * lead_freq * t, "pulse") * _adsr(dur_samples, 0.006, 0.04, 0.35, 0.05)
            mix[start : start + dur_samples] += lead * (0.22 if intensity != "boss" else 0.26)

        # Atmospheric pad on bar downbeat
        if in_bar == 0:
            pad_len = min(total_samples - start, int(beat_sec * 4.0 * SAMPLE_RATE))
            tp = np.linspace(0.0, pad_len / SAMPLE_RATE, pad_len, dtype=np.float32)
            f_root = _midi_to_hz(root_midi + 12 + scale[chord_deg % len(scale)])
            pad = np.sin(math.tau * f_root * tp) * _adsr(pad_len, 0.08, 0.1, 0.55, 0.15)
            mix[start : start + pad_len] += pad * 0.18

        # Noise snare / kick accents for higher combat intensity
        if intensity in ("wave", "mini_boss", "boss") and in_bar in (0, 4):
            k_len = min(total_samples - start, int(0.09 * SAMPLE_RATE))
            mix[start : start + k_len] += _sweep(k_len / SAMPLE_RATE, 130.0, 42.0, "sine") * 0.35

    # Short seam crossfade guarantees smooth seamless loop playback
    fade = min(512, total_samples // 16)
    mix[:fade] *= np.linspace(0.0, 1.0, fade, dtype=np.float32)
    mix[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)
    return _normalize(mix, peak=0.88)
