#!/usr/bin/env python3
"""Pure-stdlib balance analyzer and diff reporter for Void Squadron telemetry runs."""

from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

LOGICAL_WIDTH = 480.0
LOGICAL_HEIGHT = 720.0
MAX_ENEMIES = 80
MAX_ENEMY_BULLETS = 250
TICKS_PER_SECOND = 60.0


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = (len(ordered) - 1) * (pct / 100.0)
    lo = int(math.floor(idx))
    hi = min(len(ordered) - 1, lo + 1)
    frac = idx - lo
    return ordered[lo] * (1.0 - frac) + ordered[hi] * frac


def _load_telemetry(path: Path) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]:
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


def _find_telemetry_files(directory: Path) -> list[Path]:
    if not directory.exists():
        raise FileNotFoundError(f"Telemetry directory not found: {directory}")
    files = sorted(
        p for p in directory.rglob("*")
        if p.is_file() and (p.name.endswith(".telemetry.jsonl.gz") or p.name.endswith(".telemetry.jsonl"))
    )
    return files


def _bin_xy(x: float, y: float, cols: int = 6, rows: int = 8) -> tuple[int, int]:
    col = max(0, min(cols - 1, int((x / LOGICAL_WIDTH) * cols)))
    row = max(0, min(rows - 1, int((y / LOGICAL_HEIGHT) * rows)))
    return col, row


def _heatmap_ascii(grid: list[list[int]], title: str) -> list[str]:
    flat_max = max((cell for row in grid for cell in row), default=0)
    palette = " .:-=+*#%@"
    lines = [f"**{title}** (top = screen top, max={flat_max})", "```"]
    for row in reversed(grid):
        chars = []
        for val in row:
            if flat_max <= 0 or val <= 0:
                chars.append(" ")
            else:
                idx = min(len(palette) - 1, max(1, int(round((val / flat_max) * (len(palette) - 1)))))
                chars.append(palette[idx])
        lines.append("|" + "".join(c * 2 for c in chars) + "|")
    lines.append("```")
    return lines


def analyze_directory(
    directory: Path,
    *,
    unfair_tti: float = 0.25,
    escape_warn: float = 0.35,
    kill_ratio_warn: float = 2.5,
    cap_warn: float = 0.90,
) -> dict[str, Any]:
    files = _find_telemetry_files(directory)
    if not files:
        raise ValueError(f"No *.telemetry.jsonl(.gz) files found in {directory}")

    runs: list[dict[str, Any]] = []
    by_group: dict[tuple[str, str], dict[str, Any]] = defaultdict(
        lambda: {
            "runs": 0,
            "scores": [],
            "stages": [],
            "durations_s": [],
            "hits": 0,
            "shield_hits": 0,
            "near_misses": 0,
            "bombs_used": 0,
            "unfair_hits": 0,
            "clears": 0,
            "game_overs": 0,
            "downtime_samples": 0,
            "total_samples": 0,
            "pickups_spawned": 0,
            "pickups_collected": 0,
        }
    )

    arch_spawns: Counter[str] = Counter()
    arch_kills: Counter[str] = Counter()
    arch_escapes: Counter[str] = Counter()
    arch_ttk: dict[str, list[float]] = defaultdict(list)

    lethality: dict[tuple[str, str, str, int], dict[str, Any]] = defaultdict(
        lambda: {
            "hits": 0,
            "shield_hits": 0,
            "unfair_hits": 0,
            "openness_vals": [],
            "tti_vals": [],
        }
    )
    cause_hits: Counter[str] = Counter()

    cols, rows = 6, 8
    hm_player = [[0 for _ in range(cols)] for _ in range(rows)]
    hm_hits = [[0 for _ in range(cols)] for _ in range(rows)]
    hm_spawns = [[0 for _ in range(cols)] for _ in range(rows)]

    total_ticks = 0
    total_samples = 0
    total_downtime_samples = 0
    peak_enemies = 0
    peak_enemy_bullets = 0
    enemy_cap_hits = 0
    bullet_cap_hits = 0
    total_hits = 0
    total_shield_hits = 0
    total_unfair_hits = 0
    total_near_misses = 0
    total_bombs = 0
    total_pickups_spawned = 0
    total_pickups_collected = 0
    total_spawns = 0

    for fp in files:
        header, events, samples = _load_telemetry(fp)
        difficulty = str(header.get("difficulty", "unknown"))
        policy = str(header.get("policy", "unknown"))
        grp = by_group[(difficulty, policy)]
        grp["runs"] += 1

        summary = next((e for e in reversed(events) if e.get("kind") == "run_summary"), {})
        ticks = int(summary.get("tick", samples[-1]["tick"] if samples else 0))
        score = int(summary.get("score", samples[-1]["score"] if samples else 0))
        stage_reached = int(summary.get("stage_reached", 1))
        outcome = str(summary.get("outcome", "unknown"))
        duration_s = ticks / TICKS_PER_SECOND
        total_ticks += ticks

        grp["scores"].append(score)
        grp["stages"].append(stage_reached)
        grp["durations_s"].append(duration_s)
        if outcome == "cleared_target":
            grp["clears"] += 1
        elif outcome == "game_over":
            grp["game_overs"] += 1

        runs.append(
            {
                "run_id": header.get("run_id", fp.name),
                "difficulty": difficulty,
                "policy": policy,
                "seed": header.get("seed"),
                "outcome": outcome,
                "stage_reached": stage_reached,
                "score": score,
                "duration_s": round(duration_s, 2),
            }
        )

        sample_idx = 0
        last_sample_tti: float | None = None
        sorted_samples = sorted(samples, key=lambda s: int(s.get("tick", 0)))

        for ev in events:
            ev_tick = int(ev.get("tick", 0))
            while sample_idx < len(sorted_samples) and int(sorted_samples[sample_idx].get("tick", 0)) < ev_tick:
                raw_tti = sorted_samples[sample_idx].get("min_tti")
                last_sample_tti = float(raw_tti) if raw_tti is not None else None
                sample_idx += 1

            kind = ev.get("kind")
            if kind == "enemy_spawned":
                arch = str(ev.get("archetype", "unknown"))
                arch_spawns[arch] += 1
                total_spawns += 1
                cx, ry = _bin_xy(float(ev.get("x", 240.0)), float(ev.get("y", 360.0)), cols, rows)
                hm_spawns[ry][cx] += 1
            elif kind == "enemy_destroyed":
                arch = str(ev.get("archetype", "unknown"))
                arch_kills[arch] += 1
                arch_ttk[arch].append(float(ev.get("ttl_alive", 0)) / TICKS_PER_SECOND)
            elif kind == "enemy_escaped":
                arch = str(ev.get("archetype", "unknown"))
                arch_escapes[arch] += 1
            elif kind == "near_miss":
                total_near_misses += 1
                grp["near_misses"] += 1
            elif kind == "bomb_used":
                total_bombs += 1
                grp["bombs_used"] += 1
            elif kind == "pickup_spawned":
                total_pickups_spawned += 1
                grp["pickups_spawned"] += 1
            elif kind == "pickup_collected":
                total_pickups_collected += 1
                grp["pickups_collected"] += 1
            elif kind in ("player_hit", "shield_hit"):
                arch = str(ev.get("source_archetype", "") or "unknown")
                pattern = str(ev.get("source_pattern", "") or "unknown")
                bkind = str(ev.get("bullet_kind", "") or ev.get("cause", "hit"))
                phase = int(ev.get("source_phase", 0) or 0)
                openness = ev.get("openness")
                min_tti = ev.get("min_tti")
                # Use impact openness plus the *preceding* sample's TTI so the colliding
                # bullet itself (tti=0.0 at impact) doesn't misclassify fair hits as unfair.
                is_unfair = (
                    (openness is not None and float(openness) <= 0.0)
                    or (last_sample_tti is not None and last_sample_tti < unfair_tti)
                )
                entry = lethality[(arch, pattern, bkind, phase)]
                if kind == "player_hit":
                    entry["hits"] += 1
                    total_hits += 1
                    grp["hits"] += 1
                    cause_hits[str(ev.get("cause", "unknown"))] += 1
                    cx, ry = _bin_xy(float(ev.get("x", 240.0)), float(ev.get("y", 96.0)), cols, rows)
                    hm_hits[ry][cx] += 1
                    if is_unfair:
                        entry["unfair_hits"] += 1
                        total_unfair_hits += 1
                        grp["unfair_hits"] += 1
                else:
                    entry["shield_hits"] += 1
                    total_shield_hits += 1
                    grp["shield_hits"] += 1
                if openness is not None:
                    entry["openness_vals"].append(float(openness))
                if min_tti is not None:
                    entry["tti_vals"].append(float(min_tti))

        for smp in samples:
            total_samples += 1
            grp["total_samples"] += 1
            if smp.get("downtime"):
                total_downtime_samples += 1
                grp["downtime_samples"] += 1
            enemies_n = int(smp.get("enemies", 0))
            eb_n = int(smp.get("enemy_bullets", 0))
            peak_enemies = max(peak_enemies, enemies_n)
            peak_enemy_bullets = max(peak_enemy_bullets, eb_n)
            if enemies_n >= int(MAX_ENEMIES * cap_warn):
                enemy_cap_hits += 1
            if eb_n >= int(MAX_ENEMY_BULLETS * cap_warn):
                bullet_cap_hits += 1
            cx, ry = _bin_xy(float(smp.get("px", 240.0)), float(smp.get("py", 96.0)), cols, rows)
            hm_player[ry][cx] += 1

    total_minutes = max(1e-6, total_ticks / TICKS_PER_SECOND / 60.0)
    lethality_rows: list[dict[str, Any]] = []
    for (arch, pattern, bkind, phase), stat in sorted(
        lethality.items(), key=lambda kv: (kv[1]["hits"], kv[1]["shield_hits"]), reverse=True
    ):
        hits = stat["hits"]
        spawn_share = (arch_spawns.get(arch, 0) / max(1, total_spawns)) if total_spawns else 0.0
        kill_share = (hits / max(1, total_hits)) if total_hits else 0.0
        kill_ratio = (kill_share / spawn_share) if spawn_share > 0 else 0.0
        open_vals = stat["openness_vals"]
        tti_vals = stat["tti_vals"]
        lethality_rows.append(
            {
                "archetype": arch,
                "pattern": pattern,
                "bullet_kind": bkind,
                "phase": phase,
                "hits": hits,
                "shield_hits": stat["shield_hits"],
                "unfair_hits": stat["unfair_hits"],
                "unfair_pct": round((stat["unfair_hits"] / max(1, hits)) * 100.0, 1) if hits else 0.0,
                "spawn_share_pct": round(spawn_share * 100.0, 1),
                "kill_share_pct": round(kill_share * 100.0, 1),
                "kill_spawn_ratio": round(kill_ratio, 2),
                "mean_openness": round(sum(open_vals) / len(open_vals), 3) if open_vals else None,
                "mean_tti": round(sum(tti_vals) / len(tti_vals), 3) if tti_vals else None,
            }
        )

    enemy_rows: list[dict[str, Any]] = []
    for arch in sorted(set(arch_spawns) | set(arch_kills) | set(arch_escapes)):
        spawns = arch_spawns[arch]
        kills = arch_kills[arch]
        escapes = arch_escapes[arch]
        ttks = arch_ttk[arch]
        enemy_rows.append(
            {
                "archetype": arch,
                "spawns": spawns,
                "kills": kills,
                "escapes": escapes,
                "escape_rate": round(escapes / max(1, spawns), 3),
                "mean_ttk_s": round(sum(ttks) / len(ttks), 2) if ttks else 0.0,
                "p90_ttk_s": round(_percentile(ttks, 90.0), 2) if ttks else 0.0,
            }
        )

    matrix_rows: list[dict[str, Any]] = []
    for (diff, prof), grp in sorted(by_group.items()):
        n = grp["runs"]
        dur_min = max(1e-6, sum(grp["durations_s"]) / 60.0)
        matrix_rows.append(
            {
                "difficulty": diff,
                "profile": prof,
                "runs": n,
                "mean_score": round(sum(grp["scores"]) / max(1, n), 1),
                "mean_stage": round(sum(grp["stages"]) / max(1, n), 2),
                "clear_rate_pct": round((grp["clears"] / max(1, n)) * 100.0, 1),
                "game_over_rate_pct": round((grp["game_overs"] / max(1, n)) * 100.0, 1),
                "mean_duration_s": round(sum(grp["durations_s"]) / max(1, n), 1),
                "hits_per_run": round(grp["hits"] / max(1, n), 2),
                "unfair_hit_pct": round((grp["unfair_hits"] / max(1, grp["hits"])) * 100.0, 1)
                if grp["hits"]
                else 0.0,
                "near_misses_per_min": round(grp["near_misses"] / dur_min, 1),
                "downtime_pct": round((grp["downtime_samples"] / max(1, grp["total_samples"])) * 100.0, 1),
                "pickup_collect_pct": round(
                    (grp["pickups_collected"] / max(1, grp["pickups_spawned"])) * 100.0, 1
                )
                if grp["pickups_spawned"]
                else 0.0,
            }
        )

    # Automated tuning flags
    flags: list[str] = []
    for row in lethality_rows:
        if row["hits"] >= 2 and row["unfair_pct"] >= 25.0:
            flags.append(
                f"UNFAIR_HIT_RISK: `{row['archetype']}` / `{row['pattern']}` (`{row['bullet_kind']}`) "
                f"has {row['unfair_pct']}% unfair hits ({row['unfair_hits']}/{row['hits']})."
            )
        if row["hits"] >= 3 and row["kill_spawn_ratio"] >= kill_ratio_warn:
            flags.append(
                f"OVER_LETHAL: `{row['archetype']}` / `{row['pattern']}` kill/spawn ratio is "
                f"{row['kill_spawn_ratio']}x (threshold {kill_ratio_warn}x)."
            )
    for row in enemy_rows:
        if row["spawns"] >= 5 and row["escape_rate"] >= escape_warn:
            flags.append(
                f"HIGH_ESCAPE_RATE: `{row['archetype']}` escapes {row['escape_rate'] * 100:.1f}% "
                f"({row['escapes']}/{row['spawns']})."
            )
    downtime_pct = round((total_downtime_samples / max(1, total_samples)) * 100.0, 1)
    if total_samples >= 20 and downtime_pct >= 20.0:
        flags.append(f"PACING_DOWNTIME: {downtime_pct}% of sampled ticks had zero active enemies.")
    if enemy_cap_hits > 0:
        flags.append(
            f"ENEMY_CAP_SATURATION: {enemy_cap_hits} samples reached >={int(cap_warn * 100)}% of MAX_ENEMIES ({MAX_ENEMIES})."
        )
    if bullet_cap_hits > 0:
        flags.append(
            f"BULLET_CAP_SATURATION: {bullet_cap_hits} samples reached >={int(cap_warn * 100)}% of MAX_ENEMY_BULLETS ({MAX_ENEMY_BULLETS})."
        )

    return {
        "directory": str(directory),
        "run_count": len(runs),
        "thresholds": {
            "unfair_tti_s": unfair_tti,
            "escape_warn": escape_warn,
            "kill_ratio_warn": kill_ratio_warn,
            "cap_warn": cap_warn,
        },
        "overview": {
            "total_duration_s": round(total_ticks / TICKS_PER_SECOND, 1),
            "total_spawns": total_spawns,
            "total_hits": total_hits,
            "total_shield_hits": total_shield_hits,
            "total_unfair_hits": total_unfair_hits,
            "unfair_hit_pct": round((total_unfair_hits / max(1, total_hits)) * 100.0, 1) if total_hits else 0.0,
            "near_misses_per_min": round(total_near_misses / total_minutes, 1),
            "bombs_used": total_bombs,
            "downtime_pct": downtime_pct,
            "peak_enemies": peak_enemies,
            "peak_enemy_bullets": peak_enemy_bullets,
            "pickup_spawned": total_pickups_spawned,
            "pickup_collected": total_pickups_collected,
            "pickup_collect_pct": round((total_pickups_collected / max(1, total_pickups_spawned)) * 100.0, 1)
            if total_pickups_spawned
            else 0.0,
            "hits_by_cause": dict(cause_hits),
        },
        "matrix": matrix_rows,
        "lethality": lethality_rows,
        "enemies": enemy_rows,
        "heatmaps": {
            "player": hm_player,
            "hits": hm_hits,
            "spawns": hm_spawns,
        },
        "flags": flags,
        "runs": runs,
    }


def build_diff(baseline: dict[str, Any], candidate: dict[str, Any]) -> list[dict[str, Any]]:
    metrics = [
        ("total_hits", "Total Player Hits"),
        ("unfair_hit_pct", "Unfair Hit %"),
        ("near_misses_per_min", "Near Misses / Min"),
        ("downtime_pct", "Downtime %"),
        ("peak_enemies", "Peak Enemies"),
        ("peak_enemy_bullets", "Peak Enemy Bullets"),
        ("pickup_collect_pct", "Pickup Collect %"),
    ]
    rows: list[dict[str, Any]] = []
    bo = baseline["overview"]
    co = candidate["overview"]
    for key, label in metrics:
        bv = float(bo.get(key, 0.0))
        cv = float(co.get(key, 0.0))
        rows.append(
            {
                "metric": label,
                "baseline": bv,
                "candidate": cv,
                "delta": round(cv - bv, 2),
            }
        )
    return rows


def format_markdown(report: dict[str, Any], diff_rows: list[dict[str, Any]] | None = None) -> str:
    ov = report["overview"]
    lines = [
        "# Void Squadron Balance Telemetry Report",
        "",
        f"- **Directory**: `{report['directory']}`",
        f"- **Runs analyzed**: {report['run_count']}",
        f"- **Total simulated time**: {ov['total_duration_s']} s",
        f"- **Player hits / shield hits**: {ov['total_hits']} / {ov['total_shield_hits']} "
        f"(unfair: {ov['total_unfair_hits']} = {ov['unfair_hit_pct']}%)",
        f"- **Near-misses / min**: {ov['near_misses_per_min']}",
        f"- **Downtime**: {ov['downtime_pct']}% | **Peak enemies**: {ov['peak_enemies']}/{MAX_ENEMIES} | "
        f"**Peak enemy bullets**: {ov['peak_enemy_bullets']}/{MAX_ENEMY_BULLETS}",
        f"- **Pickups collected**: {ov['pickup_collected']}/{ov['pickup_spawned']} ({ov['pickup_collect_pct']}%)",
        f"- **Bombs used**: {ov['bombs_used']}",
        "",
    ]

    if diff_rows:
        lines.extend(
            [
                "## Baseline vs Candidate Diff",
                "",
                "| Metric | Baseline | Candidate | Delta |",
                "|---|---:|---:|---:|",
            ]
        )
        for d in diff_rows:
            sign = "+" if d["delta"] > 0 else ""
            lines.append(f"| {d['metric']} | {d['baseline']} | {d['candidate']} | {sign}{d['delta']} |")
        lines.append("")

    lines.extend(
        [
            "## Difficulty × Profile Matrix",
            "",
            "| Difficulty | Profile | Runs | Mean Score | Mean Stage | Clear % | Game Over % | Hits/Run | Unfair % | NM/min | Downtime % |",
            "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for row in report["matrix"]:
        lines.append(
            f"| {row['difficulty']} | {row['profile']} | {row['runs']} | {row['mean_score']} | "
            f"{row['mean_stage']} | {row['clear_rate_pct']} | {row['game_over_rate_pct']} | "
            f"{row['hits_per_run']} | {row['unfair_hit_pct']} | {row['near_misses_per_min']} | {row['downtime_pct']} |"
        )
    lines.append("")

    lines.extend(
        [
            "## Lethality Attribution",
            "",
            "| Archetype | Pattern | Bullet Kind | Phase | Hits | Shields | Unfair % | Spawn % | Kill % | Kill/Spawn Ratio | Mean Openness | Mean TTI (s) |",
            "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    if report["lethality"]:
        for row in report["lethality"]:
            open_str = f"{row['mean_openness']:.3f}" if row["mean_openness"] is not None else "-"
            tti_str = f"{row['mean_tti']:.3f}" if row["mean_tti"] is not None else "-"
            lines.append(
                f"| {row['archetype']} | {row['pattern']} | {row['bullet_kind']} | {row['phase']} | "
                f"{row['hits']} | {row['shield_hits']} | {row['unfair_pct']} | {row['spawn_share_pct']} | "
                f"{row['kill_share_pct']} | {row['kill_spawn_ratio']} | {open_str} | {tti_str} |"
            )
    else:
        lines.append("| (none) | - | - | - | 0 | 0 | 0.0 | - | - | - | - | - |")
    lines.append("")

    lines.extend(
        [
            "## Enemy Lifecycle & TTK",
            "",
            "| Archetype | Spawns | Kills | Escapes | Escape % | Mean TTK (s) | P90 TTK (s) |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for row in report["enemies"]:
        lines.append(
            f"| {row['archetype']} | {row['spawns']} | {row['kills']} | {row['escapes']} | "
            f"{row['escape_rate'] * 100:.1f} | {row['mean_ttk_s']} | {row['p90_ttk_s']} |"
        )
    lines.append("")

    lines.append("## Spatial Heatmaps (6×8 playfield bins)")
    lines.append("")
    lines.extend(_heatmap_ascii(report["heatmaps"]["player"], "Player Occupancy"))
    lines.append("")
    lines.extend(_heatmap_ascii(report["heatmaps"]["hits"], "Player Hits"))
    lines.append("")
    lines.extend(_heatmap_ascii(report["heatmaps"]["spawns"], "Enemy Spawns"))
    lines.append("")

    lines.append("## Automated Tuning Flags")
    lines.append("")
    if report["flags"]:
        for flag in report["flags"]:
            lines.append(f"- {flag}")
    else:
        lines.append("- None triggered.")
    lines.append("")
    return "\n".join(lines)


def format_csv(report: dict[str, Any]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "archetype",
            "pattern",
            "bullet_kind",
            "phase",
            "hits",
            "shield_hits",
            "unfair_hits",
            "unfair_pct",
            "spawn_share_pct",
            "kill_share_pct",
            "kill_spawn_ratio",
            "mean_openness",
            "mean_tti",
        ]
    )
    for row in report["lethality"]:
        writer.writerow(
            [
                row["archetype"],
                row["pattern"],
                row["bullet_kind"],
                row["phase"],
                row["hits"],
                row["shield_hits"],
                row["unfair_hits"],
                row["unfair_pct"],
                row["spawn_share_pct"],
                row["kill_share_pct"],
                row["kill_spawn_ratio"],
                row["mean_openness"],
                row["mean_tti"],
            ]
        )
    return buf.getvalue()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Analyze Void Squadron telemetry recordings.")
    parser.add_argument("--input", required=True, type=str, help="Directory containing *.telemetry.jsonl.gz files.")
    parser.add_argument("--diff", type=str, default="", help="Optional baseline telemetry directory for comparison.")
    parser.add_argument("--format", choices=("markdown", "json", "csv"), default="markdown", help="Report output format.")
    parser.add_argument("--out", type=str, default="", help="Optional output file path (defaults to stdout).")
    parser.add_argument("--unfair-tti", type=float, default=0.25, help="Unfair time-to-impact threshold in seconds.")
    parser.add_argument("--escape-warn", type=float, default=0.35, help="Escape rate warning threshold.")
    parser.add_argument("--kill-ratio-warn", type=float, default=2.5, help="Kill-share / spawn-share warning threshold.")
    parser.add_argument("--cap-warn", type=float, default=0.90, help="Cap saturation fraction threshold.")
    args = parser.parse_args(argv)

    report = analyze_directory(
        Path(args.input),
        unfair_tti=args.unfair_tti,
        escape_warn=args.escape_warn,
        kill_ratio_warn=args.kill_ratio_warn,
        cap_warn=args.cap_warn,
    )
    diff_rows = None
    if args.diff:
        baseline = analyze_directory(
            Path(args.diff),
            unfair_tti=args.unfair_tti,
            escape_warn=args.escape_warn,
            kill_ratio_warn=args.kill_ratio_warn,
            cap_warn=args.cap_warn,
        )
        diff_rows = build_diff(baseline, report)
        report["diff"] = diff_rows

    if args.format == "json":
        text = json.dumps(report, indent=2)
    elif args.format == "csv":
        text = format_csv(report)
    else:
        text = format_markdown(report, diff_rows=diff_rows)

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text, encoding="utf-8")
        print(f"Wrote {args.format} report to {out_path}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
