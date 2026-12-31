"""Unit tests for full stage-warp entity cleanup and the asset viewer model/overrides."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from void_squadron.core.state import (
    STAGE_CLEAR_DURATION,
    Difficulty,
    GamePhase,
    GameSimulation,
)
from void_squadron.entities import EnemyEntity, InputFrame, PickupEntity, ProjectileEntity
from void_squadron.rendering.sprite_manifest import (
    ENEMY_ENGINE_SPECS,
    ENEMY_WEAPON_SPECS,
    read_png_dimensions,
)
from void_squadron.tools.asset_viewer_model import (
    PROJECTILE_ROLES,
    RoleOverrideStore,
    build_viewer_catalog,
    default_enemy_base_path,
    derive_projectile_name,
    derive_projectile_role,
)

ASSETS_ROOT = Path(__file__).resolve().parents[2] / "src" / "void_squadron" / "assets"


class TestStageWarpCleanup(unittest.TestCase):
    def test_only_player_warps_to_new_stage(self) -> None:
        sim = GameSimulation(seed=1987, difficulty=Difficulty.ARCADE)
        sim.start_run()
        sim.player.x = 312.0
        sim.player.y = 148.0
        sim.player.lives = 2
        sim.player.primary_tier = 3

        sim.phase = GamePhase.STAGE_CLEAR
        sim.stage_clear_timer = STAGE_CLEAR_DURATION
        sim.enemies.append(
            EnemyEntity(
                entity_id=55,
                archetype_id="scout",
                faction="klaed",
                x=180.0,
                y=520.0,
                origin_x=180.0,
                hp=20,
                max_hp=20,
                radius=18.0,
                speed=100.0,
                score_value=150,
                movement="straight",
                fire_pattern="aimed_single",
                fire_cooldown=2.0,
            )
        )
        sim.projectiles.append(
            ProjectileEntity(
                x=220.0,
                y=360.0,
                prev_x=220.0,
                prev_y=360.0,
                vx=0.0,
                vy=-120.0,
                radius=4.0,
                damage=1,
                from_player=False,
            )
        )
        sim.pickups.append(PickupEntity(x=60.0, y=580.0, vy=-10.0, pickup_id="shield"))
        sim.screen_shake = 7.5
        sim.background.player_offset_x = 42.0
        old_bg_stream = sim.background._streams

        for _ in range(300):
            sim.step(InputFrame())
            if sim.stage_index == 2:
                break

        self.assertEqual(sim.stage_index, 2)
        self.assertEqual(sim.phase, GamePhase.PLAYING)
        self.assertEqual(sim.enemies, [])
        self.assertEqual(sim.projectiles, [])
        self.assertEqual(sim.pickups, [])
        self.assertEqual(sim.screen_shake, 0.0)
        self.assertEqual(sim.background.player_offset_x, 0.0)
        self.assertEqual(sim.background.scroll_y, 0.0)
        self.assertIsNot(sim.background._streams, old_bg_stream)
        self.assertEqual(sim.player.lives, 2)
        self.assertEqual(sim.player.primary_tier, 3)


class TestAssetViewerModel(unittest.TestCase):
    def test_catalog_counts_and_png_integrity(self) -> None:
        catalog = build_viewer_catalog()
        self.assertEqual(len(catalog["projectiles"]), 19)
        self.assertEqual(len(catalog["enemy_shields"]), 21)
        self.assertEqual(len(catalog["enemy_weapons"]), 18)
        self.assertEqual(len(ENEMY_WEAPON_SPECS), 18)

        for items in catalog.values():
            for item in items:
                path = ASSETS_ROOT / item.spec.rel_path
                self.assertTrue(path.exists(), item.spec.rel_path)
                w, h = read_png_dimensions(path)
                self.assertEqual(w, item.spec.frame_w * item.spec.frame_count, item.key)
                self.assertEqual(h, item.spec.frame_h, item.key)

        for ship_class, faction in ENEMY_ENGINE_SPECS:
            base = ASSETS_ROOT / default_enemy_base_path(ship_class, faction)
            self.assertTrue(base.exists(), f"Missing base hull: {base}")

    def test_derived_names_roles_and_overrides_persistence(self) -> None:
        self.assertEqual(derive_projectile_name("enemy:nautolan:bomb"), "Nautolan Bomb")
        self.assertEqual(derive_projectile_role("enemy:nautolan:bomb"), "mine_bomb")
        self.assertEqual(derive_projectile_name("player:zapper"), "Player Zapper")
        self.assertEqual(derive_projectile_role("player:zapper"), "beam_ray")
        self.assertEqual(derive_projectile_role("enemy:nautolan:spinning_bullet"), "spinner")
        self.assertEqual(derive_projectile_role("enemy:klaed:big_bullet"), "big_bullet")

        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "overrides.json"
            store = RoleOverrideStore(path=path)
            key = "enemy:nautolan:bomb"
            derived = derive_projectile_role(key)

            self.assertEqual(store.effective_role(key, derived), "mine_bomb")
            self.assertFalse(store.is_overridden(key))

            store.set_role(key, "bullet", derived)
            self.assertTrue(store.is_overridden(key))
            self.assertEqual(store.effective_role(key, derived), "bullet")
            store.save()

            reloaded = RoleOverrideStore(path=path)
            self.assertEqual(reloaded.effective_role(key, derived), "bullet")
            cycled = reloaded.cycle_role(key, derived, 1)
            self.assertIn(cycled, PROJECTILE_ROLES)
            self.assertNotEqual(cycled, "bullet")

            reloaded.reset(key)
            self.assertFalse(reloaded.is_overridden(key))
            self.assertEqual(reloaded.effective_role(key, derived), "mine_bomb")


if __name__ == "__main__":
    unittest.main()
