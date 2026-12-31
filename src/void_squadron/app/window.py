"""Arcade 3.3.3 graphical window with sci-fi pixel HUD, icon gauges, rich parallax space, and attract/auto-play."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import arcade

from void_squadron.audio.cache import SFX_NAMES, ensure_audio_cache, music_stem_specs
from void_squadron.audio.playlist import (
    discover_ogg_tracks,
    format_track_label,
    next_track_index,
)
from void_squadron.core.constants import (
    FIXED_DT,
    LOGICAL_HEIGHT,
    LOGICAL_WIDTH,
    MAX_CATCHUP_STEPS,
    MAX_LIVES,
    MAX_BOMBS,
    MAX_PARTICLES,
    MINE_BLAST_RADIUS,
    MINE_FADE_SECONDS,
    MINE_PRIME_SECONDS,
    PLAYER_DEATH_FADE_SECONDS,
    PLAYER_HITBOX_RADIUS,
    SAFE_MARGIN_X,
)
from void_squadron.core.events import EventKind
from void_squadron.core.state import (
    DIFFICULTY_ORDER,
    DIFFICULTY_PROFILES,
    STAGE_CLEAR_COLLECT_SECONDS,
    STAGE_CLEAR_DURATION,
    Difficulty,
    GamePhase,
    GameSimulation,
)
from void_squadron.core.telemetry import (
    ReplayBundle,
    TelemetryRecorder,
    compute_threat_metrics,
    load_replay,
)
from void_squadron.entities import InputFrame, ProjectileEntity
from void_squadron.generation.planet_tex import generate_terrestrial_planet_rgba
from void_squadron.rendering import BackgroundRenderer
from void_squadron.rendering.sprite_manifest import (
    ENEMY_DESTRUCTION_SPECS,
    ENEMY_ENGINE_SPECS,
    ENEMY_PROJECTILE_SPECS,
    LARGE_SHIP_CLASSES,
    PICKUP_FPS,
    PICKUP_FRAME_COUNT,
    PICKUP_FRAME_SIZE,
    PLAYER_ENGINE_BASE_PATHS,
    PLAYER_ENGINE_FX_SPECS,
    PLAYER_HULL_PATHS,
    PLAYER_PROJECTILE_SPECS,
    PLAYER_SHIELD_SPECS,
    PLAYER_WEAPON_SPECS,
    PROJECTILE_SPRITE_DRAW_DIMS,
    SpriteStripSpec,
    projectile_draw_angle_deg,
    resolve_player_hull_key,
    resolve_player_weapon_key,
    resolve_projectile_sprite_key,
    ship_class_for_archetype,
)
from void_squadron.persistence.store import (
    HighScoreEntry,
    load_high_scores,
    load_settings,
    save_high_scores,
    save_settings,
)
from void_squadron.systems.autopilot import AutopilotAgent, get_policy

ASSETS_ROOT = Path(__file__).resolve().parent.parent / "assets"
DEFAULT_WINDOW_SCALE = 2

# Explicit RGBA palette (avoids relying on optional arcade.color names)
COLOR_BG = (7, 15, 33)
COLOR_LETTERBOX = (3, 7, 18)
COLOR_WHITE = (248, 250, 252)
COLOR_MUTED = (148, 163, 184)
COLOR_DIM = (71, 85, 105)
COLOR_CYAN = (56, 189, 248)
COLOR_AMBER = (245, 158, 11)
COLOR_AMBER_DARK = (120, 53, 15)
COLOR_GOLD = (250, 204, 21)
COLOR_ROSE = (244, 63, 94)
COLOR_EMERALD = (52, 211, 153)
COLOR_FUCHSIA = (232, 121, 249)
COLOR_HP_BG = (30, 41, 59)

DIFFICULTY_COLORS: dict[Difficulty, tuple[int, int, int]] = {
    Difficulty.CASUAL: COLOR_EMERALD,
    Difficulty.ARCADE: COLOR_CYAN,
    Difficulty.VETERAN: COLOR_ROSE,
}

# Logical layout of start-screen buttons
DIFF_BTN_Y = LOGICAL_HEIGHT * 0.5 - 22.0
DIFF_BTN_W = 108.0
DIFF_BTN_H = 30.0
DIFF_BTN_GAP = 118.0

AUTO_BTN_Y = LOGICAL_HEIGHT * 0.5 - 86.0
AUTO_BTN_W = 186.0
AUTO_BTN_H = 26.0

MUSIC_BTN_Y = LOGICAL_HEIGHT * 0.5 - 118.0
MUSIC_BTN_W = 228.0
MUSIC_BTN_H = 24.0

AUDIO_BGM_Y = LOGICAL_HEIGHT * 0.5 - 148.0
AUDIO_FX_Y = LOGICAL_HEIGHT * 0.5 - 172.0
AUDIO_ROW_HALF_W = 104.0
AUDIO_STEP_BTN_HALF_W = 14.0
AUDIO_STEP_BTN_HALF_H = 9.0
AUDIO_MINUS_X = LOGICAL_WIDTH * 0.5 + 10.0
AUDIO_PLUS_X = LOGICAL_WIDTH * 0.5 + 90.0
AUDIO_VOL_STEP = 0.05

NEXT_TRACK_BTN_X = LOGICAL_WIDTH - 54.0
NEXT_TRACK_BTN_Y = LOGICAL_HEIGHT - 54.0
NEXT_TRACK_BTN_W = 88.0
NEXT_TRACK_BTN_H = 18.0

MAX_DEATH_ANIMS = 40

# Sci-fi pixel fonts bundled directly with Arcade 3.3 (plus crisp fallbacks)
TITLE_FONT_CHAIN: tuple[str, ...] = (
    "Kenney Future",
    "Kenney Pixel Square",
    "Press Start 2P",
    "VT323",
    "DejaVu Sans Mono",
    "Courier New",
)
SCORE_FONT_CHAIN: tuple[str, ...] = (
    "Kenney Pixel Square",
    "Kenney Future Narrow",
    "Kenney Future",
    "Press Start 2P",
    "DejaVu Sans Mono",
    "Courier New",
)
HUD_FONT_CHAIN: tuple[str, ...] = (
    "Kenney Future Narrow",
    "Kenney Pixel",
    "JetBrains Mono",
    "DejaVu Sans Mono",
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
    is_implosion: bool = False


@dataclass(slots=True)
class DeathAnim:
    x: float
    y: float
    size: float
    frames: list[arcade.Texture]
    age: float
    fps: float
    angle: float = 180.0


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

    def __init__(
        self,
        seed: int = 1987,
        difficulty: str = "arcade",
        smoke_frames: int = 0,
        autoplay: bool = False,
        autopilot_profile: str = "arcade_player",
        autopilot_noise: float = 0.0,
        record_dir: str | None = None,
        sample_every: int = 10,
        replay_path: str | None = None,
        music_source: str | None = None,
    ) -> None:
        super().__init__(
            width=LOGICAL_WIDTH * DEFAULT_WINDOW_SCALE,
            height=LOGICAL_HEIGHT * DEFAULT_WINDOW_SCALE,
            title="Void Squadron",
            resizable=True,
        )
        self.settings = load_settings()
        self.high_scores = load_high_scores()
        self._best_score = self.high_scores.entries[0].score if self.high_scores.entries else 0
        self._record_dir: Path | None = Path(record_dir) if record_dir else None
        self._sample_every = max(1, sample_every)
        self._run_counter = 0
        self._recorder: TelemetryRecorder | None = None

        self._autopilot_policy = get_policy(autopilot_profile)
        self._autopilot_noise = max(0.0, autopilot_noise)
        self._autopilot_agent = AutopilotAgent(
            self._autopilot_policy, noise=self._autopilot_noise, noise_seed=seed
        )
        self._attract_agent = AutopilotAgent("oracle_probe", noise=0.0, noise_seed=seed + 77)

        self._debug_overlay = False
        self._replay_bundle: ReplayBundle | None = None
        self._replay_checkpoints: dict[int, str] = {}
        self._replay_cursor = 0
        self._replay_paused = False
        self._replay_speed = 1.0
        self._replay_mismatch: str | None = None
        self._replay_hit_banner: str | None = None
        self._replay_last_hit_pos: tuple[float, float] | None = None

        self.sim = GameSimulation(seed=seed, difficulty=Difficulty(difficulty))
        self._attract_sim = GameSimulation(seed=seed + 77, difficulty=Difficulty(difficulty))
        self._attract_sim.start_run()
        self._attract_restart_timer = 0.0
        self._autoplay_active = False
        self._autoplay_restart_timer = 0.0

        self.smoke_frames = smoke_frames
        self._frame_count = 0
        self._elapsed = 0.0
        self._accumulator = 0.0
        self._keys: set[int] = set()
        self._autofire = self.settings.autofire
        self._roll_pressed = False
        self._mouse_control_enabled = False
        self._mouse_firing = False
        self._mouse_target: tuple[float, float] | None = None
        self._textures: dict[str, arcade.Texture] = {}
        self._player_hulls: dict[str, arcade.Texture] = {}
        self._player_engine_base: dict[str, arcade.Texture] = {}
        self._player_engine_fx: dict[tuple[str, str], list[arcade.Texture]] = {}
        self._player_shields: dict[str, list[arcade.Texture]] = {}
        self._player_invuln_frames: list[arcade.Texture] = []
        self._player_weapon_frames: dict[str, list[arcade.Texture]] = {}
        self._projectile_frames: dict[str, tuple[SpriteStripSpec, list[arcade.Texture]]] = {}
        self._enemy_engine_frames: dict[
            tuple[str, str], tuple[SpriteStripSpec, list[arcade.Texture]]
        ] = {}
        self._enemy_destruction_frames: dict[
            tuple[str, str], tuple[SpriteStripSpec, list[arcade.Texture]]
        ] = {}
        self._pickup_frames: dict[str, list[arcade.Texture]] = {}
        self._death_anims: list[DeathAnim] = []
        self._player_weapon_anim_time: float = -1.0
        self._player_rocket_anim_time: float = -1.0
        self._bomb_mount_anim_time: float = -1.0
        self._last_player_weapon: str = "primary_laser"
        self._sfx: dict[str, list[arcade.Sound]] = {}
        self._music: dict[str, arcade.Sound] = {}
        self._proc_track_keys: list[str] = []
        self._proc_track_offset: int = 0
        self._external_track_paths: list[Path] = discover_ogg_tracks()
        self._external_track_sounds: dict[Path, arcade.Sound] = {}
        self._external_track_index: int = 0
        if music_source == "ogg":
            self._use_external_music = bool(self._external_track_paths)
        elif music_source == "procedural":
            self._use_external_music = False
        else:
            self._use_external_music = bool(
                self.settings.use_external_music and self._external_track_paths
            )
        self._music_player: object | None = None
        self._music_track_key: str | None = None
        self._music_last_vol: float = -1.0
        self._toast_text_str: str = ""
        self._toast_timer: float = 0.0
        self._toast_color: tuple[int, int, int] = COLOR_EMERALD
        self._particles: list[Particle] = []
        self._fx_rng = random.Random(seed ^ 0x5EED_CAFE)
        self._controller = None
        self.bg_renderer = BackgroundRenderer(self.ctx, self._textures)
        self._init_gamepad()
        self._init_audio()
        self._load_textures()
        self._init_text_objects()
        self._layout_text_objects()

        if replay_path:
            self._start_replay(Path(replay_path))
        elif autoplay:
            self._start_autoplay()
        self._sync_music(self._active_sim())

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

    def _active_sim(self) -> GameSimulation:
        if self._replay_bundle is not None:
            return self.sim
        if self.sim.phase == GamePhase.TITLE and not self._autoplay_active:
            return self._attract_sim
        return self.sim

    def _attach_recorder(self, policy_name: str, policy_meta: dict[str, object]) -> None:
        self._finalize_recorder("restarted")
        if self._record_dir is None:
            self.sim.recorder = None
            return
        self._run_counter += 1
        run_id = f"{self.sim.difficulty.value}_{policy_name}_s{self.sim.seed}_r{self._run_counter}"
        rec = TelemetryRecorder(
            output_dir=self._record_dir,
            run_id=run_id,
            sample_every=self._sample_every,
            policy_name=policy_name,
            policy_meta=policy_meta,
        )
        self._recorder = rec
        self.sim.recorder = rec

    def _finalize_recorder(self, outcome: str) -> None:
        if self._recorder is None:
            return
        self._recorder = None
        if self.sim.recorder is not None:
            self.sim.finalize_recording(outcome)
            self.sim.recorder = None

    def _start_replay(self, path: Path) -> None:
        self._finalize_recorder("aborted_for_replay")
        bundle = load_replay(path)
        self._replay_bundle = bundle
        self._replay_checkpoints = dict(bundle.checkpoints)
        self._replay_cursor = 0
        self._replay_paused = False
        self._replay_speed = 1.0
        self._replay_mismatch = None
        self._replay_hit_banner = None
        self._replay_last_hit_pos = None
        self._autoplay_active = False
        self._particles.clear()
        self._death_anims.clear()
        self._player_weapon_anim_time = -1.0
        self._player_rocket_anim_time = -1.0
        self._bomb_mount_anim_time = -1.0

        meta = bundle.metadata
        rep_seed = int(meta.get("seed", self.sim.seed))
        rep_diff = str(meta.get("difficulty", self.sim.difficulty.value))
        self.sim = GameSimulation(seed=rep_seed, difficulty=Difficulty(rep_diff))
        expected_hash = str(meta.get("content_hash", ""))
        if expected_hash and expected_hash != self.sim.content.content_hash:
            self._replay_mismatch = "CONTENT HASH MISMATCH"
        self.sim.start_run()

    def _step_replay_once(self) -> None:
        bundle = self._replay_bundle
        if bundle is None or self._replay_cursor >= len(bundle.inputs):
            return
        inp = bundle.inputs[self._replay_cursor]
        self._replay_cursor += 1
        self.sim.step(inp, FIXED_DT)
        expected = self._replay_checkpoints.get(self.sim.tick)
        if expected is not None and self.sim.state_hash() != expected:
            self._replay_mismatch = f"DESYNC AT TICK {self.sim.tick}"
        self._drain_events(self.sim, silent=False, record_score=False)
        if self.sim.phase == GamePhase.GAME_OVER:
            self._replay_paused = True

    def _restart_attract(self) -> None:
        self._attract_sim = GameSimulation(
            seed=(self.sim.seed + 77 + self._frame_count) % 99999,
            difficulty=self.sim.difficulty,
        )
        self._attract_agent.reset()
        self._attract_sim.start_run()
        self._attract_restart_timer = 0.0
        self._particles.clear()
        self._death_anims.clear()
        self._player_weapon_anim_time = -1.0
        self._player_rocket_anim_time = -1.0
        self._bomb_mount_anim_time = -1.0

    def _start_player_run(self) -> None:
        self._replay_bundle = None
        self._replay_mismatch = None
        self._replay_hit_banner = None
        self._replay_last_hit_pos = None
        self._autoplay_active = False
        self._autoplay_restart_timer = 0.0
        self._particles.clear()
        self._death_anims.clear()
        self._player_weapon_anim_time = -1.0
        self._player_rocket_anim_time = -1.0
        self._bomb_mount_anim_time = -1.0
        self._attach_recorder("human", {"source": "graphical"})
        self.sim.start_run()

    def _start_autoplay(self) -> None:
        self._replay_bundle = None
        self._replay_mismatch = None
        self._replay_hit_banner = None
        self._replay_last_hit_pos = None
        self._autoplay_active = True
        self._autoplay_restart_timer = 0.0
        self._particles.clear()
        self._death_anims.clear()
        self._player_weapon_anim_time = -1.0
        self._player_rocket_anim_time = -1.0
        self._bomb_mount_anim_time = -1.0
        self._autopilot_agent.reset()
        self._attach_recorder(
            self._autopilot_policy.name,
            self._autopilot_policy.to_meta(noise=self._autopilot_noise),
        )
        self.sim.start_run()

    def _return_to_title(self) -> None:
        self._finalize_recorder("exited_to_title")
        self._replay_bundle = None
        self._replay_mismatch = None
        self._replay_hit_banner = None
        self._replay_last_hit_pos = None
        self._autoplay_active = False
        self._autoplay_restart_timer = 0.0
        self.sim.phase = GamePhase.TITLE
        self._restart_attract()

    def on_close(self) -> None:
        self._stop_music()
        self._finalize_recorder("window_closed")
        super().on_close()

    def _init_text_objects(self) -> None:
        """Pre-allocate cached arcade.Text objects using bundled sci-fi pixel fonts."""
        # Top arcade header labels & numeric displays
        self._lbl_score = arcade.Text(
            text="SCORE", x=16, y=self.height - 10, color=COLOR_AMBER,
            font_size=9, font_name=HUD_FONT_CHAIN, anchor_x="left", anchor_y="top",
        )
        self._val_score = arcade.Text(
            text="0000000", x=16, y=self.height - 26, color=COLOR_WHITE,
            font_size=16, font_name=SCORE_FONT_CHAIN, bold=True, anchor_x="left", anchor_y="top",
        )
        self._val_mult = arcade.Text(
            text="", x=150, y=self.height - 30, color=COLOR_EMERALD,
            font_size=10, font_name=SCORE_FONT_CHAIN, anchor_x="left", anchor_y="top",
        )
        self._val_next_1up = arcade.Text(
            text="1UP 100,000", x=16, y=self.height - 46, color=COLOR_GOLD,
            font_size=8, font_name=HUD_FONT_CHAIN, anchor_x="left", anchor_y="top",
        )

        self._lbl_stage = arcade.Text(
            text="STAGE", x=self.width * 0.5, y=self.height - 10, color=COLOR_CYAN,
            font_size=9, font_name=HUD_FONT_CHAIN, anchor_x="center", anchor_y="top",
        )
        self._val_stage = arcade.Text(
            text="01", x=self.width * 0.5, y=self.height - 26, color=COLOR_WHITE,
            font_size=16, font_name=SCORE_FONT_CHAIN, bold=True, anchor_x="center", anchor_y="top",
        )
        self._val_diff_hud = arcade.Text(
            text="ARCADE", x=self.width * 0.5, y=self.height - 46, color=COLOR_CYAN,
            font_size=8, font_name=HUD_FONT_CHAIN, anchor_x="center", anchor_y="top",
        )

        self._lbl_high = arcade.Text(
            text="HIGH", x=self.width - 16, y=self.height - 10, color=COLOR_GOLD,
            font_size=9, font_name=HUD_FONT_CHAIN, anchor_x="right", anchor_y="top",
        )
        self._val_high = arcade.Text(
            text="0000000", x=self.width - 16, y=self.height - 26, color=COLOR_GOLD,
            font_size=16, font_name=SCORE_FONT_CHAIN, bold=True, anchor_x="right", anchor_y="top",
        )

        self._hud_center_bottom = arcade.Text(
            text="", x=self.width * 0.5, y=14, color=COLOR_MUTED,
            font_size=9, font_name=HUD_FONT_CHAIN, anchor_x="center", anchor_y="bottom",
        )

        # Banners & start-screen controls
        self._title_shadow = arcade.Text(
            text="VOID SQUADRON", x=self.width * 0.5 + 4, y=self.height * 0.62 - 4,
            color=COLOR_AMBER_DARK, font_size=36, font_name=TITLE_FONT_CHAIN,
            bold=True, anchor_x="center", anchor_y="center",
        )
        self._title_main = arcade.Text(
            text="VOID SQUADRON", x=self.width * 0.5, y=self.height * 0.62,
            color=COLOR_AMBER, font_size=36, font_name=TITLE_FONT_CHAIN,
            bold=True, anchor_x="center", anchor_y="center",
        )
        self._attract_tag = arcade.Text(
            text="ATTRACT MODE · LIVE DEMO", x=self.width * 0.5, y=self.height * 0.80,
            color=COLOR_CYAN, font_size=10, font_name=HUD_FONT_CHAIN,
            anchor_x="center", anchor_y="center",
        )
        self._banner_sub = arcade.Text(
            text="PRESS ENTER OR CLICK TO LAUNCH", x=self.width * 0.5, y=self.height * 0.54,
            color=COLOR_CYAN, font_size=13, font_name=TITLE_FONT_CHAIN,
            anchor_x="center", anchor_y="center",
        )
        self._banner_hint = arcade.Text(
            text="", x=self.width * 0.5, y=self.height * 0.30,
            color=COLOR_MUTED, font_size=10, font_name=HUD_FONT_CHAIN,
            anchor_x="center", anchor_y="center",
        )
        self._boss_label = arcade.Text(
            text="", x=self.width * 0.5, y=self.height - 76,
            color=COLOR_ROSE, font_size=10, font_name=TITLE_FONT_CHAIN,
            bold=True, anchor_x="center", anchor_y="top",
        )
        self._diff_heading = arcade.Text(
            text="SELECT DIFFICULTY", x=self.width * 0.5, y=self.height * 0.51,
            color=COLOR_MUTED, font_size=10, font_name=HUD_FONT_CHAIN,
            bold=True, anchor_x="center", anchor_y="center",
        )
        self._diff_labels: dict[Difficulty, arcade.Text] = {
            diff: arcade.Text(
                text=DIFFICULTY_PROFILES[diff].label,
                x=self.width * 0.5, y=self.height * 0.47,
                color=DIFFICULTY_COLORS[diff], font_size=12, font_name=TITLE_FONT_CHAIN,
                bold=True, anchor_x="center", anchor_y="center",
            )
            for diff in DIFFICULTY_ORDER
        }
        self._diff_tagline = arcade.Text(
            text="", x=self.width * 0.5, y=self.height * 0.42,
            color=COLOR_CYAN, font_size=10, font_name=HUD_FONT_CHAIN,
            anchor_x="center", anchor_y="center",
        )
        self._autoplay_btn_label = arcade.Text(
            text="AUTO-PLAY MODE [E]", x=self.width * 0.5, y=self.height * 0.36,
            color=COLOR_GOLD, font_size=10, font_name=TITLE_FONT_CHAIN,
            bold=True, anchor_x="center", anchor_y="center",
        )
        self._music_btn_label = arcade.Text(
            text="MUSIC: PROCEDURAL [U]", x=self.width * 0.5, y=self.height * 0.32,
            color=COLOR_CYAN, font_size=9, font_name=HUD_FONT_CHAIN,
            bold=True, anchor_x="center", anchor_y="center",
        )
        self._next_track_btn_label = arcade.Text(
            text="♪ NEXT [N]", x=self.width - 54, y=self.height - 54,
            color=COLOR_CYAN, font_size=8, font_name=HUD_FONT_CHAIN,
            bold=True, anchor_x="center", anchor_y="center",
        )
        self._audio_bgm_label = arcade.Text(
            text="BGM", x=self.width * 0.5 - 78, y=self.height * 0.29,
            color=COLOR_CYAN, font_size=8, font_name=HUD_FONT_CHAIN,
            bold=True, anchor_x="left", anchor_y="center",
        )
        self._audio_bgm_val = arcade.Text(
            text="61%", x=self.width * 0.5 + 50, y=self.height * 0.29,
            color=COLOR_WHITE, font_size=8, font_name=SCORE_FONT_CHAIN,
            anchor_x="center", anchor_y="center",
        )
        self._audio_fx_label = arcade.Text(
            text="FX", x=self.width * 0.5 - 78, y=self.height * 0.26,
            color=COLOR_AMBER, font_size=8, font_name=HUD_FONT_CHAIN,
            bold=True, anchor_x="left", anchor_y="center",
        )
        self._audio_fx_val = arcade.Text(
            text="80%", x=self.width * 0.5 + 50, y=self.height * 0.26,
            color=COLOR_WHITE, font_size=8, font_name=SCORE_FONT_CHAIN,
            anchor_x="center", anchor_y="center",
        )
        self._audio_btn_glyphs: dict[str, arcade.Text] = {
            k: arcade.Text(
                text="-" if k.endswith("minus") else "+",
                x=0, y=0, color=COLOR_WHITE, font_size=9,
                font_name=HUD_FONT_CHAIN, bold=True,
                anchor_x="center", anchor_y="center",
            )
            for k in ("bgm_minus", "bgm_plus", "fx_minus", "fx_plus")
        }
        self._high_scores_heading = arcade.Text(
            text="TOP HISTORIC SCORES", x=self.width * 0.5, y=self.height * 0.19,
            color=COLOR_GOLD, font_size=8, font_name=HUD_FONT_CHAIN,
            bold=True, anchor_x="center", anchor_y="center",
        )
        self._high_score_rows: list[arcade.Text] = [
            arcade.Text(
                text="", x=self.width * 0.5, y=self.height * 0.15,
                color=COLOR_WHITE, font_size=7, font_name=HUD_FONT_CHAIN,
                anchor_x="center", anchor_y="center",
            )
            for _ in range(5)
        ]
        self._debug_hud_text = arcade.Text(
            text="", x=16, y=self.height - 64,
            color=COLOR_EMERALD, font_size=9, font_name=HUD_FONT_CHAIN,
            anchor_x="left", anchor_y="top", multiline=True, width=260,
        )
        self._debug_warn_text = arcade.Text(
            text="", x=self.width * 0.5, y=self.height - 96,
            color=COLOR_ROSE, font_size=10, font_name=TITLE_FONT_CHAIN,
            bold=True, anchor_x="center", anchor_y="top",
        )
        self._debug_entity_text = arcade.Text(
            text="", x=0, y=0,
            color=COLOR_GOLD, font_size=8, font_name=HUD_FONT_CHAIN,
            anchor_x="center", anchor_y="bottom",
        )
        self._toast_banner = arcade.Text(
            text="", x=self.width * 0.5, y=self.height * 0.72,
            color=COLOR_EMERALD, font_size=13, font_name=TITLE_FONT_CHAIN,
            bold=True, anchor_x="center", anchor_y="center",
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

    def _hit_test_autoplay_button(self, lx: float, ly: float) -> bool:
        return (
            abs(lx - LOGICAL_WIDTH * 0.5) <= AUTO_BTN_W * 0.5 + 4.0
            and abs(ly - AUTO_BTN_Y) <= AUTO_BTN_H * 0.5 + 4.0
        )

    def _hit_test_music_button(self, lx: float, ly: float) -> bool:
        return (
            abs(lx - LOGICAL_WIDTH * 0.5) <= MUSIC_BTN_W * 0.5 + 4.0
            and abs(ly - MUSIC_BTN_Y) <= MUSIC_BTN_H * 0.5 + 4.0
        )

    def _hit_test_next_track_button(self, lx: float, ly: float) -> bool:
        return (
            abs(lx - NEXT_TRACK_BTN_X) <= NEXT_TRACK_BTN_W * 0.5 + 4.0
            and abs(ly - NEXT_TRACK_BTN_Y) <= NEXT_TRACK_BTN_H * 0.5 + 4.0
        )

    def _hit_test_volume_control(self, lx: float, ly: float) -> tuple[str, float] | None:
        for channel, row_y in (("music", AUDIO_BGM_Y), ("sfx", AUDIO_FX_Y)):
            if abs(ly - row_y) <= AUDIO_STEP_BTN_HALF_H + 3.0:
                if abs(lx - AUDIO_MINUS_X) <= AUDIO_STEP_BTN_HALF_W + 4.0:
                    return (channel, -AUDIO_VOL_STEP)
                if abs(lx - AUDIO_PLUS_X) <= AUDIO_STEP_BTN_HALF_W + 4.0:
                    return (channel, AUDIO_VOL_STEP)
        return None

    def _layout_text_objects(self) -> None:
        scale, ox, oy = self._viewport_transform()
        cx = ox + LOGICAL_WIDTH * scale * 0.5
        cy = oy + LOGICAL_HEIGHT * scale * 0.5
        top_y = oy + (LOGICAL_HEIGHT - 8) * scale
        val_y = oy + (LOGICAL_HEIGHT - 19) * scale
        lbl_sz = max(8, round(4.8 * scale))
        val_sz = max(12, round(9.6 * scale))

        # Top 3-column arcade header
        self._lbl_score.x = ox + 10 * scale
        self._lbl_score.y = top_y
        self._lbl_score.font_size = lbl_sz
        self._val_score.x = ox + 10 * scale
        self._val_score.y = val_y
        self._val_score.font_size = val_sz
        self._val_mult.x = ox + 128 * scale
        self._val_mult.y = val_y - 3 * scale
        self._val_mult.font_size = max(8, round(6.2 * scale))
        self._val_next_1up.x = ox + 10 * scale
        self._val_next_1up.y = oy + (LOGICAL_HEIGHT - 36) * scale
        self._val_next_1up.font_size = max(7, round(4.2 * scale))

        self._lbl_stage.x = cx
        self._lbl_stage.y = top_y
        self._lbl_stage.font_size = lbl_sz
        self._val_stage.x = cx
        self._val_stage.y = val_y
        self._val_stage.font_size = val_sz
        self._val_diff_hud.x = cx
        self._val_diff_hud.y = oy + (LOGICAL_HEIGHT - 36) * scale
        self._val_diff_hud.font_size = max(7, round(4.4 * scale))

        self._lbl_high.x = ox + (LOGICAL_WIDTH - 10) * scale
        self._lbl_high.y = top_y
        self._lbl_high.font_size = lbl_sz
        self._val_high.x = ox + (LOGICAL_WIDTH - 10) * scale
        self._val_high.y = val_y
        self._val_high.font_size = val_sz

        self._hud_center_bottom.x = cx
        self._hud_center_bottom.y = oy + 11 * scale
        self._hud_center_bottom.font_size = max(8, round(4.8 * scale))

        title_size = max(16, round(18.5 * scale))
        self._title_shadow.x = cx + 2 * scale
        self._title_shadow.y = cy + 86 * scale - 2 * scale
        self._title_shadow.font_size = title_size

        self._title_main.x = cx
        self._title_main.y = cy + 86 * scale
        self._title_main.font_size = title_size

        self._attract_tag.x = cx
        self._attract_tag.y = oy + (LOGICAL_HEIGHT - 64) * scale
        self._attract_tag.font_size = max(8, round(5.2 * scale))

        self._banner_sub.x = cx
        self._banner_sub.y = cy + 36 * scale
        self._banner_sub.font_size = max(9, round(6.8 * scale))

        self._diff_heading.x = cx
        self._diff_heading.y = cy + 6 * scale
        self._diff_heading.font_size = max(8, round(5.0 * scale))

        btn_font = max(8, round(5.8 * scale))
        for diff in DIFFICULTY_ORDER:
            lx, ly = self._difficulty_button_center(diff)
            sx, sy, _ = self._to_screen(lx, ly)
            lbl = self._diff_labels[diff]
            lbl.x = sx
            lbl.y = sy
            lbl.font_size = btn_font

        self._diff_tagline.x = cx
        self._diff_tagline.y = cy - 54 * scale
        self._diff_tagline.font_size = max(8, round(4.9 * scale))

        ax, ay, _ = self._to_screen(LOGICAL_WIDTH * 0.5, AUTO_BTN_Y)
        self._autoplay_btn_label.x = ax
        self._autoplay_btn_label.y = ay
        self._autoplay_btn_label.font_size = max(8, round(5.5 * scale))

        mx, my, _ = self._to_screen(LOGICAL_WIDTH * 0.5, MUSIC_BTN_Y)
        self._music_btn_label.x = mx
        self._music_btn_label.y = my
        self._music_btn_label.font_size = max(7, round(4.6 * scale))

        nx, ny, _ = self._to_screen(NEXT_TRACK_BTN_X, NEXT_TRACK_BTN_Y)
        self._next_track_btn_label.x = nx
        self._next_track_btn_label.y = ny
        self._next_track_btn_label.font_size = max(7, round(4.1 * scale))

        lbl_x, bgm_y, _ = self._to_screen(LOGICAL_WIDTH * 0.5 - 92.0, AUDIO_BGM_Y)
        _, fx_y, _ = self._to_screen(LOGICAL_WIDTH * 0.5 - 92.0, AUDIO_FX_Y)
        val_x, _, _ = self._to_screen((AUDIO_MINUS_X + AUDIO_PLUS_X) * 0.5, AUDIO_BGM_Y)
        minus_x, _, _ = self._to_screen(AUDIO_MINUS_X, AUDIO_BGM_Y)
        plus_x, _, _ = self._to_screen(AUDIO_PLUS_X, AUDIO_BGM_Y)
        vol_font = max(7, round(4.3 * scale))

        self._audio_bgm_label.x = lbl_x
        self._audio_bgm_label.y = bgm_y
        self._audio_bgm_label.font_size = vol_font
        self._audio_bgm_val.x = val_x
        self._audio_bgm_val.y = bgm_y
        self._audio_bgm_val.font_size = vol_font
        self._audio_fx_label.x = lbl_x
        self._audio_fx_label.y = fx_y
        self._audio_fx_label.font_size = vol_font
        self._audio_fx_val.x = val_x
        self._audio_fx_val.y = fx_y
        self._audio_fx_val.font_size = vol_font

        for key, gx, gy in (
            ("bgm_minus", minus_x, bgm_y),
            ("bgm_plus", plus_x, bgm_y),
            ("fx_minus", minus_x, fx_y),
            ("fx_plus", plus_x, fx_y),
        ):
            glyph = self._audio_btn_glyphs[key]
            glyph.x = gx
            glyph.y = gy
            glyph.font_size = max(8, round(4.8 * scale))

        hs_head_x, hs_head_y, _ = self._to_screen(LOGICAL_WIDTH * 0.5, 130.0)
        self._high_scores_heading.x = hs_head_x
        self._high_scores_heading.y = hs_head_y
        self._high_scores_heading.font_size = max(7, round(4.2 * scale))
        for idx, row_lbl in enumerate(self._high_score_rows):
            rx, ry, _ = self._to_screen(LOGICAL_WIDTH * 0.5, 114.0 - idx * 14.0)
            row_lbl.x = rx
            row_lbl.y = ry
            row_lbl.font_size = max(7, round(3.8 * scale))

        self._banner_hint.x = cx
        self._banner_hint.y = cy - 202 * scale
        self._banner_hint.font_size = max(8, round(4.4 * scale))

        self._boss_label.x = cx
        self._boss_label.y = oy + (LOGICAL_HEIGHT - 56) * scale
        self._boss_label.font_size = max(8, round(5.2 * scale))

        self._debug_hud_text.x = ox + 10 * scale
        self._debug_hud_text.y = oy + (LOGICAL_HEIGHT - 58) * scale
        self._debug_hud_text.font_size = max(8, round(4.6 * scale))
        self._debug_hud_text.width = round(230 * scale)

        self._debug_warn_text.x = cx
        self._debug_warn_text.y = oy + (LOGICAL_HEIGHT - 92) * scale
        self._debug_warn_text.font_size = max(8, round(5.0 * scale))

        self._debug_entity_text.font_size = max(7, round(3.8 * scale))
        self._toast_banner.x = cx
        self._toast_banner.y = cy + 148 * scale
        self._toast_banner.font_size = max(10, round(8.2 * scale))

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
            for spec in music_stem_specs():
                mp = cache_dir / spec.filename
                if mp.exists():
                    self._music[spec.key] = arcade.load_sound(str(mp), streaming=False)
            self._proc_track_keys = [
                key
                for key in self._music
                if key.startswith("wave:") or key in ("wave", "mini_boss", "boss", "calm")
            ]
        except Exception:
            self._sfx.clear()
            self._music.clear()
            self._proc_track_keys.clear()

    def _stop_music(self) -> None:
        player = self._music_player
        self._music_player = None
        self._music_track_key = None
        self._music_last_vol = -1.0
        if player is None:
            return
        try:
            arcade.stop_sound(player)  # type: ignore[arg-type]
        except Exception:
            pass

    def _get_external_sound(self, path: Path) -> arcade.Sound | None:
        sound = self._external_track_sounds.get(path)
        if sound is not None:
            return sound
        try:
            sound = arcade.load_sound(str(path), streaming=True)
            self._external_track_sounds[path] = sound
            return sound
        except Exception:
            return None

    def _show_track_toast(self, label: str, color: tuple[int, int, int] = COLOR_CYAN) -> None:
        self._toast_text_str = label
        self._toast_timer = 2.0
        self._toast_color = color

    def _adjust_volume(self, channel: str, delta: float) -> None:
        if channel == "music":
            new_val = max(0.0, min(1.0, round(self.settings.music_volume + delta, 2)))
            self.settings.music_volume = new_val
            self.settings.muted = False
            save_settings(self.settings)
            self._sync_music(self._active_sim())
            self._show_track_toast(f"BGM VOLUME {int(round(new_val * 100))}%", COLOR_CYAN)
        else:
            new_val = max(0.0, min(1.0, round(self.settings.sfx_volume + delta, 2)))
            self.settings.sfx_volume = new_val
            self.settings.muted = False
            save_settings(self.settings)
            self._show_track_toast(f"FX VOLUME {int(round(new_val * 100))}%", COLOR_AMBER)
            preview = self._sfx.get("ui_confirm") or self._sfx.get("laser")
            if preview:
                try:
                    preview[0].play(volume=self.settings.master_volume * new_val)
                except Exception:
                    pass

    def _toggle_music_source(self) -> None:
        if not self._external_track_paths:
            self._use_external_music = False
            self._show_track_toast("NO OGG TRACKS FOUND", COLOR_AMBER)
            return
        self._use_external_music = not self._use_external_music
        self.settings.use_external_music = self._use_external_music
        save_settings(self.settings)
        self._stop_music()
        self._sync_music(self._active_sim())
        if self._use_external_music:
            path = self._external_track_paths[self._external_track_index]
            self._show_track_toast(f"♪ OGG: {format_track_label(path)}", COLOR_EMERALD)
        else:
            self._show_track_toast("♪ MUSIC: PROCEDURAL SYNTH", COLOR_CYAN)

    def _advance_music_track(self, view_sim: GameSimulation, show_toast: bool = True) -> None:
        if self._use_external_music and self._external_track_paths:
            self._external_track_index = next_track_index(
                self._external_track_index, len(self._external_track_paths), 1
            )
            self._stop_music()
            self._sync_music(view_sim)
            if show_toast:
                path = self._external_track_paths[self._external_track_index]
                self._show_track_toast(f"♪ {format_track_label(path)}", COLOR_CYAN)
            return
        if self._proc_track_keys:
            prev_key = self._music_track_key
            self._proc_track_offset = next_track_index(
                self._proc_track_offset, len(self._proc_track_keys), 1
            )
            if (
                len(self._proc_track_keys) > 1
                and self._proc_track_keys[self._proc_track_offset] == prev_key
            ):
                self._proc_track_offset = next_track_index(
                    self._proc_track_offset, len(self._proc_track_keys), 1
                )
            self._stop_music()
            self._sync_music(view_sim)
            if show_toast:
                key = self._proc_track_keys[self._proc_track_offset]
                pretty = key.replace("wave:", "").replace("_", " ").upper()
                self._show_track_toast(f"♪ SYNTH: {pretty}", COLOR_CYAN)

    def _desired_music_state(self, view_sim: GameSimulation) -> tuple[str, float]:
        if self._use_external_music and self._external_track_paths:
            idx = self._external_track_index % len(self._external_track_paths)
            key = f"ext:{idx}"
            if self._replay_bundle is None and self.sim.phase == GamePhase.PAUSED:
                return (key, 0.38)
            if (
                self._replay_bundle is None
                and self.sim.phase == GamePhase.TITLE
                and not self._autoplay_active
            ):
                return (key, 0.72)
            if view_sim.phase == GamePhase.STAGE_CLEAR:
                return (key, 0.92)
            if view_sim.phase == GamePhase.GAME_OVER:
                return (key, 0.55)
            return (key, 1.0)
        if self._replay_bundle is None and self.sim.phase == GamePhase.PAUSED:
            return (self._music_track_key or "calm", 0.38)
        if (
            self._replay_bundle is None
            and self.sim.phase == GamePhase.TITLE
            and not self._autoplay_active
        ):
            return ("calm", 0.72)
        if view_sim.phase == GamePhase.STAGE_CLEAR:
            if self._proc_track_keys:
                return (self._proc_track_keys[self._proc_track_offset], 0.92)
            return ("calm", 0.90)
        if view_sim.phase == GamePhase.GAME_OVER:
            return ("calm", 0.55)
        boss = view_sim.active_boss
        if boss is not None:
            return ("boss" if boss.is_boss else "mini_boss", 1.0)
        if self._proc_track_offset > 0 and self._proc_track_keys:
            return (self._proc_track_keys[self._proc_track_offset], 1.0)
        biome_key = f"wave:{view_sim.schedule.biome.id}"
        return (biome_key if biome_key in self._music else "wave", 1.0)

    def _sync_music(self, view_sim: GameSimulation) -> None:
        if self.smoke_frames > 0:
            return
        use_ext = self._use_external_music and bool(self._external_track_paths)
        if not use_ext and not self._music:
            return
        track_key, duck_mult = self._desired_music_state(view_sim)
        sound: arcade.Sound | None
        if use_ext and track_key.startswith("ext:"):
            idx = int(track_key.split(":", 1)[1]) % len(self._external_track_paths)
            sound = self._get_external_sound(self._external_track_paths[idx])
            if sound is None:
                # Fall back to procedural synthesis if an OGG fails to decode
                self._use_external_music = False
                if not self._music:
                    return
                track_key, duck_mult = self._desired_music_state(view_sim)
                sound = self._music.get(track_key)
        else:
            if track_key not in self._music:
                track_key = next(iter(self._music))
            sound = self._music.get(track_key)
        if sound is None:
            return
        target_vol = (
            0.0
            if self.settings.muted
            else max(
                0.0,
                min(1.0, self.settings.master_volume * self.settings.music_volume * duck_mult),
            )
        )
        if target_vol <= 0.001:
            self._stop_music()
            return
        if self._music_player is None or track_key != self._music_track_key:
            self._stop_music()
            try:
                self._music_player = sound.play(volume=target_vol, loop=True)
                self._music_track_key = track_key
                self._music_last_vol = target_vol
            except Exception:
                self._music_player = None
                self._music_track_key = None
        elif abs(target_vol - self._music_last_vol) > 0.02:
            try:
                if hasattr(self._music_player, "volume"):
                    self._music_player.volume = target_vol  # type: ignore[attr-defined]
                self._music_last_vol = target_vol
            except Exception:
                pass

    def _load_sheet_frames(self, spec: SpriteStripSpec) -> list[arcade.Texture]:
        path = ASSETS_ROOT / spec.rel_path
        if not path.exists():
            return []
        try:
            sheet = arcade.load_spritesheet(str(path))
            frames = sheet.get_texture_grid(
                size=(spec.frame_w, spec.frame_h),
                columns=spec.frame_count,
                count=spec.frame_count,
            )
            return list(frames) if frames else []
        except Exception:
            return []

    def _load_textures(self) -> None:
        # Player hull variants (48x48); keep self._textures["player"] at full health for HUD icons.
        for hull_key, rel in PLAYER_HULL_PATHS.items():
            hp = ASSETS_ROOT / rel
            if hp.exists():
                self._player_hulls[hull_key] = arcade.load_texture(str(hp))
        if "full_health" in self._player_hulls:
            self._textures["player"] = self._player_hulls["full_health"]

        # Player engine hardware + animated idle/powering flame strips (48x48 per frame).
        for eng_id, rel in PLAYER_ENGINE_BASE_PATHS.items():
            base_path = ASSETS_ROOT / rel
            if base_path.exists():
                self._player_engine_base[eng_id] = arcade.load_texture(str(base_path))
        for key, spec in PLAYER_ENGINE_FX_SPECS.items():
            frames = self._load_sheet_frames(spec)
            if frames:
                self._player_engine_fx[key] = frames

        # Player shield strips (64x64 per frame).
        for shield_key, spec in PLAYER_SHIELD_SPECS.items():
            frames = self._load_sheet_frames(spec)
            if frames:
                self._player_shields[shield_key] = frames
        self._player_invuln_frames = self._player_shields.get("invincibility_shield", [])

        # Player weapon mount recoil/muzzle strips (48x48 per frame).
        for weapon_key, spec in PLAYER_WEAPON_SPECS.items():
            frames = self._load_sheet_frames(spec)
            if frames:
                self._player_weapon_frames[weapon_key] = frames

        # Player and enemy faction projectile strips for hybrid bullet rendering.
        for proj_key, spec in PLAYER_PROJECTILE_SPECS.items():
            frames = self._load_sheet_frames(spec)
            if frames:
                self._projectile_frames[f"player:{proj_key}"] = (spec, frames)
        for (faction, proj_name), spec in ENEMY_PROJECTILE_SPECS.items():
            frames = self._load_sheet_frames(spec)
            if frames:
                self._projectile_frames[f"enemy:{faction}:{proj_name}"] = (spec, frames)

        # Enemy base hulls (all factions).
        for enemy in self.sim.content.enemies.values():
            for faction, rel in enemy.faction_sprites.items():
                fp = ASSETS_ROOT / rel
                if fp.exists():
                    self._textures[f"{enemy.id}:{faction}"] = arcade.load_texture(str(fp))

        # Enemy engine exhaust and destruction strips deduplicated by (ship_class, faction).
        for key, spec in ENEMY_ENGINE_SPECS.items():
            frames = self._load_sheet_frames(spec)
            if frames:
                self._enemy_engine_frames[key] = (spec, frames)
        for key, spec in ENEMY_DESTRUCTION_SPECS.items():
            frames = self._load_sheet_frames(spec)
            if frames:
                self._enemy_destruction_frames[key] = (spec, frames)

        # Environment props: asteroid sprite + procedural 3D terrestrial planet textures
        asteroid_path = ASSETS_ROOT / "sprites/environment/asteroids_pngs_asteroid_01_-_base.png"
        if asteroid_path.exists():
            self._textures["prop:asteroid"] = arcade.load_texture(str(asteroid_path))

        try:
            from arcade.texture import ImageData
            from PIL import Image

            for p_var in ("terrestrial", "ocean_terra"):
                for p_seed in range(3):
                    rgba = generate_terrestrial_planet_rgba(p_var, p_seed, size=96)
                    pil_img = Image.frombytes("RGBA", (96, 96), rgba)
                    self._textures[f"prop:planet:{p_var}:{p_seed}"] = arcade.Texture(
                        ImageData(pil_img, hash=f"proc_planet_{p_var}_{p_seed}")
                    )
        except Exception:
            pass

        # Pickup icons (15-frame animated strips; frame 0 kept in self._textures for HUD).
        for pid, spec in self.sim.content.pickups.items():
            pp = ASSETS_ROOT / spec.sprite
            if pp.exists():
                try:
                    sheet = arcade.load_spritesheet(str(pp))
                    frames = sheet.get_texture_grid(
                        size=PICKUP_FRAME_SIZE,
                        columns=PICKUP_FRAME_COUNT,
                        count=PICKUP_FRAME_COUNT,
                    )
                    if frames:
                        frame_list = list(frames)
                        self._pickup_frames[pid] = frame_list
                        self._textures[f"pickup:{pid}"] = frame_list[0]
                except Exception:
                    pass
        self.bg_renderer.set_textures(self._textures)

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
        if symbol == arcade.key.F3:
            self._debug_overlay = not self._debug_overlay
            return

        # Visual replay playback controls
        if self._replay_bundle is not None:
            if symbol in (arcade.key.P, arcade.key.SPACE):
                self._replay_paused = not self._replay_paused
            elif symbol == arcade.key.PERIOD:
                self._replay_paused = True
                self._step_replay_once()
            elif symbol in (arcade.key.BRACKETLEFT, arcade.key.MINUS):
                self._replay_speed = max(0.5, self._replay_speed * 0.5)
            elif symbol in (arcade.key.BRACKETRIGHT, arcade.key.EQUAL):
                self._replay_speed = min(4.0, self._replay_speed * 2.0)
            elif symbol == arcade.key.R:
                self._replay_cursor = 0
                self._replay_paused = False
                self._replay_mismatch = None
                self._replay_hit_banner = None
                self._replay_last_hit_pos = None
                self._particles.clear()
                self._death_anims.clear()
                self._player_weapon_anim_time = -1.0
                self._player_rocket_anim_time = -1.0
                self._bomb_mount_anim_time = -1.0
                self.sim.start_run()
            elif symbol == arcade.key.ESCAPE:
                self._return_to_title()
            return

        # Explicit auto-play controls
        if self._autoplay_active:
            if symbol == arcade.key.ENTER:
                self._start_player_run()
                return
            if symbol in (arcade.key.ESCAPE, arcade.key.E):
                self._return_to_title()
                return
            if symbol == arcade.key.P:
                self.sim.toggle_pause()
                return

        if self.sim.phase in (GamePhase.TITLE, GamePhase.GAME_OVER) and not self._autoplay_active:
            if symbol in (arcade.key.LEFT, arcade.key.A):
                self.sim.cycle_difficulty(-1)
                self.settings.difficulty = self.sim.difficulty.value
                save_settings(self.settings)
                if self.sim.phase == GamePhase.TITLE:
                    self._restart_attract()
                return
            if symbol in (arcade.key.RIGHT, arcade.key.D):
                self.sim.cycle_difficulty(1)
                self.settings.difficulty = self.sim.difficulty.value
                save_settings(self.settings)
                if self.sim.phase == GamePhase.TITLE:
                    self._restart_attract()
                return
            if symbol == arcade.key.KEY_1:
                self.sim.set_difficulty(Difficulty.CASUAL)
                self.settings.difficulty = self.sim.difficulty.value
                save_settings(self.settings)
                if self.sim.phase == GamePhase.TITLE:
                    self._restart_attract()
                return
            if symbol == arcade.key.KEY_2:
                self.sim.set_difficulty(Difficulty.ARCADE)
                self.settings.difficulty = self.sim.difficulty.value
                save_settings(self.settings)
                if self.sim.phase == GamePhase.TITLE:
                    self._restart_attract()
                return
            if symbol == arcade.key.KEY_3:
                self.sim.set_difficulty(Difficulty.VETERAN)
                self.settings.difficulty = self.sim.difficulty.value
                save_settings(self.settings)
                if self.sim.phase == GamePhase.TITLE:
                    self._restart_attract()
                return
            if symbol == arcade.key.E:
                self._start_autoplay()
                return

        if symbol in (arcade.key.LSHIFT, arcade.key.RSHIFT, arcade.key.K):
            self._roll_pressed = True
        elif symbol in (arcade.key.P, arcade.key.ESCAPE):
            self.sim.toggle_pause()
        elif symbol == arcade.key.ENTER:
            if self.sim.phase in (GamePhase.TITLE, GamePhase.GAME_OVER):
                self._start_player_run()
        elif symbol == arcade.key.M:
            self.settings.muted = not self.settings.muted
            save_settings(self.settings)
            self._sync_music(self._active_sim())
        elif symbol == arcade.key.MINUS:
            self._adjust_volume("music", -AUDIO_VOL_STEP)
        elif symbol == arcade.key.EQUAL:
            self._adjust_volume("music", AUDIO_VOL_STEP)
        elif symbol == arcade.key.BRACKETLEFT:
            self._adjust_volume("sfx", -AUDIO_VOL_STEP)
        elif symbol == arcade.key.BRACKETRIGHT:
            self._adjust_volume("sfx", AUDIO_VOL_STEP)
        elif symbol == arcade.key.U:
            self._toggle_music_source()
        elif symbol == arcade.key.N:
            self._advance_music_track(self._active_sim(), show_toast=True)
        elif symbol == arcade.key.F:
            self._autofire = not self._autofire
            self.settings.autofire = self._autofire
            save_settings(self.settings)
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
            if self._autoplay_active:
                self._start_player_run()
                return
            if self.sim.phase in (GamePhase.TITLE, GamePhase.GAME_OVER, GamePhase.PAUSED):
                vol_hit = self._hit_test_volume_control(lx, ly)
                if vol_hit is not None:
                    self._adjust_volume(vol_hit[0], vol_hit[1])
                    return
            if self.sim.phase in (GamePhase.TITLE, GamePhase.GAME_OVER):
                if (
                    self.sim.phase == GamePhase.GAME_OVER
                    and self.sim.player.respawn_timer > 0.0
                ):
                    return
                picked = self._hit_test_difficulty(lx, ly)
                if picked is not None:
                    self.sim.set_difficulty(picked)
                    self.settings.difficulty = picked.value
                    save_settings(self.settings)
                    if self.sim.phase == GamePhase.TITLE:
                        self._restart_attract()
                    return
                if self._hit_test_autoplay_button(lx, ly):
                    self._start_autoplay()
                    return
                if self._hit_test_music_button(lx, ly):
                    self._toggle_music_source()
                    return
                self._start_player_run()
            else:
                if self._hit_test_next_track_button(lx, ly):
                    self._advance_music_track(self._active_sim(), show_toast=True)
                    return
                self._mouse_firing = True
        elif button == arcade.MOUSE_BUTTON_RIGHT:
            if self.sim.phase == GamePhase.PLAYING and not self._autoplay_active:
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
                    x=x, y=y, vx=0.0, vy=0.0, size=ring_radius,
                    life=0.38, max_life=0.38, color=palette[0], is_ring=True,
                )
            )
        room = max(0, MAX_PARTICLES - len(self._particles))
        for _ in range(min(count, room)):
            angle = self._fx_rng.uniform(0.0, math.tau)
            speed = self._fx_rng.uniform(25.0, speed_max)
            life = self._fx_rng.uniform(life_max * 0.45, life_max)
            self._particles.append(
                Particle(
                    x=x, y=y,
                    vx=math.cos(angle) * speed,
                    vy=math.sin(angle) * speed,
                    size=self._fx_rng.uniform(2.0, 5.2),
                    life=life, max_life=life,
                    color=self._fx_rng.choice(palette),
                )
            )

    def _spawn_implosion(
        self,
        x: float,
        y: float,
        radius: float,
        count: int = 16,
    ) -> None:
        if len(self._particles) >= MAX_PARTICLES:
            return
        implode_life = 0.34
        self._particles.append(
            Particle(
                x=x,
                y=y,
                vx=0.0,
                vy=0.0,
                size=radius,
                life=implode_life,
                max_life=implode_life,
                color=COLOR_GOLD,
                is_ring=True,
                is_implosion=True,
            )
        )
        palette = (COLOR_WHITE, COLOR_GOLD, COLOR_ROSE, COLOR_CYAN)
        room = max(0, MAX_PARTICLES - len(self._particles))
        spawn_n = min(count, room)
        for idx in range(spawn_n):
            angle = (idx / max(1, spawn_n)) * math.tau + self._fx_rng.uniform(-0.12, 0.12)
            life = self._fx_rng.uniform(0.24, 0.36)
            speed = radius / life
            sx = x + math.cos(angle) * radius
            sy = y + math.sin(angle) * radius
            self._particles.append(
                Particle(
                    x=sx,
                    y=sy,
                    vx=-math.cos(angle) * speed,
                    vy=-math.sin(angle) * speed,
                    size=self._fx_rng.uniform(2.0, 3.6),
                    life=life,
                    max_life=life,
                    color=self._fx_rng.choice(palette),
                    is_implosion=True,
                )
            )

    def _spawn_particle(
        self,
        x: float,
        y: float,
        vx: float,
        vy: float,
        size: float,
        color: tuple[int, int, int],
        life: float,
        is_ring: bool = False,
        is_implosion: bool = False,
    ) -> None:
        if len(self._particles) >= MAX_PARTICLES:
            return
        self._particles.append(
            Particle(
                x=x,
                y=y,
                vx=vx,
                vy=vy,
                size=size,
                life=life,
                max_life=life,
                color=color,
                is_ring=is_ring,
                is_implosion=is_implosion,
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
                if not pt.is_implosion:
                    pt.vx *= drag
                    pt.vy *= drag
            kept.append(pt)
        self._particles = kept

    def _spawn_death_anim(self, x: float, y: float, archetype_id: str, faction: str) -> None:
        cls = ship_class_for_archetype(archetype_id)
        if cls is None:
            return
        entry = self._enemy_destruction_frames.get((cls, faction))
        if entry is None:
            return
        spec, frames = entry
        if not frames:
            return
        if archetype_id == "swarm_drone":
            size = 40.0
        elif cls in LARGE_SHIP_CLASSES:
            size = 128.0
        else:
            size = 64.0
        if len(self._death_anims) >= MAX_DEATH_ANIMS:
            self._death_anims.pop(0)
        self._death_anims.append(
            DeathAnim(x=x, y=y, size=size, frames=frames, age=0.0, fps=spec.fps, angle=180.0)
        )

    def _update_render_anims(self, dt: float) -> None:
        if self._death_anims:
            kept: list[DeathAnim] = []
            for anim in self._death_anims:
                anim.age += dt
                if anim.age * anim.fps < len(anim.frames):
                    kept.append(anim)
            self._death_anims = kept

        if self._player_weapon_anim_time >= 0.0:
            self._player_weapon_anim_time += dt
            spec = PLAYER_WEAPON_SPECS[resolve_player_weapon_key(self._last_player_weapon)]
            if self._player_weapon_anim_time * spec.fps >= spec.frame_count:
                self._player_weapon_anim_time = -1.0
        if self._player_rocket_anim_time >= 0.0:
            self._player_rocket_anim_time += dt
            rspec = PLAYER_WEAPON_SPECS["rockets"]
            if self._player_rocket_anim_time * rspec.fps >= rspec.frame_count:
                self._player_rocket_anim_time = -1.0
        if self._bomb_mount_anim_time >= 0.0:
            self._bomb_mount_anim_time += dt
            bspec = PLAYER_WEAPON_SPECS["big_space_gun"]
            if self._bomb_mount_anim_time * bspec.fps >= bspec.frame_count:
                self._bomb_mount_anim_time = -1.0

    def on_update(self, delta_time: float) -> None:
        clamped_dt = min(delta_time, FIXED_DT * MAX_CATCHUP_STEPS)
        self._elapsed += clamped_dt

        if self._replay_bundle is not None:
            if not self._replay_paused:
                self._accumulator += clamped_dt * self._replay_speed
                steps = 0
                while self._accumulator >= FIXED_DT and steps < MAX_CATCHUP_STEPS * 4:
                    if self._replay_cursor >= len(self._replay_bundle.inputs):
                        self._replay_paused = True
                        break
                    self._step_replay_once()
                    self._accumulator -= FIXED_DT
                    steps += 1
            self._update_particles(clamped_dt)
            self._update_render_anims(clamped_dt)
            self._frame_count += 1
            if self.smoke_frames and self._frame_count >= self.smoke_frames:
                self.close()
            return

        self._accumulator += clamped_dt
        steps = 0

        on_title_attract = self.sim.phase == GamePhase.TITLE and not self._autoplay_active
        while self._accumulator >= FIXED_DT and steps < MAX_CATCHUP_STEPS:
            if on_title_attract:
                self._attract_sim.step(self._attract_agent.next_input(self._attract_sim), FIXED_DT)
            elif self._autoplay_active:
                inp = self._autopilot_agent.next_input(self.sim)
                if self._recorder is not None:
                    self._recorder.set_decision_reason(self._autopilot_agent.last_reason)
                self.sim.step(inp, FIXED_DT)
            else:
                self.sim.step(self._build_input(), FIXED_DT)
            self._accumulator -= FIXED_DT
            steps += 1

        if on_title_attract:
            self._drain_events(self._attract_sim, silent=True, record_score=False)
            if self._attract_sim.phase == GamePhase.GAME_OVER:
                self._attract_restart_timer += clamped_dt
                if self._attract_restart_timer >= 2.2:
                    self._restart_attract()
        elif self._autoplay_active:
            self._drain_events(self.sim, silent=False, record_score=False)
            if self.sim.phase == GamePhase.GAME_OVER:
                self._finalize_recorder("game_over")
                self._autoplay_restart_timer += clamped_dt
                if self._autoplay_restart_timer >= 2.5:
                    self._start_autoplay()
        else:
            self._drain_events(self.sim, silent=False, record_score=True)
            if self.sim.phase == GamePhase.GAME_OVER:
                self._finalize_recorder("game_over")

        self._update_particles(clamped_dt)
        self._update_render_anims(clamped_dt)
        if self._toast_timer > 0.0:
            self._toast_timer = max(0.0, self._toast_timer - clamped_dt)
        self._sync_music(self._active_sim())
        self._frame_count += 1
        if self.smoke_frames and self._frame_count >= self.smoke_frames:
            self.close()

    def _drain_events(self, sim: GameSimulation, silent: bool, record_score: bool) -> None:
        fire_palette = (COLOR_WHITE, COLOR_AMBER, (251, 146, 60), COLOR_ROSE)
        player_palette = (COLOR_WHITE, COLOR_CYAN, COLOR_AMBER, COLOR_ROSE)
        shield_palette = (COLOR_WHITE, COLOR_EMERALD, COLOR_CYAN)

        for ev in sim.events.drain():
            if ev.kind == EventKind.PLAYER_SHOT:
                self._last_player_weapon = ev.tag or sim.player.primary_weapon
                self._player_weapon_anim_time = 0.0
                if sim.player.missile_tier > 0 and self._player_rocket_anim_time < 0.0:
                    self._player_rocket_anim_time = 0.0
            elif ev.kind == EventKind.ENEMY_HIT:
                self._spawn_explosion(ev.x, ev.y, count=4, speed_max=110.0, palette=(COLOR_WHITE, COLOR_AMBER), life_max=0.22)
            elif ev.kind == EventKind.ENEMY_DESTROYED:
                self._spawn_death_anim(ev.x, ev.y, ev.tag, ev.faction)
                if ev.tag == "stage_boss":
                    self._spawn_explosion(ev.x, ev.y, count=64, speed_max=280.0, palette=fire_palette, ring_radius=92.0, life_max=0.95)
                elif ev.tag == "mini_boss":
                    self._spawn_explosion(ev.x, ev.y, count=36, speed_max=220.0, palette=fire_palette, ring_radius=58.0, life_max=0.72)
                else:
                    self._spawn_explosion(ev.x, ev.y, count=18, speed_max=165.0, palette=fire_palette, ring_radius=26.0, life_max=0.48)
            elif ev.kind == EventKind.PLAYER_HIT:
                if sim.player.lives <= 0:
                    self._spawn_explosion(
                        ev.x, ev.y, count=64, speed_max=275.0,
                        palette=player_palette, ring_radius=82.0, life_max=0.95,
                    )
                else:
                    self._spawn_explosion(
                        ev.x, ev.y, count=54, speed_max=250.0,
                        palette=player_palette, ring_radius=68.0, life_max=0.85,
                    )
                if self._replay_bundle is not None:
                    self._replay_last_hit_pos = (ev.x, ev.y)
                    self._replay_hit_banner = f"HIT @ T{ev.tick} (LIVES {sim.player.lives})"
            elif ev.kind == EventKind.PLAYER_RESPAWN:
                self._spawn_explosion(
                    ev.x, ev.y, count=12, speed_max=95.0,
                    palette=(COLOR_WHITE, COLOR_CYAN), ring_radius=36.0, life_max=0.45,
                )
            elif ev.kind == EventKind.SHIELD_HIT:
                self._spawn_explosion(ev.x, ev.y, count=16, speed_max=150.0, palette=shield_palette, ring_radius=32.0, life_max=0.35)
            elif ev.kind == EventKind.BOMB_USED:
                self._bomb_mount_anim_time = 0.0
                self._spawn_explosion(ev.x, ev.y, count=48, speed_max=320.0, palette=(COLOR_WHITE, COLOR_CYAN, COLOR_AMBER), ring_radius=190.0, life_max=0.65)
            elif ev.kind == EventKind.MINE_IMPLODED:
                self._spawn_implosion(ev.x, ev.y, radius=max(8.0, float(ev.value)))
            elif ev.kind == EventKind.MINE_EXPLODED:
                self._spawn_explosion(ev.x, ev.y, count=26, speed_max=220.0, palette=fire_palette, ring_radius=float(ev.value or MINE_BLAST_RADIUS), life_max=0.52)
            elif ev.kind == EventKind.EXTRA_LIFE:
                self._spawn_explosion(
                    ev.x, ev.y, count=30, speed_max=190.0,
                    palette=(COLOR_WHITE, COLOR_EMERALD, COLOR_GOLD), ring_radius=46.0, life_max=0.65,
                )
                self._toast_text_str = f"1UP! {ev.value:,} PTS" if ev.value > 0 else "1UP! EXTRA LIFE"
                self._toast_timer = 2.4
                self._toast_color = COLOR_EMERALD
            elif ev.kind == EventKind.ASTEROID_GLANCE:
                for _ in range(4):
                    ang = self._fx_rng.uniform(0.0, math.tau)
                    speed = self._fx_rng.uniform(70.0, 190.0)
                    spark_color = self._fx_rng.choice(
                        ((255, 255, 255), (251, 191, 36), (251, 146, 60))
                    )
                    self._spawn_particle(
                        ev.x,
                        ev.y,
                        vx=math.cos(ang) * speed,
                        vy=math.sin(ang) * speed,
                        size=self._fx_rng.uniform(1.2, 2.2),
                        color=spark_color,
                        life=self._fx_rng.uniform(0.12, 0.28),
                    )
            elif ev.kind == EventKind.STAGE_CLEAR:
                if not silent:
                    self._advance_music_track(sim, show_toast=True)
            elif ev.kind == EventKind.GAME_OVER:
                if self._replay_bundle is not None:
                    self._replay_last_hit_pos = (sim.player.x, sim.player.y)
                    self._replay_hit_banner = f"DEATH @ T{ev.tick} · SCORE {sim.score:07d}"
                if record_score:
                    if sim.score > self._best_score:
                        self._best_score = sim.score
                    self.high_scores.record(
                        HighScoreEntry(
                            initials="ACE",
                            score=sim.score,
                            stage=sim.stage_index,
                            seed=sim.seed,
                            difficulty=sim.difficulty.value,
                            recorded_at=datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                        )
                    )
                    save_high_scores(self.high_scores)
            if silent or self.settings.muted:
                continue
            key_map = {
                EventKind.PLAYER_SHOT: "laser",
                EventKind.ENEMY_SHOT: "enemy_shot",
                EventKind.ENEMY_DESTROYED: "explosion",
                EventKind.MINE_EXPLODED: "explosion",
                EventKind.PLAYER_HIT: "explosion",
                EventKind.SHIELD_HIT: "shield_hit",
                EventKind.PICKUP_COLLECTED: "pickup",
                EventKind.EXTRA_LIFE: "extra_life",
                EventKind.WARNING_SIREN: "warning",
                EventKind.BOSS_SPAWNED: "boss_entry",
                EventKind.STAGE_CLEAR: "stage_clear",
            }
            sfx_name = key_map.get(ev.kind)
            if sfx_name and sfx_name in self._sfx:
                vol = self.settings.master_volume * self.settings.sfx_volume
                self._sfx[sfx_name][ev.tick % len(self._sfx[sfx_name])].play(volume=vol)

    def _draw_life_and_bomb_icons(self, sim: GameSimulation, scale: float, ox: float, oy: float) -> None:
        p = sim.player
        icon_y = oy + 16 * scale
        ship_sz = 16.0 * scale
        ship_tex = self._textures.get("player")
        life_slots = max(MAX_LIVES, p.lives)
        for i in range(life_slots):
            ix = ox + (16.0 + i * 20.0) * scale
            active = i < p.lives
            if ship_tex and active:
                arcade.draw_texture_rect(
                    ship_tex,
                    arcade.XYWH(ix, icon_y, ship_sz, ship_sz),
                    pixelated=True,
                )
            elif active:
                arcade.draw_triangle_filled(
                    ix, icon_y + 6 * scale,
                    ix - 5 * scale, icon_y - 5 * scale,
                    ix + 5 * scale, icon_y - 5 * scale,
                    COLOR_CYAN,
                )
            else:
                arcade.draw_triangle_outline(
                    ix, icon_y + 6 * scale,
                    ix - 5 * scale, icon_y - 5 * scale,
                    ix + 5 * scale, icon_y - 5 * scale,
                    (71, 85, 105, 130),
                    max(1.0, scale * 0.7),
                )

        # Bomb ordnance icons anchored bottom-right
        bomb_tex = self._textures.get("pickup:bomb")
        bomb_sz = 15.0 * scale
        bomb_slots = max(MAX_BOMBS, p.bombs)
        for i in range(bomb_slots):
            bx = ox + (LOGICAL_WIDTH - 16.0 - i * 19.0) * scale
            active = i < p.bombs
            if bomb_tex and active:
                arcade.draw_texture_rect(
                    bomb_tex,
                    arcade.XYWH(bx, icon_y, bomb_sz, bomb_sz),
                    pixelated=True,
                )
            elif active:
                arcade.draw_circle_filled(bx, icon_y - 1 * scale, 5.2 * scale, COLOR_ROSE)
                arcade.draw_circle_outline(bx, icon_y - 1 * scale, 5.2 * scale, COLOR_WHITE, max(1.0, 0.8 * scale))
                arcade.draw_circle_filled(bx + 2 * scale, icon_y + 4.8 * scale, 1.8 * scale, COLOR_GOLD)
            else:
                arcade.draw_circle_outline(bx, icon_y - 1 * scale, 4.8 * scale, (71, 85, 105, 130), max(1.0, scale * 0.7))

    def _draw_difficulty_selector(self, scale: float) -> None:
        self._diff_heading.draw()
        for diff in DIFFICULTY_ORDER:
            lx, ly = self._difficulty_button_center(diff)
            sx, sy, _ = self._to_screen(lx, ly)
            hw = DIFF_BTN_W * 0.5 * scale
            hh = DIFF_BTN_H * 0.5 * scale
            selected = diff == self.sim.difficulty
            accent = DIFFICULTY_COLORS[diff]
            fill = (accent[0], accent[1], accent[2], 62) if selected else (15, 23, 42, 200)
            border = accent if selected else (71, 85, 105)
            arcade.draw_lrbt_rectangle_filled(sx - hw, sx + hw, sy - hh, sy + hh, fill)
            arcade.draw_lrbt_rectangle_outline(
                sx - hw, sx + hw, sy - hh, sy + hh, border,
                max(1.5, 2.0 * scale) if selected else max(1.0, scale),
            )
            lbl = self._diff_labels[diff]
            lbl.color = COLOR_WHITE if selected else COLOR_MUTED
            lbl.draw()

        active_profile = DIFFICULTY_PROFILES[self.sim.difficulty]
        self._diff_tagline.text = active_profile.tagline
        self._diff_tagline.color = DIFFICULTY_COLORS[self.sim.difficulty]
        self._diff_tagline.draw()

        # Explicit clickable Auto-Play Mode button
        ax, ay, _ = self._to_screen(LOGICAL_WIDTH * 0.5, AUTO_BTN_Y)
        ahw = AUTO_BTN_W * 0.5 * scale
        ahh = AUTO_BTN_H * 0.5 * scale
        arcade.draw_lrbt_rectangle_filled(ax - ahw, ax + ahw, ay - ahh, ay + ahh, (250, 204, 21, 34))
        arcade.draw_lrbt_rectangle_outline(ax - ahw, ax + ahw, ay - ahh, ay + ahh, COLOR_GOLD, max(1.2, 1.4 * scale))
        self._autoplay_btn_label.draw()

        # Clickable music source toggle button (procedural synth vs public/assets/audio OGG)
        mx, my, _ = self._to_screen(LOGICAL_WIDTH * 0.5, MUSIC_BTN_Y)
        mhw = MUSIC_BTN_W * 0.5 * scale
        mhh = MUSIC_BTN_H * 0.5 * scale
        ext_count = len(self._external_track_paths)
        if self._use_external_music and ext_count > 0:
            music_label = f"MUSIC: OGG TRACKS ({ext_count}) [U]"
            music_accent = COLOR_EMERALD
        elif ext_count > 0:
            music_label = "MUSIC: PROCEDURAL [U]"
            music_accent = COLOR_CYAN
        else:
            music_label = "MUSIC: PROCEDURAL (NO OGG)"
            music_accent = COLOR_MUTED
        arcade.draw_lrbt_rectangle_filled(
            mx - mhw, mx + mhw, my - mhh, my + mhh,
            (music_accent[0], music_accent[1], music_accent[2], 32),
        )
        arcade.draw_lrbt_rectangle_outline(
            mx - mhw, mx + mhw, my - mhh, my + mhh, music_accent, max(1.0, 1.2 * scale)
        )
        self._music_btn_label.text = music_label
        self._music_btn_label.color = music_accent
        self._music_btn_label.draw()

    def _draw_audio_controls(self, scale: float) -> None:
        rows = (
            ("bgm", AUDIO_BGM_Y, self.settings.music_volume, COLOR_CYAN,
             self._audio_bgm_label, self._audio_bgm_val),
            ("fx", AUDIO_FX_Y, self.settings.sfx_volume, COLOR_AMBER,
             self._audio_fx_label, self._audio_fx_val),
        )
        for prefix, row_y, value, accent, name_lbl, val_lbl in rows:
            val_lbl.text = "MUTE" if self.settings.muted else f"{int(round(value * 100))}%"
            val_lbl.color = COLOR_ROSE if self.settings.muted else COLOR_WHITE
            name_lbl.draw()
            val_lbl.draw()
            for suffix, bx in (("minus", AUDIO_MINUS_X), ("plus", AUDIO_PLUS_X)):
                sx, sy, _ = self._to_screen(bx, row_y)
                hw = AUDIO_STEP_BTN_HALF_W * scale
                hh = AUDIO_STEP_BTN_HALF_H * scale
                arcade.draw_lrbt_rectangle_filled(
                    sx - hw, sx + hw, sy - hh, sy + hh, (15, 23, 42, 210)
                )
                arcade.draw_lrbt_rectangle_outline(
                    sx - hw, sx + hw, sy - hh, sy + hh, accent, max(1.0, scale)
                )
                self._audio_btn_glyphs[f"{prefix}_{suffix}"].draw()

    def _draw_high_scores_panel(self, scale: float) -> None:
        entries = self.high_scores.entries[:5]
        if not entries:
            return
        cx, cy, _ = self._to_screen(LOGICAL_WIDTH * 0.5, 92.0)
        hw = 152.0 * scale
        hh = 48.0 * scale
        arcade.draw_lrbt_rectangle_filled(cx - hw, cx + hw, cy - hh, cy + hh, (7, 15, 33, 215))
        arcade.draw_lrbt_rectangle_outline(
            cx - hw, cx + hw, cy - hh, cy + hh, (250, 204, 21, 140), max(1.0, scale)
        )
        self._high_scores_heading.draw()
        for idx, row_lbl in enumerate(self._high_score_rows):
            if idx < len(entries):
                e = entries[idx]
                date_tag = f" {e.recorded_at}" if e.recorded_at else ""
                row_lbl.text = (
                    f"{idx + 1}. {e.score:07d}  ST{e.stage:02d}  "
                    f"{e.difficulty[:3].upper()}{date_tag}"
                )
                row_lbl.color = COLOR_GOLD if idx == 0 else COLOR_WHITE
            else:
                row_lbl.text = ""
            if row_lbl.text:
                row_lbl.draw()

    def _draw_banner(
        self,
        title: str,
        subtitle: str,
        title_color: tuple[int, int, int],
        show_difficulty_selector: bool = False,
        show_audio_controls: bool = False,
        show_high_scores: bool = False,
    ) -> None:
        scale, _, _ = self._viewport_transform()
        self._title_shadow.text = title
        self._title_main.text = title
        self._title_main.color = title_color
        self._banner_sub.text = subtitle
        if show_difficulty_selector:
            self._banner_hint.text = "←/→ 1-3 DIFF · E AUTO · U MUSIC · -/= BGM · [/] FX"
        elif show_audio_controls:
            self._banner_hint.text = "P/ESC RESUME · -/= BGM · [/] FX · M MUTE · N TRACK"
        else:
            self._banner_hint.text = "ARROWS/WASD · SPACE/J FIRE · SHIFT/K BOMB · N TRACK"
        self._title_shadow.draw()
        self._title_main.draw()
        self._banner_sub.draw()
        if show_difficulty_selector:
            self._draw_difficulty_selector(scale)
        if show_audio_controls or show_difficulty_selector:
            self._draw_audio_controls(scale)
        if show_high_scores:
            self._draw_high_scores_panel(scale)
        self._banner_hint.draw()

    def _draw_projectile(
        self, b: ProjectileEntity, scale: float, primary_tier: int = 1
    ) -> None:
        """Render projectiles using hybrid sprite strips with high-contrast vector fallback."""
        bx, by, _ = self._to_screen(b.x, b.y)
        col = _hex_to_rgb(b.color, COLOR_CYAN if b.from_player else COLOR_ROSE)
        angle = math.atan2(b.vy, b.vx)
        ca, sa = math.cos(angle), math.sin(angle)
        nx, ny = -sa, ca
        kind = b.kind

        if not self.settings.high_contrast_bullets:
            sprite_key = resolve_projectile_sprite_key(
                kind=kind,
                from_player=b.from_player,
                source_faction=b.source_faction,
                source_archetype=b.source_archetype,
                primary_tier=primary_tier,
            )
            if sprite_key is not None:
                entry = self._projectile_frames.get(sprite_key)
                if entry is not None:
                    spec, frames = entry
                    fade = 1.0
                    if kind == "mine":
                        if b.mine_state == "fading":
                            fade = max(
                                0.0, min(1.0, b.mine_timer / max(0.05, MINE_FADE_SECONDS))
                            )
                        elif b.mine_state == "priming":
                            prime_prog = 1.0 - max(
                                0.0, min(1.0, b.mine_timer / max(0.05, MINE_PRIME_SECONDS))
                            )
                            danger_r = MINE_BLAST_RADIUS * scale
                            danger_alpha = int(75 + 95 * abs(math.sin(prime_prog * 18.0)))
                            arcade.draw_circle_outline(
                                bx,
                                by,
                                danger_r,
                                (COLOR_ROSE[0], COLOR_ROSE[1], COLOR_ROSE[2], danger_alpha),
                                max(1, round(1.4 * scale)),
                            )
                    alpha = int(round(255 * fade))
                    frame_idx = int((self._elapsed + b.ttl * 0.25) * spec.fps) % len(frames)
                    tex = frames[frame_idx]
                    dw, dh = PROJECTILE_SPRITE_DRAW_DIMS.get(
                        sprite_key, (max(8.0, b.radius * 3.0), max(8.0, b.radius * 3.0))
                    )
                    if kind == "mine":
                        rot_deg = (b.ttl * 45.0) % 360.0
                    else:
                        rot_deg = projectile_draw_angle_deg(b.vx, b.vy, spec.angle_offset_deg)
                    arcade.draw_texture_rect(
                        tex,
                        arcade.XYWH(bx, by, dw * scale, dh * scale),
                        angle=rot_deg,
                        alpha=alpha,
                        pixelated=spec.pixelated,
                    )
                    return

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
            hl = 6.5 * scale
            hw = 2.6 * scale
            arcade.draw_circle_filled(
                bx - ca * (hl + 2.0 * scale), by - sa * (hl + 2.0 * scale), 2.2 * scale, COLOR_AMBER,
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
                arcade.draw_line(
                    bx + math.cos(a) * r, by + math.sin(a) * r,
                    bx - math.cos(a) * r, by - math.sin(a) * r,
                    col, max(1.5, 1.8 * scale),
                )
            arcade.draw_circle_filled(bx, by, 2.1 * scale, COLOR_WHITE)
        elif kind == "mine":
            r = b.radius * scale
            fade = (
                max(0.0, min(1.0, b.mine_timer / max(0.05, MINE_FADE_SECONDS)))
                if b.mine_state == "fading"
                else 1.0
            )
            alpha = int(round(255 * fade))
            if b.mine_state == "priming":
                prime_prog = 1.0 - max(0.0, min(1.0, b.mine_timer / max(0.05, MINE_PRIME_SECONDS)))
                danger_r = MINE_BLAST_RADIUS * scale
                danger_alpha = int(75 + 95 * abs(math.sin(prime_prog * 18.0)))
                arcade.draw_circle_outline(
                    bx, by, danger_r, (COLOR_ROSE[0], COLOR_ROSE[1], COLOR_ROSE[2], danger_alpha), max(1, round(1.4 * scale))
                )
            for i in range(4):
                a = (i * math.pi * 0.25) + b.ttl * 1.4
                dx, dy = math.cos(a) * (r + 2.8 * scale), math.sin(a) * (r + 2.8 * scale)
                arcade.draw_line(
                    bx - dx, by - dy, bx + dx, by + dy,
                    (COLOR_ROSE[0], COLOR_ROSE[1], COLOR_ROSE[2], alpha), max(1, round(scale)),
                )
            arcade.draw_circle_filled(bx, by, r, (55, 25, 15, alpha))
            arcade.draw_circle_outline(bx, by, r, (col[0], col[1], col[2], alpha), max(1.5, round(1.5 * scale)))
            pulse_r = (2.2 + 1.1 * abs(math.sin((b.mine_timer if b.mine_state == "priming" else b.ttl) * 14.0))) * scale
            core_col = COLOR_WHITE if (b.mine_state == "priming" and int(b.mine_timer * 24) % 2 == 0) else COLOR_ROSE
            arcade.draw_circle_filled(bx, by, pulse_r, (core_col[0], core_col[1], core_col[2], alpha))
        elif kind == "plasma":
            r = b.radius * scale
            arcade.draw_circle_filled(bx, by, r, col)
            arcade.draw_circle_outline(bx, by, r + 1.0 * scale, COLOR_WHITE, max(1, round(0.75 * scale)))
            arcade.draw_circle_filled(bx, by, r * 0.48, COLOR_WHITE)
        else:
            r = b.radius * scale
            arcade.draw_circle_filled(bx, by, r + 0.8 * scale, (30, 10, 20))
            arcade.draw_circle_filled(bx, by, r, col)
            arcade.draw_circle_filled(bx, by, r * 0.48, COLOR_WHITE)

    def _draw_world(self, sim: GameSimulation, scale: float, ox: float, oy: float, pw: float, ph: float) -> None:
        self.bg_renderer.draw(sim, scale, ox, oy, pw, ph, self._elapsed, self._to_screen)

        # Pickups (15-frame animated strips at 20x20 logical -> 40x40 at 2x)
        for idx, item in enumerate(sim.pickups):
            ix, iy, _ = self._to_screen(item.x, item.y)
            pframes = self._pickup_frames.get(item.pickup_id)
            if pframes:
                phase = self._elapsed * PICKUP_FPS + item.x * 0.05 + idx * 1.3
                ptex = pframes[int(phase) % len(pframes)]
            else:
                ptex = self._textures.get(f"pickup:{item.pickup_id}")
            arcade.draw_circle_outline(ix, iy, 12.5 * scale, (56, 189, 248, 125), max(1, round(scale)))
            if ptex:
                arcade.draw_texture_rect(ptex, arcade.XYWH(ix, iy, 20 * scale, 20 * scale), pixelated=True)
            else:
                arcade.draw_circle_filled(ix, iy, 7 * scale, COLOR_AMBER)
                arcade.draw_circle_outline(ix, iy, 9.5 * scale, COLOR_WHITE, max(1, round(scale)))

        # Player ship + animated engine hardware/thrust, weapon mounts, damaged hulls, and shields
        p = sim.player
        px, py, _ = self._to_screen(p.x, p.y)
        base_tex = self._textures.get("player")
        if p.respawn_timer > 0.0:
            tex = self._player_hulls.get("very_damaged") or base_tex
            fade_elapsed = max(0.0, p.death_pause_duration - p.respawn_timer)
            fade_ratio = max(0.0, 1.0 - fade_elapsed / max(0.05, PLAYER_DEATH_FADE_SECONDS))
            fade_alpha = int(round(fade_ratio * 255))
            if fade_alpha > 2:
                if tex:
                    arcade.draw_texture_rect(
                        tex,
                        arcade.XYWH(px, py, 48 * scale, 48 * scale),
                        alpha=fade_alpha,
                        pixelated=True,
                    )
                else:
                    arcade.draw_triangle_filled(
                        px, py + 16 * scale, px - 14 * scale, py - 14 * scale,
                        px + 14 * scale, py - 14 * scale,
                        (COLOR_CYAN[0], COLOR_CYAN[1], COLOR_CYAN[2], fade_alpha),
                    )
        elif p.alive:
            hull_key = resolve_player_hull_key(p.lives)
            tex = self._player_hulls.get(hull_key) or base_tex
            blink_hz = 16.0 if 0.0 < p.invuln_timer < 0.7 else 10.0
            is_invuln = p.invuln_timer > 0.0
            ship_alpha = (
                110 if (is_invuln and int(self._elapsed * blink_hz) % 2 == 1) else 255
            )
            is_warping = sim.phase == GamePhase.STAGE_CLEAR and sim.background.warp_factor > 1.25
            is_moving = math.hypot(p.vx, p.vy) > 12.0
            if is_warping:
                eng_id = "supercharged_engine"
                eng_state = "powering"
            elif p.speed_timer > 0.0:
                eng_id = "burst_engine"
                eng_state = "powering" if is_moving else "idle"
            elif sim.stage_index >= 2:
                eng_id = "big_pulse_engine"
                eng_state = "powering" if is_moving else "idle"
            else:
                eng_id = "base_engine"
                eng_state = "powering" if is_moving else "idle"
            fx_spec = PLAYER_ENGINE_FX_SPECS.get((eng_id, eng_state)) or PLAYER_ENGINE_FX_SPECS[
                ("base_engine", eng_state)
            ]
            anim_fps = fx_spec.fps
            eng_base = self._player_engine_base.get(eng_id) or self._player_engine_base.get(
                "base_engine"
            )
            if eng_base:
                arcade.draw_texture_rect(
                    eng_base,
                    arcade.XYWH(px, py, 48 * scale, 48 * scale),
                    alpha=ship_alpha,
                    pixelated=True,
                )
            fx_frames = self._player_engine_fx.get(
                (eng_id, eng_state)
            ) or self._player_engine_fx.get(("base_engine", eng_state))
            if fx_frames:
                fx_tex = fx_frames[int(self._elapsed * anim_fps) % len(fx_frames)]
                arcade.draw_texture_rect(
                    fx_tex,
                    arcade.XYWH(px, py, 48 * scale, 48 * scale),
                    alpha=ship_alpha,
                    pixelated=True,
                )
            # Wingtip weapon mount strips rendered cleanly beneath the hull wings
            weapon_key = resolve_player_weapon_key(p.primary_weapon)
            w_frames = self._player_weapon_frames.get(weapon_key)
            if w_frames:
                if self._player_weapon_anim_time >= 0.0:
                    w_spec = PLAYER_WEAPON_SPECS[weapon_key]
                    w_idx = min(
                        len(w_frames) - 1,
                        int(self._player_weapon_anim_time * w_spec.fps),
                    )
                else:
                    w_idx = 0
                arcade.draw_texture_rect(
                    w_frames[w_idx],
                    arcade.XYWH(px, py, 48 * scale, 48 * scale),
                    alpha=ship_alpha,
                    pixelated=True,
                )
            if p.missile_tier > 0:
                r_frames = self._player_weapon_frames.get("rockets")
                if r_frames:
                    if self._player_rocket_anim_time >= 0.0:
                        r_spec = PLAYER_WEAPON_SPECS["rockets"]
                        r_idx = min(
                            len(r_frames) - 1,
                            int(self._player_rocket_anim_time * r_spec.fps),
                        )
                    else:
                        r_idx = 0
                    arcade.draw_texture_rect(
                        r_frames[r_idx],
                        arcade.XYWH(px, py, 48 * scale, 48 * scale),
                        alpha=ship_alpha,
                        pixelated=True,
                    )
            if tex:
                arcade.draw_texture_rect(
                    tex,
                    arcade.XYWH(px, py, 48 * scale, 48 * scale),
                    alpha=ship_alpha,
                    pixelated=True,
                )
            else:
                arcade.draw_triangle_filled(
                    px, py + 16 * scale, px - 14 * scale, py - 14 * scale,
                    px + 14 * scale, py - 14 * scale,
                    (COLOR_CYAN[0], COLOR_CYAN[1], COLOR_CYAN[2], ship_alpha),
                )
            if self._bomb_mount_anim_time >= 0.0:
                b_frames = self._player_weapon_frames.get("big_space_gun")
                if b_frames:
                    b_spec = PLAYER_WEAPON_SPECS["big_space_gun"]
                    b_idx = min(
                        len(b_frames) - 1,
                        int(self._bomb_mount_anim_time * b_spec.fps),
                    )
                    arcade.draw_texture_rect(
                        b_frames[b_idx],
                        arcade.XYWH(px, py, 48 * scale, 48 * scale),
                        alpha=235,
                        pixelated=True,
                    )
            if is_invuln:
                inv_frames = self._player_shields.get("invincibility_shield") or (
                    self._player_invuln_frames
                )
                if inv_frames:
                    inv_tex = inv_frames[int(self._elapsed * 14.0) % len(inv_frames)]
                    arcade.draw_texture_rect(
                        inv_tex,
                        arcade.XYWH(px, py, 64 * scale, 64 * scale),
                        alpha=210,
                        pixelated=True,
                    )
                else:
                    pulse = 0.5 + 0.5 * math.sin(self._elapsed * 16.0)
                    ring_alpha = int(120 + 120 * pulse)
                    arcade.draw_circle_outline(
                        px, py, (26.0 + 4.0 * pulse) * scale,
                        (COLOR_CYAN[0], COLOR_CYAN[1], COLOR_CYAN[2], ring_alpha),
                        max(2, round(1.8 * scale)),
                    )
            if p.shield_timer > 0.0:
                round_frames = self._player_shields.get("round_shield")
                if round_frames:
                    r_spec = PLAYER_SHIELD_SPECS["round_shield"]
                    r_tex = round_frames[int(self._elapsed * r_spec.fps) % len(round_frames)]
                    arcade.draw_texture_rect(
                        r_tex,
                        arcade.XYWH(px, py, 64 * scale, 64 * scale),
                        alpha=220,
                        pixelated=True,
                    )
                else:
                    arcade.draw_circle_outline(
                        px, py, 28 * scale, COLOR_EMERALD, max(2, round(1.5 * scale))
                    )
            if p.roll_timer > 0.0:
                roll_frames = self._player_shields.get(
                    "front_and_side_shield"
                ) or self._player_shields.get("front_shield")
                if roll_frames:
                    rf_tex = roll_frames[int(self._elapsed * 18.0) % len(roll_frames)]
                    arcade.draw_texture_rect(
                        rf_tex,
                        arcade.XYWH(px, py, 64 * scale, 64 * scale),
                        alpha=200,
                        pixelated=True,
                    )

        # Enemies (engine exhaust drawn behind hull, rotated 180 deg to face downward)
        for e in sim.enemies:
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
                e_cls = ship_class_for_archetype(e.archetype_id)
                if e_cls is not None:
                    eng_entry = self._enemy_engine_frames.get((e_cls, e.faction))
                    if eng_entry is not None:
                        eng_spec, eng_frames = eng_entry
                        if eng_frames:
                            idx = int(
                                (self._elapsed * eng_spec.fps + e.entity_id * 0.37)
                            ) % len(eng_frames)
                            arcade.draw_texture_rect(
                                eng_frames[idx],
                                arcade.XYWH(ex, ey, w, h),
                                angle=180.0,
                                pixelated=True,
                            )
                arcade.draw_texture_rect(
                    etex, arcade.XYWH(ex, ey, w, h), angle=180.0, pixelated=True
                )
            else:
                arcade.draw_circle_filled(ex, ey, e.radius * scale, COLOR_AMBER)

        # Projectiles
        for b in sim.projectiles:
            self._draw_projectile(b, scale, primary_tier=p.primary_tier)

        # Enemy destruction sprite sequences beneath bright explosion particles
        for anim in self._death_anims:
            idx = min(len(anim.frames) - 1, int(anim.age * anim.fps))
            ax, ay, _ = self._to_screen(anim.x, anim.y)
            arcade.draw_texture_rect(
                anim.frames[idx],
                arcade.XYWH(ax, ay, anim.size * scale, anim.size * scale),
                angle=anim.angle,
                pixelated=True,
            )

        # Explosion & implosion particles and shockwave rings
        for pt in self._particles:
            ratio = max(0.0, pt.life / pt.max_life)
            alpha = int(ratio * 255)
            psx, psy, _ = self._to_screen(pt.x, pt.y)
            col = (pt.color[0], pt.color[1], pt.color[2], alpha)
            if pt.is_ring:
                ring_r = (pt.size * ratio * scale) if pt.is_implosion else (pt.size * (1.0 - ratio * 0.72) * scale)
                arcade.draw_circle_outline(psx, psy, max(1.5, ring_r), col, max(1, round(2.0 * scale * ratio)))
            else:
                rad = max(1.0, pt.size * (0.45 + 0.55 * ratio) * scale)
                arcade.draw_circle_filled(psx, psy, rad, col)

        # Boss HP bar
        boss = sim.active_boss
        if boss is not None:
            bar_w = 240 * scale
            bar_h = 8 * scale
            bx0 = ox + pw * 0.5 - bar_w * 0.5
            by0 = oy + (LOGICAL_HEIGHT - 70) * scale
            ratio = max(0.0, min(1.0, boss.hp / max(1, boss.max_hp)))
            arcade.draw_lrbt_rectangle_filled(bx0, bx0 + bar_w, by0, by0 + bar_h, COLOR_HP_BG)
            arcade.draw_lrbt_rectangle_filled(bx0, bx0 + bar_w * ratio, by0, by0 + bar_h, COLOR_ROSE)
            self._boss_label.text = f"{'FLAGSHIP' if boss.is_boss else 'CARRIER'} PHASE {boss.phase}/{boss.max_phases}"
            self._boss_label.draw()

    def _draw_debug_overlay(
        self, sim: GameSimulation, scale: float, ox: float, oy: float
    ) -> None:
        p = sim.player
        threat = compute_threat_metrics(p.x, p.y, sim.projectiles, player_radius=PLAYER_HITBOX_RADIUS)

        # Horizontal escape-corridor lane bars at player.y
        usable_w = LOGICAL_WIDTH - SAFE_MARGIN_X * 2.0
        n_lanes = len(threat.blocked_lanes)
        lane_w = usable_w / max(1, n_lanes)
        bar_h = 8.0 * scale
        for idx, blocked in enumerate(threat.blocked_lanes):
            lx0 = SAFE_MARGIN_X + idx * lane_w
            sx0, sy0, _ = self._to_screen(lx0, p.y)
            col = (244, 63, 94, 115) if blocked else (52, 211, 153, 85)
            arcade.draw_lrbt_rectangle_filled(
                sx0 + 1.0, sx0 + lane_w * scale - 1.0,
                sy0 - bar_h * 0.5, sy0 + bar_h * 0.5,
                col,
            )

        # Enemy projectile velocity projection rays (0.35s lookahead)
        for b in sim.projectiles:
            if b.from_player:
                continue
            bx0, by0, _ = self._to_screen(b.x, b.y)
            bx1, by1, _ = self._to_screen(b.x + b.vx * 0.35, b.y + b.vy * 0.35)
            arcade.draw_line(bx0, by0, bx1, by1, (244, 63, 94, 110), max(1, round(0.8 * scale)))

        # Enemy hitbox circles + compact archetype/pattern labels
        for e in sim.enemies:
            ex, ey, _ = self._to_screen(e.x, e.y)
            arcade.draw_circle_outline(ex, ey, e.radius * scale, (250, 204, 21, 175), max(1, round(scale)))
            self._debug_entity_text.text = f"{e.archetype_id}:{e.fire_pattern}"
            self._debug_entity_text.x = ex
            self._debug_entity_text.y = ey + (e.radius + 4.0) * scale
            self._debug_entity_text.draw()

        # Player true hitbox dot
        px, py, _ = self._to_screen(p.x, p.y)
        arcade.draw_circle_outline(px, py, PLAYER_HITBOX_RADIUS * scale, COLOR_WHITE, max(1, round(scale)))

        # Highlight last hit / death marker during replay
        if self._replay_last_hit_pos is not None:
            hx, hy, _ = self._to_screen(*self._replay_last_hit_pos)
            arcade.draw_circle_outline(hx, hy, 22.0 * scale, COLOR_ROSE, max(2, round(1.5 * scale)))

        # Compact live threat readout
        tti_str = f"{threat.min_tti:.2f}s" if threat.min_tti is not None else "--"
        decision = (
            self._autopilot_agent.last_reason
            if self._autoplay_active
            else (self._attract_agent.last_reason if self.sim.phase == GamePhase.TITLE else "human")
        )
        if self._replay_bundle is not None:
            decision = f"replay {self._replay_cursor}/{len(self._replay_bundle.inputs)}"
        self._debug_hud_text.text = (
            f"F3 DEBUG · T{sim.tick}\n"
            f"B60:{threat.bullets_60} B120:{threat.bullets_120}\n"
            f"OPEN:{int(threat.escape_openness * 100)}% TTI:{tti_str}\n"
            f"DEC:{decision}"
        )
        self._debug_hud_text.draw()

        if self._replay_mismatch or self._replay_hit_banner:
            self._debug_warn_text.text = self._replay_mismatch or self._replay_hit_banner or ""
            self._debug_warn_text.draw()

    def on_draw(self) -> None:
        self.clear()
        scale, ox, oy = self._viewport_transform()
        pw = LOGICAL_WIDTH * scale
        ph = LOGICAL_HEIGHT * scale

        on_title_attract = (
            self._replay_bundle is None
            and self.sim.phase == GamePhase.TITLE
            and not self._autoplay_active
        )
        view_sim = self._active_sim()

        self._draw_world(view_sim, scale, ox, oy, pw, ph)

        if self._debug_overlay:
            self._draw_debug_overlay(view_sim, scale, ox, oy)
        elif self._replay_mismatch:
            self._debug_warn_text.text = self._replay_mismatch
            self._debug_warn_text.draw()

        # Subtle dark scrim behind title screen so attract demo pops without hiding text
        if on_title_attract:
            arcade.draw_lrbt_rectangle_filled(ox, ox + pw, oy, oy + ph, (3, 7, 18, 108))

        # Arcade-style top score & stage header bar (sci-fi pixel font)
        display_hi = max(
            self._best_score,
            view_sim.score
            if not self._autoplay_active and not on_title_attract and self._replay_bundle is None
            else 0,
        )
        self._val_score.text = f"{view_sim.score:07d}"
        self._val_mult.text = f"x{view_sim.multiplier:.1f}" if view_sim.multiplier > 1.0 else ""
        self._val_stage.text = f"{view_sim.stage_index:02d}"
        self._val_diff_hud.text = DIFFICULTY_PROFILES[view_sim.difficulty].label
        self._val_diff_hud.color = DIFFICULTY_COLORS[view_sim.difficulty]
        self._val_high.text = f"{display_hi:07d}"

        hud_target_sim = self.sim if on_title_attract else view_sim
        if hud_target_sim.player.lives >= MAX_LIVES:
            self._val_next_1up.text = "LIVES MAX"
            self._val_next_1up.color = COLOR_EMERALD
        else:
            self._val_next_1up.text = f"1UP {hud_target_sim.next_extra_life:,}"
            self._val_next_1up.color = COLOR_GOLD

        self._lbl_score.draw()
        self._val_score.draw()
        if self._val_mult.text:
            self._val_mult.draw()
        self._val_next_1up.draw()
        self._lbl_stage.draw()
        self._val_stage.draw()
        self._val_diff_hud.draw()
        self._lbl_high.draw()
        self._val_high.draw()

        if not on_title_attract and self._replay_bundle is None:
            ntx, nty, _ = self._to_screen(NEXT_TRACK_BTN_X, NEXT_TRACK_BTN_Y)
            nhw = NEXT_TRACK_BTN_W * 0.5 * scale
            nhh = NEXT_TRACK_BTN_H * 0.5 * scale
            arcade.draw_lrbt_rectangle_filled(
                ntx - nhw, ntx + nhw, nty - nhh, nty + nhh, (15, 23, 42, 165)
            )
            arcade.draw_lrbt_rectangle_outline(
                ntx - nhw, ntx + nhw, nty - nhh, nty + nhh, (56, 189, 248, 160), max(1.0, scale)
            )
            self._next_track_btn_label.draw()

        if self._toast_timer > 0.0 and int(self._toast_timer * 10.0) % 2 == 0:
            self._toast_banner.text = self._toast_text_str
            self._toast_banner.color = self._toast_color
            self._toast_banner.draw()

        # Icon-based lives (left) & bombs (right) + minimal status strip
        self._draw_life_and_bomb_icons(view_sim, scale, ox, oy)
        if self._replay_bundle is not None:
            p_lbl = "PAUSED" if self._replay_paused else f"{self._replay_speed:.1f}x"
            self._hud_center_bottom.text = f"REPLAY {p_lbl} · [.] STEP · [F3] DEBUG · [ESC] MENU"
            self._hud_center_bottom.color = COLOR_CYAN
        elif self._autoplay_active:
            rec_tag = " · REC" if self._recorder is not None else ""
            self._hud_center_bottom.text = f"AUTO ({self._autopilot_policy.name.upper()}){rec_tag} · ENTER PLAY"
            self._hud_center_bottom.color = COLOR_GOLD
        elif on_title_attract:
            self._hud_center_bottom.text = "LIVE DEMO"
            self._hud_center_bottom.color = COLOR_CYAN
        else:
            ctrl_mode = "MOUSE" if self._mouse_control_enabled else "KB/PAD"
            auto_label = "AUTO" if self._autofire else "MAN"
            rec_tag = " · REC" if self._recorder is not None else ""
            self._hud_center_bottom.text = f"{auto_label} · {ctrl_mode}{rec_tag}"
            self._hud_center_bottom.color = COLOR_MUTED
        self._hud_center_bottom.draw()

        # State banners
        if on_title_attract:
            self._attract_tag.draw()
            self._draw_banner(
                "VOID SQUADRON",
                "PRESS ENTER OR CLICK TO LAUNCH",
                COLOR_AMBER,
                show_difficulty_selector=True,
            )
        elif self._replay_bundle is None and self.sim.phase == GamePhase.PAUSED:
            self._draw_banner(
                "PAUSED",
                "PRESS P OR ESC TO RESUME",
                COLOR_CYAN,
                show_audio_controls=True,
            )
        elif self.sim.phase == GamePhase.STAGE_CLEAR:
            elapsed_clear = max(0.0, STAGE_CLEAR_DURATION - self.sim.stage_clear_timer)
            if elapsed_clear < STAGE_CLEAR_COLLECT_SECONDS:
                warp_in = max(0.1, STAGE_CLEAR_COLLECT_SECONDS - elapsed_clear)
                sub = f"COLLECT BONUS ITEMS · WARP IN {warp_in:.1f}S"
            else:
                sub = f"WARPING TO SECTOR {self.sim.stage_index + 1}"
            self._draw_banner("STAGE CLEAR", sub, COLOR_EMERALD)
        elif self._replay_bundle is not None and self.sim.phase == GamePhase.GAME_OVER:
            self._draw_banner(
                "REPLAY END",
                self._replay_hit_banner or f"SCORE {self.sim.score:07d} · [R] RESTART · [ESC] MENU",
                COLOR_ROSE,
            )
        elif (
            self.sim.phase == GamePhase.GAME_OVER
            and not self._autoplay_active
            and self.sim.player.respawn_timer <= 0.0
        ):
            self._draw_banner(
                "GAME OVER",
                f"SCORE {self.sim.score:07d} — ENTER OR CLICK",
                COLOR_FUCHSIA,
                show_difficulty_selector=True,
                show_high_scores=True,
            )


def run_game(
    seed: int = 1987,
    difficulty: str = "arcade",
    smoke_frames: int = 0,
    autoplay: bool = False,
    autopilot_profile: str = "arcade_player",
    autopilot_noise: float = 0.0,
    record_dir: str | None = None,
    sample_every: int = 10,
    replay_path: str | None = None,
    music_source: str | None = None,
) -> None:
    VoidSquadronWindow(
        seed=seed,
        difficulty=difficulty,
        smoke_frames=smoke_frames,
        autoplay=autoplay,
        autopilot_profile=autopilot_profile,
        autopilot_noise=autopilot_noise,
        record_dir=record_dir,
        sample_every=sample_every,
        replay_path=replay_path,
        music_source=music_source,
    )
    arcade.run()
