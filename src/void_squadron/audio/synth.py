"""Deterministic offline NumPy space-synth audio and stereo music generator."""

from __future__ import annotations

import math
import random
import wave
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from void_squadron.audio.sequencer import SCALES, build_music_sequence

SAMPLE_RATE = 44_100
PEAK_LIMIT = 0.92

FloatArray = NDArray[np.float32]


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
    if out.ndim == 2:
        out = out - np.mean(out, axis=0, keepdims=True)
    else:
        out = out - float(np.mean(out))
    out = np.tanh(out * 1.12).astype(np.float32)
    mx = float(np.max(np.abs(out)))
    if mx > 1e-6:
        out = out * (peak / mx)
    return out.astype(np.float32)


def write_wav_pcm16(path: Path, samples: FloatArray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    clean = np.clip(_normalize(samples), -0.98, 0.98)
    pcm = (clean * 32767.0).astype("<i2")
    channels = 2 if clean.ndim == 2 and clean.shape[1] == 2 else 1
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(channels)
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
    freq = np.geomspace(max(20.0, f0), max(20.0, f1), n, dtype=np.float32)
    phase = np.cumsum(math.tau * freq / SAMPLE_RATE, dtype=np.float64).astype(np.float32)
    return _osc_wave(phase, kind) * _adsr(n, 0.004, 0.02, 0.6, 0.03)


def _add_stereo(
    buf: FloatArray, start: int, mono: FloatArray, gain: float, pan: float = 0.0
) -> None:
    """Mix a mono voice into stereo buffer with equal-power panning."""
    end = min(buf.shape[0], start + mono.shape[0])
    count = end - start
    if count <= 0:
        return
    p = max(-1.0, min(1.0, pan))
    l_gain = gain * math.sqrt(0.5 * (1.0 - p))
    r_gain = gain * math.sqrt(0.5 * (1.0 + p))
    seg = mono[:count]
    buf[start:end, 0] += seg * l_gain
    buf[start:end, 1] += seg * r_gain


def generate_sfx(name: str, rng: random.Random) -> FloatArray:
    """Synthesize deterministic SFX with bounded jitter variations."""
    jitter = rng.uniform(0.92, 1.08)
    if name == "laser":
        return _normalize(_sweep(0.11, 980.0 * jitter, 240.0 * jitter, "pulse") * 0.75)
    if name == "enemy_shot":
        return _normalize(_sweep(0.13, 420.0 * jitter, 145.0 * jitter, "saw") * 0.65)
    if name == "explosion":
        n = int(0.36 * SAMPLE_RATE)
        noise = np.random.default_rng(rng.getrandbits(64)).uniform(-1.0, 1.0, n).astype(np.float32)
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
    if name == "extra_life":
        # Bright retro 1-UP major-9th arpeggio chime with shimmering octave tail
        chime_notes = (
            (523.25, 0.075),
            (659.25, 0.075),
            (783.99, 0.075),
            (1046.50, 0.085),
            (1318.51, 0.095),
            (1567.98, 0.22),
        )
        segments: list[FloatArray] = []
        for freq, dur in chime_notes:
            n = int(dur * SAMPLE_RATE)
            t = np.linspace(0.0, dur, n, dtype=np.float32)
            body = np.sin(math.tau * freq * t) * 0.72 + np.sin(math.tau * freq * 2.0 * t) * 0.28
            segments.append(body * _adsr(n, 0.004, 0.025, 0.65, min(0.09, dur * 0.45)))
        return _normalize(np.concatenate(segments))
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
    root_midi: int | None = None,
) -> FloatArray:
    """Synthesize a seamless stereo 8-bar 1980s space-synth loop with Juno pads, bass, arp, lead, and drums."""
    seq = build_music_sequence(
        rng,
        bpm=bpm,
        scale_name=scale_name if scale_name in SCALES else "minor",
        intensity=intensity,
        bars=bars,
        root_midi=root_midi,
    )
    beat_sec = 60.0 / seq.bpm
    step_sec = beat_sec / 4.0  # 16th-note resolution
    total_steps = seq.bars * 16
    total_samples = int(total_steps * step_sec * SAMPLE_RATE)
    tail_pad = int(0.45 * SAMPLE_RATE)
    mix = np.zeros((total_samples + tail_pad, 2), dtype=np.float32)

    np_rng = np.random.default_rng(rng.getrandbits(64))

    # 1. Juno-style stereo chorus chord pads (1 per bar)
    bar_sec = beat_sec * 4.0
    pad_len = int((bar_sec + 0.18) * SAMPLE_RATE)
    tp = np.linspace(0.0, pad_len / SAMPLE_RATE, pad_len, dtype=np.float32)
    pad_env = _adsr(pad_len, 0.12, 0.25, 0.62, 0.28)
    pad_gain = 0.20 if intensity == "calm" else 0.12
    for bar, chord in enumerate(seq.chords):
        bar_start = int(bar * 16 * step_sec * SAMPLE_RATE)
        left_pad = np.zeros(pad_len, dtype=np.float32)
        right_pad = np.zeros(pad_len, dtype=np.float32)
        for v_idx, midi in enumerate(chord):
            f = _midi_to_hz(midi)
            detune = 1.0032 if (v_idx % 2 == 0) else 0.9968
            warm = 0.72 * np.sin(math.tau * f * tp) + 0.28 * _osc_wave(math.tau * f * detune * tp, "triangle")
            shimmer = 0.18 * np.sin(math.tau * (f * 2.0) * tp)
            voice = (warm + shimmer) * (0.28 if v_idx < 3 else 0.16)
            if v_idx % 2 == 0:
                left_pad += voice
                right_pad += voice * 0.78
            else:
                left_pad += voice * 0.78
                right_pad += voice
        left_pad *= pad_env * pad_gain
        right_pad *= pad_env * pad_gain
        end = min(mix.shape[0], bar_start + pad_len)
        cnt = end - bar_start
        mix[bar_start:end, 0] += left_pad[:cnt]
        mix[bar_start:end, 1] += right_pad[:cnt]

    # Pre-synthesize shared drum transients for fast, punchy rhythm
    kick_len = int(0.14 * SAMPLE_RATE)
    kick_wave = _sweep(0.14, 145.0, 42.0, "sine") * np.exp(-np.linspace(0.0, 4.5, kick_len, dtype=np.float32))

    snare_len = int(0.17 * SAMPLE_RATE)
    snare_noise = np_rng.uniform(-1.0, 1.0, snare_len).astype(np.float32)
    snare_noise = np.convolve(snare_noise, np.array([0.35, 0.35, 0.3], dtype=np.float32), mode="same")
    snare_body = _sweep(0.17, 210.0, 120.0, "triangle") * 0.55
    snare_env = np.exp(-np.linspace(0.0, 6.2, snare_len, dtype=np.float32))
    snare_wave = (snare_noise * 0.75 + snare_body) * snare_env

    closed_hat_len = int(0.045 * SAMPLE_RATE)
    open_hat_len = int(0.14 * SAMPLE_RATE)

    # 2. Step-driven bass ostinato, stereo space arpeggios, melodic lead, and drums
    bass_len = int(step_sec * 1.45 * SAMPLE_RATE)
    tb = np.linspace(0.0, bass_len / SAMPLE_RATE, bass_len, dtype=np.float32)
    bass_env = _adsr(bass_len, 0.003, 0.05, 0.42, 0.06)
    bass_harm_decay = np.exp(-np.linspace(0.0, 4.8, bass_len, dtype=np.float32))

    arp_len = int(step_sec * 1.9 * SAMPLE_RATE)
    ta = np.linspace(0.0, arp_len / SAMPLE_RATE, arp_len, dtype=np.float32)
    arp_env = _adsr(arp_len, 0.004, 0.05, 0.28, 0.11)

    lead_len = int(step_sec * 3.8 * SAMPLE_RATE)
    tl = np.linspace(0.0, lead_len / SAMPLE_RATE, lead_len, dtype=np.float32)
    lead_env = _adsr(lead_len, 0.015, 0.08, 0.58, 0.18)
    vibrato = 1.0 + 0.0035 * np.sin(math.tau * 5.5 * tl)

    for step in range(total_steps):
        start = int(step * step_sec * SAMPLE_RATE)

        # Bass voice (warm filtered saw + sub fundamental)
        b_midi, b_accent = seq.bass_notes[step]
        if b_midi is not None:
            fb = _midi_to_hz(b_midi)
            sub = np.sin(math.tau * fb * tb)
            buzz = _osc_wave(math.tau * fb * tb, "saw") * (0.28 + 0.55 * bass_harm_decay)
            b_wave = (sub * 0.65 + buzz * 0.48) * bass_env
            _add_stereo(mix, start, b_wave, gain=0.25 * b_accent, pan=0.0)

        # Stereo ping-pong space bell / pulse arpeggio
        a_midi, a_pan = seq.arp_notes[step]
        if a_midi is not None:
            fa = _midi_to_hz(a_midi)
            if intensity == "calm":
                fm_mod = np.sin(math.tau * (fa * 2.0) * ta) * 1.4 * np.exp(-ta * 14.0)
                a_wave = np.sin(math.tau * fa * ta + fm_mod) * arp_env
                _add_stereo(mix, start, a_wave, gain=0.14, pan=a_pan)
            else:
                pulse_a = _osc_wave(math.tau * fa * ta, "pulse")
                tri_a = np.sin(math.tau * (fa * 2.0) * ta) * 0.32
                a_wave = (pulse_a * 0.72 + tri_a) * arp_env
                _add_stereo(mix, start, a_wave, gain=0.16, pan=a_pan)

        # Section B melodic lead phrase
        l_midi, l_vel = seq.lead_notes[step]
        if l_midi is not None:
            fl = _midi_to_hz(l_midi)
            phase_main = np.cumsum(math.tau * (fl * vibrato) / SAMPLE_RATE, dtype=np.float64).astype(np.float32)
            phase_det = np.cumsum(math.tau * (fl * 1.004 * vibrato) / SAMPLE_RATE, dtype=np.float64).astype(np.float32)
            l_wave = (0.55 * _osc_wave(phase_main, "pulse") + 0.45 * _osc_wave(phase_det, "saw")) * lead_env
            _add_stereo(mix, start, l_wave, gain=0.14 * l_vel, pan=-0.12 if (step // 4) % 2 == 0 else 0.12)

        # Percussion hits
        d = seq.drums[step]
        if d.kick > 0.0:
            _add_stereo(mix, start, kick_wave, gain=0.34 * d.kick, pan=0.0)
        if d.snare > 0.0:
            _add_stereo(mix, start, snare_wave, gain=0.22 * d.snare, pan=0.04)
        if d.hat > 0.0:
            hlen = open_hat_len if d.open_hat else closed_hat_len
            raw_hat = np_rng.uniform(-1.0, 1.0, hlen).astype(np.float32)
            # 1-pole high-pass difference accentuates crisp metallic cymbal sheen
            hp_hat = np.diff(raw_hat, prepend=0.0)
            h_env = np.exp(-np.linspace(0.0, 3.8 if d.open_hat else 8.5, hlen, dtype=np.float32))
            _add_stereo(mix, start, hp_hat * h_env, gain=0.12 * d.hat, pan=-0.22)

    # Circularly overlap-add decaying tail past bar 8 back onto bar 1 for an inaudible loop seam
    loop = mix[:total_samples].copy()
    overlap = min(tail_pad, total_samples)
    loop[:overlap] += mix[total_samples : total_samples + overlap]

    # Tiny 64-sample safety de-click at boundaries after circular mix
    edge = min(64, total_samples // 32)
    loop[:edge] *= np.linspace(0.0, 1.0, edge, dtype=np.float32)[:, None]
    loop[-edge:] *= np.linspace(1.0, 0.0, edge, dtype=np.float32)[:, None]
    return _normalize(loop, peak=0.86)
