"""Integration test ensuring atomic persistence round-trip and safe corruption recovery."""

from __future__ import annotations

from pathlib import Path

from void_squadron.persistence.store import (
    GameSettings,
    HighScoreBoard,
    HighScoreEntry,
    load_high_scores,
    load_settings,
    save_high_scores,
    save_settings,
)


def test_atomic_settings_and_scores_roundtrip(tmp_path: Path) -> None:
    s = GameSettings(autofire=False, crt_scanlines=True, screen_shake=False, master_volume=0.5)
    save_settings(s, tmp_path)
    loaded = load_settings(tmp_path)
    assert loaded.autofire is False
    assert loaded.screen_shake is False
    assert loaded.master_volume == 0.5

    board = HighScoreBoard()
    board.record(HighScoreEntry("VSP", 42000, 3, 1987, "arcade"))
    save_high_scores(board, tmp_path)
    restored = load_high_scores(tmp_path)
    assert len(restored.entries) == 1
    assert restored.entries[0].score == 42000


def test_corrupted_save_falls_back_safely(tmp_path: Path) -> None:
    (tmp_path / "settings.json").write_text("{not valid json", encoding="utf-8")
    (tmp_path / "high_scores.json").write_text("corrupt", encoding="utf-8")
    assert load_settings(tmp_path).autofire is True
    assert load_high_scores(tmp_path).entries == []
