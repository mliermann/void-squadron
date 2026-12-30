"""Arcade 3.3.3 graphical window with 2x scaled playfield, retro arcade typography, and KB/gamepad/mouse controls."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from pathlib import Path

import arcade

from void_squadron.audio.cache import SFX_NAMES, ensure_audio_cache
from void_squadron.core.constants import (
    FIXED_DT,
    LOGICAL_HEIGHT,
    LOGICAL_WIDTH,
    MAX_CATCHUP_STEPS,
    MAX_PARTICLES,
)
from void_squadron.core.events import EventKind
from void_squadron.core.state import (
    DIFFICULTY_ORDER,
    DIFFICULTY_PROFILES,
    Difficulty,
    GamePhase,
    GameSimulation,
)
from void_squadron.entities import InputFrame, ProjectileEntity
from void_squadron.persistence.store import (
    HighScoreEntry,
    load_high_scores,
    load_settings,
    save_high_scores,
    save_settings,
)

ASSETS_ROOT = Path(__file__).resolve().parent.parent / "assets"
DEFAULT_WINDOW_SCALE = 2

# Explicit RGBA palette (avoids relying on optional arcade.color names)
COLOR_BG = (7, 15, 33)
COLOR_LETTERBOX = (3, 7, 18)
COLOR_WHITE = (248, 250, 252)
COLOR_MUTED = (148, 163, 184)
COLOR_CYAN = (56, 189, 248)
COLOR_AMBER = (245, 158, 11)
COLOR_AMBER_DARK = (120, 53, 15)
COLOR_ROSE = (244, 63, 94)
COLOR_EMERALD = (52, 211, 153)
COLOR_FUCHSIA = (232, 121, 249)
COLOR_HP_BG = (30, 41, 59)

DIFFICULTY_COLORS: dict[Difficulty, tuple[int, int, int]] = {
    Difficulty.CASUAL: COLOR_EMERALD,
    Difficulty.ARCADE: COLOR_CYAN,
    Difficulty.VETERAN: COLOR_ROSE,
}

# Logical layout of the 3 start-screen difficulty buttons
DIFF_BTN_Y = LOGICAL_HEIGHT * 0.5 - 44.0
DIFF_BTN_W = 108.0
DIFF_BTN_H = 30.0
DIFF_BTN_GAP = 118.0

# Retro arcade font fallback chain (uses installed pixel fonts when available)
TITLE_FONT_CHAIN: tuple[str, ...] = (
    "Press Start 2P",
    "Kenney Pixel",
    "VT323",
    "DejaVu Sans Mono",
    "Liberation Mono",
    "Courier New",
)
HUD_FONT_CHAIN: tuple[str, ...] = (
    "JetBrains Mono",
    "DejaVu Sans Mono",
    "Liberation Mono",
    "Courier New",
)


@dataclass(slots=True)
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    size: float
    life: float
    max_life: float
    color: tuple[int, int, int]
    is_ring: bool = False


def _hex_to_rgb(value: str, fallback: tuple[int, int, int]) -> tuple[int, int, int]:
    cleaned = value.lstrip("#")
    if len(cleaned) != 6:
        return fallback
    try:
        return (int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16))
    except ValueError:
        return fallback


class VoidSquadronWindow(arcade.Window):
    """Resizable desktop window defaulting to 2x scale (960x1440) with uniform letterboxing."""

    def __init__(self, seed: int = 1987, difficulty: str = "arcade", smoke_frames: int = 0) -> None:
        super().__init__(
            width=LOGICAL_WIDTH * DEFAULT_WINDOW_SCALE,
            height=LOGICAL_HEIGHT * DEFAULT_WINDOW_SCALE,
            title="Void Squadron",
            resizable=True,
        )
        self.settings = load_settings()
        self.high_scores = load_high_scores()
        self.sim = GameSimulation(seed=seed, difficulty=Difficulty(difficulty))
        self.smoke_frames = smoke_frames
        self._frame_count = 0
        self._accumulator = 0.0
        self._keys: set[int] = set()
        self._autofire = self.settings.autofire
        self._roll_pressed = False
        self._mouse_control_enabled = False
        self._mouse_firing = False
        self._mouse_target: tuple[float, float] | None = None
        self._textures: dict[str, arcade.Texture] = {}
        self._sfx: dict[str, list[arcade.Sound]] = {}
        self._particles: list[Particle] = []
        self._fx_rng = random.Random(seed ^ 0x5EED_CAFE)
        self._controller = None
        self._init_gamepad()
        self._init_audio()
        self._load_textures()
        self._init_text_objects()
        self._layout_text_objects()

    def _viewport_transform(self) -> tuple[float, float, float]:
        """Return (scale, offset_x, offset_y) keeping 480x720 aspect ratio intact."""
        scale = min(self.width / LOGICAL_WIDTH, self.height / LOGICAL_HEIGHT)
        offset_x = (self.width - LOGICAL_WIDTH * scale) * 0.5
        offset_y = (self.height - LOGICAL_HEIGHT * scale) * 0.5
        return scale, offset_x, offset_y

    def _to_screen(self, lx: float, ly: float) -> tuple[float, float, float]:
        scale, ox, oy = self._viewport_transform()
        return ox + lx * scale, oy + ly * scale, scale

    def _to_logical(self, sx: float, sy: float) -> tuple[float, float]:
        scale, ox, oy = self._viewport_transform()
        if scale <= 1e-6:
            return LOGICAL_WIDTH * 0.5, LOGICAL_HEIGHT * 0.5
        lx = max(0.0, min(LOGICAL_WIDTH, (sx - ox) / scale))
        ly = max(0.0, min(LOGICAL_HEIGHT, (sy - oy) / scale))
        return lx, ly

    def _init_text_objects(self) -> None:
        """Pre-allocate cached arcade.Text objects to avoid per-frame draw_text overhead."""
        self._hud_top = arcade.Text(
            text="",
            x=16,
            y=self.height - 20,
            color=COLOR_WHITE,
            font_size=14,
            font_name=HUD_FONT_CHAIN,
            bold=True,
            anchor_y="top",
        )
        self._hud_bottom = arcade.Text(
            text="",
            x=16,
            y=16,
            color=COLOR_MUTED,
            font_size=12,
            font_name=HUD_FONT_CHAIN,
            anchor_y="bottom",
        )
        self._title_shadow = arcade.Text(
            text="VOID SQUADRON",
            x=self.width * 0.5 + 4,
            y=self.height * 0.56 - 4,
            color=COLOR_AMBER_DARK,
            font_size=40,
            font_name=TITLE_FONT_CHAIN,
            bold=True,
            anchor_x="center",
            anchor_y="center",
        )
        self._title_main = arcade.Text(
            text="VOID SQUADRON",
            x=self.width * 0.5,
            y=self.height * 0.56,
            color=COLOR_AMBER,
            font_size=40,
            font_name=TITLE_FONT_CHAIN,
            bold=True,
            anchor_x="center",
            anchor_y="center",
        )
        self._banner_sub = arcade.Text(
            text="PRESS ENTER OR CLICK TO LAUNCH",
            x=self.width * 0.5,
            y=self.height * 0.48,
            color=COLOR_CYAN,
            font_size=15,
            font_name=TITLE_FONT_CHAIN,
            anchor_x="center",
            anchor_y="center",
        )
        self._banner_hint = arcade.Text(
            text="ARROWS/WASD · SPACE/J FIRE · SHIFT/K BOMB · TAB MOUSE",
            x=self.width * 0.5,
            y=self.height * 0.42,
            color=COLOR_MUTED,
            font_size=11,
            font_name=HUD_FONT_CHAIN,
            anchor_x="center",
            anchor_y="center",
        )
        self._boss_label = arcade.Text(
            text="",
            x=self.width * 0.5,
            y=self.height - 52,
            color=COLOR_ROSE,
            font_size=11,
            font_name=TITLE_FONT_CHAIN,
            bold=True,
            anchor_x="center",
            anchor_y="top",
        )
        self._diff_heading = arcade.Text(
            text="SELECT DIFFICULTY",
            x=self.width * 0.5,
            y=self.height * 0.44,
            color=COLOR_MUTED,
            font_size=10,
            font_name=HUD_FONT_CHAIN,
            bold=True,
            anchor_x="center",
            anchor_y="center",
        )
        self._diff_labels: dict[Difficulty, arcade.Text] = {
            diff: arcade.Text(
                text=DIFFICULTY_PROFILES[diff].label,
                x=self.width * 0.5,
                y=self.height * 0.40,
                color=DIFFICULTY_COLORS[diff],
                font_size=12,
                font_name=TITLE_FONT_CHAIN,
                bold=True,
                anchor_x="center",
                anchor_y="center",
            )
            for diff in DIFFICULTY_ORDER
        }
        self._diff_tagline = arcade.Text(
            text="",
            x=self.width * 0.5,
            y=self.height * 0.35,
            color=COLOR_CYAN,
            font_size=10,
            font_name=HUD_FONT_CHAIN,
            anchor_x="center",
            anchor_y="center",
        )

    def _difficulty_button_center(self, diff: Difficulty) -> tuple[float, float]:
        idx = DIFFICULTY_ORDER.index(diff)
        lx = LOGICAL_WIDTH * 0.5 + (idx - 1) * DIFF_BTN_GAP
        return lx, DIFF_BTN_Y

    def _hit_test_difficulty(self, lx: float, ly: float) -> Difficulty | None:
        if abs(ly - DIFF_BTN_Y) > DIFF_BTN_H * 0.5 + 4.0:
            return None
        for diff in DIFFICULTY_ORDER:
            cx, _ = self._difficulty_button_center(diff)
            if abs(lx - cx) <= DIFF_BTN_W * 0.5 + 4.0:
                return diff
        return None

    def _layout_text_objects(self) -> None:
        scale, ox, oy = self._viewport_transform()
        cx = ox + LOGICAL_WIDTH * scale * 0.5
        cy = oy + LOGICAL_HEIGHT * scale * 0.5
        hud_size = max(10, round(7.5 * scale))
        title_size = max(18, round(20 * scale))
        sub_size = max(10, round(7.5 * scale))
        hint_size = max(8, round(5.5 * scale))

        self._hud_top.x = ox + 10 * scale
        self._hud_top.y = oy + (LOGICAL_HEIGHT - 10) * scale
        self._hud_top.font_size = hud_size

        self._hud_bottom.x = ox + 10 * scale
        self._hud_bottom.y = oy + 10 * scale
        self._hud_bottom.font_size = max(9, round(6.2 * scale))

        self._title_shadow.x = cx + 2 * scale
        self._title_shadow.y = cy + 62 * scale - 2 * scale
        self._title_shadow.font_size = title_size

        self._title_main.x = cx
        self._title_main.y = cy + 62 * scale
        self._title_main.font_size = title_size

        self._banner_sub.x = cx
        self._banner_sub.y = cy + 12 * scale
        self._banner_sub.font_size = sub_size

        self._diff_heading.x = cx
        self._diff_heading.y = cy - 18 * scale
        self._diff_heading.font_size = max(8, round(5.2 * scale))

        btn_font = max(9, round(6.4 * scale))
        for diff in DIFFICULTY_ORDER:
            lx, ly = self._difficulty_button_center(diff)
            sx, sy, _ = self._to_screen(lx, ly)
            lbl = self._diff_labels[diff]
            lbl.x = sx
            lbl.y = sy
            lbl.font_size = btn_font

        self._diff_tagline.x = cx
        self._diff_tagline.y = cy - 76 * scale
        self._diff_tagline.font_size = max(8, round(5.6 * scale))

        self._banner_hint.x = cx
        self._banner_hint.y = cy - 106 * scale
        self._banner_hint.font_size = hint_size

        self._boss_label.x = cx
        self._boss_label.y = oy + (LOGICAL_HEIGHT - 28) * scale
        self._boss_label.font_size = max(9, round(5.8 * scale))

    def on_resize(self, width: int, height: int) -> None:
        super().on_resize(width, height)
        self._layout_text_objects()

    def _init_gamepad(self) -> None:
        try:
            controllers = arcade.get_joysticks()
            if controllers:
                self._controller = controllers[0]
                self._controller.open()
        except Exception:
            self._controller = None

    def _init_audio(self) -> None:
        try:
            cache_dir = ensure_audio_cache(seed=self.sim.seed)
            for name in SFX_NAMES:
                loaded: list[arcade.Sound] = []
                for idx in range(3):
                    p = cache_dir / f"sfx_{name}_{idx}.wav"
                    if p.exists():
                        loaded.append(arcade.load_sound(str(p)))
                if loaded:
                    self._sfx[name] = loaded
        except Exception:
            self._sfx.clear()

    def _load_textures(self) -> None:
        player_path = (
            ASSETS_ROOT
            / "sprites/player/main_ship_main_ship_-_bases_pngs_main_ship_-_base_-_full_health.png"
        )
        if player_path.exists():
            self._textures["player"] = arcade.load_texture(str(player_path))
        for enemy in self.sim.content.enemies.values():
            for faction, rel in enemy.faction_sprites.items():
                fp = ASSETS_ROOT / rel
                if fp.exists():
                    self._textures[f"{enemy.id}:{faction}"] = arcade.load_texture(str(fp))

        # Environment props for parallax background chunks
        asteroid_path = ASSETS_ROOT / "sprites/environment/asteroids_pngs_asteroid_01_-_base.png"
        if asteroid_path.exists():
            self._textures["prop:asteroid"] = arcade.load_texture(str(asteroid_path))

        planet_path = ASSETS_ROOT / "sprites/environment/planets_pngs_earth-like_planet.png"
        if planet_path.exists():
            try:
                sheet = arcade.load_spritesheet(str(planet_path))
                frames = sheet.get_texture_grid(size=(96, 96), columns=1, count=1)
                if frames:
                    self._textures["prop:planet"] = frames[0]
            except Exception:
                pass

        # Pickup icons (32x32 frame 0 from horizontal sprite strips)
        for pid, spec in self.sim.content.pickups.items():
            pp = ASSETS_ROOT / spec.sprite
            if pp.exists():
                try:
                    sheet = arcade.load_spritesheet(str(pp))
                    frames = sheet.get_texture_grid(size=(32, 32), columns=1, count=1)
                    if frames:
                        self._textures[f"pickup:{pid}"] = frames[0]
                except Exception:
                    pass

    def _build_input(self) -> InputFrame:
        mx = 0.0
        my = 0.0
        if arcade.key.LEFT in self._keys or arcade.key.A in self._keys:
            mx -= 1.0
        if arcade.key.RIGHT in self._keys or arcade.key.D in self._keys:
            mx += 1.0
        if arcade.key.DOWN in self._keys or arcade.key.S in self._keys:
            my -= 1.0
        if arcade.key.UP in self._keys or arcade.key.W in self._keys:
            my += 1.0

        # Optional mouse steering when toggled ON (Tab) or while dragging left mouse button
        if (self._mouse_control_enabled or self._mouse_firing) and self._mouse_target is not None:
            if mx == 0.0 and my == 0.0:
                tx, ty = self._mouse_target
                dx = tx - self.sim.player.x
                dy = ty - self.sim.player.y
                dist = math.hypot(dx, dy)
                if dist > 6.0:
                    gain = min(1.0, dist / 18.0)
                    mx = (dx / dist) * gain
                    my = (dy / dist) * gain

        fire = (
            self._autofire
            or self._mouse_firing
            or arcade.key.SPACE in self._keys
            or arcade.key.J in self._keys
        )
        focus = arcade.key.LCTRL in self._keys or arcade.key.RCTRL in self._keys
        roll = self._roll_pressed
        self._roll_pressed = False

        if self._controller is not None:
            try:
                if abs(self._controller.x) > 0.2:
                    mx = float(self._controller.x)
                if abs(self._controller.y) > 0.2:
                    my = -float(self._controller.y)
            except Exception:
                self._controller = None

        return InputFrame(move_x=mx, move_y=my, fire=fire, focus=focus, roll_or_bomb=roll)

    def on_key_press(self, symbol: int, modifiers: int) -> None:
        self._keys.add(symbol)
        if self.sim.phase in (GamePhase.TITLE, GamePhase.GAME_OVER):
            if symbol in (arcade.key.LEFT, arcade.key.A):
                self.sim.cycle_difficulty(-1)
                return
            if symbol in (arcade.key.RIGHT, arcade.key.D):
                self.sim.cycle_difficulty(1)
                return
            if symbol == arcade.key.KEY_1:
                self.sim.set_difficulty(Difficulty.CASUAL)
                return
            if symbol == arcade.key.KEY_2:
                self.sim.set_difficulty(Difficulty.ARCADE)
                return
            if symbol == arcade.key.KEY_3:
                self.sim.set_difficulty(Difficulty.VETERAN)
                return
        if symbol in (arcade.key.LSHIFT, arcade.key.RSHIFT, arcade.key.K):
            self._roll_pressed = True
        elif symbol in (arcade.key.P, arcade.key.ESCAPE):
            self.sim.toggle_pause()
        elif symbol == arcade.key.ENTER:
            if self.sim.phase in (GamePhase.TITLE, GamePhase.GAME_OVER):
                self.sim.start_run()
        elif symbol == arcade.key.M:
            self.settings.muted = not self.settings.muted
            save_settings(self.settings)
        elif symbol == arcade.key.F:
            self._autofire = not self._autofire
        elif symbol == arcade.key.TAB:
            self._mouse_control_enabled = not self._mouse_control_enabled

    def on_key_release(self, symbol: int, modifiers: int) -> None:
        self._keys.discard(symbol)

    def on_mouse_motion(self, x: int, y: int, dx: int, dy: int) -> None:
        self._mouse_target = self._to_logical(float(x), float(y))

    def on_mouse_drag(self, x: int, y: int, dx: int, dy: int, buttons: int, modifiers: int) -> None:
        self._mouse_target = self._to_logical(float(x), float(y))

    def on_mouse_press(self, x: int, y: int, button: int, modifiers: int) -> None:
        lx, ly = self._to_logical(float(x), float(y))
        self._mouse_target = (lx, ly)
        if button == arcade.MOUSE_BUTTON_LEFT:
            if self.sim.phase in (GamePhase.TITLE, GamePhase.GAME_OVER):
                picked = self._hit_test_difficulty(lx, ly)
                if picked is not None:
                    self.sim.set_difficulty(picked)
                    return
                self.sim.start_run()
            else:
                self._mouse_firing = True
        elif button == arcade.MOUSE_BUTTON_RIGHT:
            if self.sim.phase == GamePhase.PLAYING:
                self._roll_pressed = True

    def on_mouse_release(self, x: int, y: int, button: int, modifiers: int) -> None:
        if button == arcade.MOUSE_BUTTON_LEFT:
            self._mouse_firing = False

    def _spawn_explosion(
        self,
        x: float,
        y: float,
        count: int,
        speed_max: float,
        palette: tuple[tuple[int, int, int], ...],
        ring_radius: float = 0.0,
        life_max: float = 0.55,
    ) -> None:
        if len(self._particles) >= MAX_PARTICLES:
            return
        if ring_radius > 0.0:
            self._particles.append(
                Particle(
                    x=x,
                    y=y,
                    vx=0.0,
                    vy=0.0,
                    size=ring_radius,
                    life=0.38,
                    max_life=0.38,
                    color=palette[0],
                    is_ring=True,
                )
            )
        room = max(0, MAX_PARTICLES - len(self._particles))
        for _ in range(min(count, room)):
            angle = self._fx_rng.uniform(0.0, math.tau)
            speed = self._fx_rng.uniform(25.0, speed_max)
            life = self._fx_rng.uniform(life_max * 0.45, life_max)
            self._particles.append(
                Particle(
                    x=x,
                    y=y,
                    vx=math.cos(angle) * speed,
                    vy=math.sin(angle) * speed,
                    size=self._fx_rng.uniform(2.0, 5.2),
                    life=life,
                    max_life=life,
                    color=self._fx_rng.choice(palette),
                )
            )

    def _update_particles(self, dt: float) -> None:
        if not self._particles:
            return
        kept: list[Particle] = []
        drag = max(0.0, 1.0 - dt * 2.8)
        for pt in self._particles:
            pt.life -= dt
            if pt.life <= 0.0:
                continue
            if not pt.is_ring:
                pt.x += pt.vx * dt
                pt.y += pt.vy * dt
                pt.vx *= drag
                pt.vy *= drag
            kept.append(pt)
        self._particles = kept

    def on_update(self, delta_time: float) -> None:
        self._accumulator += min(delta_time, FIXED_DT * MAX_CATCHUP_STEPS)
        steps = 0
        while self._accumulator >= FIXED_DT and steps < MAX_CATCHUP_STEPS:
            self.sim.step(self._build_input(), FIXED_DT)
            self._accumulator -= FIXED_DT
            steps += 1
        self._drain_events()
        self._update_particles(min(delta_time, FIXED_DT * MAX_CATCHUP_STEPS))
        self._frame_count += 1
        if self.smoke_frames and self._frame_count >= self.smoke_frames:
            self.close()

    def _drain_events(self) -> None:
        fire_palette = (COLOR_WHITE, COLOR_AMBER, (251, 146, 60), COLOR_ROSE)
        player_palette = (COLOR_WHITE, COLOR_CYAN, COLOR_AMBER, COLOR_ROSE)
        shield_palette = (COLOR_WHITE, COLOR_EMERALD, COLOR_CYAN)

        for ev in self.sim.events.drain():
            if ev.kind == EventKind.ENEMY_HIT:
                self._spawn_explosion(ev.x, ev.y, count=4, speed_max=110.0, palette=(COLOR_WHITE, COLOR_AMBER), life_max=0.22)
            elif ev.kind == EventKind.ENEMY_DESTROYED:
                if ev.tag == "stage_boss":
                    self._spawn_explosion(ev.x, ev.y, count=64, speed_max=280.0, palette=fire_palette, ring_radius=92.0, life_max=0.95)
                elif ev.tag == "mini_boss":
                    self._spawn_explosion(ev.x, ev.y, count=36, speed_max=220.0, palette=fire_palette, ring_radius=58.0, life_max=0.72)
                else:
                    self._spawn_explosion(ev.x, ev.y, count=18, speed_max=165.0, palette=fire_palette, ring_radius=26.0, life_max=0.48)
            elif ev.kind == EventKind.PLAYER_HIT:
                self._spawn_explosion(ev.x, ev.y, count=38, speed_max=240.0, palette=player_palette, ring_radius=56.0, life_max=0.75)
            elif ev.kind == EventKind.SHIELD_HIT:
                self._spawn_explosion(ev.x, ev.y, count=16, speed_max=150.0, palette=shield_palette, ring_radius=32.0, life_max=0.35)
            elif ev.kind == EventKind.BOMB_USED:
                self._spawn_explosion(ev.x, ev.y, count=48, speed_max=320.0, palette=(COLOR_WHITE, COLOR_CYAN, COLOR_AMBER), ring_radius=190.0, life_max=0.65)
            elif ev.kind == EventKind.GAME_OVER:
                self._spawn_explosion(self.sim.player.x, self.sim.player.y, count=52, speed_max=260.0, palette=player_palette, ring_radius=78.0, life_max=0.9)
                self.high_scores.record(
                    HighScoreEntry(
                        initials="ACE",
                        score=self.sim.score,
                        stage=self.sim.stage_index,
                        seed=self.sim.seed,
                        difficulty=self.sim.difficulty.value,
                    )
                )
                save_high_scores(self.high_scores)
            if self.settings.muted:
                continue
            key_map = {
                EventKind.PLAYER_SHOT: "laser",
                EventKind.ENEMY_SHOT: "enemy_shot",
                EventKind.ENEMY_DESTROYED: "explosion",
                EventKind.PLAYER_HIT: "explosion",
                EventKind.SHIELD_HIT: "shield_hit",
                EventKind.PICKUP_COLLECTED: "pickup",
                EventKind.WARNING_SIREN: "warning",
                EventKind.BOSS_SPAWNED: "boss_entry",
                EventKind.STAGE_CLEAR: "stage_clear",
            }
            sfx_name = key_map.get(ev.kind)
            if sfx_name and sfx_name in self._sfx:
                vol = self.settings.master_volume * self.settings.sfx_volume
                self._sfx[sfx_name][ev.tick % len(self._sfx[sfx_name])].play(volume=vol)

    def _draw_difficulty_selector(self, scale: float) -> None:
        self._diff_heading.draw()
        for diff in DIFFICULTY_ORDER:
            lx, ly = self._difficulty_button_center(diff)
            sx, sy, _ = self._to_screen(lx, ly)
            hw = DIFF_BTN_W * 0.5 * scale
            hh = DIFF_BTN_H * 0.5 * scale
            selected = diff == self.sim.difficulty
            accent = DIFFICULTY_COLORS[diff]
            fill = (accent[0], accent[1], accent[2], 52) if selected else (15, 23, 42, 185)
            border = accent if selected else (71, 85, 105)
            arcade.draw_lrbt_rectangle_filled(sx - hw, sx + hw, sy - hh, sy + hh, fill)
            arcade.draw_lrbt_rectangle_outline(
                sx - hw,
                sx + hw,
                sy - hh,
                sy + hh,
                border,
                max(1.5, 2.0 * scale) if selected else max(1.0, scale),
            )
            lbl = self._diff_labels[diff]
            lbl.color = COLOR_WHITE if selected else COLOR_MUTED
            lbl.draw()

        active_profile = DIFFICULTY_PROFILES[self.sim.difficulty]
        self._diff_tagline.text = active_profile.tagline
        self._diff_tagline.color = DIFFICULTY_COLORS[self.sim.difficulty]
        self._diff_tagline.draw()

    def _draw_banner(
        self,
        title: str,
        subtitle: str,
        title_color: tuple[int, int, int],
        show_difficulty_selector: bool = False,
    ) -> None:
        scale, _, _ = self._viewport_transform()
        self._title_shadow.text = title
        self._title_main.text = title
        self._title_main.color = title_color
        self._banner_sub.text = subtitle
        if show_difficulty_selector:
            self._banner_hint.text = "←/→ OR 1-3 DIFFICULTY · ENTER LAUNCH · TAB MOUSE"
        else:
            self._banner_hint.text = "ARROWS/WASD · SPACE/J FIRE · SHIFT/K BOMB · TAB MOUSE"
        self._title_shadow.draw()
        self._title_main.draw()
        self._banner_sub.draw()
        if show_difficulty_selector:
            self._draw_difficulty_selector(scale)
        self._banner_hint.draw()

    def _draw_projectile(self, b: ProjectileEntity, scale: float) -> None:
        """Render diverse rotated bullet silhouettes proportioned to the 48x48 player ship."""
        bx, by, _ = self._to_screen(b.x, b.y)
        col = _hex_to_rgb(b.color, COLOR_CYAN if b.from_player else COLOR_ROSE)
        angle = math.atan2(b.vy, b.vx)
        ca, sa = math.cos(angle), math.sin(angle)
        nx, ny = -sa, ca  # perpendicular unit vector
        kind = b.kind

        def draw_elongated(half_len: float, half_w: float, core_color: tuple[int, int, int] = COLOR_WHITE) -> None:
            hl = half_len * scale
            hw = half_w * scale
            pts_outer = (
                (bx + ca * hl, by + sa * hl),
                (bx + nx * hw, by + ny * hw),
                (bx - ca * hl, by - sa * hl),
                (bx - nx * hw, by - ny * hw),
            )
            arcade.draw_polygon_filled(pts_outer, col)
            chl, chw = hl * 0.62, hw * 0.45
            pts_core = (
                (bx + ca * chl, by + sa * chl),
                (bx + nx * chw, by + ny * chw),
                (bx - ca * chl, by - sa * chl),
                (bx - nx * chw, by - ny * chw),
            )
            arcade.draw_polygon_filled(pts_core, core_color)

        if kind == "laser":
            draw_elongated(7.5, 2.0)
        elif kind == "pulse":
            draw_elongated(5.5, 1.5)
        elif kind == "spread":
            draw_elongated(5.0, 2.8)
        elif kind == "beam":
            draw_elongated(13.0, 3.0 + max(0.0, b.radius - 4.5) * 0.6)
        elif kind == "missile":
            # Mini homing rocket with glowing exhaust tail
            hl = 6.5 * scale
            hw = 2.6 * scale
            arcade.draw_circle_filled(
                bx - ca * (hl + 2.0 * scale),
                by - sa * (hl + 2.0 * scale),
                2.2 * scale,
                COLOR_AMBER,
            )
            nose = (bx + ca * hl, by + sa * hl)
            left = (bx - ca * hl * 0.8 + nx * hw, by - sa * hl * 0.8 + ny * hw)
            right = (bx - ca * hl * 0.8 - nx * hw, by - sa * hl * 0.8 - ny * hw)
            arcade.draw_triangle_filled(nose[0], nose[1], left[0], left[1], right[0], right[1], col)
            arcade.draw_circle_filled(bx + ca * hl * 0.25, by + sa * hl * 0.25, 1.3 * scale, COLOR_WHITE)
        elif kind == "lance":
            draw_elongated(10.5, 2.2)
        elif kind == "dart":
            draw_elongated(6.0, 2.1)
        elif kind == "diamond":
            draw_elongated(4.8, 3.2)
        elif kind == "torpedo":
            draw_elongated(7.2, 3.1, COLOR_AMBER)
        elif kind == "star":
            r = 4.6 * scale
            spin = (b.ttl * 9.0) % math.tau
            for off in (0.0, math.pi * 0.5):
                a = spin + off
                x1, y1 = bx + math.cos(a) * r, by + math.sin(a) * r
                x2, y2 = bx - math.cos(a) * r, by - math.sin(a) * r
                arcade.draw_line(x1, y1, x2, y2, col, max(1.5, 1.8 * scale))
            arcade.draw_circle_filled(bx, by, 2.1 * scale, COLOR_WHITE)
        elif kind == "mine":
            r = b.radius * scale
            for i in range(4):
                a = (i * math.pi * 0.25) + b.ttl * 1.4
                dx, dy = math.cos(a) * (r + 2.8 * scale), math.sin(a) * (r + 2.8 * scale)
                arcade.draw_line(bx - dx, by - dy, bx + dx, by + dy, COLOR_ROSE, max(1, round(scale)))
            arcade.draw_circle_filled(bx, by, r, (55, 25, 15))
            arcade.draw_circle_outline(bx, by, r, col, max(1.5, round(1.5 * scale)))
            pulse_r = (2.2 + 1.1 * abs(math.sin(b.ttl * 7.0))) * scale
            arcade.draw_circle_filled(bx, by, pulse_r, COLOR_ROSE)
        elif kind == "plasma":
            r = b.radius * scale
            arcade.draw_circle_filled(bx, by, r, col)
            arcade.draw_circle_outline(bx, by, r + 1.0 * scale, COLOR_WHITE, max(1, round(0.75 * scale)))
            arcade.draw_circle_filled(bx, by, r * 0.48, COLOR_WHITE)
        else:  # crisp default enemy orb
            r = b.radius * scale
            arcade.draw_circle_filled(bx, by, r + 0.8 * scale, (30, 10, 20))
            arcade.draw_circle_filled(bx, by, r, col)
            arcade.draw_circle_filled(bx, by, r * 0.48, COLOR_WHITE)

    def on_draw(self) -> None:
        self.clear()
        scale, ox, oy = self._viewport_transform()
        pw = LOGICAL_WIDTH * scale
        ph = LOGICAL_HEIGHT * scale
        biome = self.sim.schedule.biome
        bg_color = _hex_to_rgb(biome.palette.get("void", "#070f21"), COLOR_BG)
        star_rgb = _hex_to_rgb(biome.palette.get("stars", "#dbeafe"), (219, 234, 254))

        # Outer letterbox & biome-tinted scaled playfield background
        arcade.draw_lrbt_rectangle_filled(0, self.width, 0, self.height, COLOR_LETTERBOX)
        arcade.draw_lrbt_rectangle_filled(ox, ox + pw, oy, oy + ph, bg_color)

        # Deterministic multi-layer parallax background chunks (stars, planets, asteroids)
        scroll = self.sim.background.scroll_y
        wrap_h = LOGICAL_HEIGHT + 48.0
        for chunk in self.sim.background.visible_chunks():
            chunk_origin = chunk.chunk_index * 360.0
            for star in chunk.stars:
                speed_mult = 0.25 + star.layer * 0.35
                sy = (chunk_origin + star.y - scroll * speed_mult) % wrap_h - 24.0
                sx_s, sy_s, _ = self._to_screen(star.x, sy)
                col = (star_rgb[0], star_rgb[1], star_rgb[2], int(star.alpha * 255))
                radius = max(1.0, star.size * scale * 0.95)
                arcade.draw_circle_filled(sx_s, sy_s, radius, col)

            for prop in chunk.props:
                prop_speed = 0.20 if prop.kind == "planet" else 0.55
                py_log = (chunk_origin + prop.y - scroll * prop_speed) % (LOGICAL_HEIGHT + 240.0) - 120.0
                if -120.0 <= py_log <= LOGICAL_HEIGHT + 120.0:
                    ptex = self._textures.get(f"prop:{prop.kind}")
                    if ptex:
                        px_s, py_s, _ = self._to_screen(prop.x, py_log)
                        size = 96.0 * prop.scale * scale
                        arcade.draw_texture_rect(
                            ptex,
                            arcade.XYWH(px_s, py_s, size, size),
                            pixelated=True,
                        )

        # Pickups (scaled down to 20x20 logical -> 40x40 at 2x, proportional to 48x48 player ship)
        for item in self.sim.pickups:
            ix, iy, _ = self._to_screen(item.x, item.y)
            ptex = self._textures.get(f"pickup:{item.pickup_id}")
            arcade.draw_circle_outline(
                ix,
                iy,
                12.5 * scale,
                (56, 189, 248, 125),
                max(1, round(scale)),
            )
            if ptex:
                arcade.draw_texture_rect(
                    ptex,
                    arcade.XYWH(ix, iy, 20 * scale, 20 * scale),
                    pixelated=True,
                )
            else:
                arcade.draw_circle_filled(ix, iy, 7 * scale, COLOR_AMBER)
                arcade.draw_circle_outline(ix, iy, 9.5 * scale, COLOR_WHITE, max(1, round(scale)))

        # Player (48x48 native sprite -> 96x96 at 2x)
        p = self.sim.player
        px, py, _ = self._to_screen(p.x, p.y)
        tex = self._textures.get("player")
        if tex:
            arcade.draw_texture_rect(
                tex,
                arcade.XYWH(px, py, 48 * scale, 48 * scale),
                pixelated=True,
            )
        else:
            arcade.draw_triangle_filled(
                px,
                py + 16 * scale,
                px - 14 * scale,
                py - 14 * scale,
                px + 14 * scale,
                py - 14 * scale,
                COLOR_CYAN,
            )
        if p.shield_timer > 0.0:
            arcade.draw_circle_outline(px, py, 28 * scale, COLOR_EMERALD, max(2, round(1.5 * scale)))

        # Enemies & telegraphs (drawn at native pixel size x scale: 64x64->128, 128x128->256 at 2x)
        for e in self.sim.enemies:
            ex, ey, _ = self._to_screen(e.x, e.y)
            if e.telegraph_timer > 0.0:
                tx, ty, _ = self._to_screen(
                    e.x + math.cos(e.telegraph_angle) * 320.0,
                    e.y + math.sin(e.telegraph_angle) * 320.0,
                )
                arcade.draw_line(ex, ey, tx, ty, (244, 63, 94, 190), max(1, round(1.5 * scale)))
            etex = self._textures.get(f"{e.archetype_id}:{e.faction}")
            if etex:
                if e.archetype_id == "swarm_drone":
                    w = 40.0 * scale
                    h = 40.0 * scale
                else:
                    w = float(etex.width) * scale
                    h = float(etex.height) * scale
                arcade.draw_texture_rect(
                    etex,
                    arcade.XYWH(ex, ey, w, h),
                    angle=180.0,
                    pixelated=True,
                )
            else:
                arcade.draw_circle_filled(ex, ey, e.radius * scale, COLOR_AMBER)

        # Projectiles (distinct silhouettes, colors, and ship-relative sizes)
        for b in self.sim.projectiles:
            self._draw_projectile(b, scale)

        # Explosion particles & expanding shockwave rings
        for pt in self._particles:
            ratio = max(0.0, pt.life / pt.max_life)
            alpha = int(ratio * 255)
            psx, psy, _ = self._to_screen(pt.x, pt.y)
            col = (pt.color[0], pt.color[1], pt.color[2], alpha)
            if pt.is_ring:
                ring_r = pt.size * (1.0 - ratio * 0.72) * scale
                arcade.draw_circle_outline(psx, psy, max(2.0, ring_r), col, max(1, round(2.0 * scale * ratio)))
            else:
                rad = max(1.0, pt.size * (0.45 + 0.55 * ratio) * scale)
                arcade.draw_circle_filled(psx, psy, rad, col)

        # Boss HP bar
        boss = self.sim.active_boss
        if boss is not None:
            bar_w = 240 * scale
            bar_h = 8 * scale
            bx0 = ox + pw * 0.5 - bar_w * 0.5
            by0 = oy + (LOGICAL_HEIGHT - 48) * scale
            ratio = max(0.0, min(1.0, boss.hp / max(1, boss.max_hp)))
            arcade.draw_lrbt_rectangle_filled(bx0, bx0 + bar_w, by0, by0 + bar_h, COLOR_HP_BG)
            arcade.draw_lrbt_rectangle_filled(bx0, bx0 + bar_w * ratio, by0, by0 + bar_h, COLOR_ROSE)
            self._boss_label.text = f"{'FLAGSHIP' if boss.is_boss else 'CARRIER'} PHASE {boss.phase}/{boss.max_phases}"
            self._boss_label.draw()

        # Cached HUD text
        ctrl_mode = "MOUSE" if self._mouse_control_enabled else "KB/PAD"
        auto_label = "ON" if self._autofire else "OFF"
        diff_label = DIFFICULTY_PROFILES[self.sim.difficulty].label
        self._hud_top.text = f"SCORE {self.sim.score:07d}  x{self.sim.multiplier:.1f}  STAGE {self.sim.stage_index}"
        self._hud_bottom.text = f"{diff_label}  LIVES {p.lives}  BOMBS {p.bombs}  AUTO {auto_label}  {ctrl_mode}"
        self._hud_top.draw()
        self._hud_bottom.draw()

        # State banners
        if self.sim.phase == GamePhase.TITLE:
            self._draw_banner(
                "VOID SQUADRON",
                "PRESS ENTER OR CLICK TO LAUNCH",
                COLOR_AMBER,
                show_difficulty_selector=True,
            )
        elif self.sim.phase == GamePhase.PAUSED:
            self._draw_banner("PAUSED", "PRESS P OR ESC TO RESUME", COLOR_CYAN)
        elif self.sim.phase == GamePhase.STAGE_CLEAR:
            self._draw_banner("STAGE CLEAR", f"ENTERING SECTOR {self.sim.stage_index + 1}", COLOR_EMERALD)
        elif self.sim.phase == GamePhase.GAME_OVER:
            self._draw_banner(
                "GAME OVER",
                f"SCORE {self.sim.score:07d} — ENTER OR CLICK",
                COLOR_FUCHSIA,
                show_difficulty_selector=True,
            )


def run_game(seed: int = 1987, difficulty: str = "arcade", smoke_frames: int = 0) -> None:
    VoidSquadronWindow(seed=seed, difficulty=difficulty, smoke_frames=smoke_frames)
    arcade.run()
