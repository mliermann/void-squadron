"""Atomic, versioned persistence for settings, high scores, and replay metadata."""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path

from platformdirs import user_data_dir

APP_NAME = "void-squadron"
SAVE_VERSION = 2
DEFAULT_MASTER_VOLUME = 0.75
DEFAULT_MUSIC_VOLUME = 0.61  # ~10% louder than the original 0.55 default
DEFAULT_SFX_VOLUME = 0.80


def default_data_dir() -> Path:
    override = os.environ.get("VOID_SQUADRON_DATA_DIR", "").strip()
    path = Path(override).expanduser() if override else Path(user_data_dir(APP_NAME, appauthor=False))
    path.mkdir(parents=True, exist_ok=True)
    return path


def settings_file_path(data_dir: Path | None = None) -> Path:
    """Return the plain-file JSON path used to store UI and audio settings."""
    return (data_dir or default_data_dir()) / "settings.json"


def high_scores_file_path(data_dir: Path | None = None) -> Path:
    """Return the plain-file JSON path used to store historic high scores."""
    return (data_dir or default_data_dir()) / "high_scores.json"


def _atomic_write_json(path: Path, data: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        backup = path.with_suffix(path.suffix + ".bak")
        backup.write_bytes(path.read_bytes())
    fd, tmp_name = tempfile.mkstemp(prefix=".vs_tmp_", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fp:
            json.dump(data, fp, indent=2, sort_keys=True)
            fp.write("\n")
            fp.flush()
            os.fsync(fp.fileno())
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)


def _read_json_with_backup(path: Path) -> dict[str, object] | None:
    for candidate in (path, path.with_suffix(path.suffix + ".bak")):
        if not candidate.exists():
            continue
        try:
            raw = json.loads(candidate.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                return raw
        except (OSError, ValueError, TypeError):
            continue
    return None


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
    master_volume: float = DEFAULT_MASTER_VOLUME
    music_volume: float = DEFAULT_MUSIC_VOLUME
    sfx_volume: float = DEFAULT_SFX_VOLUME
    muted: bool = False
    use_external_music: bool = False


def reset_audio_defaults(settings: GameSettings) -> GameSettings:
    """Restore default master, BGM, and FX audio levels in place and return settings."""
    settings.master_volume = DEFAULT_MASTER_VOLUME
    settings.music_volume = DEFAULT_MUSIC_VOLUME
    settings.sfx_volume = DEFAULT_SFX_VOLUME
    settings.muted = False
    return settings


@dataclass(slots=True)
class HighScoreEntry:
    initials: str
    score: int
    stage: int
    seed: int
    difficulty: str
    recorded_at: str = ""


@dataclass(slots=True)
class HighScoreBoard:
    version: int = SAVE_VERSION
    entries: list[HighScoreEntry] = field(default_factory=list)

    def record(self, entry: HighScoreEntry, limit: int = 30) -> None:
        self.entries.append(entry)
        self.entries.sort(key=lambda e: e.score, reverse=True)
        self.entries = self.entries[:limit]

    def top_for_difficulty(
        self, difficulty: str | None = None, limit: int = 10
    ) -> list[HighScoreEntry]:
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
    settings.version = SAVE_VERSION
    path = settings_file_path(data_dir)
    _atomic_write_json(path, asdict(settings))
    return path


def load_settings(data_dir: Path | None = None) -> GameSettings:
    path = settings_file_path(data_dir)
    raw = _read_json_with_backup(path)
    if raw is None:
        return GameSettings()
    try:
        raw_version = int(raw.get("version", 1))
        music_vol = float(raw.get("music_volume", DEFAULT_MUSIC_VOLUME))
        if raw_version < 2 and "music_volume" in raw:
            music_vol = min(1.0, round(music_vol * 1.10, 2))
        return GameSettings(
            version=SAVE_VERSION,
            difficulty=str(raw.get("difficulty", "arcade")),
            autofire=bool(raw.get("autofire", True)),
            crt_scanlines=bool(raw.get("crt_scanlines", True)),
            screen_shake=bool(raw.get("screen_shake", True)),
            reduced_flashes=bool(raw.get("reduced_flashes", False)),
            high_contrast_bullets=bool(raw.get("high_contrast_bullets", False)),
            pause_on_focus_loss=bool(raw.get("pause_on_focus_loss", True)),
            master_volume=max(0.0, min(1.0, float(raw.get("master_volume", DEFAULT_MASTER_VOLUME)))),
            music_volume=max(0.0, min(1.0, music_vol)),
            sfx_volume=max(0.0, min(1.0, float(raw.get("sfx_volume", DEFAULT_SFX_VOLUME)))),
            muted=bool(raw.get("muted", False)),
            use_external_music=bool(raw.get("use_external_music", False)),
        )
    except (ValueError, TypeError):
        return GameSettings()


def save_high_scores(board: HighScoreBoard, data_dir: Path | None = None) -> Path:
    board.version = SAVE_VERSION
    path = high_scores_file_path(data_dir)
    _atomic_write_json(
        path,
        {
            "version": SAVE_VERSION,
            "entries": [asdict(e) for e in board.entries],
        },
    )
    return path


def load_high_scores(data_dir: Path | None = None) -> HighScoreBoard:
    path = high_scores_file_path(data_dir)
    raw = _read_json_with_backup(path)
    if raw is None:
        return HighScoreBoard()
    try:
        rows = raw.get("entries", [])
        if not isinstance(rows, list):
            return HighScoreBoard()
        entries = [
            HighScoreEntry(
                initials=str(row.get("initials", "ACE"))[:3].upper(),
                score=max(0, int(row.get("score", 0))),
                stage=max(1, int(row.get("stage", 1))),
                seed=int(row.get("seed", 0)),
                difficulty=str(row.get("difficulty", "arcade")),
                recorded_at=str(row.get("recorded_at", "")),
            )
            for row in rows
            if isinstance(row, dict)
        ]
        board = HighScoreBoard(version=SAVE_VERSION, entries=entries)
        board.entries.sort(key=lambda e: e.score, reverse=True)
        board.entries = board.entries[:30]
        return board
    except (ValueError, TypeError):
        return HighScoreBoard()
