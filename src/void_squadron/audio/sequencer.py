"""Pure-Python 1980s space-synth musical sequencer and biome stem planner."""

from __future__ import annotations

import random
from dataclasses import dataclass

SCALES: dict[str, tuple[int, ...]] = {
    "minor": (0, 2, 3, 5, 7, 8, 10),
    "dorian": (0, 2, 3, 5, 7, 9, 10),
    "phrygian": (0, 1, 3, 5, 7, 8, 10),
}

PROGRESSIONS: dict[str, tuple[int, ...]] = {
    "minor": (0, 5, 3, 4, 0, 5, 6, 4),
    "dorian": (0, 3, 6, 4, 0, 5, 3, 4),
    "phrygian": (0, 1, 3, 1, 0, 1, 4, 1),
}

BIOME_ROOT_MIDI: dict[str, int] = {
    "cobalt_nebula": 45,       # A2
    "asteroid_belt": 43,       # G2
    "orbital_graveyard": 42,   # F#2
    "crimson_ion_storm": 48,   # C3
    "emerald_frontier": 50,    # D3
    "black_hole_outskirts": 41,  # F2
}

INTENSITY_ROOT_MIDI: dict[str, int] = {
    "calm": 45,
    "wave": 45,
    "mini_boss": 43,
    "boss": 40,
}


def scale_degree_to_midi(root_midi: int, scale: tuple[int, ...], degree: int) -> int:
    octave_shift, idx = divmod(degree, len(scale))
    return root_midi + octave_shift * 12 + scale[idx]


@dataclass(frozen=True, slots=True)
class MusicStemSpec:
    key: str
    filename: str
    intensity: str
    bpm: int
    scale_name: str
    root_midi: int


@dataclass(frozen=True, slots=True)
class DrumStep:
    kick: float = 0.0
    snare: float = 0.0
    hat: float = 0.0
    open_hat: bool = False


@dataclass(frozen=True, slots=True)
class MusicSequence:
    bpm: int
    scale_name: str
    intensity: str
    bars: int
    root_midi: int
    chords: tuple[tuple[int, int, int, int], ...]
    bass_notes: tuple[tuple[int | None, float], ...]
    arp_notes: tuple[tuple[int | None, float], ...]
    lead_notes: tuple[tuple[int | None, float], ...]
    drums: tuple[DrumStep, ...]


def build_music_sequence(
    rng: random.Random,
    bpm: int = 120,
    scale_name: str = "minor",
    intensity: str = "wave",
    bars: int = 8,
    root_midi: int | None = None,
) -> MusicSequence:
    """Compose a deterministic 8-bar (16th-note grid) space-synth arrangement."""
    scale = SCALES.get(scale_name, SCALES["minor"])
    progression = PROGRESSIONS.get(scale_name, PROGRESSIONS["minor"])
    base_root = root_midi if root_midi is not None else INTENSITY_ROOT_MIDI.get(intensity, 45)
    total_steps = bars * 16

    # Build 4-voice Juno chord voicings per bar (root, 3rd, 5th, octave)
    chords: list[tuple[int, int, int, int]] = []
    for bar in range(bars):
        deg = progression[bar % len(progression)]
        c_root = scale_degree_to_midi(base_root + 12, scale, deg)
        c_third = scale_degree_to_midi(base_root + 12, scale, deg + 2)
        c_fifth = scale_degree_to_midi(base_root + 12, scale, deg + 4)
        c_oct = c_root + 12
        chords.append((c_root, c_third, c_fifth, c_oct))

    # Craft a repeatable 2-bar arpeggio contour & 4-bar Section B lead hook
    arp_contour_a = [rng.choice((0, 2, 4, 2, 7, 4, 2, 5)) for _ in range(8)]
    arp_contour_b = [rng.choice((0, 4, 2, 6, 7, 5, 4, 2)) for _ in range(8)]
    lead_hook = [
        scale_degree_to_midi(base_root + 36, scale, progression[bar % len(progression)] + rng.choice((0, 2, 4, 7)))
        if idx % 2 == 0
        else None
        for bar in range(bars)
        for idx in range(4)
    ]

    bass_notes: list[tuple[int | None, float]] = []
    arp_notes: list[tuple[int | None, float]] = []
    lead_notes: list[tuple[int | None, float]] = []
    drums: list[DrumStep] = []

    for step in range(total_steps):
        bar = step // 16
        in_bar = step % 16
        deg = progression[bar % len(progression)]
        chord_root_low = scale_degree_to_midi(base_root, scale, deg)

        # Bass ostinato (16th grid)
        if intensity == "calm":
            if in_bar in (0, 6, 8, 12):
                note = chord_root_low + (12 if in_bar == 12 else 0)
                bass_notes.append((note, 0.72 if in_bar == 0 else 0.52))
            else:
                bass_notes.append((None, 0.0))
        elif intensity == "wave":
            if in_bar % 2 == 0:
                octave = 12 if (in_bar % 4 == 2) else 0
                accent = 1.0 if in_bar % 4 == 0 else 0.72
                bass_notes.append((chord_root_low + octave, accent))
            elif in_bar in (7, 15) and bar % 2 == 1:
                bass_notes.append((scale_degree_to_midi(base_root, scale, deg + 4), 0.65))
            else:
                bass_notes.append((None, 0.0))
        else:
            # mini_boss / boss: driving 16th-note pulse with octave leaps & fifth stabs
            if in_bar % 4 == 0:
                bass_notes.append((chord_root_low, 1.0))
            elif in_bar % 2 == 1:
                bass_notes.append((chord_root_low + (12 if in_bar % 4 == 3 else 0), 0.78))
            elif in_bar in (6, 14) and intensity == "boss":
                bass_notes.append((scale_degree_to_midi(base_root, scale, deg + 4), 0.85))
            else:
                bass_notes.append((chord_root_low + 12, 0.66))

        # Space arpeggio (16th / 8th grid)
        contour = arp_contour_a if bar % 2 == 0 else arp_contour_b
        arp_deg = deg + contour[(in_bar // 2) % len(contour)]
        if intensity == "calm":
            if in_bar in (0, 4, 8, 10, 12):
                pan = ((in_bar // 2) % 3 - 1) * 0.35
                arp_notes.append((scale_degree_to_midi(base_root + 24, scale, arp_deg), pan))
            else:
                arp_notes.append((None, 0.0))
        elif intensity == "wave":
            if in_bar % 2 == 0 or (bar % 2 == 1 and in_bar in (3, 11, 15)):
                pan = -0.32 if (step % 4) < 2 else 0.32
                arp_notes.append((scale_degree_to_midi(base_root + 24, scale, arp_deg), pan))
            else:
                arp_notes.append((None, 0.0))
        else:
            # High-intensity shimmering 16th-note synthwave arpeggio
            sub_shift = 7 if (in_bar % 2 == 1) else 0
            pan = -0.38 if (step % 2 == 0) else 0.38
            arp_notes.append((scale_degree_to_midi(base_root + 24, scale, arp_deg + sub_shift), pan))

        # Melodic Lead Phrase (prominent on bars 4..7 turnaround, subtle sparkle bars 0..3)
        if in_bar % 4 == 0:
            hook_idx = bar * 4 + (in_bar // 4)
            active_section_b = bar >= bars // 2
            if active_section_b or (intensity in ("mini_boss", "boss") and bar % 2 == 1):
                vel = 0.92 if active_section_b else 0.68
                lead_notes.append((lead_hook[hook_idx], vel))
            elif intensity == "calm" and in_bar == 8 and bar % 2 == 0:
                lead_notes.append((scale_degree_to_midi(base_root + 36, scale, deg + 4), 0.55))
            else:
                lead_notes.append((None, 0.0))
        else:
            lead_notes.append((None, 0.0))

        # 80s Drum Machine pattern
        if intensity == "calm":
            kick = 0.35 if in_bar == 0 else 0.0
            drums.append(DrumStep(kick=kick, snare=0.0, hat=0.14 if in_bar % 4 == 2 else 0.0, open_hat=False))
        elif intensity == "wave":
            kick = 0.92 if in_bar in (0, 8) or (bar % 2 == 1 and in_bar == 10) else 0.0
            snare = 0.85 if in_bar in (4, 12) else 0.0
            hat = 0.42 if in_bar % 2 == 1 else 0.24
            open_hat = in_bar == 14
            drums.append(DrumStep(kick=kick, snare=snare, hat=hat, open_hat=open_hat))
        elif intensity == "mini_boss":
            kick = 0.98 if in_bar in (0, 4, 8, 12) or (in_bar == 10) else 0.0
            snare = 0.92 if in_bar in (4, 12) or (bar == bars - 1 and in_bar == 15) else 0.0
            hat = 0.48 if in_bar % 2 == 1 else 0.28
            open_hat = in_bar in (6, 14)
            drums.append(DrumStep(kick=kick, snare=snare, hat=hat, open_hat=open_hat))
        else:  # boss
            kick = 1.0 if in_bar % 4 == 0 or (in_bar in (6, 14) and bar % 2 == 1) else 0.0
            snare = 0.96 if in_bar in (4, 12) or (bar == bars - 1 and in_bar >= 14) else 0.0
            hat = 0.52 if in_bar % 2 == 1 else 0.34
            open_hat = in_bar in (2, 6, 10, 14)
            drums.append(DrumStep(kick=kick, snare=snare, hat=hat, open_hat=open_hat))

    return MusicSequence(
        bpm=bpm,
        scale_name=scale_name,
        intensity=intensity,
        bars=bars,
        root_midi=base_root,
        chords=tuple(chords),
        bass_notes=tuple(bass_notes),
        arp_notes=tuple(arp_notes),
        lead_notes=tuple(lead_notes),
        drums=tuple(drums),
    )


def default_music_stem_specs(biomes: list[dict[str, object]] | None = None) -> list[MusicStemSpec]:
    """Return global intensity stems plus biome-keyed wave stems."""
    specs = [
        MusicStemSpec("calm", "music_calm.wav", "calm", 104, "minor", 45),
        MusicStemSpec("wave", "music_wave.wav", "wave", 122, "dorian", 45),
        MusicStemSpec("mini_boss", "music_mini_boss.wav", "mini_boss", 132, "phrygian", 43),
        MusicStemSpec("boss", "music_boss.wav", "boss", 140, "phrygian", 40),
    ]
    if biomes:
        for row in biomes:
            bid = str(row.get("id", "")).strip()
            if not bid:
                continue
            bpm = int(row.get("bpm", 122))
            scale = str(row.get("scale", "dorian"))
            root_midi = BIOME_ROOT_MIDI.get(bid, 45)
            specs.append(
                MusicStemSpec(
                    key=f"wave:{bid}",
                    filename=f"music_wave_{bid}.wav",
                    intensity="wave",
                    bpm=bpm,
                    scale_name=scale,
                    root_midi=root_midi,
                )
            )
    return specs
