"""Arcade 3.3.3 graphical window, input adapter (keyboard + gamepad), and nearest-neighbor renderer."""

from __future__ import annotations

import math
from pathlib import Path

import arcade
import arcade.color

from void_squadron.audio.cache import SFX_NAMES, ensure_audio_cache
from void_squadron.core.constants import FIXED_DT, LOGICAL_HEIGHT, LOGICAL_WIDTH, MAX_CATCHUP_STEPS
from void_squadron.core.events import EventKind
from void_squadron.core.state import Difficulty, GamePhase, GameSimulation
from void_squadron.entities import InputFrame
from void_squadron.persistence.store import (
    HighScoreEntry,
    load_high_scores,
    load_settings,
    save_high_scores,
    save_settings,
)

ASSETS_ROOT = Path(__file__).resolve().parent.parent / "assets"


class VoidSquadronWindow(arcade.Window):
    """Resizable desktop window rendering the 480x720 logical playfield with integer-friendly letterboxing."""

    def __init__(self, seed: int = 1987, difficulty: str = "arcade", smoke_frames: int = 0) -> None:
        super().__init__(
            width=LOGICAL_WIDTH,
            height=LOGICAL_HEIGHT,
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
        self._textures: dict[str, arcade.Texture] = {}
        self._sfx: dict[str, list[arcade.Sound]] = {}
        self._controller = None
        self._init_gamepad()
        self._init_audio()
        self._load_textures()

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

        fire = self._autofire or arcade.key.SPACE in self._keys or arcade.key.J in self._keys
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
        if symbol in (arcade.key.SHIFT, arcade.key.LSHIFT, arcade.key.K):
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

    def on_key_release(self, symbol: int, modifiers: int) -> None:
        self._keys.discard(symbol)

    def on_update(self, delta_time: float) -> None:
        self._accumulator += min(delta_time, FIXED_DT * MAX_CATCHUP_STEPS)
        steps = 0
        while self._accumulator >= FIXED_DT and steps < MAX_CATCHUP_STEPS:
            self.sim.step(self._build_input(), FIXED_DT)
            self._accumulator -= FIXED_DT
            steps += 1
        self._drain_events()
        self._frame_count += 1
        if self.smoke_frames and self._frame_count >= self.smoke_frames:
            self.close()

    def _drain_events(self) -> None:
        for ev in self.sim.events.drain():
            if ev.kind == EventKind.GAME_OVER:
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

    def on_draw(self) -> None:
        self.clear()
        arcade.draw_lrbt_rectangle_filled(0, self.width, 0, self.height, (7, 15, 33))

        # Draw deterministic star chunks
        for chunk in self.sim.background.visible_chunks():
            base_y = chunk.chunk_index * 360.0 - self.sim.background.scroll_y
            for star in chunk.stars:
                sy = (base_y + star.y) % (LOGICAL_HEIGHT + 24.0)
                col = (219, 234, 254, int(star.alpha * 255))
                arcade.draw_circle_filled(star.x, sy, star.size, col)

        # Player
        p = self.sim.player
        tex = self._textures.get("player")
        if tex:
            arcade.draw_texture_rect(tex, arcade.XYWH(p.x, p.y, 48, 48))
        else:
            arcade.draw_triangle_filled(p.x, p.y + 16, p.x - 14, p.y - 14, p.x + 14, p.y - 14, arcade.color.CYAN)
        if p.shield_timer > 0.0:
            arcade.draw_circle_outline(p.x, p.y, 26, arcade.color.EMERALD, 2)

        # Enemies and telegraph warnings
        for e in self.sim.enemies:
            if e.telegraph_timer > 0.0:
                tx = e.x + math.cos(e.telegraph_angle) * 320.0
                ty = e.y + math.sin(e.telegraph_angle) * 320.0
                arcade.draw_line(e.x, e.y, tx, ty, (244, 63, 94, 180), 2)
            etex = self._textures.get(f"{e.archetype_id}:{e.faction}")
            size = e.radius * 2.2
            if etex:
                arcade.draw_texture_rect(etex, arcade.XYWH(e.x, e.y, size, size))
            else:
                arcade.draw_circle_filled(e.x, e.y, e.radius, arcade.color.AMBER)

        # Projectiles
        for b in self.sim.projectiles:
            color = arcade.color.CYAN if b.from_player else arcade.color.ROSE
            arcade.draw_circle_filled(b.x, b.y, b.radius, color)

        # HUD
        arcade.draw_text(
            f"SCORE {self.sim.score:07d}  x{self.sim.multiplier:.1f}  STAGE {self.sim.stage_index}",
            12,
            LOGICAL_HEIGHT - 24,
            arcade.color.WHITE,
            12,
        )
        arcade.draw_text(
            f"LIVES {p.lives}  BOMBS {p.bombs}  SEED {self.sim.seed}",
            12,
            12,
            arcade.color.LIGHT_GRAY,
            11,
        )
        if self.sim.phase == GamePhase.TITLE:
            arcade.draw_text(
                "VOID SQUADRON — PRESS ENTER",
                LOGICAL_WIDTH * 0.5,
                LOGICAL_HEIGHT * 0.5,
                arcade.color.AMBER,
                16,
                anchor_x="center",
            )


def run_game(seed: int = 1987, difficulty: str = "arcade", smoke_frames: int = 0) -> None:
    VoidSquadronWindow(seed=seed, difficulty=difficulty, smoke_frames=smoke_frames)
    arcade.run()
