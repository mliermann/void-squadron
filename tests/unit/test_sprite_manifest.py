"""Headless validation for sprite_manifest.py paths, PNG dimensions, and resolvers."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from void_squadron.rendering.sprite_manifest import (
    ENEMY_DESTRUCTION_SPECS,
    ENEMY_ENGINE_SPECS,
    ENEMY_PROJECTILE_SPECS,
    ENEMY_SHIELD_SPECS,
    FACTIONS,
    PICKUP_FRAME_COUNT,
    PICKUP_FRAME_SIZE,
    PLAYER_ENGINE_BASE_PATHS,
    PLAYER_HULL_PATHS,
    all_manifest_specs,
    projectile_draw_angle_deg,
    read_png_dimensions,
    resolve_enemy_destruction,
    resolve_enemy_engine,
    resolve_enemy_shield,
    resolve_player_hull_key,
    resolve_projectile_sprite_key,
)

ASSETS_ROOT = Path(__file__).resolve().parents[2] / "src" / "void_squadron" / "assets"
CONTENT_ROOT = Path(__file__).resolve().parents[2] / "src" / "void_squadron" / "content"


class TestSpriteManifest(unittest.TestCase):
    def test_all_strip_specs_exist_and_match_png_dimensions(self) -> None:
        for spec in all_manifest_specs():
            path = ASSETS_ROOT / spec.rel_path
            self.assertTrue(path.exists(), f"Missing sprite sheet: {spec.rel_path}")
            width, height = read_png_dimensions(path)
            self.assertEqual(
                width,
                spec.frame_w * spec.frame_count,
                f"Width mismatch for {spec.rel_path}",
            )
            self.assertEqual(height, spec.frame_h, f"Height mismatch for {spec.rel_path}")

    def test_single_frame_player_assets_and_nautolan_frigate_shield(self) -> None:
        for rel in (*PLAYER_HULL_PATHS.values(), *PLAYER_ENGINE_BASE_PATHS.values()):
            path = ASSETS_ROOT / rel
            self.assertTrue(path.exists(), f"Missing player asset: {rel}")
            self.assertEqual(read_png_dimensions(path), (48, 48), rel)

        nautolan_frigate = ENEMY_SHIELD_SPECS[("frigate", "nautolan")]
        self.assertEqual((nautolan_frigate.frame_w, nautolan_frigate.frame_h), (63, 63))
        self.assertEqual(nautolan_frigate.frame_count, 36)
        self.assertEqual(read_png_dimensions(ASSETS_ROOT / nautolan_frigate.rel_path), (2268, 63))

    def test_counts_and_enemy_archetype_resolution(self) -> None:
        self.assertEqual(len(ENEMY_ENGINE_SPECS), 24)
        self.assertEqual(len(ENEMY_DESTRUCTION_SPECS), 24)
        self.assertEqual(len(ENEMY_SHIELD_SPECS), 21)
        self.assertEqual(len(ENEMY_PROJECTILE_SPECS), 15)

        enemies_data = json.loads((CONTENT_ROOT / "enemies.json").read_text(encoding="utf-8"))
        for entry in enemies_data["archetypes"]:
            aid = entry["id"]
            for faction in FACTIONS:
                self.assertIsNotNone(resolve_enemy_engine(aid, faction), f"{aid}:{faction}")
                self.assertIsNotNone(resolve_enemy_destruction(aid, faction), f"{aid}:{faction}")
                shield = resolve_enemy_shield(aid, faction)
                if aid == "shield_carrier":
                    self.assertIsNone(shield)
                else:
                    self.assertIsNotNone(shield, f"shield {aid}:{faction}")

    def test_pickup_strips_match_15_frames(self) -> None:
        pickups_dir = ASSETS_ROOT / "sprites" / "pickups"
        pngs = sorted(pickups_dir.glob("*.png"))
        self.assertEqual(len(pngs), 12)
        expected_w = PICKUP_FRAME_SIZE[0] * PICKUP_FRAME_COUNT
        expected_h = PICKUP_FRAME_SIZE[1]
        for p in pngs:
            self.assertEqual(read_png_dimensions(p), (expected_w, expected_h), p.name)

    def test_hull_and_projectile_resolvers(self) -> None:
        self.assertEqual(resolve_player_hull_key(4), "full_health")
        self.assertEqual(resolve_player_hull_key(3), "full_health")
        self.assertEqual(resolve_player_hull_key(2), "slight_damage")
        self.assertEqual(resolve_player_hull_key(1), "damaged")
        self.assertEqual(resolve_player_hull_key(0), "very_damaged")

        self.assertEqual(
            resolve_projectile_sprite_key("missile", True), "player:rocket"
        )
        self.assertEqual(
            resolve_projectile_sprite_key("beam", True), "player:zapper"
        )
        self.assertEqual(
            resolve_projectile_sprite_key("laser", True, primary_tier=4), "player:big_space_gun"
        )
        self.assertEqual(
            resolve_projectile_sprite_key("torpedo", False, source_faction="nairan"),
            "enemy:nairan:torpedo",
        )
        self.assertEqual(
            resolve_projectile_sprite_key("mine", False, source_faction="klaed"),
            "enemy:nautolan:bomb",
        )
        self.assertEqual(
            resolve_projectile_sprite_key(
                "plasma", False, source_faction="nautolan", source_archetype="stage_boss"
            ),
            "enemy:nautolan:wave",
        )
        # Tiny bullet-hell shots stay vector in hybrid mode
        self.assertIsNone(resolve_projectile_sprite_key("orb", False, source_faction="klaed"))
        self.assertIsNone(resolve_projectile_sprite_key("dart", False, source_faction="nairan"))

        self.assertAlmostEqual(projectile_draw_angle_deg(0.0, 1.0), 0.0)
        self.assertAlmostEqual(projectile_draw_angle_deg(1.0, 0.0), 90.0)
        self.assertAlmostEqual(projectile_draw_angle_deg(0.0, -1.0), 180.0)
        self.assertAlmostEqual(projectile_draw_angle_deg(-1.0, 0.0), -90.0)


if __name__ == "__main__":
    unittest.main()
