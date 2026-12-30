"""Batch convert WAV audio files to OGG format with variable bitrate quality using ffmpeg."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


def convert_wav_to_ogg(wav_path: Path, ogg_path: Path, quality: str = "6") -> bool:
    """Convert a single WAV file to OGG using ffmpeg."""
    try:
        cmd = ["ffmpeg", "-y", "-i", str(wav_path)]
        if quality.endswith("k") or (quality.isdigit() and int(quality) > 10):
            bitrate = quality if quality.endswith("k") else f"{quality}k"
            cmd.extend(["-b:a", bitrate])
        else:
            cmd.extend(["-q:a", quality])
        cmd.append(str(ogg_path))

        subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=True)
        return True
    except (subprocess.SubprocessError, FileNotFoundError) as e:
        print(f"ERROR: Failed to convert {wav_path.name}: {e}", file=sys.stderr)
        return False


DEFAULT_QUALITY = "6"


def convert_directories(
    directories: list[str | Path], quality: str = DEFAULT_QUALITY, recursive: bool = True
) -> int:
    """Convert all WAV files in one or more directories to OGG."""
    success_count = 0
    fail_count = 0

    for d in directories:
        d_path = Path(d)
        if not d_path.exists() or not d_path.is_dir():
            print(f"WARNING: Directory not found or invalid: {d_path}", file=sys.stderr)
            continue

        pattern = "**/*.wav" if recursive else "*.wav"
        wav_files = list(d_path.glob(pattern))
        wav_files.extend(list(d_path.glob(pattern.replace(".wav", ".WAV"))))
        wav_files = sorted(list(set(wav_files)))

        if not wav_files:
            print(f"No WAV files found in {d_path}")
            continue

        print(f"Converting {len(wav_files)} WAV files in {d_path} (quality: {quality})...")
        for wav_file in wav_files:
            if quality != DEFAULT_QUALITY:
                ogg_file = wav_file.with_name(f"{wav_file.stem}_{quality}.ogg")
            else:
                ogg_file = wav_file.with_suffix(".ogg")
            print(f"  {wav_file.name} -> {ogg_file.name}")
            if convert_wav_to_ogg(wav_file, ogg_file, quality=quality):
                success_count += 1
            else:
                fail_count += 1

    print(f"Conversion complete: {success_count} succeeded, {fail_count} failed.")
    return 1 if fail_count > 0 else 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Batch convert WAV audio files to OGG format using ffmpeg."
    )
    parser.add_argument(
        "directories",
        nargs="+",
        help="One or more directories containing WAV audio files.",
    )
    parser.add_argument(
        "-q",
        "--quality",
        default="6",
        help="Variable bitrate quality (0-10 for VBR quality or bitrate like 192k, default: 6 ~192 kbps).",
    )
    parser.add_argument(
        "-r",
        "--no-recursive",
        action="store_true",
        help="Disable recursive search in subdirectories.",
    )

    args = parser.parse_args()
    return convert_directories(args.directories, quality=args.quality, recursive=not args.no_recursive)


if __name__ == "__main__":
    raise SystemExit(main())
