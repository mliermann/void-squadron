"""Pure-stdlib gzipped JSONL telemetry recorder, threat metrics, and RLE input replay format."""

from __future__ import annotations

import gzip
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from void_squadron.core.constants import LOGICAL_WIDTH, MINE_BLAST_RADIUS, PLAYER_BASE_SPEED, SAFE_MARGIN_X
from void_squadron.entities import InputFrame, ProjectileEntity

TELEMETRY_SCHEMA_VERSION = 2
REPLAY_FORMAT_VERSION = 1
DEFAULT_SAMPLE_EVERY = 10  # 6 Hz at 60 Hz fixed tick
CORRIDOR_BINS = 12
CORRIDOR_LOOKAHEAD_SECONDS = 0.40


@dataclass(frozen=True, slots=True)
class ThreatMetrics:
    """Instantaneous local danger metrics shared between telemetry sampling and debug overlays."""

    bullets_60: int
    bullets_120: int
    escape_openness: float  # 0.0 (walled off) .. 1.0 (completely clear)
    min_tti: float | None  # shortest predicted time-to-impact within lookahead
    blocked_lanes: tuple[bool, ...]
    nearest_open_lane_px: float = 0.0
    open_lane_center_x: float = LOGICAL_WIDTH * 0.5
    reachability: float = 0.0  # >1.0 means nearest open lane is unreachable before min_tti


def compute_threat_metrics(
    player_x: float,
    player_y: float,
    projectiles: list[ProjectileEntity],
    *,
    player_radius: float = 5.0,
    lookahead_s: float = CORRIDOR_LOOKAHEAD_SECONDS,
    num_lanes: int = CORRIDOR_BINS,
) -> ThreatMetrics:
    """Compute nearby bullet density, escape-corridor openness, and reachability at player.y."""
    b60 = 0
    b120 = 0
    min_tti: float | None = None
    blocked = [False] * num_lanes
    usable_w = LOGICAL_WIDTH - SAFE_MARGIN_X * 2.0
    lane_w = usable_w / num_lanes

    for b in projectiles:
        if b.from_player or (b.is_mine and b.mine_state == "fading"):
            continue
        dx = b.x - player_x
        dy = b.y - player_y
        dist = math.hypot(dx, dy)
        if dist <= 120.0:
            b120 += 1
            if dist <= 60.0:
                b60 += 1

        if b.is_mine and b.mine_state == "priming":
            blast_pad = MINE_BLAST_RADIUS + player_radius + 4.0
            if dist <= blast_pad + 8.0:
                t_blast = max(0.01, b.mine_timer)
                if t_blast <= lookahead_s and (min_tti is None or t_blast < min_tti):
                    min_tti = t_blast
            if abs(dy) <= blast_pad:
                horiz_reach = math.sqrt(max(0.0, blast_pad * blast_pad - dy * dy))
                for idx in range(num_lanes):
                    lane_center = SAFE_MARGIN_X + (idx + 0.5) * lane_w
                    if abs(b.x - lane_center) <= lane_w * 0.5 + horiz_reach:
                        blocked[idx] = True
            continue

        # Predict shortest time-to-impact against player's current position
        rel_vx = b.vx
        rel_vy = b.vy
        v2 = rel_vx * rel_vx + rel_vy * rel_vy
        if v2 > 1e-4:
            t_closest = max(0.0, min(lookahead_s, -((dx * rel_vx) + (dy * rel_vy)) / v2))
            cx = dx + rel_vx * t_closest
            cy = dy + rel_vy * t_closest
            if math.hypot(cx, cy) <= (b.radius + player_radius + 8.0):
                if min_tti is None or t_closest < min_tti:
                    min_tti = t_closest

        # Check which horizontal lanes at player.y will be swept by this bullet
        if abs(b.vy) > 1e-3:
            t_y = (player_y - b.y) / b.vy
            if 0.0 <= t_y <= lookahead_s:
                hit_x = b.x + b.vx * t_y
                pad = b.radius + player_radius + 4.0
                for idx in range(num_lanes):
                    lane_center = SAFE_MARGIN_X + (idx + 0.5) * lane_w
                    if abs(hit_x - lane_center) <= lane_w * 0.5 + pad:
                        blocked[idx] = True
        elif abs(b.y - player_y) <= b.radius + player_radius + 10.0:
            for idx in range(num_lanes):
                lane_center = SAFE_MARGIN_X + (idx + 0.5) * lane_w
                if abs(b.x - lane_center) <= lane_w * 0.5 + b.radius + player_radius:
                    blocked[idx] = True

    open_centers = [
        SAFE_MARGIN_X + (idx + 0.5) * lane_w
        for idx, flag in enumerate(blocked)
        if not flag
    ]
    open_count = len(open_centers)
    if open_centers:
        best_center = min(open_centers, key=lambda cx: abs(cx - player_x))
        nearest_px = max(0.0, abs(best_center - player_x) - lane_w * 0.4)
        if min_tti is not None:
            reach = nearest_px / max(1.0, PLAYER_BASE_SPEED * max(0.04, min_tti))
        else:
            reach = 0.0
    else:
        best_center = LOGICAL_WIDTH * 0.5
        nearest_px = usable_w
        reach = 9.99 if min_tti is not None else 1.5

    return ThreatMetrics(
        bullets_60=b60,
        bullets_120=b120,
        escape_openness=round(open_count / max(1, num_lanes), 3),
        min_tti=round(min_tti, 3) if min_tti is not None else None,
        blocked_lanes=tuple(blocked),
        nearest_open_lane_px=round(nearest_px, 1),
        open_lane_center_x=round(best_center, 1),
        reachability=round(min(9.99, reach), 3),
    )


def quantize_input(inp: InputFrame, steps: int = 16) -> InputFrame:
    """Round analog movement to a coarse grid before simulation so RLE replays compress tightly while staying bit-exact."""
    mx = round(max(-1.0, min(1.0, inp.move_x)) * steps) / steps
    my = round(max(-1.0, min(1.0, inp.move_y)) * steps) / steps
    return InputFrame(
        move_x=mx,
        move_y=my,
        fire=inp.fire,
        focus=inp.focus,
        roll_or_bomb=inp.roll_or_bomb,
    )


def _pack_input(inp: InputFrame) -> tuple[float, float, int]:
    """Pack InputFrame into (move_x, move_y, flags) preserving exact IEEE-754 floats for bit-exact replay."""
    flags = (1 if inp.fire else 0) | (2 if inp.focus else 0) | (4 if inp.roll_or_bomb else 0)
    return float(inp.move_x), float(inp.move_y), flags


def encode_rle_inputs(frames: list[InputFrame]) -> list[list[float | int]]:
    """Run-length encode InputFrames as [count, move_x, move_y, flags]."""
    if not frames:
        return []
    out: list[list[float | int]] = []
    cur = _pack_input(frames[0])
    count = 1
    for frame in frames[1:]:
        q = _pack_input(frame)
        if q == cur:
            count += 1
        else:
            out.append([count, cur[0], cur[1], cur[2]])
            cur = q
            count = 1
    out.append([count, cur[0], cur[1], cur[2]])
    return out


def decode_rle_inputs(runs: list[list[float | int]]) -> list[InputFrame]:
    """Expand RLE input runs back into a flat InputFrame list."""
    frames: list[InputFrame] = []
    for entry in runs:
        count, mx, my, flags = int(entry[0]), float(entry[1]), float(entry[2]), int(entry[3])
        frame = InputFrame(
            move_x=mx,
            move_y=my,
            fire=bool(flags & 1),
            focus=bool(flags & 2),
            roll_or_bomb=bool(flags & 4),
        )
        frames.extend([frame] * count)
    return frames


@dataclass(frozen=True, slots=True)
class ReplayBundle:
    metadata: dict[str, Any]
    inputs: list[InputFrame]
    checkpoints: list[tuple[int, str]]


class TelemetryRecorder:
    """Unbounded recording sink producing paired `.telemetry.jsonl.gz` and `.replay.json.gz` files."""

    def __init__(
        self,
        output_dir: Path | None = None,
        run_id: str = "run",
        *,
        sample_every: int = DEFAULT_SAMPLE_EVERY,
        checkpoint_every: int = 60,
        policy_name: str = "human",
        policy_meta: dict[str, Any] | None = None,
        in_memory: bool = False,
    ) -> None:
        self.output_dir = Path(output_dir) if output_dir is not None else None
        self.run_id = run_id
        self.sample_every = max(1, sample_every)
        self.checkpoint_every = max(1, checkpoint_every)
        self.policy_name = policy_name
        self.policy_meta = dict(policy_meta or {})
        self.in_memory = in_memory

        self.header: dict[str, Any] = {}
        self.records: list[dict[str, Any]] = []
        self._inputs: list[InputFrame] = []
        self._checkpoints: list[tuple[int, str]] = []
        self._last_decision: str = ""
        self._finalized: bool = False
        self._gz_fp: gzip.GzipFile | None = None
        self.telemetry_path: Path | None = None
        self.replay_path: Path | None = None

        if self.output_dir is not None and not self.in_memory:
            self.output_dir.mkdir(parents=True, exist_ok=True)
            self.telemetry_path = self.output_dir / f"{self.run_id}.telemetry.jsonl.gz"
            self.replay_path = self.output_dir / f"{self.run_id}.replay.json.gz"
            self._gz_fp = gzip.open(self.telemetry_path, "wt", encoding="utf-8")

    def _write_record(self, rec: dict[str, Any]) -> None:
        if self.in_memory or self._gz_fp is None:
            self.records.append(rec)
        else:
            self._gz_fp.write(json.dumps(rec, separators=(",", ":")) + "\n")

    def write_header(self, payload: dict[str, Any]) -> None:
        self.header = {
            "type": "header",
            "schema_version": TELEMETRY_SCHEMA_VERSION,
            "run_id": self.run_id,
            "policy": self.policy_name,
            "policy_meta": self.policy_meta,
            **payload,
        }
        self._write_record(self.header)

    def set_decision_reason(self, reason: str) -> None:
        self._last_decision = reason

    def record_input(self, inp: InputFrame) -> None:
        self._inputs.append(inp)

    def record_event(self, kind: str, tick: int, **data: Any) -> None:
        rec: dict[str, Any] = {"type": "event", "kind": kind, "tick": tick, **data}
        self._write_record(rec)

    def record_sample(self, tick: int, **data: Any) -> None:
        rec: dict[str, Any] = {"type": "sample", "tick": tick, **data}
        if self._last_decision:
            rec["decision"] = self._last_decision
        self._write_record(rec)

    def record_checkpoint(self, tick: int, state_hash: str) -> None:
        if tick % self.checkpoint_every == 0:
            self._checkpoints.append((tick, state_hash))

    def finalize(
        self,
        *,
        ticks: int,
        score: int,
        stage_reached: int,
        outcome: str,
        seed: int,
        difficulty: str,
        content_hash: str,
    ) -> tuple[Path | None, Path | None]:
        if self._finalized:
            return self.telemetry_path, self.replay_path
        self._finalized = True

        self.record_event(
            "run_summary",
            ticks,
            score=score,
            stage_reached=stage_reached,
            outcome=outcome,
            policy=self.policy_name,
        )

        if self._gz_fp is not None:
            self._gz_fp.close()
            self._gz_fp = None

        if self.replay_path is not None and not self.in_memory:
            replay_doc = {
                "version": REPLAY_FORMAT_VERSION,
                "run_id": self.run_id,
                "content_hash": content_hash,
                "seed": seed,
                "difficulty": difficulty,
                "policy": self.policy_name,
                "policy_meta": self.policy_meta,
                "ticks": ticks,
                "score": score,
                "stage_reached": stage_reached,
                "outcome": outcome,
                "checkpoint_every": self.checkpoint_every,
                "checkpoints": [[t, h] for t, h in self._checkpoints],
                "inputs_rle": encode_rle_inputs(self._inputs),
            }
            with gzip.open(self.replay_path, "wt", encoding="utf-8") as rfp:
                json.dump(replay_doc, rfp, separators=(",", ":"))

        return self.telemetry_path, self.replay_path

    def build_replay_bundle(
        self,
        *,
        ticks: int,
        score: int,
        stage_reached: int,
        outcome: str,
        seed: int,
        difficulty: str,
        content_hash: str,
    ) -> ReplayBundle:
        return ReplayBundle(
            metadata={
                "version": REPLAY_FORMAT_VERSION,
                "run_id": self.run_id,
                "content_hash": content_hash,
                "seed": seed,
                "difficulty": difficulty,
                "policy": self.policy_name,
                "policy_meta": self.policy_meta,
                "ticks": ticks,
                "score": score,
                "stage_reached": stage_reached,
                "outcome": outcome,
                "checkpoint_every": self.checkpoint_every,
            },
            inputs=list(self._inputs),
            checkpoints=list(self._checkpoints),
        )


def load_replay(path: Path) -> ReplayBundle:
    """Load a gzipped replay file produced by TelemetryRecorder."""
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as fp:
        raw = json.load(fp)
    inputs = decode_rle_inputs(raw.get("inputs_rle", []))
    checkpoints = [(int(row[0]), str(row[1])) for row in raw.get("checkpoints", [])]
    metadata = {k: v for k, v in raw.items() if k not in ("inputs_rle", "checkpoints")}
    return ReplayBundle(metadata=metadata, inputs=inputs, checkpoints=checkpoints)


def load_telemetry(path: Path) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]:
    """Load (header, events, samples) from a `.telemetry.jsonl.gz` (or `.jsonl`) file."""
    opener = gzip.open if path.suffix == ".gz" else open
    header: dict[str, Any] = {}
    events: list[dict[str, Any]] = []
    samples: list[dict[str, Any]] = []
    with opener(path, "rt", encoding="utf-8") as fp:
        for line in fp:
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            rtype = row.get("type")
            if rtype == "header":
                header = row
            elif rtype == "event":
                events.append(row)
            elif rtype == "sample":
                samples.append(row)
    return header, events, samples
