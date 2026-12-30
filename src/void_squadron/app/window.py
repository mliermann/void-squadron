"""Arcade 3.3.3 graphical window with sci-fi pixel HUD, icon gauges, rich parallax space, and attract/auto-play."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from pathlib import Path

import arcade

from void_squadron.audio.cache import SFX_NAMES, ensure_audio_cache, music_stem_specs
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
    PLAYER_HITBOX_RADIUS,
    SAFE_MARGIN_X,
)
from void_squadron.core.events import EventKind
from void_squadron.core.state import (
    DIFFICULTY_ORDER,
    DIFFICULTY_PROFILES,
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
from void_squadron.generation.background import (
    ASTEROID_SPEED_MULT,
    CHUNK_HEIGHT,
    NEBULA_SPEED_MULT,
    PLANET_BASE_DIAMETER_PX,
    PLANET_SPEED_MULT,
    BackgroundProp,
    NebulaPatch,
    star_speed_mult,
)
from void_squadron.generation.planet_tex import generate_terrestrial_planet_rgba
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
        self._sfx: dict[str, list[arcade.Sound]] = {}
        self._music: dict[str, arcade.Sound] = {}
        self._music_player: object | None = None
        self._music_track_key: str | None = None
        self._music_last_vol: float = -1.0
        self._toast_text_str: str = ""
        self._toast_timer: float = 0.0
        self._toast_color: tuple[int, int, int] = COLOR_EMERALD
        self._particles: list[Particle] = []
        self._fx_rng = random.Random(seed ^ 0x5EED_CAFE)
        self._controller = None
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

    def _start_player_run(self) -> None:
        self._replay_bundle = None
        self._replay_mismatch = None
        self._replay_hit_banner = None
        self._replay_last_hit_pos = None
        self._autoplay_active = False
        self._autoplay_restart_timer = 0.0
        self._particles.clear()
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

        self._banner_hint.x = cx
        self._banner_hint.y = cy - 122 * scale
        self._banner_hint.font_size = max(8, round(4.8 * scale))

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
        except Exception:
            self._sfx.clear()
            self._music.clear()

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

    def _desired_music_state(self, view_sim: GameSimulation) -> tuple[str, float]:
        if self._replay_bundle is None and self.sim.phase == GamePhase.PAUSED:
            return (self._music_track_key or "calm", 0.38)
        if self._replay_bundle is None and self.sim.phase == GamePhase.TITLE and not self._autoplay_active:
            return ("calm", 0.72)
        if view_sim.phase == GamePhase.STAGE_CLEAR:
            return ("calm", 0.90)
        if view_sim.phase == GamePhase.GAME_OVER:
            return ("calm", 0.55)
        boss = view_sim.active_boss
        if boss is not None:
            return ("boss" if boss.is_boss else "mini_boss", 1.0)
        biome_key = f"wave:{view_sim.schedule.biome.id}"
        return (biome_key if biome_key in self._music else "wave", 1.0)

    def _sync_music(self, view_sim: GameSimulation) -> None:
        if not self._music:
            return
        if self.smoke_frames > 0:
            return
        track_key, duck_mult = self._desired_music_state(view_sim)
        if track_key not in self._music:
            track_key = next(iter(self._music))
        target_vol = (
            0.0
            if self.settings.muted
            else max(0.0, min(1.0, self.settings.master_volume * self.settings.music_volume * duck_mult))
        )
        if target_vol <= 0.001:
            self._stop_music()
            return
        if self._music_player is None or track_key != self._music_track_key:
            self._stop_music()
            try:
                sound = self._music[track_key]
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
                if self.sim.phase == GamePhase.TITLE:
                    self._restart_attract()
                return
            if symbol in (arcade.key.RIGHT, arcade.key.D):
                self.sim.cycle_difficulty(1)
                if self.sim.phase == GamePhase.TITLE:
                    self._restart_attract()
                return
            if symbol == arcade.key.KEY_1:
                self.sim.set_difficulty(Difficulty.CASUAL)
                if self.sim.phase == GamePhase.TITLE:
                    self._restart_attract()
                return
            if symbol == arcade.key.KEY_2:
                self.sim.set_difficulty(Difficulty.ARCADE)
                if self.sim.phase == GamePhase.TITLE:
                    self._restart_attract()
                return
            if symbol == arcade.key.KEY_3:
                self.sim.set_difficulty(Difficulty.VETERAN)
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
            if self._autoplay_active:
                self._start_player_run()
                return
            if self.sim.phase in (GamePhase.TITLE, GamePhase.GAME_OVER):
                picked = self._hit_test_difficulty(lx, ly)
                if picked is not None:
                    self.sim.set_difficulty(picked)
                    if self.sim.phase == GamePhase.TITLE:
                        self._restart_attract()
                    return
                if self._hit_test_autoplay_button(lx, ly):
                    self._start_autoplay()
                    return
                self._start_player_run()
            else:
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
                if self._replay_bundle is not None:
                    self._replay_last_hit_pos = (ev.x, ev.y)
                    self._replay_hit_banner = f"HIT @ T{ev.tick} (LIVES {sim.player.lives})"
            elif ev.kind == EventKind.SHIELD_HIT:
                self._spawn_explosion(ev.x, ev.y, count=16, speed_max=150.0, palette=shield_palette, ring_radius=32.0, life_max=0.35)
            elif ev.kind == EventKind.BOMB_USED:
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
            elif ev.kind == EventKind.GAME_OVER:
                self._spawn_explosion(sim.player.x, sim.player.y, count=52, speed_max=260.0, palette=player_palette, ring_radius=78.0, life_max=0.9)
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

    def _draw_nebula(self, neb: NebulaPatch, sx: float, sy: float, scale: float) -> None:
        c1 = _hex_to_rgb(neb.color_hex, (76, 29, 149))
        c2 = _hex_to_rgb(neb.secondary_hex, (14, 116, 144))
        core = _hex_to_rgb(neb.core_hex, (254, 243, 199))
        w = neb.width * scale
        h = neb.height * scale
        a_base = max(18, min(145, int(neb.alpha * 255)))
        tilt_rad = math.radians(neb.tilt)
        ct, st = math.cos(tilt_rad), math.sin(tilt_rad)

        def to_rot(lx: float, ly: float) -> tuple[float, float]:
            return sx + lx * ct - ly * st, sy + lx * st + ly * ct

        if neb.kind == "galaxy":
            aspect = max(0.35, min(0.95, h / max(1.0, w)))
            rx = w * 0.48
            ry = rx * aspect

            if neb.variant == "elliptical_galaxy":
                for mult, a_fac, rgb in (
                    (1.15, 0.24, c2),
                    (0.86, 0.42, c1),
                    (0.58, 0.65, c1),
                    (0.34, 0.85, core),
                    (0.16, 1.0, (255, 252, 240)),
                ):
                    arcade.draw_ellipse_filled(
                        sx, sy, w * mult, h * mult,
                        (rgb[0], rgb[1], rgb[2], max(12, min(205, int(a_base * a_fac)))),
                        tilt_angle=neb.tilt,
                    )
                return

            if neb.variant == "ring_galaxy":
                arcade.draw_ellipse_filled(
                    sx, sy, w * 0.92, h * 0.92,
                    (c2[0], c2[1], c2[2], max(10, int(a_base * 0.22))),
                    tilt_angle=neb.tilt,
                )
                arcade.draw_ellipse_outline(
                    sx, sy, w * 0.84, h * 0.84,
                    (c1[0], c1[1], c1[2], max(24, min(180, int(a_base * 0.88)))),
                    border_width=max(2.0, 5.5 * scale),
                    tilt_angle=neb.tilt,
                )
                arcade.draw_ellipse_outline(
                    sx, sy, w * 0.78, h * 0.78,
                    (c2[0], c2[1], c2[2], max(18, min(155, int(a_base * 0.65)))),
                    border_width=max(1.0, 2.2 * scale),
                    tilt_angle=neb.tilt,
                )
                for idx in range(10):
                    ang = (idx / 10.0) * math.tau
                    kx, ky = to_rot(math.cos(ang) * rx * 0.88, math.sin(ang) * ry * 0.88)
                    arcade.draw_circle_filled(
                        kx, ky, max(1.2, (1.8 + (idx % 3) * 0.5) * scale),
                        (core[0], core[1], core[2], max(28, min(195, int(a_base * 0.9)))),
                    )
                cx_off, cy_off = to_rot(rx * 0.08, -ry * 0.05)
                arcade.draw_circle_filled(cx_off, cy_off, max(3.5, rx * 0.16), (c2[0], c2[1], c2[2], int(a_base * 0.55)))
                arcade.draw_circle_filled(cx_off, cy_off, max(2.2, rx * 0.09), (core[0], core[1], core[2], min(220, int(a_base * 1.4))))
                return

            # spiral_galaxy or barred_spiral
            arcade.draw_ellipse_filled(
                sx, sy, w * 1.06, h * 1.06,
                (c2[0], c2[1], c2[2], max(10, int(a_base * 0.20))),
                tilt_angle=neb.tilt,
            )
            if neb.variant == "barred_spiral":
                arcade.draw_ellipse_filled(
                    sx, sy, w * 0.44, h * 0.16,
                    (core[0], core[1], core[2], max(24, min(175, int(a_base * 0.82)))),
                    tilt_angle=neb.tilt,
                )

            arm_count = max(2, min(3, neb.arms))
            steps = 11
            for arm_idx in range(arm_count):
                arm_base = arm_idx * (math.tau / arm_count)
                for step in range(1, steps + 1):
                    frac = step / steps
                    theta = arm_base + frac * 2.55
                    rad_x = (0.14 + 0.84 * frac) * rx
                    rad_y = (0.14 + 0.84 * frac) * ry
                    px_g, py_g = to_rot(math.cos(theta) * rad_x, math.sin(theta) * rad_y)
                    blob_r = max(1.8, (1.0 - frac * 0.62) * (w * 0.085))
                    arm_col = c1 if step % 2 == 0 else c2
                    blob_a = max(14, min(175, int(a_base * (1.05 - frac * 0.65))))
                    arcade.draw_circle_filled(px_g, py_g, blob_r, (arm_col[0], arm_col[1], arm_col[2], blob_a))
                    if step in (3, 6, 9):
                        arcade.draw_circle_filled(
                            px_g, py_g, max(1.1, blob_r * 0.38),
                            (core[0], core[1], core[2], min(200, int(blob_a * 1.15))),
                        )

            # Luminous galactic core bulge
            arcade.draw_ellipse_filled(
                sx, sy, w * 0.28, h * 0.28,
                (c2[0], c2[1], c2[2], max(22, min(185, int(a_base * 0.85)))),
                tilt_angle=neb.tilt,
            )
            arcade.draw_ellipse_filled(
                sx, sy, w * 0.16, h * 0.16,
                (core[0], core[1], core[2], max(38, min(230, int(a_base * 1.45)))),
                tilt_angle=neb.tilt,
            )
            arcade.draw_circle_filled(sx, sy, max(1.8, w * 0.032), (255, 255, 255, min(240, int(a_base * 1.7))))
            return

        # Visually distinct nebula silhouettes
        if neb.variant == "planetary_ring":
            arcade.draw_ellipse_filled(
                sx, sy, w * 0.92, h * 0.92,
                (c1[0], c1[1], c1[2], max(14, int(a_base * 0.30))),
                tilt_angle=neb.tilt,
            )
            arcade.draw_ellipse_outline(
                sx, sy, w * 0.72, h * 0.72,
                (c1[0], c1[1], c1[2], max(28, min(170, int(a_base * 0.85)))),
                border_width=max(4.0, 12.0 * scale),
                tilt_angle=neb.tilt,
            )
            arcade.draw_ellipse_outline(
                sx, sy, w * 0.56, h * 0.56,
                (c2[0], c2[1], c2[2], max(24, min(165, int(a_base * 0.78)))),
                border_width=max(2.5, 6.5 * scale),
                tilt_angle=neb.tilt,
            )
            arcade.draw_ellipse_outline(
                sx, sy, w * 0.64, h * 0.64,
                (core[0], core[1], core[2], max(16, min(130, int(a_base * 0.45)))),
                border_width=max(1.0, 2.0 * scale),
                tilt_angle=neb.tilt,
            )
            arcade.draw_circle_filled(sx, sy, max(1.6, 2.4 * scale), (248, 250, 252, min(230, int(a_base * 1.8))))
            return

        if neb.variant == "bipolar_jet":
            for sign in (-1.0, 1.0):
                lx_c, ly_c = to_rot(sign * w * 0.22, 0.0)
                arcade.draw_ellipse_filled(
                    lx_c, ly_c, w * 0.56, h * 0.76,
                    (c1[0], c1[1], c1[2], max(18, int(a_base * 0.55))),
                    tilt_angle=neb.tilt,
                )
                kx_c, ky_c = to_rot(sign * w * 0.28, 0.0)
                arcade.draw_ellipse_filled(
                    kx_c, ky_c, w * 0.34, h * 0.46,
                    (c2[0], c2[1], c2[2], max(22, int(a_base * 0.68))),
                    tilt_angle=neb.tilt,
                )
            arcade.draw_ellipse_filled(
                sx, sy, w * 0.14, h * 0.48,
                (core[0], core[1], core[2], max(26, min(180, int(a_base * 0.9)))),
                tilt_angle=neb.tilt,
            )
            arcade.draw_circle_filled(sx, sy, max(1.8, 3.0 * scale), (255, 255, 255, min(225, int(a_base * 1.6))))
            return

        if neb.variant == "pillar_rift":
            arcade.draw_ellipse_filled(
                sx, sy, w, h * 0.88,
                (c1[0], c1[1], c1[2], max(18, int(a_base * 0.46))),
                tilt_angle=neb.tilt,
            )
            for idx, (ox_f, oy_f, pw_f, ph_f) in enumerate((
                (-0.18, -0.06, 0.24, 0.64),
                (0.04, 0.04, 0.20, 0.54),
                (0.24, -0.08, 0.16, 0.44),
            )):
                px_r, py_r = to_rot(ox_f * w, oy_f * h)
                arcade.draw_ellipse_filled(
                    px_r, py_r, w * pw_f, h * ph_f,
                    (c2[0], c2[1], c2[2], max(22, int(a_base * 0.62))),
                    tilt_angle=neb.tilt + 12.0,
                )
                rx_tip, ry_tip = to_rot(ox_f * w + w * 0.03, (oy_f + ph_f * 0.42) * h)
                arcade.draw_circle_filled(
                    rx_tip, ry_tip, max(1.5, (2.2 + (idx == 0)) * scale),
                    (core[0], core[1], core[2], min(210, int(a_base * 1.3))),
                )
            return

        # emission_cloud (bright textured multi-lobe nebula + embedded star nursery)
        arcade.draw_ellipse_filled(
            sx, sy, w, h,
            (c1[0], c1[1], c1[2], max(16, int(a_base * 0.42))),
            tilt_angle=neb.tilt,
        )
        arcade.draw_ellipse_filled(
            sx + w * 0.14, sy - h * 0.10, w * 0.72, h * 0.68,
            (c2[0], c2[1], c2[2], max(20, int(a_base * 0.62))),
            tilt_angle=neb.tilt - 18.0,
        )
        arcade.draw_ellipse_filled(
            sx - w * 0.12, sy + h * 0.09, w * 0.48, h * 0.42,
            (c1[0], c1[1], c1[2], max(24, int(a_base * 0.78))),
            tilt_angle=neb.tilt + 14.0,
        )
        arcade.draw_ellipse_filled(
            sx, sy, w * 0.28, h * 0.22,
            (core[0], core[1], core[2], max(18, int(a_base * 0.45))),
            tilt_angle=neb.tilt,
        )
        for sx_f, sy_f in ((-0.08, 0.04), (0.06, -0.05), (0.0, 0.02)):
            nx_k, ny_k = to_rot(sx_f * w, sy_f * h)
            arcade.draw_circle_filled(nx_k, ny_k, max(1.3, 1.9 * scale), (255, 255, 255, min(215, int(a_base * 1.35))))

    def _draw_moon(
        self,
        mx: float,
        my: float,
        moon_radius: float,
        color_hex: str,
        index: int,
    ) -> None:
        mc = _hex_to_rgb(color_hex, (203, 213, 225))
        arcade.draw_circle_filled(mx, my, moon_radius * 1.18, (mc[0], mc[1], mc[2], 38))
        arcade.draw_circle_filled(mx, my, moon_radius, mc)
        if moon_radius >= 3.5:
            crater_col = (max(0, mc[0] - 42), max(0, mc[1] - 42), max(0, mc[2] - 42), 130)
            cx_s = -0.25 if index % 2 == 0 else 0.22
            arcade.draw_circle_filled(mx + moon_radius * cx_s, my + moon_radius * 0.22, max(1.0, moon_radius * 0.22), crater_col)
            arcade.draw_circle_filled(mx - moon_radius * 0.14, my - moon_radius * 0.26, max(1.0, moon_radius * 0.15), crater_col)
        arcade.draw_circle_filled(
            mx + moon_radius * 0.26,
            my - moon_radius * 0.16,
            moon_radius * 0.72,
            (10, 16, 32, 110),
        )

    def _draw_planet(self, prop: BackgroundProp, sx: float, sy: float, scale: float) -> None:
        size = PLANET_BASE_DIAMETER_PX * prop.scale * scale
        radius = size * 0.5
        variant = prop.variant
        orbit_tilt = math.radians(prop.rotation - 14.0)
        oct_c, oct_s = math.cos(orbit_tilt), math.sin(orbit_tilt)

        moon_positions: list[tuple[float, float, float, float, str, int]] = []
        for idx, moon in enumerate(prop.moons):
            ang = math.radians((moon.angle_deg + moon.orbit_speed * self._elapsed) % 360.0)
            orbit_rx = radius * moon.distance_mult
            orbit_ry = orbit_rx * 0.38
            lx = math.cos(ang) * orbit_rx
            ly = math.sin(ang) * orbit_ry
            mx = sx + lx * oct_c - ly * oct_s
            my = sy + lx * oct_s + ly * oct_c
            m_rad = max(5.5 * scale, min(20.0 * scale, radius * moon.scale))
            depth = math.sin(ang)  # > 0 means behind the planet disc
            moon_positions.append((mx, my, m_rad, depth, moon.color_hex, idx))
            arcade.draw_ellipse_outline(
                sx,
                sy,
                orbit_rx * 2.0,
                orbit_ry * 2.0,
                (148, 163, 184, 34),
                border_width=max(0.8, 0.9 * scale),
                tilt_angle=prop.rotation - 14.0,
            )

        for mx, my, m_rad, depth, m_hex, idx in moon_positions:
            if depth > 0.0:
                self._draw_moon(mx, my, m_rad, m_hex, idx)

        drew_sprite = False
        if variant in ("terrestrial", "ocean_terra", "earth"):
            tex_var = "ocean_terra" if variant == "ocean_terra" else "terrestrial"
            tex_seed = prop.cluster_id % 3
            ptex = (
                self._textures.get(f"prop:planet:{tex_var}:{tex_seed}")
                or self._textures.get(f"prop:planet:{tex_var}:0")
            )
            if ptex:
                # Globe disc occupies 0.87 of the procedural 96x96 canvas (leaving 13% for limb glow)
                tex_draw_sz = size / 0.87
                arcade.draw_texture_rect(
                    ptex,
                    arcade.XYWH(sx, sy, tex_draw_sz, tex_draw_sz),
                    angle=prop.rotation,
                    pixelated=False,
                )
                drew_sprite = True

        if not drew_sprite and variant in ("terrestrial", "ocean_terra", "earth"):
            # Procedural vector fallback for terrestrial planets
            ocean_col = (18, 108, 164) if variant == "ocean_terra" else (22, 88, 164)
            land_col = (44, 152, 98) if variant == "ocean_terra" else (52, 138, 72)
            arcade.draw_circle_filled(sx, sy, radius * 1.09, (86, 194, 255, 42))
            arcade.draw_circle_filled(sx, sy, radius, ocean_col)
            arcade.draw_ellipse_filled(
                sx - radius * 0.16, sy + radius * 0.12, radius * 0.78, radius * 0.56,
                land_col, tilt_angle=prop.rotation + 18.0,
            )
            arcade.draw_ellipse_filled(
                sx + radius * 0.20, sy - radius * 0.18, radius * 0.54, radius * 0.36,
                (96, 128, 68), tilt_angle=prop.rotation - 14.0,
            )
            arcade.draw_ellipse_filled(
                sx, sy + radius * 0.72, radius * 0.74, radius * 0.24,
                (238, 246, 255, 210), tilt_angle=prop.rotation,
            )
            arcade.draw_ellipse_filled(
                sx - radius * 0.08, sy + radius * 0.24, radius * 1.35, radius * 0.22,
                (248, 252, 255, 115), tilt_angle=prop.rotation + 12.0,
            )
            arcade.draw_circle_filled(sx + radius * 0.28, sy - radius * 0.16, radius * 0.78, (8, 16, 36, 115))
        elif not drew_sprite and variant == "ringed_gas":
            # Back ring arc, warm gas giant body with bands, and front ring rim
            arcade.draw_ellipse_outline(
                sx, sy, radius * 3.1, radius * 0.85, (217, 179, 130, 145),
                border_width=max(2.0, 4.5 * prop.scale * scale), tilt_angle=prop.rotation - 16.0,
            )
            arcade.draw_circle_filled(sx, sy, radius, (194, 142, 86))
            arcade.draw_ellipse_filled(
                sx, sy + radius * 0.20, radius * 1.88, radius * 0.45,
                (234, 198, 140, 135), tilt_angle=prop.rotation - 10.0,
            )
            arcade.draw_ellipse_filled(
                sx, sy - radius * 0.24, radius * 1.80, radius * 0.40,
                (148, 92, 54, 155), tilt_angle=prop.rotation - 10.0,
            )
            arcade.draw_circle_filled(sx + radius * 0.26, sy - radius * 0.14, radius * 0.78, (15, 23, 42, 95))
            arcade.draw_ellipse_outline(
                sx, sy, radius * 2.55, radius * 0.68, (250, 232, 198, 110),
                border_width=max(1.0, 2.0 * prop.scale * scale), tilt_angle=prop.rotation - 16.0,
            )
        elif not drew_sprite and variant == "ice_giant":
            arcade.draw_circle_filled(sx, sy, radius * 1.08, (56, 189, 248, 42))
            arcade.draw_circle_filled(sx, sy, radius, (56, 139, 198))
            arcade.draw_ellipse_filled(
                sx, sy + radius * 0.28, radius * 1.78, radius * 0.34,
                (186, 230, 253, 130), tilt_angle=prop.rotation,
            )
            arcade.draw_ellipse_filled(
                sx, sy - radius * 0.20, radius * 1.82, radius * 0.30,
                (14, 116, 144, 140), tilt_angle=prop.rotation,
            )
            arcade.draw_circle_filled(sx + radius * 0.28, sy - radius * 0.15, radius * 0.78, (7, 15, 33, 105))
        elif not drew_sprite and variant == "lava_world":
            arcade.draw_circle_filled(sx, sy, radius * 1.08, (244, 63, 94, 46))
            arcade.draw_circle_filled(sx, sy, radius, (68, 28, 36))
            arcade.draw_ellipse_filled(
                sx - radius * 0.18, sy + radius * 0.18, radius * 1.15, radius * 0.22,
                (249, 115, 22, 175), tilt_angle=prop.rotation + 24.0,
            )
            arcade.draw_ellipse_filled(
                sx + radius * 0.16, sy - radius * 0.22, radius * 0.92, radius * 0.18,
                (244, 63, 94, 160), tilt_angle=prop.rotation - 18.0,
            )
            arcade.draw_circle_filled(sx + radius * 0.22, sy - radius * 0.12, radius * 0.72, (15, 10, 18, 95))
        elif not drew_sprite:  # desert_world
            arcade.draw_circle_filled(sx, sy, radius * 1.06, (217, 119, 6, 36))
            arcade.draw_circle_filled(sx, sy, radius, (180, 115, 68))
            arcade.draw_ellipse_filled(
                sx, sy + radius * 0.14, radius * 1.72, radius * 0.36,
                (217, 154, 96, 120), tilt_angle=prop.rotation + 8.0,
            )
            arcade.draw_circle_filled(sx - radius * 0.22, sy - radius * 0.18, radius * 0.24, (132, 76, 44, 140))
            arcade.draw_circle_filled(sx + radius * 0.26, sy - radius * 0.16, radius * 0.76, (28, 18, 12, 95))

        for mx, my, m_rad, depth, m_hex, idx in moon_positions:
            if depth <= 0.0:
                self._draw_moon(mx, my, m_rad, m_hex, idx)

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
            self._banner_hint.text = "←/→ 1-3 DIFFICULTY · E AUTO-PLAY · ENTER LAUNCH"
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
        nx, ny = -sa, ca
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
        biome = sim.schedule.biome
        bg_color = _hex_to_rgb(biome.palette.get("void", "#070f21"), COLOR_BG)
        star_rgb = _hex_to_rgb(biome.palette.get("stars", "#dbeafe"), (219, 234, 254))

        # Outer letterbox & biome-tinted scaled playfield background
        arcade.draw_lrbt_rectangle_filled(0, self.width, 0, self.height, COLOR_LETTERBOX)
        arcade.draw_lrbt_rectangle_filled(ox, ox + pw, oy, oy + ph, bg_color)

        scroll = sim.background.scroll_y
        # Clip background elements cleanly inside the playfield rectangle during resize/letterboxing
        prev_scissor = self.ctx.scissor
        self.ctx.scissor = (int(ox), int(oy), max(1, int(pw)), max(1, int(ph)))
        try:
            # Pass 1: occasional star nebulae gliding continuously from above the top edge
            neb_scroll = scroll * NEBULA_SPEED_MULT
            for chunk in sim.background.chunks_for_layer(
                NEBULA_SPEED_MULT, margin_bottom=240.0, margin_top=240.0
            ):
                chunk_origin = chunk.chunk_index * CHUNK_HEIGHT
                for neb in chunk.nebulae:
                    ny_log = chunk_origin + neb.y - neb_scroll
                    half_ext = max(neb.width, neb.height) * 0.65
                    if -half_ext <= ny_log <= LOGICAL_HEIGHT + half_ext:
                        nx_s, ny_s, _ = self._to_screen(neb.x, ny_log)
                        self._draw_nebula(neb, nx_s, ny_s, scale)

            # Pass 2: multi-speed stars gliding continuously with zero modulo wraparound
            star_layers = max(3, biome.parallax_layers)
            for layer_idx in range(star_layers):
                sm = star_speed_mult(layer_idx)
                layer_scroll = scroll * sm
                for chunk in sim.background.chunks_for_layer(sm, margin_bottom=16.0, margin_top=16.0):
                    chunk_origin = chunk.chunk_index * CHUNK_HEIGHT
                    for star in chunk.stars:
                        if star.layer != layer_idx:
                            continue
                        sy_log = chunk_origin + star.y - layer_scroll
                        if -12.0 <= sy_log <= LOGICAL_HEIGHT + 12.0:
                            sx_s, sy_s, _ = self._to_screen(star.x, sy_log)
                            col = (star_rgb[0], star_rgb[1], star_rgb[2], int(star.alpha * 255))
                            arcade.draw_circle_filled(sx_s, sy_s, max(1.0, star.size * scale * 0.95), col)

            # Pass 3: planets entering gradually from above and exiting below (accounts for outer rings & moons)
            planet_scroll = scroll * PLANET_SPEED_MULT
            for chunk in sim.background.chunks_for_layer(
                PLANET_SPEED_MULT, margin_bottom=280.0, margin_top=280.0
            ):
                chunk_origin = chunk.chunk_index * CHUNK_HEIGHT
                for prop in chunk.props:
                    if prop.kind != "planet":
                        continue
                    py_log = chunk_origin + prop.y - planet_scroll
                    max_moon = max((m.distance_mult for m in prop.moons), default=1.0)
                    half_h = (PLANET_BASE_DIAMETER_PX * 0.5 * prop.scale) * max(1.6, max_moon + 0.35)
                    if -half_h <= py_log <= LOGICAL_HEIGHT + half_h:
                        px_s, py_s, _ = self._to_screen(prop.x, py_log)
                        self._draw_planet(prop, px_s, py_s, scale)

            # Pass 4: rotating asteroid clusters entering smoothly from above and exiting below
            asteroid_scroll = scroll * ASTEROID_SPEED_MULT
            atex = self._textures.get("prop:asteroid")
            if atex:
                for chunk in sim.background.chunks_for_layer(
                    ASTEROID_SPEED_MULT, margin_bottom=115.0, margin_top=115.0
                ):
                    chunk_origin = chunk.chunk_index * CHUNK_HEIGHT
                    for prop in chunk.props:
                        if prop.kind != "asteroid":
                            continue
                        py_log = chunk_origin + prop.y - asteroid_scroll
                        half_h = 96.0 * prop.scale * 0.65
                        if -half_h <= py_log <= LOGICAL_HEIGHT + half_h:
                            px_s, py_s, _ = self._to_screen(prop.x, py_log)
                            size = 96.0 * prop.scale * scale
                            angle = (prop.rotation + prop.spin_speed * self._elapsed) % 360.0
                            arcade.draw_texture_rect(
                                atex,
                                arcade.XYWH(px_s, py_s, size, size),
                                angle=angle,
                                pixelated=True,
                            )
        finally:
            self.ctx.scissor = prev_scissor

        # Pickups (20x20 logical -> 40x40 at 2x, proportional to 48x48 player ship)
        for item in sim.pickups:
            ix, iy, _ = self._to_screen(item.x, item.y)
            ptex = self._textures.get(f"pickup:{item.pickup_id}")
            arcade.draw_circle_outline(ix, iy, 12.5 * scale, (56, 189, 248, 125), max(1, round(scale)))
            if ptex:
                arcade.draw_texture_rect(ptex, arcade.XYWH(ix, iy, 20 * scale, 20 * scale), pixelated=True)
            else:
                arcade.draw_circle_filled(ix, iy, 7 * scale, COLOR_AMBER)
                arcade.draw_circle_outline(ix, iy, 9.5 * scale, COLOR_WHITE, max(1, round(scale)))

        # Player ship
        p = sim.player
        px, py, _ = self._to_screen(p.x, p.y)
        tex = self._textures.get("player")
        if tex:
            arcade.draw_texture_rect(tex, arcade.XYWH(px, py, 48 * scale, 48 * scale), pixelated=True)
        else:
            arcade.draw_triangle_filled(
                px, py + 16 * scale, px - 14 * scale, py - 14 * scale, px + 14 * scale, py - 14 * scale, COLOR_CYAN,
            )
        if p.shield_timer > 0.0:
            arcade.draw_circle_outline(px, py, 28 * scale, COLOR_EMERALD, max(2, round(1.5 * scale)))

        # Enemies (rotated 180 deg so all factions face downward toward the player)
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
                arcade.draw_texture_rect(etex, arcade.XYWH(ex, ey, w, h), angle=180.0, pixelated=True)
            else:
                arcade.draw_circle_filled(ex, ey, e.radius * scale, COLOR_AMBER)

        # Projectiles
        for b in sim.projectiles:
            self._draw_projectile(b, scale)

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
            self._draw_banner("PAUSED", "PRESS P OR ESC TO RESUME", COLOR_CYAN)
        elif self.sim.phase == GamePhase.STAGE_CLEAR:
            self._draw_banner("STAGE CLEAR", f"ENTERING SECTOR {self.sim.stage_index + 1}", COLOR_EMERALD)
        elif self._replay_bundle is not None and self.sim.phase == GamePhase.GAME_OVER:
            self._draw_banner(
                "REPLAY END",
                self._replay_hit_banner or f"SCORE {self.sim.score:07d} · [R] RESTART · [ESC] MENU",
                COLOR_ROSE,
            )
        elif self.sim.phase == GamePhase.GAME_OVER and not self._autoplay_active:
            self._draw_banner(
                "GAME OVER",
                f"SCORE {self.sim.score:07d} — ENTER OR CLICK",
                COLOR_FUCHSIA,
                show_difficulty_selector=True,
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
    )
    arcade.run()
