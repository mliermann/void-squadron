"""Helpers for discovering, sorting, and formatting optional external OGG music tracks."""

from __future__ import annotations

import re
from collections.abc import Sequence
from pathlib import Path

_NATURAL_SPLIT_RE = re.compile(r"(\d+)")
_BITRATE_SUFFIX_RE = re.compile(r"_\d+k$", re.IGNORECASE)


def _natural_sort_key(path: Path) -> list[int | str]:
    parts = _NATURAL_SPLIT_RE.split(path.name.lower())
    return [int(part) if part.isdigit() else part for part in parts]


def default_external_audio_dirs() -> list[Path]:
    """Return default candidate directories containing optional OGG game music."""
    repo_root = Path(__file__).resolve().parents[3]
    dirs = [repo_root / "public" / "assets" / "audio", Path.cwd() / "public" / "assets" / "audio"]
    unique: list[Path] = []
    seen: set[Path] = set()
    for candidate in dirs:
        try:
            resolved = candidate.resolve()
        except OSError:
            resolved = candidate
        if resolved not in seen:
            seen.add(resolved)
            unique.append(candidate)
    return unique


def discover_ogg_tracks(directories: Sequence[Path] | None = None) -> list[Path]:
    """Discover and natural-sort unique ``*.ogg`` files across the provided directories."""
    search_dirs = list(directories) if directories is not None else default_external_audio_dirs()
    found: dict[Path, Path] = {}
    for directory in search_dirs:
        if not directory.is_dir():
            continue
        try:
            entries = sorted(directory.iterdir(), key=_natural_sort_key)
        except OSError:
            continue
        for entry in entries:
            if not entry.is_file() or entry.suffix.lower() != ".ogg":
                continue
            try:
                resolved = entry.resolve()
            except OSError:
                resolved = entry
            if resolved not in found:
                found[resolved] = entry
    return sorted(found.values(), key=_natural_sort_key)


def format_track_label(path: Path, max_len: int = 28) -> str:
    """Format an OGG filename into a compact HUD/toast label."""
    stem = _BITRATE_SUFFIX_RE.sub("", path.stem).strip()
    if len(stem) > max_len:
        return stem[: max_len - 1].rstrip() + "…"
    return stem


def next_track_index(current: int, total: int, step: int = 1) -> int:
    """Advance a track index with wrap-around, returning 0 for an empty playlist."""
    if total <= 0:
        return 0
    return (current + step) % total
