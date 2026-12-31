"""Atomic, versioned persistence for settings, high scores, and replay metadata."""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path

from platformdirs import user_data_dir

APP_NAME = "void-squadron"
SAVE_VERSION = 1


def default_data_dir() -> Path:
    path = Path(user_data_dir(APP_NAME, appauthor=False))
    path.mkdir(parents=True, exist_ok=True)
    return path


def _atomic_write_json(path: Path, data: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        backup = path.with_suffix(path.suffix + ".bak")
        backup.write_bytes(path.read_bytes())
    fd, tmp_name = tempfile.mkstemp(prefix=".vs_tmp_", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fp:
            json.dump(data, fp, indent=2, sort_keys=True)
            fp.flush()
            os.fsync(fp.fileno())
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)


@dataclass(slots=True)
class GameSettings:
    version: int = SAVE_VERSION
    difficulty: str = "arcade"
    autofire: bool = True
    crt_scanlines: bool = True
    screen_shake: bool = True
    reduced_flashes: bool = False
    high_contrast_bullets: bool = False
    pause_on_focus_loss: bool = True
    master_volume: float = 0.75
    music_volume: float = 0.55
    sfx_volume: float = 0.80
    muted: bool = False
    use_external_music: bool = False


@dataclass(slots=True)
class HighScoreEntry:
    initials: str
    score: int
    stage: int
    seed: int
    difficulty: str


@dataclass(slots=True)
class HighScoreBoard:
    version: int = SAVE_VERSION
    entries: list[HighScoreEntry] = field(default_factory=list)

    def record(self, entry: HighScoreEntry, limit: int = 30) -> None:
        self.entries.append(entry)
        self.entries.sort(key=lambda e: e.score, reverse=True)
        self.entries = self.entries[:limit]

    def top_for_difficulty(self, difficulty: str | None = None, limit: int = 10) -> list[HighScoreEntry]:
        if not difficulty:
            return self.entries[:limit]
        filtered = [e for e in self.entries if e.difficulty == difficulty]
        return filtered[:limit]


@dataclass(frozen=True, slots=True)
class ReplayMetadata:
    version: int
    content_hash: str
    seed: int
    difficulty: str
    ticks: int
    score: int


def save_settings(settings: GameSettings, data_dir: Path | None = None) -> Path:
    path = (data_dir or default_data_dir()) / "settings.json"
    _atomic_write_json(path, asdict(settings))
    return path


def load_settings(data_dir: Path | None = None) -> GameSettings:
    path = (data_dir or default_data_dir()) / "settings.json"
    if not path.exists():
        return GameSettings()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            return GameSettings()
        return GameSettings(
            version=SAVE_VERSION,
            difficulty=str(raw.get("difficulty", "arcade")),
            autofire=bool(raw.get("autofire", True)),
            crt_scanlines=bool(raw.get("crt_scanlines", True)),
            screen_shake=bool(raw.get("screen_shake", True)),
            reduced_flashes=bool(raw.get("reduced_flashes", False)),
            high_contrast_bullets=bool(raw.get("high_contrast_bullets", False)),
            pause_on_focus_loss=bool(raw.get("pause_on_focus_loss", True)),
            master_volume=max(0.0, min(1.0, float(raw.get("master_volume", 0.75)))),
            music_volume=max(0.0, min(1.0, float(raw.get("music_volume", 0.55)))),
            sfx_volume=max(0.0, min(1.0, float(raw.get("sfx_volume", 0.80)))),
            muted=bool(raw.get("muted", False)),
            use_external_music=bool(raw.get("use_external_music", False)),
        )
    except (OSError, ValueError, TypeError):
        return GameSettings()


def save_high_scores(board: HighScoreBoard, data_dir: Path | None = None) -> Path:
    path = (data_dir or default_data_dir()) / "high_scores.json"
    _atomic_write_json(
        path,
        {
            "version": SAVE_VERSION,
            "entries": [asdict(e) for e in board.entries],
        },
    )
    return path


def load_high_scores(data_dir: Path | None = None) -> HighScoreBoard:
    path = (data_dir or default_data_dir()) / "high_scores.json"
    if not path.exists():
        return HighScoreBoard()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        entries = [
            HighScoreEntry(
                initials=str(row.get("initials", "ACE"))[:3].upper(),
                score=max(0, int(row.get("score", 0))),
                stage=max(1, int(row.get("stage", 1))),
                seed=int(row.get("seed", 0)),
                difficulty=str(row.get("difficulty", "arcade")),
            )
            for row in raw.get("entries", [])
        ]
        board = HighScoreBoard(version=SAVE_VERSION, entries=entries)
        board.entries.sort(key=lambda e: e.score, reverse=True)
        board.entries = board.entries[:30]
        return board
    except (OSError, ValueError, TypeError):
        return HighScoreBoard()
