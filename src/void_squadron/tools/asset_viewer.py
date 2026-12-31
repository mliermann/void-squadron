"""Minimal Arcade viewer for deferred ship FX and reverted projectile sprite sheets.

Run with:
    uv run void-squadron-viewer
    uv run void-squadron-viewer --mode enemy_shields
    uv run void-squadron-viewer --mode enemy_weapons --overrides role_overrides.json
"""

from __future__ import annotations

import argparse
import math
from dataclasses import dataclass
from pathlib import Path

import arcade

from void_squadron.rendering.sprite_manifest import (
    ENEMY_ENGINE_SPECS,
    LARGE_SHIP_CLASSES,
    PLAYER_ENGINE_BASE_PATHS,
    PLAYER_ENGINE_FX_SPECS,
    PLAYER_HULL_PATHS,
    PLAYER_WEAPON_SPECS,
    SpriteStripSpec,
    projectile_draw_angle_deg,
)
from void_squadron.tools.asset_viewer_model import (
    ROLE_BEHAVIORS,
    ROLE_LABELS,
    VIEWER_MODES,
    RoleOverrideStore,
    ViewerItem,
    build_viewer_catalog,
    default_enemy_base_path,
)

ASSETS_ROOT = Path(__file__).resolve().parent.parent / "assets"
WIN_W = 680
WIN_H = 720
STAGE_LEFT = 40.0
STAGE_RIGHT = 640.0
STAGE_BOTTOM = 165.0
STAGE_TOP = 640.0
CENTER_X = (STAGE_LEFT + STAGE_RIGHT) * 0.5
PLAYER_Y = 225.0
ENEMY_Y = 545.0

BG_COLOR = (7, 15, 33)
PANEL_BG = (12, 23, 46, 235)
PANEL_BORDER = (56, 189, 248, 160)
TEXT_WHITE = (248, 250, 252)
TEXT_CYAN = (56, 189, 248)
TEXT_GOLD = (250, 204, 21)
TEXT_EMERALD = (52, 211, 153)
TEXT_ROSE = (244, 63, 94)
TEXT_MUTED = (148, 163, 184)

MODE_LABELS: dict[str, str] = {
    "projectiles": "1: PROJECTILES",
    "enemy_shields": "2: ENEMY SHIELDS",
    "enemy_weapons": "3: ENEMY WEAPONS",
}


@dataclass(slots=True)
class PreviewShot:
    x: float
    y: float
    vx: float
    vy: float
    age: float
    spin_deg: float
    from_player: bool
    role: str


@dataclass(frozen=True, slots=True)
class ButtonRect:
    id: str
    cx: float
    cy: float
    w: float
    h: float
    label: str

    def contains(self, x: float, y: float) -> bool:
        return abs(x - self.cx) <= self.w * 0.5 and abs(y - self.cy) <= self.h * 0.5


class AssetViewerWindow(arcade.Window):
    """Interactive gameplay-context previewer for unintegrated FX and projectile roles."""

    def __init__(
        self,
        initial_mode: str = "projectiles",
        overrides_path: Path | None = None,
        smoke_frames: int = 0,
    ) -> None:
        super().__init__(
            width=WIN_W,
            height=WIN_H,
            title="Void Squadron · Asset & Role Viewer",
            resizable=False,
        )
        arcade.set_background_color(BG_COLOR)
        self.catalog = build_viewer_catalog()
        self.mode: str = initial_mode if initial_mode in VIEWER_MODES else "projectiles"
        self.indices: dict[str, int] = {m: 0 for m in VIEWER_MODES}
        self.overrides = RoleOverrideStore(path=overrides_path)
        self.smoke_frames = smoke_frames

        self._elapsed = 0.0
        self._frame_count = 0
        self._paused = False
        self._fire_timer = 0.0
        self._shots: list[PreviewShot] = []
        self._toast = ""
        self._toast_timer = 0.0

        self._textures: dict[str, arcade.Texture] = {}
        self._strip_cache: dict[str, list[arcade.Texture]] = {}
        self._player_hull: arcade.Texture | None = None
        self._player_eng_base: arcade.Texture | None = None
        self._player_eng_fx: list[arcade.Texture] = []
        self._player_weapon_fx: list[arcade.Texture] = []

        self._buttons = self._build_buttons()
        self._load_common_sprites()
        self._init_texts()
        self._reset_scene()

    def _build_buttons(self) -> list[ButtonRect]:
        return [
            ButtonRect("mode:projectiles", 130, 686, 150, 28, MODE_LABELS["projectiles"]),
            ButtonRect("mode:enemy_shields", 340, 686, 165, 28, MODE_LABELS["enemy_shields"]),
            ButtonRect("mode:enemy_weapons", 550, 686, 165, 28, MODE_LABELS["enemy_weapons"]),
            ButtonRect("nav:prev", 96, 36, 94, 28, "< PREV"),
            ButtonRect("nav:next", 204, 36, 94, 28, "NEXT >"),
            ButtonRect("role:prev", 340, 36, 100, 28, "ROLE -"),
            ButtonRect("role:next", 452, 36, 100, 28, "ROLE +"),
            ButtonRect("role:reset", 556, 36, 86, 28, "RESET"),
            ButtonRect("role:save", 636, 36, 62, 28, "SAVE"),
        ]

    def _init_texts(self) -> None:
        self._txt_title = arcade.Text(
            "", 44, 134, TEXT_WHITE, font_size=15, bold=True, anchor_x="left", anchor_y="center"
        )
        self._txt_badge = arcade.Text(
            "", 636, 134, TEXT_GOLD, font_size=10, bold=True, anchor_x="right", anchor_y="center"
        )
        self._txt_meta = arcade.Text(
            "", 44, 109, TEXT_CYAN, font_size=11, anchor_x="left", anchor_y="center"
        )
        self._txt_role = arcade.Text(
            "", 44, 86, TEXT_EMERALD, font_size=11, bold=True, anchor_x="left", anchor_y="center"
        )
        self._txt_hint = arcade.Text(
            "←/→ item · ↑/↓ override role · X reset · S save · P pause · Space step · Esc quit",
            CENTER_X,
            64,
            TEXT_MUTED,
            font_size=9,
            anchor_x="center",
            anchor_y="center",
        )
        self._txt_toast = arcade.Text(
            "", CENTER_X, 654, TEXT_EMERALD, font_size=11, bold=True,
            anchor_x="center", anchor_y="center",
        )
        self._txt_buttons: dict[str, arcade.Text] = {
            b.id: arcade.Text(
                b.label, b.cx, b.cy, TEXT_WHITE, font_size=10, bold=True,
                anchor_x="center", anchor_y="center",
            )
            for b in self._buttons
        }

    def _load_common_sprites(self) -> None:
        hp = ASSETS_ROOT / PLAYER_HULL_PATHS["full_health"]
        if hp.exists():
            self._player_hull = arcade.load_texture(str(hp))
        ep = ASSETS_ROOT / PLAYER_ENGINE_BASE_PATHS["base_engine"]
        if ep.exists():
            self._player_eng_base = arcade.load_texture(str(ep))
        self._player_eng_fx = self._load_strip(PLAYER_ENGINE_FX_SPECS[("base_engine", "powering")])
        self._player_weapon_fx = self._load_strip(PLAYER_WEAPON_SPECS["auto_cannon"])

    def _load_texture(self, rel_path: str) -> arcade.Texture | None:
        tex = self._textures.get(rel_path)
        if tex is not None:
            return tex
        fp = ASSETS_ROOT / rel_path
        if not fp.exists():
            return None
        try:
            tex = arcade.load_texture(str(fp))
            self._textures[rel_path] = tex
            return tex
        except Exception:
            return None

    def _load_strip(self, spec: SpriteStripSpec) -> list[arcade.Texture]:
        cached = self._strip_cache.get(spec.rel_path)
        if cached is not None:
            return cached
        fp = ASSETS_ROOT / spec.rel_path
        if not fp.exists():
            return []
        try:
            sheet = arcade.load_spritesheet(str(fp))
            frames = sheet.get_texture_grid(
                size=(spec.frame_w, spec.frame_h),
                columns=spec.frame_count,
                count=spec.frame_count,
            )
            out = list(frames) if frames else []
            self._strip_cache[spec.rel_path] = out
            return out
        except Exception:
            return []

    def current_item(self) -> ViewerItem:
        items = self.catalog[self.mode]
        return items[self.indices[self.mode] % len(items)]

    def _show_toast(self, msg: str, color: tuple[int, int, int] = TEXT_EMERALD) -> None:
        self._toast = msg
        self._toast_timer = 2.0
        self._txt_toast.color = color

    def _reset_scene(self) -> None:
        self._shots.clear()
        self._fire_timer = 0.0
        item = self.current_item()
        # Lazy-load current item's sheet so heavy enemy weapon strips only decode when viewed.
        self._load_strip(item.spec)
        if item.mode == "projectiles":
            self._spawn_preview_shot(item)

    def _spawn_preview_shot(self, item: ViewerItem) -> None:
        role = self.overrides.effective_role(item.key, item.derived_role)
        beh = ROLE_BEHAVIORS[role]
        from_player = item.owner == "player"
        if from_player:
            self._shots.append(
                PreviewShot(
                    x=CENTER_X,
                    y=PLAYER_Y + 26.0,
                    vx=0.0,
                    vy=beh.speed,
                    age=0.0,
                    spin_deg=0.0,
                    from_player=True,
                    role=role,
                )
            )
        else:
            self._shots.append(
                PreviewShot(
                    x=CENTER_X,
                    y=ENEMY_Y - 30.0,
                    vx=0.0,
                    vy=-beh.speed,
                    age=0.0,
                    spin_deg=0.0,
                    from_player=False,
                    role=role,
                )
            )

    def _switch_mode(self, mode: str) -> None:
        if mode not in VIEWER_MODES or mode == self.mode:
            return
        self.mode = mode
        self._reset_scene()

    def _step_item(self, delta: int) -> None:
        items = self.catalog[self.mode]
        self.indices[self.mode] = (self.indices[self.mode] + delta) % len(items)
        self._reset_scene()

    def _cycle_role(self, delta: int) -> None:
        item = self.current_item()
        if item.mode != "projectiles":
            self._show_toast("ROLE OVERRIDE APPLIES TO PROJECTILES", TEXT_MUTED)
            return
        new_role = self.overrides.cycle_role(item.key, item.derived_role, delta)
        self.overrides.save()
        self._reset_scene()
        self._show_toast(f"ROLE -> {ROLE_LABELS[new_role].upper()} (SAVED)", TEXT_GOLD)

    def _reset_role(self) -> None:
        item = self.current_item()
        if item.mode != "projectiles":
            return
        self.overrides.reset(item.key)
        self.overrides.save()
        self._reset_scene()
        self._show_toast(f"RESET TO {ROLE_LABELS[item.derived_role].upper()}", TEXT_CYAN)

    def _save_overrides(self) -> None:
        path = self.overrides.save()
        self._show_toast(f"SAVED {len(self.overrides.overrides)} OVERRIDES -> {path.name}")

    def _advance(self, dt: float) -> None:
        self._elapsed += dt
        if self._toast_timer > 0.0:
            self._toast_timer = max(0.0, self._toast_timer - dt)

        item = self.current_item()
        self._fire_timer += dt
        if item.mode == "projectiles":
            role = self.overrides.effective_role(item.key, item.derived_role)
            beh = ROLE_BEHAVIORS[role]
            if self._fire_timer >= beh.fire_interval:
                self._fire_timer = 0.0
                self._spawn_preview_shot(item)
        elif item.mode == "enemy_shields":
            if self._fire_timer >= 0.45:
                self._fire_timer = 0.0
                self._shots.append(
                    PreviewShot(
                        x=CENTER_X,
                        y=PLAYER_Y + 26.0,
                        vx=0.0,
                        vy=340.0,
                        age=0.0,
                        spin_deg=0.0,
                        from_player=True,
                        role="bullet",
                    )
                )

        kept: list[PreviewShot] = []
        for s in self._shots:
            s.age += dt
            s.x += s.vx * dt
            s.y += s.vy * dt
            if item.mode == "projectiles":
                s.spin_deg = (s.spin_deg + ROLE_BEHAVIORS[s.role].spin_deg_per_sec * dt) % 360.0
            if item.mode == "enemy_shields" and s.y >= ENEMY_Y - 34.0:
                continue
            if STAGE_BOTTOM - 20.0 <= s.y <= STAGE_TOP + 20.0:
                kept.append(s)
        self._shots = kept

    def on_update(self, delta_time: float) -> None:
        dt = min(delta_time, 0.05)
        if not self._paused:
            self._advance(dt)
        elif self._toast_timer > 0.0:
            self._toast_timer = max(0.0, self._toast_timer - dt)
        self._frame_count += 1
        if self.smoke_frames and self._frame_count >= self.smoke_frames:
            self.close()

    def on_key_press(self, symbol: int, modifiers: int) -> None:
        if symbol in (arcade.key.ESCAPE, arcade.key.Q):
            self.close()
        elif symbol == arcade.key.KEY_1:
            self._switch_mode("projectiles")
        elif symbol == arcade.key.KEY_2:
            self._switch_mode("enemy_shields")
        elif symbol == arcade.key.KEY_3:
            self._switch_mode("enemy_weapons")
        elif symbol == arcade.key.TAB:
            idx = VIEWER_MODES.index(self.mode)
            self._switch_mode(VIEWER_MODES[(idx + 1) % len(VIEWER_MODES)])
        elif symbol in (arcade.key.LEFT, arcade.key.A):
            self._step_item(-1)
        elif symbol in (arcade.key.RIGHT, arcade.key.D):
            self._step_item(1)
        elif symbol in (arcade.key.UP, arcade.key.W, arcade.key.R):
            step = -1 if (modifiers & arcade.key.MOD_SHIFT) else 1
            self._cycle_role(step)
        elif symbol in (arcade.key.DOWN, arcade.key.S):
            if symbol == arcade.key.S:
                self._save_overrides()
            else:
                self._cycle_role(-1)
        elif symbol == arcade.key.X:
            self._reset_role()
        elif symbol == arcade.key.P:
            self._paused = not self._paused
        elif symbol == arcade.key.SPACE and self._paused:
            self._advance(1.0 / 60.0)

    def on_mouse_press(self, x: int, y: int, button: int, modifiers: int) -> None:
        if button != arcade.MOUSE_BUTTON_LEFT:
            return
        for btn in self._buttons:
            if not btn.contains(float(x), float(y)):
                continue
            if btn.id.startswith("mode:"):
                self._switch_mode(btn.id.split(":", 1)[1])
            elif btn.id == "nav:prev":
                self._step_item(-1)
            elif btn.id == "nav:next":
                self._step_item(1)
            elif btn.id == "role:prev":
                self._cycle_role(-1)
            elif btn.id == "role:next":
                self._cycle_role(1)
            elif btn.id == "role:reset":
                self._reset_role()
            elif btn.id == "role:save":
                self._save_overrides()
            return

    def _draw_player_ship(self, scale: float = 1.5) -> None:
        sz = 48.0 * scale
        if self._player_eng_base is not None:
            arcade.draw_texture_rect(
                self._player_eng_base, arcade.XYWH(CENTER_X, PLAYER_Y, sz, sz), pixelated=True
            )
        if self._player_eng_fx:
            tex = self._player_eng_fx[int(self._elapsed * 13.0) % len(self._player_eng_fx)]
            arcade.draw_texture_rect(
                tex, arcade.XYWH(CENTER_X, PLAYER_Y, sz, sz), pixelated=True
            )
        if self._player_weapon_fx:
            wtex = self._player_weapon_fx[int(self._elapsed * 14.0) % len(self._player_weapon_fx)]
            arcade.draw_texture_rect(
                wtex, arcade.XYWH(CENTER_X, PLAYER_Y, sz, sz), pixelated=True
            )
        if self._player_hull is not None:
            arcade.draw_texture_rect(
                self._player_hull, arcade.XYWH(CENTER_X, PLAYER_Y, sz, sz), pixelated=True
            )

    def _draw_enemy_ship(
        self,
        faction: str,
        ship_class: str,
        overlay_spec: SpriteStripSpec | None = None,
        overlay_mode: str = "",
    ) -> None:
        base_tex = self._load_texture(default_enemy_base_path(ship_class, faction))
        base_sz = 128.0 if ship_class in LARGE_SHIP_CLASSES else 64.0
        draw_sz = base_sz * (1.2 if ship_class in LARGE_SHIP_CLASSES else 1.5)

        eng_spec = ENEMY_ENGINE_SPECS.get((ship_class, faction))
        if eng_spec is not None:
            eng_frames = self._load_strip(eng_spec)
            if eng_frames:
                etex = eng_frames[int(self._elapsed * eng_spec.fps) % len(eng_frames)]
                arcade.draw_texture_rect(
                    etex,
                    arcade.XYWH(CENTER_X, ENEMY_Y, draw_sz, draw_sz),
                    angle=180.0,
                    pixelated=True,
                )

        if overlay_spec is not None and overlay_mode == "weapon":
            wframes = self._load_strip(overlay_spec)
            if wframes:
                wtex = wframes[int(self._elapsed * overlay_spec.fps) % len(wframes)]
                arcade.draw_texture_rect(
                    wtex,
                    arcade.XYWH(CENTER_X, ENEMY_Y, draw_sz, draw_sz),
                    angle=180.0,
                    pixelated=True,
                )

        if base_tex is not None:
            arcade.draw_texture_rect(
                base_tex,
                arcade.XYWH(CENTER_X, ENEMY_Y, draw_sz, draw_sz),
                angle=180.0,
                pixelated=True,
            )

        if overlay_spec is not None and overlay_mode == "shield":
            sframes = self._load_strip(overlay_spec)
            if sframes:
                stex = sframes[int(self._elapsed * overlay_spec.fps) % len(sframes)]
                arcade.draw_texture_rect(
                    stex,
                    arcade.XYWH(CENTER_X, ENEMY_Y, draw_sz, draw_sz),
                    angle=180.0,
                    alpha=225,
                    pixelated=True,
                )

    def _draw_stage(self) -> None:
        # Subtle playfield frame and gridlines for reading projectile size & facing clearly
        arcade.draw_lrbt_rectangle_filled(
            STAGE_LEFT, STAGE_RIGHT, STAGE_BOTTOM, STAGE_TOP, (10, 20, 42)
        )
        for gx in range(int(STAGE_LEFT) + 60, int(STAGE_RIGHT), 60):
            arcade.draw_line(gx, STAGE_BOTTOM, gx, STAGE_TOP, (30, 58, 95, 70), 1)
        for gy in range(int(STAGE_BOTTOM) + 60, int(STAGE_TOP), 60):
            arcade.draw_line(STAGE_LEFT, gy, STAGE_RIGHT, gy, (30, 58, 95, 70), 1)
        arcade.draw_lrbt_rectangle_outline(
            STAGE_LEFT, STAGE_RIGHT, STAGE_BOTTOM, STAGE_TOP, PANEL_BORDER, 1.5
        )

        item = self.current_item()
        if item.mode == "projectiles":
            enemy_faction = "klaed" if item.owner == "player" else item.owner
            self._draw_enemy_ship(enemy_faction, item.ship_class)
            self._draw_player_ship()
            frames = self._load_strip(item.spec)
            for s in self._shots:
                beh = ROLE_BEHAVIORS[s.role]
                if beh.show_blast_ring:
                    pulse = 0.5 + 0.5 * math.sin(s.age * 10.0)
                    arcade.draw_circle_outline(
                        s.x,
                        s.y,
                        beh.blast_radius,
                        (244, 63, 94, int(90 + 90 * pulse)),
                        1.5,
                    )
                if frames:
                    tex = frames[int((self._elapsed + s.age) * item.spec.fps) % len(frames)]
                    if beh.spin_deg_per_sec > 0.0:
                        angle = s.spin_deg
                    else:
                        angle = projectile_draw_angle_deg(s.vx, s.vy, item.spec.angle_offset_deg)
                    arcade.draw_texture_rect(
                        tex,
                        arcade.XYWH(s.x, s.y, beh.draw_w * 1.5, beh.draw_h * 1.5),
                        angle=angle,
                        pixelated=item.spec.pixelated,
                    )
        elif item.mode == "enemy_shields":
            self._draw_enemy_ship(item.owner, item.ship_class, item.spec, overlay_mode="shield")
            self._draw_player_ship()
            for s in self._shots:
                arcade.draw_circle_filled(s.x, s.y, 4.0, TEXT_CYAN)
                arcade.draw_circle_filled(s.x, s.y, 2.0, TEXT_WHITE)
        else:
            self._draw_enemy_ship(item.owner, item.ship_class, item.spec, overlay_mode="weapon")
            self._draw_player_ship()

    def _draw_hud(self) -> None:
        item = self.current_item()
        items = self.catalog[self.mode]
        idx = (self.indices[self.mode] % len(items)) + 1

        # Bottom info card
        arcade.draw_lrbt_rectangle_filled(24, WIN_W - 24, 14, 152, PANEL_BG)
        arcade.draw_lrbt_rectangle_outline(24, WIN_W - 24, 14, 152, PANEL_BORDER, 1.2)

        self._txt_title.text = f"[{idx}/{len(items)}] {item.derived_name}"
        spec = item.spec
        sheet_w = spec.frame_w * spec.frame_count
        self._txt_meta.text = (
            f"Sheet: {sheet_w}×{spec.frame_h} ({spec.frame_count} × {spec.frame_w}×{spec.frame_h})"
            f"  ·  {Path(spec.rel_path).name}"
        )

        if item.mode == "projectiles":
            eff = self.overrides.effective_role(item.key, item.derived_role)
            overridden = self.overrides.is_overridden(item.key)
            self._txt_role.text = (
                f"Derived Role: {ROLE_LABELS[item.derived_role]}   "
                f"·   Active Role: {ROLE_LABELS[eff]}"
            )
            self._txt_role.color = TEXT_GOLD if overridden else TEXT_EMERALD
            self._txt_badge.text = "OVERRIDDEN" if overridden else "DERIVED"
            self._txt_badge.color = TEXT_GOLD if overridden else TEXT_EMERALD
        else:
            self._txt_role.text = f"Role: {item.derived_role.replace('_', ' ').title()}"
            self._txt_role.color = TEXT_CYAN
            self._txt_badge.text = "LAZY-LOADED" if item.mode == "enemy_weapons" else "DEFERRED FX"
            self._txt_badge.color = TEXT_CYAN

        self._txt_title.draw()
        self._txt_badge.draw()
        self._txt_meta.draw()
        self._txt_role.draw()
        self._txt_hint.draw()

        for btn in self._buttons:
            is_mode_active = btn.id == f"mode:{self.mode}"
            is_role_btn = btn.id.startswith("role:") and item.mode != "projectiles"
            if is_mode_active:
                fill = (56, 189, 248, 70)
                border = TEXT_CYAN
            elif is_role_btn:
                fill = (15, 23, 42, 120)
                border = (71, 85, 105)
            else:
                fill = (15, 23, 42, 220)
                border = TEXT_GOLD if btn.id.startswith("role:") else PANEL_BORDER
            hw, hh = btn.w * 0.5, btn.h * 0.5
            arcade.draw_lrbt_rectangle_filled(
                btn.cx - hw, btn.cx + hw, btn.cy - hh, btn.cy + hh, fill
            )
            arcade.draw_lrbt_rectangle_outline(
                btn.cx - hw, btn.cx + hw, btn.cy - hh, btn.cy + hh, border, 1.2
            )
            lbl = self._txt_buttons[btn.id]
            lbl.color = TEXT_MUTED if is_role_btn else TEXT_WHITE
            lbl.draw()

        if self._toast_timer > 0.0 and self._toast:
            self._txt_toast.text = self._toast
            self._txt_toast.draw()

    def on_draw(self) -> None:
        self.clear()
        self._draw_stage()
        self._draw_hud()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Minimal live-gameplay viewer for deferred Void Squadron sprites and projectile roles."
        )
    )
    parser.add_argument(
        "--mode",
        choices=VIEWER_MODES,
        default="projectiles",
        help="Initial viewer tab (default: projectiles).",
    )
    parser.add_argument(
        "--overrides",
        type=Path,
        default=None,
        help="Optional path to projectile role overrides JSON file.",
    )
    parser.add_argument(
        "--smoke-frames",
        type=int,
        default=0,
        help="Close automatically after N rendered frames.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    AssetViewerWindow(
        initial_mode=args.mode,
        overrides_path=args.overrides,
        smoke_frames=args.smoke_frames,
    )
    arcade.run()


if __name__ == "__main__":
    main()
