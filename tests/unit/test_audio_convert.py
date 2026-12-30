"""Unit tests for audio_convert.py batch converter tool."""

from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import audio_convert


def test_audio_convert_missing_directory(capsys: object) -> None:
    res = audio_convert.convert_directories(["/nonexistent_audio_dir_xyz"])
    assert res == 0


def test_audio_convert_empty_directory(tmp_path: Path) -> None:
    res = audio_convert.convert_directories([tmp_path])
    assert res == 0


@patch("audio_convert.subprocess.run")
def test_audio_convert_success(mock_run: object, tmp_path: Path) -> None:
    wav1 = tmp_path / "test1.wav"
    wav1.write_bytes(b"RIFF....WAVEfmt ....data....")
    wav2 = tmp_path / "test2.WAV"
    wav2.write_bytes(b"RIFF....WAVEfmt ....data....")

    res = audio_convert.convert_directories([tmp_path], quality="6")
    assert res == 0
    assert mock_run.call_count == 2


@patch("audio_convert.subprocess.run")
def test_audio_convert_non_default_bitrate_naming(mock_run: object, tmp_path: Path) -> None:
    wav1 = tmp_path / "ambient.wav"
    wav1.write_bytes(b"RIFF....WAVEfmt ....data....")

    # Non-default quality should include bitrate/quality in ogg filename
    res = audio_convert.convert_directories([tmp_path], quality="128k")
    assert res == 0
    assert mock_run.call_count == 1
    called_args = mock_run.call_args[0][0]
    assert "ambient_128k.ogg" in called_args


@patch("audio_convert.subprocess.run", side_effect=Exception("ffmpeg error"))
def test_audio_convert_failure(mock_run: object, tmp_path: Path) -> None:
    wav1 = tmp_path / "fail.wav"
    wav1.write_bytes(b"RIFF....WAVEfmt ....data....")

    res = audio_convert.convert_directories([tmp_path], quality="192k")
    assert res == 1
