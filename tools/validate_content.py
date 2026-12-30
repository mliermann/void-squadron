"""Validate declarative content definitions and asset manifest file integrity."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))

from void_squadron.core.loader import load_content  # noqa: E402


def main() -> int:
    bundle = load_content()
    print(
        f"Content valid: hash={bundle.content_hash} "
        f"pickups={len(bundle.pickups)} enemies={len(bundle.enemies)} "
        f"formations={len(bundle.formations)} biomes={len(bundle.biomes)}"
    )
    manifest_path = SRC / "void_squadron" / "content" / "asset_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assets_root = SRC / "void_squadron" / "assets"
    missing: list[str] = []
    for entry in manifest["assets"]:
        rp = entry.get("runtimePath")
        if rp and not (assets_root / rp).exists():
            missing.append(rp)
    if missing:
        print(f"ERROR: Missing {len(missing)} runtime sprites: {missing[:5]}", file=sys.stderr)
        return 1
    print(
        f"Asset manifest valid: source={manifest['totalSourcePngs']} "
        f"runtime={manifest['runtimePngs']} previews={manifest['previewPngs']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
